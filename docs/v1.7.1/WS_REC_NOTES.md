# Workstream rec (v1.7.1, group D): version, kit, runner, records, traceability, freeze recipe

Branch `v171/rec` from 339b3905. No build, tag, push or publication. Raw logs: private folder `ev/rec`.

## 1. What was done

| Item | Result |
|---|---|
| Version | 1.7.1 in `__init__.py`, `pyproject.toml`, the installer script and the kit texts; no candidate label. README: "New in 1.7.1 (private candidate …)" lists the scope, not results; 1.7.0 stays the current (published) version |
| Kit | `SX-ACC-1.7.1-1` = `SX-ACC-1.7.0-1` unchanged (532 / 12) + case **X171** (19 checks) = 551 / 12: AUD170-001 / -002 (7), Stop in every phase (8), six-factor diagram and exports (4), the last two in a real main window without injected input. X171 asks whether a problem NAMES the item and only the affected group (labels North / South); it assumes no id of a new issue |
| ATA | adapter **0.12.1**. A new version is needed because 0.12.0 refuses a build that reports 1.7.1. Contract, scorers and runtime rule unchanged. One stand-in for `AppState.run_r` in `worker/gui_worker.py` (= `ata_gui.py`) now accepts its keyword options (`cancel`, `keep_on_cancel`); it only holds the request, as before. The controller digest does not cover the workers and stays 413cdf03; the three v1.7.0 pilots replay with `--legacy` and are refused as current |
| Runner | **F171** `tools/fq171`: rules over the unchanged F170 rules, token port with exact-count patches. Q1 97 stages (F170 91 + 6), Q2 48 (45 + `q2_v171_pre`, `q2_v171_num`, `q2_v171_stop`: 85 tests, 5 with real R). The assembly adds no folder level: measured depth 227 as F170, so the Q1 root limit stays **6 characters**. `f170_root.py` / `f170_proc.py` are used unchanged |
| Timing | PERF171-REV-1 = PERF170-REV-1 (never run) with label v171. Target and optional block: "TO BE CONFIRMED BY THE OWNER" |
| Owner | bundle builder SX171OB, `EXCEL_CHECKLIST_v1.7.1.md` (same 10 cases and lines as v1.7.0), `OWNER_ATTENDED_STEPS_v1.7.1.md` (DRAFT). Offline G4 = OWNER_DEFERRED, Excel section 2.23 and timing = PENDING |
| Delivery | `tools/release/mk_release_v171.py`: the unchanged v1.7.0 assembler with v1.7.1 data; the spec must say `PRIVATE_CANDIDATE`; no network, git or gh code |
| Registers | decision, defect, traceability, capability register and the owner's closure tracker, all generated |
| V171-05 / R164-05 | `R164_05.md`: of the 14 checks 6 reproduce a defect on the old code, 4 are controls, 4 are new capabilities. Status OPEN until the group review decides |
| V171-11 | private ledger (every Q1 / Q2 member) + `tools/provenance171/q_ledger.py` + the public digest page `Q_LEDGER_v1.7.0.md`. Every difference is explained by the sanitizer |
| V171-12 | AUD163 regressions on this branch: section 3. They must run again on the merged tree and on the frozen build |

## 2. Integration: one data edit

1. Merge the groups. Then set in `docs/v1.7.1/outcomes_v171.json`: `new_refusal_ids` (every new SEM refusal id) and, per defect, status, fix
   commit, tests, evidence and reviewer. A tracker row leaves PENDING only with Build, Test IDs, After, Evidence and Reviewer.
2. `python docs/v1.7.1/make_registers.py`, then `make_capability_register.py` and `make_routes.py` (application Python). Both refuse incomplete rows. The v1.7.0
   capability test already follows the reviewed list (successor edit in `tests/test_v170_register_records.py`).
3. `tools/fq171/f171_rules.py`: `PENDING_WS171 = ()`. Until then every bind step, the roster freeze, the manifest and the preflight refuse. Test files must be named `tests/test_v171_{num,pre,stop,rec,kit}*.py`; `v171_other` must stay empty.
4. `python tools/fq171/port_f171.py --check`, `mk_offline_f171.py --check`, `mk_perf_protocol_f171.py --check`, `make_excel_checklist_v171.py --check`.
5. README "New in 1.7.1" and `RELEASE_NOTES_v1.7.1.md` state the scope only. Results go into the gate table and the registers when they exist.
6. If a group adds or changes a lesson, re-derive the teaching pin of the kit. If group `pre` changes the wording of a problem so that it no
   longer names the item or the group, X171 fails by design.

## 3. Tests

