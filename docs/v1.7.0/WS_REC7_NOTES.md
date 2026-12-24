# Workstream rec7 (v1.7.0 records): decisions, defect / capability / traceability registers, manual plan, drafts

Branch `v170/rec` from dev/v170 `487ccad6`, worktree `E:\sx7_rec7`. Records only, plus the tests named in the brief; no
`src/` change (integration edits src in parallel). Templates: docs/v1.6.3 (make_registers.py, make_capability_register.py,
DECISIONS, RELEASE_NOTES, manual_acceptance) one version further.

## Files
| File | What |
|---|---|
| `DECISIONS_v1.7.0.md` | OWN-170-01 … -08 (PLAN), OWN-170-09 (release authorization, conditional on the qualified frozen candidate + Fable final review with zero open P0–P2), OWN-170-10 (offline G4 OWNER_DEFERRED; one test job at a time); INT-170-01 … -12 pending ratification (DEV-170-01 / -02 / -03, B02, D01 / D02, delta default, latent means >= 2 anchors, ordinal "not declared", FREEZE163-02 / -03 re-record after the frozen Q1, no SEM timing workload, S170 E03 200k, KIT163 successor edit); owner questions OWN-164-01 / -02, OQ170-01 (R164-11 + the quoted chat lines), OQ170-02 (synthetic wording), PERF170-C1 / -C2; OWN-TIME-01 … -03 carried |
| `make_registers.py` -> `decision_register_v1.7.0.csv` (130 rows = 102 carried + 28), `defect_register_v1.7.0.csv` (163 = 89 carried + 74), `requirements_traceability_v1.7.0.csv` (757 = 716 carried + 41) | successor of the v1.6.3 generator; carried rows byte-identical with appended columns; every named test node must exist (build refuses); statuses CORRECTED / OPEN / DISCLOSED / OWNER_DECISION; CORRECTED needs fix commit + tests |
| `make_capability_register.py` -> `capability_register_v1.7.0.csv` (723 rows) | v1.6.3 chain + `v170_note`; reviewed list `V170_NEW_IDS = {edu.sem}` (any other growth of the historical families refuses); new families V170_SEM_REFUSAL (all 60 `sem.*` ids), V170_SEM_ESTIMATOR (ML / MLR / WLSMV), V170_SEM_TEACHING (6 routes) |
| `manual_acceptance_v1.7.0.md` | missing per the kit notes: kit 532 / 12, ATA 0.12.0, runner F170 (Q1 root <= 6), real-display SEM items §2.24 – §2.31, Excel §2.23 C1 – C6, offline OWNER_DEFERRED, timing PENDING_OWNER, recording sheet |
| `RELEASE_NOTES_v1.7.0.md` | DRAFT: identity (`@@BUILD`), features A–E, v1.6.4 corrections, open review findings, deviations, known limitations (G-8 large-model labels, positions session-only, no BCa, std defined effects without SE, multigroup / ordered bootstrap refused, FIML multigroup invariance without independent reference, strict ordinal theta untested, POSIX runner untested), owner checks |
| `README_v1.7.0_draft.md` | README "New in 1.7.0" / "Current version" / download block DRAFT; README.md itself untouched (the freeze applies it) |
| `register_v1.7.0.csv` | F008 (offline G4) -> `OWNER_DEFERRED`, Evidence `OWN-170-10` (deferral record, no run); F001 "e.g." text without a drive path |
| `tests/test_v170_register_records.py` (new, stage v170_register) | 10 tests: generation + byte-for-byte carry, decisions, defects, red controls (missing node, CORRECTED without fix, unknown status, unreviewed capability growth), traceability A–E + tracker rows, capability families, F008 deferral, documents, no host paths |

