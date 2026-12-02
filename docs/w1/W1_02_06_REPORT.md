# W1.02 (remainder) and W1.06 — implementation report

Branch `a3/stats` (worktree `E:\sx_a3_dev_stats`), base `7d4353e` (dev/alpha3 after ALPHA3-AUD8 corrections).
Implementation role only; nothing here is audited. Status vocabulary of the ledger: everything below is
**IMPLEMENTED** (code + red/green tests), feature status `implemented_unverified`; nothing is VERIFIED_SUPPORTED.

Commits (in order): `fceb45c` effect library + ANOVA family (C05-C10) · `75b810f` C11 / C12 · `2790982` C15-C18 /
C17 · `ed0b0ec` C40-C42 · `7b0e5d0` 2 x 2 / GLM effect catalogue, persistence fix for the new kinds.

## 1. What was built

### 1.1 Effect library (W1.06) — `src/statexplore/core/effects.py`

* `EffectDef` (moved here from the registry, re-exported by `core.registry` with `FeatureStatus`) now carries, besides
  the original measure / estimand / denominator / orientation / CI method / CI status: `effect_id`, `hypothesis`
  (the hypothesis / contrast / estimand it belongs to), `signed`, `null` (ratio = 1, enforced), `scale`,
  `correction`, `ci_scale` (`direct | log | fisher_z | noncentral_t | noncentral_f | none`), `ci_reason` (mandatory
  whenever the interval is not offered — enforced at construction), parameter-space `bounds`,
  `negative_estimate_possible`, `limitations`, `version`.
* Catalogue `EFFECTS` (44 entries), one per effect / estimand: C01-C04 d / g / d_z (pooled, one-sample, **unpooled
  Welch as its own estimand**, paired d_z — no universal d from t); C05 eta² (noncentral-F interval, PF026 convention)
  and omega² (no interval, reason); C06 Welch eta² approximation (retained legacy, labelled; no omega² from Welch F);
  partial / generalized eta² bound to the term's tested hypothesis (SS type / error stratum); C10 EMM differences;
  C06 Welch pairwise differences; C11 B, standardized refit beta (no interval, reason), R², adjusted R²; C12 ΔR²,
  partial R², incremental f²; C15 Pearson r (Fisher z), C16 Spearman, C18 Kendall tau-b (no interval, reasons),
  C17 partial Pearson (Fisher z, n − 3 − k) / partial Spearman (no interval); C40 OR, C41 cumulative OR, C42 RRR (log
  scale), McFadden / Tjur pseudo-R² (labelled not ordinary R²); 2 x 2 / two-proportion RD, RR (Katz), OR (Woolf and
  conditional MLE), phi, Cramér's V; GLM rate / mean ratios; the W1.03 rank / categorical effects (Cohen's w, matched
  rank-biserial, PS, rank-biserial, epsilon², Kendall's W) with their definitions unchanged. The registry now refers
  to catalogue entries (identical values for every pre-existing EffectDef).
* `typed_effect(defn, estimate, low, high, …)` builds the typed effect record (definition, hypothesis, direction,
  null, scale, denominator, correction, CI method / scale / status / reason, library + definition version) and
  enforces: negative unbiased estimates (omega², epsilon², adjusted R²) **kept and labelled**, never truncated;
  estimates outside the parameter space refused (eta² < 0); ratio estimate / bound ≤ 0 refused, ratio intervals
  recorded on the **log scale** they are computed on (`ci.transformed`); Fisher-z intervals recorded on the z scale;
  an interval must contain the estimate (except noncentral-F intervals of the biased eta², labelled — found by the
  tests: at tiny F the PF026 interval is [0, 0] while the sample eta² > 0); every unavailable interval and every
  nonestimable estimate carries a reason; no small / medium / large labels anywhere.
* Historical effects through a versioned adapter: `HISTORICAL` + `historical_def(effect_id, key, version)`: C01-C03
  results before W0-D14 keep `LEGACY_D_G_CI` (typed `unsupported`, shown as computed, never relabelled — replaces
  the inline code previously in `typed_result._configuration`); one-way ANOVA results from before Alpha.3 (no eta² /
  omega² columns) are read as effect version 1 (partial / generalized eta² only).

### 1.2 Registry (W1.02) — `src/statexplore/core/registry.py`

* New records (all `implemented_unverified`, contract IDs CON-Cxx): C05 `anova_oneway`, C06 `anova_welch`, C07
  `anova_factorial`, C08 `ancova`, C09 `anova_rm` + `anova_mixed`, C11 `lm`, C12 `lm_hierarchical`, C15/C16/C18
  `cor_pair`, C17 `cor_partial`, C40 `logistic`, C41 `ordinal_reg`, C42 `multinom_reg`. `TYPED_EXISTING` lists the
  inherited keys that now carry a configuration (C01-C04 + these). C10 is typed inside each ANOVA record (pairwise
  families), it has no production key of its own.
* **Declared configuration variants** (`Capability.variants` / `variant`): an option whose value changes the estimand
  is part of the configuration identity — `ss_type` (C07), `emm_weights` (C08), `method` (C15/C16/C18 change even
  the capability ID; C17 Pearson / Spearman). `config_id` = `C07:anova_factorial:cfg1:ss_type=2`. An undeclared
  value is refused (fail closed); `_build` refuses a registry variant table that differs from the builder's own
  option choices (parity). `configured()` generalized: analyses without `conf` / `alternative`, every choice option
  checked against the builder's domain. `REGISTRY_VERSION` → `alpha3-dev-4`.

### 1.3 Typed records — `core/typed_result.py` + new `core/typed_adapters.py`

* Schema `sx-typed-result/0.5-provisional` (effects with library fields). 0.4 records (C01-C04 only) remain
  readable: they are verified against the 0.4 projection of a fresh derivation (`_as_schema_04`).
* One adapter per kind (reads numeric table cells, options and the new `values["supplement"]`, never display text):
  terms / omnibus F, coefficient Wald tests, LR term tests, pairwise families (method, size, members; adjusted p;
  CI adjustment exactly as emmeans states it), direct log10 tails where the builder computes them, effects via the
  library, descriptives (EMMs / group descriptives), diagnostics (Levene, homogeneity of slopes, Mauchly, BP / SW /
  Cook, VIF, proportional-odds checks — typed as screening, never as proof), fit (coefficients keyed by term,
  residual df, metrics with applicability), predictions (C11 mean CI vs PI; C40 probabilities; C41 / C42 category
  probabilities, rows must sum to 1 — fail closed). Unexpected layouts are refused (`TypedResultError`).
* Failure typing extended: the builders' own "Not estimable: …" guards, empty cells, aliased designs, afex's zero
  residual SS and singular multinomial information → `nonestimable` with the reason; invalid-input texts →
  `invalid`. A failed result never carries numbers.
* `analysis.framework`: an R result may return `values = list(...)`, stored as `result.values["supplement"]` (term
  names renamed to display names like the tables). Used where the table inventory is frozen (§4).

