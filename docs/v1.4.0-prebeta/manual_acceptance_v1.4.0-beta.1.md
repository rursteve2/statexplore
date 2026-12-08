# v1.4.0-beta.1 residual manual checks (portable application)

**Run the automated parts first.**

1. `StatExplore-1.4.0-beta.1-Acceptance-Kit.zip` → `Run_Acceptance.cmd`, select the `StatExplore.exe` of the extracted
   `StatExplore-1.4.0-beta.1-portable.zip`, then return the one ZIP it writes. Contract `SX-ACC-1.4.0b1-1`: 276
   mandatory checks (the 255 of alpha.7 unchanged + 21 in the new case B1, the pre-beta corrections, each with positive
   and negative checks) and 12 measurements (+ the two replay timings of case B1). Case B1 drives the Teaching Studio,
   Exploratory Data Analysis and Model Comparison pages of a real main window in the program's own Qt (offscreen, no
   window appears; only the modal dialogs, the file dialog and the code window are answered by the kit), so the
   PHYSICAL-display steps below are still needed.
2. The ATA adapter 0.8.0 (`qa/ata_adapter`, ATA-CONTRACT-1.8.0: the 37 cases of 1.7.0 unchanged + ATA-214 (42A-03:
   standardized class probabilities / class contrasts / slopes of an ordinal fit) and ATA-215 (Teaching Studio project
   A / project B, input refusals, finder classification, with an A3 route through the real Teaching Studio page) = 39
   cases) runs with the candidate runtime rule (`--candidate-runtime`, unchanged since alpha.7) from the source archive
   of this release against the portable program; see `docs/v1.4.0-prebeta/WS_KIT_NOTES.md` and `qa/ata_adapter/README.md`.

What remains here is what only a person at the GUI can see. Use the **portable** application on the real display (also
at 100 / 125 / 150 % scaling and the 1536 x 864 logical resolution where the reviewer asks for it). Record each step as
PASS, FAIL, PARTIAL, BLOCKED or NOT RUN, with a screenshot where the step says so. Synthetic data only: never use a
personal data file for these steps.

**Where to read the version.** The window title (`StatExplore 1.4.0-beta.1`); R in the status bar ("R ready: 4.6.2");
the build commit in `StatExplore\_internal\statexplore\_build.json` and in every export manifest.

## What changed since alpha.7, and what needs a check

beta.1 corrects the three new findings of the final pre-beta directive (EXT-A7-03 P1, EXT-A7-01 / EXT-A7-02 P2), applies
the owner decisions 42A-02 (AMD validation deferral) and 42A-03 (D-10 targets, slopes and class contrasts), and fixes
A7-P01 (direct replay speed). Their numbers are checked automatically (full suite, kit case B1, ATA 0.8.0); the groups
below are what the kit cannot see.

| Group | beta.1 | Why |
|---|---|---|
| P — portable, offline | **retest** (short) | new executable |
| TS — Teaching Studio A → B | **new** (steps 1–9) | EXT-A7-03: no output of the previous project; delayed drawing dropped; B's exact numbers |
| ISO — other pages | **new** (steps 1–4) | EXT-A7-03 audit: EDA, Model Comparison, Analysis Builder windows, Visualization Studio side tabs |
| TI — Teaching Studio inputs / Finder | **new** | EXT-A7-01 refusals; EXT-A7-02 neutral / positive examples |
| VAL — AMD validation deferral | **new** | 42A-02: deferred configurations refused with the reason; eligible ones still run |
| D10 — Visualization Studio predictions | **new** | 42A-03: standardized targets, slopes, class contrasts; the > 20,000-row refusal |
| RP — exported replay | **new** | A7-P01: a direct `Rscript` run of an exported validation bundle |
| VS, RD, AMD, RM (alpha.7 groups) | retest (short) | unchanged; repeat the alpha.7 steps (`docs/v1.4.0-alpha.7/manual_acceptance_v1.4.0-alpha.7.md`) |

## Synthetic projects for TS / ISO

