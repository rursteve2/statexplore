# StatExplore

**A desktop program for exploring a dataset, searching it for interesting statistical
interactions, and teaching what those results do and don't mean.**

StatExplore runs on Windows, entirely on your own computer: no internet connection, no
uploads, no accounts. You open a data file (Excel, CSV or SPSS). The program describes your
variables, runs standard statistical tests, searches automatically for interaction effects, and
draws graphs with a short plain-English interpretation underneath. It also shows you the exact
statistical code behind every result.

**New in 1.8.1** (published 31 December 2026). A corrective release of 1.8.0, no new analysis. The application reports version **1.8.1**.

**Download (1.8.1):** [release v1.8.1](https://github.com/rursteve2/statexplore/releases/tag/v1.8.1) (build `d0d2b185`). The automatic test rounds are finished. It was published before the external
independent review; that review, the owner decisions and the checks by a person are still open
([list](docs/v1.8.1/OWNER_CHECKLIST_v1.8.1.md), [results](docs/v1.8.1/acceptance_tracker_v1.8.1.csv)).

- **Meta-analysis, shared groups:** a group of patients that is the comparison in one study and the intervention in another, or stands on both sides of one row, now stops the
  analysis. 1.8.0 counted it twice.
- **Meta-analysis, published confidence limits:** the decimals written in a CSV file are kept, so an interval that rounding cannot explain is no longer accepted. For Excel numbers the program
  asks when it matters.
- Saved results that rest on such input are marked out of date when the project is opened. If you stay on 1.8.0, check by hand that no group is used twice, and set the published
  decimals in the Map step.
- **After the release:** an independent review found no new significant defect. Its follow-up questions are answered in the [qualification supplement](docs/v1.8.1/QUALIFICATION_SUPPLEMENT_v1.8.1.md);
  the owner accepted 1.8.1 on 1 January 2027. Version 1.9.0 (survival, advanced counts, diagnostic accuracy) is in development on the branch `dev/v190` ([plan](docs/v1.9.0/PLAN_v1.9.0.md)); all three parts are written, compared with independent reference values and [reviewed](docs/v1.9.0/reviews_v1.9.0.md); a last review found a fault that is also in versions 1.5.0 to 1.8.1: after a pooled analysis of imputed data, the next ordinary analysis can silently use imputed data; an agreement analysis (kappa, several raters, Krippendorff) that is run again after a changed filter can silently use the earlier rows. Until 1.9.0, restart the program after a pooled analysis and before repeating an agreement analysis with other filters. It is corrected on the branch ([how to check older results](docs/v1.9.0/RELEASE_NOTES_v1.9.0.md)); the final build and its qualification are still to do. Nothing of it is released.
- Details: [release notes](docs/v1.8.1/RELEASE_NOTES_v1.8.1.md), [plan](docs/v1.8.1/PLAN_v1.8.1.md), [decisions](docs/v1.8.1/DECISIONS_v1.8.1.md).

**New in 1.8.0** (published December 2026). Meta-analysis, and corrections of the known limits of 1.7.1. Download it from the [release v1.8.0](https://github.com/rursteve2/statexplore/releases/tag/v1.8.0); the previous release is
[v1.7.1](https://github.com/rursteve2/statexplore/releases/tag/v1.7.1). Not yet done, because they need a person: the real Excel checklist, real Windows scaling and
Narrator, and timing. There was no offline round for 1.8.0. Every planned check and its result is in the [acceptance tracker](docs/v1.8.0/acceptance_tracker_v1.8.0.csv).

- **Meta-analysis:** combine the results of several studies that ask the same question. A new page leads through six steps, from the question to the result.
  It takes event counts, means and standard deviations, or published effects. It offers random effects, common effect and Mantel-Haenszel, with prediction
  interval, leave-one-out, subgroups, one moderator, and forest, funnel and bubble plots. You decide about zero cells and left-out studies; nothing is
  corrected or dropped silently. All five R code views, three explanation levels and an export for a publication are included.
- **CFA / SEM:** the five known limits of 1.7.1 are corrected, also the small rounding inconsistency for a predictor exactly 2,000 standard deviations from zero.
- **Screens and keyboard:** pages are laid out for scaled screens (125 % and 150 %); every control has a name for screen readers and a visible focus. Tested automatically,
  not yet by a person.
- **Stability:** memory is cleaned up only on the main window's thread; before, this could end the program while it was drawing or calculating.
- **Projects** with a meta-analysis use format 6, which older versions refuse to open. A backup of the older file is kept.
- Details: [release notes](docs/v1.8.0/RELEASE_NOTES_v1.8.0.md), [specification](docs/v1.8.0/SPEC_v1.8.0.md), [decisions](docs/v1.8.0/DECISIONS_v1.8.0.md). The evidence of 1.7.1 is
  reconciled in [this page](docs/v1.7.1/RECONCILIATION_2026-12-27.md).

**New in 1.7.1** (published December 2026). A corrective release of 1.7.0 after an independent review; it adds no analysis. The application
reports version **1.7.1** (window title `StatExplore 1.7.1`). Download it from the
[release v1.7.1](https://github.com/rursteve2/statexplore/releases/tag/v1.7.1); the previous release is
[v1.7.0](https://github.com/rursteve2/statexplore/releases/tag/v1.7.0). Three checks are not yet done: the real Excel checklist, the
matched timing comparison and the owner's own offline test. The test results are in the
[release notes](docs/v1.7.1/RELEASE_NOTES_v1.7.1.md), the state of every item in the
[defect register](docs/v1.7.1/defect_register_v1.7.1.csv).

- **Units of the variables (ML and MLR).** In 1.7.0, estimates, chi-square and standard errors of a CFA / SEM model could be
  wrong without a warning when a variable was on a large, very small or very different scale. 1.7.1 uses a method that
  scales with the units, inside a stated range, and checks every fit. A solution that fails the check is shown as not
  interpretable. The range and its limits are in the
  [release notes](docs/v1.7.1/RELEASE_NOTES_v1.7.1.md#qualified-range-of-units-ml-and-mlr).
- **Limits on parameters (ML and MLR).** In 1.7.0 a rule such as `l2 > 1.2` could be ignored. 1.7.1 estimates such models
  with an optimizer that respects the rule. A solution that lies on its limit is not interpretable.
- **Robust CFI / TLI of ordinal (WLSMV) models with several groups** were miscalculated in 1.7.0. 1.7.1 withholds them and
  says why; the scaled CFI / TLI stay.
- **Saved 1.7.0 results** that may be affected by one of these three points show a notice when they are opened. The saved
  record itself is not changed.
- **Data check.** An item without any answer in one group is named with its group. Numbers of extreme size no longer stop
  the data check or count as "singular".
- **Stop** works in every phase of a run: a cancelled run does not become the current result. An invariance analysis with a
  step that does not converge keeps its earlier steps.
- **Path diagrams.** Large models open at a readable size with zoom, fit and reset. Exports are not cut off, but very
  large diagrams need a poster-size page.
- **Numerical references.** More CFA / SEM routes are compared with independent calculations. Known differences that are
  still open are listed in the release notes as open deviations, together with the known limits.
- **Testing:** acceptance kit `SX-ACC-1.7.1-1` (551 checks = the 532 of 1.7.0 + 19 of case X171), testing adapter 0.12.1
  (contract unchanged), qualification runner F171.

**New in 1.7.0** (published December 2026; owner-run Excel and timing checks pending, the offline check deferred by
the owner). Confirmatory factor analysis and structural equation modelling on a new **CFA / SEM** page, plus internal
date / time corrections. The application reports version **1.7.0** (window title `StatExplore 1.7.0`). Download it
from the [release v1.7.0](https://github.com/rursteve2/statexplore/releases/tag/v1.7.0); the previous release is
[v1.6.3](https://github.com/rursteve2/statexplore/releases/tag/v1.6.3).

**Known issues in 1.7.0 (CFA / SEM page).** Some results can be wrong without a warning in the program:

1. **Variables on large, very small or very different scales (ML and MLR):** estimates, chi-square and standard errors can
   be wrong when an outcome or indicator has a standard deviation in the hundreds or more, or below about 0.01. Model
   comparisons can show a wrong difference and p value when the units differ clearly, even if each is moderate.
   *Workaround:* rescale those variables so that their standard deviations are near 1 (for example income in units of
   10,000), then refit.
2. **Limits on parameters (ML and MLR):** a rule such as `l2 > 1.2` can be ignored. *Workaround:* check that the estimate
   respects your limit; if it does not, do not use that result.
3. **Robust CFI / TLI for ordinal (WLSMV) models with two or more groups** are miscalculated. *Workaround:* report the
   scaled CFI / TLI instead.
4. **A factor predicted by a variable whose mean is about 200 standard deviations or more from 0** (for example a calendar
   year): estimates can be wrong although the fit is reported as converged. *Workaround:* center the predictor, then refit.

Recheck every saved 1.7.0 CFA / SEM result that matches one of these cases.

- **One model in three views:** a guided builder, an editable path diagram and validated model syntax (a documented
  allowlist; free-form R is never run) always show the same model. A refused edit keeps the previous model and says
  why; undo / redo and compare copies; any model or data change marks results as previous, and a previous result is
  never exported as current.
- **CFA:** one-factor, correlated-factor and second-order models; cross-loadings, residual covariances, fixed / free /
  equal parameters; ML and MLR with complete cases or full-information ML; WLSMV for ordered items (thresholds,
  delta / theta); admissibility checks before interpretation; fit indices with the standard / scaled / robust variant
  named; nested-model tests with the correct robust corrections; modification indices only as exploratory prompts.
- **Paths and latent SEM:** recursive models with observed and latent variables, mediation (parallel, serial; named
  indirect, direct and total effects, delta-method SE, optional seeded percentile bootstrap); no causal wording.
  Latent interactions (moderation) are not supported yet and are refused with an explanation.
- **Measurement quality and groups:** omega, AVE and HTMT with their definitions (no automated validity verdicts);
  multigroup models, measurement invariance for continuous and ordered items with auditable partial invariance, a
  latent-means gate and separate structural equality tests.
- **Results:** publication diagrams (SVG / PDF / PNG), a compact table and narrative, three explanation levels, the
  five R views (including an exact replay script and educational code), a publication export, and a synthetic worked
  example (invented nursing-attitude items, not a validated measure). Projects save and reopen the SEM state.
- **Corrections:** UTC offsets with invalid minute or hour fields (e.g. `+01:60`) are refused instead of silently
  shifted (AUD163-001); two fall-back clock times of one night stay two distinct instants (AUD163-002).
- **Engine:** bundled offline R packages lavaan 0.7-4 and semTools 0.5-10 (with pbivnorm and quadprog); every result
  records its options, seed, warnings and engine versions.
- **Known limitations:** no BCa bootstrap and no bootstrap for multigroup or ordered models; standardized indirect /
  total effects without SE; diagram positions are kept for the session only; labels of large diagrams need zoom; some
  routes are verified by exact R replay only (e.g. FIML multigroup invariance). Details:
  [release notes](docs/v1.7.0/RELEASE_NOTES_v1.7.0.md).
- **Testing:** acceptance kit `SX-ACC-1.7.0-1` (532 checks = the 509 of 1.6.3 + case S170), testing adapter 0.12.0,
  qualification runner F170.

**New in 1.6.3** (published December 2026; owner-run Excel, offline and timing checks still pending). A corrective
release of 1.6.2 after an independent post-release audit; no new features. The application reports version **1.6.3**
(window title `StatExplore 1.6.3`). Download it from the
[release v1.6.3](https://github.com/rursteve2/statexplore/releases/tag/v1.6.3); the previous release is
[v1.6.2](https://github.com/rursteve2/statexplore/releases/tag/v1.6.2).

- **Fixed dates only** (Date / time coding): clock-dependent text such as "now" or "today", time-only text, partial or
  locale-dependent dates ("01/02/2020", "2 Jan 2020") and such origins are refused with a reason
  (`d03.reshape.invalid_spec`); in 1.6.2 they were resolved against the computer clock, so the same data could give
  different times (AUD162-001). Real Excel dates and ISO text (`2020-01-02`, `2020-01-02 09:30`, with or without a UTC
  offset) are read as before; offsets are honoured.
- **Wide → long with Date / time coding** refuses numeric or mixed schedules that 1.6.2 accepted and later failed to
  replay (AUD162-002); the stored time column is read back under the coding before the result is returned. Two
  declared occasions at the same time, or two spellings of one time in long → wide, are refused instead of producing
  duplicate or empty cells.
- **AR(1) pre-flight note:** a date or duration time variable gets "spacing not assessed" instead of a gap in storage
  units.
- **Compatibility:** inputs that 1.6.2 handled correctly give identical results; no estimator, stored result, report,
  project format or R package changed.
- **Testing:** acceptance kit `SX-ACC-1.6.3-1` (509 checks = the 502 of 1.6.2 + case X163), testing adapter 0.11.3,
  qualification runner F163 (the 1.6.2 runner-module shadowing, FREEZE162-05, is fixed). Details:
  [release notes](docs/v1.6.3/RELEASE_NOTES_v1.6.3.md).

**New in 1.6.2** (published December 2026; owner-run offline and timing checks still pending). A corrective release of 1.6.1 after
an independent post-release audit; no new features. The application reports version **1.6.2** (window title
`StatExplore 1.6.2`). Download it from the
[release v1.6.2](https://github.com/rursteve2/statexplore/releases/tag/v1.6.2); the previous release is
[v1.6.1](https://github.com/rursteve2/statexplore/releases/tag/v1.6.1).

- **Dates as time values** (Mixed & Longitudinal Models > Inspect / long → wide): a date column under the default
  numeric (or occasion-index) time coding is refused with a reason (`d03.reshape.invalid_spec`, naming the column) that
  points to **Date / time** coding with units and an origin. In 1.6.1 a blank Excel date could count as a second visit
  with a huge gap (AUD161-001). Date / time coding is unchanged, except that time-zone aware dates need a time-zone
  aware origin and numbers or durations are refused there.
- **Wide → long with a declared time coding** now checks the declared times against that coding (invalid or irregular
  values are refused); a restructure without a coding keeps text labels as before.
- **Irregular gaps:** decimal times such as 0, 0.1, 0.2, 0.3 now count as equally spaced (G5-04).
- **Compatibility:** a complete date column under numeric coding, accepted by 1.6.1, is now refused (choose Date /
  time coding); no estimator, stored result, report, project format or R package changed.
- **Testing:** acceptance kit `SX-ACC-1.6.2-1` (502 checks = the 495 of 1.6.1 + case X162), testing adapter 0.11.2
  (contract unchanged), qualification runner F162. The offline firewall test and the matched performance comparison are
  run by the owner personally and stay pending until then. Details:
  [release notes](docs/v1.6.2/RELEASE_NOTES_v1.6.2.md).

**New in 1.6.1** (published December 2026; owner-run offline and timing checks still pending). A corrective release of 1.6.0 after
an independent post-release audit; no new features. The application reports version **1.6.1** (window title
`StatExplore 1.6.1`). Download it from the
[release v1.6.1](https://github.com/rursteve2/statexplore/releases/tag/v1.6.1); the previous release is
[v1.6.0](https://github.com/rursteve2/statexplore/releases/tag/v1.6.0).

- **Longitudinal inspector** (Mixed & Longitudinal Models > Inspect / long → wide): counts persons with a complete key
  (rows with a missing person or declared group key are reported, not counted), distinct observed visits and
  repeated-measures eligibility per outcome, and gaps between distinct valid times; a duplicate visit with conflicting
  values counts once and is reported; the old row-based figure stays, labelled "Row count, not visits"; a declared
  nesting (ids local to a group) now always defines the person key (AUD160-001, AUD160-002).
- **Time values:** infinite or non-numeric time values are refused with a reason (`d03.reshape.invalid_spec`, naming
  the column) instead of being used or turned into a missing occasion (AUD160-003); text visit labels imported from a
  file work with ordered-visit coding (the 1.6.0 "unhashable type" error is fixed) and a blank visit stays missing.
- **Compatibility:** no estimator, stored result, report, project format or R package changed; "missing visits" are now
  counted over rows with a complete key and a valid time; the inspector is somewhat slower on very large clean data.
- **Testing:** acceptance kit `SX-ACC-1.6.1-1` (495 checks = the 483 of 1.6.0 + case X161), testing adapter 0.11.1
  (contract unchanged), qualification runner F161. The offline firewall test and the matched performance comparison are
  run by the owner personally and stay pending until then. Details:
  [release notes](docs/v1.6.1/RELEASE_NOTES_v1.6.1.md).

**New in 1.6.0.** One consolidated feature release (the former 1.6 and 1.7 plans) on top of 1.5.1. The application
reports version **1.6.0** (window title `StatExplore 1.6.0`). Download it from the
[release v1.6.0](https://github.com/rursteve2/statexplore/releases/tag/v1.6.0).

- **Questionnaires and scales.** Score scales from items (reverse items, subscales, missing-item rules) as derived
  variables with a recorded lineage; reshape long / wide with an inspector; centring within and between groups.
- **Reliability.** Cronbach's alpha, KR-20, split-half and item statistics with intervals; McDonald's omega (total,
  hierarchical by Schmid–Leiman and exploratory bifactor) and ordinal reliability from polychoric correlations.
- **Rater agreement and measurement error.** Cohen's / weighted / Fleiss kappa, Gwet's AC, Krippendorff's alpha,
  Kendall's W, ICC forms, Bland–Altman (including repeated measures with MOVER limits), Lin's CCC, SEM and MDC.
- **PCA and exploratory factor analysis.** Correlation / polychoric matrices with KMO and Bartlett, extraction,
  orthogonal and oblique rotations, parallel analysis and other retention rules, factor scores and bootstrap stability.
- **Advanced mixed models.** A structured model builder: crossed and nested random effects, several random slopes,
  GLMMs (binomial, Poisson, negative binomial, Gamma, ordinal) with Laplace or adaptive quadrature (GLMMadaptive),
  offsets, predictions conditional or marginal, variance partitioning and influence diagnostics.
- **Longitudinal models.** Within- / between-person decomposition, growth curves (polynomial, piecewise, spline),
  residual covariance structures and their comparison.
- **Multilevel mediation and moderation** with level-specific indirect effects (Monte Carlo and cluster bootstrap
  intervals) and cross-level interactions.
- **Research design: simulation power** by refitting the planned model (LMM, GLMM, GEE) with seeds, adaptive
  stopping and Cancel, plus planning for reliability, factor and GLMM studies.
- **Multiple imputation, extended.** Two-level imputation, pooled mixed models, custom pooled contrasts, pooled
  reliability and factor summaries where they are valid; every other combination is refused with a reason.
- **Structured Model Discovery** (new workspace): AMD over grouped and longitudinal models with group- / time-aware
  cross-validation and training-only preprocessing.
- **Teaching Studio and "Your analysis in R"** for every new method (four levels, simulations, worked examples,
  exercises); seven result types that had no short R code in 1.5.x now have a verified one (multinomial mixed model,
  mixed-model and model comparisons, Compare approaches, count screening, exploratory and Teaching plots).
- **Reports.** Word / PDF / HTML exports use a new report profile that never shows p = 0 or rounds across your alpha;
  the 1.4 profile stays available as a warned legacy option. Stored results are never rewritten.
- **Known limitations and refusals** (details, identifiers and evidence in the
  [release notes](docs/v1.6.0/RELEASE_NOTES_v1.6.0.md)): random a / b paths in multilevel mediation
  (`m01.random_slopes.unverified`), GLMM predictive validation (`v02.validation.glmm.uncalibrated`), pooled alpha /
  ICC / variance components (`i05.pool.calibration_failed`), pooled factor-loading inference
  (`i06.efa.pooled_inference`) and survey-design imputation (`mi.route.r14.refused`) failed their predeclared
  calibration and are refused (owner decision OWN-160-09); pooling MMRM / GEE after imputation is refused with the
  LMM / GLMM alternative (OWN-160-17); two-level imputation of categorical variables with more than two categories is
  refused (OWN-160-11); KMO, Bartlett and EFA on a consented smoothed matrix stay refused, the smoothed matrix is a
  sensitivity display only (OWN-160-19); four known estimator properties are disclosed with their results
  ([KNOWN_ESTIMATOR_PROPERTIES.md](docs/v1.6.0/KNOWN_ESTIMATOR_PROPERTIES.md), OWN-160-18).
- **Testing:** acceptance kit `SX-ACC-1.6.0-1`, testing adapter 0.11.0, Permanent Fixtures v0.18.0 (campaigns
  PF105–PF130). The qualification of the release bytes is recorded in the release notes. **Not run before the
  release:** the offline (firewall-block) qualification and the matched performance comparison were deferred by the
  owner to post-release manual testing (OWN-160-23); they are recorded as DEFERRED, not passed, and
  [OWNER_ATTENDED_STEPS.md](docs/v1.6.0/OWNER_ATTENDED_STEPS.md) is the post-release procedure.

**New in 1.5.1.** A corrective release of 1.5.0 after an independent post-release audit; no new features. The
application reports version **1.5.1** (window title `StatExplore 1.5.1`). Download it from the
[release v1.5.1](https://github.com/rursteve2/statexplore/releases/tag/v1.5.1).

- **Missing data and multiple imputation.** Little's MCAR test no longer depends on the origin or units of the data
  (large offsets gave inaccurate or refused results) and refuses constant or degenerate data with a reason. Text
  categories such as "01" and "1" are kept distinct throughout. Pooled one-sided t-tests use the selected alternative
  (p value and one-sided bound); t-tests with an imputed group variable and Tukey post-hoc tests on imputed data are
  refused with a reason; the pooled equivalence / noninferiority test is shown in the standard result tables;
  non-estimable imputations give a typed result instead of an error; back-transformed and predicted values handle the
  numeric limits correctly; sensitivity comparisons require the complete analysis specification. Pooled p values stay
  exact for extreme statistics (no error, NaN or wrong logarithm); interval labels state the exact level (97.5%, not
  98%); margin tests show p on the correct side of alpha; a pooled one-sided result stored by 1.5.0 is shown with a
  notice that its stored p value and interval are two-sided; a missing-value code of the wrong type is reported.
- **Imputation sets.** Data with columns named `row_id`, `.imp` or `.id` can be imputed, stored and exported without
  losing values (export metadata columns get collision-free names); a damaged stored set is shown as unavailable with
  its reason, and damaged archives are refused cleanly.
- **Teaching and research design.** SIM11 states the interval level that matches the chosen alpha; the missing-data
  simulation notes are conditional on the setting; recruitment, cluster and allocation counts are exact at
  whole-number boundaries and the educational design code recruits every arm; p values are never written as
  "p = < ..."; several lesson and exercise corrections. Educational MI code without a binding to the app's own
  imputations is labelled as a different method, never as exact.
- **Compatibility.** Imputation sets saved by 1.5.1 use archive schema 2 and cannot be replayed by 1.5.0 (it refuses
  them with a reason and keeps their bytes); some recruitment, cluster and allocation numbers change at exact
  whole-number boundaries; D1 joint tests outside the Reiter formula's domain are refused.
- [Release notes of 1.5.1](docs/v1.5.1/RELEASE_NOTES_v1.5.1.md) (changes per finding, disclosures, known limitations,
  decisions and the qualification); registers, workstream notes, superseded-test and historical test-binding records
  in `docs/v1.5.1/`. Acceptance kit contract `SX-ACC-1.5.1-1` (408 checks).

**Current version: 1.8.1** (December 2026), for Windows x64, distributed as a
portable ZIP (no installer). 1.8.1 corrects 1.8.0 as listed under **New in 1.8.1** above
([release notes](docs/v1.8.1/RELEASE_NOTES_v1.8.1.md)); 1.8.0 adds meta-analysis to 1.7.1 as listed under **New in 1.8.0** above
([release notes](docs/v1.8.0/RELEASE_NOTES_v1.8.0.md)); 1.7.1 corrects 1.7.0 as listed under **New in 1.7.1**
([release notes](docs/v1.7.1/RELEASE_NOTES_v1.7.1.md)); 1.7.0 added CFA / SEM to 1.6.3 as listed under **New in 1.7.0**
([release notes](docs/v1.7.0/RELEASE_NOTES_v1.7.0.md)); the 1.6.3 corrections
([release notes](docs/v1.6.3/RELEASE_NOTES_v1.6.3.md)) and every earlier release below are included.

- [Release notes of 1.5.0](docs/v1.5.0/RELEASE_NOTES_v1.5.0.md): new features, compatibility, known limitations and
  refusals, decisions and the qualification.
- [Registers, workstream notes and the manual acceptance plan](docs/v1.5.0/)
  ([manual_acceptance_v1.5.0.md](docs/v1.5.0/manual_acceptance_v1.5.0.md)).

The program reports version **1.8.1** (window title `StatExplore 1.8.1`); its build metadata carries no candidate label
(`_build.json`: `"candidate": null`). The `README.md` inside the 1.8.1 download was written before the publication and does not call 1.8.1
a published version yet.
Since 1.5, StatExplore is distributed **portable-only**; the installer is not published.
Upgrade, return to the previous version and removal are tested by script for the portable program. Display scaling and accessibility are tested automatically only; the check by a
person, the installer (not published) and a clean computer are open.

**New in 1.5.0.** One consolidated feature release: missing data and multiple imputation, Teaching Studio 2.0,
practical R code you can run in RStudio, adaptive number display and the corrections carried over from 1.4.0.

- **Missing Data & Imputation** (new section). Look at what is missing (per variable, per row, patterns, a missingness
  map, observed-vs-missing comparisons) and run Little's MCAR test where it is valid. Build an imputation plan from a
  recommendation (predictive mean matching, logistic, multinomial and ordinal imputation, passive variables,
  structural "not applicable" cells, an adaptive number of imputations) that you can adjust and must confirm before
  anything runs. Imputation sets are stored separately from your data (compressed, checksummed, with size limits); the
  original data never change. Pooled analyses use Rubin's rules (with the individual estimates and the
  between-imputation variability on view) for t-tests, linear, logistic, Poisson and other models listed in the
  release notes; sensitivity analyses compare complete cases, an alternative plan and delta-adjusted "missing not at
  random" scenarios with a tipping table. Combinations that cannot be pooled validly (for example multilevel or survey
  imputation, or model discovery on imputed data) are refused with a reason and an identifier.
- **Teaching Studio 2.0** (new section; the earlier Teaching Studio stays). A lesson for every supported method at four
  levels (beginner, intermediate, advanced, mathematical), worked examples on synthetic nursing, clinical and general
  datasets, seeded interactive simulations, optional exercises, a glossary and reporting examples in APA 7, clinical
  and general style. Every result has a **Learn about this…** button that opens the lesson for that exact result.
- **Your analysis in R.** The **View Code** window opens on a short, runnable R script for your analysis (setup, fit,
  results, diagnostics, plots) with brief explanations; a general template and the full reproducibility code are in
  the other tabs. You copy or save the code and run it in R / RStudio; StatExplore never runs it. The data file is
  exported only when you agree.
- **Adaptive number display.** Numbers show enough digits to tell close values and interval ends apart, a p value is
  never shown as 0, and you can view and copy the exact values (View ▸ Exact values). Settings ▸ Display precision
  changes the style; stored results and exports stay exactly as before unless you opt in.
- **Carried corrections.** Spline, polynomial, interaction and reference-level coefficients are described correctly in
  typed results (older saved results get a notice, never a rewrite); unavailable buttons say why next to the control,
  with an identifier; a Studio drawing that cannot be made says so instead of waiting; the acceptance kit drives native
  Windows file dialogs from a separate process.
- **Compatibility.** Projects without imputation sets are saved in the 1.4 format; a project that holds imputation sets
  is saved as format 3, which 1.4 refuses to open rather than silently dropping the sets. Projects of 1.4 and earlier
  open unchanged.
- **Testing:** acceptance kit `SX-ACC-1.5.0-1` (396 checks = the 345 of 1.4.0 unchanged + 51 new), testing adapter
  0.10.0, Permanent Fixtures v0.17.0.
- **Qualification of these exact bytes (build `241076d`):** full source suite 6,159 tests, 0 failed; acceptance kit
  396 / 396 on the real display; configured ATA 421 / 421; Q1 and Q2 GO (fresh-context AI review; developer-side, not an
  independent certification). Not claimed: matched performance and the disconnected (firewall-block) run were deferred
  by the owner (OWN-150-09, OWN-150-12); the pmm imputation limitation found by the 500-replicate study is disclosed in
  the release notes (V150-PF17-01).

**New in 1.4.0 final corrections.** Corrects the four findings of the beta.3 HOLD; it adds no new features.

- **No stale Teaching interpretation.** A Johnson–Neyman interval of an earlier analysis no longer appears in a later
  Teaching report: every analysis runs in its own R environment (B3-MAN-01). Older saved results that carry such a
  sentence are marked when shown; they are never rewritten.
- **Spline models are not called interactions.** The interpretation reads the model's terms, so an additive natural
  spline is no longer described as an interaction, and spline basis coefficients are not described as effects per unit
  of the predictor (B3-MAN-02). The numbers are unchanged.
- **Visible prediction refusal.** When the Visualization Studio cannot offer a prediction grid (for example more than
  20,000 analysed rows), it now says why, with its identifier such as `PRED-NO-ROWS` (B3-MAN-03). Limits unchanged.
- **Validation replay passes.** Exported bootstrap validations keep the internal coefficient name and a separate
  readable label, so the exported reproduction script passes when run directly with `Rscript` or with `source()`
  (B3-MAN-04). Validation tables no longer show internal names such as `v0031`.
- **Notes on older saved results.** Results saved by 1.4.0-beta.3 or earlier whose interpretation wrongly mentions
  interactions, or calls spline coefficients per-unit effects, now show a correction notice next to it. Older
  validation runs that show internal names such as `v0033` get a legend (`v003 = g`; `v0033` is `g` followed by a level) from the names recorded
  with that run. The saved results themselves are never changed (owner decision F140-OD-02).
- **Smaller corrections:** no false "outside the observed range" note on the default prediction grid; very large
  ratios in the interpretation use the table's scientific notation; the chi-square interpretation names the largest
  adjusted residual and gives Cramér's V without a size label.
- **Testing:** acceptance kit `SX-ACC-1.4.0-1` (345 checks, new case F1). The results of the final qualification
  (two independent rounds, performance, offline and audit) are in the release notes.

**New in 1.4.0-beta.3** (pre-release, put on HOLD and corrected by the 1.4.0 final corrections above;
[release notes](docs/v1.4.0-beta.3/RELEASE_NOTES_v1.4.0-beta.3.md), [registers](docs/v1.4.0-beta.3/)). It added no new
features.

- **Multinomial regression is at the maximum likelihood.** Every multinomial fit (Analysis Builder, Model Comparison,
  Discovery, validation, reproduction scripts) is now polished to the maximum-likelihood estimate to within 1e-6
  standard errors, or it is flagged `multinom.fit.not_at_mle` and never shown as converged. Predictors on very different
  scales no longer give wrong "converged" estimates (B2-STAT-D03). Multinomial Discovery searches of earlier versions
  are kept as history and replay under their original rule.
- **Chi-square tables show adjusted standardized residuals.** A new table "Adjusted standardized residuals (Pearson)"
  follows the existing four. It is labelled as distinct from the ordinary Pearson residuals, which are not shown, and is
  checked against R's `chisq.test()$stdres` (C23). Typed records are now schema 0.11; older records read as "not
  recorded".
- **Fit budget inside a bootstrap draw.** A validation whose fit budget runs out during a bootstrap draw is now PARTIAL
  with exact counters and replay checks, not FAILED (B2-VAL-O01).
- **View Code window.** It no longer saves the previous project's script or data after another project was opened
  while it was open (B3-ISO-01). The four context fixes of beta.2 that were checked only by code review now have
  deterministic tests.
- **Evidence:** per-parent subtest accounting in the configured ATA suite (historical non-verbose counts recorded as
  unverifiable, P4); sanitized beta.2 JUnit published; the reviewer's original AUD23-03 probe kept unmodified with a
  runner that reproduces its beta.2 rerun (11/11 PASS on the beta.2 source, 11/11 PASS on the final beta.3 source).
- **Testing:** acceptance kit `SX-ACC-1.4.0b3-1` (330 checks, new case B3); testing adapter 0.9.0 unchanged. At the
  build commit: source suite 3,842 passed / 241 declared skips / 0 failed; frozen kit 330/330 PASS; configured ATA
  qualification run 395/395 with subtests reconciled. The idle-machine performance run is still open (the developer
  run was on a loaded machine; see the release notes, open decision 6).

**New in 1.4.0-beta.2.** This is the consolidated corrective candidate after the beta.1 HOLD; it adds no new features.

- **No silent use of the wrong project.** A dialog answered after another project was opened, or after the data
  changed, no longer acts on the new state. Instead it says that nothing was done. This covers:
  - Compare approaches;
  - Large search and New search from this one;
  - the validation export;
  - R Console import;
  - Discovery candidate actions;
  - filters and derived variables;
  - measurement levels;
  - reshape;
  - Save As and Open.

  The corrected findings are BETA1-AUD-01, -02, -03 and the systemic audit.
- **No lost edits during an import.** If you change the project while an import is still running, the program asks
  again when the import finishes ("Import finished — unsaved changes": Save / Discard / Cancel). Only the newest
  import opens (BETA1-AUD-04).
- **Outcome coding is not carried between projects.** An event or reference category chosen in one project is no
  longer carried into another project (BETA1-AUD-06).
- **Multinomial validation states what it cannot estimate.** Category-specific bootstrap coefficient summaries are
  shown as **UNAVAILABLE**, never as empty tables, zeros or a replay "pass" (BETA1-AUD-05).
- **Statistical corrections:**
  - a 2 × 2 Fisher test with the Monte Carlo option is labelled exact;
  - mediation reports failed bootstrap draws;
  - survey designs with a finite population correction or a categorical-coded weight now run, and an invalid FPC is
    refused.
- **Other corrections:** the stale-temp cleaning no longer stops at the first file it cannot remove, and the capability
  registry metadata is corrected.
- **Testing:** acceptance kit `SX-ACC-1.4.0b2-1` (307 checks), with case B2 replaying the race findings
  deterministically inside the program, and testing adapter 0.9.0.

**Download (1.8.1):** the [release v1.8.1](https://github.com/rursteve2/statexplore/releases/tag/v1.8.1):
`StatExplore-1.8.1-portable.zip`
(unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source `statexplore-1.8.1-source.zip`, the
acceptance kit `StatExplore-1.8.1-Acceptance-Kit.zip`, the ATA pilot kit `StatExplore-1.8.1-ATA-Pilot-Kit.zip`, the
qualification runner `StatExplore-1.8.1-Qualification-Runner.zip`, the evidence bundle `StatExplore-1.8.1-Evidence.zip`
and the public Permanent Fixtures archives
`StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip` / `StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip`.

**Download (1.8.0):** the [release v1.8.0](https://github.com/rursteve2/statexplore/releases/tag/v1.8.0):
`StatExplore-1.8.0-portable.zip`
(unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source `statexplore-1.8.0-source.zip`, the
acceptance kit `StatExplore-1.8.0-Acceptance-Kit.zip`, the ATA pilot kit `StatExplore-1.8.0-ATA-Pilot-Kit.zip`, the
qualification runner `StatExplore-1.8.0-Qualification-Runner.zip`, the evidence bundle `StatExplore-1.8.0-Evidence.zip`
and the public Permanent Fixtures archives
`StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip` / `StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip`.

**Download (1.7.1):** the [release v1.7.1](https://github.com/rursteve2/statexplore/releases/tag/v1.7.1):
`StatExplore-1.7.1-portable.zip`
(unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source `statexplore-1.7.1-source.zip`, the
acceptance kit `StatExplore-1.7.1-Acceptance-Kit.zip`, the ATA pilot kit `StatExplore-1.7.1-ATA-Pilot-Kit.zip`, the
qualification runner `StatExplore-1.7.1-Qualification-Runner.zip`, the evidence bundle `StatExplore-1.7.1-Evidence.zip`
and the public Permanent Fixtures archives
`StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip` / `StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip`.

**Download (1.7.0):** the [release v1.7.0](https://github.com/rursteve2/statexplore/releases/tag/v1.7.0):
`StatExplore-1.7.0-portable.zip`
(unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source `statexplore-1.7.0-source.zip`, the
acceptance kit `StatExplore-1.7.0-Acceptance-Kit.zip`, the ATA pilot kit `StatExplore-1.7.0-ATA-Pilot-Kit.zip`, the
qualification runner `StatExplore-1.7.0-Qualification-Runner.zip`, the evidence bundle `StatExplore-1.7.0-Evidence.zip`
and the public Permanent Fixtures archives
`StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip` / `StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip`.

**Download (1.6.3):** the [release v1.6.3](https://github.com/rursteve2/statexplore/releases/tag/v1.6.3):
`StatExplore-1.6.3-portable.zip` (unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source
`statexplore-1.6.3-source.zip`, the acceptance kit `StatExplore-1.6.3-Acceptance-Kit.zip`, the ATA pilot kit
`StatExplore-1.6.3-ATA-Pilot-Kit.zip`, the qualification runner `StatExplore-1.6.3-Qualification-Runner.zip`, the
evidence bundle `StatExplore-1.6.3-Evidence.zip` and the public Permanent Fixtures archives
`StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip` / `StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip`.

**Download (1.6.2):** the [release v1.6.2](https://github.com/rursteve2/statexplore/releases/tag/v1.6.2):
`StatExplore-1.6.2-portable.zip` (unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source
`statexplore-1.6.2-source.zip`, the acceptance kit `StatExplore-1.6.2-Acceptance-Kit.zip`, the ATA pilot kit
`StatExplore-1.6.2-ATA-Pilot-Kit.zip`, the qualification runner `StatExplore-1.6.2-Qualification-Runner.zip`, the
evidence bundle `StatExplore-1.6.2-Evidence.zip` and the public Permanent Fixtures archives
`StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip` / `StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip`.

**Download (1.6.1):** the [release v1.6.1](https://github.com/rursteve2/statexplore/releases/tag/v1.6.1):
`StatExplore-1.6.1-portable.zip` (unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source
`statexplore-1.6.1-source.zip`, the acceptance kit `StatExplore-1.6.1-Acceptance-Kit.zip`, the ATA pilot kit
`StatExplore-1.6.1-ATA-Pilot-Kit.zip`, the qualification runner `StatExplore-1.6.1-Qualification-Runner.zip`, the
evidence bundle `StatExplore-1.6.1-Evidence.zip` and the public Permanent Fixtures archives
`StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip` / `StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip`.

**Download (1.6.0):** the [release v1.6.0](https://github.com/rursteve2/statexplore/releases/tag/v1.6.0):
`StatExplore-1.6.0-portable.zip` (unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source
`statexplore-1.6.0-source.zip`, the acceptance kit `StatExplore-1.6.0-Acceptance-Kit.zip`, the ATA pilot kit
`StatExplore-1.6.0-ATA-Pilot-Kit.zip`, the qualification runner `StatExplore-1.6.0-Qualification-Runner.zip`, the
qualification evidence `StatExplore-1.6.0-Evidence.zip`, the sanitized fixture library
`StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip` and the cleaned derivatives of earlier evidence archives
(OWN-160-13). The previous release is [v1.5.1](https://github.com/rursteve2/statexplore/releases/tag/v1.5.1).

**Download (1.5.1):** the [release v1.5.1](https://github.com/rursteve2/statexplore/releases/tag/v1.5.1):
`StatExplore-1.5.1-portable.zip` (unzip it and run `StatExplore\StatExplore.exe`), with `SHA256SUMS.txt`, the source
`statexplore-1.5.1-source.zip`, the acceptance kit `StatExplore-1.5.1-Acceptance-Kit.zip`, the ATA pilot kit
`StatExplore-1.5.1-ATA-Pilot-Kit.zip`, the qualification runner `StatExplore-1.5.1-Qualification-Runner.zip`, the
qualification evidence `StatExplore-1.5.1-Evidence.zip` and the corrected 1.5.0 evidence
`StatExplore-1.5.0-Evidence.public-2.zip`. The previous release is
[v1.5.0](https://github.com/rursteve2/statexplore/releases/tag/v1.5.0); earlier releases (1.4.0 and before) stay on the
[Releases page](https://github.com/rursteve2/statexplore/releases).

The installer is kept privately and is not published (owner decision 45A-07).

Previous pre-release: **1.4.0-beta.2** ([release notes](docs/RELEASE_NOTES_v1.4.0-beta.2.md) ·
[registers](docs/v1.4.0-beta.2/)). It was not accepted: it was put on HOLD and corrected by beta.3.

Earlier pre-release: **1.4.0-beta.1** ([release notes](docs/RELEASE_NOTES_v1.4.0-beta.1.md) ·
[registers](docs/v1.4.0-beta.1/)). It was not accepted: it was put on HOLD and corrected by beta.2.

*Beta.1 added:* pages no longer show or reuse another project's output — after opening, creating or
replacing a project, the Teaching Studio and every analysis, comparison, discovery, validation, reporting and console
page clear their results and disable their actions, and a computation that finishes after the switch is discarded
instead of being shown or **saved into the new project** (EXT-A7-03); the Teaching Studio refuses invalid held values,
confidence levels, modes, levels and axes before computing (EXT-A7-01); the Example Finder no longer lists neutral or
negated diagnostics as problems (EXT-A7-02); a binary model's event category is kept when it is shown in the Teaching
Studio. **Prediction grids** gain standardized targets, contrasts and slopes for splines, mixed models (random effects
at zero, labelled z intervals), MMRM, GEE, survey regression and ordinal / multinomial / CLMM / mblogit class
probabilities (D-10). AMD validation of GLMM, CLMM, mmrm and survey designs is **deferred from v1.4** with a stated
reason (owner decision 42A-02). Exported reproduction scripts run directly with `Rscript` in seconds instead of ~30
minutes for large bundles (A7-P01). Testing adapter 0.8.0 and acceptance kit `SX-ACC-1.4.0b1-1` (276 checks).
Download: [1.4.0-beta.1 pre-release](https://github.com/rursteve2/statexplore/releases/tag/v1.4.0-beta.1) (portable
zip, installer, acceptance kit, ATA pilot kit, developer evidence, source zip, SHA256SUMS).

*Beta.1 qualification status (2026-12-09):* the independent reviewer reports two favorable Windows qualification rounds (Q1,
Q2) on the unchanged beta.1 candidate; installer, upgrade, rollback, uninstall, display-scaling and accessibility
qualification are deferred to v1.8, so a stable 1.4 would be distributed **portable-only**. The final evidence
reconciliation (full-suite JUnit of the build commit, requirements crosswalks, an independent internal audit of the
candidate with its open findings) is in [docs/v1.4.0-beta.1/final_evidence/](docs/v1.4.0-beta.1/final_evidence/BETA1_FINAL_EVIDENCE_RECONCILIATION.md).
The owner then kept beta.1 on HOLD and authorized the consolidated beta.2 correction cycle.

Previous pre-release: **1.4.0-alpha.7** — [release notes](docs/RELEASE_NOTES_v1.4.0-alpha.7.md) ·
[registers](docs/v1.4.0-alpha.7/) (not accepted, see the beta.1 correction).

Previous pre-release: **1.4.0-alpha.6** — [release notes](docs/RELEASE_NOTES_v1.4.0-alpha.6.md) ·
[registers](docs/v1.4.0-alpha.6/) (not accepted, see the alpha.7 correction).

Previous pre-release: **1.4.0-alpha.5** — [release notes](docs/RELEASE_NOTES_v1.4.0-alpha.5.md) ·
[registers](docs/v1.4.0-alpha.5/) (not accepted, see the alpha.6 correction).

Previous pre-release: **1.4.0-alpha.4** — [release notes](docs/RELEASE_NOTES_v1.4.0-alpha.4.md) ·
[registers](docs/v1.4.0-alpha.4/) (Milestones C + D; not accepted, see the alpha.5 correction).

Previous pre-release: **1.4.0-alpha.3** — [release notes](docs/RELEASE_NOTES_v1.4.0-alpha.3.md) ·
[evidence](docs/v1.4.0-alpha.3/) · [alpha.3 ledger](docs/w1/ALPHA3_LEDGER.md).

1.4.0-alpha.3 adds the W1 statistical methods and workflow features (Milestones A and B). The owner formally accepted W0
and adapter 0.3.3 on 2026-11-30 and authorized W1 ([acceptance and authorization](docs/w1/W0_ACCEPTANCE_AND_W1_AUTHORIZATION.md)).
It contains the three mandatory alpha.2 corrections (W0-D12 one-column data with missing values, W0-D13 non-finite or
non-numeric test options, W0-D14 Cohen's d / Hedges' g intervals at very large effects) and the corrections of 21
independent audit rounds. New analyses (Regression): Poisson, negative binomial (NB2), quasi-Poisson and Gamma regression with a log link, optional exposure offset for counts, rate / mean ratios and model-appropriate tests; linear regression with robust (HC0–HC5, HC3 recommended) standard errors; bootstrap confidence intervals (percentile, basic, BCa) for a mean, a paired mean difference and a difference of two means; a **Research Design** workspace (no data needed) for power, required sample size (with attrition and clusters), minimum detectable effect and power curves, with reproducible R code; safer saving (each save is checked before it replaces the file, the last 5 versions are kept in a backups folder, and unsaved work is autosaved to a recovery copy every 5 minutes — File > Recover Unsaved Work; both settable in Settings); one-way ANOVA now reports eta² and omega², Welch ANOVA has pairwise Welch comparisons (Holm by default), and repeated-measures ANOVA shows uncorrected, Greenhouse-Geisser and Huynh-Feldt results side by side; code views highlight R syntax and can be saved as .R files; each result states how its sample arose (rows imported, then each filter and each variable's missing values, counted once); hierarchical regression adds partial R²; new tests for proportions (one / two proportions, exact binomial, goodness of fit, McNemar, Cochran's Q), rank methods (sign, Wilcoxon signed-rank, Mann–Whitney, Kruskal–Wallis, Friedman, Kolmogorov–Smirnov, Dunn, pairwise Wilcoxon) and equivalence (TOST) / noninferiority with raw-unit margins; a search box in the Analysis Builder finds analyses by name or topic (including η², ω² and χ² spellings); Kendall's tau-b correlation. Also: typed result records for every analysis, an effect-size library with confidence intervals where they are computable, an assumption assessment for each result, comparisons of modelling approaches (for example mixed model vs GEE on the same data), teaching levels and key facts in reports, integrated plots whose drawn coordinates and intervals are checked against the stored fit (an interval is not drawn when the design is too ill-conditioned for it to be accurate — centre or rescale a predictor on a large offset such as calendar years), favourites, recent analyses and drafts in the Analysis Builder, and spreadsheet-safe CSV / clipboard exports. The application testing adapter now covers the new methods (contract 1.4.3: 24 cases, 717 new checks, all passing), and the defects it found are fixed: count regression with an exposure offset no longer fails, emmeans messages are shown in table notes, and a result whose typed record cannot be built is marked as a program defect instead of silently missing. Audits: [docs/w1](docs/w1/).

The acceptance kit has a new case A3 (Poisson GLM and robust SE against independent R, Research Design, saving with
injected faults, backups, autosave recovery, a 100k-row project and cancelling a running R analysis: 185 checks in
all), and the adapter's owner kit now runs all 24 cases against the Alpha.3 portable program itself (adapter 0.4.5).
Qualification of build `8a31a62` (after the final independent audit ALPHA3-AUD22, no P0–P2; its six minor findings
corrected): full test suite 1981 passed, 241 declared skips, 0 failed; frozen self-test OK; adapter 24 / 24 cases on the
portable program with the real display (independent review consistent; adapter suite 273 / 273); acceptance kit
185 / 185; provenance PASS; no orphaned processes under forced termination; the build refuses any file carrying the
builder's identity. A corrective re-audit (ALPHA3-AUD23) of those corrections found no P0–P2 either. Download: [1.4.0-alpha.3 pre-release](https://github.com/rursteve2/statexplore/releases/tag/v1.4.0-alpha.3). Open owner decisions and remaining
limitations: [W1 stop report](docs/v1.4.0-alpha.3/W1_STOP_REPORT.md). Clean-machine installation is not claimed.

**Previous version: 1.4.0-alpha.2** (November 2026, Milestone 0 corrective checkpoint, accepted by the owner on
2026-11-29) — [release page](https://github.com/rursteve2/statexplore/releases/tag/v1.4.0-alpha.2) ·
[release notes](docs/RELEASE_NOTES_v1.4.0-alpha.2.md). 1.4.0-alpha.2 closes the last finding of the independent alpha.1 acceptance: imported values can no longer be
changed through an older pandas view (pandas 2.x without copy-on-write) while keeping their identity. It also adds a
build manifest and a tool that checks a source archive against the portable build. Together with 1.4.0-alpha.1 it:

- identifies the analysed data view by what was actually realized (filter / holdout masks, derived values, coding),
  never by a cache of the nominal settings, and refuses in-place edits of imported values;
- reuses R's prepared data only when the realized view is proven identical, and binds every result's provenance to it;
- makes validation reproduction scripts check the exact recorded participant and cluster identifiers, not just their
  grouping;
- makes the acceptance kit fail closed: a predeclared list of 173 checks, fixtures verified before anything runs, and
  no fallback to another executable.

Earlier highlights are listed below and in the release notes.

**W0 closure kit (not a new version): 1.4.0-alpha.2 QA-ATA5** —
[pre-release page](https://github.com/rursteve2/statexplore/releases/tag/v1.4.0-alpha.2-qa.ata.5) ·
[release notes](docs/RELEASE_NOTES_v1.4.0-alpha.2-qa.ata.5.md) · [W0 closure report](docs/w0/W0_REPORT.md) ·
[W1 snapshot](docs/w1/W1_SNAPSHOT_qa.ata.5.md).

This is the consolidated W0 delivery (owner directive SX-REV4-W0W1-02). Only the test controller changes (adapter
0.3.3); the program does not, so keep using the QA-ATA3 program below (no new download):

- the independent review no longer accepts a missing or empty ("null") worker record as a pass; every process
  record is checked and invalid evidence is reported as such (AUD-ATA4-01);
- four rounds of independent audits found 12 further edge cases, all fixed; the final audit found nothing open;
- the launcher now ends with a plain "PILOT OUTCOME" line.

W0 was accepted by the owner within its verified scope on 2026-11-30. The three older alpha.2 problems that W1 work
found (one-column data with missing values, non-finite test options, very large effect-size intervals) were
transferred to Alpha.3 as mandatory corrections (W0-D12..D14).

Superseded W0 kit: [QA-ATA4](https://github.com/rursteve2/statexplore/releases/tag/v1.4.0-alpha.2-qa.ata.4)
([report](docs/w0/W0_REPORT_qa.ata.4.md)).

**Separate QA build (not a new version): 1.4.0-alpha.2 QA-ATA3 (W0, after the owner's decisions)** —
[pre-release page](https://github.com/rursteve2/statexplore/releases/tag/v1.4.0-alpha.2-qa.ata.3) ·
[release notes](docs/RELEASE_NOTES_v1.4.0-alpha.2-qa.ata.3.md) · [report](docs/w0/W0_REPORT_qa.ata.3.md).

This is the internal test build of work package W0 (Application Testing Adapter v0.3.1 in
[`qa/ata_adapter`](qa/ata_adapter)). It contains the accepted alpha.2 program, two opt-in test entry points
(`--ata-pilot`, `--ata-gui`) and the owner's decisions of 2026-11-30:

- the paired effect-size interval is the exact noncentral-t interval;
- the survey design effect is relative to SRS with replacement;
- the GEE case is scored on the original PF034C reference.

It also has the corrective fixes W0-D02 to W0-D07 for problems the adapter and the audits found in alpha.2:

- GEE coefficient p-values were shown as 0;
- log10 p and very small p were displayed wrongly or left blank;
- GEE specifications recorded a random part that GEE does not have;
- the GEE time-form comparison was never computed;
- JKn / Fay replicate survey designs always failed.

All eight statistical pilot cases pass 634 frozen contract checks (two independent reference calculations) and the
real program pages. The acceptance kit passes 173 / 173.

This build is not a replacement for the accepted alpha.2 download, and accepting the fixes is the owner's decision.
Its pilot kit is superseded by the QA-ATA5 kit above; the program itself is unchanged. The earlier QA builds are superseded:
[QA-ATA2](https://github.com/rursteve2/statexplore/releases/tag/v1.4.0-alpha.2-qa.ata.2)
([report](docs/w0/W0_REPORT_qa.ata.2.md)) and
[QA-ATA](https://github.com/rursteve2/statexplore/releases/tag/v1.4.0-alpha.2-qa.ata.1)
([report](docs/ata-pilot-v0.2.1/ATA_PILOT_REPORT.md)).

**New in 1.1:** a *Measurement Review* that flags variables whose declared level looks wrong (for
example ordered answer scales stored as "nominal"), a per-analysis **"treat as continuous"** option,
frequency tables, cross-tabulations and categorical plots, odds / risk ratios and risk differences,
ordinal and multinomial outcomes in Discovery and regression, binary / ordinal / multinomial mixed
models and GEE, a longitudinal data check before fitting, survey-weighted analysis, an **R Console**
for your own R code, and an offline **R Package Manager**.

**New in 1.2:** Discovery searches **every combination of interactions** (main effects only, one
interaction, several interactions at once, full factorial models) within six distinct predictors per
model, and reports each tested hypothesis separately (interaction terms, joint interaction tests,
main effects, whole-model tests, each with its own multiple-testing family). Results tables sort
numbers correctly, **highlight** findings with adjusted p < .05 by default (or a stricter rule that also
requires the confidence interval of the same coefficient to exclude its null value), and stay fast with
hundreds of thousands of rows. **Longitudinal discovery** is set up explicitly (participant ID + time)
with random slopes, AR(1) / continuous-time AR(1), marginal (mmrm) models, binary and ordinal mixed
models and GEE, plus a separate comparison of covariance structures. The **treatment panel** now lists
the outcome and every selected predictor with its status, and manual models have adjustable complexity
limits.

> **Important:** StatExplore is built for *exploration and teaching*, not for publishing or making
> decisions. Searching many models will always turn up some "significant" results by chance. The
> program is designed to show you that, so treat its discoveries as ideas to test, not as proof.

---

## Contents
1. [What you need](#1-what-you-need)
2. [Installing and starting StatExplore](#2-installing-and-starting-statexplore)
3. [A first session, step by step](#3-a-first-session-step-by-step)
4. [The sections of the program](#4-the-sections-of-the-program)
5. [How to read the results](#5-how-to-read-the-results)
6. [Five things to always keep in mind](#6-five-things-to-always-keep-in-mind)
7. [Saving, exporting and sharing](#7-saving-exporting-and-sharing)
8. [Troubleshooting and FAQ](#8-troubleshooting-and-faq)
9. [Glossary](#9-glossary)
10. [What is not finished yet](#10-what-is-not-finished-yet)
11. [For developers](#11-for-developers)

---

## 1. What you need

- A Windows 10 or Windows 11 computer.
- About 1 GB of free disk space.
- Your data in one of these formats:
  - **Excel** (`.xlsx`): you choose which sheet.
  - **CSV** (`.csv`): comma- or semicolon-separated text.
  - **SPSS** (`.sav`): variable labels, value labels ("1 = Male"), and missing-value codes are kept.

Your data should have **one column per variable** and **one row per observation**. For data
collected repeatedly from the same people (for example yearly surveys), StatExplore works best
with one row per person per occasion. Section 4 explains how to convert data that has one row per
person with columns like `score_2010`, `score_2012`.

StatExplore uses a free statistics program called **R** behind the scenes. The stand-alone program
folder and the (future) installer include R; when running from the source code you install R once
yourself (see 2B).

---

## 2. Installing and starting StatExplore

### Download it (for most people)
1. Go to the **[release v1.6.0](https://github.com/rursteve2/statexplore/releases/tag/v1.6.0)** (all versions: the
   [Releases page](https://github.com/rursteve2/statexplore/releases)). The current release is **1.6.0**. It is
   distributed as a portable zip only; the installer is not published.
2. Under **Assets**, download **one** of:
   - **`StatExplore-<version>-portable.zip`**: no installation (the primary way to use StatExplore). Right-click ▸
     *Extract All…* into, for example, your Documents folder, open the extracted `StatExplore` folder and
     double-click **`StatExplore.exe`**.
   - **`StatExplore-<version>-Setup.exe`**: the installer (1.3.6 and earlier). Double-click it and click through,
     then start **StatExplore** from the Start menu or the desktop shortcut.
3. **If Windows says "Windows protected your PC":** click **More info**, then **Run anyway**. This
   appears for any program downloaded from the internet that isn't signed with a paid certificate.

That's all: R and every statistical package are included. You don't need to install Python or R.
Requirements: Windows 10 or 11 (64-bit) and about 1.5 GB of free disk space.

> The green **Code ▸ Download ZIP** button on the main GitHub page downloads the *source code*, not
> the program. Use the Releases page above.

The sections below are for running from source code or building a release yourself.

### 2A. On the computer where StatExplore was developed (easiest)
Open the `statexplore` folder and double-click **`run.bat`**. Everything it needs (Python environment,
R and the R packages) is already set up on that computer.

### 2B. From the GitHub repository, on another Windows computer
This takes about 20 minutes, once.
1. Install **Python 3.11** from python.org (tick *"Add python.exe to PATH"* during setup).
2. Install **R for Windows** (version 4.4 or newer) from cloud.r-project.org.
3. Download the repository: on GitHub click **Code ▸ Download ZIP**, then unzip it (or `git clone` it).
4. Open the unzipped `statexplore` folder, click the address bar, type `cmd` and press Enter.
   In the black window, paste these lines one at a time:
   ```bat
   py -3.11 -m venv .venv
   .venv\Scripts\python -m pip install -e .
   "C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe" r\install_packages.R
   ```
   (Change `R-4.6.2` to the R version you installed. The last step downloads the R packages once.)
5. From then on, double-click **`run.bat`**.

### 2C. Building a release (for whoever distributes the program)
1. Do 2B, plus `.venv\Scripts\python -m pip install -e ".[dev]"`.
2. Install **Inno Setup 6** (free): `winget install JRSoftware.InnoSetup`.
3. Run `.venv\Scripts\python packaging\build.py`. In about 15 minutes this creates:
   - `dist\StatExplore\`: the stand-alone program (StatExplore.exe with R and all packages inside);
   - `dist\release\StatExplore-<version>-portable.zip` and `dist\release\StatExplore-<version>-Setup.exe`.
4. Check it: `dist\StatExplore\StatExplore.exe --selftest --full` runs one real analysis from every part
   of the program plus all exports (report in `%TEMP%\statexplore_selftest.txt`; exit code 0 = OK).
5. Publish: `gh release create v<version> dist\release\* --notes-file docs\RELEASE_NOTES_v<version>.md`.

### What you should see

- A window with a dark blue **sidebar** on the left listing the sections.
- At the bottom right, the status bar first says **"Starting R…"** and then, after a second or
  so, **"R ready: R version 4.6.2"**. That means the statistics engine is working.
  - If it says **"R not available — see Settings"**, see [Troubleshooting](#8-troubleshooting-and-faq).

---

## 3. A first session, step by step

This walkthrough uses a Health and Retirement Study (HRS) extract, `hrs_least_missing_1000.sav`
(1,000 people, interviewed up to 16 times), which was used during development. HRS data is **not**
included in this repository; you need your own copy. The same steps work for any dataset.

### Step 1: Open your data
- Click **File ▸ Import Dataset…** (or drag the file onto the window).
- For Excel files you'll be asked which sheet; for CSV files, how the columns are separated (leave
  it on "Auto-detect" if unsure).
- The **Dataset Explorer** opens. The **Overview** tab lists every variable with its type,
  missing values, averages and possible outliers.

**Your original file is never changed.** StatExplore works on its own copy.

### Step 2: Check your variables
Open the **Variables** tab. Click a variable to see its label and codes. Check two things:

- **Measurement level.** *Continuous* means a number you can average (age, income, a score).
  *Nominal* means categories with no order (gender, race). *Ordinal* means ordered categories
  (never / sometimes / often). *Binary* means exactly two categories.
  Files sometimes get this wrong. Open the **Measurement Review** tab: it lists every variable whose
  values and labels suggest a different level, with the reason. In the HRS file, the activity
  frequencies (`R_LTACTX`: 1 = every day … 5 = never) and self-rated health (`R_SHLT`: 1 = excellent …
  5 = poor) are stored as *nominal* but are ordered scales, and *years of education* (`RAEDYRS`) is
  stored as nominal but is a number. Nothing changes until you click **Accept suggestion**, **Keep
  original classification** or **Set this level** — and confirm. The file's own level is always kept
  alongside yours. See [4A](#4a-measurement-levels-and-treat-as-continuous).
- **Role.** If the same person appears on several rows, set their ID variable's role to **id**
  (in HRS: `HHIDPN`), and the occasion variable to **time** (in HRS: `WAVE`). This matters: it lets
  StatExplore warn you when rows aren't independent and enables the longitudinal tools.

Click **Apply changes**. Every change is logged and can be undone with **Undo last change**.

> **HRS tip:** `R_CESDM` is the *number of missing* depression items, **not** a depression score.

### Step 3: Create a score from several items (optional)
In the **Derived & Filters** tab, click **New derived variable…**. For example, to build the
8-item CES-D depression score:
1. First reverse the two positive items: operation **Recode**, source `R_WHAPPY`, rows `0 → 1`
   and `1 → 0`, name it `WHAPPY_R`. Do the same for `R_ENLIFE`.
2. Then operation **Sum of items** with the eight items (using the two reversed ones), named `CESD8`.

You can also **add filters**, for example *keep rows where WAVE equals 10* to analyse one wave only.
Filtered-out rows turn grey in the Data tab.

### Step 4: Look at the data
In **Exploratory Data Analysis**, pick variables on the left:
- **Describe (psych)** gives the average, SD, median, skew and more for the chosen variables
  (optionally split by a group).
- **Draw plot** gives a histogram, boxplot, scatterplot, etc. The program suggests a suitable plot.
- **Correlation tests** gives correlations with ordinary and multiple-testing-corrected p-values.

### Step 5: Run a standard analysis
**Analysis Builder** contains t-tests, correlations, ANOVA, ANCOVA, linear, hierarchical and
logistic regression. Choose an analysis on the left, put variables into the boxes, then click
**Run analysis**. Results show tables, graphs and any warnings.

### Step 6: Search for interactions (the main feature)
In **Automated Model Discovery**:
1. Choose the **dependent variable** (the outcome, e.g. `CESD8`) and confirm its **model family**.
2. Tick the **candidate predictors** (up to 39).
3. Under **Study structure**, keep *Independent observations* for one row per person. If your data has
   several rows per person, choose **Repeated measures / longitudinal**, then the **participant ID** and
   the **time** variable; the preflight shows rows, participants, waves and observed outcomes by wave.
4. Choose a **search strategy**. The default, *All eligible interaction combinations*, fits every
   hierarchical combination of interactions on every subset of predictors (for three predictors:
   main effects only, each two-way interaction, each pair of interactions and all three; with
   three-way interactions enabled, also `X1 * X2 * X3`). *Single focal interaction*, *Full factorial*,
   *Main effects only* and (longitudinal) *Time × each predictor* are the alternatives.
5. Click **Calculate search space** to see how many models and model fits the search needs, then
   **Start search**.

The **maximum of six predictors** counts *distinct variables*: `Y ~ X1 + X2 + X3 + X1:X2 + X2:X3` uses
3 of 6, has 5 model terms and 6 estimated coefficients. The tables show all three numbers.

Results appear in five tabs:
- **Summary:** how many models and hypotheses were tested, by hypothesis type, how many look
  significant, and how many you'd expect by chance alone.
- **Discovery significance ranking:** one row per tested hypothesis (what was tested, against which
  reference model, with which test), sorted by p-value.
- **Statistical support ranking:** better-supported findings first (clean checks and significant
  after correction).
- **Model comparison:** fitted models with AIC / BIC / R² — only compared when they use the same rows.
- **All attempts:** every model, including ones that couldn't be fitted, with the reason.

The **Highlight findings** bar marks rows with adjusted p < .05 (change α, switch to raw p, the strict
same-estimand-CI rule, or off; *Show highlighted only*; counts of highlighted rows). Highlighting never
refits anything. Use **Show** to look at one hypothesis type or model type at a time; screening warnings
(convergence, singular fits, sparse cells) are flagged separately from significance.

Select a row to **Open full analysis**, **Plot in Teaching Studio** (longitudinal models open in **Mixed
& Longitudinal Models**, refitted with the same formula and structure), **Add to comparison** or
**Compare with main-effects model**.

### Step 7: Understand an interaction
**Teaching Studio** draws the interaction from the fitted model, with lines for each group or
level and shaded confidence bands. Underneath is a short **Interpretation** in plain English.
Change the x-axis, grouping, panels, labels and format (PNG, SVG, PDF) on the left, and choose the
values at which the other predictors are held (by default their average, or the reference category).

### Step 8: Check whether a finding holds up
In **Validation & Uncertainty**:
- **Resampling stability:** reruns the search on many random subsets of people and shows how often
  each finding reappears.
- **Full-procedure CV:** repeats the *whole search* on part of the data and tests the winner on the
  rest.
- **Holdout:** set aside a portion of the data **before** exploring, and test your final idea on it
  once at the end.

### Step 9: Save and export
**File ▸ Save Project** saves everything (data copy, settings, results, graphs) in one `.sxp` file.
**Reports** exports to Excel, Word, PDF and R scripts.

---

## 4. The sections of the program

| Section | What it's for |
|---|---|
| **Dashboard** | Overview of the open project and recent analyses. |
| **Dataset Explorer** | **Overview** of every variable; **Data** spreadsheet view (tick *Show value labels* to see "Male" instead of 1; red = a declared missing code); **Variables** to set measurement level, role, reference group and display name; **Derived & Filters**; **Missing data** (how much is missing, common patterns, how many rows each model can use). |
| **Exploratory Data Analysis** | Descriptive statistics (psych) for continuous variables; **Frequencies** (counts, %, valid %, missing, mode, number of categories; cumulative % and median category for ordinal) for categorical ones — no means of category codes; **Cross-tabulation** (row / column / total %, expected counts, chi-square with Fisher advice); bar, percentage, horizontal, clustered, stacked, 100 % stacked, mosaic and ordinal-distribution plots; correlation tests (Spearman ranks ordinal categories; Pearson needs "treat as continuous"). Every list has search, *Check visible*, *Clear visible*, *Check all*, *Clear all* and a count. |
| **Guided Assistant** | Answers a few questions (objective, outcome type, design, dependence, survey) and recommends compatible analyses with reasons, estimands, limitations and alternatives; asks for clarification on contradictory or unknown answers and says when a combination is unsupported. Opens the chosen analysis preselected after you confirm — it never fits anything itself. Offline, deterministic rules (versioned rules). Since 1.4.0-alpha.5 (rules `c07-2`) survey comparisons also ask the number of groups and the pairing; a paired survey comparison and a clustered one-sample question are refused with a reason, and an ordinal paired outcome gets the sign test. |
| **Visualization Studio** | Raw-data plots (scatter with optional descriptive trend, histogram, box, means with intervals, counts), plots of any stored analysis result (never refitted) and two renderers side by side. ggplot2, Base R and flexplot (raw exploratory plots; its own summaries, labelled). Themes, palettes, labels, sizes, zoom ranges and saved style defaults; Plot data, Teaching, R code and Audit tabs; a check that every drawn coordinate equals the plot data; PNG / TIFF (300 / 600 dpi), SVG and PDF export with replay script and checksums (row-level plot data only with consent). Since 1.4.0-alpha.5: favourites and recent plots, keyboard navigation, zoom / pan and tooltips (view only), **Compare models** for fitted lines with identical identities, an editable **prediction grid** with marginal effects and contrasts (one linear numeric predictor; since 1.4.0-alpha.6 several predictors, factors, polynomials, interactions, standardized predictions and exposure for single-level lm / glm; since 1.4.0-alpha.7 also spline terms, mixed models with random effects at zero, GEE, survey-weighted regression, ordinal / multinomial class probabilities and opt-in prediction intervals for linear regression; since 1.4.0-beta.1 standardized targets, contrasts and slopes on those routes, MMRM, and CLMM / mblogit class probabilities), Survey and Validation results open in the Studio, and every drawing / export is checked against the exact result it came from (a stale or unbound drawing is not exported). |
| **Analysis Builder** | Standard tests and regressions with effect sizes, confidence intervals, assumption checks and diagnostic plots. **Categorical Association**: chi-square / Fisher's exact (r × c, Cramér's V) and the **2 × 2 table** (you choose the event and reference outcome categories and the exposed and comparison groups; the table is shown before anything is computed; odds ratio, risk ratio, risk difference with labelled CI methods, phi). **Ordinal** and **multinomial** logistic regression, a **Likert sensitivity** comparison (Gaussian on the codes vs ordinal), **Mediation** and **Scale reliability**. **Copy tables** pastes the results into Word or Excel. |
| **Missing Data & Imputation** | New in 1.5.0. Tabs: Overview (missing values per variable and per row with both denominators, observed-vs-missing comparisons), Patterns (pattern table, missingness map), Diagnostics / MCAR (Little's test for continuous variables; a non-significant result does not prove MCAR), Imputation Plan (recommended plan you adjust and confirm; adaptive number of imputations; size and time estimate), Run & Diagnostics (progress, cancel, trace and distribution plots, donors, events), Imputation Sets (inspect, export with consent, add imputations, delete), Pooled Analyses (Rubin's rules with per-imputation estimates, variance components, joint tests, predictions), Sensitivity (complete cases, alternative plan, delta-adjusted MNAR scenarios with a locked scenario set and a tipping table) and Code & Audit (plan, exact R code, educational code). Refused combinations show their reason and identifier. |
| **Statistical Screening** | One-predictor association tests for one outcome (Pearson / Spearman / Kendall, Welch / Student t, Mann–Whitney, one-way / Welch ANOVA, Kruskal–Wallis, chi-square / Fisher, unadjusted logistic). You preview and confirm the plan; each test shows n, missing, effect, interval, statistic, df, p and log p, with Benjamini–Hochberg (default), BY, Holm, Bonferroni or no adjustment in the log domain. Exploratory: unadjusted associations, not independent effects. Chosen predictors can be sent to Automated Model Discovery. Since 1.4.0-alpha.5: declared count outcomes (Poisson / NB2 / quasi-Poisson) and design-adjusted survey screening; each hypothesis and family has an exact identity and incomplete or duplicate results are refused before adjustment. |
| **Automated Model Discovery** | Systematic search over main effects and interactions (see Step 6). You must confirm the **outcome model family** (Gaussian, binary logistic, ordinal logistic or multinomial logistic; a suggestion is shown); every hypothesis is tested with the family's own nested-model test. Longitudinal searches lock one random-effect / covariance structure (workflow A) or compare structures with the fixed part locked (workflow B, REML). Modes: *Exhaustive* tests everything in the defined space; *First significant* / *Target number* stop early (labelled incomplete); *Budget-limited* stops after a set number of models or minutes. Profiles Fast / Balanced / Thorough set sensible budgets. You can **Cancel** and later **Resume**. Since 1.4.0-alpha.5 the families also include Poisson, negative binomial (NB2), quasi-Poisson and Gamma (single-level; quasi families are never ranked by AIC/BIC), and the multiplicity correction can be BH, Holm, BY or Bonferroni. Since 1.4.0-alpha.6 count searches accept an exposure (offset) that is carried to the full analysis, and validation splits are verified against the rows R actually used. |
| **Model Comparison** | Put models side by side (AIC, BIC, R²). Models that contain one another get a formal test. **Edit a copy** changes a model without losing the original. |
| **Validation & Uncertainty** | Holdout, cross-validation, stability, full-procedure CV, prediction intervals (see Step 8). Since 1.4.0-alpha.5: count and Gamma deviance metrics, a failure-accounting table, and **time-ordered forecast** validation (fit on earlier occasions, score later ones). Since 1.4.0-alpha.7: ordinal and multinomial outcomes (log loss, Brier, ranked probability score, per-class tables). Since 1.4.0-beta.1: validation of GLMM, CLMM, mmrm and survey-design searches is deferred from v1.4 (refused with a reason). Since 1.4.0-beta.2: multinomial validation states that category-specific bootstrap coefficient summaries are unavailable (`amd.validation.estimand.multinomial_coefficients`). |
| **Mixed & Longitudinal Models** | For repeated measurements. **Detect structure** suggests the ID and time variables; **Wide → long** converts one-row-per-person data. The **preflight** panel shows, before fitting, how many records, participants and observed values each time point has (e.g. `R_LTACTX` is not asked in HRS waves 1–6, so the analysis range is waves 7–16). Outcome families: **Gaussian** (random intercepts or slopes, AR(1), unstructured; inference by Satterthwaite, Kenward–Roger or likelihood-ratio tests), **binary logistic** (glmer: odds ratios, conditional *and* population-average predicted probabilities), **ordinal** (clmm) and **multinomial** (mblogit, an approximate PQL method — limitations are shown). **GEE** fits population-average models with robust standard errors. |
| **Survey Analysis** | Declare the sampling weight, PSUs, strata (and optionally a finite population correction or replicate weights); then weighted means, proportions and frequency tables, survey-adjusted cross-tabs (Rao–Scott), and survey-weighted linear / logistic regression. StatExplore never guesses design variables (in HRS extracts, `R_WEIGHT` is body weight, not a survey weight). Since 1.4.0-alpha.5: a design-based rank test (Wilcoxon, van der Waerden or median scores; paired, calibrated / PPS and JKn/Fay designs are refused). |
| **Teaching Studio 2.0** | New in 1.5.0. Library of lessons for every supported method (search, browse, favourites), four levels, worked examples on synthetic datasets (open one as a sandbox project; your project is never changed), simulations with seed, cancel and replay, exercises, reporting examples (APA 7, clinical, general), glossary and formula operators, and the R code of the lesson (copy / save only). Opened directly from any result with **Learn about this…**. |
| **Teaching Studio** | Interaction graphs with interpretations (see Step 7). **Find teaching examples** lists analyses already run that illustrate a point (significant after adjustment, significant only before adjustment, unstable estimates, assumption problems, Gaussian vs ordinal disagreement, GLMM vs GEE). |
| **R Console** | Run your own R code on a copy of the data (`my_data`). Each run starts a clean R session unless you switch on *Persistent session*. Output, warnings, errors and plots are shown separately; scripts can be opened and saved. Changes to `my_data` reach the project only through **Import resulting dataset**, which shows what will change and saves a recoverable snapshot first. **Your code runs with your Windows permissions: the console is not a sandbox.** **Package Manager** installs R packages from files on your computer (never downloads), into a separate library that cannot replace StatExplore's own packages. |
| **Reports** | Export selected analyses and searches. |
| **Settings** | Where R is; **Test R connection**; **R Package Manager**. |

Almost every result has a **View Code** button. It shows the *exact* R code that produced the result,
which you can copy into R or RStudio.

### 4A. Measurement levels and "treat as continuous"

StatExplore keeps three things apart:

1. **Source level** — what the file declares (e.g. SPSS *nominal*). Never changed.
2. **Project level** — what you approved in the Measurement Review or the Variables tab. Logged and undoable.
3. **Treatment for one analysis** — how a variable is used in *this* analysis only. The treatment panel
   always lists the **outcome** (directly under the outcome family) and **every selected predictor**:
   eligible numeric ordinal / nominal variables get a checkbox **Treat … as continuous for this
   analysis**; continuous ones say *Already continuous — no override needed*; others say *Unavailable*
   with the reason (text categories, constant, identifier). *All eligible dataset variables* lets you
   preconfigure treatments, which apply only when that variable is in the model. Ticking it asks you to acknowledge that this assumes the numeric codes can be
   read as quantities (and, for a nominal variable, to confirm that the codes really are numbers).
   The analysis then uses the original codes (1–5 for `R_LTACTX`; higher = *less* frequent activity),
   never an arbitrary factor index. The treatment is shown with the result, in the R code, in exports
   and in the saved project; the variable's levels in the project do not change.

---

## 5. How to read the results

- **p-value:** how surprising the result would be if there were really no effect. Small (below .05)
  means "surprising". It does **not** tell you how large or important an effect is.
- **Adjusted p-value (BH / Holm):** a p-value corrected for running many tests. In a search,
  **use these**. *BH* controls the share of false discoveries; *Holm* is stricter.
- **Effect size:** how big the effect is. In discovery, **ΔR²** is the share of the outcome's
  variation the interaction explains on its own: 0.01 is 1%, which is small.
- **Confidence interval (CI):** a range of plausible values for an estimate. Wide intervals mean
  uncertainty.
- **Status:** *ok*; *warning* (read the "Check:" messages); *invalid* (the model couldn't be
  estimated, with the reason); *failed* (an error, shown in red).
- **"Check:" messages** flag real problems: rows that aren't independent, too few cases in a group,
  a model that didn't converge, perfect prediction in logistic models ("separation").
- **n used / excluded:** how many rows went into the analysis. Rows with missing values on the
  analysis variables are left out, and the program tells you how many.
- **Interpretation box (Teaching Studio):** three to six sentences generated from fixed templates
  using the actual numbers. It always ends with a limitation.

### 5A. Reading results correctly (new in 1.3)

- **Hypothesis families.** A search can test several kinds of hypotheses: individual interaction
  terms, joint tests of interaction terms, main-effect terms, whole-model tests and (longitudinal
  workflow B) covariance-structure comparisons. Each kind is its own multiple-testing family: BH and
  Holm adjustment is applied **within** a family, and the summary counts each family separately. A
  significant whole-model or main-effect test is **not** a significant interaction; "0 significant
  interactions" means none of the interaction tests passed, whatever the other families show.
- **Strict highlighting** needs a confidence interval for the *same* coefficient the p-value tests.
  Joint tests and covariance-structure comparisons have none, so they are never strictly highlighted:
  zero strict highlights does not mean zero significant tests.
- **ML vs REML.** Workflow A (fixed-effect discovery) compares fixed effects with **ML** fits.
  Workflow B (covariance-structure comparison) keeps the fixed part locked and uses **REML**. The
  *Estimation* column says which; never compare REML likelihoods of models with different fixed
  effects. R's own BIC for REML `nlme` fits uses log(n − p); StatExplore's tables use log(n) for every
  engine, so exported scripts can show a BIC that differs in the second decimal.
- **Parameter counts.** *Fixed coefficients* (with ordinal thresholds) are what the search's
  parameter limit counts; *Covariance parameters* are random-effect and residual variance/correlation
  parameters; *Likelihood parameters* is their total, the k in AIC = −2 logLik + 2k.
- **Time index.** *AR(1)* uses the **observed-occasion index**: the rank of the observed time values.
  If a wave is missing for everyone (for example Wave 15), the waves on either side are treated as
  adjacent. *Continuous-time AR(1) (CAR1)* uses the **actual time differences**. They estimate
  different things; a better AIC for one does not make its time definition the scientifically right
  one. The preflight lists the observed time points and any wave absent inside the range.
- **Model identity.** Opening a discovery model elsewhere (Full analysis, Mixed, Model Comparison)
  refits exactly that model on the same rows and then checks n, log-likelihood and AIC against the
  search. The result says "Model identity verified", or the check fails visibly. A destination that
  cannot represent a model says so; it never substitutes a different model.
- **CSV typing.** Empty and whitespace-only cells are read as missing values (never 0), and numbers
  with surrounding spaces as numbers. A numeric column with only a few integer codes (≤ 9 distinct
  values, no labels) is read as categories and flagged in Measurement Review. Choose continuous or
  ordinal there if the codes are quantities or ordered. Zero-padded codes such as `001` stay text.
  `.sav` files keep their SPSS measurement levels, labels and user-missing codes.
- **Exported scripts.** *View candidate code ▸ Save script + data…* writes `analysis.R` and
  `analysis_data.csv` (only the columns the analysis uses). The script finds the data next to itself,
  so `source("analysis.R")` works from any folder. Workflow B exports also recompute the reported
  covariance-structure comparisons.

---

## 6. Five things to always keep in mind

1. **More tests means more false alarms.** With 100 tests at p < .05, about 5 look significant
   even when nothing is real. The discovery summary prints how many to expect by chance.
2. **"Significant" is not "reliable".** Use the support ranking, the stability check and a holdout
   before believing a discovery.
3. **Repeated measurements are not independent.** If a person appears on several rows, set their
   ID role. StatExplore will then warn you, and you can use mixed models.
4. **Association is not causation.** These are observational data.
5. **Effect sizes from a search are inflated.** The winner of a search looks better than it really is.

---

## 7. Saving, exporting and sharing

- **Project file (`.sxp`):** File ▸ Save Project. One file holds a copy of the data, your variable
  settings, derived variables, filters, holdout, all results, graphs, searches and model sets.
  Open it later with File ▸ Open Project. The original data file isn't needed again.
- **Reports page:** tick analyses and searches, choose formats, pick a folder. Every export creates a **new
  sub-folder** there (the message names it); nothing already in the folder is overwritten.
  - **Excel:** every table, plus summaries and code.
  - **Word / PDF:** a readable report with interpretations, graphs and tables.
  - **R reproducibility bundle:** one folder per analysis, with a script that checks its data file, packages and
    results, and reproduces the analysis outside StatExplore.
    - You are asked whether to include the analysis data (the default is No). Without the data, place the file next
      to the script later; it is checked by its SHA-256.
    - A result whose original data cannot be proven (for example after the data were replaced, or one saved by 1.3.5
      or earlier) gets `REPRODUCTION_UNAVAILABLE.txt` with the reason instead of a script.
  - **Python script:** reruns the R script and loads the result.
  - Plus the analysis history and a log of every variable change.
- **Privacy:** nothing leaves your computer. Note that project files and exports contain your data;
  share them only as you would the data itself.

---

## 8. Troubleshooting and FAQ

**The status bar says "R not available — see Settings".**
StatExplore couldn't find R. If you used the installer, reinstall it. If you run from the project
folder, install R for Windows, then in **Settings** click **Browse…**, select `Rscript.exe`
(usually `C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe`), then **Save R path** and
**Test R connection**. The test also lists any missing R packages.

**"Some combinations of factor levels have no observations."**
A group combination has no data (for example no women in one category). Merge small categories with
a derived **Recode** variable, or leave that variable out.

**"Check: … rows come from only … participants."**
Your data has repeated rows per person. Filter to one occasion, or use **Mixed & Longitudinal
Models**, or choose **Repeated measures** in Discovery.

**A discovery search says it will take very long.**
Reduce the number of candidate predictors, keep *Max predictors per model* at 3, use the default
*Focal* covariate setting, or choose the *Fast* profile. You can always Cancel and Resume.

**"… has the same value in every row" / "… looks like an identifier" / "… is the participant ID".**
StatExplore stops models that cannot work before running them. Remove the variable named in the
message: a constant variable can't explain anything, and ID numbers (or variables with hundreds of
categories) aren't predictors.

**Many models are "invalid".**
Usually a categorical variable has many categories (each one adds parameters), or some groups are
empty. Check measurement levels: a number stored as *nominal* (like years of education in HRS)
should be *continuous*.

**The flexplot backend is greyed out.**
flexplot is an optional plotting add-on that must be installed separately (see the developer
guide). ggplot2 and base R graphs work without it.

**Where is the log file?** `C:\Users\<you>\AppData\Local\StatExplore\statexplore.log`.

**Can I break my data?** No. Imports are read-only, and every change is stored as a separate,
undoable setting.

---

## 9. Glossary

| Term | Meaning |
|---|---|
| **Dependent variable / outcome** | What you're trying to explain (e.g. depression score). |
| **Predictor** | A variable that may explain the outcome. |
| **Interaction** | When the effect of one predictor depends on another (e.g. exercise relates to depression differently for men and women). Written *A × B*. |
| **Covariate** | A variable included to adjust for it. |
| **Reference level** | The category other categories are compared with in regression. |
| **Continuous / nominal / ordinal** | Number / unordered categories / ordered categories. |
| **Effect size** | How big an effect is, regardless of sample size. |
| **Confidence interval** | Plausible range for an estimate. |
| **Prediction interval** | Plausible range for **one new person's** outcome (much wider than a CI). |
| **Multiple-testing correction** | Adjusting p-values because many tests were run (BH, Holm). |
| **Holdout** | Data set aside and only used at the end to test a finding. |
| **Cross-validation** | Repeatedly fitting on part of the data and testing on the rest. |
| **Mixed model** | A model for repeated measurements that allows each person their own level (random intercept) and change (random slope). |
| **AR(1)** | Errors from neighbouring occasions are correlated. |
| **Singular fit** | A mixed model with a component estimated as zero: simplify it. |
| **Separation** | In logistic regression, a predictor perfectly predicts the outcome, so its estimates are unreliable. |
| **Johnson-Neyman interval** | The range of the moderator where the effect of x is significant. |

---

## 10. What is not finished yet

- **New in 1.6.0, limits by design** (identifiers and evidence in the
  [1.6.0 release notes](docs/v1.6.0/RELEASE_NOTES_v1.6.0.md)): the routes that failed their predeclared calibration
  are refused with the failed evidence attached (random a / b paths in multilevel mediation, GLMM predictive
  validation, pooled alpha / ICC / variance components, pooled factor-loading inference, survey-design imputation;
  OWN-160-09); MMRM / GEE pooling after imputation (OWN-160-17) and two-level imputation of categorical variables with
  more than two categories (OWN-160-11) are refused with alternatives; confirmatory bifactor models are refused
  (OWN-160-07); a smoothed correlation matrix is a sensitivity display only (OWN-160-19); four known estimator
  properties are disclosed with the results (OWN-160-18). The short R code stays unavailable for AMD validation,
  Statistical Screening (except count outcomes), internal stability summaries and R Console results (OWN-160-10).

- **New in 1.5.0, limits by design** (details and identifiers in the
  [1.5.0 release notes](docs/v1.5.0/RELEASE_NOTES_v1.5.0.md)): multilevel, longitudinal and survey analyses cannot be
  pooled from imputations (no verified design-aware imputation); model discovery and validation on imputed data are
  refused; some pooled routes support only part of their options (for example ANOVA Type III only, Pearson
  correlation only, predictions at explicit grids only); "missing not at random" scenarios exist for continuous and
  binary variables only; the short R code is not available for every analysis (the full reproducibility code always
  is); custom contrasts for pooled analyses are not yet editable in the window.

- **Testing on other computers:** releases are built and checked on the development computer. They
  haven't yet been tried on a freshly installed Windows 10/11 machine; please report any problem via
  GitHub **Issues**.
- **flexplot** plotting add-on: optional, needs a separate install (developer guide).
- Games-Howell post hoc for Welch ANOVA, omega / factor analysis, robust standard errors outside GEE.
- **Multinomial mixed models** use penalized quasi-likelihood (PQL), an approximation that can
  underestimate random-effect variances; results say so. Likelihood-ratio tests are not available for them.
- Repeated **multinomial** outcomes are not offered in Discovery (the PQL approximation has no valid
  likelihood-ratio test); use **Mixed & Longitudinal Models**. Resampling stability and full-procedure CV
  are available for single-level Gaussian and binary searches only.
- Longitudinal discovery candidates are refitted in **Mixed & Longitudinal Models** for graphs (labelled as
  a refit); mmrm compound-symmetry / AR(1) structures are fitted in Discovery but not offered there.
- Four-way and higher interactions are not searched (maximum interaction order 3). Very large searches
  (hundreds of thousands of hypotheses) take a few seconds to display.
- Confidence intervals of models selected from a search are not corrected for the selection.
- R packages installed through the Package Manager are specific to the R version (4.6); source
  packages with compiled code need Rtools, which StatExplore does not include.
- Multiple imputation of missing values isn't included. Missing data is handled by complete cases,
  or by all available occasions in mixed models.
- Resuming a search does not retry candidates that timed out; start a new search with a longer limit.
- Exports replace numeric participant IDs by codes 1, 2, …; text IDs are kept as they are.
- No participant × wave coverage chart yet (per-wave availability tables are shown instead). Form settings are
  saved with the project (not autosaved between saves).
- Clustered (three-level) Discovery is Gaussian only; clustered GEE, marginal (mmrm), binary and ordinal mixed
  models are refused in Discovery with a reason. Crossed or multiple-membership designs are not supported.
- Results from before 1.3.2 carry no identity fingerprints: their refits are reported as unverifiable.
- Searches and results saved by 1.3.5 or earlier cannot prove which data values they analysed:
  - they stay viewable;
  - they cannot be resumed or exported as runnable reproductions;
  - use *New search from this one* to refit them as a new, linked search.
- The same values imported from a different file count as different data (deliberately conservative).
- Since 1.4.0-beta.1: AMD validation for GLMM / CLMM / mmrm (including workflow B mmrm structures) and survey designs
  is deferred from v1.4 and refused with a reason; prediction grids refuse fits with more than 20,000 analysed rows,
  GLMM / CLMM predictions averaged over random effects and prediction intervals beyond linear regression; results
  fitted before 1.4.0-alpha.7 have no stored prediction basis; reproduction bundles exported before beta.1 are slow
  when run directly with `Rscript` (use `source()`); plot bands of older results without stored covariance are
  withheld; typed records from 1.4.0-alpha.5 and earlier verify only on Windows x64; while the Studio page is shown,
  Save Project As has no keyboard shortcut. See the [beta.1 release notes](docs/RELEASE_NOTES_v1.4.0-beta.1.md).
- AMD validation of **multinomial** searches reports held-out class-probability metrics and bootstrap selection
  frequency / stability. Category-specific bootstrap coefficient summaries are **unavailable**. This is stated in the
  Validation tab before the run, in the results, the report, the export manifest and the replay as
  `amd.validation.estimand.multinomial_coefficients`, and no zero or empty table stands for them (since 1.4.0-beta.2,
  BETA1-AUD-05). Validation records of 1.4.0-beta.1 and earlier are labelled historical, and their stored scripts are
  kept. Multinomial searches could not be validated at all before 1.4.0-alpha.7.
- Since 1.4.0-beta.2:
  - **Power** in Research Design is analytic only: P01–P12, with clustered designs approximated with whole clusters and
    1 + (m − 1)ICC. There is no full model-refitting or simulation-based power.
  - An import that finishes after the open project changed asks again before it replaces the project.
  - A Discovery search or validation started in the previous project still finishes for that project's in-memory
    record, and Cancel in the new project stops it.
  - **Installer:** a stable 1.4 is portable-only. The installer is not qualified or published.
  - **Deferred to v1.8 by the owner** (not passed): display scaling 100 / 125 / 150 % and 1536 × 864, accessibility /
    screen reader, installer upgrade, rollback and uninstall. Clean-machine testing is also deferred.

- Since the 1.4.0 final corrections:
  - Prediction grids are still refused above 20,000 analysed rows or 200,000 row predictions; the reason is now shown.
  - Saved results from earlier versions are shown as recorded (their interpretation and validation labels are not
    rewritten); a stale Johnson–Neyman sentence or contradicted interaction / per-unit wording is marked with a notice,
    and old validation labels get an alias legend.
  - Typed records still describe spline basis coefficients with the generic "per unit" text (accepted residual;
    corrected in v1.5).
  - Some refusals on pages other than the Studio are explained only in the tooltip of a disabled button (accepted
    residual; improved in v1.5).

  See the [1.4.0 release notes](docs/v1.4.0/RELEASE_NOTES_v1.4.0.md).

- Since 1.4.0-beta.3:
  - Multinomial fits are at the maximum likelihood or flagged `multinom.fit.not_at_mle`. Multinomial Discovery searches
    of earlier versions are history (not continued or reused) and replay under their original rule.
  - The "possible separation" warning (standard error above 50) can also appear for predictors with a very small SD.
  - The chi-square analysis shows only the adjusted standardized residuals; results from before beta.3 say "not
    recorded".
  - A genuine error inside a bootstrap draw still fails the whole validation (a split part fails only that part).
  - The validation page refuses a fit budget below its conservative bound, so a budget stop is reached in practice only
    through the testing interfaces.

  See the [beta.3 release notes](docs/v1.4.0-beta.3/RELEASE_NOTES_v1.4.0-beta.3.md) and the [beta.2 release notes](docs/RELEASE_NOTES_v1.4.0-beta.2.md).

**New in 1.4.0-alpha.2:** corrective checkpoint (`docs/RELEASE_NOTES_v1.4.0-alpha.2.md`, evidence in
`docs/v1.4.0-alpha.2/`).

- **Imported values are a private read-only copy (AUD140A1-01).** A dataset keeps its own copy of the imported values,
  index and column labels with read-only buffers. An edit through any earlier pandas view is refused, or the data
  get a new identity and R reloads them. Verified with pandas 2.2.3, 2.3.3 (copy-on-write off and on) and 3.1.1 (bundled).
- **Build provenance.** The portable build contains `_internal\statexplore\_build.json`: the full commit, a clean flag
  and the digest of the compiled source. `tools/sx_provenance.py` checks a source ZIP against a portable build. The
  release tag is the build commit.
- **Acceptance kit** `StatExplore-1.4.0-alpha.2-Acceptance-Kit.zip`: 173 checks (three new identity checks).
- **Manual guide** corrected: there is no Help ▸ About. The version is in the window title and R in the status bar.

**New in 1.4.0-alpha.1:** Milestone 0 corrective checkpoint (`docs/RELEASE_NOTES_v1.4.0-alpha.1.md`, evidence in
`docs/v1.4.0-alpha.1/`).

- **Realized data identity (identity schema 4).** Two views with the same settings but different realized holdout /
  filter masks are different data; imported values are read-only. Searches, results and validations saved by 1.3.6
  (schema 3) stay viewable but are not resumed, reused or exported as runnable reproductions: use *New search from this
  one* or rerun the analysis.
- **Exact identifiers in reproductions.** `validation_reproduce.R` compares the manifests' participant / cluster keys
  with the keys recorded at fit time; a consistent relabel ("1" → "01") now fails by name.
- **Row ids from 100,000.** Validation bootstrap and splits on data with at least 100,000 rows no longer lose row
  100,000 (an R number-formatting defect present since 1.3.3).
- **Identifiers in exports.** A validation export without data consent contains no original participant or cluster
  labels (stable pseudonyms instead); with consent it carries the recorded ids.
- **Fail-closed acceptance kit.** `StatExplore-1.4.0-alpha.1-Acceptance-Kit.zip`: `Run_Acceptance.cmd`, pick the
  portable `StatExplore.exe`; one results ZIP.

**New in 1.3.6:** corrective release (`docs/RELEASE_NOTES_v1.3.6.md`, evidence in `docs/v1.3.6/`).

- **Data identity.** Data are identified by their imported content: values, rows, columns and import options such as
  the worksheet. A search on one worksheet is never cached, resumed or reproduced on another.
- **Historical exports.** Every result records a SHA-256 of the exact data R read, and its export carries that data
  view or explains why not.
- **New export folders.** Every export (Reports, Validation, Code ▸ Save bundle, audit trail) creates a new folder and
  asks before including data.
- **Validation accounting.** Validations record what was planned, committed and not run; reproductions replay
  exactly the committed parts.
- **Exact budget.** Finishing with exactly the fit budget counts as complete.
- **Typed verification.** Reproduction scripts check every exported value by its declared type and recompute
  stability, estimands and realized sizes in R.
- **Acceptance kit.** `StatExplore-1.3.6-Acceptance-Kit.zip` on the release page runs the automated acceptance tests
  against the installed program (`StatExplore.exe --acceptance`).

**New in 1.3.5:** corrective release (`docs/RELEASE_NOTES_v1.3.5.md`, evidence in `docs/v1.3.5/`).

- **Log-tail selection.** Every selection and ranking (including adjusted p, BH and Holm) uses exact log-tail
  p-values, also in the legacy Validation Workspace.
- **Resume.** A search resumes only when every retained result is compatible; otherwise *New search from this one*
  refits it as a linked search.
- **Minimum candidates.** The minimum number of candidate predictors applies to the single-focal strategy.
- **Fixed-candidate validation** validates the saved model, verified by its key.
- **Pool scope.** The validation pool scope (cumulative, original, first N) is explicit.
- **Audit history.** Audit exports keep the historical data identity apart from the current project.
- **Budgets and cancellation.** A hard fit budget, and cancellation checks before every batch.
- **Reproduction checks.** Reproduction scripts verify every evidence file.

**New in 1.3.4:** corrective release (`docs/RELEASE_NOTES_v1.3.4.md`, evidence in `docs/v1.3.4/`): per-sample,
content-keyed fit caches (bootstrap draws never share reduced fits); native log-tail p-values everywhere (display
`< 1e-300 (log10 p = …)`), log-scale BH / Holm; GEE working correlation per structure, read back from geepack, with
QIC / QICu / CIC in their own columns; information criteria ranked only on identical rows; validation pools are the
declared search space with the search's stopping rule replayed on training data, counts by candidate identity, every
coefficient of a multi-df test, a complete portable `validation_reproduce.R`; opt-in *Include time in eligible
interactions*; candidate Order controls; Resume shows why it is unavailable; Educational R code beside the complete
script; *Export audit trail* (versioned JSON + report). Searches from older versions are kept as history and are not
reused as cached fits.

**New in 1.3.3:** Full Analysis shows the exact fixed terms of a transferred model (presets only fill the list; any
other set is shown as Custom), keeps them on every refit, marks changed models as modified with the exact difference
and checks every fit against what R actually fitted; time-form comparisons keep AR(1) / CAR(1), random effects and the
cluster; preflight counts participants on the (cluster, ID) key; Automated Model Discovery has a **Validation** tab
(holdout, grouped K-fold CV and bootstrap stability for new clusters, new participants or new participants within
existing clusters, whole-pipeline or fixed-candidate); View Code saves a reproducibility bundle that checks its data,
identity and results. See `docs/RELEASE_NOTES_v1.3.3.md` and `docs/v1.3.3/`.

**New in 1.3.2:** Automated Model Discovery handles participants nested in one higher-level cluster (school,
hospital, …) in both workflows — fixed-effect discovery with the hierarchy locked, and the full random intercept /
uncorrelated slope / correlated slope × independent / AR(1) / CAR(1) structure table, with or without the cluster —
plus organization-, participant- and future-visit validation. Model identity is now checked with fingerprints of the
rows, outcome coding and design (equal fit statistics never count as the same model); historical results are refitted
on their own data view or run as clearly labelled new analyses; likelihood-ratio tests use the reference
distribution of the tested hypothesis; diagnostics flag near-boundary and optimizer problems per model; R² is a
direct variance decomposition. See `docs/RELEASE_NOTES_v1.3.2.md`.

**New in 1.3.1:** the proportional-odds check reports a p-value or a specific reason for every term; BIC is
R's native `BIC()` everywhere; exported scripts check their own results, data file and packages; and
Measurement Review, the variable lists, the scroll bars and the result tables were made easier to use (see
`docs/RELEASE_NOTES_v1.3.1.md`).

---

## 11. For developers

How each requirement of the original specification is met: **[docs/spec-compliance.md](docs/spec-compliance.md)**;
for the 1.1 upgrade: **[docs/spec-compliance-v1.1.md](docs/spec-compliance-v1.1.md)**; for 1.2:
**[docs/spec-compliance-v1.2.md](docs/spec-compliance-v1.2.md)** (with a feature matrix); for 1.3 (defect
traceability, test evidence, limitations): **[docs/spec-compliance-v1.3.md](docs/spec-compliance-v1.3.md)**,
[1.3.1](docs/spec-compliance-v1.3.1.md), [1.3.2](docs/v1.3.2/spec-compliance-v1.3.2.md),
[1.3.3](docs/v1.3.3/evidence_report_v1.3.3.md), [1.3.4](docs/v1.3.4/evidence_report_v1.3.4.md),
[1.3.5](docs/v1.3.5/evidence_report_v1.3.5.md), [1.3.6](docs/v1.3.6/evidence_report_v1.3.6.md),
[1.4.0-alpha.1](docs/v1.4.0-alpha.1/evidence_report_v1.4.0-alpha.1.md),
[1.4.0-alpha.2](docs/v1.4.0-alpha.2/evidence_report_v1.4.0-alpha.2.md) (defect register,
traceability with exact test ids, benchmark, acceptance guide in the same folder).
1.5.0: [release notes](docs/v1.5.0/RELEASE_NOTES_v1.5.0.md), [workstream notes, registers (generated by
`docs/v1.5.0/make_registers.py`) and the manual acceptance plan](docs/v1.5.0/) (the manual plan is
[manual_acceptance_v1.5.0.md](docs/v1.5.0/manual_acceptance_v1.5.0.md)).
1.4.0: [release notes](docs/v1.4.0/RELEASE_NOTES_v1.4.0.md), [notes, registers, crosswalks and the
final manual acceptance plan](docs/v1.4.0/) (the manual plan is
[manual_acceptance_v1.4.0.md](docs/v1.4.0/manual_acceptance_v1.4.0.md)); beta.3 candidate:
[release notes](docs/v1.4.0-beta.3/RELEASE_NOTES_v1.4.0-beta.3.md), [notes, registers, crosswalks and the manual acceptance
plan](docs/v1.4.0-beta.3/) (the manual plan is
[manual_acceptance_v1.4.0.md](docs/v1.4.0-beta.3/manual_acceptance_v1.4.0.md)); beta.2 candidate:
[release notes](docs/RELEASE_NOTES_v1.4.0-beta.2.md), [notes, audit inventory, coverage,
historical dispositions, Rev4 extracts and the manual acceptance plan](docs/v1.4.0-beta.2/) (the manual plan is
[manual_acceptance_v1.4.0.md](docs/v1.4.0-beta.2/manual_acceptance_v1.4.0.md)); beta.1:
[release notes](docs/RELEASE_NOTES_v1.4.0-beta.1.md), [evidence](docs/v1.4.0-beta.1/).
Release notes: [docs/RELEASE_NOTES_v1.4.0-alpha.2.md](docs/RELEASE_NOTES_v1.4.0-alpha.2.md),
[1.4.0-alpha.1](docs/RELEASE_NOTES_v1.4.0-alpha.1.md),
[1.3.6](docs/RELEASE_NOTES_v1.3.6.md), [1.3.5](docs/RELEASE_NOTES_v1.3.5.md),
[1.3.4](docs/RELEASE_NOTES_v1.3.4.md), [1.3.3](docs/RELEASE_NOTES_v1.3.3.md), [1.3.2](docs/RELEASE_NOTES_v1.3.2.md), [1.3.1](docs/RELEASE_NOTES_v1.3.1.md),
[1.3.0](docs/RELEASE_NOTES_v1.3.0.md), [1.2.0](docs/RELEASE_NOTES_v1.2.0.md),
[1.1.0](docs/RELEASE_NOTES_v1.1.0.md).
The discovery grammar is in [docs/formula-grammar.md](docs/formula-grammar.md).
Application Testing Adapter (QA builds only): code in [qa/ata_adapter](qa/ata_adapter) — controller with the frozen
contracts (`reference/contracts`, ATA-CONTRACT-1.2) and the dual-leg reference (`reference/sup1`, PF034C-R1 in
`reference/pf034c_r1`), execution-only workers (`src/statexplore/ata_pilot.py`, `ata_gui.py`), negative controls, stress
runner and owner launcher; W0 evidence and ledgers in [docs/w0](docs/w0/W0_REPORT.md), the earlier pilot in
[docs/ata-pilot-v0.2.1](docs/ata-pilot-v0.2.1/ATA_PILOT_REPORT.md). Run its tests with
`python -m unittest discover -s tests -v` from `qa/ata_adapter` (set `ATA_EVIDENCE_ZIP`, `ATA_FIXTURES_ZIP`,
`ATA_PORTABLE_DIR`, `ATA_SOURCE_ZIP`, `ATA_QA_SOURCE_ZIP`, `ATA_LEGACY_EVIDENCE_ZIP` to include the controls that use
real returned evidence and archives; without them those tests are skipped, never counted as passed).

Building, testing, packaging and the architecture are described in
**[docs/DEVELOPER.md](docs/DEVELOPER.md)**. The development plan and per-phase reviews are in
[tasks/todo.md](tasks/todo.md).

---

## License

StatExplore is released under the **MIT License** (see [LICENSE](LICENSE)). The downloadable
program also contains R, R packages, Python and Qt, each under its own license. See
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
