# WS fix (v180/fix): corrections carried over from v1.7.1 (work package F)

Plan: [PLAN_v1.8.0.md](PLAN_v1.8.0.md), sections 2 and 3; validation rows MA-036, MA-037, MA-038. Raw logs: private work folder `ev/fix/`.
NUM-1 (withheld), NUM-3 and NUM-7 (open deviations) are not changed. No tolerance was changed.

| Id | Cause | Correction | State |
|---|---|---|---|
| AUD171-001 | the last digits of a computed SD decide at the limit | one comparison function, `preflight.beside`, relative tolerance 1e-9; the published wording decides for a value on the limit | corrected |
| CR-1 | **found**, see below | the statistic is computed at the reported solution; better search coordinates | corrected |
| PRE-R3-5 | the sampling variance of a parameter that the constraints determine is 0, and the check wants every variance above 0 | such a parameter is left out of that check (`fit_blocks.admissibility_r`) | corrected |
| PRE-R4-1 | see below | fits are judged in coordinates that respect the equalities (`numerics.sx_num_basis`) | corrected up to the published 2,000 SD |
| PRE-R4-2 | lavaan calls the implied covariance matrix singular when its raw eigenvalues differ by about 5e11, so SDs that differ by about 7e5 were enough | the check uses the correlation matrix; the refit uses the optimizer settings of the model | corrected |
| PRE-R4-3 | lavaan holds a linear equality beside a limit by a penalty with an absolute tolerance, in the units in which the constraint is written | the search runs on the points that satisfy the linear equalities exactly (`sx_num_constr`); with no limit active it ends with the same Newton steps as above | corrected |
| **FIX180-1 (new)** | **found in this work**, see the next section | the last steps of a fit use the right weights of the groups | corrected, severity proposed P2 |
| FIX180-2 (review P3-2) | see below | spectrum computed without the solution check; a missing one is "not checked" | corrected |
| Tests | - | crossed numbers: exact count for the pinned renderer (win32, matplotlib 3.11.2), elsewhere at most that count, recorded; the check runs last. Short workspace: Windows only, plus a rule test for every system | done |

## FIX180-1 (new finding): right results withheld in v1.7.1

**What.** ML and MLR with full-information ML, two or more groups of **unequal size**, parameters shared by the groups (equal loadings, intercepts or regressions, or common labels), and a factor that
depends on an observed predictor whose mean is more than 10 standard deviations from zero, for example a calendar year. The published v1.7.1 then usually reports "not the solution of the model" and
withholds the result, although the same data with the predictor centered are accepted. Measured with 300 and 100 rows: 12 of 18 cases withheld, 0.25 to 0.58 standard errors away; the others were right.
v1.7.0 has no such step.

**Cause.** The Newton steps at the end of such a fit (`sx_num_polish`), and the gradient of its start (`sx_num_far`), weighted the groups by their size. Under full-information ML lavaan's
gradient has these weights already. With groups of equal size the double weight has no effect, and every earlier test had equal groups. Listwise fits, one group, and groups without shared
parameters are not affected.

**Could a wrong value have been shown as interpretable? Not beyond the accepted accuracy of 0.001 standard errors.** The check of every fit (`sx_solution`) uses the right weights, measures the distance of the reported
point from the maximum, and refuses above 0.001 standard errors; v1.7.1 applies it to every ML and MLR fit. Measured on v1.7.1:

| Rows per group | Distance (SE) | Shown as interpretable | Largest error of an estimate (SE) |
|---|---|---|---|
| 300 / 299 | 0.0017 | no | 0.0016 |
| 300 / 270 | 0.056 | no | 0.052 |
| 4,000 / 3,999 | 0.00014 | **yes** | 0.00009 |
| 4,000 / 3,996 | 0.00054 | **yes** | 0.00036 |
| 4,000 / 3,980 | 0.0028 | no | 0.0019 |

So a result can have been shown when the groups are almost equal in size, but then its error is below 0.001 standard errors. It would be wrong to say that none was shown.

**Scope.** v1.7.1 only: the Newton steps came with v1.7.1; v1.7.0 has neither these steps nor this check. All of these must hold: ML or MLR, full-information ML, two or more groups of unequal size, a
parameter shared by the groups, a factor regressed on an observed predictor, and that predictor's mean more than 10 standard deviations from zero in at least one group. The independent review measured 0.2 to 1.8
standard errors for its cases.

