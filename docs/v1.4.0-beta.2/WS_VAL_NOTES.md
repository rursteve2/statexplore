# Beta.2 workstream VAL — BETA1-AUD-05 (multinomial bootstrap coefficient estimands)

Directive: `StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md` §4 (45C-D03). Branch `b2/val`, base
dee7c24. Synthetic data only.

## Scope implemented (owner-preferred interpretation, pending the integrator's C-08 / ATA-W02 clause crosswalk)

Category-specific multinomial bootstrap coefficient summaries are **explicitly UNAVAILABLE** with the stable capability
id `amd.validation.estimand.multinomial_coefficients`. No new category-specific estimand was implemented (no
`class:term` flattening). Everything else of multinomial validation is preserved and still verified.

Relevant governing text found (for the integrator's crosswalk — not a closure claim):
- Milestone C draft rev1, C-08: "Bootstrap sampling unit appropriate to design; report failed replicates and stability,
  not naive post-selection inference. Metrics: … multinomial class metrics and log loss … Metric aggregation and missing
  prediction handling explicit; **unavailable metrics marked unsupported**."
- Master spec rev1 / master prompt C-08: fixed vs full validation, train-only selection, partitions, seeds,
  outcome-specific metrics, leakage controls (no bootstrap-coefficient requirement stated).
- ATA plan, ATA-W02 / AUD135-02: "Bootstrap draw manifests, realized sizes, trace, coefficient/prediction/stability
  summaries — independently recompute from draws and declared candidate universe; mutate one summary value while
  preserving row count; failed and empty-valid draws." Whether "coefficient … summaries" binds category-specific
  multinomial summaries is the open crosswalk question (see Open issues).

## BETA1-AUD-05 — what changed

Root cause: `sx_val_coef` (R, `discovery/validate.py`) reads `names(coef(m))`; `coef(multinom)` is a (K−1) × term
matrix, so every multinomial draw recorded `n_coef = 0`, the stability sign / percentile cells were NaN, the estimand
table was empty and the replay's `sx_coef_identity` returned TRUE over zero records.

Files:
- `src/statexplore/core/registry.py`: `AMD_VALIDATION_UNAVAILABLE_ESTIMANDS`, `AMD_VALIDATION_COEF_UNAVAILABLE`
  (family → capability), `amd_validation_unavailable_text()` (stable text; RegistryError for unknown ids). Not a
  deferral: `refusals()` / `deferred()` never return it; multinomial stays in `AMD_VALIDATION_FAMILIES`.
- `src/statexplore/discovery/validate.py`:
  - R: `sx_val_coef_unavailable_cap` / `sx_val_coef_unavailable()`; `sx_val_boot` records no coefficient for such a
    family, `n_coef = NA` (not recorded — never 0) and a per-draw `coef_status` ∈ {estimated, none (empty valid draw),
    unavailable, not_fitted (failed / budget)}.
  - Record schema **3** (`RECORD_SCHEMA`): `coefficient_estimands` block {schema 1, status supported|unavailable,
    capability, reason} and `evidence_schema`; stability rows gain `estimate_status` ∈ {estimated, no estimate, not
    selected, unavailable}. `coefficient_estimand_status(run)`.
  - Reader `estimand_availability(v)` (read-only): recorded status, or for schema ≤ 2 records a derived, labelled
    **historical** status; **invalid** when a schema-3 declaration is missing / altered / inconsistent with the record's
    own draws, n_coef, coefficient records or stability rows. `estimand_notes(v)` (user text),
    `estimand_status_records(v)`.
  - Typed evidence schema **2** (`EVIDENCE_SCHEMA_VERSION`): `bootstrap_results.csv` + `coef_status` (n_coef may be
    missing), `stability.csv` + `estimate_status`, new `bootstrap_estimand_status.csv` (one row: status, capability,
    fitted draws, draws with coefficients, coefficient records). Schema-1 columns kept for historical records
    (`evidence_columns(..., schema=1)`, `evidence_schema_of(v)`); export writes each record under its own schema.
  - A record that declares the estimand unavailable has no `bootstrap_estimands.csv` / `bootstrap_coefficients.csv`
    (not applicable in `expected_files`), so no table promises per-coefficient rows.
  - Generated reproduction script: embeds `sx_coef_declared`; computes `sx_coef_rep_status` from the replayed search
    family; recomputes `bootstrap_estimand_status.csv` from the replayed draws (`sx_estimand_status`), checks the app's
    declaration against it, and reports `bootstrap coefficient estimands: UNAVAILABLE [id]` as NOT APPLICABLE (the
    coefficient-identity check is no longer run over zero records); stability `estimate_status` recomputed in R; final
    console line states UNAVAILABLE. Producers without per-draw status (the acceptance kit's synthetic SUM tables) get
    the SUPPORTED reading on both sides, and only when the app declares the estimand supported.
  - Disclosure: `feasibility()` warning (before the run, not a refusal) when bootstrap is chosen for a multinomial
    search; `summary_text()` line; `tables()` shows a one-row "Bootstrap coefficient estimands: UNAVAILABLE / INVALID
    STATUS" table instead of the per-coefficient table and hides the coefficient / sign / percentile / n_coef columns
    (display only; the record is unchanged); export manifest `coefficient_estimands` {status, capability, origin,
    notes}; README notes.
- `src/statexplore/gui/widgets/validation_panel.py`: the up-front note names the unavailable estimand; `_show()`
  adds `estimand_notes`. (The export method — AUD-03 territory — is not touched.)
- `src/statexplore/export/audit.py`: each validation entry gains `coefficient_estimands` (reader output); the report
  lists its notes. Audit SCHEMA_VERSION unchanged (3): the field is additive and keyed by the embedded validation
  `schema`; old audit JSONs (no field) still read.
- `tests/test_a7_valid.py::test_owner_decision_1_categorical_forecast_and_bootstrap`: its multinomial assertion pinned
  the defect (`n_coef == 0`, "estimand summaries unavailable (documented)"); now asserts the explicit status.
- New: `tests/test_b2_val.py`, `tests/fixtures/b2_val/` (beta.1 fixture + maker + README).

Preserved (tested): multinomial fitting, class order (declared order, not reference-first, reference = last
category), log loss / multiclass Brier / accuracy / per-class metrics (vs an independent loop), selection frequency /
stability (both denominators), partitions / roster verification, seeds, real R replay of all supported evidence;
binary logistic still yields real per-coefficient rows and passes the identity check.

## Tests (`tests/test_b2_val.py`; all names start with `test_beta1_aud_05_`)

| node | what |
|---|---|
| `registry_is_the_single_source_of_the_unavailable_estimand` | registry ↔ validate text / R map parity; not a refusal; all other families supported |
| `versioned_schemas_and_historical_columns` | record schema 3 / evidence schema 2, schema-1 columns, unknown schema refused |
| `supported_rows_from_older_producers_keep_their_meaning` | kit-style rows without coef_status: supported reading only |
| `multinomial_bootstrap_states_unavailable_not_empty_or_zero` | new record: no zero, no per-coefficient table / NaN, UNAVAILABLE [id], per-draw / stability states |
| `multinomial_supported_metrics_class_order_and_stability_preserved` | class order, reference ≠ first, metrics vs independent loop, per-class counts, stability |
| `binary_logistic_contrast_still_yields_real_per_coefficient_rows` | contrast: real per-coefficient rows recomputed independently |
| `red_control_through_the_inherited_api` | beta.1-API-only red control (n_coef 0, undisclosed NaN, vacuous identity PASS) |
| `export_manifest_and_replay_report_unavailable_not_a_pass_over_zero_records` | manifest, README, status CSV, real Rscript replay: NOT APPLICABLE row, no identity pass, supported checks PASS |
| `missing_or_altered_unavailability_status_is_detected[7 cases]` | status→supported, status file removed, draw coef_status, coef_status column dropped, n_coef→0, stability status, script declaration: each FAILs a named check |
| `negative_mutation_of_a_supported_summary_is_detected[4 cases]` | multinomial stability freq / log_loss / class recall, binary estimand median: named FAIL |
| `failed_draw_and_draw_missing_a_category_are_distinct_from_unavailable` | crafted draws via real R: fitted→unavailable; draw missing the reference or another category → failed / not_fitted with reasons |
| `budget_stopped_draws_partial_status_and_replay` | PARTIAL (not_run draws in the ledger), still UNAVAILABLE, committed-scope replay passes |
| `seed_replay_is_reproducible` | same seed → same draws, manifests, selections, stability, status |
| `record_reader_detects_missing_or_altered_status` | 9 record mutations → INVALID; display says INVALID STATUS; reader never writes |
| `historical_beta1_record_read_and_labelled_never_rewritten` | beta.1 fixture: labelled historical, schema-1 export, audit report, unchanged after save |
| `historical_beta1_export_still_replays_with_its_own_script` | stored beta.1 script still replays the exported schema-1 evidence |
| `audit_report_discloses_unavailable_and_keeps_supported_silent` | audit JSON / report |
| `gui_discloses_before_and_at_analysis_and_for_historical_records` | real MainWindow: up-front note, feasibility warning on ticking bootstrap (click), real Run click, results text, binary contrast, page audit export, beta.1 fixture via `open_project` |

Evidence (scratch `E:\sx_b2_work\val\`):
- Red on beta.1 (c311f9b tree `E:\sx_pb_bld\src`, same test file): `red_beta1_test_b2_val.out` — 22 failed, 5 passed. The beta.1-API-only control `red_control_through_the_inherited_api` fails on the defect itself (`n_coef` = [0, 0, 0, 0, 0]); the 5 passing on beta.1 are preservation controls (supported metrics / class order, three supported-summary mutations, historical-script replay).
- Green: `green_test_b2_val.out` and regression runs `green_<file>.out`, summary `green_summary.txt` — test_b2_val 27 passed; test_a7_valid 50; test_pb_val 22 passed + 1 MemoryError under machine load, rerun alone passed (`green_test_pb_val_rerun.out`); test_a6_val 62; test_v136 64; test_v135 210; test_v134 35; test_v133 63; test_v140a1 60; test_a5_integration 2; test_a5_screen 57; test_a7_acceptance 9; test_pb_acceptance 13 passed + 1 failed (`test_candidate_version_is_beta_1`: expects '1.4.0-beta.1', base dee7c24 reports '1.4.0' - version change of the base, not this workstream; integrator); test_pb_iso 34; test_v133_gui 5; test_v134_gui 10; test_v136_gui 4.
- Acceptance kit case D (verifier diagnostics + SUM-01..07 + syntax control, run directly via `scripts\kit_diag.py`): 39 of 39 PASS (`kit_case_D_beta2.out`). Kit cases needing the pinned fixtures (e.g. 55 tamper) not run here.
- Fixture build log: produced by `tests/fixtures/b2_val/make_fixture.py` under beta.1 (`mkfx.bat`).

Status: **fixed pending verification** — the unavailability is explicit, versioned, disclosed and replayed
non-vacuously; whether this deferral satisfies C-08 / ATA-W02 needs the integrator's clause crosswalk / owner decision.

## Functions touched outside the obvious area (merge risk)

- `core/registry.py`: new block inserted just before `OPERATIONS` (other workstreams may also edit the registry).
- `discovery/validate.py`: `feasibility()` (warning + info key), `assemble()` (record keys, schema 3),
  `stability_table()` (new keyword + column), `tables()` / `summary_text()`, `expected_files()`, `export()` (meta,
  per-record evidence schema, status file, README), `evidence_columns()` / `evidence_csv()` (schema keyword),
  `_r_schema()` / `reproduce_script()` (declarations), R `sx_val_boot`, `sx_stability`, R_REPRO_CHECKS blocks.
  AUD-03 (validation export after modal dialogs) touches `gui/widgets/validation_panel.py::export` — not edited here.
- `export/audit.py::audit_record` / `report_md`.
- `gui/widgets/validation_panel.py::__init__` (note text) and `_show`.
- `tests/test_a7_valid.py` (one assertion).

## Observed outside scope (not changed)

- A fit-budget stop INSIDE a bootstrap draw (cap reached during the draw's selection) makes the whole validation
  FAILED ("[roster.selection] bootN: the selection did not run on exactly the drawn rows"; chunk uncommitted) instead
  of PARTIAL with a budget draw — reproduced identically on beta.1 and on this branch
  (`budget_mid_draw_beta1_retry.out`, `budget_mid_draw_beta2.out`; script `scripts\budget_mid_draw.py`, Gaussian
  search, B = 4, cap 20). `sx_val_boot` leaves `selection_ok = FALSE` when the budget condition interrupts
  `sx_val_select`. Candidate finding for the AUD135-05 / EXT-A4-21 owner (fail-closed, so not a false pass).
- The beta.1 audit's wording "an empty table captioned 'one row per coefficient'": `tables()` never rendered an empty
  table (it skips empty record lists), so beta.1 showed no estimand table at all plus NaN sign / percentile cells in
  "Bootstrap stability"; both are corrected.

## Open issues / owner decisions

- C-08 / ATA-W02 clause crosswalk (integrator): if ATA-W02 "coefficient … summaries" is read as binding for
  category-specific multinomial summaries, this needs an owner decision (options: accept the explicit unavailability;
  or implement `class:term` records with category-specific summaries, new estimand + evidence schema).
- Historical beta.1 records keep their stored script, whose identity check still passes over zero records when replayed;
  the export labels this (manifest `coefficient_estimands.origin = historical`, README note) — scripts are never rewritten.
