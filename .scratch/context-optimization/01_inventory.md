# Context Optimization Step 1 — Repo & Global Inventory + Three-Bucket Classification

Measured at `HEAD` (`585cb49`) on `2026-12-07` via PowerShell `Get-Item` / `Get-ChildItem`.

---

## 1. Exact Byte-Level Inventory

### 1.1 Always-Loaded / Entrypoint & Agent Control Files (Repo)

| Path | Bytes | Role / Current State |
| --- | ---: | --- |
| `AGENTS.md` | 15,412 | Always-loaded repo rules; bloated with `[DUP]` and `[ENF]` |
| `CLAUDE.md` | 1,488 | Duplicate/stale entrypoint; contradicts `AGENTS.md` on `PATCH /alphas/{id}` |
| `CONTEXT.md` | 1,876 | Duplicate domain terms; contradicts `AGENTS.md` on `PATCH /alphas/{id}` |
| `GLOSSARY.md` | 3,027 | 7-layer concepts, pipeline terms, gates, evidence tags |
| `README.md` | 6,314 | Human/repo quickstart + directory map + `.gitignore` docs |
| `.agents/skills/wq-d1-closed-loop/SKILL.md` | 13,697 | Repo skill; largely duplicates `AGENTS.md`, `run_config.json`, `alphaforge_v4` |
| `goal/START_HERE.md` | 3,638 | Track launch pointers & commands |
| `goal/PIPELINE_FLOWCHART.md` | 7,261 | Mermaid diagram + outdated 2026-12-10 / `0.75` PC text |
| `goal/run_config.json` | 25,933 | Machine-readable SSOT for tracks, quotas, concurrency, schedules |
| `docs/agents/OPTIMIZATION_LEDGER.json` | 132,989 | Full `[有效]` / `[无效]` attribution history (runtime data, not prompt text) |
| `docs/agents/CORE_STATE.json` | 28,142 | Current track/batch live state (runtime data) |
| `docs/agents/TODO_20261127.md` | 18,969 | Stale dated backlog (`2026-11-27`) |
| `docs/agents/HANDOFF_GUIDE.md` | 5,138 | Duplicates `START_HERE.md` & `wq-d1-closed-loop`; stale `2026-12-10` notes |
| `docs/agents/issue-tracker.md` | 2,584 | `.scratch/` local ticket convention (mattpocock) |
| `docs/agents/triage-labels.md` | 1,389 | 5 triage labels mapping (mattpocock) |
| `docs/agents/SUBAGENT_BRIEF_TEMPLATE.md` | 1,267 | DSH flash brief template |
| `docs/agents/domain.md` | 1,172 | Pointer to `GLOSSARY.md` and `docs/adr/` |
| `docs/adr/0001-subagent-dsh-flash-four-round-cap.md` | 988 | ADR: DSH flash 4-round cap |
| `docs/adr/0002-evidence-tags-and-coordinates.md` | 755 | ADR: `[V]/[R]/[C]/[U]` + coordinates |
| `docs/adr/0003-template-screening-and-mutation-before-reuse.md` | 1,149 | ADR: template screening & mutation before reuse |
| **Subtotal (Core Agent Prose & Configs excl. JSON state)** | **~110,164** | **Prompt/instruction surface alone (AGENTS + CLAUDE + CONTEXT + SKILL + docs/agents md + goal md) = ~74.5 KB** |

### 1.2 Repo `docs/` & `doc/` Breakdown

| Directory | Files | Total Bytes | Notes |
| --- | ---: | ---: | --- |
| `docs/顾问课堂视频总结/` | 854 | 90,805,746 | 86.6 MB raw classroom transcripts/summaries/screenshots |
| `docs/official_guides/` | 11 | 1,550,416 | Platform API/operator/glossary reference |
| `docs/整理与研究/` | 82 | 1,321,334 | Research plan, workflows, region archives, experiment logs |
| `docs/agents/` | 8 | 191,650 | Agent state JSONs + guides + stale TODO |
| `docs/memory/` | 9 | 99,285 | Empirical postmortems & blacklists |
| `docs/alphaforge_v4/` | 3 | 91,668 | AlphaForge v4 workflow SOP & logs |
| `docs/asi_d0_d1_isolated/` | 4 | 42,829 | Isolated ASI experiment docs |
| `docs/sa_own_35/` | 4 | 35,477 | Paused SuperAlpha track docs |
| `docs/` (top-level files) | 3 | 35,338 | `TRACKS_AND_LOGS_GUIDE.md` etc. |
| `docs/adr/` | 3 | 2,892 | 3 short ADRs |
| `doc/` | 4 | 69,844 | Ad-hoc 2026-11-28 review & forum JSON/MD dump |
| **Total (`docs/` + `doc/`)** | **985** | **94,245,476** | `docs/顾问课堂视频总结/` accounts for 96.4% of doc bytes |

