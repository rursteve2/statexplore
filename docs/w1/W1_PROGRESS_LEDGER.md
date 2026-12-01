# W1 (Alpha.3, Milestones A+B) — provisional progress ledger

**Track:** SX-REV4-W0W1-02 rev 1.1 §6 (track 2), branch `dev/w1-ab-provisional`, worktree `E:\sx_w1_dev`, evidence
`E:\sx_w1_work`. **Every entry here is PROVISIONAL_W0_DEPENDENCY**: built on the unaccepted W0 baseline, not qualified,
not merged into W0/main, not released. No formal W1 gate (R0–R11 rounds, independent audit closure, external review,
owner acceptance) is claimed. No C+D (W2) work.

## Standing development policies (directive SX-REV4-W0W1-02 §1.1, owner-approved 2026-11-30)

| Policy | Binding decision | How this track applies it |
|---|---|---|
| DP-01 | Model-agnostic development | The developer chooses models/tooling. Implementation and independent internal audit stay separate roles; where Rev4 documents name a specific model (e.g. "Opus implements", "Fable audits", `testing/Fable_Audit_Protocol.md`, IMPLEMENTATION_TASKS owner columns, repository agent instructions) read "implementation agent" and "independent internal auditor". The audit protocol's content (passes, findings format, closure) is unchanged. |
| DP-02 | Continue unaffected A+B work | A narrow W0 controller defect does not pause this branch. Work whose validity depends on a shared material blocker is paused, recorded below and escalated. |
| DP-03 | Consolidated W0 delivery | Not a W1 obligation; W1 does not publish candidates. Recorded for completeness. |
| DP-04 | Checkpoint-based progress reporting | This ledger and the audit log are maintained continuously; owner-facing W1 snapshots only at W0 delivery and later designated checkpoints. Material blockers / scope decisions are escalated when they arise. |

**Precedence.** DP-01..DP-04 take precedence over any model-specific assignment in Rev4, earlier addenda and repository or
agent instructions (directive §1). They do not weaken: separation of implementation and review, independent reference
calculations, adversarial auditing, correction re-verification, the 40 decisions, 28 PDS, seven gates, zero unresolved
P0–P2, or the W1 gate (no formal qualification before W0 external verification, owner acceptance and continuation
authorization). Self-review recorded here is NOT an independent audit.

## Group status

| Group | Scope | Status | Commits | Independent audit |
|---|---|---|---|---|
| W1.01 | Registry, architecture, result contracts, identities | PROVISIONAL_PASS (implementation + self-review; awaiting independent audit) | 98f4ab9 (slice 1), 7a583f0 (remainder) | AWAITING |
| W1.02 | Existing ordinary tests and enhancements | IN_PROGRESS — slice 1 (C01–C04 t-tests) implemented; C05–C10, C11–C12, C15–C18, C40–C42 not started | 439c2a6 (slice 1) | AWAITING |
| W1.03 | Categorical, rank, equivalence / noninferiority | NOT_STARTED | — | — |
| W1.04 | Robust SE and bootstrap | NOT_STARTED | — | — |
| W1.05 | Poisson, NB2, quasi-Poisson, Gamma | NOT_STARTED | — | — |
| W1.06 | Standardized effect-size library | NOT_STARTED | — | — |
| W1.07 | Research Design and assumption assessment | NOT_STARTED | — | — |
| W1.08 | Comparisons, missingness, teaching, code, plots | NOT_STARTED | — | — |
| W1.09 | Persistence, recovery, interface | NOT_STARTED | — | — |
| W1.10 | Combined A+B qualification | NOT_STARTED (only after W0 acceptance + integration) | — | — |

## W1.01 — registry, typed records, identities

**Scope.** Capability registry (ARCH-01), typed result contract (Architecture §4), test identity, parity of the
registry with every existing surface (ordinary builder, AMD full analysis / comparison-set transfer, recorded-code
export, plots), forward-compatible result reading, typed records persisted with results, negative controls for stale
exports and worksheet collisions. Dependencies: `core/schema.py`, `core/project.py`, `core/identity.py` (unchanged),
`analysis/framework.validate`, `discovery/detail.full_analysis`, `analysis/models.from_candidate`, `export/exporters`.

**Slice 1 (98f4ab9):** registry + C01–C04 typed adapter, SciPy oracle; see `W1_PROVISIONAL_INTAKE.md`.

**Remainder (this entry):**

