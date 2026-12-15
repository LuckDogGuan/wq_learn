"""Explicit dated Alpha submissions with a durable JobOS receipt per Alpha."""
from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from contextlib import closing, contextmanager
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

import requests

from wq_research_v2.alpha_screen_evidence import ScreenEvidence
from wq_research_v2.alpha_screen_rules import (
    PAIR_LIMIT, PC_LIMIT, SC_LIMIT, check_rows, correlation, evaluate_ra_hard, number, ra_final,
)
from wq_research_v2.alpha_screen_store import ScreenStore
from wq_research_v2.alpha_screening import is_submitted, pair_value
from wq_research_v2.config_loader import SC_CACHE_DB_PATH
from wq_research_v2.job_os_daily_final import CST, is_safe_check_window
from wq_research_v2.multiday_queue import field_categories, validated_categories
from wq_research_v2.sc_local import LocalSCEngine


SCHEMA = """
CREATE TABLE IF NOT EXISTS job_os_submission_plan (
    plan_id INTEGER PRIMARY KEY,
    alpha_id TEXT NOT NULL,
    scheduled_at_cst TEXT NOT NULL,
    scheduled_at_utc TEXT NOT NULL,
    expires_at_utc TEXT NOT NULL,
    next_at_utc TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'QUEUED',
    reason TEXT NOT NULL DEFAULT '',
    evidence_json TEXT NOT NULL DEFAULT '{}',
    updated_at_utc TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uniq_job_os_open_submission ON job_os_submission_plan(alpha_id)
    WHERE state IN ('QUEUED', 'POST_STARTED', 'ACCEPTED', 'SUBMITTED', 'ALREADY_SUBMITTED', 'UNOBSERVED');
CREATE INDEX IF NOT EXISTS idx_job_os_submission_due ON job_os_submission_plan(state, next_at_utc);
"""


