# MA-039 to MA-042: Windows checks

## MA-039 Display scaling (44C)

Settings: 100 %, 125 % (gives 1536 × 864 on a 1920 × 1080 display) and 150 %, set in Windows, program started anew after each change; the original setting is restored. All pages; on the meta-analysis page all six steps with restraints, `Z01` and 40 studies.

| # | Expected at each setting |
|---|---|
| 1 | no text cut off without a tooltip or scroll bar; no overlapping controls |
| 2 | every control can be reached: visible, or by scrolling. Run, Stop and Save draft are reachable at 1536 × 864 with the window maximized |
| 3 | no dialog is larger than the screen; its buttons are visible |
| 4 | plots sharp, texts not overlapping, positions as in MA-027 with the pixel ratio applied |
| 5 | exports have the same size and content as at 100 % (positions within 0.5 pixel; images may differ in font smoothing) |
| 6 | moving the window size from maximized to the smallest allowed size and back loses nothing |

Evidence: one picture per page and setting, list of pages, reviewer's result per cell. A page not checked is NOT RUN, not a pass.

## MA-040 Keyboard and screen reader (44D)

| # | Action | Expected |
|---|---|---|
| 1 | Complete the restraints example from import to export with the keyboard only | possible; no trap; Esc closes dialogs; focus returns to the control that opened them |
| 2 | Tab order | follows the visible order; focus is always visible (at least 3 : 1) |
| 3 | Narrator on every control | announces name, role, state and value; no "button" without a name; required and invalid fields are announced with the reason |
| 4 | Tables | row and column headings are announced with the cell; a missing value is read as missing, not skipped |
| 5 | Pause, refusal, finished run | announced without moving the focus; not by color alone |
| 6 | Plots | name, description and the table equivalent (MA-028) |
| 7 | Contrast | text 4.5 : 1, large text and marks 3 : 1; Windows high-contrast theme: nothing disappears |
| 8 | Windows text size 150 % | rules 1 and 2 of MA-039 |

## MA-041 Offline installation and upgrade (44E)

Separate Windows account, copies of projects, network disabled.

| # | Action | Expected |
|---|---|---|
| 1 | Install on an account without the program | completes without network; program starts; restraints RR REML gives the reference values; all five new R packages load from the installed folder |
| 2 | Installed files | equal to the build inventory by name, size and SHA-256; nothing missing, nothing extra |
| 3 | Upgrade over 1.7.1 | version shows 1.8.0; settings kept; no file of the old version left that is not in the inventory; one entry in the list of installed programs |
| 4 | Projects of 1.5 to 1.7.1 before and after the upgrade | SHA-256 unchanged; they open; stored results equal |
| 5 | Upgrade while the program is open | asks to close it or stops; never a half-replaced installation |
| 6 | Installation stopped in the middle, disk full | former version works, or the installer repairs it when run again |
| 7 | Install folder with spaces and non-English letters; account without administrator rights | works, or is refused before anything is written |

Not covered: a clean computer. Reported as unresolved scope, never as a pass.

## MA-042 Return and uninstall (44F)

| # | Action | Expected |
|---|---|---|
| 1 | Return to 1.7.1 by the written procedure | 1.7.1 starts and gives its reference results; settings usable; projects of format 2 to 5 open |
| 2 | Format-6 project in 1.7.1 | refused, file unchanged; the backup from before the first 1.8.0 save opens |
| 3 | Upgrade again to 1.8.0 | the format-6 project opens unchanged |
| 4 | Uninstall | program files, shortcuts and the list entry are gone; no process of the program or R remains |
| 5 | User files after 4 | projects, exports and backups unchanged by SHA-256, also those in a subfolder of Documents. A question about settings has "keep" as default |
| 6 | Uninstall while the program is open | asks to close it; nothing removed before |

Before and after each step: inventory of program folder, settings, project folder, shortcuts, uninstall entries and processes.
