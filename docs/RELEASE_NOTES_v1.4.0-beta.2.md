# StatExplore 1.4.0 (candidate beta.2): release notes (pre-release candidate)

**This is a candidate for independent qualification. It is NOT a stable release, it is NOT accepted, and the version
label does not authorize publication.**

- **Inputs:** the owner's *Consolidated Beta.2 correction and stable qualification directive FINAL Rev1* (45C.2,
  2026-12-09), after the Beta.1 HOLD. Beta.1 (c311f9b) remains on HOLD and unaccepted.
- **One consolidated candidate.** Every correction of this cycle is in one candidate. There are no separate public
  releases per issue.
- **Version label.** The executable reports **`1.4.0`**: window title `StatExplore 1.4.0`, `__version__ = "1.4.0"`.
  The candidate label exists only in the build metadata: `_build.json` `"candidate": "beta.2"`. The exact bytes can
  therefore be promoted unchanged after two successful independent qualification rounds **and** separate explicit owner
  authorization (directive §11). No rebuild is planned to remove a label.
- **Latest stable.** 1.3.6 remains the latest stable download.

Build commit: `8f8621a4db7aad4091d1f35e258663d3a82660b5` (8f8621a). Tag: `v1.4.0-beta.2` (on the build commit; later commits on `dev/beta2` are documentation / tools only). Change
inventory against c311f9b (203 paths: 34 application source, 36 tests, 19 QA adapter, 12 tools / packaging, 1 build
metadata, 101 documentation):
[`final_evidence/change_inventory_c311f9b_8f8621a.csv`](v1.4.0-beta.2/final_evidence/change_inventory_c311f9b_8f8621a.csv).

Status of the corrections. Every correction below is **fixed pending verification**. Nothing is closed by developer
pass counts. Red results on beta.1 come from running the identical new tests against the beta.1 build tree (c311f9b).
The raw outputs are named in the workstream notes in [`docs/v1.4.0-beta.2/`](v1.4.0-beta.2/).

## 1. Application findings BETA1-AUD-01 … 06 (directive §3 and §4)

Shared mechanism. Each request is bound before its modal dialog to:

- the project identity (`AppState.context()`);
- the new `AppState.revision`, which counts every change to the complete project content and every switch;
- the object the request is about.

After every dialog the binding is checked again, immediately before acting. If the check fails, the request is refused
visibly. It is never retargeted to the newly active state and never acted on there. Approved behaviour is kept:
45A-04 isolated old-project completion, 45A-05 immutable historical results, same-project behaviour and explicitly
requested historical exports.

| ID | Provisional impact | What was wrong on beta.1 | Correction | Evidence |
|---|---|---|---|---|
| **BETA1-AUD-01** Analysis Builder "Compare approaches" | potential P1 | When a background import completed inside the Compare dialog, the comparison was fitted in the new project. This happened with the same schema and other values, with A's own file re-imported, and with the same name in another folder. A same-project data change inside the dialog was also fitted. | The context is captured before `CompareDialog.exec()`. `start_comparison` refuses ("was not started") unless the project, the data revision and the source result are unchanged. Completion re-checks the submission. | `tests/test_b2_iso.py` (8 nodes; 4 red on beta.1); kit `B2.aud01.*` |
| **BETA1-AUD-02** Discovery "Large search" / "New search from this one" | potential P1 | A Yes answer after a switch launched A's search (or A's search lineage) in B. | Settings, dataset, parent run and context are bound before the question. They are re-validated before the run is created, appended, marked dirty and launched. The old run stays immutable, and the restart lineage is kept. | `tests/test_b2_iso_discovery.py` (8; 5 red); kit `B2.aud02.*` |
| **BETA1-AUD-03** Validation export after its dialogs | to be determined from reproduction | After a switch, beta.1 raised an unhandled `AttributeError`. It also retargeted the export to the newly shown record, and it wrote the export after a same-project data change. | The record, search, dataset and context are captured before the folder dialog and re-checked after it and after the consent question. The captured record is exported. An unusable destination gives "Nothing was exported", and no partial folder remains. | `tests/test_b2_iso_validation.py` (8; 6 red + 4 teardown errors); kit `B2.aud03.*` |
| **BETA1-AUD-04** Background import replacing the project after intervening edits | potential P1 | The discard answer given when the import started also covered later edits: results, metadata, searches, plot list and models were lost silently. An older import could also overwrite a newer one. | The authorization is the project context plus its revision, taken right after the discard answer. If the project changed, the user is asked again with a new prompt, **"Import finished — unsaved changes"** (Save / Discard / Cancel), or with "Import finished" (Yes / No) when another project was opened. Only the newest import may open; superseded imports are reported on the status bar. Closing the window supersedes pending imports. The recovery copy is deleted only when the import really replaces the project. | `tests/test_b2_iso_import.py` (27; 21 red + 2 errors); kit `B2.aud04.*` |
| **BETA1-AUD-05** Multinomial bootstrap coefficient estimands | P2 (misleading availability) | `coef(multinom)` is a class × term matrix, but the bootstrap read it as a vector. Every draw recorded `n_coef = 0`, the stability cells were NaN, and the replay "verified" coefficient identity over zero records. | See §2. | `tests/test_b2_val.py` (27; 22 red); kit `B2.aud05.*` |
| **BETA1-AUD-06** Model editor stale event / reference category | to be determined from reproduction | A remembered event or reference category was carried into another project, including when the editor held no valid model. A Teaching draw with an explicit event also failed with "object 'sx_lv' not found", or labelled the wrong category. | `ModelEditor.set_dataset(…, keep_coding=…)` clears the coding and model origin on another dataset. In the same project it keeps the coding only while the category exists. Explicit valid coding is never replaced. The Teaching y-axis label names the modelled event; this is a label change only. | `tests/test_b2_iso_coding.py` (13; 10 red); kit `B2.aud06.*` |

