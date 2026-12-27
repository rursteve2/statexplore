"""Results shell of the CFA / SEM page: renders the `sx-sem-result/1` contract generically, one section per output
block (a table per block), under a status banner that says whether the result is CURRENT (the slot's fit of the
unchanged model on the unchanged data, analysis.sem.state) or a PREVIOUS result ("Previous results — model changed /
data changed").

Extension points (other workstreams add entries; nothing here needs editing):
* BLOCK_RENDERERS[name] = callable(payload, contract) -> list[Table] | str(html)
      groups B/C/D: a dedicated view of their block. Blocks without one are rendered generically (block_tables):
      a list of rows -> one table, a flat mapping -> a measure / value table, nested mappings -> one table per key.
* RESULT_SECTIONS.append(callable(contract, status) -> str(html) | QWidget)
      workstream res: publication diagrams, narrative, teaching levels; shown after the header, before the blocks;
      `status` is the SlotStatus of the shown result (a section must label a previous result as such).
A stale result can be viewed but is never exported as current: export goes through export.exporters.export, whose
state.export_guard refuses it (sem.state.stale) until a successful refit.
"""
from __future__ import annotations

import html
from typing import Any, Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QScrollArea, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from ...analysis.sem.refusals import SemRefused
from ...core.schema import Table
from ..result_view import fmt_cell

BLOCK_RENDERERS: dict[str, Callable[[Any, dict[str, Any]], Any]] = {}
RESULT_SECTIONS: list[Callable[[dict[str, Any], Any], Any]] = []
MAX_ROWS = 400
PREVIOUS = "Previous results"


P_FLOOR = 1e-16             # lavaan's p = 2 * (1 - pnorm(|z|)): no precision below double epsilon
P_COLUMNS = {"pvalue", "pvalue.scaled", "pvalue.robust", "p", "p_value", "pvalue_scaled"}


def is_p_column(name: str | None) -> bool:
    from ...core.numfmt import is_p_name

    return bool(name) and (str(name).lower() in P_COLUMNS or is_p_name(str(name)))


def cell_text(v: Any, column: str | None = None) -> str:
    """Display text of one cell. In a p column (v170/integ) a p below 1e-16 (including lavaan's 0) reads "<1e-16",
    never "0"; other p values through numfmt.fmt_p."""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, float)) and is_p_column(column):
        from ...core import numfmt

        return "<1e-16" if 0 <= float(v) < P_FLOOR else numfmt.fmt_p(v)
    if isinstance(v, (int, float)):
        try:
            return fmt_cell(v)
        except Exception:  # noqa: BLE001 - display only
            return repr(v)
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v)
    return str(v)


def _rows_table(name: str, rows: list[dict[str, Any]], columns: list[str] | None = None, notes: str = "") -> Table:
    cols: list[str] = list(columns or [])
    for r in ([] if columns else rows):
        for k in r:
            if k not in cols:
                cols.append(k)
    return Table(name, cols, [[r.get(c) for c in cols] for r in rows], notes=notes)


def block_tables(name: str, payload: Any) -> list[Table] | str:
    """Generic rendering of any JSON-like block payload."""
    if isinstance(payload, dict) and set(payload) == {"error"}:
        return f"<p style='color:#b71c1c'><b>This block failed:</b> {html.escape(str(payload['error']))}</p>"
    if isinstance(payload, list):
        if payload and all(isinstance(r, dict) for r in payload):
            return [_rows_table(name, payload)]
        return f"<p>{html.escape(cell_text(payload))}</p>"
    if isinstance(payload, dict):
        flat = {k: v for k, v in payload.items() if not isinstance(v, (dict, list)) or
                (isinstance(v, list) and not any(isinstance(x, (dict, list)) for x in v))}
        out: list[Table] = []
        if flat:
            out.append(_rows_table(name, [{"measure": k, "value": v} for k, v in flat.items()]))
        for k, v in payload.items():
            if k in flat:
                continue
            sub = block_tables(f"{name} / {k}", v)
            if isinstance(sub, str):
                out.append(Table(f"{name} / {k}", ["value"], [[html.escape(str(v))]]))
            else:
                out += sub
        return out
    return f"<p>{html.escape(cell_text(payload))}</p>"


PARAM_COLUMNS = ["group_label", "lhs", "op", "rhs", "label", "est", "se", "z", "pvalue", "ci_lower", "ci_upper",
                 "std_all"]


