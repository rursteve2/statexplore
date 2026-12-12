# V15-PF17 — repeated-data MI calibration / coverage experiment: DESIGN (joint with the mi workstream)

Status: DESIGN ONLY (not run by the pool workstream; needs the mi workstream's production imputation engine and a
predeclared compute budget). Purpose: statistical behaviour of the whole MI pipeline (engine + routes + Rubin pooling),
which fixed-completion fixtures (PF06–PF11) cannot show.

Predeclared design:
- DGPs (known truth): D1 linear y = 1 + 0.5 x1 + 0.4 g + e, n = 200, MAR on y and x1 via logistic in g and x2
  (missing 30%); D2 logistic outcome, MAR on the outcome and a covariate; D3 Poisson with exposure (exposure complete);
  D4 misspecified imputation (an x1 × g interaction in the analysis but not in the imputation model) and D5 leakage
  control (imputation model omitting the outcome) as biased alternatives that MUST show undercoverage / bias.
- Estimands: the regression coefficients of the analysis model (MI-R03 / R04 / R05 routes, production bodies).
- Methods compared: production MI (m = 20, maxit 10, plan defaults), complete-case comparator, full-data oracle.
- Replications R = 2000 per DGP, seeds 17001 + r (independent streams recorded); failures counted (no re-draws).
- Outputs per estimand: bias, empirical SE, mean model SE, 95% CI coverage with its Monte Carlo SE
  sqrt(0.95 · 0.05 / R) ≈ 0.0049, FMI mean, failure count.
- Acceptance (predeclared): D1–D3 coverage within 0.95 ± 3 MC SE (0.935–0.965) and |bias| < 0.1 empirical SE; D4/D5
  must fall outside (negative controls); CC comparator reported, not judged.
- Runner: a script that calls statexplore.mi engine (mi) then statexplore.mi.routes.run per replicate; budget ~R × 3
  DGPs × fit time; run on an idle machine (lessons: shared-machine load), raw per-replicate results archived.
