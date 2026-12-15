"""Exclusive, restart-safe final classification for managed regular FULL results."""
from __future__ import annotations

import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from time import monotonic
from zoneinfo import ZoneInfo

from wq_research_v2.alpha_screen_evidence import EVIDENCE_TTL_MINUTES, PC_READ_MAX_ATTEMPTS, ScreenEvidence
from wq_research_v2.alpha_screen_rules import (
    PAIR_LIMIT, PC_LIMIT, SC_LIMIT, check_rows, correlation, evaluate_ra_hard, number, ra_final, ra_hard,
)
from wq_research_v2.alpha_screen_store import ScreenStore, encode, read_json, utc_now
from wq_research_v2.alpha_screening import (
    is_submitted, merge_checks, pair_value, tag_readback_matches, verified_tag_patch,
)
from wq_research_v2.config_loader import SC_CACHE_DB_PATH
from wq_research_v2.expr_validator import ExprValidator, normalize_expression
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.multiday_queue import field_categories, validated_categories
from wq_research_v2.pc_poller import parse_pc_histogram_records
from wq_research_v2.sc_local import LocalSCEngine
from wq_research_v2.tagger import format_sc_pc_alias


SCHEMA = """
CREATE TABLE IF NOT EXISTS job_os_daily_final (
    ny_day TEXT NOT NULL,
    alpha_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    state TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    PRIMARY KEY (ny_day, alpha_id)
);
CREATE INDEX IF NOT EXISTS idx_job_os_final_alpha
    ON job_os_daily_final(alpha_id, ny_day DESC);
CREATE TABLE IF NOT EXISTS job_os_daily_capture_boundary (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    first_ny_day TEXT NOT NULL,
    captured_ny_day TEXT
);
"""
NY = ZoneInfo("America/New_York")
CST = ZoneInfo("Asia/Shanghai")


def is_safe_check_window(now: datetime | None = None) -> bool:
    """BRAIN /check and submit safe window: 20:00–12:45 CST (Asia/Shanghai)."""
    current = (now or datetime.now(timezone.utc)).astimezone(CST)
    return current.hour >= 20 or current.hour < 12 or (current.hour == 12 and current.minute < 45)


def is_pc_skip_window(
    now: datetime | None = None,
    *,
    hours: tuple[int, int] = (13, 15),
) -> bool:
    """Afternoon high-load window where BRAIN PC refresh is skipped (default 13:00–15:00 CST)."""
    start_h, end_h = int(hours[0]), int(hours[1])
    if start_h == end_h:
        return False
    current = (now or datetime.now(timezone.utc)).astimezone(CST)
    if start_h < end_h:
        return start_h <= current.hour < end_h
    return current.hour >= start_h or current.hour < end_h
OPEN_STATES = (
    "QUEUED", "PENDING_INPUT", "PENDING_SC", "PENDING_POOL", "PENDING_PC",
    "CHECK_STARTED", "PENDING_CHECK", "PENDING_FINAL", "WRITE_STARTED", "PENDING_READBACK",
    "PC_UNOBSERVED", "READBACK_UNOBSERVED",
)
ACTIVE_STATES = tuple(state for state in OPEN_STATES if state not in {
    "PENDING_CHECK", "PENDING_FINAL", "PC_UNOBSERVED", "READBACK_UNOBSERVED",
})
CLASSIFICATIONS = {
    "READY": {"Useful", "RA_READY"},
    "PC_RESCUE": {"SC_PASS", "RA_PC_RESCUE"},
    "CLUSTER_RESERVE": {"SC_PASS", "RA_CLUSTER_RESERVE"},
}
RA_TAGS = set.union(*CLASSIFICATIONS.values(), {"SC_IS_HIGHT", "PC_IS_HIGHT"})


def _connect(ledger: LedgerStore | Path) -> sqlite3.Connection:
    db = sqlite3.connect(ledger.db_path if isinstance(ledger, LedgerStore) else ledger, timeout=15)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def enable_daily_final_capture(ledger: LedgerStore | Path, ny_day: date | str) -> None:
    day = date.fromisoformat(str(ny_day)).isoformat()
    with closing(_connect(ledger)) as db, db:
        db.execute("INSERT OR IGNORE INTO job_os_daily_capture_boundary VALUES (1, ?, NULL)", (day,))