### 1.4 Statistical changes in the builders (`analysis/builders.py`)

| ID | Change |
|---|---|
| C05 | Two-sided 95 % (level `conf`) eta² interval by noncentral-F inversion, lambda / (lambda + N) (PF026 convention), delivered as a supplementary value. |
| C05/C07/C08 | Zero residual variance (or no residual df) → stop "Not estimable" before afex (base returned a WARNING result with a degenerate F / p for constant cells). |
| C06 | A group with < 2 observations or zero variance → "Not estimable" naming the group (base: NaN F with WARNING, or "not enough observations"). |
| C07 | Option `ss_type`: Type III with sum-to-zero contrasts stays the **default**; Type II (afex / car) and Type I (sequential, factor order, `stats::anova` on the same full-factorial lm) on explicit choice, each with its own estimand label in the notes and the record. Empty cells stay refused for every type (nonestimable). |
| C08 | Option `emm_weights` = equal (default, unchanged) / proportional; the adjusted-means tables state the covariate reference (means of the analysed rows, mean-centred) and the weights; slope homogeneity stays a separate test (no switching). |
| C11 | Option `predict_at` ("Stress = -1, 0, 1; Age = 40, 50, 60"): table "Predictions: mean (confidence) and new-observation (prediction) intervals" with fit, SE, mean CI, PI, extrapolation flag; malformed text refused before R. Perfect fit → "Not estimable" (base: t ≈ 1e16, p < 2e-16, or an obscure R error). |
| C12 | A step adding aliased columns → "Not estimable: step k adds aliased …"; perfect final fit → not estimable. |
| C17 | Collinear controls (on the ranked scale for Spearman), x or y an exact linear function of the controls, or n − 2 − k < 1 → "Not estimable" (base: "system is computationally singular" or NaN); new column `df` = n − 2 − k. |
| C40 | Supplementary values: separated terms (detectseparation), OR interval method, event and reference categories. Separated terms are typed **nonestimable** (estimate, p, OR, interval withheld from the record; the table still shows the flagged diverged numbers as before). |
| C41/C42 | New table "Predicted category probabilities" (first predictor over 5 points / its levels, others at mean / reference); rows checked to sum to 1 in R and in the typed record. |

## 2. Requirement → evidence

New tests: `tests/test_w1_02_stats.py` (31 functions, 49 cases), `tests/test_w1_06_effects.py` (15). Oracles are
archived PF keys at the archive's own per-key tolerance (fixtures pinned by SHA-256; `SX022_Factorial.csv` added,
bytes identical to PF v0.16.0) or independent SciPy / statsmodels / own-formula computations — never the
application's output.

