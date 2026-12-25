# Workstream rec (v1.7.1, group D): version, kit, runner, records, traceability, freeze recipe

Branch `v171/rec` from 339b3905. No build, tag, push or publication. Raw logs: private folder `ev/rec`.

## 1. What was done

| Item | Result |
|---|---|
| Version | 1.7.1 in `__init__.py`, `pyproject.toml`, the installer script and the kit texts; no candidate label. README: "New in 1.7.1 (private candidate …)"; 1.7.0 stays the published download |
| Kit | `SX-ACC-1.7.1-1` = `SX-ACC-1.7.0-1` unchanged (532 / 12) + case **X171** (7 checks, AUD170-001 / -002) = 539 / 12. X171 asks whether a problem NAMES the item and the group; it assumes no id of a new issue |
| ATA | adapter **0.12.1**. A new version is needed because 0.12.0 refuses a build that reports 1.7.1. Contract, scorers, workers and runtime rule unchanged; the three v1.7.0 pilots replay with `--legacy` and are refused as current |
| Runner | **F171** `tools/fq171`: rules over the unchanged F170 rules, token port with exact-count patches. Q1 97 stages (F170 91 + 6), Q2 47 (45 + `q2_v171_pre`, `q2_v171_num`). The assembly adds no folder level: measured depth 227 as F170, so the Q1 root limit stays **6 characters**. `f170_root.py` / `f170_proc.py` are used unchanged |
| Timing | PERF171-REV-1 = PERF170-REV-1 (never run) with label v171. Target and optional block: "TO BE CONFIRMED BY THE OWNER" |
| Owner | bundle builder SX171OB, `EXCEL_CHECKLIST_v1.7.1.md` (same 10 cases and lines as v1.7.0), `OWNER_ATTENDED_STEPS_v1.7.1.md` (DRAFT). Offline G4 = OWNER_DEFERRED, Excel section 2.23 and timing = PENDING |
| Delivery | `tools/release/mk_release_v171.py`: the unchanged v1.7.0 assembler with v1.7.1 data; the spec must say `PRIVATE_CANDIDATE`; no network, git or gh code |
| Registers | decision, defect, traceability, capability register and the owner's closure tracker, all generated |
| V171-05 / R164-05 | `R164_05.md`: of the 14 checks 6 reproduce a defect on the old code, 4 are controls, 4 are new capabilities |
| V171-11 | private ledger (every Q1 / Q2 member) + `tools/provenance171/q_ledger.py` + the public digest page `Q_LEDGER_v1.7.0.md`. Every difference is explained by the sanitizer |
| V171-12 | AUD163 regressions on this branch: section 3. They must run again on the merged tree and on the frozen build |

## 2. Integration: one data edit

1. Merge the groups. Then set in `docs/v1.7.1/outcomes_v171.json`: `new_refusal_ids` (every new SEM refusal id) and, per defect, status, fix
   commit, tests, evidence and reviewer. A tracker row leaves PENDING only with Build, Test IDs, After, Evidence and Reviewer.
2. `python docs/v1.7.1/make_registers.py`, then `make_capability_register.py` (application Python). Both refuse incomplete rows. The v1.7.0
   capability test already follows the reviewed list (successor edit in `tests/test_v170_register_records.py`).
3. `tools/fq171/f171_rules.py`: `PENDING_WS171 = ()`. Test files must be named `tests/test_v171_{num,pre,stop,rec,kit}*.py`; `v171_other` must stay empty.
4. `python tools/fq171/port_f171.py --check`, `mk_offline_f171.py --check`, `mk_perf_protocol_f171.py --check`, `make_excel_checklist_v171.py --check`.
5. Read README "New in 1.7.1" and `RELEASE_NOTES_v1.7.1.md` against the real outcomes: the lines about Stop, diagrams and numerical references
   describe the required result, not a verified one. Change them where a route ends as a proposed restriction.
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

**Red before the corrections.** X171 on the v1.7.0 application code: exactly `X171.coverage.item_absent_in_group`,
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

Private scripts: `<v1.7.1 work>/freeze`, written by `port_freeze.py` from the v1.7.0 freeze scripts (paths, names and the build commit are
mapped in one table). Durations are those of the v1.7.0 freeze (build 3d2316f9, one 4-core computer); v1.7.1 has more tests, so allow more for steps 8, 11 and 13.

**Before the build**
0. Integration complete (section 2), registers `--check` clean, group reviews closed. Commit = **build commit** in the freeze worktree.
1. `python3 -I port_freeze.py --commit <40 hex> --tree <worktree folder>`: fills the commit into every script. Check that the short roots `q8`,
   `s8` and `sx171a` do not exist on the work drive and that more than 60 GB are free.
2. Stop everything else that starts R, StatExplore or a browser-size program. Free memory: `suite_g8` needs more than 10 GB of commit memory.

