# StatExplore 1.9.0: release notes (candidate, not released)

Three new groups of analyses in the Analysis Builder. Nothing in the earlier analyses was changed.

## New

**Time to an event**
- Survival curves (Kaplan-Meier) with numbers at risk, median and log-rank test, also when people come under observation late.
- Cumulative incidence when another event can come first, for example discharge before a first restraint.
- Cox regression with checks of proportional hazards, influence and adjusted curves; a second form for predictors that change and for late entry.
- Fine-Gray model and accelerated failure time models (time ratios).

**Counts with many zeros or without any**
- Zero-inflated, hurdle and zero-truncated models with Poisson or negative binomial counts and an exposure.

**Diagnostic accuracy**
- Sensitivity, specificity, predictive values and likelihood ratios at a cutoff, also at assumed prevalences.
- ROC curves and AUC, comparison of two scores or two groups, all best cutoffs, bootstrap.

Each analysis has a lesson at every level, a worked example with invented data, R code, plots, a report text, exports and questions in the Guided Assistant.

## What the program refuses or withholds

Unknown codes, repeated persons, overlapping rows, impossible times and counts are refused with the rows named. Infinite estimates are found before the
fit. Estimates at the edge of their range are not shown. People without a clear reference are never counted as free of the condition.

## Results that are out of date

When the filters, values, coding or reference category of the variables behind one of the new results change, the result stays readable and is marked out of date with the reason.
Its copy and export commands are then off; selected text can still be copied by hand. Its R code stays available. The list of earlier results on the Analysis Builder page shows the reason after a result is opened.
Other changes, for example a new variable, do not matter. Restoring the earlier settings makes it current again. The analyses of earlier versions work as before.

## Corrected: wrong rows after agreement and pooled analyses (versions 1.5.0 to 1.8.1)

Before every analysis the program goes back to the loaded data. Two kinds of analysis could leave changed data behind, without a message:

- **Pooled analysis of imputed data** (since 1.5.0): the next ordinary analysis could use the last imputed data set instead of the real data, also without any change of a filter or setting.
  Example from the test: a t test with 123 complete values gave n = 200 after a pooled regression. Sign: more rows than there are complete cases.
- **Agreement analysis** (kappa, several raters, Krippendorff's alpha; since 1.6.0): after a change of the filters, the next agreement analysis could keep the earlier rows.
  Example: 135 rows instead of 200 after the filter was removed. Sign: fewer rows than complete cases. With other categorical variables in the file the program stopped with an error instead.

**Older results:** check those that were calculated in the same session after one of these two kinds. The number of rows must equal the complete cases of the selected rows; if in doubt, run the
analysis again in 1.9.0. In the tests the exported R script of a wrong agreement result gave the right numbers. In 1.5.0 to 1.8.1, restart the program after a pooled analysis, and before an
agreement analysis is repeated with other filters.

Also corrected: after an agreement analysis with a bootstrap, later simulation intervals (for example mediation) used another kind of random numbers, so the same seed gave slightly different
limits. Both are valid; now the same seed always gives the same limits.

## Files

- Projects with one of the new results are saved in project format 7. Version 1.8 refuses them by name. The older file is kept as a backup. All other projects keep their format.
- One new R package in the program: pscl 1.5.9 (GPL-2), for the zero-inflated and hurdle models.

## Known limits

- Time ratios: in about 1 of 1,000 simulated data sets with very few events, the Weibull model is withheld although a solution exists. No wrong number is shown.
- Time ratios: with a three-way product of uncentred dates, year and blood pressure, standard errors can be up to 2 percent off.
- Zero-inflated models: several starting values are tried, but no method can prove that no better solution exists.
- Fine-Gray: no test of a constant ratio and no limits for predicted curves. Very large data with exact times are refused.
- Structural equation models, unchanged from 1.8.1 (NUM-3): some confidence limits of the RMSEA differ from the reference by up to 3.4 parts per million. Two tests stay open deviations.
- Not available: interval-censored times, repeated events, clusters, survey weights and imputed data in the new analyses.
- Not examined: clean computer and private installer (deferred), Windows 11, more than one display.
