"""Full inventory pass, live checks, and verified project-tag synchronization."""

import hashlib
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import requests

from wq_research_v2.alpha_screen_evidence import EVIDENCE_TTL_MINUTES, ScreenEvidence
from wq_research_v2.alpha_screen_rules import (
    ATOM_CLASS, PAIR_LIMIT, PC_LIMIT, TERMINAL_EXCLUDED, Decision, Structure, atom_final, atom_precheck,
    check_rows, classes, correlation, number, ppa_final, ppa_precheck, prescreen, ra_final, ra_hard,
)
from wq_research_v2.alpha_screen_store import ScreenStore, encode, read_json, utc_now
from wq_research_v2.expr_validator import ExprValidator, normalize_expression
from wq_research_v2.pc_poller import parse_pc_histogram_records
from wq_research_v2.sc_local import LocalSCEngine
from wq_research_v2.tagger import format_sc_pc_alias

PROJECT_TAGS = {"Useful", "SC_PASS", "ATOM_Useful", "PPA_Useful"}


def revision_for(payload: dict) -> str:
    return hashlib.sha256(encode(payload).encode()).hexdigest()


def is_submitted(detail: dict) -> bool:
    return bool(detail.get("dateSubmitted") or detail.get("submitted_at")) or (
        detail.get("status") or detail.get("platform_status")
    ) in {"ACTIVE", "SUBMITTED", "ARCHIVED", "DELETED"}


def verified_tag_patch(live, alpha_id: str, target: dict, evidence: dict) -> Decision:
    endpoint = f"/alphas/{alpha_id}"
    code = None
    try:
        code = live.patch(endpoint, explicit_user_confirmed=True, json=target, timeout=30).status_code
    except requests.RequestException:
        pass
    if code == 429:
        return Decision("PENDING_READBACK", "PATCH_RATE_LIMITED", {**evidence, "http_status": code})
    _, updated, _ = live.request(endpoint)
    verified = tag_readback_matches(alpha_id, target, updated)
    return Decision("SYNCED" if verified else "PENDING_READBACK", "READBACK_MATCHED" if verified else "PATCH_UNVERIFIED",
                    {**evidence, "http_status": code, "readback_tags": updated.get("tags"), "readback_name": updated.get("name")})


def tag_readback_matches(alpha_id: str, target: dict, updated: dict) -> bool:
    return updated.get("id") == alpha_id and all(
        isinstance(updated.get(key), list) and set(updated[key]) == set(value)
        if key == "tags" else updated.get(key) == value for key, value in target.items()
    )


