---
name: worldquant-experience-reuse
description: Audit, retrieve, and cautiously reuse evidence-backed WorldQuant Brain research experience across Regions, Universes, datasets, fields, operators, parameters, neutralization, correlation checks, platform failures, and Alpha research workflows. Use when evaluating whether a prior WorldQuant lesson applies, planning or reviewing Alpha optimization, distinguishing universal semantics from empirical tendencies, summarizing recent Codex or Antigravity WorldQuant work, or explicitly refreshing the local experience library from read-only conversation and project records.
---

# WorldQuant Experience Reuse

## Operating principle

Treat the library as evidence and prompts for judgment, not as a fixed decision engine. Decide validity, transferability, classification, and the final recommendation from the current evidence. Explain why a rule applies or does not apply, its uncertainty, and the narrowest defensible scope.

Do not turn evidence counts into mechanical thresholds. A definition, a strong controlled comparison, repeated independent observations, and a well-explained counterexample carry different information. Preserve disagreement instead of forcing a single label.

## Select a mode

- Use `consult` by default. Read the existing references only; do not scan history or modify the Skill.
- Use `refresh` only when the user explicitly asks to 整理、刷新、更新、二次启动 or ingest new WorldQuant experience. Restrict writes to this Skill directory, the persistent summary ledgers/dashboards (`docs/整理与研究/因子研究经验/对话审计/`), optional `wq-alpha-campaign` general SOP sync, and (only when explicitly requested) non-CHN `docs/整理与研究/因子研究经验/地区研究/` append-only updates. Never modify `reference/`, `legacy_core/`, `CHN/`, or historical LOG files.

## Consult workflow

1. Parse the current research coordinates: Region, Universe, Delay, Alpha/goal program, dataset, field/type, expression family, neutralization, decay, truncation, gate profile, platform stage, and observation date. Leave unknown coordinates explicit.
2. Prefer topic-scoped reading before scanning all rules: browse `references/topics/README.md` and load ONLY the matching topic module (`operators-and-layers.md`, `neutralization-and-risk.md`, `correlation-pc-sc.md`, `fitness-margin-tvr.md`, `robustness-and-universe.md`, `data-vector-missing.md`, `methodology-and-platform.md`), then query exact lines in `references/rules.jsonl` by `id`/topic/coordinates. Use `references/decision-guide.md` when transferability or conflicting evidence is material.
3. Read `references/platform-workflow.md` for rate limits, timeouts, missing IDs, correlation evidence, quality gates, or submission questions.
4. Follow source pointers into `references/source-index.jsonl` only when the recommendation needs provenance or the rule is disputed.
5. Compare the current case with supporting and contradicting evidence. Group near-duplicate parameter sweeps and mirrored records as one evidence family.
6. Return a recommendation with: applicable rule, reason, scope, counterexample/tradeoff, confidence, and the minimum current validation needed.

Prefer wording such as “在已观察的 GBR/TOP700/model26 范围内” or “这是算子语义，不是 Sharpe 保证.” Never promote an empirical tendency to a mathematical certainty.

## Refresh workflow (6-step incremental closed loop)

Follow `references/incremental-refresh-sop.md` for copy-paste one-line triggers, Git vs `.scratch/` persistence boundaries, and exact commands. Every `refresh` run executes this closed loop:

