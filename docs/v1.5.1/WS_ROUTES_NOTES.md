# v1.5.1 workstream `routes` — pooled MI routes (SX150-AUD-007, -008, -009, -011, -012, -013, -014; V150-PF17-01)

Branch `v151/routes` from 6cb4473 (= v1.5.0 build 241076d + records). Baseline for every red run: `<v1.5.0 build worktree 241076d>`
(241076d, read-only). Evidence folder: `evidence/work/routes/redgreen/`.

Common reproduction: the round-2 probe `in/r2/reproduce.py` with `PYTHONPATH=<v1.5.0 build worktree 241076d>/src` →
`redgreen/reproduce_r2_on_241076d.json` (every claim of AUD-007/008/009/011/012/013/014 reproduced as described). On
the candidate the unmodified probe stops at the AUD-014 block because `prepare` now refuses Tukey; a copy that only
wraps that block in try/except (`routes/reproduce_wrapped.py`) gives `redgreen/reproduce_r2_wrapped_on_candidate.json`.

Tests: `tests/test_v151_routes.py` (37 tests) and `tests/test_v151_routes_gui.py` (2 offscreen GUI tests with real mice
runs). Red on 241076d: 38 failed, 1 passed (`redgreen/red_v150_241076d.txt`; the one pass is the AUD-008 positive
control). Green on the candidate: 39 passed (`redgreen/green_candidate.txt`).

Command (green): `cmd.exe /c 'evidence/work/t_routes.bat gr1 tests\test_v151_routes.py tests\test_v151_routes_gui.py'`
Command (red): same files with `PYTHONPATH=<v1.5.0 build worktree 241076d>/src` (`evidence/work/routes/base_t.bat`).

---------------------------------------------------------------------------------------------------------------------

## SX150-AUD-007 — selected one-sided alternative ignored by the MI routes

**Reproduction (241076d).** Probe: t_one_sample mu = 3.3, Q = (4.9, 5.1), U = 0.67667, complete-data df 9; requested
greater / less / two.sided all returned `alternative: two.sided`, p = 0.0823368, CI [3.0173, 6.9827]. Independent
SciPy tails at the pooled df: greater 0.0411684, less 0.9588316. Native: on the PF07 completions every one-sided
configuration (A-E, G) returned the two-sided p and interval; the complete-case comparator likewise.

**Reachability.** GUI: Missing Data & Imputation > Pooled Analyses offers "Alternative hypothesis" (Two-sided / Less /
Greater) for t_one_sample, t_independent, t_welch, t_paired and prop_one (generic option builder); the option was stored
in the spec, passed to the per-imputation production body, and ignored by pooling. Also the complete-case comparator
(Sensitivity tab), the stored AnalysisResult tables, exports and the educational code. Decision reverses at 0.05 for
'greater' in the probe.

**Severity.** P2 confirmed (wrong p value, wrong interval sidedness and possibly reversed decision on an ordinary GUI
path; no crash, the record says two.sided, so it is visible on inspection).

**Root cause.** `assemble` called `pool_scalar` without `alternative` (and only when the null was nonzero);
`pool_scalar` supports the alternative for p but always forms the two-sided interval; `complete_case` likewise always
used the two-sided tail and quantile. One root cause (alternative not threaded through the route layer), three call
sites.

**Convention matched (not invented).** The inherited non-MI t tests are `stats::t.test(alternative =, conf.level =)`
whose interval is one-sided at the confidence level: greater → [est − t_{level,df}·SE, ∞), less → (−∞, est +
t_{level,df}·SE] (analysis/builders.py; reporting EXT-A4-12 "the test's own interval follows its alternative"). prop.test
(prop_one production) uses the same sidedness. The pooled route uses the same rule with the pooled Barnard-Rubin df.

