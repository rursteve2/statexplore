# StatExplore v1.4.0 Beta.2 — internal audit of the corrective change (c311f9b..ee01adb)

**Auditor:** independent internal audit (fresh context). The auditor did not write this code.
**Subject:** integration head `ee01adb`, pinned read-only checkout `E:\sx_b2_aud`.
**Predecessor:** Beta.1 build `c311f9b`, source at `E:\sx_pb_bld\src`.
**Governing documents:** `StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md` and `StatExplore_Beta2_Developer_Message.md`, both read in full.
**Date:** 2026-12-09.

## Verdict: **GO-with-fixes** (pre-freeze). Not ready to freeze as a qualification candidate until the P2 findings are fixed or dispositioned.

- **No P0 or P1 was found.** The six application findings (AUD-01..06) and the systemic identity audit hold up under the developer's tests and under four adversarial scenarios I wrote myself. All of these were executed through real modal loops, and each was red on Beta.1 and green on Beta.2.
- **AUD-05 is confirmed by real R replays.** The multinomial coefficient estimand is reported as unavailable and is detected if tampered with. Non-multinomial evidence is byte-identical to Beta.1.
- **ATA-01/02 and the killed-worker archives are confirmed.**
- **Four P2 findings remain:**
  - BETA2-AUD-01: the D04 fix is incomplete on the Screening page.
  - BETA2-AUD-02: replicate weights silently ignore the FPC.
  - BETA2-AUD-03: a new false provenance note on typed Fisher MC records.
  - BETA2-AUD-04: the configured ATA suite can report a full pass without frozen evidence.
- **Directive §10 bars submission while material P2s are open.** All four are small, local fixes.
- **Several mandatory items cannot be evidenced before the build exists:** frozen build, A4 matched benchmark, runtime inventory of the Beta.2 build, frozen ATA pilot, and kit run on the frozen exe. These are listed under "Not checked". They are not findings.

## Method

