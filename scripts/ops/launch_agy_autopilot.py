#!/usr/bin/env python3
"""Launch Route ⑦ (`agy_os_autopilot_v1`): hands-free Antigravity CLI + JobOS closed loop."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "wq_research_v2" / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from wq_research_v2.agy_autopilot import (  # noqa: E402
    AUTOPILOT_TRACK_ID,
    DEFAULT_DIRECTION,
    DEFAULT_MODEL,
    DEFAULT_REGIONS,
    DEFAULT_SPRINT_INTERVAL_HOURS,
    DEFAULT_TURN_TIMEOUT_SEC,
    DEFAULT_VERIFY_MODEL,
    AutopilotConfig,
    DesktopLaunchBlockedError,
    build_generation_prompt,
    enforce_agy_cli_only,
    evaluate_template_tower_sprint_due,
    is_antigravity_desktop_env,
    run_autopilot,
)
from wq_research_v2.alphaforge_v4 import locate_agy_executable  # noqa: E402


def _parse_csv(raw: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in raw.replace(";", ",").split(",") if item.strip())


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="launch_agy_autopilot",
        description="Preview, verify, or execute Route ⑦ (AGY CLI + JobOS + Route 1+4 closed-loop autopilot).",
    )
    p.add_argument(
        "--direction",
        default=DEFAULT_DIRECTION,
        help="Research direction / goal for this autopilot run",
    )
    p.add_argument(
        "--materials",
        default="",
        help="Comma-separated reference docs/files to include in the prompt",
    )
    p.add_argument(
        "--regions",
        default=",".join(DEFAULT_REGIONS),
        help="Comma-separated region pool for JobOS multi-region mix",
    )
    p.add_argument("--model", default=None, help=f"AGY model slug (default {DEFAULT_MODEL})")
    p.add_argument("--mode", choices=("once", "continuous"), default="once")
    p.add_argument("--agent-mode", choices=("auto", "accept-edits", "plan"), default="auto")
    p.add_argument("--threshold", type=float, default=0.30, help="Context rollover threshold ratio (default 0.30)")
    p.add_argument("--max-turns", type=int, default=4, help="Max work turns per generation before rollover")
    p.add_argument("--max-generations", type=int, default=4, help="Max fresh-context generations in continuous mode")
    p.add_argument("--max-hours", type=float, default=4.0, help="Wall-clock safety stop in hours")
    p.add_argument("--turn-timeout", type=int, default=DEFAULT_TURN_TIMEOUT_SEC,
                   help=f"Per-turn timeout in seconds (default {DEFAULT_TURN_TIMEOUT_SEC})")
    p.add_argument("--no-learn", action="store_true", help="Disable automatic /learn proposal generation")
    p.add_argument("--single-region", action="store_true", help="Disable multi-region mixing guidance")
    p.add_argument("--force-sprint", action="store_true", help="Force highest-priority template rotation and candidate refinement")
    p.add_argument("--sprint-interval-hours", type=float, default=DEFAULT_SPRINT_INTERVAL_HOURS, help="Hours between priority sprints (default 36)")
    p.add_argument("--agy-bin", default=None, help="Explicit path to agy.exe")
    p.add_argument("--show-prompt", action="store_true", help="Print full generation-1 prompt in preview mode")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--execute", action="store_true", help="Execute the live autopilot run")
    action.add_argument(
        "--verify",
        action="store_true",
        help="Run a live 2-generation read-only closed-loop test (Gen1 -> HANDOFF -> /learn -> Gen2 @HANDOFF)",
    )
    return p


def main(argv: Optional[list[str]] = None) -> int:
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    args = build_parser().parse_args(argv)
    verify_mode = bool(args.verify)
    model = args.model or (DEFAULT_VERIFY_MODEL if verify_mode else DEFAULT_MODEL)
    agy_exe = args.agy_bin or locate_agy_executable()

    cfg = AutopilotConfig(
        direction=args.direction,
        materials=_parse_csv(args.materials),
        regions=tuple(r.upper() for r in _parse_csv(args.regions)) or DEFAULT_REGIONS,
        model=model,
        mode="continuous" if verify_mode else args.mode,
        agent_mode=args.agent_mode,
        context_threshold_ratio=args.threshold,
        max_turns_per_session=1 if verify_mode else args.max_turns,
        max_generations=2 if verify_mode else args.max_generations,
        max_hours=0.25 if verify_mode else args.max_hours,
        turn_timeout_sec=120 if verify_mode else args.turn_timeout,
        enable_learn=not args.no_learn,
        multi_region_mix=not args.single_region,
        read_only_verify=verify_mode,
        force_template_tower_sprint=bool(args.force_sprint),
        sprint_interval_hours=args.sprint_interval_hours,
        agy_bin=agy_exe,
    )

    if not args.execute and not verify_mode:
        prompt = build_generation_prompt(cfg, generation=1)
        sprint_status = evaluate_template_tower_sprint_due(
            cfg.cadence_path,
            interval_hours=cfg.sprint_interval_hours,
            force=cfg.force_template_tower_sprint,
        )
        preview = {
            "track_id": AUTOPILOT_TRACK_ID,
            "mode": "DRY_RUN_PREVIEW",
            "runtime_policy": "AGY_EXE_CLI_ONLY (Antigravity Desktop App blocked)",
            "desktop_env_detected": is_antigravity_desktop_env(),
            "agy_executable": agy_exe,
            "model": cfg.model,
            "regions": list(cfg.regions),
            "multi_region_mix": cfg.multi_region_mix,
            "context_threshold_ratio": cfg.context_threshold_ratio,
            "max_generations": cfg.max_generations,
            "enable_learn": cfg.enable_learn,
            "template_tower_sprint": sprint_status,
            "prompt_bytes": len(prompt.encode("utf-8")),
        }
        print(json.dumps(preview, ensure_ascii=False, indent=2))
        if args.show_prompt:
            print("\n--- GENERATION 1 PROMPT ---\n")
            print(prompt)
        return 0

    if not verify_mode:
        try:
            enforce_agy_cli_only()
        except DesktopLaunchBlockedError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 3

    if not agy_exe:
        print("[ERROR] agy.exe not found in PATH or ~/.gemini/bin/agy.exe", file=sys.stderr)
        return 2

    state = run_autopilot(cfg)
    run_dir = cfg.runs_root / state.run_id
    receipt = run_dir / "JOBOS_RECEIPTS.jsonl"
    out = {
        "track_id": state.track_id,
        "run_id": state.run_id,
        "status": state.status,
        "generations": len(state.generations),
        "turns": len(state.turns),
        "last_handoff_path": state.last_handoff_path,
        "timeline_md": (run_dir / "TIMELINE.md").as_posix(),
        "state_json": (run_dir / "state.json").as_posix(),
        "jobos_receipts": receipt.as_posix() if receipt.is_file() else "",
        "learn_proposals": [g.learn_proposal_path for g in state.generations if g.learn_proposal_path],
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if not state.status.startswith("FAILED_") else 1


if __name__ == "__main__":
    raise SystemExit(main())
