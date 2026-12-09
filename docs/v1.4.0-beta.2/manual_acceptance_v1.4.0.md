# StatExplore 1.4.0 (candidate beta.2): manual acceptance plan for the portable application

This plan belongs to the **final beta.2 candidate**. It implements directive 45C.2 §10 item 5 and §11 (physical portable
checklist). It lists only the steps that a person must still do at the real display on the final candidate. Everything
that the acceptance kit or the test suite already checks is named here so that it is not repeated by hand. **Automated
GUI checks are not owner physical tests, and this plan never counts them as such.**

## 0. Identify the candidate

The program reports the version it would be promoted as. The candidate label is recorded only in the build metadata.

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.4.0` (no "beta" in the title; this is intended) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.4.0"`, `"candidate": "beta.2"`, `"clean": true`, `"commit": "8f8621a4db7aad4091d1f35e258663d3a82660b5"` |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | `dd8f909eccbc28af4232c6c709604a7ecd15e5d2e7f1881064700512744e52bd` (also in the kit's `expected_build.json`) |
| Portable ZIP | `StatExplore-1.4.0-portable.zip`, SHA-256 `7d5ee9c00243483e853217a17828e4d00a6e2a3da632d6de7550d707ff4b738d` (`SHA256SUMS.txt` of the release) |

If the title, `_build.json` or the SHA-256 differ, stop: this is not the candidate under qualification.

## 1. Run the automated parts first

1. **Acceptance kit.** Use `StatExplore-1.4.0-Acceptance-Kit.zip` and run `Run_Acceptance.cmd`. Select the
   `StatExplore.exe` of the extracted `StatExplore-1.4.0-portable.zip`, then return the one results ZIP it writes
   (`StatExplore_v1.4.0_Acceptance_Results_<timestamp>.zip`). The kit uses contract `SX-ACC-1.4.0b2-1`: **307 mandatory
   checks and 12 measurements**. These are the 276 checks and 12 measurements of `SX-ACC-1.4.0b1-1`, unchanged, plus
   the 31 checks of the new case **B2**.
   - Case B2 replays every BETA1-AUD race finding **inside the frozen program**. A background import is held at a
     barrier, the real modal dialog is opened, and the import is released while the dialog is open. The race is
     therefore deterministic, and nobody has to time it by hand.
   - The kit runs offscreen: no window appears. Case B2 also writes the synthetic data files that this plan uses
     (see §3).
2. **ATA adapter.** The adapter 0.9.0 (contract `ATA-CONTRACT-1.8.0`, unchanged: 39
   cases) runs from the source archive of this release against the portable program, with the candidate
   runtime rule. It is configured with both killed-worker archive contracts (`ATA_CURRENT_KILLED`:
   the frozen SR04 killed run of this build, `ATA_Pilot_20261209_075556_cc4effdc.zip`, SHA-256 `2ccba557…`; `ATA_KILLED_SOURCE_ZIP`: the
   genuine 0.6.0 interruption archive, SHA-256 `447a4cc0…`). Developer qualification-mode configured suite on this build: 395 / 395 passed, 0 failed, 0 skipped (15
   subtests), ACCOUNTED (`docs/v1.4.0-beta.2/final_evidence/ata/`).
   See `qa/ata_adapter/README.md` and `docs/v1.4.0-beta.2/WS_ATA_NOTES.md`.

What remains below is what only a person at the real display can see.

## 2. What is required on this candidate, and why

Every group of the beta.1 plan (`docs/v1.4.0-beta.1/manual_acceptance_v1.4.0-beta.1.md`) and the new beta.2 items
are mapped here. Three kinds of evidence are kept apart:

- **Predecessor:** physical steps that the owner or reviewer reported on **beta.1** (c311f9b). They are history. They
  are not a result for the beta.2 bytes.
- **Automated:** checks on the current candidate. Kit checks run in the frozen program, in offscreen Qt with real
  widgets and real modal dialogs. Source tests run on the build commit. Neither kind is a physical check.
- **Physical (this plan):** steps on the final candidate at the real display.

| Group | Predecessor (beta.1) | Beta.2 change in this area | Automated on beta.2 | Physical on beta.2 |
|---|---|---|---|---|
| P 1–3: portable, offline, title, one-sample t | remaining at beta.1 (part of Q1 / Q2 only) | new executable; title is now `StatExplore 1.4.0` | kit runs offline; `--selftest --full` | **REQUIRED** (§4.1) |
| TS: Teaching Studio A → B | favourable (reviewer) | `teaching._reload` and the editor coding (AUD-06); y-axis label of an explicit event | kit B1.teach.*, B2.aud06.* | **SHORT** retest (§4.2) |
| ISO 1–4: EDA, Model Comparison, Analysis Builder windows, Studio side tabs | remaining | systemic audit changed guarded blocks in Studio (`copy_rows`, `_got_versions`), result windows and exports | kit B1.iso.*, B2.sys.*; `tests/test_b2_iso_audit.py` | **REQUIRED** (§4.3) |
| TI 1–2: held values, Example Finder | remaining | none in the input validation or the Finder | kit B1.teach.input_*, B1.finder.* | **REQUIRED** (§4.4); not done physically on beta.1 |
| VAL 1–2: 42A-02 deferral wording, eligible run | remaining | the validation panel note and results text (AUD-05), the export path (AUD-03) | kit B1.val.*, B2.aud05.*, B2.aud03.* | **REQUIRED** (§4.5) |
| VAL 3: multinomial disclosure (new, AUD-05) | not applicable (new) | new UNAVAILABLE status before the run, in the results and in the export | kit B2.aud05.* | **REQUIRED**: a person must read it (§4.5) |
| D10 1–3: standardized targets, class contrasts, PRED-NO-ROWS | remaining | none | kit B1.d10.* | **REQUIRED** (§4.6); not done physically on beta.1 |
| RP 1: direct `Rscript` replay of an exported bundle | remaining | the generated reproduction script (AUD-05 declarations) | kit B1.replay.*, B2.aud05.replay_status | **REQUIRED** (§4.7) |
| RP 2: multinomial replay line (new, AUD-05) | not applicable (new) | the replay reports UNAVAILABLE as NOT APPLICABLE | kit B2.aud05.replay_status | **REQUIRED**, short (§4.7) |
| VS: Visualization Studio (alpha.7 steps) | favourable (reviewer) | covered by ISO 4 | kit A5 / A7 Studio checks | not required beyond ISO 4 |
| RD, RM, AMD (alpha.7 steps) | retested at beta.1 | none | kit A3, A7 | **not required** (code unchanged; numbers in the kit) |
| AUD-01 / AUD-02 / AUD-04 race at the screen | suggested in the beta.1 reconciliation (§10) | corrected | kit B2.aud01.*, B2.aud02.*, B2.aud04.*; `tests/test_b2_iso*.py` | **not required**: a hand race is not deterministic (directive §11). §5 explains. |
| AUD-03: validation export after its dialogs | not applicable | corrected | kit B2.aud03.* | the ordinary export with consent is in RP 1 |
| AUD-06: stale event / reference category | not applicable | corrected | kit B2.aud06.* | **REQUIRED**, short: the visible axis label after a switch (§4.2, TS-4) |
| New "Import finished" prompts (AUD-04) | not applicable | new prompts | kit B2.aud04.edit_cancel_keeps / .edit_save_then_opens | **OPTIONAL** look on the real display (§4.8) |
| B2-STAT-D01 / D02 / D04, B2-HIST-D01 | not applicable | corrected | kit B2.stat.*, B2.hist.d01_stale_cleanup | not required (numbers and texts are checked by the kit) |
| 44C display scaling, 44D accessibility, 44E installer / upgrade, 44F rollback / uninstall, clean machine | deferred | none | none | **DEFERRED — OWNER APPROVED** (§6), not PASS |

## 3. Synthetic files

Use only these synthetic files, and never a personal data file. Put copies in a scratch folder before importing.

| File | Where it comes from | What it is |
|---|---|---|
| `StatExplore_Test55L_LegacyUnderflow.csv` | `fixtures\` folder of the acceptance kit | the pinned P-step file |
| `b1_teach_a.csv`, `b1_teach_b.csv` | kit results ZIP, `artifacts\B1\data\` | 90 rows, `x1, x2, c, h, y`; B = A with every `y` + 100 exactly |
| `b1_anova.csv` | `artifacts\B1\data\` | outcome `y_un` (unequal spreads), `y_eq` (equal spreads), group `g` |
| `b1_long.csv` | `artifacts\B1\data\` | longitudinal: participant `ID`, time `TIME`, outcomes `YB` (binary), `YO` (ordinal) |
| `b1_d10.csv` | `artifacts\B1\data\` | `y`, `g`, `x`, ordinal `o` |
| `b1_big.csv` | `artifacts\B1\data\` | `x`, `g`, `y`; 20,001 rows |
| `b1_replay.csv` | `artifacts\B1\data\` | 16,000 rows for the replay step |
| `b2_iso_a.csv`, `b2_iso_c.csv` | kit results ZIP, `artifacts\B2\data\` | 80 rows, `g, x, y, resp, k`. In A, `resp` is `Yes` / `No`. In C, `resp` has the same name but the categories `hi` / `lo`. |
| `b2_val.csv` | `artifacts\B2\data\` | 300 rows: `y` (3 unordered classes 1 / 2 / 3), `yb` (binary 0 / 1), `x`, `g`, `z` |

To get these files, open the kit results ZIP, copy the `artifacts\B1\data` and `artifacts\B2\data` folders to the
scratch folder, and import from there. The kit generates them from fixed seeds, and their SHA-256 values are pinned
(checks `B1.fixtures` and `B2.fixtures`), so every run gives the same bytes.

## 4. Physical steps (portable application, real display, mouse and keyboard)

Record each step as PASS, FAIL, PARTIAL, BLOCKED or NOT RUN in the sheet of §7. Take a screenshot where a step says
so. Use normal display settings (scaling is deferred, §6).

### 4.1 P: portable, offline (REQUIRED)

1. Extract `StatExplore-1.4.0-portable.zip` into a new folder. Disconnect the computer from the internet (cable or
   Wi-Fi off), then double-click `StatExplore.exe`.
2. **Expected:** the window title is `StatExplore 1.4.0`, and the status bar shows `R ready: R version 4.6.2`. Open
   `StatExplore\_internal\statexplore\_build.json` in Notepad: it contains `"candidate": "beta.2"` and the build commit
   of §0. Take a screenshot of the title bar.
3. Import `StatExplore_Test55L_LegacyUnderflow.csv` and run a one-sample t-test on `y` (Analysis Builder).
   **Expected:** the result appears with no network. Reconnect the computer afterwards.

This is an owner attestation of offline use. No independent network monitor is used, and none is claimed.

### 4.2 TS: Teaching Studio (SHORT retest)

1. Run beta.1 TS steps 1, 4 and 6 (`docs/v1.4.0-beta.1/manual_acceptance_v1.4.0-beta.1.md`, section TS). Use
   `b1_teach_a.csv` as A and `b1_teach_b.csv` as B.
   **Expected:**
   - A's graph and report are gone after the switch to B, and View Code and Save graph are disabled.
   - B's new drawing is about 100 higher than A's, and its code names `b1_teach_b.csv`.
2. **TS-4 (AUD-06, binary outcome).**
   - File > New project and import `b2_iso_a.csv`. In the Teaching Studio choose outcome `resp`, terms `x`, `g` and
     `x:g`, X axis `x`, Lines `g`, and click **Draw**. **Expected:** a probability graph whose y-axis names `resp` and
     one of its categories (`Yes` or `No`).
   - Then set the outcome back to "— choose —" (so the editor has no valid model).
   - File > New project (Discard) and import `b2_iso_c.csv`. Choose the same outcome and terms again and click **Draw**.
     **Expected:** the y-axis names one of C's categories (`hi` or `lo`: C's default event), never `Yes` or `No`. **View Code**
     shows no `Yes` / `No` and names `b2_iso_c.csv`. Take a screenshot.

### 4.3 ISO: other pages after a project switch (REQUIRED)

Use `b1_teach_a.csv` as project A and `b1_teach_b.csv` as project B. Switch with File > New project (Discard) and then
import, or with File > Open of a saved project.

1. Project A: **Exploratory Data Analysis**, check `y`, click **Describe**. Then switch to project B.
   **Expected:** A's table, plot and messages are gone, and **View Code** is disabled. Describe in B shows mean(y) =
   A's + 100.
2. Project A: **Model Comparison** with two models, click **Compare checked models**. Then switch to B.
   **Expected:** the comparison output and View Code are withdrawn, and B's comparison set contains only B's own models.
3. Project A: **Analysis Builder**, run a linear regression and open its Tables / Plots / Report windows. Then switch
   to B.
   **Expected:** those windows close, and nothing of A remains visible.
4. Project A: **Visualization Studio**, draw a plot and look at the plot-data table, explanation and code tabs. Then
   switch to B.
   **Expected:**
   - The drawing and every side tab are cleared.
   - **Copy rows** copies nothing: paste into Notepad, which stays empty.
   - The saved and favourite lists show B's own plots only.
   - No drawing appears in B until you click Generate.

   Take a screenshot.

### 4.4 TI: Teaching Studio inputs and the Example Finder (REQUIRED)

1. Use `b1_teach_a.csv`. Teaching Studio, model `y ~ x1 * x2 + c + h`, X axis `x1`, Lines `x2`.
   - In "Hold the other predictors at", type `nan` for `c` and click **Draw**. **Expected:** "Not drawn: …" with a
     message naming the problem; nothing is drawn and nothing is added to the result list.
   - Repeat with `inf`, `-inf`, `1e999` and `abc`.
   - Then type `1.5` and choose `q` for `h`. **Expected:** Draw works, and the note under the graph says c = 1.5,
     h = q.
2. Use `b1_anova.csv`. Run a one-way ANOVA of `y_un` by `g` and one of `y_eq` by `g`. Then Teaching Studio > **Find
   teaching examples in this project…**.
   **Expected:**
   - The `y_un` ANOVA is listed as "Assumption problem flagged" with "review recommended (rule: …)".
   - The `y_eq` ANOVA is not listed.
   - A new project with only the `y_eq` ANOVA lists nothing.

### 4.5 VAL: AMD validation (REQUIRED)

1. **42A-02 deferral.** Use `b1_long.csv`. Automated Model Discovery: run a binary GLMM search (outcome `YB`, glmer
   random intercept), then open the Validation tab.
   **Expected:**
   - Run and Preview are disabled.
   - The note and the tooltip say that AMD validation of … is deferred from v1.4 (owner scope decision 42A-02) and give
     `[amd.validation.family.glmm]`.
   - Nothing is fitted.

   Repeat with an ordinal CLMM search (`YO`, clmm) and an mmrm search. Each shows its own identifier.
2. **Eligible run.** Use `b1_teach_a.csv`. Run a Gaussian single-level search with outcome `y`. In the Validation tab
   choose holdout and click **Run**. **Expected:** it completes with RMSE, MAE and out-of-sample R².
3. **AUD-05: multinomial disclosure (a person reads it).**
   - Import `b2_val.csv`. In the Dataset Explorer make sure `y` is **nominal** (set it if it is not).
   - Automated Model Discovery: outcome `y`, family multinomial, predictors `x`, `g`, `z`. Run the search, then open
     the Validation tab.
   - **Before the run, expected:** the note under the tab names the unavailable estimand "bootstrap coefficient
     estimands" with `[amd.validation.estimand.multinomial_coefficients]`. Tick bootstrap and set B = 5. The check
     before the run shows a warning with the same identifier. It is a warning, not a refusal: Run stays enabled.
   - Click **Run**.
   - **After the run, expected:**
     - The performance table shows log loss, multiclass Brier and accuracy, and the class table follows the declared
       category order.
     - Bootstrap selection frequency and stability are shown.
     - A one-row table "Bootstrap coefficient estimands: UNAVAILABLE [amd.validation.estimand.multinomial_coefficients]"
       appears. **No** per-coefficient "Bootstrap estimands" table appears.
     - No sign, percentile or n_coef cell shows 0 or NaN.

     Take a screenshot.
   - **Contrast:** repeat with a binary search on `yb` (family logistic, the same predictors, bootstrap B = 5).
     **Expected:** the per-coefficient "Bootstrap estimands" table appears with real rows, and there is no UNAVAILABLE
     line.

### 4.6 D10: Visualization Studio predictions (REQUIRED)

1. Use `b1_d10.csv`. Analysis Builder: linear regression of `y` on `g`, with `x` as a natural spline. Visualization
   Studio, result mode, prediction grid over `x`, target **Standardized**.
   **Expected:**
   - One line is drawn, labelled as a standardized mean (the average of the inverse link over the analysed rows), with
     its band.
   - The effects pane shows the slope table ("central difference").
   - With a contrast of `x` from 0 to 1, it also shows the difference of the standardized means.
2. Ordinal regression (`clm`) of `o` on `x` and `g`. Target Standardized, with a contrast of `x` from −1 to 0.5.
   **Expected:** class contrasts for classes 1 / 2 / 3 that sum to zero, plus class slopes.
3. Use `b1_big.csv` (20,001 rows) and run the same spline regression. Open the prediction grid. **Expected:** it is
   refused with `PRED-NO-ROWS`, and nothing is fitted.

### 4.7 RP: exported replay (REQUIRED)

1. **Direct `Rscript` (A7-P01) and export consent (AUD-03 positive path).**
   - Use `b1_replay.csv` (16,000 rows). Run an AMD search, then in the Validation tab choose bootstrap with B = 1 and
     run it.
   - Click **Export**. Choose a new empty folder. **Expected:** a question asks whether to include the data. Answer
     **Yes**. **Expected:** the export folder is created, and no `.incomplete` folder remains next to it.
   - Open a command prompt in the exported folder and run:
     `"<portable folder>\StatExplore\R\bin\x64\Rscript.exe" validation_reproduce.R`.
   - **Expected:**
     - It finishes in seconds, not minutes.
     - `validation_check_results.csv` has no FAIL.
     - `Rscript -e "source('validation_reproduce.R')"` gives the same file.
   - Export once more and answer **No** to the data question. **Expected:** that export contains no data file.
2. **Multinomial replay (AUD-05).**
   - Export the multinomial validation of §4.5 step 3 with data. Run its `validation_reproduce.R` in the same way.
   - **Expected:**
     - The console ends with "Bootstrap coefficient estimands: UNAVAILABLE [amd.validation.estimand.multinomial_coefficients] - not estimated and not reproduced."
     - `validation_check_results.csv` lists that line as NOT APPLICABLE (not PASS) and has no FAIL.
     - `bootstrap_estimand_status.csv` says `unavailable`.

### 4.8 OPTIONAL: the "Import finished" prompts on the real display (AUD-04)

The kit already opens these prompts in the frozen program and answers them (B2.aud04.*). This step only lets a person
see one on the real display, so record NOT RUN if you skip it. It is not a race: the step uses an import that takes a
long time, and if the import ends before you have finished the edit, record NOT RUN. Do not try to be faster.

1. Make a large synthetic file with the bundled R (one line in a command prompt, in the scratch folder):
   `"<portable folder>\StatExplore\R\bin\x64\Rscript.exe" -e "set.seed(1); n <- 3e6; write.csv(data.frame(id = 1:n, x = rnorm(n), y = rnorm(n)), 'Big_Synthetic.csv', row.names = FALSE)"`
2. Import `b1_teach_a.csv` and save the project as `A.sxp` (it is now clean).
3. File > Import `Big_Synthetic.csv` and accept the CSV options. While the status bar still shows the import running,
   change the label of `x1` in the Dataset Explorer.
4. **Expected:** when the import finishes, the prompt "Import finished — unsaved changes" asks Save / Discard / Cancel
   with an explanation. Take a screenshot. Click **Cancel**. **Expected:** A stays open with the changed label, and the
   big file is not opened.

## 5. Why no hand race is required

The directive asks for deterministic triggers for race defects (§3 and §11). AUD-01 (Compare approaches), AUD-02
(Large search and New search from this one), AUD-03 (export dialogs), AUD-04 (edits during an import, imports in
flight) and the HIGH rows of the systemic audit (R Console import, Discovery candidate actions) are replayed by kit case
B2 inside the frozen `StatExplore.exe`. Each replay:

1. holds the real background import at a barrier;
2. opens the real modal dialog;
3. releases the import inside it;
4. waits until the project has really been replaced;
5. then answers the dialog.

Each one is checked against the recorded worker submissions, rosters, revision and dirty state, and files on disk, with
positive controls. On beta.1 the same case fails 24 of its 31 checks (`docs/v1.4.0-beta.2/WS_KIT_NOTES.md`). A person
racing an import by hand would be weaker evidence, so it is not part of this plan.

## 6. Deferred and not claimed (never reported as PASS)

| Item | Status |
|---|---|
| 44C: display scaling 100 / 125 / 150 % and the 1536 x 864 logical resolution | **DEFERRED — OWNER APPROVED** (to v1.8) |
| 44D: accessibility / screen reader | **DEFERRED — OWNER APPROVED** (to v1.8) |
| 44E: offline installer and upgrade | **DEFERRED — OWNER APPROVED** (to v1.8) |
| 44F: rollback and uninstall | **DEFERRED — OWNER APPROVED** (to v1.8) |
| Clean-machine / VM qualification | **DEFERRED — OWNER APPROVED** |
| Installed operation | not claimed. 45A-07: stable distribution is Windows x64 **portable-only**. The installer is kept privately, unqualified and unpublished. |
| Independent network monitoring | not claimed (owner offline attestation only, §4.1) |
| Enabled-policy Windows long paths | not run on the developer machine (the policy is not changed there). The disabled-policy refusal is kit check `A6.export.long_path`. |

These deferrals do not waive any actual GUI defect seen during the steps above. They also do not waive ordinary
portable usability, offline behaviour, historical compatibility, privacy, numerical correctness or recovery. Report any
such problem as FAIL.

## 7. Recording sheet

Return this table with the kit results ZIP, the ATA evidence and a folder of the screenshots named by step.

| Step | Result | Screenshot | Notes |
|---|---|---|---|
| 0 candidate identity (title, `_build.json`, SHA-256) | | | |
| 4.1 P 1–3 | | title bar | |
| 4.2 TS 1 / 4 / 6 | | | |
| 4.2 TS-4 (AUD-06) | | y axis in C | |
| 4.3 ISO 1 | | | |
| 4.3 ISO 2 | | | |
| 4.3 ISO 3 | | | |
| 4.3 ISO 4 | | Studio after switch | |
| 4.4 TI 1 | | | |
| 4.4 TI 2 | | | |
| 4.5 VAL 1 | | | |
| 4.5 VAL 2 | | | |
| 4.5 VAL 3 (AUD-05) | | results | |
| 4.6 D10 1 | | | |
| 4.6 D10 2 | | | |
| 4.6 D10 3 | | | |
| 4.7 RP 1 | | | |
| 4.7 RP 2 (AUD-05) | | | |
| 4.8 optional prompt | | prompt | NOT RUN is acceptable |