class BatchScreen:
    def __init__(self, store: ScreenStore, evidence: ScreenEvidence | None, themes: dict, max_live: int):
        self.store = store
        self.live = evidence
        self.themes = themes
        self.max_live = max_live
        self.validator = ExprValidator()

    def scan(self, sources: dict, options: dict, *, apply_tags: bool, on_progress: Callable[[], None] | None = None) -> int:
        run = self.store.begin(options)
        self.advance(run, sources, apply_tags=apply_tags, on_progress=on_progress)
        self.store.db.execute("PRAGMA wal_checkpoint(PASSIVE)")
        return run

    def advance(self, run: int, sources: dict, *, apply_tags: bool, on_progress: Callable[[], None] | None) -> None:
        db = self.store.db
        state = self.store.run(run)
        if state["phase"] == "IMPORT":
            for source, path in sources.items():
                self.store.import_source(run, source, path)
            with db:
                self.store.phase(run, "EVALUATE")
        state = self.store.run(run)
        if state["phase"] == "EVALUATE":
            cursor = state["alpha_cursor"]
            while rows := self.store.input_page(run, cursor):
                for row in rows:
                    if self.live and self.max_live and self.live.detail_reads >= self.max_live:
                        return
                    alpha_id = row["alpha_id"]
                    self.evaluate(run, alpha_id, row)
                    cursor = alpha_id
                    if on_progress:
                        on_progress()
            with db:
                self.store.phase(run, "POOL")
        if self.store.run(run)["phase"] == "POOL":
            if self.live:
                self.refresh_stale_candidates(run)
            self.pool(run)
            with db:
                self.store.phase(run, "TAGS")
        if self.store.run(run)["phase"] == "TAGS":
            self.sync_tags(run, apply_tags=apply_tags)
            with db:
                self.store.phase(run, "DONE")

    def evaluate(self, run: int, alpha_id: str, row, *, checkpoint: bool = True) -> None:
        entered = {"ra_hard": utc_now()}
        payload = read_json(row["payload_json"], {})
        revision = revision_for(payload)
        # 墓碑：上一轮已终态排除且 revision 未变，直接复用上轮结论跳过（省 detail/check 拉取）。
        existing = self.store.db.execute(
            "SELECT disposition, payload_json FROM screen_candidates WHERE alpha_id=?", (alpha_id,)
        ).fetchone()
        if existing and existing["disposition"] in TERMINAL_EXCLUDED:
            prev = read_json(existing["payload_json"], {})
            if prev.get("revision") == revision:
                with self.store.db:
                    self.store.candidate(run, alpha_id, existing["disposition"], prev)
                    if checkpoint:
                        self.store.phase(run, "EVALUATE", alpha_id)
                return
        settings = payload["settings"]
        disposition = "FULL" if payload["mode"] == "FULL" else ("QUICK" if payload["mode"] == "QUICK" else "PENDING_MODE")
        if is_submitted(payload):
            disposition = "ALREADY_SUBMITTED_OR_ARCHIVED"
        elif settings.get("delay") is not None and settings.get("delay") != 1:
            disposition = "OUTSIDE_D1"
        elif payload.get("alpha_type") not in {None, "REGULAR"}:
            disposition = "OUTSIDE_REGULAR_TYPE"
        detail = {**payload, "regular": {"code": payload["expression"]}}
        historic_sharpe = number((payload.get("is") or {}).get("sharpe"))
        # 预筛：在拉取 live 详情前，用历史证据直接排除低夏普与厂字型（省 API 与硬检）
        if disposition == "FULL":
            pre = prescreen(detail)
            if pre is not None:
                with self.store.db:
                    self.store.candidate(run, alpha_id, pre.state, {
                        "expression": payload["expression"], "settings": settings,
                        "is": payload.get("is") or {}, "source": row["source"],
                        "source_key": row["source_key"],
                        "source_observed_at": payload.get("at") or row["updated_at_utc"],
                        "revision": revision, "errors": [],
                        "prescreen": {"reason": pre.reason, **pre.evidence}})
                    if checkpoint:
                        self.store.phase(run, "EVALUATE", alpha_id)
                return
        action_states = {"FULL", "PENDING_MODE"}
        live_detail = {}
        if self.live and disposition in action_states and (
            disposition == "FULL" or (row["source"] == "archive" and historic_sharpe is not None and historic_sharpe >= 1.0)
        ):
            live_detail = self.live.read(alpha_id, "detail", revision)
        if live_detail:
            detail = live_detail
            settings = detail["settings"]
            if is_submitted(detail):
                disposition = "ALREADY_SUBMITTED_OR_ARCHIVED"
            elif detail.get("hidden") is True:
                disposition = "EXCLUDED_HIDDEN"
            elif detail.get("type") not in {None, "REGULAR"}:
                disposition = "OUTSIDE_REGULAR_TYPE"
            elif settings.get("delay") != 1:
                disposition = "OUTSIDE_D1" if settings.get("delay") is not None else "PENDING_SETTINGS"
            elif settings.get("simulationMode") in {"FULL", "QUICK"}:
                disposition = settings["simulationMode"]
        expression = (detail.get("regular") or {}).get("code")
        if disposition == "FULL" and (not expression or not settings.get("region") or not settings.get("universe") or settings.get("delay") != 1):
            disposition = "PENDING_SETTINGS"
        if disposition == "FULL" and settings.get("region") == "ASI" and settings.get("maxTrade") != "ON":
            disposition = "EXCLUDED_ASI_MAX_TRADE"
        report = self.validator.validate(expression, settings) if disposition == "FULL" else None
        if report and not report.valid:
            disposition = "EXCLUDED_EXPRESSION"
        if disposition == "FULL" and live_detail and payload["mode"] == "FULL" and (
            normalize_expression(expression) != normalize_expression(payload["expression"] or "") or any(
                settings.get(key) != payload["settings"].get(key) for key in ("region", "universe", "delay")
            )
        ):
            disposition = "PENDING_SOURCE_CONFLICT"
        detail_read = self.store.db.execute("SELECT observed_at_utc FROM screen_reads WHERE alpha_id=? AND endpoint='detail'", (alpha_id,)).fetchone() if live_detail else None
        observed = detail_read[0] if detail_read else payload.get("at") or row["updated_at_utc"]
        metadata = {"expression": expression, "settings": settings, "is": detail.get("is") or {},
                    "source": row["source"], "source_key": row["source_key"], "source_observed_at": observed,
                    "revision": revision, "errors": report.errors if report and not report.valid else []}
        if disposition != "FULL":
            with self.store.db:
                self.store.candidate(run, alpha_id, disposition, metadata)
                if checkpoint:
                    self.store.phase(run, "EVALUATE", alpha_id)
            return
        structure = Structure(tuple(report.fields_used), tuple(report.operators_used))
        # Ledger checks are historical, and can pre-screen before any expensive correlation reads.
        base_checks = check_rows(detail)
        atom_class = ATOM_CLASS in classes(detail)
        hard = ra_hard(base_checks, atom=atom_class, region=settings["region"])
        now = datetime.now(timezone.utc)
        ppa = ppa_precheck(structure, detail, base_checks, self.themes["themes"], now)
        check_result = {}
        if live_detail and detail.get("status") == "UNSUBMITTED" and (
            hard.state != "FAIL" or ppa.state in {"PPA_CHECK", "PENDING_THEME"} and bool(self.themes["themes"])
        ):
            check_result = self.live.read(alpha_id, "check", revision)
        final_checks = check_rows(check_result)
        if final_checks:
            hard = ra_hard(merge_checks(base_checks, final_checks), atom=atom_class, region=settings["region"],
                           precheck=False)
        entered["atom"] = utc_now()
        if atom_class and self.live and live_detail:
            datasets = self.live.fields(structure, settings)
        else:
            datasets = {}
        atom_pre = atom_precheck(structure, datasets, detail, merge_checks(base_checks, final_checks))
        sc = Decision("PENDING", "SC_NOT_OBSERVED_IN_CURRENT_RUN") if hard.state == "PASS" else Decision("NOT_REACHED", "RA_HARD_NOT_PASSED")
        pc = Decision("NOT_REACHED", "SC_NOT_PASSED")
        entered["ra_sc"] = utc_now()
        if final_checks and hard.state == "PASS":
            sc = self.live.sc(alpha_id, settings["region"], revision)
            if sc.state == "PASS":
                entered["ra_pc"] = utc_now()
                data = self.live.read(alpha_id, "pc", revision)
                pc = correlation(data.get("max"), PC_LIMIT, {"histogram": parse_pc_histogram_records(data)})
        entered["ra_final"] = utc_now()
        ra = ra_final(final_checks, hard, sc, pc)
        atom = atom_final(atom_pre, hard, sc, pc, final_checks)
        entered["ppa"] = utc_now()
        ppa = ppa_precheck(structure, detail, merge_checks(base_checks, final_checks), self.themes["themes"], now)
        if ppa.state == "PPA_CHECK":
            data = self.live.read(alpha_id, "ppac", revision) if final_checks else {}
            ppac = correlation(data.get("max"), 0.50, {"source": "POWER_POOL_CORRELATION"})
            ppa = ppa_final(ppa, detail, final_checks, ppac, ra, atom, self.themes["pure_quota"], now)
        with self.store.db:
            self.store.candidate(run, alpha_id, disposition, metadata)
            request_at = dict(self.store.db.execute("SELECT endpoint, observed_at_utc FROM screen_reads WHERE alpha_id=? AND source_revision=?",
                                                   (alpha_id, revision))) if self.live else {}
            stage_observed = {"ra_hard": request_at.get("check"), "ra_pc": request_at.get("pc"),
                              "ra_final": request_at.get("check"), "atom": request_at.get("check"), "ppa": request_at.get("ppac")}
            if sc.evidence.get("pool_verified_at"):
                stage_observed["ra_sc"] = sc.evidence["pool_verified_at"]
            for stage, decision in (("ra_hard", hard), ("ra_sc", sc), ("ra_pc", pc), ("ra_final", ra), ("atom", atom), ("ppa", ppa)):
                self.store.decision(run, stage, alpha_id, decision, entered_at=entered.get(stage),
                                    observed_at=stage_observed.get(stage) or observed)
            if checkpoint:
                self.store.phase(run, "EVALUATE", alpha_id)

    def evidence_fresh(self, alpha_id: str, kinds: set[str]) -> bool:
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=EVIDENCE_TTL_MINUTES)).isoformat()
        rows = self.store.db.execute("SELECT endpoint, observed_at_utc FROM screen_reads WHERE alpha_id=? AND state='OK'", (alpha_id,))
        return kinds <= {kind for kind, observed in rows if observed >= cutoff}

    def refresh_stale_candidates(self, run: int) -> None:
        rows = self.store.db.execute("""SELECT c.* FROM screen_candidates c WHERE c.run_id=? AND c.disposition='FULL' AND (
            EXISTS(SELECT 1 FROM screen_ra_final r WHERE r.alpha_id=c.alpha_id AND r.checked_run_id=c.run_id AND r.state IN ('POOL_CHECK','PC_RESCUE','READY','CLUSTER_RESERVE')) OR
            EXISTS(SELECT 1 FROM screen_atom a WHERE a.alpha_id=c.alpha_id AND a.checked_run_id=c.run_id AND a.state='READY') OR
            EXISTS(SELECT 1 FROM screen_ppa p WHERE p.alpha_id=c.alpha_id AND p.checked_run_id=c.run_id AND p.state='READY'))""", (run,)).fetchall()
        for row in rows:
            alpha_id = row["alpha_id"]
            ppa = self.store.latest("ppa", alpha_id)
            kinds = {"detail", "check"}
            if ppa and ppa["state"] == "READY" and ppa["checked_run_id"] == run:
                kinds.add("ppac")
            ra = self.store.latest("ra_final", alpha_id)
            atom = self.store.latest("atom", alpha_id)
            if (ra and ra["checked_run_id"] == run and ra["state"] in {"POOL_CHECK", "PC_RESCUE", "READY", "CLUSTER_RESERVE"}) or (
                atom and atom["checked_run_id"] == run and atom["state"] == "READY"
            ):
                kinds.add("pc")
            if self.evidence_fresh(alpha_id, kinds) and ("pc" not in kinds or self.sc_is_current(alpha_id)):
                continue
            meta = read_json(row["payload_json"], {})
            source = self.store.db.execute("SELECT * FROM screen_inputs WHERE source=? AND source_key=?", (meta["source"], meta["source_key"])).fetchone()
            self.evaluate(run, alpha_id, source, checkpoint=False)

    def pool(self, run: int) -> None:
        db = self.store.db
        rows = db.execute("""SELECT c.payload_json,r.* FROM screen_ra_final r
            JOIN screen_candidates c ON c.alpha_id=r.alpha_id
            WHERE r.checked_run_id=? AND r.state IN ('POOL_CHECK','READY','CLUSTER_RESERVE','PENDING_POOL')
            AND r.id=(SELECT max(latest.id) FROM screen_ra_final latest WHERE latest.alpha_id=c.alpha_id)
            AND c.run_id=? AND c.disposition='FULL'
            ORDER BY json_extract(c.payload_json,'$.settings.region'),
              json_extract(c.payload_json,'$.is.margin') DESC, json_extract(c.payload_json,'$.is.sharpe') DESC,
              json_extract(c.payload_json,'$.is.fitness') DESC, c.alpha_id""", (run, run)).fetchall() if self.live else []
        current = self.live.current_useful() if rows else {}
        screened_ids = {row["alpha_id"] for row in rows}
        kept: list[tuple[str, Any]] = []
        current_peers: list[tuple[str, Any]] = []
        incumbents: list[tuple[str, Any]] = []
        region = None
        for row in rows:
            alpha_id = row["alpha_id"]
            meta = read_json(row["payload_json"], {})
            evidence = read_json(row["evidence_json"], {})
            for key in ("winner", "pairwise", "limit", "missing_peers"):
                evidence.pop(key, None)
            revision = meta["revision"]
            if meta["settings"]["region"] != region:
                kept.clear()
                region = meta["settings"]["region"]
                current_peers = [(aid, self.live.pnl(aid, "platform-useful")) for aid in (current or {}).get(region, [])]
                incumbents = [(aid, peer_pnl) for aid, peer_pnl in current_peers if aid not in screened_ids]
            pnl = self.live.pnl(alpha_id, revision)
            margin = number(meta["is"].get("margin"))
            if current is None:
                verdict = Decision("PENDING_POOL", "CURRENT_USEFUL_POOL_NOT_VERIFIED", evidence)
            elif pnl is None or margin is None:
                verdict = Decision("PENDING_POOL", "PNL_OR_MARGIN_UNOBSERVED", evidence)
            elif missing := [aid for aid, peer_pnl in current_peers if aid != alpha_id and (
                peer_pnl is None or pair_value(alpha_id, pnl, aid, peer_pnl, self.live.cache) is None
            )]:
                verdict = Decision("PENDING_POOL", "CURRENT_USEFUL_PAIRWISE_EVIDENCE_MISSING", {**evidence, "missing_peers": missing})
            else:
                peers = [(aid, peer_pnl) for aid, peer_pnl in [*incumbents, *kept] if aid != alpha_id]
                verdict = pool_decision(alpha_id, pnl, peers, self.live.cache, evidence)
                if verdict.evidence.get("winner") in {aid for aid, _ in incumbents}:
                    verdict = Decision("PENDING_POOL", "EXISTING_USEFUL_NEEDS_SCREENING", verdict.evidence)
            with db:
                self.store.decision(run, "ra_final", alpha_id, verdict)
            if verdict.state == "READY":
                kept.append((alpha_id, pnl))
            elif verdict.state == "PENDING_POOL" and alpha_id in (current or {}).get(region, []):
                incumbents.append((alpha_id, pnl))

    def sync_tags(self, run: int, *, apply_tags: bool) -> None:
        db = self.store.db
        query = """SELECT c.alpha_id FROM screen_candidates c
          WHERE c.run_id=? AND c.disposition='FULL' AND (
            EXISTS(SELECT 1 FROM screen_ra_final r WHERE r.alpha_id=c.alpha_id AND r.checked_run_id=? AND r.state IN ('READY','PC_RESCUE','CLUSTER_RESERVE')) OR
            EXISTS(SELECT 1 FROM screen_atom a WHERE a.alpha_id=c.alpha_id AND a.checked_run_id=? AND a.state='READY') OR
            EXISTS(SELECT 1 FROM screen_ppa p WHERE p.alpha_id=c.alpha_id AND p.checked_run_id=? AND p.state='READY') OR
            EXISTS(SELECT 1 FROM screen_ra_hard h JOIN screen_ra_sc s ON s.alpha_id=h.alpha_id
                   JOIN screen_ra_pc p ON p.alpha_id=h.alpha_id WHERE h.alpha_id=c.alpha_id AND h.checked_run_id=?
                   AND s.checked_run_id=? AND p.checked_run_id=? AND h.state='PASS' AND s.state='PASS' AND p.state IN ('PASS','FAIL')))
          ORDER BY EXISTS(SELECT 1 FROM screen_ra_final r WHERE r.alpha_id=c.alpha_id AND r.checked_run_id=c.run_id AND r.state='CLUSTER_RESERVE'),c.alpha_id"""
        for (alpha_id,) in db.execute(query, (run,) * 7).fetchall():
            final = self.store.latest("ra_final", alpha_id)
            tags = set()
            for stage in ("ra_final", "atom", "ppa"):
                row = self.store.latest(stage, alpha_id)
                if row and row["checked_run_id"] == run:
                    tags.update(read_json(row["tags_json"], []))
            hard, sc, pc = (self.store.latest(stage, alpha_id) for stage in ("ra_hard", "ra_sc", "ra_pc"))
            alias = None
            if (all(row and row["checked_run_id"] == run for row in (hard, sc, pc))
                    and hard["state"] == sc["state"] == "PASS" and final["state"] != "SC_FAILED"):
                sv, pv = (read_json(row["evidence_json"], {}).get("value") for row in (sc, pc))
                if sv is not None and pv is not None:
                    alias = format_sc_pc_alias(sv, pv)
            if not tags and not alias:
                continue
            evidence = {"tags": sorted(tags), "alias": alias}
            winner = read_json(final["evidence_json"], {}).get("winner") if "SC_PASS" in tags else None
            winner_sync = self.store.latest("tag_sync", winner) if winner else None
            if not apply_tags:
                result = Decision("PREVIEW", "TAG_PLAN_ONLY", evidence)
            elif winner and (not winner_sync or winner_sync["checked_run_id"] != run or winner_sync["state"] not in {"SYNCED", "UNCHANGED"}):
                result = Decision("PENDING", "WINNER_NOT_VERIFIED", evidence)
            else:
                result = self.apply_tags(run, alpha_id, tags, alias, evidence)
            with db:
                self.store.decision(run, "tag_sync", alpha_id, result)

    def apply_tags(self, run: int, alpha_id: str, desired: set[str], alias: str | None, evidence: dict) -> Decision:
        endpoint = f"/alphas/{alpha_id}"
        previous = self.store.latest("tag_sync", alpha_id)
        kinds = {"detail", "check"}
        if desired & {"Useful", "SC_PASS", "ATOM_Useful"} or alias:
            kinds.add("pc")
            if not self.sc_is_current(alpha_id):
                return Decision("PENDING", "SC_POOL_EVIDENCE_EXPIRED", evidence)
        if "PPA_Useful" in desired:
            kinds.add("ppac")
            ppa = self.store.latest("ppa", alpha_id)
            ppa_evidence = read_json(ppa["evidence_json"], {}) if ppa else {}
            ids = set(ppa_evidence.get("theme_ids", []))
            now = datetime.now(timezone.utc)
            if not any(theme["id"] in ids and theme["starts_at"] <= now < theme["ends_at"] for theme in self.themes["themes"]):
                return Decision("PENDING", "PPA_THEME_EVIDENCE_EXPIRED", evidence)
            if ppa_evidence.get("path") == "PURE":
                quota = self.themes["pure_quota"].get(ppa_evidence.get("quota_region"))
                if not quota or now >= quota["observed_at"] + timedelta(minutes=EVIDENCE_TTL_MINUTES):
                    return Decision("PENDING", "PPA_QUOTA_EVIDENCE_EXPIRED", evidence)
        if not self.evidence_fresh(alpha_id, kinds):
            return Decision("PENDING", "TERMINAL_EVIDENCE_EXPIRED", evidence)
        _, properties, _ = self.live.request(endpoint)
        if properties.get("id") != alpha_id or not isinstance(properties.get("tags"), list):
            return Decision("PENDING", "CURRENT_PLATFORM_PROPERTIES_UNOBSERVED", evidence)
        if is_submitted(properties) or properties.get("status") != "UNSUBMITTED" or properties.get("hidden") is True:
            return Decision("SKIPPED", "CURRENT_PLATFORM_STATUS_INELIGIBLE", evidence)
        candidate = self.store.db.execute("SELECT payload_json FROM screen_candidates WHERE alpha_id=? AND run_id=?", (alpha_id, run)).fetchone()
        meta = read_json(candidate[0], {}) if candidate else {}
        if (not meta or properties.get("settings") != meta["settings"]
                or (properties.get("regular") or {}).get("code") != meta["expression"]):
            return Decision("PENDING", "PLATFORM_EXPRESSION_OR_SETTINGS_CHANGED", evidence)
        existing = properties["tags"]
        remove = set()
        if "Useful" in desired:
            remove.update({"SC_PASS", "SC_IS_HIGHT", "PC_IS_HIGHT"})
        elif "SC_PASS" in desired:
            remove.update({"Useful", "SC_IS_HIGHT", "PC_IS_HIGHT"})
        merged = list(dict.fromkeys([tag for tag in existing if tag not in remove] + sorted(PROJECT_TAGS & desired)))
        target = {}
        if set(merged) != set(existing):
            target["tags"] = merged
        if alias and alias != properties.get("name"):
            target["name"] = alias
        if not target:
            return Decision("UNCHANGED", "PLATFORM_ALREADY_MATCHES", evidence)
        evidence = {**evidence, "target": target}
        if previous and previous["state"] in {"WRITE_STARTED", "PENDING_READBACK"}:
            requested = read_json(previous["evidence_json"], {})
            if requested.get("target") == target:
                return Decision("PENDING_READBACK", "PREVIOUS_PATCH_REMAINS_UNVERIFIED", evidence)
        with self.store.db:
            self.store.decision(run, "tag_sync", alpha_id, Decision("WRITE_STARTED", "PATCH_DISPATCHING", evidence))
        return verified_tag_patch(self.live, alpha_id, target, evidence)

    def sc_is_current(self, alpha_id: str) -> bool:
        row = self.store.latest("ra_sc", alpha_id)
        sync_at = read_json(row["evidence_json"], {}).get("pool_verified_at") if row else None
        return bool(sync_at and datetime.now(timezone.utc) < datetime.fromisoformat(sync_at) + timedelta(minutes=EVIDENCE_TTL_MINUTES))