| Item | Change | Found / fixed |
|---|---|---|
| Option-domain parity | `registry.configured` reads the builder's own Option domains (conf in [0.5, 0.999], declared alternatives, finite mu) | Slice 1 accepted conf in (0, 1): registry and builder disagreed. |
| Non-finite options | `framework.validate` refuses NaN / ±inf for every float option | **Defect (pre-existing, inherited):** `conf = NaN` and `mu = ±inf / NaN` passed validation and reached R (red: 6 cases "a refused configuration reached the R session"). |
| AMD parity | `registry.AMD_DESTINATIONS` is the only family → production-key mapping; `discovery.detail.full_analysis` uses `amd_destination()` (fails closed), `analysis.models.from_candidate` uses the same mapping | Mapping was duplicated inline in two places. Parity test vs `discovery.space.FAMILIES` and `comparison.FAMILY_LABELS`. |
| Operations = surfaces | Every key's `operations` states the surfaces it actually has: ordinary, code, plot iff `n_plots > 0`, amd iff an AMD destination. Feature status still says nothing is verified; legacy keys stay `retained_legacy` | Slice 1 advertised only `ordinary` for legacy keys although AMD, code and plot surfaces exist (contract §3: surfaces must agree). The slice-1 test assertion "legacy: ordinary only" was replaced by the stricter equality with the measured surfaces (documented; not a weakened check). |
| Code-export gate | `exporters.code_refusal`: recorded-code export consults the registry for registered keys (refusal text + REPRODUCTION_UNAVAILABLE); unregistered kinds keep their behaviour | Parity by construction; test withdraws `code` for one key and observes the refusal. |
| Config identity | `config_id` = `C03:t_welch:cfg1` (per-capability configuration version), no longer embeds `REGISTRY_VERSION` | Slice 1: any registry metadata edit would have changed every test ID (identity hazard). |
| Identity schema guard | typed records give a test ID only for identity schema 4 provenance; schema ≤ 3 = unverified (core/identity contract) | Slice 1 accepted any provenance with ids. |
| `from_dict` forward compatibility | unknown top-level keys kept aside (`unknown_fields`) and written back unchanged; newer `schema_version`, invalid version or malformed record → `ResultSchemaError`; `Project.open` → `ProjectError` without touching the file | Slice-1 gap: TypeError made a whole project unreadable; a newer-schema result was silently half-read. |
| Typed persistence | additive SQLite table `typed_results(result_id, schema, record)`; records created at fit (`Project.add_result`, origin `at_fit`), stored verbatim (unknown/newer schemas preserved, never re-derived over), verified on use (`typed_result.verify_stored`: schema, owner result, origin, test ID under the record's own config, full re-derivation equality); older files (no table) → records derived on demand, labelled `migrated`, nothing written | Results table JSON unchanged; format version left at 2 (open decision below). |
| Export | `typed_results.json` (kind results) with only the selected results' STORED records that verify now; failed verification → left out + named in the bundle notes; older projects export no typed file | — |

**Tests.** `tests/test_w1_01_contracts.py` (69 collected; 6 parametrised `mu` cases skip by design for tests without
`mu`) + `tests/test_w1_registry.py` (10).

| Run | Code | Result | Log |
|---|---|---|---|
| Green, new + slice-1 tests | worktree | 63 passed, 6 skipped (design skips) | `E:\sx_w1_work\logs\w1_d1.txt` |
| Red, new tests on slice-1 code 98f4ab9 (import shim for the new exception only) | `E:\sx_w1_work\base` | 34 failed (all items above), controls passed: xlsx sheet collisions, unchanged longitudinal transfer refusal, defaults accepted, wrong-spelling alternative / conf 1.0 already refused | `E:\sx_w1_work\logs\w1_red_d1_on_98f4ab9.txt` |
| Affected historical: project, export, backward compat, codegen, import | worktree | all passed (44) | `E:\sx_w1_work\logs\w1_d2_persist_export.txt` |
| Green at the W1.01 commit state (before the W1.02 edits were restored) | worktree = 7a583f0 | 63 passed, 6 skipped | `E:\sx_w1_work\logs\w1_f1_w101_green.txt` |
| Broad affected run (8 files: analyses, W0, discovery, discovery families, v1.2 discovery, v1.3, v1.3.1, v1.3.2) | worktree, **not valid as evidence**: W1.02 source edits were made while it ran (lesson "never edit the checkout during a suite run"); 222 passed | superseded by the pinned full run below | `E:\sx_w1_work\logs\w1_d3_broad.txt` |
| Full suite from a pinned snapshot of 439c2a6 (W1.01 + W1.02 slice 1), 47 files in 6 sequential groups | `E:\sx_w1_work\pin` | see W1.02 entry | `E:\sx_w1_work\logs\pin_439c2a6_g1..g6.txt` |

**Negative controls covered.** Stale export: second export into the same parent is a new folder, the first is
byte-identical afterwards; selection never leaks other results' records; edited number, record filed under another
result, stale test ID (another request), unpersisted `derived` origin — each refused, and the edited one is named in
the export notes. Worksheet collision: three sheets of one workbook (same names and n; one value changed; identical
values on another sheet) → three content IDs and three test IDs, SciPy-checked statistics, one sheet's record refused
against another's result. Workbook sheet names: 27 tables with names colliding after truncation and by case → unique
≤31-char sheets, every table present exactly once (control, passed before and after).

**Open items (W1.01).**
1. Project format version stays 2 (additive table; older versions open the file unchanged and drop the table on their
   own save, after which records are `migrated`). Version bump + backup policy belongs to W1.09 persistence — decision
   to record there.
2. Nested unknown fields (inside tables / engine) are refused (`ResultSchemaError`) rather than preserved; acceptable
   fail-closed behaviour, revisit with the W1.09 migration work.
3. A stored record is verified by full re-derivation under the identical schema only; when a capability's
   `config_version` changes, older stored records will be refused until a versioned reader exists (needed before any
   C01–C04 configuration change).
4. Registry covers `builders.SPECS` keys only; mixed / survey / comparison / EDA result kinds and longitudinal AMD
   families (lmm/glmm/clmm/gee → Mixed workspace) are outside it and keep legacy behaviour. Extending the registry to
   them is part of W1.02+ per family.
5. Independent audit of the architecture and identity boundary (Rev4 "Fable audits ... before subsequent slices",
   DP-01: any independent internal auditor) — AWAITING; W1.02 work below proceeds provisionally under DP-02 and must be
   re-checked against any W1.01 finding.

## W1.02 — existing ordinary tests and enhancements

**Dependency.** Requires W1.01 (registry, typed record). W1.01's independent audit is pending; slice 1 proceeds
provisionally (DP-02) and must be re-checked against any W1.01 finding.

### Slice 1 — C01–C04 t-tests (439c2a6)

**Scope.** Verify the existing native fit and analysed sample on adverse inputs against an independent oracle, add the
typed metrics the Milestone A C01–C04 rows require and that the existing builders already compute (explicit contrast
orientation with level / variable names, descriptives, typed diagnostics), and type non-estimable / invalid executions
without numbers. No new method, estimator, interval or default; no builder R code changed; Student is never switched
to Welch by a diagnostic. Not in this slice: g_z (optional, not implemented), Welch d/g interval (still PROPOSED, C03),
UI exposure of typed fields, replay self-check of t-test numbers (`export.fit_expectations` still reads only "Model
fit" tables), teaching text (`interpret.brief`) — all open.

**Oracle and tolerances (set before implementation).** SciPy `ttest_1samp / ttest_ind(equal_var) / ttest_rel`,
`levene(center="median")`, `shapiro`, numpy means / SDs / hand formulas for d (pooled; unpooled RMS SD for C03) and
d_z, on frames built in the test. rel 1e-9 for t, df, p, CI, means, SDs, d (R and SciPy evaluate the same closed forms
in double precision; slice-1 calibration). Shapiro-Wilk: rel 1e-6 (W) / rel 1e-4, abs 1e-6 (p) — same Royston AS R94
algorithm in two independent implementations, not bit-identical. Counts, labels, orientation, status exact.

**Typed record schema 0.3** (`sx-typed-result/0.3-provisional`): `contrast` (C02/C03 first / second level from the
"Group descriptives" order; the estimate must equal first minus second there, rel 1e-12, else refused; C04 first /
second variable; C01 variable and test value), `descriptives`, `diagnostics` (algorithm, statistic, df, p,
"descriptive screening only; never changes the test"), and the execution status of a failed run: `nonestimable`
(R t.test "data are essentially constant") or `invalid_input` (the builder's own guards: < 3 complete cases, not
exactly 2 groups); anything else stays `fit_failed`. No numbers for any of them.

**Defects found and fixed.**

| ID | Severity (proposed) | Finding | Fix | Regression |
|---|---|---|---|---|
| W1-DEF-01 | P2 (inherited from the accepted alpha.2 baseline) | A ONE-column worker / bundle data file with a missing value: pandas writes the missing value as a quoted `""` line; R `read.csv` then failed for numeric columns ("scan() expected 'a real'", no result) and **silently dropped the row** for text columns (default `blank.lines.skip = TRUE`). Reached by any one-variable analysis on a one-column dataset, and by every runnable export bundle whose analysis uses a single column with missing values (the bundle data file holds the analysis columns only). | One-column files write a missing value as an empty line (`session.export_data`); one-column reads add `blank.lines.skip = FALSE` (`codegen.ONE_COLUMN_READ`; `exporters._one_column_read` for pruned bundle scripts). Files and scripts with 2+ columns are byte-identical to before. | `test_one_column_data_with_missing_values_loads_every_row` (numeric and text, raw bytes), `test_one_column_bundle_replays_in_fresh_r` (fresh Rscript replay vs SciPy), `test_one_sample_boundary_n3_and_n2` |
| W1-DEF-02 | P2 (inherited) | Recorded in W1.01: NaN / ±inf float options (conf, mu) passed validation and reached R. | `framework.validate` (W1.01, 7a583f0) | W1.01 option-perturbation tests |

Both inherited defects also exist on the W0 / alpha.2 line; escalated to the coordinating agent for a W0 decision
(this branch does not touch W0).

**Tests.** `tests/test_w1_02_ttests.py` (15): Welch unequal n / variance with explicit orientation and unpooled d;
level order (not row order) decides the sign for Student and Welch; Student one-sided (less / greater, conf 0.9) with
overlapping missing rows (n_excluded counted once); Welch with one constant group (df = n_b − 1); both groups constant
→ nonestimable (Student, Welch); three groups → invalid_input; one-sample n = 3 boundary vs SciPy and n = 2 refused;
one-sample constant refused before fitting (no R call); paired with missing in either / both columns and both
orientations; constant paired differences → nonestimable; Levene and Shapiro typed as screening (Student stays C02);
one-column data and fresh-R bundle replay.

| Run | Code | Result | Log |
|---|---|---|---|
| Red: slice-1 tests on the W1.01 commit (7a583f0) | worktree before restoring W1.02 edits | 11 failed (every new assertion and W1-DEF-01), 4 passed (controls: Student one-sided ×2, Welch one constant group, constant one-sample refused) | `E:\sx_w1_work\logs\w1_red_w102_on_w101.txt` |
| Green: W1.02 + W1.01 + slice-1 tests | worktree = 439c2a6 | 78 passed, 6 skipped (design) | `E:\sx_w1_work\logs\w1_e3.txt` |
| Full suite, pinned 439c2a6, attempt 1 (ABORTED) (snapshot = `git archive` of src/tests/pyproject only, CRLF) | `E:\sx_w1_work\pin` | g1 (W1 tests, project, export, backward compat, codegen, import) 122 passed, 6 skipped (design); g2 (analyses, W0, discovery x3, v1.3, v1.3.1, v1.3.2) 222 passed; g3 INCOMPLETE — stopped at ~64 % on the coordinator's request (machine needed quiet for W0 stress), 3 failures all in tests that read `packaging/` (missing from the snapshot: `test_v136::test_acceptance_runner_source_mode_writes_evidence_zip`, `test_v140a1::test_aud136_03_launcher_never_falls_back_and_refuses_wrong_builds`, `test_v140a1::test_aud136_04_kit_manifest_equals_the_release_pin`) = snapshot defect, not attributed to the code; g4–g6 not run | `E:\sx_w1_work\logs\pin_439c2a6_g1..g3.txt`, failure mapping `pin_g3_collect.txt` |
| Full suite, pinned 439c2a6, attempt 2 (complete tracked tree, `core.autocrlf=false`) | `E:\sx_w1_work\pin` | NOT RUN: after "resume", the launch of groups g3–g6 was denied by this session's permission system; it must be run (`E:\sx_w1_work\bat\full_pin.bat`, groups g3–g6, from the complete LF snapshot `E:\sx_w1_work\pin`) before either slice counts as regression-clean | — |

**Open items (W1.02).** C05–C10 (ANOVA family, ANCOVA, repeated / mixed, contrasts / post hoc), C11–C12, C15–C18 and
C40–C42 not started; registry configurations for them not yet declared. For C01–C04: g_z, Welch d/g interval method,
replay numeric self-check, UI / teaching exposure of typed fields, mapping of Milestone A reference keys (PF001B /
PF011 / PF018 / PF037) to exact cases (this slice uses SciPy only).

## Internal audit log (self-review — NOT an independent audit)

| Date | Group | Reviewer role | Scope | Outcome |
|---|---|---|---|---|
| 2026-11-30 | W1.01 | implementation agent (self) | Diff of the remainder; red run on 98f4ab9; affected historical suites | No open self-found defect after fixes above; independent audit requested |
| 2026-11-30 | W1.01 | implementation agent (self) | Evidence hygiene | Broad run `w1_d3_broad.txt` invalidated (source edited during the run); replaced by the pinned full run. |
| 2026-11-30 | W1.02 s1 | implementation agent (self) | Diff, red on 7a583f0, oracle independence (no application value used as expected), tolerance derivation | W1-DEF-01 found by the n = 3 boundary case and fixed; independent audit requested (adverse cases suggested: one-column text data with empty strings, bundle replay of a pruned one-column script, level order from SAV value labels) |
