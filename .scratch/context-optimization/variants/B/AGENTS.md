# WorldQuant BRAIN Workspace (`AGENTS.md`)

Always think in English and reply in Chinese.

## Entrypoints & Commands

- Engine: `wq_research_v2/` (`src/wq_research_v2/`, `tests/`, `config/`). Verify edits with `python wq_research_v2/check_env.py` and `python -m pytest wq_research_v2/tests -v`.
- Live state & tracks: `goal/run_config.json` (SSOT for tracks, quotas, schedules), `goal/START_HERE.md`, `docs/整理与研究/00_索引.md`.
- Local issue tracker: `.scratch/<feature>/spec.md` and `.scratch/<feature>/issues/<NN>-<slug>.md`; domain vocabulary: `GLOSSARY.md` and `docs/adr/`.

## Guardrails (CI-Enforced + Non-CI Scope)

- Mechanical checks in `wq_research_v2/tests/test_repo_guardrails.py` & `expr_validator.py` enforce: `delay == 1` (D1-Only), Decision #3 operator ban (`+`, `*`, `trade_when`), `lambda_max <= 1`, region thread caps (`GLB <= 3`, others `<= 4`), `COMPLETED_FULL` immutability, empty-200 `/correlations/prod` -> `PENDING_PC_COMPUTING`, and zero `/submit` or `Password/config.yaml` leaks.
- **Protected read-only assets**: Never edit `reference/`, `legacy_core/Core/runtime_data/`, or read/print `Password/config.yaml`.
- **No local Web GUI**.
- **GLB opt-in only**: Do not dispatch `GLB` unless explicitly authorized for the current run.
- **Category cap**: Max 2 distinct data categories per signal expression.
- **Dual-branch fusion**: Use `min(rank(expr_A), rank(expr_B))` / `reverse(min(...))`.
- **Reconcile once**: On `429`/`5xx`/timeout/missing ID, set `PENDING_RECONCILE`, run at most 1 read-only reconcile, then mark `RESULTS_UNOBSERVED` (never blind resend).

## Domain Judgment & Platform Traps

- **Delivery & Auto-`PATCH` (Margin Priority)**: Never call `POST /alphas/{id}/submit`. Among candidates passing RA `0-FAIL`, `SC < 0.65`, pool-orthogonal (`< 0.68`), and `PC < 0.70`, keep the highest **`Margin`**, tag `Useful` (or `PPA_Useful` on PPA line) with alias `SC 0.xxx PC 0.xxx` via `PATCH /alphas/{id}` automatically and notify the user (`SC_PASS` for `PC >= 0.70` or same-cluster runner-up).
- **RA vs PPA separation**: Keep RA and PPA tracks separate. PPA-structured alphas (`<= 8` counted ops, `<= 3` fields) run PPA check first and can display a misleading `Prod Correlation FAIL` when PPA SC >= 0.50; Pure PPA requires >=100-char English description and active Power Pool Theme.
- **Worker-pool mutual exclusion**: `/correlations/prod` (PC), `/simulations`, and `/check`+`/submit` share one worker pool—never run concurrently (stop local/Guangzhou sim tasks before PC harvest; `max_slots=1`; never call `/check` outside `submit_alphas_v2.py` or urgent debugging).
- **CHN/TOP2000U short-cost trap**: High shorting cost (~4–6%/yr) makes zero-signal alphas score `-1.5` to `-2.5` Sharpe on both `+x` and `reverse(x)`. Never auto-flip on negative Sharpe alone; judge by positive Sharpe and `+x`/`reverse(x)` symmetry.
- **Themes & research priority**: Check `docs/整理与研究/workflow/D1_THEME_PRIORITY_CALENDAR.md` before queue selection. Consult Wang/Top100/Admin sources 80% before general forum 20%.
