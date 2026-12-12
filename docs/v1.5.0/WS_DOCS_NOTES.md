# Workstream `docs` — v1.5.0 registers, release notes, final acceptance skeletons, README

Branch `v15/docs` from `dev/v150` 4da4a0a. Delegated by the integrator: release notes, README draft and registers
(`tasks/todo.md` stays the integrator's). Developer-side work; nothing here is a qualification result.

## Deliverables

| File | What |
|---|---|
| `make_registers.py` | Generator (standard library only). Inputs: handoff matrices 07 / 08 (text embedded unchanged), `WS_TEACH_06_coverage.csv` (06), `docs/v1.4.0/defect_register_v1.4.0.csv` (carried rows), the workstream notes (encoded as tables in the generator), optional JUnit files. |
| `requirements_traceability_v1.5.0.csv` | 07: every handoff row + `dev_status`, `qualification_pending`, `source_suite_outcome`, `notes`; release gate row `REL-G1` derived from the defect register and the pending stages |
| `method_coverage_v1.5.0.csv` | 06: 97 rows; teach's filled copy + MI implementation tests (mi / pool / migui), MI lesson status after migui, `edu_code_actual` from the live educational-code route table |
| `mi_route_matrix_v1.5.0.csv` | 08: MI-R01 … MI-R22 (pool notes + mi MI-R21 + migui educational code column) |
| `defect_register_v1.5.0.csv` | carried F140-OD-01, F140-AUD-T01, F140-QUAL-01 (P4 monitoring), F140-QUAL-04, the five carried P4s; v1.5 defects with red / green evidence; open items |
| `decision_register_v1.5.0.csv` | OD01–OD26, OWN-150-01 … 08, INT-150-01 … 10 (pending ratification), INT-150-11 (owner review list), INT-150-12 (historical binding), INT-150-13 (README successor), INH-150-01 / 02 |
| `Gate_Register_v1.5.0.csv` | G0–G6, ATA-G0–G6 (handoff template columns + scope / developer evidence / pending stages); all NOT_RUN |
| `Test_Register_v1.5.0.csv` | per requirement / defect: exact node ids and their outcome in the supplied JUnit; one row per JUnit file |
| `capability_register_v1.5.0.csv` | v1.4.0 register carried field by field + 13 new v1.5 capabilities + every v1.5 capability / refusal id read from the live code: `registry.UI_REFUSALS` (incl. UI-MI-*), `mi.capabilities.MI_CAPABILITIES`, `mi.route_capabilities` (route ids, route refusals, metric / option refusals), the `mi_pool` operation of every production key, educational-code NOT_AVAILABLE routes |
| `rev4/*.csv` | the five v1.4.0 Rev4 / NC / ATA-W crosswalks carried field by field + `v150_*` columns: inherited rows NOT_RUN with PENDING:FULL_SUITE until the run of record; the three NOT_IN_V1_4_SCOPE gaps NOT_APPLICABLE (not in the v1.5 scope); C/P/X rows linked to the 06 matrix |
| `Run_Register_v1.5.0.csv` | one row per run (FULL_SUITE, KIT_FROZEN, ATA_CONFIGURED, ATA_PILOT, Q1, Q2, PERF, OFFLINE, REAL_DISPLAY, PF17_500, AI_REVIEW); run id, tree / commit, times, operator, evidence path / SHA-256, raw result: PENDING; filled through `RUNS` in the generator |
| `RELEASE_NOTES_v1.5.0.md`, `Final_Acceptance_Record_v1.5.0.md`, `Final_Release_Acceptance_Checklist_v1.5.0.md` | user-facing notes and v1.4-structured skeletons; unknown values are `@@PENDING:<name>`; no owner signature (delegated authorization) |
| `README.md` (root) | current version 1.5.0, "New in 1.5.0", downloads at the release tag v1.5.0, two new section rows, limits, developer links |
| `tests/test_v150_docs.py` | integrity test (18 tests; every live registry id present, carried rows unchanged, run register complete) |

## Regenerating

With the application's Python (the capability register imports the live registries):

    cmd.exe /c 'E:\sx_v150_work\py_docs.bat docs\v1.5.0\make_registers.py --collected <collect-only list>'
    <app python> docs/v1.5.0/make_registers.py --junit <g1.xml> <g2.xml> ... --label <name> --collected <list>

After a qualification stage has run, fill its entry in `QUAL` (and `CANDIDATE_COMMIT`, `PORTABLE_SHA256`,
`TEST_ROSTER_SHA256`) with the evidence location and SHA-256, and the run's row in `RUNS`, then regenerate. A row becomes PASS only when every stage
it needs is evidenced and every cited test passed in the supplied JUnit.

## Inherited files changed (merge risk)

- `tests/test_f140_docs.py` (2 assertions) and `docs/v1.4.0-beta.3/make_registers.py` (`SUCCESSOR_READMES`): the v1.4.0
  / beta.3 record tests read README.md and required `**Current version: 1.4.0**`; they now accept the 1.5.0 successor
  README, which keeps the 1.4.0 and beta.3 history entries (decision INT-150-13). `test_f140_docs.py` +
  `test_b3_docs.py`: 16 passed, 5 declared skips (historical binding).

## Findings for the integrator (notes vs handoff; scope gaps)

1. (Corrected by the fix workstream, see "Superseded statements".) **PF v0.17.0 pin predates the migui fixtures** (V150-PF-03): `tests/test_v150_kit_pf017.py` fails on 4da4a0a
   (`test_PF017_sources_match_pin_and_every_file_is_mapped` + 3 dependent errors: `V15-PF15/mi_cases.json`,
   `migui/red_*.txt` unpinned). KIT_PF017_NOTES section 9 says build v0.18.0 rather than rebuild v0.17.0; the public
   fixtures asset name in the release notes depends on this.
2. (Corrected; design selection INT-150-14.) **PF102 / V15-PF17 design texts disagree** (V150-PF-02): README R = 2000, D1-D5, m = 20 vs design.json R = 500,
   3 DGPs, m = 10; the planned "500-replicate run" matches design.json only.
3. Handoff 11 section 8 / 13 capability, Rev4 crosswalk and run registers: added on request (capability register,
   `rev4/`, run register above).
4. Stale statements in merged notes, superseded by later work or decisions (registers follow the later state):
   KIT_FQ150_NOTES finding 1 (no G15, 385 checks; the kit now has G15, 396); WS_TEACH_06_coverage.csv MI rows
   "conditional" and status `PASS_DEV` (not handoff vocabulary; migui made MI01-MI11, MI14, MI15 supported);
   WS_TEACH_NOTES "edu_code is the API stub"; WS_MI_NOTES section 9 items 1-3 and WS_MIGUI_NOTES section 7 items 1 and
   3 (decided by OWN-150-03 / OWN-150-04 and pending INT-150-07 / INT-150-09).
5. Severities of the v1.5 defects are proposals (marked "(proposed)"). V150-PF-01 (proposed P2) is corrected by the
   public derivative; REL-G1 stays BLOCKED while qualification stages are PENDING.
6. MI-R09 / MI-R10 / MI-R17 are partial (listed configurations only); the 08 disposition says PARTIAL explicitly
   because the handoff vocabulary has no such value.
7. Q2-POWER-ENV (matched_power environment anchor) is expected to fail again; it needs a fresh deviation disposition
   (v1.4 acceptance was build-specific, INH-150-02).

## Superseded statements (read-time notes; the workstream notes stay unchanged as history)

| Note (statement) | Superseded by |
|---|---|
| `KIT_FQ150_NOTES.md` finding 1: the kit contract has no G15 (385 checks) | `WS_KIT_NOTES.md` section 3 (G15 added, 396 checks); `manual_acceptance_v1.5.0.md` section 1.1 |
| `WS_TEACH_06_coverage.csv` MI01-MI15 "conditional: lesson written", status `PASS_DEV` | `WS_MIGUI_NOTES.md` section 2.4 (MI01-MI11, MI14, MI15 supported; MI12, MI13 conditional); `method_coverage_v1.5.0.csv` (status from the handoff vocabulary, `teach_dev_status` keeps PASS_DEV) |
| `WS_TEACH_NOTES.md` section 2 "edu_code is the API stub" (educational code content = dependency) | rcode merge 718052a (`WS_RCODE_NOTES.md`); `method_coverage_v1.5.0.csv` column `edu_code_actual` (live route table) |
| `WS_TEACH_NOTES.md` section 5 item 3: MI result kinds to reconcile (MI09 only) | `WS_MIGUI_NOTES.md` section 2.4 (`mi_pooled` / `mi_sensitivity` mapped to route-specific lessons) |
| `WS_MI_NOTES.md` section 9 item 1 (project format 3 needs acceptance) | INT-150-07 (proposed default, pending owner ratification) |
| `WS_MI_NOTES.md` section 9 item 2 (RNG design / short MI code labelling) | INT-150-09, INT-150-08 (pending owner ratification) |
| `WS_MI_NOTES.md` section 9 item 3; `WS_MIGUI_NOTES.md` section 7 item 3; `WS_POOL_NOTES.md` MI-R12..R14, R20 (owner question open) | OWN-150-04 (refused with a reason; no new R packages) |
| `WS_MIGUI_NOTES.md` section 7 item 1 (privacy fix uncommitted in the mi worktree) | OWN-150-03 (e96978c merged in 1ec148b); V150-MI-01 |
| `WS_CARRY_NOTES.md` A09 "needs owner disposition" | OWN-150-05 (P4 monitoring) |
| `WS_CARRY_NOTES.md` A10 / open question 2 (real-display re-run refused by the session permission policy) | OWN-150-06 (real-display runs allowed when prompted); still PENDING:REAL_DISPLAY |
| `WS_KIT_NOTES.md` section 6 / `KIT_FQ150_NOTES.md` finding 2 (Rterm.exe not in the approved offline rule list) | OWN-150-07 |
| `WS_KIT_NOTES.md` section 5 / `KIT_PF017_NOTES.md` section 7 (owner e-mail in carried PF files: flag for review) | OWN-150-08; `WS_FIX_NOTES.md` item 2 (it is the account name in repository URLs, not an e-mail; public derivative 6889fd97…); V150-PF-01 corrected |
| `WS_POOL_NOTES.md` open issues 1, 2, 4, 6 | INT-150-01, INT-150-02, INT-150-04, INT-150-03 (pending owner ratification) |
| `WS_PREC_NOTES.md` section 5 "needs owner decision" (1) floor, (2) exports | INT-150-05, INT-150-06 / INT-150-10 (pending owner ratification) |
| `WS_PREC_NOTES.md` section 2 / 5: Dataset Explorer `0.0%` known open | CLOSED: `WS_FIX_NOTES.md` item 5 (migui fa5a46f fixed 0.0%; fix corrected the remaining 99.95 -> "100.0%" defect); V150-MIGUI-01 |
| `KIT_PF017_NOTES.md` section 9 / `WS_KIT_NOTES.md` section 5: PF102 design texts disagree | `WS_FIX_NOTES.md` item 1 (design.json authoritative, README rewritten); V150-PF-02; INT-150-14 |
| `WS_CARRY_NOTES.md` A08 open issue 2 (two tooltip-only sites) | `WS_FIX_NOTES.md` item 3; V150-A08-01 |
| `WS_CARRY_NOTES.md` regression note (test_a7_acceptance -> test_a7_studio pre-existing ordering failure) | `WS_FIX_NOTES.md` item 4 (root cause in AppState.cleanup, fixed in gui/state.py); V150-TEST-01 |
| `WS_RCODE_NOTES.md` section 5: MI record binding remaining at integration | `WS_MIGUI_NOTES.md` section 2.3 (bound; PF15 MI cases) |