def _capture(db: sqlite3.Connection, ny_day: str, *, alpha_ids: tuple[str, ...] | None = None) -> None:
    day = date.fromisoformat(ny_day)
    end = datetime.combine(day + timedelta(days=1), time.min, NY).astimezone(timezone.utc).isoformat()
    slots = ",".join("?" for _ in OPEN_STATES)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='managed_jobs'").fetchone():
        return
    with db:
        db.execute("INSERT OR IGNORE INTO job_os_daily_capture_boundary VALUES (1, ?, NULL)", (ny_day,))
        first_day, captured_day = db.execute("""SELECT first_ny_day, captured_ny_day
            FROM job_os_daily_capture_boundary WHERE singleton=1""").fetchone()
        if alpha_ids:
            placeholders = ",".join("?" for _ in alpha_ids)
            db.execute(f"""
                INSERT OR IGNORE INTO job_os_daily_final
                    (ny_day, alpha_id, task_id, state, evidence_json, updated_at_utc)
                SELECT ?, t.alpha_id, t.task_id, 'QUEUED', '{{}}', ?
                FROM sim_tasks t
                WHERE t.status='COMPLETED_FULL' AND t.simulation_mode='FULL' AND t.delay=1
                  AND t.alpha_id IN ({placeholders})
                  AND NOT EXISTS (SELECT 1 FROM job_os_daily_final f WHERE f.ny_day=? AND f.alpha_id=t.alpha_id)
                ORDER BY t.completed_at_utc DESC, t.task_id
            """, (ny_day, utc_now(), *alpha_ids, ny_day))
        if ny_day < first_day:
            return
        catch_up_from = min(ny_day, captured_day or first_day)
        start = datetime.combine(date.fromisoformat(catch_up_from), time.min, NY).astimezone(timezone.utc).isoformat()
        db.execute(f"""
            INSERT OR IGNORE INTO job_os_daily_final
                (ny_day, alpha_id, task_id, state, evidence_json, updated_at_utc)
            SELECT ?, t.alpha_id, t.task_id, 'QUEUED', '{{}}', ?
            FROM sim_tasks t
            WHERE t.status='COMPLETED_FULL' AND t.simulation_mode='FULL' AND t.delay=1
              AND t.alpha_id IS NOT NULL AND t.alpha_id != ''
              AND t.completed_at_utc >= ? AND t.completed_at_utc < ?
              AND NOT EXISTS (SELECT 1 FROM job_os_daily_final f WHERE f.alpha_id=t.alpha_id)
              AND EXISTS (
                SELECT 1 FROM managed_jobs j WHERE j.sim_mode='FULL'
                AND j.region=t.region AND j.universe=t.universe
                AND substr(t.batch_id,1,length(j.batch_prefix))=j.batch_prefix
              )
            ORDER BY t.completed_at_utc DESC, t.task_id
        """, (ny_day, utc_now(), start, end))
        db.execute(f"""
            INSERT OR IGNORE INTO job_os_daily_final
                (ny_day, alpha_id, task_id, state, evidence_json, updated_at_utc)
            SELECT ?, f.alpha_id, f.task_id,
                   CASE WHEN f.state='READBACK_UNOBSERVED' THEN 'PENDING_READBACK'
                        WHEN f.state IN ('PENDING_PC','CHECK_STARTED','PENDING_CHECK','PENDING_FINAL',
                                         'WRITE_STARTED','PENDING_READBACK','READY') THEN f.state ELSE 'QUEUED' END,
                   CASE WHEN f.state IN ('PENDING_PC','CHECK_STARTED','PENDING_CHECK','PENDING_FINAL',
                                         'WRITE_STARTED','PENDING_READBACK','READBACK_UNOBSERVED','READY')
                        THEN f.evidence_json ELSE '{{}}' END, ?
            FROM job_os_daily_final f
            WHERE f.ny_day=(SELECT max(prior.ny_day) FROM job_os_daily_final prior
                           WHERE prior.alpha_id=f.alpha_id AND prior.ny_day<?)
              AND (f.state IN ({slots}) OR
                   (f.state='READY' AND json_array_length(f.evidence_json,'$.supersedes') > 0))
        """, (ny_day, utc_now(), ny_day, *OPEN_STATES))
        db.execute("""
            INSERT OR IGNORE INTO job_os_daily_final
                (ny_day, alpha_id, task_id, state, evidence_json, updated_at_utc)
            SELECT ?, t.alpha_id, t.task_id, 'QUEUED', '{}', ?
            FROM sim_tasks t
            WHERE t.status='COMPLETED_FULL' AND t.simulation_mode='FULL' AND t.delay=1
              AND t.completed_at_utc < ?
              AND NOT EXISTS (SELECT 1 FROM job_os_daily_final f WHERE f.alpha_id=t.alpha_id)
              AND EXISTS (
                SELECT 1 FROM managed_jobs j WHERE j.sim_mode='FULL'
                AND j.region=t.region AND j.universe=t.universe
                AND substr(t.batch_id,1,length(j.batch_prefix))=j.batch_prefix
              )
              AND (EXISTS (
                SELECT 1 FROM pc_poll_queue p WHERE p.alpha_id=t.alpha_id
                    AND p.status IN ('PENDING_PC_COMPUTING','PC_RATE_LIMITED_429')
              ) OR EXISTS (
                SELECT 1 FROM managed_jobs j JOIN json_each(j.alpha_ids) ids
                WHERE j.stage_band='EXCLUSIVE_PC' AND j.state IN ('PENDING','RUNNING','SUSPENDED','FROZEN')
                    AND ids.value=t.alpha_id
              ))
            ORDER BY t.completed_at_utc DESC, t.task_id
        """, (ny_day, utc_now(), end))
        db.execute("""UPDATE job_os_daily_capture_boundary SET captured_ny_day=?
            WHERE singleton=1 AND (captured_ny_day IS NULL OR captured_ny_day<?)""", (ny_day, ny_day))


def has_work(root: Path, ledger: LedgerStore | Path, ny_day: date | str) -> bool:
    day = str(ny_day)
    with closing(_connect(ledger)) as db:
        _capture(db, day)
        return bool(db.execute(f"""
            SELECT 1 FROM job_os_daily_final WHERE ny_day=?
              AND (state IN ({','.join('?' for _ in ACTIVE_STATES)}) OR
                   (state='READY' AND json_array_length(evidence_json,'$.supersedes') > 0))
            LIMIT 1
        """, (day, *ACTIVE_STATES)).fetchone())


def _store(db, day: str, aid: str, state: str, evidence: dict) -> None:
    with db:
        db.execute("UPDATE job_os_daily_final SET state=?, evidence_json=?, updated_at_utc=? WHERE ny_day=? AND alpha_id=?",
                   (state, encode(evidence), utc_now(), day, aid))


