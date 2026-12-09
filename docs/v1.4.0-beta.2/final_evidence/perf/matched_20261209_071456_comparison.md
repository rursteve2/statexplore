# Matched performance comparison - SX-BENCH-FROZEN 1.0.0

Generated 2026-12-09T07:43:20; session 2026-12-09T07:14:56 .. 2026-12-09T07:43:20; rows 100000; repeats 3 (+1 warm-up per artifact, excluded); order ab; tiers B, E, K.

**LOADED runs (not acceptance evidence): beta1 rep 1, beta1 rep 2, beta1 rep 3, beta2 rep 1, beta2 rep 2, beta2 rep 3.** Another R / Python / StatExplore process was running or system CPU was > 25 % busy at the start or end of these runs.

## Artifacts

| Label | exe SHA-256 | version / commit | portable |
|---|---|---|---|
| beta1 | `3566a4417b3f23055db91e674333cd08c2489842a011731241de7a2c626ad9f8` | 1.4.0-beta.1  / c311f9b5bd32 | `E:\sx_b2_work\perf\beta1_portable\StatExplore` |
| beta2 | `dd8f909eccbc28af4232c6c709604a7ecd15e5d2e7f1881064700512744e52bd` | 1.4.0 beta.2 / 8f8621a4db7a | `E:\sx_b2_work\portable\StatExplore` |

Tiers: **E** = unmodified StatExplore.exe entry points (selftest, GUI launch, `--ata-pilot` on the pinned 40-row SX001 fixture); **K** = unmodified exe `--acceptance` kit cases (own kit fixtures); **B** = the artifact's own frozen bytecode, libraries and packaged R hosted by python.exe of the same CPython version (not the exe; the sx_bench140a3 workloads at the stated row count).

Flags: `>20% REGRESSION` = median of beta2 more than 20 % above beta1 AND at least 0.05 s / 10.0 MB more; `ABSOLUTE DELAY` = median time at least 1.0 s more. Flags require investigation; there is no automatic exception (42A-05).

## Flags

- `K.60.cancel_latency_s`: >20% REGRESSION

## Metrics (median [min - max] over repeats)

