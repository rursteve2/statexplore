# WS oracle (v170/oracle) — independent numerical references for v1.7.0 CFA/SEM

Branch `v170/oracle` from dev/v170 9ac9f00b. These references were computed with pure NumPy/SciPy plus exact rational
hand calculation, in the app venv (Python 3.11.1, NumPy 2.4.6, SciPy 1.17.1). lavaan, semTools and statexplore are
never imported. No application code was changed.

## Files
- `tools/oracle170/semcore.py`: multigroup LISREL all-y engine (Sigma = LY A PS A' LY' + TE, mu = NU + LY A AL),
  equality constraints by label. The derivatives of Sigma and mu are analytic. The loglik gradient is analytic. The
  Hessian is the complex-step Jacobian of that gradient, exact to rounding. Expected information, casewise scores,
  FIML pattern blocks, fit indices, Yuan–Bentler traces, std.all and delta-method defined effects are all included.
- `tools/oracle170/ordcore.py`: Phi2 via the Plackett integral with 80-point Gauss–Legendre, marginal probit
  thresholds, two-step polychorics, the NACOV from casewise estimating-equation scores, DWLS and WLSMV corrections.
- `tools/oracle170/common.py`: provenance (SHA-256 of the generator and core modules, versions and input SHA-256)
  and byte-stable JSON and CSV output.
- Generators: `regen_fixtures.py`, `case_b01_d01.py`, `case_b02.py` (also writes B07), `case_b03.py`,
  `case_b04_d03.py`, `case_c05.py`, `case_c06_d04.py`, `case_b06_b08.py`. `run_all.py` reruns all of them except
  the regeneration check, which needs an empty directory. A rerun is bit-identical apart from the provenance hashes.
- Frozen outputs: `tests/fixtures/v170/oracle/*.json`, 11 files, each with a `provenance` block.
- Oracle-generated inputs: `tests/fixtures/v170/inputs_oracle/`. These are c06_parallel, c06_serial, d04_groups,
  b06_heywood, b06_underidentified, b06_nonpd, b08_second_order, b08_cross_loading and b08_residual_cov. They are
  seeded with `random.Random`, rounded to 8 decimals and written with LF endings.
- Tests: `tests/test_v170_oracle.py`, 28 tests, under 2 s.

## Conventions (state these when comparing against lavaan)
- ML uses likelihood "normal", where the sample covariance divisor is **N**, and chisq = 2(l_sat − l) = N·F_ML.
  The RMSEA uses N and is multiplied by sqrt(G) for G groups. `rmsea_Nminus1` is shown only for comparison.
- `se_expected` is the inverse expected information at the model-implied moments, which is the lavaan ML
  complete-data default. `se_observed` is the inverse of minus the Hessian. FIML uses observed information.