### 1.3 Global Context Bloat Audit (Read-Only Assessment)

| Surface | Count / Bytes | Relevance to This Repo | Selective-Load Recommendation |
| --- | --- | --- | --- |
| `mcp_config.json` -> `rea` | 171 schema files / **435,057 B** | Reverse-engineering (Ghidra/JADX/ADB/Mach-O); **0% relevant** | Set `"disabled": true` |
| `mcp_config.json` -> `serial-mcp` | 6 schema files / **1,132 B** | Hardware serial port; **0% relevant** | Set `"disabled": true` |
| `mcp_config.json` -> `gitnexus` | 17 schema files / **38,314 B** | Optional code graph (requires manual reindex); low daily need | Set `"disabled": true` unless doing deep refactoring |
| `mcp_config.json` -> `cnhkmcp` | 41 schema files / **28,516 B** | WorldQuant BRAIN API/MCP; **Core** | **Keep enabled** |
| Built-in `dsh-crew` | 7 schema files / **10,276 B** | DSH subagent orchestration; **Core** | **Keep enabled** |
| Built-in `chrome-devtools` | 33 schema files / **31,256 B** | API verification fallback when MCP lacks endpoint | Keep or disable on CLI-only turns |
| Duplicate `cnhkmcp` skill dirs | `Program Files\...` (22 skills, 104,899 B `SKILL.md` / 10.0 MB total) **AND** `AppData\Roaming\...` (23 skills, 120,262 B `SKILL.md` / 10.17 MB total) | **19 exact duplicate skills** loaded twice into `<skills>`! Also many `brain-*` skills duplicate `wq_research_v2` | Deduplicate/exclude redundant root; keep only needed `brain-*` skills |
| `C:\Users\31186\.gemini\antigravity\skills\` | 37 `SKILL.md` (194,110 B) / 79.16 MB dir (`wq-top-advisors-skill` = 78.53 MB!) | Contains Matt Pocock workflow skills + duplicate `wq-d1-closed-loop` (1,109 B) + duplicate `wq-top-advisors-skill` | Exclude unused workflow skills (`teach`, `to-questionnaire`, `understand*`, etc.) & dedup `wq-top-advisors-skill` |
| `C:\Users\31186\.gemini\config\skills\` | 5 `SKILL.md` (19,244 B) / 84.36 MB dir | `dsh-*` (3), `worldquant-brain-cyber-game-king` (6.19 MB), duplicate `wq-top-advisors-skill` (75.98 MB) | Keep `dsh-*` + `worldquant-brain-cyber-game-king`; remove duplicate `wq-top-advisors-skill` |
| `C:\Users\31186\.agents\skills\` | 8 `SKILL.md` (39,396 B) / 72,287 B (`gitnexus-*`, `reverse-engineer-anything`, `understand*`) | `reverse-engineer-anything` & `understand*` & `gitnexus-*` unused here | Exclude unused skills |
| `C:\Users\31186\.gemini\config\AGENTS.md` + `experience_profile.md` | 2,688 B + 10,029 B | Rules #1–4 (`100vh`, No-Jump, Lazy Charts, Double Confirmation) & #9 (LAN IP) are **Web GUI rules** contradicting repo "No GUI" | Scope Web GUI rules out or move to UI-only skill/pointer |

---

## 2. Statement-Level Classification (`[DUP]` / `[ENF]` / `[JUDG]`)

Legend:
- **`[DUP]`** Duplicate of code/config/another doc, or stale/contradictory -> **Delete**.
- **`[ENF]`** Mechanically enforceable via AST/lint/pytest/typed API -> **Enforce in `wq_research_v2/tests/` or CI, then delete prose**.
- **`[JUDG]`** Irreducible human/domain judgment or essential pointer -> **Keep only if concise AND passes blinded ablation**.

### 2.1 `AGENTS.md` (15,412 B)

| Section / Rule | Class | Rationale & Target Action |
| --- | --- | --- |
| §1.1 Strict D1-Only (`settings.delay == 1`) | `[ENF]` | Already enforced in `ExprValidator`, `LedgerStore`, `sim_runner`; add explicit guardrail test & drop prose |
| §1.2 Decision #3 ban (`+`, `*`, `trade_when`; `min(rank(A), rank(B))`) | `[ENF]` | Enforced in `ExprValidator`; add/keep guardrail test. Keep 1-line positive fusion hint if needed |
| §1.3 Never auto-submit `POST /alphas/{id}/submit` | `[ENF]` | Enforced by AST scan (`test_static_imports.py` + `test_repo_guardrails.py`) |
| §1.3 Tags/Aliases/Margin tie-breaker & Auto-`PATCH` on full pass | `[JUDG]` | Platform tagging/naming/tie-breaking policy (`Useful`/`SC_PASS`/`PPA_Useful`, `Margin` priority, auto-`PATCH` without asking) cannot be inferred from AST alone -> Keep concisely |
| §1.4 Protect `runtime_data/`, `reference/`, `Password/config.yaml`, `COMPLETED_FULL` | `[ENF]` | Enforced by AST + `LedgerStore` tests (`test_repo_guardrails.py`). Keep 1 short pointer for non-code agent edits |
| §1.5 Reconcile-once (`PENDING_RECONCILE` -> 1 read-only check -> `RESULTS_UNOBSERVED`) | `[ENF]` | Enforced in `sim_runner` / unit tests; convert to explicit behavioral guardrail test |
| §1.6 No GUI, 512M RAM, `GLB <= 3` / others `<= 4` concurrency caps, `tests/` + AST | `[ENF]` + `[JUDG]` | Concurrency caps (`sim_runner.max_threads_for_region`, `runtime_control`) -> `[ENF]`; "No local Web GUI" -> `[JUDG]` (1 line) |
| §1.7 GLB only when explicitly authorized by user | `[JUDG]` | Operational scope guard -> Keep concisely |
| §1.8 Max 2 distinct data categories per signal | `[ENF]` | Enforceable by pre-dispatch validator -> `[ENF]` |
| §1.9 Check `D1_THEME_PRIORITY_CALENDAR.md` & combined multiplier priority | `[JUDG]` | Pointer to `D1_THEME_PRIORITY_CALENDAR.md` -> Keep as short pointer |
| §2.1 7-layer concepts (`Dataset != Field != Operator...`) | `[DUP]` | Exact duplicate of `GLOSSARY.md` -> Delete from `AGENTS.md` |
| §2.2 8:2 research priority (Wang / Top100 / Admin 80% vs forum 20%) | `[JUDG]` | Research heuristic -> Keep 1 line or in `GLOSSARY`/pointer |
| §2.2 Region execution order, Route 1 EUR lock, `batch_audit_logger`, `D1_RESEARCH_MEMORY.md` | `[DUP]` | Duplicates `goal/run_config.json` & `goal/START_HERE.md` -> Delete prose; keep pointer to `goal/START_HERE.md` |
| §2.3 RA vs PPA separation & PPA-First 4 traps (fake `Prod Correlation FAIL`, `PowerPoolSelected`, >=100 char desc, quota) | `[JUDG]` | Platform gotcha not obvious from code -> Keep ultra-concise (2 lines) |
| §2.4 API/MCP first, `cnhkmcp:check_correlation` empty-200 trap, PC/Sim/Submit mutual exclusion + stop Guangzhou + no idle `/check`, local SC | `[ENF]` + `[JUDG]` | Empty-200 trap & `verify_check_on_pass=false` -> `[ENF]` in `pc_poller` & `pc_batch_harvester`; "API/MCP first + stop Guangzhou & Sim/PC/Submit mutual exclusion" -> `[JUDG]` (2 lines) |
| §2.5 Empirical traps: no >252 decay / `lambda_max > 1`, FULL vs QUICK, `LOW_2Y_SHARPE`, `CHN/TOP2000U` dual-negative short-cost trap, 2026-12-06/12-10 dates, `maxTrade` | `[ENF]` + `[JUDG]` | `lambda_max > 1` -> `[ENF]`; `CHN/TOP2000U` dual-negative short-cost trap -> `[JUDG]` (1 line); dated 2026-12-06/12-10 schedule notes -> `[DUP]` of `run_config.json` |
| §3 Track entrypoints, baseline v1 freeze, cron/schedule rules, DSH dispatch mechanics, Stage 1-4 turnover toolbox | `[DUP]` | Massive duplication of `goal/START_HERE.md`, `goal/run_config.json`, `.agents/skills/wq-d1-closed-loop/SKILL.md`, and `ra_evaluator.evaluate_turnover_action` (tested in `test_turnover_maxtrade_policy.py`) -> Delete |
| `## Agent skills` (issue tracker, triage labels, domain docs) | `[JUDG]` | Keep 3 ultra-short pointer lines (or fold into 1 line if unused in ablation) |

