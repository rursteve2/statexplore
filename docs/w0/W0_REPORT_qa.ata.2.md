# W0 — Application Testing Adapter qualification: developer exit report (qa.ata.2)

**Scope.** Rev4 work package W0 only (handoff *StatExplore v1.4.0 Gated Master Developer Handoff — Revision 4*,
zip `a61480a2…`). Not a release acceptance certificate, not adapter acceptance: ATA-G0…G6 need the external
independent review and the owner's decisions. Milestones A–D (W1, W2) have **not** started. The owner asked
(2026-11-30) that the QA pre-release be published without a further stop; W1 still needs explicit authorization.

| Item | Value |
|---|---|
| Accepted baseline | v1.4.0-alpha.2 `1e6b38869cb3` (unchanged) |
| QA predecessor | v1.4.0-alpha.2-qa.ata.1 `8adcecc27140` |
| QA build commit (tag `v1.4.0-alpha.2-qa.ata.2`) | `3b9d7b4ea1c9`, `_build.json` clean, src digest recorded |
| QA `StatExplore.exe` SHA-256 | `a885520548cb58f0b348250ec5a9a48fd1003a4cf98aa50fb5b3d42c31cc1704` |
| QA build manifest (kit `QA_BUILD_SHA256SUMS.txt`) | `bc56f628c072bf1f79c466c4052fc3529cf1b2eeaa2545f5248d6b6cef8c582f` |
| Pilot kit ZIP (built from `f4bbfed`; `qa/ata_adapter` only differs from `3b9d7b4`) | `020373ea2230195cc69758bfacecd80ceefc4a93edd0696f9152d1a352e2e12c` |
| QA portable ZIP | `d900a2cafe5a2bfca75d82495cdd5451da0fe21970bfefe0027821880adabc6d` |
| QA tree vs accepted portable | 10,127 vs 10,126 files: `R/`, `rlib/` and all other files byte-identical except `StatExplore.exe`, `base_library.zip`, `_build.json`, `_build.txt`; `QA_BUILD_NOTICE.txt` added |
| Adapter | v0.3.0 (`qa/ata_adapter`); v0.2.0 (received) and v0.2.1 kept (annex / git history / qa.ata.1 evidence) |

## 1. What W0 delivered (W0.01–W0.05)

- **W0.01** intake verified (all pins, annex manifests); owner offline archive re-reviewed (25/25, 16/16 files
  byte-identical to the developer run on another Windows build); launcher explains a wrong archive and lets the owner
  pick again ([W0.01_intake.md](W0.01_intake.md)).
- **W0.02** frozen contracts **ATA-CONTRACT-1.2**: 634 mandatory checks per run (25 archived anchors kept). New
  reference **ATA-SUP-1** (573 keys) computed by two independent legs — a direct native R script on the pinned
  canonical CSVs and separate NumPy/SciPy math — agreeing on every key before any application value was scored;
  tolerance classes calibrated oracle-vs-oracle and from the application's declared configuration
  ([contracts/README](../../qa/ata_adapter/reference/contracts/README.md)).
- **W0.03** PF034C-R1 revision 2 (34 keys, both legs, manifest, mapping of the 30 PF034C keys kept unscored). The
  earlier "PF034C = fixed scale 1" premise was wrong (Fable): PF034C's scale.fix holds the initialised Pearson scale,
  which equals the estimated scale here — decision W0-Q04.
- **W0.04** all 22 negative controls executed on real evidence, none N/A; refusal case ATA-R01 (zero side effects)
  ([W0.04_negative_controls.md](W0.04_negative_controls.md)); adapter suite 115 / 115, 0 skipped.
- **W0.05** A3: every pilot also runs through the real Qt pages (`--ata-gui` seam) with a display contract scored
  against what is displayed; isolated settings; fail-fast on page errors; workflow anchors W01–W07 / 55–61 traced
  ([W0.05_workflow_trace.md](W0.05_workflow_trace.md)).

## 2. Application defects found and fixed (all pre-existing in alpha.2, red/green tests, Fable-verified)

| ID | Sev | Defect | Fix |
|---|---|---|---|
| W0-D02 | P2 | GEE coefficient p copied from geepack (`1 - pchisq`): Time shown p = 0 (true 3.3e-92) | upper chi-square tail |
| W0-D03 | P2 | `log10_p` columns treated as p-values: blank on screen / "< 1e-300" in Word for log10 p = −104 | log columns are numbers |
| W0-D04 | P2 | underflowed p displayed as a **blank** cell (unescaped "< 1e-300" swallowed by Qt) | escaped |
| W0-D05 | P2 | GEE specs carried a random intercept / AR(1) GEE does not have (descriptor, identity, fit check) | GUI, AMD transfer, validate; legacy specs normalized on refit / compare |
| W0-D06 | P2 | GEE time-form comparison never computed (geepack anova re-evaluated the call) | robust Wald from the model matrices, upper tail |

