# PF121-PF123 MI calibration: results (StatExplore v1.6.0, workstream I)

Run on 2026-12-15, 06:31 to 09:45 local, with at most 2 concurrent R processes (R 4.6.2, mice 3.20.0, lme4 2.1.0, survey 4.5). The designs, bands, m, R and seeds follow `tests/fixtures/v160/PF123_mi_calibration/PREDECLARED.md` exactly. Seeds are `set.seed(base + r)` for r = 1..R, with that same seed passed to `mice(seed=)`. No replicate was redrawn, skipped or rerun with another seed. Machine-readable results are in `summary.json`. Post-hoc characterisation is in `diagnostics.json` and does not change any verdict.

## Overall verdicts

| study / route | verdict |
|---|---|
| C1 I01 PMM guidance (flag rule + norm TAIL, pmm/norm MCAR) | **PASS** (flag TAIL 1.000, MCAR 0.034); pmm TAIL is a characterisation only: bias -0.059, coverage 0.808 |
| C2 I03 two-level LMM (cells A, B, C) | **REVIEW_REQUIRED**: one isolated check, cell C w coverage 0.919 against band lower limit 0.920, z = 3.14 |
| C2 I04 GLMM (cell D) | **PASS** |
| C3 I05 alpha (A1, A2) | **FAIL**: bias -0.0036 / -0.0086 is within delta 0.02 but 5.5 / 8.8 MCSE |
| C3 I05 ICC / variance components (I1, I2) | **FAIL**: ICC bias -0.025 / -0.039 is beyond delta; log sigma_b^2 bias -0.25 / -0.17; I1 withheld rate 7.8 % > 5 % |
| C4 I06 EFA after MI | **FAIL**: withheld rate 43.3 % (Heywood bootstrap fits); among the remaining replicates, main-loading bias up to 6 MCSE |
| C5 I08 survey MI feasibility | **REVIEW_REQUIRED** (mean coverage 0.914, z = 3.70). Under OWN-160-08 not every check passes, so the route **stays refused** (`mi.route.r14.refused`) |

## Verdict rules as implemented
- Each check is either bias or coverage for one estimand.
- Bias check: z = |bias| / (SD(est)/sqrt(R_used)). It is PASS when z <= 3 and |bias| <= delta. It is REVIEW when 3 < z <= 4. It is FAIL when z > 4 or |bias| > delta.
- Coverage check: z = |c - 0.95| / sqrt(0.95 x 0.05 / R_used), classified with the same 3 / 4 thresholds.
- Route verdict:
  - FAIL when any check is FAIL, or when two or more checks are not PASS.
  - REVIEW_REQUIRED when exactly one check is REVIEW.
  - PASS otherwise.
  - Extra FAIL conditions:
    - C1 criterion (a) is not met;
    - the C3 ICC withheld rate is above 5 %;
    - the C4 withheld rate is above 5 %. This one is the orchestrator's clarification and is not in PREDECLARED.md.
- Route grouping (an interpretation):
  - C1: the three pass checks plus (a).
  - C2: I03 = cells A to C, I04 = cell D.
  - C3: alpha = A1 + A2; ICC = I1 + I2.
  - C4: one route with 24 checks.
  - C5: one route with 4 checks.
  - Per-cell verdicts are also in summary.json.