def parameters_tables(payload: Any, contract: dict[str, Any]) -> list[Table] | str:
    """Default compact view of the foundation's `parameters` block (every field stays in the contract / exports)."""
    if not isinstance(payload, list):
        return block_tables("Parameters", payload)
    cols = [c for c in PARAM_COLUMNS if c != "group_label" or (contract.get("options") or {}).get("group")]
    return [_rows_table("Parameter estimates", payload, cols,
                        "lhs op rhs; unstandardized estimate, SE, z, p, confidence interval; std_all = completely "
                        "standardized estimate.")]


BLOCK_RENDERERS["parameters"] = parameters_tables


def render_blocks(contract: dict[str, Any]) -> list[tuple[str, list[Table] | str]]:
    """(block name, tables or html) for every block of the contract, through BLOCK_RENDERERS or block_tables."""
    out = []
    blocks = contract.get("blocks") or {}
    order = [n for n in ("admissibility",) if n in blocks] + [n for n in blocks if n != "admissibility"]
    for name, payload in ((n, blocks[n]) for n in order):     # v170/integ: group B's admissibility table first
        fn = BLOCK_RENDERERS.get(name)
        if fn is None and not (isinstance(payload, dict) and set(payload) == {"error"}):
            from ...analysis.sem.report import group_renderers     # v170/integ: the groups' own tables

            g = group_renderers().get(name)
            fn = (lambda p, c, g=g, n=name: g(p, c) or block_tables(n.replace("_", " "), p)) if g else None
        try:
            out.append((name, fn(payload, contract) if fn else block_tables(name.replace("_", " "), payload)))
        except Exception as e:  # noqa: BLE001 - a broken renderer is shown, never hidden
            out.append((name, f"<p style='color:#b71c1c'>Rendering failed: {html.escape(str(e))}</p>"))
    return out


def status_text(status: Any) -> tuple[str, str]:
    """(banner text, colour) for a SlotStatus of a shown result."""
    if status.state == "current":
        return "Current result: fitted for exactly this model and data.", "#1b5e20"
    if status.state == "stale":
        what = []                                # from the typed reasons of state.compare_identity
        if any(r.startswith("the model changed") for r in status.reasons):
            what.append("model changed")
        if any(r.startswith(("the data values changed", "the data view changed", "the data changed"))
               for r in status.reasons):
            what.append("data changed")
        head = f"{PREVIOUS} — {' and '.join(what)}" if what else f"{PREVIOUS} (not this model version's current fit)"
        return (head + ". Refit to make them current; they cannot be exported as current. ("
                + "; ".join(status.reasons) + ")"), "#8a5300"
    return "; ".join(status.reasons) or "Not fitted.", "#455a64"


def header_html(contract: dict[str, Any]) -> str:
    out = []
    m = contract.get("model") or {}
    out.append(f"<p><b>Model</b> {html.escape(str(contract.get('model_hash', ''))[:12])} · estimator "
               f"{html.escape(str((m.get('options') or {}).get('estimator', '')))} · state "
               f"{html.escape(str(contract.get('state')))}</p>")
    if contract.get("refusal"):
        r = contract["refusal"]
        out.append(f"<p><b>Not fitted [{html.escape(r.get('id', ''))}]</b> {html.escape(r.get('reason', ''))}"
                   + (f": {html.escape(r.get('detail', ''))}" if r.get("detail") else "")
                   + f"<br><b>Supported alternative:</b> {html.escape(r.get('alternative', ''))}</p>")
    sample = contract.get("sample") or {}
    if sample:
        out.append(f"<p><b>Analysis N</b> {sample.get('analysis_n')} (cases: {html.escape(str(sample.get('case_id_kind')))}"
                   f"; row digest {html.escape(str(sample.get('case_rows_sha256', ''))[:12])})</p>")
    from ...analysis.sem.report import NOT_INTERPRETABLE, not_interpretable

    ni = not_interpretable(contract)       # v170/integ (review B P1-1): group B's verdict, not only lavaan's post-check
    if ni:
        out.insert(0, f"<p style='color:#b71c1c; font-weight:700; border:2px solid #b71c1c; padding:4px'>"
                      f"{NOT_INTERPRETABLE}: {html.escape(' '.join(ni))} The estimates and fit statistics below are "
                      "shown for diagnosis only: do not interpret or report them.</p>")
    from ...analysis.sem.stored_notices import text as stored_text

    if stored_text(contract):              # v1.7.1: a stored v1.7.0 result, unchanged
        out.insert(0, f"<p style='color:#7a5c00; font-weight:700'>{html.escape(stored_text(contract))}</p>")
    conv = contract.get("convergence")
    if conv:
        out.append(f"<p><b>Converged</b> {conv.get('converged')} · iterations {conv.get('iterations')} · lavaan "
                   f"post-check {'passed' if conv.get('post_check') else 'FAILED'} · admissibility "
                   f"{NOT_INTERPRETABLE if ni else 'interpretable'}</p>")
    if contract.get("warnings"):
        out.append("<p><b>Warnings</b></p><ul>" + "".join(f"<li>{html.escape(str(w))}</li>"
                                                         for w in contract["warnings"]) + "</ul>")
    return "".join(out)