| Run (offscreen, targeted; no full suite) | Result | Log |
|---|---|---|
| New: kit, runner F171 (with real assemblies), owner bundle, assembler, ledger, registers, runner history | 82 passed | `i2e.log` |
| X171 on the v1.7.0 application code | 3 of 7 checks red, 4 controls green (as expected) | `x171_red_v170code.log` |
| X171 + 3 red controls on this branch with the corrections of group `pre` (b3f86edc, patched copy) | 4 passed: 7 of 7 checks green | `x171_with_pre2.log` |
| ATA adapter tests + the repository's ATA tests | 383 passed, 226 skipped (need the configured archives) | `i2d.log` |
| ATA replay of the three v1.7.0 and three v1.6.3 pilots | 9 passed | `legacy120.log` |
| Inherited kit / records / runner tests v1.6.0 to v1.6.3 | 57 passed | `i2b.log` |
| Inherited v1.6.3 records, v1.7.0 kit / runner / records, v1.6.4 runner | 108 passed, 1 failed; corrected (successor edit of the stage-depth test), rerun 32 passed | `i2c.log` |
| Inherited a5, a7, b2 / b3 / f140 kits and docs | 57 passed, 3 failed (version sets missed), 5 skipped; corrected, see next row | `inh1.log` |
| b2 / b3 / f140 / pb kits, v140a1, v150 docs / kit, v151 kit without the long case runs | 112 passed, 3 skipped (declared historical bindings) | `i2a_k.log` |
| **V171-12:** AUD163-001 / -002 (55 tests), AUD162, time audit, AUD161, AUD160, D03 | 225 passed, 0 skipped | `i2f.log`, `aud163_branch_pre.log` |
| R164-05 matrix, old and new code (qualification interpreter) | 14 / 14 as classified on both | `r164_05_old.log`, `r164_05_new.log` |

The long acceptance-case runs of the older kits were started once and stopped by me after 102 passing tests to free the computer for the other
groups (`i2a_partial.log`); they belong to the suite of record.

**Red before the corrections (first round, 7 checks).** X171 on the v1.7.0 application code: exactly `X171.coverage.item_absent_in_group`,
`X171.magnitude.large_small` and `X171.recovery.fit_after_refusal` fail; the four controls pass. In that run the real R fit of the model with
the absent item ended as FAILED (`sem.engine.failed`): the engine produced no result, but the data check had shown the clean summary.

Successor edits of inherited tests (the established pattern: "1.7.1", X171 and SX-ACC-1.7.1-1 added to the accepted sets): a5, a6_ata,
a7, b2_kit, b2_fix, b3_docs, b3_kit, f140_docs, f140_kit, pb, v140a1, v150_docs, v150_kit, v151_kit, v160_kit, v160_kit_fq160,
v160_prefreeze_release, v161 / v162 / v163 kit and records, v170_kit, v170_kit_fq170 (its live-contract tests now read the byte copy of the
v1.7.0 contract), v170_register_records (README state), and in `qa/ata_adapter/tests` v090, v0100, v0101, v0111, v0112, v0113, v0120, x143,
x144, x15 to x18.

## 4. Found on the way

- **v1.7.0 decision register, 29 short rows (P4, record format):** the v1.7.0 generator wrote its own decision rows without the
  `v163_note` cell, so `NEW_V170` stands in the wrong column. No content is lost. The published file is not rewritten; the v1.7.1 register
  fills the empty cell. Because of it one v1.7.0 test never looked at these rows for host paths; the v1.7.1 test reads every new row.
- The v1.7.0 owner-bundle builder message for a wrong bundle name and similar texts are constants of the old tool; the v1.7.1 assembler overrides
  them instead of changing the v1.7.0 file.

## 5. Freeze recipe

Private scripts: `<v1.7.1 work>/freeze`. `port_freeze.py` writes the ported ones from the v1.7.0 freeze scripts; `guard.sh`, `gate.sh`, `post.sh`,
`native171.bat` and five files in `scr` are new. Times are those of the v1.7.0 freeze (one 4-core computer). v1.7.1 has more tests: allow more for 7, 11, 13 to 15.

**Before the build**

0. Integration complete (section 2), registers `--check` clean, group and correction reviews closed. Commit = **build commit**.
1. `python3 -I port_freeze.py --commit <40 hex> --epoch <its date, YYYY-MM-DD> --tree <worktree folder>`.
2. `guard.sh fresh` must say `GUARD_OK` (phase A runs it again). It refuses when an output place exists (`q8`, `s8`, `sx171a`, build, candidate, portable, kit
   or inputs folder), a script is not filled, `PENDING_WS171` is not `()`, the open deviations of the tests, the declared list and the decision
   register differ, or less than 60 GB are free. Move an earlier attempt to its own folder; never overwrite it.