## Interpretation choices and deviations (documented, not tuned)
1. **C2 non-convergence.** PREDECLARED counts "non-convergence" as a failed replicate. A replicate counts as non-converged when any of its m analysis fits (lmer/glmer) raised an lme4 warning containing "converge". Such replicates are excluded from the primary checks (status `nonconv`). A sensitivity table that includes them is given, and the verdicts do not change. Singular fits are not counted as non-convergence. Warnings inside mice's own 2l fits are not treated as failures. In cell D, one `vcov.merMod` warning ("finite-difference Hessian not PD, falling back to RX") was emitted outside the capture and was not counted.
2. **C2 cell D random-intercept variance.** "ICC 0.2 on the latent scale" was implemented as tau0^2 = (pi^2/3) x ICC/(1-ICC) = 0.822, using the logistic latent residual variance. The estimand (fixed effects 0.7 and 0.4) does not depend on this choice.
3. **C2 cell C failures.** 5 of 500 replicates failed because mice 2l.lmer stopped with "non-conformable arguments" at iteration 1. They are counted as failed and not redrawn.
4. **C2 data-generation order.** Draws are made in this order: w (per cluster), x, z, u0, u1, e, then the missingness uniforms. The comparator (single-level pmm, cluster ignored, cell B) uses the same replicate data and seed.
5. **C3 ICC data-generating process.** PREDECLARED does not fix the total variance. The total variance was set to 1 (a_j ~ N(0, ICC), e ~ N(0, 1 - ICC), mu = 0), which makes v = 0.5(a+e) + N(0, 0.75) have variance 1 and correlation 0.5 with y. True log sigma_b^2 = log ICC and true log sigma_w^2 = log(1 - ICC).
6. **C3 withheld replicates.** A withheld replicate (sigma_b^2 <= 0 in any imputation) is excluded from all three ICC-route checks: bias and coverage are computed over non-withheld replicates.
7. **C3 back-transformation.** The pooled alpha is 1 - exp(qbar) with the CI back-transformed. The pooled ICC is the inverse of the z transform applied to qbar, also with the CI back-transformed.
8. **C4 invalid-fit definition.** This was received mid-task from the orchestrating agent, before any C4 main replicate ran, so there was no rerun. A fit is invalid when one of three conditions holds:
   - factanal errors;
   - any uniqueness <= 0.005;
   - the minimum Tucker congruence with the reference is below 0.90.

   An imputation with more than 5 invalid bootstrap fits out of 100 makes the replicate WITHHELD, and nothing is pooled for it. The same three conditions on an imputation's own fit make the replicate a structure mismatch, which is also withheld. A withheld rate above 5 % is a route FAIL. That last rule comes from the orchestrator, not from PREDECLARED.md.

   Alignment works as follows:
   - The reference (factanal on the mean correlation matrix) is first aligned, by permutation and signs, to the true loading matrix, so that columns match the estimand.
   - Every completed-data solution and every bootstrap solution is then aligned to that reference.
   - The within variance of each loading is the variance of the valid aligned bootstrap loadings.
9. **C5 sampling details.** PSUs are 50 consecutive units within a stratum (160/120/80/40 PSUs per stratum).
   - pi_PSU = 10 / (number of PSUs in the stratum), and the unit pi uses the population mean and SD of y.
   - In mice, the stratum dummies are dropped as collinear with the PSU factor (mice loggedEvents). This is expected, because PSU is nested in stratum.
   - When a selected PSU yields no sampled units, degf is computed from the realised design (for example 35 instead of 36).
   - The population is stored in `c5_population.rds`. Census slope = 0.61021, population mean = 1.45987.
10. **C1 shared data.** Both methods of a cell share one dataset per replicate, using set.seed(base + r).
11. **Pilot replicates.** The pilot runs used the real seeds, so the deterministic replicates r = 1..3 come from the `*_pilot.csv` files and were not rerun. Two exceptions:
    - The C4 pilot file was deleted and rerun in the main run after diagnostic columns were added.
    - The first C1 pilot crashed before writing anything (wrong CI column name), was fixed and rerun.

## Diagnostics (post hoc, characterisation only, separate seeds 990000 + r, NOT verdict inputs)
- **Complete-data alpha (no missingness, no MI).** Bias is -0.0019 (n = 200, z = 3.0) and -0.0027 (n = 100, z = 3.1). The estimator's own finite-sample bias is therefore already at the 3-MCSE edge at R = 1000. Under MI the bias roughly doubles (n = 200) to triples (n = 100).
- **Complete-data ICC.** ICC bias is +0.0006 at ICC 0.2 and -0.003 at ICC 0.4, and sigma_b^2 <= 0 occurs in 0.1 % of replicates. The large ICC / sigma_b^2 bias and the 7.8 % withheld rate in C3 come from the MI step, not from the estimator. This is consistent with an imputation model y ~ v + (1|g) that omits the cluster mean of v and therefore shrinks between-cluster variance (an interpretation, not verified).
- **C4 bootstrap fits.** 14,148 of 400,000 bootstrap fits were invalid:
  - 14,006 Heywood (uniqueness at the 0.005 bound);
  - 437 with congruence below 0.90 (these overlap with the Heywood fits);
  - 0 errors.

  166 replicates were withheld for bootstrap reasons only and 7 for an imputation-level structure mismatch. The 227 non-withheld replicates are a selected subset.