| # | Step | Script | v1.7.0 time | Alone? |
|---|---|---|---:|---|
| 3 | Build | `phaseA.sh` (`build.bat`) | 11 min | no test job beside it |
| 4 | Source ZIP, extract, runtime inventory = pin, full self-test, kit ZIP, ATA kit, input links, hashes | `phaseA.sh` (`chain.sh`) | 2 min | yes |
| 5 | Tree difference to the v1.7.0 portable | `phaseA.sh` (`treediff.py`) | 3 min | reads files only |
| 6 | S170 and X171 on the **built** program | `kitearly.sh` | 1.5 min | yes |
| 7 | Full kit on the real display, then `-NativeDialogs` | `kit.sh` | 18 min | **strictly alone**; nobody uses the computer |
| 8 | ATA pilots: source, frozen (real windows), killed | `fullchain.sh` (`ata/pilots.bat`) | 21 min | yes (real display) |
| 9 | Declared-skip probe on the clean extract; stop on any undeclared skip | `fullchain.sh` (`skipprobe/probe.bat`) | 28 min | yes |
| 10 | Assemble F171, move to root `q8`, bind hashes / provenance / acceptance / recovery / offline, collect, freeze the roster, prepare the suite of record | `fullchain.sh` (`mkrunner.bat`, `fq/*.bat`) | 8 min | CPU only |
| 11 | Configured ATA suite in qualification mode (at least 500 testcases) | `phaseB.sh` (`ata/run_q.bat`) | 62 min | yes |
| 12 | Bind inventory and ATA, seal, manifest, `PREFLIGHT CLEAN` | `phaseB.sh` (`fq/bind2.bat`) | under 1 min | |
| 13 | Suite of record (root `s8`, both R libraries) | `phaseB.sh` (`sor/sor_launch.bat`) | 2 h 40 min | yes |
| 14 | Q1, review rule "no FAIL / BLOCKED", evidence pin, preflight | `q12.sh` | 3 h 21 min | **strictly alone** |
| 15 | Q2, preflight | `q12.sh` | 1 h 38 min | **strictly alone** |
| 16 | Interruption demonstration: copy the assembled runner template to the short folder that `demo.bat` names, then run it | `demo.bat` | 2 min | yes |
| 17 | Root check; native R reference with the bundled R | `scr/rootcheck.py`, `nativer.bat` | 1 min | |
| 18 | Private raw ZIPs; sanitizer and privacy derivative | `scr/stage171.py`, `priv.bat` | 15 min | |
| 19 | Rehearsal contract, bundle spec, SX171OB, relocated preflight | `mk_offline_rehearsal_f171.py`, `bundle/mk_spec.py`, `mk_owner_bundle_f171.py`, `bundle/pf.bat` | 10 min | |
| 20 | Private delivery: spec, allow-line review, `--check`, then `--out` | `scr/mk_release_spec.py`, `mk_release_v171.py` | 15 min per pass | |
| 21 | Records: `frozen` and outcomes in `outcomes_v171.json`, owner steps, notes, trace | `scr/fill_owner_steps.py`, `make_registers.py`, `trace.sh` | manual | |
| 22 | History privacy gate over the new commits | `histgate.bat` | 1 min | |

`runAB.sh` runs steps 3 to 13 in this order and stops at the first problem; `q12.sh` runs 14 and 15. Machine time in v1.7.0 from the build to
the end of Q2: about 10 h 20 min.

**What may run in parallel**
- Never beside a kit, pilot, ATA, suite-of-record, Q1 or Q2 run: anything that starts R or StatExplore, or heavy CPU or memory work. These runs look at
  the R processes of the whole computer, so two of them see each other (v1.7.0: a false failure in the kit).
- Safe beside every step: reading reviews, editing records in a different worktree, register `--check` runs that start no R.
- Possible beside step 8 or 9 but not measured in v1.7.0: step 10 up to the offline inventory (hashing and file copies).
- Safe together: steps 17 to 19 and the review of the allow lines of step 20, once Q2 is finished.

**Rules kept from v1.7.0**
- A new build restarts at step 3. Nothing is carried from an earlier build; every superseded attempt is kept in its own folder.
- `skips/declared_f171.json` starts as the reviewed v1.7.0 list (272 rows). Every added row needs a justification before step 13.
- The allow list of step 20 starts from `deliver171/release_allow_v171.draft.txt` (the v1.7.0 list with the new file names). An unused line and a new
  hit both fail the gate; review each new hit, never use a pattern.
- Offline G4 is not run. Excel section 2.23 and timing are not run by the developer.
- No tag, push, release or draft. Step 20 writes to a private folder only.

## 6. Open items

- Owner: PERF171-C1 (timing target), PERF171-C2 (optional block; proposed: not run), ratification of INT-171-01 to INT-171-05, and every open v1.7.0 question.
- `R164-05` and the tracker rows V171-05, V171-11 and V171-12 stay PENDING until the group review and, for V171-12, the rerun on the merged tree.
- Not run here: any build, the real-display kit, the configured ATA suite, the suite of record, Q1 / Q2.