1. **Step 1 · 增量发现与硬跳过 (`build_summary_ledgers.py`)**: Run `python scripts/analysis/build_summary_ledgers.py` to scan Codex / Antigravity Desktop / Antigravity CLI conversations and local `.md` docs using internal timestamps & content fingerprints. Hard-skip every entry whose `summary_status` is in `{summarized, covered_by_local_doc, duplicate_absorbed, screened_project_only, screened_no_signal, external_deferred}` with unchanged `content_sha256` and empty `conflict_rule_ids`. Map AGY CLI autopilot runs already saved locally directly via `covered_by_local_doc` instead of re-parsing trajectories. **Only re-inspect an already-summarized item when a rule conflict flips it to `conflict_reopen` or content growth marks it `delta_pending`.** If `pending + delta_pending + conflict_reopen == 0`, stop immediately with zero worker cost.
2. **Step 2 · 脱敏切小包 (`prepare_dsh_summary_batches.py`)**: Run `uv run --with zstandard python scripts/analysis/prepare_dsh_summary_batches.py --conv-batch-size 12 --doc-batch-size 10 --tiers A,B,C` to package ONLY queued entries with credentials/account/self-meta/injected-prompt redaction, `existing_rules_compact.json`, and isolated absolute-path worker directories `.scratch/dsh_cwd/<batch_id>/`. Record coverage and parse failures honestly; never claim all-history coverage.
3. **Step 3 · 并行抽提与可选地区补强 (`dsh-flash`, `effort=high`)**: Verify `dsh_worker_probe` (`hub_reachable: true`), then dispatch small parallel `dsh-flash` (`tier="flash"`, `effort="high"`) workers with absolute `cwd` writing proposals to `.scratch/dsh_extract_out/<batch_id>.json`. Strip all project-specific server/JobOS/route/inventory ops details and extract ONLY transferable general WorldQuant optimization logic. If non-CHN region backtest reinforcement is also requested, run `python scripts/analysis/aggregate_region_backtest_evidence.py` (auto-excluding `CHN`) and dispatch 1 worker = 1 non-CHN region for append-only updates.
4. **Step 4 · 防泄漏过滤与冲突重开 (`merge_summary_proposals.py`)**: Run `python scripts/analysis/merge_summary_proposals.py` to filter project-specific leaks via firewall and detect conflicts against `rules.jsonl`. Trigger `conflict_reopen` ONLY when a new candidate marks `relation_to_existing: "conflicts"`, then re-read the original locator to arbitrate and record both scopes without erasing counterexamples.
5. **Step 5 · 原子合入、重建专题与回写账本**: Normalize accepted candidates into atomic claims (split operator semantics, performance effect, and parameter preference; distinguish primary platform results from secondary assistant summaries; deduplicate by Alpha/multisim ID, normalized expression/settings, window, and fingerprint; preserve `RESULTS_UNOBSERVED`, partial observations, syntax errors, and platform states separately; prefer repo-relative locators and mark external paths as `external_ref`). Merge into `references/rules.jsonl` and `references/source-index.jsonl`, rebuild the 7 topic modules via `python scripts/analysis/render_experience_topics.py`, and commit ledger updates & close resolved conflicts via `python scripts/analysis/merge_summary_proposals.py --apply-ledger`.
6. **Step 6 · 全套验证与持久化收口**: From the repository root, run the full verification suite:
   - `python -m pytest tests/test_summary_ledgers.py tests/test_region_evidence_aggregator.py tests/test_experience_evidence_links.py tests/test_cnhkmcp_version.py tests/test_experience_incremental_scan.py tests/unit/test_check_md_links.py -v`
   - `python .agents/skills/worldquant-experience-reuse/scripts/validate_rules.py`
   - `python scripts/analysis/check_evidence_links.py --skill-md .agents/skills/worldquant-experience-reuse/SKILL.md --strict`
   - `python scripts/analysis/check_cnhkmcp_version.py`
   - `python scripts/analysis/check_md_links.py`
   - `python scripts/analysis/build_summary_ledgers.py --verify-only`
   - If a single refresh adds `>= 15` new rules, run a blind regression check against `docs/整理与研究/因子研究经验/基准案例/Q-cases/`. Persist ledgers, dashboards, rules, topics, SOPs, scripts, and tests in Git; keep `.scratch/*` temporary and untracked.

Use `references/rule-schema.md` for the intentionally small schema. Extend it only when the new field changes downstream judgment; avoid schema work that does not improve reuse.

## Judgment guide

