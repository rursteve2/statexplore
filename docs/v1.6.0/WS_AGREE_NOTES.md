# Workstream C (agree) — rater agreement, ICC and measurement error (A01–A09)

Branch `v16/agree` (from `dev/v160` 879dcf1; merged `v16/infra` once for the registration hooks, as allowed).
Binding followed: `docs/v1.6.0/binding/CONTRACTS.md` §0 and §3, `ROUTE_ROSTER.csv` workstream-C rows, `PF_ALLOCATION.md`
PF109/PF110, OWN-160-09 (A06 conditional). Deviations and additions are listed explicitly below.

## 1. Files

| Area | File (all new unless marked) |
|---|---|
| Engine (R builders, typed refusals, specs, registry records, typed 0.12 bodies) | `src/statexplore/analysis/agreement.py` |
| R helper library (direct formulas, base R / stats) | `src/statexplore/analysis/agreement_r.py` |
| Registration (hooks: ANALYSIS_SPECS, CAPABILITIES, NEW_KEYS, TYPED_KINDS, VIZ_ADAPTERS, SIM_IDS, EDU_CODE_ROUTES, REFUSALS, GUI_PAGES); single source of the refusal / flag texts | `src/statexplore/extensions/ws_agreement.py` |
| Visualizations (payloads from stored values) | `src/statexplore/viz/agreement_viz.py` |
| GUI: Agreement workspace (+ heat-map tables, QPainter canvas for hline / pointrange) | `src/statexplore/gui/pages/agreement.py` |
| 'Your analysis in R' (T04) | `src/statexplore/export/edu_code_routes/agreement.py` |
| Teaching simulation SIM13 (T02) | `src/statexplore/teaching_library/sim_agreement.py` |
| Teaching lessons / exercises / references (T01) | `src/statexplore/teaching_library/data/lessons/method.A01..A09.json`, `data/exercises/agreement.json`, `data/references/agreement.json` |
| Fixtures | `tests/fixtures/v160/PF109_agreement/`, `tests/fixtures/v160/PF110_icc_ba/` (+ `mc/`) |
| Tests | `tests/test_v160_agree.py`, `tests/test_v160_agree_integration.py` |

**Files touched outside this area (merge risk):**
- `src/statexplore/analysis/framework.py` — additive field `AnalysisSpec.many_levels_ok` (default `()`), used in
  `validate` (a rater-identifier slot may have many categories). Behaviour of every existing spec is unchanged.
- `src/statexplore/teaching_library/simulate.py` — 6 lines appended at the end registering SIM13 into `CATALOG` /
  `_RUNNERS` from `sim_agreement.py` (the infra hook covers SIM ids only; implementations still live in the catalog).
  Owner J/H: may move this into a catalog hook.
- `src/statexplore/teaching_library/data/manifest.json` — regenerated with `tools/teach_library_manifest.py` (lists
  every library file's SHA-256; regenerate again at merge).
- `analysis/agreement.py` adds the two long-format keys to `framework.HANDLES_REPEATED` at import (no edit of the
  shared file; these routes model repeated rows per subject themselves).

## 2. Pinned contract per requirement (before code)

General: production uses only base R / stats (lme4 for A06/A08); irr / irrCAC / psych are oracle-only. Category
identity = typed category codes; the category set is the union of the rater variables' declared categories in the
first rater's declared order (others' extra codes appended); weighted routes refuse rater variables whose declared
orders conflict (AnalysisInputError, never re-ordered). Bootstrap = subject (unit) resampling, percentile (quantile type
7), `set.seed(seed, kind = "L'Ecuyer-CMRG", normal.kind = "Inversion", sample.kind = "Rejection")`, replicate b =
`sample.int(n, n, TRUE)`; invalid replicates counted (never redrawn); > 5 % invalid withholds the interval with a flag.
Refusals: typed (`[id] reason … Alternative: …`), option-level ones raised before R (`AgreementRefusal`), data-level ones
in R (`sx_ag_refuse`) or as a partial refusal (A01 degenerate chance keeps the descriptive tables); `agreement.run` /
`finalize` give status INVALID + `values["refusal"] = {id, reason, detail, alternative, kind}`. No universal cut-offs.

