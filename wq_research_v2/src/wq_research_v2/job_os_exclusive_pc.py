"""Run a requested PC refresh inside the JobOS platform-worker window."""

from __future__ import annotations

import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from wq_research_v2.alpha_screen_evidence import ScreenEvidence
from wq_research_v2.alpha_screen_rules import number
from wq_research_v2.alpha_screen_store import ScreenStore, encode, read_json
from wq_research_v2.auth_session import BiometricsRequiredError, BrainAuthenticationError, BrainAuthSession
from wq_research_v2.job_os_manager import JobOSManager, ManagedJob
from wq_research_v2.sc_local import LocalSCEngine

MAX_REFRESH_SECONDS = 1200


def _pc_observation(store: ScreenStore, alpha_id: str, revision: str, *, job_prefix: str | None = None) -> dict:
    if job_prefix:
        saved_ok = store.db.execute("""
            SELECT state, payload_json, http_status, observed_at_utc, eligible_after_utc
            FROM screen_reads
            WHERE alpha_id=? AND endpoint='pc' AND state='OK' AND source_revision LIKE ?
            ORDER BY observed_at_utc DESC LIMIT 1
        """, (alpha_id, job_prefix + "%")).fetchone()
        if saved_ok is not None:
            value = number(read_json(saved_ok["payload_json"], {}).get("max"))
            if value is not None and -1 <= value <= 1:
                return {"state": "OBSERVED", "pc": value, "http_status": saved_ok["http_status"],
                        "observed_at_utc": saved_ok["observed_at_utc"], "eligible_after_utc": saved_ok["eligible_after_utc"]}
    row = store.db.execute("""
        SELECT state, payload_json, http_status, observed_at_utc, eligible_after_utc
        FROM screen_reads WHERE alpha_id=? AND endpoint='pc' AND source_revision=?
    """, (alpha_id, revision)).fetchone()
    if row is None:
        return {"state": "NOT_STARTED", "pc": None}
    value = number(read_json(row["payload_json"], {}).get("max"))
    pc = value if value is not None and -1 <= value <= 1 else None
    state = row["state"]
    if state == "OK":
        state = "OBSERVED" if pc is not None else "PC_UNOBSERVED"
    elif state == "PENDING" and row["http_status"] == 200:
        state = "PENDING_PC_COMPUTING"
    return {"state": state, "pc": pc, "http_status": row["http_status"],
            "observed_at_utc": row["observed_at_utc"], "eligible_after_utc": row["eligible_after_utc"]}


def run_managed_pc(manager: JobOSManager, job: ManagedJob, root: Path) -> dict:
    """Refresh only PC. The daemon holds the exclusive lock for the entire call.

    If unresolved after the extended deadline, freezes (never deletes) the job so
    the daemon automatically unfreezes and retries it after 00:00 CST midnight.
    """
    job_prefix = f"jobos-pc:{job.job_id}"
    revision = f"{job_prefix}:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}"
    output = root / "exclusive_pc" / job.job_id
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / "refresh.json"
    count = len(job.alpha_ids)
    budget_sec = MAX_REFRESH_SECONDS if count <= 4 else max(MAX_REFRESH_SECONDS, min(3600, 180 * count))
    deadline = datetime.now(timezone.utc) + timedelta(seconds=budget_sec)
    manager.start_job(job.job_id)
    auth_error = None
    with closing(ScreenStore(manager.db_path)) as store:
        try:
            with closing(BrainAuthSession()) as client, closing(LocalSCEngine(root / "sc_precheck.db")) as cache:
                reader = ScreenEvidence(store, client, cache, deadline=deadline)
                # Round-robin across ALL alpha IDs so async BRAIN PC compute runs in parallel on backend
                while (deadline - datetime.now(timezone.utc)).total_seconds() > 1:
                    next_wake: datetime | None = None
                    made_call = False
                    any_pending = False
                    for alpha_id in job.alpha_ids:
                        if (deadline - datetime.now(timezone.utc)).total_seconds() <= 1:
                            break
                        observed = _pc_observation(store, alpha_id, revision, job_prefix=job_prefix)
                        if observed["state"] in ("OBSERVED", "UNOBSERVED", "PC_UNOBSERVED"):
                            continue
                        any_pending = True
                        now = datetime.now(timezone.utc)
                        if eligible := observed.get("eligible_after_utc"):
                            eligible_at = datetime.fromisoformat(eligible)
                            if eligible_at > now:
                                if eligible_at < deadline and (next_wake is None or eligible_at < next_wake):
                                    next_wake = eligible_at
                                continue
                        reader.read(alpha_id, "pc", revision)
                        made_call = True
                    if not any_pending:
                        break
                    if not made_call:
                        if next_wake is None or next_wake >= deadline:
                            break
                        delay = (next_wake - datetime.now(timezone.utc)).total_seconds()
                        if delay > 0:
                            time.sleep(delay)
        except (BrainAuthenticationError, BiometricsRequiredError) as exc:
            auth_error = type(exc).__name__
        finally:
            observations = {aid: _pc_observation(store, aid, revision, job_prefix=job_prefix) for aid in job.alpha_ids}
            unresolved = [aid for aid, observation in observations.items() if observation["pc"] is None]
            result = {"job_id": job.job_id, "observations": observations, "unresolved": unresolved,
                      "state": "FROZEN" if unresolved else "COMPLETED", "receipt": str(receipt)}
            if auth_error:
                result["reason"] = auth_error
            staged = receipt.with_suffix(".tmp")
            staged.write_text(encode(result) + "\n", encoding="utf-8")
            staged.replace(receipt)
            if manager.get_job(job.job_id).state == "RUNNING":
                if unresolved:
                    manager.freeze_job(job.job_id, "PC refresh ended with unobserved results; frozen until 00:00 CST retry")
                else:
                    manager.complete_job(job.job_id, "all managed PC results observed")
    return result
