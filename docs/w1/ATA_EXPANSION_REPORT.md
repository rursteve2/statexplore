# ATA expansion for Alpha.3 (adapter 0.4.0, ATA-CONTRACT-1.4) — report

Branch `a3/ata` from `dev/alpha3` `88af0d5`. Plan, predeclared and committed before any oracle value existed:
[ATA_EXPANSION_PLAN.md](ATA_EXPANSION_PLAN.md) (`6ff99c4`). Implementation role only; independent audit of this step is
still required (DP-01). Nothing here is QUALIFIED; this is internal developer evidence.

## 1. What was built

| Part | Files | Notes |
|---|---|---|
| Oracle leg 1 | `qa/ata_adapter/reference/x14/generate_x14.R` | fresh R script, base R / stats only, own code from the estimand definitions; run with the accepted portable Rscript and library |
| Oracle leg 2 | `reference/x14/verify_x14.py` | NumPy / SciPy / statsmodels; plus an independent Python implementation of R's `set.seed` scrambling, MT19937 and `R_unif_index` rejection sampling, so the 2000 bootstrap draws have two legs |
| Freeze | `reference/x14/build_x14.py`, `classes_x14.py` → `ATA_X14_expected.csv` (434 keys), `ATA_X14_rosters.csv` (13 cases, 3 853 rows), `ATA_X14_boot_draws.csv`, `build_x14_output.txt` | members extracted from the pinned fixture ZIP and hash-checked; nothing written unless every key agrees between the legs within its class, rosters and draws are identical and every bound archived PF key agrees with leg 1 within the archive's own tolerance |
| Contract 1.4 | `reference/contracts/build_contract_x14.py` → `ATA_Contract_v1_4.csv` (517 checks), `out_of_scope_x14.csv` | new cases only; the 1.3 file is untouched |
| Scoring | `controller/x14.py` | A1 (configuration, fixture, provenance, script, R / package lock, sample roster, contract), A3 (display rule, GUI-path contract, parity incl. plot data and draws, Copy-tables / summary), refusal |
| Wiring | `controller/adapter.py` (0.4.0), `controller/review.py` | 1.3 cases routed to the unchanged code; manifest carries all 1.3 + 1.4 file digests; 0.3.3 archives → `--legacy` |
| Seam | `worker/pilot_worker.py`, `worker/gui_worker.py` (= `src/statexplore/ata_pilot.py`, `ata_gui.py`, byte-identical) | fixed requests for the 15 new IDs, no external options; typed record and key facts recorded; Research Design page driven through its own widgets |
| Tests | `qa/ata_adapter/tests/test_x14.py` (new), `test_negative_controls.py` (1.4 refs / maps), `tests/test_ata_pilot.py` (case list) | section 5 |

### Versioning (frozen cases untouched)

- `ATA_Contract_v1.csv`, `ATA_SUP1_expected.csv`, anchors, rosters, case maps, PF034C(-R1) files: byte-identical
  (SHA-256 7d3f0337… / 139ddc0d…, equal to the accepted 0.3.3 run manifests). `controller/contract.py`, `display.py`,
  `pf034c.py` unchanged; 1.3 records still say `ATA-CONTRACT-1.3`.
- A 0.4.0 run manifest says `ATA-CONTRACT-1.4` and records the 1.3 digests plus `contract_x14_sha256` a702c4ed…,
  `x14_expected_sha256` 8fa664a7…, `x14_rosters_sha256` 0dccc3f8…, `x14_draws_sha256` 58f3d4c4…, `x14_case_map_sha256`
  e94e7528…. STRICT review requires all of them.
- Adapter 0.3.3 archives: the controller digest necessarily changes, so they are replayed with `--legacy`
  (`LEGACY['0.3.3']`, pinned digest 3d8e8bb0…, six pinned archives: the W0 acceptance owner evidence `ede208ad`, the
  QA-ATA.5 C4 frozen dry run, SR04 forced-termination and candidate-source runs, and the pre-change Alpha.3 run on
  `88af0d5`). `--rescore` accepts 0.3.3 and 0.4.0 archives.

## 2. Case list and oracle per case

| Case | Requirement | Configuration | Oracle (independent) | Checks | A1 | A3 |
|---|---|---|---|---:|---|---|
| ATA-101 | W1.02 C06 | Welch one-way ANOVA, pairwise Welch t, Holm | R `oneway.test` / `t.test` / `p.adjust`; SciPy (Welch 1951 formula) | 40 | CONTRACT_PASS | GUI_PASS |
| ATA-102 | W1.02 C07 + W1.07 B-01 | factorial Type II, SX022 unbalanced, y ~ A·B; residual normality | R nested `lm` sums of squares; statsmodels `anova_lm(typ=2)`; SciPy Shapiro | 27 | **REVIEW** (F-02) | GUI_PASS |
| ATA-103 | W1.02 C12 | hierarchical regression, Age; + Stress | R `lm` / `anova`; statsmodels OLS | 42 | CONTRACT_PASS | GUI_PASS |
| ATA-104 | W1.03 C21 (exact) | exact binomial, Event = 1, p0 0.5 | R `binom.test`; SciPy `binomtest` (Clopper–Pearson) | 12 | CONTRACT_PASS | GUI_PASS |
| ATA-105 | W1.03 C32 (exact) + W1.06 | Mann–Whitney exact, SX006 Untied; PS, rank-biserial; intervals declared unavailable | **PF002 `u_exact_untied`** (U, p); R `wilcox.test(exact)`; SciPy exact | 18 | CONTRACT_PASS | GUI_PASS |
| ATA-106 | W1.03 C33 + W1.06 | Kruskal–Wallis, ε² = (H − k + 1)/(n − k) (annex C33) | R `kruskal.test`; SciPy `kruskal` | 17 | CONTRACT_PASS | GUI_PASS |
| ATA-107 | W1.03 C38 | TOST Welch, margins (−2, 2) | **PF005 `welch_equiv`** (12 keys); R; SciPy | 24 | CONTRACT_PASS | GUI_PASS |
| ATA-108 | W1.04 C13 + W1.08 B-07 | OLS HC3; stored fitted-line band (t quantile, grid points 1 / 30 / 60, 60 points) | R own HC3 algebra; statsmodels `cov_type='HC3'` | 46 | CONTRACT_PASS | GUI_PASS |
| ATA-109 | W1.04 C14 (seeded) | paired bootstrap, B 2000, seed 20261202 | R under the declared protocol; Python R-RNG reimplementation (max draw difference 8.9e-16) + NumPy intervals | 29 (incl. all 2000 draws as one vector check) | CONTRACT_PASS | GUI_PASS |
| ATA-110 | W1.05 C43 (offset) + B-01 | Poisson, Count_Poisson ~ Intervention·Workload + offset(log ExposureDays) | **PF009 `poisson`** (73 keys); R `glm` (ε 1e-14); statsmodels (Newton, expected information) | 88 | **FAIL** (F-01) | **BLOCKED** (F-01) |
| ATA-111 | W1.05 C46 | Gamma log link, Positive_Gamma ~ Intervention·Workload | **PF009 `gamma`** (69 keys); R `glm`; statsmodels | 80 | CONTRACT_PASS | GUI_PASS |
| ATA-112 | W1.06 C02 + W1.08 B-05 | Student t Control − Education; pooled d / g exact noncentral-t CIs; report key facts | R `t.test` + own `pt(ncp)` inversion; SciPy `nct` + Brent | 44 (15 on the displayed key-fact sentences) | CONTRACT_PASS | GUI_PASS |
| ATA-113 | W1.06 C05 | one-way η², ω², partial / generalized η²; Holm contrasts, Bonferroni-simultaneous CIs; ω² CI declared unavailable | R / SciPy sums of squares | 38 | CONTRACT_PASS | GUI_PASS |
| ATA-114 | W1.07 B-02 | power, two-group t, PF007 `two_t` row read from the pinned input, planned n 60 | **PF007 `two_t`** (9 keys); R `power.t.test(strict = TRUE)`; SciPy `nct` | 12 | CONTRACT_PASS | **INCOMPLETE** (F-03) |
| ATA-R02 | refusal | TOST paired, lower 1 > upper −1 (PF005 `bad_margin`, status `invalid_margin`) | archived status | refusal contract | REFUSAL_PASS | (no GUI by design) |

