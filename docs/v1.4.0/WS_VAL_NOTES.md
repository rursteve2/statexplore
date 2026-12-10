# Workstream VAL: v1.4.0 final corrections (B3-MAN-04, §3 validation alias labels)

Status at the integrator's time box: **PARTIALLY DONE. The code is WIP and UNTESTED.** No pytest or replay has run on
the changed code. The only checks so far: the module imports, `R_VALIDATE` and `R_REPRO_CHECKS` parse in R 4.6.2, and the
helpers were smoke-checked (see "Done so far"). There is no red/green evidence yet.

## B3-MAN-04: Gaussian bootstrap replay fails `bootstrap draws: coefficient`

### Root cause (confirmed from source and the original evidence)
- `gui/widgets/validation_panel.py` `_done()` (introduced in 03bcbd0, present since v1.3.4/v1.3.6) **rewrote the stored
  record**. For every `bootstrap` and `stability` row it replaced the canonical `coefficient` (the R design-column name,
  for example `v002`) with a display string, by replacing an alias prefix: `v002` became `x1`. The stored reproduction
  script replays the canonical name. The app's `bootstrap_results.csv` therefore said `x1` while the replay said `v002`,
  and the check FAILed although the estimate matched exactly. Detailed `coefs` / `estimands` were not rewritten, which is
  why only the draw summary failed.
- Every bootstrap validation run from the Validation tab since v1.3.6 whose coefficient starts with an alias is
  affected (Gaussian, binary, count, ...). Multinomial is not affected because its coefficient is empty.
- **Why the kit and tests missed it:** `acceptance/cases_b1.py::_replay` (and every validation test) calls
  `V.ValidationRunner(...).execute()` plus `V.export(...)` directly. That bypasses the panel's `_done()`, the only place
  that mutated the record. The kit's B1 replay therefore exported an unmutated record and reported PASS.
- §3 observation (`v0031` / `v0041` shown to users): Python `coef_display` and R `sx_coef_display` used the greedy
  regex `^(v\d{3,})(.*)$`. A factor coefficient `v003` + level `1` = `v0031` matched as the unknown alias `v0031` and was
  shown raw. Level labels containing `:` were also split wrongly, and `sx_timef<level>` leaked.
- Severity: P2 kept. Every Validation-tab bootstrap export fails its replay (a false FAIL), and the identity field holds
  a display string.

### What changed (WIP, untested), all in `src/statexplore/discovery/validate.py` unless noted
1. R `sx_val_coef` returns `coefficient_label` beside the canonical `coefficient`. The label is the exact image of the
   design identity:
   - `sx_val_coef_parts` matches the column name against the term's variables in model order and the factor levels R
     used, and counts every possible parse.
   - Zero or more than one parse, duplicated design columns, or a missing display name -> `stop()` (controlled failed
     draw, never a guess).
   - The label is built by `sx_val_coef_label` / `sx_val_disp` from the recorded map `sx_val_alias`, which is new in
     `_setup()`, so it is embedded in every reproduction script.
   - Draw rows carry `coefficient_label` (budget and failed rows `""`).
2. Record schema 4 / evidence schema 3:
   - `RECORD_SCHEMA=4`, `COEF_DECL_SCHEMA=3`, `EVIDENCE_OF_RECORD={3:2,4:3}`, `KNOWN_RECORD_SCHEMAS=(2,3,4)`.
   - `coefficient_label` is appended to `coefs` and `stability`. Stability `coefficient` is now canonical.
   - The record stores `coefficient_names` (the alias -> display map).
   - `coefficient_layout_problems()` flags relabelled or missing-label records (used in `estimand_availability`).
3. `assemble()` no longer relabels. `coefficient_identity_problems()` enforces:
   - one label per canonical name;
   - no duplicate (draw, coefficient) records;
   - `n_coef` = number of records;
   - the draw's coefficient, label and estimate = those of its last coefficient record.

   A violation makes the run `failed` with a reason. `export()` refuses a schema-4 record with an inconsistent identity
   (`EvidenceError`, nothing written).
4. Replay script (`R_REPRO_CHECKS`):
   - Removed the label recomputation and the greedy `sx_coef_display`.
   - Stability and estimands take canonical + label from the replayed fit.
   - New check "coefficient display names: the replayed setup's recorded map equals the embedded declaration".
   - New check "coefficient identity (app files): ..." (draw summary = last coefficient record; one label per canonical
     coefficient across draws, coefficients, estimands and stability).
   - A stub setup with no labels and no names gets label = canonical name. This keeps kit case D SUM-01..07 valid; the
     same rule is mirrored in `evidence_csv` for label-less kit rows.
5. GUI `_done()` no longer mutates the record (`validation_panel.py`).
6. Display (§3): `display_coefficients()` / `_term_display()` show the label as `coefficient` and terms in variable
   names in `V.tables()` (GUI results tables) for schema-4 records. Historical records are shown as recorded.
