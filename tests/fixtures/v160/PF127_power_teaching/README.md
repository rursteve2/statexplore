# PF127 power teaching (v1.6.0, workstream H; T01-T04 of P01-P06)

Synthetic data only. Every committed answer value comes from native R or an independent formula, never from the app.

| File | Produced by | Role |
|---|---|---|
| `sim17_reference.R` | hand-written, independent of StatExplore code | SIM17 closed forms per setting and the mixed-model equivalence datasets |
| `sim17_reference.json` | `Rscript sim17_reference.R <this folder>` (R 4.6.2, pinned library `r/library` on `.libPaths()`) | per setting: exact power of the pooled t test on the cluster means (`power.t.test(..., strict = TRUE)`), known-variance z power (`pnorm`), P(REML boundary) (`pf`), design effect |
| `sim17_equivalence_data.csv` | same run; R's own RNG (`set.seed(20261215)`, Mersenne-Twister / Inversion) | 42 balanced cluster-randomized datasets (7 designs x 6), y at 17 significant digits |
| `sim17_equivalence_native.csv` | same run | per dataset: `t.test(var.equal = TRUE)` on the cluster means, MSB / MSW, `lmerTest::lmer(y ~ trt + (1 | cluster), REML)` estimate / SE / Satterthwaite and Kenward-Roger df and p, `lme4::isSingular`, REML cluster variance |
| `data/ds.pilot_wards.csv`, `data/ds.pilot_scale.csv` | `teaching_library.datasets_power` generators (numpy PCG64, seeds 160901 / 160902), byte-pinned | synthetic pilot datasets of the worked examples |
| `examples_reference.R` -> `examples_expected.json` | `Rscript examples_reference.R <this folder>` (base R + jsonlite) | ex.SP01: grand mean, ward and residual variance by the balanced one-way ANOVA (= REML, interior; asserted MSB > MSW); ex.SP04: alpha = k / (k - 1) (1 - sum var_i / var_total). Appended unchanged to `teaching_library/data/examples_expected.json` |

Lesson and exercise numbers (method.P01/P03/P04/P05/P06, exercises/groupSP.json) are produced by the `r_check` snippet
stored with each lesson / exercise (native R, run by `tests/test_v150_teach_library.py`, relative 1e-9) and recomputed
independently in `tests/test_v160_power_teach.py` (scipy / numpy / statsmodels) and against the app's planning functions.

Predeclared acceptance (CONTRACTS.md 0.1; fixed before the app comparison):
- SIM17 closed forms vs `sim17_reference.json`: SF (relative 1e-7) for noncentral-t power and the F probability, CF
  (1e-10) for normal power and the design effect.
- SIM17 analysis on the equivalence datasets: estimate / t / MSB / MSW CF; p SF vs `t.test`; interior datasets
  (MSB > MSW) vs lmerTest: PAR (|log10 p| <= 1e-3, df relative 1e-3, SE relative 1e-3); boundary flag EXACT vs
  `isSingular`; at the boundary the Satterthwaite df is N - 2 (the mixed model's test differs, counted by SIM17).
- SIM17 Monte Carlo vs the exact power and P(boundary): within 4.5 Monte Carlo SE (V15-PF14 rule, as SIM14).
- ex.SP01 vs the app's REML fit: PAR relative 1e-4 (lme4 optimiser tolerance vs the exact solution); ex.SP04: 1e-7.

Observed in the reference run (R vs R, before any app comparison): interior lmerTest p vs t.test p within 2.5e-7 in
log10, Satterthwaite / Kenward-Roger df = 2J - 2 within 1e-6; `isSingular` equals MSB <= MSW in all 42 datasets.