### Systemic identity audit (directive §3)

46 paths were reviewed. They are listed with their trigger, captured state, invariant, evidence and disposition in
[`CONTEXT_AUDIT_INVENTORY.md`](v1.4.0-beta.2/CONTEXT_AUDIT_INVENTORY.md) and its `.csv`. Further actual defects of the
same class were corrected:

- **HIGH:**
  - R Console "Import resulting dataset": A's console data replaced the project opened inside the question.
  - Discovery candidate actions (refit, add, send, code): A's candidate was used in B after the historical-view
    question.
- **MEDIUM:**
  - `_confirm_discard`, Save As and Open: an answer given for one state was applied to another. A could be saved
    under B's name.
  - Dataset Explorer filter and derived variable, Measurement Review level and order, and the holdout reservation:
    the change was written into the orphaned A.
  - The Mixed-model reshape: B was reshaped with A's columns.
  - The treat-as-continuous acknowledgement: it was bound to B's coding.
  - The model dialogs of Model Comparison and Validation (O-3): the model was added to another project.
- **LOW:**
  - Discovery table CSV and audit export: B's table or audit was written under the name chosen for A.
  - Studio Copy rows and the versions callback.
  - The mixed preset form.
  - The assistant log.
  - Exports from a result window that was withdrawn inside the save dialog.

Tests: `tests/test_b2_iso_audit.py` (15; 14 red on beta.1, plus 1 positive control). Kit checks `B2.sys.console_import`
and `B2.sys.discovery_candidate`.

## 2. AUD-05: multinomial bootstrap coefficient summaries are UNAVAILABLE (explicit, versioned, disclosed)

- **What it means.** Category-specific bootstrap coefficient summaries of multinomial AMD validations are **not
  produced**. This is a typed status with the stable identifier `amd.validation.estimand.multinomial_coefficients`. It
  is distinct from:
  - a failed draw (`not_fitted`);
  - an empty valid draw (`none`);
  - missing data;
  - a supported estimand.

  No zero ever stands for an estimate, and no per-coefficient table or row is promised.
- **What is kept and verified.** Multinomial validation itself is unchanged and verified: fitting, the declared class
  order and reference, log loss, multiclass Brier, accuracy, per-class metrics, selection frequency and stability,
  partitions, seeds and the real R replay.
- **Where it is disclosed:**
  - in the Validation tab, before the run (a note, and a feasibility warning when bootstrap is ticked);
  - in the results ("Bootstrap coefficient estimands: UNAVAILABLE […]", instead of a per-coefficient table);
  - in the report and the audit export;
  - in the capability registry;
  - in the export manifest (`coefficient_estimands`) and in a new `bootstrap_estimand_status.csv`;
  - in the README and these release notes.
- **Replay.** The replay recomputes the status from the replayed draws and checks the application's declaration
  against it. It reports the estimand as **NOT APPLICABLE**, never as a pass over zero records. A missing or altered
  status, or a mutated supported summary, fails a named check.
- **Versioned contracts.** The validation record schema is 3 and the typed evidence schema is 2. Historical
  (beta.1 and older) records are read with a derived, labelled **historical** status and exported under their own
  schema. They are never rewritten, and their stored scripts are kept.
- **Contrast.** Binary logistic searches still yield real per-coefficient rows.

**Scope.** The clause crosswalk ([`REV4_GOVERNING_EXTRACTS.md`](v1.4.0-beta.2/REV4_GOVERNING_EXTRACTS.md) §1) found
no binding Rev4 clause (C-08, ATA-W02 and the later amendments) that requires category-specific multinomial bootstrap
coefficient summaries. C-08 asks that "unavailable metrics [be] marked unsupported". ATA-W02 applies to summaries the
application produces. A confirmation is requested for the record (OD-B2-01, §7). The ATA verdict vocabulary is
unchanged.