class SubmissionPlan:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        with self._db() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _db(self):
        with closing(sqlite3.connect(self.db_path, timeout=15)) as db, db:
            db.row_factory = sqlite3.Row
            yield db

    def schedule(self, day: date, at: time, alpha_ids: list[str]) -> dict:
        now = datetime.now(UTC)
        when = datetime.combine(day, at, CST)
        if at.tzinfo is not None or when <= now or not is_safe_check_window(when):
            raise ValueError("Schedule a future Beijing time within 20:00–12:45.")
        if not alpha_ids or len(set(alpha_ids)) != len(alpha_ids) or any(
            not re.fullmatch(r"[A-Za-z0-9]{8}", alpha_id) for alpha_id in alpha_ids
        ):
            raise ValueError("Supply distinct eight-character Alpha IDs.")
        end_day = day + timedelta(days=when.hour >= 20)
        expires = datetime.combine(end_day, time(12, 45), CST).astimezone(UTC).isoformat()
        due = when.astimezone(UTC).isoformat()
        with self._db() as db:
            db.executemany("""INSERT INTO job_os_submission_plan
                (alpha_id, scheduled_at_cst, scheduled_at_utc, expires_at_utc, next_at_utc, updated_at_utc)
                VALUES (?, ?, ?, ?, ?, ?)""",
                [(aid, when.isoformat(), due, expires, due, now.isoformat()) for aid in alpha_ids])
        return self.status(day)

    def status(self, day: date | None = None) -> dict:
        with self._db() as db:
            rows = db.execute("""SELECT * FROM job_os_submission_plan
                WHERE (? IS NULL OR substr(scheduled_at_cst,1,10)=?) ORDER BY scheduled_at_utc, plan_id""",
                (str(day) if day else None, str(day))).fetchall()
        days = {}
        for row in rows:
            item = dict(row)
            item["evidence"] = json.loads(item.pop("evidence_json"))
            items = days.setdefault(item["scheduled_at_cst"][:10], [])
            items.append(item)
        return {"days": [{"date_cst": key, "count": len(items), "states": dict(Counter(i["state"] for i in items)),
                          "items": items} for key, items in days.items()]}

    def cancel(self, alpha_id: str) -> dict:
        with self._db() as db:
            row = db.execute("""UPDATE job_os_submission_plan SET state='CANCELLED', updated_at_utc=?
                WHERE alpha_id=? AND state='QUEUED' RETURNING scheduled_at_cst""",
                (datetime.now(UTC).isoformat(), alpha_id)).fetchone()
        if row is None:
            raise ValueError("No queued plan for this Alpha. A submission attempt cannot be cancelled here.")
        return self.status(date.fromisoformat(row["scheduled_at_cst"][:10]))

    def expire(self, now: datetime) -> None:
        timestamp = now.isoformat()
        with self._db() as db:
            db.execute("""UPDATE job_os_submission_plan SET state='EXPIRED', updated_at_utc=?
                WHERE state='QUEUED' AND expires_at_utc<=?""", (timestamp, timestamp))

    def next_due(self, now: datetime) -> sqlite3.Row | None:
        timestamp = now.isoformat()
        with self._db() as db:
            return db.execute("""SELECT * FROM job_os_submission_plan WHERE next_at_utc<=? AND
                (state IN ('POST_STARTED','ACCEPTED') OR (state='QUEUED' AND expires_at_utc>? AND NOT EXISTS (
                    SELECT 1 FROM job_os_submission_plan WHERE state IN ('POST_STARTED','ACCEPTED')
                )))
                ORDER BY state='QUEUED', scheduled_at_utc, plan_id LIMIT 1""", (timestamp, timestamp)).fetchone()

    def awaiting_readback(self) -> bool:
        with self._db() as db:
            return bool(db.execute("""SELECT 1 FROM job_os_submission_plan
                WHERE state IN ('POST_STARTED','ACCEPTED') LIMIT 1""").fetchone())

    def record(self, row, state: str, reason: str, evidence: dict | None = None, delay: int = 0) -> bool:
        now = datetime.now(UTC)
        with self._db() as db:
            return bool(db.execute("""UPDATE job_os_submission_plan SET state=?, reason=?, updated_at_utc=?,
                next_at_utc=?, evidence_json=COALESCE(?,evidence_json) WHERE plan_id=? AND state=?""",
                (state, reason, now.isoformat(), (now + timedelta(seconds=delay)).isoformat(),
                 json.dumps(evidence) if evidence is not None else None, row["plan_id"], row["state"])).rowcount)

    def advance(self, row, client, root: Path, *, sc_cache: Path = SC_CACHE_DB_PATH) -> None:
        aid = row["alpha_id"]
        now = datetime.now(UTC)
        expires = datetime.fromisoformat(row["expires_at_utc"])
        deadline = min(expires, now + timedelta(minutes=3)) if row["state"] == "QUEUED" else now + timedelta(seconds=30)
        with closing(ScreenStore(self.db_path)) as store, closing(LocalSCEngine(sc_cache)) as cache:
            live = ScreenEvidence(store, client, cache, deadline=deadline)
            _, detail, _ = live.request(f"/alphas/{aid}")
            if row["state"] != "QUEUED":
                self.readback(row, detail)
                return
            if detail.get("id") != aid:
                self.record(row, "QUEUED", "ALPHA_DETAIL_UNOBSERVED", delay=60)
                return
            if is_submitted(detail):
                self.record(row, "ALREADY_SUBMITTED", "PLATFORM_ALREADY_SUBMITTED", {
                    "dateSubmitted": detail.get("dateSubmitted"), "platform_status": detail.get("status"),
                })
                return

            revision = f"scheduled-submit:{row['plan_id']}"
            state, reason, evidence = assess_submission(aid, detail, live, root, revision)
            if state != "PASS":
                self.record(row, "QUEUED" if state == "PENDING" else "BLOCKED", reason, evidence, delay=60)
                return
            now = datetime.now(UTC)
            if now >= expires or not is_safe_check_window(now):
                self.record(row, "EXPIRED", "SUBMISSION_WINDOW_CLOSED", evidence)
                return
            evidence["attempted_at_utc"] = now.isoformat()
            if not self.record(row, "POST_STARTED", "PLATFORM_ATTEMPT_STARTED", evidence):
                return
            started = {**dict(row), "state": "POST_STARTED"}
            try:
                response = client._post_planned_alpha_once(aid)
            except requests.RequestException as exc:
                self.record(started, "POST_STARTED", type(exc).__name__,
                            {**evidence, "transport_error": type(exc).__name__}, delay=20)
                return
            evidence["post_http"] = code = response.status_code
            if code in (200, 201, 202):
                self.record(started, "ACCEPTED", "WAITING_FOR_PLATFORM_READBACK", evidence, delay=20)
            elif code in (401, 429) or code >= 500:
                self.record(started, "POST_STARTED", f"POST_HTTP_{code}", evidence, delay=20)
            else:
                self.record(started, "BLOCKED", f"POST_HTTP_{code}", evidence)

    def readback(self, row, detail: dict) -> None:
        evidence = json.loads(row["evidence_json"])
        if detail.get("id") == row["alpha_id"] and detail.get("dateSubmitted") and (
            detail.get("stage") == "OS" or detail.get("status") == "ACTIVE"
        ):
            evidence.update(dateSubmitted=detail["dateSubmitted"], platform_status=detail.get("status"))
            self.record(row, "SUBMITTED", "PLATFORM_CONFIRMED", evidence)
        elif row["state"] == "ACCEPTED" and datetime.now(UTC) < (
            datetime.fromisoformat(evidence["attempted_at_utc"]) + timedelta(minutes=5)
        ):
            self.record(row, "ACCEPTED", "WAITING_FOR_PLATFORM_READBACK", delay=20)
        else:
            self.record(row, "UNOBSERVED", "SUBMISSION_READBACK_UNCONFIRMED")


