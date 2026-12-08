"""Preview or serially re-simulate OS Regular Alphas as Region-Agnostic."""

from __future__ import annotations

import argparse
import json
import sys
import time
from contextlib import closing
from pathlib import Path

from requests import RequestException

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))

from wq_research_v2.alpha_screen_rules import ATOM_CLASS, classes
from wq_research_v2.auth_session import BrainAuthSession
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.multiday_queue import field_categories, validated_categories
from wq_research_v2.runtime_control import (
    DEFAULT_CONTROL_PATH, PLATFORM_LOCK_FILENAME, RuntimeControl, exclusive_platform_worker,
)

CHECKPOINT_FILE = ROOT / "scripts" / "result" / "ra_checkpoint.json"
TERMINAL_STATES = {"COMPLETE", "WARNING", "ERROR", "FAIL", "FAILED", "CANCELLED"}
SETTLED_STATES = TERMINAL_STATES | {"POST_ERROR_UNRECOVERABLE"}
IN_FLIGHT = {"SUBMITTED", "SUBMITTING", "TIMEOUT", "RESULTS_UNOBSERVED"}


def get_os_regular_alphas(client):
    alphas, offset = [], 0
    while True:
        response = client.get(
            "/users/self/alphas",
            params={"stage": "OS", "limit": 100, "offset": offset, "order": "dateSubmitted"},
        )
        response.raise_for_status()
        page = response.json()["results"]
        alphas.extend(alpha for alpha in page if alpha.get("type") == "REGULAR")
        if len(page) < 100:
            return alphas
        offset += len(page)


def load_checkpoint():
    if CHECKPOINT_FILE.is_file():
        return json.loads(CHECKPOINT_FILE.read_text(encoding="utf-8"))
    return {}


def save_checkpoint(checkpoint):
    CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    staged = CHECKPOINT_FILE.with_suffix(".tmp")
    staged.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    staged.replace(CHECKPOINT_FILE)


def build_payload(expression, universe):
    return {
        "type": "REGION_AGNOSTIC",
        "settings": {
            "instrumentType": "EQUITY",
            "region": "ALL",
            "universe": universe,
            "delay": 1,
            "decay": 10,
            "neutralization": "STATISTICAL",
            "truncation": 0.08,
            "pasteurization": "ON",
            "unitHandling": "VERIFY",
            "nanHandling": "OFF",
            "language": "FASTEXPR",
            "visualization": False,
        },
        "regular": expression,
    }


def select_tasks(alphas, universe, checkpoint):
    validator = ExprValidator()
    category_by_scope = {}
    tasks = []
    for alpha in alphas:
        alpha_id = alpha["id"]
        key = f"{alpha_id}::{universe}"
        if checkpoint.get(key, {}).get("status") in SETTLED_STATES:
            continue
        expression = (alpha.get("regular") or {}).get("code")
        if not expression:
            continue
        payload = build_payload(expression, universe)
        report = validator.validate(expression, payload["settings"])
        if not report.valid:
            print(f"{key} skipped: {', '.join(report.errors)}")
            continue
        if ATOM_CLASS not in classes(alpha):
            settings = alpha["settings"]
            scope = (settings["region"], settings["universe"])
            if scope not in category_by_scope:
                category_by_scope[scope] = field_categories(DEFAULT_CONTROL_PATH.parent, *scope)
            try:
                validated_categories(expression, category_by_scope[scope], report=report)
            except ValueError as exc:
                print(f"{key} skipped: {exc}")
                continue
        tasks.append((key, payload))
    return tasks


