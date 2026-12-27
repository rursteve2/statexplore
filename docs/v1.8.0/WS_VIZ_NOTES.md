# v1.8.0 workstream viz: forest, funnel and bubble plots

Module `src/statexplore/viz/meta_plots.py`; tests `tests/test_v180_meta_plots.py` with hand-made contracts in
`tests/v180_plot_contracts.py` (no R).

## Use

`forest(contract, options)`, `funnel(...)`, `bubble(...)` return a `MetaPlot`. Options: `ForestOptions`, `FunnelOptions`,
`BubbleOptions`, or a dict with the same names; an unknown name or a wrong value raises ValueError.

- `ok`, `reason` (no plot), `pages`, `sizes` (inches), `title`, `alt`, `notes`, `table` (`core.schema.Table`), `data` (what is drawn).
- `draw(page)` makes a new figure; nothing is kept. `render("svg" | "pdf" | "png", page, dpi)`; `render_pdf(progress)` writes all
  pages, `progress(done, pages)` returning False stops it (InterruptedError, no partial file).
- `pick(page, fx, fy)` point → imported row; `locate(row)` row → page and box; `tooltip(row)`; `order` for the arrow keys.
  All as fractions of the page from the top left. The page draws hover, focus and selection itself.
- Zoom: `xlim` (forest: reported scale; funnel: analysis scale; bubble: moderator). Reset: leave it out.
- Pass `stale_reasons` for a result that is out of date; the figure then says so. `tag` for the synthetic example.

## Decisions

- Refused and withheld results have no plot. Exception: when only the pooling is refused (`meta.fit.too_many`,
  `meta.mh.not_estimable`) and nothing else blocks, the studies are shown without a pooled value, with the reason
  (OWN-180-07, MA-035).
- A reversed comparison (`swap_arms`) exchanges the arm names with the arms. `arms` overrides the names.
- Direction labels: "Favors ..." only if `question.better` is stated, otherwise "Lower with ...".
- Rows that do not contribute: name and reason, no numbers. Excluded and held rows: counted below the plot, listed with
  `show_excluded`. An included Mantel-Haenszel study without its own interval keeps its counts and weight.
- Text: 2 decimals; more for differences when the standard errors need it, 2 significant digits for ratios below 0.1.
- The automatic axis ignores far outliers; they get an arrow. Names are shortened to 4 lines and keep their end.
- Bubble band: `regression.vcov` with the t quantile for `regression.df`, or the normal quantile for the z method. If the
  diagonal does not match `regression.se`, only the line is drawn.
- Funnel subgroups differ by marker, up to 6; more are not marked and the note says so.

## Open

- MA-027 row 18 (leave-one-out plot) is not part of this module.
- MA-028 rows 5 and 9 (keyboard, focus, reset button) need the page. MA-035 limits: development run only.
- Characters outside DejaVu Sans use fonts of the computer (Segoe UI, Microsoft YaHei ...), so such files can differ between
  computers. An SVG shows the font of the viewer's computer.
