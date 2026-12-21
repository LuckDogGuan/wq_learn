# Rule schema

`rules.jsonl` is the machine-readable authority. Keep one atomic rule per line.

Required top-level fields:

- `id`: stable lowercase identifier.
- `category`, `rule`, `claim_kind`.
- `generality`: `universal_by_definition`, `cross_region_observed`, `same_region_transferable`, `scope_specific`, `time_sensitive`, `hypothesis`, or `conflicted`.
- `scope`: the coordinates needed to prevent unsafe transfer. Arrays may be empty when genuinely unrestricted or unknown.
- `basis`: `formal_definition`, `controlled_comparison`, `observational`, or `secondary_claim`.
- `confidence`: `high`, `medium`, `low`, or `unknown`.
- `transfer_grade`: `A`, `B`, `C`, `D`, or `U`; use as a compact hint, not an automatic conclusion.
- `status`: `active`, `time_sensitive`, `hypothesis`, `conflicted`, or `superseded`.
- `preconditions`, `expected_effect`, `tradeoffs`, `counterexamples`, `evidence`, `reuse_instruction`, and `updated_at`.

Each evidence item requires:

- stable `evidence_id`, `root_evidence_id`, `independence_group`, and `dedupe_key`;
- `container`, `origin_type`, `authority`, `source`, and `locator`;
- `observed_at`, `observability`, `relation`, and a short `summary`.

Do not store derived evidence counts. `scripts/validate_rules.py` derives unique Region, dataset, root-evidence, and independence-family counts after deduplication.

Treat copied project records, conversation summaries, and Antigravity `brain` artifacts as additional locators for the same `root_evidence_id`, not additional experiments. Preserve unresolved evidence as `INCONCLUSIVE`; never force it into `SUPPORTS` or `CONTRADICTS`.

`source` is normally a `source_id` in `source-index.jsonl`, or a recorded historical external path when that is the fact origin. `locator` should carry the most precise existing locator: conversation UUID plus JSONL line or step, repo-relative `docs/...` path, batch ID, or Alpha ID. For new evidence prefer repo-relative paths or existing dialogue-audit index keys; do not rewrite or fabricate historical locators.

## V1 link check

From the repository root, run `python scripts/analysis/check_evidence_links.py` (use `--strict` to treat warnings as failures). It validates JSONL syntax, requires repository-local paths to exist, requires `cnhkmcp` paths to exist, and reports external read-only history paths as `external_ref` instead of missing.
