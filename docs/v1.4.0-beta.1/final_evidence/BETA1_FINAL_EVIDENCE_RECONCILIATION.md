# v1.4.0-beta.1 — final evidence reconciliation (response to the Developer Evidence Request)

Date 2026-12-09. Candidate: build commit `c311f9b5bd32128470344320356ce0e248466e3b` (tag `v1.4.0-beta.1`), docs commit
`f576518`. **No build was made, no release byte changed, and nothing was published**: this folder holds documentation
and evidence only, committed on `dev/prebeta` after the candidate. The tag, the pre-release and its assets are
unchanged. Statuses below are developer statements unless marked as the independent internal audit (§9).

## 0. Summary for formal acceptance

| Request item | Answer | Where |
|---|---|---|
| Per-node full-suite JUnit XML, group logs, runner (c311f9b) | Supplied: 8 groups, 3,560 nodes, 3,318 passed, 242 declared skips, 0 failed, 0 errors; 123 / 123 test files collected | §1, `junit/`, `test_nodes_c311f9b.csv` |
| Collection / skip / warning rationale | Supplied: 12 skip reasons, 11 warning sources (31 occurrences), each classified | §1 |
| Final independent internal audit / closure | **None existed for beta.1** (last: AUD23 at alpha.3). Run now on the exact candidate: verdict **HOLD**, 5 × P2, 4 × P3; integrity, raw evidence and privacy clean | §9, `audit/` |
| Adapter suite incl. NC01–22 | Supplied: configured run 366 passed / 6 failed / 6 skipped; all 62 NC nodes passed; the 6 failures are QA-tool defects (BETA1-ATA-01 / -02), not application defects | §3, `adapter/` |
| Requirements coverage crosswalk | Supplied: register crosswalk (321 rows) and Rev4 crosswalk (82 C/P/X, 40 groups, 40 decisions, 27 gaps, NC01–22, ATA-W01–07) | §2, §3, `register_crosswalk_c311f9b.csv`, `rev4/` |
| Remaining mandatory uncovered cases | Listed in §4 (no Rev4 row is wholly uncovered; 2 offered configurations with no executed evidence; 8 historical P3 rows closed without a regression test) | §4 |
| alpha.7 label in `inventory.json` | Runtime-rule name of a byte-identical runtime (pin `622b2490`), not the application version | §5 |
| AUD23-05 relabel + pinned comparative performance | Relabelled; pinned / frozen measurements mapped; no pinned A4 analysis-level re-measure exists for beta.1 | §6 |
| AUD23-03 reviewer controls + docstring | Recorded; docstring description corrected in evidence (no code change) | §7 |
| Multinomial bootstrap coefficient estimands | **Not a loss** of prior capability (validation of multinomial searches was refused v1.3.6 – alpha.6); selection frequency / stability and replay retained. **Not explicitly disclosed** in the app, release notes or C-08 at c311f9b — disclosed now in README / register addendum; an in-app note needs a code change | §8 |
| Controlled non-long-path refusal coverage | Covered: 5 unit tests + kit `A6.export.long_path` on the frozen exe whose measured limit is the real non-long-path limit (259); Q1 / Q2 ran the kit | §10 |
| Remaining required physical portable checks | Listed in §10 | §10 |

## 1. Final-commit full suite (c311f9b)

Run from the pinned tree `E:\sx_pb_full2` (HEAD = c311f9b, clean; the independent audit found it byte-identical to a
fresh `git archive c311f9b`), Windows Python 3.11.1 / pandas 3.1.1, real R 4.6.2 with the locked library, offscreen Qt,
one pytest process per group (`junit/full2.bat`, file list regenerated from the pinned tree).

| Group | Nodes | Passed | Skipped | Warnings | Wall |
|---|---:|---:|---:|---:|---:|
| g1 | 826 | 826 | 0 | 4 | 336 s |
| g2 | 375 | 375 | 0 | 4 | 267 s |
| g3 | 284 | 283 | 1 | 0 | 359 s |
| g4 | 451 | 450 | 1 | 2 | 389 s |
| g5 | 575 | 341 | 234 | 5 | 238 s |
| g6 | 237 | 237 | 0 | 11 | 360 s |
| g7 | 172 | 172 | 0 | 0 | 129 s |
| g8 | 640 | 634 | 6 | 5 | 389 s |
| **Total** | **3,560** | **3,318** | **242** | **31** | |