- **C1 flag components (mean over replicates).**
  - TAIL: n_mis 40.0, beyond 0.097, outer 0.829.
  - MCAR: n_mis 50.3, beyond 0.012, outer 0.112.

## Check tables

### C1 - I01 PMM guidance (PF121)

Flag rate TAIL = 1.000 (R=500), MCAR = 0.034 (R=500); criterion (a) PASS. Route verdict (checks TAIL norm, MCAR pmm, MCAR norm + (a)): **PASS**. TAIL pmm = characterisation only.

#### C1 slope (delta 0.05)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TAIL pmm | 0.8000 | 500 | 0 | 0 | 0 | 0.7412 | -0.0588 | 0.0055 | 10.67 | FAIL | 0.8080 | 0.0097 | [0.9208, 0.9792] | FAIL |
| TAIL norm | 0.8000 | 500 | 0 | 0 | 0 | 0.7948 | -0.0052 | 0.0043 | 1.22 | PASS | 0.9540 | 0.0097 | [0.9208, 0.9792] | PASS |
| MCAR pmm | 0.8000 | 500 | 0 | 0 | 0 | 0.7938 | -0.0062 | 0.0037 | 1.67 | PASS | 0.9400 | 0.0097 | [0.9208, 0.9792] | PASS |
| MCAR norm | 0.8000 | 500 | 0 | 0 | 0 | 0.8020 | +0.0020 | 0.0037 | 0.53 | PASS | 0.9500 | 0.0097 | [0.9208, 0.9792] | PASS |

### C2 - I03/I04 two-level MI + pooled LMM/GLMM (PF122)

Cell A: cell verdict **PASS**; runtime 29.3 min.

#### C2 cell A (2l imputation; primary = excluding replicates with analysis-model convergence warnings)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x | 0.5000 | 498 | 0 | 0 | 2 | 0.4999 | -0.0001 | 0.0032 | 0.04 | PASS | 0.9518 | 0.0098 | [0.9207, 0.9793] | PASS |
| w | 0.4000 | 498 | 0 | 0 | 2 | 0.4074 | +0.0074 | 0.0042 | 1.78 | PASS | 0.9337 | 0.0098 | [0.9207, 0.9793] | PASS |

#### C2 cell A sensitivity: including non-converged replicates

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x | 0.5000 | 500 | 0 | 0 | 2 | 0.4998 | -0.0002 | 0.0032 | 0.07 | PASS | 0.9520 | 0.0097 | [0.9208, 0.9792] | PASS |
| w | 0.4000 | 500 | 0 | 0 | 2 | 0.4073 | +0.0073 | 0.0042 | 1.74 | PASS | 0.9340 | 0.0097 | [0.9208, 0.9792] | PASS |

Cell B: cell verdict **PASS**; runtime 38.2 min.

#### C2 cell B (2l imputation; primary = excluding replicates with analysis-model convergence warnings)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x | 0.5000 | 500 | 0 | 0 | 0 | 0.4936 | -0.0064 | 0.0037 | 1.75 | PASS | 0.9420 | 0.0097 | [0.9208, 0.9792] | PASS |
| w | 0.4000 | 500 | 0 | 0 | 0 | 0.4039 | +0.0039 | 0.0050 | 0.77 | PASS | 0.9340 | 0.0097 | [0.9208, 0.9792] | PASS |

#### C2 cell B comparator: single-level pmm, cluster ignored (CHARACTERISATION ONLY)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x | 0.5000 | 500 | 0 | 0 | 0 | 0.4894 | -0.0106 | 0.0037 | 2.83 | PASS | 0.9340 | 0.0097 | [0.9208, 0.9792] | PASS |
| w | 0.4000 | 500 | 0 | 0 | 0 | 0.3992 | -0.0008 | 0.0050 | 0.16 | PASS | 0.9200 | 0.0097 | [0.9208, 0.9792] | REVIEW |

Cell C: cell verdict **REVIEW_REQUIRED**; runtime 30.8 min.

#### C2 cell C (2l imputation; primary = excluding replicates with analysis-model convergence warnings)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x | 0.5000 | 481 | 5 | 0 | 14 | 0.4991 | -0.0009 | 0.0040 | 0.21 | PASS | 0.9376 | 0.0099 | [0.9202, 0.9798] | PASS |
| w | 0.4000 | 481 | 5 | 0 | 14 | 0.3995 | -0.0005 | 0.0050 | 0.10 | PASS | 0.9189 | 0.0099 | [0.9202, 0.9798] | REVIEW |

