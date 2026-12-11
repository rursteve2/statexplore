# StatExplore 1.4.0: final manual acceptance plan for the portable application

This plan belongs to the **v1.4.0 stable candidate** (stable metadata `1.4.0`, no candidate label). It is the successor
of the beta.3 plan (`docs/v1.4.0-beta.3/manual_acceptance_v1.4.0.md`, kept unchanged as history) and implements §4 of
the v1.4.0 Final Release Correction Directive: one **short consolidated physical session** on the exact final candidate,
limited to the items that directive leaves open, with everything repetitive done first by the automated parts.

Three kinds of evidence are kept apart in this plan:

- **Predecessor:** what the owner reported on **beta.3** (0eaad5b, HOLD). It is history, used to choose the retests. It
  is not a result for the final bytes.
- **Automated:** the acceptance kit (inside the frozen program, offscreen Qt with real widgets, real R, fresh `Rscript`)
  and the source test suite. Each automated substitute below is mapped to the requirement it covers, and it is **never
  counted as a physical PASS**.
- **Physical (this plan):** steps a person does on the final candidate at the real display, with mouse and keyboard.

## 0. Identify the candidate

The program reports `1.4.0` and its build metadata carries no candidate label. This plan names no commit or file hash of
its own build: the values below are the ones **delivered with the candidate in its private `SHA256SUMS.txt` and handoff
notes**, so the plan cannot drift from the bytes under qualification.

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.4.0` (no "beta", no candidate label anywhere in the title) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.4.0"`, `"candidate": null`, `"clean": true`, and `"commit"` equal to the build commit named in the candidate handoff |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | equal to `exe_sha256` in the kit's `expected_build.json` and to the line in the candidate's private `SHA256SUMS.txt` |
| Portable ZIP | `StatExplore-1.4.0-portable.zip`, SHA-256 equal to its line in the private `SHA256SUMS.txt` |
| Acceptance kit ZIP | `StatExplore-1.4.0-Acceptance-Kit.zip`, SHA-256 equal to its line in the private `SHA256SUMS.txt` |

If any of these differ, stop: this is not the candidate under qualification. A `_build.json` with `"candidate":
"beta.3"` is the predecessor (HOLD).

## 1. Preflight checklist (before the session, about 30 minutes, mostly waiting)

Tick every line before the physical session. Nothing here is a physical acceptance step.

- [ ] Hashes (PowerShell in the download folder): `Get-FileHash StatExplore-1.4.0-portable.zip, StatExplore-1.4.0-Acceptance-Kit.zip -Algorithm SHA256`
      equal the private `SHA256SUMS.txt`.
