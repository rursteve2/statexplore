# v1.4.0-alpha.6 residual manual checks (portable application)

**Run the automated parts first.**

1. `StatExplore-1.4.0-alpha.6-Acceptance-Kit.zip` → `Run_Acceptance.cmd`, select the `StatExplore.exe` of the extracted
   `StatExplore-1.4.0-alpha.6-portable.zip`, then return the one ZIP it writes. Contract `SX-ACC-1.4.0a6-1`: the 209
   mandatory checks and 10 measurements of alpha.5 unchanged (case A6 for the alpha.6 corrections is added after
   integration).
2. The ATA adapter 0.6.0 (`qa/ata_adapter`, ATA-CONTRACT-1.6.0: the 30 cases of 1.5.0 unchanged + ATA-207..209, A3 page
   routes for the C + D cases except ATA-206) runs with the candidate runtime rule (`--candidate-runtime`) from the source
   archive of this release against the portable program; see `docs/v1.4.0-alpha.6/WS_F_NOTES.md` and
   `qa/ata_adapter/README.md`.

What remains here is what only a person at the GUI can see. Use the **portable** application. Record each step as PASS,
FAIL, PARTIAL, BLOCKED or NOT RUN.

**Where to read the version.** The window title (`StatExplore 1.4.0-alpha.6`); R in the status bar ("R ready: 4.6.2");
the build commit in `StatExplore\_internal\statexplore\_build.json` and in every export manifest.

## What changed since alpha.5, and what needs a check

alpha.6 corrects the findings of the consolidated alpha.5 directive (see the release notes). Their numbers are checked
automatically (full suite, kit, ATA 0.6.0); the GUI groups for the alpha.6 corrections are added with case A6. Until
then, repeat the alpha.5 groups below on this build.

| Group | alpha.6 | Why |
|---|---|---|
| P — portable, offline | **retest** (short) | new executable |
| VS — Visualization Studio | retest | binding verification stricter (EXT-A4-07: results without a script fingerprint are not drawn) |
| SC — Screening | retest | unchanged workflow |
| GA — Guided Assistant | retest | unchanged rules c07-2 |
| AMD — GLM families, forecast validation | retest | split verification (EXT-A4-21) |
| B8, RD, W1 | retest (short) | unchanged alpha.3 checks |

## VS — Visualization Studio

1. Import `StatExplore_Test55L_LegacyUnderflow.csv`. Sidebar > Visualization Studio, raw mode, histogram of `y`.
   **Expected:** the Teaching tab states that bins are right-closed (first bin closed); hovering the preview shows a
   tooltip with the bin's stored count; mouse wheel zooms, drag pans, `0` fits — nothing is redrawn.
2. Export as PNG without ticking consent for plot data. **Expected:** the export folder contains the figure, the R
   script and `manifest.json` (with a verification block), and no data CSV. Tick consent and export again: the
   disclosure text names the layers and row counts; the data CSV is present.
3. Change a variable's measurement level in the Dataset Explorer, go back to the Studio and press Export.
   **Expected:** export is refused because the drawing is stale; regenerate first.
4. Run a linear regression `y ~ x1`, open it in the Studio (Plots… → Open in Visualization Studio), then the
   prediction grid: from 0 to 10 in 5 points. **Expected:** a table of predictions with intervals and the marginal
   effect (slope) with its interval; a grid point outside the observed range is marked as extrapolation.
5. Star a plot (Ctrl+D) and switch the list filter to Favourites / Recent. **Expected:** the plot is listed.

## SC / GA / AMD

1. Screening: outcome `y`, three predictors, BY adjustment, run. **Expected:** the family panel shows the family id, m
   and BY; a failed test (if any) is reported, not set to p = 1.
2. Guided Assistant: compare groups → survey design → two groups → paired. **Expected:** refused with the reason "no
   design-based paired test"; ordinal outcome, paired, two conditions → sign test recommended.
3. AMD with a count outcome: family Poisson, correction BY. **Expected:** the ranking shows BY-adjusted p and a family
   id; quasi-Poisson shows no AIC/BIC ranking (reason stated). In the Validation tab choose "Later occasions
   (time-ordered forecast)": the time and origin fields enable; an empty origin is refused inline.

## P — Portable, offline, current machine

1. Disconnect from the internet. Start the portable `StatExplore.exe`.
2. Check the window title: `StatExplore 1.4.0-alpha.6`.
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
