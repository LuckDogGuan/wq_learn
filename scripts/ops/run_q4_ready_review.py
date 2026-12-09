#!/usr/bin/env python3
"""Run the Guangzhou Q4 inventory review and retain a report for each scheduled task."""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")
JOB_SERVICE = "worldquant-route1-eur.service"
FALLBACK_JOB = "Q4-REGULAR-FALLBACK-20261208"
PRIORITY_JOB = "S3-EUR-Q4-REGULAR-PAIR-20261209"
SCOPES = (("GLB", "TOPDIV3000"), ("EUR", "TOP1200"), ("USA", "TOP3000"), ("ASI", "MINVOL1M"))
TASKS = {
    "arc": "复盘历史 ARC 父子本，筛低换手高 Margin 的子区，记录父本检查状态",
    "useful": "先复核 12 月 3 日 EUR/TOP1200 Useful，再筛其它普通 Useful 库存",
    "screen": "按四个 D1 坐标筛普通因子，单集与合规两类混合共同进入候选",
    "review": "读回正式 READY、生产终检、平台排空和活动额度，更新候选库存",
}


def choose_mode(hour: int) -> str:
    if hour == 8:
        return "useful"
    if 13 <= hour < 20:
        return "screen"
    return "review"


def read_full_job(db: sqlite3.Connection, job_id: str) -> dict | None:
    job = db.execute(
        "SELECT state, batch_prefix, planned_items FROM managed_jobs WHERE job_id=?", (job_id,),
    ).fetchone()
    if job is None:
        return None
    return {
        "job_id": job_id,
        "state": job["state"],
        "planned_items": job["planned_items"],
        "tasks": [dict(task) for task in db.execute(
            "SELECT alpha_id, status, sharpe, fitness, margin, turnover, completed_at_utc "
            "FROM sim_tasks WHERE substr(batch_id, 1, length(?))=? ORDER BY completed_at_utc DESC",
            (job["batch_prefix"], job["batch_prefix"]),
        )],
    }


