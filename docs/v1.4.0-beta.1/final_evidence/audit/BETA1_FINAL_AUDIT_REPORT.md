# StatExplore v1.4.0-beta.1: final independent internal audit (cumulative)

- **Auditor:** independent internal audit. I did not write the code or the evidence under review.
- **Date:** 2026-12-09.
- **Candidate:** build commit `c311f9b5bd32128470344320356ce0e248466e3b` (tag `v1.4.0-beta.1`).
- **Docs/evidence commit:** `f576518` on `dev/prebeta`.
- **Predecessor for the diff:** `v1.4.0-alpha.7` = `5d36ac74`.
- **Audit source:** my own pinned copy, `git archive c311f9b`, at `E:\sx_pb_work\final_evid\audit\src`. I modified nothing in the product, any git tree, build or release.
- **Scripts and outputs:** all in `E:\sx_pb_work\final_evid\audit\` (`a1_*` … `a6_*`, `red_*`).
- Two read-only code reviews were delegated: EXT-A7-03 isolation and D-10. I re-verified their material claims against the code myself, as stated per item below.

## 1. Verdict

**HOLD (GO-with-findings for the integrity of the qualified bytes).**

The released bytes are exactly the qualified candidate: hashes, provenance, source archive and docs-only follow-up all reconcile. The developer's raw test evidence reconciles with its claims. Every new regression test I ran is red on alpha.7 and green on c311f9b.

Under QA_Policy_rev4 §4, open P2 findings cannot be waived, so stable/acceptance gates stay HOLD until they are fixed or correctly reclassified with reviewer agreement. The P2 findings are:
- **BETA1-AUD-01 … 03:** the EXT-A7-03 isolation class remains on the "project switched during a modal dialog via a background import" path.
- **BETA1-AUD-04:** a background import silently replaces a project that has unsaved post-start edits.
- **BETA1-AUD-05:** an undisclosed empty multinomial bootstrap-estimand table.

None of these is a P0/P1 or affects the numbers of an ordinary analysis. They do not invalidate Q1/Q2 as evidence of the qualified bytes, but a code fix means a new candidate and requalification of the affected scope.

## 2. Integrity

| Check | Result | Evidence |
|---|---|---|
| `SHA256SUMS.txt` vs the 6 release files | **6/6 match** (recomputed `sha256sum`) | release dir |
| Portable `StatExplore/StatExplore.exe` SHA-256 (read from the zip) | `3566a4417b3f2305…26ad9f8` = EVIDENCE.md, kit console and acceptance report | `a2_integrity.out` |
| `_build.json` in the portable | commit `c311f9b5…`, `clean: true`, `dirty_paths: []`, `src_digest 8d0eece26ab42a68…`, 155 files, Python 3.11.1, pandas 3.1.1, PyInstaller 6.22.3; `_build.txt` = `commit c311f9b5bd32` | `a2_integrity.out` |
| Source digest recomputed independently from my archive (tools/sx_provenance.tree_digest rule) | `8d0eece26ab42a68ce7207697bcd85d7ef8e8ec991b61494af39fff26ffd8dc4`, 155 = build digest | `a2b_digest.out` |
| Bundled `_internal/statexplore` data files vs source | 2/2 identical (CRLF-normalised); only `_build.*` extra | `a2c_portable_data.out` |
| Source zip vs `git archive c311f9b` | zip comment = full commit; 1,137 = 1,137 files; 0 only-in-either; **0 byte differences** | `a2_integrity.out` |
| Docs commit `f576518` vs `c311f9b` | 4 files changed: `docs/v1.4.0-beta.1/EVIDENCE.md`, `TESTING_INTERFACES.md`, `tasks/lessons.md`, `tasks/todo.md`. **No program, packaging, test or tool bytes** | `git diff --stat` |
| Developer's pinned test tree `E:\sx_pb_full2` vs my archive | identical (`diff -rq`) apart from `.git` and the `r/library` junction | — |
| Evidence zip members vs EVIDENCE.md | ATA archive `733162f5…`, acceptance results `c039e431…`, inventory `622b2490…` (= pin), provenance/ATA review = raw logs byte-identical | `a2d_evidence_zip.out` |
| Frozen kit run | 276/276 PASS, 14 cases, exe SHA as above, R 4.6.2 | `logs/kit_frozen.txt` + Evidence acceptance zip |
| Frozen ATA pilot | 37 CONTRACT_PASS + 2 REFUSAL_PASS, 32 A3 GUI_PASS, exit 2 (= gates outstanding, as documented); R runtime verified 8,844 files under `CANDIDATE_INVENTORY_1.4.0-alpha.7` | `logs/frozenpilot.txt` |

Not verified: I did not decompile the PYZ inside `StatExplore.exe` to compare the bundled bytecode with the source. That link rests on the build-time digest in `_build.json`, plus the provenance check.

## 3. Raw test evidence reconciliation

- **Runner coverage.** `full2.bat` lists **123 test files, which is exactly the set of `tests/test*.py` at c311f9b**: 0 missing, 0 extra, 0 duplicated. Every listed module produced testcases in the JUnit output, and no node id is duplicated across groups (`a1_groups_junit.out`).
- **XML validity.** All 8 `full2_g*.xml` files parse. The suite attributes equal the per-testcase counts.

| Group | tests | passed | skipped | failures | errors |
|---|---|---|---|---|---|
| g1 | 826 | 826 | 0 | 0 | 0 |
| g2 | 375 | 375 | 0 | 0 | 0 |
| g3 | 284 | 283 | 1 | 0 | 0 |
| g4 | 451 | 450 | 1 | 0 | 0 |
| g5 | 575 | 341 | 234 | 0 | 0 |
| g6 | 237 | 237 | 0 | 0 | 0 |
| g7 | 172 | 172 | 0 | 0 | 0 |
| g8 | 640 | 634 | 6 | 0 | 0 |
| **Σ** | **3,560** | **3,318** | **242** | **0** | **0** |

- This equals EVIDENCE.md, the `.txt` tails and `full_suite_summary.txt` in the Evidence zip.
- The A7-P01 test `test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000` passed in the suite in **29.4 s** (g4).

**Skips (242), all classified:**
- **234 in `test_v140a2.py`:**
  - 169 are the `cow-off` fixture arm ("pandas >= 3: copy-on-write is always on").
  - 65 are "no-op control" arms, where the attempted mutation does not change even a writeable frame, so the probe proves nothing.
  - The shipped runtime is pandas 3.1.1, where copy-on-write cannot be disabled, so this is legitimate N/A for the frozen product. The `cow-on` arm ran and passed.
  - **Residual:** `pyproject.toml` still declares `pandas>=2.2`. The pandas-2 arms were last executed at alpha.2 (module docstring), not at beta.1. This is relevant to source installs only (Observation O-1).
- **6 in `test_w1_01_contracts.py:220`:** "mu exists only for the one-sample test". These are structurally vacuous parametrisations. N/A.
- **1 in `test_a6_ata.py:72`:** the candidate-portable runtime test, gated on environment variables. Its substance, verifying the 8,844-file candidate runtime under the A6 rule, was exercised by the frozen pilot (`frozenpilot.txt`). It is covered elsewhere, but the node itself is a skipped mandatory-looking test with no in-suite pass (see BETA1-AUD-08).
- **1 in `test_v132_gui.py:192`:** the screenshot evidence helper. Not functional. N/A.

**Warnings (31 instances; none are classified anywhere in EVIDENCE.md, which contains no mention of warnings):**
- **Product code, `discovery/engine.py:1317-1319`:** `Pandas4Warning` from `fillna(False)` / `fillna("")` on float64 columns. This will raise under a future pandas. Harmless at the pinned 3.1.1. Seen in g5, g6 and g8. It is a latent break for source installs, since the pandas range is unbounded.
- **Product code, `design/power.py:278`:** scipy `IntegrationWarning` (roundoff) in `test_a7_acceptance.py::…red_controls…`. This is in a red-control path. Not shown to be material, but unexplained.
- **Test oracles only:**
  - statsmodels `ConvergenceWarning` in `test_a5_screen.py::test_req_01_nb2_and_gamma_families` and `test_a7_valid.py::test_owner_decision_1_ordinal…`. These are the independent statsmodels/BFGS refits. They still agree with the app at rel 1e-4 / 1e-6.
  - statsmodels `FutureWarning` for an unused `tol` keyword in `test_alpha3_audit2_3.py`.
  - scipy precision loss in a deliberate constant-group Welch test.
  - Pandas4Warning `inplace` in test tamper lambdas.
- Under QA_Policy_rev4 §2, warnings must be explained. They are explained here and none hides a failure, but the developer evidence omits them (BETA1-AUD-08).

**Not checked:** the adapter suite (`qa/ata_adapter/tests`, 378 OK / 205 env-skipped per WS_KIT_NOTES). It is not in full2 and is being run by another agent. I did not check the earlier `full1` pin beyond the summary, or the reviewer's Q1/Q2 raw data, including their 4 raw failures per round.

## 4. Per-correction review (diff `v1.4.0-alpha.7..c311f9b`, 64 program files, +5,139/−454)

**Red/green probe that I executed.** I made a scratch alpha.7 archive at `audit\a7src`, copied in `test_pb_integ.py` and `test_pb_teach.py`, and ran four nodes with the portable's R and rlib (`red_a7.bat`):

| Node | alpha.7 | c311f9b |
|---|---|---|
| `test_pb_integ.py::test_pb_model_editor_keeps_the_event_category_of_a_set_model` (PB-D03) | **FAILED** | passed |
| `test_pb_teach.py::test_ext_a7_03_switch_a_to_b_clears_output_guards_actions_and_b_draw_is_b` | **FAILED** | passed |
| `test_pb_teach.py::test_ext_a7_03_delayed_previous_generation_completions_are_dropped` | **FAILED** | passed |
| `test_pb_teach.py::test_ext_a7_02_finder_uses_saved_diagnostics` | **FAILED**: "Assumption violation … Levene's test found no unequal variance" listed | passed |

Logs: `red_a7src.txt` (4 failed, 10.4 s) and `red_src.txt` (4 passed, 8.7 s). This confirms these regression tests are real and target the reported defects.

**EXT-A7-03 / PB-D01 (P1): isolation.**
- **Mechanism.** `gui/state.py:47-61,128-151` defines `ProjectContext(project_epoch, data_epoch, id(project))`.
  - Both epochs bump in `set_project()` before `project_changed` is emitted. Every open/new/import/recovery/reshape/console-import path goes through it, so same-object replacement and same-name-different-identity are distinct.
  - `notify_metadata_changed()` bumps the data epoch.
- **Teaching Studio** meets the full requirement:
  - It clears on switch and on metadata/view change.
  - It drops by context, generation and dataset.
  - Action handlers re-check validity. `_save_graph` re-checks after its file dialog (`teaching.py:356`).
  - B's draw is verified numerically (+100).
- **Other pages** (comparison, EDA, mixed, screening, survey, validation, discovery, validation panel, R console, Studio, reports, analysis builder): output is cleared on switch, completions and failures are bound, and result windows are closed. A plain switch exposes nothing in the code reviewed.
- **Residual gaps** on a project change inside a nested modal event loop. The only asynchronous `set_project` in normal use is the background import completion `_imported`. These are BETA1-AUD-01..04 and O-3.
- **Same-project data/metadata change.** `isolation.live/bound` compare with `data=False` (`isolation.py:33`), so non-teaching pages keep output after a filter or metadata change. This deviates from the directive's literal "incompatible data/metadata change → clear or invalidate". It is disclosed as open owner decision 5, so it is not counted as a finding, but owner resolution is required before closure.
- **Tests.**
  - `test_pb_iso.py` uses the real `set_project`/`project_changed` and delayed completions for 6 pages × {other, none, same object}.
  - Weakness: action-handler guards are tested only after `current` is already `None`; the "current set, ctx stale" branch is not exercised outside Teaching.
  - Analysis Builder's late completion is tested by setting `_pending` and calling `_reload()` directly (`test_pb_iso.py:559-563`).
  - `test_pb_iso.py:220` has a tautological `or` assertion.
- **Status `CORRECTED_PENDING_VERIFICATION`** is honest for the Teaching Studio and the plain-switch class. It is not complete for the modal-dialog path.

**EXT-A7-01 (P2): Teaching input validation.**
- `analysis/teaching.py` `parse_number` (finite-number regex plus `isfinite`), `_is_real` (bool rejected), `held_level` (exact R levels, ambiguous labels refused), and checks for confidence in (0,1), moderator mode, backend/format, axes and duplicates. All of this runs before code generation.
- `build()` now emits `held_level(...)`, which also fixes PB-D04 (duplicated labels).
- Correct as read. No GUI widget exists for confidence or mode; this is disclosed, and those refusals are tested by injection.

**EXT-A7-02 (P2): Example Finder.**
- Uses structured assessment statuses first (`_structured`), then a clause-level text classifier.
- I probed `classify()` with 18 phrasings of my own (`a3_finder_probe.py/.out`). 12 matched expectation and 6 did not:
  - False positives: "No evidence that the proportional-odds assumption is violated" and "Heteroscedasticity is unlikely (Breusch-Pagan p = 0.7)".
  - False negatives / unknown: "Levene's test p-value = 0.003" and "Hessian is not positive definite".
- I searched the app's Python and R message sources and found **no app-emitted message with these phrasings**. App diagnostics go through the structured path, and R's "Hessian is not positive definite" appears only as an error hint, not a saved result. So I have no concrete in-app failure scenario. Recorded as Observation O-2, not a finding.

**PB-D03 (P2): model editor event/reference.**
- `gui/model_editor.py` keeps `_coding` while the outcome is unchanged. The test is red on alpha.7 and green on c311f9b (above).
- Residual: `set_dataset()` does not reset `_coding`. On a project switch, `teaching._reload` normally resets it by rebuilding the `ModelSpec` without event/reference. But if the editor's model is invalid at switch time (outcome "— choose —", so `keep = None`), A's `_coding` survives. If the user then picks the same outcome name in B, A's event is applied silently. This is BETA1-AUD-06 (P3).

**D-10 / 42A-03 / 42A-01: prediction basis.**
- Checked by the delegated statistical review; I spot-checked the cited lines.
- **Standardized targets** average inverse-link predictions over the stored analysed rows: `predict_basis.py:527-535` in R, and `_eval_rows` 752-801 recomputes in Python. Weights are normalised survey prior weights; elsewhere rows are equal. The gradient is the mean per-row dμ/dβ.
- **Slopes** are central differences through the stored basis, with h = 1e-5 × range, the realised step used as divisor, and the step stated.
- **Cumulative-link class probabilities** use `plogis(θ_j − η)`, matching the ordinal convention. Baseline-category Jacobians are correct, and mblogit is reordered by name.
- **Contrasts** use the joint Jacobian.
- **Oracles** are independent native R refits, `svypredmeans`, `emmeans(mmrm)`, mclogit `predict`, analytic ns() derivatives and `numDeriv`.
- **Labelled residuals:**
  - The survey standardized interval is coefficient-part only (`PRED-SURVEY-MARGIN-VARIANCE`, owner decision 1).
  - `PRED-NO-ROWS` refuses conditional targets too, although only standardized targets need stored rows (`predict_basis.py:164-168`, owner decision 2). Its in-app text does not state the 20,000 figure.
  - Mixed/GEE standardized targets weight by rows, not participants; this is labelled "averaged over the N analysed rows".
  - Spline/I() averages are taken from R and only shape-checked in Python; this is declared.
- No P0–P2 found in D-10. I did not re-run `test_pb_d10.py` on alpha.7. The red claim (9/9) is the developer's.

**42A-02: validation deferral.**
- `core/registry.py` is the single source of the deferral ids and text.
- `discovery/validate.deferred()` drives the panel refusals and feasibility.
- `analysis/validation._refuse_deferred()` guards `stability()`, `procedure_cv()` and the longitudinal CV before any split or fit.
- Historical records get `deferral_notes` (read-only).
- Workflow B with mmrm structures is newly refused (PB-D02). This is disclosed, and owner acknowledgement is pending (open decision 3).
- Correct as read.

**A7-P01: launcher.**
- `export/exporters.py` `DIRECT_RUN_LAUNCHER` is active only at `sys.nframe()==0` with `--no-echo`/`--slave`, a single `--file`, and a marker on the first line of the file. It decodes `~+~` for spaces, `source()`s once, and quits with status 0 only after a successful source. An error inside `source()` halts Rscript with a nonzero exit.
- The tests in `test_pb_perf.py` (8, all passed in g3) cover inertness, quit/syntax-error propagation, missing/tampered data, spaces/Unicode paths and interruption.
- Correct as read.
- Stale text: the defect-register row A7-P01 `regression_tests` still reads "passes alone in 1553 s; timed out at 1800 s in the pinned full suite" (alpha.7 wording). WS_PERF_NOTES line 9 says "~11 s" while the release notes say 7.77–7.89 s. Both are documentation only (BETA1-AUD-09).

## 5. Register closure

`a4_register_closure.py` (python3 -I, csv + ElementTree + ast) resolves every test reference in the three registers. It handles globs, `_suffix` continuations, bare file names and parametrised node names. For each reference it checks (1) that the test function exists at c311f9b and (2) its status in the full2 JUnit. Output: `a4_register_closure.csv` (one row per reference) and `a4_register_closure.out`.

| Register | refs PASSED | adapter suite (not in full2) | skipped | name missing | no test reference / empty / free text |
|---|---|---|---|---|---|
| Defect (257 rows) | 384 | 10 | 1 | **1** | 19 NO_TEST_REF + 6 EMPTY + 19 free text |
| Requirements traceability (22 rows) | 30 | 0 | 0 | 0 | **30 EMPTY cells (15 rows)** |
| Capability (42 rows) | 23 | 2 | 1 | 0 | 18 NO_TEST_REF (`-`) |

**Unresolved references:**
- **Missing test name.** `A7-D02` cites `tests/test_a7_teach.py::test_ext_a3_07_null_effect_stays_computable_through_power`. The actual test is `…_through_power_only` (`test_a7_teach.py:122`), which exists and passed. This is a truncated citation.
- **Skipped.** `EXT-A5-07` → `test_a6_ata.py::test_ext_a5_07_*`: 6 passed, 1 env-gated skip (the candidate-runtime node). Same for capability `KIT-A6` (whole file).
- **"Not individually named in tests/; see the ledger red/green line of the correcting round"** (13 CLOSED rows):
  W1-AUD-14, AUD2-09, AUD2-10, AUD3-05, AUD3-06, AUD3-07, AUD4A-07, AUD4B-03, AUD4B-12, AUD4B-14, AUD4B-15, AUD5-07, AUD6-04.
- **"None (documentation / decision item)":** W1-AUD-09, AUD4A-05, AUD10-06, OWNER-DQ-01, OWNER-DQ-02.
- **Empty regression cell:**
  - AUD23-01, AUD23-02, AUD23-04 (CORRECTED_PENDING_VERIFICATION).
  - AUD23-03, AUD23-05 (OPEN P3; the only OPEN rows).
  - A4-L01.
- **Adapter-only or free text, not in the full2 JUnit:**
  - AUD21-05, F-04, QUAL-01..04 (qa/ata_adapter tests).
  - AUD22-01/03/04/06 (mutant kills; build-log privacy count).
  - AUD22-05 (kit SHA sums).
  - EXT-A4-01/02/03/04/05/06/07/10/11/18 also cite "adapter ATA-2xx"; their pytest parts resolve and passed.
- **Requirements traceability.**
  - **REQ-01 … REQ-12** have no positive or negative test. Evidence reads only "pinned full suite (EVIDENCE.md)".
  - 42A-04/05/06 have no tests. For 42A-05 they live under the A7-P01 row; 42A-04 and 42A-06 are non-test items.
  - Directive §6 requires "all requirement groups … positive/negative tests", so this is BETA1-AUD-07.
- **Defect register summary.** 40 distinct EXT-IDs (37 prior + EXT-A7-01/02/03), no duplicate ids, and no OPEN P0–P2. Status mix: 189 CLOSED, 64 CORRECTED_PENDING_VERIFICATION, 2 ACCEPTED_DECISION (F-04, A6-XPLAT), 2 OPEN (P3). The 12 Alpha.6 failed observations (EXT-A3-03 ×1, EXT-A3-07 ×3, EXT-A4-21 ×8) all have cited regression tests that resolved and passed.
- **The beta1 statuses are honest.** Nothing new is marked CLOSED; every beta.1 correction is "fixed pending verification".

## 6. Disclosures

- **Accurate and present in the release notes:**
  - The 42A-02 deferrals, with ids and the workflow B mmrm case flagged as an owner decision.
  - PRED-NO-ROWS (> 20,000 rows), PRED-BUDGET and the other refusal ids.
  - The survey margin variance.
  - Late-running discovery/validation after a switch.
  - The same-project metadata policy.
  - The slow direct run of old bundles.
  - Windows-x64 historical scope.
  - Deferral of DPI, screen reader, install/upgrade/rollback and clean machine.
  - "Not an accepted beta".
- **Not disclosed to users:**
  - For a multinomial AMD search validated with bootstrap, **every draw has `n_coef = 0`** (`discovery/validate.py:914-929`): `coef(multinom)` is a matrix, so `names(b)` is NULL and `keep` is all FALSE.
  - The "Bootstrap estimands" table is empty, while its caption (`validate.py:2065-2068`) says "One row per coefficient of the selected candidate's primary test". Sign and percentile columns in "Bootstrap stability" are NaN.
  - The replay `sx_coef_identity` check passes vacuously.
  - The behaviour is pinned as intended in a test (`test_a7_valid.py:800`, "estimand summaries unavailable (documented)"), but it is documented only in developer notes (`WS_VAL_NOTES.md:131`).
  - It is absent from the release notes (which list multinomial validation as "unchanged") and from capability C-08 ("IMPLEMENTED … ordinal / multinomial metrics"), and has no in-app note or refusal id. This is BETA1-AUD-05.
- **No unsupported verification claims found.** EVIDENCE.md correctly scopes itself as developer evidence and lists what was not run. Two caveats:
  - EVIDENCE says "each correction red on the alpha.7 code". I confirmed this for 4 nodes only.
  - The A7-P01 timings come from system R 4.6.2, not the packaged R. This is stated.

## 7. Privacy

- **Scanner:** `a6_privacy_scan.py`. It reads zip members recursively (nested zips, python zipfile), checks entry names and contents as UTF-8 and UTF-16LE, and scans the zip comments, `Setup.exe` raw bytes and `SHA256SUMS.txt`.
- **Patterns:** the builder's Windows profile path, user name as a word, computer name, the `DESKTOP-xxxx` pattern, any e-mail address, and the owner's mail local part.
- **Identity values:** taken at run time from `hostname` / `%USERNAME%` into a scratch file, and never printed.
- **Positive control first:** `a6_privacy_poscontrol.out`. The planted profile path, user name, UTF-16 host name in a nested zip, e-mail and DESKTOP pattern were all detected.
- **Release result:** clean (§7a).
- **Limitation:** the Inno Setup payload inside `Setup.exe` is compressed, so the raw-byte scan of the installer does not see inside it. The portable zip contains the same application files.

### 7a. Release scan result (`a6_privacy_release.out`; 6 release files + SHA256SUMS, all nested zips)

| Pattern | Hits | Classification |
|---|---|---|
| Windows profile path of the builder | **0** | clean |
| Builder computer name | **0** (UTF-8 and UTF-16LE) | clean |
| `DESKTOP-xxxx` pattern | 8 in 2 files (portable `PySide6/plugins/platforms/qwindows.dll`, `qdirect2d.dll`) | false positives: freedesktop icon names (`preferences-desktop-…`), matched case-insensitively |
| Owner identifier (mail local part) | 23 in 5 files | **Disclosed public identifiers.** GitHub repository URLs in `README.md` (portable and source), `docs/RELEASE_NOTES_v1.4.0-alpha.2-qa.ata.1.md`, and `packaging/statexplore.iss` (publisher URL). One historical commit-author e-mail quoted in `docs/release-audit-v1.0.0.md` (source zip only). This matches EVIDENCE.md. |
| User first name as a word | 37 in 24 files | 2 own-project files (`LICENSE` copyright holder, `.iss` publisher). The remainder are third-party author or bibliography names in R, Tcl, numpy and scipy files. None is a path or an account. |
| Generic e-mail regex | 6,906 UTF-8 / 1,338 UTF-16 | Dominated by binary noise in `.pyc`/`.dll`. Real addresses are third-party maintainers. The owner's address appears only as above. |
| Zip comments | only the source zip (40 bytes = commit id) | clean |

Conclusion: **no builder profile path, computer name or private e-mail leak** in any released file, including nested zips and the installer's raw bytes. Positive control passed.

## 8. Findings

**BETA1-AUD-01: P2 (CONFIRMED by code path; not executed). Analysis Builder "Compare approaches" can refit project A's result on project B's data and record it in B.**
- **Evidence:** `gui/pages/analysis_builder.py:622-651`. `src = self.current[0]` is captured before `CompareDialog.exec()`. After the dialog, `start_comparison(src, …)` uses `ca.plan(src, self.state.dataset, …)` and captures `project = self.state.project`; `_compared` checks only `project is not self.state.project`. No context or token is captured before the dialog.
- **Scenario:**
  1. With A open, start importing B. The background `run_io` does not disable `compare_btn`.
  2. Open Compare approaches on A's result.
  3. The import finishes inside the dialog's event loop. `_imported` → `set_project(B)` without a prompt if A is unchanged (BETA1-AUD-04).
  4. Click OK. A's analysis specification is planned and fitted on B's data and added to B, with A's result id, title and n as the "original".
  - Whether `ca.plan` refuses depends on variable-name overlap (same schema → no refusal). This is exactly the A/B same-schema case of the directive.
- **Fix (code):** capture `ctx = self.state.context()` before `exec()` and refuse if `not live(state, ctx)` after it. Add a mid-dialog switch test.

**BETA1-AUD-02: P2 (CONFIRMED by code path; not executed). Discovery "New search from this one" (and "Large search" confirmation) appends A's search lineage to B and runs it on B's data.**
- **Evidence:**
  - `gui/pages/discovery.py:1513-1535`: `run, ds` are captured before `QMessageBox.question`. Then `engine.restart_from(run, ds)` is appended to `self.state.project` (now B), and `_launch` uses `self.state.dataset` (B, :1538).
  - Same pattern at the start-search confirmation, `discovery.py:1478-1490`.
- **Scenario:** as in AUD-01, with the import completing while the question box is open. B receives a search whose parent and settings are A's, fitted on B's rows.
- **Fix (code):** re-validate the context after each modal question and abort with a note. Add a test.

**BETA1-AUD-03: P3 (CONFIRMED by code). Validation-panel export re-checks the record only before its dialogs.**
- **Evidence:** `gui/widgets/validation_panel.py:461-480`. Membership is checked before `getExistingDirectory` and the consent question. After them, `get_run()` and `ds` are B's while `self.current` is A's record.
- **Effect:** `bundle_data` verification (`discovery/validate.py:2357`) should refuse the data, giving a results-only export of A's record into a folder chosen in A. There is no B contamination, but the requirement "guard actions independently … re-check" is not met.
- **Fix:** re-check after the dialogs, as Studio and Reports already do.

**BETA1-AUD-04: P2 (CONFIRMED by code). A background import silently replaces the open project when its identity did not change, discarding edits made after the import started.**
- **Evidence:** `gui/main_window.py:419-452`. `_confirm_discard()` runs at `import_path` start. `_imported` re-asks only when `not self.state.context().same_project(ctx)`. Metadata edits bump only the data epoch, so `same_project` stays true.
- **Scenario:**
  1. A is saved and clean.
  2. Start importing a large file.
  3. While it loads, derive variables or run and keep an analysis in A (dirty).
  4. The import completes and A is replaced with no prompt. Unsaved work is lost.
- WS_ISO_NOTES' statement that a background import "now re-asks" holds only when another project was opened meanwhile.
- `test_ext_a7_03_late_import_does_not_silently_replace_another_project` covers only the identity-change case.
- **Fix:** in `_imported`, re-ask whenever `self.state.dirty` became true after the import started, or compare the full context including the data epoch.

**BETA1-AUD-05: P2 (CONFIRMED by code and by the pinned test). Multinomial bootstrap coefficient estimands are silently empty, and this is undisclosed to users.**
- **Evidence:** see §6. Code at `discovery/validate.py:914-929`; caption at `validate.py:2065-2068`; test at `test_a7_valid.py:795-801`; developer note only at `WS_VAL_NOTES.md:131`; release notes §2 (42A-02) and capability register C-08 make no mention.
- **Scenario:** multinomial search → Validate → bootstrap.
  - The user sees an empty estimand table captioned as one row per coefficient, and NaN sign/percentiles.
  - Nothing says this is unsupported.
  - Replay "coefficient identity" reports a pass over zero records.
  - "Missing required behaviour" (a required table is silently empty) fits P2. It could be reclassified to P3 only once it is disclosed and refused explicitly.
- **Fix (either):**
  - Evidence/UI: add a stable refusal note (capability id) to the estimand table for multinomial searches, plus a release-notes and C-08 caveat. Make `sx_coef_identity` report "not applicable" rather than pass.
  - Code: flatten `coef(multinom)` to `class:term` records.

**BETA1-AUD-06: P3 (CONFIRMED by code). Model editor outcome coding can carry across projects.**
- **Evidence:** `gui/model_editor.py:65-91`. `set_dataset` does not clear `_coding`. `teaching._reload` (`teaching.py:167-182`) resets it only when the current editor model is valid.
- **Scenario:**
  1. In A, show a binary model with event "No".
  2. Set the outcome to "— choose —".
  3. Switch to B, which has the same variable name.
  4. Choose that outcome. The draw silently uses event "No" instead of the default.
- **Fix:** clear `_coding` in `set_dataset`.

**BETA1-AUD-07: P2 evidence / coverage gap (directive §6, Policy §4 "a missing required test is a coverage blocker"). Requirement traceability has no tests for REQ-01…REQ-12.**
- **Evidence:** `requirements_traceability_v1.4.0-beta.1.csv` rows REQ-01..12 have empty `positive_tests` / `negative_tests`. `a4_register_closure.out` shows 30 EMPTY cells.
- The tests probably exist (the defect register cites REQ-linked tests), but the trace does not name them.
- **Fix (evidence only):** fill per-REQ positive/negative node ids, generated from the defect/capability registers, and re-run the closure script.

**BETA1-AUD-08: P3 evidence. Warnings and some skips are not classified in the developer evidence.**
- **Evidence:** EVIDENCE.md has no mention of the 31 warnings (§3), including two from product code: `discovery/engine.py:1317-1319` Pandas4Warning and `design/power.py:278` IntegrationWarning.
- The env-gated skip `test_a6_ata.py::test_ext_a5_07_candidate_runtime_red_under_old_rule_green_under_new` has no in-suite pass. The frozen pilot covers the runtime verification, but not the "red under old rule" half.
- The Evidence asset ships only the summary, not the JUnit XMLs.
- **Fix (evidence; optional code for engine.py):** add a warning/skip classification table, run the gated node once with `ATA_CANDIDATE_PORTABLE_DIR` / `ATA_PORTABLE_ZIP` set and record it, attach the JUnit files, and cast dtypes before `fillna` in `engine.py`.

**BETA1-AUD-09: P3 documentation. Stale or inaccurate register text.**
- A7-P01 `regression_tests` keeps the alpha.7 timing text.
- A7-D02 cites a truncated test name (`…_through_power` vs `…_through_power_only`).
- WS_PERF_NOTES:9 says "~11 s" vs release notes 7.77–7.89 s.
- 13 CLOSED rows cite "not individually named"; 6 rows have an empty regression cell (listed in §5).
- **Fix:** evidence only.

### Observations (no finding)

- **O-1:** `pyproject.toml` `pandas>=2.2` is unbounded and the pandas-2 arms of `test_v140a2.py` were not run at beta.1. This matters for source installs only. Either bound the range or re-run them under pandas 2.x.
- **O-2:** the EXT-A7-02 text classifier misreads some hypothetical phrasings (§4, `a3_finder_probe.out`), but no app-emitted message is affected.
- **O-3:** other mid-dialog cases (from the delegated review, spot-checked only):
  - A `ModelDialog` accepted after a switch adds a spec built on A's dataset to B (`comparison.py:106-119`, `validation.py:225`).
  - The treatment-panel "Codes and labels" dialog (`widgets/treatment_panel.py:395-405`) stays open across a switch.
  - The Cancel button in B cancels A's still-running search (disclosed design).
  - These share AUD-01/02's root cause and fix.
- **O-4:** non-teaching pages keep output on a same-project data/metadata change (`isolation.py:33`, `data=False`). This awaits owner decision 5, which must be resolved before EXT-A7-03 closure.

## 9. What I did NOT check

- The full suite was not re-run (RAM constraint). Only 4 targeted nodes ran, on alpha.7 and c311f9b.
- `test_pb_d10.py`, `test_pb_iso.py`, `test_pb_val.py` and `test_pb_perf.py` were not re-run on alpha.7. Their red claims are the developer's.
- Frozen GUI or real-display behaviour; the kit and ATA pilot were not re-run (I read the raw logs only).
- The adapter suite and the reviewer's Q1/Q2 raw data and failures.
- Physical DPI, accessibility, installer/upgrade/rollback/uninstall (deferred to v1.8 by the owner) and clean machine.
- The PYZ bytecode inside the exe vs source; the Inno payload contents.
- The independent R numeric re-derivation of D-10 values, beyond reading the oracles.
- The cumulative alpha.3→alpha.7 code (beyond the register closure). I focused on the beta.1 diff.
- AUD-01..04 were established by code reading. I did not run a reproducing GUI script, because I was not to modify the tree and RAM was limited. A reproduction needs a delayed `run_io` import completion during a modal `exec()`.
