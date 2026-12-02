# v1.4.0-alpha.3 residual manual checks (portable application)

**Run the automated parts first.**

1. `StatExplore-1.4.0-alpha.3-Acceptance-Kit.zip` → `Run_Acceptance.cmd`, select the `StatExplore.exe` of the extracted
   `StatExplore-1.4.0-alpha.3-portable.zip`, then return the one ZIP it writes. Contract `SX-ACC-1.4.0a3-1`: 185
   mandatory checks (the 173 alpha.2 checks unchanged + 12 in the new case A3) and 10 measurements.
2. `StatExplore-1.4.0-alpha.3-ATA-Pilot-Kit.zip` → `Run_ATA_Pilot.cmd` (adapter 0.4.4, ATA-CONTRACT-1.4.3): 24 cases on
   the same portable program, A1 statistical checks and A3 real program pages, then the independent review. Return the
   evidence ZIP, its `.review.txt` and the launcher log.

What remains here is what only a person at the GUI can see. Use the **portable** application. Record each step as PASS,
FAIL, PARTIAL, BLOCKED or NOT RUN.

**Where to read the version.** The window title (`StatExplore 1.4.0-alpha.3`); R in the status bar ("R ready: 4.6.2");
the build commit in `StatExplore\_internal\statexplore\_build.json` and in every export manifest.

## What changed since alpha.2, and what needs a check

alpha.3 adds the W1 methods and workflow features (see the release notes). Their numbers are checked automatically (the
full suite, the ATA pilot on this portable, kit case A3); the GUI checks below are the parts a person sees.

| Group | alpha.3 | Why |
|---|---|---|
| P — portable, offline | **retest** (short) | new executable: starts offline, shows 1.4.0-alpha.3 in the title, fits |
| B8 — saving, backups, recovery | **new** | File > Recover Unsaved Work and the Settings for backups / autosave are new |
| RD — Research Design page | **new** | new workspace page (no dataset needed) |
| W1 — a new analysis in the Analysis Builder | **new** | search box, a new method, its typed result and plot |
| 57 — resume after a real restart | reuse alpha.2 result | search and resume code unchanged; kit 57 re-verifies on this build |
| H, 55, 59, 60 / 61 | reuse alpha.2 result | unchanged code paths; the kit re-verifies their automated part on this build |

## P — Portable, offline, current machine

1. Disconnect from the internet. Start the portable `StatExplore.exe`.
2. Check the window title: `StatExplore 1.4.0-alpha.3`.
3. Import `StatExplore_Test55L_LegacyUnderflow.csv` and run a one-sample t-test on `y`.

**Expected:** it starts and fits with no network. The status bar shows "R ready: 4.6.2".

## B8 — Saving, backups and recovery

1. Settings: set the backups count to 3 and autosave to 1 min. Save a project with one result as `b8.sxp`.
2. Add a result, save; repeat three times. **Expected:** a folder `b8.backups` next to the file with exactly 3 files.
3. Add another result, wait more than 1 minute without saving, then end StatExplore through Task Manager (End task).
4. Start StatExplore again. **Expected:** a non-blocking notice offers the unsaved work; File > Recover Unsaved Work…
   opens it as an unsaved project with the extra result; `b8.sxp` itself is unchanged until you save.

## RD — Research Design

1. Sidebar > Research Design. Choose "Two independent groups", d = 0.5, alpha 0.05, power 0.80.
   **Expected:** minimal n 64 per group (power 0.80146), a power curve with the target line, "R code…" opens the script.

## W1 — A new analysis through the Analysis Builder

1. Import `StatExplore_Test55L_LegacyUnderflow.csv`. In the Analysis Builder search box type `robust`.
   **Expected:** "Linear regression with robust (HC) standard errors" is found; run it with `y` on `x1`, `x2` (HC3).
2. **Expected:** the coefficient table shows robust and classical SE side by side; the plot (if offered) draws the
   fitted line; Code shows the R script with syntax highlighting and "Save as .R…".

---

## Open items (never reported as PASS)

| Item | Status |
|---|---|
| Clean-machine offline installation | NOT CLAIMED — owner-approved deferral |
| Installer upgrade provenance | NOT RUN — owner-approved deferral (the portable ZIP is the acceptance target) |
| Physical display scaling (150 %) | NOT RUN — previously deferred; simulated scaling is tested (`tests/test_v134_gui.py::test_simulated_display_scaling_layout`) |
