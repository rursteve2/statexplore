# Workstream pre (group A): AUD170-001 and AUD170-002

## Confirmed on the unfixed build, with the bundled R (lavaan 0.7-4)

**AUD170-001.** a1 absent in all 600 rows of group B, FIML: the preflight page was clean and the Fit button available.
The fit never returned a wrong result: lavaan stops with `subscript out of bounds`, so the user got an opaque engine
failure after a clean preflight. It stops in the same way for a pair of items that is never observed together, although
such a model can be perfectly identified. Cause in lavaan: the crash is in the estimation of the SATURATED model
(`lav_mvn_mi_h1_est_moments_chol`), not of the user's model. A single observed value was blocked (zero variance).

**AUD170-002.** 1e200: overflow in `np.cov`, `LinAlgError` out of the page. 1e-200: underflow, "not positive definite".
Further, not reported by the owner but found here:

- The units break the real fits long before the diagnostic breaks. lavaan's observed information is differentiated
  numerically with absolute steps. Largest relative error of a z statistic against the exactly rescaled fit (ML
  listwise, FIML, MLR, CFA and path models; one variable rescaled), while the result was usually shown as interpretable:

| SD of the variable | 1e-4 to 2e-3 | 3e-3 | 5e-3 | 1e-2 to 1e3 | 1e4 | 2e4 | 3e4 to 5e4 | 1e5 |
|---|---|---|---|---|---|---|---|---|
| largest error of z | 7 % to more than 100 % | 2 % | 0.03 % | < 0.005 % | 0.11 % | 2 % | 3 to 6 % | 3 % to 50 %, or not interpretable |

  Estimates and chi-square stay right over most of that range; the STANDARD ERRORS and p values do not. From 3e5 (marker
  item) lavaan converges to a wrong solution that the application reported as "not identified". Predictors that are
  only exogenous (fixed.x) are unaffected from 1e-4 to 1e5.
- 1e-5 and 1e-6: `ZeroDivisionError` escaped from `engine.fit` (measurement-quality block).

## Change

- `analysis/sem/coverage.py` (new): identification under the observed moments. Per group, the FIML likelihood depends on
  the model only through the means of the items observed there and the covariances of the pairs observed together. The
  rank of the Jacobian of exactly these moments, compared with the rank under complete data, names the free parameters
  that lose their identification. It uses lavaan's parameter defaults, equality constraints, labels, fixed values and
  `==` constraints.
