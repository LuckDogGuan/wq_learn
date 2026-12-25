"""Autonomous Antigravity CLI (`agy`) closed-loop research & learning supervisor.

Combines Route ① (Baseline v1 / JobOS background daemon) + Route ④ (AlphaForge v4
P0/P1/P2 + ExperienceReuser + DSH + forum_kb/cnhkmcp) into a hands-free multi-generation
closed loop (`agy_os_autopilot_v1`):
- Monitors active context tokens from `antigravity-cli/brain/<cid>/.../transcript.jsonl`
  and `agy --output-format json` usage envelopes after every turn.
- At `context_threshold_ratio` (default 0.30) or `max_turns_per_session`, automatically:
  1. Runs a closing handoff turn (persists findings/ledger + writes `.scratch/handoffs/HANDOFF_*.md`),
  2. Runs native headless `/learn` and archives `learning_proposal.md` into the run directory,
  3. Starts a fresh `agy.exe` conversation (`0%` context) referencing `@HANDOFF_*.md`.
- Persists durable checkpoints (`state.json`) and a human-readable `TIMELINE.md` after every turn.
- Strictly enforces zero auto `/submit` and never reads credentials.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from wq_research_v2.alphaforge_v4 import (
    build_startup_handoff,
    locate_agy_executable,
)
from wq_research_v2.config_loader import DATA_DIR, REPO_ROOT
from wq_research_v2.experience_reuser import ExperienceReuser

AUTOPILOT_TRACK_ID = "agy_os_autopilot_v1"
AUTOPILOT_LOG_PREFIX = "[TRACK:agy_os_autopilot_v1]"
DEFAULT_MODEL = "gemini-4-neon-high"
DEFAULT_VERIFY_MODEL = "gemini-4-neon-low"
DEFAULT_TURN_TIMEOUT_SEC = 1500
DEFAULT_REGIONS = ("EUR", "USA", "GBR", "GLB", "ASI")
DEFAULT_DIRECTION = "严格仅限 EUR、USA、GBR、GLB、ASI 五区（未经用户明确说明严禁开启其他新区域）；筛查严格只看最近 2 个月因子防过拟合；满足条件的候选与类别都要回测（严禁只选最好的 1 个），在五区内多跑更多数据类别（categories）并推进未亮塔（<3）与高 Margin 精修。"
DEFAULT_CADENCE_PATH = DATA_DIR / "agy_os_autopilot" / "cadence_state.json"
DEFAULT_LATEST_STATUS_PATH = REPO_ROOT / "docs" / "agy_os_autopilot" / "LATEST_STATUS.md"
DEFAULT_SPRINT_INTERVAL_HOURS = 36.0
CST_TZ = timezone(timedelta(hours=8))

BUSINESS_STATUSES: tuple[str, ...] = (
    "SUCCESS",
    "PARTIAL",
    "BLOCKED",
    "FAILED",
    "NO_ACTION_REQUIRED",
)


def classify_business_status(
    internal_status: str,
    *,
    has_queue_receipt: bool = False,
    preflight_ok: bool = True,
    lock_skipped: bool = False,
    blocked_reason: str = "",
) -> str:
    """Map internal autopilot/scheduler state to the unified 5-state business status."""
    if lock_skipped:
        return "NO_ACTION_REQUIRED"
    norm = (internal_status or "").strip().upper()
    if (blocked_reason or "").strip() or norm == "WAITING_AGY_QUOTA":
        return "BLOCKED"
    if norm in ("COMPLETED_QUEUE_HANDOFF", "COMPLETED_GOAL_REACHED", "COMPLETED"):
        return "SUCCESS"
    if norm == "COMPLETED_WAIT_NEXT_WINDOW":
        return "NO_ACTION_REQUIRED"
    if norm == "STOPPED_MAX_HOURS":
        return "PARTIAL"
    if norm.startswith("FAILED_"):
        return "PARTIAL" if (has_queue_receipt or preflight_ok) else "FAILED"
    return "PARTIAL"


def _read_jobos_receipts(run_dir: Path) -> tuple[list[str], int, bool]:
    """Extract unique job_ids, accepted_items sum, and presence flag from JOBOS_RECEIPTS.jsonl."""
    receipt_path = run_dir / "JOBOS_RECEIPTS.jsonl"
    if not receipt_path.is_file():
        return [], 0, False
    job_ids: list[str] = []
    seen: set[str] = set()
    accepted_items = 0
    has_receipt = False
    try:
        lines = receipt_path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return [], 0, False
    for line in lines:
        text = line.strip()
        if not text:
            continue
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        has_receipt = True
        jid = str(obj.get("job_id") or "").strip()
        if jid and jid not in seen:
            seen.add(jid)
            job_ids.append(jid)
        raw_items = obj.get("accepted_items")
        if raw_items is None:
            raw_items = obj.get("planned_items")
        if raw_items is not None:
            try:
                accepted_items += int(raw_items)
            except (TypeError, ValueError):
                pass
    return job_ids, accepted_items, has_receipt


def _default_next_action(business_status: str, *, has_queue_receipt: bool = False) -> str:
    if business_status == "SUCCESS" and has_queue_receipt:
        return "Await JobOS completion and review results in the next scheduled window (do not resend)."
    if business_status == "SUCCESS":
        return "Review latest artifacts and await the next scheduled window."
    if business_status == "NO_ACTION_REQUIRED":
        return "No action required; wait for the next scheduled window."
    if business_status == "BLOCKED":
        return "Verify Guangzhou JobOS service/heartbeat or AGY quota reset before the next window."
    if business_status == "PARTIAL":
        return "Inspect preflight_summary/receipts and resume from last_completed_step in the next window (do not duplicate enqueue)."
    return "Inspect state.json and run logs before retrying."


def build_business_receipt(
    state: "AutopilotState",
    run_dir: Path,
    *,
    slot: str = "manual",
    preflight_summary: dict[str, Any] | None = None,
    lock_state: str = "ACQUIRED",
    exit_reason: str = "",
    next_action: str = "",
) -> dict[str, Any]:
    """Build a structured business receipt for a run_autopilot execution."""
    job_ids, accepted_items, has_queue_receipt = _read_jobos_receipts(run_dir)

    conversation_ids: list[str] = []
    seen_cids: set[str] = set()
    for gen in state.generations:
        cid = (gen.conversation_id or "").strip()
        if cid and cid not in seen_cids:
            seen_cids.add(cid)
            conversation_ids.append(cid)
    for turn in state.turns:
        cid = (turn.conversation_id or "").strip()
        if cid and cid not in seen_cids:
            seen_cids.add(cid)
            conversation_ids.append(cid)

    if preflight_summary is None:
        preflight_dict: dict[str, Any] = {}
        preflight_ok = False
    else:
        preflight_dict = dict(preflight_summary)
        preflight_ok = bool(preflight_dict.get("preflight_ok", bool(preflight_dict)))

    norm_lock = (lock_state or "ACQUIRED").strip().upper()
    lock_skipped = norm_lock in ("HELD_BY_OTHER", "SKIPPED", "LOCK_SKIPPED")

    resolved_exit_reason = (exit_reason or "").strip()
    if not resolved_exit_reason:
        last_turn = state.turns[-1] if state.turns else None
        if state.status.startswith("FAILED_") and last_turn and last_turn.error:
            resolved_exit_reason = f"{state.status}: {last_turn.error}"
        elif state.generations and state.generations[-1].rollover_reason:
            resolved_exit_reason = state.generations[-1].rollover_reason
        else:
            resolved_exit_reason = state.status

    blocked_reason = ""
    if resolved_exit_reason.upper().startswith("WAITING_JOBOS") or preflight_dict.get("jobos_live_ok") is False:
        blocked_reason = resolved_exit_reason or "WAITING_JOBOS"

    business_status = classify_business_status(
        state.status,
        has_queue_receipt=has_queue_receipt,
        preflight_ok=preflight_ok,
        lock_skipped=lock_skipped,
        blocked_reason=blocked_reason,
    )

    if lock_skipped:
        last_completed_step = "01_LOCK_CHECK"
    elif blocked_reason and blocked_reason.upper().startswith("WAITING_JOBOS"):
        last_completed_step = "02_JOBOS_LIVE_CHECK"
    elif has_queue_receipt:
        last_completed_step = "JOBOS_QUEUE_HANDOFF"
    else:
        ok_turns = [t for t in state.turns if t.status == "SUCCESS"]
        if any(t.kind == "learn" for t in ok_turns):
            last_completed_step = "LEARN_COMPLETED"
        elif any(t.kind == "handoff" for t in ok_turns):
            last_completed_step = "HANDOFF_WRITTEN"
        elif ok_turns:
            last_ok = ok_turns[-1]
            last_completed_step = f"GEN{last_ok.generation:02d}_TURN{last_ok.turn_index}_{last_ok.kind.upper()}"
        elif preflight_ok:
            last_completed_step = "03_DETERMINISTIC_PREFLIGHT"
        else:
            last_completed_step = "AUTOPILOT_INIT"

    resolved_next_action = (next_action or "").strip() or _default_next_action(
        business_status, has_queue_receipt=has_queue_receipt
    )
    finished_at_utc = state.updated_at_utc or datetime.now(timezone.utc).isoformat()

    return {
        "slot": slot or "manual",
        "run_id": state.run_id,
        "track_id": state.track_id,
        "business_status": business_status,
        "internal_status": state.status,
        "lock_state": norm_lock,
        "started_at_utc": state.started_at_utc,
        "finished_at_utc": finished_at_utc,
        "exit_reason": resolved_exit_reason,
        "last_completed_step": last_completed_step,
        "job_ids": job_ids,
        "accepted_items": accepted_items,
        "conversation_ids": conversation_ids,
        "preflight_summary": preflight_dict,
        "next_action": resolved_next_action,
    }


def write_scheduled_receipt(log_dir: Path, receipt: dict[str, Any]) -> Path:
    """Validate business_status, atomically write LAST_RECEIPT_<slot>.json, and append SCHEDULER_RECEIPTS.jsonl."""
    status = receipt.get("business_status")
    if not isinstance(status, str) or status not in BUSINESS_STATUSES:
        raise ValueError(
            f"Invalid business_status {status!r}; expected one of {BUSINESS_STATUSES}"
        )
    slot_raw = str(receipt.get("slot") or "manual").strip() or "manual"
    slot_safe = re.sub(r"[^A-Za-z0-9._-]+", "_", slot_raw)
    log_dir.mkdir(parents=True, exist_ok=True)

    last_path = log_dir / f"LAST_RECEIPT_{slot_safe}.json"
    tmp_path = log_dir / f".LAST_RECEIPT_{slot_safe}.{os.getpid()}.tmp"
    tmp_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(last_path)

    jsonl_path = log_dir / "SCHEDULER_RECEIPTS.jsonl"
    line = json.dumps(receipt, ensure_ascii=False, separators=(",", ":")) + "\n"
    with jsonl_path.open("a", encoding="utf-8") as fh:
        fh.write(line)
    return last_path


class DesktopLaunchBlockedError(RuntimeError):
    """Raised when Route ⑦ (`agy.exe`-only) is invoked from Antigravity Desktop App."""


def is_antigravity_desktop_env(env: Optional[dict[str, str]] = None) -> bool:
    """Detect whether the current process is running inside Antigravity Desktop App."""
    e = env if env is not None else dict(os.environ)
    if str(e.get("ANTIGRAVITY_AGENT", "")).strip() != "1":
        return False
    app_dir = str(e.get("ANTIGRAVITY_APP_DATA_DIR", "")).replace("\\", "/").lower()
    if "antigravity-cli" in app_dir:
        return False
    return True


def enforce_agy_cli_only(
    *,
    env: Optional[dict[str, str]] = None,
    allow_desktop_override: bool = False,
) -> None:
    """Block launching Route ⑦ inside Antigravity Desktop App (must use agy.exe CLI)."""
    if not allow_desktop_override and is_antigravity_desktop_env(env):
        raise DesktopLaunchBlockedError(
            "【无法在 Antigravity 桌面版启动】路线 ⑦ (agy_os_autopilot_v1) 仅支持通过 agy.exe CLI 或 Windows 计划任务运行。"
            "原因：Antigravity 桌面版不支持全自动压缩与无头自动换代。请改用本地终端或 Windows 计划任务调用 "
            "`scripts/ops/launch_agy_autopilot.py`（底层仅使用 agy.exe）。"
        )


def evaluate_template_tower_sprint_due(
    cadence_path: Path = DEFAULT_CADENCE_PATH,
    *,
    interval_hours: float = DEFAULT_SPRINT_INTERVAL_HOURS,
    force: bool = False,
    now_utc: Optional[datetime] = None,
) -> dict[str, Any]:
    """Determine if the 1-2 day highest-priority template summary + tower-factor sprint is due."""
    now = now_utc or datetime.now(timezone.utc)
    last_dt: Optional[datetime] = None
    last_source = "none"

    if cadence_path.is_file():
        try:
            raw = json.loads(cadence_path.read_text(encoding="utf-8"))
            ts = raw.get("last_template_sprint_utc")
            if ts:
                last_dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
                if last_dt.tzinfo is None:
                    last_dt = last_dt.replace(tzinfo=timezone.utc)
                last_source = "cadence_state"
        except Exception:
            last_dt = None

    if last_dt is None:
        rules_dir = REPO_ROOT / "docs" / "整理与研究" / "records" / "rules"
        audits = sorted(rules_dir.glob("TEMPLATE_AUDIT_AND_REGION_REFRESH_*.md")) if rules_dir.is_dir() else []
        if audits:
            mtime = max(p.stat().st_mtime for p in audits)
            last_dt = datetime.fromtimestamp(mtime, tz=timezone.utc)
            last_source = audits[-1].name

    hours_since = round((now - last_dt).total_seconds() / 3600.0, 2) if last_dt else None
    due = bool(force or hours_since is None or hours_since >= float(interval_hours))
    return {
        "due": due,
        "forced": bool(force),
        "interval_hours": float(interval_hours),
        "hours_since_last": hours_since,
        "last_sprint_utc": last_dt.isoformat() if last_dt else None,
        "last_source": last_source,
        "priority_mode": (
            "TOP_PRIORITY_TEMPLATE_SUMMARY_AND_TOWER_SPRINT"
            if due
            else "STANDARD_AUTONOMOUS_OPTIMIZATION"
        ),
    }


def record_template_tower_sprint_completed(
    run_id: str,
    cadence_path: Path = DEFAULT_CADENCE_PATH,
    *,
    now_utc: Optional[datetime] = None,
) -> Path:
    now = now_utc or datetime.now(timezone.utc)
    cadence_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "last_template_sprint_utc": now.isoformat(),
        "last_sprint_run_id": run_id,
        "track_id": AUTOPILOT_TRACK_ID,
    }
    tmp = cadence_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(cadence_path)
    return cadence_path

MODEL_CONTEXT_WINDOWS: dict[str, int] = {
    "gemini-4-neon": 1_000_000,
    "gemini-4-hydrogen": 1_000_000,
    "gemini-4-carbon": 1_000_000,
    "gemini-4-argon": 1_000_000,
    "claude-": 200_000,
    "gpt-": 200_000,
    "default": 1_000_000,
}


def resolve_model_context_window(model: str) -> int:
    lowered = (model or "").strip().lower()
    for prefix, window in sorted(MODEL_CONTEXT_WINDOWS.items(), key=lambda kv: len(kv[0]), reverse=True):
        if prefix != "default" and lowered.startswith(prefix):
            return window
    return MODEL_CONTEXT_WINDOWS["default"]


def resolve_cli_brain_dir(conversation_id: str, cli_root: Optional[Path] = None) -> Path:
    base = cli_root or (Path.home() / ".gemini" / "antigravity-cli" / "brain")
    return base / conversation_id


def inspect_cli_transcript(conversation_id: str, cli_root: Optional[Path] = None) -> dict[str, Any]:
    """Read active prompt tokens and CHECKPOINT count from antigravity-cli transcript.jsonl."""
    tp = resolve_cli_brain_dir(conversation_id, cli_root) / ".system_generated" / "logs" / "transcript.jsonl"
    if not tp.is_file():
        return {"exists": False, "active_tokens": 0, "compaction_count": 0, "model": ""}

    compactions = 0
    latest_in = 0
    latest_cache = 0
    latest_model = ""
    try:
        raw_bytes = tp.read_bytes()
    except OSError:
        return {"exists": False, "active_tokens": 0, "compaction_count": 0, "model": ""}

    for line in raw_bytes.splitlines():
        if not line:
            continue
        if b'"CHECKPOINT"' not in line and b'"PLANNER_RESPONSE"' not in line:
            continue
        try:
            obj = json.loads(line.decode("utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue
        t = obj.get("type")
        if t == "CHECKPOINT":
            compactions += 1
            latest_in = 0
            latest_cache = 0
        elif t == "PLANNER_RESPONSE":
            latest_in = int(obj.get("input_tokens") or 0)
            latest_cache = int(obj.get("cache_read_tokens") or 0)
            if obj.get("model"):
                latest_model = str(obj["model"])
    return {
        "exists": True,
        "transcript_path": tp.as_posix(),
        "active_tokens": latest_in + latest_cache,
        "compaction_count": compactions,
        "model": latest_model,
    }


@dataclass(frozen=True)
class AutopilotConfig:
    direction: str
    materials: tuple[str, ...] = ()
    regions: tuple[str, ...] = DEFAULT_REGIONS
    model: str = DEFAULT_MODEL
    mode: str = "once"  # "once" | "continuous"
    agent_mode: str = "auto"  # agy --mode ("auto" | "accept-edits" | "plan")
    context_threshold_ratio: float = 0.30
    max_compactions_per_session: int = 3
    max_turns_per_session: int = 4
    max_generations: int = 4
    max_hours: float = 4.0
    turn_timeout_sec: int = DEFAULT_TURN_TIMEOUT_SEC
    enable_learn: bool = True
    multi_region_mix: bool = True
    read_only_verify: bool = False
    force_template_tower_sprint: bool = False
    sprint_interval_hours: float = DEFAULT_SPRINT_INTERVAL_HOURS
    cadence_path: Path = field(default_factory=lambda: DEFAULT_CADENCE_PATH)
    allow_desktop_override: bool = False
    agy_bin: Optional[str] = None
    run_id: str = ""
    runs_root: Path = field(default_factory=lambda: DATA_DIR / "alphaforge_v4_runs")
    handoffs_root: Path = field(default_factory=lambda: REPO_ROOT / ".scratch" / "handoffs")
    latest_status_path: Optional[Path] = None
    cli_brain_root: Optional[Path] = None

    def resolved_latest_status_path(self) -> Path:
        if self.latest_status_path is not None:
            return self.latest_status_path
        if self.runs_root.resolve() == (DATA_DIR / "alphaforge_v4_runs").resolve():
            return DEFAULT_LATEST_STATUS_PATH
        return self.runs_root / "LATEST_STATUS.md"

    def resolved_run_id(self) -> str:
        if self.run_id:
            return self.run_id
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        tag = "verify" if self.read_only_verify else self.mode
        return f"agy_autopilot_{tag}_{stamp}"


@dataclass
class TurnRecord:
    generation: int
    turn_index: int
    kind: str  # "work" | "handoff" | "learn"
    conversation_id: str
    status: str
    active_tokens: int
    context_window: int
    usage_pct: float
    compaction_count: int
    duration_sec: float
    response_excerpt: str
    error: str = ""
    timestamp_utc: str = ""


@dataclass
class GenerationRecord:
    generation: int
    conversation_id: str
    started_at_utc: str
    finished_at_utc: str = ""
    peak_usage_pct: float = 0.0
    turns: int = 0
    handoff_path: str = ""
    learn_proposal_path: str = ""
    rollover_reason: str = ""


@dataclass
class AutopilotState:
    run_id: str
    track_id: str = AUTOPILOT_TRACK_ID
    direction: str = ""
    model: str = DEFAULT_MODEL
    status: str = "RUNNING"
    started_at_utc: str = ""
    updated_at_utc: str = ""
    generations: list[GenerationRecord] = field(default_factory=list)
    turns: list[TurnRecord] = field(default_factory=list)
    last_handoff_path: str = ""

    def save(self, path: Path) -> None:
        self.updated_at_utc = datetime.now(timezone.utc).isoformat()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)


def _format_rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def build_generation_prompt(
    cfg: AutopilotConfig,
    *,
    generation: int,
    prev_handoff_path: Optional[Path] = None,
    reuser: Optional[ExperienceReuser] = None,
) -> str:
    """Build compact, high-signal prompt connecting Route ① + JobOS + Route ④ + data/forum sources."""
    regions_str = ", ".join(cfg.regions)
    materials_block = (
        "\n".join(f"- `{m}`" for m in cfg.materials)
        if cfg.materials
        else "- 默认入口：`goal/START_HERE.md`、`goal/run_config.json`、`docs/agy_os_autopilot/AGY_OS_AUTOPILOT_WORKFLOW.md`"
    )
    handoff_line = (
        f"请先完整读取上一代交接文档 `@{_format_rel(prev_handoff_path)}`（绝对路径：`{prev_handoff_path.as_posix()}`），承接其中「未完成项」与「下一步行动」直接推进，不要重复探索。\n"
        if prev_handoff_path
        else ""
    )

    if cfg.read_only_verify:
        return (
            f"【{AUTOPILOT_TRACK_ID} · 只读闭环验收 · 第 {generation} 代】\n"
            f"{handoff_line}"
            f"方向：{cfg.direction}\n"
            f"参考资料：\n{materials_block}\n\n"
            "只读验证要求（严禁修改仓库代码、严禁下发回测、严禁调用 `/submit`、严禁读取 `Password/config.yaml`）：\n"
            "1. 确认你能读取工作区闭环核心入口：`goal/run_config.json`（核对 `default_track_id` 与多地区混跑策略 `multi_region_mix`）、"
            "`WebDataScope-1.0.6/data`（华子哥数据源目录是否存在）以及 `scripts/forum_kb/server.py`（本地论坛知识库是否存在）。\n"
            "2. 用最多 6 行中文汇报核查结果、当前第几代会话以及下一代衔接建议，并在末行输出 `AUTOPILOT_VERIFY_GEN_OK`。"
        )

    startup = build_startup_handoff()
    startup_compact = json.dumps(startup, ensure_ascii=False, separators=(",", ":"))
    exp_reuser = reuser or ExperienceReuser()
    primary_region = cfg.regions[0] if cfg.regions else "EUR"
    exp_card = exp_reuser.retrieve(
        region=primary_region,
        universe={"EUR": "TOP1200", "GLB": "TOPDIV3000", "ASI": "MINVOL1M"}.get(primary_region, "TOP3000"),
        top_eff=3,
        top_ineff=3,
        top_imp=2,
        top_audited=2,
    ).render_compact_markdown(max_bytes=2000)

    mix_note = (
        "常规 JobOS 外层总计最多 4 槽。GLB 单独运行，最多 3 个外槽、每批 6 条，仅在活跃高倍率主题期或用户指定时加入。其他地区可混跑，内批 4/6/8。"
        if cfg.multi_region_mix
        else "按单地区顺序推进 JobOS 队列。"
    )

    sprint_info = evaluate_template_tower_sprint_due(
        cfg.cadence_path,
        interval_hours=cfg.sprint_interval_hours,
        force=cfg.force_template_tower_sprint,
    )
    sprint_block = (
        "\n### ★ 最高优先级强制任务（模板轮动与每日可交候选精修）\n"
        f"- 触发状态：`{sprint_info['priority_mode']}`（距上次总结：`{sprint_info['hours_since_last']}h` / 周期 `{sprint_info['interval_hours']}h`）\n"
        "1. **模板总结与强制轮动**：读取广州最新盲筛 SQLite 统计，复盘 `GOOD_RING` / `UNVERIFIED_RING` 实盘命中率，拉黑低产模板、晋升优胜模板，推进双环游标并核对 `region_template_adapter.py` 六区物理适配，**必须确保模板池持续轮动，严禁反复死跑同一批旧模板**。\n"
        "2. **每日可交候选精修（`priority=1`）**：优先 USA、EUR、GLB、ASI 的正式点塔候选，其他地区达标也可。可选单集或合规两类混合保底，走 Stage 3–4 `FULL` 单轴精修。以正式终检结果滚存 3 条来自不同信号簇的候选，由用户按纽约日手动提交。\n"
        if sprint_info["due"]
        else (
            f"\n### 周期状态：`{sprint_info['priority_mode']}`（距上次模板轮动与精修 `{sprint_info['hours_since_last']}h`，满 `{sprint_info['interval_hours']}h` 自动升为最高优先级）\n"
            "- 常规轮先核对当日可交库存，再按过线概率与已核实倍率安排精修。\n"
        )
    )

    return (
        f"你是 WorldQuant BRAIN 路线 ⑦「AGY+JobOS 全自动锻造学习闭环」(`{AUTOPILOT_TRACK_ID}`) 第 {generation} 代主控 Agent（仅运行于 `agy.exe` CLI）。\n"
        "### 执行边界：AGY 准备与入队，广州 JobOS 接管\n"
        "- 巡检和入队前都用 `wq_os_ctl.py --ssh guangzhou status --summary --require-live` 核对服务和快照。命令失败时记录原因并结束本轮。分开汇报快照时间、派发余额 `dispatch_remaining`、平台请求头当日最低余额 `api_remaining`、官方活动计数和终检状态。\n"
        "- 用 `wq_os_ctl.py --ssh guangzhou inventory --category ready` 查正式可交证据、`--category improve` 查精修、`--category pc-review` 查 PC 缺口。`Useful` 预检标签单独汇报。必要时通过标准入口 `enqueue` 一项已校验的 QUICK/FULL 作业。\n"
        "- 禁止 `pause-all`、`resume-all`、`run-pc`、`EXCLUSIVE_PC` 与修改线上调度状态；也禁止用 SSH、MCP 或脚本绕过入口直接运行回测、PC、正式 Check。FULL 终检交给广州的日终流程。\n"
        "- 收到回执后立即汇报 job ID、地区和状态并结束本轮。不要轮询等待回测或终检。下次定时巡检再读结果。回执不明时按原 job ID 查证，禁止重发。\n\n"
        f"{handoff_line}"
        f"### 本轮自主方向（不要询问用户，直接按过线概率 × 倍率决策并推进）\n{cfg.direction}\n"
        f"{sprint_block}\n"
        f"### 参考资料与闭环数据源\n{materials_block}\n"
        f"- **候选地区池**：`{regions_str}`（{mix_note}）\n"
        "- **Q4 每日优选**：先用正式 RA/ATOM 闸门，排除超过 2 类数据的历史候选。普通因子保底用仓库正式门槛。ATOM、TVR ≤ 18%、Margin ≥ 10bp、PC < 0.65 用于择优，双2置顶。同簇比较使用相同日期日 PnL、换手与 Margin。暂缓 IND/GBR S12 扩容。\n"
        "- **ARC 单独人工试点**：ARC 跑 GLB/USA/EUR/ASI 四区，最多 1 个外槽、每批 6 或 8 条父表达式。ARC 由人工单独安排；路线⑦只筛 RA/ATOM。\n"
        "- **数据来源闭环**：① 华子哥 WDS (`WebDataScope-1.0.6/data` / `FieldScreener`)；② 官方 BRAIN API / `cnhkmcp`（字段/数据集/金字塔/进度/相关性）；③ 论坛与官方知识库（`scripts/forum_kb/server.py` + `cnhkmcp` 论坛搜索 + 王哥/Top100 80/20）；④ 历史归因台账（`docs/agents/OPTIMIZATION_LEDGER.json` + `wq_research_v2/config/route1_dual_ring_state.json`）。\n\n"
        "### 执行闭环（D1-Only、禁 `+`/`*`/`trade_when`、零自动 `/submit`、只筛 RA/ATOM。正式过线后由广州日终流程标记，汇报时双2 `Sh>2 & Fit>2` 置顶）\n"
        "1. **查状态与缺口**：先看广州 JobOS 状态与当日已跑额度，核对 `GLB` 与快区混跑队列深度（保持 8–10 天冗余，<3 天补队）。一轮只处理一个主要卡点。\n"
        "2. **查论坛与历史经验**：针对当前卡点（如 `LOW_2Y_SHARPE` / `HIGH_PC` / `LOW_FITNESS` / 双2冲刺），先检索本地 `forum_kb` / `cnhkmcp` 论坛与历史台账，严禁重复已知 `[无效]` 路径。\n"
        "3. **动态分级子代理 + 控制变量优化与补队**：配合路线 ① 双环副本（`docs/agy_os_autopilot/cloned_sources/`）与 Job-OS（`multiday_queue.py` / `wq_os_ctl.py`）生成并校验新候选。按任务难度动态派发子代理省主模型额度：简单只读盘点/计数/模板统计派 **`dsh-flash`**（并发 2–3 路，≤4 轮），复杂归因/双2与降 PC 设计/多文件改动派 **`dsh-pro`**；若 `dsh-opencode-go` 额度不足，可探测本地 **`http://127.0.0.1:7863/v1`**（凭据读取仓库外 `~/.gemini/config/workbuddy_local.env`，严禁打印或写入仓库）动态接力。\n"
        "4. **落账与汇报**：优先定向查询。入队前留计划与 spec，入队后由入口保存实际回执。有已核实结果时再更新 `docs/agents/OPTIMIZATION_LEDGER.json` 与简明战报 `docs/agy_os_autopilot/agy_os_autopilot_log.md`（前缀 `[TRACK:agy_os_autopilot_v1]`）。\n"
        "- 若本阶段全部目标已完成无需续跑，末行输出 `AUTOPILOT_GOAL_REACHED`；若当前队列充足等待下次窗口，末行输出 `AUTOPILOT_WAIT_NEXT_WINDOW`。\n\n"
        f"启动摘要：{startup_compact}\n\n{exp_card}\n"
    )


def build_handoff_prompt(handoff_abs: Path, cfg: AutopilotConfig, generation: int) -> str:
    rel = _format_rel(handoff_abs)
    ledger_line = (
        ""
        if cfg.read_only_verify
        else "1. 先确保本轮实证 `[有效]/[无效]` 结论已写入 `docs/agents/OPTIMIZATION_LEDGER.json` 与 `docs/agy_os_autopilot/agy_os_autopilot_log.md`。\n"
    )
    return (
        f"当前第 {generation} 代会话即将切入下一代全新会话，请立即完成交接文档（严禁再开启耗时新任务）：\n"
        f"{ledger_line}"
        f"请将结构化交接文档（≤40 行）写入 `{handoff_abs.as_posix()}`（相对路径 `{rel}`），固定包含 5 节：\n"
        "1. `## 1. 当前目标（Goal）`\n"
        "2. `## 2. 本代已完成与实测数据（Completed & Evidence）`\n"
        "3. `## 3. 论坛/历史经验关键结论（Lessons & Constraints）`\n"
        "4. `## 4. 未完成项与 Job-OS 队列状态（Open Items）`\n"
        "5. `## 5. 下一代精确第一步（Exact Next Step）`\n"
        "记录作业 ID、回执路径、已核实结果、唯一下一步。使用证据文件链接，勿重抄日志。"
        "写完后在回复中用 2 行确认文件路径并输出 `HANDOFF_WRITTEN_OK`。"
    )


def build_learn_prompt(cfg: AutopilotConfig, generation: int) -> str:
    return (
        f"/learn 总结第 {generation} 代围绕「{cfg.direction[:80]}」发现的最具复用价值的一条规律、排障经验或 Job-OS 多地区混跑/优化要点，"
        "生成简洁可审阅的学习提案（如无新增可复用规律则说明无需新增）。"
    )


def invoke_agy_turn(
    prompt: str,
    *,
    agy_bin: str,
    model: str,
    agent_mode: str = "auto",
    conversation_id: Optional[str] = None,
    timeout_sec: int = DEFAULT_TURN_TIMEOUT_SEC,
    cwd: Path = REPO_ROOT,
    queue_receipt_path: Path | None = None,
) -> dict[str, Any]:
    """Execute one headless `agy.exe --output-format json` turn and parse envelope."""
    cmd = [
        agy_bin,
        "--model",
        model,
        "--output-format",
        "json",
        "--print-timeout",
        f"{max(30, int(timeout_sec))}s",
    ]
    if agent_mode:
        cmd.extend(["--mode", agent_mode])
    if conversation_id:
        cmd.extend(["--conversation", conversation_id])
    cmd.extend(["-p", prompt])

    env = os.environ.copy()
    env["CONTEXT_GUARD_AUTOPILOT"] = "1"
    ssh_config = Path.home() / ".ssh" / "config"
    if ssh_config.is_file():
        env["WQ_AGY_SSH_CONFIG"] = str(ssh_config)
    env.pop("WQ_AGY_QUEUE_RECEIPTS", None)
    if queue_receipt_path is not None:
        env["WQ_AGY_QUEUE_RECEIPTS"] = str(queue_receipt_path.resolve())
    env["PYTHONPATH"] = os.pathsep.join(
        filter(None, [str(REPO_ROOT / "wq_research_v2" / "src"), env.get("PYTHONPATH", "")])
    )

    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec + 30,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "returncode": 124,
            "conversation_id": conversation_id or "",
            "status": "TIMEOUT",
            "response": "",
            "error": f"agy turn exceeded {timeout_sec + 30}s wall timeout",
            "duration_seconds": round(time.monotonic() - t0, 2),
            "usage": {},
        }

    elapsed = round(time.monotonic() - t0, 2)
    raw = (proc.stdout or "").strip()
    data: dict[str, Any] = {}
    if raw:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            # Handle trailing/leading log lines around final JSON envelope
            for line in reversed(raw.splitlines()):
                line = line.strip()
                if line.startswith("{") and line.endswith("}"):
                    try:
                        data = json.loads(line)
                        break
                    except json.JSONDecodeError:
                        continue
    if not isinstance(data, dict) or not data:
        data = {
            "conversation_id": conversation_id or "",
            "status": "ERROR" if proc.returncode != 0 else "SUCCESS",
            "response": raw[:1000],
            "error": (proc.stderr or "")[:500],
            "usage": {},
        }
    data["returncode"] = proc.returncode
    if proc.returncode != 0:
        for detail in (str(data.get("error") or ""), proc.stderr or "", raw):
            if "print timeout after " in detail.lower():
                data["status"] = "TIMEOUT"
                data["error"] = detail
                break
    data.setdefault("duration_seconds", elapsed)
    if not data.get("conversation_id") and conversation_id:
        data["conversation_id"] = conversation_id
    return data


def _harvest_learn_proposal(
    conversation_id: str,
    dest_dir: Path,
    generation: int,
    cli_brain_root: Optional[Path] = None,
) -> str:
    if not conversation_id:
        return ""
    src = resolve_cli_brain_dir(conversation_id, cli_brain_root) / "learning_proposal.md"
    if not src.is_file():
        return ""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dst = dest_dir / f"gen{generation:02d}_learning_proposal.md"
    shutil.copy2(src, dst)
    return dst.as_posix()


def _to_cst_str(iso_utc: str) -> str:
    if not iso_utc:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_utc.replace("Z", "+00:00"))
        return dt.astimezone(CST_TZ).strftime("%Y-%m-%d %H:%M:%S CST")
    except ValueError:
        return iso_utc


def render_latest_status_markdown(
    state: AutopilotState,
    cfg: AutopilotConfig,
    run_dir: Path,
) -> str:
    """Render an ultra-compact (<=30 lines) local status card for low-context reading."""
    dir_oneline = " ".join((state.direction or "").split())
    if len(dir_oneline) > 120:
        dir_oneline = dir_oneline[:117] + "..."
    last_cid = next((g.conversation_id for g in reversed(state.generations) if g.conversation_id), "")
    peak_pct = max((g.peak_usage_pct for g in state.generations), default=0.0)
    total_sec = sum(t.duration_sec for t in state.turns)
    work_turns = [t for t in state.turns if t.kind == "work"]
    last_turn = work_turns[-1] if work_turns else (state.turns[-1] if state.turns else None)

    if last_turn is None:
        summary_body = "（第 1 轮 `agy.exe` CLI 执行中，完成后自动刷新本卡）"
    else:
        raw = (last_turn.response_excerpt or last_turn.error or "（无文本输出）").strip()
        compact_lines = [ln.strip() for ln in raw.splitlines() if ln.strip()][:6]
        summary_body = "\n".join(compact_lines)
        if len(summary_body) > 420:
            summary_body = summary_body[:417] + "..."

    timeline_p = (run_dir / "TIMELINE.md").as_posix()
    state_p = (run_dir / "state.json").as_posix()
    log_p = (REPO_ROOT / "docs" / "agy_os_autopilot" / "agy_os_autopilot_log.md").as_posix()
    handoff_line = (
        f"- **交接文档**: [{Path(state.last_handoff_path).name}](file:///{state.last_handoff_path})"
        if state.last_handoff_path
        else "- **交接文档**: —"
    )
    receipt_path = run_dir / "JOBOS_RECEIPTS.jsonl"
    if receipt_path.is_file():
        handoff_line += f"\n- **广州入队回执**: [JOBOS_RECEIPTS.jsonl](file:///{receipt_path.as_posix()})"
    lines = [
        f"# Route ⑦ 定时运行最新速报 (`{state.status}`)",
        "",
        f"- **Run ID**: `{state.run_id}` | **模型**: `{state.model}` | **CLI 会话**: `{last_cid[:8] or '启动中'}`",
        f"- **开始**: `{_to_cst_str(state.started_at_utc)}` | **更新**: `{_to_cst_str(state.updated_at_utc)}`",
        f"- **进度**: `{len(state.generations)}` 代 / `{len(state.turns)}` 轮 | 峰值上下文 `{peak_pct:.1f}%` | 累计耗时 `{total_sec:.1f}s`",
        f"- **方向**: {dir_oneline}",
        "",
        "## 最新结论摘录",
        "",
        summary_body,
        "",
        "## 本地直读入口",
        f"- **过程总览**: [TIMELINE.md](file:///{timeline_p}) · [state.json](file:///{state_p})",
        f"- **累计战报**: [agy_os_autopilot_log.md](file:///{log_p})",
        handoff_line,
        "",
    ]
    return "\n".join(lines)


def render_timeline_markdown(state: AutopilotState, cfg: AutopilotConfig) -> str:
    lines = [
        f"# AGY Autopilot 历史过程总览 (`{state.run_id}`)",
        "",
        f"- **路线**: `{state.track_id}` | **状态**: `{state.status}` | **模型**: `{state.model}`",
        f"- **方向**: {state.direction}",
        f"- **地区池**: `{', '.join(cfg.regions)}` | **多地区混跑**: `{cfg.multi_region_mix}` | **上下文换代阈值**: `{cfg.context_threshold_ratio * 100:.0f}%`",
        f"- **开始时间 (UTC)**: `{state.started_at_utc}` | **最后更新 (UTC)**: `{state.updated_at_utc}`",
        "",
        "## 各代会话与学习产物",
        "",
        "| 代数 | 会话 ID | 轮数 | 峰值上下文 | 换代原因 | 交接文档 | `/learn` 学习提案 |",
        "| :---: | --- | :---: | :---: | --- | --- | --- |",
    ]
    for g in state.generations:
        h_link = f"[{Path(g.handoff_path).name}](file:///{g.handoff_path})" if g.handoff_path else "—"
        l_link = f"[{Path(g.learn_proposal_path).name}](file:///{g.learn_proposal_path})" if g.learn_proposal_path else "—"
        lines.append(
            f"| Gen {g.generation:02d} | `{g.conversation_id[:8]}` | {g.turns} | {g.peak_usage_pct:.1f}% | "
            f"{g.rollover_reason or '—'} | {h_link} | {l_link} |"
        )
    lines.extend(
        [
            "",
            "## 逐轮执行明细",
            "",
            "| 代/轮 | 类型 | 状态 | 上下文占用 | 耗时 | 摘要 |",
            "| :---: | :---: | :---: | :---: | ---: | --- |",
        ]
    )
    for t in state.turns:
        excerpt = (t.response_excerpt or t.error or "").replace("\n", " ").replace("|", r"\|")[:110]
        lines.append(
            f"| G{t.generation:02d}-T{t.turn_index} | `{t.kind}` | `{t.status}` | "
            f"{t.usage_pct:.1f}% (`{t.active_tokens:,}`) | {t.duration_sec:.1f}s | {excerpt} |"
        )
    lines.append("")
    return "\n".join(lines)


def _initial_quota_reset_delay(result: dict[str, Any]) -> int | None:
    error = str(result.get("error") or "").lower()
    if (result.get("status") != "ERROR" or not error.startswith("individual quota reached.")
            or result.get("response") or any((result.get("usage") or {}).values())):
        return None
    reset = re.search(r"\bresets in (?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?\.?\s*$", error)
    if not reset or not any(reset.groups()):
        return None
    hours, minutes, seconds = (int(part or 0) for part in reset.groups())
    return hours * 3600 + minutes * 60 + seconds + 1


def run_autopilot(
    cfg: AutopilotConfig,
    *,
    turn_runner: Optional[Callable[..., dict[str, Any]]] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> AutopilotState:
    """Run the multi-generation hands-free AGY closed-loop supervisor."""
    if turn_runner is None and not cfg.read_only_verify:
        enforce_agy_cli_only(allow_desktop_override=cfg.allow_desktop_override)

    agy_bin = cfg.agy_bin or locate_agy_executable()
    if not agy_bin and turn_runner is None:
        raise FileNotFoundError("Antigravity CLI (`agy.exe`) not found in PATH or ~/.gemini/bin/agy.exe")

    sprint_due_before_run = (
        False
        if cfg.read_only_verify
        else evaluate_template_tower_sprint_due(
            cfg.cadence_path,
            interval_hours=cfg.sprint_interval_hours,
            force=cfg.force_template_tower_sprint,
        )["due"]
    )

    run_id = cfg.resolved_run_id()
    run_dir = cfg.runs_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    state_path = run_dir / "state.json"
    timeline_path = run_dir / "TIMELINE.md"
    latest_status_path = cfg.resolved_latest_status_path()
    proposals_dir = run_dir / "learn_proposals"

    window = resolve_model_context_window(cfg.model)
    runner = turn_runner or invoke_agy_turn
    deadline = time.monotonic() + max(0.05, cfg.max_hours) * 3600.0
    max_gens = 1 if cfg.mode == "once" and not cfg.read_only_verify else max(1, cfg.max_generations)

    state = AutopilotState(
        run_id=run_id,
        direction=cfg.direction,
        model=cfg.model,
        status="RUNNING",
        started_at_utc=datetime.now(timezone.utc).isoformat(),
    )

    def _persist() -> None:
        state.save(state_path)
        timeline_path.write_text(render_timeline_markdown(state, cfg), encoding="utf-8")
        latest_status_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_latest = latest_status_path.with_suffix(".tmp")
        tmp_latest.write_text(render_latest_status_markdown(state, cfg, run_dir), encoding="utf-8")
        tmp_latest.replace(latest_status_path)
        receipt_payload = build_business_receipt(state, run_dir)
        receipt_json_path = run_dir / "RECEIPT.json"
        tmp_receipt = receipt_json_path.with_suffix(".tmp")
        tmp_receipt.write_text(json.dumps(receipt_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_receipt.replace(receipt_json_path)

    # Persist RUNNING card immediately so local files exist before Turn 1 finishes
    _persist()

    prev_handoff: Optional[Path] = None
    receipt_path = run_dir / "JOBOS_RECEIPTS.jsonl"
    backoff_schedule = (10.0, 30.0, 60.0)

    def _call_with_retry(prompt: str, cid: Optional[str], *, enqueue: bool = False) -> dict[str, Any]:
        last_res: dict[str, Any] = {}
        for attempt in range(len(backoff_schedule) + 1):
            last_res = runner(
                prompt,
                agy_bin=agy_bin or "agy",
                model=cfg.model,
                agent_mode=cfg.agent_mode,
                conversation_id=cid,
                timeout_sec=cfg.turn_timeout_sec,
                cwd=REPO_ROOT,
                queue_receipt_path=receipt_path if enqueue else None,
            )
            if enqueue:
                # Only an initial, pre-execution quota rejection can be retried on a write-capable turn.
                if attempt == 0 and not state.turns and not receipt_path.is_file():
                    delay = _initial_quota_reset_delay(last_res)
                    if delay is not None and delay + cfg.turn_timeout_sec + 30 <= deadline - time.monotonic():
                        state.status = "WAITING_AGY_QUOTA"
                        _persist()
                        sleep_fn(delay)
                        state.status = "RUNNING"
                        _persist()
                        continue
                return last_res
            err_txt = f"{last_res.get('error', '')} {last_res.get('response', '')}".lower()
            is_transient = last_res.get("status") == "ERROR" and any(
                tok in err_txt for tok in ("429", "rate limit", "temporarily", "connection", "502", "503")
            )
            if not is_transient or attempt >= len(backoff_schedule):
                return last_res
            sleep_fn(backoff_schedule[attempt])
        return last_res

    def _measure_context(cid: str, res: dict[str, Any]) -> tuple[int, int]:
        stats = inspect_cli_transcript(cid, cfg.cli_brain_root) if cid else {"exists": False}
        if stats.get("exists") and stats.get("active_tokens", 0) > 0:
            return int(stats["active_tokens"]), int(stats.get("compaction_count", 0))
        usage = res.get("usage") if isinstance(res.get("usage"), dict) else {}
        tokens = int(usage.get("input_tokens") or 0) + int(usage.get("cache_read_tokens") or 0)
        return tokens, int(stats.get("compaction_count", 0))

    stop_all = False
    for gen in range(1, max_gens + 1):
        if time.monotonic() >= deadline:
            state.status = "STOPPED_MAX_HOURS"
            break

        gen_rec = GenerationRecord(
            generation=gen,
            conversation_id="",
            started_at_utc=datetime.now(timezone.utc).isoformat(),
        )
        state.generations.append(gen_rec)
        cid: Optional[str] = None
        rollover_reason = ""

        max_work_turns = 1 if cfg.read_only_verify else max(1, cfg.max_turns_per_session)
        for turn_idx in range(1, max_work_turns + 1):
            if turn_idx == 1:
                prompt = build_generation_prompt(cfg, generation=gen, prev_handoff_path=prev_handoff)
            else:
                prompt = (
                    "继续按本代方向推进下一个最小闭环步骤（先核验上一步实证结果，再做单一变量优化或队列/论坛核查，"
                    "更新台账与日志；若全部完成输出 `AUTOPILOT_GOAL_REACHED`，若队列充足等待下窗口输出 `AUTOPILOT_WAIT_NEXT_WINDOW`）。"
                )

            res = _call_with_retry(prompt, cid, enqueue=not cfg.read_only_verify)
            cid = str(res.get("conversation_id") or cid or "")
            if cid and not gen_rec.conversation_id:
                gen_rec.conversation_id = cid

            active_tokens, compactions = _measure_context(cid, res)
            pct = round((active_tokens / window) * 100.0, 2) if window > 0 else 0.0
            gen_rec.turns += 1
            gen_rec.peak_usage_pct = max(gen_rec.peak_usage_pct, pct)
            resp_text = str(res.get("response") or "")
            status = str(res.get("status") or "ERROR")

            state.turns.append(
                TurnRecord(
                    generation=gen,
                    turn_index=turn_idx,
                    kind="work",
                    conversation_id=cid,
                    status=status,
                    active_tokens=active_tokens,
                    context_window=window,
                    usage_pct=pct,
                    compaction_count=compactions,
                    duration_sec=float(res.get("duration_seconds") or 0.0),
                    response_excerpt=resp_text.strip()[:260],
                    error=str(res.get("error") or "")[:200],
                    timestamp_utc=datetime.now(timezone.utc).isoformat(),
                )
            )
            _persist()

            if status != "SUCCESS":
                rollover_reason = f"TURN_ERROR:{status}"
                stop_all = True
                state.status = f"FAILED_{status}"
                break

            if receipt_path.is_file() and not cfg.read_only_verify:
                rollover_reason = "QUEUE_HANDOFF"
                stop_all = True
                state.status = "COMPLETED_QUEUE_HANDOFF"
                break

            if "AUTOPILOT_GOAL_REACHED" in resp_text:
                rollover_reason = "GOAL_REACHED"
                stop_all = True
                state.status = "COMPLETED_GOAL_REACHED"
                break
            if "AUTOPILOT_WAIT_NEXT_WINDOW" in resp_text:
                rollover_reason = "WAIT_NEXT_WINDOW"
                stop_all = True
                state.status = "COMPLETED_WAIT_NEXT_WINDOW"
                break

            if active_tokens / window >= cfg.context_threshold_ratio:
                rollover_reason = f"CONTEXT_THRESHOLD_{pct:.1f}%"
                break
            if compactions >= cfg.max_compactions_per_session:
                rollover_reason = f"MAX_COMPACTIONS_{compactions}"
                break
            if time.monotonic() >= deadline:
                rollover_reason = "MAX_HOURS_REACHED"
                stop_all = True
                state.status = "STOPPED_MAX_HOURS"
                break

        if not rollover_reason:
            rollover_reason = (
                "VERIFY_ROLLOVER" if cfg.read_only_verify else f"MAX_TURNS_{max_work_turns}"
            )
        gen_rec.rollover_reason = rollover_reason

        # Closing phase: write handoff doc & run /learn (whenever we have a live cid and didn't hard-crash)
        need_handoff = bool(cid) and not state.status.startswith("FAILED_") and not receipt_path.is_file() and (
            gen < max_gens or not stop_all or cfg.mode == "once" or cfg.read_only_verify
        )
        if need_handoff and cid:
            handoff_abs = cfg.handoffs_root / f"HANDOFF_{run_id}_gen{gen:02d}.md"
            handoff_abs.parent.mkdir(parents=True, exist_ok=True)
            h_res = _call_with_retry(build_handoff_prompt(handoff_abs, cfg, gen), cid)
            h_tokens, h_comp = _measure_context(cid, h_res)
            h_pct = round((h_tokens / window) * 100.0, 2) if window > 0 else 0.0
            state.turns.append(
                TurnRecord(
                    generation=gen,
                    turn_index=gen_rec.turns + 1,
                    kind="handoff",
                    conversation_id=cid,
                    status=str(h_res.get("status") or "ERROR"),
                    active_tokens=h_tokens,
                    context_window=window,
                    usage_pct=h_pct,
                    compaction_count=h_comp,
                    duration_sec=float(h_res.get("duration_seconds") or 0.0),
                    response_excerpt=str(h_res.get("response") or "").strip()[:240],
                    error=str(h_res.get("error") or "")[:200],
                    timestamp_utc=datetime.now(timezone.utc).isoformat(),
                )
            )
            if not handoff_abs.is_file():
                # Fallback: synthesize minimal handoff from model response so next generation never breaks
                handoff_abs.write_text(
                    f"# 自动交接文档 ({run_id} · Gen {gen:02d})\n\n"
                    f"- 来源会话: `{cid}`\n- 方向: {cfg.direction}\n\n"
                    f"## 本代输出摘要\n{h_res.get('response') or '(无输出)'}\n",
                    encoding="utf-8",
                )
            gen_rec.handoff_path = handoff_abs.as_posix()
            state.last_handoff_path = handoff_abs.as_posix()
            prev_handoff = handoff_abs
            _persist()

            if cfg.enable_learn and (not cfg.read_only_verify or gen == 1):
                l_res = _call_with_retry(build_learn_prompt(cfg, gen), cid)
                l_tokens, l_comp = _measure_context(cid, l_res)
                l_pct = round((l_tokens / window) * 100.0, 2) if window > 0 else 0.0
                proposal_dst = _harvest_learn_proposal(cid, proposals_dir, gen, cfg.cli_brain_root)
                gen_rec.learn_proposal_path = proposal_dst
                state.turns.append(
                    TurnRecord(
                        generation=gen,
                        turn_index=gen_rec.turns + 2,
                        kind="learn",
                        conversation_id=cid,
                        status=str(l_res.get("status") or "ERROR"),
                        active_tokens=l_tokens,
                        context_window=window,
                        usage_pct=l_pct,
                        compaction_count=l_comp,
                        duration_sec=float(l_res.get("duration_seconds") or 0.0),
                        response_excerpt=str(l_res.get("response") or "").strip()[:240],
                        error=str(l_res.get("error") or "")[:200],
                        timestamp_utc=datetime.now(timezone.utc).isoformat(),
                    )
                )
                _persist()

        gen_rec.finished_at_utc = datetime.now(timezone.utc).isoformat()
        _persist()
        if stop_all:
            break

    if state.status == "RUNNING":
        state.status = "COMPLETED"
    if sprint_due_before_run and not state.status.startswith("FAILED_"):
        record_template_tower_sprint_completed(run_id, cfg.cadence_path)
    _persist()
    return state


def _assemble_scheduled_receipt(payload: dict[str, Any], log_dir: Path) -> dict[str, Any]:
    """Merge optional run_dir/RECEIPT.json with scheduler payload and classify business_status if omitted."""
    now_iso = datetime.now(timezone.utc).isoformat()
    run_id = str(payload.get("run_id") or "").strip()
    base: dict[str, Any] = {}
    run_dir: Optional[Path] = None
    if run_id:
        candidate_dir = log_dir / run_id
        if candidate_dir.is_dir():
            run_dir = candidate_dir
            run_receipt = candidate_dir / "RECEIPT.json"
            if run_receipt.is_file():
                try:
                    loaded = json.loads(run_receipt.read_text(encoding="utf-8-sig"))
                    if isinstance(loaded, dict):
                        base = loaded
                except (OSError, json.JSONDecodeError):
                    base = {}

    slot = str(payload.get("slot") or base.get("slot") or "manual").strip() or "manual"
    track_id = str(payload.get("track_id") or base.get("track_id") or AUTOPILOT_TRACK_ID)
    internal_status = str(base.get("internal_status") or payload.get("internal_status") or "").strip()
    if not internal_status:
        exit_code = payload.get("exit_code")
        internal_status = "COMPLETED" if exit_code == 0 else f"FAILED_EXIT_{exit_code if exit_code is not None else 'UNKNOWN'}"

    lock_state = str(payload.get("lock_state") or base.get("lock_state") or "ACQUIRED").strip().upper()
    lock_skipped = bool(payload.get("lock_skipped", lock_state in ("HELD_BY_OTHER", "SKIPPED", "LOCK_SKIPPED")))

    preflight_summary = payload.get("preflight_summary")
    if not isinstance(preflight_summary, dict):
        preflight_summary = dict(base.get("preflight_summary") or {})
    if "preflight_ok" in payload:
        preflight_ok = bool(payload["preflight_ok"])
    else:
        preflight_ok = bool(preflight_summary.get("preflight_ok", bool(preflight_summary)))

    job_ids: list[str] = list(payload.get("job_ids") or base.get("job_ids") or [])
    accepted_items = int(payload.get("accepted_items") if payload.get("accepted_items") is not None else (base.get("accepted_items") or 0))
    has_queue_receipt = bool(job_ids)
    if run_dir is not None and not has_queue_receipt:
        r_jids, r_items, r_has = _read_jobos_receipts(run_dir)
        if r_has:
            has_queue_receipt = True
            if r_jids:
                job_ids = r_jids
            if accepted_items == 0 and r_items > 0:
                accepted_items = r_items

    conversation_ids: list[str] = list(payload.get("conversation_ids") or base.get("conversation_ids") or [])
    started_at_utc = str(payload.get("started_at_utc") or base.get("started_at_utc") or now_iso)
    finished_at_utc = str(payload.get("finished_at_utc") or base.get("finished_at_utc") or now_iso)
    exit_reason = str(payload.get("exit_reason") or base.get("exit_reason") or internal_status)
    blocked_reason = str(payload.get("blocked_reason") or "")
    if not blocked_reason and exit_reason.upper().startswith("WAITING_JOBOS"):
        blocked_reason = exit_reason

    explicit_status = payload.get("business_status")
    if explicit_status is not None and str(explicit_status).strip() != "":
        business_status = str(explicit_status).strip()
    else:
        business_status = classify_business_status(
            internal_status,
            has_queue_receipt=has_queue_receipt,
            preflight_ok=preflight_ok,
            lock_skipped=lock_skipped,
            blocked_reason=blocked_reason,
        )

    last_completed_step = str(payload.get("last_completed_step") or base.get("last_completed_step") or "").strip()
    if (not last_completed_step or last_completed_step == "AUTOPILOT_INIT") and preflight_ok and not lock_skipped:
        last_completed_step = "03_DETERMINISTIC_PREFLIGHT"
    if not last_completed_step:
        last_completed_step = "01_LOCK_CHECK" if lock_skipped else "AUTOPILOT_INIT"

    next_action = str(payload.get("next_action") or "").strip()
    if not next_action:
        if business_status in BUSINESS_STATUSES:
            reuse_base = base.get("business_status") == business_status
            next_action = (
                str(base.get("next_action") or "").strip() if reuse_base else ""
            ) or _default_next_action(business_status, has_queue_receipt=has_queue_receipt)
        else:
            next_action = ""

    return {
        "slot": slot,
        "run_id": run_id,
        "track_id": track_id,
        "business_status": business_status,
        "internal_status": internal_status,
        "lock_state": lock_state,
        "started_at_utc": started_at_utc,
        "finished_at_utc": finished_at_utc,
        "exit_reason": exit_reason,
        "last_completed_step": last_completed_step,
        "job_ids": job_ids,
        "accepted_items": accepted_items,
        "conversation_ids": conversation_ids,
        "preflight_summary": preflight_summary,
        "next_action": next_action,
    }


def _cli_main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m wq_research_v2.agy_autopilot",
        description="Lightweight receipt CLI helper for Route 7 scheduled runs.",
    )
    parser.add_argument(
        "--write-receipt",
        action="store_true",
        help="Read JSON receipt payload from --input (file path or '-' for stdin) and persist via write_scheduled_receipt.",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=DATA_DIR / "alphaforge_v4_runs",
        help="Directory for LAST_RECEIPT_<slot>.json and SCHEDULER_RECEIPTS.jsonl.",
    )
    parser.add_argument(
        "--input",
        default="-",
        help="JSON payload path or '-' for stdin (default '-').",
    )
    args = parser.parse_args(argv)
    if not args.write_receipt:
        parser.error("specify --write-receipt")
    if args.input == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(args.input).read_text(encoding="utf-8-sig")
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("Receipt input JSON must be an object")
    receipt = _assemble_scheduled_receipt(payload, args.log_dir)
    out_path = write_scheduled_receipt(args.log_dir, receipt)
    print(json.dumps({"written": out_path.as_posix(), "business_status": receipt["business_status"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli_main())