| metric | beta1 | beta2 | abs delta | rel delta | flags |
|---|---|---|---|---|---|
| `B.data_import.app_cpu_s` | 1.266 [1.25 - 1.266] n=3 | 1.266 [1.25 - 1.281] n=3 | 0 | +0.0 % |  |
| `B.data_import.app_peak_ws_mb_running` | 185.3 [185.2 - 185.4] n=3 | 185.4 [185.1 - 185.5] n=3 | 0.1 | +0.1 % |  |
| `B.data_import.app_ws_mb` | 121.9 [119.6 - 122.4] n=3 | 120.6 [120.2 - 123.7] n=3 | -1.3 | -1.1 % |  |
| `B.data_import.wall_s` | 1.26 [1.252 - 1.264] n=3 | 1.266 [1.264 - 1.272] n=3 | 0.0067 | +0.5 % |  |
| `B.data_load.app_cpu_s` | 0.5469 [0.5312 - 0.5469] n=3 | 0.5156 [0.5156 - 0.5469] n=3 | -0.0313 | -5.7 % |  |
| `B.data_load.app_peak_ws_mb_running` | 185.3 [185.2 - 185.4] n=3 | 185.4 [185.1 - 185.5] n=3 | 0.1 | +0.1 % |  |
| `B.data_load.app_ws_mb` | 124.4 [124 - 124.6] n=3 | 124.2 [123.8 - 124.7] n=3 | -0.2 | -0.2 % |  |
| `B.data_load.r_cpu_s` | 0.61 [0.61 - 0.61] n=3 | 0.625 [0.609 - 0.625] n=3 | 0.015 | +2.5 % |  |
| `B.data_load.r_peak_ws_mb_running` | 93.1 [93.1 - 93.2] n=3 | 93.1 [93.1 - 93.2] n=3 | 0 | +0.0 % |  |
| `B.data_load.r_ws_mb` | 84.8 [84.7 - 84.8] n=3 | 84.7 [84.7 - 85.4] n=3 | -0.1 | -0.1 % |  |
| `B.data_load.wall_s` | 1.153 [1.143 - 1.157] n=3 | 1.158 [1.153 - 1.164] n=3 | 0.0042 | +0.4 % |  |
| `B.design_engine_10.app_cpu_s` | 0.3906 [0.3594 - 0.4062] n=3 | 0.3906 [0.3594 - 0.4219] n=3 | 0 | +0.0 % |  |
| `B.design_engine_10.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.design_engine_10.app_ws_mb` | 260.6 [258.6 - 262.2] n=3 | 255.5 [255.1 - 258.4] n=3 | -5.1 | -2.0 % |  |
| `B.design_engine_10.r_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.design_engine_10.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.design_engine_10.r_ws_mb` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.design_engine_10.wall_s` | 0.4208 [0.4179 - 0.421] n=3 | 0.4221 [0.4217 - 0.432] n=3 | 0.0013 | +0.3 % |  |
| `B.export.app_cpu_s` | 2.984 [2.922 - 3.125] n=3 | 2.938 [2.812 - 2.984] n=3 | -0.0469 | -1.6 % |  |
| `B.export.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.export.app_ws_mb` | 171.2 [170 - 171.6] n=3 | 171.3 [171 - 171.4] n=3 | 0.1 | +0.1 % |  |
| `B.export.r_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.export.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.export.r_ws_mb` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.export.wall_s` | 3.265 [3.189 - 3.449] n=3 | 3.208 [3.168 - 3.226] n=3 | -0.0568 | -1.7 % |  |
| `B.fit.anova_oneway.app_cpu_s` | 0.0312 [0.0312 - 0.0469] n=3 | 0.0469 [0.0312 - 0.0469] n=3 | 0.0157 | +50.3 % |  |
| `B.fit.anova_oneway.app_peak_ws_mb_running` | 185.3 [185.2 - 185.4] n=3 | 185.4 [185.1 - 185.5] n=3 | 0.1 | +0.1 % |  |
| `B.fit.anova_oneway.app_ws_mb` | 124 [123.9 - 125.4] n=3 | 124.9 [123.6 - 125.7] n=3 | 0.9 | +0.7 % |  |
| `B.fit.anova_oneway.r_cpu_s` | 2.36 [2.36 - 2.547] n=3 | 2.375 [2.359 - 2.375] n=3 | 0.015 | +0.6 % |  |
| `B.fit.anova_oneway.r_peak_ws_mb_running` | 395.1 [394 - 395.2] n=3 | 394.5 [394.2 - 395] n=3 | -0.6 | -0.2 % |  |
| `B.fit.anova_oneway.r_ws_mb` | 365.3 [364.2 - 365.4] n=3 | 365 [364.3 - 365.7] n=3 | -0.3 | -0.1 % |  |
| `B.fit.anova_oneway.wall_s` | 2.395 [2.394 - 2.6] n=3 | 2.411 [2.409 - 2.415] n=3 | 0.016 | +0.7 % |  |
| `B.fit.anova_welch.app_cpu_s` | 0.0312 [0.0156 - 0.0312] n=3 | 0.0312 [0.0156 - 0.0312] n=3 | 0 | +0.0 % |  |
| `B.fit.anova_welch.app_peak_ws_mb_running` | 185.3 [185.2 - 185.4] n=3 | 185.4 [185.1 - 185.5] n=3 | 0.1 | +0.1 % |  |
| `B.fit.anova_welch.app_ws_mb` | 125.2 [124.2 - 126.6] n=3 | 124.2 [124.2 - 125.5] n=3 | -1 | -0.8 % |  |
| `B.fit.anova_welch.r_cpu_s` | 0.109 [0.109 - 0.11] n=3 | 0.109 [0.109 - 0.11] n=3 | 0 | +0.0 % |  |
| `B.fit.anova_welch.r_peak_ws_mb_running` | 457.7 [457.5 - 457.9] n=3 | 457.6 [457.5 - 457.7] n=3 | -0.1 | -0.0 % |  |
| `B.fit.anova_welch.r_ws_mb` | 457.7 [457.5 - 457.9] n=3 | 457.6 [457.5 - 457.7] n=3 | -0.1 | -0.0 % |  |
| `B.fit.anova_welch.wall_s` | 0.1366 [0.1359 - 0.1388] n=3 | 0.1391 [0.1382 - 0.1394] n=3 | 0.0025 | +1.8 % |  |
| `B.fit.binom_exact.app_cpu_s` | 0.0312 [0.0156 - 0.0469] n=3 | 0.0312 [0.0156 - 0.0312] n=3 | 0 | +0.0 % |  |
| `B.fit.binom_exact.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.fit.binom_exact.app_ws_mb` | 157.3 [156.6 - 157.3] n=3 | 156.7 [156.7 - 158.3] n=3 | -0.6 | -0.4 % |  |
| `B.fit.binom_exact.r_cpu_s` | 0.047 [0.031 - 0.047] n=3 | 0.047 [0.031 - 0.047] n=3 | 0 | +0.0 % |  |
| `B.fit.binom_exact.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.fit.binom_exact.r_ws_mb` | 442.2 [441.6 - 442.8] n=3 | 442.3 [441.8 - 442.3] n=3 | 0.1 | +0.0 % |  |
| `B.fit.binom_exact.wall_s` | 0.067 [0.0642 - 0.0738] n=3 | 0.0668 [0.0659 - 0.0668] n=3 | -0.0002 | -0.3 % |  |
| `B.fit.boot_mean.app_cpu_s` | 0.0312 [0.0312 - 0.0469] n=3 | 0.0156 [0.0156 - 0.0312] n=3 | -0.0156 | -50.0 % |  |
| `B.fit.boot_mean.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.fit.boot_mean.app_ws_mb` | 157.5 [156.8 - 157.5] n=3 | 156.9 [156.9 - 158.4] n=3 | -0.6 | -0.4 % |  |
| `B.fit.boot_mean.r_cpu_s` | 11.19 [11.17 - 11.19] n=3 | 11.2 [11.2 - 11.3] n=3 | 0.016 | +0.1 % |  |
| `B.fit.boot_mean.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.fit.boot_mean.r_ws_mb` | 481.8 [480.2 - 482.3] n=3 | 482 [481.8 - 482.1] n=3 | 0.2 | +0.0 % |  |
| `B.fit.boot_mean.wall_s` | 11.22 [11.21 - 11.24] n=3 | 11.23 [11.23 - 11.33] n=3 | 0.0121 | +0.1 % |  |
| `B.fit.cor_pair.app_cpu_s` | 0.0312 [0.0312 - 0.0469] n=3 | 0.0312 [0.0312 - 0.0469] n=3 | 0 | +0.0 % |  |
| `B.fit.cor_pair.app_peak_ws_mb_running` | 185.3 [185.2 - 185.4] n=3 | 185.4 [185.1 - 185.5] n=3 | 0.1 | +0.1 % |  |
| `B.fit.cor_pair.app_ws_mb` | 124.7 [124.2 - 126.9] n=3 | 123.9 [123.8 - 125] n=3 | -0.8 | -0.6 % |  |
| `B.fit.cor_pair.r_cpu_s` | 0.015 [0 - 0.015] n=3 | 0.015 [0 - 0.016] n=3 | 0 | +0.0 % |  |
| `B.fit.cor_pair.r_peak_ws_mb_running` | 395.1 [394 - 395.2] n=3 | 394.5 [394.2 - 395] n=3 | -0.6 | -0.2 % |  |
| `B.fit.cor_pair.r_ws_mb` | 366.2 [366.1 - 370.2] n=3 | 365.8 [365.1 - 367.3] n=3 | -0.4 | -0.1 % |  |
| `B.fit.cor_pair.wall_s` | 0.0469 [0.0465 - 0.0477] n=3 | 0.0474 [0.0472 - 0.0481] n=3 | 0.0005 | +1.1 % |  |
| `B.fit.equivalence_tost.app_cpu_s` | 0.1875 [0.1875 - 0.2031] n=3 | 0.1875 [0.1875 - 0.2031] n=3 | 0 | +0.0 % |  |
| `B.fit.equivalence_tost.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.fit.equivalence_tost.app_ws_mb` | 158.3 [157.6 - 158.3] n=3 | 157.7 [157.6 - 159.2] n=3 | -0.6 | -0.4 % |  |
| `B.fit.equivalence_tost.r_cpu_s` | 0.031 [0.031 - 0.031] n=3 | 0.031 [0.031 - 0.031] n=3 | 0 | +0.0 % |  |
| `B.fit.equivalence_tost.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.fit.equivalence_tost.r_ws_mb` | 525.1 [525 - 525.3] n=3 | 525.5 [525.2 - 525.6] n=3 | 0.4 | +0.1 % |  |
| `B.fit.equivalence_tost.wall_s` | 0.2246 [0.2245 - 0.2247] n=3 | 0.2248 [0.2241 - 0.2255] n=3 | 0.0002 | +0.1 % |  |
| `B.fit.glm_gamma.app_cpu_s` | 0.0469 [0.0469 - 0.0469] n=3 | 0.0469 [0.0469 - 0.0469] n=3 | 0 | +0.0 % |  |
| `B.fit.glm_gamma.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.fit.glm_gamma.app_ws_mb` | 157.2 [156.4 - 157.3] n=3 | 158.7 [158 - 159.4] n=3 | 1.5 | +1.0 % |  |
| `B.fit.glm_gamma.r_cpu_s` | 1.078 [1.078 - 1.094] n=3 | 1.079 [1.063 - 1.109] n=3 | 0.001 | +0.1 % |  |
| `B.fit.glm_gamma.r_peak_ws_mb_running` | 530.1 [529.6 - 530.7] n=3 | 531.5 [529.6 - 535.4] n=3 | 1.4 | +0.3 % |  |
| `B.fit.glm_gamma.r_ws_mb` | 494.2 [493.8 - 494.7] n=3 | 493.6 [493.5 - 494.3] n=3 | -0.6 | -0.1 % |  |
| `B.fit.glm_gamma.wall_s` | 1.13 [1.123 - 1.132] n=3 | 1.138 [1.132 - 1.157] n=3 | 0.0074 | +0.7 % |  |
| `B.fit.glm_poisson.app_cpu_s` | 0.8125 [0.7812 - 0.8438] n=3 | 0.8281 [0.75 - 0.8281] n=3 | 0.0156 | +1.9 % |  |
| `B.fit.glm_poisson.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.fit.glm_poisson.app_ws_mb` | 157 [156 - 157.1] n=3 | 157.6 [157 - 158.2] n=3 | 0.6 | +0.4 % |  |
| `B.fit.glm_poisson.r_cpu_s` | 1.203 [1.172 - 1.265] n=3 | 1.188 [1.187 - 1.203] n=3 | -0.015 | -1.2 % |  |
| `B.fit.glm_poisson.r_peak_ws_mb_running` | 491.2 [491.2 - 491.3] n=3 | 491.2 [490.2 - 491.6] n=3 | 0 | +0.0 % |  |
| `B.fit.glm_poisson.r_ws_mb` | 480.5 [480.2 - 488.1] n=3 | 480.5 [479.7 - 480.6] n=3 | 0 | +0.0 % |  |
| `B.fit.glm_poisson.wall_s` | 2.014 [2.01 - 2.102] n=3 | 2.01 [2.001 - 2.011] n=3 | -0.0039 | -0.2 % |  |
| `B.fit.kruskal_wallis.app_cpu_s` | 0.0469 [0.0312 - 0.0469] n=3 | 0.0469 [0.0469 - 0.0625] n=3 | 0 | +0.0 % |  |
| `B.fit.kruskal_wallis.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.fit.kruskal_wallis.app_ws_mb` | 158.2 [157.5 - 158.6] n=3 | 158.9 [158.1 - 159.4] n=3 | 0.7 | +0.4 % |  |
| `B.fit.kruskal_wallis.r_cpu_s` | 0.547 [0.547 - 0.563] n=3 | 0.579 [0.563 - 0.593] n=3 | 0.032 | +5.9 % |  |
| `B.fit.kruskal_wallis.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.fit.kruskal_wallis.r_ws_mb` | 501.4 [501.3 - 501.6] n=3 | 501.8 [501.4 - 501.9] n=3 | 0.4 | +0.1 % |  |
| `B.fit.kruskal_wallis.wall_s` | 0.5967 [0.5924 - 0.5995] n=3 | 0.6221 [0.62 - 0.6319] n=3 | 0.0254 | +4.3 % |  |
| `B.fit.lm.app_cpu_s` | 0.0469 [0.0469 - 0.0625] n=3 | 0.0469 [0.0312 - 0.0625] n=3 | 0 | +0.0 % |  |
| `B.fit.lm.app_peak_ws_mb_running` | 185.3 [185.2 - 185.4] n=3 | 185.4 [185.1 - 185.5] n=3 | 0.1 | +0.1 % |  |
| `B.fit.lm.app_ws_mb` | 124.2 [124.1 - 124.8] n=3 | 123.6 [123.6 - 124] n=3 | -0.6 | -0.5 % |  |
| `B.fit.lm.r_cpu_s` | 52.16 [52.08 - 52.34] n=3 | 51.94 [51.86 - 52.06] n=3 | -0.219 | -0.4 % |  |
| `B.fit.lm.r_peak_ws_mb_running` | 448.1 [448 - 448.5] n=3 | 448.1 [447.4 - 448.8] n=3 | 0 | +0.0 % |  |
| `B.fit.lm.r_ws_mb` | 436.7 [436.5 - 436.9] n=3 | 436.5 [436.3 - 436.7] n=3 | -0.2 | -0.0 % |  |
| `B.fit.lm.wall_s` | 52.32 [52.21 - 52.52] n=3 | 52.15 [52.08 - 52.2] n=3 | -0.1709 | -0.3 % |  |
| `B.fit.lm_robust.app_cpu_s` | 0.0469 [0.0469 - 0.0469] n=3 | 0.0469 [0.0312 - 0.0469] n=3 | 0 | +0.0 % |  |
| `B.fit.lm_robust.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.fit.lm_robust.app_ws_mb` | 157.2 [156.5 - 157.5] n=3 | 158.9 [158.1 - 159.4] n=3 | 1.7 | +1.1 % |  |
| `B.fit.lm_robust.r_cpu_s` | 0.187 [0.187 - 0.204] n=3 | 0.203 [0.203 - 0.219] n=3 | 0.016 | +8.6 % |  |
| `B.fit.lm_robust.r_peak_ws_mb_running` | 530.1 [529.6 - 530.7] n=3 | 531.5 [529.6 - 535.4] n=3 | 1.4 | +0.3 % |  |
| `B.fit.lm_robust.r_ws_mb` | 514 [513.7 - 517.5] n=3 | 514.6 [513.6 - 516.2] n=3 | 0.6 | +0.1 % |  |
| `B.fit.lm_robust.wall_s` | 0.2532 [0.2499 - 0.2534] n=3 | 0.2566 [0.2557 - 0.2718] n=3 | 0.0034 | +1.3 % |  |
| `B.fit.mann_whitney.app_cpu_s` | 0.0469 [0.0312 - 0.0469] n=3 | 0.0312 [0.0312 - 0.0312] n=3 | -0.0157 | -33.5 % |  |
| `B.fit.mann_whitney.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.fit.mann_whitney.app_ws_mb` | 158.2 [157.5 - 158.6] n=3 | 158.9 [158.1 - 159.4] n=3 | 0.7 | +0.4 % |  |
| `B.fit.mann_whitney.r_cpu_s` | 0.485 [0.484 - 0.5] n=3 | 0.468 [0.468 - 0.469] n=3 | -0.017 | -3.5 % |  |
| `B.fit.mann_whitney.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.fit.mann_whitney.r_ws_mb` | 447.4 [441.5 - 455] n=3 | 450.5 [448.7 - 451.8] n=3 | 3.1 | +0.7 % |  |
| `B.fit.mann_whitney.wall_s` | 0.5282 [0.5263 - 0.5331] n=3 | 0.5007 [0.5 - 0.5043] n=3 | -0.0275 | -5.2 % |  |
| `B.fit.t_welch.app_cpu_s` | 0.0469 [0.0312 - 0.0469] n=3 | 0.0469 [0.0312 - 0.0469] n=3 | 0 | +0.0 % |  |
| `B.fit.t_welch.app_peak_ws_mb_running` | 185.3 [185.2 - 185.4] n=3 | 185.4 [185.1 - 185.5] n=3 | 0.1 | +0.1 % |  |
| `B.fit.t_welch.app_ws_mb` | 123.8 [123 - 126.8] n=3 | 124.8 [123.4 - 126.5] n=3 | 1 | +0.8 % |  |
| `B.fit.t_welch.r_cpu_s` | 0.14 [0.14 - 0.156] n=3 | 0.141 [0.141 - 0.141] n=3 | 0.001 | +0.7 % |  |
| `B.fit.t_welch.r_peak_ws_mb_running` | 124 [123.9 - 124] n=3 | 124 [124 - 124.1] n=3 | 0 | +0.0 % |  |
| `B.fit.t_welch.r_ws_mb` | 110.2 [110 - 110.3] n=3 | 110.1 [110.1 - 110.2] n=3 | -0.1 | -0.1 % |  |
| `B.fit.t_welch.wall_s` | 0.1877 [0.1873 - 0.19] n=3 | 0.1893 [0.1892 - 0.193] n=3 | 0.0016 | +0.9 % |  |
| `B.import_modules.app_cpu_s` | 0.3438 [0.3438 - 0.3594] n=3 | 0.3906 [0.3906 - 0.4688] n=3 | 0.0468 | +13.6 % |  |
| `B.import_modules.app_peak_ws_mb_running` | 79.4 [79.3 - 79.5] n=3 | 79.4 [79.1 - 79.6] n=3 | 0 | +0.0 % |  |
| `B.import_modules.app_ws_mb` | 79.4 [79.3 - 79.5] n=3 | 79.4 [79.1 - 79.6] n=3 | 0 | +0.0 % |  |
| `B.import_modules.wall_s` | 0.5123 [0.5081 - 0.5199] n=3 | 0.5115 [0.5108 - 0.517] n=3 | -0.0008 | -0.2 % |  |
| `B.interpreter_start_s` | 0.099 [0.099 - 0.104] n=3 | 0.103 [0.092 - 0.106] n=3 | 0.004 | +4.0 % |  |
| `B.process.app_cpu_s` | 7.781 [7.672 - 7.953] n=3 | 7.672 [7.609 - 7.812] n=3 | -0.109 | -1.4 % |  |
| `B.process.app_peak_ws_mb` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.process.job_cpu_s` | 88.17 [87.84 - 88.36] n=3 | 87.81 [87.72 - 87.86] n=3 | -0.36 | -0.4 % |  |
| `B.process.r_cpu_s` | 80.03 [79.91 - 80.58] n=3 | 79.91 [79.88 - 80.02] n=3 | -0.125 | -0.2 % |  |
| `B.process.r_peak_ws_mb` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.process.wall_s` | 89.06 [88.79 - 89.35] n=3 | 88.74 [88.7 - 88.75] n=3 | -0.319 | -0.4 % |  |
| `B.project_open.app_cpu_s` | 0.0312 [0.0312 - 0.0312] n=3 | 0.0312 [0.0312 - 0.1562] n=3 | 0 | +0.0 % |  |
| `B.project_open.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.project_open.app_ws_mb` | 248.1 [245.5 - 250.6] n=3 | 244.5 [242.6 - 248.8] n=3 | -3.6 | -1.5 % |  |
| `B.project_open.r_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.project_open.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.project_open.r_ws_mb` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.project_open.wall_s` | 0.0251 [0.0243 - 0.0252] n=3 | 0.0246 [0.0242 - 0.0249] n=3 | -0.0005 | -2.0 % |  |
| `B.project_save_x4.app_cpu_s` | 0.5312 [0.5312 - 0.5469] n=3 | 0.5156 [0.4844 - 0.5156] n=3 | -0.0156 | -2.9 % |  |
| `B.project_save_x4.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.project_save_x4.app_ws_mb` | 237.1 [234.2 - 239.6] n=3 | 237.2 [235.7 - 240] n=3 | 0.1 | +0.0 % |  |
| `B.project_save_x4.r_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.project_save_x4.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.project_save_x4.r_ws_mb` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.project_save_x4.wall_s` | 0.6186 [0.6155 - 0.6522] n=3 | 0.6152 [0.6149 - 0.6297] n=3 | -0.0034 | -0.5 % |  |
| `B.r_worker_start.app_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.r_worker_start.app_peak_ws_mb_running` | 185.3 [185.2 - 185.4] n=3 | 185.4 [185.1 - 185.5] n=3 | 0.1 | +0.1 % |  |
| `B.r_worker_start.app_ws_mb` | 122.1 [119.8 - 122.5] n=3 | 120.8 [120.3 - 123.9] n=3 | -1.3 | -1.1 % |  |
| `B.r_worker_start.wall_s` | 0.1694 [0.1673 - 0.1709] n=3 | 0.1708 [0.1684 - 0.1717] n=3 | 0.0014 | +0.8 % |  |
| `B.r_worker_stop.app_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.r_worker_stop.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.r_worker_stop.app_ws_mb` | 157.5 [156.8 - 157.5] n=3 | 156.9 [156.9 - 158.4] n=3 | -0.6 | -0.4 % |  |
| `B.r_worker_stop.r_cpu_s` | 0.032 [0.031 - 0.032] n=3 | 0.032 [0.031 - 0.047] n=3 | 0 | +0.0 % |  |
| `B.r_worker_stop.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.r_worker_stop.r_ws_mb` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.r_worker_stop.wall_s` | 0.0344 [0.034 - 0.0348] n=3 | 0.0345 [0.0341 - 0.0348] n=3 | 0.0001 | +0.3 % |  |
| `B.replay_direct.anova_oneway.r_cpu_s` | 2.922 [2.859 - 2.953] n=3 | 2.859 [2.844 - 2.859] n=3 | -0.063 | -2.2 % |  |
| `B.replay_direct.anova_oneway.r_peak_ws_mb` | 347.5 [347 - 348.1] n=3 | 349 [348.9 - 349.5] n=3 | 1.5 | +0.4 % |  |
| `B.replay_direct.anova_oneway.wall_s` | 2.94 [2.888 - 2.99] n=3 | 2.889 [2.885 - 2.889] n=3 | -0.051 | -1.7 % |  |
| `B.replay_direct.anova_welch.r_cpu_s` | 1.188 [1.172 - 1.203] n=3 | 1.188 [1.188 - 1.203] n=3 | 0 | +0.0 % |  |
| `B.replay_direct.anova_welch.r_peak_ws_mb` | 265.2 [264.8 - 266] n=3 | 265 [264.9 - 265] n=3 | -0.2 | -0.1 % |  |
| `B.replay_direct.anova_welch.wall_s` | 1.217 [1.217 - 1.219] n=3 | 1.267 [1.216 - 1.267] n=3 | 0.05 | +4.1 % |  |
| `B.replay_direct.cor_pair.r_cpu_s` | 0.359 [0.344 - 0.359] n=3 | 0.344 [0.344 - 0.344] n=3 | -0.015 | -4.2 % |  |
| `B.replay_direct.cor_pair.r_peak_ws_mb` | 85.7 [85.6 - 85.8] n=3 | 85.7 [85.7 - 85.7] n=3 | 0 | +0.0 % |  |
| `B.replay_direct.cor_pair.wall_s` | 0.408 [0.407 - 0.409] n=3 | 0.407 [0.407 - 0.409] n=3 | -0.001 | -0.2 % |  |
| `B.replay_direct.t_welch.r_cpu_s` | 0.422 [0.422 - 0.438] n=3 | 0.438 [0.438 - 0.453] n=3 | 0.016 | +3.8 % |  |
| `B.replay_direct.t_welch.r_peak_ws_mb` | 128.9 [128.9 - 129.3] n=3 | 129.4 [128.9 - 129.6] n=3 | 0.5 | +0.4 % |  |
| `B.replay_direct.t_welch.wall_s` | 0.458 [0.458 - 0.459] n=3 | 0.459 [0.459 - 0.459] n=3 | 0.001 | +0.2 % |  |
| `B.replay_source.anova_oneway.r_cpu_s` | 2.859 [2.844 - 2.875] n=3 | 2.844 [2.812 - 2.875] n=3 | -0.015 | -0.5 % |  |
| `B.replay_source.anova_oneway.r_peak_ws_mb` | 347.2 [346.9 - 347.3] n=3 | 348.9 [348.6 - 349.1] n=3 | 1.7 | +0.5 % |  |
| `B.replay_source.anova_oneway.wall_s` | 2.887 [2.887 - 2.887] n=3 | 2.889 [2.887 - 2.89] n=3 | 0.002 | +0.1 % |  |
| `B.replay_source.anova_welch.r_cpu_s` | 1.188 [1.188 - 1.188] n=3 | 1.203 [1.203 - 1.203] n=3 | 0.015 | +1.3 % |  |
| `B.replay_source.anova_welch.r_peak_ws_mb` | 265.3 [265.1 - 265.5] n=3 | 265 [264.9 - 265.6] n=3 | -0.3 | -0.1 % |  |
| `B.replay_source.anova_welch.wall_s` | 1.218 [1.217 - 1.219] n=3 | 1.22 [1.216 - 1.269] n=3 | 0.002 | +0.2 % |  |
| `B.replay_source.cor_pair.r_cpu_s` | 0.344 [0.344 - 0.344] n=3 | 0.359 [0.344 - 0.359] n=3 | 0.015 | +4.4 % |  |
| `B.replay_source.cor_pair.r_peak_ws_mb` | 85.7 [85.6 - 85.7] n=3 | 85.7 [85.6 - 85.7] n=3 | 0 | +0.0 % |  |
| `B.replay_source.cor_pair.wall_s` | 0.408 [0.408 - 0.409] n=3 | 0.407 [0.407 - 0.409] n=3 | -0.001 | -0.2 % |  |
| `B.replay_source.t_welch.r_cpu_s` | 0.438 [0.422 - 0.453] n=3 | 0.438 [0.438 - 0.469] n=3 | 0 | +0.0 % |  |
| `B.replay_source.t_welch.r_peak_ws_mb` | 129.9 [129.7 - 130.1] n=3 | 129.5 [129.4 - 130] n=3 | -0.4 | -0.3 % |  |
| `B.replay_source.t_welch.wall_s` | 0.459 [0.459 - 0.46] n=3 | 0.458 [0.458 - 0.459] n=3 | -0.001 | -0.2 % |  |
| `B.report.anova_oneway.app_cpu_s` | 0 [0 - 0.0156] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.anova_oneway.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.report.anova_oneway.app_ws_mb` | 157.5 [156.8 - 157.5] n=3 | 157 [156.9 - 158.5] n=3 | -0.5 | -0.3 % |  |
| `B.report.anova_oneway.r_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.anova_oneway.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.report.anova_oneway.r_ws_mb` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.anova_oneway.wall_s` | 0.0005 [0.0005 - 0.0005] n=3 | 0.0005 [0.0005 - 0.0005] n=3 | 0 | +0.0 % |  |
| `B.report.anova_welch.app_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.anova_welch.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.report.anova_welch.app_ws_mb` | 157.5 [156.8 - 157.5] n=3 | 157 [156.9 - 158.5] n=3 | -0.5 | -0.3 % |  |
| `B.report.anova_welch.r_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.anova_welch.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.report.anova_welch.r_ws_mb` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.anova_welch.wall_s` | 0.0006 [0.0006 - 0.0006] n=3 | 0.0006 [0.0006 - 0.0006] n=3 | 0 | +0.0 % |  |
| `B.report.cor_pair.app_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.cor_pair.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.report.cor_pair.app_ws_mb` | 157.5 [156.8 - 157.5] n=3 | 157 [156.9 - 158.5] n=3 | -0.5 | -0.3 % |  |
| `B.report.cor_pair.r_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.cor_pair.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.report.cor_pair.r_ws_mb` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.cor_pair.wall_s` | 0.0053 [0.0053 - 0.0055] n=3 | 0.0056 [0.0052 - 0.0058] n=3 | 0.0003 | +5.7 % |  |
| `B.report.t_welch.app_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.t_welch.app_peak_ws_mb_running` | 301 [300.2 - 301.2] n=3 | 301 [300 - 301.7] n=3 | 0 | +0.0 % |  |
| `B.report.t_welch.app_ws_mb` | 157.5 [156.8 - 157.5] n=3 | 157 [156.9 - 158.5] n=3 | -0.5 | -0.3 % |  |
| `B.report.t_welch.r_cpu_s` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.t_welch.r_peak_ws_mb_running` | 530.7 [530.1 - 530.9] n=3 | 531.5 [529.6 - 535.4] n=3 | 0.8 | +0.2 % |  |
| `B.report.t_welch.r_ws_mb` | 0 [0 - 0] n=3 | 0 [0 - 0] n=3 | 0 | - |  |
| `B.report.t_welch.wall_s` | 0.0003 [0.0003 - 0.0003] n=3 | 0.0003 [0.0003 - 0.0003] n=3 | 0 | +0.0 % |  |
| `E.ata.ATA-001.app_cpu_s` | 0.656 [0.625 - 0.688] n=3 | 0.641 [0.625 - 0.641] n=3 | -0.015 | -2.3 % |  |
| `E.ata.ATA-001.app_peak_ws_mb` | 106.4 [106.3 - 106.4] n=3 | 106.3 [106 - 106.5] n=3 | -0.1 | -0.1 % |  |
| `E.ata.ATA-001.job_cpu_s` | 1.031 [1.016 - 1.078] n=3 | 1 [1 - 1] n=3 | -0.031 | -3.0 % |  |
| `E.ata.ATA-001.r_cpu_s` | 0.25 [0.25 - 0.281] n=3 | 0.266 [0.25 - 0.266] n=3 | 0.016 | +6.4 % |  |
| `E.ata.ATA-001.r_peak_ws_mb` | 76.6 [76.4 - 76.6] n=3 | 76.6 [76.5 - 76.6] n=3 | 0 | +0.0 % |  |
| `E.ata.ATA-001.wall_s` | 1.066 [1.017 - 1.069] n=3 | 1.069 [1.066 - 1.069] n=3 | 0.003 | +0.3 % |  |
| `E.ata.ATA-003.app_cpu_s` | 0.594 [0.562 - 0.656] n=3 | 0.625 [0.578 - 0.641] n=3 | 0.031 | +5.2 % |  |
| `E.ata.ATA-003.app_peak_ws_mb` | 106 [105.9 - 106.3] n=3 | 106.3 [106.1 - 106.5] n=3 | 0.3 | +0.3 % |  |
| `E.ata.ATA-003.job_cpu_s` | 2.703 [2.641 - 2.766] n=3 | 2.703 [2.656 - 2.75] n=3 | 0 | +0.0 % |  |
| `E.ata.ATA-003.r_cpu_s` | 1.984 [1.969 - 1.984] n=3 | 1.969 [1.969 - 1.969] n=3 | -0.015 | -0.8 % |  |
| `E.ata.ATA-003.r_peak_ws_mb` | 269 [268.7 - 269.4] n=3 | 268.9 [268.9 - 269] n=3 | -0.1 | -0.0 % |  |
| `E.ata.ATA-003.wall_s` | 2.743 [2.74 - 2.788] n=3 | 2.739 [2.738 - 2.787] n=3 | -0.004 | -0.1 % |  |
| `E.ata.ATA-004.app_cpu_s` | 0.609 [0.594 - 0.625] n=3 | 0.625 [0.625 - 0.641] n=3 | 0.016 | +2.6 % |  |
| `E.ata.ATA-004.app_peak_ws_mb` | 105.9 [105.9 - 106.4] n=3 | 106.5 [106.4 - 106.6] n=3 | 0.6 | +0.6 % |  |
| `E.ata.ATA-004.job_cpu_s` | 0.953 [0.938 - 0.953] n=3 | 0.938 [0.906 - 0.953] n=3 | -0.015 | -1.6 % |  |
| `E.ata.ATA-004.r_cpu_s` | 0.203 [0.203 - 0.25] n=3 | 0.203 [0.203 - 0.203] n=3 | 0 | +0.0 % |  |
| `E.ata.ATA-004.r_peak_ws_mb` | 73.5 [73.4 - 73.6] n=3 | 73.3 [73.3 - 73.4] n=3 | -0.2 | -0.3 % |  |
| `E.ata.ATA-004.wall_s` | 0.966 [0.965 - 0.968] n=3 | 0.965 [0.964 - 1.067] n=3 | -0.001 | -0.1 % |  |
| `E.ata.ATA-101.app_cpu_s` | 0.641 [0.625 - 0.672] n=3 | 0.625 [0.625 - 0.641] n=3 | -0.016 | -2.5 % |  |
| `E.ata.ATA-101.app_peak_ws_mb` | 106.2 [106.1 - 106.3] n=3 | 106.2 [106.2 - 106.2] n=3 | 0 | +0.0 % |  |
| `E.ata.ATA-101.job_cpu_s` | 1.781 [1.734 - 1.875] n=3 | 1.812 [1.781 - 1.812] n=3 | 0.031 | +1.7 % |  |
| `E.ata.ATA-101.r_cpu_s` | 1.016 [1 - 1.094] n=3 | 1.078 [1.016 - 1.078] n=3 | 0.062 | +6.1 % |  |
| `E.ata.ATA-101.r_peak_ws_mb` | 229.4 [229.3 - 230.5] n=3 | 233 [232.3 - 233.3] n=3 | 3.6 | +1.6 % |  |
| `E.ata.ATA-101.wall_s` | 1.828 [1.777 - 1.877] n=3 | 1.827 [1.777 - 1.875] n=3 | -0.001 | -0.1 % |  |
| `E.ata.ATA-113.app_cpu_s` | 0.625 [0.609 - 0.672] n=3 | 0.656 [0.656 - 0.656] n=3 | 0.031 | +5.0 % |  |
| `E.ata.ATA-113.app_peak_ws_mb` | 106.3 [105.9 - 106.4] n=3 | 106.4 [105.9 - 106.4] n=3 | 0.1 | +0.1 % |  |
| `E.ata.ATA-113.job_cpu_s` | 2.766 [2.688 - 2.938] n=3 | 2.703 [2.703 - 2.766] n=3 | -0.063 | -2.3 % |  |
| `E.ata.ATA-113.r_cpu_s` | 2.016 [1.953 - 2.125] n=3 | 1.953 [1.953 - 1.969] n=3 | -0.063 | -3.1 % |  |
| `E.ata.ATA-113.r_peak_ws_mb` | 269 [268.9 - 269.1] n=3 | 268.8 [268.8 - 268.9] n=3 | -0.2 | -0.1 % |  |
| `E.ata.ATA-113.wall_s` | 2.739 [2.737 - 2.839] n=3 | 2.735 [2.735 - 2.791] n=3 | -0.004 | -0.1 % |  |
| `E.gui.app_peak_ws_mb` | 188.1 [187.7 - 188.2] n=3 | 187.7 [187.6 - 187.7] n=3 | -0.4 | -0.2 % |  |
| `E.gui.first_window_s` | 3.755 [3.741 - 3.764] n=3 | 3.736 [3.635 - 3.761] n=3 | -0.019 | -0.5 % |  |
| `E.selftest.app_cpu_s` | 0.594 [0.562 - 0.625] n=3 | 0.547 [0.547 - 0.547] n=3 | -0.047 | -7.9 % |  |
| `E.selftest.app_peak_ws_mb` | 87.7 [87.6 - 87.8] n=3 | 87.9 [87.7 - 88.1] n=3 | 0.2 | +0.2 % |  |
| `E.selftest.job_cpu_s` | 0.906 [0.906 - 0.922] n=3 | 0.859 [0.859 - 0.906] n=3 | -0.047 | -5.2 % |  |
| `E.selftest.r_cpu_s` | 0.234 [0.234 - 0.297] n=3 | 0.266 [0.25 - 0.281] n=3 | 0.032 | +13.7 % |  |
| `E.selftest.r_peak_ws_mb` | 78 [77.9 - 78.1] n=3 | 77.9 [77.9 - 78] n=3 | -0.1 | -0.1 % |  |
| `E.selftest.wall_s` | 0.967 [0.918 - 0.968] n=3 | 0.966 [0.917 - 0.966] n=3 | -0.001 | -0.1 % |  |
| `K.60.cancel_latency_s` | 0.75 [0.75 - 1.16] n=3 | 1.15 [0.76 - 1.19] n=3 | 0.4 | +53.3 % | >20% REGRESSION |
| `K.61.identity_cold_s` | 0.012 [0.006 - 0.012] n=3 | 0.006 [0.006 - 0.006] n=3 | -0.006 | -50.0 % |  |
| `K.61.identity_warm_ms` | 0.81 [0.81 - 1.42] n=3 | 0.77 [0.76 - 0.84] n=3 | -0.04 | -4.9 % |  |
| `K.61.load_s` | 1.48 [1.48 - 1.49] n=3 | 1.48 [1.47 - 1.5] n=3 | 0 | +0.0 % |  |
| `K.61.peak_memory_mb` | 237.4 [237.2 - 240] n=3 | 239.9 [238.7 - 239.9] n=3 | 2.5 | +1.1 % |  |
| `K.61.search_wall_s` | 40.3 [40.1 - 40.6] n=3 | 40.3 [40.2 - 40.3] n=3 | 0 | +0.0 % |  |
| `K.A3.cancel_latency_s` | 0.41 [0.4 - 0.42] n=3 | 0.4 [0.38 - 0.41] n=3 | -0.01 | -2.4 % |  |
| `K.A3.large_open_s` | 0.02 [0.01 - 0.02] n=3 | 0.02 [0.01 - 0.02] n=3 | 0 | +0.0 % |  |
| `K.A3.large_save_s` | 0.15 [0.14 - 0.15] n=3 | 0.14 [0.14 - 0.15] n=3 | -0.01 | -6.7 % |  |
| `K.A3.reopen_cycle_s` | 0.048 [0.048 - 0.049] n=3 | 0.048 [0.047 - 0.049] n=3 | 0 | +0.0 % |  |
| `K.B1.replay_direct_s` | 2.414 [2.408 - 2.415] n=3 | 2.418 [2.405 - 2.429] n=3 | 0.004 | +0.2 % |  |
| `K.B1.replay_source_s` | 2.405 [2.402 - 2.418] n=3 | 2.421 [2.416 - 2.447] n=3 | 0.016 | +0.7 % |  |
| `K.case_s.60` | 14.7 [14.5 - 15.1] n=3 | 14.9 [14.4 - 15.1] n=3 | 0.2 | +1.4 % |  |
| `K.case_s.61` | 43.5 [43.3 - 43.8] n=3 | 43.4 [43.3 - 43.4] n=3 | -0.1 | -0.2 % |  |
| `K.case_s.A3` | 11.1 [11.1 - 11.1] n=3 | 11 [11 - 11.2] n=3 | -0.1 | -0.9 % |  |
| `K.case_s.B1` | 30.4 [30.2 - 30.4] n=3 | 30.4 [30.3 - 30.6] n=3 | 0 | +0.0 % |  |
| `K.kit.app_cpu_s` | 15.23 [14.81 - 15.38] n=3 | 14.91 [14.56 - 15.11] n=3 | -0.328 | -2.2 % |  |
| `K.kit.app_peak_ws_mb` | 347.9 [347.2 - 350.5] n=3 | 348.6 [347.9 - 349.1] n=3 | 0.7 | +0.2 % |  |
| `K.kit.job_cpu_s` | 109.5 [108.9 - 110.4] n=3 | 109.3 [109.2 - 109.6] n=3 | -0.25 | -0.2 % |  |
| `K.kit.r_cpu_s` | 93.34 [93.33 - 94.39] n=3 | 93.77 [93.7 - 93.91] n=3 | 0.424 | +0.5 % |  |
| `K.kit.r_peak_ws_mb` | 474.5 [473.2 - 476.4] n=3 | 475.3 [473.1 - 477.3] n=3 | 0.8 | +0.2 % |  |
| `K.kit.wall_s` | 101.7 [101.1 - 102.4] n=3 | 101.5 [101.4 - 102] n=3 | -0.207 | -0.2 % |  |

