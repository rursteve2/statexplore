# WS A (infra) — v1.6.0 shared infrastructure notes

Branch `v16/infra` from `dev/v160` e475285. Requirement ids: X04 (library wiring), registration hooks, D01–D04, X01.

## Ready for others (public APIs)

- `statexplore.rbridge.locate.r_library_extra()` — path of the approved-additions library (X04).
- Registration hooks: one module per workstream, `src/statexplore/extensions/ws_<name>.py` — see
  `docs/v1.6.0/EXTENDING.md` (ANALYSIS_SPECS, CAPABILITIES, NEW_KEYS, PREDICTION_KEYS, TYPED_KINDS, VIZ_ADAPTERS,
  SIM_IDS, TEACHING_ROUTES, EDU_CODE_ROUTES, REFUSALS, UI_REFUSALS, GUI_PAGES).
- Typed refusals: `statexplore.core.refusals.Refused(id, detail)`, `Flag(id, detail)`, `lookup(id)`.
- Typed schema 0.12: `statexplore.core.typed_result.TypedKind(adapter, metadata)`, `SCHEMA_012`.

## X04 — extra R library wiring (OWN-160-05)

**Contract pinned (PACKAGES.md §4).** `STATEXPLORE_R_LIB_EXTRA`, default `<repo>/r/library_v160` (source) or `rlib`
(frozen, where the build already merged it). Library order inside the worker is `[baseline, extra, R]`: R reads
`R_LIBS` at start-up (also under `--vanilla`) and `worker.R` then prepends `STATEXPLORE_R_LIB`. worker.R is unchanged
(SHA d7fe1f46…, ATA `WORKER_R_PIN`); `r/packages.lock.json` unchanged (`BASELINE_LOCK_PIN` 812edbf6…).

**Implementation.**
- `rbridge/locate.py`: `DEFAULT_R_LIB_EXTRA`, `ADDITIONS_LOCK`, `r_library_extra()`, `r_libs_env(existing, extra)`.
- `rbridge/worker.py:RWorker.start`: `R_LIBS = extra (+ any R_LIBS already set)`, computed after `extra_env` so a caller
  can point `STATEXPLORE_R_LIB_EXTRA` at another library. The R console worker uses `RWorker` and inherits this.
- `rbridge/package_manager.py`: `_rscript` sets `R_LIBS` the same way; `inventory()` lists the extra library and
  classifies it as `core`, so a user cannot install a second GLMMadaptive into the user library (existing core rule).
- `packaging/build.py`: `merge_extra_library()` copies `r/library_v160` into `rlib/` after the baseline. It stops the
  build when a package exists in both libraries, when the on-disk set/versions differ from
  `r/packages_v160_additions.lock.json`, or when the lock exists without the library. The bundle lock
  `rlib/packages.lock.json` is regenerated over both libraries (build output only; expected 159 entries).
- New file `r/packages_v160_additions.lock.json` (GLMMadaptive 0.9-9, ZIP SHA-256 66438956…), as specified in
  PACKAGES.md §4. The integrator had created `rlib_v160` but not this file.

**Note.** `packageVersion()` formats the version as `0.9.9`; the worker's provenance (`versions`) therefore records
`GLMMadaptive: 0.9.9`, while DESCRIPTION/lock say `0.9-9`. Kit checks should compare with `package_version()` semantics.

**Tests** (`tests/test_v160_infra_x04.py`, 8 passed): pins of worker.R and baseline lock; additions lock content and no
overlap with the baseline lock; default/override of the extra library; build merge positive + 3 adverse refusals;
GLMMadaptive loads in a fresh source-run worker without warnings with `.libPaths()` = `[baseline, extra, …]` and lme4 /
jsonlite resolved from the baseline; adverse masking control (extra library with a fake `jsonlite 0.0.1` does not mask
the baseline jsonlite); package manager classifies GLMMadaptive as core.
Existing tests run: `test_console_packages.py` 8 passed, `test_alpha3_audit22.py` 33, `test_a5_integrity.py` 41,
`test_f140_iso.py` 11.

**ATA extension spec for the kit workstream (K)** — not implemented here (ATA contracts are frozen for this ws):
1. `qa/ata_adapter/reference/runtime/Approved_R_Package_Additions_1.6.0.csv` = the 14 rows of
   `Approved_R_Package_Additions_1.5.0.csv` + `GLMMadaptive,0.9-9,v1.6.0 S07/X04 (owner D1): AGHQ GLMM routes L04/L05/L10`.