Leg agreement before freezing (`build_x14_output.txt`): 434 / 434 keys within class; largest leg disagreement CLOSED
1.5e-12 rel, PROB 1.1e-12, NCT_ES 2.0e-12, POWER 9.7e-14, GLM14 1.8e-8, SHAPIRO 6.4e-9; rosters identical; draws equal to
8.9e-16; 165 / 165 bound archived PF keys agree with leg 1 within the archive tolerance. Keys / tolerances: classes in
`classes_x14.py` (EXACT, CLOSED 1e-12 + 1e-9·|e|, PROB rel 1e-9, SHAPIRO and NCT_ES 1e-9 + 1e-7, GLM14 1e-9 + 1e-7, POWER
1e-10 + 1e-8); archived PF keys carry their own tolerance.

AUD10-06 (owner decision open) is respected: no eta² interval is checked anywhere (the C06 approximate interval and the
C05 interval are listed in `out_of_scope_x14.csv` with the reason); the η² estimates are checked.

## 3. Runs (source mode, real R 4.6.2, accepted portable runtime, A1 + A3 offscreen Qt)

| Run | Tree | Result |
|---|---|---|
| `ATA_Pilot_20261202_044223_60324b66.zip` (SHA-256 36764f94…) | pre-change `88af0d5`, adapter 0.3.3 | 8 / 8 CONTRACT_PASS + GUI_PASS, ATA-R01 REFUSAL_PASS |
| `ATA_Pilot_20261202_045113_840d64bd.zip` (SHA-256 ad0a301e…) | `eae991f`, adapter 0.4.0, controller digest 6aadfc7b… | ATA-001…008 CONTRACT_PASS + GUI_PASS, ATA-R01 REFUSAL_PASS; new: 11 CONTRACT_PASS + GUI_PASS, ATA-102 REVIEW / GUI_PASS, ATA-110 FAIL / BLOCKED, ATA-114 CONTRACT_PASS / INCOMPLETE, ATA-R02 REFUSAL_PASS |

Counts (0.4.0 run): 1.3 cases unchanged (634 / 634 checks, 55 / 55 anchors). 1.4: 517 checks, 516 PASS, 1 FAIL
(ATA-110 typed record), 0 MISSING; 165 / 165 archived-PF checks PASS. A3 display: 377 displayed-cell checks on the 13
completed GUI runs, 375 PASS, 1 MISSING (ATA-114 MDE label, F-03), 1 NOT_DISPLAYED_BY_DESIGN (ATA-114 power at the
MDE); GUI-path contract 395 / 395; parity with A1 13 / 13 (tables, stored plot data, bootstrap draws, design report);
Copy-tables / summary fidelity 13 / 13. ATA-110 has no GUI result (F-01).

Old cases: every summary (A1 and A3) and every check record of ATA-001…008 / ATA-R01 is identical between the 0.3.3
pre-change run and the 0.4.0 run (`cmp_old.py`), and the 55 anchor records (including observed values) are identical.

### Archives under every review mode (`review_matrix.py`: the 0.3.3 reviewer from the pre-change tree vs the 0.4.0 reviewer)

| Archive | Adapter | 0.3.3 reviewer STRICT | 0.4.0 STRICT | 0.4.0 `--legacy` | 0.4.0 `--rescore` | 0.3.3 STRICT vs 0.4.0 legacy per-case outcome |
|---|---|---|---|---|---|---|
| pre-change Alpha.3 `60324b66` (source) | 0.3.3 | rc 2 consistent, all pass, 55/55 | rc 1 rejected (other adapter) | rc 2 consistent, all pass, 55/55 | rc 4 diagnostic, all pass | identical |
| W0 acceptance owner `ede208ad` (frozen) | 0.3.3 | rc 2 consistent, all pass | rc 1 rejected | rc 2 consistent, all pass | rc 4 | identical |
| QA-ATA.5 C4 dry run `22135fdd` (frozen) | 0.3.3 | rc 2 consistent, all pass | rc 1 | rc 2 consistent, all pass | rc 4 | identical |
| QA-ATA.5 C4 SR04 `dfec12bf` (killed workers) | 0.3.3 | rc 2 consistent, NOT all pass (3 BLOCKED, A3 5 BLOCKED), 43/43 | rc 1 | rc 2 consistent, same outcome | rc 4 | identical |
| QA-ATA.5 C4 candidate source `cc885940` | 0.3.3 | rc 2 consistent, all pass | rc 1 | rc 2 consistent, all pass | rc 4 | identical |
| QA-ATA.4 final dry run `340ded39` | 0.3.2 | rc 1 (needs `--legacy`, as before) | rc 1 | rc 2 consistent (unchanged legacy path) | rc 4 | — |
| this step `840d64bd` | 0.4.0 | rc 1 rejected (unknown adapter) | **rc 2 STRICT CONSISTENT**, 20 CONTRACT_PASS, 1 FAIL, 1 REVIEW, 2 REFUSAL_PASS; A3 20 GUI_PASS, 1 BLOCKED, 1 INCOMPLETE; 55/55 | rc 1 (not a pinned legacy archive) | rc 4 | — |

The 0.3.1 / 0.3.2 legacy archives and the 0.2.1 rescore archive are also exercised by the adapter suite (section 5).

## 4. Findings (application, found by the new cases; not corrected here — implementation of the adapter only)

| ID | Sev. (proposed) | Finding | Evidence |
|---|---|---|---|
| ATA-X14-F01 | **P1** | A Poisson (and every count GLM: NB2, quasi-Poisson) **with an exposure offset cannot be run from the Analysis Builder**: `typed_adapters._glm` reads the ratio column `count_ratio`, but with an exposure the table column is `rate_ratio`; `typed_effect` gets no estimate, returns an interval without `transformed`, and `_glm` raises `KeyError: 'transformed'`. `Project.add_result` only catches `TypedResultError`, so the exception escapes the Qt slot: the page never shows the result (the ATA GUI run waited 300 s). The A1 path (run_analysis) is correct: every PF009 key passes. | A1 `typed.record` FAIL (`raw/typed.json`), A3 BLOCKED with the traceback in `cases/ATA-110/gui.log` (analysis_builder `_done` → `state.add_result` → `project.add_result` → `typed_record`). Root cause in `core/typed_adapters.py:846` (`ratio = ... else "count_ratio"`, ignores `glm.py:151`). Fix + regression test owed by the stats owner. |
| ATA-X14-F02 | P3 (owner / C10 decision) | Factorial ANOVA with an interaction: emmeans writes "NOTE: Results may be misleading due to involvement in interactions" (twice, main-effect EMMs) to R's stderr; the note is not shown to the user. Not allowlisted, so ATA-102 is REVIEW. All Type II numbers pass. | `cases/ATA-102/raw/r_log.json`, summary `unexpected_r_output` |
| ATA-X14-F03 | P3 (display) | Research Design page double-escapes HTML in the row labels: the user sees "Minimum detectable Cohen&#x27;s d at n = 60" (`research_design._html`: `html.escape` of a label already escaped). The value itself is correct (A1 and GUI-path PASS); the displayed-label check is MISSING, so A3 is INCOMPLETE. | `cases/ATA-114/gui/gui_display.json`, `gui_checks.json` |

