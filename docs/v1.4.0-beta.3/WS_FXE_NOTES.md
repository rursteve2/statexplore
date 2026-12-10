# Workstream FXE — beta.3 second re-audit corrections (BETA3-RB-01, -05, -06)

Branch `b3/fxe`, based on fef4274. Report: `E:\sx_b3_work\aud3\BETA3_REAUDIT2_REPORT.md`. Scratch / raw outputs:
`E:\sx_b3_work\fxe\` (below: `fxe\…`). The RB items are regressions or gaps of beta.3 corrections (beta.2 had no
separation check and no `lpSolveAPI`), so red is shown on fef4274 (the re-audited tree `E:\sx_b3_aud3`, read-only;
`fxe\t_red.bat`), not on beta.2.

## BETA3-RB-01 (P3) — separated fit reported converged after contradicting LP answers

**Cause.** `sx_mn_separated` returned at the first attempt that gave an answer. On J502 / K444 (quasi-separation on
`x1`, `x4` = `x1` plus relative noise 1e-9, at the basis rank cut) the default attempt returns a box vertex that fails
the 1e-9 certificate re-check; the next attempt (no scaling, primal simplex) returns the origin, which was taken as
"not separated". The fit was then reported converged (max|coef| 4e14 / 2.4e11) in Model Comparison.

**Fix** (`src/statexplore/analysis/multinom_rule.py`, R text):
- `sx_mn_separated`: once any attempt returned a point on the box (a candidate direction), a later origin is a
  contradiction, recorded as "the origin was returned after another attempt returned a point on the box", and the
  check stays inconclusive. The result is "separated" (some attempt's certificate verifies) or inconclusive; it is
  never "not separated". An inconclusive check gives `not_at_mle` with the reason unless the information bound clears
  the fit. It cannot clear J502 or K444: their flatness is at most 1e-16.
- Guard (defence in depth): a fit whose information has collapsed to the rounding level, `flatness <= 1e-15`
  (`sx_mn_flat_zero`, about 4.5 machine epsilons of the information at B = 0), is never presented as converged. The
  reason is "the information has collapsed to the rounding level …". A verified certificate still names such a fit
  `separation`. This is the scale-free form of "exploding coefficients": diverging coefficients saturate the
  probabilities along that direction, and the information there goes to zero. Raw max|coef| is scale-dependent, and
  legitimate fits with nearly aliased predictors have huge coefficients, so it cannot be used. Margin: over all
  re-audit sweep sets, the smallest flatness of a legitimately converged fit is 6.4e-14 (I065). J502 and K444 have
  -8.5e-17 and 1.5e-23.
- Module docstring step 4 and R comments updated.

**Tests** (`tests/test_b3_fxe.py`, generators re-implemented with the auditors' seeds, oracle from
`tests/test_b3_fxc.py`):
- `test_beta3_rb_01_origin_after_a_box_point_is_inconclusive`: asserts the trigger occurs (a box point, then an
  origin at a later attempt) and that the oracle says separated. Checks J502 and K444: not converged, `not_at_mle`,
  contradiction in the reason. The J502 sub-models `y ~ x1` and `y ~ x1 + x2` keep `separation`.
- `test_beta3_rb_01_guard_collapsed_information_is_never_converged`: the LP is replaced by an unverified FALSE.
  J502 and K444 are still not converged (guard reason). Positive control: I065, which is legitimate per the oracle,
  stays converged.
- `test_beta3_rb_01_app_paths_do_not_report_j502_converged`: Model Comparison "large" is not converged and flagged
  (fef4274: `converged: True`, no message). In Discovery, `y ~ x1` and `y ~ x1 + x2` are named separation, and
  `y ~ x1 + x4` and `y ~ x1 + x2 + x4` are refused as rank-deficient ("invalid"). They were also refused at fef4274:
  the auditor's "no flag" lines were rows with status `invalid`. See `fxe\sep\app_j502_disc.out`.

**Red / green.** R level: `fxe\sep\red_rb01_base.out` (fef4274 text: J502 and K444 `conv=0`) and
`fxe\sep\green_rb01.out`. App level: `fxe\sep\app_j502_green.out` (comparison "large" `converged: False` with
`[multinom.fit.not_at_mle]`); the auditor's red is `aud3\sep\app_j502.out`. Pytest: `fxe\runs\fxe_red_fef4274.out`
(5 failed on fef4274) and `fxe\runs\fxe_green.out` (5 passed).

**Sweeps.** I re-ran the auditors' scripts unchanged apart from paths, with this branch's R text
(`fxe\sep\sweep.R`, `sweep2.R`, `sweep3.R`, runner `run_all.sh`), and their oracle (`fxe\sep\oracle.py`, paths
only). Per-set verdict diff against their fef4274 CSVs: `fxe\sep\diff_verdicts.py`.

| Family | Sets | Verdicts changed vs fef4274 | Oracle (this branch) | Oracle (fef4274) |
|---|---|---|---|---|
| small (A, B, C, E, G) | 1,660 | 0 | agree 1,660, disagree 0 | same |
| near (N, M) | 900 | 0 | agree 899, disagree 0 (N518: oracle fails, as before) | agree 899, disagree 0 |
| large (F) | 18 | 0 (worst time 28.5 s) | not run (as in the audits) | — |
| H | 500 | 0 | agree 500 | same |
| I | 420 | 1: I065 converged → `not_at_mle` | agree 397, disagree 5 (the same 5 RB-05 false flags at ≤ 1e-9 SD) | same |
| J | 700 | 1: J502 converged → `not_at_mle` | agree 699; J502 FALSE-CLEAR → SEP-NOT-NAMED | J502 FALSE-CLEAR |
| K | 600 | 1: K444 converged → `not_at_mle` | agree 596; K444 FALSE-CLEAR → SEP-NOT-NAMED; K093 SEP-NOT-NAMED (unchanged) | K444 FALSE-CLEAR |
| L | 400 | 0 | agree 400 | same |
| Q | 400 | 0 | agree 400 | same |

Result:
- No separated set is reported converged any more (FALSE-CLEAR 2 → 0).
- No new false separation flag (FALSE-FLAG unchanged: the 5 RB-05 sets in I).
- The guard changed no verdict in any sweep; only the contradiction rule did.
- J502 and K444 are `not_at_mle` ("inconclusive"), which is what the brief requires ("separated or inconclusive").
  The auditors' oracle counts any separated set not named `separation` as a disagreement, so J and K still show 1 and
  2 under that strict count. K093 was already like this at fef4274.
- One legitimate set moved from converged to `not_at_mle`: I065 (K = 2, overlap 1e-8 SD; the oracle says an MLE
  exists). Its LP attempts also contradict each other. This lies inside the documented RB-05 resolution band
  (1e-8 to 1e-7 SD may be `not_at_mle`). It is not a false separation flag; the oracle script counts it as
  "agree / LEGIT-NOT-CONVERGED".

**Status: fixed pending verification.**

## BETA3-RB-05 (P4) — resolution limit of the certificate

No code change: no trivially safe improvement exists. Loosening the 1e-9 re-check tolerance or the basis cut moves
the band but does not remove it, and the oracle itself cannot resolve this scale (HiGHS fails on 18 sets).
Documented:
- C42 limitation (`src/statexplore/core/registry.py`): a new entry on the numerical resolution. Overlaps of about
  1e-9 SD or less are treated as separated; 1e-8 to 1e-7 SD may be `not_at_mle`; the cause is the 1e-9 rounding
  tolerance of the certificate and the basis. The separation entry also now mentions contradicting solver answers
  and the collapsed-information guard.
- Release notes §10 Known limitations: a new bullet. §2 5a: a "Second re-audit (BETA3-RB-01 / RB-06)" paragraph.

Tests: the existing statement checks still pass (`test_b3_fxc.py::test_beta3_ra_14_separation_statements_agree`,
`test_b3_fxa.py::test_beta3_aud_02_statements_and_constants_agree`).

**Status: known open** (documented numerical limit; owner may accept as is).

## BETA3-RB-06 (P4) — portable multinomial bundle omits lpSolveAPI

**Fix** (`src/statexplore/export/exporters.py`): `FAMILY_PACKAGES["multinomial"] = ["nnet", "lpSolveAPI"]`, as in
the builders and C42. The manifest's `r_packages` and the script's `sx_needed` check now include `lpSolveAPI`
(declared packages ∩ packages the text calls).

**Historical bundles.** Bundles already written are files with their own manifests and are not touched. No fixture or
test expected the multinomial list. A historical rule-1 row (fit_rules 4) re-exported now also declares
`lpSolveAPI`: the regenerated Discovery setup text always defines the rule-2 helpers, and the fitter is chosen at
run time from `sx_disc_fit_rules`. Its rule-1 fit does not call the package. `lpSolveAPI` ships in the app's R
library, so this only matters on a bare R without it. Avoiding it would need a fit-rule-aware package list in
`gui/pages/discovery.py`, which is outside this workstream's scope.

**Tests:** `test_beta3_rb_06_family_packages_declare_lpsolveapi` and
`test_beta3_rb_06_portable_candidate_bundle_checks_lpsolveapi` (real Discovery run, `candidate_script`,
`write_portable`: manifest `["lpSolveAPI", "nnet"]` and `sx_needed <- c("lpSolveAPI", "nnet")`; fef4274:
`["nnet"]`). Red: `fxe\runs\fxe_red_fef4274.out`.

**Status: fixed pending verification.**

## Test runs (this branch, one at a time; raw in `fxe\runs\`)

`cmd.exe /c 'E:\sx_b3_work\t_fxe.bat <label> tests\<file>.py'`:

| Test file | Result |
|---|---|
| test_b3_fxe | 5 passed |
| test_b3_fxc | 7 passed |
| test_b3_fxa | 7 passed |
| test_b3_d03 | 22 passed |
| test_w1_08_compare | 8 passed |
| test_discovery_families | 8 passed |
| test_export | 4 passed |
| test_v133 `-k bundle` (the FAMILY_PACKAGES candidate-bundle test) | 2 passed |
| test_b3_kit (`-p no:randomly`) | 10 passed |

Kit case B3 from source (`fxe\kit\run_b3.py full`): 23 / 23 PASS, `verify: []` (`fxe\kit\run_full.out`).

## Functions touched outside the obvious area

- `core/registry.py` C42 `limitations`: text only, one entry added.
- Release notes §2 5a and §10: text only.

## For the acceptance kit (integrator)

Two candidate checks:
- J502 (sweep2.R family J, seed 23502, `y ~ x1 + x2 + x4`) is not converged, with
  `[multinom.fit.not_at_mle]`.
- The multinomial `FAMILY_PACKAGES` entry contains `lpSolveAPI`.