2. `ADDITIONS_PIN_160` = SHA-256 of that CSV.
3. `CANDIDATE_160 = '1.6.0'`; `INVENTORY_160` from `reference/runtime/build_inventory.py` run on the REAL frozen build;
   `INVENTORY_PIN_160`, `INVENTORY_BOUND_160`; `RULE_CANDIDATE_160 = 'CANDIDATE_INVENTORY_1.6.0'` added to
   `RULES`/`CANDIDATE_RULES`; a branch in `rule_files()`; `RULE_CURRENT = RULE_CANDIDATE_160`.
4. Keep `BASELINE_LOCK_PIN`, all 1.5.x pins/inventories/rules; bump the adapter version (e.g. 0.11.0).
5. New tests: additions CSV == pin; inventory == lock + additions; an addition naming a baseline package refuses; an
   extra or missing package folder refuses; old 1.5.x archives still replay under their rules. Rerun
   `test_v090.py`, `test_x16.py`, `test_x18.py`, `test_x144.py`, `test_v0100.py` and the 1.5.x adapter tests.
6. The ATA source pilot sets `R_LIBS=rl` explicitly (`controller/adapter.py` L414): for a 1.6.0 source pilot the
   candidate tree's `r/library_v160` must be reachable (the worker now prepends it to any R_LIBS it inherits).

## Registration hooks and typed schema 0.12

**Contract pinned.** WS_BIND_NOTES §6 lists the shared hotspots. Every one except `MixedSpec` (a dataclass, owned by
E) now has an extension point. Decision: per-workstream modules `extensions/ws_<name>.py`, discovered by
`pkgutil`, merged in module-name order, every contributed key must be new (fail closed, `ExtensionError`).

**Typed schema decision (deviation from a literal "bump to 0.12").** Only the NEW kinds write
`sx-typed-result/0.12`; inherited kinds keep the unchanged 0.11 layout and label. Reasons: (1) their layout did not
change, and the accepted rule (`test_alpha3_audit16/18`) is "a schema bump only for a layout change"; (2) relabelling
all records 0.12 would make v1.5.1 refuse records it can read correctly; (3) existing tests/fixtures pin 0.11 as current
(`test_b3_c23.py` L243, layout fingerprints) and may not be edited. Older-app-refuses-newer holds for every 0.12 record
(v1.5.1 `READABLE_SCHEMAS` lacks it — test reads the baseline source from git). 0.12 is appended LAST to
`READABLE_SCHEMAS` because existing tests pin `READABLE_SCHEMAS[0] == TYPED_SCHEMA`.

**Implementation.** `extensions/__init__.py` (discovery, `extend_dict/extend_list`, `PageEntry`, `sections()`),
`extensions/ws_infra.py` (D01–D04 refusal ids), `core/refusals.py`; consumers: `analysis/builders.py` (SPECS),
`core/registry.py` (NEW_KEYS, PREDICTION_KEYS, `_typed_table()` for CAPABILITIES, UI_REFUSALS, `refusal_id`
fallback), `core/typed_result.py` (`TypedKind`, `ext_kinds()`, `_typed_record_012`, `_verify_012`, `_facts(metadata)`),
`viz/payload.py` (`_adapters()`), `teaching_library/schema.py` (SIM_IDS), `teaching_library/routes.py`
(`all_routes`), `export/edu_code_routes/__init__.py` (`_routes`), `gui/main_window.py` (SECTIONS, PANEL_PAGES, pages).

**Tests** `tests/test_v160_infra_hooks.py` (9 passed): discovery; dict/list merge + collision refusals (inherited and
cross-module); import-time hooks refuse callables; unknown hook attribute refused; GUI section insertion/anchors;
all 20 roster D-ids resolvable via `registry.refusal_id`; ws modules import-light (fresh interpreter); 0.12 kind
writes 0.12, verifies, metadata wording tolerated, edited facts refused, wrong-schema pairings refused; inherited keep
0.11; v1.5.1 cannot read 0.12.
Existing tests run (all pass): test_w1_registry 10, test_w1_01_contracts 53 (+6 skipped, parametrised "mu exists only
for the one-sample test", same on baseline), test_alpha3_audit16 6, test_alpha3_audit18 10, test_b3_c23 30,
test_v150_carry_a08 12, test_v150_fix_a08 4, test_v150_teach_library 832, test_v150_teach_sim 94, test_a6_gui 22,
test_v150_rcode_static 114, test_v150_rcode_routes 84 (+1 skipped), test_v151_routes 37, test_a4_viz 27, test_a6_viz 18.

**Merge risk.** One-line insertions in the shared files listed above; they are the last edits anyone needs there.