def _same_alpha(properties: dict, aid: str, source: dict, expression: str) -> bool:
    # BRAIN omits testPeriod from detail when the simulation uses a zero test period.
    settings = {"testPeriod": "P0Y0M", **(properties.get("settings") or {})}
    code = (properties.get("regular") or {}).get("code")
    return (
        properties.get("id") == aid and properties.get("status") == "UNSUBMITTED"
        and not is_submitted(properties) and not properties.get("hidden")
        and properties.get("type") == "REGULAR" and isinstance(properties.get("tags"), list)
        and isinstance(code, str) and normalize_expression(code) == normalize_expression(expression)
        and all(key in settings and settings[key] == value for key, value in source.items() if key != "simulationMode")
        and all(settings.get(key) == source.get(key) for key in ("region", "universe", "delay"))
        and settings.get("simulationMode", "FULL") == "FULL"
    )


def _pyramid(checks: list[dict]) -> float | None:
    values = [number(check.get("effective")) for check in checks if check["name"] == "MATCHES_PYRAMID"]
    return values[0] if values and len(set(values)) == 1 else None


def _local_hard_block(db, day: str, row, historical: list[dict], evidence: dict) -> str | None:
    region = row["region"]
    effective = _pyramid(historical)
    evidence.update(region=region, universe=row["universe"], pyramid_effective=effective)
    if effective is not None and effective < 1:
        _store(db, day, row["alpha_id"], "PYRAMID_BLOCKED", evidence)
        return "PYRAMID_BLOCKED"
    hard = ra_hard(historical, atom=False, region=region)
    if hard.state == "FAIL" and ra_hard(historical, atom=True, region=region).state == "FAIL":
        _store(db, day, row["alpha_id"], "RA_BLOCKED", {**evidence, "checks": historical, "reason": hard.reason})
        return "RA_BLOCKED"
    return None


