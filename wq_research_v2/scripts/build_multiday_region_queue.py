#!/usr/bin/env python3
"""Register D1 metadata and refill an existing JobOS ledger without calling BRAIN."""
from __future__ import annotations

import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

V2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V2 / "src"))

from wq_research_v2.config_loader import LEDGER_DB_PATH
from wq_research_v2.alpha_screen_store import read_database
from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.multiday_queue import DEFAULT_REGION_ORDER, REGION_UNIVERSES, _write_json, load_field_metadata, refill_queue
from wq_research_v2.runtime_control import RuntimeControl


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=V2.parent / "data" / "job_os")
    parser.add_argument("--ledger", type=Path, default=LEDGER_DB_PATH)
    parser.add_argument("--target-days", type=float, default=9.0)
    parser.add_argument("--low-waterline-days", type=float, default=3.0)
    parser.add_argument("--max-runway-days", type=float, default=10.0)
    parser.add_argument("--import-metadata", type=Path, help="JSON field array saved from the D1 field API")
    parser.add_argument("--import-ledger-metadata", type=Path, help="SQLite snapshot with verified live field profiles")
    parser.add_argument("--metadata-region", choices=DEFAULT_REGION_ORDER)
    parser.add_argument("--metadata-source", help="Source and observation date for the imported D1 field array")
    args = parser.parse_args(argv)
    if args.import_metadata and args.import_ledger_metadata:
        parser.error("Use only one metadata source per command")
    if args.import_ledger_metadata:
        counts = {}
        with closing(read_database(args.import_ledger_metadata)) as db:
            for region in (args.metadata_region,) if args.metadata_region else DEFAULT_REGION_ORDER:
                universe = REGION_UNIVERSES[region]
                rows = [{"id": row[0], "dataset_id": row[1], "category_id": row[2], "type": row[3],
                         "coverage": row[4], "dateCoverage": row[5], "alphaCount": row[6], "verified_at": row[7]}
                        for row in db.execute("""
                            SELECT field_id,dataset_id,pyramid_category,field_type,live_coverage,live_date_coverage,
                                   live_alpha_count,verified_at_utc FROM field_profiles
                            WHERE region=? AND universe=? AND delay=1 AND pyramid_category<>'' AND verified_at_utc<>''
                              AND is_fake_single_vector=0 AND live_coverage IS NOT NULL AND live_date_coverage IS NOT NULL
                        """, (region, universe))]
                counts[region] = len(rows)
                if rows:
                    path = args.root / "metadata" / f"{region}.json"
                    previous = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"fields": [], "source": ""}
                    metadata = {row["id"]: row for row in rows}
                    metadata.update((row["id"], row) for row in previous["fields"])
                    source = f"{args.import_ledger_metadata.name}: verified live field_profiles; {previous['source']}".rstrip("; ")
                    _write_json(path, {"region": region, "universe": universe, "delay": 1,
                                       "source": source, "fields": list(metadata.values())})
        print(json.dumps({"verified_ledger_metadata_fields": counts}))
        return int(not any(counts.values()))
    if args.import_metadata:
        if not args.metadata_region or not args.metadata_source:
            parser.error("--import-metadata requires --metadata-region and --metadata-source")
        region = args.metadata_region
        rows = json.loads(args.import_metadata.read_text(encoding="utf-8"))
        if not isinstance(rows, list) or not rows:
            parser.error("--import-metadata must contain a nonempty field array")
        _write_json(args.root / "metadata" / f"{region}.json", {"region": region, "universe": REGION_UNIVERSES[region],
                    "delay": 1, "source": args.metadata_source, "fields": rows})
        metadata = load_field_metadata(args.root, region, REGION_UNIVERSES[region])
        print(json.dumps({"region": region, "metadata_fields": len(metadata)}))
        return int(not metadata)

    budget = RuntimeControl(args.root / "runtime_control.json").load().budget
    with closing(LedgerStore(args.ledger)) as ledger:
        manager = JobOSManager(args.ledger)
        status = refill_queue(manager, args.root, DEFAULT_REGION_ORDER, ledger, budget.daily_hard_cap,
                              target_days=args.target_days, low_waterline_days=args.low_waterline_days,
                              max_runway_days=args.max_runway_days)
    print(json.dumps(status, ensure_ascii=False, indent=2))
    return 0 if status["queued"] or not status["blocked"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
