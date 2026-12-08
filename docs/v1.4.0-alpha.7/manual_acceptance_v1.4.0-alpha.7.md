# v1.4.0-alpha.7 residual manual checks (portable application)

**Run the automated parts first.**

1. `StatExplore-1.4.0-alpha.7-Acceptance-Kit.zip` → `Run_Acceptance.cmd`, select the `StatExplore.exe` of the extracted
   `StatExplore-1.4.0-alpha.7-portable.zip`, then return the one ZIP it writes. Contract `SX-ACC-1.4.0a7-1`: 255
   mandatory checks (the 232 of alpha.6 unchanged + 23 in the new case A7, the alpha.7 corrections, each with positive and
   negative checks) and 10 measurements. Case A7 drives the Visualization Studio of a real main window in the program's
   own Qt (offscreen, no window appears; only the modal dialogs are answered by the kit), so the PHYSICAL-display checks
   below are still needed.
2. The ATA adapter 0.7.0 (`qa/ata_adapter`, ATA-CONTRACT-1.7.0: the 33 cases of 1.6.0 unchanged + ATA-210..212, with an
   A3 page route for the Studio save / favourite case ATA-210) runs with the candidate runtime rule (`--candidate-runtime`)
   from the source archive of this release against the portable program; see `docs/v1.4.0-alpha.7/WS_K_NOTES.md` and
   `qa/ata_adapter/README.md`.

What remains here is what only a person at the GUI can see. Use the **portable** application on the real display. Record
each step as PASS, FAIL, PARTIAL, BLOCKED or NOT RUN.

**Where to read the version.** The window title (`StatExplore 1.4.0-alpha.7`); R in the status bar ("R ready: 4.6.2");
the build commit in `StatExplore\_internal\statexplore\_build.json` and in every export manifest.

## What changed since alpha.6, and what needs a check

alpha.7 corrects the four findings of the consolidated pre-beta directive (EXT-A6-01, EXT-A3-03, EXT-A3-07, EXT-A4-21)
and completes the approved scope decisions (see the release notes). Their numbers are checked automatically (full
suite, kit case A7, ATA 0.7.0); repeat the groups below on this build and look at the changed displays they name.

| Group | alpha.7 | Why |
|---|---|---|
| P — portable, offline | **retest** (short) | new executable |
| VS — Visualization Studio | **retest** (new steps 1–6) | Save plot button / Ctrl+Shift+S (EXT-A6-01), favourites, plot-list prompt (decision 8), withheld historical bands (EXT-A3-03), class probabilities / prediction interval (decision 3) |
| RD — Research Design | retest | controlled refusals (EXT-A3-07) |
| AMD — validation | retest | ordinal / multinomial validation (decision 1), partition checks (EXT-A4-21), exposure refusals (decision 2) |
| RM — repeated-measures ANOVA | **new** | observed cell descriptives |
| SC, GA, B8, W1 | retest (short) | unchanged |

## VS — Visualization Studio (real display, mouse and keyboard)

1. Import `StatExplore_Test55L_LegacyUnderflow.csv`. Sidebar > Visualization Studio, raw mode, histogram of `y`,
   Generate. Click **Save plot to project**. **Expected:** a dialog asks for the name; OK saves it: the list switches to
   "Saved plots" with the new entry selected and the status line names it. Repeat with **Ctrl+Shift+S**: the same dialog.
   Press Cancel once and give an empty name once: **Expected:** nothing saved, the status line / a warning says so.
2. Select a saved plot and click **Favourite**; select another and press **Ctrl+D** twice. **Expected:** a star on the
   first; the second toggles on and off. Filter "Favourites" lists exactly the starred plot. **Enter** opens the
   selected plot, **Delete** removes it.
3. Save the project, close StatExplore, start it again and open the project. **Expected:** the saved plots and the star
   are back; opening a saved plot draws it at once, with no "data changed" notice and no new result in the result list
   (nothing was refitted).
4. Draw any plot (only the plot list changes) and close the window. **Expected:** the prompt says that only the
   Studio's plot list changed and that no data, model fit, sample or result changed (Save / Discard / Cancel). Change a
   variable label instead and close: the ordinary "Save the current project first?" prompt.
5. Open an alpha.3 or older project with a robust or GLM fitted line (or the ATA-108 archive result): Studio result mode,
   "Fitted relationship". **Expected:** the line is drawn WITHOUT a band; the status line and notes say
   "Interval band withheld" (BAND-UNVERIFIED-NO-COVARIANCE). A new fit of the same model draws its band.
6. Ordinal regression (`clm`) result → prediction grid. **Expected:** one line per class, probabilities sum to one; the
   "prediction interval" box gives a refusal for this class (PRED-PI-UNSUPPORTED). A linear regression with a spline
   term: ticking "prediction interval" draws a wider outer band labelled as a PREDICTION interval.

## RD — Research Design

1. Sidebar > Research Design, "Two independent groups", d = 0.5, alpha 0.05, power 0.80. **Expected:** minimal n 64 per
   group (power 0.80146), as in alpha.6.

## AMD — Automated Model Discovery validation

1. An ordinal outcome, family ordinal, a search with two predictors; Validation tab, holdout + K-fold, Run.
   **Expected:** a performance table with log loss, multiclass Brier, ranked probability score and accuracy, and a class
   performance table in the declared category order. A multinomial outcome: the same without the ranked probability score.
2. A Gamma search with an exposure variable, or a longitudinal count search with exposure. **Expected:** refused with the
   reason (amd.exposure.gamma / amd.exposure.longitudinal), nothing fitted.

## RM — Repeated-measures ANOVA

1. A long-format data set with a participant id, one within factor (3 levels) and one participant missing a level; run
   the repeated-measures ANOVA. **Expected:** a block "Cell descriptives (observed): participants per cell" with
   n_participants and n_observations per cell, mean, SD, SE and a t interval, and a note that the cells share
   participants (the intervals must not be used to compare cells; the EMM tables stay model-based).

## P — Portable, offline, current machine

1. Disconnect from the internet. Start the portable `StatExplore.exe`.
2. Check the window title: `StatExplore 1.4.0-alpha.7`.
3. Import `StatExplore_Test55L_LegacyUnderflow.csv` and run a one-sample t-test on `y`.

**Expected:** it starts and fits with no network. The status bar shows "R ready: 4.6.2".

## SC / GA / B8 / W1 (short)

Repeat the alpha.6 steps (`docs/v1.4.0-alpha.6/manual_acceptance_v1.4.0-alpha.6.md`, sections SC / GA / AMD 1–2, B8,
W1) on this build. **Expected:** unchanged results.

---

## Open items (never reported as PASS)

| Item | Status |
|---|---|
| Clean-machine offline installation | NOT CLAIMED — owner-approved deferral |
| Installer upgrade provenance | NOT RUN — owner-approved deferral (the portable ZIP is the acceptance target) |
| Physical display scaling (100 / 125 / 150 %, 1536 x 864 logical) | NOT RUN by the kit — the kit's Studio checks run offscreen; the steps above on the real display are the evidence |
| Screen reader / accessibility | NOT RUN by the kit — reviewer scope |
