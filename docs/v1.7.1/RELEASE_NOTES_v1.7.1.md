# StatExplore 1.7.1: release notes (DRAFT, private candidate, qualification pending)

> Links are relative to `docs/v1.7.1/`. Nothing here is a result: values marked `@@BUILD` and the gate table are filled after the
> freeze. No pass of v1.7.0 (build `3d2316f9`) is transferred.

**Status: private candidate for independent review.** v1.7.1 corrects v1.7.0. It adds no analysis. The published version stays
v1.7.0. A release of v1.7.1 needs a separate owner authorization (OWN-171-03).

## 1. Candidate identity

| Field | Value |
|---|---|
| Version / candidate label | 1.7.1 / none |
| Build commit | `@@BUILD` |
| Portable / exe SHA-256 | `@@BUILD` |
| Acceptance kit | `SX-ACC-1.7.1-1` = `SX-ACC-1.7.0-1` unchanged (532 checks / 12 measurements) + case X171 (19 checks) = 551 / 12 |
| Testing adapter | 0.12.1; `ATA-CONTRACT-1.11.0` and the runtime rule CANDIDATE_INVENTORY_1.7.0 unchanged |
| Qualification runner | F171 `1.0.0-F171.0` (Q1 97 stages, Q2 48 stages) |
| R packages | unchanged since v1.7.0 (163 packages; `worker.R` and every lock file identical) |

## 2. Corrections

This section says what the source changes. The state of every item is in
[defect_register_v1.7.1.csv](defect_register_v1.7.1.csv); an item whose review is not finished has the status
CORRECTED_PENDING_REVIEW there.

### Wrong results of 1.7.0 on the CFA / SEM page

The owner approved a known-issue notice for the published v1.7.0 (OWN-171-16). It covers the first three rows, model comparisons
in different units (PRE-R4-2, below) and a factor that depends on a predictor far from zero (PRE-R2-1; up to 0.67 standard errors wrong at 1,900 standard deviations).

| Item | 1.7.0 | Workaround in 1.7.0 | 1.7.1 |
|---|---|---|---|
| PRE-F1 (P1, proposed), PRE-F2 (P2) | ML and MLR: with an outcome or indicator whose standard deviation is in the hundreds or more, or below about 0.01, estimates, chi-square, fit indices and standard errors could be wrong and still be shown as interpretable. | Rescale the variables so that their standard deviations are near 1, then refit. | The numerical method scales with the units, inside the range stated below. Every fit reports how far it is from the maximum; beyond 0.001 standard errors the whole result is not interpretable. The data are never rescaled (OWN-171-14). |
| NUM-6 (P2) | ML and MLR: a limit such as `l2 > 1.2` could be ignored without a message. | Check that the estimate respects the limit. | Such models use an optimizer that respects the limit, and the result says so. |
| NUM-1 (P2) | WLSMV with several groups: robust CFI, TLI, NNFI and RNI were miscalculated. | Report the scaled CFI / TLI. | The four values are withheld with the reason (OWN-171-10). |
| NUM-R3-1 (P3) | A WLSMV solution on its limit could be shown with a standard error as interpretable. | - | Never interpretable. |

**Saved results.** A result of 1.7.0 that may be affected shows a notice in the result view, tables, reports and exports. The saved record
is not changed. The notice on units often says "could": the record cannot always show whether the result is wrong. Refit the model. For a factor that depends on a predictor, the notice
appears when the predictor's mean is more than 1,000 standard deviations from zero; between 200 and 1,000 the measured error of 1.7.0 was at most 0.04 standard errors.

**Time.** Every ML and MLR fit is now also checked, and ordinal fits use another optimizer. In the two unattended test runs, CFA / SEM cases took about 1.5 to 2 times as long as in 1.7.0
(for example 4.5 instead of 3.0 seconds; single runs on a computer in use, not a timing study).

### Qualified range of units (ML and MLR)

