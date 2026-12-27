# Workstream kit (v180/kit): install and return, acceptance kit, runner, records

No version change, no build, no qualification run was made. Raw logs: private folder `ev/kit`.

## 1. Install, upgrade, return, uninstall (44E, 44F)

**What exists.** Since 1.5 only the portable ZIP is published. For it: install = extract into a new folder; upgrade = extract the new version into its own new folder and
start it with the same settings; return = start the old folder; uninstall = delete the folder. Every build also makes an Inno Setup installer; it stays private (45A-07).

| Tool (`tools/platform180`) | Shows | Person needed |
|---|---|---|
| `trial.py` | the portable path with the real programs in isolated folders, 27 checks for a build (24 in a rehearsal) | no |
| `installer_trial.py` | the logic of `packaging/statexplore.iss`: install, upgrade and uninstall refused while the program runs, a stopped upgrade repaired, nothing old left, user files kept, 10 checks | no |
| `Platform_Snapshot.ps1` | reads program files, documents, settings, shortcuts, list entries and processes before and after a step, and compares | yes, part A of the owner steps |

- **Isolation of `trial.py`:** own profile, TEMP, LOCALAPPDATA, APPDATA and USERPROFILE for every start; no R or Python of the computer on the PATH; offscreen display. The user's own settings are
  read before and after and must be equal. The previous version is hashed before and after and never written.
- **Rehearsal (1.7.1 as the new version, 1.6.3 as the old one, a format-5 project as the "newer" one): 24 of 24 checks in 334 s.** A rehearsal says so in its verdict and is no evidence for a release.
  The first two rehearsals failed one check because of the tool (PATH without PowerShell; fixture folder of the kit missing); both logs are kept.
- **The published 1.7.1 refuses a real format-6 project** ("saved by a newer StatExplore version"), leaves the file unchanged, and opens the backup that 1.8.0 made at the first save.
- **Defect INST-180-01, corrected (private installer only).** While StatExplore ran, an upgrade replaced files, and an uninstall removed files and left `StatExplore.exe` behind. Red: 7 of 10 with the old script. Now both stop
  before the first change and say why: 10 of 10. The variant `IsolatedTest` of the script writes no list entry and no shortcuts; a release never uses it.

**Not shown by any script, and open:** the real `Setup.exe` with its prompts, list entry and shortcuts; an account without administrator rights; a full disk; the network really switched off (here
connections are sampled once per second); closing the window by hand. These are part A of `OWNER_ATTENDED_STEPS_v1.8.0.md`, in a separate Windows account. **A clean computer is not available: unresolved scope, never a pass.**

## 2. Acceptance kit SX-ACC-1.8.0-1

= `SX-ACC-1.7.1-1` unchanged (551 checks, 12 measurements) + case **X180** (20 checks, about 8 s): five measures, Mantel-Haenszel, zero cells, 17 refusals before R starts, moderators, leave-one-out, regression test, failed fit,
R script in a new session, packages from the program's own library only, project format 6. Expected numbers come from `tests/fixtures/v180/reference` (no metafor), embedded by `tools/make_v180_kit_data.py`. All 20 pass
from source; two red controls (wrong method, missed refusal) fail as they should.

Case **P180** (10 checks, about 40 s, `cases_v180_gui.py`) drives the Meta-analysis page in two real main windows without sending input to the desktop: worked example from suggested columns to the
reference result; a zero cell with its choice; forest, leave-one-out and funnel plot with a selected study; out-of-date marking and undo; export refused while out of date, without a file; reopening; Stop while waiting, while R
calculates (its process ends) and after the answer, and the reference result after each Stop. Green from source, offscreen. Red control: a page that calls every result current fails exactly the out-of-date check. Together
**581 checks**. The publication export dialog is not driven, because it is not in the page yet; P180 checks the export function and the page's own refusal.

## 3. ATA adapter 0.13.0

