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
| Tests | - | crossed numbers: exact count for the pinned renderer (win32, matplotlib 3.11.2), elsewhere at most that count, recorded; the check runs last. Short workspace: Windows only, plus a rule test for every system | done |

## FIX180-1 (new finding): right results withheld in v1.7.1

**What.** ML and MLR with full-information ML, two or more groups of **unequal size**, parameters shared by the groups (equal loadings, intercepts or regressions, or common labels), and a factor that
depends on an observed predictor whose mean is more than 10 standard deviations from zero, for example a calendar year. The published v1.7.1 then usually reports "not the solution of the model" and
withholds the result, although the same data with the predictor centered are accepted. Measured with 300 and 100 rows: 12 of 18 cases withheld, 0.25 to 0.58 standard errors away; the others were right.
v1.7.0 has no such step.

**Cause.** The Newton steps at the end of such a fit (`sx_num_polish`), and the gradient of its start (`sx_num_far`), weighted the groups by their size. Under full-information ML lavaan's
gradient has these weights already. With groups of equal size the double weight has no effect, and every earlier test had equal groups. Listwise fits, one group, and groups without shared
parameters are not affected.

**Could a wrong value have been shown?** None was found. The check of every fit measures exactly this distance and refuses above 0.001 standard errors. Already 300 and 299 rows were refused
(0.0017 standard errors). Below the limit an estimate can be off by at most about 0.001 standard errors, for groups whose sizes differ by well under 1 %.

**Way out in v1.7.1:** center the predictor (subtract the same constant in every group) and fit again. The message of v1.7.1 names other causes (starting values, units). Found while the correction of
PRE-R4-3 used the same steps and an inherited test failed.

**For the owner:** severity (proposed P2), and whether the published v1.7.1 needs a known-issue notice.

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

**Notice for stored results: PROPOSED, not decided and not built.** The record of an ML or MLR fit holds the log-likelihoods of both models, so the right value is known without a
refit: 2 x (`unrestricted.logl` - `logl`). Proposal: when a v1.7.1 record differs from it by more than 1e-6 relative, show at read time "The chi-square of this result is
slightly too high (shown x, right y); estimates and standard errors are right. Refit the model to correct it." The record is not changed, no other result is accused, and the
result stays interpretable. Stored invariance and nested comparisons use the same statistics; where their records do not hold both log-likelihoods, only a general sentence is possible. The
alternative is no notice: the largest known error is 0.0005.

## PRE-R4-1: cause

A fit is judged in coordinates in which a slope moves together with the intercepts, so that the implied means stay. With equal item intercepts and a free factor mean in the second group the
intercepts of the model without its constraints are redundant, and v1.7.1 then moved nothing: the predictor's mean looked like missing information (ratio 6.4e-9 at 1,990 SD). The
coordinates are now built from the parameters that remain after the equalities. The ratio no longer depends on the predictor's mean (0.0459 at 0 and at 1,990 SD). The limits of the information
test are unchanged. Models with a direction that the data do not determine stay refused at 0 and at 1,990 SD (four new models under equal loadings and intercepts, and the inherited ones).

## Not covered

- A limit together with a **nonlinear** equality still goes to lavaan's penalty method: right at a ratio of 1e6 between the units, reported as not at the maximum at 1e12.
- Group means of a predictor far apart in a **path** model with equal intercepts and regressions keep the common center (as in v1.7.1).
- Only two groups were measured. Windows source runs with the bundled packages; no packaged build and no visible window.

## Message and limit texts to update (not edited here)

- Release notes of 1.8.0: the five known limits of 1.7.1 (PRE-R3-5, PRE-R4-1, -2, -3, CR-1) are gone; "up to 1,000,000" and "0.0001 to 10,000,000" include the limit, "below 2,000" does not, now for every number of rows.
- `README.md`, "Next: 1.8.0": the sentence on the mean of exactly 2,000 standard deviations.
- Capability and defect registers, route list: new way-out text of `sem.nested.nesting_unverified`; a new row FIX180-1; states of AUD171-001, CR-1, PRE-R3-2, PRE-R3-5, PRE-R4-1 to -3. The cause given for PRE-R4-2
  in `docs/v1.7.1/WS_PRE_NOTES.md` (a step of 0.1 in raw units) is not the one found here.
- Message of `sem.data.scale_unsupported` for a mean: names the variable, the group and "subtract a constant, for example the overall mean, the same in every group".
- No numerical limit changed.
