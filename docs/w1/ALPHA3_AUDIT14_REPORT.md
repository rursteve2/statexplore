# ALPHA3-AUD14: corrective re-audit of AUD11-01..09 and the AUD11 surviving mutants

Target: `a3/ui` @ `ddf099b549c3888b58367f0a5a68848419e45174` (corrections in `c66b1d9c248c6cc2569514aef52fe0e727f2e14a`),
pinned read-only at `E:\sx_a3_aud14b` (clean working tree). Predecessor: `17a3148c9f99727dbca49029a2d238a279c0faf7`
(ALPHA3-AUD11). Diff `17a3148..ddf099b`: 16 files, +790 / −106.

Scope:
- the corrections for AUD11-01..09;
- the 7 AUD11 surviving mutants: N03, N04, N11, N15, N17, N19 and N21;
- regressions;
- test strength.

Requirements: `W1_A+B.md` (W1.08 / W1.09), the B annex, and `testing\Fable_Audit_Protocol.md`.

Auditor: independent. I did not write or change any code under review. `E:\sx_a3_aud14` was not touched. Nothing was
written to C:.

Probes, outputs and runners are in `E:\sx_a3_work\audit14\`:
- the AUD9 and AUD11 probes re-pointed at the pin, with their outputs:
  - `probes_aud9_rerun.out`;
  - `{multinom,mixed,plots,facts,inject,misc,gui}_run.out` / `*_probes.out`;
- the new AUD14 probes:
  - `test_aud14_scale.py` → `scale_probes.out`;
  - `test_aud14_mixed.py` → `mixed14_probes.out` / `mixed14_run.out` / `mixed14_gee.out`;
  - `test_aud14_plots.py` → `plots14_probes.out`;
  - `test_aud14_sheet.py` → `sheet_probes.out`;
- the red run of the developer's tests on 17a3148, `red_on_17a3148.out`;
- the mutant runner `mutants14.py` → `mutants14.out` / `mutants_run.log`;
- the regression run, `regression.out` / `regression.xml`;
- runners: `pt.bat`, `pta.bat`, `py.bat`, `red.bat` and `mut14.bat`.

Scratch is in `E:\sx_tmp\aud14\`.

Oracles. None of them is the application's own output:
- statsmodels MNLogit (multinomial);
- a fresh `Rscript --vanilla` lmerTest / pbkrtest Kenward-Roger fit in its own folder (`E:\sx_tmp\aud14\fresh_kr_src`);
- statsmodels / SciPy / own GLS (the AUD11 probes);
- openpyxl and raw sheet XML (xlsx cell types);
- synthetic tables whose scale is known by construction.

## 1. Closure table (AUD11)

| Item | Verdict | Evidence |
|---|---|---|
| AUD11-01 (P1) multinomial scale | **VERIFIED_FIXED** | See below the table. |
| AUD11-02 (P2) Kenward-Roger source | **VERIFIED_FIXED** | See below the table. |
| AUD11-03 (P2) source identity | **PARTIAL → AUD14-01 (P2)** | Rows, outcome values and design are now compared. Every edit of those is flagged, the source is relabelled "refitted on the current data / coding" and `same_rows_as_fits` = False (`mixed14_probes.out`). **The participant grouping is not part of the identity:** regrouped IDs are still reported as "as fitted" with the same rows (AUD14-01). |
| AUD11-04 (P2) plot verifier | **PARTIAL → AUD14-02 (P2)** | See below the table. |
| AUD11-05 (P2 xlsx / P3 CSV) | **xlsx VERIFIED_FIXED; CSV / TSV / clipboard PARTIAL → AUD14-03 (P3)** | See below the table. |
| AUD11-06 (P3) orientation parser | **VERIFIED_FIXED** | `misc_run.out` R3: decimal labels 0.5 / 1.5. All five roster rows read "0.5 vs 1.5" and there is no Check. AUD9 p4 / p5 (reversed sources) still pass. The group1 / group2 option path is untested (mutant Z23 survives; see AUD14-04). |
| AUD11-07 (P3) comparison presentation | **VERIFIED_FIXED (cosmetic residue AUD14-06)** | Binary mixed rows carry the OR interval with `estimate_scale` = log-odds (`mixed_run.out` M3). The statistic is named. Key facts do not start with "approach: (Intercept)". The REML values are in `REML_values_not_comparable` and AIC / BIC are blank. The roster has a `diagnostics` column. Z24 and Z25 are killed. |
| AUD11-08 (P3) trajectory labels | **VERIFIED_FIXED** | "other predictors held at x = 1.919": the display name, 4 significant digits, against the oracle mean 1.91904. "not marginal" appears only for the logit model. The Educational view does not contain the payload (`misc_run.out` R1), and the exact script still replays fresh: "Model identity reproduced … Results reproduced". Z20 is killed. |
| AUD11-09 (P3) key facts | **VERIFIED_FIXED** | A 3-factor ANOVA shows 7 of 7 effect rows (`facts_run.out`). The superiority null is 0.5, and log-named measures are judged against 0 (K3). The no-invented-number check passes for all 17 results (19 / 19 "tokens not found: []"). |
| Mutants N03, N04, N11, N15, N17, N19, N21 | **ALL KILLED** | I re-anchored each mutant myself on the corrected code (`mutants14.py`). Each is killed by `test_alpha3_audit11.py` (`mutants14.out`). |
| Red evidence | **CONFIRMED** | The developer's `tests/test_alpha3_audit11.py` run against the 17a3148 source fails **15 of 15** (`red_on_17a3148.out`). On ddf099b it passes. |

**AUD11-01 evidence: AUD11 probe.** `multinom_run.out`: "x [B vs A]: the 95% interval [0.635, 1.137] on the ratio scale (RRR) includes the null value 1". This matches exp(MNLogit CI) = [0.635, 1.137]. B is never paired with the RRR interval, in any of the four styles or in Key facts.

**AUD11-01 evidence: heuristic battery** (`scale_probes.out`, 13 synthetic tables of known scale). No row is judged on the wrong scale:
- **B near 0 with a ratio near 1.** RRR intervals are judged against 1; coefficient intervals against 0.
- **Every row brackets both.** Not judged ("unknown").
- **Single rows.** Bracketing both: unknown. Bracketing one: correct.
- **Mixed rows** (one brackets both, one only the ratio): judged on the ratio scale, correctly.
- **Separation** (interval [0, ∞]): correct. When every row is separated: unknown.
- **B = 0 exactly:** correct.

**AUD11-01 evidence: real C42 / mblogit runs.** n = 40 with 3 categories, a rare category (6 rows), and a mixed mblogit fit with B near 0: 0 wrong judgements against MNLogit. The mblogit case was code proof only in AUD11; it is now executed. Mutant Z04 (heuristic off) is killed.

**AUD11-02 evidence.**
- KR source (`mixed14_probes.out` K): the plan is REML / KR, then ML / Satterthwaite (labelled "; Satterthwaite df"), then two GEEs.
- All 4 fits are OK, with no false identity Check.
- **The source and "as fitted" KR df equal a fresh-Rscript lmerTest KR oracle to 1e-6:** 48.295074, 118.440189, 37.928987 and 129.991722.
- `check_plan` against `run` (5 variants: binomial AGQ 5, binomial random slope, Gaussian REML + LRT, Gaussian slope + KR, GEE AR(1) source): every accepted plan ran without raising.
- GUI (`gui_run.out` G1[kenward_roger]): the button is enabled, 4 fits and the comparison are added, all OK.
- Z09 is killed. Z08 (`check_plan` validates nothing) and Z26 (the page bypasses `check_plan`) **survive**: no test has an impossible plan.

**AUD11-04 evidence: what is now detected** (tamper matrix, `plots14_probes.out`):
- factorial cells: mean (+5 and +1e-6), lo, hi, a cell's labels, a dropped cell, the binding;
- one-way: mean, lo, hi, swapped labels;
- Welch: mean, lo, hi, swapped labels, a dropped group;
- Gaussian lme4 with continuous time: fit, lo, hi, x, series, observed (+3 or permuted);
- glmer / GEE: fit, x, series, observed.

**AUD11-04 evidence: what is still not detected:**
- categorical-time x positions, **although the window says they are checked**;
- the glmer / GEE / Gaussian-GEE band (lo / hi), which is not checked and not declared;
- the grey raw trajectories (time, ID), which are not checked and not declared.

**AUD11-05 evidence: xlsx.** `sheet_probes.out`: labels `=1+1`, `@SUM(A1)`, `+2`, `-1` and a data-derived header.
- No formula cell in the workbook, and no `<f>` element in the raw sheet XML.
- Labels are stored as `s` with the exact text. Negative numbers stay numeric (`n`).
- The R data CSV contains the raw `=1+1` (untouched).
- The stored tables are unchanged after every export / copy, and a project save / open round trip is identical.

**AUD11-05 evidence: CSV / TSV / clipboard.** Text cells are prefixed and numeric cells (including negative numbers) are not. **But:**
- data-derived column headers are not neutralised (CSV, Copy tables, Tables… Copy);
- the Plots-window CSV is not neutralised;
- numeric-looking text labels (`-1`, `+2`) are altered (AUD14-03).

**Counts (9 findings + mutants):**
- VERIFIED_FIXED: 6 (-01, -02, -06, -07, -08, -09);
- PARTIAL: 3 (-03, -04, and -05 for CSV only; -05 xlsx is fixed);
- the 7 mutants are killed.

## 2. New findings

### AUD14-01 (P2, CONFIRMED): the source identity omits the participant grouping; regrouped participants are reported as the same model "as fitted"
**Where.**
- `analysis/compare_mixed.py:124-128` (`_ident` returns `(rows, response, design)`). The fit's identity also carries `groups`, the SHA-256 of the participant partition written by `sx_identity`, `rbridge/codegen.py:149-150`. This field is ignored.
- `:164-174` (`as_fitted` and `same_rows_as_fits`).
- The project already has the complete comparator, `descriptor.structural_check` (`analysis/descriptor.py:235-245`, which compares rows, response, design **and groups**), and it is not used here.

**Reproduction** (`test_aud14_mixed.py::test_i_identity_after_edit[regroup_ids]`, `mixed14_probes.out`).
1. Fit `y ~ t + g + x + (1 | id)` (REML, n = 160, 40 participants).
2. In the data, set participant 2's ID to 1. This gives the same rows, outcome and fixed-effects design, but other clusters.
3. Run Compare approaches. The result:
   - Status OK, with no Check.
   - The roster says "Mixed model (REML, **as fitted**)".
   - Sample overlap says the original `same_rows_as_fits` = **True**.
   - Identity diff: rows / response / design equal, **groups differ**.
   - The "as fitted" refit gives g=trt **0.7255** against the source's **1.0002**, and an intercept of −0.028 against −0.118: a different model.

The controls behave correctly. With no edit there is no Check. Changing a predictor value, a time value, the group coding or two swapped outcomes is each flagged (design / design / design / outcome values).

**Impact.** This is the AUD11-03 failure class: "same N, different content" asserted as verified identity. B-03 requires the fit identity to be compared. An ID correction or a merge after fitting is a realistic edit.

**Fix.** Compare `groups` as well (also between the members), or call `descriptor.structural_check(source_identity, refit_identity)` and use its difference list in the Check text. Add a test that regroups IDs.

### AUD14-02 (P2, CONFIRMED): the plot verifier still does not check some drawn values, does not declare them, and claims x positions it does not check
**Where.** `analysis/plots.py:523-592` (`_verify_longitudinal`) and `:306-338` (`_longitudinal_panels`).

**(a) A false claim about x positions with categorical time.**
- `:574-575` skips the x check when `time_categorical` (`tname` is None because the design columns are `t=1` …).
- `:589` still appends "(x positions and series labels included)" whenever a series variable exists.
- Reproduction: lme4 with `time_type="categorical"`. The window reads "…its design rows (x positions and series labels included)".
- Tampering `traj.x` +1 for all points, or +0.5 for one point, is **NOT DETECTED**. The trajectory points are drawn at the tampered x.

**(b) The glmer / GEE bands are not checked and not declared.**
- The band is drawn (`:310-311`, `lo` / `hi`).
- For glmer, binary GEE and Gaussian GEE, `traj.lo` −0.1 and `traj.hi` +0.1 are **NOT DETECTED** (6 of 6 tampers).
- The window lists only "the trajectory fit recomputed from the coefficient table". It has no "NOT checked: the interval band" line.
- The developer report states the band is checked only for Gaussian lme4 / nlme. However, the correction's rule was "checks every drawn value or states that it does not".
- glmer stores "Predicted probabilities" and GEE stores the coefficient covariance, so the band can be verified. The AUD11-04 fix list asked for this.

**(c) The grey observed trajectories are not checked and not declared** (`:316`, drawn from `id`, `time` and `observed`). Only `observed` is fingerprinted. These are NOT DETECTED and not declared, in all 5 model kinds:
- `time[0]` +1, which moves an observed point to another time;
- `id[0]` reassigned to another participant, which joins a point to another participant's line.

**(d) Labels** (P3 within this finding). Not detected:
- the factorial `factors` order (axis / legend labels, `:289`);
- the "held at" values (`:320`).

The "NOT checked: the fitted values of the observed-vs-fitted panel" line is shown for binary glmer / GEE, where that panel is not drawn (`:336` draws it for Gaussian only).

**Impact.** The Plots window again asserts or implies a verification that is not performed (the same class as AUD11-04, now narrower). Coordinates are still correct against oracles (AUD11 PL3 / PL4 re-run: within 4e-6 of GLS, 5e-16 of fresh lme4, 1.2e-5 of statsmodels GEE).

**Fix.**
- (a) Check the categorical x against the time-level columns of the design rows, or drop "x positions" from the claim when it is skipped.
- (b) Recompute the band from the coefficient table and its covariance, or compare it with "Predicted probabilities"; otherwise add "NOT checked: the interval band".
- (c) Verify `time` / `id` against a stored fingerprint, or declare them unchecked.
- Show the NOT-checked line only for panels that are drawn.
- Add tamper tests for each.

### AUD14-03 (P3, CONFIRMED): spreadsheet neutralisation misses headers and the plot CSV, and alters numeric-looking text labels
**Where.**
- `gui/widgets/result_actions.py:109` (`table_csv` header), `:180` (`selected_text` header line) and `analysis/interpret.py:98` (`tables_tsv` header): column names are written raw.
- `gui/widgets/plot_view.py:347-365` (`panel_csv`): series / category labels are written raw.
- `export/safe_text.py:12-21`: every text starting with `-` / `+` is prefixed.

**Reproduction** (`sheet_probes.out`). Group levels `=1+1`, `-1`, `+2`, `@SUM(A1)`.
1. The assoc_table "Contingency table (observed counts)" has these labels as **column names**:
   - the table CSV header is `row,+2,-1,=1+1,@SUM(A1),Total`;
   - Copy tables and Tables… Copy put `=1+1`, `@SUM(A1)` and `+2` as live cells on the header line.
2. The Plots-window CSV of the one-way cells writes `all,=1+1,…` and `all,@SUM(A1),…`.
3. The text labels `-1` and `+2` (common coded-design levels) are exported as `'-1` and `'+2`. Excel shows the apostrophe literally in a CSV.

Numeric cells, including negative numbers, are never prefixed, which is correct. The xlsx output is correct.

**Fix.**
- Apply `neutralize` to header cells and in `panel_csv`.
- Consider exempting text that parses as a number (the OWASP note) so that level labels such as `-1` are kept.
- Add tests with data-derived headers and a negative-number-looking label.

### AUD14-04 (P3, test strength): 9 of the 28 new mutants survive
`mutants14.out`. The test set is the 13 W1.08 / W1.09 / audit files; the control Z29 survives (125 passed).

| Mutant | What it shows |
|---|---|
| Z01: interval scale always "ratio" | No test has a ratio column with a coefficient-scale interval. The builder Compare approaches "Estimates side by side" table relies on the "estimate" verdict. |
| Z02: bracket-both rows vote "ratio" | No test has rows that bracket both quantities. |
| Z03: neither-bracket rows ignored | No test has rows that bracket neither quantity. |
| Z05: the intercept regex loses the "(Intercept) [B vs A]" form | Multinomial intercepts could be judged and no test notices. |
| Z08: `check_plan` validates nothing | No test has an impossible plan. |
| Z26: the Mixed page uses `approaches` instead of `check_plan` | The same gap, on the GUI path. |
| Z18: numbers neutralised too | **No test asserts that negative numbers are not prefixed** (a requirement of this correction). |
| Z23: the group1 / group2 orientation path off | The options path is unexercised. |
| Z27: history CSV not neutralised | The history CSV is untested. |

The AUD14 probes in this folder cover most of these rows by hand; they are not part of the developer's suite. Recommended: add the scale battery of `test_aud14_scale.py` (synthetic S2 / S3 / S5 / S7 / S9), an impossible-plan refusal, a negative-number CSV assertion, and a history-CSV label.

### AUD14-05 (P3, latent, CONFIRMED by code proof and synthetic table): the scale heuristic accepts a non-positive "ratio" interval
**Where.** `analysis/reporting.py:196-214` (`_interval_scale`).

**Reproduction** (`scale_probes.out` S14). A table with a ratio column, a coefficient-scale generic interval and **no estimate column in EST_COLS** (e.g. a `log_rr` column). The interval [−0.8, 1.8] is decided "ratio" and judged "on the ratio scale (RRR) includes the null value 1".

No shipped table has this shape today; the multinomial tables have B, and the side-by-side tables have `estimate`. A ratio interval with a negative bound is impossible.

**Fix.** Require `a >= 0` (and q > 0) for a "ratio" vote; otherwise return "unknown".

### AUD14-06 (P3, cosmetic): presentation residue of the AUD11-07 / -01 corrections
- **Gaussian comparison rows show an empty ratio.** In the mixed-vs-GEE "Fixed effects side by side", Gaussian rows print "ratio = not available, CI not available" in Key facts and Results (`facts_run.out`). The table has a `ratio` column but no `ratio_column` (`compare_mixed.py:220`, `reporting.py:160`).
- **"no interval is available" next to an interval.** The plain style of the binary mixed rows says "the estimated ratio = 1.588 (CI [1.306, 1.930]); the estimated estimate = 0.462 (CI not available); **no interval is available**" (`reporting.py:343`), although the row has an OR interval.
- **The reference category is not named.** mblogit rows read "x [B vs **the reference**]" (`reporting.py:147`; the mblogit table has no `reference_category` column), while the table note names it.
- **No interval level for mblogit.** The mblogit interpretation prints "the interval" without a level: `conf` is not in the mixed options.

## 3. Mutants (`mutants14.py`, `mutants14.out`; 13 test files, baseline 125 passed)

**AUD11 survivors (7), re-anchored on the corrected code:** N03, N04, N11, N15, N17, N19 and N21 are all **KILLED**.

**New AUD14 set (28 + control):**
- KILLED 19:
  - Z04 (heuristic off);
  - Z06 (design not compared), Z07 (members ignore outcome values), Z10 (as-fitted forced);
  - Z09 (KR kept on the ML refit);
  - Z11, Z12, Z13, Z14, Z15, Z16 (verifier parts);
  - Z17 (xlsx formula kept), Z19 (neutralise off);
  - Z20 (Educational payload), Z21 (log measure against 1), Z22 (block label), Z24 (statistic name), Z25 (REML in the AIC column), Z28 (table CSV).
- SURVIVED 9: Z01, Z02, Z03, Z05, Z08, Z18, Z23, Z26 and Z27 (AUD14-04).
- Z29, the no-op control, survives as expected.

## 4. Regression

The regression run is **711 passed, 6 skipped, 0 failed** (542 s; `regression.out`, `regression.xml`).
- It used the AUD11 41-file set (`regression_files.txt`), which is every `test_alpha3_*` and `test_w1_*` file plus the GUI, export, project, mixed, codegen and analyses suites, with `test_alpha3_audit11.py` added.
- It matches the developer's cumulative count on c66b1d9 (711 / 6).
- The AUD9 probes re-run on the pin pass 21 / 21 (`probes_aud9_rerun.out`).
- Every AUD11 probe file runs green (they log rather than assert defects).
- The mixed exact script still replays in a fresh Rscript (`misc_run.out` R1), and a multi-result export with a comparison writes REPRODUCTION_UNAVAILABLE with the true reason; it reopens with 6 results (R2).

No regression was found outside the new findings.

## 5. Verdict

| Package | Verdict |
|---|---|
| B-05 (reporting / key facts) | **GO-with-fixes.** AUD11-01 (P1) is fixed and holds under adversarial tables and real C42 / mblogit runs; no wrong judgement was found. Open: P3 AUD14-04 (the heuristic tests), -05 and -06. |
| B-03 (mixed vs GEE) | **GO-with-fixes after AUD14-01 (P2).** KR and `check_plan` are correct against a fresh lmerTest oracle; identity covers rows, outcome and design but not grouping. |
| B-07 (plots) | **GO-with-fixes after AUD14-02 (P2).** Most claimed checks now work under tampering, but the categorical x claim is false and the non-Gaussian bands and grey trajectories are unchecked and undeclared. |
| Exports | xlsx is fixed. CSV / TSV / clipboard: P3 AUD14-03. The R data CSV is untouched and the stored values are unchanged. |
| AUD11 P3s (-06 … -09) | Fixed. |

**Overall: HOLD.** Two P2 findings are open (AUD14-01 and AUD14-02); under the protocol, P0–P2 cannot be excepted. The P1 is closed.

After AUD14-01 and AUD14-02 are fixed, I expect GO-with-fixes (P3s AUD14-03 … -06), provided that:
- the new tests are red on ddf099b (ID regrouping; categorical-x / band / raw-trajectory tampering);
- the mutants Z01 / Z02 / Z03 / Z05 / Z08 / Z18 are killed.

**Limitations.**
- The full suite was not run; I ran the regression set in §4.
- No frozen / installed build was exercised, and ATA was not re-run on c66b1d9 (the developer report asks the integrator to do it).
- GUI checks are offscreen (real Qt widgets, real R).

This audit is a recommendation, not gate acceptance, and it is not a guarantee of zero defects.
