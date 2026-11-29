# Proposed case and evidence contract (revision 0.1)

This is an interface specification, not a schema implemented by StatExplore. Final JSON schemas and app field mappings must be versioned after v1.3.6 acceptance. Use UTF-8 JSON and CSV with documented encodings, no JSON NaN/Infinity literals, exact decimal representations for full-precision numeric fields and explicit tagged exceptional states. Keep raw originals separately. Required fields must not be silently dropped by the extractor.

## Case manifest — controller-owned

| Group | Required content |
|---|---|
| Identity | contract version, case ID and revision, applicable release range, layer, exact capability ID, approved requirement IDs, PF campaign and corrective ID |
| Inputs | fixture archive SHA-256, safe relative dataset member and SHA-256, import options, worksheet, column identities, declared metadata and treatments, independent row-selection rules and expected sample identity |
| Analysis | semantic roles and options, requested and required effective estimand, engine/family/link, factor/event/reference coding, interaction and hierarchy, offset/weights, cluster/time/order, missing policy, estimation/inference/CI/alternative, transformations and seed as applicable |
| Execution | required runtime/package versions or allowed compatibility policy, fixed timeout/budget/workers, expected status/warning policy, isolation requirements |
| Observation plan | required observation IDs, their scope (raw engine, stored result, report, GUI, export, fitted-object diagnostic), typed identity key set, source selector, units/scale, method convention, applicable expected and optional explicitly supplemental fields |
| Oracle | archived key mapping and precedence, reference artifact hash, accepted comparator policy/tolerance, provenance class (frozen mathematical, independent alternative engine, independent reconstructed native quantity, exact metadata, invariant), version and limitations |
| Gates | whether required for current release, independently justified applicability, owner-approved deferral ID if any, severity and manual checks |

The controller projects an **execution-only** case document containing inputs, roles, options, observation capture requests and execution limits to the worker. The worker must not see expected values, acceptance tolerances, comparison outcomes, or reference implementation. Where the user-facing options do not support a required configuration, record that limitation rather than calling a different model and labeling it equivalent. A reviewed exact transform, e.g. age10=(Age-50)/10, must be applied using the intended production derive/import path and independently checked. No implicit coercion of factor codes or replacement of rows.

## Raw application evidence

Each execution preserves original AnalysisResult serialization (or equivalent accepted native result contract), requested vs effective configuration, status and warnings, n_used, exact executed script, engine/package versions, row membership and identity when available, generated artifacts and files, and execution logs. For a real fit, capture actual fit/output provenance, not a reference surrogate. For A2 include immutable history/project and source/view identities, committed candidate and validation manifests, timing/budget/cancel logs and actual exports. For A3 include actual widget actions/values, result bindings, selected display/export captures and application build identity. An unavailable required raw observation is a gap/failure, not an invitation to calculate a substitute.

## Normalized observation record

Each record has a unique composite identity: `case_id`, `case_revision`, `layer`, `surface`, `metric_id`, `key` (typed named components, e.g. term/class/fold/row), `scale`, `convention`. Include `value_type` (`finite_number`, `integer`, `string`, `boolean`, `positive_infinity`, `negative_infinity`, `nan`, `unavailable`, `not_applicable`), `value` (decimal string for finite number, integer or string or boolean for exact types, null for exceptional states), `source_artifact` (relative path and hash), `source_locator` (table and semantic row/column selector or field path), and optional `reason`. Distinguish integer 1, string "1", and boolean true. Missing observation is distinct from a record explicitly reporting unavailable. Never round or alter precision to match expected values. `log_p` and ordinary `p` are separate metrics with required consistency checks. A method-dependent transformation to a canonical scale is permissible only when explicitly declared, reversible where applicable, verified, and original output retained; do not recompute missing reported CIs or odds ratios from coefficients to claim reporting correctness.

Example observation shape (illustrative only; not an observed result):

```json
{
  "case_id": "ATA-001", "case_revision": 1, "layer": "A1",
  "surface": "stored_result", "metric_id": "t_statistic",
  "key": {"contrast": "Control minus Simulation"},
  "scale": "t", "convention": "Welch_two_sided",
  "value_type": "finite_number", "value": "-6.7706372427034784",
  "source_artifact": {"path": "cases/ATA-001/raw/result.json", "sha256": "<computed SHA-256>"},
  "source_locator": {"table": "Welch t-test", "column": "t", "row": "single contrast"}
}
```

## Status and comparison contract

| Status | Meaning |
|---|---|
| PASS | All required observations for that case/layer present, applicable, correctly typed and matched; required execution, identity and evidence gates satisfied |
| PASS_LIMITED | All required checks in an explicitly bounded accepted scope pass; exact limitation and approval recorded; cannot waive missing mandatory checks |
| FAIL | Mismatch, incorrect refusal, unexpected valid/invalid status, missing mandatory evidence after execution or failed required invariants |
| BLOCKED | Cannot execute or establish required trusted oracle/dependency (e.g. missing R package or incompatible release binding) |
| REVIEW | Warning, unresolved convention/identity, inconclusive evidence requiring review; not a pass |
| NOT_RUN | Planning or unselected required test, never a pass |
| NOT_APPLICABLE | Verified inapplicable to current approved capability; requires contract rationale |
| DEFERRED | Explicit owner-approved exception with scope, reason, safe behavior and review milestone; not a pass |

Separate expected application refusal from harness failure: a correct rejection may PASS a negative-control case when exact expected status, reason, no fit attempt and no side effects are observed. Record each check's expected and observed typed value, exact key, comparator policy, absolute/relative error as applicable, source references and verdict. Exact identities require exact matches. Comparison of probabilities uses the existing archived policy; do not accept numerical zero by absolute tolerance alone. Separate reference, application, export replay, installed UI and performance verdicts. No untested field counts as a comparison. A release cannot pass its applicable mandatory gates if any required test is FAIL, BLOCKED, REVIEW, or NOT_RUN, unless an explicitly permitted owner-approved deferral applies. No automatic P1 waiver.

## Returned archive

Proposed result layout: `run_manifest.json`, `case_plan.json`, `environment.json`, `summary.csv`, `checks.csv`, `cases/<id>/raw/`, `cases/<id>/observations.jsonl`, `cases/<id>/logs/`, `reference_dependency_index.json`, `RESULT_SHA256SUMS.txt`. Include all planned and attempted cases, even failed, cancelled or blocked. Preserve source/view/fit/config hashes and selected run mode. Use a fresh run ID and transactional write; do not reuse stale results. Independent review reads trusted case plan and raw app artifacts, checks exact inventory, recomputes extraction and comparisons, checks source hashes and provenance, and compares claimed results against recomputed values. Do not execute returned scripts automatically. For portable R reproduction, separately sandbox trusted generated code from the local accepted app/test workflow and capture actual R outputs. A checksum or manifest alone is not proof of execution authenticity.
