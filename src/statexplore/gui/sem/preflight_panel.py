"""Data preflight of the current model (analysis.sem.engine.prepare: bind + preflight, no R): analysis N versus imported
N with the step-by-step reasons, per-group counts, missing-data patterns, empty categories, zero variance, duplicate
columns, covariance (non-positive-definite) checks and the raw / reverse-scored mapping. Blockers are listed with
their refusal ids: the fit refuses them too."""
from __future__ import annotations

import html
from typing import Any

from PySide6.QtWidgets import QTextBrowser, QVBoxLayout, QWidget

from ...analysis.sem import engine as E
from ...analysis.sem.refusals import SemRefused
from .syntax_panel import refusal_html

MAX_PATTERNS_SHOWN = 12
HEURISTIC_NOTE = ("A sample-size rule of thumb alone cannot establish identification or power; the counts here are "
                  "what will be analysed.")


def _tbl(head: list[str], rows: list[list[Any]]) -> str:
    h = "".join(f"<th>{html.escape(str(c))}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table border='1' cellspacing='0' cellpadding='3'><tr>{h}</tr>{b}</table>"


def preflight_html(ds: Any, model: Any) -> str:
    if ds is None:
        return "<p>Open a dataset to see the analysis sample.</p>"
    if model is None:
        return "<p>No model yet.</p>"
    try:
        _b, view, pre = E.prepare(ds, model)
    except SemRefused as e:
        return f"<h3>Model refused for this dataset</h3><p>{refusal_html(e)}</p>"
    disp = lambda n: view.var(n).display_name if n in view.variables else n  # noqa: E731
    out = [f"<h3>Analysis sample: N = {pre.analysis_n:,} of {pre.imported_n:,} imported rows</h3>",
           "<p>" + "<br>".join(html.escape(r) for r in pre.reasons) + "</p>",
           f"<p class='note'>{html.escape(HEURISTIC_NOTE)}</p>"]
    blockers = pre.blockers()
    warns = [i for i in pre.issues if i.severity != "block"]
    if blockers:
        out.append("<h3 style='color:#b71c1c'>Blocking problems (the fit is refused)</h3><ul>" + "".join(
            f"<li>[{html.escape(i.rid)}] {html.escape(i.detail)}</li>" for i in blockers) + "</ul>")
    if warns:
        out.append("<h3 style='color:#8a5300'>Warnings</h3><ul>" + "".join(
            f"<li>[{html.escape(i.rid)}] {html.escape(i.detail)}</li>" for i in warns) + "</ul>")
    if not blockers and not warns:
        unchecked = [f"{c['group'] or 'all rows'}: {c['status']} ({c['rows']:,})" for c in pre.covariance
                     if not c["status"].endswith("positive definite")]
        out.append("<p>No zero-variance, duplicate-column, empty-category, item-coverage or covariance problems found."
                   + (" The covariance matrix was not checked for " + html.escape("; ".join(unchecked)) + "; each pair of "
                      "items is observed together (see Item coverage)." if unchecked else "") + "</p>")
    out.append("<h3>Groups</h3>" + _tbl(["group", "rows", "complete rows", "analysis N"],
                                        [[g["group"] or "all rows", g["rows"], g["complete"], g["analysis_n"]]
                                         for g in pre.per_group]))
    if pre.item_coverage:                              # v171/pre (AUD170-001): items, not complete rows
        groups = [g["group"] for g in pre.per_group]
        cell = {(c["group"], c["variable"]): c for c in pre.item_coverage}
        out.append("<h3>Item coverage (observed values per item)</h3>" + _tbl(
            ["item", *[f"{g or 'all rows'} (of {cell[g, pre.variables[0]['name']]['rows']:,})" for g in groups]],
            [[v["display"], *[f"{cell[g, v['name']]['observed']:,}" for g in groups]] for v in pre.variables]))
        out.append("<p>" + "<br>".join(html.escape(
            f"{p['group'] or 'All rows'}: least covered pair {p['least_pair'][0]} and {p['least_pair'][1]}, observed "
            f"together in {p['least_pair_rows']:,} rows; complete rows {p['complete_rows']:,}")
            for p in pre.pair_coverage if p.get("least_pair")) + "</p>")
    out.append("<h3>Variables</h3>" + _tbl(
        ["variable", "label", "treated as", "missing (view)", "missing (analysed)", "distinct values"],
        [[v["name"], v["display"] if v["display"] != v["name"] else "", v["kind"], v["missing_view"],
          v["missing_analysis"], v["distinct"]] for v in pre.variables]))
    if pre.patterns:
        out.append(f"<h3>Missing-data patterns ({pre.n_patterns} distinct; {min(len(pre.patterns), MAX_PATTERNS_SHOWN)} "
                   f"most frequent)</h3>" + _tbl(["rows", "missing variables"], [
                       [p["rows"], ", ".join(disp(n) for n in p["missing"]) or "(none: complete)"]
                       for p in pre.patterns[:MAX_PATTERNS_SHOWN]]))
    if pre.empty_categories:
        out.append("<h3>Empty categories of ordered items</h3>" + _tbl(["variable", "group", "category"], [
            [disp(c["variable"]), c["group"] or "all", c["category"]] for c in pre.empty_categories]))
    if pre.duplicates:
        out.append("<h3>Duplicate columns</h3><p>" + "; ".join(html.escape(f"{disp(a)} = {disp(b)}")
                                                                for a, b in pre.duplicates) + "</p>")
    if pre.covariance:
        out.append("<h3>Covariance matrix (continuous variables, complete rows)</h3>" + _tbl(
            ["group", "rows", "smallest eigenvalue (correlation matrix)", "status"],
            [[c["group"] or "all", c["rows"], 
              f"{c['min_correlation_eigenvalue']:.4g}" if "min_correlation_eigenvalue" in c else "",
              c["status"]] for c in pre.covariance]))
    if pre.reverse_scored:
        out.append("<h3>Raw / reverse-scored mapping</h3>" + _tbl(["variable", "mapping"], [
            [r["variable"], r.get("rule") and f"{r.get('rule')} from {r.get('source')}" or
             f"coding direction: {r.get('coding_direction')}"] for r in pre.reverse_scored]))
    else:
        out.append("<p>Every model variable is analysed as stored (raw scores; no reverse-scored derived variables).</p>")
    return "".join(out)


class PreflightPanel(QWidget):
    def __init__(self, controller: Any):
        super().__init__()
        self.ctl = controller
        self.view = QTextBrowser()
        self.view.setAccessibleName("Data preflight")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.view)

    def refresh(self) -> None:
        self.view.setHtml(preflight_html(self.ctl.dataset, self.ctl.model))