## Investigation 1: capability-register tests of v1.6.1 / v1.6.2 / v1.6.3 records (defect REC7-01, OPEN)
Cause: **not order-dependent.** `extensions/ws_sem_res.py` (workstream res) registers the v1.7.0 route `edu.sem` through the
v1.6.0 `EDU_CODE_ROUTES` hook. Every historical generator derives its rows from the live code (v1.6.3 -> v1.6.2 -> v1.6.1
-> v1.6.0), so each now yields 654 rows instead of 653; the only difference is the one `edu.sem` row (same order, no other
row changed; checked with a diff script for 1.6.1 / 1.6.2 / 1.6.3). Deterministic in a fresh interpreter: the three
`test_REL16x_capability_register_is_generated_from_the_live_code` tests fail on 487ccad6, and so does
`tests/test_v160_ifix_round3.py::test_V160_capability_register_is_generated_and_has_every_live_id` (in-process, same cause;
not named in the kit notes). SEM_API.md / refusals.py state the historical register must not grow, so this is a defect
of the registration, not of the tests; no allowed successor pattern fixes it without editing four historical tests, so
the tests were NOT edited. Fix options (integration's decision): (a) register edu.sem outside the v1.6.0 hook (as the
SEM refusals are) — the four tests then pass unchanged and `make_capability_register.py` adds edu.sem as V170_EDU_CODE
by itself; or (b) a reviewed successor rule in the four tests that drops exactly `V170_NEW_IDS` before comparing.
Failing tests = the four above (log `E:\sx_tmp\rec7\final_run.log`, 3 of them; v160 run separately: 1 failed).

## Investigation 2: KIT163 red control 6 vs 2 checks (REC7-02, CORRECTED; INT-170-12)
Cause confirmed: the red control replaces `structure._FIXED_DATETIME` by `re.compile(".*")`; the v1.6.4 AUD163-001 fix
(`_offset_problem`) reads `m.group("offset")`, so every string raised `IndexError: no such group` and six X163 steps
crashed instead of the two that the put-back fault breaks. Successor edit (test-only, documented in the test):
`re.compile(r".*(?P<offset>)", re.S)` — same fault (any text handed to pandas), empty offset group; the expected set
`RED_CLOCK` is unchanged. Results: `tests/test_v163_kit_cases.py` 5 passed on this tree; the edited test copied under a
unique name into the read-only v1.6.3 tree (45b4b87) passes there too (1 passed; file removed, tree clean).

## Other record corrections
- `tests/test_v170_register.py` (a v1.7.0 records test, workstream rec): 4 tests failed on 487ccad6 because the kit
  appended fresh rows F001 – F011 (count 36 -> 47, regeneration from scratch, F001 id collision in the red-control
  helper) and F001 held a drive path. Successor edits ("count grows"): inherited rows checked as the first 36, fresh rows
  must be PENDING / NOT_RUN / OWNER_DEFERRED with no Actual and a PENDING_FREEZE build; regeneration from scratch equals
  the inherited part; the helper takes the next free F### ids. The host-path test scope was NOT narrowed; the F001 text
  was neutralised instead. 15 passed.

## Tests run (one job at a time; Windows venv)
- `t_rec7 fin`: test_v170_register_records, test_v170_register, test_v163_kit_cases, test_v170_kit, test_v163_records,
  test_v162_records, test_v161_records: **60 passed, 3 failed** (= REC7-01) — `E:\sx_tmp\rec7\final_run.log`.
- `t_rec7 cap0`: test_v160_ifix_round3 -k capability: 1 failed (REC7-01).
- `make_registers.py --check`: up to date; `make_capability_register.py --check`: up to date; `make_register.py --check`:
  0 errors.

## Open items / for the integrator and the freeze
- REC7-01 (above): choose (a) or (b) before the freeze; the suite of record fails these four tests otherwise.
- The capability register is generated from the live code of 487ccad6: regenerate both generators at the freeze
  (integration adds / changes SEM refusal ids); `make_registers.py` refuses if a named test node disappears.
- Defect rows of review C (P3 / P4), R170B-P1-1 / P2-3, R170E-P3-2, R170G-6-ENG, R170G-9-PVAL are OPEN (assigned to
  integration): update status / fix commit / tests in `make_registers.py` (R170 table) when integ lands them.
- FREEZE163-02 / -03 and R164-04: re-record CORRECTED only from the frozen Q1 evidence (INT-170-09; register F003 / F004).
- The owner bundle builder still writes `owner_checks.G4_offline = "PENDING"` (tools/fq170/mk_owner_bundle_f170.py,
  pinned by tests/test_v170_kit_owner_bundle.py) and OWNER_ATTENDED_STEPS_v1.7.0.md says PENDING for part A: kit files,
  not changed here; the freeze should show OWNER_DEFERRED (OWN-170-10) there.
- README: apply `README_v1.7.0_draft.md` at the freeze (README.md untouched by this workstream).

## Owner questions (for the final report)
OQ170-01 (may the quoted chat sentences stay: R164-11 and OWN-170-09 / -10), OQ170-02, OWN-164-01, OWN-164-02,
PERF170-C1 / -C2, ratification of INT-170-01 … -12, OWN-TIME-01 … -03 (carried).
