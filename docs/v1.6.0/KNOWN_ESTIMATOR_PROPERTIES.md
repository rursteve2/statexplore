# StatExplore v1.6.0 — known estimator properties (P4)

Owner decision **OWN-160-18** (2026-12-15): four predeclared calibration checks missed their band because of a known
finite-sample property of the estimator, not an implementation defect. The routes ship; each property is recorded as a
**P4 known estimator property** and disclosed with the same text in the affected route's result notes and lesson. No
tolerance, band, seed or replicate was changed and nothing was rerun to obtain a pass.

Single source of the disclosure texts: `src/statexplore/core/known_properties.py` (`PROPERTIES`, `note(id)`).
Test: `tests/test_v160_ifix_round3.py::test_OWN_160_18_*` (every id below is listed here, its text is in the lesson's
limitations and in the route's result notes; positive / adverse controls).

| Id | Route | Calibration check (predeclared) | Result | Why it is an estimator property | Disclosed in |
|---|---|---|---|---|---|
| P4-R08-ALPHA-BIAS | R08 / R01 sample alpha (`rel_alpha`) | point bias of alpha-hat vs population alpha <= 3 MCSE and <= delta 0.01 (PF107 MC, population alpha 0.813319) | bias -0.00404 (5.9 MCSE) at n = 100, -0.00177 (4.7 MCSE) at n = 300; within delta; BCa / percentile / Feldt coverage PASS | the simulated means 0.809276 / 0.811545 equal the exact Feldt (1965) expectation 1 - (1 - alpha)(n - 1)/(n - 3) = 0.809474 / 0.812063 within 0.29 / 1.38 MCSE | result: table "Reliability coefficients" notes; lesson `method.R01` limitations |
| P4-PF112-C2-PHI | F02 / F07 oblique factor correlations (`fa_efa`) | PF112 C2: each of 3 Phi off-diagonals, abs(mean phi-hat - phi*) <= 3 MCSE and <= delta 0.02 (n = 500, R = 500, ML + quartimin) | bias -0.0095 / -0.0055 / -0.0110 (z 4.48 / 2.23 / 4.51); all within delta; C1 recovery and C3 pattern bias PASS | attenuation shrinks with n (investigation at n = 2000: -0.0022 / -0.0035 / -0.0056, z 1.30 / 1.62 / 3.19); the implementation reproduces native GPArotation and the numpy oracle on fixed data | result: table "Factor correlations (Phi)" notes (oblique rotations); lesson `method.F07` limitations |
| P4-P02-GEE-NULL | P02 simulation power with the GEE analysis (`design.simulate`, engine `gee`) | PF119 Type I gate of `gee_bin_null` (binary, 50 clusters, R = 1000): rejection rate within 3 MCSE of 0.05 | 0.071 (z 3.05): REVIEW_REQUIRED (isolated, < 4 MCSE) | every replicate's decision equals the native geepack refit (engine exact); the excess is the known small-sample anti-conservativeness of the robust sandwich SE with few clusters (Mancl & DeRouen 2001) — the simulation correctly reports the planned analysis' real Type I error | result: simulation messages of every GEE design; lesson `method.P01` limitations |
| P4-I03-RANDOM-SLOPE | I03 two-level imputation (2l.lmer, random slope) + I04 pooled LMM with a random slope | PF123 C2 cell C (J = 40, n_j = 8, ICC 0.2, tau1 = 0.3, R = 500): 95 % coverage of the w (level-2) coefficient within the band | 0.9189 vs band lower limit 0.9202 (z 3.14; 0.9152 including 14 non-converged replicates); bias -0.0005 (PASS); x coefficient PASS | an isolated REVIEW (not FAIL under CONTRACTS 0.1); slight undercoverage of Rubin intervals with a random slope in imputation and analysis, bias negligible; 5 mice 2l.lmer failures counted, not redrawn | result: pooled-record notes of every pooled mixed model with a random slope; lesson `mi.MI18` limitations |

## Evidence (raw, unchanged)

- **P4-R08-ALPHA-BIAS:** `E:\sx_v160_work\rel\evidence\mc_alpha.json` (raw MC); script
  `tests/fixtures/v160/PF107_reliability/mc_calibration.R` (committed dcf0fcc before the run; helper SHA-256
  ec2c9cc2…beff2); analysis `docs/v1.6.0/WS_REL_NOTES.md` section 5.
- **P4-PF112-C2-PHI:** `tests/fixtures/v160/PF112_factor_rotation/mc/results.json` (protocol run, attempt 2),
  `investigation_n2000.json`, `PROTOCOL.md` (run log and disposition), `truth.json`; `docs/v1.6.0/WS_EFA_NOTES.md`
  section 3 (PF112 row).
- **P4-P02-GEE-NULL:** `E:\sx_v160_work\power\evidence\PF119_gee_bin_null.json` (full R = 1000 run) and
  `pf119_full_junit.xml`; native reference `tests/fixtures/v160/PF119_refit_power/native_reference.R`, design
  `designs.json` (`gee_bin_null`); `docs/v1.6.0/WS_POWER_NOTES.md` sections 3 and 4.
- **P4-I03-RANDOM-SLOPE:** `tests/fixtures/v160/PF123_mi_calibration/RESULTS.md` (C2 cell C tables), `summary.json`,
  `PREDECLARED.md` (C2 design, committed 6c330ce before any replicate); raw per-replicate CSVs and logs
  `E:\sx_v160_work\mi\calib\` (`c2_twolevel.R`, `evidence\`); `docs/v1.6.0/WS_MI_NOTES.md` section 9.

The `E:\sx_v160_work\…` raw files are outside the repository; the integrator packages them with the release evidence
(release notes and the defect register carry the same four P4 entries, owned by the integrator).