This is the only place that states the numbers. "Tested" says for which models the numbers were measured: the results agreed with the same data in
ordinary units within the predeclared limits (estimates 0.001 standard errors, standard errors 0.01 %, chi-square and fit indices 1e-6). Other models and
data can behave differently; the check of every fit then decides.

| Quantity | Accepted by the data check | Tested |
|---|---|---|
| Standard deviation of an outcome or indicator | 0.0001 to 10,000,000; refused by name outside | the whole range for one- and two-group factor models, invariance steps and path models; 0.0001 to 1,000,000 for second-order models |
| Distance of its mean from zero | up to 1,000,000 standard deviations; refused by name beyond | at that limit for factor models |
| Distance of the mean of an observed predictor from zero | below 2,000 standard deviations; refused by name from there | 0 to 1,900 for path models and for factors that depend on a predictor; single cases up to 1,999 |

**Known limits (open, OWN-171-19; not accepted by the owner yet):**

- **Predictor far from zero, equal loadings and intercepts across groups** (PRE-R4-1): when a factor depends on a predictor whose mean is about 1,300
  standard deviations or more from zero, a correct result is withheld as "nearly singular". *What to do:* center the predictor (for example years since
  2000). The message says so.
- **Comparing two models whose variables have very different units** (PRE-R4-2): the comparison is refused when the standard deviations differ by a factor of
  roughly 100,000 to 1,000,000, because it cannot be verified that the models are nested. This concerns comparisons that need an extra fit, such as scalar against metric. *What to do:* bring the variables to similar units, fit both
  models again and compare them.
- **A limit such as `l2 > 0.2` together with an equality between parameters in very different units** (PRE-R4-3): when the coefficients of the equality differ by a
  factor of 1,000,000, the estimates can be 0.0003 standard errors off and the chi-square 0.001 % too low. At much larger factors the fit is reported as not at the maximum or not
  converged. *What to do:* bring the variables to similar units.
- **A constraint that fixes one parameter, such as `l2 == 0.8`** (PRE-R3-5): the result is reported as not interpretable, as in 1.7.0. *What to do:* write the
  value in the model as `0.8*a2`.
- The check of a fit cannot see that another, better solution exists (a second local maximum). The result and the R script say so.

### Other corrections

| Item | 1.7.0 | 1.7.1 |
|---|---|---|
| AUD170-001 (P2, provisional) | An item without any answer in one group gave a clean data check; the fit then stopped with an unclear message. | The data check names the item and the group, and refuses the model when a free parameter depends on the missing values. A model that is still identified is fitted without a fit test and says so (OWN-171-15). Every valid row is kept. |
| AUD170-002 (P3, provisional) | Finite numbers of extreme size stopped the data check, or were called singular. | No error and no false singularity. A real dependence is still reported; tested at several scales. |
| PRE-F5, -F6 (P3), -F7 (P4) | Rarely observed pairs, a hidden linear dependence and very small groups gave a clean page. | Each has a warning. |
| R170E-P3-5 (P3) | Stop had no effect while no R request was running. | Stop works in every phase. A cancelled run does not become the current result. The Cancel button of a page stops only its own runs. |
| R170G-7-LABELS (P3) | Labels of a model with six factors and six items each could not be read. | A readable default view with zoom, fit and reset; exports with wrapped names that are not cut off. |
| NUM-2 (P3) | WLSMV under theta: estimates were accurate to about 4 decimals. | Another optimizer (damped Gauss-Newton) that ends closer to the optimum. |
| PRE-R4-2 (P3) | A comparison of nested models that could not be checked was refused with the text "not nested". With variables in different units the comparison could be wrong. | The text says that nesting could not be verified and what to do (`sem.nested.nesting_unverified`). Very different units are still refused, see "Known limits". |
| NUM-5 (P3) | One invariance step that did not converge discarded the whole analysis. | The sequence stops at that step and keeps the earlier ones. |
| STOP-F2 (P3) | A cancelled check in the Teaching Studio was taken as "flexplot is not installed". | The check is repeated when flexplot is chosen again. |
| R164-05 (P3) | 12 of 14 red runner tests were red only because a module was missing. | Each test is classified and the old code is asked the same question ([R164_05.md](R164_05.md)). |