3. Stop everything else that starts R or StatExplore. `suite_g8` needs more than 10 GB of commit memory.

| # | Step | Script | v1.7.0 time | Alone? |
|---|---|---|---:|---|
| 4 | Build; source ZIP; extract; runtime inventory; self-test; kit and ATA kit; inputs as **copies**; hashes; tree difference to v1.7.0 | `phaseA.sh` | 16 min | yes |
| 5 | S170 and X171 on the **built** program | `kitearly.sh` | 1.5 min + about 1.5 min for X171 | yes |
| 6 | Full kit on the real display (551 checks), then `-NativeDialogs` | `kit.sh` | 18 min + 1.5 min | **strictly alone**; nobody uses the computer |
| 7 | ATA pilots: source, frozen (real windows), killed | `fullchain.sh` | 21 min | yes (real display) |
| 8 | Declared-skip probe; stops on an undeclared skip and on an open deviation that is not the declared strict xfail | `fullchain.sh` | 28 min | yes |
| 9 | Assemble F171, move to `q8`, bind, collect, freeze the roster, prepare the suite of record | `fullchain.sh` | 8 min | CPU only |
| 10 | Configured ATA suite (at least 500 testcases) | `phaseB.sh` | 62 min | yes |
| 11 | Bind inventory and ATA, seal, manifest, `PREFLIGHT CLEAN` | `phaseB.sh` | under 1 min | |
| 12 | Suite of record | `phaseB.sh` | 2 h 40 min | yes |
| 13 | Q1, **review gate**, network-monitor check, evidence pin, preflight | `q12.sh` | 3 h 21 min | **strictly alone** |
| 14 | Q2, **review gate**, network-monitor check, preflight | `q12.sh` | 1 h 38 min | **strictly alone** |
| 15 | Interruption demonstration, native R (worked example, AUD170 cases, new references), fixture history | `post.sh` | 5 min | yes |
| 16 | Root check | `scr/rootcheck.py` > `logs/rootcheck.txt` | 1 min | |
| 17 | Private raw ZIPs; sanitizer and privacy derivative | `scr/stage171.py`, `priv.bat` | 15 min | |
| 18 | Rehearsal contract, bundle spec, SX171OB, relocated preflight (output to `logs/bundle_pf.txt`) | `mk_offline_rehearsal_f171.py`, `bundle/mk_spec.py`, `mk_owner_bundle_f171.py`, `bundle/pf.bat` | 10 min | |
| 19 | Private delivery: spec, allow-line review, `--check`, `--out` | `scr/mk_release_spec.py`, `mk_release_v171.py` | 15 min per pass | |
| 20 | **Completion review** (Fable, independent). Input: the build commit, `q8/Results`, `s8`, the kit results, the delivery folder, these notes. Output: `review/completion/REVIEW_COMPLETION.md` with a line `Verdict: GO` or `HOLD`. A HOLD that changes a file of the build restarts at step 4 | reviewer | - | reads only |
| 21 | Evidence index: reads every item of the owner's list, exit 1 when one is missing | `scr/acceptance_index.py --out logs/acceptance_index.json` | 1 min | |
| 22 | Records: outcomes and tracker, owner steps, notes, trace, history privacy gate | see below | manual | |

`runAB.sh` runs 4 to 12 and `q12.sh` 13 and 14; both stop at the first problem. Machine time in v1.7.0 up to the end of Q2: about 10 h 20 min.

**Review gate (steps 13 and 14).** `review_gate_f171.py` accepts a stage that is not PASS only when it is listed in
`contracts/review_expected_f171.json` with a reason and shows exactly the listed numbers (Q1: 21 stages, Q2: 10). Tried on the sealed v1.7.0
sessions it stops only for the two intended differences (`v161_records`, `v171_num`). The Q output keeps four groups apart: PASS, skips,
REVIEW_REQUIRED, open deviations. A new non-versioned test file moves files between `suite_g1` to `g8`; the listed numbers must then be reviewed again.

**The owner's list "Return and acceptance"** (`E` = built program; the index of step 21 reads each source and records its SHA-256)

