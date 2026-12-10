# Matched performance comparison - SX-BENCH-FROZEN 1.0.0

Generated 2026-12-10T01:02:51; session 2026-12-09T23:34:15 .. 2026-12-10T01:02:51; rows 100000; repeats 10 (+1 warm-up per artifact, excluded); order ab; tiers B, E, K.

**LOADED runs (not acceptance evidence): beta2 rep 1, beta2 rep 10, beta2 rep 2, beta2 rep 3, beta2 rep 4, beta2 rep 5, beta2 rep 6, beta2 rep 7, beta2 rep 8, beta2 rep 9, beta3 rep 1, beta3 rep 10, beta3 rep 2, beta3 rep 3, beta3 rep 4, beta3 rep 5, beta3 rep 6, beta3 rep 7, beta3 rep 8, beta3 rep 9.** Another R / Python / StatExplore process was running or system CPU was > 25 % busy at the start or end of these runs.

## Artifacts

| Label | exe SHA-256 | version / commit | portable |
|---|---|---|---|
| beta2 | `dd8f909eccbc28af4232c6c709604a7ecd15e5d2e7f1881064700512744e52bd` | 1.4.0 beta.2 / 8f8621a4db7a | `E:\sx_b2_work\portable\StatExplore` |
| beta3 | `12fee3f9be443d9626aeb60e3f579a37302408ce3b9ec1a565f6d67de8929953` | 1.4.0 beta.3 / 0eaad5b1750a | `E:\sx_b3_work\portable\StatExplore` |

Tiers: **E** = unmodified StatExplore.exe entry points (selftest, GUI launch, `--ata-pilot` on the pinned 40-row SX001 fixture); **K** = unmodified exe `--acceptance` kit cases (own kit fixtures); **B** = the artifact's own frozen bytecode, libraries and packaged R hosted by python.exe of the same CPython version (not the exe; the sx_bench140a3 workloads at the stated row count).

Flags: `>20% REGRESSION` = median of beta3 more than 20 % above beta2 AND at least 0.05 s / 10.0 MB more; `ABSOLUTE DELAY` = median time at least 1.0 s more. Flags require investigation; there is no automatic exception (42A-05).

## Flags

- none

## Metrics (median [min - max] over repeats)