Candidate 1.8.0, contract 1.11.0 and every scorer unchanged, runtime rule `CANDIDATE_INVENTORY_1.8.0`: 168 packages, 9,060 files. The inventory is **provisional**: it is made from the 1.7.1 portable and `r/library_v180` with the
build's own merge code (`emulate_180.py`). After the build: `build_inventory.py`, then `INVENTORY_BOUND_180 = True`; the kit builder refuses before that. The three pilots of 1.7.1 replay with `--legacy` (checked).

## 4. Runner F180 (`tools/fq180`)

Rules over the unchanged F171 rules; tools ported by `port_f180.py`. Q1 103 stages (+6), Q2 50 (+ `q2_v180_meta`, `q2_v180_fix`). Three R addition libraries are required. Root limit 6 characters as before (planned: `q9`). No new entry in the list of accepted
review stages. NUM-3 and NUM-7 stay open deviations. `build_integrity.py` checks the ten rows of MA-043; on the 1.7.1 build it fails the rows it must fail. Rows 7 (kit result) and 10 (second build) are NOT RUN without their input.

## 5. Records

`outcomes_v180.json` is the only file to edit. `make_registers.py` writes decisions, defects, the 69 checks, traceability and gates; a PASS needs build, test ids, value, evidence hash and reviewer, and the attended checks also a date. `make_code_registers.py` writes the
capability register and the refusal roster from the live code. `make_excel_checklist_v180.py`: C1 to C6 again and M1 to M6 for study tables typed in Excel.

## 6. For the integrator, in this order

1. Merge all groups. New SEM refusal ids: `new_sem_refusal_ids` in `outcomes_v180.json`. Then `make_registers.py`, `make_code_registers.py`, `make_excel_checklist_v180.py` and their tests. The two v1.7.1 tests of the live refusal ids
   (`test_v171_rec_registers.py`) then need the same successor rule that v1.7.0 got.
2. A changed teaching library: the kit pin `TEACHING_LIBRARY_MANIFEST` (contract.py) is derived again, and `test_v171_kit.py` / `test_v180_kit.py` get that one exception.
3. Steps 1 and 2 in one script: `python tools/fq180/rederive_v180.py` lists every change and puts the files back; with `--write` it keeps them. It derives the teaching pin, new SEM refusal ids, the groups still pending in the runner,
   the ATA digest and every generated file, and refuses to keep anything while a generator fails. The older tests already accept the derived values.
4. README: section "New in 1.8.0 (private candidate ...)" and "Download (1.8.0): not available yet"; "Current version" stays 1.7.1 until publication. Release notes. Older
   README tests (`test_v161_records.py`, `test_v170_register_records.py`, `test_v171_rec_registers.py`) read the words "private candidate" and need one more successor branch then.
5. `python tools/fq180/version_step.py --write`. One place, eight replacements; it refuses when a text is not found. Tried here and taken back: 292 version, kit,
   record and runner tests passed, 0 failed.
6. Every `--check`: `port_f180.py`, `mk_offline_f180.py`, `mk_perf_protocol_f180.py`, `make_v180_kit_data.py`.
7. Build commit. Then the freeze scripts (private; `port_freeze.py` fills commit, date and worktree).

## 7. Refusal ids

Every id in `analysis/meta/refusals.py` is reachable and named by a test. 15 ids that no test of the merged tree named have a direct test in `test_v180_meta_ids.py`; a guard there fails for a new id without one.

## 8. Ending what was started

A `timeout` in WSL ends only its Linux side; the Windows program goes on. `trial.py` and `installer_trial.py` therefore put themselves into a Windows job object: everything they start ends with them, also after a kill from outside, and
`--max-minutes` (40 and 30) ends the tool itself. Tested with a program that ignores its parent. The runner already does this for every stage (`f170_proc.run_tree`, job object, own time limit). The freeze scripts use no WSL `timeout`.
