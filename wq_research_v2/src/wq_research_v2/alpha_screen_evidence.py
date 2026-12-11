"""Serial platform access, cooldowns, and evidence reads for the inventory screen."""

import time
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from math import ceil, isfinite
from typing import Any

import requests

from wq_research_v2.alpha_screen_rules import ATOM_GROUPS, SC_LIMIT, Decision, Structure, check_rows, correlation, number
from wq_research_v2.alpha_screen_store import ScreenStore, encode, read_json
from wq_research_v2.auth_session import BrainAuthenticationError
from wq_research_v2.sc_local import LocalSCEngine, parse_brain_pnl_payload

READ_COOLDOWN_SECONDS = 300
EVIDENCE_TTL_MINUTES = 30
BUSY_DELAY_SECONDS = 10
# PC（/correlations/prod）是异步计算，高峰期可能超过 10 分钟才出结果。
# 按 attempts 递增退避重试，总覆盖 15+30+60+120+180*4 = 945s ≈ 15.75 分钟。
PC_READ_BACKOFF = (15, 30, 60, 120, 180, 180, 180, 180)
PC_READ_MAX_ATTEMPTS = 9
# PnL（/recordsets/pnl）首次访问常返回 200 空体，通常 1–5s 内就绪；短退避防止 300s 冷却阻塞打标。
PNL_READ_BACKOFF = (2, 3, 5, 10, 15)
PNL_READ_MAX_ATTEMPTS = 6


