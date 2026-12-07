"""CLI for consistent snapshots, inventory scans, and simple inspection exports."""

import argparse
import csv
import hashlib
import json
import os
import sqlite3
import time
from contextlib import ExitStack, closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from wq_research_v2.alpha_screen_evidence import EVIDENCE_TTL_MINUTES, ScreenEvidence
from wq_research_v2.alpha_screen_store import ScreenStore, STAGES, read_database, read_json
from wq_research_v2.alpha_screening import BatchScreen
from wq_research_v2.auth_session import BrainAuthSession
from wq_research_v2.config_loader import LEDGER_DB_PATH, SC_CACHE_DB_PATH
from wq_research_v2.sc_local import LocalSCEngine
from wq_research_v2.runtime_control import DEFAULT_CONTROL_PATH, PLATFORM_LOCK_FILENAME, exclusive_platform_worker

REGIONS_IN_THEME = {"USA", "EUR", "ASI", "GLB", "CHN", "GBR", "DEU", "AMR", "JPN", "KOR", "HKG", "TWN", "IND"}
POLL_SECONDS = 600
IS_WINDOWS = os.name == "nt"
NEXT_STEPS = {
    "ready": "Review current BRAIN checks and submit manually",
    "pc-rescue": "Use the PC histogram to choose one PC-reduction trial",
    "sc-failed": "Inspect the closest OS peer and reconsider the signal source",
    "cluster-reserve": "Keep as a backup or test a different signal family",
    "ra-optimize": "Fix the recorded blocking check before recalculating correlation",
    "pending": "Check the missing evidence or run the same settings in FULL",
    "excluded": "Keep the exclusion reason for reference",
}


def add_parser(sub) -> None:
    parser = sub.add_parser("alpha-screen", help="Screen D1 inventory with separate RA, ATOM, PPA and tag ledgers")
    add_actions(parser)


def add_actions(parser: argparse.ArgumentParser) -> None:
    actions = parser.add_subparsers(dest="screen_action", required=True)
    for name in ("scan", "serve", "status", "export"):
        action = actions.add_parser(name)
        action.add_argument("--db", type=Path, default=LEDGER_DB_PATH, help="SQLite destination for screening tables")
        if name in {"scan", "serve"}:
            action.add_argument("--ledger", type=Path, default=LEDGER_DB_PATH, help="Main ledger input or a consistent snapshot")
            action.add_argument("--archive", type=Path, help="Historical BRAIN mirror input or its snapshot")
            action.add_argument("--themes", type=Path, help="Dated official theme and account quota observations in JSON")
            action.add_argument("--sc-cache", type=Path, default=SC_CACHE_DB_PATH)
            action.add_argument("--live", action="store_true", help="Reconcile eligible candidates against the current platform")
            action.add_argument("--apply-tags", action="store_true", help="Persist verified project tags and aliases. Requires --live.")
        if name == "scan":
            action.add_argument("--max-live", type=int, default=0, help="Optional cap on uncached detail fetches for a one-off scan")
        if name == "serve":
            action.add_argument("--poll-seconds", type=int, default=POLL_SECONDS, help="Seconds to wait for new work after draining the queue")
        if name == "export":
            action.add_argument("--out", type=Path, required=True)
            action.add_argument("--group", choices=("all", "ready", "ra-optimize", "sc-failed", "pc-rescue", "cluster-reserve", "atom", "ppa", "pending", "excluded"), default="all")
    snapshot = actions.add_parser("snapshot")
    snapshot.add_argument("--source", type=Path, required=True)
    snapshot.add_argument("--out", type=Path, required=True)


def load_themes(path: Path | None) -> dict:
    if path is None:
        return {"themes": [], "pure_quota": {}}
    payload = json.loads(path.read_text(encoding="utf-8"))
    themes = []
    for theme in payload.get("themes", []):
        start, end = (parse_timestamp(theme[key]) for key in ("starts_at", "ends_at"))
        regions = theme["regions"]
        universes = theme.get("universes", [])
        if theme.get("delay") != 1 or not theme["id"] or not theme.get("source") or not regions or not set(regions) <= REGIONS_IN_THEME or start >= end:
            raise ValueError(f"Invalid or unverified D1 theme: {theme.get('id')}")
        themes.append({**theme, "starts_at": start, "ends_at": end, "universes": universes})
    quota = {}
    for region, entry in payload.get("pure_quota", {}).items():
        remaining = entry["remaining"]
        if type(remaining) is not int or remaining < 0 or not entry.get("source") or region not in REGIONS_IN_THEME:
            raise ValueError(f"Invalid or unverified Power Pool quota: {region}")
        quota[region] = {**entry, "observed_at": parse_timestamp(entry["observed_at"])}
    return {"themes": themes, "pure_quota": quota}


def parse_timestamp(value: str) -> datetime:
    timestamp = datetime.fromisoformat(value)
    if timestamp.tzinfo is None:
        raise ValueError("Theme and quota timestamps must include their time zone")
    return timestamp