def merge_checks(base: list[dict], final: list[dict]) -> list[dict]:
    names = {item["name"] for item in final}
    return [item for item in base if item.get("name") and item["name"] not in names] + final


def pool_decision(alpha_id: str, pnl, kept: list, cache: LocalSCEngine, evidence: dict) -> Decision:
    missing = []
    comparisons = {}
    for winner, peer in kept:
        value = pair_value(alpha_id, pnl, winner, peer, cache)
        if value is None:
            missing.append(winner)
        elif value >= PAIR_LIMIT:
            return Decision("CLUSTER_RESERVE", "CORRELATED_WITH_HIGHER_MARGIN", {
                **evidence, "winner": winner, "pairwise": value, "limit": PAIR_LIMIT}, ("SC_PASS",))
        else:
            comparisons[winner] = value
    if missing:
        return Decision("PENDING_POOL", "PAIRWISE_EVIDENCE_MISSING", {**evidence, "missing_peers": missing})
    return Decision("READY", "RA_FULLY_VERIFIED", {**evidence, "pairwise": comparisons, "limit": PAIR_LIMIT}, ("Useful",))


def pair_value(alpha_id: str, pnl, peer_id: str, peer_pnl, cache: LocalSCEngine):
    if peer_pnl is None:
        return None
    matrix = cache.compute_pairwise_matrix({alpha_id: pnl, peer_id: peer_pnl})
    return number(matrix.at[alpha_id, peer_id]) if alpha_id in matrix.index and peer_id in matrix.columns else None
