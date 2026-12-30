"""Step 6, Interpret: the result of the selected synthesis, always with its state. Every number comes from the result contract."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget)

from ...analysis.meta import check as CK
from ...analysis.meta import engine as E
from ...analysis.meta import report as R
from ...analysis.meta import state as S
from ...analysis.meta.model import MEASURE_NAMES, Synthesis
from . import adapters as A
from . import wording as W
from .parts import Panel, combo, label, say, status_label
from .plots import PlotTab
from .tables import ResultTable

STUDY_TABLES = ("Study effects", "Standard errors from intervals", "Rows not in the analysis",
                "Notes from the check", "Study counts")
COMPARE_TABLES = ("Comparison analyses", "Leave-one-out")


def study_row(d: dict[str, Any]) -> CK.Row:
    return CK.Row(**{k: d[k] for k in CK.Row.__dataclass_fields__ if k in d})


def tau2_text(t: float) -> str:
    """As below the forest plot."""
    return f"{t:.1e}" if 0 < t < 0.0005 or t >= 1e6 else f"{t:.4f}"


def table_words(c: dict[str, Any], s: Synthesis) -> str:
    """What the table holds. Reports and groups of participants are counted only if columns name them."""
    n, rows = c["counts"], c["studies"]
    out = f"The table has {len(rows)} rows"
    named = [f"{n[key]} {text}" for role, key, text in (("report", "reports", "reports"), ("cohort", "cohorts",
                                                        "groups of participants")) if s.columns.get(role)]
    out += (" from " + " and ".join(named) if named else "") + "."
    local = {x.name for x in s.local_arms}
    for role, text in (("arm_c", "comparison group"), ("arm_t", "intervention group")):
        ids = [CK.arm_key(x["ids"].get(role, "")) for x in rows]
        shared = sum(1 for i in ids if i and i not in local and ids.count(i) > 1)
        if shared:
            out += f" {shared} rows share a {text} with another row."
    t, u = ({CK.arm_key(x["ids"].get(role, "")) for x in rows} - {"", *local} for role in ("arm_t", "arm_c"))
    if t & u:
        out += f" {len(t & u)} {'group is' if len(t & u) == 1 else 'groups are'} an intervention in one row and a comparison in another."
    return out


def summary(c: dict[str, Any]) -> list[str]:
    """The main result in sentences."""
    s = Synthesis.from_dict(c["synthesis"])
    name, pct = MEASURE_NAMES[s.measure], f"{100 * s.level:g}%"
    x = c["single"] if c["state"] == "single" else c["main"]
    f = W.result_texts(c)
    out = [f"{name[0].upper()}{name[1:]}: {f(x, 'estimate')} [{f(x, 'low')}, {f(x, 'high')}], {pct} confidence interval"]
    if c["state"] == "single":
        return out + ["This is the result of one study. Nothing was pooled.", W.estimand(s)]
    inside = x["low"] <= 0 <= x["high"]
    out.append(f"The interval {'includes' if inside else 'does not include'} {c['null']:g}, the value for no difference.")
    out.append(W.estimand(s))
    out.append(f"Studies in the analysis: {c['counts']['k']}. {table_words(c, s)} "
               f"Model: {W.low(W.MODEL_TEXT[s.model][0])}. Interval: "
               + (W.low(W.TEST_TEXT[s.test]) if s.model == "random" else "normal limits") + ".")
    p = c.get("prediction") or {}
    if "low" in p:
        out.append(f"Prediction interval: [{f(p, 'low')}, {f(p, 'high')}]. The true effect of a new, similar study is expected in this range.")
    if x.get("I2") is not None:
        out.append(f"Differences between studies: I² = {x['I2']:.1f}%"
                   + (f", τ² = {tau2_text(x['tau2'])}" if s.model == "random" else "") + ".")
    return out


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
        self.publish = QPushButton("Export for a publication…")
        self.publish.clicked.connect(self._publish)
        self.dialog: Any = None
        bar.addWidget(self.export)
        bar.addWidget(self.publish)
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
        self.plots = {k: PlotTab(k, ctl.state) for k in A.PLOTS}
        for k, w in self.plots.items():
            self.tabs.addTab(w, A.PLOTS[k])
            w.study_opened.connect(self._open_study)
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
            text = "cannot be read" if self.ctl.damaged(r) else {"current": "current", "stale": "out of date",
                                                                 "unfitted": "no result"}[st.state]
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
            elif self.ctl.damaged(r):
                kind, text = "metaStale", f"This stored result cannot be read: {why}"
            else:
                ref = (self.contract or {}).get("refusal") or {}
                kind = "metaStale"
                text = f"NO RESULT: {why}" + (f" ({ref['detail']})" if ref.get("detail") else "") + "." + (
                    f" You can: {ref['alternative']}." if ref.get("alternative") else "")
        self.banner.setObjectName(kind)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        say(self.banner, text, announce=True)

    def _unpooled(self, ck: Any) -> dict[str, Any] | None:
        """The studies without a result: from the same check, without R."""
        if ck is None:
            return None
        if ck.blocked:                           # the engine refuses before it needs a session
            return E.fit(None, self.ctl.dataset, self.ctl.syn)[0].values["meta"]
        return E.contract_base(self.ctl.dataset, ck)

    def _render(self, r: Any) -> None:
        self.result = r
        if r is not None:
            self.which.setCurrentIndex(max(0, self.which.findData(r.id)))
        ck, _ref = self.ctl.check()
        bad = r is not None and bool(self.ctl.damaged(r))
        self.contract = None if bad else (r.values or {}).get("meta") if r is not None else self._unpooled(ck)
        self._banner(r)
        self.tabs.setVisible(not bad)            # nothing of a damaged result is shown
        current = r is not None and self.ctl.status(r).current
        why = "" if current or r is None else "Export is not possible: " + "; ".join(self.ctl.status(r).reasons) + "."
        for b in (self.export, self.publish):
            b.setVisible(r is not None)
            b.setEnabled(current)
            b.setToolTip(why)
            b.setAccessibleDescription(why)
        say(self.export_note, why)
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
        hidden = set() if full and c["synthesis"]["moderator_type"] == "continuous" else {"bubble"}
        if not (full and (c.get("leave_one_out") or {}).get("fits")):
            hidden.add("leave_one_out")
        st = self.ctl.status(r) if r is not None else None
        for k, w in self.plots.items():
            i = self.tabs.indexOf(w)
            self.tabs.setTabVisible(i, full and c["state"] != "not_run" and k not in hidden)
            w.set_contract(c if full else None, st.reasons if st is not None and st.state == "stale" else ())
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

    def _open_study(self, row: int) -> None:
        self.tabs.setCurrentIndex(1)
        self.show_study(row)
        w = self.calc.get("studies")
        if w is not None:
            w.setFocus()
            self.pages["studies"].ensureWidgetVisible(w)

    def _explain(self) -> None:
        c = self.contract
        if c is not None and c["state"] in ("fitted", "single"):
            self.explained.setText("\n\n".join(A.explain(c, self.level.currentData(), self.ctl.status(self.result))))
        else:
            self.explained.setText("")

    def _publish(self) -> None:
        from .export_dialog import PublicationDialog

        if self.dialog is not None and not self.dialog.busy:
            self.dialog.deleteLater()
        self.dialog = PublicationDialog(self.ctl.state, self.result, self)
        self.dialog.open()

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
