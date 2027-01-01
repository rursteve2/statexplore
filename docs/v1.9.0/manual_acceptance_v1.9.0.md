# StatExplore 1.9.0: manual acceptance plan for the portable application

Shipped with the acceptance kit. The plans of 1.8.0 and 1.8.1 stay as history; their items 2.1 to 2.51 are repeated on this build unchanged, with one
difference: 1.8.1 opens a project of 1.9.0 only when it holds no result of the new analyses. Nothing qualified on 1.8.1 (build `d0d2b185`) is carried over.
Automated offscreen runs, automated runs on the real display, operator steps and owner-attended steps are recorded separately. An offscreen result never counts
as a real-display result.

## 0. Identify the candidate

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.9.0` |
| `StatExplore\_internal\statexplore\_build.json` | version 1.9.0, `"clean": true`, the build commit bound in the runner (`BINDING_F190.json`) |
| `StatExplore.exe` SHA-256 | `exe_sha256` in the kit's `expected_build.json` |
| R packages | 169: the 168 of 1.8.1 and pscl 1.5.9 |

If any of these differ, stop.

## 1. Automated parts

1. **Kit `SX-ACC-1.9.0-1`**: `Run_Acceptance.cmd "<folder>\StatExplore\StatExplore.exe" -RealDisplay`. **599 checks and 12 measurements** = the 589 and 12 of
   `SX-ACC-1.8.1-1` unchanged + the 10 checks of case X190. Pass: exit code 0, 599 of 599, 0 Qt widget dialog interactions. Then once with `-NativeDialogs` (9 of 9).
2. **ATA adapter 0.14.0**, `ATA-CONTRACT-1.11.0` unchanged: frozen, source and killed pilot; configured suite.
3. **Runner F190**: suite of record from a clean source extract with all four R addition libraries; Q1 and Q2.
4. **Portable program**: `tools/platform180/trial.py --expect-version 1.9.0` (install, upgrade, return, removal) and `tools/platform181/save_kill.py` (ended while saving).

## 2. Operator steps on the real display (new in 1.9.0)

Open Learn, choose the lesson, load its example. All data are invented.

| # | Item | Step |
|---|---|---|
| 2.52 | Survival curves | lesson S01: median 23 days (elective) and 10 days (emergency), log-rank chi-square 9.89; the curve in the Studio shows marks where people were censored |
| 2.53 | Another event first | lesson S02: risk of restraint 0.68 for emergency admissions, not 0.92; the text explains the difference |
| 2.54 | Cox regression | lesson S03: hazard ratio 2.19 (1.42 to 3.38); the table "Proportional hazards" shows p = 0.017 for the first predictor, and its note says what a small p means |
| 2.55 | Counts with many zeros | lessons N01 and N02: the two parts stand apart, and the text says in which direction the zero part reads |
| 2.56 | Diagnostic accuracy | lessons D01 and D02R: predictive values carry "this sample"; the two AUC values are compared for the same people |
| 2.57 | Guided Assistant | tab "Time, counts, accuracy (v1.9.0)": several events per person gives a reason instead of an analysis |
| 2.58 | Out of date | after 2.52 add a filter on the time variable: the page marks the result as out of date, Reports refuses the export; remove the filter: current again |
| 2.59 | Older program | save the project, open it in 1.8.1: refused by name, the file is unchanged |

## 3. Owner checks

Windows scaling, keyboard and Narrator, plots, real Excel (`EXCEL_CHECKLIST_v1.9.0.md`). Until they are run and reviewed they are NOT RUN. **A clean computer is not
available: unresolved scope, never a pass.**

## 4. Recording sheet

| Item | Status (PASS / FAIL / NOT RUN) | Evidence file | Notes |
|---|---|---|---|
| 0 identity | | | |
| 1.1 kit 599 of 599, native dialogs 9 of 9 | | | |
| 1.2 ATA | | | |
| 1.3 suite of record, Q1, Q2 | | | |
| 1.4 portable trials | | | |
| 2.1 to 2.51 | | | |
| 2.52 to 2.59 | | | |
| 3 owner checks | | | |