@dataclass
class FinalPass:
    db: sqlite3.Connection
    day: str
    root: Path
    live: ScreenEvidence

    def __post_init__(self) -> None:
        self.validator = ExprValidator()
        self.category_maps = {}
        self.useful = None

    def process(self, row) -> str:
        aid = row["alpha_id"]
        endpoint = f"/alphas/{aid}"
        evidence = read_json(row["evidence_json"], {})
        state = row["final_state"]
        if state in {"WRITE_STARTED", "PENDING_READBACK"}:
            _, current, _ = self.live.request(endpoint)
            if tag_readback_matches(aid, evidence["target"], current):
                evidence["tag_sync"] = "READBACK_RECONCILED"
                _store(self.db, self.day, aid, evidence["classification"], evidence)
                self.useful = None
                return evidence["classification"]
            _store(self.db, self.day, aid, "READBACK_UNOBSERVED", evidence)
            return "READBACK_UNOBSERVED"
        if state == "CHECK_STARTED":
            _store(self.db, self.day, aid, "PENDING_CHECK", {**evidence, "reason": "CHECK_UNOBSERVED"})
            return "PENDING_CHECK"
        if state in {"PENDING_CHECK", "PENDING_FINAL"}:
            return state
        if state == "PENDING_PC":
            if self.pc_waiting(evidence) or not self.read_pc(aid, evidence):
                return state
            if number(evidence.get("pc")) is None:
                return "PC_UNOBSERVED"
            _store(self.db, self.day, aid, "QUEUED", evidence)

        historical = check_rows({"checks": read_json(row["checks_json"], [])})
        blocked = _local_hard_block(self.db, self.day, row, historical, evidence)
        if blocked:
            return blocked
        source = read_json(row["settings_json"], {})
        region, universe = row["region"], row["universe"]
        try:
            if (region, universe) not in self.category_maps:
                self.category_maps[region, universe] = field_categories(self.root, region, universe)
            categories = validated_categories(row["expression"], self.category_maps[region, universe], source, validator=self.validator)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            _store(self.db, self.day, aid, "PENDING_INPUT", {**evidence, "reason": str(exc)})
            return "PENDING_INPUT"
        evidence["categories"] = categories
        _, details, _ = self.live.request(endpoint)
        if not _same_alpha(details, aid, source, row["expression"]):
            _store(self.db, self.day, aid, "PENDING_INPUT", {**evidence, "reason": "REGULAR_FULL_DETAIL_UNCONFIRMED"})
            return "PENDING_INPUT"
        prelim_checks = merge_checks(historical, check_rows(details))
        effective = _pyramid(prelim_checks)
        evidence["pyramid_effective"] = effective
        if effective is None:
            _store(self.db, self.day, aid, "PENDING_INPUT", {**evidence, "reason": "PYRAMID_UNOBSERVED"})
            return "PENDING_INPUT"
        if effective < 1:
            _store(self.db, self.day, aid, "PYRAMID_BLOCKED", evidence)
            return "PYRAMID_BLOCKED"
        hard, type_res = evaluate_ra_hard(prelim_checks, region=region, detail=details)
        if isinstance(details.get("classifications"), list):
            evidence["classifications"] = details["classifications"]
        evidence["alpha_type"] = type_res.alpha_type
        evidence["alpha_type_source"] = type_res.source
        evidence["alpha_type_votes"] = dict(type_res.votes)
        if type_res.conflict_reason or hard.state != "PASS":
            result = "RA_BLOCKED" if (not type_res.conflict_reason and hard.state == "FAIL") else "PENDING_INPUT"
            reason = type_res.conflict_reason or hard.reason
            _store(self.db, self.day, aid, result, {**evidence, "checks": prelim_checks, "reason": reason})
            return result
        margin = number((details.get("is") or {}).get("margin"))
        if margin is None:
            _store(self.db, self.day, aid, "PENDING_INPUT", {**evidence, "reason": "MARGIN_UNOBSERVED"})
            return "PENDING_INPUT"
        evidence["margin"] = margin
        sc = self.live.sc(aid, region, self.day)
        evidence["sc"] = sc.evidence.get("value")
        if sc.state != "PASS":
            result = "SC_BLOCKED" if sc.state == "FAIL" else "PENDING_SC"
            _store(self.db, self.day, aid, result, {**evidence, "reason": sc.reason})
            return result

        if self.useful is None:
            self.useful = self.live.current_useful()
        if self.useful is None:
            _store(self.db, self.day, aid, "PENDING_POOL", {**evidence, "reason": "CURRENT_USEFUL_POOL_UNOBSERVED"})
            return "PENDING_POOL"
        peers = self.useful.setdefault(region, [])
        pnl = self.live.pnl(aid, self.day)
        conflicts = {}
        for peer_id in peers:
            if peer_id == aid:
                continue
            pairwise = pair_value(aid, pnl, peer_id, self.live.pnl(peer_id, f"{self.day}-useful"), self.live.cache)
            if pairwise is None:
                _store(self.db, self.day, aid, "PENDING_POOL", {**evidence, "reason": "PAIRWISE_UNOBSERVED", "peer": peer_id})
                return "PENDING_POOL"
            if pairwise >= PAIR_LIMIT:
                conflicts[peer_id] = pairwise
        evidence["conflicts"] = conflicts
        if number(evidence.get("pc")) is None:
            if not self.read_pc(aid, evidence):
                return "PENDING_PC"
            if number(evidence.get("pc")) is None:
                return "PC_UNOBSERVED"
        pc = correlation(evidence["pc"], PC_LIMIT, {})
        _store(self.db, self.day, aid, "CHECK_STARTED", evidence)
        check_http, checks = self.live.final_checks(f"{endpoint}/check")
        evidence.update(checks=checks, check_http=check_http)
        if not checks:
            _store(self.db, self.day, aid, "PENDING_CHECK", {**evidence, "reason": "CHECK_UNOBSERVED"})
            return "PENDING_CHECK"
        final_effective = _pyramid(checks)
        if any(check["name"] == "MATCHES_PYRAMID" for check in checks) and (final_effective is None or final_effective < 1):
            _store(self.db, self.day, aid, "PENDING_FINAL", {**evidence, "reason": "FINAL_PYRAMID_UNCONFIRMED"})
            return "PENDING_FINAL"
        verified_hard, final_type = evaluate_ra_hard(
            checks,
            region=region,
            detail=details,
            declared_alpha_type=evidence.get("alpha_type"),
            precheck=False,
        )
        if final_type.conflict_reason:
            _store(
                self.db,
                self.day,
                aid,
                "PENDING_FINAL",
                {
                    **evidence,
                    "alpha_type_conflict": final_type.conflict_reason,
                    "alpha_type_votes": dict(final_type.votes),
                    "reason": final_type.conflict_reason,
                },
            )
            return "PENDING_FINAL"
        evidence["alpha_type"] = final_type.alpha_type
        evidence["alpha_type_source"] = final_type.source
        evidence["alpha_type_votes"] = dict(final_type.votes)
        verdict = ra_final(checks, verified_hard, sc, pc, atom=(final_type.alpha_type == "ATOM"))
        if verdict.state not in {"POOL_CHECK", "PC_RESCUE"}:
            result = "PENDING_FINAL" if verdict.state.startswith("PENDING") else verdict.state
            _store(self.db, self.day, aid, result, {**evidence, "reason": verdict.reason})
            return result

        classification = "PC_RESCUE"
        if verdict.state == "POOL_CHECK":
            classification = "READY"
            supersedes = {}
            for peer_id in conflicts:
                _, peer, _ = self.live.request(f"/alphas/{peer_id}")
                peer_margin = number((peer.get("is") or {}).get("margin"))
                if peer.get("id") != peer_id or peer.get("status") != "UNSUBMITTED" or (
                    "Useful" not in (peer.get("tags") or []) or peer_margin is None
                ):
                    _store(self.db, self.day, aid, "PENDING_FINAL", {**evidence, "reason": "USEFUL_INCUMBENT_UNCONFIRMED"})
                    return "PENDING_FINAL"
                if peer_margin >= margin:
                    classification = "CLUSTER_RESERVE"
                else:
                    supersedes[peer_id] = peer
            if classification == "READY":
                if any(not self.verified_incumbent(peer_id, peer) for peer_id, peer in supersedes.items()):
                    _store(self.db, self.day, aid, "PENDING_FINAL", {**evidence, "reason": "USEFUL_INCUMBENT_NEEDS_VERIFICATION"})
                    return "PENDING_FINAL"
                evidence["supersedes"] = list(supersedes)
        _, current, _ = self.live.request(endpoint)
        if not _same_alpha(current, aid, source, row["expression"]) or number((current.get("is") or {}).get("margin")) != margin:
            _store(self.db, self.day, aid, "PENDING_FINAL", {**evidence, "reason": "PRE_PATCH_PROPERTIES_UNCONFIRMED"})
            return "PENDING_FINAL"
        state = self.write(aid, current, classification, evidence)
        if state == "READY" and aid not in peers:
            peers.append(aid)
        return state

    @staticmethod
    def pc_waiting(evidence: dict) -> bool:
        return datetime.now(timezone.utc) < datetime.fromisoformat(evidence["pc_eligible_after"])

    def read_pc(self, aid: str, evidence: dict) -> bool:
        now = datetime.now(timezone.utc)
        saved = self.live.store.db.execute("""
            SELECT payload_json, observed_at_utc FROM screen_reads WHERE alpha_id=? AND endpoint='pc'
              AND state='OK' AND source_revision LIKE 'jobos-pc:%' AND observed_at_utc>=? AND observed_at_utc<=?
        """, (aid, (now - timedelta(minutes=EVIDENCE_TTL_MINUTES)).isoformat(), now.isoformat())).fetchone()
        cached = read_json(saved["payload_json"], {}) if saved else {}
        cached_pc = number(cached.get("max"))
        if cached_pc is not None and -1 <= cached_pc <= 1:
            code, data, cooldown = 200, cached, 0
            observed_at = saved["observed_at_utc"]
            source = "MANAGED_PC_REFRESH"
            attempts = evidence.get("pc_attempts", 0)
        else:
            attempts = evidence.get("pc_attempts", 0) + 1
            wait = min(15 * 2 ** min(attempts - 1, 4), 180)
            evidence.update(pc_attempts=attempts, pc_eligible_after=(now + timedelta(seconds=wait)).isoformat())
            _store(self.db, self.day, aid, "PENDING_PC", evidence)
            code, data, cooldown = self.live.request(f"/alphas/{aid}/correlations/prod")
            observed_at = utc_now()
            source = "DAILY_FINAL"
        result = number(data.get("max"))
        evidence["pc"] = result if result is not None and -1 <= result <= 1 else None
        if evidence["pc"] is not None:
            evidence.update(pc_observed_at_utc=observed_at, pc_source=source)
            try:
                parsed = parse_pc_histogram_records(data)
            except (TypeError, ValueError, IndexError, OverflowError, AttributeError):
                parsed = {}
            raw = data.get("records")
            buckets = parsed.get("buckets", [])
            schema = (data.get("schema") or {}).get("properties", []) if parsed else []
            columns = [str(item.get("name", "")).lower() for item in schema if isinstance(item, dict)]
            count_col = columns.index("alphas") if {"min", "max", "alphas"} <= set(columns) else 2
            evidence["pc_histogram"] = parsed if (
                isinstance(raw, list) and len(buckets) == len(raw)
                and all(-1 <= bucket["min"] < bucket["max"] <= 1 and bucket["alphas"] >= 0 for bucket in buckets)
                and all(type(row.get("alphas") if isinstance(row, dict) else row[count_col]) is int for row in raw)
            ) else {}
            _store(self.db, self.day, aid, "QUEUED", evidence)
            return True
        if attempts >= PC_READ_MAX_ATTEMPTS:
            _store(self.db, self.day, aid, "PC_UNOBSERVED", evidence)
            return True
        if code != 200:
            evidence["pc_eligible_after"] = (now + timedelta(seconds=cooldown)).isoformat()
            _store(self.db, self.day, aid, "PENDING_PC", evidence)
        return False

    def incumbent(self, aid: str):
        return self.db.execute("""
            SELECT * FROM job_os_daily_final WHERE alpha_id=?
            ORDER BY ny_day DESC LIMIT 1
        """, (aid,)).fetchone()

    def verified_incumbent(self, aid: str, properties: dict) -> bool:
        row = self.incumbent(aid)
        if row is not None:
            if row["state"] == "READY":
                return True
            if row["state"] == "QUEUED" and read_json(row["evidence_json"], {}).get("precheck_tagged"):
                return True
            return False
        synced = self.live.store.latest("tag_sync", aid)
        hard, sc, pc = (self.live.store.latest(stage, aid) for stage in ("ra_hard", "ra_sc", "ra_pc"))
        prior = self.live.store.latest("ra_final", aid)
        if not synced or synced["state"] not in {"SYNCED", "UNCHANGED"} or not all(
            row and row["checked_run_id"] == synced["checked_run_id"] and row["state"] == state
            for row, state in ((hard, "PASS"), (sc, "PASS"), (pc, "PASS"), (prior, "READY"))
        ):
            return False
        sc_value, pc_value = (number(read_json(row["evidence_json"], {}).get("value")) for row in (sc, pc))
        if sc_value is None or sc_value >= SC_LIMIT or pc_value is None or pc_value >= PC_LIMIT or (
            properties.get("name") != format_sc_pc_alias(sc_value, pc_value)
        ):
            return False
        source = self.db.execute("""
            SELECT t.* FROM sim_tasks t
            WHERE t.alpha_id=? AND t.status='COMPLETED_FULL' AND t.simulation_mode='FULL' AND t.delay=1
              AND EXISTS (
                SELECT 1 FROM managed_jobs j WHERE j.sim_mode='FULL'
                AND j.region=t.region AND j.universe=t.universe
                AND substr(t.batch_id,1,length(j.batch_prefix))=j.batch_prefix
              )
            ORDER BY t.completed_at_utc DESC, t.task_id LIMIT 1
        """, (aid,)).fetchone()
        if source is None:
            return False
        settings = read_json(source["settings_json"], {})
        checks = check_rows({"checks": read_json(source["checks_json"], [])})
        region, universe = source["region"], source["universe"]
        effective = _pyramid(checks)
        if effective is None or effective < 1 or not _same_alpha(properties, aid, settings, source["expression"]):
            return False
        try:
            if (region, universe) not in self.category_maps:
                self.category_maps[region, universe] = field_categories(self.root, region, universe)
            categories = validated_categories(source["expression"], self.category_maps[region, universe], settings, validator=self.validator)
        except (ValueError, OSError, KeyError, TypeError):
            return False
        proof = {"sc": sc_value, "pc": pc_value, "region": region, "universe": universe, "categories": categories,
                 "margin": number((properties.get("is") or {}).get("margin")), "historical_screen_run": synced["checked_run_id"]}
        with self.db:
            self.db.execute("INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)",
                            (self.day, aid, source["task_id"], "READY", encode(proof), utc_now()))
        return True

    def settle_replacements(self) -> bool:
        rows = self.db.execute("""
            SELECT * FROM job_os_daily_final WHERE ny_day=? AND state='READY'
              AND json_array_length(evidence_json, '$.supersedes') > 0
        """, (self.day,)).fetchall()
        for winner in rows:
            winner_id = winner["alpha_id"]
            decision = read_json(winner["evidence_json"], {})
            _, current, _ = self.live.request(f"/alphas/{winner_id}")
            if not tag_readback_matches(winner_id, {"name": format_sc_pc_alias(decision["sc"], decision["pc"])}, current) or (
                current.get("status") != "UNSUBMITTED" or not CLASSIFICATIONS["READY"] <= set(current.get("tags") or ())
            ):
                return False
            for peer_id in decision["supersedes"][:]:
                prior = self.incumbent(peer_id)
                proof = read_json(prior["evidence_json"], {})
                _, properties, _ = self.live.request(f"/alphas/{peer_id}")
                if properties.get("id") != peer_id or properties.get("status") != "UNSUBMITTED" or not isinstance(properties.get("tags"), list):
                    return False
                if prior["state"] in {"PENDING_READBACK", "WRITE_STARTED"}:
                    if not tag_readback_matches(peer_id, proof["target"], properties):
                        return False
                    proof["tag_sync"] = "READBACK_RECONCILED"
                    _store(self.db, self.day, peer_id, "CLUSTER_RESERVE", proof)
                elif prior["state"] != "CLUSTER_RESERVE":
                    expected = (
                        {"Useful"}
                        if (proof.get("historical_screen_run") or proof.get("precheck_tagged"))
                        else CLASSIFICATIONS["READY"]
                    )
                    if not expected <= set(properties["tags"]) or number((properties.get("is") or {}).get("margin")) != proof.get("margin"):
                        return False
                    with self.db:
                        self.db.execute("INSERT OR IGNORE INTO job_os_daily_final VALUES (?,?,?,?,?,?)",
                                        (self.day, peer_id, prior["task_id"], prior["state"], prior["evidence_json"], utc_now()))
                    proof.update(winner=winner_id, supersedes=[])
                    if self.write(peer_id, properties, "CLUSTER_RESERVE", proof) != "CLUSTER_RESERVE":
                        return False
                decision["supersedes"].remove(peer_id)
                _store(self.db, self.day, winner_id, "READY", decision)
                self.useful = None
        return True

    def write(self, aid: str, properties: dict, classification: str, evidence: dict) -> str:
        old_tags = properties["tags"]
        shipment = None
        if classification == "READY":
            shipment = "REPLACEMENT" if evidence.get("supersedes") else "EXISTING" if "Useful" in old_tags else "NEW"
        desired = CLASSIFICATIONS[classification] | {
            "RA_CAT_" + category.upper() for category in evidence["categories"]
        }
        if classification == "READY" and evidence.get("alpha_type") == "ATOM":
            desired = desired | {"ATOM_Useful"}
        tags = list(dict.fromkeys(
            [tag for tag in old_tags if tag not in RA_TAGS and not tag.startswith("RA_CAT_")] + sorted(desired)
        ))
        target = {}
        if set(tags) != set(old_tags):
            target["tags"] = tags
        alias = format_sc_pc_alias(evidence["sc"], evidence["pc"])
        if alias != properties.get("name"):
            target["name"] = alias
        rescue = classification == "PC_RESCUE" and evidence.get("pc_histogram", {}).get("decision") == "PC_RESCUE_NEAR_SPARSE"
        evidence = {**evidence, "classification": classification, "target": target, "rescue_eligible": rescue,
                    "tag_sync": "UNCHANGED", "shipment": shipment}
        if target:
            evidence["tag_sync"] = "WRITE_STARTED"
            _store(self.db, self.day, aid, "WRITE_STARTED", evidence)
            decision = verified_tag_patch(self.live, aid, target, evidence)
            evidence = {**decision.evidence, "tag_sync": decision.state}
            if decision.state != "SYNCED":
                self.useful = None
                _store(self.db, self.day, aid, "PENDING_READBACK", evidence)
                return "PENDING_READBACK"
        _store(self.db, self.day, aid, classification, evidence)
        return classification


