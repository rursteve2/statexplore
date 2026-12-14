# v1.5.1 workstream `store`: SX150-AUD-020 / -021 / -022 / -023 and native MI storage verification

Branch `v151/store` (from 6cb4473 = v1.5.0 build 241076d + records). Baseline reproductions ran against the pinned,
read-only `<v1.5.0 build worktree 241076d>` (241076d) with the same venv (Python 3.11.1, pandas 3.1.1, numpy 2.4.6, pyarrow 26.0.1,
PySide6 6.12.0) and the pinned R 4.6.2 / mice 3.20.0 library. Raw evidence (not committed): `evidence/work/store/redgreen/`.

## Summary

| Finding | Audit severity | Proposed severity | Status | Root cause |
|---|---|---|---|---|
| SX150-AUD-020 | P2 prov. | **P2** (confirmed, GUI-reachable) | fixed | archive wrote the internal row ids as a column `row_id` in the USER column namespace |
| SX150-AUD-021 | P2 | **P2** (confirmed, GUI-reachable) | fixed | export inserted fixed metadata names `.imp` / `.id` into the user namespace (same root-cause family as 020) |
| SX150-AUD-022 | P3 prov. | **P3** (confirmed, GUI-reachable) | fixed | availability derived from "archive bytes present", never from verification |
| SX150-AUD-023 | P3 | **P3** (confirmed) | fixed | only `ZipFile()` construction was guarded; member reads raised raw `BadZipFile` / `zlib.error` / ... |
| SX151-STORE-ADJ-01 (adjacent, new) | - | P3 | fixed | educational MI script gave a user column `.imp` / `.id` to mice, whose own long/plot data use those names |
| SX151-STORE-ADJ-02 (adjacent, new) | - | P3 (part of 022/023) | fixed | GUI Inspect / Export enabled for a set whose archive does not verify; `inspect()` / `export_set()` raised uncaught |

None of these is recorded as a known limitation in `docs/v1.5.0` (defect / decision registers, WS_MI_NOTES,
WS_MIGUI_NOTES, release notes): all are classified as **new defects**, not historical limitations.

## SX150-AUD-020: user column `row_id` collides with the internal archive index

**Reproduction on 241076d.** `PYTHONPATH=<v1.5.0 build worktree 241076d>/src python rounds/remaining/reproduce.py` ->
`{"accepted_names": ["row_id", "y"], "exception": "ValueError", "message": "cannot insert row_id, already exists"}`
(evidence `auditor_reproduce_on_241076d.json`). Native confirmation: a real mice run (`engine.run`, data
`tests/v151_store_data.py`) fails at the end of the run in `store.build` with the same ValueError (red log
`red_v150_241076d.txt`, fixture setup error). Through the GUI (Missing Data & Imputation, Run) the run is reported as
`cannot insert row_id, already exists [mi.engine.r_unavailable]`: the user sees a misleading "R unavailable" refusal and
gets no set (red GUI test message).

**Reachability / impact.** GUI: any imported dataset with a variable named `row_id` (a common name) cannot be
multiply imputed; the whole run (all chains) is computed and then discarded. No data corruption (the build fails before
anything is stored). Proposed **P2**: an approved v1.5 capability is unavailable for a legitimate, common variable name,
with a wrong reason shown.

**Root cause.** `ImputationSet._members` wrote `original.reset_index()`: the internal row-id index (named `row_id`)
became a parquet column beside the user's columns; the reader required `["row_id"] + names`. Any user `row_id` collided.

**Fix (`mi/store.py`).** New archive schema `sx-mi-set/2` for every new set: the row ids are their own member
`row_ids.bin` (int64 LE, view order) and `original.parquet` holds exactly the user's columns, so no internal name lives
in the user namespace at all (no reserved-name refusal, no renaming). Reader is version-aware: `sx-mi-set/1` archives
(v1.5.0) are read, verified and re-serialised byte-identically through the unchanged v1 path; schema 2 additionally
checks `len(row_ids.bin) == 8 n` and unique row ids. `acknowledge_review` / re-sealing keeps a set's own schema.
Forward compatibility: v1.5.0 opening a project with a schema-2 set refuses it with the typed `mi.store.schema`
("Unknown imputation set schema version. ('sx-mi-set/2')", evidence `forward_schema2_read_by_v150.txt`); v1.5.0's save
writes the stored archive bytes back verbatim, so nothing is lost.

