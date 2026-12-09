# StatExplore 1.4.0 (candidate beta.3): manual acceptance plan for the portable application

This plan belongs to the **final beta.3 candidate**. It is the successor of the beta.2 plan
(`docs/v1.4.0-beta.2/manual_acceptance_v1.4.0.md`, kept unchanged as history) and implements the physical portable
checklist of the Beta.2 directive (45C.2 §10 item 5 and §11), which the final Beta.3 correction request keeps. It lists
only the steps that a person must still do at the real display on the final candidate. Everything that the acceptance
kit or the test suite already checks is named here so that it is not repeated by hand. **Automated GUI checks are not
owner physical tests, and this plan never counts them as such.**

## 0. Identify the candidate

The program reports the version it would be promoted as. The candidate label is recorded only in the build metadata.
This plan names no commit or file hash of its own: the values below are the ones **published with the release**, so the
plan cannot drift from the bytes under qualification.

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.4.0` (no "beta" in the title; this is intended) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.4.0"`, `"candidate": "beta.3"`, `"clean": true`, and `"commit"` equal to the build commit listed for tag **`v1.4.0-beta.3`** in the release notes and the release's `SHA256SUMS.txt` |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | equal to `exe_sha256` in the kit's `expected_build.json` and to the value in the release notes |
| Portable ZIP | `StatExplore-1.4.0-portable.zip`, SHA-256 equal to its line in the release's `SHA256SUMS.txt` |

If the title, `_build.json`, the commit or a SHA-256 differ, stop: this is not the candidate under qualification. A
`_build.json` that says `"candidate": "beta.2"` is the predecessor (HOLD), not this candidate.

## 1. Run the automated parts first

1. **Acceptance kit.** Use `StatExplore-1.4.0-Acceptance-Kit.zip` and run `Run_Acceptance.cmd`. Select the
   `StatExplore.exe` of the extracted `StatExplore-1.4.0-portable.zip`, then return the one results ZIP it writes
   (`StatExplore_v1.4.0_Acceptance_Results_<timestamp>.zip`). The kit uses contract `SX-ACC-1.4.0b3-1`: **330 mandatory
   checks and 12 measurements**. These are the 307 checks and 12 measurements of `SX-ACC-1.4.0b2-1`, unchanged, plus
   the **23 checks of the new case B3**:
   - `B3.fixtures` (the 12 generated synthetic files equal their pins);
   - C23 (7): `B3.c23.stdres_rxc`, `.stdres_2x2_tests`, `.orientation`, `.zero_margin`, `.typed`,
     `.historical_not_recorded`, `.replay`;
   - B2-STAT-D03 (8): `B3.d03.ill_scaled_mle`, `.ratio_1e8`, `.type2_k4`, `.not_at_mle_flagged`, `.history_search`,
     `.history_candidate_replay`, `.history_validation_replay`, `.family_scope`;
   - B2-VAL-O01 (5): `B3.val.mid_draw_partial`, `.mid_draw_replay`, `.tamper_fails`, `.multinomial_partial`,
     `.cap_total_complete`;
   - B3-ISO-01 (2): `B3.iso01.positive_saves`, `B3.iso01.switch_refused`.

   Case B3 replays these corrections **inside the frozen program**: real R fits against independent references
   (fresh `Rscript`, closed forms, an independent Newton-Raphson maximum likelihood), two genuine beta.2 records embedded
   in the program, and the B3-ISO-01 project switch driven by a real background import held at a barrier. The kit runs
   offscreen: no window appears. It also writes the synthetic data files that this plan uses (see §3).
