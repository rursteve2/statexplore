# v1.5.1 workstream `fix` — notes (reviewer G5 part A findings N1 - N5, N7)

Branch `v151/fix` from c26acd8 (the integrated candidate). Source of the findings: the reviewer's report
`E:\sx_v151_work\review\G5_partA_report.md` and probes `E:\sx_v151_work\review\probes\`. Raw red / green test output,
probe re-runs and reproduction logs: `E:\sx_v151_work\fix\redgreen\` and `E:\sx_v151_work\fix\probes\` (not
committed). Red runs use the same test file with `PYTHONPATH=E:\sx_v151_rev\src` (c26acd8) and
`PYTHONPATH=E:\sx_v151_base\src` (241076d).

New test file: `tests/test_v151_fix.py` (test names carry the finding id `G5_N<k>`). No new fixtures (every oracle is
computed in the test from closed-form / exact-rational algebra, SciPy tails or the existing V15-PF02 fixture).
**No new capability ids.** One new reason text (the existing v1.5.1 reason id `reiter_domain`, rewritten) and one new
invalid-option reason id on an existing pattern (`posthoc_adjust` with status `invalid` and no capability id, as the
invalid `alternative` refusal).

---------------------------------------------------------------------------------------------------------------------

## G5-N1 (P3, owner decision OWN-151-03) — Reiter small-sample D1 df outside its derivation domain

**Probe on c26acd8.** `p_reiter.py` / `p_reiter2.py` (reviewer): 78 of 147 grid points have c2 = v* - 4(1 + a) <= 0;
c26acd8 refused only where the expression was <= 0 and returned the expression elsewhere, e.g. `reiter_df(5, 27, 10)`
= 16117 against v* = 8.46 (dfc = 10, r = 5, k = 3, m = 10), and for r = 0 with dfcom 1..5 the limit v* (0.5, 1.2, 2,
2.857, 3.75) although c2 = v* - 4 < 0. 241076d: same values, plus ZeroDivisionError at dfcom = 3, r = 0 and
`reiter_t_lt_4` mislabels. Reachability: finite-df D1 joint / term tests of the lm-type routes (MI-R03 etc.; GUI
pooled analyses, records, exports) with small residual df or large between-imputation variability.

**Root cause.** The Reiter (2007) df is derived by matching moments that exist only for c2 > 0; the code (mitml form)
evaluated it outside that region and used the sign of the result (arbitrary there) as the only guard.

**Fix** (`src/statexplore/mi/pooling.py`): `reiter_df` returns NaN whenever `c2 <= 0` (formed as (v* - 4) - 4a, exact
for v* = 4) and `d1` refuses with `nonestimable / reiter_domain`; new helper `reiter_in_domain`; the k(m - 1) = 4 limit
(df2 = 4) is now applied only inside the domain (continuity with t -> 4+). Inside the domain c1 > c2 > 0, every term
of z is positive (v > 4); the exact limits are kept: a = 0 -> v*, |z| overflow next to the pole (c2 tiny positive)
-> 4. The unreachable c1 = 0 / c2 = 0 branch was removed. Reason text rewritten (human, states the condition and the
consequence). `src/statexplore/mi/records.py` `display`: a withheld joint / term test now adds a note
"<test>: <status> (<reason id>): <human reason>" (the table showed only the status); this reaches the GUI pooled view
(notes are rendered), the stored AnalysisResult messages and therefore exports / reports. Record bytes unchanged.

**Consumers checked.** `mi/routes.py` (joint_tests / term_tests carry `to_dict()` with status + reason; overall route
status unaffected — a withheld joint test never changes the pooled scalar estimates); GUI `missing_data.py` pooled
view (renders `display` tables + notes); `mi/results.py` stored tables (status column) + messages (notes); educational
code (`export/edu_code_routes/templates.py` MI08 computes D1 itself in base R and only says "compare with F(k, df)";
no Reiter df is generated — no change); teaching text (MI08 `d1` section describes D1 and the reference F(k, w1),
makes no claim about Reiter df availability — no change needed; a sentence could be added by the teach owner);
kit X151: no Reiter check; ATA contracts: ATA-216.d1 (PF06 VA6: t = 4, dfcom 30, c2 = 15.47 > 0, df2 = 4 kept; VA8
`reiter_t_lt_4` unchanged) and ATA-217.contrast_d1 (PF07 C05/C07, residual df ~ 100+, far inside) — all PF06 / PF07
tests pass unchanged; the c2 of every PF06 vector case was computed (`fix\scr\va6.py`): all D1 cases with finite
dfcom have c2 > 0.

**Existing v1.5.1 tests changed (unreleased, as the assignment allows):** `tests/test_v151_mcar_pooling.py`
(mcar workstream): `test_SX150_AUD_006_D1_reiter_df_matches_exact_rational_reference` now expects `reiter_domain` also
where the exact c2 <= 0 (new helper `_c2_exact`, exact rationals from the inputs); 
`..._audit_counterexample_is_the_limit_vstar` -> `..._audit_counterexample_is_a_typed_refusal_outside_the_domain`
(dfcom 3: v* = 2, c2 = -2; plus the dfcom 10 a = 0 limit v* = 110/13 as positive control);
`..._tiny_r_next_to_vstar_2_is_continuous_where_mitml_jumps_to_4` -> `..._is_refused_where_mitml_jumps_to_4`;
`..._reiter_df_poles_and_limits_closed_form` (pole c2 = 0 and v* = 2 now NaN; tiny positive c2 -> 4 added);
`..._positive_control_pf06_regular_values_unchanged` (regular set restricted to c2 > 0). Fixture files unchanged.

**Tests.** `tests/test_v151_fix.py::test_G5_N1_reiter_df_refused_outside_its_derivation_domain_exact_rational_oracle`
(288 points: 4 designs incl. t = 4 x 12 dfcom x 6 spreads; the exact-pole point k1m6-df15-s1 accepts refusal or the
limit 4), `::test_G5_N1_reviewer_counterexample_df_above_vstar_is_refused`,
`::test_G5_N1_exact_limits_inside_the_domain_are_kept`, `::test_G5_N1_withheld_joint_test_states_its_reason_on_the_display`.
**Oracle:** Reiter expression and domain in exact rationals written in the test (r exact from the binary64 inputs).

## G5-N2 (P3) — delta sensitivity on equivalence / noninferiority routes did not show the margin decision

**Probe on c26acd8.** `p_sens.py`: the table had only "CI excludes null"; the stored per-scenario `margin_decision`
(demonstrated at delta 0, not demonstrated at delta 2) was invisible (`p_sens_cand.txt`). Fix re-run:
`fix\probes\p_sens_fix.txt` (two new columns). 241076d: no margin decision stored at all (v1.5.1 addition).
Reachability: GUI delta grid on a TOST / NI analysis (screen table), stored AnalysisResult tables, exports.

**Root cause.** `results.sensitivity_tables` was written before the margin decision was recorded per scenario.

**Fix** (`mi/results.py`): additive columns "margin decision" and "margin decision differs from reference delta"
when (and only when) the scenarios carry `margin_decision`; new `margin_summary()` — one line with every scenario's
decision and whether it CHANGES — added to the AnalysisResult messages (report text) and to the GUI sensitivity view
(`gui/pages/missing_data.py`, 2 lines). `mi/sensitivity.py`: the stored note now names the column. Older records
(no `margin_decision`) display exactly the v1.5.0 7-column table (tested).

**Tests.** `::test_G5_N2_delta_grid_shows_each_scenario_margin_decision_and_its_flip` (real `delta_sensitivity` with
`routes.run` replaced by `routes.assemble` of per-scenario fits; decisions flip inside the grid),
`::test_G5_N2_positive_control_records_without_margin_decisions_display_as_before`. **Oracle:** Rubin /
Barnard-Rubin pooling written in the test + SciPy t tails -> TOST p -> decision per delta.

## G5-N3 (P4) — Little's MCAR refused valid data beyond about 1e+-154

**Probe on c26acd8.** `p_numeric.py` `mcar_huge_1e200` / `mcar_tiny_1e-200`: refused `mi.mcar.singular_covariance`
("constant (or nonfinite) observed values"). Fix: both ok, statistic 54.21137960061484 / ...483 = the unscaled value
(`fix\probes\p_numeric_fix.json`).

**Root cause.** `_standardize` summed and squared raw deviations (overflow to inf / underflow to 0).

**Fix** (`mi/mcar.py`): mean and SD computed on each column divided by a power of two of its magnitude (`_pow2`):
exact scaling, so the standardized data are bit-identical wherever the plain formulas did not over- / underflow (PF02
statistic stays exactly 25.391838850602873, tested). mu / Sigma in original units are withheld (`None`) when an entry
is beyond binary64 (a variance of ~1e+-400 cannot be represented) instead of inf / 0; the statistic, df and p are
unaffected. The back-transform suppresses the expected overflow warnings.

**Tests.** `::test_G5_N3_mcar_beyond_1e154_is_computed_and_exactly_invariant_under_power_of_two_scaling[600|-600|1000|-1000|0]`,
`::test_G5_N3_decimal_1e200_scales_agree_with_the_unscaled_statistic`. **Oracle:** invariance law under exact
power-of-two scaling and the native V15-PF02 tight value. Residual: data whose own sum overflows (|x| near 1e308
with opposite signs giving X - center overflow) still give the typed refusal.

## G5-N4 (P4) — MI ANOVA named Tukey for any invalid adjustment

**Probe on c26acd8.** `p_routes.py` `aud014_prepare_BH` / `_sidak`: refusal text "Tukey (studentized-range) ...".
Fix: "Unknown post-hoc adjustment 'BH': pooled ANOVA (MI-R09) accepts Holm, Bonferroni or none ...".
Reachability: API / replay of a spec (the GUI offers only holm / bonferroni / none for MI).

**Fix** (`mi/routes.py` `prepare`): "tukey" (any case) keeps `refused / posthoc_adjust / mi.option.posthoc_tukey`;
any other value not in holm / bonferroni / none -> `RouteRefusal("invalid", "posthoc_adjust", <text>)` with no
capability id — the existing pattern of the invalid `alternative` refusal. **No new capability id.**

**Tests.** `::test_G5_N4_unknown_adjustment_is_an_invalid_option_not_a_tukey_refusal[anova_oneway|anova_factorial]`.
**Oracle:** the production option list (`analysis.builders.BY_KEY[...]`) and the capability register text.

## G5-N5 (P4) — APA style printed the adjusted p as "< 1e-300"

**Probe on c26acd8.** `p_teach.py` `aud018_apa7`: "effect: p < .001, adjusted p (holm) < 1e-300"; ordinary adjusted
p 0.0123 printed "= 0.0123" next to an APA "p = .200". 241076d: "adjusted p (holm) = < 1e-300".

**Fix** (`teaching_library/render.py` `fact_line`): in `apa7` the adjusted p uses `apa_p` like p (p < .001, three
decimals without a leading zero, level-safe rounding); clinical / general keep `numfmt.p_phrase` (AUD-018 fix).
Adjacent: `analysis/reporting.py` "APA-style" uses `fmt_p_text` for p AND adjusted p alike (consistent, inherited;
not changed).

**Tests.** `::test_G5_N5_apa_style_adjusted_p_follows_the_apa_convention[0.0|1e-320|0.0004|0.0123|0.2]`.
**Oracle:** APA 7 rule written in the test; other styles = `numfmt.p_phrase`.

## G5-N7 (P4) — store broad exception catch

**Finding on c26acd8.** `_CONTAINER_ERRORS` included KeyError / TypeError / AttributeError (needed only for
malformed member records), so a programming error in the reader would be reported as `mi.store.integrity`.

**Fix** (`mi/store.py`): member records are validated explicitly in `_read_container` (dict with int `size`, not
bool, and str `sha256`, else `mi.store.integrity` "member inventory is malformed"); KeyError / TypeError /
AttributeError removed from `_CONTAINER_ERRORS`. Still fail closed (an exception returns no set). `_assemble`'s
inherited catch (malformed manifest content; KeyError / TypeError are the format errors there) is unchanged.

**Tests.** `::test_G5_N7_programming_errors_are_not_reported_as_damaged_archives`,
`::test_G5_N7_malformed_member_records_stay_typed_integrity_refusals[5 cases]` (positive control, green on both).

---------------------------------------------------------------------------------------------------------------------

## Red / green

`tests/test_v151_fix.py` (312 tests): **green** on this branch 312 passed (`redgreen/green_test_v151_fix.txt`);
**red on c26acd8** 191 failed / 121 passed (`redgreen/red_c26acd8_test_v151_fix.txt`); **red on 241076d** 194 failed /
118 passed (`redgreen/red_241076d_test_v151_fix.txt`). The passes on the red trees are positive controls: the N1 grid
points inside the domain (same df as before), the N3 unscaled case, and the N7 malformed-record refusals. Red kinds:
N1 behavioural (c26acd8 returns a df, e.g. ('ok', 4.0) at t = 4 or the expression value; 241076d also
ZeroDivisionError); 34 N1 grid points where c26acd8 already refused fail only on the rewritten reason text; N2 on
c26acd8 the margin columns are missing (behavioural), the N2 positive control fails there with AttributeError
(`margin_summary` is new API); N3 behavioural (typed refusal); N4 behavioural (Tukey text / capability id); N5
behavioural (`< 1e-300`, `= 0.0123`); N7 behavioural (KeyError reported as `mi.store.integrity`).

Existing tests for every changed module (this branch, one invocation at a time, R present; `redgreen/existing_*.txt`):
test_v150_pool_pf06 / predictions / records / refusals / routes_cond / routes_core / sensitivity 288 passed;
test_v150_mi_diagnostics / engine / mc / mcar / missingness / mnar / plan 80 passed; test_v150_mi_predeclared /
mi_store + test_v151_mcar_category / mcar_mcar / mcar_pooling / fix 622 passed; test_v150_migui_explorer / gui /
persist / pf15 19 passed, 1 skipped (the documented V150-REV-06 superseded test); test_v150_migui_plan_gui / sens /
store 4 passed; test_v151_routes / routes_gui / store / store_gui 79 passed; test_v150_teach_examples / gui / library /
sim 1130 passed; test_v151_teach_content / design / mi / report / sim 140 passed (after the change below; before it
1 failed: the test encoding N5); test_v151_kit / kit_cases / superseded / evid_sanitizer 23 passed. Final re-run of
test_v151_fix + test_v151_mcar_pooling: 559 passed.

**Second existing v1.5.1 test changed (unreleased; it encoded the N5 defect):**
`tests/test_v151_teach_report.py::test_SX150_AUD_018_fact_line_adjusted_p_bound[apa7]` asserted
"adjusted p (holm) < 1e-300" for every style; it now expects "adjusted p (holm) < .001" for apa7 (clinical / general
unchanged). The integrator should confirm this edit (the brief prefers reporting over editing existing tests).

## Files touched (merge risk)

`src/statexplore/mi/pooling.py`, `mi/records.py`, `mi/results.py`, `mi/sensitivity.py`, `mi/routes.py`,
`mi/mcar.py`, `mi/store.py`, `teaching_library/render.py`, `gui/pages/missing_data.py` (2 lines in the sensitivity
view); tests: new `tests/test_v151_fix.py`, changed `tests/test_v151_mcar_pooling.py` (see N1) and
`tests/test_v151_teach_report.py` (one assertion, see Red / green).

## For the integrator

- Release notes: D1 joint / term tests with finite complete-data df are now refused (`reiter_domain`) whenever the
  Reiter df is outside its derivation domain (OWN-151-03) — this includes r = 0 with complete-data df <= 5, which
  v1.5.0 and mitml answered; MCAR now computes for data beyond 1e+-154 (mu / Sigma withheld when not representable);
  delta grids on TOST / NI show each scenario's margin decision.
- Kit / ATA proposals: X151 check "D1 reiter_domain at dfcom 10, r = 5, k = 3, m = 10 and at r = 0, dfcom 3"; X151
  check "TOST delta grid margin-decision column flips"; no accepted contract output shape changed (the delta table
  columns are additive and only for records with margin decisions; ATA has no delta-grid case).
- Capability register: no new ids.

## Fable audit fixes (pre-refreeze)

Found by the independent fresh-context audits of candidate 86f4f34 (findings closure F-1/F-7, records R-01). All three
are inherited from v1.5.0 (red on 241076d and on 86f4f34); none changes a method, estimand, default or tolerance.

### SX151-POOL-F1 (P3) — deep t / F tails: untyped ValueError, NaN and silently wrong log p
- **Reproduction:** `pool_scalar([2.0, 2.0+1e-14, 2.0-1e-14, 2.0, 2.0], [1e-26]*5, 98)` -> `ValueError: math domain
  error` (pooling.py `_log_tail_integral`, `math.log(0)`), propagating through `routes.assemble`. Grid against native R
  (`pt` / `pf`, log upper tail): on 86f4f34 86 t/F cases raise ValueError, 15 return NaN (z >~ 1.3e154: `z * z`
  overflows in the density), and 34 F cases with x >= 1e10 return a finite but WRONG log p (too small by up to ~680
  nats, e.g. F = 1e300 on (1, 2): -1371.6 instead of -690.8). p itself underflows to 0 in all of them, so only the
  log-scale value (shown as log10 p) was wrong.
- **Root cause:** the tail integral of the density ratio was evaluated by quadrature over fixed multiples of a guessed
  decay length (1 / z for t; ~2 / d1 for F) while the true first-order decay length is z c / (df + 1) for t
  (c = 1 + df / z^2) and x / ((d1 + d2) r / 2 - d1 / 2 + 1) for F (r = d1 x / (d1 x + d2); polynomial tails); every piece integrated to (nearly) 0. Plus z^2 / d1 x / d2 formed
  in the double range.
- **Fix (`mi/pooling.py`):** `_log_tail_integral(log_ratio, scale)` takes the exact first-order decay length from the
  caller and integrates after the substitution t = scale (e^u - 1) (width O(1) in u for both the exponential start and
  the polynomial tail); `_log_sf_t_deep` / `_log_sf_f_deep` work in the scaled variable t = s / z (s / x) and use
  `_log1p_exp` for log1p(z^2/df) and log1p(d1 x / d2), so no intermediate leaves the double range for any finite
  statistic. `log_p_t(+-inf)` returns the exact limit. Body of the distributions (double tail functions) unchanged.
- **Adjacent paths:** chi-square deep tail (`_log_gammaincc_cf`, continued fraction, no quadrature) not
  affected; normal (`log_ndtr`) unaffected; D1/D2 use `log_p_f` (fixed).
- **Tests:** `tests/test_v151_pool2.py::test_SX151_POOL_F1_*` — 225 t and 81 F cases vs native R 4.6.2
  (`tests/fixtures/v151/pool2/`, generated by R only), closed forms for df = 1 (Cauchy, z up to 1e308) and df = 2
  (z up to 1e308), the audit counterexample end to end, positive control in the body. Grid agreement: worst relative
  error 1.5e-15.

### SX151-POOL-R01 (P4 product / P3 record) — Barnard-Rubin df +inf for nu_com ~ 0.7e154 - 1.9e154
- **Root cause:** `(m - 1) * nu_obs` overflowed while `nu_obs` itself was finite (window DBL_MAX/(m-1) < nu_obs <=
  DBL_MAX); the divided-through form was used only when `nu_obs` overflowed.
- **Fix:** `barnard_rubin_df` uses the divided-through expression whenever the product overflows; ordinary inputs take
  the unchanged inherited expression (bit-identical, positive control).
- **Tests:** `test_SX151_POOL_R01_*` — exact Fraction Barnard-Rubin df at 11 complete-data df from 5 to 1.7e308.

### SX151-POOL-F7 (P4) — extreme-magnitude oddities
- Infinite statistic (se subnormal, `pool_scalar([1e150]*2, [5e-324]*2, 1)`) gave status ok with p = NaN: now typed
  `nonestimable / not_representable`.
- D2 at r near DBL_MAX gave `F_untruncated = -inf` (the product (m+1)/(m-1) r overflowed): recomputed divided through
  (exact value -7/3 for `d2([0, 1.7e308], 1)`, Fraction oracle).
- Non-numeric D2 statistics (`None`, `"NA"`) raised TypeError in `d2`; missing `stat_df` raised TypeError in
  `routes._assemble_d2`: both now typed `invalid / nonfinite`.
- **Not changed (listed):** `VectorPool.to_dict()` can still carry a float inf inside the B / T matrices for 1e308-scale
  inputs (changing matrix entries to "Inf" strings would alter the stored record shape; unreachable from real fits).

### Evidence
- Red on v1.5.0 (241076d): `fix/redgreen/pool2_red_v150_241076d.txt` — 148 failed / 189 passed.
- Red on candidate 86f4f34: `fix/redgreen/pool2_red_cand_86f4f34.txt` — 144 failed / 193 passed (86 ValueError,
  15 NaN, 34 wrong finite F log p, 3 R01 +inf df, 6 F7).
- Green: `fix/redgreen/pool2_green_fix.txt` — 337 passed.
- Existing suites for the changed modules: `pool2_existing_a.txt` (pf06, mcar_pooling, v151_fix, v150/v151 kit cases,
  teach_sim, v151_routes: 891 passed), `pool2_existing_b.txt` (v150 pool predictions/records/refusals/routes/
  sensitivity, v151_superseded: 104 passed), `pool2_existing_c.txt` (migui pf15, v151_store, migui gui: 51 passed,
  1 skipped = documented V150-REV-06 binding), `pool2_existing_d.txt` (v150/v151 kit, pf017: 26 passed).
