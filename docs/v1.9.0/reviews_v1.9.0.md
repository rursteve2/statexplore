# Independent reviews of 1.9.0

Reference values were calculated before or beside the code by separate agents, with numpy and scipy from the definitions, without R packages and without reading the
program (`tests/fixtures/v190`). The reviewers did not write the code they checked.

| Round | Commit | Subject | P0 | P1 | P2 | P3 | State |
|---|---|---|---:|---:|---:|---:|---|
| 1 | 145bcb2e | survival curves, cumulative incidence, Cox | 0 | 5 | 6 | 5 | corrected; P2-5 (rows without a person number are left out) kept as a stated rule |
| 2a | c6af606d | Fine-Gray, start-stop, late entry, time ratios; corrections of round 1 | 1 | 2 | 4 | 9 | corrected |
| 2b | c6af606d | counts, diagnostic accuracy | 1 | 3 | 5 | 8 | corrected |
| 3a | 1b4d7f21 | corrections of 2a | 0 | 1 | 2 | 5 | corrected |
| 3b | 1b4d7f21 | corrections of 2b | 0 | 2 | 2 | 3 | corrected |
| 4 | ea87d7ff | corrections of 3a and 3b | 0 | 0 | 0 | 4 | two corrected, two listed as known limits |

**Most important findings**

- Zero-inflated and hurdle models: standard errors were wrong (up to 29 percent) for predictors with large values. Cause: numerical second derivatives in pscl, so a comparison with pscl
  cannot show it. Predictors are now centred, scaled and made independent inside the fit.
- Weibull time ratios: the starting values of `survreg` can fail without a warning, and meaningless numbers were shown. Every solution is now confirmed by a second calculation.
- Found with the reference values before any review: `survival::finegray` 3.8-12 leaves gaps when censoring is estimated by group (0.701 instead of 0.738 in the test data). The weights are
  now calculated from the definition.

Every finding has a test: `test_v190_survival_review.py`, `test_v190_counts_accuracy_review.py`. Not covered by the reviews: the user interface, exported Word, Excel and PDF files, the look of
the plots. A final review of the frozen build is still to be done.
