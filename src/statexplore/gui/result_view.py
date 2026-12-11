"""Render an AnalysisResult (tables, notes, plots, messages) into a QTextBrowser.

All text from results is HTML-escaped: variable names and labels come from
user files and must never be interpreted as markup.
"""
from __future__ import annotations

import html
import math
from typing import Any

from PySide6.QtCore import QUrl
from PySide6.QtGui import QImage, QTextDocument
from PySide6.QtWidgets import QTextBrowser

from ..core.schema import AnalysisResult, Status, Table
from .models import fmt_p

_STATUS_COLOR = {Status.OK: "#2e7d32", Status.WARNING: "#8d6e00", Status.FAILED: "#c62828",
                 Status.INVALID: "#c62828", Status.CANCELLED: "#616161"}


def is_p_column(name: str) -> bool:
    n = name.lower()
    if n.startswith("log"):   # log10_p / log_p hold log tails (negative numbers), not probabilities (W0-D03)
        return False
    return n in ("p", "p.value", "pr(>f)") or n.startswith("p_") or n.endswith("_p")


def fmt_cell(value: Any, p_col: bool = False) -> str:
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


def table_html(t: Table) -> str:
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


def render(view: QTextBrowser, result: AnalysisResult, artifacts: dict[str, bytes],
           plots_first: bool | None = None) -> None:
    """plots_first defaults to True for Teaching Studio graphs (the graph is the point)."""
    width = max(300, min(760, view.viewport().width() - 40))
    view.setHtml(build_html(view.document(), result, artifacts, width, plots_first))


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
    return (f"η² = {eta:.4g}, {conf:.0%} CI [{lo:.4g}, {hi:.4g}] ({sup.get('eta2_ci_method')}). The interval is for the "
            "population proportion of variance explained by the grouping.")


def build_html(doc: QTextDocument,result: AnalysisResult, artifacts: dict[str, bytes], width: int = 760,
               plots_first: bool | None = None) -> str:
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
    if result.missing_data:
        parts.append(f"<p class='note'>Missing data: {html.escape(result.missing_data)}</p>")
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
    return "".join(parts)
