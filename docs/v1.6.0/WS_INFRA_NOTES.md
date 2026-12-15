# WS A (infra) — v1.6.0 shared infrastructure notes

Branch `v16/infra` from `dev/v160` e475285. Requirement ids: X04 (library wiring), registration hooks, D01–D04, X01.

## Status summary

| Item | Status | Commit |
|---|---|---|
| X04 extra R library wiring (OWN-160-05) | DONE (ATA extension specified for K, not implemented) | a137b87 |
| Registration hooks + typed schema 0.12 + typed refusals | DONE (MixedSpec stays owned by E) | 6d0c050 |
| PF105 / PF106 fixtures (oracle before app) | DONE | 9b09337, ea5018f |
| D01 lineage DAG + GUI | DONE | e54bc2b |
| D02 scoring + GUI | DONE (tab instead of new sidebar workspace, see D02) | e54bc2b |
| D03 inspector + reshape + GUI | DONE | c9ad3a9 |
| D04 centring | DONE | e54bc2b (code), 0f7e81a (tests) |
| X01 INT-151-07/08 | PARTIAL: new profile, corrected new texts, notices DONE; inherited export default unchanged (NEEDS-OWNER CF-01); collapsed-level notice not yet shown in the MI workspace | 28acd73 |

All new tests: `cmd.exe /c 'E:\sx_v160_work\t_infra.bat all160 tests\test_v160_infra_x04.py tests\test_v160_infra_hooks.py
tests\test_v160_infra_d01.py tests\test_v160_infra_d02.py tests\test_v160_infra_d03.py tests\test_v160_infra_d04.py
tests\test_v160_infra_x01.py tests\test_v160_infra_gui.py'` → **79 passed** (R tests included, none skipped).

## Ready for others (public APIs)

- `statexplore.rbridge.locate.r_library_extra()` — path of the approved-additions library (X04).
- Registration hooks: one module per workstream, `src/statexplore/extensions/ws_<name>.py` — see
  `docs/v1.6.0/EXTENDING.md` (ANALYSIS_SPECS, CAPABILITIES, NEW_KEYS, PREDICTION_KEYS, TYPED_KINDS, VIZ_ADAPTERS,
  SIM_IDS, TEACHING_ROUTES, EDU_CODE_ROUTES, REFUSALS, UI_REFUSALS, GUI_PAGES).
- Typed refusals: `statexplore.core.refusals.Refused(id, detail)`, `Flag(id, detail)`, `lookup(id)`.
- Typed schema 0.12: `statexplore.core.typed_result.TypedKind(adapter, metadata)`, `SCHEMA_012`.
- D01 lineage: `Dataset.add_derived(spec, measure, *, confirmed, cancel, extra)`, `Dataset.preview_derived(spec)`,
  `Dataset.rederive(name, spec=None, *, confirmed)`, `Dataset.lineage_status(name)`, `Dataset.require_current(names)`
  (call it before any new fit on derived inputs; `analysis.framework.validate` and `analysis.mixed.validate` already
  do), `Dataset.check_new_name(name)`, `ds.lineage` (`core.lineage.Lineage`: `node(name)`, `history(name)`,
  `columns_digest`, `mask_digest`).
- D02 scoring: `core.scoring.ScaleDefinition.from_simple(name, dict, subscales=)`, `.from_dict/.to_dict/.digest()`,
  `score(defn, ds.analysis_column, subscale) -> ScoreResult(scores, audit, flags)`, `register_definition(ds, defn)`,
  `definition(ds, name, version)`, `score_to_variable(ds, defn, out_name, subscale=, confirmed=)`. R09/R10 (B) should
  consume stored definitions and their items/directions from here.
- D03: `core.structure.TimeCoding(kind, units, origin, levels)`.encode(col), `LongToWideSpec`, `long_to_wide(ds,
  spec, confirmed=)`, `restore_long(wide_ds)`, `ReshapeSpec(..., absent=, time_coding=)`; inspector
  `analysis.structure_checks.inspect(ds, person, time, values, group=, nested=, coding=)`, `check_nesting`,
  `connected_components(ds, a, b)` (E/F/C: use these for crossed designs and repeated-measures eligibility).