| Req | Estimand / defaults / refusals |
|---|---|
| A01 | Percent agreement p_o over complete pairs (n_pairs, excluded counted, flag `a01.kappa.missing_pairs`); confusion matrix with margins over the union of declared categories; Cohen κ = (p_o − p_e)/(1 − p_e) with agreement weights (identity; linear 1 − \|i−j\|/(K−1); quadratic 1 − (i−j)²/(K−1)²; custom validated K×K symmetric, diag 1, [0,1]); SE: FCE (1969) non-null (Wald CI), null variance for the z test; optional subject bootstrap B = 2000 (roster: percentile). Refusals `a01.kappa.degenerate_chance` (1 − p_e ≤ 1e-12; partial refusal), `a01.kappa.weights_nominal`, `a01.kappa.custom_weights_invalid`. |
| A02 | Fleiss (1971) κ with the same number m ≥ 2 of ratings per subject (rows without ratings excluded, counted); FNL (1979) null SE z test; category κ_j (undefined → missing for p_j ∈ {0,1}); CI subject bootstrap. Light (1971) = unweighted mean of pairwise Cohen κ over fully crossed raters (per-pair n shown). Pairwise agreement matrix (A04.agreement_matrix.pairwise) on pairwise-available subjects. Refusals `a02.fleiss.varying_raters`, `a02.light.not_crossed`, `a02.fleiss.weighted`; **added** `a02.fleiss.degenerate_chance`. |
| A03 | Krippendorff α from the coincidence matrix of pairable values (units with ≥ 2 ratings; pairs weighted 1/(m_u − 1)); distances nominal, ordinal (Krippendorff 2011 rank-based on pairable marginals), interval, ratio; unit bootstrap percentile. Gwet AC1 / AC2 (Gwet 2014; units with ≥ 1 rating; agreement from units with ≥ 2; q = declared categories; AC2 weights by category POSITION: linear, quadratic, ordinal (irrCAC definitions)); Gwet (2008) variance conditional on raters, t(n−1) CI, upper bound capped at 1 (uncapped shown in the note), two-sided t p (irrCAC prints one-sided). Refusals `a03.kripp.distance_unverified` (circular, bipolar), `a03.undefined_expected` (D_e = 0), `a03.gwet.weights_nominal`; **added** `a03.kripp.ratio_negative`. |
| A04 | Kendall W = 12S/(m²(n³−n) − mΣT), average ranks within rater; χ² = m(n−1)W, df n−1; W without correction shown. Refusals `a04.kendall.incomplete`, `a04.kendall.all_tied`. |
| A05 | Balanced complete wide table; MSR, MSC, MSE (residuals computed directly), MSW; McGraw & Wong forms ICC(1)/ICC(k) one-way, ICC(A,1)/(A,k), ICC(C,1)/(C,k); random and mixed share point formulas, labels state the universe and the Shrout & Fleiss equivalent; CIs exact F (one-way, consistency), approximate Satterthwaite-type (absolute agreement; average-measure bounds by Spearman–Brown of the single-measure bounds = psych); F test of ICC = 0; negative estimates kept (flag `a05.icc.negative`, added); all ten forms shown on the same data. Refusals `a05.icc.oneway_consistency`, `a05.icc.unbalanced`, `a05.icc.zero_variance`, `a05.icc.ambiguous_universe` (two-way without declared universe). |
| A06 | ICC_vc from lme4 REML: one-way (1\|s); crossed (1\|s)+(1\|r) agreement σ²_s/(σ²_s+σ²_r+σ²_e) or consistency σ²_s/(σ²_s+σ²_e); fixed raters y ~ r + (1\|s) (consistency only); average ICC_vc(k) only with equal k. CI parametric bootstrap `bootMer(use.u = FALSE)`, B = 1000, percentile, seeded (L'Ecuyer); refits with a convergence message other than the singular note are invalid (counted); singular → flag `a06.icc.vc.singular`. Test–retest (A06.test_retest.*): balanced → A05 table with "occasions" labelling and an occasion-mean shift table (paired t vs the first occasion); unbalanced → the VC route with "occasions" option. Refusals `a06.icc.vc.average_unbalanced`, `a06.icc.vc.disconnected` (bipartite components). |
| A07 | d = B − A (declared), pair mean x; bias, SD, LoA = bias ± z·SD (z = qnorm of the declared level); bias CI t(n−1); limit CIs exact (Carkeet 2015: noncentral t, df n−1, ncp z√n; integrated exactly, valid beyond R's ncp 37.62 limit) default, approximate (B&A 1999 SE with t multiplier) option; proportional bias (d on m) and heteroscedasticity (\|d\| on m) OLS diagnostics only; Shapiro–Wilk on d; regression-based limits (B&A 1999 §3.2) only when chosen; log ratio with back-transformed ratio limits. Refusals `a07.ba.log_nonpositive`, `a07.ba.repeated_rows` (declared subject or dataset ID role repeats). |
| A08 | Long format (subject, A, B per row). true_constant (B&A 2007: Var = Var(d̄_i) + (1 − mean 1/m_A) s²_wA + (1 − mean 1/m_B) s²_wB; replicates need not be paired); true_varies (paired: one-way ANOVA of d, s²_b = (MSB − MSW)/λ, λ = (N² − Σm_i²)/((n−1)N), negative s²_b set to the boundary 0 with flag `a08.ba.negative_component` (added)); LMM d ~ 1 + (1\|subject) REML. Cluster (subject) bootstrap percentile for bias and both limits. Refusals `a08.ba.unpaired_replicates`, `a08.ba.target_undeclared` (only "single measurement by each method" supported). |
| A09 | Lin CCC with n denominators, Fisher-z CI with Lin's (1989) variance (withheld with a stated reason when CCC = ±1 or r undefined); Pearson r separately (cor.test); SEM = SD√(1 − rel) (declared rel in [0,1] and its source required) or √MSE of the subjects × occasions ANOVA; MDC = z√2·SEM. Refusals `a09.ccc.degenerate`, `a09.ccc.repeated`, `a09.sem.invalid_reliability`, `a09.mdc.as_mcid` (label text guard). |

Bootstrap-withheld flags (CONTRACTS §0 "family's *.unstable_bootstrap"): `a01.kappa.unstable_bootstrap`,
`a02.unstable_bootstrap`, `a03.unstable_bootstrap`, `a06.icc.vc.unstable_bootstrap`, `a08.unstable_bootstrap` (added ids).

## 3. GUI surfaces

`Agreement` workspace (sidebar after Analysis Builder; `gui/pages/agreement.py`): route choice (10 analyses), slot
widgets, options from the spec, Run; refusals shown with id, reason and alternative (RefusalNote on Run); Result tab
(standard result view), Matrices tab (confusion / coincidence / pairwise-κ heat-map tables, numbers via numfmt), and one
plot tab per payload: Bland–Altman plot (points, bias, limits, dashed CI bounds of bias and each limit, regression lines
if chosen), ICC forms with intervals, pairwise κ bars. The ten specs are also in the Analysis Builder (generic form; a
data-level refusal there shows as the R message with the id, reason and alternative). Integrator: the page can be
embedded as the Agreement tab of the Reliability & Agreement workspace (workstream B's `gui/pages/reliability.py`).

## 4. Tests (exact node ids; all pass on the branch)

`tests/test_v160_agree.py` (106 incl. parametrisation): `test_A01_cohen_unweighted_numpy_and_native`,
`test_A01_percent_agreement_confusion_matrix_and_missing_pairs`, `test_A01_weighted_kappa_ordinal`,
`test_A01_reversed_levels_adverse`, `test_A01_ci_subject_bootstrap_bootfix`, `test_A01_refuse_degenerate_chance`,
`test_A01_refuse_weights_on_nominal`, `test_A01_refuse_custom_weights_invalid`, `test_A01_unstable_bootstrap_interval_withheld`,
`test_A02_fleiss_fixed_count_and_category`, `test_A02_light_mean_pairwise_and_A04_agreement_matrix`,
`test_A04_agreement_matrix_pairwise_n_with_missing`, `test_A02_fleiss_bootstrap_bootfix`,
`test_A02_refuse_varying_raters_light_not_crossed_and_weighted`, `test_A02_refuse_degenerate_chance_and_A03_ratio_negative`,
`test_A03_kripp_missing_raters_coincidence`, `test_A03_kripp_2011_worked_example`, `test_A03_kripp_bootstrap_bootfix_units`,
`test_A03_gwet_ac1_ac2`, `test_A03_prevalence_skew_kappa_vs_ac1`, `test_A03_refusals`, `test_A04_kendall_w`,
`test_A04_refuse_all_tied_and_incomplete`, `test_A05_icc_forms_mcgraw_wong` (3 cases × 5 forms × 2 units),
`test_A05_agreement_vs_consistency_scale_offset`, `test_A05_negative_retained`, `test_A05_refusals`,
`test_A06_test_retest_occasions_balanced`, `test_A06_icc_vc_crossed_and_fixed`,
`test_A06_icc_vc_oneway_unbalanced_and_balanced_equals_anova`, `test_A06_bootstrap_seeded_reproducible`,
`test_A06_singular_reported`, `test_A06_refusals`, `test_A07_bias_loa_and_distinct_cis`,
`test_A07_approximate_loa_ci_and_level`, `test_A07_log_ratio_backtransform_and_regression_loa`, `test_A07_refusals`,
`test_A08_repeated_measures_loa`, `test_A08_cluster_bootstrap_bootfix`, `test_A08_refusals`,
`test_A08_negative_between_component_flagged_boundary`, `test_A09_ccc_and_pearson_separately`,
`test_A09_ccc_refusals_and_withheld_ci`, `test_A09_sem_mdc_from_reliability_and_residual`,
`test_A09_refuse_invalid_reliability`, `test_A09_refuse_mdc_as_mcid`, `test_A_refusal_catalogue_covers_roster`.

`tests/test_v160_agree_integration.py` (24): `test_A_registration_hooks`, `test_A_typed_record_schema_012`,
`test_A07_bland_altman_payload_is_the_stored_numbers`, `test_A05_icc_interval_display_and_A04_pairwise`,
`test_A_gui_agreement_workspace_runs_kappa_and_shows_heat_map`, `test_A_gui_refusal_shows_id_reason_alternative`,
`test_A07_gui_bland_altman_canvas_draws_stored_marks`, `test_T04_agreement_route_agrees_in_fresh_R` (14 cases, CF
1e-10 incl. seeded bootstrap, bootMer and cluster bootstrap intervals), `test_T04_large_n_exact_limits_are_labelled_different_method`,
`test_T02_sim13_icc_simulation_truth_and_coverage`, `test_A_gui_page_is_registered_in_the_main_window_sections`.

Oracles (independent of the production R code): PF109/PF110 `expected_numpy.csv` (explicit-loop numpy/scipy
formulas; dense-matrix REML; noncentral t by scipy/Boost and by quadrature; exact rational moments for CCC) and
`expected_native.csv` (fresh Rscript: irr 0.85, irrCAC 1.4 (oracle library), psych::ICC / cohen.kappa, lme4,
stats::qt(ncp), shapiro.test); Krippendorff (2011) published values; BOOTFIX: the bootstrap index matrices are
regenerated by a separate Rscript from the recorded seed and the statistic recomputed in numpy. Oracle-vs-oracle was
checked before any app run (README of each fixture). Tiers: EXACT counts; CF 1e-10 closed forms; SF 1e-7 for F /
noncentral-t interval endpoints; PAR 1e-3 for REML (SD scale) and ICC_vc; OBJ for the REML criterion.

Controls: positive (all fixtures), boundary (one rater constant → κ = 0 with z undefined; perfect CCC → CI withheld;
singular VC; reversed category order), adverse/refusal (every roster refusal id + the added ids).

**Red/green:** all features are new (no correction of inherited behaviour); green runs are saved under
`E:\sx_v160_work\agree\evidence\`. One inherited-test interaction was found and fixed on the new side
(`test_alpha3_audit2_3.py::test_aud8_03_effect_size_spellings_find_exactly_the_anova_family`: the word "ANOVA" in the
ICC description made the Analysis Builder's effect-size search list the ICC; description reworded).

## 5. MC calibration (tests/fixtures/v160/PF110_icc_ba/mc/, protocol committed before the runs)

| Id | Result | Verdict |
|---|---|---|
| MC-A07-EX20 lower / upper | 0.9455 / 0.9435 (MCSE 0.0049) | PASS |
| MC-A07-EX50 lower / upper | 0.9405 / 0.9470 | PASS |
| MC-A07-AP20 / AP50 (info) | 0.9385–0.9440 | informational |
| MC-A05-A1 (ICC(A,1) approximate CI) | 0.9535 | PASS |
| MC-A05-C1 (ICC(C,1) exact CI) | 0.9505 | PASS |
| MC-A08-FULL (true_varies upper limit, cluster bootstrap percentile, 24 subjects, B = 300, R = 2000) | 0.8900 (MCSE 0.0049, z = -12.3; 0 withheld; raw `mc/full_a08.csv`) | **FAIL** (under-coverage) |
| MC-A06-FULL (crossed ICC_vc(A,1) bootstrap, R = 2000) | see §8 | see §8 |

## 6. Education code (T04) status per route

All ten routes are `EXACT_EQUIVALENT` (base-R formulas, lme4 for A06/A08; comments name irr / irrCAC / psych as CRAN
equivalents, not bundled), verified in a fresh `Rscript --vanilla` with the bundled library at CF 1e-10, including the
seeded bootstrap / bootMer / cluster-bootstrap intervals. Exception: A07 exact limit intervals with z√n > 37.62 are
`EQUIVALENT_ESTIMAND_DIFFERENT_METHOD` (R's `qt(ncp =)` is approximate there; tested).

## 7. Owner decisions / integrator items

- **T06 worked examples (structural conflict, NEEDS integrator/J):** `tests/test_v150_teach_examples.py::
  test_T06_every_registry_analysis_has_a_worked_example` requires a worked example for every registry key, while
  `test_T06_shipped_expected_equals_native_R_reference` and the byte-pinned datasets tie `examples.EXAMPLES` and
  `data/examples_expected.json` to the v1.5.0 fixture `tests/fixtures/v150/V15-PF14/`. Any new registry key (this
  workstream and B, D, …) fails one of the two unless the v1.5 fixture is edited, which the rules forbid. Proposal: a
  versioned v1.6.0 example registry (`examples_v160`, fixture `tests/fixtures/v160/PF127/`) with its own expected file,
  and the v1.5 test restricted to the v1.5 keys. Until then the first test fails for the agreement keys (and for the other
  workstreams' keys).
- **Registers / docs:** `tests/test_v150_docs.py::test_V151_docs_v150_registers_are_history_not_regenerated` and the
  `tests/test_v151_docs.py` register / src-digest tests fail for ANY source change (also on `v16/infra`); the integrator
  regenerates the registers.
- **A08 interval calibration FAILED — NEEDS-OWNER.** The A08 point estimates (bias, SD, limits) match the
  independent oracles, but the cluster-bootstrap percentile interval of the limits under-covers (0.890 for a nominal 0.95
  at 24 subjects, z = -12.3). A08 is not in the OWN-160-09 pre-approved list, so the fallback is an owner decision.
  Options: (a) ship the A08 point estimates and withhold the limit intervals with a typed flag
  (recommended short term); (b) replace the interval method (e.g. BCa, or an MOVER / delta-method interval for the
  variance components), then run a new predeclared calibration; (c) ship A08 as a typed refusal. Nothing has been
  changed yet: the route still reports the percentile interval, and its lesson is marked "conditional".
- **A06 VERIFY gate (OWN-160-09):** MC-A06-FULL (R = 2000) was still running when this report was written: a
  pinned-source snapshot of commit 9d13e7f, with output in `E:\sx_v160_work\agree\mc_full\full_a06.csv` and the log
  `mc_full_a06.log`. If it fails, A06 unbalanced ships as the typed refusal with the evidence. That needs a route-level
  switch in the registry, made by the integrator.
- `unsupported.reliability_efa` lesson still says agreement is "not in 1.5"; workstream J (or the integrator) should
  update it once B, C and D land (shared lesson).
- `simulate.py` registration of SIM13 (6 lines) and the SIM id choice `SIM13` (B uses SIM12) — check at merge.

## 8. Proposed kit / ATA / PF checks

- PF109 / PF110 as committed (generator, seeds, expected, native references) become PF v0.18.0 campaigns; the MC
  campaign driver `mc/mc_closed.py` (closed forms) and `mc/mc_pilot.py` (application route through the worker).
- Kit cases: one per GUI surface of the Agreement workspace (κ with weights and heat map; Fleiss refusal on varying
  raters; ICC with undeclared universe → refusal; Bland–Altman plot marks; SEM with an MCID label → refusal).
- ATA: the agreement kinds are new (no frozen inherited output shapes touched); add contracts for the ten tables
  named in `agreement.MAIN_TABLE` / the table names in §2.

## 9. Residual limitations

- Gwet AC1/AC2 use the category POSITION for linear weights (irrCAC uses numeric category values when they are
  numeric); declared order defines the distance. Documented in the lesson and here.
- Light's κ requires complete crossing (refused otherwise) instead of a pairwise-available variant.
- Krippendorff interval/ratio on text categories is refused (needs numeric values).
- The Analysis Builder path (generic) does not call `agreement.finalize`: data-level refusals appear as a FAILED result
  whose message carries the id, reason and alternative; the Agreement workspace shows them as typed refusals.
- A08 bootstrap and A06 bootMer are slow for large designs (default B 2000 / 1000).

## Addendum (integrator, 2026-12-14 22:25): MC-A06-FULL result
The predeclared A06 coverage calibration finished: coverage 0.9494 over 1,998 valid replicates (2 withheld by the
predeclared invalid-replicate rule), MCSE 0.0049, z = -0.11 against nominal 0.95 -> PASS. A06 unbalanced/crossed
variance-component ICC ships as implemented (no OWN-160-09 refusal). Raw evidence committed:
`tests/fixtures/v160/PF110_icc_ba/mc/full_a06.csv` and `mc_full_a06.log` (source snapshot per
`E:\sx_v160_work\agree\mc_full_commit.txt`).

## Addendum (integration workstream ifix, 2026-12-15): A08 interval, OWN-160-16 — MOVER calibrated, PASS
- **Decision implemented:** OWN-160-16 (implement a MOVER interval with a new predeclared calibration; ship it if it
  passes). The variant is pinned in `tests/fixtures/v160/PF110_icc_ba/mc/PROTOCOL.md` amendment 2, committed (c0d215a)
  BEFORE the production code (7c39fc7) and before the run: Zou (2013), Stat Methods Med Res 22(6):630-642, MOVER
  (Zou & Donner 2008) applied to the UNCHANGED Bland & Altman (2007) 'true value varies' estimates (bias = mean of all
  paired differences; sigma2 = max(s2_b, 0) + MSW). Bias t(n - 1) with SE^2 = max(s2_b, 0) sum m_i^2 / N^2 + MSW / N;
  variance by MOVER of MSB / lambda (chi-square n - 1, approximate for unequal m_i) and (1 - 1/lambda) MSW (chi-square
  N - n); exact chi-square interval of MSW at the boundary; limits by MOVER of the bias and z SD. Identical to Zou's
  subject-mean formulation in balanced designs (tested).
- **Calibration MC-A08-MOVER** (design identical to MC-A08-FULL: 24 subjects, 1-4 paired replicates, seeds 1608001 + r,
  application route through the R worker from a pinned source snapshot of 7c39fc7, R = 2000, one R process):
  upper limit coverage **0.9530** (MCSE 0.0049, z = +0.62), lower limit **0.9560** (z = +1.23), 0 withheld ->
  **PASS** (criterion: both within 3 MCSE, <= 5 % withheld). Informational: bias coverage 0.9450 (z = -1.03); misses
  split 55 / 39 (upper) and 39 / 49 (lower) below / above. Raw: `mc/full_a08_mover.csv`, log `mc/mc_full_a08_mover.log`.
- **Shipped:** option `interval` of `agree_ba_repeated`: `mover` (default) | `cluster_bootstrap` (still available,
  every result flagged `a08.ci.bootstrap_uncalibrated` and the table note says NOT CALIBRATED). MOVER is calibrated only
  for true_varies: with true_constant / lmm and `interval = mover` the interval is withheld with flag
  `a08.mover.unverified_method` (point estimates shown); no replicates (N - n < 1) or lambda < 1 -> withheld,
  `a08.mover.undefined`. New flag ids declared in `extensions/ws_agreement.py`. `values.agreement.interval_method`
  records the method. Capability text, education code (`edu.agree_ba_repeated`: MOVER code verified in a fresh R at
  CF 1e-10), lesson `method.A08` (version 2, status supported, Zou references) updated.
- **Tests:** `tests/test_v160_ifix_a08.py` (numpy oracle of the pinned formulas, Zou balanced formulation, boundary
  exact chi-square, withheld / flag cases, bootstrap label, fresh-R education code, MC re-scoring from the raw file).
  Red on dev/v160 884d4d4 (`E:\sx_v160_work\ifix\redgreen\red_baseline_884d4d4.txt`), green on the branch.
- **Workstream test adjusted (documented):** `tests/test_v160_agree.py::test_A08_cluster_bootstrap_bootfix` now selects
  `interval = "cluster_bootstrap"` explicitly so its BOOTFIX check keeps covering the bootstrap (the default changed by
  the owner decision); assertion unchanged. `test_v160_agree_integration.py::test_T04_agreement_route_agrees_in_fresh_R
  [ba_repeated_varies]` unchanged: with the new default it now verifies the MOVER education code.