| Item | Source | Step |
|---|---|---:|
| Fresh full regression | `s8/reconciliation.json`: PASS, SKIP and OPEN_DEVIATION as separate totals | 12 |
| Windows display (E) | kit results; `X171.stop.*` (queued, R starting, data preparation, active fit, answer not shown, invariance) and `X171.diagram.*` (six factors, exports) | 6 |
| ATA (E) | `ata/pilots`, `ata/out_q/recon.json` | 7, 10 |
| Native R (E) | Q1 `cd_native`, `d12_d14_native`, `native_prediction`; `logs/native_r.txt`; `logs/native_v171.txt` (AUD170 cases; new references) | 13, 15 |
| Q1 / Q2 | `logs/q1_gate.json`, `logs/q2_gate.json`, `q8/Results` | 13, 14 |
| Stress, memory | `stress_native` in Q1 and Q2 (peak commit of the stage tree); kit `S170.E03` and `61.peak_memory_mb` | 6, 13, 14 |
| Cancellation | `X171.stop.*`, Q2 `q2_v171_stop`, `logs/demo_f171.txt` | 6, 14, 15 |
| Recovery | Q2 `q2_recovery`, `X171.recovery.*` | 6, 14 |
| Persistence | `S170.E02`, `X171.stop.saved_project`, Q1 `typed_history` | 6, 13 |
| Export | `S170.E01`, `X171.diagram.exports`, Q1 `native_dialogs` | 6, 13 |
| Offline privacy, developer side | `qual/netmon_Q1.check.json`, `qual/netmon_Q2.check.json`: no external endpoint, sampled once per second. Not a proof and **not the owner's G4** | 13, 14 |
| Commit, ZIPs, executable and runtime hashes | `candidate_SHA256SUMS.txt`, delivery `ledgers/RUNTIME_MANIFEST.json`, `EXECUTABLE_MANIFEST.csv` | 4, 19 |
| Dependency inventory | delivery `ledgers/DEPENDENCIES_LICENSES.csv` | 19 |
| Fixture history | `logs/fixture_history.json` / `.csv` (`tools/provenance171/fixture_history.py`); `ledgers/NEW_FIXTURES_v1.7.1.csv` | 15, 19 |
| Change list and root causes | defect register, release notes section 2, group notes | 22 |
| Independent reports | group, correction and completion reviews | 20 |
| Owner folder | SX171OB, its manifest and relocated preflight | 18 |
| Tracker with links to raw evidence | `outcomes_v171.json`, field `tracker`: path and digest from `logs/acceptance_index.json`, then `make_registers.py` | 22 |
| Prior failures, every skip | `s8/declared_skips.json` with a reason per row; superseded attempts kept in their own folders | 12 |
| Owner G4, Excel 2.23, timing | OWNER_DEFERRED / PENDING. Never filled by the developer | - |

**Step 22.** (a) `frozen`, defects and tracker in `outcomes_v171.json`; `make_registers.py`. (b) `scr/fill_owner_steps.py`. (c) Gate table of the release
notes. (d) `trace.sh`. (e) `histgate.bat`. (f) Repeat step 21. The tracker keeps outcome and owner decision apart: V171-17 is never set here.

**What may run in parallel**
- Never beside steps 5 to 8, 10 and 12 to 15: anything that starts R or StatExplore, or heavy CPU or memory work. These runs look at the R processes of the
  whole computer, so two of them see each other (v1.7.0: a false failure in the kit).
- Safe at any time: reading reviews, editing records in a different worktree, register `--check` runs that start no R.
- Safe together once step 15 is finished: steps 16 to 18 and the review of the allow lines of step 19.

**Rules**
- A new build restarts at step 4. Nothing is carried from an earlier build or from v1.7.0.
- `skips/declared_f171.json` is the reviewed v1.7.0 list (272 rows) without the unused row of `v161_records`, plus the four OPEN_DEVIATION rows (two of NUM-3, two of NUM-7) = 271 skips
  and 4 open deviations. Every added skip needs a justification before step 8. An open deviation needs a strict xfail whose reason says
  "OPEN DEVIATION <finding>, owner decision <OWN-171-nn>", its exact node id, and a decision row that is PROPOSED / PENDING_OWNER or says that the owner accepted it for v1.7.1 (section 12).
- The allow list of step 19 starts from the v1.7.0 list with the new file names. An unused line and a new hit both fail the gate.
- No tag, push, release or draft. Step 19 writes to a private folder only.

## 6. Correction round (independent review of group rec)

| Finding | Done | Evidence (`ev/rec`) |
|---|---|---|
| F1 | OPEN_DEVIATION in the rules, skip probe, roster freeze, bind, suite of record, Q stages and review gate; OWN-171-10 to -13 PROPOSED / PENDING_OWNER; NUM-1, -2, -3, -5 in the defect register | red on the old code 22 of 26, `f1_gates_red_old_code.txt`; green `f1_gates_a.txt` |
| F2 | bind, manifest, preflight and roster freeze refuse while `PENDING_WS171` is not empty | the same files |
| F3 | table above; X171 window part, native R step, fixture history, network check, evidence index (its readers tried on the v1.7.0 files) | `x171w_*.log`, `native_merged.log` |
| F4 | both groups tried, labels North / South, the other group must not be named; red control with a text that lists every group | `x171w_merged_b.log` |
| F5 | README and release notes state the scope only | register tests |
| F6 | R164-05 is OPEN until the review decides; wording of the late writer and of the measured depth | `R164_05.md` |
| F7 | copies with a byte comparison, guards before every output place, v1.7.1 names of the delivery ledgers, date as a parameter | syntax check; the guard was run and refuses |