def poll_terminal(client, location, deadline, *, is_batch=False):
    while time.monotonic() < deadline:
        try:
            response = client.get(location, timeout=30)
            if response.status_code == 200 and not response.headers.get("Retry-After") and response.text.strip():
                data = response.json()
                if not isinstance(data, dict):
                    break
                if data.get("status") in TERMINAL_STATES:
                    return data
                if not data.get("status") and data.get("children" if is_batch else "alpha"):
                    return data
        except (RequestException, ValueError) as exc:
            print(f"Read failed for {location}: {type(exc).__name__}")
            break
        if response.status_code not in (200, 429):
            break
        pause = float(response.headers.get("Retry-After") or 10)
        time.sleep(max(0, min(pause, deadline - time.monotonic())))
    return {}


def finish_batch(client, location, keys, checkpoint, timeout, *, is_batch):
    deadline = time.monotonic() + timeout
    if is_batch and not checkpoint[keys[0]].get("simulation_location"):
        batch = poll_terminal(client, location, deadline, is_batch=True)
        children = batch.get("children", [])
        if (not isinstance(children, list) or len(children) != len(keys)
                or not all(isinstance(child, str) and child for child in children)
                or len(set(children)) != len(keys)):
            for key in keys:
                checkpoint[key].update(status="RESULTS_UNOBSERVED", returned_children=children)
            save_checkpoint(checkpoint)
            return False
        for key, simulation_id in zip(keys, children):
            checkpoint[key]["simulation_location"] = f"/simulations/{simulation_id}"
        save_checkpoint(checkpoint)

    complete = True
    for key in keys:
        row = checkpoint[key]
        if row["status"] in SETTLED_STATES:
            continue
        result = poll_terminal(client, row.get("simulation_location", location), deadline)
        alpha_id = result.get("alpha")
        status = result.get("status") or ("COMPLETE" if alpha_id else "RESULTS_UNOBSERVED")
        if status == "COMPLETE" and not alpha_id:
            status = "RESULTS_UNOBSERVED"
        row.update(status=status, ra_alpha_id=alpha_id, message=result.get("message"))
        print(f"{key}: {status} {alpha_id or ''}")
        complete &= status in TERMINAL_STATES
    for key in keys:
        row = checkpoint[key]
        if not row.get("ra_alpha_id") or row.get("ra_alpha_type"):
            continue
        try:
            response = client.get(f"/alphas/{row['ra_alpha_id']}", timeout=30)
            response.raise_for_status()
            alpha = response.json()
        except (RequestException, ValueError):
            continue
        row["ra_alpha_type"] = alpha.get("type")
        metrics = alpha.get("is") or {}
        row.update({name: metrics.get(name) for name in ("sharpe", "fitness", "turnover")})
    save_checkpoint(checkpoint)
    if complete and is_batch and any(
        checkpoint[key].get("ra_alpha_id") and checkpoint[key].get("ra_alpha_type") != "RA_PARENT" for key in keys
    ):
        raise ValueError(f"ARC batch {location} is terminal but returned Alpha type is unconfirmed. Review {CHECKPOINT_FILE}.")
    return complete


def resume_in_flight(client, checkpoint, timeout):
    pending = {}
    for key, row in checkpoint.items():
        if row["status"] not in IN_FLIGHT:
            continue
        location = row.get("location")
        if not location or row["status"] == "RESULTS_UNOBSERVED":
            raise ValueError(f"ARC completion unconfirmed for {key}. Reconcile {CHECKPOINT_FILE} before any new dispatch.")
        pending.setdefault(location, row.get("batch_keys", [key]))
    for location, keys in pending.items():
        if not finish_batch(client, location, keys, checkpoint, timeout, is_batch=len(keys) > 1):
            raise ValueError(f"ARC completion unconfirmed at {location}. Review {CHECKPOINT_FILE}.")