def assess_submission(aid: str, detail: dict, live: ScreenEvidence, root: Path, revision: str) -> tuple:
    settings = detail.get("settings") or {}
    expression = (detail.get("regular") or {}).get("code")
    if (detail.get("type"), detail.get("stage"), detail.get("status"), settings.get("delay"),
            settings.get("simulationMode")) != ("REGULAR", "IS", "UNSUBMITTED", 1, "FULL"):
        return "FAIL", "NOT_UNSUBMITTED_D1_REGULAR_FULL", {}
    if detail.get("hidden") or not expression:
        return "FAIL", "ALPHA_HIDDEN_OR_EXPRESSION_MISSING", {}
    region, universe = settings["region"], settings["universe"]
    try:
        categories = validated_categories(expression, field_categories(root, region, universe), settings)
    except (OSError, ValueError, KeyError) as exc:
        return "FAIL", "CATEGORY_OR_EXPRESSION_UNCONFIRMED", {"detail": str(exc)}
    checks = check_rows(detail)
    evidence = {"region": region, "universe": universe, "categories": categories}
    hard, _ = evaluate_ra_hard(checks, region=region, detail=detail)
    if hard.state != "PASS":
        return hard.state, hard.reason, evidence
    if not any(c["name"] == "MATCHES_PYRAMID" and c.get("result") == "PASS" and
               (number(c.get("effective")) or 0) >= 1 for c in checks):
        return "FAIL", "PYRAMID_UNCONFIRMED", evidence
    sc = live.sc(aid, region, revision)
    evidence["sc"] = sc.evidence.get("value")
    if sc.state != "PASS":
        return sc.state, sc.reason, evidence
    useful = live.current_useful()
    if useful is None:
        return "PENDING", "CURRENT_USEFUL_POOL_UNOBSERVED", evidence
    pnl = live.pnl(aid, revision)
    for peer in useful.get(region, []):
        if peer == aid:
            continue
        value = pair_value(aid, pnl, peer, live.pnl(peer, revision), live.cache)
        if value is None:
            return "PENDING", "PAIRWISE_UNOBSERVED", {**evidence, "peer": peer}
        if value >= PAIR_LIMIT:
            return "FAIL", "USEFUL_POOL_CORRELATION_ABOVE_LIMIT", {**evidence, "peer": peer, "pairwise": value}

    pc_data = live.read(aid, "pc", revision)
    pc_value = number(pc_data.get("max"))
    pc = correlation(pc_value if pc_value is not None and -1 <= pc_value <= 1 else None, PC_LIMIT, {})
    evidence["pc"] = pc.evidence["value"]
    if pc.state != "PASS":
        return pc.state, f"PC_{pc.reason}", evidence
    evidence["ge70"] = 0
    code, checks = live.final_checks(f"/alphas/{aid}/check")
    if code != 200 or not checks:
        return "PENDING", "OFFICIAL_FINAL_CHECK_UNOBSERVED", evidence
    hard, alpha_type = evaluate_ra_hard(checks, region=region, detail=detail, precheck=False)
    verdict = ra_final(checks, hard, sc, pc, atom=alpha_type.alpha_type == "ATOM")
    failures = [c["name"] for c in checks if c.get("result") in ("FAIL", "ERROR", "FAILED")]
    for name, limit in (("SELF_CORRELATION", SC_LIMIT), ("PROD_CORRELATION", PC_LIMIT)):
        values = [number(c.get("value")) for c in checks if c["name"] == name]
        if any(value is not None and value >= limit for value in values):
            failures.append(name)
    if failures:
        return "FAIL", "OFFICIAL_FINAL_CHECK_FAILED", {**evidence, "failures": sorted(set(failures))}
    if verdict.state != "POOL_CHECK":
        return "PENDING" if verdict.state.startswith("PENDING") else "FAIL", verdict.reason, evidence
    return "PASS", verdict.reason, evidence