- [ ] Extract the portable ZIP into a new short folder, for example `D:\SX140\` (so the program is
      `D:\SX140\StatExplore\StatExplore.exe` and the bundled R is `D:\SX140\StatExplore\R\bin\x64\Rscript.exe`).
      Below, `<portable folder>` means that folder.
- [ ] `Get-FileHash D:\SX140\StatExplore\StatExplore.exe -Algorithm SHA256` equals `exe_sha256` of the kit's
      `expected_build.json`.
- [ ] Extract the kit. Run `Run_Acceptance.cmd` and select the `StatExplore.exe` above (§2.1). It must end with exit
      code 0 and "345 / 345". Keep the results ZIP.
- [ ] Make a scratch folder, for example `D:\SX140_scratch\`. From the kit results ZIP copy `artifacts\F1\data\*`,
      `artifacts\B1\data\b1_teach_b.csv`, `artifacts\B3\data\b3_iso_a.csv` and the four further C23 files of
      `artifacts\B3\data\` (§3) into it. From the kit folder copy `fixtures\StatExplore_Test55L_LegacyUnderflow.csv` and
      `fixtures\beta2_multinomial_ill_scaled.sxp` into it.
- [ ] `Get-FileHash D:\SX140_scratch\beta2_multinomial_ill_scaled.sxp -Algorithm SHA256` is
      `32987487fc74f6ba3fd6d04954f51a9842101242c2c3f26aab39da63ca028a35`.
- [ ] Make the large synthetic import file for §4.11 (one line, in the scratch folder, about a minute):
      `"<portable folder>\StatExplore\R\bin\x64\Rscript.exe" -e "set.seed(1); n <- 3e6; write.csv(data.frame(id = 1:n, x = rnorm(n), y = rnorm(n)), 'Big_Synthetic.csv', row.names = FALSE)"`
- [ ] Two new empty folders for exports: `D:\SX140_scratch\rp1\` and `D:\SX140_scratch\rp2\`.
- [ ] A screenshot tool (Win + Shift + S) and this plan's recording sheet (§9).
- [ ] Display at normal settings (scaling is deferred, §8). Close other programs that use R.
- [ ] For §4.1: be ready to switch the network off (cable or Wi-Fi). Stay offline for the whole session if you can
      (every step below works offline); reconnect at the end.

## 2. Run the automated parts first

### 2.1 Acceptance kit `SX-ACC-1.4.0-1`

Use `StatExplore-1.4.0-Acceptance-Kit.zip` and run `Run_Acceptance.cmd` with the `StatExplore.exe` of the extracted
portable ZIP. Return the one results ZIP it writes (`StatExplore_v1.4.0_Acceptance_Results_<timestamp>.zip`), also when
it reports FAIL.

The kit uses contract `SX-ACC-1.4.0-1`: **345 mandatory checks and 12 measurements**. These are the 330 checks and 12
measurements of `SX-ACC-1.4.0b3-1` (the beta.3 contract), unchanged, plus the **15 checks of case F1**, which replays the
final corrections inside the frozen program:

| Finding | F1 checks |
|---|---|
| fixtures | `F1.fixtures`: the generated files (`f1_labels.csv` and the reused B1 / B2 / B3 files) equal their pins, and the program's embedded beta.2 project equals the pin of the copy shipped in the kit's `fixtures\` folder |
| B3-MAN-01 (TS4) | `F1.man01.jn_owner` (Gaussian JN = an independent OLS + t-quantile interval; the binary b2_iso_a / b2_iso_c draws that follow in the same R worker carry no JN value, table, sentence or typed payload; reverse order and repeats), `F1.man01.env_clean` (no request leaves objects in the persistent R session), `F1.man01.fresh_equal` (the exported teaching script in a fresh `Rscript` equals the session: JN only for the Gaussian result) |
| B3-MAN-02 (D10(1), D03(1), C23) | `F1.man02.spline_narrative` (no interaction claim, no per-unit reading of the spline basis; coefficients = a native `lm()`), `F1.man02.ill_scaled_rrr` (RRR 3.570e+45, no run of 12 or more digits), `F1.man02.c23_results_line` (largest residual 2.644, r1 / c1; no "small association") |
| B3-MAN-03 (D10(3)) and the §3 endpoint warning | `F1.man03.no_rows_visible` (20,001 rows: the refusal visible at result level with `[PRED-NO-ROWS]`, no worker request, cleared on another selection or project), `F1.man03.boundary_20000` (20,000 rows eligible; 180,000 row predictions computed from the stored basis; 240,000 refused `PRED-BUDGET` before R, visibly), `F1.man03.default_grid_ends` (spline `lm` and ordinal `clm`: default grid ends = observed −3.0948 / 2.7104, no false note; 3.5 gives the genuine note) |
| B3-MAN-04 (RP1, RP2) and the §3 labels | `F1.man04.panel_replay_16k` (b1_replay, 16,000 rows, Gaussian main\|x1, B = 1, run and exported through the real Validation panel; direct `Rscript` and `source()` both zero FAIL with identical check files; both fit-budget checks PASS; no `.incomplete`), `F1.man04.draw_identity` (the draw names its last coefficient record; label separate), `F1.man04.tamper_draw_coefficient` (the beta.3 identity put back fails `bootstrap draws: coefficient`), `F1.man04.multinomial_not_applicable` (UNAVAILABLE line NOT APPLICABLE, never PASS), `F1.man04.labels_alias_free` (levels `2`, `10:00` read `g [2]`, `h [10:00]`, never `v00nn`) |

Case F1 also writes the synthetic data files this plan uses (`artifacts\F1\data\`, §3). Run against the exact beta.3
tree, the identical case fails 12 of its 15 checks (see `docs/v1.4.0/WS_KIT_NOTES.md`); the three that pass there are
the fixture check, the multinomial negative control (behaviour unchanged) and the tamper control (beta.3 already failed
that replay check, so the tampered copy fails it too).

### 2.2 ATA adapter

The ATA adapter (version and contract as stated in the candidate's release notes; at the time of writing adapter 0.9.0,
`ATA-CONTRACT-1.8.0`, 39 cases, unchanged) runs from the source archive of this candidate against the portable program
through the configured runner `tools/ata_configured/run_configured_suite.bat`, with both killed-worker archive
contracts configured. The reconciliation must read `ACCOUNTED (QUALIFICATION RUN)` with `subtest_status RECONCILED`;
a run that shows only a summary subtest total is rejected. See `qa/ata_adapter/README.md`.

What remains below is what only a person at the real display can see.

## 3. Synthetic files

Use only these files, never a personal data file. Work on copies in the scratch folder.

| File | Where it comes from | Rows | What it is |
|---|---|---:|---|
| `StatExplore_Test55L_LegacyUnderflow.csv` | kit `fixtures\` | — | the pinned P-step file |
| `b1_teach_a.csv` | kit results ZIP, `artifacts\F1\data\` (also `artifacts\B1\data\`) | 90 | `x1, x2, c, h, y` |
| `b1_teach_b.csv` | `artifacts\B1\data\` | 90 | A with every `y` + 100 exactly |
| `b2_iso_a.csv`, `b2_iso_c.csv` | `artifacts\F1\data\` | 80 each | `g, x, y, resp, k`; `resp` is `Yes` / `No` in A and `hi` / `lo` in C |
| `b1_d10.csv` | `artifacts\F1\data\` | 240 | `y`, `g`, `x` (observed −3.0948 to 2.7104), ordinal `o` |
| `b1_big.csv` | `artifacts\F1\data\` | 20,001 | `x`, `g`, `y` (one row above the 20,000-row storage limit) |
| `b1_replay.csv` | `artifacts\F1\data\` | 16,000 | `y`, `x1`, `x2` |
| `b2_val.csv` | `artifacts\F1\data\` | 300 | `y` (3 unordered classes 1 / 2 / 3), `yb`, `x`, `g`, `z` |
| `b3_d03_ill.csv` | `artifacts\F1\data\` | 300 | `y` (a / b / c), `cost` (mean 5000, SD 100), `rate` (SD 0.01) |
| `b3_iso_a.csv` | `artifacts\B3\data\` | 80 | `g, x, y, resp, k` |
| `Big_Synthetic.csv` | made in the preflight (§1) | 3,000,000 | `id, x, y` (only to make an import take long) |
| `beta2_multinomial_ill_scaled.sxp` | kit `fixtures\` (SHA-256 `32987487fc74f6ba3fd6d04954f51a9842101242c2c3f26aab39da63ca028a35`) | — | the GENUINE beta.2 project: a multinomial search fitted under fit rules 4 (multinomial fitting rule 1) with one validation record; synthetic data |

C23 fixtures (the beta.3 plan said 120 rows for the 3 × 4 file; that was wrong, the data are unchanged):

| File | Data rows | Table |
|---|---:|---|
| `b3_c23_3x4.csv` | 95 | 3 × 4 `[[12, 5, 9, 4], [7, 11, 6, 10], [3, 8, 14, 6]]` (total 95); in `artifacts\F1\data\` and `artifacts\B3\data\` |
| `b3_c23_3x4_named.csv` | 95 | the same table with renamed categories (`artifacts\B3\data\`) |
| `b3_c23_2x2.csv` | 200 | `[[30, 70], [15, 85]]` (`artifacts\B3\data\`) |
| `b3_c23_2x2_zero.csv` | 40 | `[[0, 20], [6, 14]]` (`artifacts\B3\data\`) |
| `b3_c23_margin.csv` | 15 | 15 rows of which 12 are complete pairs (`[[2, 3, 1], [4, 0, 2]]`); 3 rows have a missing partner (`artifacts\B3\data\`) |

The kit generates the data files from fixed seeds and pins their SHA-256 (checks `B1.fixtures`, `B2.fixtures`,
`B3.fixtures`, `F1.fixtures`), so every run gives the same bytes. The physical session needs only `b3_c23_3x4.csv`; the
other C23 files are listed so that the counts are documented.

## 4. The consolidated physical session (portable application, real display, mouse and keyboard)

About 60–75 minutes. Do the steps in this order (it keeps project switches to a minimum). Record each as PASS, FAIL,
PARTIAL, BLOCKED or NOT RUN in the sheet of §9 and take the screenshots the steps name. Each step ends with the
automated substitute that already covers its repetitive part: that coverage is evidence of its own and is **never
counted as a physical PASS** of the step.

### §4.1 Portable, offline launch, title and one analysis (explicit attestation)

- **Fixture:** `StatExplore_Test55L_LegacyUnderflow.csv` (scratch folder).
- **Actions:**
  1. Switch the network off (cable out or Wi-Fi off; check the Windows network icon shows no connection).
  2. Double-click `<portable folder>\StatExplore\StatExplore.exe`.
  3. Open `<portable folder>\StatExplore\_internal\statexplore\_build.json` in Notepad.
  4. Import the file, Analysis Builder: **One-sample t-test** of `y` (default settings). Run it.
- **Expected:**
  - Title `StatExplore 1.4.0`, status bar `R ready: R version 4.6.2`.
  - `_build.json`: `"version": "1.4.0"`, `"candidate": null`, `"clean": true`, the commit of §0.
  - The result appears with the network off: n = 6000, t = 21.170, p = 5.43e−96 (the same numbers as on beta.3; the
    analysis code did not change).
- **Record:** write on the sheet, in your own words, the attestation: "The network was disconnected before
  StatExplore.exe was started; the title showed StatExplore 1.4.0 and the one-sample t-test completed while offline."
  Screenshot of the title bar with the result.
- **Automated substitute (not a physical PASS):** the kit needs no network inside the frozen program (no disconnected run was made; final candidate: socket monitor, zero connections);
  `--selftest --full` of the build; the developer's offline benchmark confirmations are separate evidence. No network
  monitor is used and none is claimed.

### §4.2 Teaching Studio: TS1 generated code, and TS4 retest of B3-MAN-01

**TS1 (B's generated code).**

- **Fixtures:** `b1_teach_a.csv`, `b1_teach_b.csv`.
- **Actions:** import `b1_teach_a.csv`; Teaching Studio: outcome `y`, terms `x1`, `x2`, `c`, `h`, `x1:x2`; X axis `x1`,
  Lines `x2`; **Draw**. Then File > New project (Discard) and import `b1_teach_b.csv`; choose the same model and click
  **Draw**; click **View Code**.
- **Expected:** A's graph and report are gone after the switch (View Code and Save graph disabled until you draw in B);
  B's drawing is about 100 higher than A's; the code window's script reads **`b1_teach_b.csv`** and names
  `b1_teach_a.csv` nowhere. Screenshot of the code window.
- **Automated substitute:** kit `B1.teach.b_draw_exact` (B's code names `"b1_teach_b.csv"`, B's numbers = an independent
  OLS, intercept + 100), `B1.teach.switch_clears`.

**TS4 retest (B3-MAN-01: the stale Johnson–Neyman interval).** Do the four parts in ONE program session (do not
restart the program in between: the defect lived in the running R session).

- **Fixtures:** `b1_teach_a.csv`, `b2_iso_a.csv`, `b2_iso_c.csv`.
- **Actions and expected:**
  1. File > New project (Discard), import `b1_teach_a.csv`. Teaching Studio: outcome `y`, terms `x1`, `x2`, `c`, `h`,
     `x1:x2`; X axis `x1`, Lines `x2`; **Draw**.
     **Expected:** the text under the graph says "The slope is significant when the moderator is between −5.382 and
     4.316 (observed range −3.465 to 7.698)." and a "Johnson-Neyman interval" table is shown. (This is the eligible
     Gaussian continuous-moderator case; the kit computes the same bounds independently.)
  2. File > New project (Discard), import `b2_iso_a.csv`. Outcome `resp`, terms `x`, `g`, `x:g`; X axis `x`, Lines `g`;
     **Draw**.
     **Expected:** a probability graph whose y-axis names `resp` and `Yes` or `No`. The text and the report contain
     **no** Johnson–Neyman content: no "Johnson-Neyman" table, no "The slope is significant when the moderator is …"
     sentence, and in particular not the bounds of part 1 (−5.382 / 4.316) or the beta.3 stale ones (−5.191 / 4.003).
     **View Code** contains no "Johnson". Screenshot of the text under the graph.
  3. Set the outcome back to "— choose —", File > New project (Discard), import `b2_iso_c.csv`, choose the same model
     and **Draw**. **Expected:** the y-axis names `hi` or `lo` (never `Yes` / `No`); again no Johnson–Neyman content;
     View Code names `b2_iso_c.csv` and contains no `Yes` / `No`. Screenshot.
  4. File > New project (Discard), import `b1_teach_a.csv`, the model of part 1, **Draw**. **Expected:** the interval of
     part 1 again (−5.382 to 4.316), not a different one.
- **Automated substitute:** kit `F1.man01.jn_owner`, `F1.man01.env_clean`, `F1.man01.fresh_equal`, `B2.aud06.*` (event
  coding); source suite `tests/test_f140_iso.py` (switch / reverse / cycles, same-project sequences, error and cancel
  mid-request, save / open / export, historical beta.3 contamination disclosed) and `tests/test_f140_iso_gui.py` (the
  real Teaching Studio route).

### §4.6 D10(1) narrative and endpoint warning (B3-MAN-02, §3), and D10(3) visible refusal (B3-MAN-03)

**D10(1).**

- **Fixture:** `b1_d10.csv` (240 rows; `x` observed −3.0948 to 2.7104).
- **Actions:** import it (make `g` nominal if it is not). Analysis Builder: **Linear regression**, dependent `y`,
  predictor `g`, `x` as a **natural spline** (2 df). Run it and read the interpretation text.
- **Expected (narrative):**
  - No sentence "The model contains interactions" and nothing about conditional / interaction effects.
  - `splines::ns(x, df = 2)1: 3.026 (95% CI 1.739 to 4.313; a basis / transformed-column coefficient, not an effect per
    unit of the predictor)` and the same wording for `…2` (1.677).
  - "Coefficients are in the outcome's units per unit of the predictor … the exceptions are the coefficients of
    splines::ns(x, df = 2): they belong to transformed or basis columns …".
  - `g=b: 0.469 (95% CI 0.216 to 0.721; positive, the interval excludes 0)`.
  Screenshot of the interpretation.
- **Actions (endpoint):** Visualization Studio, result mode, select this result, panel **Prediction grid**, focal `x`,
  target **Standardized**, leave the grid ends and the 50 values as they are; **Generate**. Then set the grid end ("to")
  to **3.5** and **Generate** again.
- **Expected (endpoint):** with the default ends, the grid runs from −3.0948 to 2.7104 and **no** note "Part of the grid
  lies outside the observed range of x …" appears (beta.3 showed it). With 3.5, exactly one such note appears, naming the
  observed range −3.0948 to 2.7104. The standardized line with its band and the slope table ("central difference") are
  shown as before.
- **Automated substitute:** kit `F1.man02.spline_narrative` (also: coefficients = native `lm()` in R, rel 1e-12),
  `F1.man03.default_grid_ends` (spline `lm` and ordinal `clm`), `B1.d10.standardized`, `B1.d10.slope`,
  `B1.d10.class_contrast`; source `tests/test_f140_interp.py`, `tests/test_f140_studio.py::test_b3_s3_*`.

**D10(3).**

- **Fixture:** `b1_big.csv` (20,001 rows).
- **Actions:** File > New project (Discard), import it; the same spline regression (dependent `y`, predictor `g`, `x`
  natural spline). Visualization Studio, result mode, select the result. Look at the "Analysis result" box. Open the panel
  list. Then select nothing / open another project and come back.
- **Expected:** a visible line in the "Analysis result" box: "Editable prediction grid not available for this result:
  the analysed rows are not stored with this fit (n above the storage limit): standardized predictions are not available
  [PRED-NO-ROWS]" (the reason and the ID, without opening any panel). The panel list has no **Prediction grid**; the
  stored plot panels are still listed and draw. Selecting the result starts no R activity (nothing is refitted). After
  another project is opened the line is gone; back in this project it shows again. Screenshot of the Studio with the line.
- **Automated substitute:** kit `F1.man03.no_rows_visible` (worker ledger: zero requests, zero prediction builds for the
  selection and the switches), `F1.man03.boundary_20000` (20,000 rows eligible, `PRED-BUDGET` before R),
  `B1.d10.no_rows_refused`; source `tests/test_f140_studio.py::test_b3_man_03_*` (also every other refusal ID at result
  level, including a result with no panel at all).

### §4.9 C23: the Results line (screenshot)

- **Fixture:** `b3_c23_3x4.csv` (**95 rows**, not 120: the table's total).
- **Actions:** File > New project (Discard), import it. Analysis Builder: **Chi-square / Fisher's exact test (r × c)**,
  row `r`, column `c`, Test "Pearson chi-square (no correction)". Run it.
- **Expected:**
  - The fifth table "Adjusted standardized residuals (Pearson)" follows the four existing tables (r1 / c1 about 2.64).
  - The Results / interpretation text contains the line: "Cell residuals: adjusted standardized Pearson residuals
    (O - E) / sqrt(E (1 - row / n) (1 - column / n)) per cell, not the ordinary Pearson residuals (O - E) / sqrt(E);
    largest in absolute value 2.644 (row r1, column c1; cell-wise, not adjusted for multiplicity)."
  - Cramér's V reads "Cramér's V = 0.27 (no universal small / medium / large label; judge its size in context)": no
    "small association".
  Screenshot of the Results text with the residual table.
- **Automated substitute:** kit `F1.man02.c23_results_line`, `B3.c23.*` (7: values vs fresh R and the closed form,
  tests, orientation, zero margin, typed record, historical record, replay); source `tests/test_f140_interp.py::
  test_f140_c23_results_text_names_the_largest_residual_through_the_real_page`.

### §4.10 D03(2): the historical beta.2 project

- **Fixture:** `beta2_multinomial_ill_scaled.sxp` copied from the kit's `fixtures\` folder (SHA-256 checked in §1).
- **Actions:** File > Open the copy (Discard if asked). Open **Automated Model Discovery**. Then select the row
  `cost + rate` and click **View candidate code** (answer the historical-view question if one appears). Then **Export
  audit trail…** into a new empty folder. Close the project **without saving**.
- **Expected:**
  - The multinomial search is shown with its **seven** rows **as recorded**. The row `cost + rate + z` keeps a
    log-likelihood of about −254.66, **below** its nested row `cost + rate` (about −254.51): the historical likelihood
    ordering is kept, nothing is "corrected".
  - **No refit on open:** opening shows no running analysis (status bar idle, no progress), and the values above are the
    recorded ones.
  - The candidate script contains `sx_disc_mn_rule <- 1L` and `fit-rules-4`: the row is reproduced under its original
    rule (multinomial fitting rule 1), not silently under rule 2.
  - The audit JSON written by the export has `"fit_rules_of_rows": 4` and `"historical_old_rules": true`.
  - After closing without saving, `Get-FileHash` of the copy is still `32987487…a35` (the record was not rewritten).
  Screenshot of the search table.
- **Automated substitute:** kit `B3.d03.history_search` (rows as recorded, nothing reused, audit flags),
  `B3.d03.history_candidate_replay` (the regenerated script in fresh R under rule 1 reproduces, under rule 2 fails),
  `B3.d03.history_validation_replay`, `F1.fixtures` (the shipped bytes); source `tests/test_b3_d03.py`.

### §4.7 RP1 (B3-MAN-04, B = 5) and RP2 (multinomial, B = 5): exported replay

**RP1.**

- **Fixture:** `b1_replay.csv` (16,000 rows).
- **Actions:**
  1. File > New project (Discard), import it. Automated Model Discovery: Gaussian (single-level) search, outcome `y`,
     candidate predictors **`x1` only**, main effects, at most 1 predictor (one candidate model, `main|x1`). Run it.
  2. Validation tab: untick every mode except **bootstrap**, B = **5**, **Run**. Wait for "complete".
  3. **Export** into the empty folder `D:\SX140_scratch\rp1\`; answer **Yes** to the data question.
  4. Open a command prompt (`cmd.exe`) in the new `validation_<id>_<time>` folder inside `rp1\` and run, one after the
     other, noting the clock time before and after each (or use the PowerShell lines below):

     ```
     "<portable folder>\StatExplore\R\bin\x64\Rscript.exe" validation_reproduce.R
     copy validation_check_results.csv direct_check_results.csv
     "<portable folder>\StatExplore\R\bin\x64\Rscript.exe" -e "source('validation_reproduce.R')"
     fc /b direct_check_results.csv validation_check_results.csv
     findstr /c:"\"FAIL\"" validation_check_results.csv
     ```

     PowerShell equivalent with timing:

     ```
     $rs = "<portable folder>\StatExplore\R\bin\x64\Rscript.exe"
     (Measure-Command { & $rs validation_reproduce.R | Out-Host }).TotalSeconds
     Copy-Item validation_check_results.csv direct_check_results.csv
     (Measure-Command { & $rs -e "source('validation_reproduce.R')" | Out-Host }).TotalSeconds
     fc.exe /b direct_check_results.csv validation_check_results.csv
     Select-String -Path validation_check_results.csv -Pattern '"FAIL"'
     ```
- **Expected:**
  - `rp1\` contains exactly the one new export folder: **no** sibling folder whose name ends in `.incomplete`.
  - Both runs finish in seconds (the developer measured about 6 s each for B = 5 on a 4-core machine). Write both times
    on the sheet.
  - `fc` reports no differences; `findstr` / `Select-String` finds no `"FAIL"`: zero FAIL in both runs.
  - In `validation_check_results.csv`, `bootstrap draws: coefficient` and the two checks that start with `fit budget:`
    are PASS (the beta.3 export failed `bootstrap draws: coefficient`).
  - `bootstrap_results.csv` has five rows; its `coefficient` column holds the canonical design name (`v002`) and the
    separate `coefficient_label` column holds `x1`.
- **Automated substitute:** kit `F1.man04.panel_replay_16k` (the same route through the real panel with B = 1, the
  owner's beta.3 setting, both replay methods), `F1.man04.draw_identity`, `F1.man04.tamper_draw_coefficient`,
  `B1.replay.direct_vs_source` / `.time_bound` / `.launcher_inert` (B1's 16,000-row bundle, also through the panel, both
  times measured); source `tests/test_f140_val.py::test_b3_man_04_gui_16k_gaussian_replay_direct_and_source[1]` and
  `[5]`, the consent Yes / No / Cancel test and the tamper list.

**RP2 (multinomial).**

- **Fixture:** `b2_val.csv` (300 rows).
- **Actions:** File > New project (Discard), import it; in the Dataset Explorer make `y` **nominal**. Automated Model
  Discovery: family multinomial, outcome `y`, predictors `x`, `g`, `z`; run the search. Validation tab: bootstrap,
  B = **5**, **Run**. **Export** with data into `D:\SX140_scratch\rp2\` and run in its folder
  `"<portable folder>\StatExplore\R\bin\x64\Rscript.exe" validation_reproduce.R`.
- **Expected:**
  - The console **ends** with "Bootstrap coefficient estimands: UNAVAILABLE
    [amd.validation.estimand.multinomial_coefficients] - not estimated and not reproduced." Copy the last lines of the
    console onto the sheet (beta.3 left the console ending unrecorded).
  - `validation_check_results.csv` lists that line as **NOT APPLICABLE** (not PASS) and has no FAIL.
  - `bootstrap_estimand_status.csv` says `unavailable`; there is no `bootstrap_coefficients.csv`.
- **Automated substitute:** kit `F1.man04.multinomial_not_applicable`, `B2.aud05.*`, `B3.val.multinomial_partial`;
  source `tests/test_f140_val.py::test_b3_man_04_multinomial_negative_control`.

### §4.11 B3-ISO-01: both code-window save routes after a project switch (adverse) and without one (positive)

This is not a race: the code window may stay open as long as needed while the long import runs. If the import ends
before you have opened the window, repeat from step 3.

- **Fixtures:** `b3_iso_a.csv`, `Big_Synthetic.csv`.
- **Actions and expected:**
  1. File > New project (Discard), import `b3_iso_a.csv`. Analysis Builder: **Welch t-test** of `y` by `g`. Run it. Save
     the project as `D:\SX140_scratch\A.sxp` (it is now clean).
  2. **Positive control, both routes (no switch).** View Code of the Welch result > **Save reproducibility bundle…**,
     choose a new empty folder, answer **Yes** to the data question. **Expected:** the folder contains `analysis.R` and
     `analysis_data.csv`. Then, in the same window, **Save as .R…** to a new file name. **Expected:** that `.R` file is
     written. Close the code window.
  3. File > Import `Big_Synthetic.csv` and accept the CSV options. While the status bar still shows the import running,
     click **View Code** of the Welch result. The code window opens.
  4. Leave the code window open and wait until the import has finished (the window title and the Dataset Explorer
     behind the code window change to the big file).
  5. **Adverse, route 1:** click **Save reproducibility bundle…**. **Expected:** an information box "**Nothing was saved:
     another project was opened while this code window was open** …"; no folder or file is written.
  6. **Adverse, route 2:** click **Save as .R…**. **Expected:** the same message; nothing is written. Screenshot of the
     message.
- **Automated substitute:** kit `B3.iso01.positive_saves`, `B3.iso01.switch_refused` (the switch also inside the folder
  dialog and inside the .R save dialog, through a real background import held at a barrier); source
  `tests/test_b3_iso.py::test_b3_iso_01_*`.

End of the session: reconnect the network.

## 5. Directive §4 mapping: Beta.3 disposition and the final requirement

| Manual item | Beta.3 disposition (predecessor) | Final candidate: physical in this plan | Automated on the final candidate (never a physical PASS) |
|---|---|---|---|
| §0 identity | PASS (beta.3 bytes) | **§0**: re-pinned on the final candidate (no beta label, `"candidate": null`) | kit `expected_build.json`, runner identity checks |
| §4.1 portable offline | numbers favorable; explicit offline attestation outstanding | **§4.1** with the written attestation | kit needs no network (socket monitor, not disconnected) |
| §4.2 TS1 / 4 / 6 | switch favorable; B code naming `b1_teach_b.csv` not supplied | **§4.2 TS1** (code names `b1_teach_b.csv`) | `B1.teach.*` |
| §4.2 TS4 | coding favorable; MAN-01 stale JN failed | **§4.2 TS4 retest** | `F1.man01.*`, `B2.aud06.*` |
| §4.3 ISO 1–4 | favorable owner confirmations | not repeated (no code change in these pages' isolation; see §7) | `B1.iso.*`, `B2.sys.*`, `B3.iso01.*`; `tests/test_b3_iso.py` |
| §4.4 TI 1–2 | favorable | not repeated (no change; §7) | `B1.teach.input_*`, `B1.finder.*` |
| §4.5 VAL 1–4 | favorable, partly owner-attested | not repeated (validation changes are covered by RP1 / RP2; §7) | `B1.val.*`, `B2.aud05.*`, `B3.val.*` |
| §4.6 D10(1) | prediction favorable; MAN-02 failed; endpoint warning to review | **§4.6 D10(1)** narrative + endpoint | `F1.man02.spline_narrative`, `F1.man03.default_grid_ends`, `B1.d10.*` |
| §4.6 D10(2) | favorable (class contrasts sum ~5e−7, 150 slopes) | not repeated (no change; the endpoint fix is covered for `clm` by the kit; §7) | `B1.d10.class_contrast`, `F1.man03.default_grid_ends` |
| §4.6 D10(3) | no grid; MAN-03 disclosure failed | **§4.6 D10(3)** visible refusal | `F1.man03.no_rows_visible`, `F1.man03.boundary_20000` |
| §4.7 RP1 | MAN-04 failed both ways; `.incomplete` and timing not verified | **§4.7 RP1** (B = 5, both methods, `.incomplete`, times) | `F1.man04.panel_replay_16k`, `.draw_identity`, `.tamper_draw_coefficient`, `B1.replay.*` |
| §4.7 RP2 | 210 PASS / 3 N/A / 0 FAIL at B = 1; console ending missing | **§4.7 RP2** at B = 5 with the console ending | `F1.man04.multinomial_not_applicable`, `B2.aud05.*` |
| §4.9 C23 | tables favorable; Results line and screenshot not supplied; 95 rows | **§4.9** Results line + screenshot | `F1.man02.c23_results_line`, `B3.c23.*` |
| §4.10 D03(1) | favorable (n 300, converged, logLik −255.922) | not repeated (no change; the RRR prose is covered by the kit; §7) | `B3.d03.ill_scaled_mle`, `F1.man02.ill_scaled_rrr` |
| §4.10 D03(2) | NOT MANUALLY VERIFIED (fixture not found then) | **§4.10** with the shipped project | `B3.d03.history_*`, `F1.fixtures` |
| §4.11 B3-ISO-01 | NOT MANUALLY VERIFIED (owner request) | **§4.11** both routes, adverse + positive | `B3.iso01.*` |
| Optional §4.5 PARTIAL replay, §4.8 import prompts | not attempted | not part of this session (§7) | `B3.val.mid_draw_replay`, `B2.aud04.*` |

## 6. Automated substitutes for repetitive parts (mapped; never counted as a physical PASS)

| Requirement (directive) | What the person still does | What the automation adds (kit in the frozen program unless marked "source") |
|---|---|---|
| MAN-01: ineligible models have no JN values / text / tables / payload; reverse order, repeated cycles, same-project sequences; fresh script = session; error / cancel controls | §4.2 TS4 (one forward sequence and the return to A) | `F1.man01.*` (one worker, reverse + repeats, session objects, fresh Rscript); source `tests/test_f140_iso.py` (A→B switch, same-project sequence with changed values and coding, R error and cancel mid-request, save / open / export, historical disclosure), `tests/test_f140_iso_gui.py` |
| MAN-02: additive spline, namespace functions, genuine interactions, factor labels, all families | §4.6 D10(1) narrative | `F1.man02.spline_narrative`; source `tests/test_f140_interp.py` (namespace / poly / log, transformed interactions, ':' levels across families, mixed / GEE, teaching table) |
| MAN-03: 20,001 refusal visible, 20,000 boundary, other refusal IDs, stale clearing, no refit (worker count), screenshot | §4.6 D10(3) with a screenshot | `F1.man03.no_rows_visible`, `.boundary_20000` (worker ledger); source `tests/test_f140_studio.py::test_b3_man_03_*` |
| §3 endpoint warning (spline and ordinal) | §4.6 D10(1) endpoint (spline) | `F1.man03.default_grid_ends` (spline + ordinal); source `test_b3_s3_*` (spin-box rounding) |
| MAN-04: 16k B = 1 and B = 5 both methods; B > 1, families, interactions, labels, partial, tamper, consent, `.incomplete`; multinomial N/A | §4.7 RP1 (B = 5) and RP2 (B = 5) | `F1.man04.*`, `B1.replay.*`; source `tests/test_f140_val.py` (25 tests incl. B = 1 and B = 5 through the real panel, families, partial, nine tampers, consent Yes / No / Cancel, historical beta.3 bundle) |
| §3 C23 Results line, Cramér's V wording, fixture rows | §4.9 with a screenshot | `F1.man02.c23_results_line`; source `test_f140_c23_*` |
| D03(2) historical project | §4.10 | `B3.d03.history_*` |
| B3-ISO-01 both save routes | §4.11 | `B3.iso01.*` |

## 7. Not repeated physically on the final candidate (owner decision required)

These §4 items had favorable owner evidence on **beta.3**, and the final corrections did not change their code paths
(other than as listed). This plan does **not** repeat them, to keep the session short as the owner asked. They are
therefore **NOT MANUALLY VERIFIED on the final candidate**: the beta.3 evidence is predecessor history and the
automated coverage is not a physical PASS. Whether this substitution is acceptable under the governing contract is an
**owner decision**; if it is not, run the corresponding steps of the beta.3 plan on the final candidate.

| Item | Why not repeated | Coverage on the final candidate |
|---|---|---|
| §4.3 ISO 1–4 | no change in those pages' isolation | `B1.iso.*`, `B2.sys.*`, `B3.iso01.*`; `tests/test_b3_iso.py` |
| §4.4 TI 1–2 | no change | `B1.teach.input_*`, `B1.finder.*` |
| §4.5 VAL 1–4 | the validation change (canonical identity) is exercised by §4.7 | `B1.val.*`, `B2.aud05.*`, `B3.val.*`, `F1.man04.*` |
| §4.6 D10(2) | no change except the default grid end (kit-covered for `clm`) | `B1.d10.class_contrast`, `F1.man03.default_grid_ends` |
| §4.10 D03(1) | no change except the RRR prose | `B3.d03.ill_scaled_mle`, `F1.man02.ill_scaled_rrr` |
| Optional §4.5 step 5 (PARTIAL replay), §4.8 (import prompts) | optional in beta.3 too | `B3.val.mid_draw_replay`, `B2.aud04.*` |

## 8. Deferred and not claimed (never reported as PASS)

| Item | Status |
|---|---|
| 44C: physical display scaling 100 / 125 / 150 % and the 1536 x 864 logical resolution | **DEFERRED — OWNER APPROVED** (to v1.8) |
| 44D: accessibility / screen reader | **DEFERRED — OWNER APPROVED** (to v1.8) |
| 44E: offline installer, upgrade | **DEFERRED — OWNER APPROVED** (to v1.8) |
| 44F: rollback and uninstall | **DEFERRED — OWNER APPROVED** (to v1.8) |
| Clean machine / VM qualification | **DEFERRED — OWNER APPROVED** (to v1.8) |
| Installed operation | not claimed. 45A-07: the stable distribution is Windows x64 **portable-only**; the installer is kept privately, unqualified and unpublished. |
| Physically disconnected operation | not tested on the final candidate (owner waiver 2026-12-11); a socket monitor of every qualification run showed zero application connections |
| Adaptive display precision | v1.5 scope, not part of v1.4.0 |
| A budget stop inside a bootstrap draw provoked from the screen | not possible by design (the Validation tab refuses budgets below the conservative bound); kit `B3.val.*` |

These deferrals do not waive any GUI defect seen during the steps above, nor ordinary portable usability, offline
behaviour, historical compatibility, privacy, numerical correctness or recovery. Report any such problem as FAIL.

## 9. Recording sheet

Return this table with the kit results ZIP, the ATA evidence and a folder of the screenshots named by step.

| Step | Result | Screenshot | Notes (values, times, console endings) |
|---|---|---|---|
| §0 identity (title, `_build.json` version 1.4.0 / candidate null / commit, SHA-256 of ZIPs and exe) | | | |
| §1 preflight complete; kit exit 0, 345 / 345 | | | |
| §4.1 offline launch, title, one-sample t (n, t, p) + written attestation | | title + result | |
| §4.2 TS1 B code names `b1_teach_b.csv` | | code window | |
| §4.2 TS4 part 1 (JN −5.382 / 4.316) | | | |
| §4.2 TS4 parts 2–3 (no JN in b2_iso_a / b2_iso_c) | | text under graph | |
| §4.2 TS4 part 4 (A's JN again) | | | |
| §4.6 D10(1) narrative (no interaction claim; basis not per unit) | | interpretation | |
| §4.6 D10(1) endpoint (no note by default; one note at 3.5) | | | |
| §4.6 D10(3) visible `[PRED-NO-ROWS]`, no refit, cleared on switch | | Studio | |
| §4.9 C23 Results line (2.644, r1 / c1) and Cramér's V wording | | Results + table | |
| §4.10 D03(2) seven rows, ordering, rule 1 code, audit JSON, no refit, SHA unchanged | | search table | |
| §4.7 RP1 B = 5: no `.incomplete`; direct s / source() s; `fc` identical; zero FAIL | | | |
| §4.7 RP2 B = 5: console ending; NOT APPLICABLE; zero FAIL | | | |
| §4.11 positive: bundle (`analysis.R` + `analysis_data.csv`) and `.R` written | | | |
| §4.11 adverse: both routes refused after the switch, nothing written | | message | |
| §7 owner decision on the items not repeated physically | | | |
