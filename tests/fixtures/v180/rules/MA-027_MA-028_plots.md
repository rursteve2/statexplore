# MA-027, MA-028 Forest plot, funnel plot, accessibility

Reference `forest_funnel.json`. A reported position f is a fraction of the axis width; expected pixel = left edge + f × width, tolerance 0.5 pixel. Positions are read from the figure's data and axis objects, not from an image.

## MA-027

| # | Check | Expected |
|---|---|---|
| 1 | Forest, restraints RR REML, axis 0.1 to 3 | each square, both interval ends, null line, diamond and prediction bar at the reference fractions |
| 2 | Texts | study texts, weights, pooled text, prediction interval, I² and τ² exactly as in the reference (`0.71 [0.56, 0.90]`, `[0.41, 1.22]`, 31.8%, 0.0466) |
| 3 | Ratio measures | log axis labelled in ratio units, null 1. RD and MD: linear axis, null 0 |
| 4 | Squares | area proportional to the normalized weight: side = `square_side_relative` × side of the heaviest study |
| 5 | Diamond | spans the confidence interval of the mean, widest at the estimate |
| 6 | Prediction bar | separate from the diamond, with end caps and its own label. Absent for the common effect and below 5 studies, without an empty row |
| 7 | Common effect | no τ² in the summary line, no prediction interval |
| 8 | Narrower axis (`clipped`) | an arrow at exactly the listed ends; the text keeps the full numbers |
| 9 | Sorting by name, effect, weight | rows move with their texts and squares; pooled values unchanged |
| 10 | Direction reversed (`Z24`) | reference case `Z24\|RR\|REML`; the two direction labels change sides |
| 11 | Direction labels | the side below the null names the arm with the lower risk or value; neither says "better" unless the user stated which direction is favorable |
| 12 | Funnel | x = estimate on the analysis scale, y = SE, small SE on top. Center line = pooled estimate, named. Limits = center ± z × SE without τ² |
| 13 | Excluded, held and not estimable studies | not drawn as points or squares; forest shows them only as named rows without numbers, or not at all, and the exclusion table lists them |
| 14 | k = 1 | the study row only; no diamond, no bar |
| 15 | Mantel-Haenszel | label names the method; no τ², no inverse-variance weights; a study without its own interval has a row with its counts and the reason |
| 16 | 0.5 sensitivity | corrected studies are marked, with a footnote; counts shown are the raw counts |
| 17 | Bubble plot (generic) | line = coefficients of `moderators.json`, case generic, drawn only from −5.5 to 5.5 |
| 18 | Selecting a study in the leave-one-out plot | selects the row; removes nothing |

## MA-028

| # | Check | Expected |
|---|---|---|
| 1 | Study names of 80 characters, also without spaces, also with accents and non-Latin letters | wrapped or shortened with the full name in table and tooltip; no overlap with the count column |
| 2 | 40 studies | all rows readable (text at least 8 points in the export); no overlap of neighboring rows |
| 3 | 200 studies | several pages; column headings on each; pooled row on the last; every study exactly once |
| 4 | Overlap test | no two text boxes in a page intersect; no text box leaves the figure |
| 5 | Keyboard | Tab reaches the plot, arrow keys move through studies, Enter selects, Esc leaves; visible focus at each step |
| 6 | Text equivalent | a table with the same numbers beside each plot; plot has a name and a description that states measure, k and pooled result |
| 7 | Grayscale | convert to gray: study squares, diamond, bar and null line differ by shape or line style. In the funnel plot groups differ by marker |
| 8 | Contrast | text at least 4.5 : 1, lines and marks at least 3 : 1 against the background, also in the dark theme if there is one |
| 9 | Zoom and reset | the numbers do not change; reset restores the first view |
| 10 | Export | SVG and PDF contain text as text; PNG at least 300 dpi at the chosen size; same rows as on the screen |
