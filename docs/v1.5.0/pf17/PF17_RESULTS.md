# V15-PF17 (PF102): 500-replicate MI calibration, result (v1.5.0)

Predeclared design: `tests/fixtures/v150/V15-PF17/design.json`, which is unchanged (INT-150-14). It uses R = 500
replicates per cell, m = 10, maxit = 10 and pmm with 5 donors. The engine is `statexplore.mi.engine` with mice 3.20.0.
Pooling uses Rubin's rules with Barnard-Rubin df, computed by the experiment script itself.

The runner is `tests/fixtures/v150/mi_tools/pf17_run.py`, run on the integration tree. Its program source is identical
to the qualified candidate's: the src digest equals that of 01b0cc5, and later commits touch only tests and docs.
2000 result lines were written and 0 replicates failed or were refused.

| Output | SHA-256 |
|---|---|
| results `pf17.jsonl` (evidence archive) | `54a8761d34662ba527342e008423029abdf16958e7fa44986892f8b7018ca972` |
| `pf17_summary.json` (this folder) | `f682794a8a8214d571fc52917fba54adcfc1135907ce6dfc3d8e1e8987dddcae` |
| diagnostic `diag_norm.jsonl` (evidence archive) | `ec8c894e365805df950c481fa77e064584bcb608736d0527c08e3f0c5603b004` |
| `diag_norm_summary.json` (this folder) | `86d80f296f72be253a5c7ae71b88b22ad9447b346e6937a49d8f0e7ef18cd3e0` |

## Predeclared criteria (design.json) applied

The bands are as follows:
- **Coverage band (correctly specified MI):** |coverage − 0.95| ≤ 3·sqrt(0.95·0.05/500) = 0.0292, so coverage must lie
  in [0.921, 0.979].
- **Bias band:** |bias| ≤ 3 × the MC SE of the mean estimate.

| DGP | Estimand | CC coverage / bias | MI (pmm) coverage | MI (pmm) bias (MC SE) | Criteria |
|---|---|---|---|---|---|
| 1 (y MAR on x) | mean_y | 0.672 / −0.155 | 0.932 | −0.0055 (0.0048) | met |
| 1 | slope_y_on_x | 0.942 / +0.004 | **0.900** | **−0.0286** (0.0048) | **not met** (coverage, bias) |
| 2 (x MAR on y) | mean_x | 0.684 / −0.124 | 0.922 | −0.0120 (0.0040) | met (at the band edge) |
| 2 | slope_y_on_x | 0.856 / −0.073 | 0.926 | **−0.0243** (0.0041) | **not met** (bias) |
| 3 misspecified (adverse control) | interaction_xz | 0.950 / −0.001 | 0.392 | −0.1787 (0.0034) | expectation met: attenuation visible |
| 3 passive xz (congenial) | interaction_xz | 0.950 / −0.001 | 0.856 | −0.0572 (0.0039) | expectation met: bias reduced |

The design's CC expectations are all reproduced:
- In DGP 1, the CC mean is biased and the CC slope is unbiased.
- In DGP 2, the CC slope is biased.

## Diagnostic (not predeclared): the same replicates imputed with `norm`

`diag_norm.py` (this folder) reruns DGP 1-2 with the same seeds and the same pooling code, changing one thing: the
target method is `norm` (Bayesian linear regression) instead of `pmm`. The CC estimates are byte-identical, so the
data are the same.

| DGP | Estimand | MI (norm) coverage | MI (norm) bias (MC SE) |
|---|---|---|---|
| 1 | mean_y | 0.966 | +0.0103 (0.0047) |
| 1 | slope_y_on_x | 0.930 | +0.0058 (0.0047) |
| 2 | mean_x | 0.946 | +0.0028 (0.0039) |
| 2 | slope_y_on_x | 0.954 | −0.0091 (0.0039) |

Under `norm` every cell meets both predeclared bands. This diagnostic was not predeclared. It shows that, on the same
data with the same pooling code (the experiment's own Rubin formula, not the application's pooling module), the slope
shortfall disappears when only the imputation method changes. That points to predictive mean matching itself: the missingness concentrates in one tail of the
predictor, so the donors for those cases come from the observed region and the imputed slope is attenuated. This is a
known limitation of pmm in small samples with tail-concentrated MAR. pmm is also mice's own default for continuous
variables. Separately, the native-mice replay check (kit M15.engine.native_replay) shows that the engine reproduces
mice itself.

## Disposition

- **Status:** PF17_500 is `PASS_WITH_EXPLICIT_APPROVED_DEVIATION`.
  - Of the 4 MI cells with predeclared bands (DGP 1-2), the 2 means meet them and the 2 pmm slope cells do not.
  - DGP 3 has expectations only. Both are met, but the congenial passive-interaction cell still shows residual
    attenuation under pmm (coverage 0.856, bias −0.057, about −11 %). That attenuation is disclosed with the slope
    limitation.
- **Application pooling module:** verified separately against the PF06 / PF07 references (ATA-216 / ATA-217, kit
  M15, and the G5 review's independent recomputation).
- **Owner decision OWN-150-10 (2026-12-12):** document this as a known limitation, finding V150-PF17-01 (P4), with
  the numbers in the release notes. The finding covers both the slope cells and the interaction cell. There is no application change and the default method is unchanged.