**X171 before and after.** On the v1.7.0 code: the three AUD170 checks, Stop while R starts, the six-factor view and its controls fail; exports and the small
control pass. On a patched copy with `pre` b3f86edc and the uncommitted state of `stop`: 18 of 19 pass.

**Second review (R2-1 to R2-4).** Every expected failure (xfail) that is not an OPEN_DEVIATION row is a problem in the skip probe, `check_junit` and the source
stages, whatever its category and wherever it is raised. The only exception is the list `HISTORY_XFAILS`: the five strict history xfails of v1.7.0 (DEV-170-03 /
DEV-170-D01). A search of the sealed v1.7.0 suite of record, Q1 and Q2 found no other xfail. The review gate compares the skipped test ids of
`suite_g` stages, and the Stop red control names the six phases that must fail. Red on the code before: `r2_gates_red.log`.

**Finding for group stop (REC-S1; corrected by that group in 7a14cd1c).** `X171.diagram.small_control` failed there: in a real 1536 x 864 window the diagram pane is about 500 px wide. A
model with two factors and three items needs scale 0.69 to be shown whole, as v1.7.0 did (names 7 px high). The new minimum scale of 0.85 cuts
the second factor's items off. The group's own test uses a wider page.

## 7. Open items

- Owner (OWN-171-10 to -15 and -17 to -19 were decided on 27 December 2026, section 12): PERF171-C1, PERF171-C2, INT-171-01 to -05 and every open v1.7.0 question.
- Group `pre`: GO in round 4. Four known limits were accepted with OWN-171-19 (section 12).
- Tracker rows V171-05, -11 and -12 stay PENDING until the review and, for V171-12, the rerun on the merged tree.
- Not run: any build, the real-display kit, the configured ATA suite, the suite of record, Q1 / Q2, `post.sh` as a whole.

## 8. Integration on the merged tree

Merged: dev/v171 7837570c (stop 03adb5e1, pre 668c93fe, num 22860d7e). `PENDING_WS171` is `()`.

- **Records.** Ten new refusal ids; OWN-171-14, -15, -17 and -18 PROPOSED; OWN-171-16 DECIDED (known-issue notice of v1.7.0 only). The register has 38 rows of
  this round. Status CORRECTED means that a review closed the item. CORRECTED_PENDING_REVIEW means that the correction and its tests exist, but no
  review covers it yet.
- **Open deviations.** Two tests of NUM-3 and two of NUM-7. The reason text of NUM-7 was brought to the common form; no assertion changed.
- **No byte copy had to change.** The X21 reference data, the kit data files and the generated runner tools equal their regeneration.
- **`docs/v1.7.0/make_capability_register.py --check` and `docs/v1.7.0/binding/make_routes.py --check` report a difference.** That is expected: they compare
  v1.7.0 lists with the code of 1.7.1. The v1.7.1 files replace them.

| Run on the merged tree (offscreen, no build) | Result | Log (`ev/rec`) |
|---|---|---|
| X171, 19 checks, and five red controls | 6 passed; 19 of 19 checks green | `int_x171.log` |
| Gates, registers, runner history, README tests | 103 passed, 3 skipped | `int_rec.log` |
| Kit, runner F171 with real assemblies, native R (both parts), owner bundle, delivery tool, v1.7.0 kit and runner | 82 passed | `int_kit.log` |
| Older records and documents, repository ATA tests, ledger | 61 passed, 5 skipped | `int_docs.log` |
| ATA adapter tests, live fits of this source with the R of the v1.7.0 portable | 299 passed, 201 skipped (need the configured archives) | `int_ata.log` |
| Group num | 183 passed, 4 open deviations | `int_num1.log`, `int_num2.log` |
| Group pre | 180 passed | `int_pre.log` |
| Group stop | 148 passed | `int_stop.log` |
| S170 case, SEM routes and engine | 35 passed, 2 failed: the v1.7.0 route roster lacked the ten new ids. Corrected (next point), rerun 19 passed | `int_v170.log`, `int_routes.log` |

- **Route roster.** The published `docs/v1.7.0/binding/ROUTES_v1.7.0.csv` stays as it is. `docs/v1.7.1/make_routes.py` writes `ROUTES_v1.7.1.csv` (96 rows, 10 new,
  each with a test). Successor edit in `tests/test_v170_integ_routes.py`: two tests leave out the reviewed new ids.