Proposed user wording (README, known limitations): *AMD validation of multinomial searches reports held-out
class-probability metrics and bootstrap selection frequency / stability. Category-specific bootstrap coefficient
summaries are **unavailable** (stated in the Validation tab, the results, the report, the export manifest and the
replay as `amd.validation.estimand.multinomial_coefficients`); no zero or empty table stands for them.*

## 3. Statistical qualification coverage (directive §6)

New executed evidence uses canonical fixtures and independent references (fresh R, own NumPy / enumeration, archived
Permanent Fixtures). It is listed row by row in [`STAT_COVERAGE.csv`](v1.4.0-beta.2/STAT_COVERAGE.csv), with 452 rows:

- 427 COVERED (ran and passed);
- 6 KNOWN_OPEN (D03);
- 19 MEASURED (not counted as coverage);
- 0 failed.

Rows overlap across Rev4 IDs and are not summed. Details are in
[`WS_STAT_NOTES.md`](v1.4.0-beta.2/WS_STAT_NOTES.md).

| Row | Closure |
|---|---|
| C01 one-sample t | nonzero null; near-zero, negative and large effects; one-sided; n = 3 interval and n = 2 refusal; fresh-R `effectsize` and noncentral-t inversion; typed record = table; invalid inputs |
| C24 / G08 / A-02 Fisher | r×c exact p checked against full enumeration and fresh R; zero margins; `fisher_mc` B = 100,000 replay with the same seed (exact equality); seed change; simulation and exact inference kept apart; archived PF022. **Defect B2-STAT-D01.** |
| A-02 / C23 / C27 | Pearson, Yates, r×c, Cramér V and phi; RD / OR / RR / conditional OR with orientation reversals and zero cells; **typed records** through read-only versioned adapters (`assoc_table`, `assoc_2x2`, status `retained_legacy`). No storage migration and no table change. |
| C42 multinomial | tightly converged fresh-R MLE, SE and interval; adverse cases: singular information, sparse category, separation, two categories. **Finding B2-STAT-D03** (owner decision, §7). |
| C47 mediation | bootstrap percentile CI and SD from matched draws, with and without a covariate; sample identity under missingness; seeded replay; invalid roles. **Defect B2-STAT-D02.** |
| C55 / C-06 survey | archived PF036 Rao–Scott; own second-order Rao–Scott F / df / p (r×c and sparse); native `svychisq`, including domains; weighted rank; lonely PSU; mis-declarations |
| G19 / C-06 FPC | archived PF019 `fpc.mean.1` / `.2` (counts, fractions, categorical-coded column); own FPC variance, design df and CI; domain, proportion and lonely PSU + FPC; invalid FPC. **Defect B2-STAT-D04.** |
| statsmodels warnings in beta.1 oracles | all six re-checked against tight fresh-R references; every assertion remains valid |
| M-01 (pandas future warnings) | recorded only; no dependency change |
| G21 power | analytic designs only (P01–P12, P12 whole-cluster approximation, 1 + (m − 1)ICC) are preserved. Full model-refitting power is outside the v1.4 scope (Rev4 extracts §3). |

Production defects found and corrected:

- **B2-STAT-D01:** on a 2×2 table, the Monte Carlo Fisher option was labelled "Monte Carlo p", but R never simulates a
  2×2 table, so the p is exact. It is now labelled exact.
- **B2-STAT-D02:** mediation bootstrap draws in which a·b is not estimable were dropped silently. The SE was blank, the
  CI used fewer draws, and the status was OK. Valid and failed draws are now counted: new Summary columns
  `boot_requested / boot_valid / boot_failed`, the note says "N valid of B (k failed)", and the status is a warning.
- **B2-STAT-D04:** every FPC design on the Survey page failed with an R error when the FPC or weight column was
  categorical-coded. An FPC that varied within a stratum was used silently. Numeric codes are now restored, and an
  invalid FPC is refused before R runs (`survey.design.fpc_invalid`).

## 4. Historical regression and requirements reconciliation (directive §7)

Individual dispositions are in [`historical_dispositions.csv`](v1.4.0-beta.2/historical_dispositions.csv) (216
rows, fully quoted). They cover:

- the section 7 IDs: AUD2-09, AUD3-07, AUD3-06, AUD4A-07, AUD4B-12(a–c), AUD4B-14, AUD5-07, AUD6-04, AUD23-03 and
  AUD23-05;
- the 16 register rows that had no named tests;
- the partial historical references;
- REQ-01 … REQ-12, with exact positive and negative node ids (BETA1-AUD-07);
- the stale texts of BETA1-AUD-09.