def table_widget(t: Table) -> QTableWidget:
    w = QTableWidget(min(len(t.rows), MAX_ROWS), len(t.columns))
    w.setHorizontalHeaderLabels(t.columns)
    w.setEditTriggers(QAbstractItemView.NoEditTriggers)
    w.verticalHeader().setVisible(False)
    w.setAccessibleName(t.name)
    for i, row in enumerate(t.rows[:MAX_ROWS]):
        for j, v in enumerate(row):
            it = QTableWidgetItem(cell_text(v, t.columns[j] if j < len(t.columns) else None))
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                it.setToolTip(repr(v))                      # the exact stored value
            w.setItem(i, j, it)
    w.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    w.resizeRowsToContents()
    rows = min(w.rowCount(), 14)
    h = w.horizontalHeader().sizeHint().height() + sum(w.rowHeight(r) for r in range(rows)) + 24
    w.setFixedHeight(max(60, h))
    return w


class ResultsPanel(QWidget):
    def __init__(self, controller: Any):
        super().__init__()
        self.ctl = controller
        self.result: Any = None
        self.tables: list[Table] = []           # what is shown (tests / accessibility)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.banner = QLabel("No result yet: fit the model.")
        self.banner.setWordWrap(True)
        self.banner.setAccessibleName("Result status")
        lay.addWidget(self.banner)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        lay.addWidget(self.scroll, 1)
        row = QHBoxLayout()
        self.export_btn = QPushButton("Export result…")
        self.export_btn.setToolTip("Export the shown result (only a current result: a previous one is refused)")
        self.export_btn.clicked.connect(self._export_dialog)
        self.export_btn.setEnabled(False)
        row.addWidget(self.export_btn)
        self.pub_btn = QPushButton("Export publication…")
        self.pub_btn.setToolTip("Diagrams (SVG / PDF / PNG), results table, narrative, three explanations and the R "
                                "views of the shown CURRENT result (a previous result is refused)")
        self.pub_btn.clicked.connect(self._publication_dialog)
        self.pub_btn.setEnabled(False)
        row.addWidget(self.pub_btn)
        row.addStretch()
        lay.addLayout(row)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self._body(None)

    def _label(self, text: str) -> QLabel:
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        return lab

    def _body(self, result: Any, status: Any = None) -> None:
        body = QWidget()
        bl = QVBoxLayout(body)
        self.tables = []
        self.report = None
        self.modification = None
        if result is not None:
            c = (result.values or {}).get("sem") or {}
            bl.addWidget(self._label(header_html(c)))
            from .report_panel import ReportTabs            # v170/integ: diagram, 3 levels, narrative, 5 R views

            self.report = ReportTabs(self.ctl)
            self.report.show_result(result)
            bl.addWidget(self.report)
            for section in RESULT_SECTIONS:
                try:
                    out = section(c, status)
                except Exception as e:  # noqa: BLE001
                    out = f"<p style='color:#b71c1c'>Section failed: {html.escape(str(e))}</p>"
                if isinstance(out, QWidget):
                    bl.addWidget(out)
                elif out:
                    bl.addWidget(self._label(out))
            from ...analysis.sem import report as _RP
            from ...analysis.sem.engine import NI_NOTE

            flag = bool(_RP.not_interpretable(c))       # v170/fix2 (review F-5): the verdict on every shown table
            mark = (lambda t: t if not flag or t.name == "Admissibility" or (t.notes or "").startswith(NI_NOTE) else
                    Table(t.name, t.columns, t.rows, t.row_names, NI_NOTE + (t.notes or "")))
            for name, shown in render_blocks(c):
                if isinstance(shown, str):
                    bl.addWidget(self._label(f"<h3>{html.escape(name.replace('_', ' ').capitalize())}</h3>{shown}"))
                    continue
                for t in map(mark, shown):
                    self.tables.append(t)
                    bl.addWidget(self._label(f"<h3>{html.escape(t.name[:1].upper() + t.name[1:])}</h3>"))
                    bl.addWidget(table_widget(t))
                    if t.notes:
                        bl.addWidget(self._label(f"<i>{html.escape(t.notes)}</i>"))
            if (c.get("options") or {}).get("group") and c.get("state") == "fitted":
                from ...analysis.sem import multigroup as MG

                bl.addWidget(self._label("<h3>Multigroup parameter listing</h3><p><i>A listing of where parameters "
                                         "are equal or free and where latent means are estimated - not a comparison "
                                         "of latent means (use the Invariance tab).</i></p>"))
                for t in map(mark, MG.tables(c)):
                    if any(t.name == x.name for x in self.tables):
                        continue
                    self.tables.append(t)
                    bl.addWidget(self._label(f"<b>{html.escape(t.name)}</b>"))
                    bl.addWidget(table_widget(t))
                    if t.notes:
                        bl.addWidget(self._label(f"<i>{html.escape(t.notes)}</i>"))
            if isinstance((c.get("blocks") or {}).get("modindices"), dict) and \
                    "error" not in c["blocks"]["modindices"]:
                from .tools import ModificationBox

                self.modification = ModificationBox(self.ctl, result, bool(status is not None and
                                                                           status.state == "current"))
                bl.addWidget(self.modification)
            for m in result.messages[:6]:
                bl.addWidget(self._label(f"<i>{html.escape(m)}</i>"))
        bl.addStretch()
        self.scroll.setWidget(body)

    def show_result(self, result: Any) -> None:
        self.result = result
        self.note.setText("")
        if result is None:
            self.banner.setText("No result yet: fit the model.")
            self.banner.setStyleSheet("")
            self._body(None)
            self.export_btn.setEnabled(False)
            self.pub_btn.setEnabled(False)
            return
        status = self.ctl.result_status(result)
        text, colour = status_text(status)
        self.banner.setText(text)
        self.banner.setStyleSheet(f"QLabel {{ color: {colour}; font-weight: 600; padding: 4px; "
                                  f"border: 1px solid {colour}; }}")
        self._body(result, status)
        self.export_btn.setEnabled(True)
        self.pub_btn.setEnabled(status.state == "current")

    def refresh_status(self) -> None:
        self.show_result(self.result)

    def export_to(self, folder: Any, formats: set[str] | None = None) -> list[Any]:
        """Export the shown result. A previous (stale) result raises ExportError ("Not exported: ... sem.state.stale")
        before anything is written."""
        from pathlib import Path

        from ...export import exporters

        return exporters.export(self.ctl.project, [self.result.id], Path(folder), formats or {"xlsx"})

    def _export_dialog(self) -> None:
        if self.result is None:
            return
        try:
            self.ctl.export_guard(self.result)
        except SemRefused as e:
            self.note.setText(f"Not exported: {e.text()}")
            return
        folder = QFileDialog.getExistingDirectory(self, "Export result to folder")
        if not folder:
            return
        try:
            paths = self.export_to(folder)
        except Exception as e:  # noqa: BLE001 - shown
            self.note.setText(str(e))
            return
        self.note.setText(f"Exported {len(paths)} file(s).")

    # ---- v170/integ: publication export (export.sem_export) ------------------------------------------------------
    def export_publication_to(self, folder: Any) -> list[Any]:
        """The publication bundle of the shown result; a previous result raises ExportError before writing."""
        from ...export.sem_export import export_publication

        return export_publication(self.ctl.project, self.result.id, folder)

    def _publication_dialog(self) -> None:
        if self.result is None:
            return
        folder = QFileDialog.getExistingDirectory(self, "Export publication bundle to folder")
        if not folder:
            return
        try:
            paths = self.export_publication_to(folder)
        except Exception as e:  # noqa: BLE001 - shown
            self.note.setText(str(e))
            return
        self.note.setText(f"Publication bundle written ({len(paths)} file(s)).")
