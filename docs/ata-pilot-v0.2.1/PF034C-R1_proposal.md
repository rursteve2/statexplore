> **Erratum (W0, 2026-11-29, FABLE-W0-03-01).** PF034C is not a unit-scale fit: `scale.fix = TRUE` holds the
> initialised Pearson scale, which here equals Σe²/N, so PF034C's configuration and the application's coincide numerically.
> PF034C stays unscored because its dynamic relationship checks were never implemented against the application fit.
> Corrected package: `qa/ata_adapter/reference/pf034c_r1/` (revision 2), decision W0-Q04.

# Proposed reference revision PF034C-R1 (draft, NOT adopted)

**Status:** proposal for owner / independent-reviewer decision. The original PF034C reference (30 dynamic
native-contract keys, `reference/case_plan.csv` in Permanent Fixtures v0.16.0, SHA-256 033e377f…) is preserved
unchanged and is still **not scored** against the application: ATA-008 remains `BLOCKED` in every pilot run.
No new statistical capability is requested or implemented.

## Why the original reference cannot be scored

| Setting | PF034C (archived) | StatExplore 1.4.0-alpha.2 (observed in the fit, `capture.json`) |
|---|---|---|
| Engine | `geepack::geeglm` | `geepack::geeglm` (geepack from the bundled rlib) |
| Mean model | Outcome ~ Time + Stress, Gaussian identity | same (`sx_y ~ sx_time + v006`) |
| Cluster / order | ParticipantID; sorted ParticipantID, Time | `id = sx_id`, rows ordered by `sx_id, sx_tnum` |
| Working correlation | independence | independence (`corstr`) |
| Waves | `Time + 1` | `sx_tidx` = rank of the observed time values; Time ∈ {0,…,4} ⇒ identical to `Time + 1` |
| Scale | `scale.fix = TRUE` holding the initialised Pearson scale (see erratum: not φ = 1) | **estimated** (`scale.fix = FALSE`, application default; not user-selectable) |
| Control | epsilon 1e-9, maxit 100 | geepack default epsilon 1e-4, maxit 25 |

The scale setting changes the naive covariance, QIC/CIC and the displayed scale, so the fixed-scale keys are a
different estimand. The control difference is immaterial here: with an identity link and independence working
correlation the GEE estimating equation is solved exactly by ordinary least squares (one iteration;
`geese$error = 0`), so the coefficients and the robust (sandwich) covariance do not depend on the tolerance or on φ.

## Proposed revision (default estimated scale)

Independent reference computed by the controller from the canonical CSV only (`controller/supplemental.py`,
`gee_independence`; no application output is read since adapter v0.2.1):

- β = OLS of Outcome on (1, Time, Stress), rows sorted by ParticipantID, Time;
- robust covariance V = (XᵀX)⁻¹ (Σᵢ Uᵢ Uᵢᵀ) (XᵀX)⁻¹, Uᵢ = Xᵢᵀ eᵢ per participant;
- scale φ = Σ e² / N — geepack's Gaussian moment estimator, **no degrees-of-freedom correction** (N = 1440, not N − p);
- naive covariance φ (XᵀX)⁻¹;
- geepack QIC convention: quasi-likelihood QL = −Σ e² / 2 (not divided by φ), CIC = trace((XᵀX / φ) V),
  QIC = −2 QL + 2 CIC, QICu = −2 QL + 2p. (This is geepack's convention, which differs from the scaled
  quasi-likelihood in Pan (2001); the displayed QIC is geepack's.)

Checks (34 per run): β (3), robust covariance (9), naive covariance (9), QIC, QICu, quasi-likelihood, CIC, native
scale, displayed coefficients (3), displayed robust SE (3), displayed QIC, displayed scale. Tolerances are the
provisional ones in the package (coefficients 2e-9 + 2e-6·|e|, covariance 2e-7 + 2e-5·|e|, QIC family 2e-6 + 2e-5·|e|),
**not** archived PF tolerances. Effective control asserted: `scale_fix = FALSE`, `corstr = independence`,
`geese$error = 0`.

## Observed result (source run 2 and frozen QA run)

All 34 checks pass; largest relative difference 5.1e-14 in source run 2 (robust covariance element (1,0)), scale 11.954135848542334 (reference)
versus 11.954135848542336 (application, native and displayed). See `supplemental_checks.json` of ATA-008 in each
evidence archive.

## Decision requested

1. Adopt PF034C-R1 as an *additional* reference for ATA-008 (original PF034C preserved and still unscored), with
   tolerances to be set by the reviewer; or
2. keep ATA-008 `BLOCKED` until an independent default-scale reference is produced elsewhere.

Until a decision, the controller reports `proposed_reference: PF034C-R1 draft default-scale: …(not adopted)` and the
case status stays `BLOCKED`.
