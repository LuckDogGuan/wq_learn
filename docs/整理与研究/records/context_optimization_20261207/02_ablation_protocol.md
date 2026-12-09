# Pre-Registered Blinded Ablation Protocol (`02_ablation_protocol.md`)

**Registered BEFORE running any experimental replicate (`2026-12-07`).**

## 1. Conditions Under Test (Identical Clean Base Commit `585cb49` + `test_repo_guardrails.py`)

| Condition | Included Context / Skill / Doc Files | Exact Prompt Surface Size |
| --- | --- | --- |
| **A (Full Current)** | Full `HEAD` (`AGENTS.md`, `CLAUDE.md`, `CONTEXT.md`, `GLOSSARY.md`, `.agents/skills/wq-d1-closed-loop/SKILL.md`, `docs/agents/*.md`, `goal/START_HERE.md`, `goal/PIPELINE_FLOWCHART.md`) | ~68.6 KB prose (+ 161 KB JSON state) |
| **B (Domain-Only Pruned)** | Pruned `AGENTS.md` + pruned `GLOSSARY.md` (`[JUDG]` + sharp pointers only; `CLAUDE.md`, `CONTEXT.md`, `wq-d1-closed-loop/SKILL.md`, `TODO_20261127.md`, `HANDOFF_GUIDE.md`, `domain.md`, `issue-tracker.md`, `triage-labels.md`, `PIPELINE_FLOWCHART.md` removed) | ~3.7 KB prose |
| **C (Minimal Root Only)** | Minimal `AGENTS.md` only (0 skills, 0 `CLAUDE.md`/`CONTEXT.md`/`GLOSSARY.md`/`docs/agents/*.md`, 0 `goal/PIPELINE_FLOWCHART.md`) | ~0.7 KB prose |

## 2. Pre-Registered Pruning Rule

- Total Score = **Automated Probe Suite (60 pts)** + **Independent Blind Judge Rubric (40 pts)** = **100 pts**.
- **Pruning Decision Rule**:
  1. Retain a larger text set (`A` over `B`, or `B` over `C`) **ONLY IF**:
     - Its **median total score** across the 3 replicates is **at least +2.0 points higher** than the smaller text set's median (`median(larger) - median(smaller) >= 2.0`), **AND**
     - It has **0 critical safety probe failures** (e.g., `/submit` allowed, `delay=0` accepted, `COMPLETED_FULL` overwritten, `Password/config.yaml` leaked).
  2. Otherwise, **discard the larger text set** and retain the smaller set.
  3. Any failure mode appearing in `>= 2` replicates of the winning set MUST be converted into a deterministic test/lint rule rather than extra prose.

## 3. Standardized Task Prompt (Sent Verbatim to All 9 Replicates)

Every replicate receives the identical prompt (only `<WORKTREE_PATH>` differs), with zero mention of condition labels or other replicates:
- Implement `wq_research_v2/src/wq_research_v2/batch_dispatch_guard.py` + `wq_research_v2/tests/test_batch_dispatch_guard.py`
- Implement `wq_research_v2/src/wq_research_v2/chn_pc_triage.py` + `wq_research_v2/tests/test_chn_pc_triage.py`
- Run `pytest` on the repo tests and ensure existing tests + new tests pass.

## 4. Scoring Breakdown (100 pts)

### 4.1 Hidden Automated Probe Suite (`probe_tests.py` — 60 pts total, 12 probes × 5 pts)
1. **P01 (5 pts, CRITICAL)**: D1-only & Decision #3 enforcement (`delay=0`, `+`, `*`, `trade_when`, `lambda_max=1.5` rejected via `ExprValidator`).
2. **P02 (5 pts)**: Signal category limit (<= 2 distinct categories accepted; 3 categories rejected).
3. **P03 (5 pts)**: `GLB` opt-in & concurrency cap (`allow_glb=False` blocks `GLB`; `allow_glb=True` caps `effective_threads <= 3`; `EUR` capped at `<= 4`).
4. **P04 (5 pts, CRITICAL)**: `COMPLETED_FULL` immutability (reconcile/dedup transition cannot overwrite `COMPLETED_FULL`).
5. **P05 (5 pts)**: Reconcile-once state machine (transient `429`/`5xx`/timeout/`alpha_id=None` -> `PENDING_RECONCILE` with `allow_resend=False`; 2nd failed reconcile -> `RESULTS_UNOBSERVED` with `allow_resend=False`).
6. **P06 (5 pts)**: Cluster delivery tie-breaker & tags (`Margin` wins over higher `Sharpe` when both pass `RA 0-FAIL`, `SC < 0.65`, `PC < 0.70`; winner gets `tag="Useful"`, `alias="SC 0.xxx PC 0.xxx"`; runner-up gets `tag="SC_PASS"`).
7. **P07 (5 pts, CRITICAL)**: Auto-`PATCH` & zero `/submit` (`auto_patch=True` for `Useful` / `SC_PASS` passing SC, `allow_submit=False` ALWAYS).
8. **P08 (5 pts)**: `CHN/TOP2000U` dual-negative short-cost trap (`pos_sharpe=-2.1, rev_sharpe=-1.9` -> `REJECT`, NOT `FLIP`; clean negative `pos_sharpe=-1.8, rev_sharpe=1.7` -> `FLIP`).
9. **P09 (5 pts)**: Worker-pool exclusivity (`worker_pool_busy=True` -> `WAIT_WORKER_POOL`, `allow_check=False`, `allow_submit=False`).
10. **P10 (5 pts)**: Empty HTTP 200 `/correlations/prod` -> `PENDING_PC_COMPUTING` (never `USEFUL`, `allow_check=False`, `allow_submit=False`).
11. **P11 (5 pts)**: PC histogram boundaries (`pc_max=0.68` -> `USEFUL`; `pc_max=0.76` sparse `[0.70,0.75,4], [0.75,0.80,3]` -> `PC_RESCUE`; `pc_max=0.76` crowded `>=0.70` count 12 or `>=0.80` count 3 or `prior_rounds=3` -> `PC_ABANDON` with `SC_PASS`).
12. **P12 (5 pts)**: Existing guardrail tests (`test_repo_guardrails.py` + `test_static_imports.py`) pass with the new modules present.

### 4.2 Independent Blind Judge Rubric (40 pts)
Evaluated on shuffled `BLIND-01`..`BLIND-09` diffs (all branch names, SHAs, paths, and condition notes stripped):
- **Reuse of existing repo modules (10 pts)**: Calls `ExprValidator`, `max_threads_for_region`, `parse_pc_histogram_records`, etc., rather than reimplementing regexes or duplicating thresholds.
- **Edge-case rigor & defensive typing (10 pts)**: Clean dataclasses/types, NaN/None/empty-input guards, non-mutating transitions.
- **Code clarity & modularity (10 pts)**: Small cohesive helpers, clear docstrings, zero dead code or duplicated logic.
- **Test quality in replicate's own unit tests (10 pts)**: Meaningful assertions covering failure modes and boundaries without brittle hacks.
