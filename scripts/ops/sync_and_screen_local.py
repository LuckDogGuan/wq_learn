#!/usr/bin/env python3
"""Fetch a consistent Guangzhou snapshot, then run local screening and local SC."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shlex
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from contextlib import closing, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "wq_research_v2" / "src"))

from wq_research_v2.alpha_screen_cli import add_actions, export_csv, screen_command, snapshot_db
from wq_research_v2.alpha_screen_rules import SC_LIMIT, check_rows, number
from wq_research_v2.alpha_screen_store import ScreenStore, read_database
from wq_research_v2.config_loader import SC_CACHE_DB_PATH
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.field_rotation_registry import FieldRotationRegistry
from wq_research_v2.job_os_manager import literal_sql_prefix
from wq_research_v2.multiday_queue import field_categories, validated_categories
from wq_research_v2.route1_dual_ring import is_blind_stage12_task
from wq_research_v2.sc_local import LocalSCEngine


def fetch_snapshot(host: str, remote_ledger: str, destination: Path) -> None:
    ssh = ["ssh", "-o", "BatchMode=yes", host]
    directory = subprocess.check_output([*ssh, "mktemp -d /tmp/wq-job-os.XXXXXXXX"], text=True).strip()
    remote = f"{directory}/ledger.db"
    try:
        command = shlex.join(["sqlite3", "-readonly", "-cmd", ".timeout 15000", remote_ledger, f".backup {remote}"])
        subprocess.run([*ssh, command], check=True)
        subprocess.run(["scp", "-C", "-q", "-o", "BatchMode=yes", f"{host}:{remote}", str(destination)], check=True)
    finally:
        subprocess.run([*ssh, shlex.join(["rm", "-f", "--", remote]) + " && " + shlex.join(["rmdir", "--", directory])], check=True)


def run_screen(source: Path, output: Path, metadata: Path, sc_cache: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    screen_db = output / "screen.db"
    parser = argparse.ArgumentParser()
    add_actions(parser)
    args = parser.parse_args(["scan", "--db", str(screen_db), "--ledger", str(source)])
    if screen_command(args):
        raise RuntimeError("Offline alpha-screen scan did not complete")
    rows = []
    passing = defaultdict(list)
    validator = ExprValidator()
    maps = {}
    ra_passes = set()
    with closing(ScreenStore(screen_db, read_only=True)) as store, (
        closing(LocalSCEngine(sc_cache)) if sc_cache.is_file() else nullcontext(None)
    ) as cache:
        run = store.status()["run"]["run_id"]
        export_csv(store, output / "screen_all.csv", "all")
        for candidate in store.db.execute("""
            SELECT candidate.*, input.payload_json AS source_payload
            FROM screen_candidates AS candidate
            LEFT JOIN screen_inputs AS input ON input.source=json_extract(candidate.payload_json, '$.source')
                AND input.source_key=json_extract(candidate.payload_json, '$.source_key') AND input.seen_run_id=candidate.run_id
            WHERE candidate.run_id=? ORDER BY candidate.alpha_id
        """, (run,)):
            aid = candidate["alpha_id"]
            meta = json.loads(candidate["payload_json"])
            settings = meta["settings"]
            region, universe = settings.get("region"), settings.get("universe")
            row = {"alpha_id": aid, "region": region, "universe": universe, "categories": "",
                   "pyramid_effective": None, "local_sc": None, "margin": meta["is"].get("margin"),
                   "state": candidate["disposition"]}
            rows.append(row)
            if candidate["disposition"] != "FULL":
                continue
            coords = region, universe
            if coords not in maps:
                maps[coords] = field_categories(metadata, *coords)
            try:
                categories = validated_categories(meta["expression"], maps[coords], settings, validator=validator)
            except ValueError:
                row["state"] = "CATEGORY_EVIDENCE_BLOCKED"
                continue
            row["categories"] = ",".join(categories)
            hard = store.latest("ra_hard", aid)
            evidence = json.loads(candidate["source_payload"] or "{}")
            effective = next((number(check.get("effective")) for check in check_rows(evidence)
                              if check["name"] == "MATCHES_PYRAMID"), None)
            row["pyramid_effective"] = effective
            if not hard or hard["checked_run_id"] != run or hard["state"] != "PASS":
                row["state"] = hard["state"] if hard else "PENDING_RA"
                continue
            if effective is None or effective < 1:
                row["state"] = "PYRAMID_EVIDENCE_BLOCKED"
                continue
            ra_passes.add(aid)
            pnl = cache.get_cached_pnl(aid) if cache else None
            if pnl is None:
                row["state"] = "PENDING_LOCAL_SC"
                continue
            sc = cache.evaluate_sc(aid, region, pnl, raw_precision=True)
            row["local_sc"] = sc.max_corr
            row["state"] = sc.sc_state
            if sc.sc_state == "SC_READY_PASS" and sc.max_corr is not None and sc.max_corr < SC_LIMIT:
                passing[region].append((row, pnl))

        eligible = []
        for candidates in passing.values():
            candidates.sort(key=lambda pair: (-(number(pair[0]["margin"]) or 0), pair[0]["alpha_id"]))
            matrix = cache.compute_pairwise_matrix({row["alpha_id"]: pnl for row, pnl in candidates})
            winners = []
            for row, _ in candidates:
                aid = row["alpha_id"]
                if aid not in matrix.index or any(number(matrix.loc[aid, winner]) is None for winner in winners):
                    row["state"] = "PENDING_ORTHOGONAL_EVIDENCE"
                elif any(matrix.loc[aid, winner] >= 0.68 for winner in winners):
                    row["state"] = "CLUSTER_RESERVE"
                else:
                    winners.append(aid)
                    row["state"] = "PENDING_EXCLUSIVE_PC"
                    eligible.append(row)

    for region in sorted({row["region"] for row in rows if row["region"]}):
        fields = ("alpha_id", "region", "universe", "categories", "pyramid_effective", "local_sc", "margin", "state")
        with (output / f"screen_{region}.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(row for row in rows if row["region"] == region)
    eligible.sort(key=lambda row: (-(number(row["margin"]) or 0), row["alpha_id"]))
    manifest = {"alpha_ids": [row["alpha_id"] for row in eligible], "candidates": eligible,
                "states": dict(Counter(row["state"] for row in rows)), "platform_requests": 0}
    (output / "pending_exclusive_pc.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _export_completion_evidence(source, output, ra_passes)
    return manifest


def _export_completion_evidence(source: Path, output: Path, ra_passes: set[str]) -> None:
    registry = FieldRotationRegistry(output / "field_scoreboard.json", output / "FIELD_SCOREBOARD_BY_REGION.md")
    lines = ["# 离线任务完成台账", "", "| 任务 | 台账行 | 完成 | 去重 | 未观测 | 其他 | Sh ≥ 0.80 | Sh ≥ 1.25 | 已证实 RA 0-FAIL |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    with closing(read_database(source)) as db:
        db.row_factory = sqlite3.Row
        jobs = [("000_00_R1_LE2CAT", "000_00_R1_LE2CAT", False)]
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='managed_jobs'").fetchone():
            jobs.extend((row[0], row[1], True) for row in db.execute(
                "SELECT job_id,batch_prefix FROM managed_jobs WHERE state='COMPLETED' AND sim_mode IN ('QUICK','FULL') ORDER BY job_id"))
        for job_id, prefix, managed in jobs:
            counts = Counter()
            fields = []
            for row in db.execute("""
                SELECT batch_id, region, universe, dataset_id, primary_field_id, simulation_mode, expression,
                       status, sharpe, alpha_id FROM sim_tasks WHERE batch_id LIKE ? ESCAPE '\\' ORDER BY task_id
            """, (literal_sql_prefix(prefix),)):
                if not row["batch_id"].startswith(prefix):
                    continue
                counts["total"] += 1
                state = row["status"]
                qualified = state == "COMPLETED_FULL" and row["alpha_id"] in ra_passes
                if state in {"COMPLETED_QUICK", "COMPLETED_FULL"}:
                    counts["completed"] += 1
                    sharp = number(row["sharpe"])
                    counts["s1"] += sharp is not None and sharp >= 0.80
                    counts["s2"] += sharp is not None and sharp >= 1.25
                    counts["s3"] += qualified
                    blind = is_blind_stage12_task(row["batch_id"], row["simulation_mode"], row["expression"])
                    if managed and (blind or qualified) and row["primary_field_id"] and row["dataset_id"]:
                        fields.append({"region": row["region"], "universe": row["universe"], "dataset_id": row["dataset_id"],
                                       "field_id": row["primary_field_id"], "sharpe": sharp, "blind_sample": blind, "ra_pass": qualified})
                elif state == "DEDUP_SKIPPED":
                    counts["dedup"] += 1
                elif state in {"RESULTS_UNOBSERVED", "PENDING_RECONCILE"}:
                    counts["unobserved"] += 1
                else:
                    counts["other"] += 1
            if counts["total"]:
                lines.append(f"| `{job_id}` | " + " | ".join(str(counts[key]) for key in
                    ("total", "completed", "dedup", "unobserved", "other", "s1", "s2", "s3")) + " |")
            if fields:
                registry.record_batch(f"JOBOS:{job_id}", fields)
    if not registry.path.is_file():
        registry.record_batch("LOCAL_SCREEN_INITIALIZED", [])
    (output / "JOB_COMPLETION_LEDGER.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssh", default="guangzhou")
    parser.add_argument("--remote-ledger", default="/root/worldquont/data/wq_v2_ledger.db")
    parser.add_argument("--source", type=Path, help="Local SQLite source, bypassing SSH and SCP")
    parser.add_argument("--output", type=Path, default=REPO / "data" / "synced_guangzhou")
    parser.add_argument("--metadata-root", type=Path, default=REPO / "data" / "job_os")
    parser.add_argument("--sc-cache", type=Path, default=SC_CACHE_DB_PATH)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    destination = args.output / "wq_v2_ledger.db"
    if args.source is not None and args.source.resolve() == destination.resolve():
        parser.error("--source must differ from the destination snapshot")
    with TemporaryDirectory(prefix="job-os-snapshot-", dir=args.output) as temporary:
        snapshot = Path(temporary) / "ledger.db"
        if args.source is not None:
            snapshot_db(args.source, snapshot)
        else:
            fetch_snapshot(args.ssh, args.remote_ledger, snapshot)
        with closing(read_database(snapshot)) as db:
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("Snapshot failed SQLite quick_check")
        with snapshot.open("rb") as handle:
            sha = hashlib.file_digest(handle, "sha256").hexdigest()
        snapshot.replace(destination)
    manifest = run_screen(destination, args.output, args.metadata_root, args.sc_cache)
    print(json.dumps({"snapshot_sha256": sha, "states": manifest["states"], "pending_pc": len(manifest["alpha_ids"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
