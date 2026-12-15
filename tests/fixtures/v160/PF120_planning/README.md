# PF120 - reliability / agreement / EFA / GLMM planning (v1.6.0, workstream H; P02, P04, P05, P06)

Synthetic designs only; frozen before any StatExplore planning output existed (commit order is the evidence).

| File | Produced by | Role |
|---|---|---|
| `designs.json` | hand-written | P04 cases (ICC width / power, alpha, Bland-Altman limits, kappa), P05 factor designs, adaptive-stopping calibration plan |
| `p04_reference.R` -> `expected_p04.json` | native R 4.6.2, independent of StatExplore | Bonett (2002) n (ICC, alpha), exact expected F-interval width of ICC(1) / ICC(C,1) by `integrate`, Walter et al. (1998) exact power (`pf`) and n, exact Feldt expected width, Carkeet exact LoA expected width (`qt(ncp)`, c4), kappa FCE width by FULL multinomial enumeration (exact expectation, P(undefined)) |
| `factor_reference.R` -> `native_factor_<case>.csv` | native R, pinned P05 draw order (WS_POWER_NOTES 1.7) | per replicate: dataset identity, status, Heywood, recovered, min congruence, max Phi error, PA retention |

GLMM planning (P02) scenarios live in PF119 (`bin_*`, `pois_*`, `nb2_alt`, `ordinal_alt`, `gee_*`).

Predeclared acceptance (CONTRACTS.md 0.1 / 7):
- P04 Bonett n and scan n: EXACT; closed-form widths / powers: SF (rel 1e-7) - the quadrature-based ICC width rel 1e-7;
  kappa simulation (app) vs exact enumeration: |mean - exact| <= 3 MCSE (MC tier, 20000 simulations).
- P05: dataset identity EXACT, status / recovered / retention EXACT except optimiser ties <= 0.5 % (listed); congruence
  PAR-like abs 1e-4. Known-truth sanity (strong2 recovery >= 0.95 lower bound; weak2 shows Heywood / failure counts).
- Adaptive stopping calibration (Bernoulli, known truth): empirical coverage of the reported 95 % interval >= 0.93 at
  every true power in {0.05, 0.5, 0.8, 0.95} (1000 runs each); the rule never stops below the minimum and stops at the
  maximum at the latest.
- `universal_ratio_refusal`: typed refusal `p05.universal_ratio`.