**Way out in v1.7.1:** center the predictor (subtract the same constant in every group) and fit again. The message of v1.7.1 names other causes (starting values, units). Found while the correction of
PRE-R4-3 used the same steps and an inherited test failed.

**For the owner:** severity (proposed P2), and whether the published v1.7.1 needs a known-issue notice.

## The last steps of a fit with a limit and a linear equality

After `sx_num_constr` the fit ends with up to three Newton steps along the equalities (`sx_num_est`, `sx_num_polish`), as the fits with a far predictor already do.
**Reason:** the search without the equalities stopped 3.4e-5 standard errors from the maximum in one inherited case (two groups, FIML, `l3 > l2 - 5`), and one intercept was then 1.07e-6 from the
independent reference; 1e-6 is required. A tighter `rel.tol` changed nothing. **Conditions:** converged, no limit active, and every limit still holds afterwards; otherwise the point before the steps is kept. An active
limit is therefore treated as before, and NUM-7 is untouched. **Tests:** `test_PRE_R4_3_a_limit_beside_equal_labels_reaches_the_maximum` (distance below 1e-6), `test_PRE_R4_3_limit_with_an_equality_between_units`, the
active limit in `test_PRE_R4_3_an_active_limit_is_held_and_not_interpretable`, and the inherited `test_R4_3_constrained_mlr_fiml_and_groups_vs_reference`.

## FIX180-2 (review P3-2): no verdict from a missing spectrum

The correction of PRE-R4-1 needed the coordinates of `sx_solution` for the information spectrum; when that function failed, there was no spectrum, and the inherited default of `information_check` then said "full rank".
Such a result was still not interpretable, because its distance was missing. Now the spectrum is computed without these coordinates (constraints and own units), and a missing spectrum counts as "could not be checked", never
as full rank and never as "not identified".

## CR-1: cause

The search for the cause began at the saturated-model part of the statistic, as planned. That part is right: the saturated log-likelihood equals an exact independent value (only
y4 has gaps, so the likelihood is a product of ordinary regressions). The error is in the other part.

For a factor that depends on a predictor far from zero, v1.7.1 ends a fit with up to three Newton steps (`sx_num_polish`). They replaced the estimates, but not the value of the
fit function that lavaan had attached to them (`attr(x, "fx")`), and lavaan takes the chi-square from that attribute. So estimates, standard errors and log-likelihood belonged
to the polished point and the chi-square to the point before it. This explains every observation of the completion review: always too high, not monotone, only with a factor,
the scaled statistic off by the same factor. Unfixed code, group means 0 and 1,900 SD, FIML: value before the steps 0.01204628250915 x 1,200 = 14.455539 (the wrong value of the
review), after them 0.01204586233103 x 1,200 = 14.455035 (the right one).

**Why the point before was not close enough.** With one common center for all groups, the slope and the intercepts form a valley as long as the distance between the group means.
The optimizer needed 3,593 iterations and **194 seconds** for a fit that takes 2 seconds with the predictor at zero. From 10 SD between group means on, each group now has its own center, when
the equality constraints keep their form in these coordinates; otherwise the common center stays. The same fit now takes 2 to 3 seconds.

**This slowness is an observation that v1.7.1 did not record.** The application stops a fit after 300 seconds, so on a slower or busy computer such a model can end without a result.

**Notice for stored results: built** (`stored_notices.chisq_before_last_steps`; at read time only, the record is not changed). It appears for an ML or MLR record of v1.7.1 that was stored as interpretable, holds both
log-likelihoods, and has a chi-square above 2 x (`unrestricted.logl` - `logl`) by more than 1e-6 x max(1, value). The floor of 1 keeps the rounding of large log-likelihoods from accusing a chi-square near zero.
It names the shown and the right value, stands with the result and its fit tables, and leaves the result interpretable. No notice, and no claim: results that v1.7.1 refused itself (FIX180-1),
results of v1.7.0 (other notices), and stored invariance sequences and nested comparisons, whose records lack the unrestricted log-likelihood. Their chi-square differences can carry the same error of at most 0.0005 in the measurements.

## PRE-R4-1: cause

