# StatExplore 1.4.0-alpha.2 QA-ATA3 (tag v1.4.0-alpha.2-qa.ata.3) — W0 internal QA build after the owner decisions

**This is not a new version and not the accepted 1.4.0-alpha.2.** It is the internal QA build of work package W0
(Application Testing Adapter completion, Rev4 handoff). It replaces QA-ATA2 (kept for history) and applies the
owner's statistical decisions of 2026-11-30. It contains the accepted alpha.2 program, two opt-in test entry points
(`--ata-pilot`, `--ata-gui`) and the corrective fixes below (pending owner acceptance). Do not use it in place of the
accepted alpha.2 download. Milestones A–D have not started.

## Owner decisions applied

- **W0-Q01 — paired Cohen's d_z interval:** now the exact noncentral-t interval (accepted reference PF026 / PF037),
  labelled `noncentral t` in the result table, notes and generated R code. The application inverts the noncentral-t
  distribution itself: R's own `pt(ncp = )`, used by effectsize, switches to an approximation for large effects (e.g.
  n = 5, d_z = 15.4: upper limit 25.10 instead of 25.69). Pilot values: d_z = 0.740460573563144,
  CI [0.537130548769200, 0.941322690173570], reproduced to 1e-15. Estimate, t, df and p are unchanged.
- **W0-Q03 — survey design effect:** weighted means report the design effect relative to simple random sampling
  *with replacement* (`deff_reference = "SRS with replacement"`). It does not depend on how the weights are scaled.
  Mean, SE and CI are unchanged.
- **W0-Q04 — GEE reference:** ATA-008 is scored directly against the original accepted PF034C reference: all
  30 keys, with the original tolerances. The 34 PF034C-R1 checks stay as supplemental checks. The equivalence of
  PF034C's fixed initialised scale with the estimated scale is shown for this Gaussian independence pilot only.

## Corrective fixes in this build (each has a test that fails on the old code)

- **W0-D02** GEE coefficient p-values that were tiny but not zero were shown as 0; the build now uses the exact upper tail.
- **W0-D03** `log10_p` columns are now shown as numbers, not "< 1e-300" or a blank cell.
- **W0-D04** p-values below 1e-300 now show "< 1e-300" instead of an empty cell.
- **W0-D05** GEE specifications no longer record a random intercept or residual structure that GEE does not have.
- **W0-D06** The robust Wald test for the GEE time-form comparison is now computed.
- **W0-D07 (new)** Survey analyses with JKn or Fay replicate weights always failed inside R. They are now refused
  up front with a clear message.

- **W0-D10 (adapter, P3)** A pilot worker killed at the time limit after it had already written "completed" left that
  status in its case folder. The verdict was always correct. The controller now marks the worker as killed and keeps
  what the worker reported.

W0-D08 and W0-D09 were faults in a first version of the exact d_z interval. The independent audit caught them before
any build and they were never released.

## Developer results on this exact build (`cd0fbfe`, frozen, real display)

There are eight statistical pilot cases and one refusal case. Each run checks 634 frozen contract checks (contract
ATA-CONTRACT-1.3, two independent reference calculations) plus the 30 original PF034C keys, then checks again through
the real program pages. **ATA-001 … ATA-008: all CONTRACT_PASS and GUI_PASS. ATA-R01: REFUSAL_PASS.** The independent
replay agrees, with 55 / 55 anchors.

Other developer results:

- Acceptance kit SX-ACC-1.4.0a2-1: **173 / 173 PASS**.
- `--selftest --full`: OK.
- Full test suite: 1031 passed, 0 failed, 235 baseline skips.
- Stress: three identical consecutive runs, forced cancellation and recovery all PASS. The cancellation run found that a killed worker could leave a "completed" status file (W0-D10, P3, verdict unaffected); this is fixed in the kit controller and the rerun passed.

Report: [docs/w0/W0_REPORT.md](w0/W0_REPORT.md).

## Running the pilot (owner)

1. Get `StatExplore-1.4.0-alpha.2-QA-ATA3-Pilot-Kit.zip`, `StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip`, the
   accepted alpha.2 source and portable archives, and Permanent Fixtures v0.16.0.
2. Double-click `Run_ATA_Pilot.cmd`. The GUI part opens and closes StatExplore windows by itself, so do not use the
   mouse while it runs. Your own StatExplore settings are not read or changed.
3. Return the `results\ATA_Pilot_*.zip`, its `.review.txt` and the launcher log.

## Downloads

Check each ZIP's SHA-256 before extracting (e.g. `certutil -hashfile <file> SHA256`).

| File | What it is | SHA-256 |
|---|---|---|
| `StatExplore-1.4.0-alpha.2-QA-ATA3-portable.zip` | the QA program (labelled QA-ATA3) | `c81ad4a89f083dc3e0253fb59d2a232ae96d064b30a491c9c0e840ebf7610e87` |
| `StatExplore-1.4.0-alpha.2-QA-ATA3-Pilot-Kit.zip` | one-click pilot runner with its own controller (no Python / R packages to install) | `50144532d7c1abffa03d63e0ee17cebe68d86e549d23cdf487dc04de6c50233d` |
| `StatExplore-1.4.0-alpha.2-QA-ATA3-Evidence.zip` | developer evidence: runs, stress, acceptance kit, audits, decision verification, source diff since qa.ata.2 (no owner-private files) | `e4ec45f53501cabe8e29d5922e0fd8e482e05cd23526db95489febbe97c1695f` |
| `statexplore-1.4.0-alpha.2-QA-ATA3-source.zip` | source of commit `5f77a74` (src/ identical to the build commit `cd0fbfe`; qa/ as used for the kit) | `6acc4f39de04c65c2ff983a1dfba660178173643f2cc52cdd1fc75dbc7c3cdba` |

The pilot kit prints these values, which you can check once the kit ZIP hash above is verified:

- QA `StatExplore.exe`: `350609a0c29b91e65a03ce810c4ee135feadd1a14bcaae07c9c67bd0be1afdcb`
- `QA_BUILD_SHA256SUMS.txt`: `48ff6601e84020537c182f56919de704feeb4a4b46a9633ab1f34cd789c1d8a0`

The tag `v1.4.0-alpha.2-qa.ata.3` points at the build commit `cd0fbfe`. The kit was built from `5f77a74`, which
changes only `qa/` (kit names and expected results, and the W0-D10 controller fix).