25 historical surviving mutants were re-anchored on the current source, and all were killed. Details are in
[`WS_HIST_NOTES.md`](v1.4.0-beta.2/WS_HIST_NOTES.md). The defects found (P3) are:

- **B2-HIST-D01:** the stale-temp cleaning stopped at the first entry it could not remove. Each entry is now judged on
  its own, and the age and name scope are unchanged.
- **B2-HIST-D02:** the registry did not declare the zero-count refusal that C44 (NB2) and C45 (quasi-Poisson)
  perform. C45 also lacked "log link only". Both are now declared.
- **B2-HIST-D03:** the AUD2-09 correction never took effect. The registry reported `prediction: False` for every
  analysis, and an existing contract test pinned this defect. `prediction` is now derived from the builders that
  produce a prediction table, and the registry refuses a declaration that the builder lacks. This is a metadata change
  only: no table, number or contract changed.

## 4a. Internal audit and re-audit of the corrective change

A fresh-context internal audit of c311f9b..ee01adb ([`audit/BETA2_INTERNAL_AUDIT_REPORT.md`](v1.4.0-beta.2/audit/BETA2_INTERNAL_AUDIT_REPORT.md),
verdict GO-with-fixes) and a re-audit of its corrections ([`audit/BETA2_REAUDIT_REPORT.md`](v1.4.0-beta.2/audit/BETA2_REAUDIT_REPORT.md),
GO-with-fixes) found the items below. Each correction has a red / green test in `tests/test_b2_fix.py` (39 nodes);
details in [`WS_FIX_NOTES.md`](v1.4.0-beta.2/WS_FIX_NOTES.md).

| ID | Severity | Finding | Correction |
|---|---|---|---|
| BETA2-AUD-01 | P2 | The Screening survey route lacked the D04 numeric-code restoration. | One producer of the design R code for Survey and Screening. |
| BETA2-AUD-02 | P2 | An FPC declared with replicate weights was silently not applied. | Refused (`survey.design.fpc_replicate`); wording of historical records corrected. |
| BETA2-AUD-03 | P2 | Fresh typed Fisher MC 2 × 2 records carried a false "earlier version" note. | Exact label classification; unknown labels refused. |
| BETA2-AUD-04 | P2 | The configured ATA suite could report a full pass without frozen evidence. | Qualification mode `ATA_REQUIRE_FROZEN=1`; source-only runs labelled non-qualifying. |
| BETA2-AUD-05 | P3 | The JUnit reconciler accepted some inconsistent inputs. | Stricter checks. Residual: declared subtest counts of an archived non-verbose run stay a declaration. |
| BETA2-AUD-06 | P3 | The runner's exit code ignored the 3.13 and collect-only results. | Combined exit code. |
| BETA2-AUD-07 | P3 | Kit case B2 only logged unexpected dialogs and slot exceptions. | They now fail the window's checks (ids and contract unchanged). |
| BETA2-AUD-08 | P3 | AUD-05 strictness gaps (planted files, record schema, export pre-check). | Replay, reader and export made strict. |
| BETA2-AUD-09 | P3 | FPC over-refusal. | Checked on the design rows, relative tolerance 1e-12 (representation noise only). |
| BETA2-AUD-10 | P3 | Discard deleted the recovery copy before the action completed. | Cleared only after the project was really replaced or the window closed. |
| BETA2-AUD-11 | P3 / owner | Version label 1.4.0 with the candidate label only in build metadata. | No change: owner decision 2026-12-09. |
| BETA2-RA-01 | P2 | Regression of AUD-03: valid Fisher MC seeds rendered by R as `1e+05` were refused. | R's exact seed rendering accepted. |
| BETA2-RA-02 | P3 | A noise-level FPC still produced survey's warning. | One FPC per stratum in that case only. |
| BETA2-RA-03 | P3 | Test gap for clearing the recovery copy after a successful recover. | Tests added (code was correct). |
| BETA2-RA-04 | P3 | One interpreter listed twice satisfied "two interpreters". | Distinct paths and versions required. |
| B2-INT-01 / -02 | tests | Typed-kind corpus and layout-fingerprint test lacked the new association kinds. | Genuine fixture; test lists the five kinds. |

## 5. ATA adapter and evidence integrity (directive §5)

Adapter **0.9.0**, contract **ATA-CONTRACT-1.8.0 unchanged** (39 contract / refusal cases, 32 A3 routes, 55 anchors,
run-manifest fields preserved). Details: [`WS_ATA_NOTES.md`](v1.4.0-beta.2/WS_ATA_NOTES.md).