- `preflight.py`: observed values per group and item, least covered and unobserved pairs, block or warning by
  identification, low coverage (< 10 %, lavaan's level), absent item named under listwise too, duplicates inside one
  group or missing on different rows. Matrix diagnostics on rescaled copies, involved variables named. Unit check.
- Units, three levels. SD outside 0.00005 to 200,000: refused by name (lavaan stops, does not converge or converges to a
  wrong solution). Outcome or indicator with an SD outside 0.005 to 10,000: fitted, but standard errors, intervals and p
  values are withheld through the existing `sem.cfa.se_unreliable` rule, so the result is "not interpretable". SD below
  0.01 or above 1,000, or a ratio of 1,000 or more: caution only. The data are never rescaled.
- `engine.py`, `fit_blocks.py`, `quality.py`: a model with a gap that is identified is estimated without the saturated
  model (`h1 = FALSE, baseline = FALSE, test = "none", start = "simple"`; same likelihood, estimator and information). It
  has estimates, SEs, log-likelihood, AIC, BIC and the admissibility checks, but no chi-square, fit index, residuals,
  modification indices or item-statistics quality measures, and says why. lavaan would count the moments without data in
  its df. Results that have no gap run the same lavaan call as before.
- `cfa.py`, `report.py`, `preflight_panel.py`, `invariance.py`, `nested.py`: coverage in the page, messages, contract,
  "Item coverage" table, narrative, publication export and as comments in the recorded script (only when values are
  missing). The "not interpretable" explanation names the units first when they are extreme.
- `binding.py`: no overflow warning in the sequential-ID check.

## Decision table (item absent in group B)

| Model | lost in B | outcome |
|---|---|---|
| unconstrained, a1 (marker) | a1 intercept and residual variance; a2, a3 loadings; variance of A; covariance A, B | refused |
| unconstrained, a2 | loading, intercept, residual variance of a2 | refused |
| loadings equal | intercept, residual variance | refused |
| loadings + intercepts equal | residual variance | refused |
| + residuals equal | none | estimated, warning, no fit test |
| + residuals equal, one of the three released | the released one | refused |
| pair never observed together, no parameter needs it | none | estimated, warning, no fit test |
| pair never observed together, their residual covariance free | that covariance | refused |

In the identified case the item's parameters in B are assumptions carried over from A; the warning says so.
MLR, bootstrap, invariance sequences and nested comparisons need the saturated model and are refused for such data
(`sem.data.no_saturated_model`). For MLR this is a lavaan limit: its robust standard errors call the same failing code.

## New ids (all in `refusals.py`; for the registers)

Block: `sem.data.item_not_observed`, `sem.data.pair_not_observed`, `sem.data.no_saturated_model`,
`sem.data.scale_unsupported`. Warning: `sem.data.item_not_observed_constrained`, `sem.data.pair_not_observed_identified`,
`sem.data.low_item_coverage`, `sem.data.scale_se_unreliable`, `sem.data.scale_caution`.

Stored preflight: new `item_coverage`, `pair_coverage`, `identification`, `scales`. `covariance[].min_eigenvalue` and
`max_eigenvalue` (raw units, could overflow) are replaced by `min_correlation_eigenvalue` and
`max_correlation_eigenvalue`. Older results without these fields are read as before.

## Tests

Raw logs: private work folder `ev/pre/`. New tests against the unfixed source: 108 failed, 15 passed (the passing ones are
controls). With the change: all 123 pass, and the owner's unmodified `test_preflight_171.py` passes 7 of 7 (before: 4).

- `tests/test_v171_pre_preflight.py` (no R): the owner's seven cases with ids, variables and groups; identification of
  each constraint pattern, checked against the information rank of the independent engine `tools/oracle170/semcore.py`;
  filters, holdout, ordered items, duplicates in one group, singularity in any units, limits of the number range.
- `tests/test_v171_pre_fits.py` (bundled R): the parameter table equals lavaan's for 12 models; the overlap control and
  the identified gaps equal the independent FIML engine (estimates and SEs 1e-6, log-likelihood 1e-6 relative); fresh-R
  replay, publication export, refusals without an R run, units.
- `tests/test_v171_pre_gui.py`: page, refused fit, nothing stale, recovery with a good dataset.

Inherited SEM tests (sem_infra, cfa, meas, path, integ, gui, res, register files): no inherited test was edited. All pass
except three that compare the generated registers with the declared ids, until group D adds the new ids:
`test_INTEG_R_roster_is_the_generator_output`, `test_INTEG_R_every_declared_refusal_id_is_a_row_and_conditionals_name_one`,
`test_REC170_capability_register_is_generated_from_the_live_code`. A first version refused every SD outside 0.005 to
10,000 and broke two inherited tests (FX2 F-14, F-16); the three-level rule above replaced it. The full suite, the packaged
build and a visible Windows display were not run here.

## Severity

- AUD170-001: P2 kept. A clean summary preceded an engine failure; no incorrect fitted result was found.
- AUD170-002: P3 fits the renderer finding as reported. The standard errors found beside it are a larger matter: before
  this change a variable with an SD of about 0.001, or from about 20,000, gave wrong standard errors marked
  interpretable. Proposed P2 for that part; v1.7.0 is affected.

## Owner questions

1. An outcome or indicator with an SD above 10,000 (income in currency units) is now shown as "not interpretable" with
   its standard errors withheld and the advice to use thousands. v1.7.0 showed standard errors 2 to 6 % off at an SD of
   20,000 to 50,000. Accept?
2. Severity of the standard-error finding, and whether v1.7.0 needs a notice.
3. Identified gaps are estimated without any fit test. Accept, or refuse them as well?

## Open

- Inside the supported range several columns can still combine badly (for example SDs 100 and 0.01, or every column from
  about 5,000). These fits end as not interpretable; the units are named as a possible cause, the fit is not refused.
- A linear combination of items under FIML stays a warning (as in v1.7.0); the real fit does not converge and is reported
  as not interpretable.
