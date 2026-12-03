"""Additive SQLite storage for screening and its source checkpoints."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from wq_research_v2.alpha_screen_rules import Decision, RULE_VERSION

STAGES = ("ra_hard", "ra_sc", "ra_pc", "ra_final", "atom", "ppa", "tag_sync")
PAGE_SIZE = 256
LEDGER_ROWS = """
SELECT task_id AS source_key, status, alpha_id, expression, settings_json, simulation_mode, region, universe, delay,
       completed_at_utc, checks_json, sharpe, fitness, margin, turnover, returns, active_years, max_flat_streak_days
FROM sim_tasks WHERE task_id > ? ORDER BY task_id LIMIT ?
"""
ARCHIVE_ROWS = """
SELECT a.alpha_id AS source_key, a.alpha_id, a.status, a.stage, a.type, a.date_created, a.date_submitted,
       a.regular_code AS expression, a.description, d.region, d.universe, d.delay,
       d.instrument_type, d.max_trade, d.neutralization, s.sharpe, s.fitness, s.margin, s.turnover
FROM alphas a LEFT JOIN alpha_settings d USING(alpha_id) LEFT JOIN alpha_is_stats s USING(alpha_id)
WHERE a.alpha_id > ? ORDER BY a.alpha_id LIMIT ?
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def encode(data) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)


def read_database(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=15)


def read_json(value: str | None, fallback):
    if not value:
        return fallback
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return fallback
    return parsed if isinstance(parsed, type(fallback)) else fallback