Make two CSV files in a scratch folder (any spreadsheet or text editor; or take `b1_teach_a.csv` / `b1_teach_b.csv`
from the `artifacts\B1\data` folder of the kit's results ZIP — the same 90 rows, B = A with `y` + 100 exactly):

- `Synthetic_Project_A.csv`: columns `x1, x2, c, h, y`, 90 rows, `h` one of p / q / r.
- `Synthetic_Project_B.csv`: the same rows with every `y` increased by exactly 100.

Note mean(y) of each file (A ≈ 10.4, B = A + 100 for the kit files).

## TS — Teaching Studio, project A → project B (real display, mouse and keyboard)

1. File > New project, import `Synthetic_Project_A.csv`. Sidebar > Teaching Studio. In the model editor choose outcome
   `y`, terms `x1`, `x2` and the interaction `x1:x2`; X axis `x1`, Lines `x2`. Click **Draw**. **Expected:** an
   interaction graph and its report (interaction test, interpretation, plotted predictions). Screenshot.
2. Click **View Code**. **Expected:** the script names `Synthetic_Project_A.csv`. Close it. Click **Save graph…** and save
   `A.png` into the scratch folder. **Expected:** the file opens as the graph shown.
3. Click **Add to comparison set**. **Expected:** "Added to the Model Comparison set."; Model Comparison lists it.
4. File > New project (Discard), import `Synthetic_Project_B.csv`, go back to the Teaching Studio. **Expected, before
   clicking anything:** the graph and report are GONE; the pane says a different project is open and nothing is drawn
   until you click Draw; **View Code** and **Save graph…** are disabled. Screenshot. Nothing appears in B's result list.
5. Still in B, click **Add to comparison set**. **Expected:** B's Model Comparison lists the model as a manual model
   (no "selected from N candidates" origin of project A).
6. Click **Draw**. **Expected:** a new graph whose y axis is about 100 higher than A's; **View Code** names
   `Synthetic_Project_B.csv` (never A's file); the report's plotted predictions are 100 higher than A's at the same x1 /
   x2; the interaction estimate equals A's. Screenshot. Save `B.png` and confirm it differs from `A.png`.
7. **Delayed drawing.** Open project A again (File > Open, or import A again). Click **Draw** and, while "Drawing in R…"
   is still shown, immediately open project B (File > Open / import). **Expected:** when R finishes, nothing appears in
   B: no graph, no report, no new result in B's result list. (If R finishes before you can switch, record NOT RUN for
   this step; the kit's B1.teach.delayed_dropped is the automated evidence.)
8. **Same project still works.** In B: Draw, View Code, Save graph, Add to comparison set all work as in steps 1–3.
9. Save B, close StatExplore, start it and open B. **Expected:** no graph is drawn on opening (nothing refitted); the
   earlier teaching result is still in the result list / report; Draw draws it again.

Repeat step 4 once with **an empty project** (close the project): the Teaching Studio shows nothing and Draw does
nothing; and once by changing a **variable label** of `x1` in the Dataset Explorer of the open project: the graph is
cleared with "The data or variable settings changed" until you click Draw.

## ISO — other pages after a project switch

1. Project A: Exploratory Data Analysis, check `y`, **Describe**; then switch to project B. **Expected:** A's table,
   plot and messages are gone and **View Code** is disabled; Describe in B shows mean(y) = A's + 100.
2. Project A: Model Comparison with two models, **Compare checked models**; switch to B. **Expected:** the comparison
   output and View Code are withdrawn; B's comparison set is B's own.
3. Project A: Analysis Builder, run a linear regression and open its Tables / Plots / Report windows; switch to B.
   **Expected:** those windows close; nothing of A remains visible.
4. Project A: Visualization Studio, draw a plot and look at the plot-data table / explanation / code tabs; switch to B.
   **Expected:** the drawing and every side tab are cleared; **Copy rows** copies nothing. The saved / favourite lists
   show B's own plots only.

## TI — Teaching Studio inputs and the Example Finder

1. Teaching Studio, model `y ~ x1 * x2 + c + h`, X axis x1, Lines x2. In "Hold the other predictors at", type `nan` for
   `c` and click Draw. **Expected:** "Not drawn: …" with a message naming the problem; nothing drawn, nothing added to
   the result list. Repeat with `inf`, `-inf`, `1e999`, `abc`. Then type `1.5` and choose `q` for `h`: Draw works and
   the note under the graph says c = 1.5, h = q.
2. Run a one-way ANOVA with clearly unequal group spreads (e.g. `b1_anova.csv` from the kit results, outcome `y_un` by
   `g`) and one with equal spreads (`y_eq`). Teaching Studio > **Find teaching examples in this project…**.
   **Expected:** the unequal-spread ANOVA is listed as "Assumption problem flagged" with "review recommended (rule: …)";
   the equal-spread ANOVA is NOT listed. A project with only the equal-spread ANOVA lists nothing.

## VAL — AMD validation deferral (42A-02)

1. A longitudinal data set (e.g. `b1_long.csv` from the kit results: participant `ID`, time `TIME`). Automated Model
   Discovery: a binary GLMM search (outcome `YB`, structure glmer random intercept), then the Validation tab.
   **Expected:** Run and Preview disabled; the note and tooltip say "AMD validation of … is deferred from v1.4 (owner
   scope decision 42A-02) … [amd.validation.family.glmm]"; nothing is fitted. Repeat for an ordinal CLMM search
   (`YO`, clmm) and an mmrm search: their own ids.
2. A Gaussian single-level search (e.g. `Synthetic_Project_A.csv`, outcome `y`): Validation tab, holdout, Run.
   **Expected:** completes with RMSE / MAE / out-of-sample R², as in alpha.7.

## D10 — Visualization Studio predictions (42A-03)

1. `b1_d10.csv` from the kit results: Analysis Builder, linear regression `y` on `g` with `x` as a natural spline.
   Visualization Studio, result mode, prediction grid over `x`, target **Standardized**. **Expected:** one line labelled
   as a standardized mean (the average of the inverse link over the analysed rows) with its band; the effects pane shows
   the slope table ("central difference") and, with a contrast 0 → 1, the difference of standardized means.
2. Ordinal regression (`clm`) `o` on `x`, `g`: target Standardized, a contrast of x −1 → 0.5. **Expected:** class
   contrasts per class 1 / 2 / 3 summing to zero, and class slopes.
3. `b1_big.csv` (20,001 rows): the same spline regression. Prediction grid. **Expected:** refused with PRED-NO-ROWS (the
   analysed rows are not stored above 20,000); nothing is fitted.

## RP — exported replay (A7-P01)

1. Any AMD validation with bootstrap (Validation tab, bootstrap, B = 1) on `b1_replay.csv` (16,000 rows), then Export
   with data. In the exported folder run `Rscript validation_reproduce.R` from a command prompt (R 4.6.2 of the portable
   folder: `StatExplore\R\bin\x64\Rscript.exe`). **Expected:** finishes in seconds (not minutes) with no FAIL in
   `validation_check_results.csv`; `Rscript -e "source('validation_reproduce.R')"` gives the same file.

## P — Portable, offline, current machine

1. Disconnect from the internet. Start the portable `StatExplore.exe`.
2. Check the window title: `StatExplore 1.4.0-beta.1`.
3. Import `StatExplore_Test55L_LegacyUnderflow.csv` and run a one-sample t-test on `y`.

**Expected:** it starts and fits with no network. The status bar shows "R ready: 4.6.2".

---

## Open items (never reported as PASS)

| Item | Status |
|---|---|
| Clean-machine offline installation | NOT CLAIMED — owner-approved deferral |
| Installer upgrade / rollback on the owner's PC | reviewer scope (directive §6); not run by the kit |
| Physical display scaling (100 / 125 / 150 %, 1536 x 864 logical) | NOT RUN by the kit — the kit's GUI checks run offscreen; the steps above on the real display are the evidence |
| Screen reader / accessibility | NOT RUN by the kit — reviewer scope |
| Delayed drawing by hand (TS step 7) | timing-dependent at the screen; the automated evidence is B1.teach.delayed_dropped |