- X01 report precision (single authority `core.numfmt`): `p_report(p, alpha=, log10_p=, status=, style=)` for every
  NEW interpretation / report / export text (statuses ok / missing / nonestimable / not_computed), `p_apa(p, alpha=)`,
  `p_text_misleading(text, p, alpha=)`, `REPORT_PROFILE`, `legacy_profile(acknowledged=True)` (yields
  `LEGACY_WARNING`, which must be shown). Read-time notices for any stored result:
  `analysis.read_time_notices.notices(result)` (already used by result view / PDF, Word, Excel, teaching render);
  `collapsed_level_notices(manifest, original)` for imputation sets.
- D04 ops (derived variables): `group_mean`, `center_grand`, `center_within`, `between_grand` with params
  `{group, eligible: [filter dicts], weight: observation|person}`; `reverse` `{min, max}`.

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

## D01 — derived-variable lineage DAG

**Contract pinned** (CONTRACTS §1 D01 + this note):
- Node `{node_id, name, version, op, params, source_ids, source_nodes, source_digest, output_digest, row_map,
  sample_digest, created (UTC), confirmed_by_user, label, app_version, schema "sx-lineage/1", supersedes, extra}`;
  `node_id` = SHA-256 prefix of the canonical node JSON (an edited node is refused on load).
- Digests use the documented layout `sx-lineage-digest/1` over the row-id vector (raw index) and the ANALYSIS values
  of the sources (user-missing → missing), so an independent oracle can recompute them (PF105 README).
- Status = STALE when the source digest differs now, a derived source was re-derived/removed (node id), a source is
  itself stale, or the stored values differ from the node's output digest (e.g. recomputed differently on reopen).
  Never refreshed: `rederive` is the only way to a new version; `undo` returns to the previous version.
- Stale or sample-stale variables are refused in `framework.validate` / `mixed.validate`
  (`d01.derive.stale_source`, `d04.center.stale_sample`). Results are immutable records and keep their values.
- Names: NFC + strip + casefold compared with reserved `.imp .id .sx_imp .sx_id row_id` + worker/export metadata
  `sx_row sx_rowid sx_split sx_imp`, every variable name and display name; numeric-looking names, empty names and
  control characters refused. Colliding with an imported variable → `overwrite_source`; with a derived → `reserved_name`.
- Closed op list → `free_formula` (also text in a recode map, which previously escaped as a raw ValueError).
- Cycles only arise from re-deriving with new inputs → `d01.derive.cycle` (path in the detail).
- Cancellation: `cancel()` polled after computing and before installing → `d01.derive.cancelled`, nothing installed.
- Persistence: project format **4** (meta key `v160`, schema `sx-project-v160/1`) only when lineage / scale
  definitions / reshape provenance exist; otherwise 2/3 unchanged. v1.5.x refuses format 4 ("newer version"); this
  version refuses format > 4, an unknown v160/lineage schema, unknown node fields and edited nodes (never strips).
  Saving over an older-format file writes `<name>.v<old>-backup.sxp` first (existing mechanism). Atomic save unchanged.
  Legacy derived variables (no node) show as "untracked"; opening/saving an old project adds no nodes.

**Implementation.** `core/lineage.py` (new), `core/dataset.py` (`DerivedRefused`, `check_new_name`,
`_prepare_derived`, `preview_derived`, `add_derived` kwargs, `rederive`, `lineage_status`, `require_current`, undo of
`rederive`/lineage pointers, `_dependents` via `spec_inputs`), `core/derive.py` (new ops, `DeriveRefused`,
`eligible_mask`, `derive_flags`), `core/project.py` (format 4, `v160_payload`, `restore_v160`),
`rbridge/codegen.py` (R twins; helper block emitted only when a v1.6.0 op is present so all other scripts are
byte-identical; `_filter_cond` extracted from `_filter_r` with identical output), `analysis/framework.py`
(`_require_current`), `analysis/mixed.py` (one call).
**GUI:** Dataset Explorer > Derived & Filters: every new derived variable goes through `ConfirmDeriveDialog`
(preview of sources/result, counts, flags; confirmation recorded); `Lineage…` button opens `LineageDialog`
(version, op, sources, status + reasons, confirmed, created, history; explicit "Re-derive selected (new version)" with
preview/confirm and project-switch guard). Stale variables are marked in the list. DeriveDialog offers reverse and
the D04 ops.