7. Historical records (evidence schema 1/2, v1.3.6..beta.3):
   - `legacy_coefficient_identity()` restores, in the **exported files only**, the canonical name of rows relabelled by
     the beta.3 tab.
   - Source of the canonical name: draw -> its last coefficient record (same estimate); stability -> the label of the
     first selecting fitted draw.
   - A row is restored only if the stored text is exactly `beta3_relabel(canonical)` under the alias map parsed from the
     record's own stored script (`recorded_alias_map`, `_r_unstr`).
   - Anything else refuses the export. The record and its stored script are unchanged, and the manifest gains
     `coefficient_identity`.
   - Decision (still to be proven by test): the beta.3-layout comparison CAN be made correct from the recorded mapping
     without rewriting anything in place. The original beta.3 ZIP stays immutable, and its own script still FAILs, which
     is a truthful result for its files.
8. `coef_display` (Python) was removed. It had no other users.

### Done so far
- Original evidence copied and extracted to `E:\sx_v140f_work\val\ev\`. Inspected:
  - Gaussian 145616: 139 checks, 1 FAIL, `bootstrap draws: coefficient`.
  - 150037: code-only, same record.
  - Multinomial a8783e: 0 FAIL, unavailable status = NOT APPLICABLE.
- `recorded_alias_map` round-trips `r_str` output (unicode, quotes, backslash, non-BMP). `beta3_relabel('v0031')` gives
  `g1` (replica). Schema-3 columns as designed (`E:\sx_v140f_work\val\s\q1.py`).
- R parse of `R_VALIDATE` and `R_REPRO_CHECKS` OK (`E:\sx_v140f_work\val\s\q2.py`).

### NOT done / next steps to resume
1. Run the existing targeted tests and fix regressions, one at a time, with `-k` where slow:
   - `tests/test_validation.py`, `test_b3_val.py`, `test_b2_val.py`, `test_a7_valid.py`, `test_pb_val.py`,
     `test_a6_val.py`, `test_b2_iso_validation.py`, `test_v135.py`, `test_v136.py` (stubs with `sx_alias`).
   - Expect fixes where tests assert the record schema (3 -> 4), evidence schema (2 -> 3) or stability `coefficient`
     being a label.
   - Check `acceptance/cases.py` case D (SUM-01 clean must still PASS), `cases_b2.py` 1503/1582 and `cases_b3.py` 935.
2. Write `tests/test_f140_val.py`:
   - (a) The exact beta.3 bundle 145616 replay (direct + `source()`): FAIL `bootstrap draws: coefficient`, preserved red
     evidence.
   - (b) Real-GUI route (window, Run click, panel Export with injected dialogs) on `b1_replay.csv` (generated by
     `cases_b1._replay` generator), 16k rows, B=1 then B=5. Direct Rscript + `source()` must give zero FAIL, and the
     replay time must be recorded. Must be RED on `E:\sx_b3_fin` code.
   - (c) Small fixtures: factor/numeric/interaction coefficients, adverse names (a variable named `v002`, spaces, colons,
     unicode, a level `09:00`), binary / count / Gamma families, B>1 with a different model selected per draw, a
     budget-capped partial run, failed draws.
   - (d) Tamper: altered coefficient, label, map in the script, a duplicated or missing coefficient row, a changed
     estimate -> named FAIL.
   - (e) The panel text shows `g [1]`, not `v0031` (red on beta.3).
   - (f) Historical: build a beta.3 GUI-mutated `.sxp` with beta.3 code (`PYTHONPATH=E:\sx_b3_fin\src`, panel
     `_done`); new code exports it -> the stored script replays PASS. A tampered record is refused, and the `.sxp` SHA is
     unchanged.
   - (g) Include-data Yes / No / Cancel: no `.incomplete`, exact consent and inventory.
   - (h) Multinomial negative control: NOT APPLICABLE, never PASS / zero.
3. Kit: change `cases_b1._replay` to obtain the record through the real ValidationPanel (Run + Export, dialogs
   injected) so `B1.replay.direct_vs_source` would catch a GUI-only mutation. Add the evidence
   "bootstrap_results coefficient == bootstrap_coefficients last coefficient". Proposed new frozen check id for the
   integrator: `F.replay.gui_route_identity`. Check ids and the contract are unchanged.
4. Optional: display aid for historical records (an alias -> name legend from `recorded_alias_map`).
5. The 100k-row test path is not touched (the export/replay generator changed, so run it alone, about 1550 s, before
   final).

## Functions touched outside the obvious area (merge risk)
- `validate.py`: `estimand_availability`, `export`, `evidence_columns` / `evidence_csv`, `tables`, `stability_table`,
  `assemble`, `_setup`, `replay_spec`, `R_VALIDATE` (`sx_val_coef`, `sx_val_boot`), `R_REPRO_CHECKS`.
- `gui/widgets/validation_panel.py::_done`.