- **BETA1-ATA-01** (cross-interpreter float summation in the ATA-214 contrast SE). `_contrast_se` now uses the existing
  ATA-ARITH-1 convention `pf034c._seqsum` (explicit left-to-right double summation, identical on every interpreter).
  Contract, reference values and tolerances are unchanged, and no 45A-06 waiver of ATA-ARITH-1 is claimed. An
  independent exact-rational recomputation agrees; both beta.1 archives replay CONSISTENT under 3.11 and 3.13.
  Mutated-SE, identity and manifest controls are added.
- **BETA1-ATA-02** (four failed tests). The case inventories and GUI dispatch now cover x17 / x18. Each adverse mutation
  reaches its intended safeguard and asserts its named reason (contract identity, manifest shape, plan check,
  missing process records), with positive controls.
- **Interruption archives.** Both contracts are now genuine runs, never relabelled:
  - historical 0.6.0 source-pilot contract (`ATA_KILLED_SOURCE_ZIP`): a real run of the pinned 0.6.0 controller,
    SHA-256 `447a4cc0…`, pinned in `review.LEGACY_ARCHIVES`;
  - current 0.9.0 contract (`ATA_CURRENT_KILLED`): the frozen SR04 killed run of the final build (`--timeout 3`),
    `ATA_Pilot_20261209_075556_cc4effdc.zip`, SHA-256
    `2ccba557be90e959a767c991abb559060b4c49d6b0d317b30e0d919b83a95496`; every non-pass is a controller kill, never
    all-pass. (An earlier source-candidate killed run, `c9cb2aab…`, was used during development.)
- **Frozen pilots of the final build** (real display, mode `FROZEN_QA_PILOT_UNACCEPTED_HOST`, runtime
  `CANDIDATE_INVENTORY_1.4.0-alpha.7`, 8,844 files verified):
  - normal pilot `ATA_Pilot_20261209_075123_ef56ccd9.zip`, SHA-256
    `cd978c6e9dd67dbf073d0cc18faff05e912bae87b211031925be52ba7ac8177c`: 37 CONTRACT_PASS + 2 REFUSAL_PASS, neutral
    TEMP, privacy clean;
  - candidate-source pilot `ATA_Pilot_20261209_062900_942ceae9.zip`, SHA-256
    `1ed1f4b2667264af0e67f00df79ea45e1c133cf1cf17ee833295b30dc7291a1c`: 37 + 2, 32 GUI_PASS.
  - A first frozen round (normal archive `1c6bd9c0`, same results) is **kept private**: its GUI results embed the
    user's `%TEMP%` path, because the pilot helper did not yet set a neutral TEMP. The published round is the second
    one above; the helper was corrected (commit 146cca9, tools only).
- **Configured suite.** Developer run on the source candidate (non-qualifying, source-only): 394 collected, 394
  passed, 0 failed, 0 skipped, 15 subtests; all 378 beta.1 nodes retained. The qualification run against the frozen
  candidate (`ATA_REQUIRE_FROZEN=1`): **395 testcases, 395 passed, 0 failed, 0 errors, 0 skipped, 15 subtests passed**;
  JUnit header 410 = 395 + 15; reconciliation **ACCOUNTED (QUALIFICATION RUN)**; runner exit 0. Reviewer runtimes:
  CPython 3.11.1, CPython 3.13.9 (direct unittest: 115 OK) and the frozen `ATA_Controller.exe` (controller digest
  `bba787b8…`). All 378 beta.1 nodes retained; 62 / 62 `test_nc*` nodes passed. Publishable outputs:
  [`final_evidence/ata/`](v1.4.0-beta.2/final_evidence/ata/) (the JUnit XML, console and environment listing hold
  the host name / profile path and stay private).
- **JUnit 393 vs 378.** pytest counts every passing `subTest` in the suite header but writes one `<testcase>` per
  node. The beta.1 run executed two subTest nodes (11 + 4 subtests) = 15 = 393 − 378. This was shown by inspection,
  a synthetic reproduction and a controlled re-run of the two beta.1 nodes. The original XML is preserved unchanged.
  The new validator `tools/ata_junit_reconcile.py` reconciles roster, totals, outcomes, subtests, collection,
  console, reruns and skips (tightened after BETA2-AUD-05).
- **Register rows.** QUAL-03 and EXT-A5-07 are mapped to BETA1-ATA-01 / -02 and the 0.9.0 nodes; ATA-0.6.0 and
  ATA-0.8.0 replay as legacy; the new capability row ATA-0.9.0 is in the capability register.

## 6. Acceptance kit, performance and build evidence

