# Workstream KIT (v1.4.0 final): acceptance kit SX-ACC-1.4.0-1 (case F1), manual-step fixture, final manual

Branch `dev/final140`, based on 570d0fe (the four merged corrections: iso, interp, studio, val; stable metadata
`__version__ = "1.4.0"`, `__candidate__ = None`). In this workstream the integrator's kit / docs developer owns the kit
contract, the kit texts and the final manual guide. No application code outside `src/statexplore/acceptance/` was
changed. No PyInstaller build and no frozen kit run were made here (the integrator builds and runs the frozen kit).

## Contract

`SX-ACC-1.4.0-1` keeps `SX-ACC-1.4.0b3-1` unchanged and adds case F1.

| Contract | Checks | Measurements | Made of |
|---|---:|---:|---|
| SX-ACC-1.4.0-1 | **345** | 12 | b3-1 unchanged + F1 (15 checks, no measurement) |
| SX-ACC-1.4.0b3-1 | 330 | 12 | b2-1 + B3 (23) |
| SX-ACC-1.4.0b2-1 | 307 | 12 | b1-1 + B2 (31) |

- Every b3-1 case, check id, measurement and pin is unchanged: the digest of the contract tables without F1 equals the
  b3-1 digest at 570d0fe (`4d91af8c…`), and through it the b2-1 (`cf00e484…`) and b1-1 (`71e10036…`) digests.