## 3. Numerical coverage

Scope: independent references for full-information invariance across groups, robust fit indices, the scaled MLR test with full-information ML,
ordinal threshold comparisons, strict ordinal invariance with theta, and models with constraints (tracker rows V171-06 to V171-10; two and three
groups). Conventions, inputs, expected values and tolerances are committed before the comparison. An exact replay in the same engine is reported
separately and is not an independent check.

**Open deviations and proposals (not approved, owner decision pending):**

- OWN-171-11 (NUM-3, OPEN_DEVIATION): some RMSEA confidence limits of ML and MLR fits differ from the reference by up to 3.4e-6 relative; the
  predeclared tolerance is 1e-6.
- OWN-171-18 (NUM-7, OPEN_DEVIATION): with a limit on a loading, two groups and full-information ML, 5 of 42 estimates differ by up to 2.6e-6; the
  tolerance is 1e-6. These solutions are not interpretable anyway.
- The four tests of these two items are listed in the category OPEN_DEVIATION. They are not a pass and not a skip.
- OWN-171-10: withhold the four robust indices. OWN-171-12: the deviations DEV-171-N1 to DEV-171-N4 of the references.
- OWN-171-13: the page size of very large diagrams. OWN-171-17: a line runs through another path's number in 5 of 34 tested drawings.
- OWN-171-14: the numerical method. OWN-171-15: fitting models with an identified gap. OWN-171-19: the four known limits in section 2.

## 4. Traceability

[Q_LEDGER_v1.7.0.md](Q_LEDGER_v1.7.0.md) maps the sealed Q1 and Q2 archives of v1.7.0 to their public copies: every changed member differs
only by the removal of the user name and the computer name. The AUD163-001 and AUD163-002 regressions are rerun on this version.

## 5. Compatibility

No R package and no project format changed. Stored results are not changed, but some of them show a notice. New ML and MLR fits of ordinary
data differ from 1.7.0 by less than 1e-6; fits of data in extreme units can differ a lot, because the 1.7.0 values were wrong. WLSMV estimates can
differ by up to 0.001. A model that 1.7.0 accepted can now get a warning or a refusal in the data check. The educational code view
is offered only for variables whose units plain lavaan can handle; otherwise the exact script is shown with the reason.

## 6. Qualification

| Gate | Status |
|---|---|
| Identity, runtime inventory, source tree | PENDING |
| Full regression (suite of record) | PENDING |
| Acceptance kit on the real display | PENDING |
| ATA pilots and configured suite | PENDING |
| Native R; stress; memory; cancellation; recovery; persistence; export | PENDING |
| Developer-side offline privacy (network monitor during Q1 and Q2; not the owner's G4) | PENDING |
| Q1 / Q2 | PENDING |
| Independent review (groups, corrections, completion) | PENDING |
| Owner: offline G4 | OWNER_DEFERRED (OWN-170-10); not a pass |
| Owner: real Excel section 2.23 | PENDING_OWNER |
| Owner: matched timing PERF171-REV-1 | PENDING_OWNER; target and optional block to be confirmed by the owner |

## 7. Known limitations

The limitations of v1.7.0 continue ([release notes of 1.7.0](../v1.7.0/RELEASE_NOTES_v1.7.0.md)) unless an item above removes one: no
BCa bootstrap; no bootstrap for multigroup or ordered models; standardized indirect and total effects without standard errors; diagram
positions are kept for the session only; latent interactions are refused. New in 1.7.1: variables outside the
qualified range of units (section 2) are refused; a model with a limit on a parameter and variables far from
zero may not converge and is then reported so. The four open limits of CFA / SEM fits are in section 2.
