# StatExplore 1.7.1: release notes

> Links are relative to `docs/v1.7.1/`. Every result below belongs to the build `ce067660`. No result of v1.7.0 is carried over.

v1.7.1 corrects v1.7.0. It adds no analysis. If you use the **CFA / SEM** page of 1.7.0, please read section 2: some results of 1.7.0 can be wrong without a
warning.

**Not yet done:** the real Excel checklist, the matched timing comparison and the owner's own offline test (section 6). The owner authorized the publication
with these three checks open (OWN-171-20).

## 1. Identity

| Field | Value |
|---|---|
| Version | 1.7.1 |
| Build commit | `ce067660949b6f176dba1c6e7307e3dbba4a9e8f` |
| `StatExplore-1.7.1-portable.zip` SHA-256 | `bd150adcc73e69fc8eb80e1be84d55662b2b9d33d8ccc2848816ce1af4df683c` |
| `StatExplore.exe` SHA-256 | `87e5f199cd6b68420e68c7ab15d1a5fd8d079fd871ca963b7829f7c91a00727d` |
| `statexplore-1.7.1-source.zip` SHA-256 | `fa6811c5a3a0cc7be9cdda3ca6b0ad75adfeb29f8d6361f71dd0ab4df320cd0a` |
| Acceptance kit | `SX-ACC-1.7.1-1` = `SX-ACC-1.7.0-1` unchanged (532 checks / 12 measurements) + case X171 (19 checks) = 551 / 12 |
| Testing adapter | 0.12.1; `ATA-CONTRACT-1.11.0` and the runtime rule CANDIDATE_INVENTORY_1.7.0 unchanged |
| Qualification runner | F171 `1.0.0-F171.0` (Q1 97 stages, Q2 48 stages) |
| R packages | unchanged since v1.7.0 (163 packages; `worker.R` and every lock file identical) |

## 2. Corrections

This section says what the source changes. The state of every item is in
[defect_register_v1.7.1.csv](defect_register_v1.7.1.csv).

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
ordinary units within the predeclared limits (estimates 0.001 standard errors, standard errors 0.01 %, chi-square and fit indices 1e-6), apart from the
exceptions under "Known limits". Other models and data can behave differently. The check of every fit finds a solution that is not at the maximum; it does not check the
chi-square itself.

| Quantity | Accepted by the data check | Tested |
|---|---|---|
| Standard deviation of an outcome or indicator | 0.0001 to 10,000,000; refused by name outside | the whole range for one- and two-group factor models, invariance steps and path models; 0.0001 to 1,000,000 for second-order models |
| Distance of its mean from zero | up to 1,000,000 standard deviations; refused by name beyond | at that limit for factor models |
| Distance of the mean of an observed predictor from zero | below 2,000 standard deviations; refused by name from there | 0 to 1,900 for path models and for factors that depend on a predictor, with about the same mean in every group; single cases up to 1,999. For groups whose means are far apart see "Known limits" |

**Known limits.** The owner accepted all five for 1.7.1 (the first four in OWN-171-19, the fifth, found by the completion review, in OWN-171-21); their
correction is planned for the next release.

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
- **Two groups whose predictor means are very far apart** (CR-1): this concerns a factor that depends on a predictor, with the regressions set equal in both groups. When the two
  group means of the predictor were about 900 to 1,900 standard deviations apart, the chi-square could be slightly too high: at most 0.0005 (0.0035 %) in the measurements. The
  estimates and standard errors were right. *What to do:* the result can be used; the error is far too small to change a conclusion. Subtracting one constant from the predictor
  did not reliably remove it. When the group means are close to each other the chi-square was right, also far from zero.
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

**Open deviations and accepted limits (owner decisions of 27 December 2026):**

- OWN-171-11 (NUM-3, OPEN_DEVIATION): some RMSEA confidence limits of ML and MLR fits differ from the reference by up to 3.4e-6 relative; the
  predeclared tolerance is 1e-6.
- OWN-171-18 (NUM-7, OPEN_DEVIATION): with a limit on a loading, two groups and full-information ML, 5 of 42 estimates differ by up to 2.6e-6; the
  tolerance is 1e-6. These solutions are not interpretable anyway.
- The owner accepted these two deviations for 1.7.1. Their four tests stay in the category OPEN_DEVIATION: they are not a pass and not a skip.
- Also accepted: the four robust indices stay withheld (OWN-171-10); the recorded deviations DEV-171-N1 to DEV-171-N4 of the references (OWN-171-12); the page
  size of very large diagrams (OWN-171-13); the numerical method (OWN-171-14); fitting models with an identified gap without a fit test (OWN-171-15);
  a line through another path's number in 5 of 34 tested drawings (OWN-171-17); the five known limits in section 2 (OWN-171-19 and OWN-171-21).