- Reserve `universal_by_definition` for mathematics or versioned operator semantics. Separate output properties from claims about Sharpe, turnover, PC, or concentration.
- Use `cross_region_observed` for a repeated empirical direction across materially different markets; still call it an observed tendency.
- Use `same_region_transferable` or `scope_specific` when evidence is bounded by market structure, Universe, dataset, field, goal program, or gate profile.
- Use `time_sensitive` for platform enums, field availability, rules, thresholds, account state, and endpoint behavior.
- Use `hypothesis` when a mechanism is plausible but the result is not observed. Use `conflicted` when comparable evidence points in different directions.
- Allow the AI to override a suggested label after reviewing evidence. State the reason and do not erase the original scope or counterexample.

The user's examples (`abs`, `log`, unit matching, `ts_rank`, VECTOR backfill, `subindustry`, parameter sweet spots, fields, and Universe migration) are audit seeds, not accepted conclusions. Search for evidence and counterexamples before reusing them.

## Hard safety boundaries

- Keep conversations, project records, `reference/`, and platform evidence read-only.
- Do not simulate, resend a payload, submit an Alpha, modify Alpha properties, or create an automation merely because this Skill is invoked.
- Require current explicit authorization for every platform write; authorization from an older conversation does not carry forward.
- Prefer registered WorldQuant MCP tools or existing project libraries for platform interaction. Do not recreate equivalent raw network clients when supported tools exist.
- Never treat `PENDING`, 429, timeout, missing Alpha ID, empty checks, parse errors, or `RESULTS_UNOBSERVED` as pass or fail.
- Never call a candidate ready from local checks, an empty `all_passed=true`, or PC alone. Require the applicable current gate profile and numeric evidence.
- Redact credentials and account identifiers. Do not copy long raw logs into the Skill.

## Output contract

Lead with the decision. Then provide:

1. `结论`: apply, adapt, retest, reject, or unknown.
2. `理由`: evidence type and causal/semantic rationale.
3. `适用边界`: coordinates and time sensitivity.
4. `反例与代价`: important contrary evidence or metric tradeoff.
5. `置信度`: high/medium/low/unknown with a short reason.
6. `最小验证`: the smallest safe current comparison or read-only check.

When the user wants the compact legacy view, emit `category`, `rule`, `is_universal`, `type`, and `note`; derive these fields from the current judgment rather than copying old labels.

### Decision label priority (generic rubric)

Apply in order from top to bottom (override only with an explicit reason):

1. **`unknown`**: Platform state is `PENDING`, empty-200, `429`, timeout, or `RESULTS_UNOBSERVED`, or key factual evidence is missing. Never guess pass/fail or convert unobserved state into `reject`.
2. **`reject`**: The question asks whether to run or keep a specific action that is explicitly proven harmful, breaks a hard guardrail, or fails via single-lever tweaking, **with no proposed replacement/fix** (e.g., banned syntax/`>2` categories, unbounded tail wrapped in `ts_target_tvr_*`, lengthening decay on borderline PC, weak neutralization family, bare high-crowding single dataset, or switching straight into a known degrading universe).
3. **`adapt`**: The core idea or asset remains valuable, **and a concrete valid modification/remediation exists** — rewriting/re-layering, adding a gate or 2nd orthogonal category, switching to a verified peer universe/leg, de-duplicating, re-tagging, or keeping the baseline while removing only the risky step. If the question asks how to handle a conflict/constraint/failure or move from A to B with a known viable alternative, prefer `adapt` over `reject`.
4. **`apply`**: Target coordinates match an `active` rule's `scope` (same region/universe/signal class/mechanism) with no unresolved hard conflict. **Output `apply` directly** even if `confidence=medium` or a cheap sanity check is recommended; do not downgrade to `retest`/`adapt` solely because empirical rules carry scope caveats.
5. **`retest`**: Only when no direct matching `active` rule exists (`hypothesis`, cross-region transfer without same-region evidence, or `conflicted` peer evidence) and it is not a `PENDING`/unobserved platform state.