Also recorded (not defects): lm_robust (C13) and the bootstrap analyses (C14) have no typed adapter in this release
(`TypedResultError: no typed adapter yet`), so ATA-108 / ATA-109 carry no typed-record check — a W1.01 coverage gap
for the integrator. The PF009 prediction keys use another grid than the application's "Predicted means" table and are
not bound.

One contract-tooling correction before the final run (`3bccd74`): the class of the emmeans column `p.value` was read
from the key tail ("value") as CLOSED; it is a p-value (PROB, rel 1e-9, no absolute floor — not looser). Found when
the A3 display rule applied the 3-decimal numeric rule to a displayed `2.60e-09`. No expected value changed. Also
`typed_record` errors are scored FAIL (an application error), not MISSING.

## 5. Adapter tests and red controls

Full adapter suite (`python -m unittest discover -s tests`, Windows venv, CPython 3.11; XVER controls also under 3.11
system and 3.13; env: fixtures, alpha.2 source / portable, the historical 0.2.1 / 0.3.1 / 0.3.2 archives, the five pinned
0.3.3 archives, `ATA_EVIDENCE_ZIP` = this step's 0.4.0 archive `840d64bd`), final run on `4325136`
(log `E:\sx_a3_work\ata\logs\suite_final.txt`): **236 tests, 199 passed, 1 error, 36 skipped.**

- `test_x14.py`: 25 / 25 passed (unit controls, archive controls on the 0.4.0 archive, `Legacy033` on all five 0.3.3
  archives: STRICT refused, `--legacy` per-case outcome = the archive's own claim, `--rescore` diagnostic).
- `test_negative_controls.EvidenceControls` (≈80 NC01–NC22 controls, now with the 1.4 references) on the 0.4.0
  archive: all passed, including `test_positive_control_audit_accepts_untampered_evidence` and `test_baseline_unmodified`
  over all 24 cases.
- **1 error, environmental, not adapter code:** `EndToEndControls.test_w0d03_worker_that_cannot_start` — the controller
  hangs in `subprocess.Popen` of a text file named `.exe` and the test's 3600 s limit expires. Reproduced outside the
  adapter with a 3-line `Popen([fake.exe])` probe (no return within 90 s, `E:\sx_a3_work\ata\popen_probe.py`), so
  this machine's process start for an invalid PE now blocks (it did not in W0). The other nine E2E controls (crash,
  hang, timeout, kill after COMPLETED, exit 0 without result) passed with 24 planned cases.
- **36 skipped:** the frozen-current-archive classes (`test_xver.CurrentReplay / SemanticTampering / KilledCurrent`,
  `test_process_records.CurrentMutations / CurrentInterrupted`) need `ATA_CURRENT_ARCHIVE` / `ATA_CURRENT_KILLED` = a
  FROZEN QA archive written by THIS adapter, i.e. an Alpha.3 QA build with the 0.4.0 seam (not built in this step).
  Not counted as passes. Their 0.3.3 inputs replay identically under `--legacy` (section 3).
- One existing control adapted: `test_xver.test_xver01_relabelled_legacy_archive_is_not_current_evidence` — a 0.3.1
  archive relabelled as the current adapter is now refused first by the 1.4 contract / plan check (still rc 1, never a
  pass) instead of the digest check; the test accepts either reason.

Application tests touched by the seam change: `tests/test_ata_pilot.py` + `tests/test_backward_compat.py`: 21 passed.
No other application code changed (only `src/statexplore/ata_pilot.py` / `ata_gui.py`, the byte-identical seam copies),
so the wider suites (`test_alpha3_*`, `test_w1_*`, `test_gui.py`) were not re-run (dependency: the seam modules are
imported only by `__main__` dispatch and `test_ata_pilot.py`).

Red controls (each must fail closed; all shown red in `test_x14.py`, real archive where stated):

| Control | Observed verdict |
|---|---|
| tampered stored value (Welch F × (1 + 1e-6)) | FAIL |
| sign flip of an archived PF009 coefficient | FAIL |
| wrong key: relabelled selector rows / renamed column / removed table | MISSING (and inventory FAIL), never PASS |
| duplicate row (ambiguous selector) | FAIL |
| type confusions: 1 for True, −2.0 for declared int −2, p = 0 | FAIL |
| one bootstrap draw + 1e-7 (and one draw missing) | FAIL ("worst element 1235") |
| plot-band point moved 1e-6; band removed | FAIL; MISSING |
| declared-unavailable interval replaced by numbers / status ok / blank reason | FAIL |
| typed record error / no typed file | FAIL / MISSING |
| key-fact number changed / sentence removed | FAIL / MISSING |
| design value changed / removed | FAIL / MISSING |
| displayed cell off by one display unit / p shown "0.00" | FAIL |
| archive: tampered ATA-104 p in result.json, manifest recomputed | case FAIL, replay INCONSISTENT, not all pass |
| archive: ATA-110 process.json deleted | EVIDENCE_INVALID, INCONSISTENT |
| archive: ATA-112 roster identity relabelled | FAIL (identity) |
| archive: ATA-R02 claims COMPLETED | FAIL |
| archive: ATA-108 configuration HC0 | configuration mismatch |
| oracle-side: expected file changed (digest) | archive rejected |
| 0.3.3 archives in STRICT mode | rejected (other controller code); `--legacy` identical to the 0.3.3 reviewer |
| real application: ATA-110 | FAIL / BLOCKED (F-01) |

## 6. Not covered, and why

- **Frozen QA mode for the new cases** (and the `test_xver` / `test_process_records` classes that need a frozen archive of
  THIS adapter, `ATA_CURRENT_ARCHIVE` / `ATA_CURRENT_KILLED`, and the frozen kit controller): needs an Alpha.3 QA build
  with the updated seam; the accepted owner kit is 0.3.3. Those tests were skipped (not counted as passes); their
  0.3.3 archives replay identically under `--legacy`.
- W1.08 B-03 compare approaches, B-06 code views / exported R bundle replay (the controller never executes returned R
  by design), B-07 plots other than the ATA-108 band, teaching cards; W1.09 persistence (own tests).
- Configurations beyond one per group (C08–C11, C15–C20, C22–C31, C34–C37, C39–C42, C44–C45, other HC types, one-sample
  / two-group bootstrap, other designs): unit-level oracle tests exist in `tests/test_w1_*`, none claimed as ATA evidence.
- Eta² intervals (AUD10-06 open). PF009 prediction grids. EMM tables of ATA-102 / ATA-113 (C10).
- Physical display / owner Windows run: offscreen Qt on the developer machine only.

## 7. Corrections of the application findings (branch `a3/ata`, after `2632260`)

Implementation role; independent audit still required (DP-01). Commits: `3fe9a94` (code + tests), `f85b6ad` (typed
schema 0.9 genuine fixture, fingerprints, reader tests), this report. **No adapter, contract, reference or seam file
changed** (`git diff 2632260 -- qa src/statexplore/ata_pilot.py src/statexplore/ata_gui.py` is empty): the 0.4.0
controller digest and every 1.3 / 1.4 file digest are those of section 3, and ATA-CONTRACT-1.4 is unchanged.

| Finding | Correction | Regression tests (`tests/test_alpha3_ata_x14_fixes.py`) and oracle |
|---|---|---|
| **F-01** (P1) count GLM + exposure | Root cause: the adapter hard-coded `count_ratio`. `analysis/glm.py` now has ONE rule `ratio_column(family, exposure)` used by the builder and the adapter; the adapter also takes the statistic column from `glm.FAMILIES` and refuses (TypedResultError) a Coefficients table whose ratio column is not exactly the one the request implies, or whose ratio interval is not exp of the log interval (no more KeyError on a missing `transformed`). Reviewed every other adapter for request-dependent column / table names: the only others are the C13 table names (new adapter, read from the request and cross-checked with `Model fit.covariance`) and `_cor_pair` (`_COR_TABLE[method]`, already keyed by the request); the GLM term-test tables are read under both names. | `test_f01_every_glm_family_with_and_without_offset_is_typed` × 7 (Poisson / NB2 / quasi-Poisson with offset vs PF009 archived ratio and Wald limits at the archive's tolerances; Gamma vs PF009; the three count families without offset vs statsmodels GLM / NegativeBinomial(nb2) MLE); `test_f01_a_ratio_column_that_does_not_match_the_request_is_refused`. |
| **F-01 systemic** | `typed_record` converts any exception other than a typed refusal (adapter or B-01 assessment) into `TypedRecordDefect` (a `TypedResultError` subclass: every caller fails closed, no record). `Project.add_result` records the reason in `project.typed_errors` (logged with traceback for a defect) instead of `pass`; the Analysis Builder shows the result and states in red "Typed record not created for this result: … (program defect)"; an export names the result in its notes ("no typed record (…)"); `Project.typed_record` / `resolve` return the reason (report, assessment). Not a blanket catch: nothing else in the slot is wrapped, and an ordinary refusal stays an ordinary refusal. | `test_f01_adapter_defect_is_a_typed_failure_recorded_and_reported`, `test_f01_a_plain_refusal_is_still_a_refusal_not_a_defect`; real GUI path (offscreen Qt, real R): `test_f01_gui_poisson_with_exposure_shows_the_result_and_stores_its_typed_record` (ATA-110's configuration through the page) and `test_f01_gui_adapter_defect_shows_the_result_and_states_the_failure` (adapter monkeypatched to raise KeyError). |
| **F-02** (P3, integrator decision: show) | `analysis/builders._emm_tables`: every `emmeans::emmeans` call is wrapped (`sx_emq`); a message emmeans raises is recorded, muffled only after recording, and shown verbatim in the notes of the marginal-means table it concerns ("emmeans reported: NOTE: Results may be misleading due to involvement in interactions"; for C09 contrasts from the participant-centred fit, in the contrasts table). Covers one-way, factorial, ANCOVA, RM and mixed ANOVA. No table / column added or renamed; status and messages unchanged. Not done: `teaching.py` / `plots.py` emmeans calls (no NOTE observed; outside the frozen / ATA surfaces). | `test_f02_emmeans_interaction_note_is_shown_with_its_table` (notes of A and B, none for all cells, shown by `result_view.table_html`, absent from the worker's stderr); `test_f02_one_way_anova_output_is_unchanged` (ATA-003 inventory, empty EMM note). |
| **F-03** (P3) | `research_design._html`: rows hold plain text and both cells are escaped once at render (the label and the "not available" text were pre-escaped). `export/safe_text.py` is the spreadsheet-formula guard, not an HTML helper, and is not involved; every other `html.escape` in `gui/pages` was checked: no other double escape. | `test_f03_research_design_label_is_escaped_once` (plain text shows "Cohen's d"; an injected `<b>x</b> & 'y'` label appears escaped exactly once). |
| **W1.01 gap** C13 / C14 | New adapters `_lm_robust` (coefficients and unadjusted robust level contrasts: t on the residual df, raw p with direct log tail, Wald t CI, robust and classical SE; robust covariance matrix; HC type in `estimand.covariance`; consistency: covariance diagonal = SE², df = residual df, n = n_used, HC type of the tables = request) and `_boot` (estimate, percentile / basic / BCa intervals with status and reason, BCa parameters, protocol: draws requested / successful / failed / stored, seed, RNG, unit, bootstrap mean / SE / bias; consistency with the Sample table, the stored draws and the request; no hypotheses, `effects_defined` states why). Registry: `lm_robust` declares `hc_type` as a configuration variant (`C13:lm_robust:cfg1:hc_type=HC3`). The internal frozen-index verification route (`index_file`) stays untyped (undeclared option, refused). | `test_w101_lm_robust_typed_record_against_pf010` × 7 HC types (PF010 archive: estimate, SE, t, p, log p, CI of 5 coefficients + 1 contrast, full covariance), `…_hc3_against_statsmodels_and_the_ata108_reference` (statsmodels `cov_type="HC3"` and the frozen dual-leg ATA-108 values), `…_refuses_tables_of_another_covariance`; `test_w101_boot_paired_typed_record_against_the_ata109_reference` (frozen dual-leg ATA-109), `test_w101_boot_mean_and_two_group_against_an_independent_rng` (the reference's own Python R-RNG reimplementation + NumPy intervals), `…_draws_that_do_not_match_the_settings_are_refused`, `test_w101_new_kinds_have_no_older_schema_records`. |

**Typed-record versioning.** Adding kinds follows the rule of W1_02_06 section 13: schema **0.9** ("+ lm_robust,
boot_*; others unchanged"); 0.8 stays readable through an explicit projection (`_as_schema_08`, relabel only), and a
record labelled 0.4–0.8 for a C13 / C14 result is refused. New genuine 0.9 fixture `tests/fixtures/a3/r3fe9a94/3fe9a94_records.json`
(SHA-256 `0ff9ff30…af7d`, 47 results, every typed kind + a Poisson model with exposure), written at fit time by a
`git archive 3fe9a94` export (the run printed the export's `statexplore` path; no private paths in the file); per-kind
fingerprints recorded for 0.9 by `make_layout_fingerprints.py`. `test_x14_a_kind_layout_unchanged_by_09_keeps_its_08_fingerprint`
proves every 0.8 case has the identical fingerprint in 0.9 (layout of existing kinds unchanged), and the AUD16 union
fingerprint of 0.9 equals 0.8's. The 0.8 af23913 records still verify as stored.

### Red / green

- Red on `2632260` (`git archive` export, this branch's new test file): **24 failed, 2 errors, 6 passed**
  (`E:\sx_a3_work\ata\fix\red_2632.txt`). Offset fits: `KeyError: 'transformed'`; the two GUI tests time out
  (`waitUntil timed out in 120000 ms`) with ATA-110's traceback (`_done` → `add_result` → `typed_record`), and their
  teardown errors are the uncaught Qt-slot exceptions; F-02 notes empty; F-03 shows "Cohen&#x27;s d"; C13 / C14
  `no typed adapter yet`. The 6 that pass on both are controls by design (fixture pins, the four no-offset / Gamma
  fits that 2632260 already typed, the unchanged one-way output).
- Green on `f85b6ad`: 30 / 30.

### Verification on `f85b6ad` (pinned `git archive` export `E:\sx_a3_work\ata\fix\expf85`, Windows venv, real R 4.6.2)

- `tests/test_backward_compat.py`, every `tests/test_alpha3_*.py`, every `tests/test_w1_*.py`, `tests/test_gui.py`,
  `tests/test_ata_pilot.py` (47 files, list generated from the pinned tree): **925 passed, 6 skipped, 0 failed**
  (junit 931 = 925 + 6; the 6 are the declared W1 design skips) — `E:\sx_a3_work\ata\fix\final_suite.txt`.
- **ATA pilot, A1 + A3 (offscreen), candidate source = the pinned export of `f85b6ad`**, adapter 0.4.0 unchanged:
  `E:\sx_a3_work\ata\runs\fix_f85\ATA_Pilot_20261202_074832_6d59570a.zip` (log `E:\sx_a3_work\ata\logs\pilot_fix_f85.txt`).
  ATA-001…008 CONTRACT_PASS + GUI_PASS, ATA-R01 REFUSAL_PASS; ATA-101…114 **all CONTRACT_PASS + GUI_PASS**, ATA-R02
  REFUSAL_PASS. Changes against the `840d64bd` run: **ATA-110 FAIL / BLOCKED → CONTRACT_PASS (88 / 88) / GUI_PASS**
  (display 87 / 87); **ATA-102 REVIEW → CONTRACT_PASS** (no unexpected R output: the NOTE is now in the EMM table notes,
  not on stderr; 27 / 27); **ATA-114 INCOMPLETE → GUI_PASS** (display 8 PASS + 1 not displayed by design). 1.4 checks
  517 / 517 PASS, 0 FAIL, 0 MISSING. ATA-108 / ATA-109 / ATA-110 `typed.json`: record, schema 0.9, config
  `C13:lm_robust:cfg1:hc_type=HC3` / `C14:boot_paired:cfg1` / `C43:glm_poisson:cfg1`, no error. Old cases:
  `cmp_old.py` 840d64bd vs 6d59570a — every ATA-001…008 / R01 summary and check record identical, 55 anchors identical.
  STRICT review (`controller/review.py`, 0.4.0): **STRICT_REPLAY CONSISTENT**, 22 CONTRACT_PASS, 2 REFUSAL_PASS, A3 22
  GUI_PASS, anchors 55 / 55 (`E:\sx_a3_work\ata\fix\review_f85.txt`).
- **Contract:** unchanged (no versioned change needed). ATA-102 now passes without allowlisting the note; whether the
  note is displayed is checked by the application test above, not by the contract. Proposed for a future 1.4.1 (not
  done here; would need a new contract revision, adapter version and legacy mode): typed-record checks for ATA-108 /
  ATA-109 (the adapters now exist and the pilot records them) and a displayed-note check for ATA-102.

### `test_w0d03_worker_that_cannot_start` hang — investigated

Not a machine fault but a Windows hard-error dialog: `CreateProcess` of a file named `.exe` that is not a PE image
(any non-empty content, even `MZ`) is treated as a 16-bit program and Windows raises the modal "Unsupported 16-Bit
Application" box; `Popen` blocks until someone dismisses it (`tasklist /v` shows the probe's window with that title). An
EMPTY `.exe` returns `WinError 193` at once. With `SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX |
SEM_NOOPENFILEERRORBOX)` (0x8003, or just 0x1) the same call returns at once with `OSError [WinError 216]`
(`E:\sx_a3_work\ata\fix\popen_probe_em.py`, `popen3.py`). In W0 the test was presumably run from a process whose
inherited error mode already suppressed hard errors. A timeout cannot guard this (the call itself blocks; a watchdog
thread could not dismiss the box). **Recommendation (controller change, not made here — it changes the controller
digest, so adapter 0.4.1):** set the error mode once at controller start on Windows (inherited by every worker; it also
stops WER "has stopped working" boxes from holding a crashed worker until the case time-out). The adapter suite below
was run under a wrapper that sets 0x8003 before discovery, which the controller and workers inherit.

**Adapter suite** (`qa/ata_adapter`, `python -m unittest discover -s tests`, from the `f85b6ad` export, env as in
section 5 with `ATA_EVIDENCE_ZIP` = `6d59570a`, error mode 0x8003 set by the wrapper `E:\sx_a3_work\ata\fix\em_unittest.py`):
**236 tests, OK, 36 skipped, 0 errors** (`E:\sx_a3_work\ata\fix\suite_f85.txt`, 518 s).
`test_w0d03_worker_that_cannot_start` now **passes** (BLOCKED, "worker not started: OSError"), which confirms the
diagnosis above. The 36 skips are the same frozen-current-archive classes as in section 5 (not passes).

### Round 2 (integrator decisions): adapter 0.4.1, ATA-CONTRACT-1.4.1, remaining emmeans sites, defect note after reopen

Commits: `d1222d6` (application: items 3 and 4), `99455e4` (adapter 0.4.1 / contract 1.4.1), this report. The
"not done" list of round 1 is closed by these.

| Item | Change | Tests, red / green |
|---|---|---|
| 1. Adapter 0.4.1, error mode | `adapter.suppress_error_dialogs()`: `kernel32.SetErrorMode(0x8003)` (`argtypes = [UINT]`, `restype = UINT`), first statement of `adapter.main()` (the frozen launcher's `run` enters there too); inherited by every worker. Digest change versioned as in W0: `ADAPTER_VERSION = '0.4.1'`; `review.LEGACY['0.4.0']` (manifest fields of 0.4.0, process records required, pinned controller digest `6aadfc7b…`, contract `ATA-CONTRACT-1.4`), `LEGACY_ARCHIVES` + the two 0.4.0 archives (`840d64bd` SHA-256 `ad0a301e…`, `6d59570a` `ee5b8266…`); `--rescore` accepts 0.4.0. `qa/ata_adapter/README.md` documents 0.4.1. | `test_x141.ErrorMode`: `main()` calls it before anything else; a fresh interpreter started with `CREATE_DEFAULT_ERROR_MODE` (no wrapper) that applies the controller's call gets `OSError` WinError 216 in < 5 s from a non-PE `.exe`. The end-to-end `test_w0d03_worker_that_cannot_start` now passes **without** the wrapper (below). |
| 2. ATA-CONTRACT-1.4.1 | Additive file `reference/contracts/ATA_Contract_v1_4_1.csv` (`build_contract_x141.py`; 53 checks; digest `contract_x141_sha256` in the manifest); 1.3 and 1.4 files byte-identical (asserted against the 0.4.0 manifests). ATA-108: typed record exists, per coefficient estimate / robust SE / classical SE / t / df / p / log10 p / CI, `estimand.covariance` = HC3, covariance matrix, residual df, R², n (27). ATA-109: typed record, estimate, percentile / basic / BCa limits and status, z0, acceleration, adjusted levels, bootstrap mean / SE / bias, draws requested / successful / failed, seed, RNG, n (24). Oracles: the frozen dual-leg 1.4 reference keys (`X14:`), never application output. ATA-102: the emmeans text "NOTE: Results may be misleading due to involvement in interactions" in the notes of `Estimated marginal means: A` / `: B` (A1, new surface `table_notes`, policy `contains_text`) and, A3, on the page between that table's title and the next table (`x14._display_notes`; also in the GUI-path contract). `x14.revision()` scores an archive under 1.4 for `--legacy` (records labelled 1.4, no 1.4.1 rows; `test_x141` checks the revision is restored). | `test_x141.Revision` / `Scoring141` (tampered typed value / covariance label / BCa limit / seed → FAIL; typed record error → FAIL; absent hypotheses / a list where a dict is declared → MISSING; duplicated interval → FAIL; note removed → FAIL, table absent → MISSING; note shown only under another table → FAIL), `Legacy040` (both 0.4.0 archives: STRICT refused, `--legacy` consistent and identical to their own summaries, `--rescore` diagnostic; a relabelled 0.4.0 archive refused). `test_x14.synthetic` extended to the new surfaces; `test_xver` message check made version-generic. **Red on 0.4.0** (`qa` of `f85b6ad` with the new test files): 1 FAIL + 7 ERROR of 9 runnable (`E:\sx_a3_work\ata\fix\red040_x141.txt`; the one passing, `test_synthetic_new_rows_pass`, is vacuous there: 1.4 has no such rows). |
| 3. emmeans elsewhere | `builders.EMM_NOTES_R` (the same capture) used by `teaching.py` (simple effects `emmeans`, conditional slopes `emtrends`: notes of those tables), `plots.py` (B-07 cell means: `sx_result$notes`, shown on the result page as "emmeans reported (plot data): …") and the lm conditional slopes (`builders._slopes`, `emtrends`: that table's notes). | Shim test (`emmeans` / `emtrends` made to emit a NOTE inside the worker session, restored afterwards): `test_f02_plot_data_…`, `test_f02_lm_conditional_slopes_…`, `test_f02_teaching_simple_effects_and_slopes_…` — note shown, nothing on stderr. Red on `f85b6ad`: all 3 fail. |
| 4. Defect note after reopen | `Project.typed_error(result)`: the session reason, else — for a typeable result without a stored record — derive the record now and report only a `TypedRecordDefect` (cached per session). **Derived, not persisted**, because the defect is a property of the program, not of the result: after the program is corrected the note disappears by itself (a persisted copy would be stale and would need a project-format change), and an ordinary refusal of an old result (e.g. computed before data identities) stays as quiet as before. Used by the Analysis Builder note and by the export notes. | `test_f01_defect_is_reported_again_after_save_and_reopen` (save → `Project.open` → reported; corrected program → no note), `test_f01_reopened_old_result_refusal_stays_quiet`, `test_f01_gui_note_after_reopening_a_project` (real page). Red on `f85b6ad`: all 3 fail. |

**Verification on `99455e4`** (pinned `git archive` export `E:\sx_a3_work\ata\fix\exp994`, real R 4.6.2):
- Application: the same 47 files (list from the pinned tree): **931 passed, 6 skipped, 0 failed** (junit 937; 6 new
  tests in `test_alpha3_ata_x14_fixes.py`, 36 there in total) — `final994_suite.txt`.
- ATA pilot A1 + A3 (offscreen), adapter 0.4.1 / ATA-CONTRACT-1.4.1, candidate source = the export:
  `E:\sx_a3_work\ata\runs\fix_994\ATA_Pilot_20261202_080854_2778eeeb.zip`. **All 24 cases pass**: ATA-001…008
  CONTRACT_PASS + GUI_PASS, ATA-R01 / ATA-R02 REFUSAL_PASS, ATA-101…114 CONTRACT_PASS + GUI_PASS. New-case checks
  **570 / 570** (517 of 1.4 + 53 of 1.4.1); ATA-108 73 / 73, ATA-109 53 / 53, ATA-102 29 / 29 with display 28 / 28
  (both note checks PASS). Old cases identical to the 0.4.0 run `6d59570a` (`cmp_old.py`: every 1.3 summary and check
  record, 55 anchors). STRICT review: **STRICT_REPLAY CONSISTENT**, 22 CONTRACT_PASS, 2 REFUSAL_PASS, A3 22 GUI_PASS,
  anchors 55 / 55 (`review_994.txt`). `--legacy` of the 0.4.0 archives: `840d64bd` LEGACY_STRICT_REPLAY CONSISTENT with
  its own outcome (1 FAIL ATA-110, 1 REVIEW ATA-102, A3 1 BLOCKED, 1 INCOMPLETE), `6d59570a` consistent, all pass.
- Adapter suite (`qa/ata_adapter`, from the export, **no wrapper**, `ATA_EVIDENCE_ZIP` = `2778eeeb`,
  `ATA_LEGACY40_ZIPS` = both 0.4.0 archives): **247 tests, OK, 36 skipped, 0 failures, 0 errors** (533 s,
  `suite_994.txt`); `test_w0d03_worker_that_cannot_start` passes without any wrapper (the controller's own error mode);
  all 11 `test_x141` tests pass including `Legacy040`. The 36 skips are the frozen-current-archive classes (not passes).

### Round 3: ALPHA3-AUD21 corrections (audit of `a893f9b`, GO-with-fixes, five P3)

Commits: `68f8cba` (application, AUD21-01 / -02 / -04 app tests), `9ea0d01` (adapter 0.4.2 / ATA-CONTRACT-1.4.2,
AUD21-03 / -05), `2aa4438`, `8aef777` (adapter tests), this report. Audit report: `E:\sx_a3_work\audit21\ALPHA3_AUDIT21_REPORT.md`
(read only; mutant definitions adapted from its `mutants21.py`).

| Finding | Correction | Tests; red on `a893f9b` / green |
|---|---|---|
| AUD21-01 defect conversion too narrow | `typed_result._defects_fail_closed` wraps the WHOLE of `typed_record` (registry configuration, `_configuration`, `test_identity`, record construction, adapter, assessment, prediction-interval statuses) and of `verify_stored`: any exception other than a typed refusal → `TypedRecordDefect` (chained). Only these function boundaries are wrapped, never a caller's slot. | `test_aud21_01_defect_anywhere_in_typed_record_fails_closed[test_identity / _configuration]`, `test_aud21_01_gui_defect_outside_the_adapter_shows_the_result[…]` (real Analysis Builder, real R): red 4 / 4 (the KeyError / TypeError escaped `add_result`; the GUI tests time out), green. |
| AUD21-02 refusal shown in session, dropped after reopen (integrator: show both, neutral) | ONE function `Project.typed_status(result)` → `("defect", reason)` / `("refusal", reason)` / None, derived from the same derivation in the session and after reopening (cached; never persisted). Page: defect = red "Typed record not created … (program defect)", refusal = grey "Typed record not available: <reason>". Export notes: "no typed record (…)" / "typed record not available (…)". Consequence (by decision): a reopened OLD result that the current version cannot type (e.g. computed before data identities) now shows the neutral note and is named in export notes. | `test_aud21_02_refusal_and_defect_same_before_and_after_reopen` (statuses AND export notes / files equal before and after save → `Project.open`), `test_aud21_02_gui_refusal_is_neutral_in_session_and_after_reopen`; round-2 tests moved to the new API. Red 2 / 2 (plus the API-renamed round-2 tests), green. |
| AUD21-03 claim files not compared | Reviewer (`review.py`): `contract_checks.json`, `gui_checks.json`, `gui_path_checks.json` of every case are read from the archive, removed from the extraction before the recomputation, and must equal the recomputed files; a difference (or a missing / extra / unparseable file) makes the replay INCONSISTENT with the file named in the detail. Applied to STRICT and `--legacy` (not `--rescore`). Versioned: adapter **0.4.2**; `LEGACY['0.4.1']` (0.4.1 manifest fields, digest `a8c3f4fb…`, contract 1.4.1, its rows only) and `LEGACY_ARCHIVES` + `2778eeeb` (SHA-256 `94c88191…`) and the auditor's `238cf614` (`1c9170e1…`). | `test_x14.ArchiveControls.test_claimed_check_files_are_compared` (T24: observed × 1.5 / displayed text edited in `contract_checks` of ATA-110, `gui_checks` of ATA-102, `gui_path_checks` of ATA-108; deleted `contract_checks` of ATA-104 → INCONSISTENT, verdict line says so). Mutant R01 (comparison removed) KILLED. Every pinned legacy archive still replays CONSISTENT with the comparison (matrix below). |
| AUD21-04 survivors | Negative tests on the genuine 0.9 fixture: SE ≠ sqrt(V_jj) (M10), seed / requested draws / stored draws ≠ request (M12, M12b), "ok" interval without a limit, "unavailable" with limits, unknown status (M14); emmeans **warning** stays a warning (status WARNING, message, not a note) and an emmeans **error** fails the analysis (M18, shim in the worker session); two bootstrap draws swapped → FAIL (A04, `test_x14.Scoring`). | Mutants (`E:\sx_a3_work\ata\fix\mut22.out`, on a copy of `9ea0d01`, one change at a time): **M10, M12, M12b, M14, M18, A04 all KILLED**. (These guards exist on `a893f9b`, so the tests pass there by design: they are mutant controls, not red tests.) |
| AUD21-05 GLM tolerances (integrator: bind in 1.4.2, p without absolute floor) | **ATA-CONTRACT-1.4.2** (additive; 1.3 / 1.4 / 1.4.1 files byte-identical): `ATA_Contract_v1_4_2.csv` (147 checks: ATA-110 75, ATA-111 72) binds every dual-leg reference key of both fits (coefficients incl. ratio and its CI, full covariance, fit table, nested interaction test) in addition to PF009, oracle `X142:` = `reference/x14/ATA_X142_glm_expected.csv` (`build_x142.py`: values **verbatim** from the frozen 1.4 reference). New class `GLM14_P` for GLM p tails (`classes_x14.klass_142`, routed before the case rule): relative 1e-7 × max(1, 2 \|ln p_ref\|) (log-p rule: \|d ln p / d ln s\| ≈ z² or x/2 ≈ 2 \|ln p\|), no absolute floor; the 1.4 `klass` and the frozen 1.4 file are unchanged. Manifest: `contract_x142_sha256`, `x142_expected_sha256`. | `test_x142`: values verbatim, only p tails reclassed, the controller loads the 1.4.2 tolerances; **mutant**: ATA-110 `coef.Workload.p` × 10 (2.13e-67 → 2.13e-66) is within the 1.4 GLM14 tolerance (abs 1e-9) and FAILS under 1.4.2 (`test_p_mutant_passed_by_the_14_tolerance_fails_under_142`). Mutants G01 (p class back to GLM14) and G02 (X142 scored with the X14 tolerance) KILLED. |

**New application finding exposed by 1.4.2 — ATA-X14-F04 (P3 proposed, owner decision): the Poisson-with-exposure
fit stops one IRLS iteration short of the score root.** With the declared control (`glm.py` `CONTROL`, epsilon 1e-11 on
the relative deviance change, = PF009's), ATA-110 converges in 5 iterations with max |score| 3.6e-10; the dual-leg
reference is the score root (1e-12). The 1.4.2 checks therefore FAIL on 12 of 75 keys: SE / z of Intervention and
Intervention:Workload (rel 1.8e-7 – 3.9e-7 > GLM14 1e-7), three covariance entries (≤ 9.0e-7), Intervention CI upper
(1.6e-7), the two log10 p (≤ 7.3e-7) and the two p (1.4e-5 – 1.8e-5 > 5.0e-6 / 8.5e-6 under the log-p rule). Every value
is still within the PF009 archive tolerances (ATA-110 73 / 73 PF checks pass), ATA-111 (Gamma) passes all 72 (its fit
reaches the score root). Probe `E:\sx_a3_work\ata\fix\probe\irls_probe.R` → `irls_probe.out` (accepted portable R
4.6.2): declared control → SE(Intervention) rel 3.91e-7, max|score| 3.55e-10; epsilon 1e-14 → rel 0, 1.0e-12; **one IRLS
restart from the converged coefficients** (same declared control, 1 iteration) → rel 0, 1.0e-12. Not changed here: it
alters production numbers of C43–C45 (and the reported iteration count); candidate fix = that one polishing iteration,
or the owner accepts the declared-control precision and the 1.4.2 GLM tolerance is re-derived from it (a new revision).
The 1.4.2 contract was NOT loosened to make the run pass.

**Verification on `2aa4438` / HEAD** (pinned `git archive` exports `E:\sx_a3_work\ata\fix\exp2aa` / `expfin`; real R 4.6.2):
- Application, the same 47 files: **946 passed, 6 skipped, 0 failed** (junit 952; `final2aa_suite.txt`).
- Pilot A1 + A3 (offscreen), adapter 0.4.2 / ATA-CONTRACT-1.4.2: `E:\sx_a3_work\ata\runs\fix_2aa\ATA_Pilot_20261202_094403_053776d7.zip`.
  ATA-001…008 CONTRACT_PASS + GUI_PASS (identical to `2778eeeb`, `cmp_old.py`, 55 / 55 anchors), ATA-R01 / R02
  REFUSAL_PASS, ATA-101…109 and 111…114 CONTRACT_PASS + GUI_PASS; **ATA-110 FAIL (A1 151 / 163, the 12 F-04 checks; A3
  display 162 / 162 PASS, GUI path FAIL on the same values)**; ATA-111 152 / 152 + GUI_PASS. STRICT review: **STRICT_REPLAY
  CONSISTENT** (with the claim-file comparison), 21 CONTRACT_PASS, 1 FAIL, 2 REFUSAL_PASS; A3 21 GUI_PASS, 1 FAIL; 55 / 55.
- Review matrix (`E:\sx_a3_work\ata\fix\matrix22.out`, reviewer 0.4.2): STRICT refuses every older archive; `--legacy`
  CONSISTENT with the archive's own outcome for 0.4.1 `2778eeeb` and `238cf614` (all pass), 0.4.0 `840d64bd` (its 1 FAIL /
  1 REVIEW) and `6d59570a` (all pass), 0.3.3 `60324b66`, `cc885940`, `ede208ad`, `22135fdd`, `dfec12bf` (its 3 BLOCKED),
  0.3.2 `340ded39`, 0.3.1 `a30a5377`.
- Adapter suite, no wrapper (`ATA_EVIDENCE_ZIP` = `053776d7`, `ATA_LEGACY40_ZIPS`, `ATA_LEGACY41_ZIPS`): **255 tests, OK, 36 skipped, 0 failures**
  (`suite_fin.txt`, export of `8aef777`; the first run on `2aa4438`, `suite_2aa.txt`, had 1 failure — the new claim-file
  control's own tamper did not change `gui_checks.json`, whose observed values are displayed TEXT; fixed in `8aef777`, the
  reviewer was right). `test_w0d03`, `test_x141.*`, `test_x142.*` (incl. `Legacy041` on both 0.4.1 archives) pass; the 36
  skips are the frozen-current-archive classes (not passes).

### Round 4: ATA-X14-F04 disposition (integrator decision) — adapter 0.4.3, ATA-CONTRACT-1.4.3

**ATA-X14-F04: accepted precision of the declared control (integrator decision, owner informed).** The approved GLM
method is native R `glm()` with the declared control `glm.control(epsilon = 1e-11, maxit = 200)` (`analysis/glm.py`
`CONTROL`), which reproduces the approved PF009 archive; production GLM numbers are NOT changed. The convergence criterion
and the reported iteration count (`Model fit.iterations`, `converged`) are part of the declared method: a result is
"the declared IRLS stopping point", not the exact score root, and is verified to the precision that criterion guarantees.

**ATA-CONTRACT-1.4.3** (commit `a92ce43`, adapter **0.4.3**) = 1.3 + 1.4 + 1.4.1 unchanged + `ATA_Contract_v1_4_3.csv` IN
PLACE OF the 1.4.2 GLM file (1.4.2 stays byte-identical, SHA-256 `5fbaf59c…`, pinned in `test_x143`, and is used to
replay 0.4.2 archives with `--legacy`: `LEGACY['0.4.2']`, digest `84982571…`, archive `053776d7` pinned). Same 147 keys,
surfaces and selectors as 1.4.2; oracle `X143:` = `reference/x14/ATA_X143_glm_expected.csv` (values verbatim from the
frozen 1.4 reference).

**Derivation (not tuned to the application).** `reference/x14/derive_x143_glm_tolerance.R` (accepted portable R 4.6.2,
the exact SX003 member, SHA-256 `c5a21c73…`) runs every full and reduced model of ATA-110 / ATA-111 under the DECLARED
control from 7 plausible starts (glm's default, zero, intercept-only rate / mean, score root × 0.9 / 0.99 / 1.01 / 1.1)
plus one extra IRLS iteration from the default stopping point, all converged (iterations 1–6, `derive_x143_output.txt`),
and records per key the largest distance to the score root (`x143_glm_declared_spread.csv`, 135 keys). `build_x143.py`:
for the families the stopping point moves (SE, z / t, p, log10 p, CI, ratio CI, covariance, term-test p / log10 p) the
tolerance is **relative 10 × that spread (safety factor 10)**, used only where it is wider than the 1.4.2 tolerance (class
`GLM_DECL`, 30 keys); every other key — B, ratio, deviance, Pearson χ², log-likelihood, AIC / BIC, the term statistic, and
all keys whose spread stays inside the 1.4.2 tolerance — keeps its 1.4.2 class (GLM14 1e-9 + 1e-7·|e|, GLM14_P, EXACT).

Derived bounds (relative) and the application's use of them (pilot `01b442ae`, |app − reference| / allowed):

| Case | Key | Spread (worst start) | Bound = 10 × spread | App error | Used |
|---|---|---|---|---|---|
| 110 | coef.Intervention.se / .z | 9.05e-7 (null rate) | 9.05e-6 | 3.91e-7 | 0.043 |
| 110 | coef.Intervention.p | 4.20e-5 | 4.20e-4 | 1.82e-5 | 0.043 |
| 110 | coef.Intervention.log10_p | 1.69e-6 | 1.69e-5 | 7.30e-7 | 0.043 |
| 110 | coef.Intervention.ci_low / ci_high | 2.04e-7 / 3.71e-7 | 2.04e-6 / 3.71e-6 | 8.8e-8 / 1.6e-7 | 0.043 |
| 110 | coef.Intervention.ratio_ci_low / high | 9.64e-8 | 9.64e-7 | 4.2e-8 | 0.043 |
| 110 | coef.Intervention:Workload.se / .z | 6.48e-7 (zero) | 6.48e-6 | 1.78e-7 | 0.028 |
| 110 | coef.Intervention:Workload.p / log10_p | 5.24e-5 / 1.24e-6 | 5.24e-4 / 1.24e-5 | 1.44e-5 / 3.4e-7 | 0.028 |
| 110 | coef.Intervention:Workload.ci_low / high, ratio CI | 1.82e-7 / 1.16e-7, 5.5e-8 | 1.82e-6 / 1.16e-6, 5.5e-7 | ≤ 5.0e-8 | 0.028 |
| 110 | coef.Workload.se / .z / p / log10_p | 6.37e-8 / 6.37e-8 / 1.92e-5 / 1.25e-7 | 6.37e-7 / 6.37e-7 / 1.92e-4 / 1.25e-6 | ≤ 1.4e-6 | 0.007 |
| 110 | coef.(Intercept).log10_p | 1.77e-8 (default) | 1.77e-7 | 1.77e-8 | 0.100 |
| 110 | vcov Intervention·Intervention / ·Intervention:Workload | 1.81e-6 / 2.07e-6 | 1.81e-5 / 2.07e-5 | 7.8e-7 / 9.0e-7 | 0.043 |
| 110 | vcov Intervention:Workload·Intervention:Workload | 1.30e-6 | 1.30e-5 | 3.6e-7 | 0.028 |
| 111 | coef.Intervention:Workload.t / p / log10_p / ci_low / ci_high | 9.05e-8 / 5.97e-8 / 1.09e-7 / 3.59e-8 / 2.0e-8 (root ±1 %) | 9.05e-7 / 5.97e-7 / 1.09e-6 / 3.59e-7 / 2.0e-7 | ≤ 1.9e-16 | 0.000 |

(Full table: `ATA_X143_glm_expected.csv`, `x143_glm_declared_spread.csv`.) The application uses at most 10 % of any bound
(its run is the "default start" case of the derivation, so its error is within the measured spread by construction; the
safety factor covers other starts / data orderings, not the application).

**Mutants** (`test_x143`): a value 10 × the bound away from the reference FAILS for every one of the 30 `GLM_DECL` keys
(`test_ten_times_the_bound_fails_every_declared_key`); the earlier ATA-110 `coef.Workload.p` × 10 still FAILS under 1.4.3
(bound 1.9e-4 relative; `test_p_times_ten_still_fails`); the 1.4.2 mutant tests still pass under revision 1.4.2.

**PF009 comparison** (`x143_tolerance_vs_pf009.csv`, 142 keys bound by both): PF009 allows MORE than 1.4.3 in 120 keys
(10–3460 ×: B, ratio, fit, deviance, the archive's absolute 1e-7 on covariances of ~1e-4…1e-3, all ATA-111 p) — there the
tighter 1.4.3 binding governs, so PF009 widens nothing. On the 30 `GLM_DECL` keys PF009 is tighter than the derived bound
for 13 (down to 0.038 ×: the p and SE of Intervention / Intervention:Workload of ATA-110) and looser for 17 (ATA-110 at most
7.1 ×, SE of Workload; ATA-111 interaction t / p / log10 p / CI 1.3–77 ×). Since every one of these keys is bound by BOTH
files, the effective tolerance is the tighter of the two; the PF009 archive tolerance never relaxes a check. Where PF009 is
tighter than the derived bound it still passes because the application uses glm's default start (the PF009 convention).

**Verification on `a92ce43`** (export `E:\sx_a3_work\ata\fix\expa92`): application code unchanged since `2aa4438` (only
`qa/` and this report), so the 47-file set was not re-run (946 passed, 6 skipped on `2aa4438`).
- Pilot A1 + A3: `E:\sx_a3_work\ata\runs\fix_a92\ATA_Pilot_20261202_101752_01b442ae.zip`: **all 24 cases pass**
  (ATA-001…008 and ATA-101…114 CONTRACT_PASS + GUI_PASS, ATA-R01 / R02 REFUSAL_PASS); new-case checks **717 / 717**
  (ATA-110 163 / 163, ATA-111 152 / 152); old cases identical to `053776d7` (55 / 55 anchors).
- STRICT review: **STRICT_REPLAY CONSISTENT**, 22 CONTRACT_PASS, 2 REFUSAL_PASS, A3 22 GUI_PASS, 55 / 55. Legacy matrix
  (`matrix23.out`): STRICT refuses every older archive; `--legacy` CONSISTENT with its own outcome for 0.4.2 `053776d7` (its
  ATA-110 FAIL under 1.4.2), 0.4.1 `2778eeeb` / `238cf614`, 0.4.0 `840d64bd` / `6d59570a`, 0.3.3 ×5, 0.3.2, 0.3.1.
- Adapter suite (no wrapper; `ATA_EVIDENCE_ZIP` = `01b442ae`, `ATA_LEGACY40/41/42_ZIPS`): **261 tests, OK, 36 skipped, 0 failures**
  (`suite_a92.txt`; incl. `test_x143` 6 / 6 + `Legacy042`, `Legacy040` / `Legacy041`, `test_w0d03`; the 36 skips are the
  frozen-current-archive classes, not passes).

### Not done / open

- Physical-display run and frozen QA build (offscreen, source mode only); the 36 frozen-current-archive skips of the
  adapter suite need an Alpha.3 QA build with the 0.4.3 seam.
- Re-audit of this round (DP-01).