**Tests** `tests/test_v160_infra_d01.py` (14 passed, incl. R twin): numpy recomputation of all inherited ops + reverse
(CF); node fields and source digest = PF105 oracle digest; adverse names from `adverse_names.json` (reserved, NFD,
numeric-looking, empty, existing source); free formula; cycle; stale detect / not refreshed / refused in
`validate` / undo / rederive v2; re-derived source → dependents stale, results unchanged; cancel; format-4 round trip;
plain project stays format 2; newer/unknown/edited payload refused; recomputation difference on reopen → stale;
crash during save leaves the file byte-identical and a `.v2-backup` is written on upgrade; R twin == Python for
reverse and all D04 ops (CF). Existing tests run: test_project 10, test_export 4, test_backward_compat 5,
test_v150_migui_persist 2, test_v151_store 36, test_pb_iso 34, test_analyses -k derived 1, test_v140a1 + test_mixed
72 — all pass.

## D02 — questionnaire scoring

**Contract pinned** — module docstring of `core/scoring.py` (identical to the PF105 oracle docstring). Decisions:
- `min_answered` proportion uses the per-respondent denominator k_i: need = ⌈p·k_i − 1e-12⌉ (guard against
  0.6·5 = 3.0000000000000004).
- A plain `sum` under `min_answered` is refused (not comparable); use mean or prorated sum.
- Weights: all items or none (`weights_implicit`); a weight must be > 0 (zero would delete an item).
- Structural codes are matched on analysis values; a structural code that the source declares user-missing is refused
  (both twins see it as missing). Structural codes may not lie inside the valid range.
- Ordinal items: explicit map by exact text category id; NFC/NFD spellings are distinct ids; the reverse flag is
  refused on mapped items (the map itself states the direction).
- Flags (never refusals): out_of_range, zero_answered, structural_item, zero_variance_item (scored sample),
  all_missing_item, inconsistent_scoring.
- Definitions are immutable and versioned per scale name (`ds.scales`); an identical definition is not stored twice;
  scores are derived variables (op `scale_score`) whose node `extra` holds scale, version, definition digest, subscale.

**GUI:** Dataset Explorer > **Scale scoring** tab (`gui/pages/scale.py`): items with range / reverse / weight /
structural codes / category map, rule, minimum, aggregate, structural rule, subscales; "Preview audit" (row-level
audit table, counts, flags, refusal ids) then "Confirm and create scores" (stores the version, creates total and
subscale scores, checks all output names first, project-switch guard).
**Deviation:** the roster names a new "Scale Development" workspace. Adding a sidebar section breaks the inherited
inventory pins `tests/test_gui.py:29` and `tests/test_acceptance_workflow.py:47` (`len(SECTIONS) == 19`), which I may
not edit. The page is therefore a Dataset Explorer tab now; promoting it is one `GUI_PAGES` entry in
`extensions/ws_infra.py` once the integrator supersedes those two pins (needed anyway for B/C/D workspaces).

**Tests** `tests/test_v160_infra_d02.py` (15 passed, incl. R twin): all 8 PF105 definitions vs the hand-scoring
oracle (scores CF; k, k_i, a_i, counts, item lists, reasons EXACT); flags vs oracle; 10 refusal cases; versioning and
lineage binding (output digest = oracle `output_D5`); ordinal ids incl. NFD and undeclared category, text source
digest = oracle; structural-code/user-missing refusal; R twin == Python for all 8 definitions.
`tests/test_v160_infra_gui.py` (4 passed): confirm preview installs nothing; lineage panel stale → re-derive v2;
DeriveDialog D04 params; scale tab preview/confirm/refusal; explorer tab present.

## D03 — longitudinal inspector and reshape

