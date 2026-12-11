# StatExplore 1.4.0 final (fa919a9): automated substitutes for the physical manual session

Build commit `fa919a94bafc7aa37c3c7252acad6bf2034ccdd9`. Executable SHA-256 `0c9fb66ae2f1d695377a13b74d6cc5ec3af0a94d89cb2703ae55ee29f26f8299`.

Owner decision 2026-12-11: "accept mapped automated substitutes for repetitive physical tests, subject to
independent verification". The physical session of `docs/v1.4.0/manual_acceptance_v1.4.0.md` §4 was **not performed**.
This file maps each physical item (`MANUAL_ITEMS` entries with a section step in `docs/v1.4.0/make_registers.py`) to the
automated evidence on the same bytes. **Nothing in this file is a physical PASS.** The section 7 items (4.3, 4.4, 4.5,
4.6 D10(2), 4.10 D03(1), optional 4.5 / 4.8) are already owner-decided and are not repeated here.

Prepared read-only on 2026-12-11. I did not launch StatExplore.exe, R or pytest. Every statement about what a check
does comes from reading its source at the pinned worktree `E:\sx_f_bld5`. Every outcome is quoted from the files cited.

## Evidence sources and their limits

| Tag | Source | What it is | Limits that apply to every row below |
|---|---|---|---|
| KIT | `E:\sx_v140f_work\kitx5\StatExplore-1.4.0-Acceptance-Kit\results\acceptance_live_20261211_060445_725.log` (cited as `live:<line>`), results ZIP `StatExplore_v1.4.0_Acceptance_Results_20261211_060445_725.zip` (`results.json`, `logs/`, `artifacts/`), `Acceptance_Summary_20261211_060445_725.md` | Frozen kit SX-ACC-1.4.0-1, **345/345 PASS**, run inside the frozen `StatExplore.exe` (environment.json: `"frozen": true`, build `1.4.0 (commit fa919a94bafc)`, exe SHA as above, portable Rscript R 4.6.2). | The GUI checks use real `MainWindow` widgets, but Qt runs **offscreen**: `QT_QPA_PLATFORM=offscreen` is set when no platform is given (`cases_b1.py:260-264`, `cases_a7.py:272-276`). "Visible" means `QWidget.isVisible()`, not pixels a person saw. Modal message boxes, file dialogs and the code dialog's `exec` are **patched or scripted** (`cases_b1.py:_Gui`, 278-297). Several checks call application functions directly (`run_analysis`, `teaching.run`, `ValidationRunner`, `Project.open`) and do not go through any GUI. Each row says which kind it is. |
| Q1, Q2 | `E:\fq\FQ\Q1\Session\`, `E:\fq\FQ\Q2\Session\` (`session.json`, stage folders) | Independent sessions on the same bytes (`prepared_identity.runtime` exe `0c9fb66a…`, `_build.json` `63ed5e60…`, candidate fa919a9). `frozen_acceptance`: PASS 345/345 in both Q1 and Q2. | `manual_not_executed: ["PHYSICAL"]`, `acceptance: "NOT_EVALUATED"`. |
| SUITE | `Q1/Session/suite_g1..g8/junit.xml`, `Q2/Session/suite_g1,g2,g4,g5,g6,g8/junit.xml` | The full pytest suite of the **source** tree at fa919a9, run with the bundled R. All 170 node results I cite from these files are PASS. | These tests run from **source**, not inside the frozen exe. Every cited GUI test sets `QT_QPA_PLATFORM=offscreen` (`test_f140_iso_gui.py:12`, `test_f140_studio.py:22`, `test_b3_iso.py:16`, `test_f140_interp.py:26`, `test_f140_val.py:36`, `test_b3_d03.py:25`). Q2 has **no suite_g3 and no suite_g7**, so `test_f140_iso_gui` (g3) and all of `test_f140_val` (g7) have **Q1 evidence only**. (Q1 g7's single FAIL is `test_f140_docs::test_f140_docs_readme_and_notes_state_the_private_candidate_honestly`. It is unrelated to these items.) |
| NETMON | `E:\fq\netmon\kit5.csv` (the kit run, 06:04:45 to 06:15:17), `Q1/Q2 Session/network_monitor_snapshot.csv`, monitor script `E:\sx_v140f_work\offline\netmon.ps1` | Samples TCP connections and UDP endpoints owned by StatExplore / Rscript / R / Rterm / ATA_Controller **once per second**. | It **monitors** the network. It does **not** disconnect it. Q1 and Q2 record `offline_verification: NETWORK_MONITORED_NOT_DISCONNECTED`, `attested_disconnected: false`. |

**Screenshot finding (affects every item that asks for a screenshot).** The only automated "screenshot" is
`artifacts/F1/screens/F1_man03_20001_refusal.png` (KIT ZIP). I opened it. Every glyph is drawn as an empty box,
because offscreen Qt in the frozen kit has no fonts. It shows the window layout only and **no readable text**, so it
cannot stand in for any screenshot the plan asks for.

## Per-item mapping

### 0 identity (plan §0)

- **What the physical step required:** At the real display, see the title `StatExplore 1.4.0` and the status bar
  `R ready: R version 4.6.2`. Check `_build.json` (version 1.4.0, candidate null, clean true, commit). Check that the exe
  SHA-256 equals the kit's `expected_build.json`. Check that the portable ZIP and kit ZIP SHA-256 equal the private
  `SHA256SUMS.txt`.
- **Automated substitutes and outcome on fa919a9:**
  - **Exe SHA.** KIT `Acceptance_Summary_20261211_060445_725.md` and `environment.json` give
    `executable_sha256 0c9fb66a…8299`, which equals the kit's `expected_build.json` `exe_sha256`. Q1 and Q2
    `session.json` `prepared_identity.runtime` give the same value.
  - **Build and R version.** The KIT summary reads "Build: 1.4.0 (commit fa919a94bafc) - frozen: True - R: R version 4.6.2".
  - **`_build.json`.** I read the file the kit ran,
    `E:\sx_v140f_work\portable5\StatExplore\_internal\statexplore\_build.json`. It contains `"version": "1.4.0"`,
    `"candidate": null`, `"clean": true` and `"commit": "fa919a94…"`. Its SHA-256 is `63ed5e60…ec0`, equal to Q1 and Q2
    `prepared_identity`.
  - **ZIP hashes as observed.** Q1 and Q2 `session.json` `observed`/`matched` give `StatExplore-1.4.0-portable.zip` =
    `1d997e3e…3766` and `StatExplore-1.4.0-Acceptance-Kit.zip` = `6d118e1a…baad`.
- **Not covered:**
  - **Title and status bar.** Neither is observed on screen. No check executed on fa919a9 asserts them. The only title
    assertion, `tests/test_acceptance_workflow.py:47`, is not in any Q1/Q2 junit (real-data test, excluded). Code reading
    only: `gui/main_window.py:116/409`, `__init__.py:2` `__version__ = "1.4.0"`.
  - **ZIP hashes vs the private `SHA256SUMS.txt`.** I did not compare them; that file is not among the inputs I was given.
    **Discrepancy to reconcile:** `E:\sx_f_bld5\docs\v1.4.0\final_evidence\SHA256SUMS.txt` lists portable `6414e701…`
    and kit `0496e66c…`. Neither equals the hashes Q1 and Q2 observed. It is probably stale from an earlier build, but the
    integrator must confirm.
- **Verdict: SUBSTITUTED-PARTIAL.** Residue: the on-screen title and status bar, and the ZIP-hash comparison against the
  private SHA256SUMS.

### 4.1 portable offline (plan §4.1)

- **What the physical step required:**
  1. Physically disconnect the network.
  2. Double-click the portable exe.
  3. See the title and status bar.
  4. Read `_build.json`.
  5. Run a one-sample t-test of `y` on `StatExplore_Test55L_LegacyUnderflow.csv` and get n = 6000, t = 21.170,
     p = 5.43e-96.
  6. Write the offline attestation and take a screenshot.
- **Automated substitutes and outcome on fa919a9:**
  - **No network use during the kit run.** NETMON `kit5.csv` covers the frozen kit run 06:04:45 to 06:15:17: 507 samples
    and **zero TCP or UDP rows** for the monitored processes.
  - **No network use during Q1 and Q2.** Q1 `network_monitor_snapshot.csv` has 2,906 samples, 06:23 to 07:27. Q2 has
    2,407 samples, 07:29 to 08:22. Neither has a single connection or endpoint row.
  - **Self-test from a relocated portable.** Q2 `portable_relocated` (full `--selftest` from a relocated portable whose
    path has spaces): PASS_WITHIN_SCOPE, exit 0, "engine: R version 4.6.2".
  - **`_build.json`.** Covered as in item 0.
  - **The Test55L fixture.** The kit uses it only for AMD log-tail checks (`55.L.*`, live:78-99). Those are not the
    one-sample t-test.
- **Not covered:**
  - **The physical disconnection and the written attestation.** No automated evidence can give these. The monitor is
    `NOT_DISCONNECTED`, it samples once per second, and plan §8 explicitly says "Independent network monitoring: not
    claimed (owner offline attestation only)".
  - **The one-sample t-test result on Test55L `y`.** n = 6000, t = 21.170 and p = 5.43e-96 are asserted by **no** kit
    check and **no** executed pytest node on fa919a9. I searched `tests/` for 21.17 and 5.43e: none.
  - **A normal double-click GUI start.** Not exercised, and neither are the title and status bar seen on a real display.
  - **The screenshot.** None.
- **Verdict: NOT SUBSTITUTED.** The item's open point was the offline attestation, and nothing covers it. The monitor
  data above is supporting evidence of no network use, not a disconnection.

### 4.2 TS1 (plan §4.2 TS1)

- **What the physical step required:** Import `b1_teach_a.csv`. In the Teaching Studio choose `y ~ x1 + x2 + c + h + x1:x2`
  and Draw. Then File > New project and import `b1_teach_b.csv`, choose the same model, Draw, View Code. Expected: A's
  output gone after the switch, View Code and Save graph disabled, B's curve about +100, and the code naming
  `b1_teach_b.csv` and never `b1_teach_a.csv`. Screenshot of the code window.
- **Automated substitutes and outcome on fa919a9:**
  - **KIT `B1.teach.switch_clears` PASS (live:294).** On a real `MainWindow` (offscreen), `state.set_project(A->B)`
    clears the graph, report, code and save state. View Code and Save graph do nothing even when the buttons are forced
    enabled. Evidence text: "A different project is open: the previous graph, report and code were cleared…".
  - **KIT `B1.teach.b_draw_exact` PASS (live:297).** Draw is a real `QTest.mouseClick` and View Code is a real click
    (`cases_b1.py:406-418, 527-549`). B's script names `"b1_teach_b.csv"` and not `"b1_teach_a.csv"`. The independent
    OLS intercept difference is exactly 100.0 and the PNG differs from A's.
  - **KIT `B1.teach.same_project` PASS.** The positive control.
- **Not covered:**
  - **A different model.** The kit draws `y ~ x1 + x2 + x1:x2`, injected through the `show_in_teaching` signal. It does
    not draw the plan's `x1, x2, c, h, x1:x2` chosen in the editor.
  - **The switch route.** It is `set_project`, not File > New project (Discard) + import.
  - **The code window.** It is never displayed: `CodeDialog.exec` is replaced by a recorder (`cases_b1.py:296`), so only
    the script text is checked.
  - **Offscreen only.** No screenshot and no human view.
- **Verdict: SUBSTITUTED-PARTIAL.**

### 4.2 TS4 (plan §4.2 TS4, B3-MAN-01 retest)

- **What the physical step required:** In one program session:
  1. `b1_teach_a` Gaussian, JN -5.382 to 4.316 shown.
  2. `b2_iso_a` binary: no JN content anywhere, y-axis names `resp` with Yes/No, and View Code has no "Johnson".
  3. `b2_iso_c`: y-axis `hi`/`lo`, no JN, and View Code names `b2_iso_c.csv` with no Yes/No.
  4. `b1_teach_a` again shows the same JN.

  Screenshots.
- **Automated substitutes and outcome on fa919a9:**
  - **KIT `F1.man01.jn_owner` PASS (live:373).**
    - It runs the sequence A, iso_a, iso_c, A, iso_c, iso_a in **one** R worker.
    - A's JN table, payload and interpretation equal an independent NumPy/SciPy JN to rel 1e-9. Evidence: "oracle bounds
      -5.38168 / 4.31611; The slope is significant when the moderator is between -5.382 and 4.316 (observed range -3.465
      to 7.698)".
    - The binary draws have no JN value, table, sentence, typed payload or JN code.
    - **Non-GUI:** `teaching.run(ses, …)` directly (`cases_f1.py:336-338`).
  - **KIT `F1.man01.env_clean` PASS (live:374).**
  - **KIT `F1.man01.fresh_equal` PASS (live:375).** The fresh Rscript output equals the session; JN only for A.
  - **KIT `B2.aud06.*` PASS (live:331-333).** Event coding through a real Teaching Studio Draw. The C switch gives the
    default coding.
  - **SUITE `tests.test_f140_iso_gui::test_b3_man_01_real_gui_teaching_gaussian_then_binary` PASS (Q1 suite_g3 only).**
    - Real `MainWindow` and real Teaching Studio widgets (outcome combo, predictor and interaction checkboxes, X and Lines
      combos), with real Draw clicks, offscreen.
    - It uses exactly the plan's model `x1, x2, c, h, x1:x2`.
    - It runs A -> iso_a -> iso_c twice in one window and one worker. A's text matches the oracle sentence each cycle
      (part 4). No JN sentence, "Johnson" or JN code for B or C.
  - **SUITE `tests.test_f140_iso::test_b3_man_01_*` (11 nodes) PASS in Q1 and Q2 suite_g2.** These cover switch, reverse
    order, cycles, cancel or R error mid-request, and save / open / export.
- **Not covered:**
  - **Axis titles.** The y-axis naming `resp` with Yes/No (part 2) and `hi`/`lo` (part 3) is image content and is not
    checked anywhere.
  - **C's View Code text.** No check that it names `b2_iso_c.csv` and contains no Yes/No. Only the absence of JN code is
    checked.
  - **Route differences.** Switches use `set_project`, not File > New + import. The "set outcome back to — choose —"
    step is not reproduced as written.
  - **Not on the frozen bytes.** The GUI route exists only as a source test, Q1 only.
  - **Offscreen only.** No screenshots.
- **Verdict: SUBSTITUTED-PARTIAL.**

### 4.6 D10(1) (plan §4.6 D10(1), narrative + endpoint)

- **What the physical step required:**
  - **Narrative:** an Analysis Builder linear regression `y ~ g + ns(x, 2)` on `b1_d10.csv`. The text has no interaction
    claim. The basis coefficients read as "not an effect per unit". The values are ns1 3.026 (1.739 to 4.313) and
    g=b 0.469 (0.216 to 0.721). Screenshot.
  - **Endpoint:** a standardized prediction grid in the Visualization Studio. Default ends -3.0948 / 2.7104 with no
    note; with an end of 3.5, exactly one note naming the observed range. The line, band and slope table shown.
- **Automated substitutes and outcome on fa919a9:**
  - **KIT `F1.man02.spline_narrative` PASS (live:376).**
    - No "The model contains interactions" sentence. The exception sentence is present, and both basis segments say "not
      an effect per unit of the predictor".
    - Coefficients equal a native `lm()` to rel 1e-12.
    - Evidence text: "g=b: 0.469 (95% CI 0.216 to 0.721; positive, the interval excludes 0) … splines::ns(x, df = 2)1:
      3.026 (95% CI 1.739 to 4.313; a …".
    - **Non-GUI:** `run_analysis` directly (`cases_f1.py:407-450`).
  - **KIT `F1.man03.default_grid_ends` PASS (live:383).**
    - A real `MainWindow` Visualization Studio, offscreen, with real `gen_btn.click()` and `grid_to.setValue(3.5)`.
    - Spline `lm` and ordinal `clm`: first and last grid values exactly -3.0948 / 2.7104, and no "outside the observed
      range" note.
    - At 3.5: one note naming "-3.0948 to 2.7104".
  - **KIT `B1.d10.standardized`, `B1.d10.slope` PASS (live:306-307).** Values equal an independent refit and numDeriv.
  - **SUITE `test_f140_interp::test_b3_man_02_additive_spline_with_categorical_covariate_b1_d10` PASS (Q1 and Q2
    suite_g1).** It also checks the report has no interaction claim.
  - **SUITE `test_f140_studio::test_b3_s3_default_grid_spans_exactly_the_observed_range_spline_and_ordinal` and
    `…spinbox_rounding…` PASS (Q1 and Q2 suite_g6).**
- **Not covered:**
  - **The fit route.** The model is fitted by direct call, not through the Analysis Builder form.
  - **How the note is checked.** The kit reads the drawn payload's `notes`, not what is rendered on screen.
  - **Visual judgement.** Nobody judged the standardized line, band and slope table; only their numbers are checked.
  - **Offscreen only.** No screenshot of the interpretation.
- **Verdict: SUBSTITUTED-PARTIAL.**

### 4.6 D10(3) (plan §4.6 D10(3), B3-MAN-03 visible refusal)

- **What the physical step required:** On `b1_big.csv` (20,001 rows), fit the spline regression. In the Studio's result
  mode, a visible line at result level ending `[PRED-NO-ROWS]`. No Prediction grid panel, and the stored panels still
  draw. No R activity on selection. The line clears on another project and comes back on return. Screenshot.
- **Automated substitutes and outcome on fa919a9:**
  - **KIT `F1.man03.no_rows_visible` PASS (live:381).**
    - A real `MainWindow` Studio, offscreen.
    - The `pred_note` label `isVisible()` with "not available", "storage limit" and `[PRED-NO-ROWS]`. No grid panel,
      other panels kept.
    - Cleared on an eligible selection and on a project switch, and shown again on return.
    - Worker ledger: **0 requests and 0 prediction builds** (`cases_f1.py:476-505, 546-595`).
    - Evidence text: "Editable prediction grid not available for this result: the analysed rows are not stored with this
      fit (n above the storage limit): the stored basis cannot be checked against the fit's design [PRED-NO-ROWS]".
  - **KIT `F1.man03.boundary_20000` PASS (live:382).**
  - **KIT `B1.d10.no_rows_refused` PASS (live:309).** Non-GUI.
  - **SUITE `test_f140_studio::test_b3_man_03_exact_20001_row_refusal_is_visible_with_id_and_no_refit`,
    `…boundary_20000…`, `…contract_refusals_are_visible_including_without_any_panel` PASS (Q1 and Q2 suite_g6).** These
    use a shown top-level StudioPage, offscreen. They include "the stored plot still draws" with no fit and no prediction
    build (`test_f140_studio.py:205-211`).
- **Not covered:**
  - **No usable screenshot.** The kit's `F1_man03_20001_refusal.png` exists but renders no readable text (see the
    screenshot finding above).
  - **"Visible" is offscreen.** It means `isVisible()`, not seen on a real display.
  - **The fit and switch route.** The fit is a direct call and the switch is `set_project`, not File > New / import /
    Analysis Builder.
  - **Wording differs from the plan.** The shown reason ends "…: the stored basis cannot be checked against the fit's
    design [PRED-NO-ROWS]". The plan expects "…: standardized predictions are not available [PRED-NO-ROWS]". The kit
    asserts only "not available" + "storage limit" + the ID. A physical tester comparing against the plan text would
    have recorded a mismatch, so the plan or the expectation needs a disposition. This is not shown to be a defect.
- **Verdict: SUBSTITUTED-PARTIAL.**

### 4.7 RP1 (plan §4.7 RP1, B3-MAN-04, B = 5)

- **What the physical step required:**
  1. On `b1_replay.csv` (16,000 rows), run an AMD Gaussian search `main|x1` in the GUI.
  2. In the Validation tab, bootstrap B = **5**, Run.
  3. Export with data.
  4. In cmd, run Rscript directly and via `source()`, timing each by clock, then `fc /b` and `findstr "FAIL"`.

  Expected: no `.incomplete`, zero FAIL both ways, identical check files, `bootstrap draws: coefficient` and both
  `fit budget:` checks PASS, and five rows in `bootstrap_results.csv` with `coefficient` v002 and label x1.
- **Automated substitutes and outcome on fa919a9:**
  - **KIT `F1.man04.panel_replay_16k` PASS (live:384).** **B = 1.**
    - The real Validation panel in the frozen app, offscreen: Run clicked, Export button, consent Yes.
    - Direct and `source()` both exit 0 with zero FAIL and byte-identical check files.
    - Both `fit budget:` checks and `bootstrap draws: coefficient` PASS. Data included.
    - No `.incomplete`: the ZIP holds only `artifacts/F1/val_export_16k/validation_54cbd8d37212_20261211-061501/`.
    - Times: direct 2.85 s, source 2.88 s (`results.json` evidence; `logs/F1_replay_16k_direct.txt` "exit 0, 2.85 s").
  - **KIT `F1.man04.draw_identity` PASS (live:385).** `[("v002","x1")]`.
  - **KIT `F1.man04.tamper_draw_coefficient` PASS (live:386).**
  - **KIT `B1.replay.*` PASS (live:310-314).** Direct 2.759 s, source 2.868 s.
  - **SUITE `test_f140_val::test_b3_man_04_gui_16k_gaussian_replay_direct_and_source[5]` PASS (Q1 suite_g7 only,
    17.75 s).**
    - **B = 5** through the real Validation panel (Run click, Export button, consent Yes), offscreen, source.
    - Status complete, n 16,000, first draw `v002`/`x1`.
    - Direct and source both green with equal check tables. `fit budget:` (2 or more) and `bootstrap draws:
      coefficient` PASS. Direct time ≤ 3 × source + 10 s.
  - **SUITE `…[1]` PASS.**
  - **SUITE `…gui_route_record_unchanged_labels_shown_and_consent[yes|no|cancel]` PASS (Q1 g7).** Its docstring says
    "never a '.incomplete'", on its 300-row data.
- **Not covered:**
  - **B = 5 on the frozen bytes.** Never run; the kit is B = 1.
  - **The B = 5 test leaves gaps.** It does not assert that no `.incomplete` folder exists. It does not assert five rows
    in `bootstrap_results.csv`; only the first row's identity is checked. It records no per-run wall times.
  - **The search route.** The search is created programmatically, not through the AMD GUI.
  - **Manual commands.** No human clock timing, and no `cmd.exe` `fc` / `findstr`; programmatic equivalents only.
  - **Q1 only.** The B = 5 evidence is Q1 alone, from source, offscreen.
- **Verdict: SUBSTITUTED-PARTIAL.**

### 4.7 RP2 (plan §4.7 RP2, multinomial, B = 5)

- **What the physical step required:** On `b2_val.csv`, make `y` nominal in the Dataset Explorer. Run an AMD multinomial
  search on x, g, z. Validation bootstrap B = 5, Export with data, run `Rscript validation_reproduce.R`. Expected: the
  console "ends with" the UNAVAILABLE line (copy it to the sheet). The check file shows that line as NOT APPLICABLE with
  no FAIL. `bootstrap_estimand_status.csv` reads `unavailable`. No `bootstrap_coefficients.csv`.
- **Automated substitutes and outcome on fa919a9:**
  - **KIT `B2.aud05.record_status`, `.manifest_status`, `.replay_status`, `.status_tamper_fails`, `.binary_contrast`
    PASS (live:336-340).**
    - Exactly `b2_val`, multinomial `y` on x, g, z, holdout + bootstrap, **B = 5**, real R, fresh Rscript replay.
    - **Non-GUI:** `create_run`/`execute`, `ValidationRunner`, `V.export` (`cases_b2.py:1480-1560`).
    - Replay artifacts (ZIP `artifacts/B2/aud05_replay/multinomial/`): `validation_check_results.csv` line 200 has
      `"bootstrap coefficient estimands: UNAVAILABLE [amd.validation.estimand.multinomial_coefficients]","NOT
      APPLICABLE"`, with 0 FAIL rows. `bootstrap_estimand_status.csv` reads
      `unavailable,…,5,0,0`. There is no `bootstrap_coefficients.csv`. `bootstrap_results.csv` has 5 draws.
    - Console (`logs/B2_aud05_multinomial.txt`): line 18 is "Bootstrap coefficient estimands: UNAVAILABLE
      [amd.validation.estimand.multinomial_coefficients] - not estimated and not reproduced.", line 19 is "All 212 checks
      passed (3 not applicable).", line 20 is "The complete validation was reproduced."
  - **KIT `F1.man04.multinomial_not_applicable` PASS (live:379).** B = 2, non-GUI.
  - **KIT `B3.val.multinomial_partial` PASS (live:367).**
  - **SUITE `test_f140_val::test_b3_man_04_multinomial_negative_control` PASS (Q1 g7; B = 2, own data).**
