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

**Missing: a kit case for the page in a real window** (import to result, Stop in three phases, plots, out-of-date results: MA-027, MA-028, MA-031, MA-034). It needs the merged page. Until it exists, `PENDING_WS180` in `tools/fq180/f180_rules.py`
contains `page_case`, and the runner refuses to bind anything.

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
3. Write the page case and add it to `contract.py`, `f180_rules.NEW_CASE_IDS` and the counts (571). Then `PENDING_WS180 = ()`.
4. README: section "New in 1.8.0 (private candidate ...)" and "Download (1.8.0): not available yet"; "Current version" stays 1.7.1 until publication. Release notes. Older
   README tests (`test_v161_records.py`, `test_v170_register_records.py`, `test_v171_rec_registers.py`) read the words "private candidate" and need one more successor branch then.
5. `python tools/fq180/version_step.py --write`. One place, eight replacements; it refuses when a text is not found. Tried here and taken back: 292 version, kit,
   record and runner tests passed, 0 failed.
6. Every `--check`: `port_f180.py`, `mk_offline_f180.py`, `mk_perf_protocol_f180.py`, `make_v180_kit_data.py`.
7. Build commit. Then the freeze scripts (private; `port_freeze.py` fills commit, date and worktree).

## 7. Refusal ids that no v1.8.0 test on this branch names

20 of the ids in `analysis/meta/refusals.py`, listed by `make_code_registers.py`. Tests of the page, plots and exports may cover some; look again after the merge.