**Fix.** `mi/routes.py`: `_ALT_KEYS`, `alternative_of`, `one_sided`, `interval_label`, `_alternative_note`; assemble
pools each term with the selected alternative and the matching one-sided bound, records `alternative` (record and term),
`interval` (term) and a note stating H1 and the bound convention; `complete_case` uses the alternative for p and the
one-sided quantile/bound. `mi/records.py`: the pooled-table column labels become "95% one-sided CI (greater)" and
"p (one-sided, greater)" only for one-sided records (two-sided records display exactly as before).
`mi/sensitivity.py::with_complete_case`: labels both intervals one-sided. Educational code
(`mi/edu_binding.analysis_of` + `export/edu_code_routes/mi._test_lines`): when the alternative is one-sided or mu ≠ 0, the
concise script adds the pooled t statistic against mu, the one-sided `pt()` tail and the one-sided `qt(conf)` bound
after `summary(pool)` (two-sided test of 0 unchanged). `pooling.py` is NOT changed (its existing `alternative`
argument is used; the one-sided bound is formed in the route layer from `t_quantile`).

**Tests.** `test_SX150_AUD_007_pooled_p_and_bound_follow_the_selected_alternative_scipy_oracle[greater|less|two.sided]`,
`test_SX150_AUD_007_boundary_and_deep_tail_beta_oracle`,
`test_SX150_AUD_007_native_R_pooled_one_sided_and_complete_case[A..G]`,
`test_SX150_AUD_007_educational_code_tests_the_selected_alternative`, GUI part of
`test_SX150_AUD_007_008_013_014_routes_through_the_gui`.

**Oracles.** (1) Rubin + Barnard-Rubin df written in the test with numpy, tails/quantiles by `scipy.stats.t`; (2)
deep tail by the incomplete-beta identity `I_{df/(df+t²)}(df/2, 1/2)/2` (`scipy.special.betainc`; the app uses
stdtr / its own log-integral); (3) native R fixture `tests/fixtures/v151/SX150-AUD-007/` (plain t.test per completion,
mice::pool.scalar, pt/qt by hand; complete case = t.test(alternative, conf.level)) covering nonzero null, reversed
direction (Welch, p ≈ 0.95), independent / Welch / paired / proportion, 90 % / 95 % / 99 %, deep tail (paired p ≈
6e-23, compared on log p), two-sided positive control (F); (4) the educational lines evaluated in R on the app's own
completions (as.mids) reproduce the app's p and bound to 1e-9. Exact boundary (estimate = null) gives p = 0.5.

**Positive controls.** Two-sided records: numbers identical to v1.5.0 (existing V15-PF07 / PF08 route tests and the ATA
fixtures unchanged and passing; config F matches native R; on 241076d config F's pooled values already matched and it
fails only on the new `alternative` field).

**Residual.** prop_one is pooled on the logit scale (Wald), its one-sided test is on that scale (monotone, same
hypothesis); as in v1.5.0 the production score test is not pooled (labelled). Equivalence / noninferiority have their
own direction options (unchanged). The Teaching Studio links lessons only (no result-bound p text), and the MI08 numeric
example is explicitly two-sided — no teaching text change needed.

## SX150-AUD-008 — imputed t-test group membership accepted

**Reproduction (241076d).** Probe: group g with one missing code imputed A in one frame, B in the other (5/3 vs 4/4);
`prepare` accepted for t_independent and t_welch, although MI-R01 declares "group membership observed (never imputed)".

