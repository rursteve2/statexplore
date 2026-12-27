# v1.8.0 workstream disp: display scaling (44C) and accessibility (44D), old pages

Checks MA-039 and MA-040. Only the pages that exist today. The meta-analysis page follows after package E.

## What was measured

| Item | Coverage |
|---|---|
| Scaling | Main window on a simulated 1920 x 1080 screen at 100, 125 and 150 % (one process each) and on a 1536 x 864 screen at 100 %. All 29 pages, every tab, without a project and with the stored v1.0 project; 14 dialogs |
| Accessibility | All 29 pages with the stored project, every tab, the window frame, 14 dialogs; names, tables and layout of the form of every analysis of the Analysis Builder |
| Proof of the tools | Each rule of both inspections is run against a seeded defect |

Tools for other tests: `tests/v180_layout.py` (`layout_findings(widget)`) and `tests/v180_a11y.py` (`assert_accessible(page)`, `audit(page)`, `prepare(page)`).

## Defects found and corrected

| Finding on the unchanged code | Correction |
|---|---|
| 150 %: Automated Model Discovery needed 1,076 px and made the window 1,320 px wide on a 1,280 px screen; its result table was 21 px high | The highlight count has its own line. The result pane scrolls on a low window (`ResultScroll`). The table keeps its headers and about three rows |
| After a resize on a page with options, the next page without them showed "Unavailabl", "Nav...ion" and "Exp...lts" at the top right | The menu bar places its corner again when its width changes |
| 150 %: dialogs opened larger than the screen | `fit_window` limits every dialog to the free screen area when it opens |
| Plot pictures in Exploratory Data Analysis and R Console were scaled in logical pixels, so blurred at 125 and 150 % | `fit_pixmap` uses the real pixels; the size on the screen is unchanged |
| 164 fields without a name for screen readers | Shared rule at first show: the label of the row, the placeholder, the section or tab title; about 25 names set by hand |
| Tab did not leave tables and editable texts | Arrow keys move inside, Tab leaves |
| Tab order followed the order of creation: settings after results, tab bar after its content | The order follows the layout and is checked at each Tab press, because forms are rebuilt |
| Results could not be selected or copied with the keyboard | Keyboard selection is on for all read-only texts |
| Lists, tables and texts without a visible focus | A blue frame of the same width as the normal one |
| Text below 4.5:1: warnings in amber on grey (4.2), orange (3.3 and 3.7), grey axis labels and hints (3.1 to 3.5), excluded rows (2.7) | Darker colors of the same hue |
| Excluded rows, user-missing codes and suggested levels were marked by color only | Italic or bold in addition, and a description for screen readers |
| Dark Windows 11 theme: 198 texts below 4.5:1, titles at 1.1:1 (measured with a dark palette) | The program asks Qt for the light scheme. Offscreen tests cannot show the effect: checklist D1 |

`gui/result_view.py` keeps its colors, because stored reports share its text. They reach 4.8:1 on white, where they are shown.

## Behaviour that changed

- **R Console:** Tab leaves the code editor. Until v1.7.1 it typed a tab character.
- **Result texts:** the arrow keys move a text cursor instead of only scrolling.
- **Dark Windows 11 theme:** the program stays light.
- No result, stored value, export or statistical text changed.

## Inherited GUI tests

63 GUI test files ran on this code: 1,624 tests passed, 1 was skipped (screenshots for an evidence run). Two tests in
`tests/test_w1_08_missing.py` failed first, because they recognize an R comment by its color. **Successor edit:** the
expected comment color is `#6b6b6b` instead of `#808080` (3.9:1 on white). What the tests check is unchanged.

## Not proven

- Real Windows scaling, the Windows style, Narrator, high contrast and the text size setting: `DISPLAY_CHECKLIST_v1.8.0.md`, NOT RUN.
- The pages were filled with four stored results and one model search. Pages that need a new computation were checked before their first result.
- Sorting a table by clicking its header has no keyboard equivalent. This is standard Qt behaviour and was not changed.
- In the R Console, messages and normal output differ only by color.
