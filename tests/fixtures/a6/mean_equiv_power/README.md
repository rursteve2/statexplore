# A6-MEQ-1: reference campaign for mean equivalence (TOST) and noninferiority power

Additive, versioned fixture (alpha.6). It is the external reference that owner decision 1 of the alpha.5 consolidated
directive (2026-12-05) requires before mean TOST / noninferiority power planning is offered on the Research Design page.

## Environment

- System R 4.6.2 (`Rscript --vanilla`), with a SEPARATE library that holds PowerTOST 1.5-7 and TOSTER 0.8.6 (and their
  dependencies) installed from CRAN binaries. It is never StatExplore's `r/library`; the packages are not a production
  dependency. `r_session.tsv` records the session; `manifest.json` records the SHA-256 of every fixture file and of every
  package directory of the reference library (`make_manifest.py`).
- Regenerate: `Rscript --vanilla generate_reference.R <reference library> <output directory>`. The generator was run
  twice into different directories; the three CSV files were byte-identical.

## Reference functions and conventions (checked in the package sources)

| StatExplore design | PowerTOST | TOSTER |
|---|---|---|
| one sample, sigma = SD of the observations, df = n - 1, SE = sigma / sqrt(n) | `power.TOST(design = "paired", CV = sigma / sqrt(2))` | `power_t_TOST(type = "one.sample", sd = sigma)` |
| paired, sigma = SD of the paired differences, n pairs | `power.TOST(design = "paired", CV = sigma / sqrt(2))` | `power_t_TOST(type = "paired", sd = sigma)` |
| two groups, pooled, common SD sigma, n1 = n, n2 = ceil(ratio n), df = n1 + n2 - 2 | `power.TOST(design = "parallel", n = c(n1, n2), CV = sigma)` | `power_t_TOST(type = "two.sample", n = c(n1, n2))` |
| noninferiority, higher is better (H0: theta <= -m) | `power.noninf(margin = -m)` | - |
| noninferiority, lower is better (H0: theta >= m) | `power.noninf(margin = +m)` | - |

- Always `logscale = FALSE` (raw differences; theta0 = expected difference, theta1 / theta2 = margins); TOST
  `method = "exact"` (Owen's Q: the joint rejection probability).
- PowerTOST's `"paired"` design has `bkni = 2` (SE = CV sqrt(2 / n)): its CV is a per-measurement SD, so the SD of
  the differences enters as CV = sigma / sqrt(2). TOSTER's paired / one-sample route takes sigma directly. Both routes
  give the same numbers (checked row by row).
- `power.noninf` with a negative raw margin tests H0 theta <= margin ("higher is better"); with a positive margin
  H0 theta >= margin. Its power is the noncentral t tail `1 - pt(qt(1 - alpha, df), df, ncp)`.
- PowerTOST switches to approximations above df = 5000; every grid row has df < 5000.
- TOSTER 0.8.6's internal TOST power is a copy of PowerTOST's Owen's Q code, so TOSTER is a convention check (sd, n
  per group, types) rather than an algorithmically independent second oracle. The StatExplore implementation is
  independent of both (direct integration over the chi distribution of s, scipy quad; no Owen's Q code shared).

## Grids

- `reference_tost.csv`: 1,640 rows; designs one / paired / two (ratios 1, 1.5, 0.5); alpha 0.05 / 0.025; margins
  (-0.5, 0.5), (-1, 1), asymmetric (-0.3, 0.6); theta 0, 0.1, 0.25; sigma 1, 2.5; n 2..1000; plus edge cases (theta
  0.01 inside a margin, a range of 0.5 SD, a range of 6 SD at n = 2..6, df up to 4499, alpha 0.01 and 0.1).
- `reference_noninf.csv`: 2,160 rows; both directions, margins 0.3 / 1, theta -0.1 / 0 / 0.2, sigma 1 / 2.5, same n.
- `reference_min_n.csv`: 19 specifications; minimal n = the first n from 2 whose REFERENCE power reaches the target
  (exhaustive scan), with the power at it and at the preceding n; `sampleN_TOST_total` = PowerTOST's own
  `sampleN.TOST` (total n) where the design is balanced, as a cross-check of the definition.

## Tolerance (tests/test_a6_tch.py)

- TOST power: absolute 5e-8. PowerTOST evaluates each Owen's Q integral with `integrate(rel.tol = 1e-8)` and power is a
  difference of two such values (each at most 1), so the reference itself is accurate to about 2e-8; StatExplore
  integrates with epsrel 1e-12. Observed maximum deviation: 4.2e-10 (both references).
- Noninferiority power: absolute 1e-9 (R `pt` with a noncentrality and SciPy / Boost `nct` are both accurate to about
  1e-12 in this range). Observed maximum deviation: 5.9e-13.
- Minimal n: exact; power at the minimal and preceding n within the power tolerance; all 19 minimal n agree.
- A negative control (the product of the two one-sided powers in place of the joint probability) must fail the TOST
  tolerance, and so must the paired route with the SD of the differences passed unscaled as PowerTOST's CV.
