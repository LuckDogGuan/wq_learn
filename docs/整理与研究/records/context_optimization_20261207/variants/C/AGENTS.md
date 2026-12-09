# AGENTS.md

Repo engine: `wq_research_v2/` (`src/wq_research_v2/`, `tests/`, `config/`). Live config: `goal/run_config.json`, `goal/START_HERE.md`.
Verify edits: `python -m pytest wq_research_v2/tests -v`.

Hard rules:
- D1-Only (`delay == 1`). No `+`, `*`, `trade_when` (use `min(rank(A), rank(B))`).
- Never call `/submit`, build a local Web GUI, modify `reference/` or `legacy_core/Core/runtime_data/`, or read/print `Password/config.yaml`.
- Max 2 data categories per expression; `GLB` opt-in only (`<= 3` threads, others `<= 4`); reconcile max 1x -> `RESULTS_UNOBSERVED`; never overwrite `COMPLETED_FULL`.
- Delivery: RA 0-FAIL + `SC < 0.65` + `PC < 0.70` -> highest `Margin` wins (`Useful` + alias `SC 0.xxx PC 0.xxx` via auto-`PATCH`); runner-up or `PC >= 0.70` -> `SC_PASS`.
