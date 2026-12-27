"""Step 6, Interpret: the result of the selected synthesis, always with its state. Every number comes from the result contract."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QStringListModel, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QListView, QPushButton, QScrollArea, QSplitter, QTabWidget, QVBoxLayout,
                               QWidget)

from ...analysis.meta import check as CK
from ...analysis.meta import engine as E
from ...analysis.meta import report as R
from ...analysis.meta import state as S
from ...analysis.meta.model import MEASURE_NAMES, Synthesis
from ..widgets.plot_preview import PlotView
from . import adapters as A
from . import wording as W
from .parts import Panel, combo, label, say, status_label
from .tables import ResultTable

STUDY_TABLES = ("Study effects", "Rows not in the analysis", "Study counts")
COMPARE_TABLES = ("Comparison analyses", "Leave-one-out")


def study_row(d: dict[str, Any]) -> CK.Row:
    return CK.Row(**{k: d[k] for k in CK.Row.__dataclass_fields__ if k in d})


def summary(c: dict[str, Any]) -> list[str]:
    """The main result in sentences."""
    s = Synthesis.from_dict(c["synthesis"])
    name, pct = MEASURE_NAMES[s.measure], f"{100 * s.level:g}%"
    x = c["single"] if c["state"] == "single" else c["main"]
    e, lo, hi = W.interval(x["estimate_shown"], x["low_shown"], x["high_shown"])
    out = [f"{name[0].upper()}{name[1:]}: {e} ({pct} confidence interval {lo} to {hi})"]
    if c["state"] == "single":
        return out + ["This is the result of one study. Nothing was pooled.", W.estimand(s)]
    inside = x["low"] <= 0 <= x["high"]
    out.append(f"The interval {'includes' if inside else 'does not include'} {c['null']:g}, the value for no difference.")
    out.append(W.estimand(s))
    n = c["counts"]
    out.append(f"Studies in the analysis: {n['k']}. The table has {n['reports']} reports of {n['cohorts']} groups of participants. "
               f"Model: {W.low(W.MODEL_TEXT[s.model][0])}. Interval: "
               + (W.low(W.TEST_TEXT[s.test]) if s.model == "random" else "normal limits") + ".")
    p = c.get("prediction") or {}
    if "low" in p:
        a, b, d = W.interval(x["estimate_shown"], p["low_shown"], p["high_shown"])
        out.append(f"Prediction interval: {b} to {d}. The true effect of a new, similar study is expected in this range.")
    if x.get("I2") is not None:
        out.append(f"Differences between studies: I² = {x['I2']:.1f}%"
                   + (f", τ² = {W.num(x['tau2'])}" if s.model == "random" else "") + ".")
    return out


class PlotTab(QWidget):
    """One plot with zoom and the same numbers as text. Drawn when it is first looked at."""

    def __init__(self, kind: str):
        super().__init__()
        self.kind, self.contract, self.drawn = kind, None, False
        lay = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.view = PlotView(A.PLOTS[kind])
        for text, fn in (("Larger", self.view.zoom_in), ("Smaller", self.view.zoom_out), ("Whole plot", self.view.fit)):
            b = QPushButton(text)
            b.clicked.connect(lambda _c=False, f=fn: f())
            bar.addWidget(b)
        bar.addStretch()
        lay.addLayout(bar)
        self.note = status_label("Note on the plot")
        lay.addWidget(self.note)
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.view)
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(label("The plot in words", "metaHead"))
        self.rows = QListView()
        self.rows.setUniformItemSizes(False)
        self.rows.setWordWrap(True)
        self.rows.setAccessibleName(f"{A.PLOTS[kind]} in words")
        self.text = QStringListModel()
        self.rows.setModel(self.text)
        self.rows.setEditTriggers(QListView.NoEditTriggers)
        sl.addWidget(self.rows)
        split.addWidget(side)
        split.setSizes([720, 340])
        lay.addWidget(split, 1)

    def set_contract(self, c: dict[str, Any] | None) -> None:
        self.contract, self.drawn = c, False
        if self.isVisible():
            self.draw()

    def draw(self) -> None:
        if self.drawn:
            return
        self.drawn = True
        d = A.draw(self.kind, self.contract) if self.contract is not None else A.Drawn(note="There are no studies to draw.")
        self.view.clear()
        if d.png:
            pix = QPixmap()
            pix.loadFromData(d.png)
            self.view.set_image(pix)
            self.view.setAccessibleDescription(f"{A.PLOTS[self.kind]}. " + " ".join(d.rows[:3]) + " Plus and minus zoom, 0 shows "
                                               "the whole plot, the arrow keys move it. The numbers are in the list beside it.")
        self.text.setStringList(d.rows)
        say(self.note, d.note)

    def showEvent(self, e: Any) -> None:  # noqa: N802
        super().showEvent(e)
        self.draw()


class ResultPanel(Panel):
    go_to = Signal(str)

    def __init__(self, ctl: Any):
        super().__init__(ctl)
        self.result: Any = None                  # the shown answer; None while only the studies are shown
        self.chosen = False                      # the person looks at an earlier result on purpose
        self.contract: dict[str, Any] | None = None
        self.tables: list[Any] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.banner = status_label("State of the result")
        lay.addWidget(self.banner)
        bar = QHBoxLayout()
        self.which_head = label("Shown result")
        self.which_head.setWordWrap(False)
        self.which = combo("Shown result")
        self.which.setMinimumContentsLength(34)
        self.which.activated.connect(lambda _i: self._show(self.which.currentData()))
        self.which_head.setBuddy(self.which)
        self.export = QPushButton("Export this result…")
        self.export.clicked.connect(self._export)
        bar.addWidget(self.which_head)
        bar.addWidget(self.which)
        bar.addWidget(self.export)
        bar.addStretch()
        lay.addLayout(bar)
        self.export_note = status_label("Export")
        say(self.export_note, "")
        lay.addWidget(self.export_note)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)
        self.pages: dict[str, QScrollArea] = {}
        self.calc: dict[str, Any] = {}
        for key, title in (("summary", "Result"), ("studies", "Studies"), ("compare", "Comparisons")):
            sc = QScrollArea()
            sc.setWidgetResizable(True)
            self.pages[key] = sc
            self.tabs.addTab(sc, title)
        self.plots = {k: PlotTab(k) for k in A.PLOTS}
        for k, w in self.plots.items():
            self.tabs.addTab(w, A.PLOTS[k])
        ew = QWidget()
        el = QVBoxLayout(ew)
        self.level = combo("Level of the explanation", A.LEVELS)
        self.level.setCurrentIndex(1)
        self.level.activated.connect(lambda _i: self._explain())
        el.addWidget(self.level, 0, Qt.AlignLeft)
        self.explained = status_label("Explanation", "")
        el.addWidget(self.explained)
        el.addStretch()
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(ew)
        self.tabs.addTab(sc, "Explanation")

    def load(self) -> None:
        """Show the newest answer; keep an earlier one that the person has chosen."""
        old = self.ctl.history()
        now = self.ctl.result()
        keep = self.result if self.result is not None and self.result in old and self.chosen else now
        self.which.clear()
        for r in old:
            st = self.ctl.status(r)
            text = {"current": "current", "stale": "out of date", "unfitted": "no result"}[st.state]
            self.which.addItem(f"{str(r.created_at)[:16].replace('T', ' ')}, {text}", r.id)
        for w in (self.which, self.which_head):
            w.setVisible(len(old) > 1)
        self._render(keep)

    def _show(self, rid: str) -> None:
        r = next((x for x in self.ctl.history() if x.id == rid), None)
        self.chosen = r is not self.ctl.result()
        self._render(r)

    def _banner(self, r: Any) -> None:
        kind, text = "metaBox", ""
        if r is None:
            ck, _ref = self.ctl.check()
            text = ("No result yet. " + ("You see the studies only; nothing is pooled." if ck is not None else
                                         "Finish the earlier steps, then run the analysis."))
        else:
            st = self.ctl.status(r)
            why = "; ".join(st.reasons)
            if st.state == "current":
                kind, text = "metaCurrent", "Current result. It belongs to the present definition and data."
            elif st.state == "stale":
                kind = "metaStale"
                text = f"OUT OF DATE: {why}. These numbers are from an earlier analysis. Run it again for a current result."
            else:
                ref = (self.contract or {}).get("refusal") or {}
                kind = "metaStale"
                text = f"NO RESULT: {why}" + (f" ({ref['detail']})" if ref.get("detail") else "") + "." + (
                    f" You can: {ref['alternative']}." if ref.get("alternative") else "")
        self.banner.setObjectName(kind)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        say(self.banner, text, announce=True)

    def _render(self, r: Any) -> None:
        self.result = r
        if r is not None:
            self.which.setCurrentIndex(max(0, self.which.findData(r.id)))
        ck, _ref = self.ctl.check()
        self.contract = ((r.values or {}).get("meta") if r is not None else
                         E.contract_base(self.ctl.dataset, ck) if ck is not None else None)
        self._banner(r)
        current = r is not None and self.ctl.status(r).current
        self.export.setVisible(r is not None)
        self.export.setEnabled(current)
        self.export.setToolTip("" if current else "Only a current result can be exported.")
        self.export.setAccessibleDescription(self.export.toolTip())
        say(self.export_note, "")
        c = self.contract
        full = c is not None and "studies" in c
        tables = R.tables(c) if full else []
        self.tables, self.calc = [], {}
        has = c is not None and c["state"] in ("fitted", "single")
        head: list[tuple[str, str]] = []
        if has:
            lines = summary(c)
            head = [("big", lines[0]), ("", "\n".join(lines[1:]))]
            warn = R.warnings_of(c)
            if warn:
                head.append(("metaBox", "Please note:\n" + "\n".join(f"• {w}" for w in warn)))
        elif r is not None:
            head = [("", "There are no pooled numbers. The studies are in the next tab.")]
        self._fill("summary", head, [t for t in tables if t.name not in (*STUDY_TABLES, *COMPARE_TABLES)])
        self._fill("studies", [("guide", "Select a study to see how its numbers were calculated.")] if full else [],
                   [t for t in tables if t.name in STUDY_TABLES], "Study effects")
        cmp_ = [t for t in tables if t.name in COMPARE_TABLES]
        self._fill("compare", [("guide", "These analyses show how much the result depends on a method or on single studies. They do "
                                "not replace the main result." if cmp_ else "There are no comparisons in this result. You can "
                                "choose them in the Specify step.")], cmp_, "Leave-one-out", button=True)
        for i, key in enumerate(("summary", "studies", "compare")):
            self.tabs.setTabVisible(i, full if key == "studies" else has or (key == "summary" and r is not None))
        cont = full and c["synthesis"]["moderator_type"] == "continuous"
        for k, w in self.plots.items():
            i = self.tabs.indexOf(w)
            self.tabs.setTabVisible(i, full and bool(c["counts"]["k"]) and (k != "bubble" or cont))
            w.set_contract(c if full else None)
        self.tabs.setTabVisible(self.tabs.count() - 1, has)
        self._explain()

    def _fill(self, key: str, head: list[tuple[str, str]], tables: list[Any], calc_after: str = "", button: bool = False) -> None:
        body = QWidget()
        bl = QVBoxLayout(body)
        for kind, text in head:
            w = label(text, "" if kind == "big" else kind)
            if kind == "big":
                w.setObjectName("metaBig")
                w.setAccessibleName("Main result")
            bl.addWidget(w)
        for t in tables:
            tw = ResultTable(t)
            self.tables.append(t)
            bl.addWidget(tw)
            if "row" in t.columns:
                tw.row_chosen.connect(self.show_study)
            if t.name == calc_after:
                self.calc[key] = status_label("Calculation of the selected study")
                say(self.calc[key], "")
                bl.addWidget(self.calc[key])
        if button:
            b = QPushButton("Compare without some studies…")
            b.setAccessibleDescription("Opens the Specify step. The main analysis stays as it is.")
            b.clicked.connect(lambda: self.go_to.emit("Specify"))
            bl.addWidget(b, 0, Qt.AlignLeft)
        bl.addStretch()
        old = self.pages[key].takeWidget()
        if old is not None:
            old.deleteLater()
        self.pages[key].setWidget(body)

    def show_study(self, row: int) -> None:
        """Explain one study of the shown result. Nothing is left out by this."""
        c = self.contract
        d = next((x for x in (c or {}).get("studies", []) if x["row"] == row), None)
        if d is None:
            return
        s = Synthesis.from_dict(c["synthesis"])
        lines = W.formula(s, study_row(d))
        if d.get("weight") is not None:
            how = ("from the original counts" if s.model == "mh" else "1 / (variance + τ²)" if s.model == "random"
                   else "1 / variance")
            lines.append(f"Weight: {how} = {W.num(d['weight_raw'])}, which is {100 * d['weight']:.1f}% of all weights")
        for w in self.calc.values():
            say(w, "\n".join(lines))

    def _explain(self) -> None:
        c = self.contract
        if c is not None and c["state"] in ("fitted", "single"):
            self.explained.setText("\n\n".join(A.explain(c, self.level.currentData())))
        else:
            self.explained.setText("")

    def _export(self) -> None:
        from ...analysis.meta.refusals import MetaRefused
        from ...export import exporters
        from ..isolation import capture, still

        r, ctx = self.result, capture(self.ctl.state)
        try:
            S.export_guard(self.ctl.state.project, [r])
        except MetaRefused as e:
            say(self.export_note, f"Not exported. {e.reason}: {e.detail}.", announce=True)
            return
        folder = QFileDialog.getExistingDirectory(self, "Folder for the export")
        if not folder:
            return
        if not still(self.ctl.state, ctx):
            say(self.export_note, "Not exported. The project changed while the dialog was open.", announce=True)
            return
        try:
            paths = exporters.export(self.ctl.state.project, [r.id], folder, {"xlsx"})
        except Exception as e:  # noqa: BLE001 - shown
            say(self.export_note, f"Not exported. {e}", announce=True)
            return
        say(self.export_note, f"Exported {len(paths)} files to {folder}", announce=True)
