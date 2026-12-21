"""CLI for isolated Route 8 live pilot & continuous daemon."""
from __future__ import annotations

import argparse
from contextlib import closing
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from arc_route8.ledger import initialize, open_ledger, report

from .client import ArcBrainClient
from .daemon import (
    CACHE_FILENAME,
    DEFAULT_EXCLUDE_CATEGORIES,
    DEFAULT_PRIORITY_CATEGORIES,
    DEFAULT_ROUTE8_DAILY_SIM_BUDGET,
    audit_and_repair_field_cache,
    prewarm_field_cache,
    read_control,
    read_heartbeat,
    run_daemon,
    write_control,
)
from .pilot import LIVE_RUNTIME, reconcile_batch, run_pilot
from .proven_anchors import verify_and_build_proven_anchors
from .snapshot_builder import build_snapshot, write_snapshot
from .wds_arc_priors import build_wds_arc_priors, load_wds_arc_priors, write_wds_arc_priors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="cmd", required=True)

    pri = sub.add_parser("export-wds-priors", help="Compile Huazige WebDataScope D1 priors JSON")
    pri.add_argument("--output", type=Path, required=True, help="Output wds_arc_priors.json path")
    pri.add_argument("--wds-dir", type=Path, default=None, help="Optional WebDataScope data dir")

    snap = sub.add_parser("build-snapshot", help="Query BRAIN /data-fields and build validated snapshot.json")
    snap.add_argument("--handoff", type=Path, required=True, help="Path to handoff.json")
    snap.add_argument("--output", type=Path, required=True, help="Output snapshot.json path")
    snap.add_argument("--wds-priors", type=Path, default=None, help="Precomputed wds_arc_priors.json path")
    snap.add_argument("--universe", choices=("SMALL", "MEDIUM", "LARGE"), default="SMALL")
    snap.add_argument("--neutralization", default="STATISTICAL")
    snap.add_argument("--decay", type=int, default=10)
    snap.add_argument("--max-trade", choices=("OFF", "ON"), default="OFF")
    snap.add_argument("--no-wds-neut", action="store_true", help="Keep uniform --neutralization without WDS override")
    snap.add_argument("--day-budget", type=int, default=160)
    snap.add_argument("--capacity", type=int, default=32)
    snap.add_argument("--min-candidates", type=int, default=16)
    snap.add_argument("--max-candidates", type=int, default=24)

    run_p = sub.add_parser("run", help="Run 1-3 sequential Route 8 pilot batches")
    run_p.add_argument("experiment", help="Experiment ledger name (alnum/_/-)")
    run_p.add_argument("--snapshot", type=Path, required=True, help="Validated snapshot.json")
    run_p.add_argument("--batches", type=int, default=2)
    run_p.add_argument("--dispatch-mode", choices=("concurrent", "serial", "array"), default="concurrent")
    run_p.add_argument("--max-concurrency", type=int, default=3)
    run_p.add_argument("--max-child-slots", type=int, default=6)
    run_p.add_argument("--poll-interval", type=float, default=3.0)
    run_p.add_argument("--poll-timeout", type=float, default=2400.0)

    dmn = sub.add_parser("daemon", help="Run isolated continuous Route 8 loop")
    dmn.add_argument("experiment", help="Experiment ledger name (alnum/_/-)")
    dmn.add_argument("--handoff", type=Path, required=True, help="Path to handoff.json")
    dmn.add_argument("--wds-priors", type=Path, default=None, help="Precomputed wds_arc_priors.json path")
    dmn.add_argument("--proven-anchors", type=Path, default=None, help="Precomputed 0-FAIL proven_anchors.json path")
    dmn.add_argument("--prior-experiments", default="", help="Comma-separated prior experiment ledgers to deduplicate against (read-only)")
    dmn.add_argument("--max-anchors-per-batch", type=int, default=3)
    dmn.add_argument("--universe", choices=("SMALL", "MEDIUM", "LARGE"), default="SMALL")
    dmn.add_argument("--universes", default="SMALL,MEDIUM,LARGE", help="Comma-separated overflow universes")
    dmn.add_argument("--fields-per-dataset", type=int, default=12)
    dmn.add_argument("--max-explore-rounds", type=int, default=2)
    dmn.add_argument("--max-pairs-per-dataset", type=int, default=0)
    dmn.add_argument("--max-pair-rounds", type=int, default=2)
    dmn.add_argument("--parents-per-day", type=float, default=800.0)
    dmn.add_argument("--max-concurrency", type=int, default=3)
    dmn.add_argument("--max-child-slots", type=int, default=6)
    dmn.add_argument("--poll-interval", type=float, default=3.0)
    dmn.add_argument("--poll-timeout", type=float, default=2400.0)
    dmn.add_argument("--day-budget", type=int, default=4600)
    dmn.add_argument("--daily-cap", type=int, default=4800)
    dmn.add_argument("--daily-reserve", type=int, default=200)
    dmn.add_argument(
        "--route8-daily-sim-budget",
        type=int,
        default=DEFAULT_ROUTE8_DAILY_SIM_BUDGET,
        help="NY-day child simulation budget for Route 8 before pausing and handing back to Route 7 (0 disables)",
    )
    dmn.add_argument(
        "--exclude-categories",
        default=",".join(DEFAULT_EXCLUDE_CATEGORIES),
        help="Comma-separated dataset categories excluded from Route 8 selection (default: model)",
    )
    dmn.add_argument(
        "--priority-categories",
        default=",".join(DEFAULT_PRIORITY_CATEGORIES),
        help="Comma-separated unlit pyramid priority categories ordered ahead of others",
    )
    dmn.add_argument(
        "--lit-pyramids",
        type=Path,
        default=None,
        help="Optional lit_pyramids.json snapshot to dynamically exclude lit (region, category) pairs",
    )
    dmn.add_argument(
        "--orchestrator-path",
        type=Path,
        default=None,
        help="Optional override path to scripts/ops/route8_route7_orchestrator.py",
    )
    dmn.add_argument("--no-systemd-check", action="store_true", help="Skip systemctl check in non-systemd dev tests")
    dmn.add_argument("--auto-handback-route7", action="store_true", help="When Route 8 candidates are fully exhausted and drained, pause Route 8 and start Route 7")
    dmn.add_argument("--max-cycles", type=int, default=None, help="Optional loop limit for testing")

    pw = sub.add_parser("prewarm-cache", help="Prewarm verified multi-region WDS field cache across universes")
    pw.add_argument("--wds-priors", type=Path, required=True, help="Precomputed wds_arc_priors.json path")
    pw.add_argument("--universes", default="SMALL,MEDIUM", help="Comma-separated universes to scan")
    pw.add_argument("--fields-per-dataset", type=int, default=12)
    pw.add_argument("--max-explore-rounds", type=int, default=5)
    pw.add_argument("--max-pairs-per-dataset", type=int, default=8)
    pw.add_argument("--max-pair-rounds", type=int, default=2)
    pw.add_argument("--parents-per-day", type=float, default=800.0)
    pw.add_argument("--max-datasets", type=int, default=None)
    pw.add_argument("--output", type=Path, default=None, help="Output cache JSON path")
    pw.add_argument("--meta", type=Path, default=None, help="Checkpoint meta JSON path")

    anc = sub.add_parser("build-proven-anchors", help="Extract & verify 0-FAIL GLB/USA/ASI/EUR anchors from Route 7 DB")
    anc.add_argument("--source-db", type=Path, required=True, help="Read-only path to Route 7 SQLite DB")
    anc.add_argument("--audit-json", type=Path, default=None, help="Optional IS audit JSON snapshot")
    anc.add_argument("--output", type=Path, required=True, help="Output proven_anchors.json path")
    anc.add_argument("--max-per-region", type=int, default=18)
    anc.add_argument("--min-per-region", type=int, default=5)
    anc.add_argument("--max-fields", type=int, default=3)

    ctl = sub.add_parser("daemon-ctl", help="Pause, resume, or inspect continuous Route 8 daemon")
    ctl.add_argument("action", choices=("pause", "resume", "status"))
    ctl.add_argument("--reason", default="", help="Optional reason stored in daemon_control.json")

    stat = sub.add_parser("status", help="Inspect current experiment ledger report")
    stat.add_argument("experiment", help="Experiment ledger name")

    rec = sub.add_parser("reconcile", help="Run the single allowed read-only reconciliation on an UNCERTAIN batch")
    rec.add_argument("experiment", help="Experiment ledger name")
    rec.add_argument("--batch", type=int, default=None, help="Optional batch id (defaults to latest)")
    rec.add_argument("--fetch", action="store_true", help="Refresh accepted receipts by read-only GET before attempting reconciliation")

    aud = sub.add_parser("audit-field-cache", help="Re-verify every cached field in daemon_field_cache.json for missing regions")
    aud.add_argument("--cache", type=Path, default=None, help="Path to daemon_field_cache.json")

    args = parser.parse_args(argv)
    if args.cmd == "export-wds-priors":
        priors = build_wds_arc_priors(args.wds_dir)
        write_wds_arc_priors(priors, args.output)
        print(json.dumps({
            "output": str(args.output),
            "ranked_dataset_count": len(priors["ranked_datasets"]),
            "top_10_datasets": priors["ranked_datasets"][:10],
            "field_prior_count": len(priors["field_priors"]),
        }, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "build-snapshot":
        handoff = json.loads(args.handoff.read_text(encoding="utf-8"))
        wds_priors = load_wds_arc_priors(args.wds_priors)
        client = ArcBrainClient()
        snapshot = build_snapshot(
            client,
            handoff,
            day_budget=args.day_budget,
            capacity=args.capacity,
            wds_priors=wds_priors,
            universe=args.universe,
            neutralization=args.neutralization,
            decay=args.decay,
            max_trade=args.max_trade,
            use_wds_neut=not args.no_wds_neut,
            min_candidates=args.min_candidates,
            max_candidates=args.max_candidates,
        )
        write_snapshot(snapshot, args.output)
        print(json.dumps({
            "output": str(args.output),
            "ny_day": snapshot["ny_day"],
            "activity_count": snapshot["activity_count"],
            "remaining": snapshot["remaining"],
            "candidate_count": len(snapshot["candidates"]),
            "datasets": [c["seed"] for c in snapshot["candidates"]],
        }, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "run":
        client = ArcBrainClient()
        summary = run_pilot(
            args.experiment,
            args.snapshot,
            client,
            batches=args.batches,
            dispatch_mode=args.dispatch_mode,
            max_concurrency=args.max_concurrency,
            max_child_slots=args.max_child_slots,
            poll_interval_sec=args.poll_interval,
            poll_timeout_sec=args.poll_timeout,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "build-proven-anchors":
        client = ArcBrainClient()
        summary = verify_and_build_proven_anchors(
            client,
            args.source_db,
            output_path=args.output,
            audit_json_path=args.audit_json,
            max_per_region=args.max_per_region,
            min_per_region=args.min_per_region,
            max_fields=args.max_fields,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "daemon":
        handoff = json.loads(args.handoff.read_text(encoding="utf-8"))
        client = ArcBrainClient()
        summary = run_daemon(
            args.experiment,
            handoff,
            client,
            wds_priors_path=args.wds_priors,
            proven_anchors_path=args.proven_anchors,
            prior_experiments=args.prior_experiments,
            max_anchors_per_batch=args.max_anchors_per_batch,
            universe=args.universe,
            universes=args.universes,
            fields_per_dataset=args.fields_per_dataset,
            max_explore_rounds=args.max_explore_rounds,
            max_pairs_per_dataset=args.max_pairs_per_dataset,
            max_pair_rounds=args.max_pair_rounds,
            parents_per_day=args.parents_per_day,
            max_concurrency=args.max_concurrency,
            max_child_slots=args.max_child_slots,
            poll_interval_sec=args.poll_interval,
            poll_timeout_sec=args.poll_timeout,
            day_budget=args.day_budget,
            daily_cap=args.daily_cap,
            daily_reserve=args.daily_reserve,
            route8_daily_sim_budget=args.route8_daily_sim_budget,
            exclude_categories=args.exclude_categories,
            priority_categories=args.priority_categories,
            lit_pyramids_path=args.lit_pyramids,
            orchestrator_path=args.orchestrator_path,
            check_systemd=not args.no_systemd_check,
            auto_handback_route7=bool(args.auto_handback_route7),
            max_cycles=args.max_cycles,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "prewarm-cache":
        wds_priors = load_wds_arc_priors(args.wds_priors)
        client = ArcBrainClient()
        summary = prewarm_field_cache(
            client,
            wds_priors,
            universes=args.universes,
            fields_per_dataset=args.fields_per_dataset,
            max_explore_rounds=args.max_explore_rounds,
            max_pairs_per_dataset=args.max_pairs_per_dataset,
            max_pair_rounds=args.max_pair_rounds,
            parents_per_day=args.parents_per_day,
            cache_path=args.output,
            meta_path=args.meta,
            max_datasets=args.max_datasets,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "daemon-ctl":
        if args.action == "pause":
            print(json.dumps(write_control(paused=True, reason=args.reason), ensure_ascii=False, indent=2))
        elif args.action == "resume":
            print(json.dumps(write_control(paused=False, reason=args.reason), ensure_ascii=False, indent=2))
        else:
            print(json.dumps({
                "control": read_control(),
                "heartbeat": read_heartbeat(),
            }, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "status":
        with closing(open_ledger(args.experiment)) as db:
            initialize(db)
            print(json.dumps(report(db), ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "reconcile":
        client = ArcBrainClient() if args.fetch else None
        summary = reconcile_batch(
            args.experiment,
            batch_id=args.batch,
            client=client,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "audit-field-cache":
        client = ArcBrainClient()
        cache_path = args.cache or (LIVE_RUNTIME / CACHE_FILENAME)
        summary = audit_and_repair_field_cache(client, cache_path)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