Published copies: `junit/full2_g1..8.xml` / `.txt` and `junit/full2.bat`. The only edits are the redaction of the
JUnit `hostname` attribute (build machine name) and of the Windows profile name in paths (owner privacy decision,
redact going forward). `JUNIT_MANIFEST.csv` gives the SHA-256 of every raw file and published copy; the generator
(`make_final_evidence.py`) refuses a copy that is not valid XML or whose parsed content differs anywhere except in
those values (the AUD23-01 failure mode). Raw originals stay in `E:\sx_pb_work\logs`.

**Collection.** `collection_c311f9b.csv`: all 123 `tests/test_*.py` files at c311f9b are in the runner exactly once,
every file produced nodes, and no node comes from outside that list. The ATA adapter suite (`qa/ata_adapter/tests`) is
a separate unittest suite: §3.

**Skips (242, `skips_c311f9b.csv`), all declared, none hides a mandatory check:**

| Reason | Count | Rationale |
|---|---:|---|
| `pandas >= 3: copy-on-write is always on` (`test_v140a2.py`) | 164 | pandas-2-only arms of the AUD140A1-01 frame-edit guard; the build ships pandas 3.1.1, where the CoW-off configuration cannot exist |
| `<op> does not change a writeable frame here (no-op control)` (`test_v140a2.py`) | 70 | the same matrix: operations that cannot mutate a frame under CoW; the mutating arms ran and passed |
| `mu exists only for the one-sample test` (`test_w1_01_contracts.py`) | 6 | vacuous parametrizations (perturbing `mu` of a test that has no `mu`) |
| `ATA_CANDIDATE_PORTABLE_DIR / ATA_PORTABLE_ZIP not set` (`test_a6_ata.py::test_ext_a5_07_candidate_runtime_red_under_old_rule_green_under_new`) | 1 | needs the frozen portable; the same rule is executed by the frozen ATA pilot (`--candidate-runtime`, PASS) and by the adapter run with the env (§3) |
| `screenshots only when STATEXPLORE_SHOTS is set` (`test_v132_gui.py::test_cd12_screenshots`) | 1 | evidence screenshots, not a functional test |

O-1 of the audit stands: pandas 2.x is not a supported runtime of this build (the pandas-2 arms were last run on
alpha.2); the frozen build pins pandas 3.1.1.

**Warnings (31, `warnings_c311f9b.csv`):**

| Source | Occ. | Node(s) | Classification |
|---|---:|---|---|
| statsmodels `ConvergenceWarning` / `FutureWarning` (model.py:1189, discrete_model.py:268, optimizer.py:634) | 6 | ordinal / NB2 / Gamma reference refits in `test_a7_valid`, `test_a5_screen`, `test_alpha3_audit2_3` | test-side oracles only (`src/` does not import statsmodels); the assertions compare the app's R values with these references and passed |
| SciPy `RuntimeWarning` precision loss (`_axis_nan_policy.py:592`) | 1 | `test_w1_02_ttests::test_welch_with_one_constant_group_is_estimable` | the SciPy reference on a deliberately constant group (the case under test) |
| `Pandas4Warning` in test code (`test_v136.py:1016/1040`, `test_v140a1.py:453`) | 3 | tamper tests | `inplace=` in the tests' own tamper lambdas |
| `Pandas4Warning` in `src/statexplore/discovery/engine.py:1317-1319` | 20 | `test_pb_val` 42A-02 GUI, `test_v13::test_P1_04…`, `test_v134::test_48d…` | **product code**: `fillna(False)` / `fillna("")` on an all-missing float column; correct under the pinned pandas 3.1.1 (NaN → False / ""), a forward-compatibility item for a future pandas (would raise). No behaviour change in this candidate; recorded as maintenance item M-01 (§11) |
| SciPy `IntegrationWarning` in `src/statexplore/design/power.py:278` | 1 | `test_a7_acceptance::test_acceptance_case_a7_red_controls_fail_their_own_checks` | raised only inside the **red control**, which replaces `power()` by the unchecked alpha.6 kernel and feeds it the adverse inputs; the shipped checked path refuses those inputs before quadrature (`A7.power.invalid_inputs`, `A7.power.reference_values` PASS on the frozen build) |

