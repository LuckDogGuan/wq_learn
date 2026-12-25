# WorldQuant BRAIN Workspace (`AGENTS.md`)

- **Engine & tests**: `wq_research_v2/` (`src/wq_research_v2/`, `tests/`, `config/`). Verify edits: `python wq_research_v2/check_env.py` & `python -m pytest wq_research_v2/tests -v`.
- **Live state & docs**: `goal/run_config.json` (SSOT), `goal/START_HERE.md`, `GLOSSARY.md`, `docs/adr/`, `.scratch/<feature>/` (triage labels = tickets only, never Alpha tags).

## Hard Guardrails

- **CI-enforced** (`test_repo_guardrails.py`): D1 only, no `+`/`*`/`trade_when`, `lambda_max <= 1`, slots `<= 4` (GLB solo `3×6`, others `<=4` & `4/6/8`; ARC ⑧ `1×8→7→6`), immutable `COMPLETED_FULL`/`RESULTS_UNOBSERVED`, reconcile `<= 1`, empty-200 PC -> `PENDING_PC_COMPUTING`, no credential leaks.
- **Scheduled submit**: JobOS alone may auto-submit user-listed IDs via `submission-plan` after final gates and drain. One attempt; read-only reconciliation.
- **Forbidden**: Local Web GUI, edits in `reference/` or `legacy_core/Core/runtime_data/`, agent reads/prints of `Password/config.yaml`.
- **Scope**: **5 regions ONLY (`EUR/USA/GBR/GLB/ASI`)** — no other regions without user order; `<=2` categories/signal; inspect **recent 2 months only** (anti-overfit, else Route ⑦ more categories); **backtest ALL qualifying candidates/categories** (not top-1 only); reconcile transient errors max 1x -> `RESULTS_UNOBSERVED`.

## Domain Judgment & Traps

- **Delivery & Auto-`PATCH`**: Passing RA `0-FAIL` + `SC <= 0.60` + pool-ortho (`< 0.68`) + `PC < 0.70` -> top **`Margin`** gets auto-`PATCH` `Useful` (`PPA_Useful` on PPA) + `SC 0.xxx PC 0.xxx` & notify. `PC >= 0.70`/runner-up -> `SC_PASS`; prior `0.60 < SC < 0.70` & `PC < 0.70` -> `SC60_BACKUP` (fallback; new runs drop `SC > 0.60`).
- **Double-2, Unlit Towers (`<3`) & Margin (`goal/run_config.json`)**: Surface `DOUBLE2_EXCELLENT` (`S>2&F>2`) first; `12.5%` TVR kink (`S*sqrt(|Ret|/max(TVR,0.125))`). **Unlit = `count<3`** (`>=3` lit). Review Margin (never blocks auto-sims; `TVR 5-20%`): primary/floor bp USA `10/6`, EUR `12/10`, GLB/GBR `12-15/10`, ASI `15/12`; keep `<floor` as `LOW_MARGIN_TOWER_ONLY` for `<3` towers.
- **RA vs PPA**: Keep separate. PPA-shaped alphas (`<= 8` counted ops, `<= 3` fields) run PPA check first and can show a fake `Prod Correlation FAIL` when PPA SC >= 0.50; Pure PPA needs >=100-char English description & active Power Pool Theme.
- **Worker Pool**: PC, `/simulations`, and `/check`+`/submit` are mutually exclusive. Drain local & Guangzhou sims before PC (`max_slots=1`). `/check` is for JobOS final gates, `submit_alphas_v2.py`, or urgent debug. Submit/batch-`/check` only `20:00–12:45 CST`.
- **CHN/TOP2000U Short-Cost Trap**: High borrow cost (~4–6%/yr) yields `-1.5` to `-2.5` Sharpe on both `+x` and `reverse(x)` for zero-signal alphas; never auto-flip on negative Sharpe alone.
- **Queue, Stages & Research**: Active theme (`docs/整理与研究/workflow/D1_THEME_PRIORITY_CALENDAR.md`) > region fallback (`EUR > USA > GBR > GLB > ASI`); keep 8–10d queued (refill `< 3d`). S1–2 `decay=0`/`SUBINDUSTRY`, S2+ `maxTrade="ON"`; S3–4 `FULL` + 1–2 params/round -> log `[有效]`/`[无效]` in `docs/agents/OPTIMIZATION_LEDGER.json`. Research 80% Wang/Top100/Admin.
- **Route ⑦ (`agy_os_autopilot_v1`, `agy.exe`-only)**: Screen `RA`/`ATOM` only (never touch `PPA` unless requested); **refuse & warn in Antigravity Desktop App** (must run via `agy.exe` CLI / `WQ_AGY_Autopilot_*`). Every 1–2d (`36h`) run top-priority template rotation + tower sprint.
