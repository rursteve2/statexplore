"""Render an AnalysisResult (tables, notes, plots, messages) into a QTextBrowser.

All text from results is HTML-escaped: variable names and labels come from
user files and must never be interpreted as markup.
"""
from __future__ import annotations

import html
import math
import weakref
from typing import Any

from PySide6.QtCore import QUrl
from PySide6.QtGui import QImage, QTextDocument
from PySide6.QtWidgets import QTextBrowser

from ..core import numfmt
from ..core.schema import AnalysisResult, Status, Table
from .models import fmt_p

_STATUS_COLOR = {Status.OK: "#2e7d32", Status.WARNING: "#8d6e00", Status.FAILED: "#c62828",
                 Status.INVALID: "#c62828", Status.CANCELLED: "#616161"}


def is_p_column(name: str) -> bool:
    n = name.lower()
    if n.startswith("log"):   # log10_p / log_p hold log tails (negative numbers), not probabilities (W0-D03)
        return False
    return n in ("p", "p.value", "pr(>f)") or n.startswith("p_") or n.endswith("_p")


def fmt_cell(value: Any, p_col: bool = False, *, kind: str | None = None, extra: int = 0) -> str:
    """One result cell as escaped HTML text. View time: the display policy (core.numfmt, A11) or, with the exact view,
    the exact value; inside numfmt.v14_profile() (stored / exported text): the v1.4 text, byte for byte."""
    if numfmt.v14_active():
        return _fmt_cell_v14(value, p_col)
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        if numfmt.show_exact():
            return html.escape(numfmt.raw(value))
        if p_col:
            return html.escape(numfmt.fmt_p(value))
        return html.escape(numfmt.fmt_num(value, kind=kind or "estimate", unit="", group=True, extra=extra))
    return html.escape(str(value))


