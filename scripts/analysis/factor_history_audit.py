"""Read-only audit of WorldQuant conversations, with role-aware evidence locators.

Only metadata, fingerprints and topic counts enter the repo. Short candidate
excerpts are optional scratch material for human adjudication, never evidence
that a backtest actually finished.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
from datetime import datetime, timezone

try:
    import orjson
    loads = orjson.loads
except ImportError:
    loads = json.loads


REGIONS = re.compile(r"\b(?:USA|EUR|GLB|GBR|ASI|IND|KOR|HKG|CHN|DEU|AMR)\b")
UNIVERSES = re.compile(r"\b(?:TOP(?:DIV|CS|SP)?\d+U?|MINVOL\d+M|LARGE|MEDIUM|SMALL)\b")
TOPICS = {
    "data_processing": r"ts_backfill|group_backfill|winsorize|pasteuriz|缺失|异常值|回填|覆盖率|信息时效|更新频率",
    "vector": r"\bvec_\w+|\bVECTOR\b|向量|分歧度|伪向量",
    "time_series": r"ts_rank|ts_delta|ts_mean|ts_zscore|ts_ir|ts_regression|ts_corr|ts_covariance|ts_arg_|时序|时间序列",
    "cross_section": r"\brank\(|\bzscore\(|normalize\(|scale\(|quantile\(|横截|截面|分位",
    "group": r"\bgroup_\w+|\bSUBINDUSTRY\b|\bCOUNTRY\b|\bINDUSTRY\b|行业|分组|中性化",
    "logic_combination": r"if_else|trade_when|min\(rank|max\(rank|vector_neut|双支|双因子|门控|交互|条件",
    "layer_swap_ablation": r"换层|层序|前置|后置|消融|删算子|替换算子|layer.swap|ablat|single.changed.axis|单轴|控制变量|单变量",
    "skeleton_idea": r"骨架|模板|因子结构|新思路|经济逻辑|经济机制|\bidea\b|skeleton|template",
    "fields_datasets": r"\bdatasets?\b|\bdatafields?\b|字段|数据集|\bcategor(?:y|ies)\b",
    "turnover_decay_margin": r"\b(?:turnover|margin|decay|tvr)\b|换手|衰减|边际收益",
    "fitness_sharpe": r"\b(?:sharpe|fitness|returns)\b|双2|双二|夏普|收益率|适应度",
    "robustness": r"\b(?:2Y|RN|IS_LADDER)\b|分年|近两年|稳健|鲁棒|子池|子区|sub.?universe|weight concentration|权重集中",
    "correlation": r"\b(?:SC|PC)\b|self.?corr|prod.?corr|相关性|互斥|正交|撞车|拥挤",
    "settings": r"max.?trade|truncation|nan.?handling|neutralization|设置层|配置|股票池",
    "failures": r"\b(?:FAIL|failed|unobserved|syntax_error|timeout)\b|失败|无效|反例|崩盘|退化|不适用|超时|429",
    "delivery": r"\b(?:QUICK|FULL|RA|ATOM|PPA)\b|晋级|交付|筛选|候选|额度|提交",
}
TOPIC_RE = {k: re.compile(v, re.I) for k, v in TOPICS.items()}
NUMBER = re.compile(r"(?i)\b(?:sharpe(?:_2y)?|fitness|margin|returns?|turnover|tvr|2y|SC|PC|Sh|Fit|Mgn)\s*[=:：≈为]?\s*\**\s*([-+]?\d+(?:\.\d+)?)(?:\s*(?:->|→)\s*([-+]?\d+(?:\.\d+)?))?")
COMPARISON = re.compile(r"优化|改善|提升|降低|下降|降至|变差|有效|无效|对照|基线|换层|消融|失败|改为|不变|优于|劣于|baseline|better|wors|improv|->|→|FAIL", re.I)
SECRET = re.compile(r"password|credential|auth(?:orization)?[=:]|bearer|api[_-]?key|access[_-]?token|cookie|token[=:]|passwd|密钥|密码|邮箱|\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b|https?://[^/\s:@]+:[^/\s@]+@", re.I)
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
KNOWN_CATEGORY = re.compile(r"(?i)\b(?:fundamental|analyst|news|sentiment|model|other|option|price.volume|pv|risk|earnings|short.interest|ownership|insider|institutional|macro|alternative|technical)\b")


def ro(path: Path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def varint(buf, pos):
    val = shift = 0
    while pos < len(buf) and shift < 70:
        b = buf[pos]
        val |= (b & 127) << shift
        pos += 1
        if b < 128:
            return val, pos
        shift += 7
    raise ValueError("invalid varint")


def blobs(buf):
    """Only length-delimited protobuf fields. No internal metadata is persisted."""
    pos = 0
    while pos < len(buf):
        tag, pos = varint(buf, pos)
        field, wire = tag >> 3, tag & 7
        if field == 0:
            raise ValueError("invalid field")
        if wire == 0:
            _, pos = varint(buf, pos)
        elif wire == 1:
            pos += 8
        elif wire == 5:
            pos += 4
        elif wire == 2:
            size, pos = varint(buf, pos)
            end = pos + size
            if end > len(buf):
                raise ValueError("invalid field length")
            yield field, buf[pos:end]
            pos = end
        else:
            raise ValueError("unsupported wire type")


def pb_messages(payload, step_type):
    # Verified on both Antigravity desktop and current CLI trajectory DB formats.
    roles = {14: ("user", 19, 2), 15: ("assistant", 20, 1), 101: ("inter_agent", 114, 1)}
    if step_type in roles:
        role, outer, inner = roles[step_type]
        for f, b in blobs(payload):
            if f == outer:
                for k, value in blobs(b):
                    if k == inner:
                        yield role, value.decode("utf-8", errors="replace"), "trajectory_message"
    if step_type == 132:
        for f, b in blobs(payload):
            if f == 140:
                for k, value in blobs(b):
                    if k == 2:
                        for n, result in blobs(value):
                            if n == 1:
                                yield "tool", result.decode("utf-8", errors="replace"), "trajectory_tool"


def codex_stream(path):
    if path.suffix != ".zst":
        return path.open("rb")
    import zstandard
    return io.BufferedReader(zstandard.ZstdDecompressor().stream_reader(path.open("rb")))


def codex_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
    return ""


def safe_title(title):
    return "" if SECRET.search(title or "") else (title or "")[:200].replace("\r", " ").replace("\n", " ")


def strip_injected(text):
    if text.lstrip().startswith("# AGENTS.md instructions"):
        end = text.find("</environment_context>")
        if end != -1:
            return text[end + len("</environment_context>"):].strip()
        if "</INSTRUCTIONS>" in text:
            return text.split("</INSTRUCTIONS>", 1)[1].strip()
        return ""
    return re.sub(r"<(environment_context|skills_instructions|permissions instructions)>.*?</\1>", "", text, flags=re.S)


class Audit:
    def __init__(self, repo, scratch, docs, cutoff, exclude):
        self.repo, self.scratch, self.docs, self.cutoff = repo, scratch, docs, cutoff
        self.exclude = exclude
        self.seen = set()
        self.sources = []
        self.topics = Counter()
        self.by_source = Counter()
        self.duplicates = Counter()
        self.excerpt_count = Counter()
        self.locators = (docs / "研究消息索引.jsonl").open("w", encoding="utf-8")
        self.candidates = (scratch / "paired_metric_leads.jsonl").open("w", encoding="utf-8")
        self.known_ids = set()
        export = scratch.parent / "tasks.csv.gz"
        if export.is_file():
            with gzip.open(export, "rt", encoding="utf-8", newline="") as file:
                self.known_ids = {r["alpha_id"] for r in csv.DictReader(file) if r["alpha_id"]}

    def source(self, system, cid, title, source, status):
        obj = {"system": system, "id": cid, "title": safe_title(title), "source": str(source), "status": status,
               "records": 0, "role_records": {}, "research_records": 0, "unique_research_records": 0,
               "duplicates": 0, "parse_errors": 0, "topics": {}}
        self.sources.append(obj)
        return obj

    def record(self, source, role, locator, text, origin):
        if not text or not isinstance(text, str):
            return
        roles = source["role_records"]
        roles[role] = roles.get(role, 0) + 1
        if role == "user":
            text = strip_injected(text)
            if not text:
                return
        # Tool containers often mirror previously recorded file content. Keep the
        # hash and a locator but never persist raw tool/credential-bearing text.
        if role == "tool" and len(text) > 500_000:
            text = text[:250_000] + text[-250_000:]
            origin += "_bounded"
        topics = [k for k, regex in TOPIC_RE.items() if regex.search(text)]
        if not topics:
            return
        if role in {"assistant", "inter_agent", "tool"} and len(topics) < 2:
            return
        source["research_records"] += 1
        norm = re.sub(r"\s+", " ", text).strip()
        fp = hashlib.sha256(norm.encode("utf-8", errors="replace")).hexdigest()
        if (role, fp) in self.seen:
            source["duplicates"] += 1
            self.duplicates[source["system"], role] += 1
            return
        self.seen.add((role, fp))
        source["unique_research_records"] += 1
        regions = sorted(set(REGIONS.findall(text)))
        pools = sorted(set(UNIVERSES.findall(text)))
        cats = sorted({x.lower() for x in KNOWN_CATEGORY.findall(text)})
        self.by_source[source["system"], role] += 1
        for topic in topics:
            self.topics[role, topic] += 1
            source["topics"][topic] = source["topics"].get(topic, 0) + 1
        rec = {"system": source["system"], "id": source["id"], "locator": locator, "role": role,
               "origin": origin, "fingerprint": fp, "chars": len(text), "topics": topics,
               "regions_mentioned": regions, "universes_mentioned": pools, "category_words": cats,
               "has_numeric_metric": bool(NUMBER.search(text))}
        if role in {"assistant", "inter_agent", "artifact"}:
            ids = sorted({x for x in re.findall(r"\b[a-zA-Z0-9]{8}\b", text) if x in self.known_ids})
            if ids:
                rec["remote_alpha_ids_mentioned"] = ids[:128]
                rec["remote_alpha_id_match_count"] = len(ids)
            cases = sorted(set(re.findall(r"\b(?:INEFF|EFF)-\d+\b", text)))
            if cases:
                rec["optimization_case_references"] = cases
        self.locators.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if role not in {"assistant", "inter_agent"} or not COMPARISON.search(text):
            return
        # Restrict excerpts to comparative metric statements, never reasoning or
        # arbitrary transcript dumps. These are leads, not verified outcomes.
        for line in text.splitlines():
            if len(line) > 1400 or len(line) < 12 or SECRET.search(line):
                continue
            metrics = NUMBER.findall(line)
            if not metrics or not COMPARISON.search(line):
                continue
            if len(metrics) < 2 and not any(after for _, after in metrics):
                continue
            if self.excerpt_count[source["id"]] >= 80:
                break
            ids = sorted({x for x in re.findall(r"\b[a-zA-Z0-9]{8}\b", line) if x in self.known_ids})
            if not ids and not regions and not REGIONS.search(line):
                continue
            self.excerpt_count[source["id"]] += 1
            self.candidates.write(json.dumps({**rec, "matched_remote_alpha_ids": ids, "candidate": line[:650]}, ensure_ascii=False) + "\n")

    def codex(self, home):
        base = home / ".codex"
        paths = {}
        for folder in (base / "sessions", base / "archived_sessions"):
            for path in folder.rglob("rollout-*"):
                ids = UUID.findall(path.name)
                if ids:
                    paths[ids[-1]] = path
        with ro(base / "state_5.sqlite") as conn:
            rows = conn.execute("select id,rollout_path,title,created_at,updated_at from threads where lower(cwd) like ? or lower(git_origin_url) like ? order by created_at", ("%worldquant%", "%worldquant%")).fetchall()
        for i, (cid, stated, title, created, updated) in enumerate(rows, 1):
            source = paths.get(cid, Path(stated))
            rec = self.source("Codex", cid, title, source, "unread")
            rec["created_at_utc"] = datetime.fromtimestamp(created, timezone.utc).isoformat()
            rec["updated_at_utc"] = datetime.fromtimestamp(updated, timezone.utc).isoformat()
            if cid in self.exclude or created >= self.cutoff:
                rec["status"] = "excluded_current_audit"
                continue
            if not source.is_file():
                rec["status"] = "missing_rollout"
                continue
            calls = {}
            try:
                with codex_stream(source) as file:
                    for line_no, line in enumerate(file, 1):
                        rec["records"] += 1
                        try:
                            obj = loads(line)
                        except (ValueError, TypeError):
                            rec["parse_errors"] += 1
                            continue
                        if obj.get("type") != "response_item":
                            continue
                        p = obj.get("payload") or {}
                        typ = p.get("type")
                        role = p.get("role")
                        if typ == "message" and role in {"user", "assistant"}:
                            self.record(rec, role, f"jsonl:{line_no}", codex_text(p.get("content")), "conversation_message")
                        elif typ in {"function_call", "custom_tool_call"}:
                            calls[p.get("call_id")] = p.get("name", "unknown")
                        elif typ in {"function_call_output", "custom_tool_call_output"}:
                            tool = calls.get(p.get("call_id"), "unknown")
                            out = p.get("output", "")
                            if isinstance(out, str):
                                self.record(rec, "tool", f"jsonl:{line_no}", out, f"tool:{tool}")
                rec["status"] = "read_zstd" if source.suffix == ".zst" else "read_jsonl"
            except (OSError, ImportError, ValueError) as exc:
                rec["status"] = f"read_failed:{type(exc).__name__}"
            if i % 50 == 0:
                print("Codex", i, len(rows), flush=True)

    def antigravity(self, home):
        base = home / ".gemini"
        with ro(base / "antigravity/conversation_summaries.db") as meta:
            rows = meta.execute("select conversation_id,app_data_dir,title,step_count,last_modified_time from conversation_summaries where lower(workspace_uris) like ? order by last_modified_time", ("%worldquant%",)).fetchall()
            for i, (cid, app, title, declared, modified) in enumerate(rows, 1):
                root = base / app
                db = root / "conversations" / f"{cid}.db"
                pb = db.with_suffix(".pb")
                rec = self.source(app, cid, title, db if db.is_file() else pb, "unread")
                rec["summary_step_count"] = declared
                rec["last_modified"] = modified
                rec["brain_artifacts"] = []
                if db.is_file():
                    try:
                        with ro(db) as conn:
                            all_steps = dict(conn.execute("select step_type,count(*) from steps group by step_type"))
                            rec["records"] = sum(all_steps.values())
                            rec["step_type_counts"] = all_steps
                            for idx, typ, payload in conn.execute("select idx,step_type,step_payload from steps where step_type in (14,15,101,132) order by idx"):
                                if not payload:
                                    continue
                                try:
                                    for role, text, origin in pb_messages(payload, typ):
                                        self.record(rec, role, f"step:{idx}", text, origin)
                                except ValueError:
                                    rec["parse_errors"] += 1
                        rec["status"] = "read_db_selected_message_fields"
                    except sqlite3.Error:
                        rec["status"] = "db_read_failed"
                if not db.is_file() or rec["status"] == "db_read_failed":
                    # Some old .pb containers are opaque. The app's FTS chunks
                    # preserve user/assistant text and exact step-number ranges.
                    for chunk, first, last, user, agent in meta.execute("select chunk_index,chunk_first_step,chunk_last_step,user_body,agent_body from conversations_fts where conversation_id=? order by chunk_index", (cid,)):
                        rec["records"] += 1
                        loc = f"fts:{chunk}:steps:{first}-{last}"
                        self.record(rec, "user", loc, user, "fts_summary_chunk")
                        self.record(rec, "assistant", loc, agent, "fts_summary_chunk")
                    rec["status"] = "fts_fallback_pb_not_decoded" if rec["records"] else "unavailable"
                artifacts = root / "brain" / cid
                if artifacts.is_dir():
                    # Index human-readable artifacts only, as potentially mirrored
                    # project evidence. Avoid hidden system generated files.
                    for path in sorted(artifacts.iterdir()):
                        if path.is_file() and path.suffix.lower() == ".md" and not path.name.startswith("."):
                            rec["brain_artifacts"].append(path.name)
                            try:
                                self.record(rec, "artifact", f"brain/{path.name}", path.read_text(encoding="utf-8"), "brain_artifact_secondary")
                            except (OSError, UnicodeError):
                                rec["parse_errors"] += 1
                if i % 50 == 0:
                    print("Antigravity", i, len(rows), flush=True)

    def finish(self):
        self.locators.close()
        self.candidates.close()
        with (self.docs / "对话来源索引.jsonl").open("w", encoding="utf-8") as file:
            for row in self.sources:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
        status = Counter((x["system"], x["status"]) for x in self.sources)
        summary = {"systems_status": [{"system": k[0], "status": k[1], "count": v} for k, v in sorted(status.items())],
                   "records_by_role": [{"system": k[0], "role": k[1], "count": v} for k, v in sorted(self.by_source.items())],
                   "topic_counts_by_role": [{"role": k[0], "topic": k[1], "count": v} for k, v in sorted(self.topics.items())],
                   "exact_duplicates_by_role": [{"system": k[0], "role": k[1], "count": v} for k, v in sorted(self.duplicates.items())],
                   "parse_errors": sum(x["parse_errors"] for x in self.sources),
                   "candidate_metric_lines": sum(self.excerpt_count.values()),
                   "candidate_line_source_count": len(self.excerpt_count),
                   "note": "Topic hits are text discovery counts, not independent experiments or causal effects."}
        (self.docs / "对话覆盖统计.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--docs", type=Path, required=True)
    parser.add_argument("--cutoff", default="2026-12-18T01:16:00+00:00")
    parser.add_argument("--exclude", nargs="*", default=["01a286b0-2f2a-75e3-858f-3e34e09837d4"])
    args = parser.parse_args()
    args.scratch.mkdir(parents=True, exist_ok=True)
    args.docs.mkdir(parents=True, exist_ok=True)
    audit = Audit(args.repo, args.scratch, args.docs, datetime.fromisoformat(args.cutoff).timestamp(), set(args.exclude))
    audit.codex(Path.home())
    audit.antigravity(Path.home())
    audit.finish()


if __name__ == "__main__":
    main()