def run_daily_final(client, root: Path, ledger: LedgerStore | Path, ny_day: date | str, deadline: datetime,
                    *, sc_cache: Path = SC_CACHE_DB_PATH, local_precheck: bool = False,
                    alpha_ids: tuple[str, ...] | None = None) -> dict[str, object]:
    """Advance daily evidence until the deadline or a single outstanding PC request."""
    day = str(ny_day)
    scoped_ids = tuple(dict.fromkeys(aid for aid in (alpha_ids or ()) if aid))
    with closing(_connect(ledger)) as db:
        _capture(db, day, alpha_ids=scoped_ids or None)
        id_clause = f" AND f.alpha_id IN ({','.join('?' for _ in scoped_ids)})" if scoped_ids else ""
        rows = db.execute(f"""
            SELECT t.*, f.state AS final_state, f.evidence_json FROM job_os_daily_final f
            JOIN sim_tasks t USING(task_id) WHERE f.ny_day=?
                AND f.state IN ({','.join('?' for _ in ACTIVE_STATES)}){id_clause}
            ORDER BY f.state != 'PENDING_PC', f.state NOT IN ('WRITE_STARTED','PENDING_READBACK'),
                     t.margin DESC, t.sharpe DESC, f.alpha_id
        """, (day, *ACTIVE_STATES, *scoped_ids)).fetchall()
        processed = 0
        if local_precheck and client is None:
            for row in rows:
                if datetime.now(timezone.utc) >= deadline:
                    break
                if row["final_state"] == "QUEUED":
                    historical = check_rows({"checks": read_json(row["checks_json"], [])})
                    evidence = read_json(row["evidence_json"], {})
                    processed += _local_hard_block(db, day, row, historical, evidence) is not None
        replacements = db.execute("""SELECT count(*) FROM job_os_daily_final WHERE ny_day=? AND state='READY'
            AND json_array_length(evidence_json, '$.supersedes') > 0""", (day,)).fetchone()[0]
        if client is not None and (rows or replacements):
            with closing(ScreenStore(Path(ledger.db_path if isinstance(ledger, LedgerStore) else ledger))) as screen, (
                closing(LocalSCEngine(sc_cache))
            ) as cache:
                run = FinalPass(db, day, root, ScreenEvidence(screen, client, cache, deadline=deadline))
                replacement_blocked = False
                for row in rows:
                    if datetime.now(timezone.utc) >= deadline:
                        break
                    if not run.settle_replacements():
                        replacement_blocked = True
                        break
                    still = db.execute("SELECT state FROM job_os_daily_final WHERE ny_day=? AND alpha_id=?",
                                       (day, row["alpha_id"])).fetchone()[0]
                    if still != row["final_state"]:
                        continue
                    result = run.process(row)
                    processed += 1
                    if result == "PENDING_PC" or run.live.paused_until > monotonic() + 1:
                        break
                if not replacement_blocked and datetime.now(timezone.utc) < deadline and run.live.paused_until <= monotonic():
                    run.settle_replacements()
        states = dict(db.execute("SELECT state, count(*) FROM job_os_daily_final WHERE ny_day=? GROUP BY state", (day,)))
        reasons = Counter()
        for state, reason in db.execute("""SELECT state, json_extract(evidence_json,'$.reason')
            FROM job_os_daily_final WHERE ny_day=? AND json_type(evidence_json,'$.reason')='text'""", (day,)):
            reasons.update(set(part.strip() for part in reason.split(",") if part.strip())
                           if state == "RA_BLOCKED" else [reason])
        replacements = db.execute("""SELECT count(*) FROM job_os_daily_final WHERE ny_day=? AND state='READY'
            AND json_array_length(evidence_json, '$.supersedes') > 0""", (day,)).fetchone()[0]
        pending = sum(states.get(state, 0) for state in OPEN_STATES) + replacements
        tags = dict(db.execute("""
            SELECT json_extract(evidence_json, '$.tag_sync'), count(*) FROM job_os_daily_final
            WHERE ny_day=? AND json_type(evidence_json, '$.tag_sync')='text' GROUP BY 1
        """, (day,)))
        shipments = dict(db.execute("""
            SELECT json_extract(evidence_json, '$.shipment'), count(*) FROM job_os_daily_final
            WHERE ny_day=? AND state='READY' AND json_type(evidence_json, '$.shipment')='text'
              AND COALESCE(json_array_length(evidence_json, '$.supersedes'),0)=0 GROUP BY 1
        """, (day,)))
        db.execute("PRAGMA wal_checkpoint(PASSIVE)")
        return {"state": "PENDING" if pending else "DONE", "ny_day": day, "candidates": sum(states.values()), "processed": processed,
                "pending": pending, "ready": states.get("READY", 0), "pc_rescue": states.get("PC_RESCUE", 0),
                "cluster_reserve": states.get("CLUSTER_RESERVE", 0), "pending_replacements": replacements,
                "states": states, "reasons": dict(reasons), "tag_sync": tags, "new_useful": shipments.get("NEW", 0),
                "same_cluster_upgrades": shipments.get("REPLACEMENT", 0)}


