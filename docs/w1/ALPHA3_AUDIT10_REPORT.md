# ALPHA3-AUD10: first independent audit of W1.02 (rest) and W1.06 (standardized effect library)

Target: `a3/stats` @ `a82cda5` (pinned read-only at `E:\sx_a3_aud10b`). Base: `7d4353e`. Scope: the diff `7d4353e..a82cda5`
(13 files, +3167 / -116): `core/effects.py`, `core/typed_adapters.py`, `core/typed_result.py`, `core/registry.py`,
`analysis/builders.py`, `analysis/framework.py` and the new tests. Requirements: W1_A+B.md W1.02 / W1.06; Milestone A
draft rev1 sections 2, 3.1, 3.2 and 7; Capability Matrix rev5 (C05-C12, C15-C18, C40-C42); Acceptance Matrix rev1
(A-01, A-06, X03); Fable_Audit_Protocol.md. Auditor: independent; no code under review was written or changed by the
auditor. Probes, outputs and the mutant runner are in `E:\sx_a3_work\audit10\`; scratch (base / alpha.2 exports, old
projects, mutant copies) is in `E:\sx_tmp\aud10\`. All runs: Windows venv, real R 4.6.2, runners `pt.bat` / `py.bat` /
`pybase.bat` (base `7d4353e` via `git archive`) / `pya2.bat` (`v1.4.0-alpha.2` via `git archive`).

The developer's report was used only to locate claims. Every verdict below rests on a probe output or a code reading
cited here.

## 1. Verdict per area

| Area | Verdict | Evidence |
|---|---|---|
| ATA-001..005 frozen inventories | **UNCHANGED (verified)** | `p01_inventory.py` → `inv_base.json` / `inv_pin.json`. For each case the base and the pin agree exactly in table names, column lists, notes, rows and messages. The only difference is the new `values["supplement"]` key (ATA-003, ATA-005), which lives outside the tables. ATA-006..008 (mixed / survey) are untouched by the diff. |
| HF vs PF021 rm.8 / rm.13 (not checked by the developer) | **MATCH** | `p02_hf_guards.out`. HF ε app 0.995204735068709 vs PF 0.9952047350687109 (rel 1.9e-15). p_HF app 1.3475232370948e-29 vs PF 1.3475232370933e-29 (rel 1.1e-12, inside the 2e-6 key tolerance). GG ε / p (rm.7 / rm.12) also match. With a between factor (mixed), the app reports car's Lecoutre ε (1.01361147, equal to my own Lecoutre value; the original Huynh-Feldt value would be 1.1167), and p_HF uses min(ε, 1). Both match my own computation. The typed note states this convention correctly. The PF anchors rm.8 / rm.13 are still absent from the tests (only an own-implementation test, `test_w1_02_anova.py::test_c09_uncorrected_gg_and_hf_side_by_side`, which kills mutant M25). |
| C07 Type I / II / III mapping and labels | **PASS** | `p04_types.out`. Independent R script (`car::Anova` type 2 / 3 with `contr.sum`, `anova()` for Type I, both factor orders) on an unbalanced 3 × 2 design with an interaction: F, p, df and partial η² match to 12 significant digits for all three types and for the reversed Type I order. The table notes, `estimand.ss_type`, the term labels and `config_id` (`C07:anova_factorial:cfg1:ss_type=1/2/3`) are correct per type. |
| C08 adjusted-mean weights | **PASS** | `p03b.out`. Unbalanced 2 × 3 ANCOVA with a covariate. Own cell-means OLS with a centred covariate, followed by marginal averaging (equal weights vs observed B frequencies), gives EMMs and SEs equal to the app's to about 1e-15 for both `emm_weights`. The notes and the typed `estimand` state the weights. |
| C11 PI vs CI | **PASS** (one design question, AUD10-07) | `p05_probs.out`. With a factor predictor and an extrapolated point, the fit, the mean CI and the PI equal statsmodels `get_prediction` (8+ digits), and the extrapolation flag is set. All 7 malformed `predict_at` texts are refused before R. |
| C17 refusals | **PASS** | `p03_stats.out`. Controls that are collinear only after ranking (z2 = exp(z1)) are refused for Spearman and accepted for Pearson. n = 4 with k = 2 is refused (n − 2 − k = 0). At n = 5, k = 2 the result has df = 1 and no CI, and the typed reason is "n − 3 − k <= 0". Partial r, the Fisher CI with n − 3 − k, and p equal my own residual-regression formula (1e-15). |
| C40 separation typing | **PASS** | `p03b.out`, `p07_sepmsg.py`. With a factor predictor, the separated terms are mapped to display names (`grp=oth`, `grp=trt`, intercept) and typed nonestimable with no number. `x` stays ok, and the display carries the "Separation detected" check. |
| C41 / C42 probabilities | **PASS** | `p05_probs.out`. Ordinal: the coefficients and all five grid rows equal statsmodels `OrderedModel` (max diff 6.6e-10), with the reference level held as stated in the note. Multinomial: the probabilities equal statsmodels `MNLogit` to ≤ 1.6e-5, which is consistent with nnet's default convergence tolerance (not a defect). The reference category is consistent, and the rows sum to 1. |
| C05 η² / ω² and the η² interval | **PASS for the values; display open (AUD10-06)** | `p03_stats.out`. F < 1, F ≈ 4e-8, F = 54 496 and 2 per group. η², ω² and the noncentral-F interval equal my own SciPy inversion (≤ 3e-10). Negative ω² (−0.111) is kept in the table, in the display (`fmt_cell` → "-0.111") and in the typed record with a "not truncated" note. At tiny F the interval is [0, 0] and is labelled. |
| C06 Welch | **PASS** | `p03_stats.out`, `p08_sign.out`. n = 1 and zero-variance groups are refused (nonestimable). Pairwise Welch t and the differences equal SciPy `ttest_ind(equal_var=False)`. The approximate η² equals F·df1 / (F·df1 + df2), and its one-sided interval is labelled. |
| C10 contrasts, sign | **PASS** | `p08_sign.out`. With default and changed reference levels, every typed contrast equals the difference of the named means. The CI adjustment label follows emmeans ("simultaneous, bonferroni" under Holm). |
| C09 zero residual variance | **FAIL → AUD10-01 (P1)** | Repeated / mixed ANOVA return fake F / p, which are typed as "warning" and displayed. |
| Registry configuration IDs and refusal of undeclared values | **PASS** | `p04_types.out`. `ss_type` '4' / 3 (int) / 'III', `emm_weights` 'cells', partial `method` 'kendall', 'Pearson', and `ss_type` on one-way / RM are all refused by both `configured` and `framework.validate`. |
| Historical-effect versioned adapter, old projects, typed 0.4 records | **PARTIAL → AUD10-02 (P2), AUD10-03 (P2)** | `p06_gen.py` / `p06_read.out` (real results from `v1.4.0-alpha.2` and from base `7d4353e`, saved as projects and reopened by the pin). Stored 0.4 records made by the base code verify as "stored" (4 / 4), including the Hedges g df = 1 nonestimable record. Alpha.2 t-tests, lm, correlations and the logit family migrate. However, see AUD10-02 and AUD10-03. |
| Anything shown as a number where it should be "not estimable" | **FAIL** | AUD10-01 (C09) and AUD10-03 (legacy g = 0). |
| Test strength (mutants) | **PARTIAL → AUD10-05 (P3)** | 21 of 30 killed (section 3). |
| Regression | **GREEN** | `group1.out`: 24 files (all `test_alpha3_*`, all `test_w1_*`, backward compatibility, GUI, export, project, ATA pilot): **579 passed, 6 skipped, 0 failed**. New tests plus compatibility / registry / contracts: 135 passed, 6 skipped (`base_new_tests.out`). |

## 2. Findings

### AUD10-01 (P1, CONFIRMED): repeated-measures / mixed ANOVA with zero residual variance yields a fake F / p, displayed as "< 1e-300" and typed as an underflow
**Where:** `src/statexplore/analysis/builders.py:503` `_anova_rm` (no zero-residual guard, unlike `_anova_between` :452, `_ancova`, `_linear` :735 and `_hierarchical` :822). The typed reading is at `src/statexplore/core/typed_adapters.py:228` `_anova_rm` and the "underflow" label at `:53` `_log10`.

**Observed (`p03_stats.out`, `p09_rm2.out`):**
- Three conditions with an additive subject + condition effect and no noise, run as `anova_rm`: Status WARNING, **F = −5.9e16, p = 1**, MSE = −2.4e-16 and partial η² = 1.0000000000000002. The typed record has `status` "warning", p_raw 1.0 and the negative F.
- The same data with a between factor, run as `anova_mixed`: the within terms have F = NA and **p = 0**. They are typed p_raw 0.0 with log10 "p underflowed to 0", which is false: nothing underflowed, because the test is undefined.
- Two conditions, post = pre + 5 for every participant (`p09_rm2.py`): F = NA, **p = 0, displayed "< 1e-300"** (`gui/models.py fmt_p`), partial η² = 1, typed as an underflow.

The tables are unchanged from base `7d4353e` (pre-existing). This package, however, now types them as `implemented_unverified` C09 facts, exports them in `typed_results.json`, and they reach the display. W1.02 explicitly requires "zero variance … report nonestimable, not zero or fake p" for repeated and mixed ANOVA.

**Expected:** stop before afex with "Not estimable: …" whenever the within-subject error SS (or any error stratum's SS / df) is zero, so the result is typed nonestimable with no number.

**Fix:** add an error-stratum guard to `_anova_rm`, for example check `sx_fit$anova_table` MSE <= tol, or fit `aov(y ~ within + Error(id/within))` and test each stratum's residual SS. In the adapter, refuse a non-positive MSE or a missing F alongside a numeric p. Add red/green tests for both repros.

### AUD10-02 (P2, CONFIRMED): the anova_oneway "effect version 1" historical adapter is unreachable for real old results, and its test uses a layout that never existed
**Where:** `core/effects.py:327` (`HISTORICAL[("anova_oneway", 1)]`), `core/typed_adapters.py:127` and `:193`, and `tests/test_w1_02_stats.py:137`.

**Observed (`p06_read.out`, `p06b.py`):**
- Real `v1.4.0-alpha.2` results of `anova_oneway`, `anova_factorial` and `ancova` are refused with "pairwise table 'g' does not state its adjustments". The alpha.2 pairwise note is "p-values and CIs adjusted: holm.".
- `anova_welch` is refused because it has no "Pairwise Welch t-tests" table.
- The only "version 1" layout the code reads is the one fabricated in the test: a current result with the η² columns deleted but the current pairwise notes kept. No released version ever produced that layout.
- `historical_def("…", "anova_oneway", 1)` is not called by any adapter: the HISTORICAL entry is dead code.

The refusal fails closed, so old results stay viewable but untyped. But the requirement "retain historical effects via versioned adapter" and the report's claim (§1.1) are not met for the ANOVA family, and the passing test gives false assurance.

**Fix:** either type the real alpha.2 / v1.3.x layouts (old pairwise note, Welch without pairwise), with a test built from a genuine old result (for example produced by a `git archive` of `v1.4.0-alpha.2`, as in `p06_gen.py`), or drop the claim and the dead entry and state that pre-Alpha.3 ANOVA results are untyped.

### AUD10-03 (P2, CONFIRMED): legacy Hedges' g at df = 1 is typed as estimate 0.0, status "ok"
**Where:** `core/effects.py:339` (`historical_def`) together with `typed_effect`, reached via `core/typed_result.py:120`.

**Observed (`p06b.py`):** an alpha.2 `t_independent` result with group sizes 2 and 1 (df = 1) stored Hedges' g = 0, CI [0, 0]. This is effectsize's approximate J = 1 − 3/(4·df − 1) = 0. The pin types it as `estimate 0.0, status "ok"`; only the interval carries "unsupported". J is undefined at df ≤ 1. The current builder makes it nonestimable (and the 0.4 record from base verifies as nonestimable), but the historical reader turns the legacy zero into an ordinary estimate. This is the "number where it should be not estimable" case.

**Fix:** in the versioned reader for C02 / C03 configuration 1, type g (and its interval) nonestimable when the df ≤ 1, with the reason. Add a test from a genuine alpha.2 result.

### AUD10-04 (P3, CONFIRMED): a degenerate |r| = 1 Pearson p of 0 is labelled "p underflowed to 0"
**Where:** `core/typed_adapters.py:53` `_log10`, used by `_cor_pair` (:422).

**Observed (`p03_stats.out`):** at r = −1 the hypothesis is typed `status "degenerate"` with p_raw 0.0, and `_log10` says "p underflowed to 0". The A annex §2.2.4 requires distinguishing an exact mathematical zero (or an undefined test) from underflow. The same mislabel appears in AUD10-01.

**Fix:** let `_hyp` pass a reason ("degenerate test: p not defined / exactly 0") when the status is not ok, instead of the underflow text.

### AUD10-05 (P3, CONFIRMED): test strength: 9 of 30 mutants survive
See section 3. The surviving behaviours have no killing test:
- M03: the Fisher-z transformed bounds.
- M12: Spearman ranks in the partial-correlation collinearity guard. My probe shows the behaviour itself is correct.
- M14: the category-probability sum-to-1 check in the adapter.
- M23: the one-sided label of the Welch η² interval.
- M24: the noncentral-F "outside interval" branch (tiny F, [0, 0]). With the mutant, the tiny-F case would simply not be labelled.
- M26: the RM ANOVA-p = GG-p consistency check.
- M28: the one-way η² = SS_effect / SS_total check.
- M29: the single multinomial reference check.

Also, PF021 rm.8 / rm.13 are not asserted (only an own-implementation test exists).

**Fix:** add at least a tiny-F one-way test (asserts the [0, 0] interval and its note), a Spearman monotone-collinear control refusal, tamper tests for the three adapter consistency checks, and PF021 rm.8 / rm.13 assertions.

### AUD10-06 (P2, DESIGN QUESTION / open requirement, disclosed by the developer)
Required effect intervals are not displayed or not offered. The C05 η² interval exists only in `values["supplement"]` and in the typed record (exported only as `typed_results.json`). It is not in any displayed or CSV-exported table, because ATA-003 is frozen.

Typed unavailable, with a reason: ω², partial and generalized η², R², adjusted R², ΔR², partial R², f², standardized β, pseudo-R², and the Spearman / Kendall / partial-Spearman intervals.

The A annex §7 says that required effects with an unresolved interval contract must be fixed or owner-dispositioned before acceptance, and W1.06 says "do not advertise if required scope not complete". The labels are honest; this is not a code defect, but it is a gate item. It needs an integrator / owner disposition: either a new non-frozen effect table or a typed-record display for the C05 interval, plus a disposition for each unavailable interval. HOLD until dispositioned.

### AUD10-07 (P3, DESIGN QUESTION)
The C11 PI is always offered. The annex says "PI only for verified homoskedastic independent Gaussian conditions". The app labels the assumptions but verifies nothing. This was disclosed, and no automatic switching is allowed by design, so it needs an owner decision on whether labelling suffices.

### Notes (not findings)
- Groups of 2 make the median-centred Levene ANOVA perfectly fitted. R then emits "ANOVA F-tests on an essentially perfect fit are unreliable", which turns a valid one-way result into WARNING with a message that looks as if it is about the main F (pre-existing; `p03_stats.out` n2perg).
- `_METADATA` now excludes, among others, `effects.ci.status` and `hypotheses.reason` from tamper comparison. This is safe because `verify_stored` returns the fresh record.
- Constant outcomes are refused before R by `framework.validate`, so the perfect-fit criterion's mean(f)² + var(f) = 0 corner is unreachable (`p02b_guards.out`).

## 3. Mutants (`mutants10.py`, `mutants10.out`)

Each mutant runs `test_w1_02_stats.py`, `test_w1_06_effects.py`, `test_w1_registry.py`, `test_w1_01_contracts.py` and `test_w1_02_anova.py`, on a copy of the pinned source with one textual change.

**KILLED (21):**
- M01 ω² truncated at 0
- M02 ratio CI not on the log scale
- M04 η² CI bounds swapped
- M05 η² CI denominator N − 1
- M06 Type I runs Type III
- M07 Type II runs Type III
- M08 EMM weights ignored
- M09 lm perfect-fit guard removed
- M10 Welch zero-variance guard off
- M11 collinear-controls guard off
- M13 separation not typed
- M15 PI = CI
- M16 variant missing from config_id
- M17 historical d / g not legacy
- M18 0.4 record not projected
- M19 separated names inverted
- M20 "Not estimable:" not typed
- M21 partial df n − 2
- M22 CI reason not enforced
- M25 HF p = GG p (killed by the pre-existing W1.02 ANOVA test)
- M27 C08 note says equal

**SURVIVED (9):**
- M03 Fisher-z low bound not atanh
- M12 partial Spearman not ranked in the guard
- M14 category-sum check off
- M23 Welch η² sides unlabelled
- M24 noncentral-F outside-interval branch off
- M26 RM GG consistency off
- M28 one-way η² check off
- M29 multinomial reference check off

## 4. Verdict

The statistics delivered for the advertised variants are correct against independent oracles:
- Type I / II / III match car / anova.
- ANCOVA weights match my own OLS marginal averaging.
- C11 CI and PI match statsmodels.
- C17 partial r, CI and refusals match my own formula.
- C41 / C42 probabilities match statsmodels.
- C05 η², ω² and the η² interval match my own SciPy inversion.
- C06 / C10 contrasts and signs match the group means and SciPy Welch t.
- HF matches PF021 rm.8 / rm.13.

The ATA frozen inventories are unchanged, the registry refuses undeclared values, and the regression suite is green. However:

- **W1.02: NO-GO** until AUD10-01 (P1) is fixed. Repeated / mixed ANOVA with zero residual variance produces a negative F or p = 0, which is displayed as "< 1e-300" and typed as an underflow. This is exactly the "fake p" the work package forbids, and it is now carried in typed C09 records.
- **W1.06: HOLD** for AUD10-02 and AUD10-03 (P2: the historical adapter does not reach real old ANOVA results, and a legacy g = 0 at df = 1 is typed as an ordinary estimate) and AUD10-06 (P2 design question: required intervals need display / owner disposition). AUD10-04, -05 and -07 are P3.

**Overall: NO-GO** for `a82cda5`. Expected to become GO-with-fixes once AUD10-01 is corrected with red/green tests, AUD10-02 and -03 are corrected, and AUD10-06 is dispositioned.

Limitations:
- Frozen build, installer and the ATA candidate-source pilot were not run.
- The GUI was exercised only through the existing offscreen tests (`test_w1_02_gui.py` within the group-1 run).
- Mutants were run against the named test files only, not the full 59-file suite.