**Adjacent routes checked.** `completed()` index name `row_id` next to a user column `row_id`: harmless (pandas keeps
column and index name separate; `frame_sha256` hashes index values + columns by name; no `reset_index()` on completed
frames anywhere in `mi/`, routes or GUI) - verified natively. R side: the mice engine (`engine.data_files` /
`setup_script`), the pooled routes (`routes._write_long` / `build_script`: `sx_imp`, `sx_rowid` + aliases) and
`r_list_script` (`.imp`, `.id`, `sx_id` + aliases) only use the app's aliases `vNNN`, so user names never reach R as
column names: no collision possible with R internals (`dat`, `method`, `pred`, `sx_*`). Parquet / pandas internal names
(`__index_level_0__`, `index`, `level_0`) and Unicode names round-trip exactly (test below).

## SX150-AUD-021: long export overwrites a user `.imp`, raises on a user `.id`

**Reproduction on 241076d.** reproduce.py -> original `.imp` = 11, 22; long export `.imp` = 1,1,2,2 and the user column
is gone (silent data loss in the exported copy); a user `.id` raises `ValueError: cannot insert .id, already exists`
(also in `export_individual`). Normal control unchanged.

**Reachability / impact.** GUI: Imputation Sets > Export (consented) for any set with a variable `.imp` or `.id`
(importable from CSV). The project and the set are not modified (confirmed: `frame_sha256(ds.raw)` and the manifest
unchanged). The exported long file silently replaces user values; the educational MI code that reads it
(`mice::as.mids(long, .imp = ".imp")`) would then pool the wrong structure. Proposed **P2** (silent data loss in a
consented export).

**Root cause.** Fixed metadata names inserted into the user namespace (`assign(**{".imp": i})`, `insert(0, ".id")`).

**Fix.** `store.export_metadata_names(user_columns)` (single authority): mice's `.imp` / `.id` unless a user column has
that exact name, then `.sx_imp` / `.sx_id` (then `.sx_imp_2`, ...), never equal to each other or to any user column.
Used by `export_long`, `export_individual` and the educational MI script (`export/edu_code_routes/mi.py`: colClasses,
`.imp == 0` filter, `as.mids(.imp =, .id =)`, notes), which derives the same names from the set's variables (= the
script's `columns`, so old stored results regenerate consistent code). The export record gets `metadata_columns`
(always) and `metadata_note` (only when a name moved); the GUI status line shows the note and the actual `.imp` name.
User columns are never renamed, dropped or overwritten; consent flow unchanged. Default (no collision) exports are
**byte-identical** to v1.5.0 (same schema-1 archive exported by both versions, `default_export_bytes_v150_vs_candidate.txt`).

**Adjacent routes checked.** Spreadsheet-safe CSV writer (AUD11-05) still prefixes formula-like TEXT headers/cells with
an apostrophe - documented v1.4 behaviour, unchanged; metadata names start with `.` and are never prefixed.
`r_list_script` / routes long files use aliases only (no collision). **SX151-STORE-ADJ-01 (new, fixed):** running the
educational MI script natively on such data failed in mice itself (`densityplot`: "factor level [3] is duplicated"),
because mice's own long/plot data use `.imp` / `.id`. `rsafe.Names(syntactic_only=True)` (used only by the mice script)
now aliases `MICE_RESERVED = {".imp", ".id"}` like any non-syntactic name (`imp_col`, `id_col`); scripts for data
without these names are byte-identical.

## SX150-AUD-022: damaged set advertised as replayable until `get`

