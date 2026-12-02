# ALPHA3-AUD12: corrective re-audit of the AUD10 findings, and a first audit of B-01 (6101600) and the typed W1.03 / W1.05 effects (c645ffd)

**Target:** `a3/stats` @ `41491ee`, pinned read-only at `E:\sx_a3_aud12b`.
**Predecessor:** `a82cda5`, exported with `git archive` to `E:\sx_tmp\aud12\prev` for red/green and method-unchanged comparisons.
**Scope:** `a82cda5..41491ee` (commits `6101600`, `c645ffd` and `41491ee`; 8 source files, +689 / -27).

**Requirements:**
- W1_A+B.md: W1.02, W1.06 and the W1.07 diagnostics paragraph.
- Milestone B draft rev1: B-01.
- Milestone A draft rev1, Edge Case Register rev2.
- QA_Policy_rev4 severity scale.
- Fable_Audit_Protocol.md.

**Auditor:** independent. No code under review was written or changed by the auditor. Probes, outputs and the mutant runner are in `E:\sx_a3_work\audit12\`. Scratch files are in `E:\sx_tmp\aud12\`.

**Runs:** all on the Windows venv with real R 4.6.2. The runners are:
- `py.bat` / `pt.bat`: the pin.
- `pyprev.bat`: `a82cda5`.
- `pya2.bat`: the genuine `v1.4.0-alpha.2` export. Its `src` is byte-identical to `git archive v1.4.0-alpha.2`; `diff -rq` printed nothing.

The developer's report (section 7 of `W1_02_06_REPORT.md`) was used only to locate claims.

## 1. Closure table (AUD10)

| Item | Verdict | Evidence |
|---|---|---|
| AUD10-01 (P1) fake RM / mixed F or p at zero residual variance | **CLOSED for the fake value; the correction introduced AUD12-01 (P1, false refusal)** | Repointed AUD10 probes `a10_p03_stats.out` and `p09_rm2.out`, plus `p01_rm_guard.out`. Every exact-zero case (additive with no noise, the "+5 for everyone" pre/post case, mixed, and exact zero at a 1e6 offset) is now FAILED with "Not estimable: an error stratum has zero residual variance". The typed status is `nonestimable` with no hypotheses, so there is no F, no p and no "underflow". The adapter also refuses MSE <= 0 or a missing F (`typed_adapters.py:176-179`); mutant C01b is killed. Mutant C01 (guard off) is killed by `test_aud10_01_*`. **However**, the threshold `MSE <= 1e-12·(mean(y)² + var(y))` (`builders.py:541-543`) is not location- or scale-invariant and refuses genuine data. |
| AUD10-02 (P2) historical one-way adapter unreachable; fabricated test layout | **CLOSED** | The fixture is genuine: `make_alpha2_results.py`, rerun by me with the `v1.4.0-alpha.2` tree (`E:\sx_tmp\aud12\regen`), gives tables, notes and rows identical to `tests/fixtures/a3/alpha2/alpha2_results.json` (sha256 `7450d020…5a1d81`, the pinned value). Only the temp paths in the scripts and the script hashes differ. `a10_p06_read.out`: real alpha.2 `anova_oneway`, `anova_welch`, `anova_factorial` and `ancova` (AUD10's old project) are now typed as "migrated" and no longer refused. `p08_a2fix.out`: RM / mixed are typed `corrections_version 1` with "GG; uncorrected / HF not stored"; the pairwise CI adjustment is typed "not recorded separately …" (honest); Welch is effect version 1 with no family. The v1.3.6 and alpha.1 pairwise note is the same string, so those versions are covered too. The fabricated test is gone. Residual: `historical_def("…","anova_oneway",1)` returns the current definition unchanged, so the new call is a no-op; mutant C02c is equivalent. This is not a finding. |
| AUD10-03 (P2) legacy g = 0 at df = 1 typed ok | **CLOSED** | `a10_p06b.out`: the genuine alpha.2 g = 0 is typed `estimate None, nonestimable`, with the interval unavailable. The stored 0.4 record still verifies. Mutant C03 is killed. |
| AUD10-04 (P3) degenerate p labelled "underflow" | **CLOSED (fresh records); the correction contributes to AUD12-02** | `a10_p03_stats.out`: at \|r\| = 1, `p_raw` is None and log10 is "degenerate test … not an underflow". Mutant C04 is killed. The same change makes genuine 0.5 records of that result refuse as "edited" (AUD12-02). |
| AUD10-05 (P3) test strength, 9 survivors | **CLOSED** | All 8 re-run AUD10 survivors (S03, S12, S14, S23, S24, S26, S28, S29) are now **KILLED** (`mutants12.out`). PF021 rm.8 / rm.13 are asserted, and `a10_p02_hf_guards.out` still matches them (rel 1.9e-15 / 1.1e-12). |
| AUD10-06 (P2, design question) effect-interval display / disposition | **OPEN (owner)** | Unchanged by design. The ATA tables are untouched. The gate item remains. |
| AUD10-07 (P3, design question) PI always offered | **PARTIAL (owner)** | Every lm prediction record carries `pi_assumptions` (B-01 statuses); mutant C07 is killed. Whether labelling is enough is still an owner decision. |

**AUD10 regression re-runs** (repointed AUD10 probes; all match as before):
- Type I / II / III against car / anova (`a10_p04_types.out`).
- C11 PI / CI and C41 / C42 probabilities against statsmodels (`a10_p05_probs.out`).
- C05 η² / ω² / ncF intervals, C17, C08 weights and C40 separation (`a10_p03_stats.out`).
- C06 / C10 contrast signs (`a10_p08_sign.out`).

**ATA-001..005 frozen inventories: UNCHANGED.** In `a10_p01_inventory.py`, `inv_pin12.json` is compared with AUD10's base `inv_base.json`. Status, messages, table names, columns, notes and rows are identical for all five cases. The only difference is `values["supplement"]` on ATA-003 / ATA-005, which is outside the tables, as in AUD10. ATA-006..008 (`mixed`, `gee`, survey) are not in the diff.

**Counts (7 items):**
- CLOSED: 4 (AUD10-02, -03, -05, and AUD10-01 for the fake value).
- CLOSED, with the correction feeding a new finding: AUD10-01 (→ AUD12-01) and AUD10-04 (→ AUD12-02).
- PARTIAL: 1 (AUD10-07).
- OPEN (owner): 1 (AUD10-06).

## 2. New findings

### AUD12-01 (P1, CONFIRMED): the RM / mixed zero-variance guard falsely refuses genuine data; its threshold is not location- or scale-invariant
**Requirement:** W1.02 (zero variance: nonestimable, *but* no false refusal), Edge Case Register.

**Where:** `src/statexplore/analysis/builders.py:541-543`, `_anova_rm`:

```r
any(sx_at0$MSE <= 1e-12 * (mean(sx_d$y)^2 + stats::var(sx_d$y)))
```

The error-stratum F is invariant to adding a constant to y, but `mean(y)²` is not. `var(y)` also includes the between-subject and effect variance, which say nothing about whether the within-subject error is zero. The guard therefore refuses whenever the residual SD is below about 1e-6 × RMS(y), whatever the actual error.

**Observed** (`p01_rm_guard.out`; same data run on `a82cda5`: `p01_rm_guard_prev.out`). The oracle is the same data shifted by −offset (the F is identical) plus my own SS decomposition. Each of the following has a well-defined, finite F but is now **FAILED "Not estimable: an error stratum has zero residual variance"**. All of them ran on `a82cda5`.

- **Offset 1e9, residual SD 10 (MSE 80.7):** oracle F 1.6916480644, p_GG 0.2104. The pin on y − 1e9 gives F 1.691648064391537. The predecessor on the raw data gives 1.69164812.
- **Offset 1e9, SD 1:** F 19.3528.
- **Offset 1e6, SD 1e-3:** F 1.2e7.
- **Offset 1e3, SD 1e-4:** F 1.07e9.
- **Mixed, unbalanced 5 / 9, offset 1e6, SD 0.1:** within F 1719.9.
- **Mixed, unbalanced, offset 1e9, SD 5:** F 2.17 / 4.25 / 0.90.
- **No offset, between-subject SD 1e6, error SD 0.1 (e.g. firm-level panel data):** exact rational-arithmetic F 846.2837 (`p01b_oracle.out`). The pin on subject-centred y gives 846.2837342994693.
- **Near the threshold:** offset 1e6 with SD 1 passes only because MSE 0.9975 is just above the threshold of 1.0. A slightly less noisy sample would be refused.

For each case the refusal message states something false about the data: that every participant shows the same condition differences.

**Expected:** refuse only when the error stratum is zero relative to the *within-subject* variation, and stay invariant to adding a constant.

**Note:** afex on raw, uncentred data does lose accuracy in extreme cases. For the SD 1e6 between-subject case the predecessor gave F 860.48 against the exact 846.28. This is the developer's "numerically unreliable anyway" concern. The remedy is to centre, not to refuse with a false reason.

**Impact:** valid repeated / mixed analyses on large-magnitude outcomes (money, counts, physical units, panel data) are now refused with a false statistical statement. This is a regression from alpha.2 and `a82cda5` for a supported configuration (QA policy P1: major functional failure).

**Suggested fix:**
1. Fit on y − mean(y). The F, p, partial / generalized η² and the EMM differences are invariant; add the mean back only for the EMMs.
2. Base the threshold on the per-subject-centred variation, e.g. `MSE <= tol * var(y - ave(y, id))` with tol around 1e-10, plus a floor at the data's ulp² for exact-zero data stored at a large offset.

Add red/green tests for offsets of 1e6 and 1e9 with genuine error, for a huge between-subject spread, and for exact zero at a 1e9 offset (still refused).

### AUD12-02 (P2, CONFIRMED): genuine schema-0.5 stored records from `a82cda5` are refused as "edited or stale" by the 0.6 reader
**Requirement:** W1.09 / B-08 backward compatibility. The developer's claim in §7: "0.5 and 0.4 stored records verify against their projections".

**Where:** `src/statexplore/core/typed_result.py:403-407` (`_as_schema_05` only drops `assessment`) and `:390-392`.

**Observed** (`p07_gen_prev.py` run with the `a82cda5` tree → `E:\sx_tmp\aud12\old_prev.sxp/.json`; read by the pin in `p07_read.out`; diffs in `p07b_diff.out`). The project opens, but these genuine at-fit records give **"stored typed record refused: stored typed record differs from its result (edited or stale record)"**:

| Result (from `a82cda5`) | Why it is refused |
|---|---|
| `lm` with `interactions = two_way` | The fresh record adds 3 conditional-slope hypotheses and effects (c645ffd), giving 11 against 8 / 16 against 13. |
| `lm` with `predict_at` | The fresh record adds `predictions/pi_assumptions` (41491ee, AUD10-07). |
| `cor_pair` at \|r\| = 1 | `hypotheses[0].p_raw` was 0.0 and is now None (41491ee, AUD10-04). |

Plain `lm`, `cor_pair`, `anova_oneway`, `t_independent`, `logistic` and `ancova` records verify ("stored").

**Expected:** a versioned 0.5 reader that removes the additions made since 0.5 (conditional slopes, `pi_assumptions`) and reads the 0.5 degenerate p as a known legacy value. It must not accuse a genuine record of being edited.

**Impact:** a false integrity accusation. The typed view of a valid saved result is lost, and in the GUI and exports it looks like tampering. The impact is limited to projects saved with Alpha.3 development builds, but it is exactly the case the versioned reader exists for.

**Suggested fix:** extend `_as_schema_05` for the three differences. Add a test from a genuine `a82cda5`-generated project, as was done for alpha.2.

### AUD12-03 (P3, CONFIRMED): the typed reader re-checks only the p-rule statuses; value-rule statuses can be flipped
**Where:** `src/statexplore/core/assessment.py:73-76`. Only rows with `rule == P_RULE` are recomputed. The value-rule rows come from:
- `builders.py:806-818`: the Bonferroni outlier test (its own rule text) and leverage (`hat = 1: serious`).
- `glm.py:422-428`: excess zeros (`|z| > 1.96`).
- `builders.py` logistic Cook's distance (`> 1`).

**Observed** (`p05_nb_tamper.out`):
- lm leverage "serious_concern" changed to "no_detected_concern" in the stored supplement: **ACCEPTED**.
- The outlier status flipped: **ACCEPTED**.
- NB2 excess-zeros status flipped: **ACCEPTED**.
- The p-rule ANCOVA residual-normality flip is REFUSED (correct).

The developer's report says "the typed reader recomputes every p-rule status", which is literally true. However, a builder bug or a tampered project can make "no detected concern" appear at hat = 1.

**Fix:** recompute every declared rule from statistic / value / p, i.e. a table of rule → function. Add tamper tests.

### AUD12-04 (P3, CONFIRMED): the unit-leverage fix splits its check message in two and adds plot-warning noise
**Where:** `builders.py:836-837`. `c(sx_checks, "At least one observation has leverage 1 ", "(it alone determines …")` uses `c()` where `paste0` is needed.

**Observed** (`p02_assess.out` lm_unitlev, `p04_diff.out`):
- The result shows two "Check:" lines: "At least one observation has leverage 1 " and "(it alone determines a coefficient…". This gives two `native_warning` assessment items.
- Status is WARNING with two ggplot warnings "Removed 1 row containing non-finite … (stat_qq())" from `rstandard` = NaN at hat = 1. These become two more "review_recommended" native items.

The fit itself is correct: the coefficients equal statsmodels to 1e-15, max finite Cook's distance 0.3153346 equals statsmodels, and the leverage item is `serious_concern`, value 1.0.

**Fix:** `paste0` the message, and drop the non-finite standardized residuals from the Q-Q plot data (or say so in a note).

### AUD12-05 (P3, CONFIRMED): B-01 record completeness: sample n, kind, reason and historical omissions
B-01 requires each diagnostic to record its algorithm, threshold, **sample**, fit identity, statistic, df, p, limitations, **package and options**. The pin falls short in five ways:

1. **n is None** for Breusch-Pagan, Cook's distance, VIF, Levene, Mauchly, separation, convergence and events per parameter (`assessment.py:99-101, 165-169, 184-203, 224-233`). No item records the package version.
2. **The reason text is the rule** for rows from R with status `not_assessable` (`assessment.py:81-82`). Example: the unit-leverage outlier row has the reason "Bonferroni p < .05: review recommended", which explains nothing about why the check could not be computed.
3. **Inconsistent kind:** residual normality coming from R rows is typed `diagnostic` (`:77`), while the same check for t tests is `assumption`.
4. **Historical results silently miss available or absent checks.** The genuine alpha.2 ANCOVA has a stored "Homogeneity of regression slopes" table, but its assessment has neither that item nor an `unavailable` entry (`p08_a2fix.out`; `assessment.py:149-155`). A historical `lm` likewise has no outlier / leverage / rank items and no `unavailable` entries.
5. **"Not computed" is typed `not_assessable`.** Events per parameter (`:229-233`) and the convention used for Cook's distance at `:191-195` blur the defined unavailable / not-assessable distinction.

In addition, if a "Model fit" column were missing, separation would default to `no_detected_concern` and convergence to `serious_concern` (`:224-228`). This cannot happen with the released layouts (v1.3.6, alpha.1 and alpha.2 all carry these columns), so it is code fragility only.

### AUD12-06 (P3): test strength for the new code: 6 of 27 non-equivalent new mutants survive
`mutants12.py` / `mutants12.out` (12 test files, `-x`). The survivors have no killing test, although my oracles show that the behaviour itself is correct:

| Mutant | Change | Correct per my oracle |
|---|---|---|
| A07 | NB2 expected-zero p0 formula wrong | NB2 z equals statsmodels to 3e-4 (`p05_nb_tamper.out`) |
| A09 | events-per-parameter rule 10 → 5 | |
| A13 | GVIF_adj not squared | largest VIF / GVIF^(1/df) equals statsmodels VIF and my own GVIF to 1e-15 (`p02_assess.out`) |
| A14 | mixed Box's M typed `not_applicable` instead of `unavailable` | |
| A15 | GLM convergence always "ok" | |
| T02 | GLM ratio "exp of the log-scale interval" check disabled | |

(C02c is equivalent.)

**Fix:** NB2 zero-z and GVIF factor-model assertions against independent oracles; an EPP boundary case; a mixed-assessment status assertion; a non-converged GLM; a tampered ratio CI.

## 3. Independent statistics (B-01 and c645ffd)

**B-01 against independent oracles** (`p02_assess.out`, `p03_mauchly_cook.out`, `p05_nb_tamper.out`):

| Item | Oracle | Agreement |
|---|---|---|
| Breusch-Pagan Koenker | statsmodels `het_breuschpagan(robust=True)` | 7.4376718109 / p 0.114489, 1e-15 |
| Residual Shapiro (lm, one-way, factorial, ANCOVA) | SciPy | ≤ 5e-9 (SW algorithm) |
| Max Cook's distance, max leverage, Bonferroni outlier t and p | statsmodels `OLSInfluence` / `outlier_test(bonf)` | 1e-15 |
| VIF (numeric) | statsmodels | 117.6195 |
| GVIF^(1/df) with a factor | own determinant formula | 1.60113854965 |
| Levene (median) | SciPy, t tests and ANOVA cells | matches |
| Homogeneity of slopes F / p | statsmodels nested `anova_lm` | matches |
| Mauchly W and p | R `stats::mauchly.test` | W 0.27809, p 0.003642 (my first closed-form p used another approximation, so R is the oracle) |
| Poisson Pearson X² / p | statsmodels | 1e-15 |
| Poisson zero z | own formula | 1e-14 |
| NB2 zero z | own formula with statsmodels θ | 3e-4 (θ optimizer tolerance) |
| Logistic events per parameter | own min(events, non-events) / slopes | 8.5 |
| Logistic Cook's distance | R `cooks.distance.glm` | 0.144101233301443 (statsmodels uses another GLM Cook's definition: 1e-4) |

**Status rules:**
- Separation, both with and without a factor, gives `serious_concern`.
- A two-level within factor gives `not_applicable` ("holds trivially": a mathematical fact, not an inference).
- Welch Levene is `not_applicable`; Student Levene is an assumption.
- Quasi-Poisson overdispersion is `not_applicable`; quasi excess zeros is `not_assessable`.
- Gamma positive support is eligibility.
- Independence is always `design_knowledge` / `not_assessable`.

No status, reason or limitation claims that an assumption holds: every p-based item carries "does not show that the assumption holds".

**Method / sample unchanged** (`p04_same.py` on the pin vs `a82cda5`, `p04_diff.out`): lm, one-way, RM, mixed, logistic and NB2 have identical tables, notes, messages and n. Factorial, ANCOVA, Poisson, quasi-Poisson and Gamma differ only by the new "Assumption assessment" table. The only behavioural change is lm at unit leverage, FAILED → runs (AUD12-04).

**c645ffd typed effects** (`p06_w103.out`):
- **Two proportions**, 6 designs × both group orders, checked against own Wald, Newcombe-Wilson (method 10), Katz and Woolf formulas:
  - Estimates and CIs match to 1e-15 for the PF022-shaped case 18/60 vs 9/60 and for 3/7 vs 9/11.
  - Swapping the groups flips the RD sign and inverts RR and OR with the log intervals mirrored.
  - Zero events in a group: RR and OR are nonestimable with the builder's reason; RD Wald and Newcombe are still estimated.
  - 20/20 vs 5/20: RR 4.0 is estimable and OR is nonestimable.
  - 0/20 vs 20/20: Wald RD is −1 with the interval unavailable (SE 0); Newcombe gives [−1, −0.772].
  - Ratio intervals carry the log-scale `transformed` values.
- **Mann-Whitney:** PS and rank-biserial equal U/(n1·n2) and 2U/(n1·n2)−1, with the sign flipping when the groups are swapped.
- **GLM ratios** for x (negative slope) and factor levels:
  - Poisson and quasi-Poisson: equal to statsmodels (with the X² scale and t quantile for quasi) to 8+ digits.
  - NB2: the estimates are equal. The intervals are narrower than statsmodels' joint (β, α) covariance, which is consistent with the declared "covariance conditional on the estimated theta".
- The developer's `test_w1_02_typed_more.py` uses independent oracles: SciPy, statsmodels, PF022 rd.* / rr.* keys and own formulas.

## 4. Test runs
**Pin suite:** test_alpha3_*, test_w1_*, test_backward_compat, test_gui and test_v140a2 (`suite_rs.out`): **689 passed, 240 skipped, 0 failed**.
- 234 of the skips are test_v140a2 pandas-3 environment skips (pre-existing).
- The other 6 are the declared W1 contract skips.

**Additional run:** test_analyses*, test_export* and test_project* (`suite.out`): 724 passed, 0 failed.

**Mutants:** 36 run. KILLED 29; SURVIVED 7, of which 1 is equivalent (C02c) and 6 are real (AUD12-06).

## 5. Verdict
- AUD10-01 through -05 are closed as far as their fake value, reader and test-strength intent go, and their red/green tests kill the corresponding mutants.
- The ATA frozen inventories are unchanged.
- The B-01 statistics match independent oracles and never claim that an assumption holds. Unavailable, not-applicable and not-assessable are mostly kept distinct (residuals: AUD12-05).
- The typed W1.03 / W1.05 effects are correct in value, sign, zero-cell handling and log-scale ratios.

However:
- **AUD12-01 (P1):** the new RM / mixed guard falsely refuses valid analyses of large-magnitude outcomes or large between-subject spread, with a false "zero residual variance" statement. This is a regression from alpha.2 and `a82cda5`.
- **AUD12-02 (P2):** genuine 0.5 stored records are refused as edited.
- AUD12-03 through -06 are P3. AUD10-06 (P2, owner) and AUD10-07 (owner) remain open.

**Overall: NO-GO for `41491ee`.** It is expected to become GO-with-owner-items once AUD12-01 is fixed with a location-invariant guard (with centring), AUD12-02 gets a versioned 0.5 reader, the P3 items are fixed, and AUD10-06 is dispositioned.

**Limitations:**
- No frozen build, installer, GUI-interactive inspection or ATA candidate-source pilot was run.
- The GUI was exercised only through the existing offscreen tests.
- The mutants were run against 12 named test files with `-x`, not the full suite.
- The developer's red logs (`E:\sx_a3_work\stats\red_*`) were not re-executed. The red/green intent was verified instead through mutants C01–C07.
- There is no guarantee of zero remaining errors.
