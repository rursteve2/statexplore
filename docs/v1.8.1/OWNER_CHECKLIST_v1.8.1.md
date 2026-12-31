# StatExplore 1.8.1: checks that need a person

About 2 hours in all; the parts can be done on different days. **Status of every part: NOT RUN.** Nothing here is a pass until you have done it, and a result
counts only for the build below. Results of 1.7.1 and 1.8.0 are not carried over.

| Item | Value |
|---|---|
| Build commit | `d0d2b185e13403be314f3ccc2cd767d976f616a4` |
| `StatExplore-1.8.1-portable.zip` | `109340467d9967074e9efc0a94c7a3d5abe4bc05a0a91d5e6abc93bab7898e95` |
| `StatExplore.exe` | `96cd241b753e0f6e3099a359d2e83500ef3fb7453f74946b4e296d1e040b783d` |
| `StatExplore-1.8.1-Setup.exe` (private, not published) | `8c89f7a0cfad08df85d8499a2bab3d4e6bce5282cbf6036f0e3f5e842b76327e` |

This list was written after the build, so it is not in the source ZIP; it is sent beside it. Before you start, compare the ZIP: `Get-FileHash StatExplore-1.8.1-portable.zip` in PowerShell must show the value above. Work with **copies** of your projects.

| Part | What | Time | Result (PASS / FAIL / NOT RUN) | Date, Windows version, picture |
|---|---|---|---|---|
| A | The two corrections, seen on the screen (below) | 15 min | | |
| B | Number fields at 100, 125 and 150 % Windows scaling (below) | 15 min | | |
| C | Every page at the three scales: `docs/v1.8.0/DISPLAY_CHECKLIST_v1.8.0.md` part A | 25 min | | |
| D | Keyboard, Narrator, colors: the same file, parts B, C and D | 30 min | | |
| E | Real Excel: `EXCEL_CHECKLIST_v1.8.1.md` and step 4 of part A. Where it names the owner bundle, make a folder `evidence\excel` yourself | 30 to 45 min | | |
| F | Installer in a separate Windows account: `docs/v1.8.0/OWNER_ATTENDED_STEPS_v1.8.0.md` part A, with 1.8.0 as the older and 1.8.1 as the newer version. **Step 8 differs:** 1.8.0 *opens* a project of 1.8.1 with a synthesis, because the project format is the same; that is right | 1 h | | needed only if the installer is to be published |
| G | Offline test, timing | - | NOT AUTHORIZED | decision INT-180-07 |
| - | A clean computer | - | UNRESOLVED SCOPE, never a pass | none available |

## A. The two corrections

Files: `tests/fixtures/v181/audit` in the source ZIP. All values are invented. Import each file, open the meta-analysis page and assign the columns, also **both** columns with group names.

| # | Do this | Expected | Result |
|---|---|---|---|
| 1 | `A180-01_cross_role.csv`, risk ratio, open Check | group B is named in S1 (comparison) and S2 (intervention); Run is not possible | |
| 2 | There, state with a reason that the name is only a label | Run is possible; the choice stands under "Your choices" and can be taken back | |
| 3 | `A180-01_same_row.csv` | S2 is held; leaving the row out is the only choice | |
| 4 | `A180-02_precision.csv`, published differences with limits. Then type the same rows as numbers in Excel and import the workbook | study A is held both times; for the workbook the program first asks for the published decimals | |
| 5 | In StatExplore **1.8.0**: import `A180-01_cross_role.csv`, assign the columns, run the analysis, save the project and close 1.8.0. Open a copy of the project in 1.8.1 | the result is there and can be read, is marked out of date with the reason, and export is not offered | |

## B. Number fields

Analysis Builder; set the scale in the Windows settings and start StatExplore again each time.

| Page | Look at | 100 % | 125 % | 150 % |
|---|---|---|---|---|
| Factor analysis, factor retention | number of factors | | | |
| Equivalence test | both bounds | | | |
| Principal components | number of components | | | |
| Multilevel mediation | all number fields | | | |

Expected: the whole number, both arrows and the focus frame are visible. **Set the scale back at the end.**