**Reproduction on 241076d.** reproduce.py -> `replay_status` = `{"available": true, ...}` for bytes `b"not a zip"`
while `get` refuses `mi.store.integrity`. Native: a copy of a GENUINE v1.5.0 project (fixture below) with the archive
mutated and the trust root unchanged, opened with `Project.open` and with `MainWindow.open_project`: the historical
pooled result shows "Replay: available (the imputation set is stored)" for all four damage cases (member checksum,
flipped compressed byte, changed trust root, not an archive); the sets table (which calls `get`) shows "unreadable"
- the two GUI views contradicted each other. Inspect / Export stayed enabled; clicking them raised an uncaught
exception (MIRefusal or, for the CRC case, raw BadZipFile = AUD-023).

**Reachability / impact.** GUI history view, sets actions; API `replay_status`. No data change; misleading status and
an unhandled exception on a damaged project. Proposed **P3**.

**Root cause.** `ProjectSets.replay_status` returned `available: True` whenever archive bytes existed.

**Decision: lazy, verify-before-advertise (bounded).** `Project.open` stays a table read (a damaged set never blocks
opening the project or its other history). Every use verifies once: `get` runs the full fail-closed `from_bytes` check
against the trust root (bounded by `ResourceLimits`: 512 MiB archive, 1 GiB per member); `replay_status(set_id,
limits)` calls `get` and reports `available: True, verified: True` only after success, otherwise `available: False,
verified: False, capability_id, reason, recorded_status, manifest_sha256`. The outcome is cached per archive bytes
(success in `_cache`, refusal in `_refused` keyed by the archive object and the limits). Eager validation at open was
rejected: it would make opening cost proportional to all archives and would add a failure mode to opening. The GUI
already verified each set on every sets-table refresh in v1.5.0, so the cost is unchanged. History is kept: the entry
and its result stay in the project and are saved back byte-identically (tested); nothing is deleted or rewritten.
GUI (`gui/pages/missing_data.py`): history shows "Replay unavailable [mi.store.integrity]: <reason> The stored values
below are shown unchanged."; Inspect / Export are refused with the integrity id and reason (deletion of a damaged set
stays possible); `inspect()` / `export_set()` re-check and refuse with the reason instead of raising (ADJ-02).

## SX150-AUD-023: member CRC error raises `BadZipFile` instead of a typed refusal

**Reproduction on 241076d.** reproduce.py -> `{"exception": "BadZipFile", "message": "Bad CRC-32 for file
'manifest.json'"}`. Native cases on both a v1.5.0 schema-1 archive and a native schema-2 archive: CRC field changed
(manifest / parquet / imputation member) -> BadZipFile; flipped compressed byte -> BadZipFile or
`zlib.error: invalid distance too far back`; truncated member -> BadZipFile; unsupported method -> NotImplementedError;
encryption flag -> RuntimeError (red log). `from_bytes` only guarded `ZipFile()` construction.

**Fix.** `from_bytes` reads the container in `_read_container`; CRC / truncation / decompression / unsupported-method /
encryption / malformed header and malformed member-record errors are mapped to `MIRefusal("mi.store.integrity",
"damaged archive (<type>: <message>)")`. `_assemble` additionally maps IndexError / AttributeError / OSError /
NotImplementedError / pyarrow `ArrowException` of a malformed self-consistent member. The manifest's member inventory
must be a dict of dicts. Nothing partial is kept (from_bytes is pure; `ProjectSets.get` caches only a verified set).
Damaged data are never poolable (no set object exists).

## Tests (new files; all `pytest.mark.r`, native mice / R / Qt offscreen)

`tests/test_v151_store.py` (36 tests incl. parametrisations), `tests/test_v151_store_gui.py` (4 tests),
data `tests/v151_store_data.py`, fixture `tests/fixtures/v151/store_v150_format3/` (generator `make_fixture.py`, run
with the RELEASED 241076d source: seed 15120 data / 15121 plan, m = 3, maxit = 3, pooled lm; `project.sxp`;
`expected.json` = identities recorded by v1.5.0 itself; synthetic data only, no local user path).

Node ids (test_v151_store.py unless noted):
- 020: `test_SX150_AUD_020_user_row_id_native_set_is_built_sealed_saved_reopened_and_exported`,
  `test_SX150_AUD_020_cancelled_set_with_reserved_names_stays_incomplete_after_save_and_reopen`,
  `test_SX150_AUD_020_reserved_internal_and_unicode_names_round_trip_exactly`,
  `test_SX150_AUD_020_v150_format3_project_opens_without_downgrade_and_keeps_its_archive`,
  `test_SX150_AUD_020_positive_control_older_projects_open_unchanged_without_dropped_data` (positive control, green on both)