- Wald 95% CI = est ± qnorm(.975)·se.
- Single-group CFA keeps the intercepts free, which saturates them. Covariance-structure results are identical.
  `npar/aic/bic_meanstructure_false` leave out the 6 intercepts (lavaan's default single-group meanstructure=FALSE).
  Multigroup models carry a mean structure. Scalar invariance frees the latent means in group 2.
- MLR uses a Huber–White sandwich with B = Σ s_i s_i' (casewise model scores). The bread is given as both expected
  and observed information, because **the lavaan MLR information default could not be confirmed without lavaan**.
- The Yuan–Bentler (Mplus) scaling factor is c = [Σ_g tr(A1_g⁻¹B1_g) − tr((D'A1D)⁻¹ D'B1D)]/df, with f_g weights
  inside A0 and B0. Three variants are given: h1 structured with expected A1, h1 structured with observed A1, and
  h1 unstructured. The scaled chisq is T/c.
- SRMR follows Bentler (lavaan "srmr"): residuals are divided by the sample SDs, the diagonal is included, and the
  mean residuals are added when means are modelled. Multigroup values are given per group, weighted by n_g/N, and
  unweighted.
- The independence baseline has free means and variances per group.
- WLSMV:
  - W = diag(NACOV)⁻¹. The robust sandwich SE divides by N, and T = N·Σw(r − ρ̂)².
  - The scaled-shifted statistic uses a = sqrt(df/tr((UΓ)²)) and shift = df − a·tr(UΓ). The mean-adjusted statistic
    is also given.
  - The NACOV A matrix comes in two variants. `outer` uses information-identity outer products, which I believe is
    lavaan's muthen1984 route. `hessian` uses the actual Jacobian.
- C05: the oracle frees var(x). Under lavaan's fixed.x=TRUE, the regression estimates and their ML SEs are
  identical because the likelihood factorises. Only npar differs; `ml_npar_lavaan_fixed_x` = 7.

## Coverage table
| Case | Quantity | Method | Reproduced? |
|---|---|---|---|
| fixtures | regeneration of the 6 CSVs | generate.py run with venv Py 3.11.1 in the empty dir E:\sx_tmp\regen170, byte compare | yes: all 6 byte-identical |
| B01 | all 21 implied entries incl. .56 and .272 | exact fractions + matrix algebra vs CSV | yes, exact |
| D01 | AVE A = 1.49/3, B = 1.7075/3; omega A = 441/592, B = 2025/2542; HTMT (Henseler) and HTMT2 | fractions + matrix route; CFA fitted to the matrix recovers the parameters (chisq 0) | yes (HTMT2 = .4 exactly) |
| B02 | ML estimates, expected/observed SE, CI, std.all, R², chisq, df, baseline, CFI, TLI, RMSEA + 90% CI, SRMR, loglik, AIC/BIC/SABIC; marker and std.lv | engine, Newton to grad/N < 1e-11 | yes |
| B02 | MLR robust SE, YB scaled chisq, scaled CFI/TLI/RMSEA | sandwich and trace formulas, 3 variants | yes, with conventions as variants |
| B02 | two-group configural/metric/scalar/strict (df 16/20/24/30) | engine with labels | yes |
| B02 | robust (Brosseau-Liard/Savalei) CFI/RMSEA | not implemented | **no** |
| B03 | listwise N 1080 (540/540), FIML 1200 usable; estimates, observed SE, loglik, chisq vs EM saturated, CFI/TLI/RMSEA; single and two-group | pattern-block FIML; saturated by EM and by Newton (agree to 1e-15) | yes |
| B03 | MLR scaled FIML test | not implemented (sandwich SE only) | **no** |
| B04 | thresholds, polychorics, NACOV, DWLS loadings/phi (std.lv + marker equivalent), robust SE, T, mean-adjusted and scaled-shifted chisq, baseline, CFI/TLI/RMSEA | ordcore | yes for both A-matrix variants. **Which variant lavaan uses is unconfirmed**; the variants differ by about 1e-3 |
| B04 | multigroup ordinal invariance and theta parameterization | not implemented | **no** |
| D03 | per-group thresholds both files; only a2 in group B changed (477 cells); IDs and other fields identical; a2/B shift −0.72 to −0.88 (population −.8) | direct | yes |
| D03 | WLSMV threshold-invariance test statistic | not implemented | **no** |
| C05 | a=1/2, b=2/5, direct=1/10, indirect=1/5, total=3/10 (exact); ML SE² a=1/80, b=1/80, c=1/64; Sobel² = 41/8000; df 0 | Fractions + engine (agree to 1e-15) | yes |
| C06 | parallel (lavaan default, and with M1~~M2) and serial latent mediation: paths, indirect, total, delta SE (expected/observed) | engine + complex-step delta method | yes |
| D04 | β per group, LR (14.775, df 1) and Wald (expected/observed) tests of β equality under metric invariance | engine | yes |
| B06 | Heywood case: θ_x1 = −0.28 (hand) / −0.2800000004 (CSV); df 0 | closed form + unbounded ML | yes |
| B06 | under-identified one factor with two items: df = −1, information rank deficient | moment count + eigenvalues | yes |
| B06 | non-PD covariance: v4 = v1 + v2 exactly, rank 3 | Fractions + eigenvalues | yes |
| B06 | designed non-convergence | depends on the optimizer; no oracle value | **no** |
| B08 | second-order factor (= correlated 3-factor fit, df 24), cross-loading, residual covariance (each with and without; LR) | engine | yes |
| B07 | ML LR difference and Satorra–Bentler 2001 scaled difference for metric/configural, scalar/metric and strict/scalar | formulas from the B02 fits | yes (per YB variant); a naive scaled difference is stored only as a do-not-use negative control |

## Self-validation
- Analytic gradient vs finite differences: relative error 1e-8. Complex-step Hessian vs finite differences: 6e-11.
  The sum of casewise scores equals the gradient to 2e-13. These were checked once during development and are not
  in the suite.
- Every fit converged: gradient/N < 1e-10 and the negative Hessian is positive definite. Phi2 agrees with the exact
  origin formula to 0 and with SciPy's MVN to 2e-16.
- `tests/test_v170_oracle.py` (28 passed, `t_oracle.bat t4`, basetemp E:\sx_tmp\7oracle_t4) checks:
  - each JSON's script hash against the committed generators, and the input hashes;
  - the loglik recomputed from the stored implied and sample moments;
  - the CFI, TLI, RMSEA (with the ncx2 CI inversion), AIC/BIC and CI formulas;
  - marker vs std.lv invariance, and EM vs Newton for the saturated model;
  - the threshold and DWLS formulas, the exact C05 fractions, products and sums of defined effects, the LR and
    SB2001 recomputation, the B06 flags and the B08 equivalence;
  - privacy (no user paths).
- Mutation run: a changed CFI, a changed Sobel SE and a changed core module each made the matching tests fail
  (12 failed). The files were then restored.

## Open items / owner questions
1. **The MLR information default, the YB h1 variant and the WLSMV NACOV A-variant could not be verified without
   lavaan.** Before comparing, the cfa/meas workstreams should pin them in the lavaan call (information= and
   h1.information=) and predeclare which oracle variant they compare against. Picking afterwards whichever variant
   passes would amount to tuning. My prior expectation: lavaan MLR uses observed information with structured h1,
   and the WLSMV NACOV uses the `outer` A matrix. A mismatch with that expectation should be recorded in PLAN.md as a
   deviation, not absorbed.
2. These are not reproduced: robust (Brosseau-Liard/Savalei) fit indices, the scaled FIML test, ordinal multigroup
   invariance and its test statistics, and designed non-convergence. The app's values for these need another
   reference, or should be labelled as unverified.
3. `tests/fixtures/v170/inputs` (infra) was not present on this branch. The inputs are matched by SHA-256 against the
   delivered files, and the test checks the copies once they are merged.

## Correction DEV-170-03 (added by v170/cfa on integrator instruction, 2026-12-24)
The frozen YB variants are not lavaan's `yuan.bentler.mplus` statistic. Added variant `lavaan_yb_mplus`
(`semcore.yb_scaling_lavaan`: unstructured h1 trace, structured B0, observed-Hessian h0 information; derivation and
lavaan source references in WS_CFA_NOTES.md 0.3). Old variants kept, labelled in `mlr.variant_notes`; all JSONs
regenerated with run_all.py (append-only, no existing value changed; provenance hashes updated); self-test in
tests/test_v170_oracle.py.