## Numerical and identity results

Tables: compared between artifacts (IDENTICAL, or same values on every common table/column cell when a corrected candidate added columns/notes, or MISMATCH). Oracle: each base-R oracle value (session.json) must appear among the app's result cells (relative 1e-9). Stable = the same value in every repeat.

- `B.app_version`: stable {'beta1': True, 'beta2': True}; values {"beta1": "1.4.0-beta.1", "beta2": "1.4.0 beta.2"}; equal False
- `B.design_min_n`: stable {'beta1': True, 'beta2': True}; values {"beta1": {"one_t": 90, "paired_t": 90, "two_t": 176, "one_prop": 194, "two_prop": 388, "correlation": 194, "anova": 492, "regression_overall": 263, "regression_incremental": 325, "chi_square": 273}, "beta2": {"one_t": 90, "paired_t": 90, "two_t": 176, "one_prop": 194, "two_prop": 388, "correlation"; equal True
- `B.fixture_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "188e284312b46f6e57c94467a7be263e125de8431779d70add10fda145d8df11", "beta2": "188e284312b46f6e57c94467a7be263e125de8431779d70add10fda145d8df11"}; equal True
- `B.project_reopened`: stable {'beta1': True, 'beta2': True}; values {"beta1": {"results": 13, "rows": 100000}, "beta2": {"results": 13, "rows": 100000}}; equal True
- `B.replay_direct.anova_oneway.ok`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `B.replay_direct.anova_welch.ok`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `B.replay_direct.cor_pair.ok`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `B.replay_direct.t_welch.ok`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `B.replay_source.anova_oneway.ok`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `B.replay_source.anova_welch.ok`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `B.replay_source.cor_pair.ok`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `B.replay_source.t_welch.ok`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `B.result.anova_oneway.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.anova_oneway.tables`: stable {'beta1': True, 'beta2': True}; between artifacts: IDENTICAL (88 cells); oracle: {'beta1': {'F': True, 'df1': True, 'df2': True}, 'beta2': {'F': True, 'df1': True, 'df2': True}}
- `B.result.anova_oneway.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "7a42a8123368f69ca822d8e760ea944b1a2f34ba4aaff81f66768d8143c8cb5b", "beta2": "7a42a8123368f69ca822d8e760ea944b1a2f34ba4aaff81f66768d8143c8cb5b"}; equal True
- `B.result.anova_welch.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.anova_welch.tables`: stable {'beta1': True, 'beta2': True}; between artifacts: IDENTICAL (96 cells); oracle: {'beta1': {'F': True, 'df1': True, 'df2': True}, 'beta2': {'F': True, 'df1': True, 'df2': True}}
- `B.result.anova_welch.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "4aed9e9f2eca80a2c0268ee7249cef5433f0a01ddd0acf89495f4c19c504ddb7", "beta2": "4aed9e9f2eca80a2c0268ee7249cef5433f0a01ddd0acf89495f4c19c504ddb7"}; equal True
- `B.result.binom_exact.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.binom_exact.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "48b6dfe5c0c5a90da061e29fa5c3797778390bce3117383b9733165f4773f587", "beta2": "48b6dfe5c0c5a90da061e29fa5c3797778390bce3117383b9733165f4773f587"}; equal True
- `B.result.boot_mean.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.boot_mean.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "558538b6662cb937b11dbe3c8f3e1253f9d621568e46d60d690669da9d503133", "beta2": "558538b6662cb937b11dbe3c8f3e1253f9d621568e46d60d690669da9d503133"}; equal True
- `B.result.cor_pair.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.cor_pair.tables`: stable {'beta1': True, 'beta2': True}; between artifacts: IDENTICAL (8 cells); oracle: {'beta1': {'r': True, 't': True, 'lo': True, 'hi': True}, 'beta2': {'r': True, 't': True, 'lo': True, 'hi': True}}
- `B.result.cor_pair.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "a96e2912f4b4d3c18aa004e537ccace8cea9667eb73c67787fdca26fcd9829d2", "beta2": "a96e2912f4b4d3c18aa004e537ccace8cea9667eb73c67787fdca26fcd9829d2"}; equal True
- `B.result.equivalence_tost.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.equivalence_tost.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "3e16cee29aacc3979e073131c151796867a932f0f86744253a1abf63249928be", "beta2": "3e16cee29aacc3979e073131c151796867a932f0f86744253a1abf63249928be"}; equal True
- `B.result.glm_gamma.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.glm_gamma.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "90fcee72ebec6d9f4b7424c4d50c8573837b9123a5720c78cc5ba6b9843d1cda", "beta2": "90fcee72ebec6d9f4b7424c4d50c8573837b9123a5720c78cc5ba6b9843d1cda"}; equal True
- `B.result.glm_poisson.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.glm_poisson.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "1b8300cbd3e029a475e3f8ec1411caa3092b2f5e6641abe1ac78c5f5ff82edf9", "beta2": "1b8300cbd3e029a475e3f8ec1411caa3092b2f5e6641abe1ac78c5f5ff82edf9"}; equal True
- `B.result.kruskal_wallis.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.kruskal_wallis.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "8e58d6d859e40883d33e09a4bb0e6c0cacfdb9aec6987d0ff69ec0445a789dc1", "beta2": "8e58d6d859e40883d33e09a4bb0e6c0cacfdb9aec6987d0ff69ec0445a789dc1"}; equal True
- `B.result.lm.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.lm.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "426143ae352cc82e31bcb44df221a39af6f6f9abef84eb70a7490de51e475241", "beta2": "426143ae352cc82e31bcb44df221a39af6f6f9abef84eb70a7490de51e475241"}; equal True
- `B.result.lm_robust.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "ok", "beta2": "ok"}; equal True
- `B.result.lm_robust.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "2092109b1efc2e3c8c3e92949efcdf6efa713bb5e05fd8d905cd73a910cb8320", "beta2": "2092109b1efc2e3c8c3e92949efcdf6efa713bb5e05fd8d905cd73a910cb8320"}; equal True
- `B.result.mann_whitney.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "warning", "beta2": "warning"}; equal True
- `B.result.mann_whitney.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "31d33d6cb53c0e360eeb92c44d883c8f4b0abec3bcca407d4e676f1bd4cf14d5", "beta2": "31d33d6cb53c0e360eeb92c44d883c8f4b0abec3bcca407d4e676f1bd4cf14d5"}; equal True
- `B.result.t_welch.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "warning", "beta2": "warning"}; equal True
- `B.result.t_welch.tables`: stable {'beta1': True, 'beta2': True}; between artifacts: IDENTICAL (32 cells); oracle: {'beta1': {'t': True, 'df': True, 'lo': True, 'hi': True}, 'beta2': {'t': True, 'df': True, 'lo': True, 'hi': True}}
- `B.result.t_welch.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "9f8ec65adbbaf858701196d76c91a572cad0f3eb728f7767194ba74f003d70a5", "beta2": "9f8ec65adbbaf858701196d76c91a572cad0f3eb728f7767194ba74f003d70a5"}; equal True
- `E.ata.ATA-001.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "exit 0 / COMPLETED / ok", "beta2": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-001.tables`: stable {'beta1': True, 'beta2': True}; between artifacts: IDENTICAL (32 cells)
- `E.ata.ATA-001.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "0c018df8b3f10371a1f23f6bf979027c598ac86b262bd1adc236509f6fda27be", "beta2": "0c018df8b3f10371a1f23f6bf979027c598ac86b262bd1adc236509f6fda27be"}; equal True
- `E.ata.ATA-003.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "exit 0 / COMPLETED / ok", "beta2": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-003.tables`: stable {'beta1': True, 'beta2': True}; between artifacts: IDENTICAL (58 cells)
- `E.ata.ATA-003.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "11f5dbe3f100f5f352edb8e9bdc5ae279f7140b30e4eebab5e3a5598c6560783", "beta2": "11f5dbe3f100f5f352edb8e9bdc5ae279f7140b30e4eebab5e3a5598c6560783"}; equal True
- `E.ata.ATA-004.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "exit 0 / COMPLETED / ok", "beta2": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-004.tables`: stable {'beta1': True, 'beta2': True}; between artifacts: IDENTICAL (8 cells)
- `E.ata.ATA-004.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "5b6c7390d8359d3f9ffc87536a87707eab61608f84e2d17db134b05c3f5de1e1", "beta2": "5b6c7390d8359d3f9ffc87536a87707eab61608f84e2d17db134b05c3f5de1e1"}; equal True
- `E.ata.ATA-101.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "exit 0 / COMPLETED / ok", "beta2": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-101.tables`: stable {'beta1': True, 'beta2': True}; between artifacts: IDENTICAL (59 cells)
- `E.ata.ATA-101.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "f2187b445d787c270c2ab3efc0ac566d12a125cb60eaa02cd417828c1fe57841", "beta2": "f2187b445d787c270c2ab3efc0ac566d12a125cb60eaa02cd417828c1fe57841"}; equal True
- `E.ata.ATA-113.status`: stable {'beta1': True, 'beta2': True}; values {"beta1": "exit 0 / COMPLETED / ok", "beta2": "exit 0 / COMPLETED / ok"}; equal True
- `E.ata.ATA-113.tables`: stable {'beta1': True, 'beta2': True}; between artifacts: IDENTICAL (58 cells)
- `E.ata.ATA-113.tables_sha256`: stable {'beta1': True, 'beta2': True}; values {"beta1": "c0b82e01255f25e5aa4ee3945c26c6dffaa52bb835b3d763aa7af797df78ff89", "beta2": "c0b82e01255f25e5aa4ee3945c26c6dffaa52bb835b3d763aa7af797df78ff89"}; equal True
- `E.gui.clean_exit`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `E.gui.window_title`: stable {'beta1': True, 'beta2': True}; values {"beta1": "StatExplore 1.4.0-beta.1", "beta2": "StatExplore 1.4.0"}; equal False
- `E.selftest.ok`: stable {'beta1': True, 'beta2': True}; values {"beta1": true, "beta2": true}; equal True
- `K.verdict`: stable {'beta1': True, 'beta2': True}; values {"beta1": {"overall": "PASS", "contract": "SX-ACC-1.4.0b1-1", "mode": "targeted", "checks": 49, "pass": 49, "fail": 0, "blocked": 0, "completed": ["60", "61", "A3", "B1"]}, "beta2": {"overall": "PASS", "contract": "SX-ACC-1.4.0b2-1", "mode": "targeted", "checks": 49, "pass": 49, "fail": 0, "blocked"; equal False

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
