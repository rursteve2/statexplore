# StatExplore 1.8.1: manual acceptance plan for the portable application

Shipped with the acceptance kit. The plan of 1.8.0 (`docs/v1.8.0/manual_acceptance_v1.8.0.md`) stays as history; its items 2.1 to 2.44 are repeated on this build
unchanged. Nothing qualified on 1.8.0 (build `e94dbf2e`) is carried over. Automated offscreen runs, automated runs on the real display, operator steps and
owner-attended steps are recorded separately. An offscreen result never counts as a real-display result.

## 0. Identify the candidate

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.8.1` |
| `StatExplore\_internal\statexplore\_build.json` | version 1.8.1, `"clean": true`, the build commit bound in the runner (`BINDING_F181.json`) |
| `StatExplore.exe` SHA-256 | `exe_sha256` in the kit's `expected_build.json` |
| R packages | 168, unchanged from 1.8.0 |

If any of these differ, stop.

## 1. Automated parts

1. **Kit `SX-ACC-1.8.1-1`**: `Run_Acceptance.cmd "<folder>\StatExplore\StatExplore.exe" -RealDisplay`. **589 checks and 12 measurements** = the 581 and 12 of
   `SX-ACC-1.8.0-1` unchanged + the 8 checks of case X181. Pass: exit code 0, 589 of 589, 0 Qt widget dialog interactions. Then once with `-NativeDialogs` (9 of 9).
2. **ATA adapter 0.13.1**, `ATA-CONTRACT-1.11.0` unchanged: frozen, source and killed pilot; configured suite.
3. **Runner F181**: suite of record from a clean source extract with all three R addition libraries; Q1 and Q2.
4. **Portable program**: `tools/platform180/trial.py --expect-version 1.8.1` (install, upgrade, return, removal) and `tools/platform181/save_kill.py` (ended while saving).

## 2. Operator steps on the real display (new in 1.8.1)

Files: `tests/fixtures/v181/audit`. All values are invented.

| # | Item | Step |
|---|---|---|
| 2.45 | Shared group on both sides | `A180-01_cross_role.csv`, risk ratio, assign both group columns: the check names B in S1 (comparison) and S2 (intervention); Run is not possible |
| 2.46 | Local label | the same file: choose that the name is only a label, with a reason: three studies are included; the choice is under "Your choices" and can be taken back |
| 2.47 | Both sides of one row | `A180-01_same_row.csv`: S2 is held; the only choice is to leave the row out |
| 2.48 | Written decimals | `A180-02_precision.csv`, published effect with limits, differences: study A is held because rounding does not explain the interval; `centered.csv` runs |
| 2.49 | Excel numbers | type the same rows as numbers in a workbook: the check asks for the published decimals; with 2 decimals study A stays held |
| 2.50 | Saved result of 1.8.0 | open a 1.8.0 project whose result has a group on both sides: the result is readable, marked out of date, and export is not offered |
| 2.51 | Number fields | Analysis Builder at 100, 125 and 150 % scaling: number of factors, equivalence test, PCA and multilevel mediation: values, arrows and focus are complete |

## 3. Owner checks

Windows scaling, keyboard and Narrator, plots, real Excel (`EXCEL_CHECKLIST_v1.8.1.md`): short list in `OWNER_CHECKLIST_v1.8.1.md`. Offline test and timing are not
authorized. Until they are run and reviewed they are NOT RUN. **A clean computer is not available: unresolved scope, never a pass.**

## 4. Recording sheet

| Item | Status (PASS / FAIL / NOT RUN) | Evidence file | Notes |
|---|---|---|---|
| 0 identity | | | |
| 1.1 kit 589 of 589, native dialogs 9 of 9 | | | |
| 1.2 ATA | | | |
| 1.3 suite of record, Q1, Q2 | | | |
| 1.4 portable trials | | | |
| 2.1 to 2.44 | | | |
| 2.45 to 2.51 | | | |
| 3 owner checks | | | |