- Read the whole source diff for `gui/` myself (`gui_pages_diff.txt`, plus `state.py`, `isolation.py` and `main_window.py`), and swept every `exec()`, `QMessageBox.question`, `QFileDialog` and `QInputDialog` call site in `gui/` (66 sites).
- Ran the developer's ISO test files one at a time on Beta.2 (green) and on Beta.1 (red), plus my own adversarial test file.
- Delegated three code-and-script reviews to sub-auditors. None of them ran pytest; they used scripts and real R 4.6.2 with survey 4.5 from the app's bundled library:
  - AUD-05: `audit\aud05\`
  - statistics and history: `audit\stat\`
  - ATA, kit and privacy: `audit\ata\`

  I spot-checked their key claims against the source and their raw outputs (F1 and F3 below were re-verified by me).
- Raw outputs:
  - `audit\raw\`: test consoles
  - `audit\test_aud_adv_iso.py`: adversarial tests
  - `audit\t_b1.bat`, `audit\py_b1.bat`: runners against Beta.1

## Findings

### BETA2-AUD-01 — P2 — CONFIRMED — the D04 numeric-code fix is missing in Screening survey designs

- **Where:** `src/statexplore/analysis/screening.py:870-890` (`_survey_lines`). It builds its own `svydesign`/`svrepdesign` and never applies `survey._numeric_codes` (`analysis/survey.py:248,273`).
- **Scenario:** a numeric weight or FPC column that was imported as nominal, for example a constant-per-stratum FPC or a weight with few distinct values. The Screening page offers these columns.
- **Observed:** every such design fails with "R error: missing value where TRUE/FALSE needed". This covers counts, fractions, census and a categorical-coded weight. Beta.1 behaves identically. The same designs succeed on the Survey page in Beta.2 (`audit\stat\run_fpc_app.out`, lines 8–12; `run_fpc_app_beta1.out`).
- **Impact:** D04 was closed for one route only. The failure is controlled (no wrong number is produced), but a supported design is unusable in Screening.
- **Fix:** share one design-lines helper (including `_numeric_codes`) between survey.py and screening.py, and add a Screening test.

### BETA2-AUD-02 — P2 — CONFIRMED (pre-existing, inside the D04 / G19 "no silent reinterpretation" scope) — replicate-weight design with an FPC

- **Where:** `analysis/survey.py:277-279` and `:148-149`.
- **Observed:** `check_design` accepts replicate weights together with an FPC. `svrepdesign` never receives the FPC, yet `explain_design` states "Finite population correction from N" and the result's design dict records `fpc`. The SE is identical with and without the FPC (`audit\stat\run_rep_fpc.out`).
- **Impact:** the disclosure is misleading: a declared FPC is silently ignored.
- **Fix:** refuse an FPC with replicate weights in `check_design`, or pass it explicitly if that is supported (that would need owner scope approval).

### BETA2-AUD-03 — P2 — CONFIRMED (code and execution) — new D01 typed record carries a false provenance note

- **Where:** `core/typed_adapters.py:1195` (`_FISHER_MC_2X2_OLD = "Monte Carlo"`) and `:1223` (a substring test).
- **Cause:** the new Beta.2 label (`analysis/builders.py:1650`, "…the Monte Carlo option does not apply") also contains "Monte Carlo".
- **Effect:** every fresh Beta.2 `fisher_mc` 2×2 result gets the note "computed by an earlier version that labelled this exact 2 x 2 p 'Monte Carlo'" (`audit\stat\d01_d02_b2.json`, `fmc2.typed.hyps[0].notes`). This is a false provenance statement in a typed record.
- **Fix:** match the exact old label prefix, `"Fisher's exact test (Monte Carlo p"`, and add a negative test for a fresh Beta.2 record.

### BETA2-AUD-04 — P2 — CONFIRMED (code and the developer's run2) — the configured ATA suite can report a full pass without frozen evidence

- **Where:**
  - `qa/ata_adapter/tests/test_xver.py:46-74`: `SOURCE_*` archives are reviewed without QA pins.
  - `test_xver.py:97-98`: the frozen controller is silently dropped when `ATA_FROZEN_CONTROLLER` is unset.
  - `tools/ata_configured/run_configured_suite.bat`: does not require frozen inputs.
- **Scenario:** "394 passed, 0 skipped, ACCOUNTED" is reachable with source archives only. That is how run2 was produced, so it could be cited as frozen ATA qualification.
- **What is not weakened:** the reviewer itself. `review.py:181` binds source mode to the absence of pins.
- **Fix:** add a final-run switch (for example `ATA_REQUIRE_FROZEN=1`). With it set, the run asserts the frozen mode for `ATA_CURRENT_ARCHIVE` and `ATA_CURRENT_KILLED` and requires `ATA_FROZEN_CONTROLLER`. Without it, those checks skip, and each skip is justified individually in `skips.csv`.
- **Related:** the docstring at `test_process_records.py:9-10` still says "FROZEN".

### BETA2-AUD-05 — P3 — CONFIRMED — the JUnit reconciler accepts some inconsistent inputs

Raw output: `audit\ata\junit_crafted.out`.

- All 17 of the developer's adverse controls behave as claimed.
- **Accepted when it should be rejected:**
  - a `<testcase>` with a `<failure>` placed directly under `<testsuites>` (`tools/ata_junit_reconcile.py:98,119`);
  - an unknown outcome tag such as `<Failure>`, which counts as a pass (`:126,133`);
  - swapped outcomes between nodes when the counts still match (the `-v` node lines are not compared with the XML);
  - any declared subtest count, provided the evidence text is non-empty (`:158-163`);
  - a console with two summary lines: the last summary wins, while "collected" takes the first (`:61-67`).
- **Fix:** reject non-suite children and unknown testcase children; cross-check the per-node `-v` lines; reject duplicate summary or "collected" lines.

### BETA2-AUD-06 — P3 — CONFIRMED (code) — the configured-suite runner's exit code ignores some steps

- The 3.13 unittest `EXIT=` result and the `--collect-only` exit code do not feed `RC`.
- The 3.13 step is skipped without any message when `ATA_XVER_PYTHONS` lists only one interpreter (`run_configured_suite.bat`).
- **Fix:** combine those results into `RC`, and fail when no second runtime is available.

### BETA2-AUD-07 — P3 — CONFIRMED (code) — kit case B2 only logs unexpected dialogs and exceptions raised inside the app

- **Where:** `acceptance/cases_b2.py:599-614`. Captured `sys.excepthook` errors and rejected unexpected modal dialogs go only to `ctx.log`. They fail a check only in AUD-03 (`:1012-1018`).
- **Mitigation:** every refusal check also requires its visible note, so a regression would still be likely to fail.
- **Fix:** record a FAIL for that window's declared checks when either list is non-empty.

### BETA2-AUD-08 — P3 — CONFIRMED — AUD-05 residual strictness gaps (no false claim produced)

All under `discovery/validate.py`:

- **(a) Stray coefficient files are not flagged.** A multinomial export with planted `bootstrap_coefficients.csv` and `bootstrap_estimands.csv` still replays "All 208 checks passed": the files are reported as not applicable (`:3059-3066`) and are absent from `bundle_inventory.json`. Evidence: `audit\aud05\rp_t_inject_coefs.out`. Fix: FAIL when a not-applicable coefficient file is present.
- **(b) The record schema is not checked strictly** (`estimand_availability`, `:259-310`):
  - an unknown `schema=4` is accepted;
  - a Beta.2 record downgraded to schema 2 with its block removed is accepted as historical, although multinomial is still reported unavailable.
- **(c) A missing `evidence_schema` on a schema-3 record** makes the export fail closed (`EvidenceError`), but with an unhelpful message (`:2437`).
- **(d) Failed or budget-stopped multinomial draws** still record `n_coef = 0L` (`:1202`, `:1256`). `coef_status=not_fitted` disambiguates this. SUSPECTED; the convention is pre-existing.

### BETA2-AUD-09 — P3 — CONFIRMED — minor FPC over-refusal

- **Where:** `analysis/survey.py:218-239` (`_check_fpc`). The check covers every filtered row with a non-missing FPC, but R uses only rows that are complete on all design variables. So an FPC that differs only on a row that R would drop (for example, a row with a missing weight or PSU) is refused (`audit\stat\run_fpc_app2.out`, last line).
- **Also (SUSPECTED):** `nunique()` is exact, so fractions that differ only by floating-point noise (0.6 vs 0.6000000000000001) are refused, while R only warns.
- **Fix:** run the check on the design-complete frame, with a relative tolerance of about 1e-9.

### BETA2-AUD-10 — P3 — SUSPECTED (code reading) — `open_dialog` clears the recovery copy before the file is chosen

- **Where:** `gui/main_window.py:554-561` and `_confirm_discard` at `:745-768`. A Discard answer deletes the recovery copy immediately. If the user then cancels the file dialog, or the second confirmation after an in-dialog change is Cancel, the dirty project stays open without a recovery copy until the next autosave.
- `import_path` was given a deferred clear (`defer_clear`) for exactly this case. `open_dialog`, `recover_dialog` (`:702`) and `closeEvent` do not use it.
- This is pre-existing behaviour, and the window is limited to one autosave interval.
- **Fix:** use the same deferred clear in `open_dialog` and `recover_dialog`.

### BETA2-AUD-11 — P3 / owner confirmation — the version label

- `__version__` is `"1.4.0"` and pyproject is `1.4.0`. The candidate label `beta.2` exists only in `__candidate__` and `_build.json` (`src/statexplore/__init__.py`).
- As a result, exported manifests say build `"1.4.0 (commit ee01adb)"` (`audit\aud05\diff_hist_manifest.out`), and the ATA `CANDIDATE_APP_VERSION` is `1.4.0`. The ATA version check therefore cannot tell dee7c24 from ee01adb; only `candidate_src_digest` can.
- The code comment cites an "owner decision 2026-12-09" under §11, which this audit cannot verify. §10.6 requires that the development label be clearly distinguished from release authorization.
- **Action:** confirm that the owner decision exists in writing. Ensure the beta artifact and its evidence state the candidate label wherever a reviewer reads the version, for example the about box, manifests, kit and ATA.

## Observations (no finding)

**O-1. The identity/modal fixes, executed by me.**

The developer's tests on Beta.2 (`audit\raw\dev_*_b2.txt`):

| File | Result |
|---|---|
| test_b2_iso | 8 passed |
| _import | 27 passed |
| _discovery | 8 passed |
| _validation | 8 passed |
| _coding | 13 passed |
| _audit | 15 passed |

There were no skips; the R-backed positive controls ran.

Red runs on Beta.1 (`*_b1red.txt`):

| File | Result |
|---|---|
| test_b2_iso | 4 failed / 4 passed |
| _import | 22 failed / 2 errors / 5 passed |
| _discovery | 5 failed / 3 passed |
| _validation | 6 failed / 4 errors / 2 passed |

The Beta.1 passes are positive controls.

- The harness (`tests/b2_iso_util.py`) uses a real `MainWindow`, real `run_io` threads with a per-file barrier, and real `exec()` loops driven by a `QTimer` script. It is genuine modal-loop evidence (source-level, not frozen).
- Test-quality nit: in `test_b2_iso_import.py::test_beta1_aud_04_ordinary_import_clean_start…` the `Script` is never started. The no-prompt check then relies on the 50 s watchdog plus the final assertions. It is slow but not vacuous.

**O-2. My four adversarial scenarios** (`audit\test_aud_adv_iso.py`, 5 nodes): all 5 pass on Beta.2 (`raw\adv_iso_run1.txt`) and all 5 fail on Beta.1 (`raw\adv_iso_beta1_red.txt`).

- **ADV-1:** an older import completes inside the unsaved-changes question of a newer import.
  - Inner Cancel, then outer Discard: B2 opens, not B1, and the edit is not written to A.sxp.
  - Inner Discard: B1 opens, the outer answer is voided, and B2 never starts.
- **ADV-2:** the window is closed with Discard while an import is held. The late completion never opens a project or prompts. On Beta.1 it replaced the project after close.
- **ADV-3:** an import completes inside the Open-project file dialog. B opens; choosing C.sxp then asks about B's unsaved import; Cancel keeps B.
- **ADV-4:** an import completes inside Save As. Nothing is written under the name chosen for A, and a "Not saved" notice is shown.

**O-3. Revision token review.**

- `revision` is bumped only through the `dirty=True` setter, `mark_plot_metadata_changed` and `set_project`. I grepped every writer.
- No periodic or automatic `dirty=True` was found. Autosave and `_collect_forms` do not bump the token. The Discovery highlight preference is guarded by an inequality check.
- So no spurious re-prompt arises in ordinary use, and Save never bumps the token.
- One residual: a mutation that changes the project without `dirty=True` (for example, a discovery search's rows growing in place while it runs) does not invalidate an import authorization. Its unsaved state is not protected either. This is the approved 45A-04 isolated-completion behaviour, so it is not a finding.

**O-4. Unchanged modal sites checked.**

- Reports export: `live` check after the dialogs, with the project captured.
- EDA bundle: the data is resolved for the result before the dialogs.
- Studio export: `snapshot_problem()` is re-run in `start_export`.
- Studio save plot: `_record` fails closed when `last` is cleared.
- Teaching save graph: image only.
- `recover_dialog`: relies on `_confirm_discard`'s own token check.

No additional identity defect was found. The inventory (46 rows) matches what I saw.

**O-5. AUD-05** (`audit\aud05\`).

- Beta.2 multinomial: real R replay exits 0 with 208 PASS and 3 NOT APPLICABLE; the unavailable estimand is reported as not applicable, not as replayed.
- Beta.1 reproduced the defect: "bootstrap coefficients: identity PASS" over zero records.
- Binary and ordinal results are unchanged. Every common evidence column is identical between Beta.1 and Beta.2. Beta.1 records open, re-export byte-identically and replay.
- Eight export-level tampers and six record-level tampers were all detected.

**O-6. Statistics and history** (`audit\stat\`).

- **PF019 `fpc.mean.1`:** the app gives 5.636354855410204, SE 0.1789397118738588, df 9, matching native R and the archive.
- **FPC handling:** counts, fractions, census, a lonely-PSU stratum and no-strata designs are accepted and match R exactly. Mixed counts and fractions, values ≤ 0 and values varying within a stratum are refused.
- **Label-to-code mapping:** robust against adversarial value labels.
- **D01:** only the label changed.
- **D02:** with zero failures the output is bit-identical. With failures the counts reconcile (448 + 52 = 500) and the CI is unchanged.
- **Typed adapters:** read-only, with correct orientation.
- **HIST-D01:** stale-temp cleanup does not recurse, unlinks symlinks rather than their targets, and keeps a strict > 24 h boundary.
- **D02/D03 registry metadata:** matches the builders.
- **Pre-existing tests:** no reference value, tolerance or fixture hash was changed in any modified test. The only semantic assertion change is the intended AUD-05 one.

**O-7. ATA.**

- **x18 `_seqsum`:** equals 3.11's built-in `sum()`. It reproduces the stored expected SEs bit for bit and is within 1.9e-16 relative of an exact rational computation. The tolerance at `x18.py:306` is unchanged; a ×1.0021 mutation fails.
- **Reviewer:** changes only add entries. No check was removed, and the ATA-02 tests now assert the named reasons.
- **Killed archives:** look genuine. The SHA-256 values match, the worktrees are byte-identical to db03617 and f6694aa, tracebacks match those commits' line numbers, and the ledgers reconcile with the README. Because these are source-mode archives, genuineness rests on this evidence, not on an external cryptographic pin.
- **393 vs 378:** explained exactly by 15 subTest iterations (11 in `test_negative_controls.py:564-567` and 4 in `test_x14.py:349-352`).

**O-8. Kit and contract.**

- B2 drives a real `MainWindow`, real modal loops and the real `run_io`.
- The red run on Beta.1 gave 24 behavioural FAILs.
- The contract change is additive: the b1 cases are unchanged; B2 is appended and the version string bumped.

**O-9. Privacy.**

- No personal names, profile paths or hostnames appear in content added in the range. JUnit hostnames read `REDACTED-HOST` and paths read `<user>`.
- Pre-existing items visible as diff context: `AppPublisher` in `packaging/statexplore.iss` and the public release URLs in the README.
- The `.sxp` fixture contains the work path `E:\sx_b2_work\val\fx\mn_hist.csv`. This is not personal, but it is an unnecessary path disclosure (consider sanitizing).
- **Caution:** the uncommitted run2 ATA outputs (`ata_env.txt`, `adapter_configured.*`) contain the profile name and the machine name. Redact them before any commit or publication.

## What I did NOT check

- **Pre-build items** (no frozen build exists yet):
  - frozen exe / portable;
  - kit run on the frozen exe;
  - frozen ATA pilot and frozen controller;
  - A4 matched benchmark (§8; WS_PERF_NOTES says "fixed pending verification");
  - Beta.2 runtime inventory against pin `622b2490…`;
  - long-path and offline behaviour;
  - SHA256SUMS of the deliverables.
- **The full source suite and the full configured ATA suite:** not run (another run was in progress; RAM was limited).
- **Developer test files not executed by me:** `test_b2_stat*`, `test_b2_hist*`, `test_b2_val`, `test_b2_ata`, `test_b2_kit`, `test_b2_perf`. These were reviewed through the sub-audits' independent scripts instead.
- **x18 under Python 3.13:** not run; `fsum` and exact rationals were used as the reference.
- **AUD-06 independently:** the fitted event, coefficient sign and generated code were not checked beyond the developer's passing `test_b2_iso_coding.py` (which includes R-backed checks).
- **Not verified for completeness:**
  - Rev4 governing extracts (`REV4_GOVERNING_EXTRACTS.md`) against the original gated package (not available to me);
  - `historical_dispositions.csv` (217 rows) and `STAT_COVERAGE.csv` (455 rows), row by row;
  - the C-08 / ATA-W02 deferral argument against the binding clauses. This still needs owner confirmation of the multinomial coefficient-estimand deferral per §4.
- **C47 mediation:** the matched-draw replay was not re-derived beyond count, CI and SD consistency.
- **The GUI display** of AUD-05 notes: code reading only.
- **Windows-specific junction behaviour** in stale-temp cleanup: code reading only.

## Raw material index

- `audit\raw\`: developer ISO tests on Beta.2 (`dev_*_b2.txt`) and on Beta.1 (`dev_*_b1red.txt`); adversarial runs (`adv_iso_run1.txt`, `adv_iso_beta1_red.txt`).
- `audit\test_aud_adv_iso.py`: adversarial tests. `audit\t_b1.bat`, `audit\py_b1.bat`: runners against Beta.1.
- `audit\gui_pages_diff.txt`: the GUI diff reviewed.
- `audit\aud05\`: AUD-05 generation, replay, tamper and history scripts and outputs.
- `audit\stat\`: FPC, PF019, label mapping, D01/D02 and replicate-FPC scripts and outputs.
- `audit\ata\`: x214 SE probes, controller and test diffs, crafted JUnit inputs and outputs, killed-archive verification, privacy greps.