#### C2 cell C sensitivity: including non-converged replicates

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x | 0.5000 | 495 | 5 | 0 | 14 | 0.4990 | -0.0010 | 0.0040 | 0.25 | PASS | 0.9374 | 0.0098 | [0.9206, 0.9794] | PASS |
| w | 0.4000 | 495 | 5 | 0 | 14 | 0.4005 | +0.0005 | 0.0049 | 0.11 | PASS | 0.9152 | 0.0098 | [0.9206, 0.9794] | REVIEW |

Cell D: cell verdict **PASS**; runtime 91.1 min.

#### C2 cell D (2l imputation; primary = excluding replicates with analysis-model convergence warnings)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x | 0.7000 | 499 | 0 | 0 | 1 | 0.7072 | +0.0072 | 0.0080 | 0.91 | PASS | 0.9539 | 0.0098 | [0.9207, 0.9793] | PASS |
| w | 0.4000 | 499 | 0 | 0 | 1 | 0.3985 | -0.0015 | 0.0096 | 0.15 | PASS | 0.9459 | 0.0098 | [0.9207, 0.9793] | PASS |

#### C2 cell D sensitivity: including non-converged replicates

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| x | 0.7000 | 500 | 0 | 0 | 1 | 0.7071 | +0.0071 | 0.0080 | 0.89 | PASS | 0.9540 | 0.0097 | [0.9208, 0.9792] | PASS |
| w | 0.4000 | 500 | 0 | 0 | 1 | 0.3991 | -0.0009 | 0.0096 | 0.09 | PASS | 0.9460 | 0.0097 | [0.9208, 0.9792] | PASS |

Route I03 (LMM, cells A,B,C): **REVIEW_REQUIRED**. Route I04 (GLMM, cell D): **PASS**.

### C3 - I05 pooled reliability / ICC / variance components (PF123)

#### C3 cell A1 (runtime 21.1 min, cell verdict FAIL)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| alpha | 0.8277 | 1000 | 0 | 0 | 0 | 0.8241 | -0.0036 | 0.0007 | 5.48 | FAIL | 0.9450 | 0.0069 | [0.9293, 0.9707] | PASS |

#### C3 cell A2 (runtime 18.1 min, cell verdict FAIL)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| alpha | 0.8277 | 1000 | 0 | 0 | 0 | 0.8192 | -0.0086 | 0.0010 | 8.76 | FAIL | 0.9390 | 0.0069 | [0.9293, 0.9707] | PASS |

Cell I1 withheld rate (sigma_b^2 <= 0 in any imputation) = 0.0780 (limit 0.05): FAIL

#### C3 cell I1 (runtime 50.6 min, cell verdict FAIL)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| icc | 0.2000 | 922 | 0 | 78 | 0 | 0.1750 | -0.0250 | 0.0023 | 11.04 | FAIL | 0.9805 | 0.0072 | [0.9285, 0.9715] | FAIL |
| log_sb2 | -1.6094 | 922 | 0 | 78 | 0 | -1.8639 | -0.2545 | 0.0158 | 16.14 | FAIL | 0.9881 | 0.0072 | [0.9285, 0.9715] | FAIL |
| log_sw2 | -0.2231 | 922 | 0 | 78 | 0 | -0.2116 | +0.0115 | 0.0043 | 2.70 | PASS | 0.9447 | 0.0072 | [0.9285, 0.9715] | PASS |

Cell I2 withheld rate (sigma_b^2 <= 0 in any imputation) = 0.0000 (limit 0.05): PASS

#### C3 cell I2 (runtime 51.0 min, cell verdict FAIL)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| icc | 0.4000 | 1000 | 0 | 0 | 0 | 0.3612 | -0.0388 | 0.0028 | 13.78 | FAIL | 0.9170 | 0.0069 | [0.9293, 0.9707] | FAIL |
| log_sb2 | -0.9163 | 1000 | 0 | 0 | 0 | -1.0835 | -0.1672 | 0.0115 | 14.56 | FAIL | 0.9620 | 0.0069 | [0.9293, 0.9707] | PASS |
| log_sw2 | -0.5108 | 1000 | 0 | 0 | 0 | -0.4854 | +0.0255 | 0.0043 | 5.96 | FAIL | 0.9470 | 0.0069 | [0.9293, 0.9707] | PASS |

