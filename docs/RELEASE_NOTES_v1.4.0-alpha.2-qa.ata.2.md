# StatExplore 1.4.0-alpha.2 QA-ATA2 (tag v1.4.0-alpha.2-qa.ata.2) — W0 internal QA build

**This is not a new version and not the accepted 1.4.0-alpha.2.** It is the internal QA build of work package W0
(Application Testing Adapter completion, Rev4 handoff). It contains the accepted alpha.2 program, two opt-in test
entry points (`--ata-pilot`, `--ata-gui`) and **five corrective fixes** found by the adapter and the independent
audits (they are pending owner acceptance). Do not use it in place of the accepted alpha.2 download. Milestones A–D
have not started.

## Corrective fixes in this build (all present in alpha.2; each with a test that fails on the old code)

- **W0-D02** GEE results: a coefficient's p-value was shown as 0 when it was tiny but not zero (geepack computes
  `1 - pchisq`); now the exact upper tail (e.g. 3.3e-92).
- **W0-D03** Tables with a `log10_p` column showed it as "< 1e-300" (Word) or blank (screen); now the number.
- **W0-D04** p-values below 1e-300 were displayed as an empty cell; now "< 1e-300".
- **W0-D05** A GEE fitted from the Mixed page or transferred from Discovery could record a random intercept or AR(1)
  structure that GEE does not have; GEE specifications are now coherent (older projects open and refit normally).
- **W0-D06** The GEE time-form comparison ("linear vs quadratic time") was always withheld; its robust Wald test is
  now computed.

## Developer results on this exact build

Eight statistical pilot cases + one refusal case, each checked against 634 frozen contract checks per run (two
independent reference calculations) and again through the real program pages (what is displayed):
ATA-001, 003, 004, 005, 006, 007 pass both layers; ATA-002 awaits an owner decision on the paired effect-size interval
(W0-Q01); ATA-008 (GEE) passes all checks but stays blocked until its reference (PF034C-R1) is adopted (W0-Q04);
ATA-R01 is correctly refused with no side effects. Acceptance kit SX-ACC-1.4.0a2-1 on this build: **173 / 173 PASS**;
`--selftest --full` OK; full test suite 1009 passed / 0 failed. Report:
[docs/w0/W0_REPORT_qa.ata.2.md](w0/W0_REPORT_qa.ata.2.md).

## Running the pilot (owner)

Use `StatExplore-1.4.0-alpha.2-QA-ATA2-Pilot-Kit.zip` with `StatExplore-1.4.0-alpha.2-QA-ATA2-portable.zip` and the
accepted alpha.2 source / portable and Permanent Fixtures v0.16.0 archives; double-click `Run_ATA_Pilot.cmd`. The
GUI part opens and closes StatExplore windows by itself — do not use the mouse meanwhile. Your own StatExplore
settings are not read or changed. Return the `results\ATA_Pilot_*.zip`, its `.review.txt` and the launcher log.

## Downloads

Check each ZIP's SHA-256 before extracting (e.g. `certutil -hashfile <file> SHA256`).

| File | What it is | SHA-256 |
|---|---|---|
| `StatExplore-1.4.0-alpha.2-QA-ATA2-portable.zip` | the QA program (labelled QA-ATA2) | `d900a2cafe5a2bfca75d82495cdd5451da0fe21970bfefe0027821880adabc6d` |
| `StatExplore-1.4.0-alpha.2-QA-ATA2-Pilot-Kit.zip` | one-click pilot runner with its own controller (no Python / R packages to install) | `020373ea2230195cc69758bfacecd80ceefc4a93edd0696f9152d1a352e2e12c` |
| `StatExplore-1.4.0-alpha.2-QA-ATA2-Evidence.zip` | developer evidence: runs, stress, acceptance kit, audits, logs (no owner-private files) | `9b5f290bdbc1fa50e71ef0210ac1d57ab7813af4573052d8762c8f07bc2b834b` |
| `statexplore-1.4.0-alpha.2-QA-ATA2-source.zip` | source of commit `f4bbfed` (src/ identical to the build commit `3b9d7b4`; qa/ as used for the kit) | `6980b10e0a317d36dadcb4bcb9a111a407c4a8e08007e3beb048b5456943da89` |

Values the pilot kit prints (meaningful once the kit ZIP hash above is verified): QA `StatExplore.exe`
`a885520548cb58f0b348250ec5a9a48fd1003a4cf98aa50fb5b3d42c31cc1704`; `QA_BUILD_SHA256SUMS.txt`
`bc56f628c072bf1f79c466c4052fc3529cf1b2eeaa2545f5248d6b6cef8c582f`. The tag `v1.4.0-alpha.2-qa.ata.2` is the
build commit `3b9d7b4` (the kit was built from `f4bbfed`, which changes only the kit's controller packaging).