## 2. Register crosswalk (`register_crosswalk_c311f9b.csv`, generator `make_register_crosswalk.py`)

Every test reference of the three beta.1 registers is resolved to executed nodes of §1 (or of the adapter suite, §3),
with outcomes. The only failed nodes linked are the 6 adapter-suite failures of §3 (rows QUAL-03, EXT-A5-07 and the
ATA-0.6.0 / ATA-0.8.0 capability rows cite the adapter suite as a whole); no full-suite node failed.

| Register | Rows | Resolved as written | Resolved with recovered / supplied references | Document / decision / no-test items |
|---|---:|---:|---:|---:|
| Defect (257) | 257 | 232 (incl. adapter references) | 12 (`historical_rows.csv`) | 13 document / decision / no-test items (§4.3) |
| Requirements traceability (22) | 22 | 19 (REQ-01..12 carried from the alpha.7 traceability, which named their tests) | — | 3 (42A-04/05/06: documents) |
| Capability (42) | 42 | 33 (incl. adapter references) | 9 (supplied, `SUPPLIED` in the generator) | — |

Evidence corrections (text only): `A7-D02` cites `test_ext_a3_07_null_effect_stays_computable_through_power`; the node
is `…through_power_only` (passed). REQ-01..12 in the beta.1 traceability had empty test cells (audit BETA1-AUD-07);
their tests are the alpha.7 traceability's, unchanged at c311f9b, all executed and passed.

**Historical rows that cited no named test** (`historical_rows.csv`, each checked by reading the test body at
c311f9b): HIGH — W1-AUD-14 (C02 only), AUD2-10, AUD3-06, AUD4B-12 (a), AUD4B-15, AUD23-01, AUD23-02, AUD23-04, A4-L01;
MEDIUM — AUD3-05, AUD4B-03, AUD4B-12 (c); **NONE** — AUD2-09, AUD3-07, AUD4A-07, AUD4B-12 (b), AUD4B-14, AUD5-07,
AUD6-04, AUD23-03 (open), AUD23-05 (evidence remark).

## 3. NC01–22, ATA-W01–07 and the adapter suite

The ATA adapter suite (`qa/ata_adapter/tests`, 378 unittest tests, run with pytest for JUnit; `unittest discover`
collects the same 378) was run on the pinned c311f9b tree twice (`adapter/`, `adapter_nodes_c311f9b.csv`,
`adapter/ADAPTER_MANIFEST.csv`):