- F1 adds ONE generated synthetic fixture, `f1_labels.csv` (pinned in `GENERATED_FIXTURES`); it reuses nine files of
  B1 / B2 / B3 with their own generators and unchanged pins (only those ten files are left in `artifacts\F1\data\`,
  each verified by `F1.fixtures`). `CASE_FIXTURES["F1"]` is empty; the ten official pinned
  fixtures are unchanged.
- New table `MANUAL_FIXTURES` = {`beta2_multinomial_ill_scaled.sxp`: `32987487…a35`}: files shipped in the kit's
  `fixtures\` folder for the owner's PHYSICAL steps only (manual D03(2)). It is not part of `PINNED_FIXTURES` (so the
  b3-1 digest, `required_fixtures` and the strict `fixtures_SHA256SUMS.txt` comparison are untouched).
  - `tools/make_acceptance_kit.py` writes it from the application's own embedded copy (`b3_data.load("D03_SXP")`, which
    re-verifies its SHA-256) and checks the pin; no fixture source folder is needed for it.
  - `integrity.preflight(..., manual=...)` (called by the runner with `contract.MANUAL_FIXTURES`): a manual-step file
    present in the fixture folder is hashed and recorded in `fixture_preflight.json` (`"manual"`), not listed as an
    unexpected extra; a changed copy is a preflight error (fail-closed, before R starts); absent = recorded `absent`
    (a run from a folder that is not the kit's, e.g. source tests).
  - `F1.fixtures` verifies the embedded bytes against the pin.
- The embedded bytes = `tests/fixtures/b3_d03/beta2_multinomial_ill_scaled.sxp` (tested). The directive's located copy
  (`StatExplore_Beta3_Final_Physical_Checks.zip` → `Data/beta2_multinomial_ill_scaled.sxp`) is the same project; its
  hash was not re-checked here (the evidence archive was not opened by this workstream).

## Case F1 checks (15)

Kinds: app+R = the application with real R; script-R = a script exported by the application run in a fresh `Rscript`.
GUI steps run in a real `MainWindow` (the B1 `_Gui` harness: offscreen, modal boxes answered, isolated profile).

| Check id | Finding | What | Oracle / control | Source of the proposal |
|---|---|---|---|---|
| `F1.fixtures` | — | generated + reused files and the embedded beta.2 project equal their pins | `GENERATED_FIXTURES`, `MANUAL_FIXTURES` | — |
| `F1.man01.jn_owner` | B3-MAN-01 | ONE worker: Teaching Gaussian `y ~ x1 * x2 + c + h` (b1_teach_a), then binary `resp ~ g * x` on b2_iso_a and b2_iso_c, then A again, then C, A (reverse / repeats): Gaussian = its own JN in the table, the R payload and the interpretation; binary = no JN value, table, sentence, typed payload or JN code | independent NumPy OLS + SciPy t-quantile JN (rel 1e-9): −5.382 / 4.316 | WS_ISO B4.iso.jn_owner |
| `F1.man01.env_clean` | B3-MAN-01 | the persistent session's objects after Teaching requests (incl. a JN request) = those the data load created | `ls()` of the session before / after | WS_ISO B4.iso.env_clean |
| `F1.man01.fresh_equal` | B3-MAN-01 | the exported teaching R bundle (with data) of the Gaussian A result and of the binary result drawn after it, each run in a fresh `Rscript`: values and tables = the session's raw payload (JN only for A) | the session payload, rel 1e-9 | WS_ISO B4.iso.fresh_equal |
| `F1.man02.spline_narrative` | B3-MAN-02 | b1_d10 `y ~ g + splines::ns(x, df = 2)`: no "The model contains interactions"; "the exceptions are the coefficients of splines::ns(x, df = 2)"; each basis term "not an effect per unit of the predictor"; coefficients = native `lm()` | native lm in R, rel 1e-12 | WS_INTERP (B1.d10 spline lm) |
| `F1.man02.ill_scaled_rrr` | B3-MAN-02 / §3 | b3_d03_ill multinomial: "relative risk ratio 3.570e+45" (= `fmt_number` of the table value), no run of ≥ 12 digits | the table's RRR | WS_INTERP (B3.d03 ill-scaled) |
| `F1.man02.c23_results_line` | §3 | b3_c23_3x4 interpretation: "largest in absolute value 2.644 (row r1, column c1;", no "small association" | — | WS_INTERP (B3.c23.stdres_rxc) |
| `F1.man03.no_rows_visible` | B3-MAN-03 | b1_big (20,001 rows) spline lm + plain lm in the Studio of a real main window: `pred_note` visible with `[PRED-NO-ROWS]`, "not available", "storage limit"; no GRID panel, other panels kept, grid box hidden; eligible selection, project switch clear it; back shows it; class-level worker ledger: 0 requests, 0 prediction builds | `assess()` = (False, PRED-NO-ROWS) | WS_STUDIO F140.studio.no_rows_visible |
| `F1.man03.boundary_20000` | B3-MAN-03 | first 20,000 rows: no refusal, GRID offered; 3-value standardized grid (180,000) drawn: 1 build, no fitting script; 4 values (240,000) → `PRED-BUDGET` in the status line, visible with the R code tab selected, 0 worker requests | — | WS_STUDIO F140.studio.boundary_20000 |
| `F1.man03.default_grid_ends` | §3 | b1_d10 spline lm AND ordinal clm, default standardized grid drawn: first / last = −3.0948 / 2.7104 exactly, all values in range, no "outside the observed range" note; grid end 3.5 → kept, exactly one note naming −3.0948 to 2.7104 | observed values of the stored rows | WS_STUDIO F140.studio.default_grid_ends |
| `F1.man04.panel_replay_16k` | B3-MAN-04 | b1_replay (16,000 rows), Gaussian search **main\|x1** (the owner's candidate), bootstrap B = 1, Run clicked and exported with data through the real Validation panel (`cases_b1._panel_validate_export`); direct and `source()`: exit 0, zero FAIL, byte-identical check files, both `fit budget:` checks and `bootstrap draws: coefficient` PASS, data included, no `.incomplete` | the bundle's own checks | WS_VAL F.replay.gui_route_identity |
| `F1.man04.draw_identity` | B3-MAN-04 | `bootstrap_results.csv`: the fitted draw = (x1's alias `v002`, label `x1`) and = (coefficient, estimate) of the draw's LAST record in `bootstrap_coefficients.csv`; `V.coefficient_identity_problems` empty | the coefficient file | WS_VAL |
| `F1.man04.tamper_draw_coefficient` | B3-MAN-04 | the same bundle with `coefficient := coefficient_label` (the beta.3 defect): exit ≠ 0 and `bootstrap draws: coefficient` FAIL | — | WS_VAL tamper (a) |
| `F1.man04.multinomial_not_applicable` | B3-MAN-04 | b2_val multinomial search (x, g), holdout + bootstrap B = 2: estimands `unavailable`, no coefs / draw identities / coefficient files; fresh replay exit 0, zero FAIL, UNAVAILABLE line `NOT APPLICABLE` only, performance PASS | — | WS_VAL multinomial negative control |
| `F1.man04.labels_alias_free` | §3 / B3-MAN-04 | f1_labels (g = 1 / 2 / 3 nominal, h = 09:00 / 10:00 / 11:00): labels exactly {x, g [2], g [3], h [10:00], h [11:00]} keyed by the canonical design names; `V.tables` text contains no `v0nn`; export replays exit 0, zero FAIL, label checks PASS | — | WS_VAL (§3 v0031 / v0041) |

Every group is `_guarded` (an exception records the group's undeclared checks as FAIL with the reason). The R-only groups
share one kit worker; the GUI groups use their own window and session. The ledger and the patched dialogs are restored in
`finally`. Duration from source on this machine: about 60 s (R-only groups 20 s, GUI groups 40 s).

## Not in the kit (source-suite coverage), with reasons

| Item | Why not frozen | Covered by |
|---|---|---|
| MAN-01: A → B GUI Teaching route, R error / cancel mid-request, historical beta.3 contamination disclosure, call-site isolation audit | the GUI route duplicates B1 / B2 teaching harnesses; fault injection needs monkeypatching R code; the audit is a source scan | `tests/test_f140_iso.py`, `tests/test_f140_iso_gui.py` |
| MAN-02: every family / namespace / poly / mixed / GEE / teaching table | kept to the three manual fixtures | `tests/test_f140_interp.py` |
| MAN-03: the other refusal IDs at result level, spin-box rounding | many fits for unchanged IDs | `tests/test_f140_studio.py` |
| MAN-04: B = 5 through the panel, families, interactions, adverse names, partial, the nine-tamper list, consent Yes / No / Cancel, historical beta.3 export restore | run time; B1 replays the panel route too | `tests/test_f140_val.py` |

## Final manual guide

`docs/v1.4.0/manual_acceptance_v1.4.0.md` (new; the beta.3 guide is unchanged and still shipped only for candidate
beta.3). The stable build's kit ships it (tested with the real kit builder on a stand-in). Content: identity (§0:
`"version": "1.4.0"`, `"candidate": null`, values from the candidate's private SHA256SUMS), a preflight checklist, the
automated parts first (kit 345 / 12 with every F1 id, ATA adapter), the fixture table (with the corrected C23 row counts
95 / 95 / 200 / 40 / 15 with 12 complete), the short consolidated session (§4.1 offline attestation, §4.2 TS1 + TS4
retest, §4.6 D10(1) narrative + endpoint and D10(3), §4.9 C23, §4.10 D03(2) with the shipped project, §4.7 RP1 / RP2 at
B = 5 with direct `Rscript` / `source()` commands, timing, `fc`, `.incomplete`, §4.11 both routes positive + adverse),
the automated substitute of each step (mapped, never counted as a physical PASS), the directive §4 mapping table, the
items NOT repeated physically (owner decision, §7), the deferred / not-claimed list and a recording sheet.

Expected values in the guide were taken from the actual application on this tree (interpretation texts, JN bounds −5.382
/ 4.316 from the independent oracle, PRED-NO-ROWS text from `viz/predict.py`) or from the beta.3 guide / directive
(D03(2) row log-likelihoods, the one-sample t result).

## Other files changed

| File | Change |
|---|---|
| `src/statexplore/acceptance/cases_f1.py` | New: case F1 |
| `src/statexplore/acceptance/contract.py` | `SX-ACC-1.4.0-1`, F1 inventory, `f1_labels.csv` pin, `MANUAL_FIXTURES`, case order, docstring |
| `src/statexplore/acceptance/cases.py` | registers F1 |
| `src/statexplore/acceptance/integrity.py`, `__init__.py` | `preflight(manual=...)`; the runner passes `contract.MANUAL_FIXTURES` and logs it |
| `tools/make_acceptance_kit.py` | ships `MANUAL_FIXTURES` from the embedded copy |
| `packaging/acceptance_kit/README.md`, `Run_Acceptance.cmd`, `Run_Acceptance.ps1` | name SX-ACC-1.4.0-1 / 345, F1 row, manual-step fixture section; stable portable wording; lineage kept |
| `docs/v1.4.0-beta.3/make_registers.py`, `tests/test_b3_docs.py` | the beta.3 registers / evidence compare against the b3-1 inventory (`SUCCESSOR_CASES = ("F1",)` excluded); the generated registers are unchanged (reproducibility test green) |
| `tests/test_a5_acceptance.py`, `test_a6_ata.py`, `test_a7_acceptance.py`, `test_b2_kit.py`, `test_pb_acceptance.py`, `test_b3_kit.py`, `test_v140a1.py` | F1 excluded from the inherited digests / counts; version tuples accept `SX-ACC-1.4.0-1`; total 345; every earlier assertion kept |
| `tests/test_f140_kit.py` | New (11 tests) |

## Tests and evidence (scratch `E:\sx_v140f_work\kit\`)

| Command (`cmd.exe /c 'E:\sx_v140f_work\t.bat <label> <file> -p no:randomly'`) | Result |
|---|---|
| `tests\test_f140_kit.py` | 11 passed, 58 s (final run after the last edit) (`t_f140_kit.out`) |
| `tests\test_b3_kit.py` | 10 passed, 46 s (`t_b3_kit.out`) |
| `tests\test_b2_kit.py` | 9 passed, 54 s (`t_b2_kit.out`) |
| `tests\test_b3_docs.py` | 8 passed, 4 s (`t_b3_docs.out`; before the `SUCCESSOR_CASES` fix: 2 failed, because the beta.3 evidence compared with the 345-check inventory) |
| `tests\test_pb_acceptance.py` | 14 passed, 144 s (first run: 1 failed, `test_candidate_version_is_beta_1` did not accept the stable metadata of 8d43172 - a pre-existing failure from the stable-metadata commit; the pin now also accepts ("1.4.0", None)) (`t_pb_acceptance.out`) |
| `tests\test_a6_ata.py` | 18 passed, 1 skipped (`ATA_CANDIDATE_PORTABLE_DIR` not set) (`t_a6_ata.out`) |
| `tests\test_a5_acceptance.py` | 5 passed (`t_a5_acceptance.out`) |
| `tests\test_v136.py -k acceptance` | 2 passed (`t_v136.out`) |
| `tests\test_a7_acceptance.py` | 9 passed, 27 s (first run: 1 failed, the a5-1 digest filter did not drop the new `f1_` generated pin; fixed here and in `test_a6_ata.py`) (`t_a7_acceptance.out`) |
| `tests\test_v140a1.py -k aud136` | 57 passed, 3 deselected, 82 s (`t_v140a1.out`) |
| kit builder from source on a stand-in | in `test_f140_kit.py::test_kit_builder_ships_the_manual_fixture_and_the_final_guide` (SXP in `fixtures\`, the v1.4.0 guide, contract in `expected_build.json`) |
| `runf1.bat` (case F1 from source, groups split) | 15 / 15 PASS (`r1.out`, `r2.out`) |
| `accf1.bat`: the real runner from source, `python -m statexplore --acceptance --fixtures kitfx --out acc --only F1` (`kitfx` = the kit manifest + the SXP) | Overall PASS (targeted) 15 / 15, exit 0; `fixture_preflight.json` `"manual"`: the SXP PASS, `"extra"`: [] (`acc_f1_only.out`, `acc\StatExplore_v1.4.0_Acceptance_Results_*.zip`) |

**Red on beta.3.** `redf1.bat` runs the IDENTICAL `cases_f1.py` (SHA-256 printed) inside the exact beta.3 tree
(`PYTHONPATH=E:\sx_b3_fin\src`, first output line `statexplore from E:\sx_b3_fin\src\statexplore 1.4.0 beta.3`), with the
F1 pins added to beta.3's contract tables in memory and `cases_b1._panel_validate_export` (a v1.4.0 kit helper) back-
ported so the panel route can run. Output `red_f1_beta3.out`: **12 FAIL, 3 PASS** (56 s).

- PASS, as designed: `F1.fixtures`; `F1.man04.multinomial_not_applicable` (behaviour unchanged since beta.2: a
  regression guard); `F1.man04.tamper_draw_coefficient` (an adverse control: beta.3 already fails
  `bootstrap draws: coefficient`, so the tampered copy fails it too; red is impossible for this check).
- MAN-01: the binary draws after the Gaussian one carry the stale JN (`[true, false, false, true, false, false]`), `sx_jn`
  is a persistent session object, the fresh script of the binary result differs from the session payload (the session's
  stale JN).
- MAN-02: "The model contains interactions" and no basis wording; the RRR as the 46-digit
  `3569526481968773072554667279955244804221173760`; no C23 residual line and "small association".
- MAN-03: no visible `[PRED-NO-ROWS]` anywhere; the `PRED-BUDGET` status not visible with the code tab selected; the
  default grid ends at `2.710400000000001` with the false extrapolation note (spline and clm).
- MAN-04: the owner's failure reproduced through the panel: direct and `source()` both exit 1 with
  `bootstrap draws: coefficient` FAIL; the draw names `x1` (the display label) instead of `v002`; labels missing
  (`coefficient_label` absent) and aliases `v0032`, `v00411` … shown in the validation tables.

Also run in the same way before two robustness edits (a missing API / widget is now recorded as a failed fact instead
of an exception: `getattr(page, "pred_note", None)`, `getattr(V, "coefficient_identity_problems", None)`, no
`isolate=` argument for the native-lm oracle): 13 FAIL, 2 PASS, two of them for a missing function (raw output
overwritten by the second run).


## Status

| Item | Status | Rationale |
|---|---|---|
| Case F1 / SX-ACC-1.4.0-1 | fixed pending verification | green from source; red on beta.3; the frozen run is the integrator's |
| Manual-step fixture in the kit | fixed pending verification | pinned, shipped by the builder (tested on a stand-in), verified by the preflight |
| Final manual guide | fixed pending verification | §4 items covered; §7 lists the items not repeated physically: **needs owner decision** |
| ATA adapter version / candidate rule for the stable build | not checked here | `qa/ata_adapter/controller/adapter.py` still describes 0.9.0 expecting the Beta.2-labelled candidate; integrator to confirm the configured run against the stable metadata |

## Functions touched outside this workstream's obvious area

`acceptance/integrity.py::preflight` (new optional `manual` argument; default behaviour unchanged) and
`acceptance/__init__.py` (the preflight call and one log line). `docs/v1.4.0-beta.3/make_registers.py` (inventory filter
only).

## For the integrator

- PyInstaller must collect `statexplore.acceptance.cases_f1` (imported statically from `cases.py`).
- Frozen run: `StatExplore.exe --acceptance --only F1` (about 1–2 minutes) and the full kit (345 / 12).
- The kit builder now always writes `fixtures\beta2_multinomial_ill_scaled.sxp`; the full-run preflight records it under
  `"manual"`.
- README / release notes / registers of v1.4.0 (integrator-owned) should cite SX-ACC-1.4.0-1 / 345.