A fit is judged in coordinates in which a slope moves together with the intercepts, so that the implied means stay. With equal item intercepts and a free factor mean in the second group the
intercepts of the model without its constraints are redundant, and v1.7.1 then moved nothing: the predictor's mean looked like missing information (ratio 6.4e-9 at 1,990 SD). The
coordinates are now built from the parameters that remain after the equalities. The ratio no longer depends on the predictor's mean (0.0459 at 0 and at 1,990 SD). The limits of the information
test are unchanged. Models with a direction that the data do not determine stay refused at 0 and at 1,990 SD (four new models under equal loadings and intercepts, and the inherited ones).

## Inherited tests seen red during this work

| Test | When | Cause |
|---|---|---|
| `test_v171_num_constraints.py`: 10 tests (`nonlinear_equality` in `test_R2_1_and_2...` for ML and WLSMV and in `test_R4_3...` for five routes, `test_R2_1_nested_test_with_a_constrained_model`, `inactive_inequality` for ML and MLR, FIML, two groups) | at c79bd543 and 9e1a2096 | the first version of `sx_num_constr`: a default Jacobian for a missing inequality; stop just short of the maximum. Both corrected in d279f00c |
| `test_v171_pre_fits.py::test_PRE_constrained_models_in_any_units[curved_equality]`, ML and MLR | same commits | same |
| `test_v171_pre_fits.py::test_PRE_far_predictor_of_a_factor_under_equal_intercepts_names_the_way_out[1990.0]` | with the correction of PRE-R4-1 | it expected the result to be withheld; successor edit |
| `test_v171_pre_fits.py`, `test_PRE_solution_does_not_depend_on_units[a1x700-MLR strict]` | uncommitted draft of PRE-R4-1 | a redundant intercept was moved and the Hessian looked asymmetric; corrected before the commit (the run was stopped at once, so the cause is inferred from two new tests that failed for it) |

Also red in a full run and corrected: `test_REC170_` and `test_REC171_capability_register_is_generated_from_the_live_code`, `test_REC171_route_roster_has_every_live_refusal_id_with_a_test`. A reworded refusal
text and a moved test did not match the registers of v1.7.1; the text is the old one again and the test is back in its file. The text still names units differing by 100,000 as a possible reason, which no longer stops the check.

`test_PRE_nested_comparison_that_cannot_be_verified_does_not_say_not_nested` has a successor edit too (PRE-R4-2); it was changed together with the correction and not run red.

## Verification

- Ordinary models, v1.7.1 against this branch (scripts of the independent review): 350 random models, none differs by more than 1e-6 or changes its verdict; 48 constrained models, all converge as before.
- 53 models with predictor means far apart against plain lavaan on centered data: all converge, chi-square within 1.5e-10 relative. 22 exceed 1e-6 *relative* in SRMR (robust RMSEA in two), at most 7.7e-6 of a value of a few hundredths, so
  below 1e-6 absolute. The reference is lavaan's default optimizer, which stops earlier; the distance from the maximum here is below 1e-6 standard errors in every one.
- 48 test files (SEM, its pages, records and the new ones) run on the merged code, all green after the corrections listed next; the strict expected failures (NUM-3, NUM-7, v1.7.0 history) are the same as before.

## Not covered

- A limit together with a **nonlinear** equality still goes to lavaan's penalty method: right at a ratio of 1e6 between the units, reported as not at the maximum at 1e12.
- Group means of a predictor far apart in a **path** model with equal intercepts and regressions keep the common center (as in v1.7.1).
- Only two groups were measured. Windows source runs with the bundled packages; no packaged build and no visible window.

## Message and limit texts to update (not edited here)

- Release notes of 1.8.0: the five known limits of 1.7.1 (PRE-R3-5, PRE-R4-1, -2, -3, CR-1) are gone; "up to 1,000,000" and "0.0001 to 10,000,000" include the limit, "below 2,000" does not, now for every number of rows.
- `README.md`, "Next: 1.8.0": the sentence on the mean of exactly 2,000 standard deviations.
- Capability and defect registers, route list: new rows FIX180-1 and FIX180-2; states of AUD171-001, CR-1, PRE-R3-2, PRE-R3-5, PRE-R4-1 to -3. The cause given for PRE-R4-2
  in `docs/v1.7.1/WS_PRE_NOTES.md` (a step of 0.1 in raw units) is not the one found here.
- Message of `sem.data.scale_unsupported` for a mean: names the variable, the group and "subtract a constant, for example the overall mean, the same in every group".
- No numerical limit changed.