- **Not covered:**
  - **The GUI route.** Dataset Explorer recoding, the AMD GUI search, the Validation tab Run and the Export button are not
    exercised for the multinomial case.
  - **The console reading.** No human reads or copies the console.
  - **Observation on the plan.** The console does **not literally end** with the UNAVAILABLE line: two summary lines
    follow it. The plan's "ends with" wording should be dispositioned.
- **Verdict: SUBSTITUTED-PARTIAL.**

### 4.9 C23 (plan §4.9, Results line + screenshot)

- **What the physical step required:** On `b3_c23_3x4.csv` (95 rows), run an Analysis Builder r x c Pearson chi-square.
  Expected: the fifth table "Adjusted standardized residuals (Pearson)" with r1/c1 at about 2.64, the Results line naming
  2.644 (r1, c1), and Cramér's V wording with no "small association". Screenshot.
- **Automated substitutes and outcome on fa919a9:**
  - **KIT `F1.man02.c23_results_line` PASS (live:378).** Non-GUI. Evidence text: "Cramér's V = 0.27 (no universal small
    / medium / large label; judge its size in context). Cell residuals: adjusted standardized Pearson residuals (O - E) /
    sqrt(E (1 - row / n) (1 - column / n)) per cell, not the ordinary Pearson residuals (O - E) / sqrt(E); largest in
    absolute value 2.644 (row r1, c…".
  - **KIT `B3.c23.stdres_rxc`, `.stdres_2x2_tests`, `.orientation`, `.zero_margin`, `.typed`, `.historical_not_recorded`,
    `.replay` PASS (live:349-355).** The table is appended after the four existing tables, and r1/c1 = 2.6437 equals
    fresh R `chisq.test()$stdres`.
  - **SUITE `test_f140_interp::test_f140_c23_results_text_names_the_largest_residual_through_the_real_page` PASS (Q1
    and Q2 suite_g1).** A real `AnalysisBuilderPage`: tree item, role combos and `run_btn.click()` with real R. The page
    text and the report Results section carry the 2.644 (r1, c1) line, with no "small association".
  - **SUITE `…test_f140_c23_fixture_row_counts_for_the_manual` PASS.** 95 rows.
- **Not covered:**
  - **Screenshot and visual check.** No human-readable screenshot, and no view of the Results text and residual table on
    a real display. The pytest page is a standalone page, not the full `MainWindow`, and runs offscreen.
  - **The import route.** The kit imports directly, not through File > Import.
- **Verdict: SUBSTITUTED-PARTIAL.** The residue is the visual and screenshot part only.

### 4.10 D03(2) (plan §4.10, historical beta.2 project)

- **What the physical step required:**
  - File > Open `beta2_multinomial_ill_scaled.sxp`. In Automated Model Discovery, the seven rows shown as recorded:
    `cost+rate+z` about -254.66, below `cost+rate` about -254.51. No refit on open, status bar idle.
  - View candidate code (answer the historical question): the script has `sx_disc_mn_rule <- 1L` and `fit-rules-4`.
  - Export audit trail…: the JSON has `fit_rules_of_rows 4` and `historical_old_rules true`.
  - Close without saving; the file SHA is unchanged. Screenshot.
- **Automated substitutes and outcome on fa919a9:**
  - **KIT env preflight (live:12).** "manual-step fixture beta2_multinomial_ill_scaled.sxp: PASS … 32987487…a35".
  - **KIT `F1.fixtures` PASS (live:372).**
  - **KIT `B3.d03.history_search` PASS (live:361).**
    - Multinomial, fit rules 4, 7 rows. The compatibility text names fit rules 4 and the multinomial fitting rule.
    - A new search reuses no row.
    - `audit_record` gives `(fit_rules_of_rows, historical_old_rules) == (4, True)`.
    - Log-likelihood of `cost+rate+z` is below `cost+rate`, and the rows are unchanged (`cases_b3.py:791-814`).
    - **Non-GUI:** `Project.open` directly.
  - **KIT `B3.d03.history_candidate_replay` PASS (live:362).** The regenerated script contains `sx_disc_mn_rule <- 1L`
    and `fit-rules-4` and reproduces the row in fresh R. The rule-2 control fails with "logLik differs from the app".
  - **KIT `B3.d03.history_validation_replay` PASS (live:363).**
  - **SUITE `test_b3_d03::test_b2_stat_d03_historical_*` (3 nodes) PASS (Q1 and Q2 suite_g2).** Non-GUI.
- **Not covered:**
  - **The GUI route.** No GUI File > Open and no display of the seven rows in the AMD page. The View candidate code button
    and the historical-view question are not exercised.
  - **The exported file.** Export audit trail… writing an actual JSON file is not exercised; the record is built in
    memory.
  - **No refit on open.** Not observed: no status bar or worker ledger on open. `Project.open` has no worker, but this is
    not asserted.
  - **File SHA after closing without saving.** **Not checked.**
  - **Screenshot.** None.
- **Verdict: SUBSTITUTED-PARTIAL.** The residue is material: the GUI route, the audit file export and the unchanged-SHA
  check.

### 4.11 B3-ISO-01 (plan §4.11, both code-window save routes)

- **What the physical step required:**
  - **Positive:** a Welch result saved as `A.sxp`. View Code: Save reproducibility bundle with data writes `analysis.R`
    and `analysis_data.csv`, and Save as .R writes the file.
  - **Adverse:** start a long import of `Big_Synthetic.csv` and open View Code during it, leaving the window open until
    the import finishes. Then Save bundle and Save as .R each show "Nothing was saved: another project was opened…" and
    write nothing. Screenshot of the message.
- **Automated substitutes and outcome on fa919a9:**
  - **KIT `B3.iso01.positive_saves` PASS (live:369).**
    - A real `MainWindow`, offscreen, with the code window's real modal `exec` driven by a script.
    - Bundle files: `README.txt`, `analysis.R`, `analysis_data.csv`, `analysis_manifest.json`, `bundle_inventory.json`.
      Save .R writes `analysis.R`. The artifacts are in the ZIP: `artifacts/B3/iso01_pos_bundle/…`,
      `artifacts/B3/iso01_pos_save_r/analysis.R`.
  - **KIT `B3.iso01.switch_refused` PASS (live:370).**
    - A real background import, held at a barrier, replaces A while A's code window is open, inside its folder dialog,
      or inside its .R save dialog.
    - Nothing is written, and the note says "Nothing was saved: another project was opened" (`cases_b3.py:1139-1172`).
  - **SUITE `test_b3_iso::test_b3_iso_01_code_window_saves_nothing_after_project_switch[bundle_switch_while_window_open
    | bundle_switch_inside_folder_dialog | save_r_switch_inside_file_dialog]` PASS (Q1 and Q2 suite_g4).**
  - **SUITE `test_b3_iso::test_beta3_aud_07_code_window_guards_before_dialog_and_after_question[save_r_switch_while_window_open]`
    PASS (Q1 and Q2 g4).** This is exactly plan step 6: the switch happens while the window is open, then Save as .R shows
    the note **without opening the file dialog**, and nothing is written.
- **Not covered:**
  - **The import that causes the switch.** The real 3,000,000-row import is replaced by an 80-row import held at a
    barrier. This is deterministic, not timing-based, and the mechanism is the same.
  - **The Welch fit (kit only).** In the kit it is fitted by direct call and the project is saved by `_save_to`; the
    pytest uses the Analysis Builder.
  - **Screenshot and display.** The message box text is captured, not displayed. Offscreen only, no screenshot.
- **Verdict: SUBSTITUTED-PARTIAL.** The residue is the human-visible message and the screenshot.

## Totals

| Verdict | Count | Items |
|---|---:|---|
| SUBSTITUTED | 0 | none. Every physical step includes a real-display view or a screenshot, which no offscreen automation provides. |
| SUBSTITUTED-PARTIAL | 10 | 0 identity, 4.2 TS1, 4.2 TS4, 4.6 D10(1), 4.6 D10(3), 4.7 RP1, 4.7 RP2, 4.9 C23, 4.10 D03(2), 4.11 B3-ISO-01 |
| NOT SUBSTITUTED | 1 | 4.1 portable offline (physical disconnection + written attestation; one-sample t numbers not automated) |

Observations for the owner or integrator. None of these is shown to be a product defect.

1. `docs/v1.4.0/final_evidence/SHA256SUMS.txt` (portable `6414e701…`, kit `0496e66c…`) does not match the ZIPs Q1 and
   Q2 observed (`1d997e3e…`, `6d118e1a…`).
2. The D10(3) refusal reason text differs from the plan's expected sentence.
3. The RP2 console has two summary lines after the UNAVAILABLE line.
4. The kit's only screenshot has no readable text: offscreen Qt without fonts.

## MANUAL_SESSION summary line

Not performed physically; owner decision 2026-12-11 (mapped automated substitutes, approved): 0 SUBSTITUTED, 10
SUBSTITUTED-PARTIAL, 1 NOT SUBSTITUTED, per MANUAL_SUBSTITUTES_fa919a9.md.

- **Evidence:** the frozen kit SX-ACC-1.4.0-1, 345/345 PASS on exe 0c9fb66a (fa919a9), repeated 345/345 in Q1 and Q2,
  plus the Q1/Q2 source suites at fa919a9 (the cited nodes all PASS). All GUI evidence is offscreen Qt with real widgets
  and patched or scripted dialogs. No evidence is a physical PASS.
- **PARTIAL residue:** human real-display viewing and screenshots on every item; the one kit screenshot renders no
  readable text. Several routes are exercised by direct calls rather than the GUI: the D03(2) GUI open, code view and
  audit-file export, the unchanged-SHA check, the RP2 GUI route, the TS1 exact model, and the TS4 axis labels and C code
  text. RP1 at B = 5 is source-only (Q1), without `.incomplete`, row-count or time assertions. The title and status bar
  are not executed.
- **NOT:** 4.1. Network monitored (zero connections), never disconnected. No written attestation. The 55L one-sample
  t-test is not automated.

## Reconciliation (integrator, 2026-12-11)

- The SHA256SUMS discrepancy (observation 1 and §0) concerned the copy in the build commit's tree (`E:\sx_f_bld5`), which still listed the first build's hashes. The records commit 124e407 replaced it; `docs/v1.4.0/final_evidence/SHA256SUMS.txt` lists portable `1d997e3e…` and kit `6d118e1a…`, the hashes Q1 and Q2 observed.
- §4.1 after this mapping: physical disconnection waived by the owner (socket monitor accepted); the exact exe was started on the real display (title `StatExplore 1.4.0`, status `R ready: R version 4.6.2`); the Test55L one-sample t-test was computed with the application's analysis code and the bundled R (n 6000, t 21.170, p 5.43e-96), not by clicks in the window.
- The §4 physical session is closed by the owner's decision of 2026-12-11: an automated run of the exact frozen kit on the real Windows display with window screenshots, recorded as automated evidence, not a person's session.