def _fmt_cell_v14(value: Any, p_col: bool = False) -> str:
    """The v1.4.0 result cell text (kept byte-identical for stored / exported text; V15-PREC01 golden)."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        v = float(value)
        if math.isnan(v):
            return "—"
        if math.isinf(v):
            return "∞" if v > 0 else "−∞"
        if p_col:
            return html.escape(fmt_p(v))   # "< 1e-300" unescaped was swallowed by the HTML parser: blank cell (W0-D04)
        if v.is_integer() and abs(v) < 1e12:
            return f"{int(v):,}" if abs(v) >= 10_000 else str(int(v))
        if abs(v) >= 1e6 or abs(v) < 1e-3:
            return f"{v:.3e}"
        return f"{v:.3f}"
    return html.escape(str(value))


MAX_DISPLAY_ROWS = 30


# interval columns (the reporting vocabulary): an estimate column and its interval ends share one expansion step (A11)
_LOW = ("ci_low", "lower", "conf.low", "CI_low", "ci_lower", "lower.CL")
_HIGH = ("ci_high", "upper", "conf.high", "CI_high", "ci_upper", "upper.CL")
_EST = ("estimate", "difference", "mean_difference", "mean", "B", "log_odds", "r", "rho", "tau", "proportion",
        "median_difference", "pseudo_median", "emmean", "predicted", "eta2")
_RATIO = ("odds_ratio", "rate_ratio", "count_ratio", "mean_ratio", "IRR", "RRR", "risk_ratio", "ratio")
_RLOW = ("ratio_ci_low", "or_ci_low", "rr_ci_low", "rrr_ci_low")
_RHIGH = ("ratio_ci_high", "or_ci_high", "rr_ci_high", "rrr_ci_high")
MERGED_NOTE = ("Some interval ends equal their estimate at the displayed precision although the stored values differ "
               "(View > Exact values shows them).")


def _first(cols: list[str], names: tuple[str, ...]) -> int | None:
    return next((cols.index(c) for c in names if c in cols), None)


def _column_groups(cols: list[str]) -> list[list[int]]:
    """Column index groups formatted together: [estimate, ci_low, ci_high] (and the ratio triple); others alone."""
    groups: list[set[int]] = []
    for lo_n, hi_n, est_n in ((_LOW, _HIGH, _EST + _RATIO), (_RLOW, _RHIGH, _RATIO)):
        lo, hi, est = _first(cols, lo_n), _first(cols, hi_n), _first(cols, est_n)
        if lo is not None and hi is not None:
            g = {lo, hi} | ({est} if est is not None else set())
            for h in [h for h in groups if h & g]:
                g |= h
                groups.remove(h)
            groups.append(g)
    done = set().union(*groups) if groups else set()
    return [sorted(g) for g in groups] + [[j] for j in range(len(cols)) if j not in done]


def table_cells(columns: list[str], rows: list[list[Any]]) -> tuple[list[list[str]], bool]:
    """Escaped cell texts of the displayed rows at view time: each column (and each estimate + interval group) gets the
    common adaptive expansion that keeps distinct stored values distinct; ``False`` when an interval group still merges
    distinct values (significant / fixed modes or beyond max_sig)."""
    cols = [str(c) for c in columns]
    out = [[""] * len(cols) for _ in rows]
    p_cols = [is_p_column(c) for c in cols]
    # V150-REV-05: a row that records its own (user-chosen) alpha -- equivalence / noninferiority tables -- never shows
    # a p rounded onto or across that alpha (p = 0.0249996 against alpha 0.025 is not shown as 0.0250)
    # (only a significance level: the table also records the matching interval level, unlike Cronbach's alpha)
    a_col = cols.index("alpha") if "alpha" in cols and ("ci_level" in cols or "bound_level" in cols) else None

    def p_refs(row) -> tuple:
        if a_col is None or a_col >= len(row):
            return ()
        a = row[a_col]
        return (a,) if isinstance(a, (int, float)) and not isinstance(a, bool) and 0 < a < 1 else ()
    kinds = ["p" if pc else numfmt.kind_of_column(c) for c, pc in zip(cols, p_cols)]
    merged = False
    for g in _column_groups(cols):
        cells = [(i, j) for j in g for i, row in enumerate(rows) if j < len(row)
                 and isinstance(row[j], (int, float)) and not isinstance(row[j], bool)]
        cellset = set(cells)
        if cells and not numfmt.show_exact():
            # each column: the common expansion of its values (adjacent estimates stay distinct)
            col_k = {j: numfmt.expansion([rows[i][jj] for i, jj in cells if jj == j], kind=kinds[j]) for j in g}
            if len(g) > 1:
                # each row of an estimate + interval group: one expansion for its estimate and ends (fmt_interval)
                for i in sorted({i for i, _j in cells}):
                    js = [j for j in g if (i, j) in cellset]
                    texts, ok = numfmt.fmt_group([rows[i][j] for j in js], [kinds[j] for j in js], unit="",
                                                 group=True, extra=max(col_k[j] for j in js))
                    merged |= not ok
                    for j, t in zip(js, texts):
                        out[i][j] = html.escape(t)
            else:
                j = g[0]
                for i, _j in cells:
                    v = rows[i][j]
                    t = numfmt.fmt_p(v, refs=p_refs(rows[i])) if p_cols[j] else numfmt.fmt_num(
                        v, kind=kinds[j], unit="", group=True, extra=col_k[j])
                    out[i][j] = html.escape(t)
        for i, row in enumerate(rows):
            for j in g:
                if j < len(row) and ((i, j) not in cellset or numfmt.show_exact()):
                    out[i][j] = fmt_cell(row[j], p_cols[j])
    return out, not merged


def interval_cells(est: Any, lo: Any, hi: Any) -> dict[str, str] | None:
    """{'estimate', 'ci_low', 'ci_high'} escaped texts of one estimate with its interval (common expansion); None in
    the v1.4 profile or the exact view (callers then use fmt_cell)."""
    if numfmt.v14_active() or numfmt.show_exact():
        return None
    num = [isinstance(v, (int, float)) and not isinstance(v, bool) for v in (est, lo, hi)]
    if not all(num):
        return None
    it = numfmt.fmt_interval(est, lo, hi)
    return {"estimate": html.escape(it.estimate), "ci_low": html.escape(it.lower), "ci_high": html.escape(it.upper)}


def table_html(t: Table) -> str:
    if numfmt.v14_active():
        return _table_html_v14(t)
    head = "".join(f"<th>{html.escape(c)}</th>" for c in ([""] if t.row_names else []) + t.columns)
    rows = t.rows[:MAX_DISPLAY_ROWS]
    texts, ok = table_cells(t.columns, rows)
    body = []
    for i, row in enumerate(rows):
        cells = []
        if t.row_names:
            cells.append(f"<td><b>{html.escape(t.row_names[i] if i < len(t.row_names) else '')}</b></td>")
        for j, v in enumerate(row[:len(t.columns)]):
            align = "right" if isinstance(v, (int, float)) and not isinstance(v, bool) else "left"
            cells.append(f"<td align='{align}'>{texts[i][j]}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    more = (f"<p class='note'>Showing {MAX_DISPLAY_ROWS} of {len(t.rows):,} rows; the full table is kept "
            "with the result (View Code reproduces it).</p>" if len(t.rows) > MAX_DISPLAY_ROWS else "")
    notes = more + (f"<p class='note'>{html.escape(t.notes)}</p>" if t.notes else "")
    if not ok:
        notes += f"<p class='note'>{html.escape(MERGED_NOTE)}</p>"
    return (f"<h3>{html.escape(t.name)}</h3><table cellspacing='0' cellpadding='4' border='1'>"
            f"<tr>{head}</tr>{''.join(body)}</table>{notes}")


def _table_html_v14(t: Table) -> str:
    """The v1.4.0 table HTML (stored / exported text)."""
    p_cols = [is_p_column(c) for c in t.columns]
    head = "".join(f"<th>{html.escape(c)}</th>" for c in ([""] if t.row_names else []) + t.columns)
    body = []
    for i, row in enumerate(t.rows[:MAX_DISPLAY_ROWS]):
        cells = []
        if t.row_names:
            cells.append(f"<td><b>{html.escape(t.row_names[i] if i < len(t.row_names) else '')}</b></td>")
        for v, pc in zip(row, p_cols):
            align = "right" if isinstance(v, (int, float)) and not isinstance(v, bool) else "left"
            cells.append(f"<td align='{align}'>{fmt_cell(v, pc)}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    more = (f"<p class='note'>Showing {MAX_DISPLAY_ROWS} of {len(t.rows):,} rows; the full table is kept "
            "with the result (View Code reproduces it).</p>" if len(t.rows) > MAX_DISPLAY_ROWS else "")
    notes = more + (f"<p class='note'>{html.escape(t.notes)}</p>" if t.notes else "")
    return (f"<h3>{html.escape(t.name)}</h3><table cellspacing='0' cellpadding='4' border='1'>"
            f"<tr>{head}</tr>{''.join(body)}</table>{notes}")


# A11: result views rendered here re-render in place when the display policy or the exact view changes, but only while
# they still show exactly what was rendered (a page that cleared or replaced its view is never resurrected)
_LIVE: "weakref.WeakKeyDictionary[QTextBrowser, tuple]" = weakref.WeakKeyDictionary()


def render(view: QTextBrowser, result: AnalysisResult, artifacts: dict[str, bytes],
           plots_first: bool | None = None) -> None:
    """plots_first defaults to True for Teaching Studio graphs (the graph is the point)."""
    width = max(300, min(760, view.viewport().width() - 40))
    view.setHtml(build_html(view.document(), result, artifacts, width, plots_first))
    _LIVE[view] = (result, artifacts, plots_first, hash(view.toPlainText()))


def rendered_result(view) -> AnalysisResult | None:
    """The result a view shows now (rendered by `render` and not replaced since), else None."""
    entry = _LIVE.get(view)
    try:
        return entry[0] if entry and hash(view.toPlainText()) == entry[3] else None
    except RuntimeError:          # the C++ view is gone
        return None


def rerender_all() -> None:
    for view, (result, artifacts, plots_first, fp) in list(_LIVE.items()):
        try:
            if hash(view.toPlainText()) != fp:
                _LIVE.pop(view, None)
                continue
            bar = view.verticalScrollBar()
            pos = bar.value()
            render(view, result, artifacts, plots_first)
            bar.setValue(pos)
        except RuntimeError:
            _LIVE.pop(view, None)


numfmt.subscribe(rerender_all)


def sample_flow_text(result: AnalysisResult) -> str:
    """B-04: the sequential exclusions behind n used, in their recorded order ("" when the flow does not describe this
    result's sample, e.g. participant-level or pairwise analyses, so nothing contradicts n used)."""
    flow = result.values.get("sample_flow") or {}
    steps = flow.get("steps") or []
    if not steps or flow.get("applies") is False or flow.get("analysed_rows") != result.n_used:
        return ""
    parts = [f"{steps[0]['remaining']:,} rows imported"]
    parts += [f"{s['step']}: −{s['excluded']:,}" for s in steps[1:] if s.get("excluded")]
    return " → ".join(parts) + f" → {flow['analysed_rows']:,} analysed (complete cases; exclusions counted once, in this order)"


def eta2_interval_text(result: AnalysisResult) -> str:
    """AUD10-06 (owner-approved disposition, alpha.4): the one-way ANOVA eta^2 interval (C05) is shown with the result,
    outside the frozen ANOVA tables. "" when the result has no stored interval (other analyses, older results)."""
    if result.kind != "anova_oneway":
        return ""
    sup = result.values.get("supplement") or {}
    lo, hi = sup.get("eta2_ci_low"), sup.get("eta2_ci_high")
    t = next((t for t in result.tables if "eta2" in t.columns), None)
    if t is None or not t.rows:
        return ""
    eta = t.rows[0][t.columns.index("eta2")]
    conf = (result.inputs.get("options") or {}).get("conf", 0.95)
    try:
        conf = float(conf)
    except (TypeError, ValueError):
        conf = 0.95
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (eta, lo, hi)):
        why = sup.get("eta2_ci_method") or "computed before the eta² interval was added"
        return f"η² interval not available: {why}."
    if numfmt.v14_active():
        e_t, lo_t, hi_t = f"{eta:.4g}", f"{lo:.4g}", f"{hi:.4g}"
    elif numfmt.show_exact():
        e_t, lo_t, hi_t = numfmt.raw(eta), numfmt.raw(lo), numfmt.raw(hi)
    else:
        it = numfmt.fmt_interval(eta, lo, hi, kind="probability")
        e_t, lo_t, hi_t = it.estimate, it.lower, it.upper
    return (f"η² = {e_t}, {conf:.0%} CI [{lo_t}, {hi_t}] ({sup.get('eta2_ci_method')}). The interval is for the "
            "population proportion of variance explained by the grouping.")


