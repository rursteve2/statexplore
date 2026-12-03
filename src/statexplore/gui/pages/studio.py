"""Visualization Studio (Milestone D): raw-data plots, plots of stored analysis results, and engine comparison.

Statistical inputs (variables, plot type, interval level, bins, trend, display cap — or the stored result and panel)
define the payload; style and engine only change how the SAME payload is drawn. Generate builds the payload once
(Python, no R for raw summaries) and draws it with R in the background; a newer request makes an older drawing stale,
and a stale drawing is never shown. Nothing here fits an analysis model.
"""
from __future__ import annotations

import datetime as _dt
import json
import tempfile
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QKeySequence, QPixmap, QShortcut, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QSplitter,
    QTableView, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from ...viz import engines as E
from ...viz import payload as P
from ...viz import render as R
from ...viz import style as S
from ...viz import teach as T
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.searchable import make_searchable
from .eda import ImageView

MODES = {"raw": "Raw data", "result": "Analysis result (stored fit)", "compare": "Compare two renderers"}
ENGINE_CHOICES = {"auto": "Automatic", "ggplot2": "ggplot2", "base": "Base R graphics", "flexplot": "flexplot"}
NONE = "(none)"
PREVIEW_DPI = 110


class StudioPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.payload: P.Payload | None = None
        self._payload_key: str | None = None
        self.available: dict[str, bool] | None = None
        self.generation = 0
        self.last: dict[str, Any] = {}           # last successful drawing(s): engine, reason, drawn, problems
        self.render_calls = 0                    # instrumentation: R drawing calls (no fit is ever called)
        self._workdir = Path(tempfile.mkdtemp(prefix="sx_studio_"))
        self._loading = False

        left = QWidget()
        ll = QVBoxLayout(left)
        title = QLabel("Visualization Studio")
        title.setObjectName("pageTitle")
        ll.addWidget(title)
        intro = QLabel("Raw-data plots, plots of stored analysis results (never refitted) and side-by-side renderer "
                       "comparison. Style changes redraw the same numbers.")
        intro.setWordWrap(True)
        intro.setObjectName("hint")
        ll.addWidget(intro)

        mbox = QGroupBox("What to plot")
        mf = QFormLayout(mbox)
        self.mode = QComboBox()
        for k, v in MODES.items():
            self.mode.addItem(v, k)
        self.mode.currentIndexChanged.connect(self._mode_changed)
        mf.addRow("Mode", self.mode)
        ll.addWidget(mbox)

        self.raw_box = QGroupBox("Raw data")
        rf = QFormLayout(self.raw_box)
        self.ptype = QComboBox()
        for k, v in P.RAW_TYPES.items():
            self.ptype.addItem(v, k)
        self.ptype.currentIndexChanged.connect(self._fill_vars)
        rf.addRow("Plot type", self.ptype)
        self.role_combo: dict[str, QComboBox] = {}
        for role, label in (("x", "x variable"), ("y", "y variable"), ("group", "Colour / series by"),
                            ("panel", "Panels by")):
            c = make_searchable(QComboBox())
            c.setAccessibleName(label)
            self.role_combo[role] = c
            rf.addRow(label, c)
        self.conf = QDoubleSpinBox()
        self.conf.setRange(0.5, 0.999)
        self.conf.setDecimals(3)
        self.conf.setSingleStep(0.01)
        self.conf.setValue(0.95)
        rf.addRow("Interval level", self.conf)
        self.bins = QSpinBox()
        self.bins.setRange(0, 500)
        self.bins.setSpecialValueText("Sturges (automatic)")
        rf.addRow("Histogram bins", self.bins)
        self.trend = QCheckBox("Descriptive linear trend (a new fit of y on x only)")
        rf.addRow(self.trend)
        self.points = QCheckBox("Show raw points (box / means)")
        self.points.setChecked(True)
        rf.addRow(self.points)
        self.cap = QSpinBox()
        self.cap.setRange(100, 1_000_000)
        self.cap.setSingleStep(1000)
        self.cap.setValue(P.DISPLAY_CAP)
        self.cap.setToolTip("Display only: above this many points a deterministic random sample is drawn. Summaries, "
                            "lines and intervals always use every row.")
        rf.addRow("Display cap (points)", self.cap)
        ll.addWidget(self.raw_box)

        self.res_box = QGroupBox("Analysis result")
        sf = QFormLayout(self.res_box)
        self.result_combo = make_searchable(QComboBox())
        self.result_combo.currentIndexChanged.connect(self._fill_panels)
        self.panel_combo = QComboBox()
        sf.addRow("Result", self.result_combo)
        sf.addRow("Panel", self.panel_combo)
        self.res_note = QLabel("Only results with stored plot data are listed; they are drawn from the stored "
                               "numbers and never refitted.")
        self.res_note.setWordWrap(True)
        self.res_note.setObjectName("hint")
        sf.addRow(self.res_note)
        ll.addWidget(self.res_box)

        ebox = QGroupBox("Renderer")
        ef = QFormLayout(ebox)
        self.engine = QComboBox()
        self.engine_b = QComboBox()
        for c in (self.engine, self.engine_b):
            for k, v in ENGINE_CHOICES.items():
                c.addItem(v, k)
        self.engine_b.setCurrentIndex(self.engine_b.findData("base"))
        self.engine.currentIndexChanged.connect(self._update_engine_state)
        self.engine_b.currentIndexChanged.connect(self._update_engine_state)
        ef.addRow("Renderer", self.engine)
        self.engine_b_label = QLabel("Second renderer")
        ef.addRow(self.engine_b_label, self.engine_b)
        self.engine_note = QLabel("")
        self.engine_note.setWordWrap(True)
        self.engine_note.setObjectName("hint")
        ef.addRow(self.engine_note)
        ll.addWidget(ebox)

        ll.addWidget(self._style_box())

        brow = QHBoxLayout()
        self.gen_btn = QPushButton("Generate")
        self.gen_btn.setToolTip("Build the plot data and draw it (Ctrl+G)")
        self.gen_btn.clicked.connect(self.generate)
        QShortcut(QKeySequence("Ctrl+G"), self, activated=self.generate)
        self.export_btn = QPushButton("Export…")
        self.export_btn.clicked.connect(self.export_dialog)
        self.export_btn.setEnabled(False)
        self.save_btn = QPushButton("Save plot to project")
        self.save_btn.clicked.connect(self.save_plot)
        self.save_btn.setEnabled(False)
        for b in (self.gen_btn, self.export_btn, self.save_btn):
            brow.addWidget(b)
        ll.addLayout(brow)
        sbox = QGroupBox("Saved plots in this project")
        sl = QVBoxLayout(sbox)
        self.saved = QListWidget()
        self.saved.setMaximumHeight(120)
        self.saved.itemDoubleClicked.connect(lambda *_: self.open_saved())
        sl.addWidget(self.saved)
        srow = QHBoxLayout()
        ob = QPushButton("Open")
        ob.clicked.connect(self.open_saved)
        db = QPushButton("Remove")
        db.clicked.connect(self.remove_saved)
        srow.addWidget(ob)
        srow.addWidget(db)
        sl.addLayout(srow)
        ll.addWidget(sbox)
        ll.addStretch()

        # ---- right: tabs ----
        self.tabs = QTabWidget()
        prev = QWidget()
        pl = QVBoxLayout(prev)
        self.status = QLabel("Choose what to plot and press Generate.")
        self.status.setWordWrap(True)
        pl.addWidget(self.status)
        imgs = QSplitter(Qt.Horizontal)
        self.view_a = ImageView("")
        self.view_b = ImageView("")
        self.cap_a, self.cap_b = QLabel(""), QLabel("")
        for v, c in ((self.view_a, self.cap_a), (self.view_b, self.cap_b)):
            box = QWidget()
            bl = QVBoxLayout(box)
            c.setWordWrap(True)
            c.setObjectName("hint")
            bl.addWidget(c)
            bl.addWidget(v, 1)
            imgs.addWidget(box)
        self.box_b = imgs.widget(1)
        self.box_b.setVisible(False)
        pl.addWidget(imgs, 1)
        self.tabs.addTab(prev, "Preview")
        self.table = QTableView()
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setSortingEnabled(True)
        tw = QWidget()
        tl = QVBoxLayout(tw)
        self.table_note = QLabel("")
        self.table_note.setWordWrap(True)
        tl.addWidget(self.table_note)
        tl.addWidget(self.table, 1)
        cb = QPushButton("Copy selected rows")
        cb.clicked.connect(self.copy_rows)
        tl.addWidget(cb)
        self.tabs.addTab(tw, "Plot data")
        self.teach = QTextBrowser()
        self.tabs.addTab(self.teach, "Teaching")
        self.code = QPlainTextEdit()
        self.code.setReadOnly(True)
        self.tabs.addTab(self.code, "R code")
        self.audit = QPlainTextEdit()
        self.audit.setReadOnly(True)
        self.tabs.addTab(self.audit, "Audit")

        split = QSplitter(Qt.Horizontal)
        split.addWidget(section_scroll(left, 380))
        split.addWidget(self.tabs)
        split.setStretchFactor(1, 1)
        split.setSizes([430, 900])
        lay = QVBoxLayout(self)
        lay.addWidget(split)

        self._restyle = QTimer(self)
        self._restyle.setSingleShot(True)
        self._restyle.setInterval(600)
        self._restyle.timeout.connect(self._style_changed_redraw)
        state.project_changed.connect(self.refresh)
        state.metadata_changed.connect(self.refresh)
        state.result_added.connect(lambda _r: self._fill_results())
        self.refresh()
        self._mode_changed()

    # ---- style controls ---------------------------------------------------------------------------------------------
    def _style_box(self) -> QGroupBox:
        box = QGroupBox("Style (presentation only — never changes the numbers)")
        f = QFormLayout(box)
        self.preset = QComboBox()
        self.preset.addItem("(choose a preset)", "")
        for k in S.PRESETS:
            self.preset.addItem(k.capitalize(), k)
        self.preset.activated.connect(self._apply_preset)
        f.addRow("Preset", self.preset)
        self.st: dict[str, QWidget] = {}
        for key, label in (("title", "Title"), ("subtitle", "Subtitle"), ("caption", "Caption"), ("xlab", "x label"),
                           ("ylab", "y label")):
            e = QLineEdit()
            e.setPlaceholderText("automatic")
            e.setMaxLength(300)
            self.st[key] = e
            f.addRow(label, e)
        for key, label, items in (("theme", "Theme", S.THEMES), ("palette", "Palette", tuple(S.PALETTES)),
                                  ("font", "Font", S.FONTS), ("legend", "Legend", S.LEGEND_POSITIONS),
                                  ("units", "Size units", S.UNITS)):
            c = QComboBox()
            for it in items:
                c.addItem(it, it)
            self.st[key] = c
            f.addRow(label, c)
        for key, label, lo, hi, step, dec in (("base_size", "Text size", 6, 30, 1, 0), ("point_size", "Point size", 0.2, 8, 0.2, 1),
                                              ("point_alpha", "Point opacity", 0.05, 1, 0.05, 2),
                                              ("line_width", "Line width", 0.2, 5, 0.1, 1),
                                              ("ribbon_alpha", "Band opacity", 0, 1, 0.05, 2),
                                              ("width", "Width", 1, 40, 0.5, 1), ("height", "Height", 1, 40, 0.5, 1)):
            sp = QDoubleSpinBox()
            sp.setRange(lo, hi)
            sp.setSingleStep(step)
            sp.setDecimals(dec)
            self.st[key] = sp
            f.addRow(label, sp)
        dpi = QComboBox()
        for d in (300, 600, 150, 72):
            dpi.addItem(f"{d} dpi", d)
        self.st["dpi"] = dpi
        f.addRow("Export resolution", dpi)
        for key, label in (("show_intervals", "Show intervals / bands"), ("show_raw", "Show raw observations"),
                           ("grid", "Grid lines")):
            cb = QCheckBox(label)
            self.st[key] = cb
            f.addRow(cb)
        for key, label in (("xlim", "Zoom x (min, max)"), ("ylim", "Zoom y (min, max)")):
            e = QLineEdit()
            e.setPlaceholderText("full range")
            e.setToolTip("Zooms the view only; no data are removed and nothing is recomputed.")
            self.st[key] = e
            f.addRow(label, e)
        self.auto_redraw = QCheckBox("Redraw automatically after a style change")
        self.auto_redraw.setChecked(True)
        f.addRow(self.auto_redraw)
        row = QHBoxLayout()
        for text, slot in (("Save as my default", self.save_global), ("Save as project default", self.save_project),
                           ("Reset to defaults", self.reset_style)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            row.addWidget(b)
        f.addRow(row)
        for w in self.st.values():
            for sig in ("textEdited", "activated", "valueChanged", "toggled"):
                s = getattr(w, sig, None)
                if s is not None:
                    try:
                        s.connect(lambda *_: (not self._loading) and self._restyle.start())
                    except (TypeError, RuntimeError):
                        pass
        return box

    def _inherited(self) -> dict[str, Any]:
        glob = self.state.settings.value("viz/style", "")
        proj = ((self.state.project.settings.get("viz") or {}).get("style") if self.state.project else None)
        return S.effective(glob, proj)

    def set_style(self, s: dict[str, Any]) -> None:
        self._loading = True
        try:
            for k, w in self.st.items():
                v = s.get(k)
                if isinstance(w, QLineEdit):
                    if k in ("xlim", "ylim"):
                        w.setText("" if not v else f"{v[0]:g}, {v[1]:g}")
                    else:
                        w.setText(v or "")
                elif isinstance(w, QComboBox):
                    i = w.findData(v)
                    if i >= 0:
                        w.setCurrentIndex(i)
                elif isinstance(w, QDoubleSpinBox):
                    w.setValue(float(v))
                elif isinstance(w, QCheckBox):
                    w.setChecked(bool(v))
        finally:
            self._loading = False

    def style_values(self) -> dict[str, Any]:
        """The style shown in the controls (validated; StyleError on an invalid entry)."""
        out: dict[str, Any] = {}
        for k, w in self.st.items():
            if isinstance(w, QLineEdit):
                t = w.text().strip()
                if k in ("xlim", "ylim"):
                    if not t:
                        out[k] = None
                    else:
                        try:
                            a, b = (float(x) for x in t.replace(";", ",").split(","))
                        except ValueError:
                            raise S.StyleError(f"{k}: write two numbers, for example 0, 10") from None
                        out[k] = [a, b]
                else:
                    out[k] = t or None
            elif isinstance(w, QComboBox):
                out[k] = w.currentData()
            elif isinstance(w, QDoubleSpinBox):
                out[k] = w.value()
            elif isinstance(w, QCheckBox):
                out[k] = w.isChecked()
        return S.effective(plot=S.validate(out))

    def overrides(self) -> dict[str, Any]:
        """Plot-level overrides: the shown values that differ from the inherited (global < project) style."""
        base = self._inherited()
        cur = self.style_values()
        return {k: v for k, v in cur.items() if base.get(k) != v}

    def _apply_preset(self) -> None:
        name = self.preset.currentData()
        if not name:
            return
        s = self.style_values()
        s.update(S.preset(name))
        self.set_style(s)
        self.preset.setCurrentIndex(0)
        self._restyle.start()

    def save_global(self) -> None:
        try:
            s = self.style_values()
        except S.StyleError as e:
            QMessageBox.warning(self, "Style", str(e))
            return
        keep = {k: v for k, v in s.items() if k not in ("title", "subtitle", "caption", "xlab", "ylab", "xlim", "ylim")}
        self.state.settings.setValue("viz/style", json.dumps(keep))
        self.status.setText("Saved as your default style for future plots (existing saved plots keep theirs).")

    def save_project(self) -> None:
        if self.state.project is None:
            return
        try:
            s = self.style_values()
        except S.StyleError as e:
            QMessageBox.warning(self, "Style", str(e))
            return
        keep = {k: v for k, v in s.items() if k not in ("title", "subtitle", "caption", "xlab", "ylab", "xlim", "ylim")}
        self.state.project.settings.setdefault("viz", {})["style"] = keep
        self.state.dirty = True
        self.status.setText("Saved as this project's default style (it overrides your own default here).")

    def reset_style(self) -> None:
        self.set_style(self._inherited())
        self._restyle.start()

    # ---- data / results -------------------------------------------------------------------------------------------
    def refresh(self) -> None:
        self._fill_vars()
        self._fill_results()
        self._fill_saved()
        self.set_style(self._inherited())

    def _fill_vars(self) -> None:
        ds = self.state.dataset
        pt = self.ptype.currentData() or "scatter"
        req = P.requirements(pt)
        for role, c in self.role_combo.items():
            keep = c.currentData()
            c.blockSignals(True)
            c.clear()
            need = req.get(role)
            c.setEnabled(need is not None)
            if need is None:
                c.addItem("not used by this plot type", None)
                c.blockSignals(False)
                continue
            if need.startswith("optional"):
                c.addItem(NONE, None)
            if ds is not None:
                for v in ds.variables.values():
                    if v.role.value == "excluded":
                        continue
                    cat = v.is_categorical
                    if (need.endswith("categorical") and cat) or (need == "numeric" and not cat):
                        c.addItem(v.display_name if v.display_name == v.name else f"{v.display_name} ({v.name})",
                                  v.name)
            i = c.findData(keep)
            if i >= 0:
                c.setCurrentIndex(i)
            elif need == "numeric" and role == "y" and c.count() > 1:
                c.setCurrentIndex(1)
            c.blockSignals(False)
        self.bins.setEnabled(pt == "histogram")
        self.trend.setEnabled(pt == "scatter")
        self.points.setEnabled(pt in ("box", "means"))

    def _results(self) -> list:
        from ...analysis import plots as std

        p = self.state.project
        return [r for r in (p.results if p else []) if std.has_panels(r)]

    def _fill_results(self) -> None:
        keep = self.result_combo.currentData()
        self.result_combo.blockSignals(True)
        self.result_combo.clear()
        for r in self._results():
            self.result_combo.addItem(f"{r.title}  [{r.id}]", r.id)
        i = self.result_combo.findData(keep)
        if i >= 0:
            self.result_combo.setCurrentIndex(i)
        self.result_combo.blockSignals(False)
        self._fill_panels()

    def _result(self, rid: str | None):
        return next((r for r in self._results() if r.id == rid), None)

    def _fill_panels(self) -> None:
        self.panel_combo.clear()
        r = self._result(self.result_combo.currentData())
        if r is None:
            return
        for i, p in enumerate(P.fitted_payloads(r)):
            self.panel_combo.addItem(p.title or p.plot_type, i)

    def open_result(self, result) -> None:
        """Open a stored result (from a result view or AMD Visualize Model): drawn from its stored plot data."""
        self._fill_results()
        i = self.result_combo.findData(result.id)
        if i < 0:
            self.status.setText("This result has no stored plot data; it is not refitted to make one.")
            return
        self.mode.setCurrentIndex(self.mode.findData("result"))
        self.result_combo.setCurrentIndex(i)
        self.generate()

    def _mode_changed(self) -> None:
        m = self.mode.currentData()
        self.raw_box.setVisible(m in ("raw", "compare"))
        self.res_box.setVisible(m == "result")
        self.engine_b.setVisible(m == "compare")
        self.engine_b_label.setVisible(m == "compare")
        self.box_b.setVisible(m == "compare")
        self.payload = None
        self._payload_key = None
        self._update_engine_state()

    # ---- payload ------------------------------------------------------------------------------------------------------
    def raw_spec(self) -> P.RawSpec:
        g = lambda r: self.role_combo[r].currentData() if self.role_combo[r].isEnabled() else None  # noqa: E731
        return P.RawSpec(plot_type=self.ptype.currentData(), x=g("x"), y=g("y"), group=g("group"), panel=g("panel"),
                         conf=round(self.conf.value(), 6), bins=self.bins.value() or None,
                         trend=self.trend.isChecked() and self.trend.isEnabled(),
                         show_points=self.points.isChecked(), cap=self.cap.value())

    def _key(self) -> str:
        if self.mode.currentData() == "result":
            return json.dumps(["result", self.result_combo.currentData(), self.panel_combo.currentData()])
        ds = self.state.dataset
        from ...core.identity import view_id

        return json.dumps(["raw", self.raw_spec().to_dict(), view_id(ds) if ds is not None else None])

    def build_payload(self) -> P.Payload:
        """The payload for the current statistical inputs (rebuilt only when they change)."""
        key = self._key()
        if self.payload is not None and key == self._payload_key:
            return self.payload
        if self.mode.currentData() == "result":
            r = self._result(self.result_combo.currentData())
            if r is None:
                raise P.PayloadError("choose a result with stored plot data")
            ps = P.fitted_payloads(r)
            i = self.panel_combo.currentData()
            if not ps or i is None:
                raise P.PayloadError("this result has no drawable panel")
            p = ps[i]
        else:
            if self.state.dataset is None:
                raise P.PayloadError("import a dataset first")
            p = P.raw_payload(self.state.dataset, self.raw_spec())
        bad = P.check(p)
        if bad:
            raise P.PayloadError("the plot data failed its checks: " + "; ".join(bad[:5]))
        self.payload, self._payload_key = p, key
        return p

    # ---- engines ------------------------------------------------------------------------------------------------------
    def _avail(self) -> dict[str, bool]:
        return self.available or {"ggplot2": True, "flexplot": False}

    def _update_engine_state(self) -> None:
        try:
            p = self.build_payload() if (self.state.dataset is not None or self.mode.currentData() == "result") else None
        except (P.PayloadError, Exception):     # noqa: BLE001 — reasons are shown at Generate
            p = None
        lines = []
        for combo in (self.engine, self.engine_b):
            model = combo.model()
            for i in range(combo.count()):
                k = combo.itemData(i)
                item = model.item(i)
                if k == "auto" or p is None:
                    item.setEnabled(True)
                    item.setToolTip("")
                    continue
                ok, why = E.compatibility(p, k, self._avail())
                item.setEnabled(ok)
                item.setToolTip(why)
        if p is not None:
            for combo in ((self.engine, self.engine_b) if self.mode.currentData() == "compare" else (self.engine,)):
                k = combo.currentData()
                if k == "auto":
                    lines.append(E.auto(p, self._avail()).reason)
                else:
                    ok, why = E.compatibility(p, k, self._avail())
                    lines.append(f"{ENGINE_CHOICES[k]}: {why}" if ok else f"{ENGINE_CHOICES[k]} is not available: {why}")
            if self.mode.currentData() == "compare":
                lines.append("Comparison draws ONE payload with two renderers; flexplot draws its own summaries, so "
                             "it is not an exact same-payload comparison.")
        self.engine_note.setText("\n".join(lines))

    def _choices(self, p: P.Payload) -> list[E.Choice]:
        reqs = [self.engine.currentData()]
        if self.mode.currentData() == "compare":
            reqs.append(self.engine_b.currentData())
        return [E.resolve(p, r, self._avail()) for r in reqs]

    # ---- generate / render ----------------------------------------------------------------------------------------
    def generate(self) -> None:
        if self.available is None:
            self.state.run_r(lambda s: s.worker.request("versions", {"packages": ["ggplot2", "flexplot"]}).result,
                             self._got_versions, lambda m: self._failed(self.generation, m))
            self.status.setText("Checking the bundled R renderers…")
            return
        try:
            p = self.build_payload()
            s = self.style_values()
            choices = self._choices(p)
        except (P.PayloadError, S.StyleError, ValueError) as e:
            self._show_error(str(e))
            return
        self.generation += 1
        gen = self.generation
        self.view_a.clear(); self.view_b.clear()
        self.view_a._pix = self.view_b._pix = None
        self.status.setText("Drawing…")
        self._fill_side_tabs(p, s, choices)
        folder = self._workdir / f"g{gen}"
        prev = dict(s, dpi=PREVIEW_DPI)

        def job(session):
            out = []
            for i, c in enumerate(choices):
                out.append(R.render(session.worker, p, prev, c.engine, folder / str(i), fmt="png", dpi=PREVIEW_DPI))
            return out

        self.render_calls += len(choices)
        self.state.run_r(job, lambda res: self._rendered(gen, p, s, choices, res),
                         lambda m: self._failed(gen, m))

    def _got_versions(self, res) -> None:
        pk = (res or {}).get("packages") or {}
        self.available = {k: v is not None for k, v in pk.items()}
        self._update_engine_state()
        self.generate()

    def _rendered(self, gen: int, p: P.Payload, s: dict[str, Any], choices: list[E.Choice], res: list) -> None:
        if gen != self.generation:
            return                                   # stale: a newer request was made
        problems = []
        for c, r in zip(choices, res):
            problems.append(R.verify_layers(p, dict(s, dpi=PREVIEW_DPI), r["drawn"]))
        views = [(self.view_a, self.cap_a), (self.view_b, self.cap_b)]
        for (v, cap), c, r, bad in zip(views, choices, res, problems):
            v.set_image(QPixmap(str(r["file"])))
            cap.setText(f"{ENGINE_CHOICES[c.engine]} — {c.reason}" + ("" if not bad else
                        "  ⚠ CHECK FAILED: " + "; ".join(bad[:3])))
        self.last = {"payload": p, "style": s, "choices": choices, "results": res, "problems": problems}
        n_full, n_plot = p.n_full(), p.n_plotted()
        msg = f"Drawn. Payload {p.payload_id[:12]} — {p.title}."
        if n_full is not None:
            msg += f" Points: {n_plot:,} drawn of {n_full:,}."
        if any(problems):
            msg += " A drawn layer does not match the plot data (see Audit)."
        self.status.setText(msg)
        self.export_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self._fill_audit()
        for r in res:
            for w in r["warnings"]:
                self.status.setText(self.status.text() + f"\nR: {w}")

    def _failed(self, gen: int, msg: str) -> None:
        if gen != self.generation:
            return
        self._show_error(msg)

    def _show_error(self, msg: str) -> None:
        self.view_a.clear(); self.view_b.clear()
        self.view_a._pix = self.view_b._pix = None
        self.export_btn.setEnabled(False)
        self.status.setText("Not drawn: " + msg)

    def _style_changed_redraw(self) -> None:
        if self.auto_redraw.isChecked() and self.last and self.payload is not None and \
                self._payload_key == self._key():
            self.generate()

    # ---- side tabs ----------------------------------------------------------------------------------------------------
    def _fill_side_tabs(self, p: P.Payload, s: dict[str, Any], choices: list[E.Choice]) -> None:
        t = p.table()
        model = QStandardItemModel(len(t), len(t.columns) + 1)
        model.setHorizontalHeaderLabels(list(t.columns) + ["layer description"])
        labels = {ly.id: ly.label for ly in p.layers}
        for i, row in enumerate(t.itertuples(index=False)):
            for j, v in enumerate(row):
                it = QStandardItem("" if v is None or v != v else (f"{v:.10g}" if isinstance(v, float) else str(v)))
                if isinstance(v, (int, float)) and v == v:
                    it.setData(float(v), Qt.UserRole)
                model.setItem(i, j, it)
            model.setItem(i, len(t.columns), QStandardItem(labels.get(row[0], "")))
        model.setSortRole(Qt.UserRole)
        self.table.setModel(model)
        priv = (" Contains row-level values (raw points): copying or exporting them shares individual rows."
                if any(ly.role == "raw" for ly in p.layers) else "")
        self.table_note.setText(f"{len(t):,} drawn elements of payload {p.payload_id[:12]}. Numbers are the exact "
                                f"values drawn (shown to 10 significant digits; copy gives full precision).{priv}")
        self.teach.setHtml(T.explain(p, choices[0].engine))
        csv = "plot_data.csv"
        code = "\n\n".join(f"# ---- {ENGINE_CHOICES[c.engine]} ----\n" + R.replay_script(p, s, c.engine, "png")
                           for c in choices)
        self.code.setPlainText(f"# Renderer replay: run with the export folder (figure + {csv}) as the working "
                               "directory.\n# The numbers come from the payload; the script fits nothing.\n\n" + code)

    def _fill_audit(self) -> None:
        if not self.last:
            return
        p, s = self.last["payload"], self.last["style"]
        L = [f"payload schema      {P.SCHEMA}", f"payload id          {p.payload_id}",
             f"mode / type         {p.mode} / {p.plot_type}", f"source              {json.dumps(p.source)}",
             f"spec                {json.dumps(p.spec)}", f"scale               {p.scale}",
             f"interval            {p.interval}", f"n full / plotted    {p.n_full()} / {p.n_plotted()}",
             f"display cap seed    {p.seed}"]
        for c, r, bad in zip(self.last["choices"], self.last["results"], self.last["problems"]):
            L += [f"engine              requested {self.engine.currentData()} → effective {c.engine}",
                  f"  reason            {c.reason}",
                  f"  presentation id   {S.presentation_id(s, c.engine)}",
                  f"  versions          {json.dumps(r['versions'])}",
                  f"  layer check       {'OK: every drawn coordinate equals the payload' if not bad and c.engine != 'flexplot' else ('flexplot: its own summaries (not compared)' if c.engine == 'flexplot' else '; '.join(bad))}"]
        L.append(f"R drawing calls     {self.render_calls} (model fits: none — the Studio never fits a model)")
        self.audit.setPlainText("\n".join(L))

    def copy_rows(self) -> None:
        """Copy the selected rows of the plot-data table (full precision; text cells neutralized for spreadsheets)."""
        from ...export.safe_text import neutralize

        model = self.table.model()
        if model is None:
            return
        rows = sorted({i.row() for i in self.table.selectionModel().selectedIndexes()})
        lines = ["\t".join(model.horizontalHeaderItem(j).text() for j in range(model.columnCount()))]
        for r in rows:
            cells = []
            for j in range(model.columnCount()):
                it = model.item(r, j)
                v = it.data(Qt.UserRole) if it is not None else None
                cells.append(repr(v) if isinstance(v, float) else neutralize(it.text() if it is not None else ""))
            lines.append("\t".join(cells))
        QGuiApplication.clipboard().setText("\n".join(lines) + "\n")

    # ---- export -------------------------------------------------------------------------------------------------------
    def export_dialog(self) -> None:
        from PySide6.QtWidgets import QDialog, QDialogButtonBox

        if not self.last:
            return
        p, s = self.last["payload"], self.last["style"]
        dlg = QDialog(self)
        dlg.setWindowTitle("Export figure")
        f = QFormLayout(dlg)
        fmt = QComboBox()
        for k, v in R.FORMATS.items():
            fmt.addItem(v, k)
        dpi = QComboBox()
        for d in (300, 600):
            dpi.addItem(f"{d} dpi", d)
        dpi.setCurrentIndex(max(0, dpi.findData(s["dpi"])))
        data = QCheckBox("Also write the plot data table (plot_data.csv) so the R script can replay the figure")
        consent = QCheckBox("I consent: the plot data contains individual rows (raw points)")
        consent.setVisible(any(ly.role == "raw" for ly in p.layers))
        f.addRow("Format", fmt)
        f.addRow("Resolution (raster)", dpi)
        f.addRow(data)
        f.addRow(consent)
        note = QLabel("A new folder is created with the figure, the R replay script and a manifest with SHA-256 "
                      "checksums. A figure of raw points can itself show individual rows.")
        note.setWordWrap(True)
        f.addRow(note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        f.addRow(bb)
        if dlg.exec() != QDialog.Accepted:
            return
        parent = QFileDialog.getExistingDirectory(self, "Choose where to create the export folder")
        if not parent:
            return
        c = self.last["choices"][0]
        args = dict(dpi=dpi.currentData(), include_data=data.isChecked(), consent=consent.isChecked(),
                    reason=c.reason)
        from ...viz import export as X

        self.state.run_r(lambda ses: X.export(ses.worker, p, s, c.engine, Path(parent), fmt.currentData(), **args),
                         self._exported, lambda m: QMessageBox.warning(self, "Export failed", m))

    def _exported(self, out) -> None:
        msg = f"Exported to {out['folder']}"
        if out["problems"]:
            msg += "\nFile check: " + "; ".join(out["problems"])
        QMessageBox.information(self, "Export", msg)

    # ---- saved plots ------------------------------------------------------------------------------------------------------
    def _saved_list(self) -> list[dict[str, Any]]:
        p = self.state.project
        return (p.settings.get("viz") or {}).get("saved", []) if p else []

    def _fill_saved(self) -> None:
        self.saved.clear()
        for sp in self._saved_list():
            self.saved.addItem(f"{sp.get('name')}  ({sp.get('mode')}, {sp.get('engine')}, {sp.get('created')})")

    def save_plot(self) -> None:
        if not self.last or self.state.project is None:
            return
        name, ok = QInputDialog.getText(self, "Save plot", "Name:", text=self.last["payload"].title or "plot")
        if not ok or not name.strip():
            return
        p = self.last["payload"]
        rec = {"schema": 1, "name": name.strip()[:120], "mode": self.mode.currentData(),
               "engine": self.engine.currentData(), "engine_b": self.engine_b.currentData(),
               "overrides": self.overrides(), "payload_id": p.payload_id,
               "created": _dt.datetime.now().isoformat(timespec="seconds")}
        if p.mode == "raw":
            rec["raw_spec"] = self.raw_spec().to_dict()
        else:
            rec["result_id"] = self.result_combo.currentData()
            rec["panel"] = self.panel_combo.currentData()
        self.state.project.settings.setdefault("viz", {}).setdefault("saved", []).append(rec)
        self.state.dirty = True
        self._fill_saved()

    def open_saved(self) -> None:
        i = self.saved.currentRow()
        lst = self._saved_list()
        if not 0 <= i < len(lst):
            return
        rec = lst[i]
        self.mode.setCurrentIndex(max(0, self.mode.findData(rec.get("mode"))))
        if rec.get("raw_spec"):
            rs = P.RawSpec.from_dict(rec["raw_spec"])
            self.ptype.setCurrentIndex(max(0, self.ptype.findData(rs.plot_type)))
            self._fill_vars()
            for role in ("x", "y", "group", "panel"):
                c = self.role_combo[role]
                j = c.findData(getattr(rs, role))
                if j >= 0:
                    c.setCurrentIndex(j)
            self.conf.setValue(rs.conf)
            self.bins.setValue(rs.bins or 0)
            self.trend.setChecked(rs.trend)
            self.points.setChecked(rs.show_points)
            self.cap.setValue(rs.cap)
        else:
            self._fill_results()
            self.result_combo.setCurrentIndex(max(0, self.result_combo.findData(rec.get("result_id"))))
            self.panel_combo.setCurrentIndex(max(0, self.panel_combo.findData(rec.get("panel"))))
        for combo, k in ((self.engine, "engine"), (self.engine_b, "engine_b")):
            combo.setCurrentIndex(max(0, combo.findData(rec.get(k))))
        s = self._inherited()
        s.update(S.lenient(rec.get("overrides")))
        self.set_style(s)
        try:
            p = self.build_payload()
        except P.PayloadError as e:
            self._show_error(f"the saved plot cannot be rebuilt: {e}")
            return
        if p.payload_id != rec.get("payload_id"):
            QMessageBox.information(self, "Saved plot", "The data or result behind this saved plot has changed since "
                                    "it was saved: the plot data now differ (saved payload "
                                    f"{str(rec.get('payload_id'))[:12]}, now {p.payload_id[:12]}). The plot is drawn "
                                    "from the CURRENT data.")
        self.generate()

    def remove_saved(self) -> None:
        i = self.saved.currentRow()
        lst = self._saved_list()
        if 0 <= i < len(lst):
            del lst[i]
            self.state.dirty = True
            self._fill_saved()