- 021: `test_SX150_AUD_021_long_export_never_overwrites_user_imp_and_accepts_user_id`,
  `test_SX150_AUD_021_metadata_names_are_collision_free_for_every_combination`,
  `test_SX150_AUD_021_native_individual_and_long_exports_preserve_every_user_value`,
  `test_SX150_AUD_021_educational_code_pools_the_collision_free_long_export_in_fresh_r`
- 022: `test_SX150_AUD_022_project_open_never_advertises_replay_for_a_damaged_set[member_checksum|flipped_byte|trust_root|not_an_archive]`,
  `test_SX150_AUD_022_positive_control_intact_copy_is_verified_and_available`,
  `test_SX150_AUD_022_in_memory_table_with_invalid_bytes_is_not_available`
- 023: `test_SX150_AUD_023_damaged_zip_members_are_typed_refusals_with_no_partial_state[<case>-<member>-<v150_schema1|native_schema2>]` (20),
  `test_SX150_AUD_023_auditor_stored_member_crc_case_is_a_typed_refusal`
- GUI (test_v151_store_gui.py): `test_SX150_AUD_022_gui_damaged_set_history_kept_replay_unavailable_and_actions_refused[member_checksum|flipped_byte]`,
  `test_SX150_AUD_022_gui_positive_control_intact_copy_is_available`,
  `test_SX150_AUD_020_021_gui_full_flow_with_reserved_user_names` (freeze, plan, real run, pooled lm, save, reopen, consented export)

**Independent oracles.** (1) the seeded generator `tests/v151_store_data.frame` for every observed cell, user name and
row order; (2) a plain-Rscript native replay of the set's chains (fresh R process, mice called directly) for every
imputed cell of every completed / exported table; (3) Python `zipfile` / `zlib` / `pyarrow.parquet` read directly (what
the archive holds; that each damaged archive really raises the stated low-level error, and that the intact one does
not); (4) a genuine v1.5.0 project and the identities v1.5.0 recorded for it (`expected.json`: manifest SHA-256,
original SHA-256, completed-data SHA-256s, pooled q-bar); (5) `mice::as.mids -> with -> pool` in a fresh Rscript
compared with the app's pooled record under the unchanged PF15 `closed_form` tolerance (rel 1e-9); (6) hand-written
expected CSV bytes for the auditor's synthetic boundary.

**Red / green.** Red on 241076d (`PYTHONPATH=<v1.5.0 build worktree 241076d>/src`, tests from this branch):
40 tests, 34 failed + 4 errors, 2 passed (the two positive controls for old projects and the GUI intact copy);
every failure is the finding itself (`cannot insert row_id`, overwritten `.imp` bytes, `available: True`,
raw `BadZipFile` / `zlib.error` / `NotImplementedError` / `RuntimeError`, missing `export_metadata_names`, missing
`verified` key). Green on candidate: 40 passed. Files: `red_v150_241076d.{txt,xml}`, `green_candidate.{txt,xml}`,
auditor probe `auditor_reproduce_on_{241076d,candidate}.json`.

**Positive controls.** Default exports byte-identical to v1.5.0; normal-column export keeps `.imp` / `.id`; intact
v1.5.0 project: verified, `to_bytes()` reproduces the stored archive byte for byte, pooled values unchanged; all 13
older project fixtures (v1.0, v1.3.4, v1.4 alpha/beta) open read-only and save-as format 2 with every result, variable
and data row.

## Native MI storage verification (Outstanding_Verification_and_Acceptance.md)