2. **ATA adapter.** The adapter 0.9.0 (contract `ATA-CONTRACT-1.8.0`, unchanged: 39 cases) runs from the source archive
   of this release against the portable program, with the candidate runtime rule, configured with both killed-worker
   archive contracts (`ATA_CURRENT_KILLED`: the frozen SR04 killed run of this build, named with its SHA-256 in the
   release notes; `ATA_KILLED_SOURCE_ZIP`: the genuine 0.6.0 interruption archive, SHA-256 `447a4cc0…`, unchanged).
   New in beta.3 (BETA2-AUD-05, request decision 5): the configured runner `tools/ata_configured/run_configured_suite.bat`
   records every subtest per parent (`subtests.json`), and the reconciliation must read
   `ACCOUNTED (QUALIFICATION RUN)` with `subtest_status RECONCILED`. A run that shows only a summary subtest total is
   rejected. The developer's qualification-mode result for this build is in the release notes and
   `docs/v1.4.0-beta.3/` (final evidence). See `qa/ata_adapter/README.md` and `docs/v1.4.0-beta.3/WS_EVID_NOTES.md`.

What remains below is what only a person at the real display can see.

## 2. What is required on this candidate, and why

Every group of the beta.2 plan and the new beta.3 items are mapped here. Three kinds of evidence are kept apart:

- **Predecessor:** physical steps planned (and possibly reported) on **beta.2** (8f8621a, HOLD) or earlier. They are
  history. They are not a result for the beta.3 bytes.
- **Automated:** checks on the current candidate. Kit checks run in the frozen program, in offscreen Qt with real
  widgets and real modal dialogs. Source tests run on the build commit. Neither kind is a physical check.
- **Physical (this plan):** steps on the final candidate at the real display.