def dispatch_batch(client, batch, checkpoint, timeout):
    keys = [key for key, _ in batch]
    for key in keys:
        alpha_id, universe = key.split("::")
        checkpoint[key] = {"alpha_id": alpha_id, "universe": universe, "status": "SUBMITTING", "batch_keys": keys}
    save_checkpoint(checkpoint)
    # Without Location, an ambiguous POST must block the next batch and survive restart.
    response = client.post("/simulations", json=[payload for _, payload in batch], timeout=60, allow_reauth=False)
    location = response.headers.get("Location")
    if not location:
        rejected = 400 <= response.status_code < 500 and response.status_code != 408
        for key in keys:
            status = "POST_REJECTED" if rejected else "RESULTS_UNOBSERVED"
            checkpoint[key].update(status=status, http_status=response.status_code, message=response.text[:500])
        save_checkpoint(checkpoint)
        raise ValueError(f"ARC POST HTTP {response.status_code} returned no Location. Review {CHECKPOINT_FILE}.")
    for key in keys:
        checkpoint[key].update(status="SUBMITTED", location=location)
    save_checkpoint(checkpoint)
    if not finish_batch(client, location, keys, checkpoint, timeout, is_batch=True):
        raise ValueError(f"ARC completion unconfirmed at {location}. Review {CHECKPOINT_FILE}.")


def execute(client, args):
    control = RuntimeControl()
    with exclusive_platform_worker(control.path.parent / PLATFORM_LOCK_FILENAME):
        if not control.load().paused:
            raise ValueError("Pause and drain JobOS before running ARC.")
        checkpoint = load_checkpoint()
        resume_in_flight(client, checkpoint, args.poll_timeout)
        alphas = get_os_regular_alphas(client)
        if args.alpha_id:
            alphas = [alpha for alpha in alphas if alpha["id"] in args.alpha_id]
        remaining = args.max_items or args.batch_size
        for universe in args.universe:
            tasks = select_tasks(alphas, universe, checkpoint)[:remaining]
            count = len(tasks) - len(tasks) % args.batch_size
            if not count:
                print(f"{universe}: {len(tasks)} eligible candidates, {args.batch_size} required for ARC dispatch.")
                continue
            for start in range(0, count, args.batch_size):
                dispatch_batch(client, tasks[start:start + args.batch_size], checkpoint, args.poll_timeout)
            remaining -= count
            if len(tasks) > count:
                print(f"{universe}: {len(tasks) - count} candidates held for a full ARC batch.")
            if remaining < args.batch_size:
                break


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--execute", action="store_true", help="run the ARC pilot (default: inventory only)")
    parser.add_argument("--confirm-workers-stopped", action="store_true",
                        help="confirm other simulation, screening, PC and submission workers are drained on all hosts")
    parser.add_argument("--batch-size", type=int, choices=(6, 8),
                        help="explicitly test ARC array dispatch with one outer slot")
    parser.add_argument("--alpha-id", action="append", help="restrict to a reviewed OS Regular ID (repeatable)")
    parser.add_argument("--max-items", type=int, help="max expressions across universes (default: one live batch)")
    parser.add_argument("--universe", nargs="+", default=["LARGE"], choices=["LARGE", "MEDIUM", "SMALL"])
    parser.add_argument("--poll-timeout", type=int, default=3600)
    args = parser.parse_args()
    if args.execute and (args.batch_size is None or not args.confirm_workers_stopped):
        parser.error("--execute requires --batch-size 6 or 8 and --confirm-workers-stopped")
    if args.execute and args.max_items is not None and (args.max_items < args.batch_size or args.max_items % args.batch_size):
        parser.error("--max-items must be a positive multiple of --batch-size")
    if args.poll_timeout <= 0:
        parser.error("--poll-timeout must be positive")

    with closing(BrainAuthSession()) as client:
        if args.execute:
            execute(client, args)
        else:
            alphas = get_os_regular_alphas(client)
            if args.alpha_id:
                alphas = [alpha for alpha in alphas if alpha["id"] in args.alpha_id]
            print(f"{len(alphas)} OS Regular Alphas")
            for alpha in alphas[: args.max_items or 30]:
                expr = (alpha.get("regular") or {}).get("code") or ""
                print(f"{alpha['id']} | {expr[:80]}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RequestException) as exc:
        sys.exit(str(exc))
