# StatExplore 1.8.0: steps that need a person

Nothing here is done yet, and nothing in this file is a pass. A result counts only for
the build whose hashes stand below. The Excel and timing checks of 1.7.1 are separate; none of their results is carried over.

| Part | What | Who | Length | State |
|---|---|---|---|---|
| A | Installer in a separate Windows account: install, upgrade from 1.7.1, return, uninstall (MA-041, MA-042) | owner | about 1 h | NOT RUN |
| B | Windows scaling 100, 125, 150 % (MA-039) | owner | about 1 h | NOT RUN |
| C | Keyboard, Narrator, contrast (MA-040) | owner | about 1 h | NOT RUN |
| D | Real Excel: C1 to C6 and M1 to M6 | owner | 0.5 to 0.8 h | NOT RUN |
| E | Offline test and timing | owner | see E | NOT AUTHORIZED |
| - | A clean computer (never had StatExplore, R or Python) | - | - | **UNRESOLVED SCOPE: no such computer is available. Never a pass** |

| Item | Value |
|---|---|
| Build commit | `e94dbf2e511112e0f571900303e607ea3c8c30d4` |
| `StatExplore-1.8.0-portable.zip` | `74d5e809c9957295e4c57957624126f8611c721132ede6fde44fc33c0c67b5f4` |
| `StatExplore.exe` | `fa87218befd774ce419acdbf26d71677f7c6fde577c44e622f9591ee0c41f0ca` |
| `StatExplore-1.8.0-Setup.exe` (private, not published) | `3ed4bc95a7f1b2c094d1405a42510f01fa7b0914a9f69aa1beb45793971b3503` |

## What is installed how

StatExplore is published as a **portable ZIP only**. For it: install = extract into a new folder; upgrade = extract the new version into its **own** new folder
(never over the old one) and start it; return = start the old folder again; uninstall = delete the folder. Settings and projects are not in that folder.
This path is tested by script in isolated folders (`tools/platform180/trial.py`), without a person.

An installer exists, but it is kept private (decision 45A-07). Part A is needed only for it. It stays private for 1.8.0, so part A may stay NOT RUN; it is
never recorded as passed.

## A. Installer, in a separate Windows account

Before the start: create a normal test account in Windows; copy the two Setup files, `Platform_Snapshot.ps1` and a folder with **copies** of projects of
versions 1.5 to 1.7.1 to a folder that this account can read. Do not use your own account: the installer writes the list of installed programs and the Start menu.
Switch the network off (airplane mode or unplug the cable) and leave it off until step 9.

Snapshot before and after every step (change the number in the file name):

```
powershell -NoProfile -ExecutionPolicy Bypass -File Platform_Snapshot.ps1 -Program "%LOCALAPPDATA%\Programs\StatExplore" -Documents "%USERPROFILE%\Documents" -Out 0.json
powershell -NoProfile -ExecutionPolicy Bypass -File Platform_Snapshot.ps1 -Compare 0.json,1.json
```

| # | Do this | Expected |
|---|---|---|
| 1 | Run `StatExplore-1.7.1-Setup.exe`, choose "only for me". Start it, open two projects, change a setting, save, close | 1.7.1 starts without network; one entry in the list of installed programs |
| 2 | Start 1.7.1 again and leave it open. Run `StatExplore-1.8.0-Setup.exe` | the installer says that StatExplore is running and stops; compare: no program file changed |
| 3 | Close StatExplore. Run the 1.8.0 Setup again | one entry, now 1.8.0; compare: settings and documents unchanged |
| 4 | Start 1.8.0, open the projects, run the worked example of the meta-analysis | title `StatExplore 1.8.0`; projects as before; risk ratio 0.71 (0.56 to 0.90) |
| 5 | Save one project with a synthesis (from a copy) | a backup file `...v2-backup.sxp` (or v3 to v5) appears beside it |
| 6 | Leave 1.8.0 open and choose Uninstall in the Windows settings | a message says that StatExplore is running; nothing is removed |
| 7 | Close it, uninstall | program folder, shortcuts and list entry gone; Task Manager shows no StatExplore and no Rscript; documents and settings unchanged |
| 8 | Install 1.7.1 again and open the projects, the backup from step 5 and the project with the synthesis | older projects and the backup open; the project with the synthesis is refused as "newer", and its file is unchanged |
| 9 | Once more: start the 1.8.0 Setup and end it with Cancel while it copies files; then run it to the end | the program works after the second run |
| 10 | If wanted: Setup from an account without administrator rights into `C:\Program Files` | works with an administrator's password or is refused before anything is written |

Send back all snapshot files and one picture per message.

## B. Windows scaling

Follow MA-039 in `tests/fixtures/v180/rules/MA-039_to_042_windows.md`. Set 100, 125 and 150 % in the Windows display settings, start StatExplore new after each
change, and restore your own setting at the end. Record a page that you did not look at as NOT RUN.

## C. Keyboard and Narrator

Follow MA-040 in the same file. Start Narrator with Ctrl + Windows + Enter; the same keys end it.

## D. Real Excel

`EXCEL_CHECKLIST_v1.8.0.md`: C1 to C6 as in 1.7.1, M1 to M6 new (study tables for the meta-analysis, export opened in Excel).

## E. Offline test and timing: not authorized

The tools exist (`tools/fq180`: owner bundle SX180OB, offline contract, PERF180-REV-1). Before a start the owner decides: whether 1.8.0 is timed at all and
against which target (PERF180-C1), whether an optional older version is included (PERF180-C2), and whether the offline test deferred with OWN-170-10 is run.
The timing takes about 11.6 to 14.4 hours in 6 windows (estimate carried from 1.7.0; the first block corrects it). The offline test asks for administrator rights once per round and never switches the Windows
firewall off.