| metric | beta2 | beta3 | abs delta | rel delta | flags |
|---|---|---|---|---|---|
| `B.data_import.app_cpu_s` | 1.461 [1.359 - 1.719] n=10 | 1.492 [1.391 - 1.641] n=10 | 0.0312 | +2.1 % |  |
| `B.data_import.app_peak_ws_mb_running` | 185.3 [185.1 - 185.6] n=10 | 185.3 [185.1 - 185.5] n=10 | 0 | +0.0 % |  |
| `B.data_import.app_ws_mb` | 119.1 [117 - 119.9] n=10 | 117.3 [116.1 - 118.9] n=10 | -1.8 | -1.5 % |  |
| `B.data_import.wall_s` | 1.482 [1.362 - 1.745] n=10 | 1.505 [1.398 - 1.634] n=10 | 0.0231 | +1.6 % |  |
| `B.data_load.app_cpu_s` | 0.6016 [0.5625 - 0.625] n=10 | 0.6094 [0.5625 - 0.6875] n=10 | 0.0078 | +1.3 % |  |
| `B.data_load.app_peak_ws_mb_running` | 185.3 [185.1 - 185.6] n=10 | 185.3 [185.1 - 185.5] n=10 | 0 | +0.0 % |  |
| `B.data_load.app_ws_mb` | 121.2 [120.2 - 121.5] n=10 | 120.9 [120.1 - 122.9] n=10 | -0.3 | -0.2 % |  |
| `B.data_load.r_cpu_s` | 0.695 [0.656 - 0.734] n=10 | 0.6875 [0.641 - 0.859] n=10 | -0.0075 | -1.1 % |  |
| `B.data_load.r_peak_ws_mb_running` | 93.15 [93 - 93.4] n=10 | 93.15 [93 - 93.4] n=10 | 0 | +0.0 % |  |
| `B.data_load.r_ws_mb` | 84.75 [84.1 - 85.3] n=10 | 84.75 [84.2 - 85.4] n=10 | 0 | +0.0 % |  |
| `B.data_load.wall_s` | 1.308 [1.242 - 1.356] n=10 | 1.304 [1.231 - 1.534] n=10 | -0.004 | -0.3 % |  |
| `B.design_engine_10.app_cpu_s` | 0.4375 [0.3906 - 0.5] n=10 | 0.4531 [0.3906 - 0.5312] n=10 | 0.0156 | +3.6 % |  |
| `B.design_engine_10.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.design_engine_10.app_ws_mb` | 258.4 [252.6 - 265.7] n=10 | 258.6 [254.2 - 264.1] n=10 | 0.15 | +0.1 % |  |
| `B.design_engine_10.r_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.design_engine_10.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.design_engine_10.r_ws_mb` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.design_engine_10.wall_s` | 0.4889 [0.4696 - 0.5212] n=10 | 0.5011 [0.4713 - 0.5919] n=10 | 0.0123 | +2.5 % |  |
| `B.export.app_cpu_s` | 3.258 [3.125 - 3.469] n=10 | 3.406 [3.141 - 3.828] n=10 | 0.1485 | +4.6 % |  |
| `B.export.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.export.app_ws_mb` | 167.7 [167.3 - 168.4] n=10 | 167.6 [166.1 - 169.5] n=10 | -0.1 | -0.1 % |  |
| `B.export.r_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.export.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.export.r_ws_mb` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.export.wall_s` | 3.64 [3.503 - 3.816] n=10 | 3.736 [3.522 - 4.344] n=10 | 0.09595 | +2.6 % |  |
| `B.fit.anova_oneway.app_cpu_s` | 0.0312 [0.0156 - 0.0469] n=10 | 0.0469 [0.0312 - 0.0625] n=10 | 0.0157 | +50.3 % |  |
| `B.fit.anova_oneway.app_peak_ws_mb_running` | 185.3 [185.1 - 185.6] n=10 | 185.3 [185.1 - 185.5] n=10 | 0 | +0.0 % |  |
| `B.fit.anova_oneway.app_ws_mb` | 121.5 [119.9 - 123.4] n=10 | 120.2 [119.7 - 122.9] n=10 | -1.25 | -1.0 % |  |
| `B.fit.anova_oneway.r_cpu_s` | 2.796 [2.672 - 3.485] n=10 | 2.883 [2.641 - 3.172] n=10 | 0.086 | +3.1 % |  |
| `B.fit.anova_oneway.r_peak_ws_mb_running` | 394.4 [393.6 - 396.2] n=10 | 394.3 [392.9 - 396.3] n=10 | -0.1 | -0.0 % |  |
| `B.fit.anova_oneway.r_ws_mb` | 364.4 [363.5 - 369.7] n=10 | 364.2 [363.3 - 368.9] n=10 | -0.15 | -0.0 % |  |
| `B.fit.anova_oneway.wall_s` | 2.844 [2.704 - 3.641] n=10 | 2.928 [2.672 - 3.249] n=10 | 0.0847 | +3.0 % |  |
| `B.fit.anova_welch.app_cpu_s` | 0.0312 [0.0156 - 0.0469] n=10 | 0.0312 [0.0156 - 0.0469] n=10 | 0 | +0.0 % |  |
| `B.fit.anova_welch.app_peak_ws_mb_running` | 185.3 [185.1 - 185.6] n=10 | 185.3 [185.1 - 185.5] n=10 | 0 | +0.0 % |  |
| `B.fit.anova_welch.app_ws_mb` | 121.2 [120.2 - 123.2] n=10 | 123.2 [120.7 - 125] n=10 | 1.9 | +1.6 % |  |
| `B.fit.anova_welch.r_cpu_s` | 0.1175 [0.109 - 0.156] n=10 | 0.1095 [0.109 - 0.156] n=10 | -0.008 | -6.8 % |  |
| `B.fit.anova_welch.r_peak_ws_mb_running` | 457.7 [456.8 - 458.3] n=10 | 457.6 [457 - 458.4] n=10 | -0.15 | -0.0 % |  |
| `B.fit.anova_welch.r_ws_mb` | 457.7 [456.8 - 458.3] n=10 | 457.6 [457 - 458.4] n=10 | -0.15 | -0.0 % |  |
| `B.fit.anova_welch.wall_s` | 0.1527 [0.1418 - 0.2015] n=10 | 0.1512 [0.145 - 0.1856] n=10 | -0.0014 | -0.9 % |  |
| `B.fit.binom_exact.app_cpu_s` | 0.0312 [0.0312 - 0.0469] n=10 | 0.0312 [0.0156 - 0.0469] n=10 | 0 | +0.0 % |  |
| `B.fit.binom_exact.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.fit.binom_exact.app_ws_mb` | 153.3 [152.7 - 155.2] n=10 | 152.3 [151.5 - 155.6] n=10 | -1 | -0.7 % |  |
| `B.fit.binom_exact.r_cpu_s` | 0.047 [0.046 - 0.063] n=10 | 0.047 [0.032 - 0.062] n=10 | 0 | +0.0 % |  |
| `B.fit.binom_exact.r_peak_ws_mb_running` | 530.5 [527.9 - 534.2] n=10 | 530.6 [528.7 - 535.1] n=10 | 0.1 | +0.0 % |  |
| `B.fit.binom_exact.r_ws_mb` | 442 [441.3 - 442.8] n=10 | 442.2 [441.1 - 443] n=10 | 0.2 | +0.0 % |  |
| `B.fit.binom_exact.wall_s` | 0.0858 [0.0726 - 0.1] n=10 | 0.0782 [0.0738 - 0.0838] n=10 | -0.0076 | -8.9 % |  |
| `B.fit.boot_mean.app_cpu_s` | 0.0312 [0.0156 - 0.0469] n=10 | 0.0312 [0.0156 - 0.0312] n=10 | 0 | +0.0 % |  |
| `B.fit.boot_mean.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.fit.boot_mean.app_ws_mb` | 153.5 [152.9 - 155.4] n=10 | 152.4 [151.6 - 156.1] n=10 | -1.05 | -0.7 % |  |
| `B.fit.boot_mean.r_cpu_s` | 12.41 [11.98 - 14.08] n=10 | 12.57 [12.27 - 12.98] n=10 | 0.1645 | +1.3 % |  |
| `B.fit.boot_mean.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.fit.boot_mean.r_ws_mb` | 481.3 [480.2 - 482.5] n=10 | 480.3 [479.8 - 482.4] n=10 | -1 | -0.2 % |  |
| `B.fit.boot_mean.wall_s` | 12.48 [12.02 - 14.76] n=10 | 12.65 [12.31 - 13.1] n=10 | 0.1674 | +1.3 % |  |
| `B.fit.cor_pair.app_cpu_s` | 0.0469 [0.0312 - 0.0469] n=10 | 0.0469 [0.0312 - 0.0469] n=10 | 0 | +0.0 % |  |
| `B.fit.cor_pair.app_peak_ws_mb_running` | 185.3 [185.1 - 185.6] n=10 | 185.3 [185.1 - 185.5] n=10 | 0 | +0.0 % |  |
| `B.fit.cor_pair.app_ws_mb` | 121.5 [120.2 - 123.4] n=10 | 120.7 [119.8 - 124.2] n=10 | -0.85 | -0.7 % |  |
| `B.fit.cor_pair.r_cpu_s` | 0.0155 [0.015 - 0.016] n=10 | 0.015 [0 - 0.016] n=10 | -0.0005 | -3.2 % |  |
| `B.fit.cor_pair.r_peak_ws_mb_running` | 394.4 [393.6 - 396.2] n=10 | 394.3 [392.9 - 396.3] n=10 | -0.1 | -0.0 % |  |
| `B.fit.cor_pair.r_ws_mb` | 370.1 [365.7 - 371] n=10 | 369.3 [368.7 - 371] n=10 | -0.8 | -0.2 % |  |
| `B.fit.cor_pair.wall_s` | 0.0558 [0.0524 - 0.0625] n=10 | 0.05665 [0.0524 - 0.0679] n=10 | 0.00085 | +1.5 % |  |
| `B.fit.equivalence_tost.app_cpu_s` | 0.2188 [0.2031 - 0.2812] n=10 | 0.2188 [0.2031 - 0.2344] n=10 | 0 | +0.0 % |  |
| `B.fit.equivalence_tost.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.fit.equivalence_tost.app_ws_mb` | 154.2 [153.6 - 155.4] n=10 | 152.1 [151.4 - 155.6] n=10 | -2.15 | -1.4 % |  |
| `B.fit.equivalence_tost.r_cpu_s` | 0.0315 [0.031 - 0.047] n=10 | 0.031 [0.031 - 0.046] n=10 | -0.0005 | -1.6 % |  |
| `B.fit.equivalence_tost.r_peak_ws_mb_running` | 530.5 [527.9 - 534.2] n=10 | 530.6 [528.7 - 535.1] n=10 | 0.1 | +0.0 % |  |
| `B.fit.equivalence_tost.r_ws_mb` | 525.4 [524.8 - 528.4] n=10 | 527 [524.8 - 528.5] n=10 | 1.6 | +0.3 % |  |
| `B.fit.equivalence_tost.wall_s` | 0.2531 [0.2407 - 0.3906] n=10 | 0.2492 [0.2358 - 0.2722] n=10 | -0.00385 | -1.5 % |  |
| `B.fit.glm_gamma.app_cpu_s` | 0.0469 [0.0312 - 0.0469] n=10 | 0.0469 [0.0312 - 0.0469] n=10 | 0 | +0.0 % |  |
| `B.fit.glm_gamma.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.fit.glm_gamma.app_ws_mb` | 154.4 [153.9 - 155.3] n=10 | 153.1 [152.2 - 156.6] n=10 | -1.25 | -0.8 % |  |
| `B.fit.glm_gamma.r_cpu_s` | 1.195 [1.172 - 1.406] n=10 | 1.235 [1.172 - 1.391] n=10 | 0.0395 | +3.3 % |  |
| `B.fit.glm_gamma.r_peak_ws_mb_running` | 529.6 [527.9 - 534.2] n=10 | 530.1 [527.2 - 535.1] n=10 | 0.5 | +0.1 % |  |
| `B.fit.glm_gamma.r_ws_mb` | 493.3 [492.3 - 494.6] n=10 | 493.5 [493 - 494.5] n=10 | 0.25 | +0.1 % |  |
| `B.fit.glm_gamma.wall_s` | 1.256 [1.23 - 1.546] n=10 | 1.29 [1.248 - 1.477] n=10 | 0.03405 | +2.7 % |  |
| `B.fit.glm_poisson.app_cpu_s` | 0.8906 [0.75 - 1.188] n=10 | 0.8828 [0.7344 - 0.9844] n=10 | -0.0078 | -0.9 % |  |
| `B.fit.glm_poisson.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.fit.glm_poisson.app_ws_mb` | 153.3 [152.8 - 154.3] n=10 | 153 [152.1 - 156.2] n=10 | -0.3 | -0.2 % |  |
| `B.fit.glm_poisson.r_cpu_s` | 1.36 [1.313 - 1.672] n=10 | 1.36 [1.313 - 1.562] n=10 | 0 | +0.0 % |  |
| `B.fit.glm_poisson.r_peak_ws_mb_running` | 490.7 [489.7 - 491.7] n=10 | 490.8 [489.6 - 490.9] n=10 | 0.05 | +0.0 % |  |
| `B.fit.glm_poisson.r_ws_mb` | 487.1 [486.1 - 488.5] n=10 | 487.4 [485.9 - 488.7] n=10 | 0.2 | +0.0 % |  |
| `B.fit.glm_poisson.wall_s` | 2.278 [2.215 - 2.967] n=10 | 2.376 [2.195 - 2.655] n=10 | 0.0981 | +4.3 % |  |
| `B.fit.kruskal_wallis.app_cpu_s` | 0.0625 [0.0312 - 0.125] n=10 | 0.0547 [0.0469 - 0.0625] n=10 | -0.0078 | -12.5 % |  |
| `B.fit.kruskal_wallis.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.fit.kruskal_wallis.app_ws_mb` | 154.4 [154 - 155.4] n=10 | 153.2 [152.7 - 156.8] n=10 | -1.25 | -0.8 % |  |
| `B.fit.kruskal_wallis.r_cpu_s` | 0.672 [0.656 - 0.719] n=10 | 0.4535 [0.437 - 0.5] n=10 | -0.2185 | -32.5 % |  |
| `B.fit.kruskal_wallis.r_peak_ws_mb_running` | 530.5 [527.9 - 534.2] n=10 | 530.6 [528.7 - 535.1] n=10 | 0.1 | +0.0 % |  |
| `B.fit.kruskal_wallis.r_ws_mb` | 501.8 [501.1 - 504.7] n=10 | 504.1 [501.2 - 506.3] n=10 | 2.3 | +0.5 % |  |
| `B.fit.kruskal_wallis.wall_s` | 0.7198 [0.7143 - 1.219] n=10 | 0.509 [0.4868 - 0.5994] n=10 | -0.2108 | -29.3 % |  |
| `B.fit.lm.app_cpu_s` | 0.0625 [0.0625 - 0.0781] n=10 | 0.0625 [0.0469 - 0.0781] n=10 | 0 | +0.0 % |  |
| `B.fit.lm.app_peak_ws_mb_running` | 185.3 [185.1 - 185.6] n=10 | 185.3 [185.1 - 185.5] n=10 | 0 | +0.0 % |  |
| `B.fit.lm.app_ws_mb` | 121.2 [120.2 - 124.1] n=10 | 121.2 [120.2 - 124.2] n=10 | 0 | +0.0 % |  |
| `B.fit.lm.r_cpu_s` | 55.21 [54.27 - 56.23] n=10 | 55.44 [54.23 - 57.75] n=10 | 0.227 | +0.4 % |  |
| `B.fit.lm.r_peak_ws_mb_running` | 448.4 [447.4 - 449.5] n=10 | 448.1 [447.3 - 449.7] n=10 | -0.3 | -0.1 % |  |
| `B.fit.lm.r_ws_mb` | 436.4 [435.5 - 437.1] n=10 | 436.6 [436 - 437] n=10 | 0.15 | +0.0 % |  |
| `B.fit.lm.wall_s` | 55.95 [54.61 - 56.94] n=10 | 56.15 [54.5 - 59.05] n=10 | 0.2024 | +0.4 % |  |
| `B.fit.lm_robust.app_cpu_s` | 0.0469 [0.0469 - 0.0781] n=10 | 0.0469 [0.0469 - 0.0625] n=10 | 0 | +0.0 % |  |
| `B.fit.lm_robust.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.fit.lm_robust.app_ws_mb` | 154.4 [154 - 155.4] n=10 | 153.2 [152.7 - 156.8] n=10 | -1.25 | -0.8 % |  |
| `B.fit.lm_robust.r_cpu_s` | 0.242 [0.203 - 0.328] n=10 | 0.2265 [0.187 - 0.297] n=10 | -0.0155 | -6.4 % |  |
| `B.fit.lm_robust.r_peak_ws_mb_running` | 529.6 [527.9 - 534.2] n=10 | 530.1 [527.2 - 535.1] n=10 | 0.5 | +0.1 % |  |
| `B.fit.lm_robust.r_ws_mb` | 513.9 [513.1 - 517.8] n=10 | 514.2 [494.7 - 517.3] n=10 | 0.3 | +0.1 % |  |
| `B.fit.lm_robust.wall_s` | 0.2971 [0.2768 - 0.6618] n=10 | 0.2901 [0.2771 - 0.381] n=10 | -0.007 | -2.4 % |  |
| `B.fit.mann_whitney.app_cpu_s` | 0.0469 [0.0312 - 0.0625] n=10 | 0.0469 [0.0312 - 0.0469] n=10 | 0 | +0.0 % |  |
| `B.fit.mann_whitney.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.fit.mann_whitney.app_ws_mb` | 154.4 [154 - 155.4] n=10 | 152.2 [151.8 - 155.8] n=10 | -2.25 | -1.5 % |  |
| `B.fit.mann_whitney.r_cpu_s` | 0.5625 [0.5 - 0.937] n=10 | 0.5705 [0.546 - 0.687] n=10 | 0.008 | +1.4 % |  |
| `B.fit.mann_whitney.r_peak_ws_mb_running` | 530.5 [527.9 - 534.2] n=10 | 530.6 [528.7 - 535.1] n=10 | 0.1 | +0.0 % |  |
| `B.fit.mann_whitney.r_ws_mb` | 449.1 [441.5 - 456.5] n=10 | 448.7 [446.5 - 450.8] n=10 | -0.4 | -0.1 % |  |
| `B.fit.mann_whitney.wall_s` | 0.6065 [0.5486 - 1.567] n=10 | 0.6237 [0.5859 - 0.7527] n=10 | 0.0172 | +2.8 % |  |
| `B.fit.t_welch.app_cpu_s` | 0.0469 [0.0312 - 0.0625] n=10 | 0.0547 [0.0312 - 0.0781] n=10 | 0.0078 | +16.6 % |  |
| `B.fit.t_welch.app_peak_ws_mb_running` | 185.3 [185.1 - 185.6] n=10 | 185.3 [185.1 - 185.5] n=10 | 0 | +0.0 % |  |
| `B.fit.t_welch.app_ws_mb` | 121 [119.7 - 123.4] n=10 | 120.5 [119.6 - 124] n=10 | -0.4 | -0.3 % |  |
| `B.fit.t_welch.r_cpu_s` | 0.172 [0.156 - 0.203] n=10 | 0.172 [0.14 - 0.219] n=10 | 0 | +0.0 % |  |
| `B.fit.t_welch.r_peak_ws_mb_running` | 124.2 [123.9 - 124.5] n=10 | 124.2 [123.8 - 124.4] n=10 | -0.1 | -0.1 % |  |
| `B.fit.t_welch.r_ws_mb` | 110.3 [110.1 - 110.6] n=10 | 110.2 [110 - 110.5] n=10 | -0.05 | -0.0 % |  |
| `B.fit.t_welch.wall_s` | 0.2228 [0.2046 - 0.2686] n=10 | 0.228 [0.2065 - 0.3016] n=10 | 0.00515 | +2.3 % |  |
| `B.import_modules.app_cpu_s` | 0.4453 [0.3906 - 0.625] n=10 | 0.4453 [0.3281 - 0.5625] n=10 | 0 | +0.0 % |  |
| `B.import_modules.app_peak_ws_mb_running` | 79.35 [79.2 - 79.6] n=10 | 79.35 [79.2 - 79.7] n=10 | 0 | +0.0 % |  |
| `B.import_modules.app_ws_mb` | 79.35 [79.2 - 79.6] n=10 | 79.35 [79.2 - 79.7] n=10 | 0 | +0.0 % |  |
| `B.import_modules.wall_s` | 0.5814 [0.5532 - 0.8803] n=10 | 0.6075 [0.5674 - 0.6514] n=10 | 0.02605 | +4.5 % |  |
| `B.interpreter_start_s` | 0.1115 [0.097 - 0.122] n=10 | 0.118 [0.11 - 0.125] n=10 | 0.0065 | +5.8 % |  |
| `B.process.app_cpu_s` | 8.695 [8.5 - 9.703] n=10 | 9.11 [8.469 - 9.641] n=10 | 0.4145 | +4.8 % |  |
| `B.process.app_peak_ws_mb` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.process.job_cpu_s` | 95.93 [93.98 - 100.6] n=10 | 96.84 [93.86 - 100.9] n=10 | 0.914 | +1.0 % |  |
| `B.process.r_cpu_s` | 86.9 [85.3 - 90.67] n=10 | 87.84 [85.2 - 91.31] n=10 | 0.9365 | +1.1 % |  |
| `B.process.r_peak_ws_mb` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.process.wall_s` | 97.83 [95.28 - 103] n=10 | 98.5 [95.16 - 103.6] n=10 | 0.6725 | +0.7 % |  |
| `B.project_open.app_cpu_s` | 0.0312 [0.0156 - 0.0469] n=10 | 0.0312 [0.0312 - 0.0938] n=10 | 0 | +0.0 % |  |
| `B.project_open.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.project_open.app_ws_mb` | 245.4 [241.6 - 251.7] n=10 | 246.1 [242 - 251.3] n=10 | 0.7 | +0.3 % |  |
| `B.project_open.r_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.project_open.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.project_open.r_ws_mb` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.project_open.wall_s` | 0.02915 [0.0264 - 0.0321] n=10 | 0.0294 [0.0272 - 0.0345] n=10 | 0.00025 | +0.9 % |  |
| `B.project_save_x4.app_cpu_s` | 0.5938 [0.5469 - 0.8438] n=10 | 0.6172 [0.5781 - 0.7031] n=10 | 0.0234 | +3.9 % |  |
| `B.project_save_x4.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.project_save_x4.app_ws_mb` | 236.6 [231.8 - 240.6] n=10 | 235.1 [231 - 241.5] n=10 | -1.45 | -0.6 % |  |
| `B.project_save_x4.r_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.project_save_x4.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.project_save_x4.r_ws_mb` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.project_save_x4.wall_s` | 0.7139 [0.6843 - 0.8319] n=10 | 0.7169 [0.6732 - 0.848] n=10 | 0.00305 | +0.4 % |  |
| `B.r_worker_start.app_cpu_s` | 0 [0 - 0.0156] n=10 | 0 [0 - 0.0156] n=10 | 0 | - |  |
| `B.r_worker_start.app_peak_ws_mb_running` | 185.3 [185.1 - 185.6] n=10 | 185.3 [185.1 - 185.5] n=10 | 0 | +0.0 % |  |
| `B.r_worker_start.app_ws_mb` | 119.2 [117.2 - 120.1] n=10 | 117.4 [116.3 - 119] n=10 | -1.75 | -1.5 % |  |
| `B.r_worker_start.wall_s` | 0.1997 [0.1775 - 0.2148] n=10 | 0.1991 [0.1838 - 0.2329] n=10 | -0.0006 | -0.3 % |  |
| `B.r_worker_stop.app_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.r_worker_stop.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.r_worker_stop.app_ws_mb` | 153.5 [152.9 - 155.4] n=10 | 152.4 [151.6 - 156.1] n=10 | -1.05 | -0.7 % |  |
| `B.r_worker_stop.r_cpu_s` | 0.0395 [0.031 - 0.047] n=10 | 0.032 [0.031 - 0.062] n=10 | -0.0075 | -19.0 % |  |
| `B.r_worker_stop.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.r_worker_stop.r_ws_mb` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.r_worker_stop.wall_s` | 0.03845 [0.0362 - 0.0467] n=10 | 0.0378 [0.0362 - 0.0407] n=10 | -0.00065 | -1.7 % |  |
| `B.replay_direct.anova_oneway.r_cpu_s` | 3.492 [3.188 - 3.812] n=10 | 3.508 [3.203 - 3.797] n=10 | 0.0155 | +0.4 % |  |
| `B.replay_direct.anova_oneway.r_peak_ws_mb` | 349.6 [348.6 - 350.7] n=10 | 349.8 [348.7 - 351.6] n=10 | 0.15 | +0.0 % |  |
| `B.replay_direct.anova_oneway.wall_s` | 3.571 [3.243 - 3.852] n=10 | 3.569 [3.241 - 3.916] n=10 | -0.0015 | -0.0 % |  |
| `B.replay_direct.anova_welch.r_cpu_s` | 1.375 [1.281 - 1.484] n=10 | 1.422 [1.328 - 1.703] n=10 | 0.047 | +3.4 % |  |
| `B.replay_direct.anova_welch.r_peak_ws_mb` | 264.6 [264.4 - 267.7] n=10 | 264.6 [264.2 - 268] n=10 | 0.1 | +0.0 % |  |
| `B.replay_direct.anova_welch.wall_s` | 1.371 [1.317 - 1.522] n=10 | 1.448 [1.37 - 1.725] n=10 | 0.0765 | +5.6 % |  |
| `B.replay_direct.cor_pair.r_cpu_s` | 0.391 [0.375 - 0.531] n=10 | 0.3985 [0.391 - 0.531] n=10 | 0.0075 | +1.9 % |  |
| `B.replay_direct.cor_pair.r_peak_ws_mb` | 85.7 [85.6 - 85.8] n=10 | 85.7 [85.6 - 85.8] n=10 | 0 | +0.0 % |  |
| `B.replay_direct.cor_pair.wall_s` | 0.434 [0.407 - 0.561] n=10 | 0.459 [0.407 - 0.562] n=10 | 0.025 | +5.8 % |  |
| `B.replay_direct.t_welch.r_cpu_s` | 0.4765 [0.469 - 0.594] n=10 | 0.484 [0.453 - 0.578] n=10 | 0.0075 | +1.6 % |  |
| `B.replay_direct.t_welch.r_peak_ws_mb` | 129.4 [128.8 - 130.3] n=10 | 129 [128.8 - 130] n=10 | -0.4 | -0.3 % |  |
| `B.replay_direct.t_welch.wall_s` | 0.5105 [0.508 - 0.61] n=10 | 0.5355 [0.508 - 0.661] n=10 | 0.025 | +4.9 % |  |
| `B.replay_source.anova_oneway.r_cpu_s` | 3.321 [3.062 - 4.203] n=10 | 3.273 [3.156 - 3.75] n=10 | -0.047 | -1.4 % |  |
| `B.replay_source.anova_oneway.r_peak_ws_mb` | 349.4 [348.8 - 351.1] n=10 | 349.6 [348.7 - 351.5] n=10 | 0.25 | +0.1 % |  |
| `B.replay_source.anova_oneway.wall_s` | 3.372 [3.089 - 4.35] n=10 | 3.318 [3.194 - 3.85] n=10 | -0.0535 | -1.6 % |  |
| `B.replay_source.anova_welch.r_cpu_s` | 1.359 [1.312 - 1.672] n=10 | 1.398 [1.281 - 1.578] n=10 | 0.0395 | +2.9 % |  |
| `B.replay_source.anova_welch.r_peak_ws_mb` | 264.4 [264.2 - 267.2] n=10 | 264.6 [264.3 - 267.4] n=10 | 0.15 | +0.1 % |  |
| `B.replay_source.anova_welch.wall_s` | 1.42 [1.369 - 1.725] n=10 | 1.421 [1.369 - 1.622] n=10 | 0.0005 | +0.0 % |  |
| `B.replay_source.cor_pair.r_cpu_s` | 0.406 [0.375 - 0.5] n=10 | 0.414 [0.375 - 0.469] n=10 | 0.008 | +2.0 % |  |
| `B.replay_source.cor_pair.r_peak_ws_mb` | 85.6 [85.5 - 85.8] n=10 | 85.6 [85.5 - 85.8] n=10 | 0 | +0.0 % |  |
| `B.replay_source.cor_pair.wall_s` | 0.434 [0.407 - 0.61] n=10 | 0.459 [0.408 - 0.51] n=10 | 0.025 | +5.8 % |  |
| `B.replay_source.t_welch.r_cpu_s` | 0.5 [0.469 - 0.672] n=10 | 0.516 [0.453 - 0.594] n=10 | 0.016 | +3.2 % |  |
| `B.replay_source.t_welch.r_peak_ws_mb` | 129.5 [128.9 - 129.9] n=10 | 129.6 [129 - 130.2] n=10 | 0.1 | +0.1 % |  |
| `B.replay_source.t_welch.wall_s` | 0.5105 [0.509 - 0.663] n=10 | 0.51 [0.509 - 0.661] n=10 | -0.0005 | -0.1 % |  |
| `B.report.anova_oneway.app_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.anova_oneway.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.report.anova_oneway.app_ws_mb` | 153.6 [153 - 155.4] n=10 | 152.5 [151.6 - 156.1] n=10 | -1.05 | -0.7 % |  |
| `B.report.anova_oneway.r_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.anova_oneway.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.report.anova_oneway.r_ws_mb` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.anova_oneway.wall_s` | 0.0006 [0.0005 - 0.0008] n=10 | 0.0006 [0.0005 - 0.0007] n=10 | 0 | +0.0 % |  |
| `B.report.anova_welch.app_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0.0156] n=10 | 0 | - |  |
| `B.report.anova_welch.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.report.anova_welch.app_ws_mb` | 153.6 [153 - 155.4] n=10 | 152.5 [151.6 - 156.1] n=10 | -1.05 | -0.7 % |  |
| `B.report.anova_welch.r_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.anova_welch.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.report.anova_welch.r_ws_mb` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.anova_welch.wall_s` | 0.0006 [0.0006 - 0.0007] n=10 | 0.00065 [0.0006 - 0.0009] n=10 | 5e-05 | +8.3 % |  |
| `B.report.cor_pair.app_cpu_s` | 0 [0 - 0.0156] n=10 | 0 [0 - 0.0156] n=10 | 0 | - |  |
| `B.report.cor_pair.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.report.cor_pair.app_ws_mb` | 153.6 [153 - 155.4] n=10 | 152.5 [151.6 - 156.1] n=10 | -1.05 | -0.7 % |  |
| `B.report.cor_pair.r_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.cor_pair.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.report.cor_pair.r_ws_mb` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.cor_pair.wall_s` | 0.0054 [0.0052 - 0.0063] n=10 | 0.0057 [0.0052 - 0.0064] n=10 | 0.0003 | +5.6 % |  |
| `B.report.t_welch.app_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.t_welch.app_peak_ws_mb_running` | 297 [296.2 - 297.9] n=10 | 297.1 [296.4 - 300.4] n=10 | 0.15 | +0.1 % |  |
| `B.report.t_welch.app_ws_mb` | 153.6 [153 - 155.4] n=10 | 152.5 [151.6 - 156.1] n=10 | -1.05 | -0.7 % |  |
| `B.report.t_welch.r_cpu_s` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.t_welch.r_peak_ws_mb_running` | 530.9 [529.2 - 534.2] n=10 | 530.6 [529.3 - 535.1] n=10 | -0.25 | -0.0 % |  |
| `B.report.t_welch.r_ws_mb` | 0 [0 - 0] n=10 | 0 [0 - 0] n=10 | 0 | - |  |
| `B.report.t_welch.wall_s` | 0.0003 [0.0003 - 0.0004] n=10 | 0.0003 [0.0003 - 0.0003] n=10 | 0 | +0.0 % |  |
| `E.ata.ATA-001.app_cpu_s` | 0.7425 [0.688 - 0.906] n=10 | 0.7735 [0.656 - 0.859] n=10 | 0.031 | +4.2 % |  |
| `E.ata.ATA-001.app_peak_ws_mb` | 106.5 [105.9 - 107] n=10 | 106.6 [106.5 - 106.9] n=10 | 0.1 | +0.1 % |  |
| `E.ata.ATA-001.job_cpu_s` | 1.164 [1.109 - 1.625] n=10 | 1.196 [1.125 - 1.484] n=10 | 0.031 | +2.7 % |  |
| `E.ata.ATA-001.r_cpu_s` | 0.32 [0.281 - 0.469] n=10 | 0.32 [0.266 - 0.5] n=10 | 0 | +0.0 % |  |
| `E.ata.ATA-001.r_peak_ws_mb` | 76.6 [76.5 - 76.6] n=10 | 76.5 [76.4 - 76.6] n=10 | -0.1 | -0.1 % |  |
| `E.ata.ATA-001.wall_s` | 1.244 [1.167 - 1.574] n=10 | 1.244 [1.169 - 1.523] n=10 | 0.0005 | +0.0 % |  |
| `E.ata.ATA-003.app_cpu_s` | 0.742 [0.672 - 0.891] n=10 | 0.742 [0.703 - 0.797] n=10 | 0 | +0.0 % |  |
| `E.ata.ATA-003.app_peak_ws_mb` | 106.4 [106.1 - 106.6] n=10 | 106.7 [106.2 - 106.8] n=10 | 0.3 | +0.3 % |  |
| `E.ata.ATA-003.job_cpu_s` | 3.196 [3.047 - 3.609] n=10 | 3.157 [3 - 3.375] n=10 | -0.039 | -1.2 % |  |
| `E.ata.ATA-003.r_cpu_s` | 2.321 [2.188 - 2.562] n=10 | 2.266 [2.172 - 2.469] n=10 | -0.055 | -2.4 % |  |
| `E.ata.ATA-003.r_peak_ws_mb` | 268.1 [263.7 - 269] n=10 | 268.2 [264.7 - 268.8] n=10 | 0.1 | +0.0 % |  |
| `E.ata.ATA-003.wall_s` | 3.269 [2.992 - 3.6] n=10 | 3.168 [3.044 - 3.449] n=10 | -0.1005 | -3.1 % |  |
| `E.ata.ATA-004.app_cpu_s` | 0.742 [0.688 - 0.875] n=10 | 0.719 [0.672 - 0.828] n=10 | -0.023 | -3.1 % |  |
| `E.ata.ATA-004.app_peak_ws_mb` | 106.2 [105.7 - 106.9] n=10 | 106.5 [106.2 - 106.7] n=10 | 0.25 | +0.2 % |  |
| `E.ata.ATA-004.job_cpu_s` | 1.141 [1.062 - 1.312] n=10 | 1.078 [1.031 - 1.25] n=10 | -0.063 | -5.5 % |  |
| `E.ata.ATA-004.r_cpu_s` | 0.25 [0.234 - 0.297] n=10 | 0.234 [0.203 - 0.25] n=10 | -0.016 | -6.4 % |  |
| `E.ata.ATA-004.r_peak_ws_mb` | 73.4 [73.3 - 73.5] n=10 | 73.5 [73.3 - 73.5] n=10 | 0.1 | +0.1 % |  |
| `E.ata.ATA-004.wall_s` | 1.168 [1.068 - 1.324] n=10 | 1.143 [1.066 - 1.271] n=10 | -0.025 | -2.1 % |  |
| `E.ata.ATA-101.app_cpu_s` | 0.75 [0.703 - 0.797] n=10 | 0.734 [0.703 - 0.938] n=10 | -0.016 | -2.1 % |  |
| `E.ata.ATA-101.app_peak_ws_mb` | 106.2 [106.1 - 106.5] n=10 | 106.6 [106.4 - 106.8] n=10 | 0.35 | +0.3 % |  |
| `E.ata.ATA-101.job_cpu_s` | 2.101 [1.938 - 2.188] n=10 | 2.046 [1.922 - 2.594] n=10 | -0.055 | -2.6 % |  |
| `E.ata.ATA-101.r_cpu_s` | 1.196 [1.125 - 1.266] n=10 | 1.18 [1.125 - 1.641] n=10 | -0.0155 | -1.3 % |  |
| `E.ata.ATA-101.r_peak_ws_mb` | 229.6 [229.4 - 230.5] n=10 | 229.9 [229.5 - 230.8] n=10 | 0.2 | +0.1 % |  |
| `E.ata.ATA-101.wall_s` | 2.133 [2.029 - 2.232] n=10 | 2.082 [2.029 - 2.745] n=10 | -0.051 | -2.4 % |  |
| `E.ata.ATA-113.app_cpu_s` | 0.7265 [0.641 - 0.938] n=10 | 0.7265 [0.703 - 0.953] n=10 | 0 | +0.0 % |  |
| `E.ata.ATA-113.app_peak_ws_mb` | 106.3 [106.1 - 106.6] n=10 | 106.7 [106.1 - 106.9] n=10 | 0.35 | +0.3 % |  |
| `E.ata.ATA-113.job_cpu_s` | 3.165 [2.969 - 3.547] n=10 | 3.133 [2.953 - 3.906] n=10 | -0.0315 | -1.0 % |  |
| `E.ata.ATA-113.r_cpu_s` | 2.312 [2.156 - 2.5] n=10 | 2.266 [2.125 - 2.812] n=10 | -0.047 | -2.0 % |  |
| `E.ata.ATA-113.r_peak_ws_mb` | 268.1 [263.7 - 268.9] n=10 | 268.1 [263.4 - 268.9] n=10 | -0.05 | -0.0 % |  |
| `E.ata.ATA-113.wall_s` | 3.271 [3.042 - 3.599] n=10 | 3.192 [2.987 - 3.954] n=10 | -0.079 | -2.4 % |  |
| `E.gui.app_peak_ws_mb` | 187 [186.8 - 187.6] n=10 | 186.9 [186.7 - 188.2] n=10 | -0.05 | -0.0 % |  |
| `E.gui.first_window_s` | 4.238 [4.01 - 4.885] n=10 | 4.058 [3.807 - 4.675] n=10 | -0.18 | -4.2 % |  |
| `E.selftest.app_cpu_s` | 0.633 [0.594 - 0.766] n=10 | 0.672 [0.594 - 0.812] n=10 | 0.039 | +6.2 % |  |
| `E.selftest.app_peak_ws_mb` | 87.7 [87.4 - 87.9] n=10 | 87.7 [87.2 - 88.1] n=10 | 0 | +0.0 % |  |
| `E.selftest.job_cpu_s` | 1.07 [0.953 - 1.312] n=10 | 1.086 [0.953 - 1.297] n=10 | 0.0155 | +1.4 % |  |
| `E.selftest.r_cpu_s` | 0.312 [0.297 - 0.406] n=10 | 0.297 [0.281 - 0.406] n=10 | -0.015 | -4.8 % |  |
| `E.selftest.r_peak_ws_mb` | 78 [77.9 - 78.2] n=10 | 78 [77.9 - 78.2] n=10 | 0 | +0.0 % |  |
| `E.selftest.wall_s` | 1.095 [1.018 - 1.32] n=10 | 1.119 [1.068 - 1.372] n=10 | 0.025 | +2.3 % |  |
| `K.60.cancel_latency_s` | 1.62 [1.05 - 1.74] n=10 | 1.525 [1.29 - 1.6] n=10 | -0.095 | -5.9 % |  |
| `K.61.identity_cold_s` | 0.008 [0.006 - 0.017] n=10 | 0.012 [0.006 - 0.013] n=10 | 0.004 | +50.0 % |  |
| `K.61.identity_warm_ms` | 0.85 [0.78 - 1.58] n=10 | 0.85 [0.78 - 1.07] n=10 | 0 | +0.0 % |  |
| `K.61.load_s` | 1.73 [1.63 - 1.95] n=10 | 1.79 [1.67 - 1.99] n=10 | 0.06 | +3.5 % |  |
| `K.61.peak_memory_mb` | 238.9 [237.7 - 240.1] n=10 | 240.2 [239.2 - 241.2] n=10 | 1.3 | +0.5 % |  |
| `K.61.search_wall_s` | 48.8 [45 - 50.5] n=10 | 47.85 [45.9 - 55.8] n=10 | -0.95 | -1.9 % |  |
| `K.A3.cancel_latency_s` | 0.53 [0.45 - 0.66] n=10 | 0.565 [0.47 - 0.65] n=10 | 0.035 | +6.6 % |  |
| `K.A3.large_open_s` | 0.02 [0.02 - 0.02] n=10 | 0.02 [0.02 - 0.03] n=10 | 0 | +0.0 % |  |
| `K.A3.large_save_s` | 0.18 [0.16 - 0.22] n=10 | 0.17 [0.16 - 0.22] n=10 | -0.01 | -5.6 % |  |
| `K.A3.reopen_cycle_s` | 0.052 [0.05 - 0.062] n=10 | 0.052 [0.05 - 0.063] n=10 | 0 | +0.0 % |  |
| `K.B1.replay_direct_s` | 2.799 [2.602 - 3.174] n=10 | 2.944 [2.722 - 3.665] n=10 | 0.145 | +5.2 % |  |
| `K.B1.replay_source_s` | 2.697 [2.614 - 3.017] n=10 | 2.987 [2.674 - 3.64] n=10 | 0.29 | +10.8 % |  |
| `K.case_s.60` | 17.5 [16.4 - 18.5] n=10 | 17.1 [16.6 - 18.3] n=10 | -0.4 | -2.3 % |  |
| `K.case_s.61` | 52.65 [48.5 - 54.4] n=10 | 51.65 [49.5 - 60.3] n=10 | -1 | -1.9 % |  |
| `K.case_s.A3` | 12.4 [11.9 - 13.1] n=10 | 12.2 [11.8 - 14.7] n=10 | -0.2 | -1.6 % |  |
| `K.case_s.B1` | 35.5 [33.3 - 37.7] n=10 | 36.85 [34.5 - 40.9] n=10 | 1.35 | +3.8 % |  |
| `K.kit.app_cpu_s` | 17.25 [16.52 - 18.61] n=10 | 17.77 [16.58 - 19.73] n=10 | 0.516 | +3.0 % |  |
| `K.kit.app_peak_ws_mb` | 349.4 [337.3 - 352.4] n=10 | 349.5 [337.9 - 351.8] n=10 | 0.2 | +0.1 % |  |
| `K.kit.job_cpu_s` | 130.1 [122 - 133.8] n=10 | 129.8 [124.4 - 144.6] n=10 | -0.32 | -0.2 % |  |
| `K.kit.r_cpu_s` | 112 [104.2 - 115.4] n=10 | 111.1 [106.7 - 123.9] n=10 | -0.915 | -0.8 % |  |
| `K.kit.r_peak_ws_mb` | 473.1 [471.8 - 477.3] n=10 | 473.4 [470.9 - 476.8] n=10 | 0.25 | +0.1 % |  |
| `K.kit.wall_s` | 120.2 [112.5 - 124.2] n=10 | 120.1 [114.7 - 136.5] n=10 | -0.076 | -0.1 % |  |

