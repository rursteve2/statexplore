# Alpha.3 independent internal audit 2: AUD-A3 corrections, W1.05 GLMs (C43–C46), W1.04 robust / bootstrap (C13 / C14)

Auditor role: independent internal auditor. I did not write the code under review and made no edits to it. Target:
`dev/alpha3` @ `17825a3`, pinned read-only at `E:\sx_a3_aud2`. One probe once wrote `nb_default.R` into the checkout
root because of a relative path. I deleted it at once, and `git status` is clean apart from the existing untracked
`r/library`. Running the checkout also creates Python `__pycache__` folders, which are git-ignored.

Tools: Python is the repo `.venv` (statsmodels 0.15, SciPy, numpy) run through `py.bat`. R is 4.6.2 with the pinned
library, run through `R.bat` as `Rscript --vanilla`. Mutants ran against a copy of `src` and `tests` under
`E:\sx_tmp\aud2\mut` (`py_mut.bat`, `mutrun.sh`). All probes and their raw outputs are in `E:\sx_a3_work\audit2\`
(`X.py` → `X.out`).

## Scope and method

* **AUD-A3-01..10 corrections.**
  * I read every hunk of `git show 17825a3`.
  * For each fix I reverted it in the mutation copy and ran `tests/test_alpha3_audit1.py` (mutants `A01`..`A10`).
  * AUD-A3-02: I ran the app's own `_NCT_R` / `sx_nct_ci_safe` code, unchanged, at 13 values of |t| from 1e4 to 1e10
    and 5 values of df. I compared it with my own oracle B: an integral over the normal variable, inverted with Brent's
    method (`a02_nct.py`).
  * AUD-A3-03: I tried to smuggle extra or edited fields through `verify_stored` (`a03_probe.py`).
  * AUD-A3-04: R wrote 7 tricky `my_data` frames with the console worker's own conversion and `write.csv` call
    (`console_multi.py`).
  * AUD-A3-07: extreme finite values (`a3_corr.py`, `a07b.py`).
  * AUD-A3-10: other export surfaces (`a10_surfaces.py`).
* **C43–C46.** My oracle is `glm_oracle.py`: statsmodels IRLS, a profile-likelihood NB2 MLE (SciPy), my own Pearson /
  dispersion / t / F / LRT / log-tail formulas, and my own design matrices. No R and no app code are involved.
  * `glm_main.py`: all four families; exposure offset; a 3-level factor; a factor × numeric interaction; missing rows,
    including a missing exposure on an incomplete row; multi-df term tests; the prediction table.
  * `glm_edge.py`: NB2 at the Poisson boundary; large theta; large n; an all-zero group; a perfect fit;
    df_resid = 0; exposures of 1e±300; z ≈ 254; an extreme predictor value.
  * `eps_conv.R`, `glm_eps_app.py`, `nb_common.py`, `nb_accuracy.py`, `nb_theta.py`, `nb_time.py`: the declared IRLS
    control.
  * `alias_glm*.py` / `.R`: aliasing.
  * `bundle_probe.py`: runnable bundles replayed in a fresh Rscript.
* **C13.** `hc_probe.py` compares the app with my own numpy sandwich: B X' diag(w) X B with r = n h / rank, HC0–HC5.
  statsmodels cross-checks HC0–HC3.
  * Covariance, SE, t, log10 p and CI are compared at conf 0.9, with 2 factors (4 and 3 levels), a high-leverage
    point and missing rows.
  * All 9 pairwise contrasts are compared against a'b and sqrt(a'Va).
  * Also covered: interactions, unit leverage × 7 HC types, and rank deficiency.
* **C14.** `boot_probe.py` regenerates every draw with my own fresh-R script (`bt_oracle.R`): the declared RNGkind,
  `set.seed` and `sample.int`, written independently of the app. Intervals are recomputed with numpy (`quantile`
  linear = type 7) and BCa z0 and acceleration by hand.
  * Also covered: degenerate and boundary data, B bounds, `index_file` through user options, and the typed record.
  * `boot_big.py`: B = 100000 with n = 10000.
* **Registry.** `reg_dump.py` dumps the 8 new records. I also read the diffs of `test_w1_registry.py` and
  `test_w1_01_contracts.py`.
* **Tests.** The four target files pass: 91 passed (`tests_run.out`). I ran 27 mutants
  (`mutants_summary.out`, `mut_*.out`). No full suite was run.

## Findings

| ID | Sev | Location | Finding | Reproduction (probe → output) | Expected (independent oracle) |
|---|---|---|---|---|---|
| AUD2-01 | **P1** | `analysis/glm.py:38` (`CONTROL = "epsilon = 1e-14, maxit = 100"`), used at `:43-46` and `:170` | **The declared IRLS control is below the floating-point floor of R's stopping rules. As a result, correct fits are reported as non-converged in common cases, NB2 is 10–25× slower, one NB2 case fails outright, and exact aliasing is no longer detected.** (a) Poisson / quasi-Poisson with large counts (mean ≈ 1e4 at n = 100, ≈ 4e5 at n = 1000): **16 of 24 fits** have `converged = FALSE` after 100 iterations, show "R warning: glm.fit: algorithm did not converge" and "Check: The model did not converge.", and get status WARNING. The coefficients equal statsmodels to ≤ 1.3e-14. (b) NB2: glm.nb's theta/beta alternation test `|ΔLm|/d1 + |Δθ| ≤ epsilon` cannot reach 1e-14 once theta ≳ 9. **6 of 9 ordinary simulated datasets** (true theta 20 / 50, n 200–5000) get "R warning: alternation limit reached" and WARNING. So does the PF009 SX003 `Count_Poisson` outcome. The model-fit table still shows `converged = TRUE, iterations = 1–2`, because `iterations` is the last inner IRLS count. MASS's default control gives the same estimates (θ within 1.4e-7, β within 1e-9) with **no** warning. Runtime at n = 20000 with 3 predictors is **48 s vs 2 s**. (c) NB2 on equidispersed counts: MASS default returns theta = 25356 with a warning, but the app **fails** with "R error: missing value where TRUE/FALSE needed". (d) glm.fit's QR rank tolerance is `min(1e-7, epsilon/1000)` = 1e-17. Exact linear dependence (a factor plus its own dummy; x and 3x − 2) is therefore not aliased. The designed "not identifiable (aliased coefficients)" refusal at `:97` never runs, and the fit fails with "R error: singular matrix 'a' in solve". | `eps_conv.R` → `eps_conv.out` (same data, declared vs default control); `glm_eps_app.py` → `glm_eps_app.out` (app, 16/24, coefficient diff vs statsmodels); `nb_common.py` / `nb_accuracy.py` → `.out` (6/9 warnings; app θ = oracle θ to ≤ 5.7e-6; "MASS default control: … warn=" empty for all 9); `nb_time.py` → `nb_time.out`; `nb_theta.py` → `nb_theta.out` (default returns, 1e-14 errors); `alias_glm.R`, `alias_glm2.py` → `alias_glm2.out` | Converged fits with status OK and no non-convergence warning; NB2 runtime comparable to MASS; exact aliasing refused with the designed message. The declared accuracy goal (the Gamma score root) has to be met in another way, for example the default (or PF009's 1e-11) stopping rule plus a score-norm check or a polishing step, and an explicit `qr(X, tol = 1e-7)` rank check before fitting. The fix must be re-tested on large counts, NB2 with theta 10–1e3 and the theta → ∞ boundary. |
| AUD2-02 | P2 | `analysis/glm.py:97-100` (only aliasing and `converged` are checked) | **Separation (a factor level whose counts are all 0) is reported as a valid fit: status OK, `converged = TRUE` (31 iterations).** The output shows `g=c` B = −34.4, SE = 1.6e6, p = 0.99998, `ratio_ci_high` missing (Inf), and a predicted mean of 3.4e-15 with its upper CI missing. Quasi-Poisson does the same. NB2 shows only raw "iteration limit reached" warnings. Section 6 requires all-zero outcomes, failed fits and overflow or non-finite predictions to be distinguished from valid inference. | `glm_edge.py` → `glm_edge.out` "E4 all-zero group c" | The level-c coefficient has no finite MLE (it goes to −∞). Flag or refuse the non-estimable term and its prediction row (for example: a fitted mean below 1e-8 for every row of a level, or a non-finite exp(CI)). Never report it as status OK. |
| AUD2-03 | P2 | `analysis/glm.py:101-106`, `:186` (quasi / Gamma scale) | **Degenerate Pearson dispersion is not refused.** (a) A perfect fit (each group constant): quasi-Poisson gives phi = 8.9e-31, SE 3e-16, t = 2.3e15, p = 1.3e-120, zero-width CIs and F = 7.5e30, **all with status OK**. Gamma gives the same numbers with only "R warning: NaNs produced". (b) df_resid = 0 (n = 3, 3 coefficients): every SE, t, p, CI, F and prediction CI is NA, and the only message is "R warning: NaNs produced". | `glm_edge.out` "E5 perfect fit quasi / Gamma", "E6 df_resid 0 quasi / Gamma" | Refuse (typed nonestimable, with a reason) quasi/Gamma inference when df_resid = 0 or the Pearson X² is 0. Never report zero-width intervals. |
| AUD2-04 | P2 | `analysis/glm.py:43`, `:141-145` (NB2 likelihood and theta columns) | **NB2 at the Poisson boundary (no overdispersion) is not identified as an unstable theta.** On PF009's own `Count_Poisson` outcome the NB2 fit gives θ = 3.9e9, `theta_se` missing (NaN) and log-likelihood −1334.6284637. The Poisson limit, which is the supremum of the NB2 profile, is −1334.6205863 (PF009 archived Poisson value). So the reported log-likelihood is **below the limit by 7.9e-3**: lgamma(θ + y) − lgamma(θ) cancels at this θ. AIC, BIC and the LRT inherit the error. Status is WARNING with only raw "iteration limit reached / NaNs produced / alternation limit reached". The all-zero-group data give θ = 2.5e12 and logLik −147.328125 (exactly k/64, a sign of the cancellation) against the Poisson value −147.2532. In the equidispersed case of AUD2-01(c) the fit fails. Section 6 says "Distinguish … unstable theta … from valid inference". | `nb_common.py` → `nb_common.out` (first block); `glm_edge.out` E4 NB2; PF009 `expected.csv` `poisson,log_likelihood` | Report the boundary ("theta not estimable / no overdispersion; NB2 reduces to Poisson") with a typed status. Do not report likelihood criteria computed with this cancellation. |
| AUD2-05 | P2 | `analysis/builders.py:83` (`sx_J`), now reachable through the AUD-A3-01 fix (`:135`) | **Student t with groups of 1 and 2 (df = 2 + 1 − 2 = 1) now reports Hedges' g = 0 with CI [0, 0], while d = 2.65 [−1.33, 6.55].** J(1) = Γ(½)/(√½ Γ(0)) = 0, so g is undefined there (E[d] does not exist at 1 df). Before the fix these cases were NA. Status is WARNING only because of an unrelated Levene message. | `a3_corr.py` → `a3_corr.out` "A01: Student n=1 + n=2" | g and its CI unavailable (NA with reason) when df1 ≤ 1. d (2.651650429449553) matches the hand-computed pooled-SS oracle. |
| AUD2-06 | P3 | `analysis/builders.py:71` (`_T_FINITE` tests only t) | AUD-A3-07 residual. (a) mu = 1e300 on data near 2 used to fail (opaque R error). It now has status OK with **mean CI [0, 0]** (R's `mu + t·se` cancels) and p = 0. (b) Data near ±1e300: the SD overflows to Inf, giving t = 0, p = 1, d = 0 with CI ±0.80, status OK. The scale-free oracle is t = 1.0218, p = 0.354. Magnitudes are unrealistic. | `a07b.py` → `a07b.out` | Refuse when the SD or the mean CI is not finite or not representable, or check `abs(mu)` against the data scale. |
| AUD2-07 | P3 | `export/exporters.py:547` (xlsx code sheet), `:603` (docx "R code"); ledger 4e row AUD-A3-10 | The ledger says "A registry refusal withdraws code export entirely". In the **same export call** with `code` withdrawn, the full recorded script is still written into `statexplore_results.xlsx` (sheet `<id> code`) and `statexplore_report.docx` (an "R code" section with the `t.test` call). Only the `.R` file is gone. | `a10_surfaces.py` → `a10_surfaces.out` | Gate these two surfaces too, or correct the ledger wording. |
| AUD2-08 | P3 | `tests/test_w1_05_glm.py`, `tests/test_w1_04_robust_boot.py:244-273` | **Test gaps shown by surviving mutants.** G1: `log10_p = log10(exp(lp))`, a log rebuilt from a rounded p, the exact thing section 2.2 forbids, passes all 21 GLM tests because there is no underflow case. G2: prediction label "rate" → "count" passes. G5: the R all-zero guard is removed and passes, since it is never exercised. B2: two-group resampling from the **pooled** sample (a spec negative control) passes all 32. B3: the BCa z0 refusal is removed and passes, because the test's `if np.mean(star < 0.2) in (0, 1)` branch is decided by app output and the refusal branch never runs. B4: `<=` in place of the declared strict `<` for z0 passes, since no dataset has draws tied at θ. The random-seed bootstrap oracles take their expected values from the app's own recorded draws, so the draws are never regenerated independently. Only one NB2 dataset is tested (PF009). There are no tests for large counts, theta boundary, separation or degenerate dispersion; such tests would have caught AUD2-01..04. | `mutants_summary.out`; `mut_G1/G2/G5/B2/B3/B4_*.out` | Each mutant should fail a test. Regenerate draws independently (as `bt_oracle.R` does). Add a tied-draw dataset, an underflow GLM case and the AUD2-01..04 cases. |
| AUD2-09 | P3 | `core/registry.py` C13 / C14 / C43–C46 records | **Registry honesty.** GLMs declare `prediction: False`, yet every GLM result carries a "Predicted means" table. Quasi-Poisson's estimator is "maximum likelihood (IRLS)", although it is quasi-likelihood with no likelihood. The Gamma `sample_policy` mentions exposure. C14 `design = ""` for all three configurations and `limitations = ()`; "BCa not offered for two-group" appears only in `interval`. C43 / C44 have `limitations = ()`, with no mention of separation, the theta boundary or the absence of prediction intervals. C13 `orientation` "level minus reference" does not describe the all-pairs contrasts. No new key has a typed adapter ("no typed adapter yet"), so the covariance is keyed to terms only in display tables. | `reg_dump.py` → `reg_dump.out`; `boot_probe.out` last line | Records that state exactly the operations and limitations of the shipped builders. |
| AUD2-10 | P3 | `analysis/framework.py:276-277` (early return before `_rename` at `:305`) | Failure messages built from R coefficient names show internal aliases. lm_robust gives "aliased coefficients: v003" / "v006". GLMs give "not identifiable (aliased coefficients): v003a3:v004b2". | `alias_msg.out`, `hc_probe.out`, `alias_glm2.out` | Display names (e.g. "dose_x2", "A=a3:B=b2"). |
| AUD2-11 | P3 | `analysis/robust.py:92-93`; inherited constant check | With interactions, lm_robust silently drops the contrast table. No note says contrasts are unavailable, and section 5.1 asks for an explicit disable. A constant one-sample bootstrap variable is refused with regression wording: "cannot explain anything. Remove it from the model." | `hc_probe.out` "two_way"; `boot_probe.out` "constant" | An explicit note or unavailable row; bootstrap-specific wording. |
| AUD2-12 | P3 | `analysis/robust.py:197`; `analysis/session.py:173` (300 s timeout) | Bootstrap work has no bound beyond B ≤ 100000. The run at n = 10000, B = 100000 takes **73 s** and stores 2.2 MB of draws per result. Runtime scales with n·B, so from n ≈ 40000 at B = 100000 the 300 s session timeout would kill the worker. That is extrapolated, not run. The BCa jackknife is O(n²). Section 5.2 asks for "exact ordered draw indices": the draw values are recorded, the indices are only reproducible from the seed. | `boot_big.py` → `boot_big.out` | A declared work bound (n·B) with an up-front refusal, or a typed cancelled / partial status; document the index policy. |

## Verified correct

**AUD-A3 corrections (17825a3)**
* Every fix is at its root cause, and every revert or mutant of a fix turns a regression test red:
  * AUD-A3-01: pooled SS;
  * AUD-A3-02: the call site goes back to `sx_nct_ci`;
  * AUD-A3-03: `return record`;
  * AUD-A3-04: `skip_blank_lines=True`, and separately the row check removed;
  * AUD-A3-05: typed records not carried;
  * AUD-A3-06: schema;
  * AUD-A3-07: `_T_FINITE` disabled;
  * AUD-A3-08: manifest;
  * AUD-A3-10: `if not why`.

  Evidence: `mut_A*.out`. `mut_A02_revert_safe` was a malformed mutant and is superseded by `mut_A02_unsafe_call`.
* AUD-A3-02: wherever the safe inversion returns a value, it equals oracle B to ≤ 4.7e-14 relative over df
  {1, 2, 11, 99, 1e4} × |t| 1e4–1e10. No silently wrong bound occurs below the failure zone. Where it cannot resolve
  the CDF it returns NA with the label (`a02_nct.out`). The t test survives. The typed record carries `None` bounds
  with the "not computable" `method_label` (`a3_corr.out`).
* AUD-A3-03: `verify_stored` returns `typed_record(result, origin)`, re-derived now. Edited metadata (hypothesis label,
  registry version) is replaced by current registry text. An unknown field at top level or inside `effects.ci`, and an
  edited `method_label`, are refused, not silently dropped. Only identical schemas are readable, so no newer-schema
  field can be lost. A record stored at fit time equals the fresh derivation (`a03_probe.out`). `origin` remains an
  unverified claim, as disclosed in W1-AUD-09.
* AUD-A3-04: no legitimate multi-column `my_data` is refused or altered. Checked: a blank line inside a quoted value;
  all-NA rows; CRLF inside quotes in one column; Date and logical NA; a matrix column; 0 rows; a one-column all-NA
  frame. Every row count matches R (`console_multi.out`). A pre-existing behaviour remains: R's `""` is read as NA.
* AUD-A3-05, -06 and -08 hold as tested.
* AUD-A3-07: mu = 1e308 / 1.7e308 are refused as typed nonestimable. For the residuals see AUD2-06.

**C43–C46 (against the independent oracle, `glm_main.out`)**
* Coverage: Poisson, NB2, quasi-Poisson and Gamma, with exposure (counts) and without (Gamma). Designs: x × 3-level
  factor interaction, and x + factor + z. Missing rows: n = 297 of 300.
* Results agree with the oracle, worst relative differences:
  * B, SE, statistic, CI, ratio CI and all covariance elements: ≤ 3e-12 for Poisson / quasi; ≤ 1e-7 for NB2 and Gamma
    (optimizer / linear convergence).
  * p ≤ 2.5e-6 and log10 p ≤ 7e-8.
  * Deviance, Pearson X² and dispersion; logLik, AIC and BIC for Poisson / NB2 (≤ 3e-16).
  * theta ≤ 5.4e-8.
* The exposure enters once as `offset(log(e))`. A missing exposure on an incomplete row is not refused, and on an
  otherwise complete row it is refused with a count. Gamma with an exposure is refused before R. The coefficient terms
  are keyed by display names ("grp=b", "x:grp=b").
* Term tests:
  * Marginality: only `x:grp` is tested in the interaction model; 1 / 2 / 1 df for x / grp / z.
  * LR and F statistics and log10 p are correct, with refits on the same rows.
  * NB2's reduced theta is refitted (matches my profile MLE to ≤ 5e-8). quasi / Gamma F uses the full model's
    Pearson phi.
* Quasi-Poisson and Gamma have no logLik / AIC / BIC columns; the "Unavailable fit criteria" table lists four
  criteria with a reason. There are never zeros.
* Prediction table:
  * Values: x quantiles (type 7), the factor at its reference level, z at its mean, exposure column = 1. The normal
    link-scale interval, exponentiated, matches the oracle (≤ 1.5e-8).
  * Labels: "Expected count per 1 unit of exposure (rate)" with exposure, "Expected count" without, "Expected mean"
    for Gamma.
  * Ratio columns: `rate_ratio` with exposure, `count_ratio` without, `mean_ratio` for Gamma.
* Huge and tiny offsets (1e±300) work. log10 p at z = 254 equals SciPy's logsf (−14006.880319041931; p shown as 0).
  An extreme predictor value works. df_resid = 0 for Poisson is fine.
* Inherited `lm` / `logistic`: `git diff b522866^ 17825a3` touches only the t-test builders, the two `SPECS.extend`
  imports and the `draws` hook in `framework.py`. No other analysis returns `draws`.
* Runnable bundles for NB2, quasi-Poisson, HC4m and boot_mean replay with exit 0 in a fresh Rscript and report
  "identity reproduced" (`bundle_probe.out`).

**C13 (`hc_probe.out`)**
* HC0, HC1, HC2, HC3, HC4, HC4m and HC5 match my numpy sandwich and statsmodels (HC0–HC3), conventions included
  (r = n h / rank, HC5 under a square root, max(4, 0.7 max r)). Worst relative differences: full covariance ≤ 6.2e-14;
  SE, t, log10 p and CI on the residual df ≤ 7e-15. `classical_se` is the OLS SE.
* Pairwise contrasts: all 9 pairs of two factors, including the reference level, match a'b and sqrt(a'Va) to 2.7e-15.
* Unit leverage: HC0 / HC1 are computed (per the PF010 README), HC2–HC5 are refused with a reason. Rank deficiency is
  refused.

**C14 (`boot_probe.out`, `boot_big.out`)**
* Every draw is bit-identical to my independent fresh-R generator: one-sample (seed 12345, B = 2000), paired with
  incomplete pairs dropped (seed 1, B = 1000), and two-group within-group with unequal sizes (seed 7, B = 3000).
* Percentile, basic and BCa limits, z0 (strict <) and the jackknife acceleration agree to ≤ 3e-16.
* Refused: constant data and a group of 1. B outside 1000–100000 and a fractional B are refused. Two-group BCa is
  "unavailable" with a reason.
* `index_file` cannot be reached by a user: `validate` drops undeclared options, and no GUI / ATA / discovery caller
  passes it in `internal` (only the PF017 test does).
* The BCa denominator 1 − a(z0 + z) has no explicit guard. For a mean |a| < 1/6, so the denominator cannot reach 0 for
  conf ≤ 0.999 unless |z0| > 2.7; this is unreachable in practice.
* Cancellation uses the generic worker kill (`gui/state.py:137`). B = 100000 at n = 10000 completes in 73 s.

**Registry and tests**
* All 8 new keys are IMPLEMENTED_UNVERIFIED with ordinary + code operations, no AMD and no plot. None is advertised as
  verified.
* The `test_w1_registry.py` change replaces "capability IDs unique" with "only C14 shared, and only by its 3 keys; every
  config_id unique". It is not weakened in substance.
* Production mutants caught: G3 (default epsilon), G4, G6, G7, G8, R1, R2, R3, B1 (paired split), B5 (seed ignored).

## Residual risks / not done
* No full suite, no GUI session, no clean-machine run. Large-n timeout (AUD2-12) is extrapolated, not observed.
* I did not determine whether PF009's own epsilon of 1e-11 also produces false non-convergence; the fix for AUD2-01
  must be re-measured.
* No typed records exist yet for C13 / C14 / C43–C46, so section 2.2 obligations (coefficients and covariance keyed in
  typed records, draw indices) remain open for W1.01.

## Verdicts
* **AUD-A3-01..10 corrections: GO-with-fixes.** All ten are corrected at the root cause, and each regression test fails
  on the reverted code. AUD2-05 (P2: g = 0 with CI [0, 0] at df = 1) is a new exposure created by the AUD-A3-01 fix and
  must be corrected. AUD2-06 and AUD2-07 are P3 residuals.
* **C43–C46: NO-GO until AUD2-01 is corrected, then GO-with-fixes.** The estimates, covariances, tests and predictions
  are numerically correct against an independent oracle. However, the declared control misreports convergence in common
  cases (most NB2 fits, and Poisson / quasi-Poisson with large counts), fails NB2 at the theta boundary and disables
  aliasing detection (AUD2-01, P1). AUD2-02, -03 and -04 (P2) must also be fixed. C44 (NB2) is the most affected.
* **C13: GO.** It is exact against the independent sandwich for all seven types, contrasts and refusals. AUD2-09, -10
  and -11 are P3.
* **C14: GO-with-fixes.** Draws and intervals are exact against an independent RNG replay. The P3 test gaps (AUD2-08:
  B2, B3, B4) should be closed before qualification, and the work bound (AUD2-12) and registry text (AUD2-09) fixed.
* **Registry (NEW_KEYS, C13 / C14 / C43–C46): GO-with-fixes.** The statuses are honest; the operations and limitations
  text needs correcting (AUD2-09).