class ScreenEvidence:
    def __init__(self, store: ScreenStore, client: Any, cache: LocalSCEngine, *, pace=1.0, deadline: datetime | None = None):
        self.store = store
        self.client = client
        self.cache = cache
        self.pace = pace
        self.last_request = 0.0
        self.paused_until = 0.0
        self.network_available = getattr(client, "network_available", None)
        self.detail_reads = 0
        self.pool_fresh = False
        self.pool_synced_at: datetime | None = None
        self.metadata: dict[tuple[str, ...], str | None] = {}
        self.deadline = deadline

    def get(self, endpoint: str, **kwargs):
        return self._send(self.client.get, endpoint, **kwargs)

    def patch(self, endpoint: str, **kwargs):
        return self._send(self.client.patch, endpoint, **kwargs)

    def _send(self, method, endpoint: str, **kwargs):
        wait = max(self.last_request + self.pace, self.paused_until) - time.monotonic()
        if self.deadline is not None:
            remaining = (self.deadline - datetime.now(timezone.utc)).total_seconds() - max(wait, 0)
            if remaining <= 1:
                raise requests.Timeout("Screening deadline reached")
            kwargs["timeout"] = min(kwargs.get("timeout", 30), remaining)
        if wait > 0:
            time.sleep(wait)
        self.last_request = time.monotonic()
        try:
            if self.network_available is not None and not self.network_available.is_set():
                self.client.authenticate(force=True)
            result = method(endpoint, **kwargs)
        except BrainAuthenticationError as error:
            result = error.response
            if result.status_code != 429 and result.status_code < 500:
                raise
        except requests.RequestException:
            self.paused_until = time.monotonic() + BUSY_DELAY_SECONDS
            raise
        if result.status_code == 429 or result.status_code >= 500:
            self.paused_until = time.monotonic() + self._busy_delay(result)
        return result

    @staticmethod
    def _busy_delay(result) -> int:
        retry = result.headers.get("Retry-After", "")
        minimum = READ_COOLDOWN_SECONDS if result.status_code == 429 else BUSY_DELAY_SECONDS
        if not retry:
            return minimum
        try:
            seconds = float(retry)
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(retry)
                seconds = (retry_at - datetime.now(timezone.utc)).total_seconds() if retry_at.tzinfo else 0
            except (ValueError, TypeError, OverflowError):
                return minimum
        return max(minimum, ceil(seconds)) if isfinite(seconds) else minimum

    @staticmethod
    def _retry_after_seconds(result) -> int | None:
        """Return the platform's Retry-After (seconds) if present, else None."""
        headers = getattr(result, "headers", None) or {}
        raw = headers.get("Retry-After", "")
        try:
            seconds = float(raw)
        except (TypeError, ValueError):
            return None
        return int(seconds) if seconds > 0 else None

    def request(self, endpoint: str, **kwargs) -> tuple[int | None, dict, int]:
        try:
            result = self.get(endpoint, timeout=30, **kwargs)
        except requests.RequestException:
            return None, {}, READ_COOLDOWN_SECONDS
        cooldown = max(READ_COOLDOWN_SECONDS, self._busy_delay(result))
        if not result.ok or not result.text.strip():
            return result.status_code, {}, cooldown
        try:
            data = result.json()
        except ValueError:
            data = {}
        return result.status_code, data if isinstance(data, dict) else {}, cooldown

    def final_checks(self, endpoint: str) -> tuple[int | None, list[dict]]:
        code = None
        while True:
            try:
                result = self.get(endpoint, timeout=30, allow_reauth=False)
            except requests.RequestException:
                return code, []
            code = result.status_code
            checks = check_rows(read_json(result.text, {})) if result.ok else []
            retry_after = self._retry_after_seconds(result)
            if checks or code != 200 or not retry_after:
                return code, checks
            self.paused_until = max(self.paused_until, time.monotonic() + retry_after)

    def read(self, alpha_id: str, kind: str, source_revision: str) -> dict:
        db = self.store.db
        saved = db.execute("SELECT * FROM screen_reads WHERE alpha_id=? AND endpoint=?", (alpha_id, kind)).fetchone()
        now = datetime.now(timezone.utc)
        attempts = 0
        if saved and saved["source_revision"] == source_revision:
            if saved["state"] == "OK" and now < datetime.fromisoformat(saved["observed_at_utc"]) + timedelta(minutes=EVIDENCE_TTL_MINUTES):
                return read_json(saved["payload_json"], {})
            if saved["state"] == "UNOBSERVED":
                return {}
            if saved["state"] == "PENDING":
                if now < datetime.fromisoformat(saved["eligible_after_utc"]):
                    return {}
                attempts = saved["attempts"]
        suffix = {"detail": "", "check": "/check", "pc": "/correlations/prod", "ppac": "/correlations/power-pool", "pnl": "/recordsets/pnl"}[kind]
        if kind == "detail":
            self.detail_reads += 1
        code, data, cooldown = self.request(f"/alphas/{alpha_id}{suffix}")
        observed = datetime.now(timezone.utc)
        usable = {
            "detail": lambda: data.get("id") == alpha_id and bool(data.get("settings")),
            "check": lambda: bool(check_rows(data)),
            "pc": lambda: number(data.get("max")) is not None,
            "ppac": lambda: number(data.get("max")) is not None,
            "pnl": lambda: bool(data.get("records")),
        }[kind]()
        if usable and kind == "pnl":
            dates, values = parse_brain_pnl_payload(data)
            if dates:
                self.cache.save_pnl(alpha_id, dates, values)
            data = {"cached_rows": len(dates)}
            usable = bool(dates)
        attempts += 1
        max_attempts = 2
        if kind == "pc" and not usable and code == 200:
            # 200 空体 = PC 异步计算未完成，按 attempts 递增退避，覆盖约 5 分钟计算窗口
            cooldown = PC_READ_BACKOFF[min(attempts - 1, len(PC_READ_BACKOFF) - 1)]
            max_attempts = PC_READ_MAX_ATTEMPTS
        elif kind == "pnl" and not usable and code == 200 and not data:
            cooldown = PNL_READ_BACKOFF[min(attempts - 1, len(PNL_READ_BACKOFF) - 1)]
            max_attempts = PNL_READ_MAX_ATTEMPTS
        state = "OK" if usable else ("PENDING" if attempts < max_attempts else "UNOBSERVED")
        with db:
            db.execute("""INSERT INTO screen_reads VALUES (?,?,?,?,?,?,?,?,?)
                ON CONFLICT(alpha_id,endpoint) DO UPDATE SET state=excluded.state,payload_json=excluded.payload_json,
                source_revision=excluded.source_revision,attempts=excluded.attempts,http_status=excluded.http_status,
                observed_at_utc=excluded.observed_at_utc,eligible_after_utc=excluded.eligible_after_utc""",
                (alpha_id, kind, state, encode(data if usable else {}), source_revision, attempts, code, observed.isoformat(),
                 (observed + timedelta(seconds=cooldown)).isoformat() if state == "PENDING" else None))
        return data if usable else {}

    def fields(self, structure: Structure, settings: dict) -> dict[str, str | None]:
        region, universe = settings.get("region"), settings.get("universe")
        instrument = settings.get("instrumentType") or "EQUITY"
        result = {}
        for name in sorted(set(structure.fields) - ATOM_GROUPS):
            key = (instrument, region, universe, name)
            if key not in self.metadata:
                cached = self.store.db.execute("""SELECT DISTINCT dataset_id FROM field_profiles
                    WHERE region=? AND universe=? AND delay=1 AND field_id=?""", (region, universe, name)).fetchall() if (
                    self.store.db.execute("SELECT 1 FROM sqlite_master WHERE name='field_profiles'").fetchone()
                ) else []
                if len(cached) == 1:
                    self.metadata[key] = cached[0][0]
                else:
                    _, data, _ = self.request("/data-fields", params={"instrumentType": instrument, "region": region,
                        "universe": universe, "delay": 1, "search": name, "limit": 50})
                    found = {(item.get("dataset") or {}).get("id") for item in data.get("results", []) if item.get("id") == name}
                    self.metadata[key] = next(iter(found)) if len(found) == 1 else None
            result[name] = self.metadata[key]
        return result

    def sc(self, alpha_id: str, region: str, revision: str) -> Decision:
        now = datetime.now(timezone.utc)
        if self.pool_synced_at is None or now >= self.pool_synced_at + timedelta(minutes=EVIDENCE_TTL_MINUTES):
            self.pool_fresh = False
            try:
                self.pool_fresh = self.cache.sync_os_alphas(self, pnl_attempts=1)["complete"]
            except (requests.RequestException, ValueError):
                self.pool_fresh = False
            self.pool_synced_at = now
        if not self.pool_fresh:
            return Decision("PENDING", "OS_CACHE_SYNC_UNCONFIRMED")
        pnl = self.pnl(alpha_id, revision)
        if pnl is None:
            return Decision("PENDING", "CANDIDATE_PNL_UNOBSERVED")
        result = self.cache.evaluate_sc(alpha_id, region, pnl, pool_mode="REGULAR_ALL", raw_precision=True)
        return correlation(result.max_corr, SC_LIMIT, {**asdict(result), "pool_verified_at": self.pool_synced_at.isoformat()})

    def pnl(self, alpha_id: str, revision: str):
        pnl = self.cache.get_cached_pnl(alpha_id)
        if pnl is not None:
            return pnl
        for _ in range(PNL_READ_MAX_ATTEMPTS):
            self.read(alpha_id, "pnl", revision)
            pnl = self.cache.get_cached_pnl(alpha_id)
            if pnl is not None:
                return pnl
            saved = self.store.db.execute(
                "SELECT state, http_status, payload_json, eligible_after_utc FROM screen_reads "
                "WHERE alpha_id=? AND endpoint='pnl' AND source_revision=?",
                (alpha_id, revision),
            ).fetchone()
            if (saved is None or saved["state"] != "PENDING" or saved["http_status"] != 200
                    or read_json(saved["payload_json"], {}) != {} or not saved["eligible_after_utc"]):
                break
            eligible_at = datetime.fromisoformat(saved["eligible_after_utc"])
            now = datetime.now(timezone.utc)
            wait = (eligible_at - now).total_seconds()
            if wait > 15:
                break
            if self.deadline is not None and now + timedelta(seconds=max(0.0, wait) + 1.0) >= self.deadline:
                break
            if wait > 0:
                time.sleep(wait + 0.05)
        return None

    def current_useful(self) -> dict[str, list[str]] | None:
        by_region = {}
        for offset in range(0, 2000, 100):
            _, data, _ = self.request("/users/self/alphas", params={"stage": "IS", "status": "UNSUBMITTED",
                "settings.delay": 1, "tag": "Useful", "limit": 100, "offset": offset})
            rows = data.get("results")
            if not isinstance(rows, list):
                return None
            for item in rows:
                settings = item.get("settings") or {}
                if ("Useful" not in (item.get("tags") or []) or not item.get("id")
                        or not settings.get("region") or settings.get("delay") != 1):
                    return None
                by_region.setdefault(settings["region"], []).append(item["id"])
            if len(rows) < 100:
                return by_region
        return None