def snapshot_db(source: Path, output: Path) -> dict:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb"):
        pass
    with closing(read_database(source)) as origin, closing(sqlite3.connect(output)) as dest:
        origin.backup(dest, pages=256, sleep=0.05)
        integrity = dest.execute("PRAGMA quick_check").fetchone()[0]
        violations = dest.execute("SELECT count(*) FROM pragma_foreign_key_check").fetchone()[0]
        tables = {row[0] for row in dest.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        counts = {table: dest.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in {"sim_tasks", "alphas"} & tables}
    with output.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    return {"source": str(source), "snapshot": str(output), "quick_check": integrity,
            "foreign_key_violations": violations, "counts": counts, "sha256": digest}


def screen_command(args) -> int:
    action = args.screen_action
    if action == "snapshot":
        snapshot = snapshot_db(args.source, args.out)
        print(json.dumps(snapshot, ensure_ascii=False, indent=2))
        return int(snapshot["quick_check"] != "ok" or snapshot["foreign_key_violations"] != 0)
    if action in {"status", "export"}:
        with closing(ScreenStore(args.db, read_only=True)) as store:
            store.db.execute("BEGIN")
            if action == "status":
                print(json.dumps(store.status(), ensure_ascii=False, indent=2))
            else:
                if args.out.suffix.lower() != ".csv":
                    raise SystemExit("Screening export requires a .csv output path")
                if args.out.resolve() == args.db.resolve() or (args.out.exists() and args.out.samefile(args.db)):
                    raise SystemExit("CSV output must not overwrite the SQLite database")
                print(json.dumps({"rows": export_csv(store, args.out, args.group), "path": str(args.out)}, ensure_ascii=False))
        return 0
    if args.apply_tags and not args.live:
        raise SystemExit("--apply-tags requires --live")
    if args.live and IS_WINDOWS:
        raise SystemExit("Run live screening on Guangzhou under the JobOS worker lock")
    max_live = args.max_live if action == "scan" else 0
    if max_live < 0:
        raise SystemExit("--max-live cannot be negative")
    if action == "serve" and args.poll_seconds < 1:
        raise SystemExit("--poll-seconds must be positive")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    sources = {"ledger": args.ledger}
    if args.archive:
        sources["archive"] = args.archive
    with ExitStack() as stack:
        if args.live:
            stack.enter_context(exclusive_platform_worker(DEFAULT_CONTROL_PATH.parent / PLATFORM_LOCK_FILENAME))
        store = stack.enter_context(closing(ScreenStore(args.db)))
        client = stack.enter_context(closing(BrainAuthSession())) if args.live else None
        cache = stack.enter_context(closing(LocalSCEngine(args.sc_cache))) if client else None
        evidence = ScreenEvidence(store, client, cache) if client else None
        next_heartbeat = time.monotonic() + POLL_SECONDS

        def log_progress() -> None:
            nonlocal next_heartbeat
            now = time.monotonic()
            if now >= next_heartbeat:
                status = store.status()
                status["activity"] = "WORKING"
                print(json.dumps(status, ensure_ascii=False, indent=2), flush=True)
                next_heartbeat = now + POLL_SECONDS

        while True:
            themes = load_themes(args.themes)
            options = {"sources": {name: str(path.resolve()) for name, path in sources.items()},
                       "live": args.live, "apply_tags": args.apply_tags, "themes": themes}
            if evidence:
                evidence.detail_reads = 0
            scan = BatchScreen(store, evidence, themes, max_live)
            scan.scan(sources, options, apply_tags=args.apply_tags, on_progress=log_progress if action == "serve" else None)
            status = store.status()
            if action == "serve":
                status["activity"] = "WAITING_FOR_NEW_FACTORS"
                status["poll_seconds"] = args.poll_seconds
                status["next_poll_at_utc"] = (datetime.now(timezone.utc) + timedelta(seconds=args.poll_seconds)).isoformat()
                if evidence:
                    status["platform_cooldown_seconds"] = round(max(0.0, evidence.paused_until - time.monotonic()), 1)
            print(json.dumps(status, ensure_ascii=False, indent=2), flush=True)
            if action == "scan":
                return 0 if status["run"]["phase"] == "DONE" else 3
            time.sleep(args.poll_seconds)


def export_csv(store: ScreenStore, output: Path, group: str) -> int:
    run = store.status()["run"]
    if not run:
        raise ValueError("No screening run to export")
    fields = ["alpha_id", "url", "region", "universe", "mode_status", "list", "reason", "blocking_checks", "next_step", "sharpe", "fitness",
              "margin_bp", "sc", "pc", "ppac", "winner", "theme_ids", "tag_sync", "source", "source_key", "decision_shanghai"]
    fields += [stage for stage in STAGES if stage != "tag_sync"]
    written = 0
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=EVIDENCE_TTL_MINUTES)).isoformat()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for candidate in store.db.execute("SELECT * FROM screen_candidates WHERE run_id=? ORDER BY alpha_id", (run["run_id"],)):
            alpha_id = candidate["alpha_id"]
            meta = read_json(candidate["payload_json"], {})
            stages = {stage: row for stage in STAGES if (row := store.latest(stage, alpha_id)) and row["checked_run_id"] == run["run_id"]}
            verdicts = {stage: row["state"] for stage, row in stages.items()}
            ra = verdicts.get("ra_final")
            disposition = candidate["disposition"]
            groups = set()
            raw = {stage: read_json(row["evidence_json"], {}) for stage, row in stages.items()}
            if "READY" in {ra, verdicts.get("atom"), verdicts.get("ppa")}:
                read_at = dict(store.db.execute("SELECT endpoint,observed_at_utc FROM screen_reads WHERE alpha_id=? AND state='OK'", (alpha_id,)))
                recent = {name for name, timestamp in read_at.items() if timestamp >= cutoff}
                ra_ready = "READY" in {ra, verdicts.get("atom")} and {"pc", "check", "detail"} <= recent and (
                    raw.get("ra_sc", {}).get("pool_verified_at", "") >= cutoff
                )
                ppa_ready = verdicts.get("ppa") == "READY" and {"ppac", "check", "detail"} <= recent
                groups.add("ready" if (ra_ready or ppa_ready) and verdicts.get("tag_sync") != "SKIPPED" else "pending")
            if ra in {"OPTIMIZE_HARD", "FINAL_BLOCKED"}:
                groups.add("ra-optimize")
            groups.update(label for state, label in {"SC_FAILED": "sc-failed", "PC_RESCUE": "pc-rescue", "CLUSTER_RESERVE": "cluster-reserve"}.items() if ra == state)
            if verdicts.get("atom") not in {None, "STRUCTURE_FAILED"}:
                groups.add("atom")
            if verdicts.get("ppa") not in {None, "STRUCTURE_FAILED"}:
                groups.add("ppa")
            if disposition.startswith("PENDING") or disposition == "QUICK" or any(state.startswith("PENDING") for state in verdicts.values()):
                groups.add("pending")
            if disposition.startswith(("ALREADY", "EXCLUDED", "OUTSIDE")) or ra == "FINAL_BLOCKED":
                groups.add("excluded")
            if group != "all" and group not in groups:
                continue
            final = raw.get("ra_final", {})
            ppa = raw.get("ppa", {})
            checks = raw.get("ra_hard", {}).get("failures", [])
            next_step = next((NEXT_STEPS[label] for label in NEXT_STEPS
                              if label in groups), "Inspect ATOM/PPA evidence")
            margin = meta["is"].get("margin")
            timestamps = [row["decided_at_utc"] for row in stages.values()] or [candidate["observed_at_utc"]]
            date = datetime.fromisoformat(max(timestamps)).astimezone(ZoneInfo("Asia/Shanghai"))
            writer.writerow({"alpha_id": alpha_id, "url": f"https://platform.worldquantbrain.com/alpha/{alpha_id}",
                "region": meta["settings"].get("region"), "universe": meta["settings"].get("universe"),
                "mode_status": disposition, "list": ", ".join(sorted(groups)),
                "reason": " / ".join(dict.fromkeys(row["reason"] for row in stages.values())) or ", ".join(meta["errors"]) or disposition,
                "blocking_checks": " / ".join(f"{check['name']} {check.get('value', '?')} / {check.get('limit', '?')}" for check in checks),
                "next_step": next_step,
                "sharpe": meta["is"].get("sharpe"), "fitness": meta["is"].get("fitness"),
                "margin_bp": margin * 10000 if margin is not None else None,
                "sc": final.get("sc"), "pc": final.get("pc"), "ppac": ppa.get("ppac", {}).get("value"), "winner": final.get("winner"),
                "theme_ids": ", ".join(ppa.get("theme_ids", [])),
                "source": meta["source"], "source_key": meta["source_key"], "decision_shanghai": date.isoformat(),
                **verdicts})
            written += 1
        if group in {"all", "pending", "excluded"}:
            for row in store.db.execute("""SELECT source,source_key,disposition FROM screen_inputs
                                          WHERE seen_run_id=? AND alpha_id IS NULL ORDER BY source,source_key""", (run["run_id"],)):
                classification = "excluded" if row["disposition"] in {"DEDUP_SKIPPED", "BLACKLIST_SKIPPED", "SYNTAX_ERROR"} else "pending"
                if group in {"all", classification}:
                    writer.writerow({"source": row["source"], "source_key": row["source_key"],
                                     "mode_status": row["disposition"], "list": classification, "reason": "No attributable Alpha ID"})
                    written += 1
    return written


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="alpha-screen")
    add_actions(parser)
    raise SystemExit(screen_command(parser.parse_args()))