Covered natively (real mice 3.20.0 sets): sealed sets with names `row_id`, `.imp`, `.id`, `größe` (+ pandas / pyarrow /
R-internal names and Unicode in the synthetic round trip); original data hash preserved (`original_sha256`, project
`frame_sha256(ds.raw)` unchanged through save / reopen / export); original / individual / long exports with explicit
consent, identical values (generator + native replay) and stable row identity (row ids 0..n-1 = dataset rows),
repeated export byte-identical, numeric (`stufe` 1/2/3) and text (`.id`) categories incl. imputed cells; cancelled set
stays incomplete and non-poolable through save / reopen; corrupt member / manifest / trust root / container (020-023
tests); no replay availability before validation; historical result kept and viewable, tombstone path (existing
`test_v150_mi_store` delete test); size limits, decompression bound, atomic write with simulated disk-full / replace
failure, autosave / recovery / migration-on-copy backup (existing `test_v150_mi_store.py`, `test_v150_migui_persist.py`,
`test_w1_09_persistence.py`, all run green below). v1.5.0 format 3 (genuine fixture) and v1.0 / v1.3.x / v1.4.x format
1/2 projects open with no silent downgrade or dropped data. Not done here: a real disk-full device (simulated only, as
in v1.5.0) and a real-display (non-offscreen) GUI run - kit / integrator.

## Existing tests run for every changed module (candidate tree)

pyarrow 26.0.1 and PySide6 6.12.0 confirmed in the venv; every run had native R. Counts from junit:
- MI store / engine / GUI / persistence: `test_v150_mi_engine.py test_v150_mi_store.py test_v150_migui_gui.py
  test_v150_migui_persist.py test_v150_migui_pf15.py test_v150_migui_store.py test_v150_migui_plan_gui.py
  test_v150_migui_sens.py` -> 51 passed, 0 failed, 0 skipped.
- educational code (`edu_code_routes/mi.py`, `rsafe.py`): `test_v150_docs.py test_v150_rcode_adverse.py
  test_v150_rcode_routes.py test_v150_rcode_static.py test_v150_teach_library.py test_w1_09_interface.py` -> 1072 passed,
  0 failed, 0 skipped.
- GUI / project persistence (Parquet + Qt): `test_gui.py test_acceptance_workflow.py test_r_engine.py test_project.py
  test_w1_09_persistence.py` -> 57 passed, 0 failed, 0 skipped (incl. the 15 pyarrow and 2 Qt persistence tests that were blocked in the audit environment).

## Files touched outside `mi/store.py` (merge risk)

- `src/statexplore/gui/pages/missing_data.py` (`_refresh_sets`, `_sync_sets`, `inspect`, `export_set`, `show_result`:
  replay status with limits, verified-only actions, status line) - shared with any MI GUI workstream.
- `src/statexplore/export/edu_code_routes/mi.py` (`for_plan`, app-bound branch only) and
  `src/statexplore/export/edu_code_routes/rsafe.py` (`MICE_RESERVED`, `Names._sym` for `syntactic_only`) - teaching /
  edu-code area. Output for data without `.imp` / `.id` columns is unchanged.
- No change to worker.R, packages.lock.json, ATA contracts, kit, version, registers, README, release notes.

## Owner decisions / residuals

- (Non-blocking, decision recorded as integrator default) All NEW sets are written as `sx-mi-set/2`, also when no
  `row_id` column exists. Alternative: write schema 1 when no collision (keeps v1.5.0 able to read most new sets). Chosen
  for one current layout and because v1.5.0 refuses schema 2 with a typed `mi.store.schema` and preserves its bytes.
- `replay_status` result dict gains `verified` (and `recorded_status` on refusal); callers outside this repo: none.
- Residual: the project table's `status` column is not covered by the trust root (unchanged); availability and the
  displayed status now come from the verified manifest.

## Proposed kit / ATA checks

- Kit (G15/MI): open a damaged copy of a format-3 project on the real display: history shows "Replay unavailable
  [mi.store.integrity]", sets table "unreadable", Inspect / Export refused with the id; intact copy "Replay: available".
- Kit: consented long export of a set with user columns `row_id`, `.imp`, `.id`: columns `.sx_imp, .sx_id, <user>`, the
  status line names the moved metadata columns, `export_record.json` has `metadata_columns`.
- ATA: no shape change for inherited analyses (no analysis output touched). MIGUI-K06 default `.imp` / `.id` unchanged.