- One ATA run with the v1.7.0 configured environment was started by mistake and stopped (`int_ata_wrong_env_stopped.log`). Its failures compare this
  adapter with v1.7.0 archives and mean nothing. The configured suite needs the pilots of the new build (step 10).

**After a later small merge**
1. `git merge dev/v171`. New refusal ids: field `new_refusal_ids` in `outcomes_v171.json`.
2. A review result: set `status` and `reviewer` of the rows in `outcomes_v171.json`; for `pre` these are PRE-F1 to PRE-F7, AUD170-001, AUD170-002, NUM-6 and
   V171-06 to V171-08.
3. `make_registers.py`, `make_capability_register.py`, `make_routes.py`, then every `--check` script.
4. A new or removed open deviation: the declared list, `review_expected_f171.json` and a decision row. `guard.sh` and the roster freeze refuse a difference.
5. Rerun `tests/test_v171_kit_cases.py`, `test_v171_kit*.py` and `test_v171_rec*.py`, and the suites of the changed group.

## 9. Third review: record findings

- **R3-1, R3-3.** The six findings of the second review of group `pre` are OPEN rows (PRE-R2-1 to -R2-6). The four faults of v1.7.0 that this review graded are PRE-V1 to
  PRE-V4. Every listed P4 finding has a row. OWN-171-19 was reserved for second-order models; it was not needed for them (section 10 uses the id for the four open limits).
- **R3-2.** The numbers of the unit range stand in one place: release notes, "Qualified range of units" (filled in section 10).
- **R3-4.** The notice for a record that cannot be checked no longer names the cause; the log does. `tests/fixtures/v171/stored_v170` holds a project that the
  unmodified v1.7.0 wrote: a WLSMV solution on its limit, stored as interpretable with a standard error.
- **Review of group `stop`, round 4: GO.** STOP-R3-1 is closed. STOP-R4-1 is added to OWN-171-17 and, append-only, to `WS_STOP_NOTES.md`.

## 10. Records before the freeze (group pre: GO, round 4)

- **Closed:** PRE-R2-1, -R2-2, PRE-V3, -V4, PRE-R3-1, -R3-3, -R3-4, NUM-R4-2 to -R4-4 and REC-R3. NUM-R4-3 was found present by the reviewer but not rerun.
- **CORRECTED_PENDING_REVIEW:** PRE-R2-3 to -R2-6. The corrections and their tests exist, but the reviews of rounds 3 and 4 do not name them. (Closed in round 5, see section 11.)
- **PARTLY_CORRECTED** (new status): PRE-R3-2. The rest is PRE-R4-1.
- **OPEN, for the owner (OWN-171-19):** PRE-R4-1, -R4-2, -R4-3 and PRE-R3-5. A test of the registers keeps them OPEN; only the owner's decision may change that.
- **New refusal id** `sem.nested.nesting_unverified`: 11 new ids, `ROUTES_v1.7.1.csv` 97 rows (11 new).
- **Release notes:** the range table separates what the data check accepts from what was tested. The value for the mean of an outcome or indicator comes from the raw
  grid files (factor models at 1,000,000 SD: 120 cells, all converged, estimates within 3.1e-5 SE); `WS_PRE_NOTES.md` does not repeat it for the final text.
- **Pins that did not change, with the reason:** kit contract (551 checks; no case or id touched), runner stage list (no new test file, so the same stages; the
  roster counts the tests itself), the review gate list and the declared skips (no new skip or xfail), ATA adapter (no refusal id of its cases changed). S170.B07
  still expects `sem.nested.not_nested` for the wrong direction, which this version still gives.
- **Freeze recipe (section 5): no step changed.** `test_v171_pre_fits.py` has grown, so steps 8, 12 and 13 take longer.

## 11. Freeze attempt 1 (build commit 3648eafe) and the second build commit

- **Result of attempt 1:** early kit 42 of 42, real-display kit 551 of 551, configured ATA 500 of 500, suite of record 11,417 PASS, 271 declared skips, 4 open
  deviations and **1 FAIL**: `test_v151_store.py::test_SX150_AUD_020_positive_control_older_projects_open_unchanged_without_dropped_data`. Verdict NOT_RECONCILED; Q1 and Q2 were not started.
- **Cause:** a fault of the test's file selection, not of the program. It opens every `.sxp` below `tests/fixtures` and expects file format 2 or older. The new fixture
  `v171/stored_v170/stored_v170_wlsmv_bound.sxp` was written by v1.7.0 (format 5). The test now leaves out `v171` as it already did `v151`, and asks for
  all 13 older projects instead of at least 10. The group and merge runs had not included this file.