| Run | Tests | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| no `ATA_*` variables (`adapter_noenv.xml`; = the developer's pb/kit run) | 378 | 173 | 0 | 205 |
| configured (`adapter_env.xml`, `env_final.bat`: fixtures v0.16.0, alpha.2 source / portable, beta.1 candidate portable + source, the 0.8.0 source and frozen beta.1 pilot archives, the frozen ATA_Controller.exe, Python 3.11.1 + 3.13.9, every legacy archive 0.3.3–0.7.0; each identified by SHA-256 / the adapter pins) | 378 | **366** | **6** | 6 |

The 6 skips need an adapter-0.8.0 *killed-worker* archive (`ATA_CURRENT_KILLED`, `ATA_KILLED_SOURCE_ZIP`), which does not
exist; creating one would be new evidence. The configured run is the first developer run with 0.8.0 evidence archives
set: the beta.1 kit notes record only the no-env run and a targeted `test_x18` run.

**Failures (6), not fixed (qualified source; owner decision):**
- **BETA1-ATA-01 (P3, QA tool, new):** `qa/ata_adapter/controller/x18.py:252` (ATA-214 delta-method SE) uses the
  built-in `sum()` on floats; CPython ≥ 3.12 sums floats with compensation, so the recomputed `ATA-214.contrast_se`
  expectations differ in the last digit and the strict review of the **beta.1 frozen pilot archive** is
  `STRICT_REPLAY CONSISTENT` (exit 2) under CPython 3.11.1, the venv and the frozen `ATA_Controller.exe`, but
  `INCONSISTENT` (exit 3) under CPython 3.13.9 (`adapter/diag/rev_*.txt`). This breaks ATA-ARITH-1 (README line 380:
  "the verdict is identical under Python 3.11 and 3.13"; `pf034c._seqsum`). Failing:
  `test_xver.py::CurrentReplay::test_xver02_strict_replay_identical_on_every_runtime`,
  `test_process_records.py::CurrentMutations::test_proc01_original_is_strict_consistent_every_runtime`. The
  application and the case verdicts are unaffected; a reviewer replaying with Python ≥ 3.12 would see ATA-214
  INCONSISTENT. Use the frozen controller or Python 3.11 for replay until corrected.
- **BETA1-ATA-02 (P3, QA tests, new):** four adapter tests were not updated for 0.8.0; each rejection they guard still
  happens, only the expectation is stale: `test_negative_controls.py::EvidenceControls::test_baseline_unmodified`
  (KeyError ATA-210: its case map stops at x16), `test_x16.py::CurrentArchive16::test_gui_cases_pass` (KeyError ATA-210:
  `x16gui.EVALUATORS` ends at ATA-209), `test_xver.py::LegacyReplay::test_xver01_…` (expects the 1.6.0 label, message
  says 0.8.0 / 1.8.0; exit 1 asserted and met), `test_process_records.py::CurrentMutations::test_w0d01_…` (rejected by
  the manifest-shape check before the process-record check; exit 1 met).

**NC01–NC22** (all in `test_negative_controls.py`; 62 `test_nc*` nodes): no env 5 passed / 57 skipped; **configured: 62 /
62 passed** — every control on real returned 0.8.0 evidence. NC14 has no adapter node by design (A2 workflow path):
`tests/test_v136.py::test_partial_bootstrap_chunks_and_budget_inside_a_chunk`, `::test_cancelled_validation_replays_committed_scope…`
(c311f9b, passed) and kit cases 55 / 60 (frozen, PASS). Per-NC node ids and outcomes: `rev4/nc_ata_w_crosswalk.csv`.

**ATA-W01–W07**: covered by the `test_v136.py` / `test_v136_gui.py` workflow nodes of `docs/w0/W0.05_workflow_trace.md`
(all passed at c311f9b) plus kit cases 55–61 on the frozen build (PASS); per anchor: `rev4/nc_ata_w_crosswalk.csv`.
Frozen beta.1 pilot (adapter 0.8.0, ATA-CONTRACT-1.8.0): 37 CONTRACT_PASS, 2 REFUSAL_PASS, 32 GUI_PASS, anchors 55 / 55,
strict review CONSISTENT with the frozen controller.

## 4. Remaining mandatory uncovered cases (only)

From the Rev4 crosswalk (`rev4/`: 82 C/P/X rows 76 COVERED / 6 PARTIAL; 40 acceptance groups 38 / 2; 40 decision rows
38 / 2; 27 inherited gaps 20 / 4 / 3 not in v1.4 scope; NC01–22 + ATA-W01–07 29 / 29 COVERED) and the register crosswalk. Approved deferrals (42A-02; owner
decisions 2, 4, 5; the 2026-12-08 v1.8 deferral of display scaling, accessibility, installation, upgrade, rollback,
uninstall) and refusals by design are cited per row and are not listed here.

4.1 **Offered configurations with no executed evidence**
- **C24 / A-02 / G08 — Fisher exact, Monte Carlo option** (`fisher_mc`, `simulate.p.value = TRUE, B = 1e5`,
  `analysis/builders.py:1629-1634`): no test or kit check runs it; the exact r × c Fisher p is checked only for range,
  not against a reference value.
- **G19 / C-06 — survey designs with FPC** (`SurveyDesign.fpc`): offered; every survey test sets `fpc = None`. PF019
  has an archived FPC reference (`tests/fixtures/a3/PF019_031/expected.csv`, `fpc.mean.1`) that is not executed.

4.2 **Covered only partly (adverse or independent-reference half missing)**
- **C01** one-sample d / g noncentral-t intervals and g: no independent oracle (only d at n = 3).
- **C42** multinomial regression: no adverse control for the declared sparse-category / singular-information refusals
  or non-convergence.
- **C47** mediation: one positive inherited test; bootstrap CI checked for bracketing only; no negative control.
- **C55 / C-06** survey design-adjusted crosstab: Rao-Scott F compared only with R's own `svychisq`; no wrong-PSU /
  wrong-strata control.
- **A-02** C23 / C27: inherited tests only, no typed contract record.
- **X14 / G25** cross-runtime identity of the ATA review: BETA1-ATA-01 (§3); G25 also: the adapter has no A2 workflow /
  A4 offline-performance layer, and no 0.8.0 killed-worker archive exists for the 6 skipped interruption tests.

4.3 **Historical P3 rows closed without a regression test** (closure by audit diff review only): AUD2-09, AUD3-07,
AUD4A-07, AUD4B-12 (b), AUD4B-14, AUD5-07, AUD6-04; and AUD23-03 (still open at c311f9b; §7).

4.4 **New findings** (§3, §9): product BETA1-AUD-01, -02, -04, -05 (P2), -03, -06 (P3); QA tool BETA1-ATA-01, -02 (P3).

4.5 **Owner / reviewer scope by definition:** G27 (independent Windows acceptance: Q1 / Q2), the physical portable steps
of §10, and the G21 reading (full model-refitting power not required by any Rev4 P-row; confirm).

## 5. `inventory.json` and the "1.4.0-alpha.7" label

`inventory.json` in the beta.1 Evidence asset is byte-identical to the committed
`qa/ata_adapter/reference/runtime/Candidate_Runtime_Inventory_1.4.0-alpha.7.json` (SHA-256
`622b2490f1cda22cce9602183562986c0405d0686ba298c1468ebe3fc5cf7720`). Its `candidate` field names the **runtime rule**
(`CANDIDATE_INVENTORY_1.4.0-alpha.7`): the release that first carried this exact R runtime, not the application version
(`controller/runtime.py:38`: "the inventory's "candidate" field names the release that first carried it"). Schema
`sx-ata-runtime-inventory/1` requires the field (`runtime.py:156-158`) and the pin covers it, so relabelling it would
change the pinned SHA. beta.1 changed no R package (`r/packages.lock.json` byte-identical to alpha.7): the beta.1 runtime
**is** the alpha.7 runtime — 8,844 files, 157 packages, R 4.6.2. Adapter 0.8.0 states this rule for beta.1
(`controller/adapter.py:12`), and the frozen pilot ran `--candidate-runtime` against the beta.1 portable and passed.
The application version of the candidate is read from `_build.json` / the window title (`1.4.0-beta.1`).

## 6. AUD23-05 — relabel and current pinned comparative performance

Relabel (evidence only; `docs/v1.4.0-alpha.3/evidence_report_v1.4.0-alpha.3.md:76` is left as published): the column
"alpha.3 now (8a31a62)" reads **"working tree immediately before 6fb288e (src identical to 8a31a62); unpinned — the JSON
`evidence/a4/remeasure_8a31a62/a3/bench140a3_1.4.0-alpha.3.json` records the module path `E:\sx_a3_qual\src` and no
commit or digest"**. Its values (Pearson 0.056 s, one-way ANOVA 2.720 s, Welch ANOVA 0.483 s, Welch t 0.194 s at
100,000 rows) are historical and are not evidence for beta.1.