- **Acceptance kit `SX-ACC-1.4.0b2-1`: 307 checks and 12 measurements.** These are the 276 checks and 12 measurements
  of `SX-ACC-1.4.0b1-1`, unchanged (the earlier contract digests are asserted), plus the new case **B2** (31 checks).
  - Case B2 replays the BETA1-AUD race findings inside the frozen program with deterministic barriers in the real
    modal dialogs. It also checks AUD-05, D01, D02, D04 and HIST-D01.
  - From source, B2 passes 31 / 31. On the beta.1 tree it fails 24 / 31: the 7 that pass are positive controls (see
    [`WS_KIT_NOTES.md`](v1.4.0-beta.2/WS_KIT_NOTES.md)).
  - Frozen portable run (8f8621a, exe SHA-256 `dd8f909e…`): **Overall PASS, 307 / 307** (B2 31 / 31), 12
    measurements; results ZIP SHA-256 `2150edd78da2f0f6258b4f08c4bf69ba40574bfa5122cced63d861bd7dbe5b1f`.
- **Manual acceptance plan.**
  [`manual_acceptance_v1.4.0.md`](v1.4.0-beta.2/manual_acceptance_v1.4.0.md) lists only the physical portable steps
  still needed. Predecessor evidence, automated GUI evidence and physical steps are kept apart.
- **Pinned A4 performance (42A-05, no automatic exception).**
  - Frozen harness `tools/sx_bench_frozen.py` (SX-BENCH-FROZEN 1.0.0), described in
    [`PERF_PLAN.md`](v1.4.0-beta.2/PERF_PLAN.md) and [`WS_PERF_NOTES.md`](v1.4.0-beta.2/WS_PERF_NOTES.md). It has three
    labelled tiers: frozen exe, frozen-exe kit, and frozen bytecode.
  - Matched beta.1 vs beta.2 sessions on the same machine: `matched_20261209_071456` (3 repetitions, tiers E + B + K,
    100,000-row A4 workloads) and `matched_20261209_074337` (10 interleaved repetitions, tier K case 60).
    **Every run is labelled LOADED** (other processes were running on the shared machine), so these are **not
    idle-machine acceptance evidence**.
  - All numerical and identity results are **IDENTICAL** between beta.1 and beta.2, including the base-R oracle
    (Pearson, Welch t, one-way and Welch ANOVA), the packaged replays and the project reopen.
  - One flag: `K.60.cancel_latency_s` (3 repetitions: median 0.75 s beta.1 vs 1.15 s beta.2). Investigation with 10
    interleaved repetitions: both artifacts show the same two modes (about 0.76 s and about 1.13 s, depending on
    whether the cancel lands during a fit); beta.1 was in the slow mode 3 / 10 times, beta.2 6 / 10 (Fisher exact
    p ≈ 0.37). The discovery engine and the R worker code are unchanged between c311f9b and 8f8621a. Disposition:
    investigated, no code regression found; **not an approved exception** (42A-05); the reviewer should remeasure on
    an idle machine.
  - Comparison reports: [`final_evidence/perf/`](v1.4.0-beta.2/final_evidence/perf/).
  - The alpha.3 unpinned timing (AUD23-05) is context only. AUD23-05 stays **open** until an idle-machine pinned
    measurement exists.
- **Build and runtime.** `_build.json`: version 1.4.0, candidate beta.2, clean, source digest
  `35799f08a66c883f68e6bde6d7d2e4fe9a98f19ac22eef46c2e40555102720d0`. Runtime inventory equals the pin `622b2490…`
  (8,844 files, 157 packages; rule `CANDIDATE_INVENTORY_1.4.0-alpha.7` unchanged).
- **Final-commit suites.** Full source suite at 8f8621a: **3,889 unique nodes: 3,646 passed, 242 declared skips,
  1 xfailed (the strict B2-STAT-D03 pin), 0 failed** (per-node outcomes: `evidence_inputs/suite_nodes_8f8621a.csv`). Configured ATA:
  395 / 395 (above). Frozen `StatExplore.exe --selftest --full`: **OK** (133 export files, longest path 191, limit 259).
  Build-time privacy check: 10,555 files and their compressed contents, no builder identity; the published evidence
  derivatives were scanned again (see [`EVIDENCE.md`](v1.4.0-beta.2/EVIDENCE.md)).

## 7. Open owner decisions (each needs an explicit answer; none is assumed)

1. **OD-B2-01: confirmation of the multinomial scope boundary (not a waiver).**
   - Clauses: ATA-W02 (Acceptance_Test_Plan L22) and C-08 (master L126; Milestone C L29).
   - No conflict was found.
   - Options:
     - **A (recommended):** confirm that ATA-W02 applies to the summaries the application produces. The summaries stay
       typed UNAVAILABLE, with disclosure and non-vacuous replay.
     - **B:** implement class × term estimands in v1.4. This is a major statistical expansion.
     - **C:** refuse multinomial bootstrap. Not recommended: it would remove verified stability and conflict with 42A-02.