### 2.2 `CLAUDE.md` (1,488 B) & `CONTEXT.md` (1,876 B)

| File / Section | Class | Rationale & Target Action |
| --- | --- | --- |
| `CLAUDE.md` entire file | `[DUP]` | Repeats `AGENTS.md` paths + commands AND **contradicts** `AGENTS.md` on `set_alpha_properties` ("requires explicit current user confirmation") -> **Delete** |
| `CONTEXT.md` entire file | `[DUP]` | Repeats `GLOSSARY.md` & `AGENTS.md` AND **contradicts** `AGENTS.md` on `PATCH /alphas/{id}` ("Disabled by default") -> **Delete** |

### 2.3 `.agents/skills/wq-d1-closed-loop/SKILL.md` (13,697 B)

| Section | Class | Rationale & Target Action |
| --- | --- | --- |
| Step 0 / Startup pointers | `[DUP]` | Repeats `goal/START_HERE.md` & `goal/run_config.json` |
| DSH dispatch & 4-round rule | `[DUP]` | Repeats `docs/adr/0001`, `docs/agents/SUBAGENT_BRIEF_TEMPLATE.md`, `goal/run_config.json` |
| Dynamic cron & 3-24h window | `[DUP]` | Exact duplicate of `goal/run_config.json` `schedule_and_redundancy` |
| Step A / PC histogram numbers (`0.78`, `<=10`, `<=2`, `<=3` rounds) | `[DUP]` + `[ENF]` | Exact duplicate of `pc_poller.parse_pc_histogram_records` default params & docstring |
| Step B / Seed screening (`cov>=0.75`, `dateCov>=0.60`) | `[DUP]` | Duplicates `field_screener.py` & `seed_pruner.py` |
| Step C / Gold-81 9 turnover methods & nesting depth | `[DUP]` | Duplicates `ra_evaluator.evaluate_turnover_action` & `expr_validator` |
| Overall Skill File | `[DUP]` | Almost 100% redundant with `run_config.json` + code + concise `AGENTS.md` -> **Delete or collapse to <=800 B workflow router** |