Current measurements on the **frozen c311f9b portable** (kit `SX-ACC-1.4.0b1-1`, `kit_results_c311f9b.csv`, run
`20261208_180714_144`), with the nearest historical comparison:

| Measure (frozen c311f9b) | beta.1 | Historical comparison (provenance) |
|---|---:|---|
| 54B: 15 lmer fits on 100k rows, 4 workers (`61.search_wall_s`) | 46.2 s | alpha.3 A4 workflow 53.44 s, alpha.2 55.03 s (source tree, same-session A/B; not the same harness) |
| 54B import (`61.load_s`) | 1.68 s | — |
| 54B value digest cold / identity warm | 0.013 s / 1.11 ms | alpha.3 FP fingerprints 100k 2.01 s (different measure: full fingerprint set) |
| Peak app working set, R workers excluded (`61.peak_memory_mb`) | 282.9 MB | alpha.3 599–606 MB **including** Rscript (not comparable) |
| 100k project save (validated) / open (`A3.large_*`) | 0.19 s / 0.02 s | alpha.3 0.190 / 0.024 s |
| Open + save cycle, 2 results | 0.049 s | — |
| R analysis cancellation latency (`A3.cancel_latency_s`) | 0.45 s | — |
| Discovery cancel acknowledgement (`60.cancel_latency_s`) | 1.36 s | alpha.3 53C cancel 2.11–2.21 s (different trigger) |
| A7-P01: 16,000-row bundle direct `Rscript` / `source()` | 2.682 / 2.712 s | alpha.7 direct path minutes (see below) |