def build_html(doc: QTextDocument,result: AnalysisResult, artifacts: dict[str, bytes], width: int = 760,
               plots_first: bool | None = None, project=None) -> str:
    """HTML for a result; images are registered as resources on `doc` (shared by screen and PDF)."""
    if plots_first is None:
        plots_first = result.kind == "teaching_plot"
    parts = [
        "<style>h2{color:#12263f;margin-bottom:2px} h3{color:#2b5d8c;margin:14px 0 4px 0}"
        "th{background:#e8eef5} table{border-color:#c5d0dc} .note{color:#555;font-size:small}</style>",
        f"<h2>{html.escape(result.title)}</h2>",
        f"<p><span style='color:{_STATUS_COLOR[result.status]}'><b>{result.status.value.upper()}</b></span>"
        f" &nbsp;·&nbsp; {html.escape(result.engine.version)}",
    ]
    if result.n_used is not None:
        excl = result.values.get("n_excluded")
        parts.append(f" &nbsp;·&nbsp; n used = {result.n_used:,}"
                     + (f" ({excl:,} excluded)" if excl else ""))
    parts.append("</p>")
    if result.values.get("interpretation"):
        parts.append("<table width='100%' cellpadding='8' style='background:#eef4fb;border:1px solid #b9cde4'>"
                     f"<tr><td><b>Interpretation.</b> {html.escape(result.values['interpretation'])}</td></tr></table>")
        from ..analysis.interpret import stored_interpretation_notes

        # B3-MAN-01 / F140-OD-02: read-time disclosures for stored records; the stored record is unchanged
        for note in stored_interpretation_notes(result):
            parts.append(f"<p style='color:#8d6e00'><b>{html.escape(note)}</b></p>")
    from ..analysis.read_time_notices import notices as read_time_notices   # v1.6.0 X01 aggregator

    for note in read_time_notices(result):   # SX151-MI-D7: read-time notice; the stored record is unchanged
        parts.append(f"<p style='color:#8d6e00'><b>{html.escape(note)}</b></p>")
    if result.missing_data:
        parts.append(f"<p class='note'>Missing data: {html.escape(result.missing_data)}</p>")
    from ..teaching_library.render import mi_disclosure     # v1.6.0 (J): a pooled result states m, methods and rule

    if mi_disclosure(result):
        parts.append(f"<p class='note'>{html.escape(mi_disclosure(result))}</p>")
    flow_line = sample_flow_text(result)
    if flow_line:
        parts.append(f"<p class='note'>Sample: {html.escape(flow_line)}</p>")
    if result.values.get("analysis_range"):
        parts.append(f"<p class='note'>Analysis range: {html.escape(str(result.values['analysis_range']))}"
                     + (f"; observed time points: {html.escape(str(result.values['observed_time_points']))}"
                        if result.values.get("observed_time_points") else "") + "</p>")
    if result.values.get("identity_check"):
        parts.append(f"<p class='note'>Origin model: {html.escape(str(result.values.get('origin_model', '')))} — "
                     f"identity check: <b>{html.escape(str(result.values['identity_check']))}</b></p>")
        prov = result.values.get("provenance") or {}
        if prov:
            rows = "".join(f"<tr><td><b>{html.escape(str(k))}</b></td><td>{html.escape(str(v))}</td></tr>"
                           for k, v in prov.items())
            parts.append("<table class='prov' cellspacing='0' cellpadding='3' border='1'>"
                         f"<tr><th colspan='2'>Model provenance (fixed at the origin; this refit was checked "
                         f"against it)</th></tr>{rows}</table>")
    treatments = result.inputs.get("treatments") or []
    if treatments:
        items = "".join(f"<li>{html.escape(t.get('description', ''))}</li>" for t in treatments)
        warn = result.inputs.get("treatment_warning") or ""
        parts.append("<table width='100%' cellpadding='6' style='background:#fff8e1;border:1px solid #e0c46c'>"
                     "<tr><td><b>Variable treatment for this analysis only</b> (dataset measurement levels "
                     f"unchanged)<ul>{items}</ul>{html.escape(warn)}</td></tr></table>")
    filters = result.inputs.get("filters") or []
    if filters:
        parts.append(f"<p class='note'>Active filters: {html.escape('; '.join(filters))}</p>")
    for m in result.messages:
        color = "#c62828" if result.status is Status.FAILED else "#8d6e00"
        parts.append(f"<p style='color:{color}'>{html.escape(m)}</p>")
    for n in result.values.get("notes") or []:
        parts.append(f"<p class='note'>{html.escape(n)}</p>")
    eta_line = eta2_interval_text(result)
    if eta_line:
        parts.append(f"<p><b>Effect size interval.</b> {html.escape(eta_line)}</p>")
    if result.status in (Status.OK, Status.WARNING):
        from ..analysis.effect_table import effect_html, group_html

        parts.append(group_html(result))      # EXT-A5-04: observed group descriptives first (primary, unheaded block)
        parts.append(effect_html(result))     # AUD10-06: the separate effect-size table (not a result table)
    images = []
    for i, key in enumerate(result.plots):
        data = artifacts.get(key)
        if not data:
            continue
        img = QImage.fromData(data)
        url = QUrl(f"sxplot://{result.id}/{i}")
        doc.addResource(QTextDocument.ImageResource, url, img)
        images.append(f"<p><img src='{url.toString()}' width='{min(width, img.width())}'></p>")
    tables = [table_html(t) for t in result.tables]
    parts.extend(images + tables if plots_first else tables + images)
    from ..analysis import report_v160 as RV     # v1.6.0 (J): scientific report of the new kinds (others unchanged)

    if RV.applies(result):
        parts.append(RV.html_block(result, project))
    return "".join(parts)
