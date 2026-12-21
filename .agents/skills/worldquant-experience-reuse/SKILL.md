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
- Use `refresh` only when the user explicitly asks to整理、刷新、更新 or ingest new WorldQuant experience. Restrict writes to this Skill directory.

## Consult workflow

1. Parse the current research coordinates: Region, Universe, Delay, Alpha/goal program, dataset, field/type, expression family, neutralization, decay, truncation, gate profile, platform stage, and observation date. Leave unknown coordinates explicit.
2. Search `references/rules.jsonl` by topic and coordinates. Read only matching lines first. Use `references/decision-guide.md` when transferability or conflicting evidence is material.
3. Read `references/platform-workflow.md` for rate limits, timeouts, missing IDs, correlation evidence, quality gates, or submission questions.
4. Follow source pointers into `references/source-index.jsonl` only when the recommendation needs provenance or the rule is disputed.
5. Compare the current case with supporting and contradicting evidence. Group near-duplicate parameter sweeps and mirrored records as one evidence family.
6. Return a recommendation with: applicable rule, reason, scope, counterexample/tradeoff, confidence, and the minimum current validation needed.

Prefer wording such as “在已观察的 GBR/TOP700/model26 范围内” or “这是算子语义，不是 Sharpe 保证.” Never promote an empirical tendency to a mathematical certainty.

## Refresh workflow

1. Define the exact time window from internal event timestamps. Treat file modification time as a discovery hint only.
2. Reuse the repository's existing audit entry points before scanning raw history yourself: read the indexes under `docs/整理与研究/因子研究经验/对话审计/` (`对话来源索引.jsonl`, `研究消息索引.jsonl`, `归因台账对话关联索引.jsonl`, `广州对照案例证据.jsonl`, `对话覆盖统计.json`) first. When new raw evidence is truly needed, use the read-only repository entry point `scripts/analysis/factor_history_audit.py` (and the companion `scripts/analysis/factor_*.py` helpers) with an explicit window instead of re-scanning all history conversations ad hoc. Enumerate declared Codex, Antigravity, and WorldQuant project sources read-only only for gaps those indexes do not cover. Record coverage and parse failures; do not claim all-history coverage.
3. Exclude the experience-generation conversation itself, injected system/Skill/AGENTS text, credentials, browser profiles, private uploads, and unrelated terminal logs.
4. Normalize each candidate into an atomic claim. Split operator semantics, expected performance effect, and parameter preference into separate rules.
5. Distinguish the evidence container from the fact origin. A platform tool result embedded in a conversation may be primary; an assistant summary remains secondary.
6. Deduplicate by Alpha/multisim ID, normalized expression and settings, time window, and payload fingerprint. Mark project mirrors, Antigravity `brain` artifacts, and repeated summaries as copies of the same root evidence.
7. Preserve `RESULTS_UNOBSERVED`, partial observations, syntax errors, and platform states separately from positive and negative strategy outcomes.
8. Merge new evidence without silently deleting counterexamples or prior versions. Change a rule's scope/status only with a short reason. Prefer repo-relative locators (`docs/...`, `scripts/...`) or existing dialogue-audit index keys for new evidence, and keep historical external paths clearly marked instead of rewriting them into unverified assumptions.
9. From the repository root, run the V0 and V1 checks before reporting completion: `python .agents/skills/worldquant-experience-reuse/scripts/validate_rules.py`, the official Skill `quick_validate.py`, and `python scripts/analysis/check_evidence_links.py` (add `--strict` to treat warnings as failures). The V1 script checks JSONL syntax, repository-local path existence, and `cnhkmcp` path existence, while classifying external read-only history paths as `external_ref` rather than missing.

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