**Contract pinned.**
- Time coding is explicit: `numeric` (units required), `datetime` (units seconds/minutes/hours/days/weeks — months and
  years refused as not fixed-length; ISO origin), `ordered_visit` (levels listed in order; numbers compared by value),
  `occasion_index` (allowed only when the observed times are equally spaced, else `d03.time.equidistant_substitution`).
  An empty / "row_order" time or empty `time_values` → `d03.time.row_order_inferred`.
- long → wide: declared person key (composite allowed; with a group and reused local ids, nesting must be declared,
  else `d03.keys.ambiguous_nesting`), time, values, optional time-constant `keep` (must be constant within person).
  Rows without key or time are refused (`d03.reshape.invalid_spec`). Duplicate cells refused
  (`d03.reshape.duplicate_cell`) unless aggregation mean/first/last is declared (recorded with the count). Uses the
  analysed rows (filters applied; recorded as `source_filtered`). Persons in order of first appearance; time columns
  sorted by the coding (ordered visits: every declared visit is a column, even if empty).
- Missing visit = cell with a row and a missing value; absent = no row. Absent cells are recorded in the provenance and
  `restore_long` / `wide_to_long(absent=...)` never recreate them → exact round trips both ways.
- Provenance (`sx-reshape/1`): op, key, time, coding, values, keep, aggregation, column map, times, absent cells,
  source row count, source content id, created (UTC), user confirmation; kept in `Dataset.provenance` and in the source
  options; a dataset with provenance saves as project format 4.
- Inspector reports only: key kind (globally unique / nested reused / reused undeclared + note), persons, local ids
  reused, duplicate cells and ties, singletons, irregular gaps and range, empty declared visits, missing visits per
  value, absent cells against the declared schedule, persons with ≥ 2 observed values; crossed components by
  union-find.
- Inherited `wide_to_long` output is unchanged except: empty `time_values` refused; optional `absent`; provenance added.

**Implementation.** `core/structure.py` (TimeCoding, LongToWideSpec, long_to_wide, restore_long, wide_to_long
extension), `analysis/structure_checks.py` (new), `gui/longitudinal_dialogs.py` (new), `gui/pages/mixed.py` (button
"Inspect / long → wide…" + `_inspector`, same isolation pattern as the inherited reshape).
**GUI:** Mixed & Longitudinal Models > Data structure > "Inspect / long → wide…": declare key/group/nesting, time and
coding, values and duplicate policy; Inspect report; long → wide preview + confirmation → new unsaved project.

**Tests** `tests/test_v160_infra_d03.py` (8 passed): long → wide vs oracle (cells, order, absent list); round trip
long → wide → long identity (keys, times, values; missing kept, absent not recreated); wide → long (declared absent)
→ wide identity and provenance persisted through format 4; duplicates refused / explicit mean (value and count);
refusals row-order / nesting / equidistant / invalid codings; datetime units and origin; inspector counts vs oracle
(persons, singletons, irregular gaps, missing visits, absent cells, reused local ids, nested key, duplicate cells and
ties); crossed components. GUI test in `test_v160_infra_gui.py`. Existing: test_mixed + test_v136 reshape/structure
selection 4 passed, test_alpha3_audit14 (MixedPage) 19 passed.

## D04 — centring

**Contract pinned.**
- Ops (closed list, derived variables with lineage): `group_mean` (x̄_g), `center_within` (x − x̄_g),
  `between_grand` (x̄_g − grand), `center_grand` (x − grand); params `group`, `eligible` (explicit filter conditions,
  AND; [] = all rows), `weight` = `observation` (mean over eligible rows with x present) or `person` (mean of the group
  means, each group weight 1) — the weighting must be declared for grand-mean ops.
- Group means use the eligible rows with x present; outputs are defined on eligible rows only (missing elsewhere).
  This is stricter than broadcasting a window mean to all rows; a window mean for all rows is obtained by deriving it
  with eligibility = all rows. (Design choice, recorded here.)
- Singletons: groups with one eligible observation are flagged `d04.center.singleton` in the node (`extra.flags`).
- Group key with missing ids on eligible rows, or of several value types → `d04.center.mixed_ids`.
- The node records `sample_digest` (eligible row ids). `require_current` refuses `d04.center.stale_sample` when the
  eligible observations (x present) differ from the analysed rows' observations (current filters / holdout, x present);
  complete-case dropping on other model variables is not a sample change.