**Reachability.** GUI: any categorical plan target with two categories can be chosen as the t-test group (the slot
lists the plan's variables); the set's imputed codes were pooled as group labels. Reproduced through the GUI in
`test_SX150_AUD_007_008_013_014_routes_through_the_gui` (group ev, an imputation target) — on the candidate the stored
result is refused with `[mi.option.group_imputed]`.

**Severity.** P2 confirmed (contract violation on a GUI path; the pooled estimand silently differs from the declared
one).

**Root cause / adjacent routes.** `prepare` protected only `exposure` (design_vars). Checked every enabled route:
MI-R01 t_independent / t_welch (group, contract: observed) — fixed; MI-R11 equivalence_tost / noninferiority Welch
design (its estimate and df are declared "as MI-R01 / R02", same group restriction) — fixed; MI-R02 paired (pairs within
a row, no group); MI-R03/R04/R05/R06/R07/R08/R09/R17 factors are model predictors, not group membership — imputing a
categorical predictor is legitimate MI under the congeniality requirement and the contract states no restriction (kept;
positive control); MI-R10 assoc_table (both variables are analysis variables, D2) — no restriction declared; exposure
already protected; cluster / weight / ID variables are never imputed by the plan (`mi.plan.role_key_target`) and every
clustered route is refused (MI-R12/13/14/20).

**Fix.** `check_completed(..., group_vars=)` refuses when the group has any missing value in the analysis view
(`RouteRefusal("refused", "group_imputed", ..., "mi.option.group_imputed")`, message names the variable and the count);
`prepare` passes the group for `_GROUP_OBSERVED`. New capability id `mi.option.group_imputed` in
`mi/route_capabilities.METRIC_REFUSALS` (resolvable by `registry.refusal_id`).

**Tests.** `test_SX150_AUD_008_imputed_group_membership_is_refused_with_typed_id[t_independent|t_welch|equivalence_tost|noninferiority]`,
`test_SX150_AUD_008_positive_control_observed_group_with_imputed_outcome_is_accepted` (also: lm with an imputed factor
still accepted), GUI test above. Oracle: the contract text itself (refusal must happen; no numeric oracle needed).

**Owner decision (not taken).** A scientifically valid "imputed group" estimand would need a new, independently
validated route; not added (scope).

## SX150-AUD-009 — R NA / null estimate crashed assemble with TypeError

**Reproduction (241076d).** Probe (synthetic payload): TypeError float(None). Native (real worker, real R extractor):
prop_one with every observed value 'No' and every imputation 'No' → the worker sends `est: [null], V: [[null]]`
(jsonlite `na = "null"`, verified on the raw response) → TypeError in assemble on 241076d. Perfect correlation in one
completed dataset (cor_pair, |r| = 1) → `est: [null]` → TypeError.

**Reachability.** GUI pooled analyses: the job fails with a generic "did not complete: TypeError" (no typed record, no
stored result). Mixed prop_one cases (k = 0 in only some imputations) were ALREADY a typed refusal in v1.5.0
(`incompatible_coding`: the event category is absent there; verified natively, test documents it), so the prop_one crash
needs k = 0 (or k = n) in every completed dataset; |r| = 1 needs exact collinearity in a completed dataset; NA
coefficients (aliasing) would hit the same line.

**Severity.** Proposed P3 (narrow data conditions; fails closed — nothing wrong is shown — but untyped and unstored).

**Root cause.** assemble converted `est` / `V` with bare `float()`; the existing "nonfinite" branch came after the
conversion, so R NA (JSON null) never reached it. Same pattern: missing complete-data df was silently turned into ∞
(`_df(None)`), malformed covariance rows, chi-square statistic for D2, complete-case df.

**Fix.** `mi/routes.py`: `_fnum` / `_finite` / `_nonestimable_parts` normalize every per-imputation pooled input
(estimate, covariance shape and values, complete-data df, D2 statistic) BEFORE conversion; any problem → status
`nonestimable`, reason `nonfinite`, `affected_imputations`, per-imputation `nonestimable` list, message with causes; no
pooling over the remaining imputations. `_per_imp_record` keeps None values (per-imputation identity retained);
`complete_case` refuses a missing df instead of assuming ∞.

**Tests.** `test_SX150_AUD_009_native_R_NA_estimate_gives_typed_nonestimable_result` (real R; raw serialization asserted),
`test_SX150_AUD_009_null_variance_df_and_statistic_are_nonestimable_not_TypeError` (null V, null df, empty / ragged V,
null D2 statistic; positive control pooled exactly by the test's own Rubin algebra).

## SX150-AUD-011 — plan comparison accepted different specifications; sensitivity lock not bound to its base

**Reproduction (241076d).** Probe: two records, same key / variables / options, levels 0.90 vs 0.99 → status ok,
"conclusion agrees: false", note attributes the difference to the imputation plans. Static concern confirmed by
reading and by test: `SensitivityPlan.plan_hash` omits result / set / spec / term; `show_result` keeps `sens_plan`;
`run_delta` uses the CURRENT result and term — after locking on term x, switching the term (or the shown pooled result)
ran the scenarios for the new term / result under the old plan hash.

**Reachability.** `compare_plans`: API (the GUI reruns the same spec on the other set, so a level mismatch is not an
ordinary GUI path; but nonestimable term rows crashed with float(None) on the GUI path). Lock binding: GUI reachable
(Sensitivity tab).

**Severity.** P3 confirmed (mislabelled comparison at the service boundary; post-hoc retargeting of a "prespecified"
grid in the GUI undermines the prespecification record).

**Fix.** `mi/sensitivity.py`: `specification_differences` (every field of the fixed spec: key, variables, options incl.
alternative/margins/adjustment, contrasts, joint tests, prediction grid, level; record level; alternative; analysis view
via sample flow — rows in view, complete cases, missing cells; per-term null/alternative) → typed refusal
`different_analysis` with the differences listed; nonestimable term rows reported (`status: nonestimable`,
`conclusion_agrees: None`, shown "n/e"); attribution note rewritten (states that the specification was verified
identical); equivalence/NI decisions compared separately (`margin_decisions`). Lock binding: `SensitivityPlan.binding`
(base record digest, set id, spec SHA-256, term) — part of the hash only when set, so v1.5.0 plans hash/serialize as
before; `plan_binding`, `binding_mismatch`; `delta_sensitivity` refuses a bound plan for another spec / term
(`plan_binding`). GUI (`gui/pages/missing_data.py`): the lock records the binding and shows result / set / term; the
delta button is disabled with `[UI-MI-SENS-UNLOCKED]` "Not locked for the current selection: ... locked for another
compared term / pooled result ..." when the term, result, set or analysis changed; `run_delta` re-checks.

**Tests.** `test_SX150_AUD_011_plan_comparison_requires_the_complete_specification`,
`test_SX150_AUD_011_native_sealed_records_with_different_levels_are_not_compared` (real sealed records, positive control
compared), `test_SX150_AUD_011_locked_grid_is_bound_to_its_base_result_term_and_analysis`,
`test_SX150_AUD_011_locked_grid_is_not_reused_after_switching_term_or_result` (GUI).

**Residual.** Equivalence/NI delta sensitivity: the tipping table still uses the ordinary CI vs 0; it is now labelled in
the record notes and each scenario row carries its margin decision. Whether tipping should use the margin decision is
an owner decision (see below).

## SX150-AUD-012 — premature overflow of back-transformed values

**Reproduction (241076d).** `_transform('log', qbar 709.5, [709.1, 709.7])` → three "Inf" although exp is finite
(1.35499e308 [9.0827e307, 1.65498e308]). Prediction log link: `exp(x) if x < 709 else inf` (same). Additional case
checked (auditor did not claim it reproduced): logistic prediction with an unbounded pooled interval returned
`ci_high = inf` for a probability (now 1.0).

**Reachability.** Boundary only (link-scale values ≥ 709 or pooled df small enough to make the interval unbounded);
not an ordinary GUI case.

**Severity.** Proposed P4 (display/record value at the edge of double range; link-scale values were always exact).

**Fix.** `mi/routes.py`: `_exp` uses the true binary64 limit (math.exp, overflow caught; log(max double) =
709.7827); "Inf" from overflow is labelled (`overflow` list + `overflow_note`; display note) and distinguished from an
unbounded (+∞) bound; `predictions` response scale: identity ±∞, logit 0/1, log 0/Inf for unbounded link ends; log-link
overflow labelled; link-scale estimate kept.

**Tests.** `test_SX150_AUD_012_back_transformation_uses_the_true_double_limit` (50-digit `decimal` exp oracle),
`test_SX150_AUD_012_prediction_response_scale_limits`.

## SX150-AUD-013 — margin-test results missing from the standard display / export path

**Reproduction (241076d).** Probe: TOST record status ok, p_TOST 1.578e-4, 90 % CI [−0.1547, 0.2547], equivalent; the
display / stored tables showed only the ordinary pooled difference (p 0.6397, 95 % CI).

**Reachability.** GUI Pooled Analyses result view, stored AnalysisResult tables (project, report/export), for
equivalence_tost and noninferiority. Adjacent omissions confirmed by source and test: named contrasts, ANOVA marginal
means and pairwise contrasts (with their adjustment) were never on the display/export path; predictions only on screen
(ad-hoc raw dump), not in stored tables.

**Severity.** P2 confirmed (the conclusion of the analysis absent from every standard surface; the visible p is the
ordinary test, inviting "nonsignificant = equivalent" misreading).

**Fix (values unchanged, display only).** `mi/records._extra_tables`: margin test table (TOST: margins, alpha, both
component p values, p_TOST, (1 − 2α) CI, decision; NI: margin, direction with H1, alpha, one-sided p, (1 − α) one-sided
bound, decision; non-ok margin test: status/reason), pooled contrasts, marginal means, pairwise contrasts (unadjusted
and adjusted p + adjustment), predictions (link and response estimates/CIs); display note contextualising the ordinary p.
`mi/results.DISPLAY_TABLES` adds them to stored/exported tables after the v1.5.0 tables (a record without these fields
gives exactly the v1.5.0 tables). GUI `show_result` renders the same tables (replaces the raw predictions dump).

**Tests.** `test_SX150_AUD_013_margin_test_is_on_the_standard_display_and_export_tables[...]` (TOST equivalent / not
equivalent; NI higher-better demonstrated, lower-better demonstrated, higher-better not demonstrated) with SciPy t-tail
oracles formatted through numfmt; `test_SX150_AUD_013_nonestimable_margin_test_and_records_without_extras_display_as_before`;
`test_SX150_AUD_013_adjacent_contrasts_marginal_means_and_predictions_are_displayed`; GUI test (screen + stored tables).

## SX150-AUD-014 — ANOVA adjustment accepted (incl. Tukey) and always replaced by Holm

**Reproduction (241076d).** Probe: `prepare` accepted one-way ANOVA with adjust = tukey; `marginal_means` had no
adjustment parameter and always applied Holm. Native: bonferroni and none also silently gave Holm.

**Reachability.** GUI: the MI page builds options from the production spec (ADJUST: Holm / Tukey / Bonferroni / None).

**Severity.** P2 confirmed (user's selected method silently substituted; Tukey declared refused but accepted).

**Inherited route / contract.** Non-MI anova_oneway / anova_factorial offer holm, tukey, bonferroni, none. MI-R09 route
text: "Tukey ... refused (Holm / Bonferroni over pooled contrasts are offered)". Implemented exactly: holm, bonferroni,
none (family = a factor's pooled pairwise p values, as before); Tukey → typed refusal.

**Fix.** `prepare`: adjust not in (holm, bonferroni, none) → `RouteRefusal("refused", "posthoc_adjust", ...,
"mi.option.posthoc_tukey")` before R (new id in METRIC_REFUSALS). `marginal_means(..., adjust=)`: Holm or Bonferroni
(`bonferroni()`, = p.adjust) or none; records `adjust`, `adjustment` text, `p_<method>` and `p_adjusted` (Holm keeps its
v1.5.0 field `p_holm`). `routes.mi_option_choices` + GUI `_option_widget(o, key)`: the MI ANOVA option list is exactly
Holm / Bonferroni / None. ANCOVA (MI-R03) has the production adjust option but no pooled pairwise comparisons: a record
note now says so (nothing was being adjusted; no silent claim).

**Tests.** `test_SX150_AUD_014_tukey_is_refused_at_prepare_and_not_offered[anova_oneway|anova_factorial]`,
`test_SX150_AUD_014_native_R_selected_adjustment_matches_p_adjust[holm|bonferroni|none]` (3 groups; fixture
`tests/fixtures/v151/SX150-AUD-014/`: lm per completion, pool.scalar, p.adjust — Holm and Bonferroni differ on 2 of 3
contrasts), GUI option list in the GUI test.

## V150-PF17-01 — PMM known limitation guidance (disposition)

Reviewed: release notes section 4 and `docs/v1.5.0/pf17/PF17_RESULTS.md` state the limitation accurately (slope
coverage 0.900 / 0.926, interaction coverage 0.856 with the passive product term, norm diagnostic rerun of DGP 1-2 met
every band). In the application the recommendation rationale only said "pmm ... is the core default for this type" (no
user warning) and the Teaching lesson MI03 says tail missingness biases PMM and that interactions must be in the
imputation model "otherwise those effects are attenuated" — incomplete: PF102 found attenuation even WITH the passive
product term. **Disposition: guidance added, default and thresholds unchanged.** `mi/plan.PMM_LIMITATION` is appended
to the pmm method rationale shown before every run (tail concentration, interaction attenuation even with the product
term, coverage numbers, consider norm after checking the normal model; norm can impute outside the observed range). The
rationale is not part of plan identity (plan_id unchanged; test asserts it). Not changed: the MI03 lesson text (Teaching
library, `teach` workstream) — recommended wording for them: "...otherwise those effects are attenuated towards zero;
with pmm they can stay attenuated even when the product term is in the plan (V150-PF17-01)". Test:
`test_V150_PF17_01_pmm_recommendation_states_the_known_limitation_without_changing_the_default`.

---------------------------------------------------------------------------------------------------------------------

## Existing tests run for every changed module (candidate)

| batch | files | result |
|---|---|---|
| A | test_v150_pool_records, _refusals, _sensitivity, _pf06, _routes_core, _routes_cond, _predictions, test_v150_mi_plan | 315 passed |
| B | test_v150_mi_mnar, _engine, _store, _diagnostics, _mc, test_v150_docs, test_v150_carry_a08, test_v150_teach_library | 903 passed, **2 failed** (below) |
| C | test_v150_migui_gui, _sens, _pf15, _store, _persist, _plan_gui, _explorer, test_v150_fix_explorer | 26 passed |
| D | test_v150_rcode_routes, _static, _adverse, _gui, test_v150_kit, test_a5_teach | 306 passed |

Raw logs: `redgreen/existing_A.txt` ... `existing_D.txt`. The 2 failures are inventory tests that encode the v1.5.0
capability register: `test_v150_docs.py::test_A03_docs_capability_register_has_every_live_registry_id` (missing rows
`mi.option.group_imputed`, `mi.option.posthoc_tukey`) and `test_v150_docs.py::test_Q02_docs_registers_are_reproducible`
(make_registers.py now emits those two rows). Both pass on 241076d (run from the base tree). Not edited (registers are
the integrator's): the integrator must add the two capability rows (v1.5.1 register) and regenerate.

## Owner decisions needed

1. Equivalence / noninferiority MNAR delta sensitivity: the tipping logic still uses the ordinary "CI excludes 0"
   conclusion (now labelled, and each scenario row carries its margin decision). Options: (a) keep, labelled (current);
   (b) tip on the margin decision (equivalent / noninferior) — a method change of the sensitivity display; (c) refuse
   delta tipping for margin routes (scope reduction).
2. Imputed group membership for t tests (AUD-008) is refused per contract; a validated estimand for imputed groups
   would be new scope.

## Proposed kit / ATA checks

- ATA-217 (pooled routes): unchanged numbers expected (two-sided configs; adverse cases do not involve a missing group);
  new record fields (`alternative` on t-test / prop_one records) are additive — run the ATA source pilot on the
  candidate tree to confirm the frozen ATA-217 checks.
- Kit: add a one-sided MI t-test case (PF07 config A or D) against the SX150-AUD-007 fixture; an ANOVA Bonferroni
  case against the SX150-AUD-014 fixture; a Tukey refusal check (`mi.option.posthoc_tukey`); an imputed-group refusal
  (`mi.option.group_imputed`); TOST display table presence.
- Capability register v1.5.1: two new refusal ids (above).

## Files touched outside the routes area (merge risk)

- `src/statexplore/mi/plan.py` (rationale text constant only; plan identity unchanged) — mi/plan owner.
- `src/statexplore/mi/edu_binding.py`, `src/statexplore/export/edu_code_routes/mi.py` (educational code: additive
  `alternative` / `mu` keys and lines only when one-sided or mu ≠ 0) — teach / rcode area.
- `src/statexplore/gui/pages/missing_data.py` (option list filter, result tables, sensitivity lock binding).
- `src/statexplore/mi/route_capabilities.py` (2 new ids) → capability register rows (integrator).
- `src/statexplore/mi/pooling.py`: **not changed** (mcar owns it); the routes call its existing `alternative` argument.
