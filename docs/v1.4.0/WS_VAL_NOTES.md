# Workstream VAL: v1.4.0 final corrections (B3-MAN-04 and the §3 validation alias labels)

Worktree `E:\sx_f_val`, branch `f/val`. Raw evidence is in `E:\sx_v140f_work\val\` (paths below). The 100k-row
test (`test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000`, about 1550 s) was **not run**. Its path
(R validation code, export and replay script) was changed, so the integrator must run it alone before release.

## B3-MAN-04: Gaussian bootstrap replay fails `bootstrap draws: coefficient`

### Root cause
- `gui/widgets/validation_panel.py::_done` has existed since v1.3.4 (03bcbd0) and was used with the typed verifier from
  v1.3.6 (c2308df). It **rewrote the stored record**: in every `bootstrap` and `stability` row, the canonical
  `coefficient` was replaced by a display string, using alias-prefix replacement (`v002` became `x1`, and
  `v002:v0033` became `x:v0033`).
  - The stored reproduction script replays the canonical design name, so `bootstrap draws: coefficient` FAILed.
  - The estimate was identical. The detailed `coefs` / `estimands` tables were not rewritten, so they passed.
- **Affected:** every Validation-tab bootstrap validation since v1.3.6 whose coefficient starts with an alias
  (Gaussian, binary, count, Gamma, longitudinal fixed effects). Multinomial is not affected because its coefficient is
  empty.
- **Why the kit and tests passed:** `acceptance/cases_b1.py::_replay` and every validation test called
  `ValidationRunner.execute()` and `V.export()` directly. They never ran the panel's `_done()`, the only place that
  mutated the record.
- **Severity:** P2, kept. Every Validation-tab bootstrap export carries a false FAIL, and an identity field held a
  display string.

### What changed
All changes are in `src/statexplore/discovery/validate.py` unless another file is named.

1. **R side (`R_VALIDATE`).**
   - `sx_val_coef` returns, for each coefficient, the canonical `coefficient` (the R design-column name, built from
     aliases) and a **separate** `coefficient_label`.
   - The label is the exact image of the coefficient's design identity. `sx_val_coef_parts` takes the term's
     variables in model order and matches each factor level exactly against the levels R used, counting every
     possible parse. It never uses a name pattern.
   - The label is built by `sx_val_coef_label` / `sx_val_disp` from the recorded alias map `sx_val_alias`. That map
     is new in `_setup()`, so it is embedded in every reproduction script.
   - Zero or several parses, duplicated design columns, or a missing display name -> `stop()`, so the draw fails with
     a named reason. Nothing is guessed.
   - Draw rows carry `coefficient_label`; budget and failed rows carry `""`.
2. **Record schema 4 / evidence schema 3.**
   - Constants: `RECORD_SCHEMA=4`, `COEF_DECL_SCHEMA=3`, `EVIDENCE_OF_RECORD={3:2, 4:3}`.
   - `coefficient_label` is appended to `bootstrap_coefficients.csv` and `stability.csv`. The `stability.coefficient`
     column is now canonical.
   - The record stores `coefficient_names` (the alias map).
   - `coefficient_layout_problems` reports a schema-4 record relabelled as schema 3, or labels that are missing.
3. **Consistency check in `assemble()` and `export()`.** `coefficient_identity_problems` requires:
   - one label per canonical name;
   - no duplicated (draw, coefficient) record;
   - `n_coef` equal to the number of records;
   - the draw's coefficient, label and estimate equal to those of its last record.

   Draws that never produced a fit are accepted (budget, cancelled, failed, or a producer without per-draw counts).
   A violation makes the run `failed`. A schema-4 record that violates it is refused at export (`EvidenceError`,
   nothing written).
4. **Replay script.**
   - Removed: the label recomputation and the greedy `sx_coef_display`.
   - Stability and estimands now take canonical + label from the replayed fit.
   - New check "coefficient display names: the replayed setup's recorded map equals the embedded declaration".
   - New check "coefficient identity (app files): ..." (each draw names its last coefficient record; one label per
     canonical coefficient across draws, coefficients, estimands and stability).
   - A synthetic stub setup without labels and without names gets label = canonical name. This keeps kit case D
     SUM-01..07 valid; `evidence_csv` applies the same rule to label-less kit rows.
5. **Dirty-session safety (`source()`).** The script now starts with
   `sx_rec_budget <- NULL; sx_PR <- NULL; sx_ES <- NULL; sx_val_alias <- NULL; sx_result <- NULL`. Every `exists()`
   test is also a `!is.null()` test.
6. **GUI.** `validation_panel._done` stores the record exactly as returned.
7. **Historical records (evidence schema 1/2: v1.3.6 to beta.3).** `legacy_coefficient_identity` changes the exported
   files only, never the stored record or its stored script.
   - It restores the canonical name exactly from the record itself:
     - a draw gets the name of its last coefficient record (the estimate must be identical);
     - a stability row gets the stored label of the first selecting fitted draw.
   - A row is restored only if its stored text is exactly the beta.3 relabelling (`beta3_relabel`) under the alias map
     recorded in the record's own script. `recorded_alias_map` reads that map exactly from the script's `sx_alias`
     line.
   - Any other difference refuses the export, with nothing written.
   - The manifest gains a `coefficient_identity` block.
   - **Decision:** the beta.3-layout comparison CAN be made correct from the recorded mapping without in-place
     rewriting. Evidence: test (f) below.
   - The original beta.3 ZIP is immutable. Its own script still FAILs, which is a truthful statement about its files;
     test (a) keeps this as preserved red evidence.

### Tests
`tests/test_f140_val.py`, 25 tests, all green on this branch (see "Regression runs" for counts).

**Pure:**
- identity check: unfitted draws accepted, all mismatch kinds rejected;
- `recorded_alias_map` / `beta3_relabel` exactness, including broken inputs;
- schema-3 columns.

**(a) `test_b3_man_04_exact_beta3_bundle_fails_its_own_script[direct|source]`**
- Pinned exact owner bundle: exit 1, 133 PASS / 5 NOT APPLICABLE / 1 FAIL = `bootstrap draws: coefficient`.
- Both fit-budget checks PASS.
- The canonical identity is recoverable from the bundle's own files.
- This is preserved red evidence. It passes on both code bases by design, because it asserts the failure.

**Factor / colon / interaction / adverse names (real R, B = 5 / 6 / 10):**
- Labels are `g [2]`, `h [10:00]`, `x × g [3]`, ...; there is no `v\d{3}` in any label or in the GUI tables.
- A variable literally named `v002` (alias v005) beside `x` (alias v002).
- A name with a space and non-ASCII letters (`größe x`).
- Selected-model variation across draws (x vs v002).
- Independent check: numpy least-squares refit on the exact drawn rows; every coefficient matches within 1e-8 relative.
- Replays green directly and through `source()`.

**Other families:** binomial, poisson and gamma replays are green.

**Budget-capped PARTIAL:** green, and both fit-budget checks pass.

**Multinomial negative control:**
- UNAVAILABLE is reported as NOT APPLICABLE.
- No coefficient files are written; identity and label fields are empty.
- Performance checks PASS.

**Tamper / absence**, each failing a named check:

| Tamper | Named check that fails |
|---|---|
| draw identity replaced by its display label | `bootstrap draws: coefficient` + app-file identity |
| draw label altered | `bootstrap draws: coefficient_label` |
| coefficient label altered | `bootstrap coefficients: coefficient_label` |
| stability identity replaced by its label | stability `coefficient` |
| estimate changed | `bootstrap coefficients: estimate` |
| duplicated coefficient row | `bootstrap coefficients: unique keys (app)` |
| missing coefficient row | `bootstrap coefficients: same rows` |
| alias map altered in the setup | the map-declaration check |
| file removed | `file bootstrap_coefficients.csv` |

Also: a schema-4 record altered or relabelled is refused before anything is written.

**Dirty session:** planted `sx_rec_budget`, `sx_PR`, `sx_ES` and `sx_val_alias`, then `source()`: still green.

**(f) Historical:**
- Fixture `tests/fixtures/f140_val/f140_beta3_validation.sxp`, built with the exact beta.3 code through beta.3's own
  `_done`; its builder, `PROVENANCE.txt` and `SHA256SUMS.txt` are committed next to it.
- New code exports it with its evidence schema 2 and its stored beta.3 script; one or more draws are restored.
- The replay is green directly and through `source()`.
- The same export without restoration FAILs `bootstrap draws: coefficient`, so the restoration is not vacuous.
- An altered record is refused. The record and the fixture bytes are unchanged.

**GUI (real window, Run click, real Export with the real destination dialog and consent question):**
- The stored record keeps canonical identities, and the panel shows labels and no aliases.
- Yes: runnable bundle with data; replay green directly and through `source()`.
- No: code-only, no data file.
- Cancel: nothing is written.
- Never a `.incomplete` file; the inventory equals the files on disk; consent flags are exact.

**16k Gaussian through the real panel** (`b1_replay.csv` from the kit's pinned generator, SHA checked; main|x1):

| B | direct Rscript | `source()` | checks | FAIL |
|---|---|---|---|---|
| 1 | 3.1 s | 3.1 s | 143 | 0 |
| 5 | 5.9 s | 6.0 s | 143 | 0 |

The two runs produce identical check results, and both fit-budget checks PASS.

### Red on beta.3

| What | Result | Raw output |
|---|---|---|
| Exact owner bundle, its own script (direct and `source()`) | FAIL `bootstrap draws: coefficient` | test (a) |
| Regenerated beta.3 export (beta.3 code through its own `_done`) | direct exit 1 and `source()` exit 1: 133 PASS / 5 N/A / 1 FAIL `bootstrap draws: coefficient`. The stored draw coefficient is `x:v0033` and the stability label is `x × v0033`, which is the §3 leak. | `E:\sx_v140f_work\val\red_b3_regenerated_export.txt` |
| `tests/test_f140_val.py` with `PYTHONPATH` = an exact copy of beta.3 src | 23 failed / 2 passed (the 2 passes are the evidence tests (a)) | `E:\sx_v140f_work\val\red_beta3_test_f140_val.txt` |
| Kit B1 with the strengthened `cases_b1.py` on beta.3 src | FAIL `B1.replay.direct_vs_source` / `time_bound` / `launcher_inert` (replay exit 1) | `E:\sx_v140f_work\val\kit_B1_red_beta3.txt` |
| Kit B1 on this branch | PASS 21/21; replay direct 2.97 s, `source()` 2.98 s | `E:\sx_v140f_work\val\kit_B1.txt`; evidence zip `E:\sx_v140f_work\val\kitout2\` |

Key red reasons in the beta.3 run of `test_f140_val.py`:
- The GUI record is mutated: the 16k record says `x1`, expected `v002`.
- The factor-route stability rows say `h11:00`.
- The other failures are the missing new API or schema.

### Kit (frozen) check
- `cases_b1._replay` now produces and exports the record through the **real Validation panel** (`_panel_validate_export`:
  real MainWindow, Run click, completion callback, Export button; the destination dialog returns the run folder and the
  consent question is answered Yes).
- `B1.replay.direct_vs_source` also asserts that each draw summary names the canonical design name and estimate of its
  last coefficient record.
- Check ids and the contract are unchanged (the check gained one element in its expected tuple).
- Proposed new frozen check for the integrator: `F.replay.gui_route_identity`. It would require that a bundle exported
  through the panel replays green and carries canonical identities plus separate labels in `bootstrap_results` /
  `stability` / `bootstrap_coefficients`.

### Status
**Fixed, pending verification** (independent review, plus the 100k test run alone).

## §3: internal aliases (`v0031` / `v0041`) shown as validation coefficient labels

- **Root cause:** the greedy `^(v\d{3,})(.*)$` alias match and the `:` split in `coef_display` (Python) and
  `sx_coef_display` (R), plus the panel's prefix rewrite (`x:v0033`).
- **Fix:** labels come from the exact design parse (above). Both greedy functions are removed. The results tables
  (`V.tables` -> `display_coefficients` / `_term_display`) show labels and terms in variable names for schema-4 records.
- **Surfaces audited:**
  - Validation tab tables (Bootstrap draws / stability / estimands): fixed.
  - README / summary text: does not list coefficients.
  - Audit report `.md`: status line only.
  - Audit JSON and evidence CSVs: machine-readable, canonical + label both present by design.
- **Known open:** historical records (beta.3 and earlier) are shown exactly as recorded, so their stored labels may
  still contain aliases. That follows the "records immutable, shown as recorded" rule. A display-only legend built from
  `recorded_alias_map` is possible if the owner wants it.
- **Status:** fixed pending verification for new records; historical display as recorded (owner decision whether a
  legend is wanted).

## Regression runs (exact commands; one pytest at a time)

Command: `cmd.exe /c 'E:\sx_v140f_work\t_val.bat <label> tests\<file>.py'`. Logs: `E:\sx_v140f_work\val\logs\c2_*.txt`;
the summary is `E:\sx_v140f_work\val\logs\summary2.txt`.

Final runs after the last code edit (logs `c2_*.txt`, `c3_*.txt`):

```
test_b2_val: 27 passed in 82.79s (0:01:22)
test_b3_val: 27 passed in 37.25s
test_validation: 9 passed in 9.28s
test_b2_iso_validation: 8 passed in 10.36s
test_pb_acceptance: 14 passed in 145.35s (0:02:25)
test_b3_kit: 10 passed in 44.04s
test_b2_kit: 9 passed in 53.96s
test_a7_acceptance: 9 passed, 1 warning in 26.74s
test_b2_fix: 1 failed, 38 passed in 35.50s
test_a6_val: 62 passed in 28.71s
test_a7_valid: 50 passed, 3 warnings in 53.50s
test_pb_val: 23 passed, 5 warnings in 63.16s (0:01:03)
test_v134: 35 passed, 10 warnings in 166.72s (0:02:46)
test_v135: 210 passed in 123.24s (0:02:03)
test_v136: 64 passed, 2 warnings in 185.12s (0:03:05)
test_f140_val: 25 passed in 115.08s (0:01:55)
test_v140a1 (100k deselected): 59 passed, 1 deselected, 1 warning in 92.66s (0:01:32)
test_b3_d03: 22 passed in 13.29s
test_pb_iso: 34 passed in 17.23s
test_v133: 63 passed in 145.17s (0:02:25)
test_v133_gui: 5 passed in 8.93s
test_v136_gui: 4 passed in 7.19s
test_a5_screen: 57 passed, 2 warnings in 30.09s
test_b3_docs: 1 failed, 7 passed in 4.66s
test_b2_fix (rerun after the pin fix): 39 passed
```

- `test_b2_fix` failed once in chain 2 (`test_beta2_aud_08_record_schema_is_checked_strictly`). The test used "schema 4" as its example of an unknown schema, and schema 4 is now defined. The test now uses `RECORD_SCHEMA + 1`; its intent is unchanged, and the rerun passed 39/39.
- `test_b3_docs::test_b3_docs_registers_are_reproducible` FAILS, and **not because of this change**. The beta.3 register generator `docs/v1.4.0-beta.3/make_registers.py` requires every `tests/test_*.py` file to be in the beta.3 final-evidence suite roster. Any new test file (here `tests/test_f140_val.py`, and every workstream's `test_f140_*`) makes it report "suite incomplete". The registers are owned by the integrator, so I did not touch them.
- Kit B1 (targeted): 21/21 PASS on this branch; on beta.3 src with the strengthened case, 18/21 with the 3 replay checks FAIL.
- Not run: the 100k-row test (deselected; it needs about 1550 s alone and its path changed, so the integrator should run it). The full suite was not run (by brief).


## Functions touched outside the obvious area (merge risk)
- `validate.py`: `estimand_availability`, `export`, `evidence_columns` / `evidence_csv`, `tables`, `stability_table`,
  `assemble`, `_setup`, `replay_spec`, `reproduce_script` header, `R_VALIDATE` (`sx_val_coef`, `sx_val_boot`),
  `R_REPRO_CHECKS`. New: `coefficient_identity_problems`, `coefficient_layout_problems`, `display_coefficients`,
  `recorded_alias_map`, `beta3_relabel`, `legacy_coefficient_identity`. Removed: `coef_display`.
- `gui/widgets/validation_panel.py::_done`.
- `acceptance/cases_b1.py::_replay` (+ `_panel_validate_export`).
- `tests/test_b2_val.py`: four version pins updated for the explicitly versioned schema bump (record 3 -> 4, evidence
  2 -> 3). The schema-3 / evidence-2 mapping is still asserted.