- R twin `sx_d04` (codegen); eligibility conditions are written with the same R condition text as row filters.

**Tests** `tests/test_v160_infra_d04.py` (4 passed): all six variants × two eligibility rules vs PF106 oracle (CF),
sample digest and singleton flag; stale sample refused in both directions and accepted when the samples match (also in
`framework.validate`); mixed / missing group ids, undeclared weighting, missing group refused. R twin == Python in
`test_v160_infra_d01.py::test_D01_R_twin_matches_python_for_v160_ops`.
**GUI:** Dataset Explorer > New derived variable: D04 ops with group, weighting and "eligible rows = current row
filters" (recorded); preview/confirm dialog shows the singleton flag; lineage panel shows status.

## X01 — reporting precision (INT-151-07 / INT-151-08; closeout CF-01, CF-02, CF-27)

**Contract pinned.**
- New profile `sx-report-precision/1.6.0` in `core/numfmt.py`: a p is never shown as 0 / .000 / 1.000 (for p < 1),
  never `= <bound>`; underflow is `p < 1e-300` with the log10 tail when known, else "(log tail not recorded)"; digits
  are added until the shown value is on the same side of the user's alpha and of .1/.05/.01/.001 as p, else the
  honest bound; missing / nonestimable / not computed are distinct texts. Plain style uses the default Policy (never
  the user's display preference or exact view), so new report bytes do not depend on presentation settings.
- New interpretations (`interpret._p`, `teaching._fmt_p`) use `numfmt.p_apa`: identical to the inherited text whenever
  that text is honest (checked on 20,000 random p), corrected only when misleading (0.0499996: `.050` → `.0499996`;
  0.99965: `1.000` → `.9997`; with alpha 0.0005, 0.0004: `< .001` → `.0004`). Stored interpretations are returned
  byte for byte (`brief` returns the stored text); fixture projects verified.
- Read-time notices (`analysis/read_time_notices.py`): INT-151-08 notice only when a stored `p = .xxx` is actually
  rounded onto/across alpha or a conventional level for a p of the stored tables (records that are not misleading
  render byte-identically); the v1.5.0 one-sided MI notice (SX151-MI-D7) is carried through the same aggregator;
  `collapsed_level_notices` detects a stored text level set that omits observed categories (SX151-KL-01).
- Legacy (v1.4) rendering for new outputs only via `numfmt.legacy_profile(acknowledged=True)`, which yields the
  warning the caller must show; without acknowledgment it is refused.

**Deviation / NEEDS-OWNER (CF-01).** The inherited Word / PDF / report-view export default stays the v1.4 profile:
the binding (CONTRACTS §10 X01) keeps `export_profile` / `_fmt_p_text_v14` untouched, and the frozen golden tests
`tests/test_v150_prec_v14_profile.py` (GOLD docx paragraphs/cells, PDF v14 HTML) and
`test_v150_prec_policy.py::test_A11_v14_profile_and_export_profile_flags` pin that default. The closeout row CF-01
asks for the historical profile only as a warned legacy rendering. Options: (a) keep as is (corrected rendering via
the existing "apply display precision to exports" opt-in + new reports on the new profile); (b) switch the inherited
export default to `REPORT_PROFILE` with `legacy_profile` as the warned option — requires the owner to supersede those
golden tests (new golden files), a 2-line change in `export/exporters.py` and `gui/widgets/report_view.py`.
**PARTIAL:** `collapsed_level_notices` is implemented and tested, but not yet shown in the Missing Data workspace
(the imputation-set list there is workstream I's surface); wire it where a set's manifest is displayed.

**Red/green:** `E:\sx_v160_work\infra\redgreen\X01_red.txt` (baseline e475285 `_p` / `_fmt_p`: `.050`, `.010`,
`1.000`, `.025` at alpha .025) and `X01_green.txt` (candidate texts, unchanged stored text, notice);
script `x01_redgreen.py` there.
**Tests** `tests/test_v160_infra_x01.py` (16 passed): adversarial grid around every level and user alphas
(0.05/0.025/0.01/0.0005/0.2) against an exact-decimal oracle for `p_apa` and `p_report`; statuses; equality with the
inherited text whenever honest (20,000 p); stored bytes unchanged + notice only when misleading (synthetic and every
fixture project with a stored interpretation, oracle re-derived in the test); legacy only with acknowledgment and
warning; inherited export profile unchanged; collapsed-level notice.
Existing tests run (all pass): test_a6_tch_report, test_f140_interp, test_f140_od02, test_v150_prec_policy,
test_v150_prec_v14_profile, test_v151_fix2, test_alpha3_audit11, test_v150_carry_a07 (235 passed); test_a7_teach,
test_f140_faud, test_research_tools, test_v13, test_v150_prec_gui, test_v151_teach_report, test_teaching (513 passed).
**ATA note for K:** new interpretation text of inherited analyses differs from v1.5.1 only when the 3-decimal text was
misleading; run the ATA source pilot on the candidate to confirm no accepted case sits on such a boundary.

## Refusal / flag ids added beyond the roster (declared in `extensions/ws_infra.py`; please add to the roster)

`d01.derive.unknown_source`, `d01.derive.cancelled`, `d02.score.invalid_definition`, `d02.score.inconsistent_scoring`
(flag), `d02.score.all_missing_item` (flag), `d03.reshape.invalid_spec`. All 20 roster D-ids are declared.

## Proposed kit / ATA / PF checks (for K)

- ATA runtime rule `CANDIDATE_INVENTORY_1.6.0` (X04 section above); worker.R pin unchanged; rerun the ATA source pilot
  (interpretation texts change only where the old 3-decimal p was misleading).
- Kit cases: Dataset Explorer derive → confirm → lineage stale → re-derive; Scale scoring tab preview/confirm with a
  refusal id; Mixed page "Inspect / long → wide…" with duplicate-cell refusal and absent-cell provenance; project
  format 4 open in v1.5.1 refused ("newer version").
- PF105/PF106 are under `tests/fixtures/v160/`; move/copy them into the PF v0.18.0 `PF105_130/` layout with the
  acceptance addendum when the PF library is frozen.

## Files touched outside my new modules (merge risk)

Shared one-line hook insertions: `analysis/builders.py`, `core/registry.py`, `core/typed_result.py`, `viz/payload.py`,
`teaching_library/schema.py`, `teaching_library/routes.py`, `export/edu_code_routes/__init__.py`,
`gui/main_window.py`. Larger edits: `core/dataset.py` (derived-variable API), `core/derive.py` (new ops),
`core/project.py` (format 4), `core/structure.py` (D03), `rbridge/codegen.py` (R twins; `_filter_cond` extracted),
`core/numfmt.py` (appended X01 API), `analysis/interpret.py` / `analysis/teaching.py` (`_p` / `_fmt_p` via numfmt),
`analysis/framework.py` / `analysis/mixed.py` (stale-input refusal call), `export/exporters.py`, `gui/result_view.py`,
`teaching_library/render.py` (notice aggregator import), `gui/derive_dialogs.py`, `gui/pages/dataset_explorer.py`
(Lineage button, Scale scoring tab), `gui/pages/mixed.py` (inspector button), `rbridge/locate.py`, `worker.py`,
`package_manager.py`, `packaging/build.py`, new `r/packages_v160_additions.lock.json`.
Not touched: worker.R, `r/packages.lock.json`, ATA contracts, kit, registers, `__init__.py`, README, release notes.

## Open issues / owner decisions

1. NEEDS-OWNER (CF-01): switch the inherited Word/PDF/report export default to the new profile (requires superseding
   the v1.4 golden tests) or keep it with the opt-in — see X01.
2. Integrator: new workspaces (Scale Development, Reliability, …) need the inherited 19-section pins
   (`test_gui.py:29`, `test_acceptance_workflow.py:47`) superseded; then promote pages via `GUI_PAGES`.
3. Typed schema: only new kinds use 0.12 (deviation from a global bump, reasons in the hooks section).
4. Collapsed-level notice: wire `collapsed_level_notices` into the MI set display (workstream I).
5. Existing full suite not run (RAM rule); every module touched had its existing tests run (listed per section).
