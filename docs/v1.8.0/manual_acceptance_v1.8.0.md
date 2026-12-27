# StatExplore 1.8.0: manual acceptance plan for the portable application

Shipped with the acceptance kit. The plan of 1.7.1 (`docs/v1.7.1/manual_acceptance_v1.7.1.md`) stays as history; its items 2.1 to 2.38 are repeated on this build
unchanged. Nothing qualified on 1.7.1 (build `ce067660`) is carried over. Automated offscreen runs, automated runs on the real display, operator steps and
owner-attended steps are recorded separately. An offscreen result never counts as a real-display result.

## 0. Identify the candidate

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.8.0` |
| `StatExplore\_internal\statexplore\_build.json` | version 1.8.0, `"clean": true`, the build commit bound in the runner (`BINDING_F180.json`) |
| `StatExplore.exe` SHA-256 | `exe_sha256` in the kit's `expected_build.json` |
| R packages | 168: the 163 of 1.7.1 unchanged + metafor 5.2-1, metadat 1.6-0, mathjaxr 2.0-0, pbapply 1.7-5, digest 0.6.39 |

If any of these differ, stop.

## 1. Automated parts

1. **Kit `SX-ACC-1.8.0-1`**: `Run_Acceptance.cmd "<folder>\StatExplore\StatExplore.exe" -RealDisplay`. **581 checks and 12 measurements** = the 551 and 12 of
   `SX-ACC-1.7.1-1` unchanged + the 20 checks of case X180 (meta-analysis against independent references) + the 10 checks of case P180 (its page in a real window). Pass: exit code 0, 581 of 581, 0 Qt widget dialog
   interactions. Then once with `-NativeDialogs` (9 of 9).
2. **ATA adapter 0.13.0**, `ATA-CONTRACT-1.11.0` unchanged (57 cases), runtime rule `CANDIDATE_INVENTORY_1.8.0`: frozen, source and killed pilot; configured suite with at
   least 508 testcases.
3. **Runner F180**: Q1 (103 stages, runner root of at most 6 characters), Q2 (50 stages); suite of record from a clean source extract with **all three** R addition
   libraries (`--extra-lib` for r/library_v160, r/library_v170 and r/library_v180, in this order).
4. **Install, upgrade, return, uninstall** of the portable program in isolated folders: `tools/platform180/trial.py`; the installer logic:
   `tools/platform180/installer_trial.py`.

## 2. Operator steps on the real display (new in 1.8.0)

| # | Item | Step |
|---|---|---|
| 2.39 | Worked example | page Meta-analysis, restraints example from Define to Interpret: 12 studies, risk ratio 0.71 (0.56 to 0.90), prediction interval 0.41 to 1.22 |
| 2.40 | Zero cell | Z01: the check pauses and names Ward-01; the 0.5 sensitivity is labelled; the counts in the table stay unchanged |
| 2.41 | Out of date | change the level after a run: the result is marked as out of date and cannot be exported as current; undo makes it current |
| 2.42 | Stop | press Stop while waiting, while R runs and at the end: no cancelled result, the earlier result stays, no Rscript in Task Manager |
| 2.43 | Plots | forest and funnel plot with long study names and with 40 studies; the table equivalent; exports open |
| 2.44 | R views | the complete R code runs in a new R session and gives the shown numbers |

## 3. Owner checks

`OWNER_ATTENDED_STEPS_v1.8.0.md`: installer in a separate account, scaling, accessibility, real Excel; offline test and timing are not authorized yet. Until they are run and
reviewed they are NOT RUN. **A clean computer is not available: unresolved scope, never a pass.**

## 4. Recording sheet

| Item | Status (PASS / FAIL / NOT RUN) | Evidence file | Notes |
|---|---|---|---|
| 0 identity | | | |
| 1.1 kit 581 of 581, native dialogs 9 of 9 | | | |
| 1.2 ATA | | | |
| 1.3 Q1, suite of record, Q2 | | | |
| 1.4 portable trial, installer logic | | | |
| 2.1 to 2.38 | | | |
| 2.39 to 2.44 | | | |
| 3 owner checks | | | |