## 4. Traceability

[Q_LEDGER_v1.7.0.md](Q_LEDGER_v1.7.0.md) maps the sealed Q1 and Q2 archives of v1.7.0 to their public copies: every changed member differs
only by the removal of the user name and the computer name. The AUD163-001 and AUD163-002 regressions are rerun on this version.

## 5. Compatibility

No R package and no project format changed. Stored results are not changed, but some of them show a notice. New ML and MLR fits of ordinary
data differ from 1.7.0 by less than 1e-6; fits of data in extreme units can differ a lot, because the 1.7.0 values were wrong. WLSMV estimates can
differ by up to 0.001. A model that 1.7.0 accepted can now get a warning or a refusal in the data check. The educational code view
is offered only for variables whose units plain lavaan can handle; otherwise the exact script is shown with the reason.

## 6. Qualification

Build `ce067660`, tested by the developer with automated suites and reviewed independently. This is not a certification.

| Check | Result |
|---|---|
| Files of the program folder | 11,097 files, the same names as in 1.7.0; 5 differ (`README.md`, the program file, its base library and two build records). The README inside the portable and source ZIPs was written before the publication and still calls 1.7.1 a private candidate |
| Full regression (suite of record) | 11,693 tests: 11,418 passed, 0 failed, 4 open deviations (not a pass and not a skip). The other 271 were declared in advance: 266 skipped tests, and 5 older tests of 1.7.0 that are kept as history and failed as expected |
| Acceptance kit `SX-ACC-1.7.1-1`, real display | 551 of 551 checks passed; native file dialogs 9 of 9 |
| Certification adapter 0.12.1, pilots | source and built program: 55 passed and 2 expected refusals each, 0 failed. A third pilot kills its worker on purpose; there 31 cases passed |
| Certification adapter, configured suite | 500 of 500 test cases passed |
| Q1 (97 stages) | 76 passed, 21 marked for review for reasons listed in advance, no failed stage (one failed check, see below) |
| Q2 (48 stages), repeated | 38 passed, 10 marked for review for reasons listed in advance, no failed stage (one failed check, see below) |
| Network monitor, developer side | No external connection seen in Q1 (one monitor, which wrote nothing while neither the program nor R was running) and in the repeated Q2 (two monitors that wrote a line for every sample; largest gap 1.7 seconds). One sample per second, so a shorter connection can be missed |
| Native R with the bundled packages | The worked example gives the same values; the inputs behind the two data-check corrections and the new numerical references pass |
| Interruption test of the qualification tool | 14 of 14 checks passed |
| History of the test data | No test data file of 1.7.0 or older was changed; 23 new files |
| Independent completion review | GO on 27 December 2026 after the owner's decision OWN-171-21 (first verdict: HOLD, for this decision only). No open P0, P1 or P2, and every P3 is corrected or accepted by the owner. The review compared the results with the raw files and repeated single tests; it did not repeat the long runs |
| Owner: offline test (G4) | **Not yet done** (OWNER_DEFERRED, OWN-170-10) |
| Owner: real Excel checklist, section 2.23 | **Not yet done** |
| Owner: matched timing comparison PERF171-REV-1 | **Not yet done** |

**One failed check inside a stage.** In Q1 and in Q2 the stage `matched_power`, which is marked for review, holds one check that failed: `Q2-POWER-ENV`. It compares the names and versions of
Python, NumPy, SciPy and the platform with those of an older reference run, and they are not the same. The other 12 checks of the stage passed. This was listed in advance and is the
same as in 1.6.3 and 1.7.0 (OWN-163-04).

A stage marked for review is not counted as a pass, and a check that is not yet done is never reported as a pass.

**Attempts before these results:**

- **First build (`3648eafe`).** One test failed, so the suite ended NOT_RECONCILED and the build was not used. The cause was the test's own choice of files: it opened a new test
  project of 1.7.0 as if it were an older one. The program was not at fault. The test was corrected, and a second build (`ce067660`) went through every step again.
- **Q2 was repeated.** The first Q2 of this build met its rules (38 stages passed, 10 for review), but the network monitor stopped after about 20 minutes. The cause
  is not known. About 1 hour 52 minutes were not monitored, so the whole Q2 was run again with two monitors. The first round is kept and does not count.

## 7. Known limitations

The limitations of v1.7.0 continue ([release notes of 1.7.0](../v1.7.0/RELEASE_NOTES_v1.7.0.md)) unless an item above removes one: no
BCa bootstrap; no bootstrap for multigroup or ordered models; standardized indirect and total effects without standard errors; diagram
positions are kept for the session only; latent interactions are refused. New in 1.7.1: variables outside the
qualified range of units (section 2) are refused; a model with a limit on a parameter and variables far from
zero may not converge and is then reported so. The known limits of CFA / SEM fits are in section 2.
