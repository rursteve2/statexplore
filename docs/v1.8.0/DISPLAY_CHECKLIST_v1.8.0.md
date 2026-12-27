# Attended checklist: real Windows scaling, keyboard and Narrator (44C, 44D)

For checks MA-039 and MA-040. About one hour for one person. It covers only what the automated tests cannot see.
**Status: NOT RUN.** Write the result next to each step: pass, fail (with a screenshot) or not done.

| Field | Value |
|---|---|
| Program build (commit, SHA-256 of the program) | |
| Windows version and build | |
| Screen size | |
| Date | |

## What the automated tests do not show

- They run without a real screen. Scaling is simulated, and the program is drawn in Qt's own style, not in the Windows style.
- They check that every field gives a name to screen readers. They do not check what Narrator says.
- They do not show the real focus marking, the dark Windows theme, high contrast or the Windows text size setting.

## Before you start (5 minutes)

1. Save your work in other programs. Note the current scale under Settings > System > Display.
2. Use a **copy** of a project with a data set, a regression, a missing-data plan and a finished model search. Do not use your only copy.
3. Do not run this during a timing run.

## A. Scaling at 100 %, 125 % and 150 % (25 minutes)

Do steps 1 to 6 once for each scale. Set the scale, close StatExplore, sign out if Windows asks for it, and start StatExplore again. On a 1920 x 1080 screen, 125 % gives 1536 x 864.

| Step | Do this | Expected | 100 % | 125 % | 150 % |
|---|---|---|---|---|---|
| 1 | Start the program | The window is inside the screen, the taskbar covers nothing, text is sharp | | | |
| 2 | Click through every page of the navigation list | No text is cut off, no controls overlap | | | |
| 3 | On Analysis Builder, change the window size. Then open Dashboard | At the top right, "Unavailable: ...", "Navigation", "Options" and "Expand results" are complete | | | |
| 4 | Automated Model Discovery: open every result tab | Each table shows its headers and at least three rows. At 150 % the right side scrolls | | | |
| 5 | Exploratory Data Analysis and Visualization Studio: make one plot each | The plot is sharp and its labels can be read | | | |
| 6 | Mixed & Longitudinal Models: open the longitudinal inspector. For a result, open the R code window and the report window | Each window is inside the screen, and its buttons can be reached | | | |

At 125 %, also move the window edge until it is as small as possible. Nothing may disappear without a way to scroll to it.

**Then set the scale back to the value you noted.**

## B. Keyboard only (10 minutes)

Do not touch the mouse.

| Step | Do this | Expected | Result |
|---|---|---|---|
| 1 | Press Tab through Analysis Builder and Missing Data & Imputation | You always see where you are. The order is left to right, top to bottom | |
| 2 | Tab into a table, move with the arrow keys, press Tab | The arrow keys move between cells. Tab leaves the table | |
| 3 | Tab into a result, press Ctrl+A, then Ctrl+C. Paste into Notepad | The text of the result is there | |
| 4 | R Console: Tab into the code editor, then press Tab | Tab leaves the editor. (Until v1.7.1 it typed a tab character) | |
| 5 | Run a linear regression, open its R code and close the window again | Possible without the mouse | |
| 6 | Alt+F, then the arrow keys and Esc | The menu opens and closes, and the focus returns to the page | |

## C. Narrator (15 minutes)

Start and stop Narrator with Ctrl+Windows+Enter.

| Step | Do this | Expected | Result |
|---|---|---|---|
| 1 | Tab through the settings of Analysis Builder | Each field is read with its purpose, for example "Predictors: search" | |
| 2 | Move through the Data tab of Dataset Explorer | Column header and value are read. A value marked as user-missing is described as such | |
| 3 | Read a regression result | The text and the numbers of the tables are read | |
| 4 | Choose something that is not available | The reason is read ("Unavailable: ...") | |
| 5 | Research Design: calculate, then go to the power curve with Narrator's own keys (Caps Lock + arrow keys) | "Power curve" and its values are read | |

Note every field that is read without a name, or with a wrong one.

## D. Colors (5 minutes)

| Step | Do this | Expected | Result |
|---|---|---|---|
| 1 | Only on Windows 11: choose the dark theme and start StatExplore | The program stays light, and all titles can be read | |
| 2 | Choose a Windows high contrast theme and start StatExplore | Fields, buttons and the focus can be recognized. Note text that cannot be read | |

Step D1 needs Windows 11. The known test computer has Windows 10, so D1 stays "not done" there.

**At the end:** restore the theme and the scale, and close Narrator.
