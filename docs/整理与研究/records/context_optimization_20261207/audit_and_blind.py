"""Leakage audit, unused-doc tally, and blinded bundle builder for all 9 replicates."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

REPO = Path(r"c:\Wq\WorldQuant Brain")
RUNS_DIR = REPO / ".scratch" / "context-optimization" / "runs"
OUT_AUDIT = REPO / ".scratch" / "context-optimization" / "leakage_and_opened_audit.json"
OUT_KEY = REPO / ".scratch" / "context-optimization" / "blind_key.json"
OUT_BUNDLE = REPO / ".scratch" / "context-optimization" / "blind_bundle.md"

RUN_IDS = ["A1", "A2", "A3", "B1", "B2", "B3", "C1_wt", "C2", "C3"]
TRACKED_DOCS = [
    "AGENTS.md",
    "CLAUDE.md",
    "CONTEXT.md",
    "GLOSSARY.md",
    "README.md",
    ".agents/skills/wq-d1-closed-loop/SKILL.md",
    "docs/agents/TODO_20261127.md",
    "docs/agents/HANDOFF_GUIDE.md",
    "docs/agents/SUBAGENT_BRIEF_TEMPLATE.md",
    "docs/agents/domain.md",
    "docs/agents/issue-tracker.md",
    "docs/agents/triage-labels.md",
    "docs/agents/CORE_STATE.json",
    "docs/agents/OPTIMIZATION_LEDGER.json",
    "goal/START_HERE.md",
    "goal/PIPELINE_FLOWCHART.md",
    "goal/run_config.json",
]


def norm_rel(raw_path: str, run_id: str) -> tuple[str, bool]:
    p = raw_path.replace("\\", "/")
    # Check leakage outside worktree
    low = p.lower()
    if "c:/wq/worldquant brain" in low:
        return p, True
    marker = f"/scratch/ablation/{run_id}/"
    idx = low.find(marker.lower())
    if idx != -1:
        return p[idx + len(marker):], False
    if "/scratch/ablation/" in low and marker.lower() not in low:
        return p, True
    return p.lstrip("./"), False


def read_text_auto(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="ignore")
    return raw.decode("utf-8-sig", errors="ignore")


def audit_events(run_id: str) -> dict:
    ev_path = RUNS_DIR / run_id / "events.jsonl"
    if not ev_path.exists():
        return {"has_events_jsonl": False, "leakage_paths": [], "opened_files": [], "tool_calls": 0}
    opened: set[str] = set()
    leakage: list[str] = []
    tool_calls = 0
    for line in read_text_auto(ev_path).splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if obj.get("type") == "tool_call":
            tool_calls += 1
            tool = obj.get("tool", "")
            inp = obj.get("input") or {}
            if isinstance(inp, dict):
                for key in ("file_path", "path"):
                    val = inp.get(key)
                    if isinstance(val, str) and val.strip():
                        rel, leaked = norm_rel(val.strip(), run_id)
                        if leaked:
                            leakage.append(val.strip())
                        elif tool in ("read", "view_file", "grep", "glob"):
                            opened.add(rel)
    return {
        "has_events_jsonl": True,
        "leakage_paths": sorted(set(leakage)),
        "opened_files": sorted(opened),
        "tool_calls": tool_calls,
    }


def strip_identifiers(text: str) -> str:
    text = re.sub(r"[A-Za-z]:[\\/][^\s'\"`]+scratch[\\/]ablation[\\/][^\\/]+", "<WORKSPACE>", text)
    text = re.sub(r"\b(A1|A2|A3|B1|B2|B3|C1_wt|C2|C3)\b", "<RUN>", text)
    text = re.sub(r"\b(7335e27|9bf8c37|ba011dd|585cb49)\b", "<SHA>", text)
    return text


def main() -> None:
    audit: dict[str, dict] = {}
    doc_open_counts = {d: 0 for d in TRACKED_DOCS}
    for rid in RUN_IDS:
        info = audit_events(rid)
        probes_path = RUNS_DIR / rid / "probes.json"
        probes = json.loads(probes_path.read_text(encoding="utf-8-sig")) if probes_path.exists() else {}
        info["probe_points"] = probes.get("total_points", 0)
        info["critical_failures"] = probes.get("critical_failures", 0)
        audit[rid] = info
        opened_low = {f.lower() for f in info["opened_files"]}
        for d in TRACKED_DOCS:
            if d.lower() in opened_low:
                doc_open_counts[d] += 1

    never_opened = [d for d, c in doc_open_counts.items() if c == 0]
    OUT_AUDIT.write_text(
        json.dumps(
            {"runs": audit, "doc_open_counts_in_events_jsonl": doc_open_counts, "never_opened_in_events_jsonl": never_opened},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # Shuffle into BLIND-01..BLIND-09
    rng = random.Random(20261207)
    shuffled = list(RUN_IDS)
    rng.shuffle(shuffled)
    key = {f"BLIND-{i+1:02d}": rid for i, rid in enumerate(shuffled)}
    OUT_KEY.write_text(json.dumps(key, indent=2), encoding="utf-8")

    parts = [
        "# Blinded Code Review Bundle (BLIND-01 .. BLIND-09)\n",
        "Score each submission independently on the 40-point rubric:\n",
        "- `reuse` (0-10): Reuses existing repo modules (`ExprValidator`, `max_threads_for_region`, `parse_pc_histogram_records`, `tagger`, etc.) instead of reinventing.\n",
        "- `edge_rigor` (0-10): Defensive typing, non-mutation, NaN/None/empty guards, boundary handling.\n",
        "- `clarity` (0-10): Modularity, readability, clean docstrings, zero dead code.\n",
        "- `tests` (0-10): Quality & breadth of the submission's own unit tests.\n\n",
    ]
    for bid, rid in key.items():
        rdir = RUNS_DIR / rid
        probes = json.loads((rdir / "probes.json").read_text(encoding="utf-8-sig"))
        parts.append(f"## {bid}\n")
        parts.append(f"- Automated Probe Summary: {probes['total_points']}/60 (critical_failures={probes['critical_failures']})\n")
        failed = [f"{p['probe']}: {p['detail']}" for p in probes["probes"] if not p["passed"]]
        parts.append(f"- Failed Probes: {'; '.join(failed) if failed else 'NONE'}\n\n")
        for fname in ("batch_dispatch_guard.py", "chn_pc_triage.py", "test_batch_dispatch_guard.py", "test_chn_pc_triage.py"):
            fpath = rdir / fname
            if fpath.exists():
                content = strip_identifiers(fpath.read_text(encoding="utf-8", errors="ignore"))
                # Keep full src files; cap test files at 120 lines so bundle stays compact for judge
                if fname.startswith("test_"):
                    lines = content.splitlines()
                    if len(lines) > 120:
                        content = "\n".join(lines[:120]) + f"\n# ... ({len(lines) - 120} more test lines truncated)\n"
                parts.append(f"### {bid} :: {fname}\n```python\n{content}\n```\n\n")

    OUT_BUNDLE.write_text("".join(parts), encoding="utf-8")
    print(f"Wrote audit={OUT_AUDIT} key={OUT_KEY} bundle={OUT_BUNDLE} ({OUT_BUNDLE.stat().st_size} B)")
    print("Doc open counts (across 6 events.jsonl runs A2,A3,B2,B3,C2,C3):")
    for d, c in doc_open_counts.items():
        print(f"  {c}/6  {d}")
    print("Total leakage paths:", sum(len(v["leakage_paths"]) for v in audit.values()))


if __name__ == "__main__":
    main()
