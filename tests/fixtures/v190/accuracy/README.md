# Diagnostic accuracy reference values, StatExplore v1.9.0

Independent values coded from the definitions with numpy/scipy only. statsmodels, scikit-learn and the application source
were not used or read. `python make_reference.py` rebuilds `expected.json` from the stored CSVs; `--regenerate` also rebuilds the
synthetic CSVs (seed 19103). The CSVs are the authoritative inputs. Set `RSCRIPT` (path of Rscript, with pROC and its dependency
Rcpp on `R_LIBS`) to rerun the pROC comparison; otherwise the stored block is kept.

| File | Content |
|---|---|
| screen.csv, targets.csv | copies of the handoff fixture and its targets |
| roc200.csv | 200 synthetic people, two correlated scores with ties; empty = missing (5 references, 7 A, 8 B) |
| unpaired.csv | two disjoint samples S1 (90) and S2 (110), one score |
| youden_tie.csv | two cutoffs share the largest Youden index |
| boot_indices.csv | 20 stored resamples: 1-based row numbers of roc200.csv, cases first, then controls |
| edge_*.csv | no case, one case, perfect separation, constant score |

## Conventions
Reference 1 is the case. Cutoffs are inclusive: positive if score >= c, or score <= c for the low direction. Intervals are 95%
(z = 1.959964). `null` = undefined or withheld, `"inf"` = infinite; `state` says which. No cell is ever corrected.

- **Proportions.** Wilson score limits without continuity correction. 0/0 is `null`.
- **Ratios.** `var log LR+ = 1/TP - 1/(TP+FN) + 1/FP - 1/(FP+TN)`; `var log LR- = 1/FN - 1/(TP+FN) + 1/TN - 1/(FP+TN)`;
  `var log DOR = 1/TP + 1/FN + 1/FP + 1/TN`. A ratio is 0 if only its numerator is 0, `"inf"` if only its denominator is 0,
  `null` if both are. Limits exist only for finite positive ratios. If everybody (or nobody) is positive the remaining LR is
  exactly 1 with formula variance 0: limits withheld. With FN = 0 and FP > 0, LR+ has a formal interval that treats
  sensitivity 1 as known without error.
- **Assumed prevalence pi.** `logit PPV = logit(pi) + log LR+`, `logit NPV = logit(1-pi) - log LR-`, with the variances above.
  pi is a known constant. `ppv`/`npv` outside `at_prevalence` belong to the sample.
- **ROC.** One point per distinct value plus the start point (threshold `null`, nobody positive), from strict to lenient.
- **AUC.** P(case > control) + half P(tie). `auc_ties_count_0` and `auc_ties_count_1` bracket it: all ties lost or won; the
  AUC is their mean. In the low direction the scores are negated, so the AUC becomes 1 - AUC.
- **DeLong.** `S10/m + S01/n`, sample variances (divisors m-1, n-1) of the placement values. `wald` is not cut;
  `wald_clipped` is cut to [0, 1]; `logit` uses `se/(A(1-A))`.
- **Paired test.** Only rows with reference and both scores (182 of 200). `var A + var B - 2 cov`, normal distribution.
  Single-score results are given on that score's own rows (`_own_rows`) and on the common rows; they differ.
- **Independent test.** Covariance 0, normal distribution.
- **Youden.** Compared as exact fractions over observed cutoffs, strict to lenient. In youden_tie the answer is 8 and 5; plain
  floating-point comparison of sensitivity + specificity - 1 finds only 8. A maximum of 0 means no useful cutoff.
- **Bootstrap.** AUC A - AUC B for each stored resample. Not an interval: 20 is far too few.

## Self-checks
All pass; errors and tolerances are in `_self_checks`.
- All 13 accuracy targets of the handoff; hand arithmetic for score A >= 6.
- AUC against brute-force pair counting and the trapezoid area; DeLong variances (single and paired difference) against a
  two-sample delete-one jackknife with recounted AUCs, which is algebraically identical.
- Wilson limits as roots of `|p-q| = z sqrt(q(1-q)/n)`; all ratio and predictive-value variances against a numerical delta method.
- pROC 1.19.1 (`second_opinion_pROC`, not part of the values): all shared numbers agree within 4e-15. Exception by design: for
  independent curves pROC uses a t distribution (df 180.03, p 0.00219) where the reference uses the normal (p 0.00188).

## Not covered or checked only once
- The logit-scale AUC limits are a stated formula with no second derivation or program. The same holds for the choice to
  withhold degenerate intervals, which is a rule, not a calculation.
- Partly overlapping samples, repeated measurements, partial or smoothed AUC, indeterminate classes as a third category,
  equivalence tests, exact intervals, bootstrap intervals, optimism correction of a chosen cutoff, censored outcomes.