- **Killed-worker pilot:** 26 cases without a pass instead of 22 in v1.7.0. ATA-228 to -231 (CFA / SEM) now need more than the 3 seconds after which this pilot kills
  the worker, because every fit is checked; in the pilots without a kill they pass (4.5 to 5.2 s instead of 2.7 to 3.0 s for -230 and -231). Stated in the release notes.
- **Nothing is carried over:** the second build commit repeats every step from step 4. The outputs of attempt 1 are kept in their own folder.
- **Also in the second build commit:** README copy of the extended v1.7.0 notice, two sharper sentences and the time note in the release notes, PRE-R2-3 to -R2-6 closed (review round 5).

## 12. Freeze attempt 2 (build commit ce067660) and the owner's decisions

**Results so far.** Early kit 42 of 42; real-display kit 551 of 551 and native dialogs 9 of 9; configured ATA 500 of 500; suite of record RECONCILED: 11,693 tests, 11,418 PASS,
271 declared skips, 4 open deviations, 0 FAIL. Q1: 76 stages pass, 21 REVIEW_REQUIRED as listed. Repeated Q2: 38 pass, 10 REVIEW_REQUIRED as listed. No stage
failed; in both rounds `matched_power` (REVIEW_REQUIRED) holds one check with status FAIL, `Q2-POWER-ENV` (names and versions of the environment differ from the reference run; the other 12 pass; declared in
`review_expected_f171.json`, OWN-163-04). `post.sh`: interruption demonstration 14 of 14,
native R (worked example equal; AUD170 cases and new references pass), fixture history PASS (23 files, 13 commits). Root check: 5 characters accepted, 9 and 10 refused.
Owner bundle: 32 of 32 files verified, relocated preflight READY. The delivery, the evidence index and the completion review were not finished when this was written.

- **Q1, network check read too early.** The check read the monitor file 0.6 s before the monitor wrote its END line, so it said REVIEW ("not complete"). The same file was
  checked again after the END line: complete, 7,958 samples with processes, no external endpoint. Q1 was not rerun. The first check result is kept. The gate script now waits
  for the END line.
- **What the Q1 monitor file shows.** One sample per second, and a line only while R or the application runs. There is no heartbeat in between: the longest stretch without a line is
  863 s. So the file cannot show by itself that the monitor ran in these pauses; its last line says that it took 12,891 samples in all. It is developer-side evidence, not the owner's G4.
- **Q2 repeated.** The first Q2 met its review gate (38 pass, 10 REVIEW_REQUIRED). Its monitor process was ended from outside at 02:59:35; the cause is not established. About
  1 h 52 min were not monitored. The round is kept but is not the round of record. Q2 runs again in full with two monitors, a heartbeat line per sample and a limit
  that was fixed before the run: no gap over 30 s in the merged record. Result (04:54 to 06:59, `SX_F171_Q2_20261227_065908_de3ee7a7.zip`): same stage numbers as the first round; both
  monitors complete, 11,660 samples with processes, no external endpoint, largest gap 1.7 s. This is the round of record. The archive of the first round
  (`SX_F171_Q2_20261227_045109_5bd8daef.zip`) is kept beside it.
- **Memory.** The wait for 11 GB of free commit memory before Q1 was dropped on the owner's request. The lowest free commit memory measured up to 04:57 was 2.3 GB (at 04:02, during the
  first Q2; one reading every 30 s).
- **Killed-worker pilot:** 31 cases pass, by design fewer than the 55 of the other two pilots.

**Owner's decisions of 27 December 2026.** OWN-171-10 to -15 and -17 to -19 are accepted as recommended, one by one. OWN-171-20 authorizes the publication once the completion review is clean. INT-171-01
to -05, PERF171-C1, PERF171-C2 and every older carried item stay open.

- **Registers.** New status words: OPEN_DEVIATION_ACCEPTED_BY_OWNER (NUM-3, NUM-7), LIMIT_ACCEPTED_BY_OWNER and RESTRICTION_ACCEPTED_BY_OWNER. The generator refuses them unless the row
  names a decision in which the owner accepted it. They never mean a pass.
- **Rule for open deviations.** The build was bound while both decisions were pending, and its tools required that. After the build, `tools/fq171/f171_rules.py` also accepts a decision that
  says "Accepted by the owner on <date> for v1.7.1". Without this change a new freeze from this tree would be refused. Nothing else in the rule changed: strict xfail, exact id, finding and
  decision are still required. The runner of the build holds the earlier text.
- **Texts that were frozen with the build** still say "not approved; owner decision pending" (suite of record, review gate, roster) and "private candidate" (the README inside the portable and the
  source ZIP). They were true when they were written and are not changed.

