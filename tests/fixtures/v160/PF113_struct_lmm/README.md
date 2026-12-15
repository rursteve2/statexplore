# PF113 - structured builder, nested / crossed / multi-slope Gaussian LMM (v1.6.0, workstream E)

Synthetic data only (`generate.py`, seed 113001; true parameters in the generator).

| File | Produced by | Role |
|---|---|---|
| `nested.csv` | generate.py | 12 sites x 15 persons, LOCAL person IDs reused per site (ambiguous nesting control) |
| `crossed.csv` | generate.py | 30 raters x 25 items, ~60 % of cells, connected |
| `slopes.csv` | generate.py | correlated RI + RS (group), crossed clinic with RS on x2 |
| `singular.csv` | generate.py | zero between-group variance (boundary) |
| `rankdef.csv` | generate.py | x3 = x1 + x2 exactly (rank-deficient design) |
| `disconnected.csv` | generate.py | two disconnected rater x item blocks |
| `expected.json` | expected.py + lmm_oracle.py | independent numpy profiled (RE)ML optimisation (Woodbury algebra), numerical Satterthwaite df, BLUPs; no statexplore import |
| `reference_r.json` | reference.R | native lme4 / lmerTest / pbkrtest (Satterthwaite and KR df) in a separate R session |

Oracle vs native check (before any app run): beta abs <= 1.4e-6, SE rel <= 5e-5, logLik abs <= 1.3e-7 (oracle optimum at
or above lme4's), Satterthwaite df rel <= 1.4e-4 - inside the CONTRACTS.md PAR tier.

App comparisons (tests/test_v160_mixed_lmm.py), tiers predeclared in CONTRACTS.md 0.1: OBJ (oracle deviance at the
app's theta, rel 1e-9 of the reported logLik), PAR (fixed effects abs 1e-4 max(1,|o|), variance parameters on the SD
scale abs 1e-3 max(1,|o|), SE rel 1e-3, df rel 1e-3), EXACT for counts, ids and refusal ids.

## Addendum (append-only)
`addendum_boundary.py` (seed 113002) writes `boundary.csv` (x and noise centred within each group: exact zero group variance) and `expected_boundary.json` (oracle theta = 0). The original `singular.csv` (true variance 0) is NOT at the boundary in its sample (oracle variance 0.0148) and stays a near-boundary control.