Pinned c311f9b full suite: `test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000` 29.4 s
(`junit/full2_g4.xml`; alpha.7 timed out at 1,800 s under load, 1,553 s alone).

**Not pinned** (stated so): the A7-P01 matched benchmark table (alpha.7 2,118 / 1,869 s; beta.1 7.77–7.89 s) was run on
branch `pb/perf` bundles with system R 4.6.2, not on the frozen build. **No pinned re-measure of the A4 analysis-level
benchmark (`tools/sx_bench140a3.py`) exists for beta.1**; performance was moved to the independent environment
(2026-12-03). It can be run on the frozen candidate without any rebuild if the reviewer requires it (one job at a time;
concurrent jobs distort these timings).

## 7. AUD23-03 — reviewer controls recorded, docstring corrected in evidence

Recorded: the reviewer's **11 new component controls passed** on the candidate (reviewer's Q-round evidence; control
identities are the reviewer's). They cover the two surviving mutants of AUD23 (B1 "unavailable" keeping `ci_low`; P3
an invalid stored `cond_max` falling back to 1e8 instead of failing closed). The candidate's own suite still has no
test for either (`tests/test_alpha3_audit22.py` unchanged since 6fb288e). Register disposition: **CLOSED — verified by
independent reviewer controls (11 PASS); no production change** (addendum row).

Docstring correction (evidence only; the test file is part of the qualified source and stays unchanged):
`tests/test_alpha3_audit22.py:63` (`test_aud22_01_a_tampered_threshold_cannot_excuse_a_missing_band`, parameters at
`:61` `[1.0, 1e-300, 0, 1e9, 1e12, inf, "1e10", True, -1e10]`) reads
"Red on 07d7365 for 1.0 / 1e-300 / 0 / 1e9 / -1e10". **Correct statement: red on 07d7365 for 1.0, 1e-300, True and
−1e10 only; 0 and 1e9 already passed on 07d7365** (AUD23 `logs\red_07d7365.txt`; the alpha.3 evidence report states it
correctly). At c311f9b every listed value other than the accepted None / 1e8 / 1e10 is refused.

## 8. Multinomial AMD validation — bootstrap coefficient estimands

- **Behaviour at c311f9b.** For a multinomial (`nnet::multinom`) search, `stats::coef()` returns a class × term matrix;
  `sx_val_coef` (`discovery/validate.py:914-929`) keeps columns by `names(b)`, which is NULL for a matrix, so every draw
  records `n_coef = 0`: bootstrap coefficients and the "Bootstrap estimands" table are empty, and the table is omitted
  from the result (`tables.tab` skips empty tables). Selection frequency and selection stability over draws, held-out
  class-probability metrics (log loss, multiclass Brier, accuracy, per-class) and the fresh-R replay of all of them are
  produced and verified (`tests/test_a7_valid.py::test_owner_decision_1_categorical_forecast_and_bootstrap[multinomial]`,
  `…_multinomial_validation_preserves_class_order`, passed at c311f9b).
