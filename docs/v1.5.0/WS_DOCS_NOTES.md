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
| `RELEASE_NOTES_v1.5.0.md`, `Final_Acceptance_Record_v1.5.0.md`, `Final_Release_Acceptance_Checklist_v1.5.0.md` | user-facing notes and v1.4-structured skeletons; unknown values are `@@PENDING:<name>`; no owner signature (delegated authorization) |
| `README.md` (root) | current version 1.5.0, "New in 1.5.0", downloads at the release tag v1.5.0, two new section rows, limits, developer links |
| `tests/test_v150_docs.py` | integrity test (15 tests) |

## Regenerating

    python docs/v1.5.0/make_registers.py --collected <collect-only list>
    python docs/v1.5.0/make_registers.py --junit <g1.xml> <g2.xml> ... --label <name> --collected <list>

After a qualification stage has run, fill its entry in `QUAL` (and `CANDIDATE_COMMIT`, `PORTABLE_SHA256`,
`TEST_ROSTER_SHA256`) with the evidence location and SHA-256, then regenerate. A row becomes PASS only when every stage
it needs is evidenced and every cited test passed in the supplied JUnit.

## Inherited files changed (merge risk)

- `tests/test_f140_docs.py` (2 assertions) and `docs/v1.4.0-beta.3/make_registers.py` (`SUCCESSOR_READMES`): the v1.4.0
  / beta.3 record tests read README.md and required `**Current version: 1.4.0**`; they now accept the 1.5.0 successor
  README, which keeps the 1.4.0 and beta.3 history entries (decision INT-150-13). `test_f140_docs.py` +
  `test_b3_docs.py`: 16 passed, 5 declared skips (historical binding).

## Findings for the integrator (notes vs handoff; scope gaps)

1. **PF v0.17.0 pin predates the migui fixtures** (V150-PF-03): `tests/test_v150_kit_pf017.py` fails on 4da4a0a
   (`test_PF017_sources_match_pin_and_every_file_is_mapped` + 3 dependent errors: `V15-PF15/mi_cases.json`,
   `migui/red_*.txt` unpinned). KIT_PF017_NOTES section 9 says build v0.18.0 rather than rebuild v0.17.0; the public
   fixtures asset name in the release notes depends on this.
2. **PF102 / V15-PF17 design texts disagree** (V150-PF-02): README R = 2000, D1-D5, m = 20 vs design.json R = 500,
   3 DGPs, m = 10; the planned "500-replicate run" matches design.json only.
3. **Handoff 11 section 8 / 13 ask for updated capability, Rev4 crosswalk and run registers**; v1.4.0 had
   `capability_register_v1.4.0.csv` and `rev4/*.csv`. Not produced here (not in this delegation): scope gap to decide.
4. Stale statements in merged notes, superseded by later work or decisions (registers follow the later state):
   KIT_FQ150_NOTES finding 1 (no G15, 385 checks; the kit now has G15, 396); WS_TEACH_06_coverage.csv MI rows
   "conditional" and status `PASS_DEV` (not handoff vocabulary; migui made MI01-MI11, MI14, MI15 supported);
   WS_TEACH_NOTES "edu_code is the API stub"; WS_MI_NOTES section 9 items 1-3 and WS_MIGUI_NOTES section 7 items 1 and
   3 (decided by OWN-150-03 / OWN-150-04 and pending INT-150-07 / INT-150-09).
5. Severities of the v1.5 defects are proposals (marked "(proposed)"); V150-PF-01 is proposed P2 (privacy of a public
   asset), so REL-G1 stays BLOCKED until it is fixed or dispositioned.
6. MI-R09 / MI-R10 / MI-R17 are partial (listed configurations only); the 08 disposition says PARTIAL explicitly
   because the handoff vocabulary has no such value.
7. Q2-POWER-ENV (matched_power environment anchor) is expected to fail again; it needs a fresh deviation disposition
   (v1.4 acceptance was build-specific, INH-150-02).