def tag_observed_pc_alphas(
    client,
    root: Path,
    ledger: LedgerStore | Path,
    ny_day: date | str,
    alpha_ids: tuple[str, ...] | list[str],
    *,
    sc_cache: Path = SC_CACHE_DB_PATH,
    deadline: datetime | None = None,
) -> dict[str, object]:
    """Immediately compute local SC, classify PC, and PATCH tags+alias with ZERO /check calls.

    Used outside the 20:00–12:45 CST /check window so every 0-FAIL alpha with observed PC
    gets tagged (Useful / ATOM_Useful / SC_PASS / SC_IS_HIGHT / PC_IS_HIGHT + SC/PC alias)
    immediately for retention, while remaining QUEUED for formal /check once the safe window opens.
    """
    day = str(ny_day)
    scoped_ids = tuple(dict.fromkeys(aid for aid in alpha_ids if aid))
    if not scoped_ids:
        return {"state": "NO_OBSERVED_ALPHAS", "tagged": {}, "errors": {}}
    end_by = deadline or (datetime.now(timezone.utc) + timedelta(seconds=180))
    tagged: dict[str, dict[str, object]] = {}
    errors: dict[str, str] = {}
    ledger_path = Path(ledger.db_path if isinstance(ledger, LedgerStore) else ledger)
    with closing(_connect(ledger)) as db, closing(ScreenStore(ledger_path)) as screen, closing(LocalSCEngine(sc_cache)) as cache:
        _capture(db, day, alpha_ids=scoped_ids)
        live = ScreenEvidence(screen, client, cache, deadline=end_by)
        validator = ExprValidator()
        category_maps: dict[tuple[str, str], dict[str, str]] = {}
        useful_pool: dict[str, list[str]] | None = None
        placeholders = ",".join("?" for _ in scoped_ids)
        rows = db.execute(f"""
            SELECT t.*, f.state AS final_state, f.evidence_json
            FROM sim_tasks t
            LEFT JOIN job_os_daily_final f ON f.ny_day=? AND f.alpha_id=t.alpha_id
            WHERE t.status='COMPLETED_FULL' AND t.simulation_mode='FULL' AND t.delay=1
              AND t.alpha_id IN ({placeholders})
            ORDER BY t.margin DESC, t.sharpe DESC, t.completed_at_utc DESC
        """, (day, *scoped_ids)).fetchall()
        seen: set[str] = set()
        for row in rows:
            if datetime.now(timezone.utc) >= end_by:
                break
            aid = row["alpha_id"]
            if aid in seen:
                continue
            seen.add(aid)
            saved = screen.db.execute("""
                SELECT payload_json, observed_at_utc FROM screen_reads
                WHERE alpha_id=? AND endpoint='pc' AND state='OK'
                ORDER BY observed_at_utc DESC LIMIT 1
            """, (aid,)).fetchone()
            pc_data = read_json(saved["payload_json"], {}) if saved else {}
            pc_val = number(pc_data.get("max"))
            if pc_val is None or not (-1 <= pc_val <= 1):
                errors[aid] = "PC_NOT_OBSERVED"
                continue
            _, details, _ = live.request(f"/alphas/{aid}")
            if not details or details.get("id") != aid or details.get("status") != "UNSUBMITTED" or is_submitted(details):
                errors[aid] = f"ALPHA_NOT_UNSUBMITTED:{details.get('status') if details else 'EMPTY'}"
                continue
            region, universe = row["region"], row["universe"]
            source = read_json(row["settings_json"], {})
            historical = check_rows({"checks": read_json(row["checks_json"], [])})
            prelim_checks = merge_checks(historical, check_rows(details))
            _, type_res = evaluate_ra_hard(prelim_checks, region=region, detail=details)
            if type_res.conflict_reason:
                errors[aid] = type_res.conflict_reason
                continue
            atom = type_res.alpha_type == "ATOM"
            categories: list[str] = []
            try:
                if (region, universe) not in category_maps:
                    category_maps[region, universe] = field_categories(root, region, universe)
                categories = validated_categories(row["expression"], category_maps[region, universe], source, validator=validator)
            except (ValueError, OSError, KeyError, TypeError):
                categories = []
            sc = live.sc(aid, region, day)
            sc_val = number(sc.evidence.get("value"))
            if sc_val is None:
                errors[aid] = f"SC_UNOBSERVED:{sc.reason}"
                continue
            margin = number((details.get("is") or {}).get("margin"))
            try:
                pc_hist = parse_pc_histogram_records(pc_data)
            except (TypeError, ValueError, IndexError, OverflowError, AttributeError):
                pc_hist = {}
            old_tags = list(details.get("tags") or [])
            cat_tags = {f"RA_CAT_{cat.upper()}" for cat in categories}
            classification = "SC_HIGH"
            desired: set[str] = set()
            if sc_val >= SC_LIMIT:
                classification = "SC_BLOCKED"
                desired = {"SC_IS_HIGHT"} | cat_tags
            elif pc_val >= PC_LIMIT:
                classification = "PC_RESCUE"
                if pc_hist.get("decision") == "PC_RESCUE_NEAR_SPARSE":
                    desired = {"SC_PASS", "RA_PC_RESCUE"} | cat_tags
                else:
                    desired = {"SC_PASS", "PC_IS_HIGHT"} | cat_tags
            else:
                if useful_pool is None:
                    useful_pool = live.current_useful()
                conflicts: dict[str, float] = {}
                if useful_pool is not None:
                    peers = useful_pool.setdefault(region, [])
                    pnl = live.pnl(aid, day)
                    for peer_id in peers:
                        if peer_id == aid:
                            continue
                        pw = pair_value(aid, pnl, peer_id, live.pnl(peer_id, f"{day}-useful"), cache)
                        if pw is not None and pw >= PAIR_LIMIT:
                            conflicts[peer_id] = pw
                runner_up = False
                for peer_id in conflicts:
                    _, peer, _ = live.request(f"/alphas/{peer_id}")
                    peer_margin = number((peer.get("is") or {}).get("margin"))
                    if peer_margin is not None and margin is not None and peer_margin >= margin:
                        runner_up = True
                        break
                if runner_up:
                    classification = "CLUSTER_RESERVE"
                    desired = {"SC_PASS", "RA_CLUSTER_RESERVE"} | cat_tags
                else:
                    classification = "PRECHECK_USEFUL"
                    desired = ({"Useful", "ATOM_Useful"} if atom else {"Useful"}) | cat_tags
                    if useful_pool is not None and aid not in useful_pool.setdefault(region, []):
                        useful_pool[region].append(aid)

            merged_tags = list(dict.fromkeys(
                [tag for tag in old_tags if tag not in RA_TAGS and not tag.startswith("RA_CAT_")] + sorted(desired)
            ))
            alias = format_sc_pc_alias(sc_val, pc_val)
            target: dict[str, object] = {}
            if set(merged_tags) != set(old_tags):
                target["tags"] = merged_tags
            if alias != details.get("name"):
                target["name"] = alias
            sync_state = "UNCHANGED"
            if target:
                decision = verified_tag_patch(live, aid, target, {"sc": sc_val, "pc": pc_val})
                sync_state = decision.state
            ev = read_json(row["evidence_json"], {}) if row["evidence_json"] else {}
            ev.update(
                sc=sc_val, pc=pc_val, pc_observed_at_utc=saved["observed_at_utc"],
                pc_source="MANAGED_PC_REFRESH", pc_histogram=pc_hist,
                alpha_type=type_res.alpha_type, alpha_type_source=type_res.source,
                alpha_type_votes=dict(type_res.votes), categories=categories, margin=margin,
                precheck_tagged=(classification == "PRECHECK_USEFUL"),
                precheck_classification=classification, precheck_tag_sync=sync_state,
            )
            if isinstance(details.get("classifications"), list):
                ev["classifications"] = details["classifications"]
            if row["final_state"] is not None:
                _store(db, day, aid, row["final_state"], ev)
            tagged[aid] = {
                "classification": classification, "sc": round(sc_val, 4), "pc": round(pc_val, 4),
                "alias": alias, "tags": merged_tags, "tag_sync": sync_state,
                "alpha_type": "ATOM" if atom else "RA", "margin": margin,
            }
        db.execute("PRAGMA wal_checkpoint(PASSIVE)")
    return {"state": "PRECHECK_TAGGED_OUTSIDE_CHECK_WINDOW", "ny_day": day, "tagged": tagged, "errors": errors}