class ScreenStore:
    def __init__(self, path: Path, *, read_only: bool = False):
        self.db = read_database(path) if read_only else sqlite3.connect(path, timeout=15)
        self.db.row_factory = sqlite3.Row
        if read_only:
            return
        self.db.executescript("""
        PRAGMA journal_mode = WAL;
        PRAGMA synchronous = NORMAL;
        PRAGMA foreign_keys = ON;
        CREATE TABLE IF NOT EXISTS screen_runs (
            run_id INTEGER PRIMARY KEY, options_json TEXT NOT NULL, rule_version TEXT NOT NULL,
            phase TEXT NOT NULL, alpha_cursor TEXT NOT NULL DEFAULT '', started_at_utc TEXT NOT NULL,
            updated_at_utc TEXT NOT NULL, finished_at_utc TEXT
        );
        CREATE TABLE IF NOT EXISTS screen_cursors (
            run_id INTEGER NOT NULL REFERENCES screen_runs(run_id), source TEXT NOT NULL,
            source_path TEXT NOT NULL, source_cursor TEXT NOT NULL DEFAULT '',
            expected INTEGER NOT NULL, processed INTEGER NOT NULL DEFAULT 0,
            completed INTEGER NOT NULL DEFAULT 0, observed_at_utc TEXT NOT NULL,
            PRIMARY KEY (run_id, source)
        );
        CREATE TABLE IF NOT EXISTS screen_inputs (
            source TEXT NOT NULL, source_key TEXT NOT NULL, alpha_id TEXT,
            priority INTEGER NOT NULL, disposition TEXT NOT NULL, payload_json TEXT NOT NULL,
            first_seen_at_utc TEXT NOT NULL, updated_at_utc TEXT NOT NULL, seen_run_id INTEGER NOT NULL,
            PRIMARY KEY (source, source_key)
        );
        CREATE INDEX IF NOT EXISTS screen_inputs_alpha ON screen_inputs(alpha_id, priority DESC, source, source_key);
        CREATE TABLE IF NOT EXISTS screen_candidates (
            alpha_id TEXT PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES screen_runs(run_id),
            disposition TEXT NOT NULL, payload_json TEXT NOT NULL, observed_at_utc TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS screen_candidates_run ON screen_candidates(run_id, disposition, alpha_id);
        CREATE TABLE IF NOT EXISTS screen_reads (
            alpha_id TEXT NOT NULL, endpoint TEXT NOT NULL, state TEXT NOT NULL, payload_json TEXT NOT NULL,
            source_revision TEXT NOT NULL, attempts INTEGER NOT NULL, http_status INTEGER,
            observed_at_utc TEXT NOT NULL, eligible_after_utc TEXT,
            PRIMARY KEY (alpha_id, endpoint)
        );
        """)
        for stage in STAGES:
            self.db.executescript(f"""
            CREATE TABLE IF NOT EXISTS screen_{stage} (
                id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES screen_runs(run_id),
                rule_version TEXT NOT NULL, alpha_id TEXT NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL,
                evidence_json TEXT NOT NULL, tags_json TEXT NOT NULL, first_recorded_at_utc TEXT NOT NULL,
                entered_at_utc TEXT NOT NULL, observed_at_utc TEXT NOT NULL, decided_at_utc TEXT NOT NULL,
                checked_run_id INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS screen_{stage}_alpha ON screen_{stage}(alpha_id, id DESC);
            CREATE INDEX IF NOT EXISTS screen_{stage}_checked_run ON screen_{stage}(checked_run_id, state);
            """)

    def close(self) -> None:
        self.db.close()

    def begin(self, options: dict) -> int:
        options_json = encode(options)
        row = self.db.execute("SELECT * FROM screen_runs ORDER BY run_id DESC LIMIT 1").fetchone()
        if row and row["phase"] != "DONE" and row["options_json"] == options_json and row["rule_version"] == RULE_VERSION:
            return row["run_id"]
        with self.db:
            cur = self.db.execute("""
                INSERT INTO screen_runs(options_json,rule_version,phase,started_at_utc,updated_at_utc)
                VALUES (?,?, 'IMPORT', ?,?)
            """, (options_json, RULE_VERSION, utc_now(), utc_now()))
        return cur.lastrowid

    def run(self, run_id: int) -> sqlite3.Row:
        return self.db.execute("SELECT * FROM screen_runs WHERE run_id=?", (run_id,)).fetchone()

    def phase(self, run_id: int, phase: str, cursor: str | None = None) -> None:
        now = utc_now()
        self.db.execute("""
            UPDATE screen_runs SET phase=?, alpha_cursor=coalesce(?,alpha_cursor), updated_at_utc=?, finished_at_utc=? WHERE run_id=?
        """, (phase, cursor, now, now if phase == "DONE" else None, run_id))

    def import_source(self, run_id: int, source: str, path: Path) -> None:
        table, query = ("sim_tasks", LEDGER_ROWS) if source == "ledger" else ("alphas", ARCHIVE_ROWS)
        with closing(read_database(path)) as origin:
            origin.row_factory = sqlite3.Row
            with self.db:
                expected = origin.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                self.db.execute("""INSERT OR IGNORE INTO screen_cursors
                    (run_id,source,source_path,expected,observed_at_utc) VALUES (?,?,?,?,?)""",
                    (run_id, source, str(path.resolve()), expected, utc_now()))
            cursor = self.db.execute("SELECT * FROM screen_cursors WHERE run_id=? AND source=?", (run_id, source)).fetchone()
            if cursor["completed"]:
                return
            current_key = cursor["source_cursor"]
            while rows := origin.execute(query, (current_key, PAGE_SIZE)).fetchall():
                now = utc_now()
                with self.db:
                    for row in rows:
                        payload, priority, disposition = source_payload(origin, source, dict(row))
                        self.db.execute("""
                            INSERT INTO screen_inputs VALUES (?,?,?,?,?,?,?,?,?)
                            ON CONFLICT(source,source_key) DO UPDATE SET alpha_id=excluded.alpha_id,
                                priority=excluded.priority, disposition=excluded.disposition,
                                payload_json=excluded.payload_json, seen_run_id=excluded.seen_run_id,
                                updated_at_utc=CASE WHEN screen_inputs.payload_json<>excluded.payload_json
                                                    THEN excluded.updated_at_utc ELSE screen_inputs.updated_at_utc END
                        """, (source, row["source_key"], row["alpha_id"], priority, disposition, encode(payload), now, now, run_id))
                    current_key = rows[-1]["source_key"]
                    self.db.execute("""UPDATE screen_cursors SET source_cursor=?,processed=processed+?
                                       WHERE run_id=? AND source=?""", (current_key, len(rows), run_id, source))
                    self.phase(run_id, "IMPORT")
            with self.db:
                self.db.execute("UPDATE screen_cursors SET completed=1 WHERE run_id=? AND source=?", (run_id, source))

    def input_page(self, run_id: int, after: str) -> list[sqlite3.Row]:
        return self.db.execute("""
            SELECT i.* FROM screen_inputs i WHERE i.seen_run_id=? AND i.alpha_id > ? AND i.rowid = (
                SELECT j.rowid FROM screen_inputs j WHERE j.alpha_id=i.alpha_id AND j.seen_run_id=i.seen_run_id
                ORDER BY j.priority DESC, j.source, j.source_key LIMIT 1
            ) ORDER BY i.alpha_id LIMIT ?
        """, (run_id, after, PAGE_SIZE)).fetchall()

    def candidate(self, run_id: int, alpha_id: str, disposition: str, payload: dict) -> None:
        self.db.execute("""INSERT INTO screen_candidates VALUES (?,?,?,?,?)
            ON CONFLICT(alpha_id) DO UPDATE SET run_id=excluded.run_id, disposition=excluded.disposition,
            payload_json=excluded.payload_json, observed_at_utc=excluded.observed_at_utc""",
            (alpha_id, run_id, disposition, encode(payload), utc_now()))

    def latest(self, stage: str, alpha_id: str) -> sqlite3.Row | None:
        return self.db.execute(f"SELECT * FROM screen_{stage} WHERE alpha_id=? ORDER BY id DESC LIMIT 1", (alpha_id,)).fetchone()

    def decision(self, run_id: int, stage: str, alpha_id: str, result: Decision, *,
                 entered_at: str | None = None, observed_at: str | None = None) -> None:
        previous = self.latest(stage, alpha_id)
        now = utc_now()
        evidence = encode(result.evidence)
        tags = encode(result.tags)
        if previous and tuple(previous[k] for k in ("state", "reason", "evidence_json", "tags_json", "rule_version")) == (
            result.state, result.reason, evidence, tags, RULE_VERSION
        ):
            self.db.execute(f"UPDATE screen_{stage} SET checked_run_id=?, observed_at_utc=? WHERE id=?",
                            (run_id, observed_at or now, previous["id"]))
            return
        first = previous["first_recorded_at_utc"] if previous else now
        self.db.execute(f"""INSERT INTO screen_{stage}
            (run_id,rule_version,alpha_id,state,reason,evidence_json,tags_json,first_recorded_at_utc,
             entered_at_utc,observed_at_utc,decided_at_utc,checked_run_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (run_id, RULE_VERSION, alpha_id, result.state, result.reason, evidence, tags, first,
             entered_at or now, observed_at or now, now, run_id))

    def status(self) -> dict:
        run = self.db.execute("SELECT * FROM screen_runs ORDER BY run_id DESC LIMIT 1").fetchone()
        if run is None:
            return {"run": None}
        run_id = run["run_id"]
        return {"run": dict(run),
                "sources": [dict(row) for row in self.db.execute("SELECT * FROM screen_cursors WHERE run_id=?", (run_id,))],
                "input_counts": dict(self.db.execute("SELECT disposition,count(*) FROM screen_inputs WHERE seen_run_id=? GROUP BY disposition", (run_id,))),
                "candidates": dict(self.db.execute("SELECT disposition,count(*) FROM screen_candidates WHERE run_id=? GROUP BY disposition", (run_id,))),
                "stages": {stage: dict(self.db.execute(f"""SELECT item.state,count(*) FROM screen_{stage} item
                           WHERE item.checked_run_id=? AND item.id=(SELECT max(last.id) FROM screen_{stage} last
                           WHERE last.alpha_id=item.alpha_id) GROUP BY item.state""", (run_id,)))
                           for stage in STAGES}}


def source_payload(origin: sqlite3.Connection, source: str, row: dict) -> tuple[dict, int, str]:
    if source == "ledger":
        mode = row["simulation_mode"]
        complete = row["status"] == f"COMPLETED_{mode}"
        settings = {key: row[key] for key in ("region", "universe", "delay")}
        settings.update(read_json(row["settings_json"], {}))
        payload = {"expression": row["expression"], "settings": settings,
                   "mode": mode if complete else None, "source_status": row["status"], "at": row["completed_at_utc"],
                   "is": {key: row[key] for key in ("sharpe", "fitness", "margin", "turnover", "returns")},
                   "checks": read_json(row["checks_json"], []),
                   "active_years": row["active_years"], "max_flat_streak_days": row["max_flat_streak_days"]}
        rank = 3 if complete and mode == "FULL" else (1 if complete else 0)
        return payload, rank, row["status"]
    alpha_id = row["alpha_id"]
    checks = [dict(item) for item in origin.execute("""SELECT name,result,value,limit_val AS 'limit'
                                         FROM alpha_is_checks WHERE alpha_id=?""", (alpha_id,))]
    classifications = [dict(item) for item in origin.execute("""SELECT class_id AS id
                                        FROM alpha_classifications WHERE alpha_id=?""", (alpha_id,))]
    return {"expression": row["expression"], "settings": {
                "region": row["region"], "universe": row["universe"], "delay": row["delay"],
                "maxTrade": row["max_trade"], "instrumentType": row["instrument_type"],
                "neutralization": row["neutralization"]}, "is": {key: row[key] for key in ("sharpe", "fitness", "turnover", "margin")},
            "mode": None, "source_status": row["status"], "platform_status": row["status"], "alpha_type": row["type"],
            "submitted_at": row["date_submitted"], "at": row["date_created"], "checks": checks,
            "description": row["description"], "classifications": classifications}, 0, row["status"] or "UNKNOWN"