2. **B2-STAT-D03: multinomial fit reported as converged but not at the MLE.**
   - `nnet::multinom` stops on `reltol = 1e-8` and reports `converged = TRUE`. When predictor scale ratios are about
     10⁴ or more, the coefficients are not the maximum-likelihood estimate: up to about 0.9 SE, and about 20 % relative
     error, away from it. Canonical fixtures and ordinary scales are within the approved PF024 tolerance.
   - Options:
     - **A:** keep the settings and disclose the limitation (rescale predictors). Optionally add a stationarity
       diagnostic, which needs an approved threshold.
     - **B:** use a tighter `reltol = 1e-12`. This moves ordinary fits by about 1e-3 SE or less. The other nnet call
       sites and fingerprint pins need a decision.
     - **C:** centre and scale before the fit, then back-transform. This is the most code.
   - Pinned by a strict xfail test until decided. Details: `WS_STAT_NOTES.md`.
3. **C23 standardized residuals.** Milestone A L77 lists standardized residuals among the C23 outputs, but `assoc_table`
   has never reported them. Options: approve the addition, as a new column or table, or record it as a deferred
   limitation. Under corrective scope 42A-06 it was not implemented.
4. **B2-VAL-O01: fit budget exhausted inside a bootstrap draw (P3 residual; fail-closed).**
   - If the fit cap is reached during a draw's selection, the whole validation is FAILED ("the selection did not run on
     exactly the drawn rows") instead of PARTIAL with a budget-stopped draw.
   - The same happens on beta.1. It is never a false pass.
   - Owner decision: accept it as a residual P3, or require a correction.
5. **Missing primary records.** The original owner wording of 45A-03, 44C–44F and 45A-07 was not in the supplied
   material. These decisions are quoted only through the Beta.2 directive and secondary documents (Rev4 extracts §0 and
   §5). Please attach the primary record.
6. **AUD23-03 reviewer controls.** The reviewer's 11 controls (`AUD23_03_controls.json`, `Verify_AUD23_03.py`) were not
   supplied to the developer. Equivalent controls were re-created, and the docstring now states the true red set. The
   reviewer should re-run its own controls on this candidate.
7. **BETA2-AUD-05 residual (P4).** Declared subtest counts of an archived non-verbose run cannot be checked against a
   console that does not print subtests; they remain an explicit declaration with stated evidence.
8. **Idle-machine A4 remeasurement.** All matched benchmark runs were LOADED (§6). Remeasure on an idle machine; the
   cancel-latency flag is not an approved exception.

## 8. Known limitations

- **Multinomial AMD validation.** The validation reports held-out class-probability metrics and bootstrap selection
  frequency / stability. Category-specific bootstrap coefficient summaries are **unavailable**
  (`amd.validation.estimand.multinomial_coefficients`). This is stated before the run, in the results, the report, the
  export manifest and the replay. No zero or empty table stands for them. Historical beta.1 exports keep their stored
  script, which is labelled historical in the export.
- **Power.** There is no full model-refitting or simulation-based power. Research Design is analytic: P01–P12, with the
  clustered design approximated with whole clusters and 1 + (m − 1)ICC.
- **Multinomial fits** with predictors on very different scales (ratio about 10⁴ or more) can be reported as
  converged while not at the MLE. Rescale such predictors. See owner decision 2.
- **Installer.** The installer is **not qualified and not published**. It is kept privately (45A-07): stable
  distribution is Windows x64 portable-only, and installed operation is not claimed.
- **Deferred to v1.8 by the owner** (DEFERRED — OWNER APPROVED, not PASS): display scaling 100 / 125 / 150 % and
  1536 × 864 (44C), accessibility / screen reader (44D), offline installer / upgrade (44E), rollback / uninstall (44F).
  Clean-machine / VM qualification is also deferred.
- **Developer GUI evidence** is offscreen Qt with real widgets, signals and modal loops. Physical-display evidence comes
  from the manual plan and the independent rounds. There is no independent network monitor; offline use is the owner's
  attestation.
