"""Read local JSON events. This entry point has no live mode."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from .ledger import initialize, open_ledger, replay, report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("experiment", help="local ARC run name, not a path")
    parser.add_argument("events", type=Path, nargs="?", help="JSON event array; omit to inspect state")
    args = parser.parse_args()
    try:
        events = []
        if args.events:
            if args.events.suffix != ".json":
                raise ValueError("expected a JSON event file")
            events = json.loads(args.events.read_text(encoding="utf-8-sig"))
            if not isinstance(events, list) or not events:
                raise ValueError("expected a nonempty event array")
        with closing(open_ledger(args.experiment)) as db:
            initialize(db)
            status = report(db)
            for event in events:
                status = replay(db, event)
            print(json.dumps(status, ensure_ascii=False, indent=2))
    except (KeyError, TypeError, ValueError, sqlite3.Error, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
