# V15-PF17 — repeated-data MI calibration / coverage experiment: DESIGN (mi workstream; pool workstream review)

Status: DESIGN ONLY. The authoritative, machine-readable design is `design.json` (schema `sx-mi-pf17/1`), pinned
before any run (commit 7cea45e) and read by the runner `../mi_tools/pf17_run.py`. This README only summarizes it; if
the two ever disagree, `design.json` governs. `smoke_10reps_summary.json` is a 10-replicate smoke of the runner, not
a calibration claim. Purpose: statistical behaviour of the whole MI pipeline (application imputation engine +
Rubin pooling), which the fixed-completion fixtures (PF06-PF11) cannot show.

Predeclared design (from `design.json`):
- DGPs (known truth):
  - D1 (n = 200): x ~ N(0,1), y = 1 + 0.5 x + e; y missing with P = plogis(-0.5 + 1.0 x) (MAR on x).
    Estimands mean_y = 1.0, slope_y_on_x = 0.5. CC mean_y biased, CC slope unbiased; MI both approximately unbiased.
  - D2 (n = 200): same model; x missing with P = plogis(-1.0 + 1.0 (y - 1)) (MAR on the outcome).
    Estimands mean_x = 0.0, slope_y_on_x = 0.5. CC slope biased; MI with y as predictor approximately unbiased.
  - D3 (n = 300): x, z ~ N(0,1), y = 1 + 0.5 x + 0.5 z + 0.5 x z + e; y missing with P = plogis(-0.5 + 0.8 x).
    Estimand interaction_xz = 0.5. Variants: `misspecified` (y imputed from x and z only, no interaction) = ADVERSE
    control that must show the interaction attenuated toward 0; `passive_interaction` (passive product xz = x*z).
- Imputation: application engine `statexplore.mi.engine` (mice 3.20.0), method pmm, donors 5, m = 10, maxit = 10.
- Pooling: Rubin's rules with Barnard-Rubin df (nu_com = n - k), 95% t interval, computed by the experiment script
  itself (independent formulas, not the pool workstream's code). Methods compared: MI and complete case (CC).
- Replications R = 500 per DGP; replicate r (1..500) of DGP d uses data seed 170000 + 1000 d + r (numpy
  default_rng) and imputation seed 270000 + 1000 d + r. Every failed / refused replicate is counted and reported,
  never re-drawn or dropped.
- Outputs per cell (DGP x variant x estimand x method): bias, empirical SE, coverage, each with its Monte Carlo SE,
  and the failure count.
- Acceptance (predeclared): correctly specified MI |coverage - 0.95| <= 3 sqrt(0.95 x 0.05 / R_ok) (about 0.029 at
  R_ok = 500) and |mean(estimate) - truth| <= 3 MC SE of the mean estimate; the misspecified D3 variant must show
  the attenuation; CC is reported, not judged.
- Run: `python pf17_run.py run --design design.json --out <results.jsonl> --reps 500 --work <folder>`, one R job at
  a time on an otherwise idle machine, then `summarize`; the raw per-replicate lines are archived.

Design history: an earlier draft of this README (pool workstream) described a different, never-pinned design
(R = 2000, m = 20, five DGPs including logistic, Poisson and an outcome-omitting leakage control). It was superseded by
`design.json`, which was pinned first and is the design the runner implements; the differences are recorded in
`docs/v1.5.0/WS_FIX_NOTES.md` (item 1) as an open scope question, not silently adopted.