def snapshot(root: Path) -> dict:
    from wq_research_v2.runtime_control import RuntimeControl, platform_drain_blockers

    data = root / "data"
    progress_path = data / "job_os" / "progress.json"
    control = RuntimeControl(data / "job_os" / "runtime_control.json").load()
    progress = json.loads(progress_path.read_text(encoding="utf-8"))
    ledger = (data / "wq_v2_ledger.db").resolve()
    with closing(sqlite3.connect(ledger.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        blockers = Counter(state for _, state in platform_drain_blockers(db))
        fallback = read_full_job(db, FALLBACK_JOB)
        priority = read_full_job(db, PRIORITY_JOB)
        states = Counter()
        ready = []
        for alpha_id, day, state, evidence_json in db.execute("""
            SELECT alpha_id, ny_day, state, evidence_json FROM (
                SELECT *, row_number() OVER (PARTITION BY alpha_id ORDER BY ny_day DESC) AS recent
                FROM job_os_daily_final
            ) WHERE recent=1 ORDER BY ny_day DESC, alpha_id
        """):
            states[state] += 1
            if state == "READY":
                proof = json.loads(evidence_json)
                ready.append({"id": alpha_id, "ny_day": day, "sc": proof.get("sc"), "pc": proof.get("pc")})
    return {
        "release": root.name,
        "observed_at": progress.get("observed_at_cst"),
        "state": progress.get("state"),
        "paused": control.paused,
        "daily_final_enabled": control.daily_final_enabled,
        "usage": progress.get("usage", {}),
        "daily_final": progress.get("daily_final", {}),
        "blockers": dict(blockers),
        "ledger_states": dict(states),
        "ledger_ready": ready,
        "fallback_full": fallback,
        "priority_full": priority,
    }


def list_alphas(client, filters: str, max_pages: int) -> tuple[int, list[dict]]:
    rows = []
    for page in range(max_pages):
        url = f"/users/self/alphas?stage=IS&status=UNSUBMITTED&limit=100&offset={100 * page}&{filters}"
        response = client.get(url, timeout=25)
        response.raise_for_status()
        payload = response.json()
        count, batch = payload["count"], payload["results"]
        rows.extend(batch)
        if len(batch) < 100 or len(rows) >= count:
            break
    return count, rows


def preferred(detail: dict, *, atom_only: bool = False) -> bool:
    from wq_research_v2.alpha_screen_rules import ATOM_CLASS, classes, number

    metrics = detail.get("is") or {}
    margin, turnover = (number(metrics.get(name)) for name in ("margin", "turnover"))
    return (
        (detail.get("settings") or {}).get("delay") == 1
        and (not atom_only or ATOM_CLASS in classes(detail))
        and margin is not None and margin >= 0.001
        and turnover is not None and 0 <= turnover <= 0.18
    )


def review_regular_rows(rows: list[dict], job_root: Path, region: str, universe: str, count: int) -> dict:
    from wq_research_v2.alpha_screen_rules import ATOM_CLASS, check_rows, classes, number, ra_hard
    from wq_research_v2.expr_validator import ExprValidator
    from wq_research_v2.job_os_daily_final import _pyramid
    from wq_research_v2.multiday_queue import field_categories

    category_map = field_categories(job_root, region, universe)
    validator = ExprValidator()
    states = Counter()
    eligibility = Counter()
    candidates = []
    for detail in rows:
        settings = detail["settings"]
        if (settings["region"], settings["universe"], settings["delay"], detail["type"], detail["status"]) != (
            region, universe, 1, "REGULAR", "UNSUBMITTED"
        ):
            continue
        checks = check_rows(detail)
        atom = ATOM_CLASS in classes(detail)
        hard = ra_hard(checks, atom=atom, region=region)
        states[hard.state] += 1
        validated = validator.validate((detail.get("regular") or {}).get("code") or "", settings)
        categories = sorted({category_map[field] for field in validated.fields_used if field in category_map})
        complete = bool(categories) and set(validated.fields_used) <= category_map.keys()
        effective = _pyramid(checks)
        if len(categories) > 2 or (effective is not None and effective < 1):
            eligibility["CATEGORY_OR_PYRAMID_BLOCKED"] += 1
            continue
        if not complete and effective is None:
            eligibility["CATEGORY_EVIDENCE_MISSING"] += 1
            continue
        if hard.state == "FAIL" or not validated.valid:
            eligibility["HARD_OR_EXPRESSION_BLOCKED"] += 1
            continue
        metrics = detail["is"]
        margin = number(metrics.get("margin"))
        if margin is None:
            eligibility["MARGIN_UNOBSERVED"] += 1
            continue
        eligibility["PRECHECK_CANDIDATE"] += 1
        candidates.append({
            "id": detail["id"], "fields": sorted(validated.fields_used), "hard": hard.state,
            "missing": hard.evidence.get("missing", []), "margin_bp": round(margin * 10000, 3),
            "turnover": number(metrics.get("turnover")), "sharpe": metrics.get("sharpe"), "fitness": metrics.get("fitness"),
            "atom": atom, "preferred": preferred(detail), "categories": categories, "pyramid": effective,
        })
    selected = {}
    for row in sorted(candidates, key=lambda x: (x["hard"] != "PASS", not x["preferred"], -x["margin_bp"])):
        selected.setdefault(tuple(row["fields"]), row)
    return {
        "region": region, "universe": universe, "api_count": count, "scanned": len(rows),
        "preferred": sum(preferred(row) for row in rows), "hard_states": dict(states),
        "eligibility": dict(eligibility), "valid_precheck": len(candidates), "field_groups": len(selected),
        "next_review": list(selected.values())[:3],
    }


def screen(client, report: dict, job_root: Path) -> None:
    for region, universe in SCOPES:
        filters = (
            f"type=REGULAR&settings.delay=1&settings.region={region}&settings.universe={universe}"
            "&is.sharpe>1.57&is.fitness>0.99&is.turnover<0.30&is.margin>0.0004999&order=-dateCreated"
        )
        count, rows = list_alphas(client, filters, 3)
        report["scopes"].append(review_regular_rows(rows, job_root, region, universe, count))


def audit_useful(client, report: dict, job_root: Path) -> None:
    count, rows = list_alphas(client, "type=REGULAR&settings.delay=1&tag=Useful", 3)
    groups = {}
    for row in rows:
        if "Useful" not in row["tags"]:
            raise ValueError("unexpected platform Useful filter response")
        scope = row["settings"]["region"], row["settings"]["universe"]
        groups.setdefault(scope, []).append(row)
    report["useful_count"] = {"api_count": count, "scanned": len(rows)}
    report["scopes"] = [
        review_regular_rows(groups[scope], job_root, *scope, len(groups[scope]))
        for scope in sorted(groups, key=lambda item: (item != ("EUR", "TOP1200"), item))
    ]


def audit_arc(client, report: dict) -> None:
    from wq_research_v2.alpha_screen_rules import check_rows

    parent_count, parents = list_alphas(client, "type=RA_PARENT&settings.delay=1", 3)
    child_count, children = list_alphas(client, "type=RA_CHILD&settings.delay=1", 5)
    small = {row["id"] for row in parents if row["settings"]["universe"] == "SMALL"}
    small_preferred = [row for row in children if row.get("parent") in small and preferred(row, atom_only=True)]
    preferred_parents = Counter(row["parent"] for row in small_preferred)
    report["arc"] = {
        "api_parent_count": parent_count, "scanned_parents": len(parents), "api_child_count": child_count,
        "scanned_children": len(children), "universes": dict(Counter(row["settings"]["universe"] for row in parents)),
        "parent_submission_states": dict(Counter(
            next((c.get("result") for c in check_rows(row) if c["name"] == "REGULAR_SUBMISSION"), "UNOBSERVED")
            for row in parents
        )),
        "small_preferred_children": len(small_preferred), "small_study_parents": dict(preferred_parents),
    }


def audit_ready(client, report: dict) -> None:
    from wq_research_v2.alpha_screen_rules import PC_LIMIT, SC_LIMIT, number

    count, rows = list_alphas(client, "settings.delay=1&tag=RA_READY", 2)
    tagged = {row["id"] for row in rows if row.get("status") == "UNSUBMITTED" and "RA_READY" in (row.get("tags") or [])}
    if len(tagged) != len(rows):
        raise ValueError("unexpected platform READY filter response")
    report["ready_tag_count"] = count
    report["ready"] = []
    for item in report["server"]["ledger_ready"]:
        sc, pc = number(item["sc"]), number(item["pc"])
        if item["id"] in tagged and sc is not None and sc < SC_LIMIT and pc is not None and pc < PC_LIMIT:
            report["ready"].append(item)


def markdown(report: dict) -> str:
    server = report.get("server", {})
    blockers = server.get("blockers", {})
    lines = [
        "# 广州 Q4 执行记录", "", f"- 开始时间（上海） {report['started_at']}",
        f"- 计划 {TASKS[report['mode']]}", f"- 执行结果 {report['state']}",
        f"- 完成时间（上海） {report.get('finished_at', '进行中')}",
    ]
    if server:
        final = server["daily_final"]
        lines.extend([
            f"- JobOS {server['state']}，快照 {server['observed_at']}，发布 {server['release']}",
            f"- 官方活动计数 {server['usage'].get('official_activity', '待回读')}",
            f"- 生产终检状态 {final.get('state', '当前时段未观察到终检结果')}",
            f"- 终检台账 {server['ledger_states']}",
            f"- 排空门禁 {blockers or '当前无账内阻塞'}",
        ])
        for key, label in (("priority_full", "优先普通 FULL"), ("fallback_full", "首条普通 FULL")):
            job = server.get(key)
            if not job:
                continue
            lines.append(f"- {label}作业 `{job['job_id']}` · {job['state']} · 计划 {job['planned_items']} 条")
            for task in job["tasks"]:
                aid = task["alpha_id"] or "待平台返回"
                lines.append(f"  - `{aid}` · {task['status']} · Sharpe {task['sharpe']} · Fitness {task['fitness']}")
    if "ready_tag_count" in report:
        lines.append(f"- READY 复核 {len(report['ready'])} 条台账与未提交标签相符，平台标签查询计数 {report['ready_tag_count']}")
        for row in report["ready"]:
            lines.append(f"  - **{row['id']}** · SC {row['sc']} · PC {row['pc']} · 纽约日 {row['ny_day']}")
    if report["scopes"]:
        lines += ["", "## 普通候选筛选", ""]
        if "useful_count" in report:
            lines.append(f"- 未提交普通 Useful 库存 {report['useful_count']}")
        for scope in report["scopes"]:
            lines.append(
                f"- {scope['region']}/{scope['universe']} · API 计数 {scope['api_count']} · 实际读取 {scope['scanned']}"
                f" · 优选预筛 {scope['preferred']} · 硬检查 {scope['hard_states']}"
                f" · 分类 {scope['eligibility']} · 可复核 {scope['valid_precheck']} · 字段组 {scope['field_groups']}"
            )
            for row in scope["next_review"]:
                turnover = f"{100 * row['turnover']:.2f}%" if row["turnover"] is not None else "待核"
                lines.append(
                    f"  - `{row['id']}` · {row['margin_bp']}bp · TVR {turnover} · 金字塔 {row['pyramid']}"
                    f" · 已知类别 {', '.join(row['categories']) or '待补'}"
                    f" · 硬检查 {row['hard']} · 缺项 {', '.join(row['missing']) or '无'}"
                )
    if "arc" in report:
        arc = report["arc"]
        lines += [
            "", "## 历史 ARC", "",
            f"- 读取父本 {arc['scanned_parents']}/{arc['api_parent_count']}，子本 {arc['scanned_children']}/{arc['api_child_count']}",
            f"- 父本股票池 {arc['universes']}，父本提交检查 {arc['parent_submission_states']}",
            f"- SMALL 优选子本 {arc['small_preferred_children']}，复盘父本 {arc['small_study_parents']}",
        ]
    if report.get("error"):
        lines.append(f"- 本轮异常 {report['error']}")
    if blockers:
        lines.append("- 终检仍待平台终态证据。普通库存筛选继续按计划运行。")
    return "\n".join(lines) + "\n"


def save(output: Path, stamp: str, report: dict) -> None:
    history = output / "runs"
    history.mkdir(parents=True, exist_ok=True)
    body = markdown(report)
    mode_index = "\n[普通 Useful](LATEST_USEFUL.md) · [普通筛选](LATEST_SCREEN.md) · [终检跟踪](LATEST_REVIEW.md)\n"
    latest = body + f"\n本轮原始记录 [JSON](runs/{stamp}.json) · [完整计划](PLAN.md)\n" + mode_index
    files = {
        history / f"{stamp}.md": body,
        history / f"{stamp}.json": json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        output / "LATEST.md": latest,
        output / f"LATEST_{report['mode'].upper()}.md": latest,
    }
    for path, content in files.items():
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("auto", *TASKS), default="auto")
    args = parser.parse_args()
    began = datetime.now(SHANGHAI)
    mode = choose_mode(began.hour) if args.mode == "auto" else args.mode
    stamp = began.strftime("%Y%m%d-%H%M%S") + f"-{mode}"
    report = {"started_at": began.isoformat(), "mode": mode, "state": "RUNNING", "scopes": []}
    save(args.output, stamp, report)
    try:
        root = Path(subprocess.check_output(
            ["systemctl", "show", JOB_SERVICE, "--property=WorkingDirectory", "--value"], text=True,
        ).strip())
        sys.path.insert(0, str(root / "wq_research_v2" / "src"))
        from wq_research_v2.auth_session import BrainAuthSession

        report["server"] = snapshot(root)
        if not datetime(2026, 12, 8, tzinfo=SHANGHAI) <= began < datetime(2027, 1, 4, 13, tzinfo=SHANGHAI):
            report["state"] = "PLAN_EXPIRED"
        else:
            with closing(BrainAuthSession()) as client:
                audit_ready(client, report)
                if mode == "screen":
                    screen(client, report, root / "data" / "job_os")
                if mode == "useful":
                    audit_useful(client, report, root / "data" / "job_os")
                if mode == "arc":
                    audit_arc(client, report)
            report["state"] = "COMPLETED"
    except Exception as exc:
        response = getattr(exc, "response", None)
        report.update(state="FAILED", error=type(exc).__name__ if response is None else f"{type(exc).__name__} HTTP {response.status_code}")
    report["finished_at"] = datetime.now(SHANGHAI).isoformat()
    save(args.output, stamp, report)
    print(f"{stamp} {report['state']} {args.output / 'runs' / (stamp + '.md')}", flush=True)
    return 1 if report["state"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