| Requirement | Tests | Oracle |
|---|---|---|
| C05 eta², omega², eta² interval | `test_c05_eta2_omega2_and_eta2_interval_match_pf026_and_pf037`, `test_c05_eta2_interval_against_scipy_noncentral_f[0.9/0.99]` | PF026 anova.effects.1-2, eta.ncf.lower/upper; PF037 eta.1 / omega.1; SciPy `ncf` inversion |
| negative omega² retained | `test_c05_negative_omega2_is_retained_and_labelled`, `test_negative_unbiased_estimate_is_retained_not_truncated` | direct SS formula |
| C05 zero variance | `test_c05_zero_residual_variance_is_not_estimable_never_p_zero` | — (status / no numbers) |
| historical effects | `test_c05_old_result_without_eta2_columns_is_read_by_its_own_version`, `test_historical_reader_keeps_the_old_definition`, `test_effect_records_of_a_stored_04_record_still_verify` | — |
| C10 contrasts, families, adjusted vs raw p | `test_c10_pairwise_contrasts_typed_against_pooled_t_oracle[holm/bonferroni/none]` | own pooled-MSE t + statsmodels `multipletests` |
| C06 Welch | `test_c06_welch_omnibus_matches_pf021_and_is_typed`, `test_c06_welch_group_without_variance_is_not_estimable[2]` | PF021 welch.1-4 |
| C07 Type I / II / III | `test_c07_ss_types_match_pf021[6]` (balanced / unbalanced x 3 types, SS, F, p, df), `test_c07_type1_is_order_sensitive_pf021_reverse[2]`, `test_c07_three_factor_unbalanced_against_statsmodels[3]` | PF021 (= PF033 car keys), statsmodels `anova_lm(typ=1/2/3)` with Sum coding |
| C07 adverse | `test_c07_empty_cell_is_refused_as_not_estimable` (SX022 empty_cell scenario, all types), `test_c07_perfect_fit_is_not_estimable`, `test_c07_undeclared_ss_type_is_refused_everywhere` | — |
| C08 weights | `test_c08_adjusted_means_and_contrast_match_pf032[equal/proportional]` | PF032 means / SE / limits / contrast / SE |
| C09 | `test_c09_repeated_measures_match_pf021_and_type_the_corrections`, `test_mixed_design_typing_between_vs_within_terms` | PF021 rm (F, df, p, GG eps / p, Mauchly W / p); one-way ANOVA on participant means |
| C11 | `test_c11_mean_ci_and_prediction_interval_match_pf020`, `test_c11_typed_coefficients_and_intervals_against_statsmodels`, `test_c11_malformed_prediction_points_are_refused_before_r[6]`, `test_c11_perfect_fit_is_not_estimable_never_a_fake_p`, `test_c11_aliased_design_is_typed_nonestimable` | PF020 ols fit / lwr / upr / pi; statsmodels OLS + `get_prediction` |
| C12 | `test_c12_typed_steps_against_statsmodels`, `test_c12_aliased_step_is_not_estimable` (+ existing PF018 test) | statsmodels OLS, SciPy F tail |
| C15/C16/C18 | `test_c15_c16_c18_typed_against_pf023`, `test_c15_perfect_correlation_has_no_interval_and_a_reason` | PF023 pearson.1-4, spearman.1-2, kendall.1-2 |
| C17 | `test_c17_partial_typed_against_pf023_with_df`, `test_c17_degenerate_controls_are_not_estimable[3]` | PF023 partial.1-4 |
| C40 | `test_c40_binary_logit_typed_against_pf024`, `test_c40_separated_term_is_typed_not_estimable` | PF024 binary coef / se / AIC / BIC; own profile-likelihood CI (statsmodels GLM with offset, rel 2e-4 because R's `confint` interpolates the profile); PF040 separation design |
| C41 | `test_c41_ordinal_typed_against_pf024_and_probabilities` | PF024 ordinal coef / thresholds / logLik; probabilities from the archived coefficients |
| C42 | `test_c42_multinomial_typed_against_pf024_and_reference_orientation` | PF024 multi coef / logLik / AIC / BIC; probabilities from archived coefficients; reversed reference flips B |
| effect library contract | `test_every_registry_effect_is_a_library_entry_with_complete_contract`, `test_welch_and_repeated_effects_are_not_a_universal_d_from_t`, `test_unsupported_interval_without_reason_cannot_be_declared`, `test_ratio_interval_is_carried_on_the_log_scale`, `test_fisher_z_interval_and_perfect_correlation_reason`, `test_missing_estimate_is_nonestimable_with_reason`, `test_ratio_interval_on_log_scale_reproduces_pf026_woolf_odds_ratio` | formulas; PF026 or.wald |
| sign, small n, constant data | `test_d_and_g_sign_follow_the_group_order` (SciPy noncentral t), `test_pooled_g_at_df_one_is_not_estimable_with_reason`, `test_constant_differences_are_nonestimable_no_effect_reported` | SciPy `nct`, own pooled SD |
| persistence | `test_typed_records_of_new_kinds_persist_and_verify_on_reopen` (save / reopen / tamper / other SS type) | — |

Existing tests changed only where they encoded the old scope: `test_w1_registry.py` (C09 shares its ID like C14; the
"legacy" set is now everything outside `TYPED_EXISTING | NEW_KEYS`; the untyped-kind probes use `cor_matrix`), and
`test_w1_01_contracts.py` (same legacy set).

## 3. Red / green

* **Red** on the base source `7d4353e` (exported with `git archive`, own `r\library` junction, new tests from this
  branch): `test_w1_02_stats.py` **49 failed / 0 passed** (`E:\sx_a3_work\stats\red_w102_on_base_7d4353e.txt`). The
  new safety rules fail for the right reason: zero-residual one-way / factorial and Welch zero variance gave
  WARNING results (degenerate F / p) or unrelated R errors; lm perfect fit "missing value where TRUE/FALSE needed";
  collinear partial-correlation controls "system is computationally singular"; malformed prediction points reached
  R; Type I / II requests silently ran Type III (PF021 keys fail). `test_w1_06_effects.py`: collection error on base
  (`core.effects` does not exist) — `red_w106_on_base_7d4353e.txt`.
* **Green**: see §6 counts. One defect of my own was caught by the new persistence test and fixed before commit: a
  pairwise family dict shared between hypotheses made a genuine stored record read as "edited" after a save /
  reopen (`7b0e5d0`).

## 4. Frozen-inventory (ATA-001..008) handling — no conflict introduced

* ATA-003 (`anova_oneway`) and ATA-005 (`logistic`) tables are unchanged (asserted in the tests). The new
  information for them (eta² interval; separated terms, OR interval method, event / reference) travels in
  `values["supplement"]`, not in a table or column. **Integrator decision needed** if the eta² interval and the
  separation verdict should be *displayed*: that requires either a new table (inventory change → ATA contract
  revision) or a display of the typed record.
* ATA-001 / -002 / -004 (t_welch, t_paired, cor_pair Pearson): untouched.
* `tests/test_backward_compat.py` passes (no table or column added to lm / logistic / anova_oneway default output).
* Non-frozen additions: `cor_partial` column `df`; `ordinal_reg` / `multinom_reg` table "Predicted category
  probabilities"; `lm` predictions table only when `predict_at` is set; factorial notes for Type I / II; ANCOVA
  marginal-means notes.

## 5. Not done / open (honest list)

1. Interval conventions not anchored, typed **unavailable with a reason** (A annex §7 says required effects with an
   unresolved interval contract need a fix or an owner disposition): omega², partial and generalized eta², R² /
   adjusted R² / ΔR² / partial R² / f², standardized refit beta, pseudo-R², Spearman / Kendall / partial Spearman;
   the Welch d / g interval stays PROPOSED (unchanged). Proposed for owner disposition.
2. C10: when p is adjusted the stored emmeans table has the adjusted p only; the record types raw p as "not
   reported" (adding a raw-p column would change ATA-003's pairwise table).
3. C09 Huynh-Feldt: the application reports car's (Lecoutre-corrected) epsilon; it was not compared with PF021's
   rm.8 / rm.13 (different HF convention; the existing W1.02 test checks car's value with an own implementation).
4. C07: empty cells are refused for every SS type (conservative; some Type I / II hypotheses would be estimable).
   Generalized eta² assumes all factors manipulated (stated).
5. Not typed: `cor_matrix` (C15/C16 matrix route stays retained legacy), conditional-slope (`emtrends`) tables of
   `lm`, `likert_sensitivity`, and the W1.03 / W1.05 kinds (their effects are catalogued only).
6. C11: the PI is labelled with its assumptions; no automatic check refuses it under heteroskedasticity (no switching
   by design). Standardized coefficients still come from effectsize's refit (estimate only).
7. GUI: the new options appear through the generated Analysis Builder form (`tests/test_w1_02_gui.py` checks the
   widgets, defaults and the resulting registry configuration); no other GUI change. Teaching text
   (`interpret.brief`) is not SS-type aware yet.
8. Not run: the accepted adapter's candidate-source pilot (integrator), full 59-file regression, frozen build.

## 6. Verification runs (final code, commit before this report; real R 4.6.2, Windows venv)

| Run | Files | Result | Log |
|---|---|---|---|
| New tests | `test_w1_02_stats.py`, `test_w1_06_effects.py`, `test_w1_02_gui.py` | 49 + 15 + 1 passed | in the runs below |
| Group 1 | all `test_alpha3_*.py` (3), all `test_w1_*.py` (15 incl. the new ones), `test_backward_compat.py`, `test_gui.py` | **548 passed, 6 skipped** (the declared W1 design skips), 0 failed | `E:\sx_a3_work\stats\green_group1.txt` |
| Group 2 (suites touching the changed code) | `test_analyses`, `test_codegen`, `test_export`, `test_project`, `test_teaching`, `test_association`, `test_discovery_families`, `test_research_tools`, `test_v12_manual_limits`, `test_v131`, `test_ata_pilot`, `test_validation`, `test_v140a2`, `test_acceptance_workflow`, `test_gui_v11` | **252 passed, 234 skipped**, 0 failed; all 234 skips are `test_v140a2`'s documented historical set (pandas >= 3 copy-on-write, no-op controls) | `E:\sx_a3_work\stats\green_group2.txt` |
| GUI form | `test_w1_02_gui.py`, `test_w1_03_gui.py` | 2 passed | console |
| Red on base `7d4353e` | `test_w1_02_stats.py` / `test_w1_06_effects.py` | 49 failed / collection error | `E:\sx_a3_work\stats\red_w102_on_base_7d4353e.txt`, `red_w106_on_base_7d4353e.txt` |

Runner: `E:\sx_a3_work\stats\pt.bat` (PYTHONPATH = this worktree, basetemp `E:\sx_tmp\stats`); base runner
`ptbase.bat` (PYTHONPATH = `E:\sx_a3_work\stats\base\src`, a `git archive` export of `7d4353e`).

## 7. Round 2 (after hand-back 1): B-01, further typed kinds, ALPHA3-AUD10 corrections

Commits: `6101600` B-01 · `c645ffd` further typed kinds · AUD10 corrections + this section (next commit). Typed schema
→ `sx-typed-result/0.6-provisional` (adds `assessment`; 0.5 and 0.4 stored records verify against their projections).

### 7.1 B-01 assumption assessment (W1.07) — `core/assessment.py`, builders, `analysis/glm.py`

* Every typed result carries `assessment`: items of the EXACT fit (`fit` = the record's test ID) with kind
  (`eligibility`, `assumption`, `diagnostic`, `design_knowledge`, `native_warning`), status
  (`no_detected_concern`, `review_recommended`, `serious_concern`, `not_assessable`, `not_applicable`, `unavailable`,
  `failed`), algorithm, statistic / df / p / log10 p, value, n, the declared status rule and limitations. A
  non-significant diagnostic is "no detected concern" with the limitation "does not show that the assumption holds";
  independence (and pairing) is design knowledge, never tested; nothing changes the method, the sample or a variable.
  Unavailable (not computed by this analysis), not applicable (the method does not assume it) and not assessable (the
  check cannot be computed for these data) are distinct.
* Coverage: paired differences (C04), per-group normality and equal variances (assumption for Student, not
  applicable for Welch), residual normality of the ANOVA / ANCOVA models, homogeneity of slopes, sphericity per
  within term (two-level factors not applicable; GG applied regardless), OLS: Koenker Breusch-Pagan (PF016
  convention), residual normality, Cook's distance, VIF / GVIF, Bonferroni outlier test on studentized residuals,
  leverage (hat = 1 serious), rank; logistic: separation, convergence, events per parameter, Cook's distance, link
  linearity typed unavailable; ordinal: proportional-odds rows, convergence; multinomial: convergence, information
  matrix; counts: Pearson overdispersion test (Poisson), observed vs expected zeros (Poisson / NB2, approximate z),
  NB2 / quasi dispersion not applicable, Gamma positive support (eligibility); every "Check:" / R warning as a native
  warning. Hierarchical regression and correlations: what is not computed is typed unavailable.
* Tables: a new table "Assumption assessment" only where the inventory is not frozen (factorial, ANCOVA, GLMs);
  one-way ANOVA (ATA-003), logistic (ATA-005) and lm (backward-compat) carry the rows in `values["supplement"]`.
  The typed reader recomputes every p-rule status and refuses a tampered one.
* Inherited defect found and fixed: `lm` with a unit-leverage row (e.g. the only row of a factor level) failed with
  "missing value where TRUE/FALSE needed" (Cook's distance NaN); it now runs, says so (check) and types the leverage
  as a serious concern.
* Tests `tests/test_w1_07_assessment.py` (14): oracles SciPy Shapiro / Levene, own Koenker n R^2, statsmodels
  studentized residuals / leverage / Cook's distance / Pearson X2, own expected-zero z, PF021 rm.7 / rm.11. Red on
  base 7d4353e: 14 / 14 failed (`E:\sx_a3_work\stats\red_b01_on_base_7d4353e.txt`).

### 7.2 Further typed kinds (`core/typed_adapters.py`, registry)

* `cor_matrix` (C15 / C16 matrix route, variant by method; pairwise n, raw / adjusted p, family, Fisher interval at the
  builder's fixed 95 %), lm conditional slopes (`coef.conditional_slope`, unadjusted emtrends), `likert_sensitivity`
  (stays RETAINED_LEGACY with its legacy ID; its Gaussian and ordinal estimates are typed as two estimands, intervals
  unavailable with a reason), typed records with effects for the W1.03 tests that carry an effect (signed-rank,
  Mann-Whitney, Kruskal-Wallis, Friedman, goodness of fit, two proportions: RD Wald and Newcombe, RR Katz, OR Woolf;
  zero cells nonestimable with the builder's reason) and the four GLMs (rate / mean ratios on the log scale, Wald
  symmetric check, LR / deviance-F term tests). W1.03 kinds without a catalogued effect (sign, binomial, McNemar,
  Cochran, KS, Dunn, pairwise Wilcoxon, margins) remain untyped.
* Tests `tests/test_w1_02_typed_more.py` (8) vs SciPy / statsmodels / PF022 rd / rr keys. Red on base: 8 / 8 failed
  (`red_typed_more_on_base_7d4353e.txt`).
* Teaching text (item 3): `interpret.brief` has no ANOVA path at all, so SS-type awareness is not a small change; left
  **open** (no teaching file touched).

### 7.3 ALPHA3-AUD10 corrections (audit of a82cda5)

| Finding | Sev. | Correction | Test (red on a82cda5) |
|---|---|---|---|
| AUD10-01 | P1 | `_anova_rm` (RM and mixed): any error stratum with non-finite F or MSE <= 1e-12 (mean^2 + var) stops "Not estimable … zero residual variance" before any table; the typed adapter also refuses a term with a non-positive MSE or a missing F (never typed as underflow). | `test_aud10_01_*` (4) red |
| AUD10-02 | P2 | Historical readers built from GENUINE v1.4.0-alpha.2 output (`tests/fixtures/a3/alpha2/alpha2_results.json`, generated by `make_alpha2_results.py` from a `git archive v1.4.0-alpha.2` export, SHA-256 pinned): the alpha.2 pairwise note "p-values and CIs adjusted: <m>." is read with the interval adjustment typed "not recorded separately"; one-way effect version 1 goes through `historical_def` (no longer dead); Welch without a pairwise family is effect version 1 (`HISTORICAL[("anova_welch", 1)]`); RM / mixed without the Alpha.3 within table are `corrections_version` 1 ("GG; uncorrected / HF not stored"). The fabricated-layout test was removed. | `test_aud10_02_*` (7) red |
| AUD10-03 | P2 | A Hedges' g at df <= 1 is typed not estimable whatever was stored (alpha.2 stored effectsize's g = 0). | `test_aud10_03_*` red |
| AUD10-04 | P3 | A degenerate test (|r| = 1) types p_raw as not valid and its log tail as "degenerate test", never "underflow". | `test_aud10_04_*` red |
| AUD10-05 | P3 | Tests for the surviving mutants: M03 (both Fisher-z bounds), M12 (Spearman exp-collinear controls refused, Pearson accepted), M14 / M29 (category-sum and multinomial-reference tamper), M23 / M24 / M28 (Welch eta^2 one-sided label, tiny-F [0, 0] interval note, eta^2 tamper), M26 (RM GG consistency) + PF021 rm.8 / rm.13. M26's test exposed a real weakness: the GG-consistency check used an absolute 1e-12 tolerance, so any two tiny p values passed; now relative 1e-9. | M26 test red; the M03 / M12 / M14 / M29 / M23 / M24 / M28 guards pass on a82cda5 by design (they kill the mutants) |
| AUD10-07 | P3 | Cheap part done: every lm prediction record carries `pi_assumptions` (status of residual normality, constant variance, independence from B-01). The PI is still always offered (no switching); whether labelling suffices stays an owner decision. | `test_aud10_07_*` red |
| AUD10-06 | P2 | Not changed (owner decision; frozen ATA tables untouched). | — |

Red log: `E:\sx_a3_work\stats\red_aud10_on_a82cda5.txt` (15 failed, 4 passed = the mutant guards above);
`tests/test_alpha3_audit10.py` 19 passed on the corrected code.

### 7.4 Verification (final code)

38 files (all `test_alpha3_*`, all `test_w1_*`, backward compatibility, GUI, analyses, codegen, export, project,
teaching, association, discovery families, research tools, v12 manual limits, v131, ATA pilot, validation,
acceptance workflow, gui_v11): **741 passed, 6 skipped** (the declared W1 design skips), 0 failed —
`E:\sx_a3_work\stats\green_round3.txt`. (`test_v140a2` was green in round 1 and is untouched by round 2.)

### 7.5 Still open

AUD10-06 interval dispositions (owner); teaching SS-type awareness; mixed-model / GEE / survey assessment (B-01 for
those families not covered); W1.03 kinds without effects untyped; RM zero-variance guard threshold 1e-12 of the data
scale (data with a tiny error relative to a huge mean would be refused — numerically unreliable anyway).

## 8. Round 3: B-01 for mixed models / GEE / survey; remaining W1.03 kinds typed

Commits: `b993721` B-01 mixed / GEE / survey · `3cd5f71` remaining W1.03 typed records · `239c43c` test fix.

### 8.1 B-01 for mixed models, GEE and survey (`core/assessment.py`, `Project.assessment`)

These kinds are not typed, so their assessment is a separate record (`sx-assessment/0.1-provisional`: result ID, fit =
digest of the stored fit identity, items with the same vocabulary and rules as §7.1), returned by
`assess_untyped(result)` and `Project.assessment(result)` (which returns the typed record's assessment for typed kinds).
* Mixed (lme4 / nlme / glmer): convergence (stored fit check, flags, glmer `converged`), singular fit (lme4 flag;
  nlme: not assessable with the reason), each random-effect variance at the boundary (<= 1e-6 x the largest variance,
  or the smallest variance of a singular fit — glmer has a single component), random-effect correlations at +-1,
  number of groups (< 5: review, labelled heuristic), lag-1 residual autocorrelation (descriptive, not assessable),
  independence of the groups as design knowledge, native warnings (e.g. the singular-fit check).
* GEE: convergence, number of clusters (< 40: review — the inherited mixed.py rule), cluster size (descriptive),
  working correlation (outside [-1, 1] serious; independence: not applicable), independence between clusters as design
  knowledge; no random-effect checks.
* Survey: every declared design line (weights, PSUs, strata, lonely-PSU policy) and independence between PSUs as design
  knowledge; design df (< 1 serious, < 10 review, heuristic); regression residual checks typed unavailable.
* Tests `tests/test_w1_07_assessment_mixed.py` (7; oracles: counts and design df from the data, the fit's own stored
  variances / correlation). Red on 41491ee: collection error (`assess_untyped` absent) —
  `E:\sx_a3_work\stats\red_b01_mixed_on_41491ee.txt`.
* Not done: these assessments are not yet shown in the result view nor written to exports (no typed record exists for
  these kinds); mixed-model residual / random-effect distribution checks are not computed.

### 8.2 Typed records for the remaining W1.03 kinds

sign (C28 / C29), exact binomial (C21), one proportion (C19), McNemar (C25), Cochran's Q with its pairwise family
(C26), KS (C35), Dunn (C36), pairwise Wilcoxon (C37, independent and paired families), TOST (C38: both one-sided
tests, max p, margins, decision) and noninferiority (C39: decision bound and side). Effects only where the A annex
defines one: positive-sign probability with its Clopper-Pearson interval (new catalogue entry `prob.positive_sign`),
McNemar paired RD and matched OR (new `diff.paired_risk_difference`, `ratio.matched_or`; intervals unavailable with the
C25 reason; c = 0 → matched OR not estimable), the pair rank-biserial of C37. Every other kind states
`effects_defined: "the A annex defines no effect for Cxx …"`. The registry derives the C39 side from the stated
beneficial direction (unstated is refused, as by the builder). Tests `tests/test_w1_03_typed.py` (9; SciPy binomtest /
ks_2samp / mannwhitneyu, statsmodels proportion_confint and multipletests, own Q / Dunn z / t tail formulas). Red on
41491ee: 9 / 9 failed (`red_w103_typed_on_41491ee.txt`).

### 8.3 Verification

40 files (§7.4 set + `test_w1_03_typed`, `test_w1_07_assessment_mixed`, `test_mixed`, `test_survey`): 774 passed,
6 skipped, 1 failed — my own library test asserting every ratio has a log interval scale, which the new matched OR
(no interval) legitimately breaks; corrected in `239c43c` and re-run green (15 passed). Log
`E:\sx_a3_work\stats\green_round4.txt`. Teaching SS-type awareness deferred until after the a3/ui merge (instruction).

## 9. ALPHA3-AUD12 corrections (audit of 41491ee)

| Finding | Sev. | Correction | Test (red on 41491ee) |
|---|---|---|---|
| AUD12-01 | P1 | `_anova_rm` (RM and mixed) fits twice: on the grand-mean-centred outcome (between-subject terms, marginal means with the mean added back) and on the participant-centred outcome (within-subject F, df, p, partial eta^2, Mauchly, GG / HF: a participant's own level cancels exactly in every within contrast). Generalized eta^2 is recomputed from the exact strata (SS_effect / (SS_effect + every error stratum's SS), Bakeman, all factors manipulated). The zero-variance guard is relative to the participant-centred (within) or grand-centred (between) variation plus a floor of 100 (max\|y\| eps)^2: invariant to an added constant and to the between-participant spread; exact zeros (offsets 0, 1e6, 1e9) stay not estimable. The centred fit's empty between stratum produces car's "error SSP matrix" warning, which is muffled for that fit only. | `test_aud12_01_*`: RM offsets 1e9 (SD 10, 1), 1e6 (SD 1e-3), 1e3 (SD 1e-4), between-participant SD 1e6 with error SD 0.1, unbalanced mixed at 1e6 / 1e9 — F and p against an own orthonormal-contrast multivariate oracle (rel 1e-7), means added back; generalized / partial eta^2 against the Bakeman SS formula; exact zeros refused. 7 red (the generalized-eta^2 and exact-zero tests are guards that pass on 41491ee). |
| AUD12-02 | P2 | Versioned 0.5 reader: removes conditional-slope hypotheses / effects and `pi_assumptions`, and restores a degenerate test's p as 0.5 stored it (the reported p kept as `p_reported`). Fixtures: genuine records made at fit time by a `git archive a82cda5` export (`tests/fixtures/a3/a82cda5/make_a82_records.py`, SHA-256 pinned; E:\sx_a3_aud10b untouched). | `test_aud12_02_*` (6): lm two-way, lm predict_at, cor \|r\| = 1 red; plain records and the tamper refusal pass on both. |
| AUD12-03 | P3 | Every builder rule is re-checked from the row's numbers (table rule → function: p rule, Bonferroni, leverage, rank, Cook, NB2 / quasi dispersion, zeros z, Gamma eligibility); an undeclared rule is refused. | lm leverage / rank flips, undeclared rule, NB2 excess zeros: red |
| AUD12-04 | P3 | Unit-leverage message on one line (paste0); the Q-Q plot drops non-finite standardized residuals (no ggplot warnings). | red |
| AUD12-05 | P3 | Every assessed item records n (the fit's n unless the check has its own) and the package with its version from the algorithm's `pkg::`; not-assessable builder rows carry a real reason (e.g. "studentized residuals are undefined when a point has leverage 1"); residual normality and slope homogeneity are assumptions everywhere; results made before a check existed list it as unavailable (alpha.2 ANCOVA reads its stored slopes table); missing logistic columns are unavailable (not a default status); non-finite EPP is not assessable with a reason. | 3 red |
| AUD12-06 | P3 | Killing tests: A07 NB2 expected zeros vs own formula with statsmodels mu at the fitted theta; A09 EPP = 7 is review; A13 GVIF with a factor vs the determinant formula; A14 mixed Box's M unavailable; A15 a non-converged GLM is serious; T02 tampered ratio CI refused. | guards (pass on 41491ee by design; they kill the mutants) |

Known limitation found while testing AUD12-01: with an error SD around 1e-5 at unit scale, car's summary treats the
within error SSP as singular (an absolute tolerance) and gives no sphericity / GG table; the ANOVA table is then
uncorrected. This is unchanged from earlier versions and is not refused; recorded as open.

Red log `E:\sx_a3_work\stats\red_aud12_on_41491ee.txt` (16 failed; the rest are guards).

Verification after the AUD12 corrections: 43 files (§8.3 set + `test_alpha3_audit12`): **805 passed, 6 skipped** (the
declared W1 design skips), 0 failed — `E:\sx_a3_work\stats\green_round5.txt`.

## 10. ALPHA3-AUD13 corrections (audit of 577908e)

| Finding | Sev. | Correction | Test (red on 577908e) |
|---|---|---|---|
| AUD13-01 | P1 | Root cause removed: both centred RM / mixed fits are divided by a scale first — the grand-centred fit by its SD, the participant-centred fit by its ERROR SD (participant-centred values minus their cell means) — so car's absolute singularity tolerance always sees an error SSP of order n. F, p, epsilon, Mauchly and eta^2 are scale-invariant; MSE (x s^2), means / SE / CI (x s, + mean) are mapped back. The "error SSP matrix" warning is no longer muffled wholesale: it is recorded, and any within term with more than one within contrast that still lacks sphericity output is stated ("could not be computed … UNCORRECTED df and p", ANOVA note changed, status WARNING). The typed record and B-01 never call such a term "two levels / holds trivially": triviality is decided by the term's number of within contrasts (`within_df`, product of (levels − 1) over its within factors; between factors do not count). | `test_aud13_01_*`: the same non-spherical data at scale 1, 1e-5 and 1e-8 give identical GG / HF epsilon, p_GG, Mauchly p and ANOVA df / p, GG epsilon equals an own orthonormal-contrast computation, status OK with no message (kills M09); a 3-level term without sphericity output is typed "not computed" / not_assessable. |
| AUD13-02 | P2 | Within-subject (and within x between) pairwise contrasts come from the participant-centred fit (exact error); between-factor contrasts and all marginal means from the grand fit. `_emm_tables` gained `scale` / `pair_fits`. | between-participant SD 1e7, error SD 0.1: contrast estimate, SE and Holm p against the paired-difference oracle; generalized eta^2 against the exact strata (kills M03). |
| AUD13-03 | P2 | Typed schema 0.7. Versioned 0.6 reader (`_as_schema_06`): drops `package`, the `n` filled from the fit (`n_source`), maps builder rows typed `assumption` back to `diagnostic` (`source`), drops `p_reported`, `within_df`, `sphericity`. The 0.5 reader also drops the two new hypothesis fields. Fixtures: genuine 0.6 records made at fit time by a `git archive 41491ee` export (15 kinds incl. RM / mixed, GLMs, failed NB2), SHA-256 pinned (`tests/fixtures/a3/r41491ee`). | 14 of 15 cases red (the failed NB2 record has no assessment); tamper refused. |
| AUD13-04 | P2 | McNemar b = 0: the matched OR (0, on its boundary) is typed not estimable with the reason "b = 0: … boundary (its log is −infinite)", mirroring c = 0; the record is created. | red |
| AUD13-05 | P2 | Noninferiority: the record's `estimand.alternative` is the one-sided side of the stated direction (greater / less), and the direction is a declared configuration variant (`C39:noninferiority:cfg1:direction=higher_better`). | both directions at alpha .10: side, margin, p, decision bound and decision vs own t formulas (also kill W08 / W14). |
| AUD13-06 | P3 | The relative within tolerance is gone (the strata are exact): only the rounding floor 100 (max\|y\| eps)^2 decides exact zeros. | error SD 1e-6 and 1e-7 with unit effects: F against the double-centred oracle. |
| AUD13-07 | P3 | afex's data warnings are raised once, by a fit to the user's own values (errors of that fit ignored, its SSP warning muffled); the centred fits silence exactly those warnings. | one "Missing values" message, with raw values. |
| AUD13-08 | P3 | "Not estimable (code): …" guards of the W1.03 builders are typed nonestimable with their text. | sign / KS / TOST / two-proportion guard texts and a real all-zero paired sign test. |
| AUD13-09 | P3 | Cochran pairwise and paired pairwise-Wilcoxon families are the tested pairs; untested pairs carry no family. | identical e1 / e2 with BH: family size 2, adjusted p vs statsmodels fdr_bh (kills W12). |
| AUD13-10 | P3 | Mixed B-01: the "smallest variance of a singular fit" clause applies to random-effect variances only (never Residual) and only when no random-effect correlation is at ±1; singularity is no longer a convergence concern. | tampered intercept + slope fit with correlation −1 and a small residual (also kills B03). |
| AUD13-11 | P2 | Killing tests for the surviving mutants: rule thresholds re-checked just across each boundary (A21 Bonferroni p, A22 leverage 0.7, A23 Cook 2, A24 zeros z 2.2), mixed / GEE (B02 four groups, B04 working correlation 1.2, B08 failed fit, B09 non-converged), W1.03 semantics (W01 / W02 one-sided sign CI vs SciPy, W15 zero count, W11 KS ties, W06 Dunn estimate orientation, W07 / W13 TOST decision and CI level at alpha .10), plus M03 / M09 above. M05 and M11 are covered by the exact-zero tests (the floor is now the only rule; the separate between tolerance no longer exists). | guards (pass on 577908e by design) |

Red log `E:\sx_a3_work\stats\red_aud13_on_577908e.txt`: 30 failed; the AUD13-11 guards and the failed-NB2 record pass there.

Verification after the AUD13 corrections: 44 files (§9 set + `test_alpha3_audit13`): **839 passed, 6 skipped** (the
declared W1 design skips), 0 failed — `E:\sx_a3_work\stats\green_round6.txt`.

## 11. ALPHA3-AUD15 corrections (audit of b01506e)

| Finding | Sev. | Correction | Test (red on b01506e) |
|---|---|---|---|
| AUD15-01 | P1 | Sphericity is AVAILABLE for a term only when car returned a finite GG epsilon and a Mauchly W for it (car keeps NA rows when every within term is singular — fewer participants than conditions, or an error confined to some contrasts). Every within term with more than one within contrast and no available sphericity is stated: WARNING "could not be computed … UNCORRECTED", the ANOVA note says "UNCORRECTED df and p for …" and no longer claims Greenhouse-Geisser when nothing was corrected; the Sphericity / Within-subject tables list available terms only. Display, typed record and B-01 now agree. | real runs through the builder and the displayed tables: n 4 x k 6, n 3 x k 4, and a rank-1 within error (n 12, k 3): WARNING, note, uncorrected F / p against an own double-centred oracle, no sphericity table, typed "could not be computed" / not_assessable (kills N06 / N07). |
| AUD15-02 | P2 | "Needs sphericity" counts WITHIN contrasts only (product of (levels − 1) over the term's within factors, as `_within_df`), never the between df. | 3 groups (5 / 6 / 7) x A(3) x B(2): no "could not be computed" message, unchanged note, B-01 g:B not_applicable and no contradicting native item. |
| AUD15-03 | P2 | The 0.6 label covered two layouts; the reader tries one projection per known layout (41491ee and 577908e: the latter keeps package / fit n / assumption kinds / p_reported and only lacks the b01506e markers and the AUD13 hypothesis fields). From 0.7 on, any change of the record layout gets its own schema version (recorded in `typed_result.py`). Fixtures: genuine records from a `git archive 577908e` export (20 kinds), SHA-256 pinned. | 17 of 18 cases red (the failed NB2 record has no assessment); a tampered n is refused. Noninferiority records of 577908e are refused as made under another configuration (they typed the wrong side; accepted by the auditor). |
| AUD15-04 | P3 | McNemar b = 0: the displayed "Paired effect measures" row now shows no estimate with "unavailable: b = 0 (the matched odds ratio is 0, on its boundary)", consistent with the record (the table is not part of any frozen ATA inventory). | red |
| AUD15-05 | P3 | Mauchly's p is computed in the builder as `stats::mauchly.test` on the term's own orthonormal contrasts (Anderson's second-order term with the number of contrasts; car's summary — and `mauchly.test` called with M / X on all cells — put the number of cells there). Terms with <= 2 contrasts are unchanged (w2 = 0), so PF021 rm.11 is unaffected. | 3 x 3 RM: W and p of A, B and A:B against `stats::mauchly.test(lm(Y %*% C ~ 1))` in a fresh Rscript: A:B red (0.004752 vs 0.004742). |
| Mutants | — | M03: the generalized-eta^2 assertions use `abs=0` (pytest's default absolute tolerance 1e-12 hid a wrong value of order 1e-15 — why §10's claim did not hold); W01: the hypothesis interval's sides are asserted (only the effect's were); W07: a non-equivalent TOST case; N04: a between-term MSE in the user's units at scale 1e-5; N24: the paired pairwise-Wilcoxon family without its all-zero pair; N25 / N27: a tiny residual is never "at the boundary" and singularity is not a convergence concern. | guards except where noted |

Red log `E:\sx_a3_work\stats\red_aud15_on_b01506e.txt`.

Red on b01506e: 23 failed (the remaining tests are mutant guards). Verification after the AUD15 corrections: 45 files
(§10 set + `test_alpha3_audit15`): **868 passed, 6 skipped** (the declared W1 design skips), 0 failed —
`E:\sx_a3_work\stats\green_round7.txt`.

## 12. ALPHA3-AUD16 corrections (audit of 686c4a6)

| Finding | Sev. | Correction | Evidence |
|---|---|---|---|
| AUD16-01 | P3 | Killing tests for the surviving mutants. N19: genuine b01506e McNemar b = 0 records (b = 0 with c = 5 and c = 1; stored by that build as OR 0 "ok"), generated from a `git archive b01506e` export (`tests/fixtures/a3/rb01506e`, SHA-256 pinned), verify as stored with the matched OR not estimable. K05: a 3-group mixed design with a 4-level within factor — Mauchly W / p against `stats::mauchly.test(lm(Y %*% C ~ g))` in a fresh Rscript (n − G). K18 / K20: n = 2 x 3 x 3 — the message and the ANOVA note list "A, B, A:B". The dead `sx_ssp` flag is removed. | Each mutant applied to a copy of this tree: all four make their test fail (`E:\sx_a3_work\stats\mutants_aud16.txt`); the tests pass on 686c4a6 by design (coverage). |
| AUD16-02 | P3 | Mauchly provenance: the typed diagnostic and the B-01 algorithm name the method actually used, read from the stored result's own Sphericity note: "W from car; p as stats::mauchly.test on the term's orthonormal contrasts" (686c4a6 on), or "W and p from car … before 686c4a6" for older results. RM records carry the fact `mauchly_method` (`stats_contrasts` / `car`). Following the versioning rule this is a layout change: schema **0.8** with a 0.7 reader (drops the field; the 0.6 / 0.5 / 0.4 readers drop it too). The rule is now enforced by a test: a layout fingerprint per schema version (key paths of fresh records over a fixed corpus of genuine stored results — 20 kinds of the 577908e fixture plus the b01506e McNemar / RM records); a layout change without a new schema version and fingerprint fails. | red on 686c4a6: the provenance test (a genuine b01506e 0.7 RM record verifies and reads as `car`; a new run is `stats_contrasts`, labels agree) and the fingerprint test. |

Withdrawn claim: report §11 said the abs = 0 assertion kills M03. It does not (AUD16 observation): afex's generalized
eta^2 from the grand-mean-centred fit agrees with the exact-strata value to about 4e-7 even at a between-participant SD
of 1e9, so the recomputation is a safeguard whose mutant is effectively equivalent on reachable data. M03 is recorded
as equivalent, not killed. Also recorded: results made before 686c4a6 carry car's Mauchly p for terms with 3 or more
within contrasts (their records say so through `mauchly_method`).

Verification after the AUD16 corrections: 46 files (§11 set + `test_alpha3_audit16`): **874 passed, 6 skipped** (the
declared W1 design skips), 0 failed — `E:\sx_a3_work\stats\green_round8.txt`; red log
`E:\sx_a3_work\stats\red_aud16_on_686c4a6.txt` (the two AUD16-02 tests; the AUD16-01 tests are mutant guards,
shown killing their mutants in `mutants_aud16.txt`).

## 13. ALPHA3-AUD18 corrections (audit of af23913)

**The versioning rule, as now enforced.** Every change of the typed-record LAYOUT gets a new schema version, a recorded
per-kind layout fingerprint (`tests/fixtures/a3/layout_fingerprints.json`, written once per version by
`make_layout_fingerprints.py`, which refuses to overwrite an existing version), an explicit reader for every older readable
version (`typed_result.schema_projections`: identity only for the current schema; a readable schema without an explicit
projection is refused with "has no reader", never read as the current layout) and a genuine fixture of each version
(records written at fit time by the build that produced it, from a `git archive` export, SHA-256 pinned).

| Finding | Sev. | Requirement (audit fix text) | Correction | Evidence |
|---|---|---|---|---|
| AUD18-01 item 1 | P3 | corpus covers every key of `ADAPTERS` and `_TEST_TABLE`, asserted; a missing kind fails | New genuine 0.8 fixture `tests/fixtures/a3/raf23913/af23913_records.json` (SHA-256 `feb0285f…95bd`): 42 results written at fit time by an af23913 export — every typed kind incl. `ordinal_reg`, `multinom_reg`, `cor_matrix`, `lm_hierarchical`, `cor_partial`, `likert_sensitivity`, all `_w103` / `_w103_rest` kinds and C01-C04, plus a two-level-only RM. | `test_aud18_01_corpus_covers_every_typed_kind` (asserts `set(ADAPTERS) ∪ set(_TEST_TABLE)` ⊆ fixture kinds); `test_aud18_01_genuine_current_records_read_as_stored` (all 42 verify as stored). F02 / F03 / F05 / F06 now KILLED. |
| AUD18-01 item 2 | P3 | fingerprint per production key, not one union | SHA-256 of the sorted key paths of the FRESH record per fixture case (42 entries), recorded with the af23913 export (not the fixed code), so moving a key into or out of one kind's records is detected. | `test_aud18_01_layout_fingerprint_per_kind_and_schema` names the changed kinds; P13 (method recorded without a Sphericity table) KILLED via `anova_rm_two_level`. |
| AUD18-01 item 3 | P3 | genuine 0.8 fixture; every non-current fingerprinted schema readable with an explicit projection | `schema_projections` (no identity default for older schemas). Test: every older fingerprinted / fixtured schema is in `READABLE_SCHEMAS`, has an explicit reader and reads its genuine records (0.5 a82cda5 incl. the new RM records, 0.6 both layouts, 0.7 b01506e). | `test_aud18_01_every_older_version_has_a_reader_and_reads_its_genuine_records`, `test_aud18_01_a_readable_schema_without_a_reader_is_refused`. Simulated 0.9 bumps on copies of the fix (as the audit's r03 / r04): s03 (0.8 not readable) and s04 (0.8 readable, no projection) → reader test RED; s05 (explicit 0.8 projection) → GREEN, the only remaining red being "the current schema has no genuine fixture" until a genuine 0.9 fixture is frozen. |
| AUD18-02 | P3 | exact labels for new and old records in assessment and diagnostics; two-level-only RM without `mauchly_method`; genuine a82cda5 0.5 RM record verified as stored | Exact equality with both `MAUCHLY_ALGORITHM` labels (new: genuine af23913 RM record; old: genuine b01506e and a82cda5 records) in B-01 items and diagnostics; the AUD16 test lines asserting a common substring now assert the exact label. The `car` label names the release instead of a commit ("as computed before 1.4.0-alpha.3"; metadata, not compared on verification). New genuine a82cda5 (schema 0.5) RM / mixed fixture `a82cda5/a82_rm_records.json` (SHA-256 `5d66be8f…4c18`), both verify as stored. | `test_aud18_02_exact_labels_for_new_and_old_records`, `test_aud18_02_two_level_rm_has_no_mauchly_method`, `test_aud18_02_genuine_05_rm_records_read_as_stored[anova_rm / anova_mixed]`; P08 / P11 / P12 / P13 KILLED. |

**Fixture provenance.** Both fixtures were generated by their generators (`raf23913/make_af23913_records.py`,
`a82cda5/make_a82_rm_records.py`) run under `git archive` exports of af23913 / a82cda5 (own `r\library` junction; the run
prints the imported `statexplore` path, which was the export's), never from the current code. The generators assert the
schema label of the build they run under.

**Red / green.** On af23913 source (export, this branch's tests): 6 failed, 9 passed (`test_alpha3_audit18` + `_audit16`):
the reader test and the refusal test (no explicit reader exists), both label tests, both genuine 0.5 RM tests (label),
and the tightened AUD16-02 test. The coverage, per-kind fingerprint, current-fixture and two-level tests pass on af23913
by design (af23913 had no wrong output): they are mutant guards, shown below. On the fix: 15 passed.

**Mutants** (the audit's `mutants18.py`, copied and re-pointed at this tree with `test_alpha3_audit18.py` first;
`E:\sx_a3_work\stats\aud18fix`): F02, F03, F05, F06, P08, P11, P12, P13 — all KILLED by the new tests, each with the
intended test (`mut_targets.out`). New Q-series on the correction itself: Q01 (identity default for an unknown schema),
Q02 (0.7 reader removed), Q03 (old label wording back) — all KILLED (`mut_q.out`).

**Verification** (logs in `E:\sx_a3_work\stats\aud18fix\`; real R 4.6.2, Windows venv, one pytest process at a time from
this agent; other agents' R-heavy suites were running concurrently):
- AUD16 32-file set + `test_alpha3_audit18.py` (covers `test_backward_compat`, every `test_alpha3_*`, every `test_w1_*`,
  `test_gui`): **731 passed, 6 skipped, 0 failed** (`suite33_fix.out`; the 6 are the declared W1 design skips).
- Full suite (73 files): **1730 passed, 241 skipped, 1 failed** (`suite_full_fix.out`, 89 min). The failure is
  `test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000`: its 100 000-row Rscript replay hit the test's own
  1800 s subprocess timeout; re-run alone it timed out again (`rerun_100k.out`) while 3-4 other R suites were running. The
  test exercises discovery validation, which does not import the typed-record modules changed here; it is recorded as an
  environmental time-out, NOT as a pass (to repeat on a quiet machine). The 241 skips are pandas-3 / no-op controls in
  `test_v140a2` and the W1 design skips.
- Simulated schema bumps: `sim\s03.out`, `s04.out`, `s05.out`; red on af23913: `red_on_af23913.out`.
- The audit's phase-2 run (13 AUD18 survivors against all 73 files) was NOT repeated: 8 of the 13 are now killed by the
  32-file set (a kill is final); the other 5 (M03, W03, N02, K19, P09; equivalent per the audit) would each need a full
  ~90 min suite run under the current load (about 7.5 h). Remaining action, unchanged: `mutall.bat` (prepared in
  `E:\sx_a3_work\stats\aud18fix`) once on a quiet machine.
