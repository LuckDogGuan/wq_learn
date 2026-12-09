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

MAX_REFRESH_SECONDS = 480


def _pc_observation(store: ScreenStore, alpha_id: str, revision: str) -> dict:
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
    """Refresh only PC. The daemon holds the exclusive lock for the entire call."""
    revision = f"jobos-pc:{job.job_id}"
    output = root / "exclusive_pc" / job.job_id
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / "refresh.json"
    deadline = datetime.now(timezone.utc) + timedelta(seconds=MAX_REFRESH_SECONDS)
    manager.start_job(job.job_id)
    auth_error = None
    with closing(ScreenStore(manager.db_path)) as store:
        try:
            with closing(BrainAuthSession()) as client, closing(LocalSCEngine(root / "sc_precheck.db")) as cache:
                reader = ScreenEvidence(store, client, cache, deadline=deadline)
                for alpha_id in job.alpha_ids:
                    while (deadline - datetime.now(timezone.utc)).total_seconds() > 1:
                        observed = _pc_observation(store, alpha_id, revision)
                        if observed["state"] in ("OBSERVED", "UNOBSERVED", "PC_UNOBSERVED"):
                            break
                        if eligible := observed.get("eligible_after_utc"):
                            eligible_at = datetime.fromisoformat(eligible)
                            if eligible_at >= deadline:
                                break
                            delay = (eligible_at - datetime.now(timezone.utc)).total_seconds()
                            if delay > 0:
                                time.sleep(delay)
                        reader.read(alpha_id, "pc", revision)
        except (BrainAuthenticationError, BiometricsRequiredError) as exc:
            auth_error = type(exc).__name__
        finally:
            observations = {aid: _pc_observation(store, aid, revision) for aid in job.alpha_ids}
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
                    manager.freeze_job(job.job_id, "PC refresh ended with unobserved results; see refresh.json")
                else:
                    manager.complete_job(job.job_id, "all managed PC results observed")
    return result