Defect register: [ledger/DEFECT_REGISTER.csv](ledger/DEFECT_REGISTER.csv). Accepting these fixes inside the W0 QA
build is an owner decision (they change alpha.2 behaviour; alpha.2 itself is untouched).

## 3. Results on the exact QA build (frozen, real display)

| Case | A1 contract | A3 GUI | Note |
|---|---|---|---|
| ATA-001 Welch | CONTRACT_PASS | GUI_PASS | d / g CI = native effectsize convention (C03 unresolved) |
| ATA-002 paired | REVIEW | REVIEW | **W0-Q01** d_z CI convention (normal approximation vs accepted noncentral t) |
| ATA-003 ANOVA | CONTRACT_PASS | GUI_PASS | |
| ATA-004 Pearson | CONTRACT_PASS | GUI_PASS | |
| ATA-005 logistic | CONTRACT_PASS | GUI_PASS | incl. native covariance |
| ATA-006 nlme ML | CONTRACT_PASS | GUI_PASS | incl. native covariance; 100 trajectory cells beyond the 30-row display limit reported, not passed |
| ATA-007 survey | CONTRACT_PASS | GUI_PASS | design effect = native survey convention (**W0-Q03**) |
| ATA-008 GEE | BLOCKED | GUI_PASS | all 78 checks pass incl. PF034C-R1 34/34; blocked until **W0-Q04** |
| ATA-R01 refusal | REFUSAL_PASS | — | accepted alpha.2 fits the unsupported request (red evidence) |

Run `frozen_gui_2` (QA exe `a8855205…`, platform windows, frozen true); independent replay consistent, 25 / 25
anchors. Acceptance kit SX-ACC-1.4.0a2-1 on the QA exe: **173 / 173 PASS**. `--selftest --full`: OK. Full pytest
suite on the frozen source `1f3a3c7`: **1009 passed, 0 failed, 235 skipped** (the baseline pandas-2 / screenshot
skips); since then only the seam module changed (`3b9d7b4`, real-display click wait; Fable R8 GO, seam tests 16/16).

**Stress / reliability (predeclared plan [W0_stress_plan.md](W0_stress_plan.md), frozen QA build, real display):**

| ID | Result |
|---|---|
| SR02-W0 | 3 consecutive full runs (9 cases, A1 + A3): statuses and every contract / display observation identical across cycles; 0 orphan StatExplore / Rscript processes 10 s after each cycle; peak working set of new processes 531 MB (≤ 2.0 GB); elapsed 71.7 / 67.5 / 67.6 s (ratio 1.06 ≤ 1.5) — PASS |
| SR04-W0 | first attempt with a 20 s limit did not trigger any timeout (every case finishes in < 20 s on this build): recorded as not exercising cancellation. Rerun with a 2 s limit: every timed-out case BLOCKED (none passed), worker trees killed, 0 orphans after 10 s — PASS |
| SR08-W0 | normal cycle immediately after the forced cancellation: identical statuses and observations to SR02 cycle 1, 0 orphans — PASS |
| SR08-unit | crash / timeout / missing output with fake worker executables (adapter tests NC11) — PASS |

**Owner kit dry run** (fresh extraction of the released kit + QA portable, pinned archives beside it,
`Run_ATA_Pilot.cmd`): the first dry run BLOCKED — the frozen controller lacked the new `Refusal_Case_Map.csv`
(PyInstaller spec); fixed in `f4bbfed` with a static test that every reference file the controller reads is bundled
(red / green). Second dry run: exit 2, 9 cases as above, independent review consistent.

**Real-display finding during qualification:** the first frozen real-display run timed out in A3 (all earlier GUI runs
were offscreen): MainWindow's R warm-up keeps the app busy, Run was disabled and the seam's click ignored. Seam fixed
(`3b9d7b4`, wait for the button), Fable R8 GO; all runs above are on the fixed build.

## 4. Independent audits (Fable, separate context, every group / correction)

FABLE-W0-G01, G01R-D02, 02-03, 02-03-R2, 05-D03-D05, R6, R7, R8 (`E:\sx_w0_work\audits`). All P0–P3 findings fixed
and re-verified; open: P4 observations only (documented in the reports). No self-approval: Fable reports are
recommendations; ATA-G0…G6 need the external independent reviewer and the owner.

## 5. Open items and limitations

- Owner decisions: **W0-Q01** (paired d_z CI), **W0-Q03** (survey design-effect convention), **W0-Q04** (evaluate
  PF034C directly vs adopt PF034C-R1), acceptance of W0-D02..D06 in the QA build. W0-Q02 is an observation only.
- Owner run of the qa.ata.2 kit (A1 + A3 on the owner's PC, offline if desired) is the remaining required owner
  evidence for the new build; the unchanged qa.ata.1 pilot is not to be repeated.
- Not covered in W0: A2 workflows beyond the inherited suite, A4 performance beyond the kit's 55–61, clean machine /
  VM (out of scope, QA4-05), physical DPI.
- External independent review of this package (R10) and owner acceptance (R11) are outstanding; W1 not authorized.