### 2.4 `docs/agents/*` & `goal/*`

| File | Class | Rationale & Target Action |
| --- | --- | --- |
| `docs/agents/TODO_20261127.md` (18,969 B) | `[DUP]` / Stale | Dated 2026-11-27 backlog referencing obsolete snapshots -> **Archive/Delete** |
| `docs/agents/HANDOFF_GUIDE.md` (5,138 B) | `[DUP]` / Stale | Duplicates `START_HERE.md` & `wq-d1-closed-loop`; contains stale `2026-12-10` `maxTrade="OFF"` text -> **Delete** |
| `docs/agents/SUBAGENT_BRIEF_TEMPLATE.md` (1,267 B) | `[JUDG]` / `[DUP]` | Useful template only if DSH worker dispatch is active; otherwise pointer/delete |
| `docs/agents/domain.md` (1,172 B) | `[DUP]` | 1-line pointer to `GLOSSARY.md` + `docs/adr/` -> Fold into `AGENTS.md` |
| `docs/agents/issue-tracker.md` (2,584 B) & `triage-labels.md` (1,389 B) | `[DUP]` | Boilerplate from `setup-matt-pocock-skills`; keep only if `.scratch/` tickets are used |
| `goal/PIPELINE_FLOWCHART.md` (7,261 B) | `[DUP]` / Stale | Stale thresholds (`0.75`, `alphas<=5`, `maxTrade=OFF`) contradicting code (`0.78`, `<=10`, `maxTrade=ON`) -> **Delete or regenerate** |
| `goal/START_HERE.md` (3,638 B) | `[JUDG]` | Track entrypoint commands (`forge handoff`, `launch_alphaforge_v4.py`) -> Trim stale narrative, keep crisp pointers |
| `GLOSSARY.md` (3,027 B) | `[JUDG]` | Clean canonical domain vocabulary -> Test in Condition B vs Condition C |

> **Note on existing code inconsistency discovered during audit**: `AGENTS.md` §2.5 says `严禁 ... ts_decay_linear(..., >252)`, whereas `wq_research_v2/tests/test_expr_validator.py:26` intentionally asserts `ts_decay_linear(..., 378)` is valid in `ExprValidator`. We will NOT break `test_expr_validator.py`; instead, `batch_dispatch_guard` / policy-level checks enforce `<= 252` cleanly while documenting this exact discrepancy in the scorecard.