- **Not a loss of prior required capability.** v1.3.6 validated only Gaussian, binary, LMM and GEE searches
  (`SUPPORTED_FAMILIES`, v1.3.6 `discovery/validate.py:55,152`); alpha.5 the same; alpha.6 refused multinomial
  explicitly (`amd.validation.family.multinomial`, asserted by alpha.6 `tests/test_a6_val.py:563-575`). Multinomial
  validation first appeared in alpha.7 (owner decision 1) with class-probability metrics and selection stability; no
  release ever produced multinomial bootstrap coefficient estimands.
- **Disclosure — not explicit at c311f9b.** It is stated only in developer notes (`docs/v1.4.0-alpha.7/WS_V_NOTES.md`
  table and gap 5; `docs/v1.4.0-beta.1/WS_VAL_NOTES.md:131`), not in the application, the release notes or capability
  row C-08, and the "Bootstrap estimands" caption promises "one row per coefficient". The independent audit rates this
  P2 (BETA1-AUD-05). Disclosed now in README "Known limitations" and the register addendum (C-08 note). An in-app note
  (and refusing a vacuous replay identity check over zero records) needs a code change: owner decision.

## 9. Independent internal audit of the candidate (BETA1-AUD)

Fresh-context auditor, own `git archive c311f9b`, read-only; report `audit/BETA1_FINAL_AUDIT_REPORT.md` with its
scripts and outputs. **Verdict: HOLD** (open P2 cannot be waived under QA_Policy_rev4 §4); no P0 / P1.

Clean: SHA256SUMS 6 / 6; portable exe SHA = EVIDENCE.md; `_build.json` commit c311f9b clean, source digest recomputed
`8d0eece2…` (155 files); source zip byte-identical to `git archive c311f9b` (1,137 files) with the commit as comment;
f576518 touches 4 documentation files only; 8 JUnit files valid and = EVIDENCE.md; red / green of four beta.1 regression
nodes on an alpha.7 archive (fail) vs c311f9b (pass); privacy 0 profile paths / computer names (positive control first).

| ID | Sev. | Finding | Basis | Disposition proposed |
|---|---|---|---|---|
| BETA1-AUD-01 | P2 | Analysis Builder *Compare approaches*: no context re-check after the modal dialog; if a background import replaces the project while it is open, A's result is refitted on B's data and recorded in B (`gui/pages/analysis_builder.py:622-651`) | code reading (developer re-read: confirmed path) | code fix + red / green test: next build, owner decision |
| BETA1-AUD-02 | P2 | Discovery *New search from this one* / *Large search* confirmation: run and dataset captured before the question box; after a project switch during it, the search is appended to B and run (`gui/pages/discovery.py:1478-1490, 1513-1535`) | code reading (developer re-read: confirmed path) | same |
| BETA1-AUD-03 | P3 | Validation-panel export re-checks the record before its dialogs, not after (`widgets/validation_panel.py:461-480`) | code reading | same |
| BETA1-AUD-04 | P2 | A background import replaces the **same** project without re-asking when it was edited after the import started: unsaved edits lost (`gui/main_window.py:447-452` re-asks only on identity change) | code reading (confirmed path) | same |
| BETA1-AUD-05 | P2 | Multinomial bootstrap estimands always empty, undisclosed (§8) | code + docs | disclosure now (docs); in-app note: owner decision |
| BETA1-AUD-06 | P3 | Model editor event / reference coding not cleared in `set_dataset` when the model was invalid at the switch | code reading | next build |
| BETA1-AUD-07 | P2 (evidence) | REQ-01..12 empty test cells | registers | **corrected here** (§2) |
| BETA1-AUD-08 | P3 (evidence) | warnings unclassified; env-gated `test_a6_ata` node; JUnit not in the Evidence asset | evidence | **corrected here** (§1, §3) |
| BETA1-AUD-09 | P3 (docs) | stale register texts (A7-P01 row alpha.7 timings, A7-D02 name, WS_PERF_NOTES ~11 s vs 7.8 s) and vague rows | docs | **corrected in the addendum** |