**From the private delivery to a release.** The files in `assets/` and their `SHA256SUMS.txt` can be published byte for byte, as for v1.7.0. `PRIVATE_DELIVERY.txt`, `RELEASE_MANIFEST.json` and the ledgers stay
private; v1.7.0 did not publish them either. The delivery must be assembled without the owner bundle, because `SHA256SUMS.txt` lists every asset.

**Trace.** `Gate_Register_v1.7.1.csv` is new: the trace tool needs a gate register, and v1.7.0 had none, so no trace was made for that version. It records what was run and never says PASS.
Result: `qualification/trace_v171`, 769 rows. No row has failing evidence or an undeclared skip. 754 rows have passing evidence or a verified refusal, 7 have partial evidence (6 declared skips
or older history, V171-08 the open deviations), 8 rest on gate records. 25 rows are marked as gaps, for these reasons:
- 23 rows: words, not evidence. The tool was written for v1.6.1 and does not know the text "v1.7.0 trace: ..." (and "REFUSE_WITH_REASON") that the capability register has used for refusal
  ids since v1.7.0. All tests of these rows pass or their refusal is verified.
- `I04.refuse.reiter_domain` and `G08.gate`: the same gaps as in v1.6.3.
- One named item, a CSV file of v1.6.4, is not a test and so is not in the suite. The 275 "declared skips" that the tool counts are 271 skips and 4 open deviations. In `run.json` the folder of the suite
  is written as `<suite of record>`.

**Filled after the completion review:** `@@REVIEW` in the release notes; tracker rows V171-12, -13, -14 and gate G6; the digest of the evidence index. V171-15 to -17 belong to the owner.

## 13. Completion review: interim findings

- **CR-1 (proposed P3).** A wrong chi-square is shown as interpretable for one family of models: two groups, a factor that depends on a predictor, equal regressions, group means of the predictor very
  far apart. Row CR-1 is OPEN. OWN-171-21 is PROPOSED: the owner's answer of 27 December came before this finding and does not cover it. The measurements are the reviewer's. Errors above the tolerance
  were seen from 900 SD apart (that fit was withheld for another reason) to 1,900 SD; at 600 SD apart the value was right; the distances between were not measured. The error does not
  grow evenly with the distance. One constant for both groups cannot bring both means near zero, so the release notes give no such advice. The earlier grids added one constant to the whole
  column, so their groups had about the same mean. The range table now says so.
  **Decided later the same day:** the owner accepted CR-1 as a documented limit (OWN-171-21). The row is now LIMIT_ACCEPTED_BY_OWNER, and the review verdict changed from HOLD to GO.
- **CR-2.** The release notes say that the README inside the two ZIP files still calls 1.7.1 a private candidate.
- **CR-3.** The network row now separates Q1 (one monitor, no heartbeat) from the repeated Q2 (two monitors with a heartbeat). The reviewer's count for Q1: the monitor cannot have stood
  still for more than about two minutes in total.
- **CR-4.** The 271 declared rows are 266 skipped tests and 5 strict expected failures of v1.7.0 history (DEV-170-03, DEV-170-D01). They ran and failed as expected. The declared list and the runner count
  them as skips, as in v1.7.0.
- **CR-5, evidence sanitizer.** The first sanitizing run after `post.sh` refused both raw archives with "e-mail address"; the log is kept (`priv.first_refused.txt`). The matches were R code: the
  fitting method of 1.7.1 writes slot expressions (object, at sign, slot) into the recorded R scripts. The runner archive was refused because its test roster holds the names of the
  sanitizer's own red tests. The exceptions, added after the build in de8b4241:
  - 17 exact, case-sensitive expressions. Slots of `lavmodel`: ceq.JAC, ceq.nonlinear.idx, ceq.simple.only, cin.linear.idx, cin.nonlinear.idx, cin.simple.only, eq.constraints, m.free.idx, nx.free,
    x.free.idx. Slots of `m`: ceq.JAC, ceq.function, ceq.nonlinear.idx, ceq.rhs, cin.function, eq.constraints. Slot of `ss`: missing.flag. A test checks that each is in the source.
  - an address-like text inside the brackets of the test name `test_FRZ170_real_looking_addresses_stay_hits[...]`, at most 40 characters after the bracket.
  - Reviewer's judgement: this does not weaken the privacy gate. The search for the real identity values runs first and separately, near misses stay hits, and the reviewer's own scan of both raw
    archives found no real address. What remains: an address-like text of at most 40 characters inside that one test name would pass.
- **CR-6 (observation).** The last keyboard or mouse input was at 03:34:06, inside the first Q2 (02:38 to 04:51), a round with real windows. That round is not the round of record. There was no input
  during Q1 and none during the repeated Q2. This does not explain why the first monitor ended at 02:59:35; that cause stays not established.