Route alpha (A1,A2): **FAIL**. Route ICC/variance components (I1,I2): **FAIL**.

### C4 - I06 factor inference after MI (PF123)

R = 400 replicates; withheld 173 (rate 0.4325; > 0.05 = FAIL per orchestrator clarification); structure-mismatch replicates 7; failed 0; invalid bootstrap fits total 14148. Route verdict: **FAIL**. Runtime 28.0 min.

#### C4 loadings (delta 0.03)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L1F1 | 0.7500 | 227 | 0 | 173 | 0 | 0.7295 | -0.0205 | 0.0034 | 6.08 | FAIL | 0.9956 | 0.0145 | [0.9066, 0.9934] | REVIEW |
| L2F1 | 0.6500 | 227 | 0 | 173 | 0 | 0.6640 | +0.0140 | 0.0037 | 3.83 | REVIEW | 0.9736 | 0.0145 | [0.9066, 0.9934] | PASS |
| L3F1 | 0.5500 | 227 | 0 | 173 | 0 | 0.5690 | +0.0190 | 0.0034 | 5.51 | FAIL | 0.9648 | 0.0145 | [0.9066, 0.9934] | PASS |
| L4F1 | 0.0000 | 227 | 0 | 173 | 0 | 0.0052 | +0.0052 | 0.0040 | 1.28 | PASS | 0.9471 | 0.0145 | [0.9066, 0.9934] | PASS |
| L5F1 | 0.0000 | 227 | 0 | 173 | 0 | -0.0119 | -0.0119 | 0.0033 | 3.59 | REVIEW | 0.9604 | 0.0145 | [0.9066, 0.9934] | PASS |
| L6F1 | 0.0000 | 227 | 0 | 173 | 0 | 0.0053 | +0.0053 | 0.0034 | 1.55 | PASS | 0.9648 | 0.0145 | [0.9066, 0.9934] | PASS |
| L1F2 | 0.0000 | 227 | 0 | 173 | 0 | -0.0000 | -0.0000 | 0.0036 | 0.01 | PASS | 0.9692 | 0.0145 | [0.9066, 0.9934] | PASS |
| L2F2 | 0.0000 | 227 | 0 | 173 | 0 | -0.0002 | -0.0002 | 0.0037 | 0.05 | PASS | 0.9604 | 0.0145 | [0.9066, 0.9934] | PASS |
| L3F2 | 0.0000 | 227 | 0 | 173 | 0 | -0.0012 | -0.0012 | 0.0034 | 0.36 | PASS | 0.9648 | 0.0145 | [0.9066, 0.9934] | PASS |
| L4F2 | 0.7500 | 227 | 0 | 173 | 0 | 0.7312 | -0.0188 | 0.0039 | 4.77 | FAIL | 0.9780 | 0.0145 | [0.9066, 0.9934] | PASS |
| L5F2 | 0.6500 | 227 | 0 | 173 | 0 | 0.6670 | +0.0170 | 0.0032 | 5.30 | FAIL | 0.9692 | 0.0145 | [0.9066, 0.9934] | PASS |
| L6F2 | 0.5500 | 227 | 0 | 173 | 0 | 0.5610 | +0.0110 | 0.0035 | 3.12 | REVIEW | 0.9692 | 0.0145 | [0.9066, 0.9934] | PASS |

### C5 - I08 survey-design MI feasibility (PF122/PF123)

Route verdict **REVIEW_REQUIRED**; OWN-160-08 (ship only if every check passes): NOT every check passes -> route stays refused. Runtime 6.9 min.

#### C5 (slope delta 0.02, mean delta 0.05)

| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| slope | 0.6102 | 500 | 0 | 0 | 0 | 0.6035 | -0.0067 | 0.0051 | 1.32 | PASS | 0.9300 | 0.0097 | [0.9208, 0.9792] | PASS |
| mean | 1.4599 | 500 | 0 | 0 | 0 | 1.4762 | +0.0163 | 0.0074 | 2.20 | PASS | 0.9140 | 0.0097 | [0.9208, 0.9792] | REVIEW |