| Group | Beta.2 plan (predecessor) | Beta.3 change in this area | Automated on beta.3 | Physical on beta.3 |
|---|---|---|---|---|
| P 1–3: portable, offline, title, one-sample t | REQUIRED | new executable; `_build.json` candidate `beta.3` | kit runs offline; `--selftest --full` | **REQUIRED** (§4.1) |
| TS: Teaching Studio A → B, TS-4 | SHORT retest | View Code of every page now opens the bound code window (B3-ISO-01); no Teaching code change | kit B1.teach.*, B2.aud06.* | **SHORT** retest (§4.2) |
| ISO 1–4: EDA, Model Comparison, Analysis Builder windows, Studio side tabs | REQUIRED | code window saves refused after a switch (B3-ISO-01, `gui/pages/eda.py`); S-08 / S-13 (Studio) now have deterministic tests, no code change | kit B1.iso.*, B2.sys.*, B3.iso01.*; `tests/test_b3_iso.py` | **REQUIRED** (§4.3) |
| TI 1–2: held values, Example Finder | REQUIRED | none | kit B1.teach.input_*, B1.finder.* | **REQUIRED** (§4.4) |
| VAL 1–2: 42A-02 deferral wording, eligible run | REQUIRED | budget and ledger accounting of every run (B2-VAL-O01, `partition.verify_accounting`) | kit B1.val.*, B2.aud05.*, B2.aud03.*, B3.val.cap_total_complete | **REQUIRED** (§4.5) |
| VAL 3: multinomial disclosure (AUD-05 / OD-B2-01) | REQUIRED | multinomial validation refits now use fitting rule 2 (B2-STAT-D03); scope confirmed by the owner (OD-B2-01, request decision 1), no new estimand | kit B2.aud05.*, B3.val.multinomial_partial | **REQUIRED** (§4.5) |
| VAL 4: fit budget inside a bootstrap draw (new, B2-VAL-O01) | not applicable (new) | a budget stop inside a draw is PARTIAL, not FAILED; new replay checks `fit budget: …` | kit B3.val.mid_draw_partial, .mid_draw_replay, .tamper_fails, .multinomial_partial, .cap_total_complete; `tests/test_b3_val.py` | **SHORT** (§4.5 step 4): the budget refusal on screen; the PARTIAL replay is **OPTIONAL** (§4.5 step 5). §4.5 explains why a mid-draw stop cannot be provoked from the GUI. |
| D10 1–3: standardized targets, class contrasts, PRED-NO-ROWS | REQUIRED | none in D10 (D10 2 is ordinal `clm`, not multinomial) | kit B1.d10.* | **REQUIRED** (§4.6) |
| RP 1: direct `Rscript` replay of an exported bundle | REQUIRED | new validation replays carry two `fit budget: …` checks (B2-VAL-O01) | kit B1.replay.*, B3.val.mid_draw_replay | **REQUIRED** (§4.7) |
| RP 2: multinomial replay line (AUD-05) | REQUIRED, short | multinomial refits under rule 2 | kit B2.aud05.replay_status, B3.val.multinomial_partial | **REQUIRED**, short (§4.7) |
| C23: adjusted standardized residuals (new) | not applicable (new) | new fifth table "Adjusted standardized residuals (Pearson)", typed record schema 0.11, report line | kit B3.c23.* (7); `tests/test_b3_c23.py` | **REQUIRED**, short: a person reads the label and the note (§4.9) |
| D03: multinomial fitting rule 2 (new) | not applicable (new) | ordinary fit, Model Comparison, Discovery, validation and generated code use rule 2; historical searches stay history | kit B3.d03.* (8); `tests/test_b3_d03.py`, `tests/test_b2_stat_multinom.py` | **REQUIRED**, short (§4.10) |
| B3-ISO-01: View Code window after another project was opened (new) | not applicable (new) | save of the code window refused after a switch | kit B3.iso01.* (2); `tests/test_b3_iso.py::test_b3_iso_01_*` | **REQUIRED**, short (§4.11) |
| S-08 / S-11 / S-12 / S-13 context controls (beta.2 code-review-only fixes) | not required | no code change; deterministic GUI tests added | `tests/test_b3_iso.py` (red on beta.1, green on beta.2 and beta.3) | not required beyond ISO 4 (§4.3) |
| VS: Visualization Studio (alpha.7 steps) | covered by ISO 4 | none | kit A5 / A7 Studio checks | not required beyond ISO 4 |
| RD, RM, AMD (alpha.7 steps) | not required | none (multinomial AMD rows use rule 2, see D03) | kit A3, A7, B3.d03.family_scope | **not required** (numbers in the kit) |
| AUD-01 / AUD-02 / AUD-04 race at the screen | not required | none | kit B2.aud01.*, B2.aud02.*, B2.aud04.*; `tests/test_b2_iso*.py` | **not required**: a hand race is not deterministic (directive §11). §5 explains. |
| New "Import finished" prompts (AUD-04) | OPTIONAL | none | kit B2.aud04.* | **OPTIONAL** look on the real display (§4.8) |
| B2-STAT-D01 / D02 / D04, B2-HIST-D01 | not required | none | kit B2.stat.*, B2.hist.d01_stale_cleanup | not required |
| 44C display scaling, 44D accessibility, 44E installer / upgrade, 44F rollback / uninstall, clean machine | DEFERRED — OWNER APPROVED | none | none | **DEFERRED — OWNER APPROVED** (§6), not PASS |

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
| `b3_c23_3x4.csv` | kit results ZIP, `artifacts\B3\data\` | 120 rows, `r` (r1–r3) and `c` (c1–c4): the 3 × 4 table `[[12, 5, 9, 4], [7, 11, 6, 10], [3, 8, 14, 6]]` |
| `b3_d03_ill.csv` | `artifacts\B3\data\` | 300 rows: `y` (3 unordered classes a / b / c), `cost` (mean 5000, SD 100), `rate` (SD 0.01) |
| `b3_val_g.csv` | `artifacts\B3\data\` | 200 rows: Gaussian `y`, `x`, binary `g`, noise `z` |
| `b3_iso_a.csv` | `artifacts\B3\data\` | 80 rows, `g, x, y, resp, k` (as `b2_iso_a.csv`) |
| `beta2_multinomial_ill_scaled.sxp` | kit results ZIP, `artifacts\B3\d03_hist\` | a GENUINE beta.2 project: a multinomial search fitted under fit rules 4 (multinomial fitting rule 1) and one validation record of it; synthetic data |
| `validation_<id>_<time>\` (folder) | kit results ZIP, `artifacts\B3\val_export\` | the export of the kit's PARTIAL bootstrap validation (B2-VAL-O01), used only by the optional §4.5 step 5 |

To get these files, open the kit results ZIP, copy the `artifacts\B1\data`, `artifacts\B2\data`, `artifacts\B3\data`,
`artifacts\B3\d03_hist` and `artifacts\B3\val_export` folders to the scratch folder, and use them from there. The kit
generates the data files from fixed seeds, and their SHA-256 values are pinned (checks `B1.fixtures`, `B2.fixtures` and
`B3.fixtures`), so every run gives the same bytes. The beta.2 project is embedded in the program and SHA-256-verified
before it is written.

## 4. Physical steps (portable application, real display, mouse and keyboard)

Record each step as PASS, FAIL, PARTIAL, BLOCKED or NOT RUN in the sheet of §7. Take a screenshot where a step says
so. Use normal display settings (scaling is deferred, §6).

### 4.1 P: portable, offline (REQUIRED)

1. Extract `StatExplore-1.4.0-portable.zip` into a new folder. Disconnect the computer from the internet (cable or
   Wi-Fi off), then double-click `StatExplore.exe`.
2. **Expected:** the window title is `StatExplore 1.4.0`, and the status bar shows `R ready: R version 4.6.2`. Open
   `StatExplore\_internal\statexplore\_build.json` in Notepad: it contains `"candidate": "beta.3"` and the build commit
   of §0 (the commit listed for tag `v1.4.0-beta.3`). Take a screenshot of the title bar.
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

### 4.5 VAL: AMD validation (REQUIRED; step 5 OPTIONAL)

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
3. **AUD-05: multinomial disclosure (a person reads it; scope confirmed by the owner, OD-B2-01).**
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
4. **VAL 4 (B2-VAL-O01): the fit budget on screen (SHORT).**
   - Import `b3_val_g.csv` (make `g` nominal). Automated Model Discovery: Gaussian single-level search, outcome `y`,
     predictors `x`, `g`, `z`, main effects. Run the search, then open the Validation tab. Untick every mode except
     **bootstrap** and set B = 4.
   - Read the feasibility line under the settings: "… at most **N** model-fitting invocations (conservative bound;
     estimate about …; budget 20,000)". Write down N.
   - Set **fit budget** to N − 1. **Expected:** a red ✖ line "At most N model-fitting invocations … exceed the budget
     of N − 1: reduce K, repeats or B, … or raise the budget.", and **Run is disabled**. Nothing is fitted.
   - Set **fit budget** to N and click **Run**. **Expected:** the run completes (status complete) with the bootstrap
     results; no "Partition verification failed" or "lower bound" message.

   Why this is the physical step: the Validation tab refuses any budget below the conservative bound before the run,
   and the bound is never below the fits actually used. A budget stop **inside** a bootstrap draw therefore cannot be
   provoked from the screen; it happens only when the hard cap is set below the bound, which the kit does inside the
   frozen program (`B3.val.mid_draw_partial`: draw 1 fitted, draw 2 a budget draw, PARTIAL, exact counters). This step
   lets a person see the budget control and its refusal; it is not a mid-draw test.
5. **OPTIONAL: replay the kit's PARTIAL validation (B2-VAL-O01).** Open a command prompt in the copied
   `artifacts\B3\val_export\validation_<id>_<time>\` folder and run
   `"<portable folder>\StatExplore\R\bin\x64\Rscript.exe" validation_reproduce.R`.
   **Expected:**
   - The console says that only its 2 committed part(s) of 4 planned were reproduced.
   - `validation_check_results.csv` has no FAIL, and the two checks that start with `fit budget:` are PASS.
   - `bootstrap_results.csv` lists draw 1 as fitted and draw 2 as `budget` (no selection, no estimate).

   Record NOT RUN if you skip it; the kit runs the same replay (`B3.val.mid_draw_replay`).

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
     - `validation_check_results.csv` has no FAIL, and its two `fit budget: …` checks (new in beta.3) are PASS.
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

### 4.9 C23: adjusted standardized residuals (REQUIRED, short)

1. Import `b3_c23_3x4.csv`. Analysis Builder: **Chi-square / Fisher's exact test (r × c)** with `r` as the row variable
   and `c` as the column variable, Test "Pearson chi-square (no correction)". Run it.
2. **Expected:**
   - The four existing tables are unchanged in name and order: "Contingency table (observed counts)", "Expected counts
     (under independence)", "Test of independence", "Association measures".
   - A fifth table follows them, titled exactly **"Adjusted standardized residuals (Pearson)"**, with rows r1–r3 and
     columns c1–c4. Cell r1 / c1 is about **2.64**, r2 / c3 about **−2.04**, r3 / c3 about **2.16** (shown to the
     program's usual precision).
   - The table's note says these are the adjusted standardized Pearson residuals (O − E) / sqrt(E (1 − row total / n)
     (1 − column total / n)) from `chisq.test(correct = FALSE)$stdres`, and that they are **NOT the ordinary Pearson
     residuals (O − E) / sqrt(E), which are not shown**. It also says that the continuity correction does not change them
     and that cell-wise values are not adjusted for multiplicity.
   - The Results text has a line "Cell residuals: adjusted standardized Pearson residuals …" naming the largest one in
     absolute value (about 2.64, r1 / c1).

   Take a screenshot of the residual table with its note.
3. Run it again with Test "Fisher's exact test (+ chi-square)". **Expected:** the residual table shows the same values
   (the residuals describe the table, not the test; the kit also checks Yates and Monte Carlo on a 2 × 2 table,
   `B3.c23.stdres_2x2_tests`).

Only the adjusted standardized residuals are shown; ordinary Pearson residuals are deliberately not shown (WS_C23_NOTES,
"Decisions taken"). A result computed before beta.3 shows no residual table and its record says "not recorded"; the kit
checks this on a genuine beta.2 record (`B3.c23.historical_not_recorded`).

### 4.10 D03: multinomial fitting rule 2 (REQUIRED, short)

1. **Ill-scaled fit.** Import `b3_d03_ill.csv`. In the Dataset Explorer make sure `y` is **nominal**. Analysis Builder:
   **Multinomial logistic regression**, dependent `y`, predictors `cost` and `rate`. Run it.
   **Expected:**
   - The result appears with **no warning or check message about convergence**: nothing says "did not converge to the
     maximum likelihood" or names `multinom.fit.not_at_mle`, and there is no "possible separation" message.
   - The "Model fit" table shows converged TRUE.
   - Coefficients and standard errors are shown for both predictors (beta.2 reported this kind of fit as converged
     although it was not at the maximum; the kit compares the numbers with an independent maximum likelihood,
     `B3.d03.ill_scaled_mle`).
2. **The beta.2 search opens as history.** File > Open the copied `beta2_multinomial_ill_scaled.sxp` (Discard if asked).
   Open **Automated Model Discovery**.
   **Expected:**
   - The multinomial search is shown with its 7 rows **as recorded**: the row `cost + rate + z` keeps a log-likelihood
     (about −254.66) **below** its nested row `cost + rate` (about −254.51). Nothing is refitted on opening.
   - Select the row `cost + rate` and click **View candidate code** (answer the historical-view question if one
     appears). The complete script contains `sx_disc_mn_rule <- 1L` and `fit-rules-4`: the row is reproduced under its **original**
     rule (multinomial fitting rule 1), not silently under rule 2.
   - **Export audit trail…** into a new folder. In the written JSON record, `"fit_rules_of_rows": 4` and
     `"historical_old_rules": true`.

   Take a screenshot of the search table.

The kit also runs the regenerated script in fresh R under both rules (`B3.d03.history_candidate_replay`), replays the
stored validation record (`B3.d03.history_validation_replay`) and checks that a new search reuses none of these rows
(`B3.d03.history_search`).

### 4.11 B3-ISO-01: the View Code window after another project was opened (REQUIRED, short)

This step is not a race: the code window may stay open as long as needed while a long import runs. If the import ends
before you have opened the window, repeat from step 3.

1. Make `Big_Synthetic.csv` as in §4.8 step 1 (if not already made).
2. Import `b3_iso_a.csv`. Analysis Builder: **Welch t-test** of `y` by `g`. Run it. Save the project as `A.sxp` (it is
   now clean).
3. File > Import `Big_Synthetic.csv` and accept the CSV options. While the status bar still shows the import running,
   click **View Code** of the Welch result. The code window opens.
4. Leave the code window open and wait until the import has finished (B, the big file, is now the open project: the
   window title and the Dataset Explorer behind the code window change). Then click **Save reproducibility bundle…** in
   the code window.
   **Expected:** an information box says "**Nothing was saved: another project was opened while this code window was
   open** …", and no folder or file is written. Click **Save as .R…**: the same message, and nothing is written. Take a
   screenshot.
5. **Positive control.** Close the code window. File > Open `A.sxp` (Discard if asked). View Code of the Welch result >
   **Save reproducibility bundle…**, choose a new empty folder, and answer **Yes** to the data question.
   **Expected:** the folder contains `analysis.R` and `analysis_data.csv`.

The kit replays the same switch deterministically inside the frozen program, also with the switch inside the folder
dialog and inside the .R save dialog (`B3.iso01.switch_refused`, with the positive control `B3.iso01.positive_saves`).

## 5. Why no hand race is required

The directive asks for deterministic triggers for race defects (§3 and §11). AUD-01 (Compare approaches), AUD-02
(Large search and New search from this one), AUD-03 (export dialogs), AUD-04 (edits during an import, imports in
flight), the HIGH rows of the systemic audit (R Console import, Discovery candidate actions) and the new B3-ISO-01 (the
code window's saves) are replayed by kit cases B2 and B3 inside the frozen `StatExplore.exe`. Each replay:

1. holds the real background import at a barrier;
2. opens the real modal dialog;
3. releases the import inside it;
4. waits until the project has really been replaced;
5. then answers the dialog.

Each one is checked against the recorded worker submissions, rosters, revision and dirty state, and files on disk, with
positive controls. On beta.1 case B2 fails 24 of its 31 checks (`docs/v1.4.0-beta.2/WS_KIT_NOTES.md`); on beta.2 case
B3 fails 19 of its 23 checks, among them `B3.iso01.switch_refused` (`docs/v1.4.0-beta.3/WS_KIT_NOTES.md`). A person
racing an import by hand would be weaker evidence, so it is not part of this plan. §4.11 is not a race: the import is
long, and the window stays open until it has finished.

The four beta.2 context fixes that were verified by code review only (S-08, S-11, S-12, S-13) now have deterministic
GUI regression tests (`tests/test_b3_iso.py`, red on beta.1, green on beta.2 and beta.3); they are not physical steps.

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
| A budget stop inside a bootstrap draw provoked from the screen | not possible by design (§4.5 step 4); covered by kit `B3.val.*` inside the frozen program |

These deferrals do not waive any actual GUI defect seen during the steps above. They also do not waive ordinary
portable usability, offline behaviour, historical compatibility, privacy, numerical correctness or recovery. Report any
such problem as FAIL.

## 7. Recording sheet

Return this table with the kit results ZIP, the ATA evidence and a folder of the screenshots named by step.

| Step | Result | Screenshot | Notes |
|---|---|---|---|
| 0 candidate identity (title, `_build.json` candidate beta.3 and commit of tag v1.4.0-beta.3, SHA-256) | | | |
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
| 4.5 VAL 4 (B2-VAL-O01, budget refusal) | | | |
| 4.5 step 5 optional PARTIAL replay | | | NOT RUN is acceptable |
| 4.6 D10 1 | | | |
| 4.6 D10 2 | | | |
| 4.6 D10 3 | | | |
| 4.7 RP 1 | | | |
| 4.7 RP 2 (AUD-05) | | | |
| 4.8 optional prompt | | prompt | NOT RUN is acceptable |
| 4.9 C23 residual table and note | | residual table | |
| 4.10 D03 1 ill-scaled fit | | | |
| 4.10 D03 2 historical search | | search table | |
| 4.11 B3-ISO-01 refusal and positive control | | refusal | |
