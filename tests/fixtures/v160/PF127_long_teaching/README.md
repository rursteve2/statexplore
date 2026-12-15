# PF127 (workstream F) - longitudinal teaching: worked examples ex.L06-ex.L08 and simulation SIM16

Synthetic data only. `data/*.csv` are the byte-pinned outputs of `teaching_library/datasets_long.py` (seeds 160601,
160602, 160603; generators and ground truth in that module).

| File | Role |
|---|---|
| `data/ds.typing_wb.csv` | 40 typists, unbalanced sessions; within +0.15 vs between -0.10 (opposite signs) |
| `data/ds.hip_mobility.csv` | 50 patients, irregular weeks 0-12, piecewise recovery (knot week 4) |
| `data/ds.bp_visits.csv` | 60 patients, months 0-5, AR(1) residuals, arm x month |
| `examples_reference.R` -> `examples_expected.json` | independent native lme4 / lmerTest / mmrm fits (person means by ave(); hinge pmax(week - 4, 0); mmrm ar1 with tighter optimiser) |
| `sim16_reference.R` -> `sim16_reference.json` | closed-form SIM16 population values (Cov / Var algebra) for 6 settings |

Committed before the app comparison. Tolerance for the worked examples: PAR tier relative 1e-4 (the app stops at its
optimiser tolerance; the reference uses a tighter optimum), as for the workstream E examples. SIM16 closed forms: CF
(1e-10); Monte Carlo: 4.5 MC standard errors (V15-PF14 rule).

## Note (2026-12-15)
The app registers these examples as ex.W06, ex.W07, ex.W08 (the prefix ex.L is used by workstream E's tests to select
their own examples); examples_expected.json here keeps its original keys ex.L06-ex.L08 (same values).
