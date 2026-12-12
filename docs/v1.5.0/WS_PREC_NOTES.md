# Workstream `prec` notes — A11 adaptive numerical display precision (v1.5.0)

Branch `v15/prec` from `dev/v150` 0c911c2. Requirement A11 (handoff 01 §4, 07 row A11). Design:
`docs/v1.5.0/PRECISION_POLICY.md` (committed first), pinned tests second, implementation after (commit order:
e9dff9c design -> 3356832 pinned examples/properties -> 075d3fa V15-PREC01 v1.4 golden -> 53fc138 implementation).

## 1. Design summary
- One authority: `statexplore.core.numfmt` (frozen API kept; additions are keyword args with defaults and helpers:
  `Policy.floor_decimals`, `Policy.apply_to_exports`, `validate`, `subscribe`, `exact_view` / `set_exact_view` /
  `show_exact`, `v14_profile` / `v14_active` / `export_profile`, `fmt_many_checked`, `fmt_group`, `expansion`,
  `kind_of_column`, `is_p_name`, `shown_value`; `fmt_num(..., unit=, refs=, group=, extra=)`,
  `fmt_interval(..., kind=, unit=, refs=)`, `fmt_p(..., refs=)`).
- Default adaptive: at least 4 significant digits AND at least 3 decimals (3-digit mantissa) — the floor is the
  accepted ATA display contract (`qa/ata_adapter/controller/display.py::precise_enough`, FABLE-W0-05-02), so the frozen
  contract passes unedited. Expansion up to 8 significant digits keeps distinct adjacent values / estimate and interval
  ends apart and keeps values on the correct side of bounds (probability 0/1, correlation ±1, percent 0/100, p 0/1),
  conventional alpha levels for p (0.1, 0.05, 0.01, 0.001) and caller thresholds (`refs`: target power, 5-count
  eligibility); impossible within 8 digits -> explicit bound (`< 1`, `> 0.8`) or interval warning.
- p convention mode-independent: 4 decimals >= 1e-4, 2-decimal mantissa below, `< 1e-300` (+ ` (log10 p = x)` when the
  log tail is known) below the floor; never 0.