## Numerical and identity results

Tables: compared between artifacts (IDENTICAL, or same values on every common table/column cell when a corrected candidate added columns/notes, or MISMATCH). Oracle: each base-R oracle value (session.json) must appear among the app's result cells (relative 1e-9). Stable = the same value in every repeat.

- `B.app_version`: stable {'beta2': True, 'beta3': True}; values {"beta2": "1.4.0 beta.2", "beta3": "1.4.0 beta.3"}; equal False
- `B.design_min_n`: stable {'beta2': True, 'beta3': True}; values {"beta2": {"one_t": 90, "paired_t": 90, "two_t": 176, "one_prop": 194, "two_prop": 388, "correlation": 194, "anova": 492, "regression_overall": 263, "regression_incremental": 325, "chi_square": 273}, "beta3": {"one_t": 90, "paired_t": 90, "two_t": 176, "one_prop": 194, "two_prop": 388, "correlation"; equal True
- `B.fixture_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "188e284312b46f6e57c94467a7be263e125de8431779d70add10fda145d8df11", "beta3": "188e284312b46f6e57c94467a7be263e125de8431779d70add10fda145d8df11"}; equal True
- `B.project_reopened`: stable {'beta2': True, 'beta3': True}; values {"beta2": {"results": 13, "rows": 100000}, "beta3": {"results": 13, "rows": 100000}}; equal True
- `B.replay_direct.anova_oneway.ok`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `B.replay_direct.anova_welch.ok`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `B.replay_direct.cor_pair.ok`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `B.replay_direct.t_welch.ok`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `B.replay_source.anova_oneway.ok`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `B.replay_source.anova_welch.ok`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `B.replay_source.cor_pair.ok`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `B.replay_source.t_welch.ok`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `B.result.anova_oneway.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.anova_oneway.tables`: stable {'beta2': True, 'beta3': True}; between artifacts: IDENTICAL (88 cells); oracle: {'beta2': {'F': True, 'df1': True, 'df2': True}, 'beta3': {'F': True, 'df1': True, 'df2': True}}
- `B.result.anova_oneway.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "7a42a8123368f69ca822d8e760ea944b1a2f34ba4aaff81f66768d8143c8cb5b", "beta3": "7a42a8123368f69ca822d8e760ea944b1a2f34ba4aaff81f66768d8143c8cb5b"}; equal True
- `B.result.anova_welch.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.anova_welch.tables`: stable {'beta2': True, 'beta3': True}; between artifacts: IDENTICAL (96 cells); oracle: {'beta2': {'F': True, 'df1': True, 'df2': True}, 'beta3': {'F': True, 'df1': True, 'df2': True}}
- `B.result.anova_welch.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "4aed9e9f2eca80a2c0268ee7249cef5433f0a01ddd0acf89495f4c19c504ddb7", "beta3": "4aed9e9f2eca80a2c0268ee7249cef5433f0a01ddd0acf89495f4c19c504ddb7"}; equal True
- `B.result.binom_exact.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.binom_exact.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "48b6dfe5c0c5a90da061e29fa5c3797778390bce3117383b9733165f4773f587", "beta3": "48b6dfe5c0c5a90da061e29fa5c3797778390bce3117383b9733165f4773f587"}; equal True
- `B.result.boot_mean.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.boot_mean.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "558538b6662cb937b11dbe3c8f3e1253f9d621568e46d60d690669da9d503133", "beta3": "558538b6662cb937b11dbe3c8f3e1253f9d621568e46d60d690669da9d503133"}; equal True
- `B.result.cor_pair.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.cor_pair.tables`: stable {'beta2': True, 'beta3': True}; between artifacts: IDENTICAL (8 cells); oracle: {'beta2': {'r': True, 't': True, 'lo': True, 'hi': True}, 'beta3': {'r': True, 't': True, 'lo': True, 'hi': True}}
- `B.result.cor_pair.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "a96e2912f4b4d3c18aa004e537ccace8cea9667eb73c67787fdca26fcd9829d2", "beta3": "a96e2912f4b4d3c18aa004e537ccace8cea9667eb73c67787fdca26fcd9829d2"}; equal True
- `B.result.equivalence_tost.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.equivalence_tost.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "3e16cee29aacc3979e073131c151796867a932f0f86744253a1abf63249928be", "beta3": "3e16cee29aacc3979e073131c151796867a932f0f86744253a1abf63249928be"}; equal True
- `B.result.glm_gamma.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.glm_gamma.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "90fcee72ebec6d9f4b7424c4d50c8573837b9123a5720c78cc5ba6b9843d1cda", "beta3": "90fcee72ebec6d9f4b7424c4d50c8573837b9123a5720c78cc5ba6b9843d1cda"}; equal True
- `B.result.glm_poisson.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.glm_poisson.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "1b8300cbd3e029a475e3f8ec1411caa3092b2f5e6641abe1ac78c5f5ff82edf9", "beta3": "1b8300cbd3e029a475e3f8ec1411caa3092b2f5e6641abe1ac78c5f5ff82edf9"}; equal True
- `B.result.kruskal_wallis.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.kruskal_wallis.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "8e58d6d859e40883d33e09a4bb0e6c0cacfdb9aec6987d0ff69ec0445a789dc1", "beta3": "8e58d6d859e40883d33e09a4bb0e6c0cacfdb9aec6987d0ff69ec0445a789dc1"}; equal True
- `B.result.lm.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.lm.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "426143ae352cc82e31bcb44df221a39af6f6f9abef84eb70a7490de51e475241", "beta3": "426143ae352cc82e31bcb44df221a39af6f6f9abef84eb70a7490de51e475241"}; equal True
- `B.result.lm_robust.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "ok", "beta3": "ok"}; equal True
- `B.result.lm_robust.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "2092109b1efc2e3c8c3e92949efcdf6efa713bb5e05fd8d905cd73a910cb8320", "beta3": "2092109b1efc2e3c8c3e92949efcdf6efa713bb5e05fd8d905cd73a910cb8320"}; equal True
- `B.result.mann_whitney.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "warning", "beta3": "warning"}; equal True
- `B.result.mann_whitney.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "31d33d6cb53c0e360eeb92c44d883c8f4b0abec3bcca407d4e676f1bd4cf14d5", "beta3": "31d33d6cb53c0e360eeb92c44d883c8f4b0abec3bcca407d4e676f1bd4cf14d5"}; equal True
- `B.result.t_welch.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "warning", "beta3": "warning"}; equal True
- `B.result.t_welch.tables`: stable {'beta2': True, 'beta3': True}; between artifacts: IDENTICAL (32 cells); oracle: {'beta2': {'t': True, 'df': True, 'lo': True, 'hi': True}, 'beta3': {'t': True, 'df': True, 'lo': True, 'hi': True}}
- `B.result.t_welch.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "9f8ec65adbbaf858701196d76c91a572cad0f3eb728f7767194ba74f003d70a5", "beta3": "9f8ec65adbbaf858701196d76c91a572cad0f3eb728f7767194ba74f003d70a5"}; equal True
- `E.ata.ATA-001.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "exit 0 / COMPLETED / ok", "beta3": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-001.tables`: stable {'beta2': True, 'beta3': True}; between artifacts: IDENTICAL (32 cells)
- `E.ata.ATA-001.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "0c018df8b3f10371a1f23f6bf979027c598ac86b262bd1adc236509f6fda27be", "beta3": "0c018df8b3f10371a1f23f6bf979027c598ac86b262bd1adc236509f6fda27be"}; equal True
- `E.ata.ATA-003.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "exit 0 / COMPLETED / ok", "beta3": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-003.tables`: stable {'beta2': True, 'beta3': True}; between artifacts: IDENTICAL (58 cells)
- `E.ata.ATA-003.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "11f5dbe3f100f5f352edb8e9bdc5ae279f7140b30e4eebab5e3a5598c6560783", "beta3": "11f5dbe3f100f5f352edb8e9bdc5ae279f7140b30e4eebab5e3a5598c6560783"}; equal True
- `E.ata.ATA-004.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "exit 0 / COMPLETED / ok", "beta3": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-004.tables`: stable {'beta2': True, 'beta3': True}; between artifacts: IDENTICAL (8 cells)
- `E.ata.ATA-004.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "5b6c7390d8359d3f9ffc87536a87707eab61608f84e2d17db134b05c3f5de1e1", "beta3": "5b6c7390d8359d3f9ffc87536a87707eab61608f84e2d17db134b05c3f5de1e1"}; equal True
- `E.ata.ATA-101.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "exit 0 / COMPLETED / ok", "beta3": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-101.tables`: stable {'beta2': True, 'beta3': True}; between artifacts: IDENTICAL (59 cells)
- `E.ata.ATA-101.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "f2187b445d787c270c2ab3efc0ac566d12a125cb60eaa02cd417828c1fe57841", "beta3": "f2187b445d787c270c2ab3efc0ac566d12a125cb60eaa02cd417828c1fe57841"}; equal True
- `E.ata.ATA-113.status`: stable {'beta2': True, 'beta3': True}; values {"beta2": "exit 0 / COMPLETED / ok", "beta3": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-113.tables`: stable {'beta2': True, 'beta3': True}; between artifacts: IDENTICAL (58 cells)
- `E.ata.ATA-113.tables_sha256`: stable {'beta2': True, 'beta3': True}; values {"beta2": "c0b82e01255f25e5aa4ee3945c26c6dffaa52bb835b3d763aa7af797df78ff89", "beta3": "c0b82e01255f25e5aa4ee3945c26c6dffaa52bb835b3d763aa7af797df78ff89"}; equal True
- `E.gui.clean_exit`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `E.gui.window_title`: stable {'beta2': True, 'beta3': True}; values {"beta2": "StatExplore 1.4.0", "beta3": "StatExplore 1.4.0"}; equal True
- `E.selftest.ok`: stable {'beta2': True, 'beta3': True}; values {"beta2": true, "beta3": true}; equal True
- `K.verdict`: stable {'beta2': True, 'beta3': True}; values {"beta2": {"overall": "PASS", "contract": "SX-ACC-1.4.0b2-1", "mode": "targeted", "checks": 49, "pass": 49, "fail": 0, "blocked": 0, "completed": ["60", "61", "A3", "B1"]}, "beta3": {"overall": "PASS", "contract": "SX-ACC-1.4.0b3-1", "mode": "targeted", "checks": 49, "pass": 49, "fail": 0, "blocked"; equal False

## Differences from the source harness tools/sx_bench140a3.py

* sx_bench140a3 imports the SOURCE tree in the venv interpreter; tier B executes the artifact's frozen bytecode and
libraries; tier E/K execute the artifact itself. Source timings are never relabelled as frozen.
* sx_bench140a3 times all repeats inside one python process (one R worker per repeat); here every repeat is a fresh
process (A and B interleaved), so every repeat includes cold module import and R worker start, reported separately.
* Tier B host: stock python.exe (same CPython version, verified) loading the bundled python311.dll; no PyInstaller
bootloader, FrozenImporter or runtime hooks (pyi_rth_*); `sys.frozen` is not set, so the R runtime and library are
passed explicitly (STATEXPLORE_RSCRIPT / STATEXPLORE_R_LIB = <portable>\R\bin\x64\Rscript.exe and <portable>\rlib,
the same paths the frozen exe resolves); modules load from extracted .pyc files instead of the in-exe archive.
* Peak memory: sx_bench140a3 samples tasklist every 0.25 s and sums python + every Rscript on the machine; here peaks are
exact per process (process handle) and app / R scopes are reported separately (not comparable with the old sums).
* Additional phases (report, export, replay, interpreter start) and frozen-exe tiers E / K have no source counterpart.