- **New prompts.** An import that finishes after the open project changed now asks again ("Import finished — unsaved
  changes", or "Import finished"). A superseded import is reported on the status bar.
- **Running work after a switch.** A Discovery search or validation started in the previous project still runs to its
  end for that project's in-memory record (45A-04). The Discovery Cancel button in the new project cancels that search.
- **Still in force from beta.1:**
  - the prediction refusals (`PRED-NO-ROWS` above 20,000 analysed rows, `PRED-BUDGET`, `PRED-MIXED-MARGINAL` and the
    others);
  - results fitted before 1.4.0-alpha.7 have no stored basis;
  - the 42A-02 AMD validation deferral (GLMM, CLMM, mmrm and survey designs);
  - reproduction bundles exported by alpha.7 or earlier are slow when run directly with `Rscript` (use `source()`);
  - typed records of schema 0.9 and older verify only on Windows x64;
  - Save Project As has no keyboard shortcut while the Studio is shown.

## 9. Evidence locations

| What | Where |
|---|---|
| Workstream notes (per-ID changes, tests, red / green raw-output names) | `docs/v1.4.0-beta.2/WS_ISO_NOTES.md`, `WS_VAL_NOTES.md`, `WS_STAT_NOTES.md`, `WS_HIST_NOTES.md`, `WS_KIT_NOTES.md`, `WS_PERF_NOTES.md`, `WS_ATA_NOTES.md`, `WS_FIX_NOTES.md` |
| Systemic audit | `CONTEXT_AUDIT_INVENTORY.md` / `.csv` |
| Statistical coverage | `STAT_COVERAGE.csv` (generator `make_stat_coverage.py`) |
| Historical dispositions | `historical_dispositions.csv`, `hist_materials/` |
| Rev4 governing extracts (C-08 / ATA-W02, C23 / C27, G21, G0–G6 / ATA-G0–G6, G15 / G18, deferrals) | `REV4_GOVERNING_EXTRACTS.md` |
| Performance plan and results | `PERF_PLAN.md`, `final_evidence/perf/` (comparison reports of both matched sessions) |
| Internal audit and re-audit (BETA2-AUD-01..11, BETA2-RA-01..04) | `audit/BETA2_INTERNAL_AUDIT_REPORT.md`, `audit/BETA2_REAUDIT_REPORT.md` |
| Registers (generator `make_registers.py`) | `defect_register_v1.4.0-beta.2.csv` (310 rows), `capability_register_v1.4.0-beta.2.csv` (49), `requirements_traceability_v1.4.0-beta.2.csv` (32) |
| Rev4 crosswalks (82 C/P/X, 40 groups, 40 decisions, 27 gaps, 29 NC/ATA-W) | `rev4/*.csv` |
| Final-commit suite and frozen kit outcomes | `evidence_inputs/suite_nodes_8f8621a.csv`, `evidence_inputs/kit_results_8f8621a.csv` |
| Build, privacy scan and evidence index | `EVIDENCE.md`, `final_evidence/` (derivatives only, with `SHA256SUMS.txt`) |
| Predecessor evidence (unchanged) | `docs/v1.4.0-beta.1/`, including `final_evidence/` |

## 10. Release assets (pre-release only)

| Asset | SHA-256 |
|---|---|
| `StatExplore-1.4.0-portable.zip` (the artifact under qualification) | `7d5ee9c00243483e853217a17828e4d00a6e2a3da632d6de7550d707ff4b738d` |
| `StatExplore-1.4.0-Acceptance-Kit.zip` (`SX-ACC-1.4.0b2-1`) | `5d6cedd24767bc93810e471b1578d5940aa17a87bb63eac12be568b8074b08d1` |
| `StatExplore-1.4.0-ATA-Pilot-Kit.zip` (ATA pilot kit / controller) | `dff724c94053ce30f286921b977c91a6bbb355bd5496d1715ab3deda7e6020e2` |
| `StatExplore-1.4.0-Evidence.zip` (developer evidence, sanitized) | `bb4402ddea3b7e9cb4fe4e9edfb2c4635c77f3b2fba6bf353226bbb4ef45a8c2` |
| `statexplore-1.4.0-source.zip` (source of the build commit) | `02a6558dfc614feefa61bc6515504f75a9daa2aa10b40328cbb9bec45edb4895` |
| `SHA256SUMS.txt` | `80d00e9fb40128193d90b0f8ec62f2a7876320bdff079df02b149925437cbfe3` |

`StatExplore.exe` inside the portable: `dd8f909eccbc28af4232c6c709604a7ecd15e5d2e7f1881064700512744e52bd`.

The **installer is retained privately and is NOT published** (`StatExplore-1.4.0-Setup.exe`, SHA-256
`afe86d67e5e12c271baf84fe1b390104e21c7a1679d7ee1f37dfb92fcc644604`). It is not authorized for stable use and not
qualified (45A-07). Beta.1 release files and the predecessor evidence are unchanged.

## 11. Recommendation

**Developer recommendation: GO for independent qualification.** There is no known open P0–P2: the P2 findings of the
internal audit and the re-audit are all corrected with red / green tests. This recommendation carries the open owner
decisions of §7 and the LOADED benchmark caveat (§6). It is not an acceptance and not a publication authorization.

Still required before stable publication:

- the owner decisions in §7;
- an idle-machine A4 remeasurement (§6; AUD23-05 open);
- two complementary independent rounds (Q1, Q2) on these exact bytes;
- the physical steps of the manual plan;
- separate explicit owner authorization.
