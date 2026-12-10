# Workstream FXC — beta.3 re-audit corrections (BETA3-RA-01, -02, -07, -14 separation part, -15)

Branch `b3/fxc`, based on f5d1337. Re-audit: `E:\sx_b3_work\aud2\BETA3_REAUDIT_REPORT.md`. Scratch / raw outputs:
`E:\sx_b3_work\fxc\` (below: `fxc\…`). Red runs on f5d1337 used the read-only tree `E:\sx_b3_aud2\src`
(`fxc\t_red.bat`). The RA items are regressions of beta.3 corrections (beta.2 had no separation check), so red is
shown on f5d1337, not beta.2.

## BETA3-RA-01 (P3) — solver noise accepted as a separating direction

**Cause.** `sx_mn_separated` accepted `max(Z c) > 1e-7`. On E080 / E148 lpSolve (default settings) returned status 0
with max|c| ≈ 5e-8 and max(Zc) ≈ 2e-7: noise, not a direction.

**Fix** (`src/statexplore/analysis/multinom_rule.py`, R text `sx_mn_separated`). Derivation (also in the R comments):
- Every non-zero optimum of `max Σ Zc, Zc ≥ 0, -1 ≤ c ≤ 1` lies on the box (max|c| = 1): scaling a feasible c up
  raises the objective. So a returned point with max|c| ≤ 1e-3 is the origin (MLE exists) and a point strictly
  between origin and box is a solver failure.
- "Separated" only with a **re-verified certificate**: max|c| ≥ 1 − 1e-6 and, at ĉ = c / max|c| in double
  precision, every row z_ik·ĉ ≥ −1e-9·Σ|z_ik| (rounding allowance relative to the largest value the row can take)
  and max z_ik·ĉ ≥ 0.5/K. The last test never rejects a genuine certificate: U'U = nI and, for each category a,
  Σ_k (e_a − e_k)(e_a − e_k)' (reference coordinate removed) has smallest eigenvalue ≥ λ_K (1, 0.382, 0.268,
  0.209, 0.172 for K = 2..6, ≈ 1/K; `fxc\sep\betak.out`), so Z'Z ≥ nλ_K I and max_i |z_i·ĉ| ≥ √(λ_K/(K−1)) ≥ 1/K
  (computed K = 2..100). Observed genuine certificates: min row ≥ −3e-13 (`fxc\sep\lpexp.out`).
- Anything else is **inconclusive** and re-solved (RA-02).
- Reason text now says "verified linear-programming certificate" (was "exact linear-programming check").

**Tests** (`tests/test_b3_fxc.py`): `test_beta3_ra_01_solver_noise_is_not_reported_as_separation` (asserts the
trigger still occurs: default lpSolve returns 0 < max|c| < 1e-3 with max(Zc) > 1e-7; verdict = independent oracle =
converged), `test_beta3_ra_01_02_certificates_on_separated_and_legitimate_designs`,
`test_beta3_ra_01_07_app_paths_converged_and_lpsolveapi_recorded` (ordinary / Model Comparison / Discovery on E080,
each model's verdict = oracle). Oracle: capped-slack LP (scipy HiGHS) written in the test, QR-basis fallback.

**Status: fixed pending verification.**

## BETA3-RA-02 (P4) — lpSolve "infeasible" on legitimate data

**Fix.** Inconclusive solves are retried: default → no scaling + primal simplex → steepest-edge pricing → primal
simplex (`fxc\sep\lpexp2.out`, `fxc\sep\n508.out`: no single setting solved every audit set; no-scaling primal solved
all of E036/E070/E078/E080/E148/N272/N508). If all attempts stay inconclusive: a fit that is stationary
(λ ≤ 1e-6) with full-rank Newton information is converged only if the **information bound** proves the MLE exists:
for any separating direction v, v'g = Σ E_p[δ] ≥ 0, v'Iv = Σ Var_p(δ) ≤ max δ · v'g ≤ max δ · λ√(v'Iv), and
v'I₀v ≥ max δ²/(2K), so a separated design has flatness ≤ 2Kλ² at every full-rank estimate (exact). Rule
`sx_mn_sep_excluded`: flatness > max(1e-12, 200·K·max(λ, 1e-8)²) (factor 100, a floor on λ for score rounding, a
floor for eigenvalue rounding — a separated fit computed −2e-17). Otherwise not converged, `not_at_mle`, with the
reason. Full rank is essential: separated fits often drop the collapsed direction (e.g. the factor-cell case:
rank 5 of 6, flatness 4.8e-12), and then the decrement does not cover it.

**Evidence of safety.** Across the 2,578 sets the fallback "would clear" 0 separated sets (and 56 of the 71
legitimate LP-run sets); in practice it was never needed — every set was decided by the LP (`fxc\sep\i_*.csv`,
columns `lp`, `att`, `fb`, `rk`).

**Tests:** `test_beta3_ra_02_failed_solve_is_retried_and_decided` (asserts default lpSolve status ≠ 0 on all five
sets; E036/E070/E078/N272 converged, N508 flagged `separation`, both = oracle),
`test_beta3_ra_02_inconclusive_check_decided_by_the_information_bound` (lpSolveAPI masked: legitimate sets
converged by the bound, N508 not converged `not_at_mle` "lpSolveAPI is not available"), plus the masked part of the
certificate test (all four separated designs stay not converged).

Behaviour change to note: with lpSolveAPI missing, a legitimate fit whose check was triggered is now converged when
the bound proves the MLE exists (was always not converged). Separated fits remain not converged.

**Status: fixed pending verification.**

## Sweep against the re-auditor's oracle (RA-01 / RA-02 required outcome)

The re-auditor's `sep\sweep.R` (families A, B, C, E, G, N, M, F; same seeds) re-run with this branch's R text
(`fxc\sep\sweep_i.R`, instrumented only to record LP outcome / attempt / fallback / rank) and their unmodified oracle
(`fxc\sep\oracle.py`, path changed only):

| Run | Sets | Agree | Disagree | Raw |
|---|---|---|---|---|
| small (A, B, C, E, G) | 1,660 | 1,660 | 0 | `fxc\sep\oracle_i_small.out` |
| near (N, M) | 900 | 899 | 0 | `fxc\sep\oracle_i_near.out` (N518: their oracle fails, as in their run) |
| large (F) | 18 | 18 | 0 | `fxc\sep\oracle_i_large.out` / `oracle_large.out` |

Zero false flags, zero missed / unnamed separations, zero legitimate fits shown not converged (f5d1337: 2 false
flags, 4 legitimate not converged, 1 separated set not named). N518 (oracle failure in both audits): the app
verdict is separation from a re-verified certificate, found on the second attempt (rank 29 of 30). Worst time
37.1 s (n = 50,000, K = 5; f5d1337: 37.9 s). Red on f5d1337: `fxc\sep\red_e_base.out`; green: `green_e_new.out`.

## BETA3-RA-07 (P4) — lpSolveAPI not recorded

**Changed:** `analysis/builders.py` (multinom_reg packages `["nnet", "car"]` → `["nnet", "lpSolveAPI"]`; `car` is
not called — the generated R contains no `car::`; Type II tests are `sx_mn_type2`), `analysis/comparison.py`
(multinomial: `["nnet", "lpSolveAPI"]`), `discovery/engine.py` (`ENGINE_PACKAGES` + `lpSolveAPI`, recorded for every
run and validation chunk; new `FAMILY_PACKAGES` so `_engine_id(…, family)` keys on lpSolveAPI only for the
multinomial family — rows of every other family keep exactly their previous identity and stay continuable /
reusable, as the FIT_RULES 5 design requires), `core/registry.py` (C42 packages). Historical results keep their
stored engine records (car stays in them). lpSolveAPI 5.5.2.0-17.15 is already in `r/packages.lock.json`; no new
dependency. Tests: `test_beta3_ra_07_declared_packages`, the app-path test (ordinary / comparison / Discovery record
the lpSolveAPI version; no car; `_engine_id` unchanged for gaussian, changed for multinomial).
**Status: fixed pending verification.**

## BETA3-RA-14 (P4) — stale statements (my part: registry, R text, release-note separation rows)

`core/registry.py` C42: "singular information … (sparse categories / separation) is refused" now says separation is
refused only when the information is numerically singular, otherwise flagged; separation line describes the
re-verified certificate and the `not_at_mle` outcome of an incomplete check; inference no longer says "(car)".
Module docstring step 4, R comments and reason text: no "exact" claim. Release notes: §1 Decision-2 row, §2 5a
(new re-audit paragraph incl. RA-07), §9 item 2. Test: `test_beta3_ra_14_separation_statements_agree`.
Not mine (FXD): `make_registers.py:255-256, 583-584, 512`, `WS_FXB_NOTES.md`, release notes `:193-195`,
`packaging/acceptance_kit/README.md:90`.
**Status: fixed pending verification** (my part).

## BETA3-RA-15 (P4) — two guard parts unpinned

Tests in `tests/test_b3_iso.py` (kept in that module, see its comment): 
`test_beta3_ra_15_bundle_save_after_switch_opens_no_folder_dialog` (real code window, real switch while it is open,
press "Save reproducibility bundle": no folder dialog, nothing written, withdrawn note; positive control first) and
`test_beta3_ra_15_s13_generation_half_stops_a_superseded_versions_completion` (same project and context throughout:
Generate pressed twice while the versions check runs; the first completion draws once, the superseded second one
must not draw). Mutation evidence (`fxc\iso\mutate.py`, `run_mut.bat`): m0 15 passed (`mut_m0.out`); m7 (guard at
`eda.py` `_save` start removed) 1 failed = the new bundle test (`mut_m7.out`); m4 (`gen != self.generation` half
removed) 1 failed = the new S-13 test (`mut_m4.out`). No product change.
**Status: fixed pending verification.**

## Test runs (this branch, one at a time; raw in `fxc\runs\`)

`cmd.exe /c 'E:\sx_b3_work\t_fxc.bat <label> tests\<file>.py'`: test_b3_fxc 7 passed; test_b3_fxa 7;
test_b3_d03 22; test_b2_stat_multinom 4; test_w1_02_stats 50; test_w1_08_compare 8; test_b3_iso 15;
test_discovery_families 8; test_v135 210; test_a4_predictor_order 12; test_b3_kit (`-p no:randomly`) 10. All passed,
0 failed. Kit case B3 from source (`fxc\kit\run_b3.py full`): 23 / 23 PASS, `verify: []` (`fxc\kit\run_full.out`).
Red: `fxc\red_fxc_f5d1337.out` (7 failed on f5d1337); green: `fxc\green_fxc.out` (7 passed).

## Functions touched outside the obvious area (merge risk)
- `discovery/engine.py`: `ENGINE_PACKAGES`, new `FAMILY_PACKAGES`, `_engine_id` (fit identity / resume / cache).
- `analysis/comparison.py`: multinomial package list.
- `docs/v1.4.0-beta.3/RELEASE_NOTES_v1.4.0-beta.3.md`: §1 Decision-2 row, §2 5a, §9 item 2 (separation rows only).
- Registers generated from the registry (capability register) will show C42 packages `nnet, lpSolveAPI`: the
  integrator / FXD should regenerate.

## Suggested kit additions (integrator)
- B3.d03: E080 (single crossing, K = 4, generator in `tests/test_b3_fxc.py` `GEN_R`) converged with no flag, and N508
  flagged `multinom.fit.separation`; an engine record of a multinomial result contains `lpSolveAPI`.
