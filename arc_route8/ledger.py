"""Offline replay ledger. One database per named experiment, no live transport."""
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from zoneinfo import ZoneInfo

from .handoff import Handoff
from .planning import POOLS, SIZES, candidates, select_batch
from .screening import Child, screen

REGION_MISMATCH_SKIPPED = "REGION_MISMATCH_SKIPPED"
ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "runtime"


def open_ledger(name: str) -> sqlite3.Connection:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name):
        raise ValueError("expected a local experiment name, not a path")
    folder = RUNTIME.resolve()
    path = folder / f"{name}.sqlite3"
    if folder != ROOT / "runtime" or path.resolve() != path:
        raise ValueError("runtime must be local to ARC")
    folder.mkdir(exist_ok=True)
    return sqlite3.connect(path)


def initialize(db):
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS batches(
          id INTEGER PRIMARY KEY, state TEXT NOT NULL, size INTEGER NOT NULL,
          day TEXT NOT NULL, started TEXT NOT NULL, progress TEXT NOT NULL,
          location TEXT, reserved INTEGER NOT NULL, actual INTEGER,
          stalled INTEGER NOT NULL DEFAULT 0, reconciled INTEGER NOT NULL DEFAULT 0);
        CREATE UNIQUE INDEX IF NOT EXISTS one_slot ON batches((1))
          WHERE state NOT IN ('COMPLETED_FULL','REJECTED');
        CREATE TABLE IF NOT EXISTS parents(
          batch INTEGER, position INTEGER, seed TEXT, fingerprint TEXT, candidate TEXT,
          simulation TEXT UNIQUE, parent TEXT UNIQUE, verdict TEXT, receipt TEXT,
          PRIMARY KEY(batch,fingerprint));
        CREATE TABLE IF NOT EXISTS events(
          batch INTEGER, at TEXT, event TEXT, detail TEXT);
    """)


def report(db):
    last = db.execute("SELECT * FROM batches ORDER BY id DESC LIMIT 1").fetchone()
    size, state = 8, "READY"
    if last:
        size = last["size"]
        if last["state"] not in ("COMPLETED_FULL", "REJECTED"):
            state = last["state"]
        elif last["stalled"]:
            if size == SIZES[-1]:
                state = "HALTED"
            else:
                size = SIZES[SIZES.index(size) + 1]
    parents = db.execute("SELECT batch,seed,parent,verdict,receipt FROM parents "
                         "WHERE parent IS NOT NULL ORDER BY batch,position")
    cards = []
    skipped = []
    best = {}
    best_rank: dict[str, tuple[int, int, float]] = {}
    seed_rounds: dict[str, int] = {}
    for row in parents:
        card = dict(row)
        receipt = json.loads(card.pop("receipt"))
        details = receipt["children"]
        seed_rounds[card["seed"]] = seed_rounds.get(card["seed"], 0) + 1
        if card["verdict"] == REGION_MISMATCH_SKIPPED:
            skipped.append({**card, **receipt["verified_region_mismatch"]})
            continue
        card["round"] = seed_rounds[card["seed"]]
        card["children"] = {c["evidence"]["region"]: c["evidence"]["id"] for c in details}
        card["route7_warning"] = [c["evidence"]["id"] for c in details
                                  if c["evidence"].get("route7_corr") is not None
                                  and c["evidence"]["route7_corr"] >= 0.60]
        card["route7_missing"] = [c["evidence"]["id"] for c in details
                                  if c["evidence"].get("route7_corr") is None]
        double2_regions = sorted(
            c["evidence"]["region"] for c in details
            if c["evidence"]["sharpe"] > 2.0 and c["evidence"]["fitness"] > 2.0
        )
        card["double2_regions"] = double2_regions
        card["is_double2"] = bool(double2_regions)
        card["min_margin"] = None
        if card["verdict"] == "ARC_DELIVERABLE":
            included = receipt["parent"].get("included") or []
            included_ids = set(included)
            inc_details = [c["evidence"] for c in details if c["evidence"]["id"] in included_ids]
            margins = [e["margin"] for e in inc_details if e.get("margin") is not None]
            min_margin = min(margins) if len(margins) == len(inc_details) and margins else None
            card["min_margin"] = min_margin
            has_inc_d2 = any(e["sharpe"] > 2.0 and e["fitness"] > 2.0 for e in inc_details)
            rank = (len(included), 1 if has_inc_d2 else 0, min_margin if min_margin is not None else float("-inf"))
            if card["seed"] not in best_rank or rank > best_rank[card["seed"]]:
                best[card["seed"]] = {"parent": card["parent"], "regions": len(included)}
                best_rank[card["seed"]] = rank
        cards.append(card)
    pending = db.execute("SELECT position,seed,fingerprint FROM parents WHERE batch=? AND parent IS NULL ORDER BY position",
                         (last["id"] if last else None,))
    failures = db.execute("SELECT batch,seed,simulation,verdict FROM parents WHERE verdict='SIMULATION_FAILED'")
    usage = db.execute("SELECT day, sum(coalesce(actual,0)), "
                       "sum(CASE WHEN actual IS NULL THEN reserved ELSE 0 END) FROM batches GROUP BY day")
    return {"mode": "offline", "state": state, "size": size, "retained_by_seed": best,
            "sealed_seeds": sorted({seed for seed, n in seed_rounds.items() if n >= 6} | {p["seed"] for p in skipped}),
            "usage": {day: {"observed": actual, "reserved": reserved} for day, actual, reserved in usage},
            "last": dict(last) if last else None, "parents": cards,
            "failed": [dict(p) for p in failures], "skipped": skipped,
            "pending": [] if state in ("READY", "HALTED") else [dict(p) for p in pending]}


def _prepare(db, snapshot, now):
    status = report(db)
    if status["state"] != "READY":
        raise ValueError("slot is occupied or halted")
    handoff = Handoff(**snapshot["handoff"])
    if handoff.target != 8 or handoff.decision() != "ARC_CLEAR":
        raise ValueError("offline interlock not clear")
    for key in ("remaining", "capacity", "day_budget"):
        if type(snapshot[key]) is not int or snapshot[key] < 0:
            raise ValueError("unknown quota or capacity")
    seen = {row[0] for row in db.execute(
        "SELECT fingerprint FROM parents JOIN batches ON batch=id WHERE state!='REJECTED'")}
    seen.update(snapshot["excluded"])
    all_candidates = candidates(snapshot)
    exhausted = {row[0] for row in db.execute(
        "SELECT seed FROM parents WHERE parent IS NOT NULL GROUP BY seed "
        "HAVING count(*) >= 6 OR sum(verdict=?) > 0", (REGION_MISMATCH_SKIPPED,))}
    eligible = [c for c in all_candidates if c.seed not in exhausted]
    rows = select_batch(eligible, status["size"], seen)
    if not rows:
        if any(c.seed in exhausted and c.fingerprint not in seen for c in all_candidates):
            raise ValueError("six rounds exhausted")
        raise ValueError("not enough independent candidates for a full batch")
    count = sum(len(c.regions) for c in rows)
    day = now.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    used = db.execute("SELECT coalesce(sum(actual),0) FROM batches WHERE day=?", (day,)).fetchone()[0]
    if count > min(snapshot["day_budget"] - used, snapshot["remaining"], snapshot["capacity"]):
        raise ValueError("insufficient child quota or capacity")
    stamp = now.isoformat()
    batch = db.execute("INSERT INTO batches(state,size,day,started,progress,reserved) "
                       "VALUES('INTENT',?,?,?,?,?)", (len(rows), day, stamp, stamp, count)).lastrowid
    for i, c in enumerate(rows):
        db.execute("INSERT INTO parents(batch,position,seed,fingerprint,candidate) VALUES(?,?,?,?,?)",
                   (batch, i, c.seed, c.fingerprint, json.dumps(asdict(c))))
    return batch


def _collect(db, batch, receipts, *, allow_terminal_region_skip=False):
    expected = {p["fingerprint"]: json.loads(p["candidate"]) for p in db.execute(
        "SELECT * FROM parents WHERE batch=?", (batch,))}
    if len(receipts) != len(expected):
        raise ValueError("incomplete batch")
    used = 0
    child_ids = set()
    for item in receipts:
        fp = item["fingerprint"]
        row = expected.pop(fp)
        if item.get("status") in ("ERROR", "FAIL", "FAILED", "CANCELLED"):
            if (not item["simulation"] or type(item["charged"]) is not int
                    or not 0 <= item["charged"] <= len(row["regions"])):
                raise ValueError("unknown charge on failed simulation")
            db.execute("UPDATE parents SET simulation=?,verdict='SIMULATION_FAILED',receipt=? "
                       "WHERE batch=? AND fingerprint=?", (item["simulation"], json.dumps(item), batch, fp))
            used += item["charged"]
            continue
        if item.get("status", "COMPLETE") != "COMPLETE":
            raise ValueError("expected a terminal receipt")
        parent = item["parent"]
        if not item["simulation"] or not parent["id"] or parent["type"] != "RA_PARENT":
            raise ValueError("missing simulation or parent identity")
        if parent["expression"] != row["expression"] or parent["settings"] != row["settings"]:
            raise ValueError("parent differs from recorded input")
        pool = POOLS[row["settings"]["universe"]]
        children = []
        for detail in item["children"]:
            if detail["type"] != "RA_CHILD" or detail["parent"] != parent["id"]:
                raise ValueError("child belongs to another parent")
            child = Child(**detail["evidence"])
            if not child.id or child.id in child_ids or detail["universe"] != pool[child.region]:
                raise ValueError("duplicate child or unexpected universe")
            if child.region == "ASI":
                mt = detail.get("maxTrade")
                mp = detail.get("maxPosition")
                if mt not in ("ON", "OFF") or mp not in (None, "ON", "OFF") or (mt == "ON") == (mp == "ON"):
                    raise ValueError("ASI constraint missing")
                if parent["final"] == "PASS" and child.id in (parent.get("included") or []) and mt != "ON":
                    raise ValueError("ASI submission requires maxTrade=ON")
            child_ids.add(child.id)
            children.append(child)
        if sorted(parent["children"]) != sorted(c.id for c in children):
            raise ValueError("missing or unexpected child IDs")
        observed_regions = sorted(c.region for c in children)
        if observed_regions != row["regions"]:
            verified = item.get("verified_region_mismatch")
            if not (allow_terminal_region_skip and observed_regions and len(observed_regions) == len(set(observed_regions))
                    and verified == {"expected_regions": row["regions"], "observed_regions": observed_regions}):
                raise ValueError("missing or unexpected regions")
            verdict = REGION_MISMATCH_SKIPPED
        else:
            verdict = screen(children, parent["final"], parent.get("included"))
        db.execute("UPDATE parents SET simulation=?,parent=?,verdict=?,receipt=? WHERE batch=? AND fingerprint=?",
                   (item["simulation"], parent["id"], verdict, json.dumps(item), batch, fp))
        used += len(children)
    return used


def replay(db, event, *, now=None):
    """Each event is one atomic offline observation, not an instruction to a service."""
    now = now or datetime.now(timezone.utc)
    stamp, kind = now.isoformat(), event["event"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        if kind == "prepare":
            batch = _prepare(db, event["snapshot"], now)
        else:
            batch = event["batch"]
            current = db.execute("SELECT * FROM batches WHERE id=?", (batch,)).fetchone()
            if not current or current["state"] not in ("INTENT", "ACCEPTED", "UNCERTAIN"):
                raise ValueError("unknown or closed batch")
            state = current["state"]
            if kind == "accepted" and state == "INTENT" and event["location"]:
                db.execute("UPDATE batches SET state='ACCEPTED',location=? WHERE id=?", (event["location"], batch))
            elif kind == "capacity_rejected" and state == "INTENT" and event["confirmed_unaccepted"] is True:
                db.execute("UPDATE batches SET state='REJECTED',stalled=1,actual=0 WHERE id=?", (batch,))
            elif kind == "stall" and state == "ACCEPTED":
                db.execute("UPDATE batches SET stalled=1 WHERE id=?", (batch,))
            elif kind in ("progress", "query_429") and state == "ACCEPTED":
                pass
            elif kind == "uncertain" and state in ("INTENT", "ACCEPTED"):
                db.execute("UPDATE batches SET state='UNCERTAIN' WHERE id=?", (batch,))
            elif (kind == "complete" and state == "ACCEPTED") or (
                    kind == "reconcile" and not current["reconciled"] and state in ("INTENT", "UNCERTAIN")):
                db.execute("SAVEPOINT observations")
                try:
                    actual = _collect(db, batch, event["receipts"],
                                      allow_terminal_region_skip=kind == "reconcile" and event.get("allow_terminal_region_skip") is True)
                except (KeyError, TypeError, ValueError, sqlite3.IntegrityError) as exc:
                    db.execute("ROLLBACK TO observations")
                    failed = kind == "reconcile"
                    db.execute("UPDATE batches SET state=?,reconciled=? WHERE id=?",
                               ("RESULTS_UNOBSERVED" if failed else "UNCERTAIN", failed, batch))
                    kind += ":" + type(exc).__name__
                else:
                    db.execute("UPDATE batches SET state='COMPLETED_FULL',actual=?,reconciled=? WHERE id=?",
                               (actual, kind == "reconcile", batch))
            else:
                raise ValueError(f"invalid transition: {state} -> {kind}")
            if kind not in ("query_429", "stall"):
                db.execute("UPDATE batches SET progress=? WHERE id=?", (stamp, batch))
        db.execute("INSERT INTO events VALUES(?,?,?,?)", (batch, stamp, kind, json.dumps(event)))
    return report(db)