- Specials: `—` missing, `n/e` NaN, `∞`/`−∞`, `-0` signed zero, integers exact (grouped on the result page).
- User settings: Settings page "Display precision" (mode / significant digits / decimals / "Use in Word / PDF / report
  exports"), QSettings `display/precision` JSON `sx-display-precision/1`; damaged / invalid -> default. Applied at
  start-up (MainWindow). View > Exact values (Ctrl+Shift+X) and context menus (Copy / Copy exact values / Show exact
  values on every result table over a `gui.models` model; Copy tables with exact values / Show exact values on every
  result view rendered by `gui.result_view.render`) via one application event filter (`gui/widgets/precision.py`), so no
  page layout changed.
- Live re-render: result views rendered by `result_view.render` re-render in place on a policy / exact-view change only
  while they still show exactly what was rendered (text fingerprint) — a page that cleared or replaced its view
  (project switch) is never resurrected. Table models emit `dataChanged(DisplayRole)` (sort / selection kept). The
  Report dialog re-renders. Other composed pages (Research Design, Screening grid, Discovery detail, Studio) pick up
  the policy on their next display.
- Stored and exported text keep the v1.4 text profile (byte-identical, V15-PREC01 golden produced by the v1.4.0 tree's
  own code): the fit-time interpretation (`interpret.brief`, stored in `result.values`), Word / PDF exports
  (`exporters.write_docx` / `write_pdf`) and the Report dialog's Export — unless the user opts in
  (`apply_to_exports`); the exact view never reaches an export. Exact exports (CSV data, XLSX tables, typed JSON,
  Copy tables repr TSV) were already full precision and are unchanged.

## 2. Surface inventory (formatting sites found by grepping `format(`, `:.Ng/f/e`, `signif`, `round(`, `fmt` in src)

| Surface | File / function | Disposition |
|---|---|---|
| Result page tables (all pages via `render` / `table_html`: Builder, EDA, Mixed, Survey, Validation, Screening, Discovery, Teaching, Comparison, validation panel) | `gui/result_view.py` `fmt_cell`, `table_html` (column + row-interval expansion, merge note) | migrated |
| η² interval line | `gui/result_view.py::eta2_interval_text` | migrated (`fmt_interval`, kind probability) |
| Effect-size table / group descriptives block | `analysis/effect_table.py::effect_html` (row interval), `group_html` (via `fmt_cell`) | migrated |
| Result frames (EDA descriptives, Discovery results table, dataset overview, Tables dialog) | `gui/models.py::FrameModel / ResultFrameModel.data` (column kind + expansion <= 5000 rows, p with log twin, ±inf shown instead of blank) | migrated |
| Data grid | `gui/models.py::DataPreviewModel` | migrated to fixed-6 data policy (same text as v1.4 except a nonzero value is never `0.000000`; exact view) |
| `gui.models.fmt`, `gui.models.fmt_p` (helpers imported elsewhere) | `gui/models.py` | deliberately unchanged (v1.4 contract, pinned by the golden) |
| Report / teaching text on screen + Copy | `analysis/reporting.py::fmt_number` (kind df for df), `fmt_p_text` | migrated; v1.4 branch kept for stored / exported text |
| Stored interpretation | `analysis/interpret.py::brief` | v1.4 profile (stored with the result: storage must not depend on a display preference) |
| Teaching interpretation stored at fit time | `analysis/teaching.py::_p/_fmt` | unchanged (stored text) |
| Survey rank-test supplement text | `analysis/teaching_supplement.py` (`_v`, `_g`) | migrated; v1.4 branch in exports |
| Teaching example finder | `analysis/teaching_finder.py` (`_pt`, `_item_detail`) | migrated (p never 0, alpha refs) |
| Word / PDF export | `export/exporters.py::write_docx / write_pdf` | v1.4 profile unless opted in |
| Report dialog Export (.txt / .md) | `gui/widgets/report_view.py::export_text` | v1.4 profile unless opted in; on-screen text and Copy follow the policy |
| XLSX / CSV / typed JSON / Copy tables | `exporters.write_xlsx`, `export_data_csv`, `interpret.tables_tsv` | unchanged (exact; tested immutable) |
| Research Design report table + summary copy | `gui/pages/research_design.py` (`_num`, `_pw` with target-power ref, 5-count ref) | migrated |
| Research Design power curve tick labels | `research_design.py` `f"{v:.1f}"` | unchanged (exact tick values 0.0..1.0) |
| Screening grid | `gui/pages/screening.py::p_display`, `_num`, CI (`fmt_interval`), df kind | migrated |
| Screening log10 adjusted p column | `screening.py` `.4f` | unchanged (log magnitude column, not a p) |
| Discovery candidate detail | `gui/pages/discovery.py::_details_html.fmt` (p never `0.0000`, fractional df, CI interval) | migrated |
| Discovery progress / ETA / elapsed / expected false | `gui/pages/discovery.py` | unchanged (timing / counts, not estimates) |
| Discovery stored interpretations | `discovery/engine.py` 1587-1668 | unchanged (stored column of the search record) |
| Studio hover tooltip, marginal-effect / contrast table | `gui/pages/studio.py::_tooltip`, `_effects_html` | migrated |
| Studio grid placeholder (`6g` default settings) | `studio.py` 795 | unchanged (states the prediction setting) |
| Studio plot-data table (`10g`) | `studio.py` 1261 | unchanged (data table of the drawing) |
| Qt plot preview axis end labels | `gui/widgets/plot_view.py` | migrated (`AXIS_POLICY`, ends kept distinct) |
| R-drawn plots (`format(signif(v, 4))` in R) | `analysis/plots.py`, `viz/render.py`, R scripts | unchanged: plot bytes and AUD19 verification semantics ("within half a unit of the shown digit") |
| Interval-level labels `{conf:.0%}` | `viz/*`, `analysis/*` | unchanged (level labels, not estimates) |
| Error / validation messages (`design/power.py`, `analysis/lrtest.py`, `plots.py`, `screening.py`, `categorical.py`, `viz/predict*.py`) | various | unchanged (diagnostic messages quoting values for debugging) |
| Model descriptor AIC / logLik strings | `analysis/descriptor.py` | unchanged (identity / difference messages) |
| R code literals (`:.10g`, `:.15g`) | `builders.py`, `mixed.py`, `typed_adapters.py` | unchanged (code / identity keys, not display) |
| Audit export | `export/audit.py` | unchanged (inherited exported text) |
| Dataset explorer missing-cell % and missingness table (`.1f`) | `gui/pages/dataset_explorer.py` | deliberately unchanged now: the `mi` workstream is adding missing-data diagnostics there (merge risk); known defect: a tiny % shows `0.0%` — proposed fix `numfmt.fmt_num(pct, kind="percent", policy=Policy(mode="fixed", decimals=1))` |
| Validation stability % (`:.0%`) | `analysis/validation.py` | unchanged (stored in the run record) |

## 3. ATA / acceptance-kit display dependencies found
- `qa/ata_adapter/controller/display.py` (A3 display contract) reads the rendered result-page cells: requires >= 3
  decimals / 3-digit mantissa (non-p), >= 4 decimals / 2-digit mantissa (p), `< 1e-300`, `—`, `yes`/`no`, grouped
  integers. The default adaptive policy satisfies it by construction (`floor_decimals = 3`), pinned by
  `test_A11_default_adaptive_meets_v14_display_contract_floor` / `..._p_...`. A user who chooses fewer digits would
  fail it; the ATA GUI worker runs with the isolated `settings.ini` (default policy). NaN cells now show `n/e` (v1.4:
  `—`); stored tables carry `None` for NA, which still shows `—`.
- `x14.py::_design_display` (ATA-114 Research Design): power `probability`, MDE `numeric`, n `exact` — satisfied
  (power >= 4 decimals, MDE >= 3, integers exact). Edge: a power within 1e-8 of the target would show as a bound
  (`> 0.8`), which the ATA parser would not read; not reachable in the PF cases.
- `x14.py` keyfacts (ATA-112, regex over `reporting.key_facts`, judged as `numeric`): number shapes unchanged
  (fixed / `e-NN`); default policy in the pilot (no settings loaded).
- `clipboard_fidelity` (Copy tables repr TSV): untouched.
- Acceptance kit: `cases_f1._man02` compares `reporting.fmt_number(3.57e45)` with the stored interpretation: both
  `3.570e+45` (stored text is v1.4; the view policy gives the same text for |x| >= 1e6). `cases_b3` C23 compares
  `rep._results` with `rep.fmt_number` in the same profile. No contract was edited.

## 4. Tests
New files: `tests/test_v150_prec_defects.py` (red-on-v1.4 / green), `tests/test_v150_prec_policy.py` (pinned examples + properties: specials, never-zero, half-unit, ATA floor,
p never 0 / never 1, log tail, bounded quantities, threshold refs, intervals never reversed and merges warned, column
distinctness, determinism, settings validation, notification, column kinds, profiles), `tests/test_v150_prec_v14_profile.py`
(V15-PREC01 golden: result cells, report text, build_html, η² line, Word export text under every policy and the exact
view; opt-in; PDF uses the profile), `tests/test_v150_prec_gui.py` (real keyboard input on the Settings control,
re-render, preference saved, View > Exact values, context-menu copy of exact values, replaced view not resurrected,
damaged preference, sort order invariant across policies, report decisions invariant, stored result / digest / typed
record / XLSX / CSV / Copy tables / stored interpretation invariant).

Golden reference V15-PREC01 (`tests/fixtures/v150/V15-PREC01/`): generated by `make_v14_golden.py` with the v1.4.0
build tree (`E:\sx_v15_base\src`) first on `sys.path` — the independent oracle for "stored / exported text unchanged".

Red evidence on the stub: `E:\sx_v150_work\prec\red_policy_on_stub.txt` (pinned file fails at collection on the stub).

Inherited tests revised (display-format expectations only, subject unchanged):
Each revision changes only a literal display string that A11 changes by design; every assertion keeps its strength
(exact text, same subject). Keeping the v1.4 literals would require keeping the v1.4 3-decimal format on the result
page and in on-screen report text, i.e. not implementing A11 there; reporting's own invariant is that report text and
tables "agree digit for digit", so report prose follows the table policy.

| Test | v1.4 literal -> v1.5 | Justification |
|---|---|---|
| `test_w0.py::test_w0_d04_underflowed_p_is_displayed_not_blank` | estimate `0.978` -> `0.9780` | subject is the p cell (`< 1e-300`, `4.03e-105`, unchanged); the estimate now has 4 significant digits |
| `test_a5_teach.py::test_REQ_12_research_design_page_shows_the_proportion_mde_and_planned_counts` | `f"{m:.6f}"` -> `numfmt.fmt_num(m)` plus a new half-unit check of the shown digits against m | MDE shown in the display precision instead of 6 fixed decimals; strengthened, not weakened |
| `test_a6_tch_c56.py::test_c56_k_group_omnibus_supplement_every_level_and_style` | `3.1 (Chisq = 6.2)` -> `3.100 (Chisq = 6.200)` | supplement text follows the policy (3-decimal floor) |
| `test_a6_tch_report.py::test_reporting_linear_regression_native_summary_matches_the_tables` | the `fmt_number` comparisons wrapped in `numfmt.v14_profile()` | the STORED interpretation keeps the v1.4 text (storage independent of display preferences); the test still requires the stored text to state the table values exactly |
| `test_alpha3_audit11.py::test_aud11_01_log_named_and_superiority_measures` | null value `0.500` -> `0.5000` (2 asserts) | report prose number format |
| `test_alpha3_audit14.py::test_aud14_z01_coefficient_scale_interval_with_a_ratio_column` | `[0.200, 0.800]` -> `[0.2000, 0.8000]` | report prose number format |

Inherited defects fixed (red on v1.4.0, green now): `tests/test_v150_prec_defects.py` (6 tests: result-frame p shown
`0.000`, small estimate `0.000`, infinite interval end blank, data grid `0.000000`, R² 0.99996 shown `1.000`, interval
end shown equal to its estimate). Red run: `E:\sx_v150_work\prec\t_red140.bat` (same file, PYTHONPATH =
`E:\sx_v15_base\src`), 6 failed (assertion errors), raw output `E:\sx_v150_work\prec\red_defects_v140.txt`.

Regression (every test file that references a touched module; list `E:\sx_v150_work\prec\reg1\files.txt`, one
pytest per file via `t_prec.bat`, raw output per file in `E:\sx_v150_work\prec\reg1\`): 91 files, 2715 passed,
0 failed, 8 skipped (pre-existing declared skips: ATA portable not configured, screenshot evidence run, 6x "mu exists
only for the one-sample test") after the revisions above; the 6 failures of the first pass were exactly the six
revised tests. New files: `t_prec.bat g9 tests\test_a5_screen.py tests\test_v150_prec_v14_profile.py
tests\test_v150_prec_policy.py tests\test_v150_prec_gui.py tests\test_v150_prec_defects.py` -> 172 passed
(115 new A11 tests). The ATA adapter pilot and the acceptance kit were not run (no R / engine change; display contract
analysed in section 3) — the integrator should run the configured ATA source pilot on the merged tree.

## 5. Status
- A11 central adaptive formatter: implemented+tested.
- Raw / exact view and copy: implemented+tested.
- Settings preference: implemented+tested.
- Migration of existing surfaces: implemented (table in §2); remaining deliberately-unchanged surfaces listed with
  reasons. Known open: dataset explorer `0.0%` (merge risk with `mi`); pages that compose their own HTML update on
  their next display, not live.
- Needs owner decision: (1) relax the 3-decimal floor of the default (requires an ATA display-contract change by the
  integrator); (2) whether Word / PDF / report exports should follow the display policy by default (now opt-in,
  per 01 §4 "opt-in or labelled view-time only").

## 6. Matrix rows
07 A11: tests = the three files above; evidence = test runs below; disposition = implemented (needs owner decisions
1-2 above for the defaults).

## 7. Files touched outside `core/numfmt.py` (merge risk)
`gui/result_view.py`, `gui/models.py`, `gui/main_window.py` (View menu action + start-up policy + event filter),
`gui/pages/simple.py` (Settings row), `gui/preferences.py` (append), `gui/widgets/precision.py` (new),
`gui/widgets/report_view.py`, `gui/widgets/plot_view.py`, `gui/pages/{research_design,screening,discovery,studio}.py`
(formatting call sites only), `analysis/{reporting,interpret,effect_table,teaching_supplement,teaching_finder}.py`,
`export/exporters.py` (wrappers). For other workstreams: text that is STORED must be produced inside
`numfmt.v14_profile()` or with an explicit policy, never with the user's view policy; view surfaces should check
`numfmt.show_exact()` for the exact view.

## 8. Proposed kit / ATA checks
- Kit: render a result under a non-default saved policy and assert the stored record / typed record / XLSX / Word
  export are byte-identical to the default-policy run (the `test_v150_prec_gui` invariants, frozen-app level).
- ATA: none required (frozen display contract passes under the default); optionally a check that the GUI worker's
  `display/precision` setting is absent / default.
