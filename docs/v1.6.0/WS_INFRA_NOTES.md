# WS A (infra) — v1.6.0 shared infrastructure notes

Branch `v16/infra` from `dev/v160` e475285. Requirement ids: X04 (library wiring), registration hooks, D01–D04, X01.

## Ready for others (public APIs)

- `statexplore.rbridge.locate.r_library_extra()` — path of the approved-additions library (X04).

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