AUD-01, -02, -04 share one root cause (a project switch delivered by a background import while a modal dialog of the
old project is open: the EXT-A7-03 / PB-D01 defect class, narrower trigger). They were not reproduced in the GUI. They
were not reported by Q1 / Q2, whose routes do not switch projects during a modal dialog. They are product defects:
correcting them needs a code change and a new build, which this request excludes; they are reported for the owner's
disposition and are not fixed here.

## 10. Long-path refusal and remaining physical portable checks

**Controlled non-long-path refusal.** `export/bundle.py` checks every staged and final path against `path_limit()`
(None when `RtlAreLongPathsEnabled`, else 259 / 247 for folders) before anything is written. Executed evidence:
`tests/test_a6_int.py::test_ext_a5_06_too_long_destination_is_refused_before_anything_is_written`,
`::test_ext_a5_06_boundary_measured_both_sides`, `::test_ext_a5_06_unplanned_long_file_is_refused_and_the_stage_removed`,
`::test_ext_a5_06_staged_folder_and_parent_preflight`, `::test_ext_a5_06_path_limit_reads_the_process_capability_only`
(all passed, c311f9b) and kit check **`A6.export.long_path`** on the frozen portable: PASS, evidence "destination
length 238; this machine's path limit 259" — the frozen process itself reported the non-long-path limit (also the
self-test: "export destination: 34 characters; path limit: 259"), so the refusal ran under the real Windows rule, not
only the injected one. The kit ran in Q1 and Q2 (276 / 276). Not covered: the GUI export dialog's message on a machine
with `LongPathsEnabled = 1` (the check is then deliberately inactive: `path_limit()` None).

**Physical portable steps** (`manual_acceptance_v1.4.0-beta.1.md`). Reported favorable by the reviewer: TS (Teaching
Studio A → B), Visualization Studio, portable relocation, recovery, interruption. Deferred to v1.8: display scaling,
accessibility, installation / upgrade / rollback / uninstall. **Remaining, unless already part of Q1 / Q2:** ISO 1–4
(EDA, Model Comparison, Analysis Builder windows, Studio side tabs after a switch), TI 1–2 (held-value refusals,
Example Finder), VAL 1–2 (42A-02 deferral text, eligible run), D10 1–3 (standardized targets, class contrasts,
PRED-NO-ROWS), RP 1 (direct `Rscript` of an exported bundle), P 1–3 (offline start, title, one-sample t). With §9 in
view, a hand check of AUD-01 / -02 (start an import, open the Compare / New-search dialog before it finishes) would
confirm or refute the audit's code reading on the real display.

## 11. Register addendum and maintenance items

`register_addendum_final.csv`: AUD23-03 (closed by reviewer controls; docstring correction), AUD23-05 (relabel, §6),
BETA1-AUD-01..09 (new), A7-D02 / A7-P01 / C-08 text corrections, REQ-01..12 references. The beta.1 register files
themselves are left as qualified.

M-01 (maintenance, P4): `discovery/engine.py:1317-1319` `fillna` on all-missing float columns warns under pandas 3.1
and would raise under a future pandas; harmless on the pinned 3.1.1.

## 12. Files

`junit/` (published JUnit, logs, runner) · `JUNIT_MANIFEST.csv` · `test_nodes_c311f9b.csv` · `collection_c311f9b.csv` ·
`skips_c311f9b.csv` · `warnings_c311f9b.csv` · `kit_results_c311f9b.csv` · `register_crosswalk_c311f9b.csv` ·
`historical_rows.csv` · `adapter/` + `adapter_nodes_c311f9b.csv` (generator `make_adapter_evidence.py`) · `rev4/` (five crosswalks + mapping scripts) · `audit/` (independent audit) ·
`register_addendum_final.csv` · generators `make_final_evidence.py`, `make_register_crosswalk.py`.
