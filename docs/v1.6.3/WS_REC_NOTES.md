# v1.6.3 workstream REC — records, registers, qualification register, reconciliation (owner decisions 1–11)

Branch `v163/rec` from dev/v163 `0a4e8f91` (kit + time merged). Templates: f5b62914 (v1.6.2 records, pre-build) and,
as format reference for the freeze only, 0e6d0dde / 9106a0e1. No application code changed; no tools/fq163 file
touched; README.md / tasks/todo.md untouched (brief).

## Files
- `DECISIONS_v1.6.3.md`: OWN-163-01 … -11 (+ OWN-163-08.1 … .6 ratification limits, OWN-163-09.1 … .7 reconciliation),
  INT-163-01 … -16 PROPOSED, open owner questions OWN-TIME-01 … -04, PERF163-C1 / -C2 (relayed content, no names).
  INT-163-03 and INT-163-16 include the REVIEW1 integrator note (behaviour changes (a)–(c), REV1 findings).
- `make_registers.py` (port of v1.6.2) -> `decision_register_v1.6.3.csv` (v1.6.2 rows carried byte for byte + column
  `v163_note`, ratification pointer for INT-162-xx), `defect_register_v1.6.3.csv` (v1.6.2 rows first, unchanged + column
  `register`; v1.6.3 rows last so id-keyed readers take them: AUD162-001, AUD162-002 (blocking pending owner
  disposition), TIME-D1, TIME-D2, TIME-P4-01, FREEZE162-05, OBS162-01, REV1-P3-1, REV1-P3-2, REV1-P4-01 … -06),
  Gate / Run skeletons (all PENDING / NOT_RUN / PENDING_OWNER; `FROZEN = None`; v1.6.2 runs as HISTORY_V162),
  `requirements_traceability_v1.6.3.csv` (711 rows carried, REMAP only X02.backlog_p4, 5 new D03 rows with exact nodes),
  `qualification/Qualification_Register_v1.6.3.csv` (from `qualification/Qualification_27_owner.csv`, byte copy of the
  handoff file, SHA-256 00e7f7e2… = the owner's SHA256SUMS; 27 rows B01–B27 with the 6 baseline columns byte-identical,
  `v1.6.3 stage` empty, NOT RUN, PENDING_FREEZE, PENDING; extra columns: scope-specific approval (not a runtime pass),
  original failure / test ids, planned counterpart; new rows N01–N09: v163_aud162 / time / kit / records / other,
  q2_v163_aud162, kit X163, time matrix, owner real Excel), `EXCEL_CHECKLIST_v1.6.3.md` (generated from the manual's
  marked section; for the owner bundle's `excel_checklist` spec input).
- `make_capability_register.py` (chains the v1.6.2 generator; all 653 rows unchanged since v1.6.2; note on
  d03.reshape.invalid_spec).
- `manual_acceptance_v1.6.3.md` (509 / 12, §2.24 real Excel C1–C5 with exact report text: probe
  `E:\sx_v163_work\scr\rec\probe_excel.py`, log `E:\sx_v163_work\ev\rec\probe_excel.log`; a test re-checks the texts
  against the live inspector), `RELEASE_NOTES_v1.6.3.md` (DRAFT, no publication claim), `OWNER_ATTENDED_STEPS_v1.6.3.md`
  (DRAFT skeleton on the SX163OB owner bundle, bundle-relative paths, @@ placeholders).
- `qualification/RECONCILIATION_v1.6.3.md` (items 1–7), `qualification/make_conditional_map.py` ->
  `CONDITIONAL_ROUTE_MAP_v1.6.3.csv` (142 routes: 45 ROUTE_NAMED_NODE, 40 SHARED_INVARIANT_WITH_ROUTE_CONDITION,
  57 OPEN with reason), `qualification/trace_v162_recheck/` (trace161/1.1 on E:\sx162sor).
- `tools/trace161/reconcile_traceability.py` 1.0 -> 1.1: every id of a planned-disposition parenthesis compared
  separately (the only change). Tool 1.0 first reproduced trace_v162 byte for byte; 1.1 changes only the W2L row.
- Tests: `tests/test_v163_records.py` (10), `tests/test_v163_records_reconciliation.py` (7; X02 replay with pinned
  records + red control, W2L per-id check + red controls, trace recheck diff, conditional map). No inherited test edited.

## Tests run (`E:\sx_v163_work\t_rec.bat`, logs `E:\sx_v163_work\ev\rec\`)
| log | files | result |
|---|---|---|
| rec_r1.log | the two new files (first run) | 13 passed, 4 failed (test / record defects: owner-steps wording, off-by-one, duplicate-id order, self-matching privacy literal) -> fixed |
| rec_r2.log | test_v163_records, test_v163_records_reconciliation, test_v163_kit, test_v162_records | 30 passed (incl. test_KIT163_manual_acceptance_guide_exists) |
| rec_r3.log | test_v161_trace, test_v161_records (tool change) | 14 passed |

## Open items / for the freeze
1. REV1-P3-1 / -P3-2 / -P4-01 … -03 are recorded CORRECTED_PENDING_FREEZE on the integrator's word; the fix commit and
   its tests are on dev/v163, not on this branch: add the commit id to the evidence when merging.
2. Freeze fills RUN_RESULTS / GATE_RESULTS / FROZEN, the qualification register's v1.6.3 columns, the owner-steps
   placeholders (successor of the DRAFT rule, as FREEZE162-06), re-runs the trace (1.1) and the conditional map on the
   v1.6.3 SoR (the map reads `trace_v162/routes.csv`; point TRACE at the v1.6.3 trace then), binds the PF130 successor.
3. `f163_rules.PENDING_WS163` still lists `records`; my tests are `tests/test_v163_records*.py` -> stage v163_records.
4. README.md not updated (brief); the README-with-every-push rule needs the integrator.
5. 57 conditional routes stay OPEN; PF118 / PF128 / PF129 evidence items PENDING (RECONCILIATION item 5).

## Owner questions
OWN-TIME-01 … -04, PERF163-C1 / -C2, AUD162-002 disposition (all in DECISIONS_v1.6.3.md).
