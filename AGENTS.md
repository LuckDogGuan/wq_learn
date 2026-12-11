# WorldQuant BRAIN Workspace (`AGENTS.md`)

- **Engine & tests**: `wq_research_v2/` (`src/wq_research_v2/`, `tests/`, `config/`). Verify edits: `python wq_research_v2/check_env.py` & `python -m pytest wq_research_v2/tests -v`.
- **Live state & docs**: `goal/run_config.json` (SSOT), `goal/START_HERE.md`, `GLOSSARY.md`, `docs/adr/`, `.scratch/<feature>/` (triage labels = tickets only, never Alpha tags).

## Hard Guardrails

- **CI-enforced** (`test_repo_guardrails.py`): D1-Only (`delay == 1`), no `+`/`*`/`trade_when` (`min(rank(A), rank(B))`/`reverse(min(...))`), `lambda_max <= 1`, slots `<= 4` (`GLB<=3` solo+`4`/batch, others `<=4` & `4/6/8`), `COMPLETED_FULL`/`RESULTS_UNOBSERVED` immutable, reconcile `<= 1`, empty-200 PC -> `PENDING_PC_COMPUTING`, zero `/submit` or credential leaks.
- **Read-only / forbidden**: Never call `POST /alphas/{id}/submit`, build a local Web GUI, edit `reference/` or `legacy_core/Core/runtime_data/`, or read/print `Password/config.yaml`.
- **Scope**: Max 2 data categories/signal; `GLB` opt-in only (active high-multiplier theme or user request); reconcile transient errors max 1x read-only -> `RESULTS_UNOBSERVED` (no blind resend).

## Domain Judgment & Traps

- **Delivery & Auto-`PATCH`**: Passing RA `0-FAIL` + `SC < 0.65` + pool-orthogonal (`< 0.68`) + `PC < 0.70` -> highest **`Margin`** wins; auto-`PATCH /alphas/{id}` tag `Useful` (`PPA_Useful` on PPA) + alias `SC 0.xxx PC 0.xxx` (incl. higher-Margin cluster upgrade) and notify user without asking first. Passing RA + `SC < 0.65` with `PC >= 0.70` or runner-up -> `SC_PASS` + same alias.
- **Double-2 Priority Target (`Sharpe > 2.0 & Fitness > 2.0`)**: Keep tagging all standard passing alphas as above, and surface any Double-2 alpha (`DOUBLE2_EXCELLENT`) first with top-priority highlight. In Stage 3–4, exploit `Fitness = Sharpe * sqrt(|Returns| / max(Turnover, 0.125))` via single-axis levers (lower TVR toward `0.125` kink, lift `|Returns|` via less over-smoothing/wider neut/truncation, or raise Sharpe).
- **RA vs PPA**: Keep separate. PPA-shaped alphas (`<= 8` counted ops, `<= 3` fields) run PPA check first and can show a fake `Prod Correlation FAIL` when PPA SC >= 0.50; Pure PPA needs >=100-char English description & active Power Pool Theme.
- **Worker-Pool Exclusivity & Window**: PC (`/correlations/prod`), `/simulations`, and `/check`+`/submit` never run concurrently. Drain local & Guangzhou sims before PC (`max_slots=1`); never call `/check` outside `submit_alphas_v2.py` or urgent debug. Submit/batch-`/check` only in `20:00–12:45 CST`.
- **CHN/TOP2000U Short-Cost Trap**: High borrow cost (~4–6%/yr) yields `-1.5` to `-2.5` Sharpe on both `+x` and `reverse(x)` for zero-signal alphas; never auto-flip on negative Sharpe alone.
- **Queue, Stages & Research**: Active theme multiplier (`docs/整理与研究/workflow/D1_THEME_PRIORITY_CALENDAR.md`) > region fallback (`EUR > USA > GLB > GBR > IND > ASI`); keep 8–10 days queued (refill `< 3` days). Stage 1–2 `decay=0`/`SUBINDUSTRY`, Stage 2+ `maxTrade="ON"`; Stage 3–4 `FULL` + 1–2 params/round -> log `[有效]`/`[无效]` in `docs/agents/OPTIMIZATION_LEDGER.json`. Research 80% Wang/Top100/Admin, 20% general forum.
- **Route ⑦ (`agy_os_autopilot_v1`, `agy.exe`-only)**: Screen `RA`/`ATOM` only (never touch `PPA` unless requested); **refuse & warn in Antigravity Desktop App** (must run via `agy.exe` CLI / `WQ_AGY_Autopilot_*`). Every 1–2d (`36h`) run top-priority template rotation + tower sprint.
