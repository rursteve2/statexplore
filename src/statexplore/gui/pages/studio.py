"""Visualization Studio (Milestone D): raw-data plots, plots of stored analysis results, and engine comparison.

Statistical inputs (variables, plot type, interval level, bins, trend, display cap — or the stored result and panel)
define the payload; style and engine only change how the SAME payload is drawn. Generate builds the payload once
(Python, no R for raw summaries) and draws it with R in the background; a newer request makes an older drawing stale,
and a stale drawing is never shown. Nothing here fits an analysis model.

EXT-A4-16: every drawing is a SNAPSHOT (project, data view, result / table identity, payload id, style, engines).
Export and Save act only on a snapshot that is still current; any change of project, data, result, plot settings or
style makes it stale (actions are refused until it is redrawn), and a change of project or data also discards
in-flight drawings. EXT-A4-17: preview files live in one private folder; only the folder of the drawing on screen is
kept, every other one is deleted after a render, a failure, a stale result, a project change and at exit.
"""
from __future__ import annotations

import datetime as _dt
import json
import shutil
import tempfile
import uuid
import weakref
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QKeySequence, QPixmap, QShortcut, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
    QPushButton, QSpinBox, QSplitter, QTableView, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from ...viz import engines as E
from ...viz import payload as P
from ...viz import render as R
from ...viz import style as S
from ...viz import teach as T
from ..state import AppState
from ..widgets.layout import section_scroll
from ..widgets.plot_preview import PlotView
from ..widgets.searchable import make_searchable
from ..teach_link import LessonRequest, learn_button, result_request  # v1.5 Teaching Studio 2.0

MODES = {"raw": "Raw data", "result": "Analysis result (stored fit)", "compare": "Compare two renderers",
         "models": "Compare models (stored fits)"}
ENGINE_CHOICES = {"auto": "Automatic", "ggplot2": "ggplot2", "base": "Base R graphics", "flexplot": "flexplot"}
NONE = "(none)"
PREVIEW_DPI = 110
GRID = "grid"                                    # panel_combo data of the editable prediction grid (REQ-10)
RECENT_MAX = 10                                  # REQ-06: recent plots kept per project


def _clip_cell(value) -> str:
    """A spreadsheet-safe clipboard cell (EXT-A4-19 / EXT-A3-02): the shared writer of export/safe_text (formula starts
    protected, tabs / line breaks inside a cell flattened so it stays ONE cell, numbers exact)."""
    from ...export.safe_text import cell_text

    return cell_text(value, flatten=True)


VERSIONS_STATUS = "Checking the bundled R renderers…"
GRID_STATUS = "Computing the prediction grid from the stored fit…"
# v1.5 (A09, F140-QUAL-01): a requested drawing that a project / data change made stale is never dropped silently
DROPPED_STATUS = ("The drawing you asked for was not made: {why} while R was preparing it. Nothing was drawn from the "
                  "previous state; press Generate (Ctrl+G) to draw it from the current project.")

class StudioPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.payload: P.Payload | None = None
        self._payload_key: str | None = None
        self.available: dict[str, Any] | None = None
        self.generation = 0
        # A09: the redraw pipeline of this page (request, versions, render, drop, failure, drawn), newest last, for
        # diagnosis of a drawing that did not appear (kit case A7 records it on a timeout)
        from collections import deque

        self.redraw_log: deque = deque(maxlen=60)
        self._last_invalidation = ""
        self.last: dict[str, Any] = {}           # the current SNAPSHOT: payload, style, choices, results, problems
        self.render_calls = 0                    # instrumentation: R drawing calls (no fit is ever called)
        self.grid_out: dict[str, Any] | None = None     # REQ-10: last computed prediction grid (payload + effects)
        # B3 §3: the exact observed range behind the displayed default grid ends (result, focal, shown, exact)
        self._grid_default: tuple[Any, ...] | None = None
        base = getattr(state, "_workdir", None)
        self._workdir = Path(tempfile.mkdtemp(prefix="sx_studio_", dir=str(base) if base and Path(base).is_dir()
                                              else None))
        self._cleanup_final = weakref.finalize(self, shutil.rmtree, str(self._workdir), True)
        app = QApplication.instance()
        if app is not None:                          # holds only the path: safe after the page is gone
            app.aboutToQuit.connect(lambda d=str(self._workdir): shutil.rmtree(d, ignore_errors=True))
        self._loading = False

        left = QWidget()
        ll = QVBoxLayout(left)
        title = QLabel("Visualization Studio")
        title.setObjectName("pageTitle")
        ll.addWidget(title)
        intro = QLabel("Raw-data plots, plots of stored analysis results (never refitted), renderer comparison and "
                       "comparable multi-model plots. Style changes redraw the same numbers.")
        intro.setWordWrap(True)
        intro.setObjectName("hint")
        ll.addWidget(intro)

        mbox = QGroupBox("What to plot")
        mf = QFormLayout(mbox)
        self.mode = QComboBox()
        for k, v in MODES.items():
            self.mode.addItem(v, k)
        self.mode.currentIndexChanged.connect(self._mode_changed)
        mf.addRow("&Mode", self.mode)
        ll.addWidget(mbox)

        self.raw_box = QGroupBox("Raw data")
        rf = QFormLayout(self.raw_box)
        self.ptype = QComboBox()
        for k, v in P.RAW_TYPES.items():
            self.ptype.addItem(v, k)
        self.ptype.currentIndexChanged.connect(self._fill_vars)
        rf.addRow("Plot &type", self.ptype)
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
        self.bins.setToolTip("Equal-width bins; " + P.HIST_CLOSURE)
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
        self.result_combo.setAccessibleName("Result")
        self.result_combo.currentIndexChanged.connect(self._fill_panels)
        self.panel_combo = QComboBox()
        self.panel_combo.currentIndexChanged.connect(self._panel_changed)
        sf.addRow("Result", self.result_combo)
        sf.addRow("Panel", self.panel_combo)
        self.res_note = QLabel("Results with stored plot data (verified against the result before drawing) and survey "
                               "/ validation results (drawn from their stored tables) are listed; nothing is refitted.")
        self.res_note.setWordWrap(True)
        self.res_note.setObjectName("hint")
        sf.addRow(self.res_note)
        # B3-MAN-03: the editable-prediction refusal of the selected result (stable ID + reason), at result level: the
        # grid box (and its note) is only shown for an eligible result, so the reason must not live there alone
        self.pred_note = QLabel("")
        self.pred_note.setWordWrap(True)
        self.pred_note.setObjectName("hint")
        self.pred_note.setAccessibleName("Prediction grid availability")
        self.pred_note.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.pred_note.setVisible(False)
        sf.addRow(self.pred_note)
        ll.addWidget(self.res_box)

        self.grid_box = QGroupBox("Prediction grid and marginal effects (editable)")
        gf = QFormLayout(self.grid_box)
        self.grid_focal = QComboBox()          # REQ-10: the focal predictor (alias as data)
        self.grid_focal.setAccessibleName("Focal predictor")
        self.grid_focal.currentIndexChanged.connect(self._focal_changed)
        self.grid_target = QComboBox()
        self.grid_target.setAccessibleName("Prediction target")
        self.grid_target.addItem("Conditional: other predictors at the values below", "conditional")
        self.grid_target.addItem("Standardized: averaged over the analysed rows", "average")
        self.grid_target.addItem("Population-averaged (mixed / MMRM / GEE models)", "population")   # alpha.7 (REQ-10)
        self.grid_settings = QLineEdit()
        self.grid_settings.setAccessibleName("Values of the other predictors")
        self.grid_settings.setPlaceholderText("other predictors, e.g. age = 40; group = b (defaults: mean / reference)")
        gf.addRow("Focal predictor", self.grid_focal)
        gf.addRow("Target", self.grid_target)
        gf.addRow("Other predictors", self.grid_settings)
        self.grid_from, self.grid_to = QDoubleSpinBox(), QDoubleSpinBox()
        for w in (self.grid_from, self.grid_to):
            w.setRange(-1e12, 1e12)
            w.setDecimals(6)
        self.grid_n = QSpinBox()
        self.grid_n.setRange(2, 1000)
        self.grid_n.setValue(50)
        self.grid_values = QLineEdit()
        self.grid_values.setPlaceholderText("or list values: 1, 2.5, 4 (levels of a factor: a, b)")
        self.grid_expo = QDoubleSpinBox()
        self.grid_expo.setRange(1e-9, 1e12)
        self.grid_expo.setDecimals(6)
        self.grid_expo.setValue(1.0)
        self.grid_c1, self.grid_c2 = QLineEdit(), QLineEdit()
        self.grid_c1.setPlaceholderText("from (optional)")
        self.grid_c2.setPlaceholderText("x2")
        gf.addRow("Grid from", self.grid_from)
        gf.addRow("Grid to", self.grid_to)
        gf.addRow("Grid points", self.grid_n)
        gf.addRow("Grid values", self.grid_values)
        gf.addRow("Exposure", self.grid_expo)
        # alpha.7 (REQ-10, decision 3): never a default; refused with a reason for every model but the Gaussian lm
        self.grid_pi = QCheckBox("Also a prediction interval for one new observation (Gaussian lm only)")
        self.grid_pi.setAccessibleName("Prediction interval")
        gf.addRow(self.grid_pi)
        crow = QHBoxLayout()
        crow.addWidget(self.grid_c1)
        crow.addWidget(self.grid_c2)
        gf.addRow("Contrast from → to", crow)
        self.grid_note = QLabel("")
        self.grid_note.setWordWrap(True)
        self.grid_note.setObjectName("hint")
        gf.addRow(self.grid_note)
        ll.addWidget(self.grid_box)

        self.models_box = QGroupBox("Models to compare")
        mlay = QVBoxLayout(self.models_box)
        self.models_list = QListWidget()
        self.models_list.setMaximumHeight(140)
        self.models_list.setAccessibleName("Models to compare")
        mlay.addWidget(self.models_list)
        self.models_panel = QComboBox()        # REQ-08: which comparable panel (D-07)
        self.models_panel.setAccessibleName("Panel to compare")
        self.models_panel.addItem("First common panel", None)
        from ...viz import multi as MU

        for k, v in MU.PANELS.items():
            self.models_panel.addItem(v.capitalize(), k)
        mlay.addWidget(self.models_panel)
        mnote = QLabel("Check two or more results. They are drawn together only if they have the same data (content "
                       "and view), analysed rows, response, estimand, grid, scale and interval level (checked exactly); "
                       "otherwise every reason is shown. Results on different data are never overlaid.")
        mnote.setWordWrap(True)
        mnote.setObjectName("hint")
        mlay.addWidget(mnote)
        ll.addWidget(self.models_box)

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
        ef.addRow("&Renderer", self.engine)
        self.engine_b_label = QLabel("Second renderer")
        self.engine_b_label.setBuddy(self.engine_b)
        ef.addRow(self.engine_b_label, self.engine_b)
        self.engine_note = QLabel("")
        self.engine_note.setWordWrap(True)
        self.engine_note.setObjectName("hint")
        ef.addRow(self.engine_note)
        ll.addWidget(ebox)

        ll.addWidget(self._style_box())

        brow = QHBoxLayout()
        self.gen_btn = QPushButton("&Generate")
        self.gen_btn.setToolTip("Build the plot data and draw it (Ctrl+G)")
        self.gen_btn.clicked.connect(self.generate)
        QShortcut(QKeySequence("Ctrl+G"), self, activated=self.generate)
        self.export_btn = QPushButton("&Export…")
        self.export_btn.setToolTip("Export the drawn figure (Ctrl+Shift+E)")
        self.export_btn.clicked.connect(self.export_dialog)
        self.export_btn.setEnabled(False)
        QShortcut(QKeySequence("Ctrl+Shift+E"), self, activated=lambda: self.export_btn.isEnabled()
                  and self.export_dialog())
        self.save_btn = QPushButton("&Save plot to project")
        self.save_btn.setToolTip("Save the drawn plot's settings in the project (Ctrl+Shift+S)")
        # EXT-A6-01: clicked(bool) must never reach save_plot's `name` (checked=False skipped the dialog): adapter slot
        self.save_btn.clicked.connect(self._save_clicked)
        self.save_btn.setEnabled(False)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, activated=self._save_clicked)
        self.learn_btn = learn_button(self, "Visualization Studio", self._lesson_request, ["cross:X12"])
        for b in (self.gen_btn, self.export_btn, self.save_btn, self.learn_btn):
            brow.addWidget(b)
        ll.addLayout(brow)
        sbox = QGroupBox("Saved, favourite and recent plots")
        sl = QVBoxLayout(sbox)
        self.saved_filter = QComboBox()
        for k, v in (("saved", "Saved plots"), ("favourites", "Favourites"), ("recent", "Recent plots")):
            self.saved_filter.addItem(v, k)
        self.saved_filter.setAccessibleName("Show saved, favourite or recent plots")
        from ..settings import app_settings      # REQ-06: the chosen list is a user preference (kept across sessions)

        k = self.saved_filter.findData(app_settings().value("studio/saved_filter", "saved"))
        self.saved_filter.setCurrentIndex(max(k, 0))
        self.saved_filter.currentIndexChanged.connect(
            lambda *_: app_settings().setValue("studio/saved_filter", self.saved_filter.currentData()))
        self.saved_filter.currentIndexChanged.connect(self._fill_saved)
        sl.addWidget(self.saved_filter)
        self.saved = QListWidget()
        self.saved.setMaximumHeight(140)
        self.saved.setAccessibleName("Plots")
        self.saved.setAccessibleDescription("Enter opens the plot, Delete removes it, Ctrl+D marks it as a favourite.")
        self.saved.itemActivated.connect(lambda *_: self.open_saved())
        self.saved.itemDoubleClicked.connect(lambda *_: self.open_saved())
        QShortcut(QKeySequence(Qt.Key_Delete), self.saved, activated=self.remove_saved,
                  context=Qt.WidgetShortcut)
        QShortcut(QKeySequence("Ctrl+D"), self.saved, activated=self.toggle_favourite, context=Qt.WidgetShortcut)
        sl.addWidget(self.saved)
        srow = QHBoxLayout()
        ob = QPushButton("&Open")
        ob.clicked.connect(self.open_saved)
        self.fav_btn = QPushButton("★ Favourite")
        self.fav_btn.setAccessibleName("Toggle favourite")
        self.fav_btn.clicked.connect(self.toggle_favourite)
        db = QPushButton("Remove")
        db.clicked.connect(self.remove_saved)
        for b in (ob, self.fav_btn, db):
            srow.addWidget(b)
        sl.addLayout(srow)
        from ..widgets.refusal_note import RefusalNote

        self.fav_note = RefusalNote("Favourite")      # A08: the refusal is visible, not only the button's tooltip
        sl.addWidget(self.fav_note)
        ll.addWidget(sbox)
        ll.addStretch()

        # ---- right: tabs ----
        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Studio output")
        prev = QWidget()
        pl = QVBoxLayout(prev)
        self.status = QLabel("Choose what to plot and press Generate.")
        self.status.setWordWrap(True)
        self.status.setAccessibleName("Studio status")
        pl.addWidget(self.status)
        imgs = QSplitter(Qt.Horizontal)
        self.view_a = PlotView("Plot preview (first renderer)")
        self.view_b = PlotView("Plot preview (second renderer)")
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
        zrow = QHBoxLayout()
        for text, slot, tip in (("Zoom in (+)", lambda: self._views_do("zoom_in"), "Zoom the preview in"),
                                ("Zoom out (−)", lambda: self._views_do("zoom_out"), "Zoom the preview out"),
                                ("Fit (0)", lambda: self._views_do("fit"), "Fit the whole plot in the preview")):
            b = QPushButton(text)
            b.setToolTip(tip + " (view only: nothing is redrawn or recomputed)")
            b.clicked.connect(slot)
            zrow.addWidget(b)
        zhint = QLabel("Wheel: zoom · drag: pan · hover: stored values")
        zhint.setObjectName("hint")
        zrow.addWidget(zhint, 1)
        pl.addLayout(zrow)
        self.tabs.addTab(prev, "Preview")
        self.table = QTableView()
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setSortingEnabled(True)
        self.table.setAccessibleName("Plot data table")
        tw = QWidget()
        tl = QVBoxLayout(tw)
        self.table_note = QLabel("")
        self.table_note.setWordWrap(True)
        tl.addWidget(self.table_note)
        tl.addWidget(self.table, 1)
        cb = QPushButton("&Copy selected rows")
        cb.clicked.connect(self.copy_rows)
        tl.addWidget(cb)
        self.tabs.addTab(tw, "Plot data")
        self.teach = QTextBrowser()
        self.teach.setAccessibleName("Teaching explanation")
        self.tabs.addTab(self.teach, "Teaching")
        self.code = QPlainTextEdit()
        self.code.setReadOnly(True)
        self.code.setAccessibleName("R code (renderer replay)")
        self.tabs.addTab(self.code, "R code")
        self.audit = QPlainTextEdit()
        self.audit.setReadOnly(True)
        self.audit.setAccessibleName("Audit record")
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
        state.project_changed.connect(lambda: self._invalidate("the project changed", project=True))
        state.metadata_changed.connect(lambda: self._invalidate("the data or its metadata changed"))
        state.result_added.connect(lambda _r: self._fill_results())
        for w in (self.mode, self.ptype, self.result_combo, self.panel_combo, self.engine, self.engine_b,
                  *self.role_combo.values()):
            w.currentIndexChanged.connect(lambda *_: self._update_actions())
        for w in (self.conf, self.bins, self.cap, self.grid_from, self.grid_to, self.grid_n, self.grid_expo):
            w.valueChanged.connect(lambda *_: self._update_actions())
        for w in (self.trend, self.points, self.grid_pi):
            w.toggled.connect(lambda *_: self._update_actions())
        for w in (self.grid_values, self.grid_c1, self.grid_c2, self.grid_settings):
            w.textChanged.connect(lambda *_: self._update_actions())
        for w in (self.grid_target, self.models_panel):
            w.currentIndexChanged.connect(lambda *_: self._update_actions())
        self.models_list.itemChanged.connect(lambda *_: self._update_actions())
        self.refresh()
        self._mode_changed()
        self._name_controls()

    def _name_controls(self) -> None:
        """REQ-06: every interactive control has an accessible name (its form label, text or tooltip)."""
        from PySide6.QtWidgets import QAbstractButton, QAbstractSpinBox

        for form in self.findChildren(QFormLayout):
            for i in range(form.rowCount()):
                lab = form.itemAt(i, QFormLayout.LabelRole)
                fld = form.itemAt(i, QFormLayout.FieldRole)
                if lab is None or fld is None or lab.widget() is None:
                    continue
                text = lab.widget().text().replace("&", "") if hasattr(lab.widget(), "text") else ""
                w = fld.widget()
                if w is not None and isinstance(lab.widget(), QLabel):
                    lab.widget().setBuddy(w)
                    if not w.accessibleName():
                        w.setAccessibleName(text)
                elif fld.layout() is not None:
                    for j in range(fld.layout().count()):
                        ww = fld.layout().itemAt(j).widget()
                        if ww is not None and not ww.accessibleName():
                            ww.setAccessibleName(f"{text} ({ww.placeholderText() if hasattr(ww, 'placeholderText') else j + 1})")
        for w in self.findChildren(QWidget):
            if w.accessibleName():
                continue
            if isinstance(w, QAbstractButton) and w.text():
                w.setAccessibleName(w.text().replace("&", ""))
            elif isinstance(w, (QComboBox, QAbstractSpinBox, QLineEdit)) and w.toolTip():
                w.setAccessibleName(w.toolTip())

    def _views_do(self, what: str) -> None:
        for v in (self.view_a, self.view_b):
            getattr(v, what)()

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
        """Results the Studio can draw: stored plot data (B-07) or a survey / validation table route (REQ-11)."""
        from ...analysis import plots as std
        from ...viz import tables as TB

        p = self.state.project
        from ...viz import predict as PR

        from ...viz import typed_viz as TV

        return [r for r in (p.results if p else []) if std.has_panels(r) or TB.has_table_panels(r)
                or PR.has_prediction_basis(r)      # alpha.7: ordinal / multinomial / mixed fits with a stored basis
                or TV.has_panels(r)]               # v1.6.0 (J): the new result kinds, from their verified typed records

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
        self._fill_models()

    def _fill_models(self) -> None:
        """REQ-08: results with a comparable panel (D-07), checkable (check states kept across refreshes)."""
        from ...viz import multi as MU

        keep = {self.models_list.item(i).data(Qt.UserRole) for i in range(self.models_list.count())
                if self.models_list.item(i).checkState() == Qt.Checked}
        self.models_list.blockSignals(True)
        self.models_list.clear()
        for r in self._results():
            if not MU.common_panels([r]):
                continue
            it = QListWidgetItem(f"{r.title}  [{r.id}]")
            it.setData(Qt.UserRole, r.id)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if r.id in keep else Qt.Unchecked)
            self.models_list.addItem(it)
        self.models_list.blockSignals(False)

    def checked_models(self) -> list:
        ids = [self.models_list.item(i).data(Qt.UserRole) for i in range(self.models_list.count())
               if self.models_list.item(i).checkState() == Qt.Checked]
        return [r for r in (self._result(i) for i in ids) if r is not None]

    def _result(self, rid: str | None):
        return next((r for r in self._results() if r.id == rid), None)

    def _source_payloads(self, r) -> list[P.Payload]:
        """The verified payloads of a result (EXT-A4-07: refused with PayloadError when its binding / data fail)."""
        from ...analysis import plots as std
        from ...viz import tables as TB

        from ...viz import typed_viz as TV

        if TV.has_panels(r):           # v1.6.0 (J): verified typed record of the exact result (PayloadError otherwise)
            return TV.payloads(r, self.state.project)
        return P.fitted_payloads(r) if std.has_panels(r) else TB.table_payloads(r)

    def _fill_panels(self) -> None:
        from ...viz import predict as PR

        self.panel_combo.blockSignals(True)
        self.panel_combo.clear()
        r = self._result(self.result_combo.currentData())
        self.res_note.setText("Results with stored plot data (verified against the result before drawing), survey "
                              "/ validation results (drawn from their stored tables) and the v1.6.0 results (drawn "
                              "from their verified typed records) are listed; nothing is refitted.")
        # B3-MAN-03: no reason of an earlier selection / project survives a change (set again below for THIS result)
        self.pred_note.clear()
        self.pred_note.setVisible(False)
        self.grid_note.clear()
        self._grid_default = None
        if r is not None:
            from ...analysis import plots as std
            from ...viz import tables as TB
            from ...viz import typed_viz as TV

            el = PR.assess(r)
            ok, why = el.ok, el.reason if el.ok else f"{el.reason} [{el.capability}]"
            if std.has_panels(r) or TB.has_table_panels(r) or TV.has_panels(r):
                try:
                    for i, p in enumerate(self._source_payloads(r)):
                        self.panel_combo.addItem(p.title or p.plot_type, i)
                except P.PayloadError as e:
                    self.res_note.setText(f"Not drawn: {e}")
            elif ok:                                # alpha.7: listed for its stored prediction basis only
                self.res_note.setText("This result has no stored plot panels; its prediction grid is computed from "
                                      "the prediction basis stored with the fit (nothing is refitted).")
            else:
                self.res_note.setText("This result has no stored plot panels, and its editable prediction grid is not "
                                      "available (reason below); nothing is refitted.")
            if not ok:
                self.pred_note.setText(f"Editable prediction grid not available for this result: {why}")
                self.pred_note.setVisible(True)
            if ok:
                self.panel_combo.addItem("Prediction grid and marginal effects (editable)", GRID)
                from ...analysis.plots import _names

                names = {**_names(r), **getattr(el.design, "labels", {})}
                self._loading = True
                self.grid_focal.blockSignals(True)
                self.grid_focal.clear()
                for v in el.design.variables:
                    self.grid_focal.addItem(names.get(v, v), v)
                self.grid_focal.setCurrentIndex(max(0, self.grid_focal.findData(PR.default_focal(r))))
                self.grid_focal.blockSignals(False)
                self._loading = False
                self.grid_expo.setEnabled(PR.has_offset(r))
                self._focal_changed()
            self.grid_note.setText(why if ok else f"Not available: {why}")
        self.panel_combo.blockSignals(False)
        self._panel_changed()

    def _focal_changed(self) -> None:
        """REQ-10: the grid range of a numeric focal predictor (its observed range) and the displayed defaults of the
        other predictors."""
        from ...analysis.plots import _names
        from ...viz import predict as PR

        r = self._result(self.result_combo.currentData())
        if r is None or self._loading:
            return
        el = PR.assess(r)
        focal = self.grid_focal.currentData()
        if not el.ok or focal not in el.design.variables:
            return
        obs = PR.observed_values(r, focal)
        numeric = el.design.types[focal] == "numeric"
        for w in (self.grid_from, self.grid_to, self.grid_n):
            w.setEnabled(numeric)
        self._grid_default = None
        if numeric and isinstance(obs, list) and obs:
            self._loading = True
            lo, hi = float(min(obs)), float(max(obs))
            self.grid_from.setValue(lo)
            self.grid_to.setValue(hi)
            # B3 §3: the spin boxes show 6 decimals; an unedited default requests the EXACT observed end points
            self._grid_default = (r.id, focal, self.grid_from.value(), lo, self.grid_to.value(), hi)
            self._loading = False
        names = {**_names(r), **getattr(el.design, "labels", {})}
        d = PR.default_settings(r, focal)
        self.grid_settings.setPlaceholderText("other predictors (defaults: " + "; ".join(
            f"{names.get(v, v)} = {x:.6g}" if isinstance(x, float) else f"{names.get(v, v)} = {x}"
            for v, x in d.items()) + ")" if d else "no other predictors")

    def _panel_changed(self) -> None:
        self.grid_box.setVisible(self.mode.currentData() == "result" and self.panel_combo.currentData() == GRID)
        self._update_actions()

    def _lesson_request(self):
        """Teaching Studio 2.0: a drawing of a stored result links to that result; a raw-data drawing to its plot type."""
        p = (self.last or {}).get("payload")
        if p is None:
            return None
        src = p.source or {}
        if src.get("kind") == "result" and self.state.project is not None:
            res = next((r for r in self.state.project.results if r.id == src.get("result_id")), None)
            if res is not None:
                return result_request(self, "Visualization Studio", res)
        from ...viz.payload import RAW_TYPES

        rt = getattr(p, "plot_type", "") if getattr(p, "mode", "") == "raw" else ""
        return LessonRequest("Visualization Studio", None, [f"studio:{rt}" if rt in RAW_TYPES else "studio:fitted",
                                                            "cross:X12"],
                             title="Visualization Studio", mode="surface")

    def open_result(self, result) -> None:
        """Open a stored result (from a result view, AMD Visualize Model, Survey or Validation): drawn from its
        stored plot data or tables, after verification (never refitted)."""
        self._fill_results()
        i = self.result_combo.findData(result.id)
        if i < 0:
            from ...viz import predict as PR
            from ...viz import tables as TB

            # v1.4.0 audit P3-1: a basis-kind result (ordinal / multinomial / survey) without a usable prediction basis
            # is not listed; state its prediction refusal with the stable capability id, not only "no route"
            e = PR.assess(result)
            why = TB.unavailable_reason(result) if e.ok else f"{e.reason} [{e.capability}]"
            self._refusal("This result has no stored plot data or Studio route (" + why
                          + "); it is not refitted to make one.")
            return
        self.mode.setCurrentIndex(self.mode.findData("result"))
        self.result_combo.setCurrentIndex(i)
        self.generate()

    def _mode_changed(self) -> None:
        m = self.mode.currentData()
        self.raw_box.setVisible(m in ("raw", "compare"))
        self.res_box.setVisible(m == "result")
        self.models_box.setVisible(m == "models")
        self.grid_box.setVisible(m == "result" and self.panel_combo.currentData() == GRID)
        self.engine_b.setVisible(m == "compare")
        self.engine_b_label.setVisible(m == "compare")
        self.box_b.setVisible(m == "compare")
        self.payload = None
        self._payload_key = None
        self._update_engine_state()
        self._update_actions()

    # ---- payload ------------------------------------------------------------------------------------------------------
    def raw_spec(self) -> P.RawSpec:
        g = lambda r: self.role_combo[r].currentData() if self.role_combo[r].isEnabled() else None  # noqa: E731
        return P.RawSpec(plot_type=self.ptype.currentData(), x=g("x"), y=g("y"), group=g("group"), panel=g("panel"),
                         conf=round(self.conf.value(), 6), bins=self.bins.value() or None,
                         trend=self.trend.isChecked() and self.trend.isEnabled(),
                         show_points=self.points.isChecked(), cap=self.cap.value())

    def grid_spec(self):
        """REQ-10: the edited request: focal predictor, values (explicit values win over from / to / points; a factor:
        level labels, default all levels), target, other predictors' values ("name = value; ..."), exposure,
        contrast. Validation of the values happens in viz.predict (before R)."""
        from ...analysis.plots import _names
        from ...viz import predict as PR

        r = self._result(self.result_combo.currentData())
        el = PR.assess(r) if r is not None else None
        focal = self.grid_focal.currentData()
        factor = bool(el and el.ok and el.design.types.get(focal) == "factor")
        text = self.grid_values.text().strip()

        def num(x: str, what: str) -> float:
            try:
                return float(x)
            except ValueError:
                raise P.PayloadError(f"{what}: write numbers separated by commas") from None
        if factor:
            vals = [x.strip() for x in text.replace(";", ",").split(",") if x.strip()] if text else \
                list(el.design.levels[focal])
        elif text:
            vals = [num(x, "grid values") for x in text.replace(";", ",").split(",") if x.strip()]
        else:
            a, b, n = self.grid_from.value(), self.grid_to.value(), self.grid_n.value()
            dflt = self._grid_default
            if dflt is not None and r is not None and dflt[:2] == (r.id, focal):
                # B3 §3: an end the user has not edited is the exact observed minimum / maximum (not its rounded
                # display), so the default grid never lies outside the observed range; an edited end is used as typed
                a = dflt[3] if a == dflt[2] else a
                b = dflt[5] if b == dflt[4] else b
            if not a < b:
                raise P.PayloadError("the grid's 'from' must be below 'to'")
            vals = [a + (b - a) * i / (n - 1) for i in range(n)]
            vals[-1] = b                    # B3 §3: exactly the requested end (a + (b - a) can round past it)
        c = None
        if self.grid_c1.text().strip() or self.grid_c2.text().strip():
            ends = (self.grid_c1.text().strip(), self.grid_c2.text().strip())
            c = ends if factor else tuple(num(x, "contrast") for x in ends)
        settings = {}
        alias = {v: k for k, v in ({**_names(r), **getattr(el.design, "labels", {})} if r is not None and el is not None
                                   and el.ok else {}).items()}
        for part in self.grid_settings.text().split(";"):
            if not part.strip():
                continue
            if "=" not in part:
                raise P.PayloadError("other predictors: write name = value; name = value")
            k, v = (x.strip() for x in part.split("=", 1))
            key = alias.get(k, k)
            settings[key] = v if el is not None and el.ok and el.design.types.get(key) == "factor" else \
                num(v, f"the value of {k}")
        return PR.GridSpec(values=vals, exposure=self.grid_expo.value() if self.grid_expo.isEnabled() else 1.0,
                           contrast=c, focal=focal, settings=settings, target=self.grid_target.currentData(),
                           interval="prediction" if self.grid_pi.isChecked() else "confidence")

    def _key(self) -> str:
        m = self.mode.currentData()
        if m == "result":
            extra = None
            if self.panel_combo.currentData() == GRID:
                try:
                    extra = self.grid_spec().to_dict()
                except P.PayloadError as e:
                    extra = str(e)
            return json.dumps(["result", self.result_combo.currentData(), self.panel_combo.currentData(), extra])
        if m == "models":
            return json.dumps(["models", [r.id for r in self.checked_models()], self.models_panel.currentData()])
        ds = self.state.dataset
        from ...core.identity import view_id

        return json.dumps(["raw", self.raw_spec().to_dict(), view_id(ds) if ds is not None else None])

    def _fresh_payload(self) -> P.Payload:
        """Build the payload from the CURRENT project (no cache): raises PayloadError when it cannot be drawn."""
        m = self.mode.currentData()
        if m == "result":
            r = self._result(self.result_combo.currentData())
            if r is None:
                raise P.PayloadError("choose a result with stored plot data")
            i = self.panel_combo.currentData()
            if i == GRID:
                if self.grid_out is None or self.grid_out.get("key") != self._key():
                    raise P.PayloadError("the prediction grid is computed when you press Generate")
                return self.grid_out["payload"]
            ps = self._source_payloads(r)
            if not ps or i is None or not 0 <= i < len(ps):
                raise P.PayloadError("this result has no drawable panel")
            p = ps[i]
        elif m == "models":
            from ...viz import multi as MU

            p = MU.compare_payload(self.checked_models(), self.models_panel.currentData())
        else:
            if self.state.dataset is None:
                raise P.PayloadError("import a dataset first")
            p = P.raw_payload(self.state.dataset, self.raw_spec())
        bad = P.check(p)
        if bad:
            raise P.PayloadError("the plot data failed its checks: " + "; ".join(bad[:5]))
        return p

    def build_payload(self) -> P.Payload:
        """The payload for the current statistical inputs (rebuilt only when they change)."""
        key = self._key()
        if self.payload is not None and key == self._payload_key:
            return self.payload
        p = self._fresh_payload()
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
    def _trace(self, stage: str, **kw: Any) -> None:
        import time as _t

        self.redraw_log.append({"t": round(_t.monotonic(), 3), "stage": stage, "gen": self.generation, **kw})

    def generate(self) -> None:
        self._trace("generate", available=self.available is not None)
        if self.available is None:
            # beta.2 systemic audit: the Generate that asked for the renderer versions belongs to this request; after a
            # switch / new request the versions are kept but nothing is drawn unasked
            gen, ctx = self.generation, self.state.context()
            self.state.run_r(lambda s: s.worker.request("versions", {"packages": ["ggplot2", "flexplot"]}).result,
                             lambda res: self._got_versions(res, gen, ctx), lambda m: self._failed(gen, m, None))
            self.status.setText(VERSIONS_STATUS)
            return
        if self.mode.currentData() == "result" and self.panel_combo.currentData() == GRID:
            self._generate_grid()
            return
        try:
            p = self.build_payload()
            s = self.style_values()
            choices = self._choices(p)
        except (P.PayloadError, S.StyleError, ValueError) as e:
            self._show_error(str(e))
            return
        self._start_render(p, s, choices)

    def _start_render(self, p: P.Payload, s: dict[str, Any], choices: list[E.Choice], pre=None) -> None:
        self.generation += 1
        gen = self.generation
        self._requested_gen = gen            # A09: the newest drawing the user asked for
        self.view_a.clear(); self.view_b.clear()
        self.status.setText("Drawing…")
        self._fill_side_tabs(p, s, choices)
        folder = self._workdir / f"g{gen}"
        prev = dict(s, dpi=PREVIEW_DPI)
        snap = self._snapshot(p, s, choices)

        def job(session):
            out = []
            for i, c in enumerate(choices):
                out.append(R.render(session.worker, p, prev, c.engine, folder / str(i), fmt="png", dpi=PREVIEW_DPI,
                                    viewports=True))
            return out

        self.render_calls += len(choices)
        self._trace("render_requested", payload=p.payload_id[:12])
        self.state.run_r(job, lambda res: self._rendered(gen, p, s, choices, res, snap),
                         lambda m: self._failed(gen, m, folder))

    def _generate_grid(self) -> None:
        """REQ-10: compute the edited grid in the worker from the stored fit (self-checked), then draw it."""
        from ...viz import predict as PR

        r = self._result(self.result_combo.currentData())
        try:
            if r is None:
                raise P.PayloadError("choose a result")
            spec = self.grid_spec()
            s = self.style_values()
        except (P.PayloadError, S.StyleError) as e:
            self._show_error(str(e))
            return
        key = self._key()
        self.generation += 1
        gen = self.generation
        self._requested_gen = gen            # A09
        self.status.setText(GRID_STATUS)

        def done(out) -> None:
            if gen != self.generation:
                self._answer_stale(gen)
                return
            self.grid_out = dict(out, key=key)
            self.payload, self._payload_key = out["payload"], key
            try:
                choices = self._choices(out["payload"])
            except ValueError as e:
                self._show_error(str(e))
                return
            self._start_render(out["payload"], s, choices)

        self.state.run_r(lambda ses: PR.build(ses.worker, r, spec), done, lambda m: self._failed(gen, m, None))

    # ---- snapshot (EXT-A4-16) ----------------------------------------------------------------------------------------
    def _project_token(self) -> str:
        from ...core.identity import content_id

        pr = self.state.project
        ds = self.state.dataset
        return json.dumps([id(pr), content_id(ds) if ds is not None else None])

    def _snapshot(self, p: P.Payload, s: dict[str, Any], choices: list[E.Choice]) -> dict[str, Any]:
        return {"project": self._project_token(), "key": self._key(), "mode": self.mode.currentData(),
                "payload_id": p.payload_id, "source": p.source, "style": dict(s),
                "engines": [c.engine for c in choices],
                "requested": [self.engine.currentData()] + ([self.engine_b.currentData()]
                                                            if self.mode.currentData() == "compare" else []),
                "raw_spec": self.raw_spec().to_dict() if p.mode == "raw" else None,
                "result_id": self.result_combo.currentData() if self.mode.currentData() == "result" else None,
                "panel": self.panel_combo.currentData() if self.mode.currentData() == "result" else None,
                "models": [r.id for r in self.checked_models()] if self.mode.currentData() == "models" else None,
                "grid": self.grid_out["payload"].spec.get("grid") if self.panel_combo.currentData() == GRID
                and self.grid_out else None,
                "presentation_ids": [S.presentation_id(s, c.engine) for c in choices]}

    def snapshot_problem(self, deep: bool = True) -> str:
        """'' when the drawing on screen is still exactly what the current project, data, result, settings and style
        give; otherwise why it is stale. `deep` rebuilds the payload from the current project and compares ids."""
        if not self.last:
            return "nothing has been drawn"
        snap = self.last.get("snapshot") or {}
        if snap.get("project") != self._project_token():
            return "the project or its data changed after the plot was drawn"
        if self._key() != snap.get("key"):
            return "the plot settings changed after the plot was drawn: press Generate"
        try:
            st_now = self.style_values()
        except S.StyleError as e:
            return f"the style is invalid: {e}"
        if st_now != snap.get("style"):
            return "the style changed after the plot was drawn: redraw first"
        req = [self.engine.currentData()] + ([self.engine_b.currentData()] if self.mode.currentData() == "compare"
                                             else [])
        if req != snap.get("requested"):
            return "the renderer choice changed after the plot was drawn: press Generate"
        if deep:
            try:
                p = self._fresh_payload()
            except P.PayloadError as e:
                return f"the plot can no longer be built from the project: {e}"
            if p.payload_id != snap.get("payload_id"):
                return "the data or result behind the plot changed after it was drawn"
            from ...core.data_used import out_of_date

            pr = self.state.project
            why = next((out_of_date(r, pr.dataset) for r in pr.results if r.id == (p.source or {}).get("result_id")), "") if pr is not None else ""
            if why:
                return f"{self.RESULT_LATE}{why}"
        return ""

    RESULT_LATE = "the result itself is out of date: "

    def _generate_hint(self, why: str) -> str:
        return "" if why.startswith(self.RESULT_LATE) else " Press Generate first."

    def _update_actions(self) -> None:
        if self._loading:
            return
        why = self.snapshot_problem(deep=False) if self.last else ""
        ok = bool(self.last) and not why
        self.export_btn.setEnabled(ok)
        self.save_btn.setEnabled(ok and self.state.project is not None)
        note = self._actions_note()           # A08: the reason Export / Save are refused, visible with its id
        note.reset()
        if why:
            for btn in (self.export_btn, self.save_btn):
                note.refuse("UI-STUDIO-SNAPSHOT", why, btn)
        elif ok and self.state.project is None:
            note.refuse("UI-STUDIO-NO-PROJECT", "no project is open (Export still works)", self.save_btn)

    def _actions_note(self):
        """A08: the Export / Save refusal line under their button row (created on first use)."""
        note = getattr(self, "_actions_refusal", None)
        if note is None:
            from ..widgets.refusal_note import RefusalNote, place_below

            note = self._actions_refusal = RefusalNote("Export and Save plot")
            place_below(self.export_btn, note)
        return note

    def _invalidate(self, why: str, project: bool = False) -> None:
        """A project / data change: in-flight drawings become stale, the drawing on screen is withdrawn, preview
        files are deleted (EXT-A4-16 / -17)."""
        self.generation += 1
        self._last_invalidation = why
        self._trace("invalidated", why=why)
        had = bool(self.last)
        self.last = {}
        self.payload = None
        self._payload_key = None
        self.grid_out = None
        self.view_a.clear(); self.view_b.clear()
        self.cap_a.setText(""); self.cap_b.setText("")
        # EXT-A7-03: the plot-data table, explanation, replay code and audit of the withdrawn drawing go with it
        self.table.setModel(QStandardItemModel(0, 0))
        for w in (self.table_note, self.teach, self.code, self.audit):
            w.clear()
        self._clean_previews(keep=None)
        self.refresh()
        self._update_engine_state()
        self._update_actions()
        if had:
            self.status.setText(f"The previous plot was withdrawn: {why}. Press Generate to draw it again.")

    # ---- preview files (EXT-A4-17) -----------------------------------------------------------------------------------
    def _clean_previews(self, keep: Path | None) -> None:
        if not self._workdir.is_dir():
            return
        for d in self._workdir.iterdir():
            if keep is not None and d == keep:
                continue
            shutil.rmtree(d, ignore_errors=True) if d.is_dir() else d.unlink(missing_ok=True)

    def preview_dirs(self) -> list[Path]:
        return sorted(d for d in self._workdir.iterdir()) if self._workdir.is_dir() else []

    def cleanup(self) -> None:
        """Delete every preview file (exit / page destroyed)."""
        shutil.rmtree(self._workdir, ignore_errors=True)

    def _got_versions(self, res, gen: int | None = None, ctx=None) -> None:
        try:
            self._got_versions_(res, gen, ctx)
        except Exception as e:  # noqa: BLE001 - A09: a failure after the reply is shown, never a silent stall
            self._trace("failed", where="versions reply", error=f"{type(e).__name__}: {e}")
            self._show_error(f"the drawing could not be prepared ({type(e).__name__}: {e})")

    def _got_versions_(self, res, gen: int | None = None, ctx=None) -> None:
        pk = (res or {}).get("packages") or {}
        # the installed version (a string) or False; engines.compatibility checks flexplot's pinned version
        self.available = {k: (str(v) if v is not None else False) for k, v in pk.items()}
        self._update_engine_state()
        if gen is not None and (gen != self.generation or not self.state.is_current(ctx)):
            # a later request / project: the user has not asked to draw it. FAUD-12 (P4 lost wake-up): the status line
            # must not keep saying "Checking the bundled R renderers..." for a request that will never be drawn.
            # A09 (F140-QUAL-01): and the request is not dropped SILENTLY: when no newer drawing was asked for, the
            # status says why nothing was drawn (the redraw belongs to the request; the request is answered)
            self._trace("dropped", reason=self._last_invalidation or "a newer request")
            if self.status.text() == VERSIONS_STATUS:
                why = self._last_invalidation or "a newer request was made"
                self._refusal(DROPPED_STATUS.format(why=why))
            return
        self._trace("versions_ok")
        self.generate()

    def _rendered(self, gen: int, p: P.Payload, s: dict[str, Any], choices: list[E.Choice], res: list,
                  snap: dict[str, Any] | None = None) -> None:
        try:
            self._rendered_(gen, p, s, choices, res, snap)
        except Exception as e:  # noqa: BLE001 - A09: an error after R drew is shown, never "Drawing..." forever
            self._trace("failed", where="render reply", error=f"{type(e).__name__}: {e}")
            if gen == self.generation:
                self._show_error(f"the drawing could not be shown ({type(e).__name__}: {e})")

    def _rendered_(self, gen: int, p: P.Payload, s: dict[str, Any], choices: list[E.Choice], res: list,
                   snap: dict[str, Any] | None = None) -> None:
        folder = Path(res[0]["file"]).parent.parent if res else None
        if gen != self.generation:
            if folder is not None and (not self.last or self.last.get("folder") != folder):
                shutil.rmtree(folder, ignore_errors=True)       # stale: a newer request was made; nothing kept
            self._trace("render_stale", payload=p.payload_id[:12])
            self._answer_stale(gen)
            return
        problems = []
        for c, r in zip(choices, res):
            problems.append(R.verify_layers(p, dict(s, dpi=PREVIEW_DPI), r["drawn"]))
        views = [(self.view_a, self.cap_a), (self.view_b, self.cap_b)]
        prev = dict(s, dpi=PREVIEW_DPI)
        for (v, cap), c, r, bad in zip(views, choices, res, problems):
            v.set_image(QPixmap(str(r["file"])))
            frames = R.panel_frames(p, prev, r["drawn"], PREVIEW_DPI) if c.engine != "flexplot" else []
            # REQ-09: tooltips only where the drawn layers were verified to be the payload's coordinates
            v.lookup = (lambda px, py, f=frames: self._tooltip(p, f, px, py)) if frames and not bad else None
            cap.setText(f"{ENGINE_CHOICES[c.engine]} — {c.reason}" + ("" if not bad else
                        "  ⚠ CHECK FAILED: " + "; ".join(bad[:3])))
        self.last = {"payload": p, "style": s, "choices": choices, "results": res, "problems": problems,
                     "snapshot": snap or self._snapshot(p, s, choices), "folder": folder}
        self._clean_previews(keep=folder)                # EXT-A4-17: only the drawing on screen keeps its files
        n_full, n_plot = p.n_full(), p.n_plotted()
        msg = f"Drawn. Payload {p.payload_id[:12]} — {p.title}."
        if n_full is not None:
            msg += f" Points: {n_plot:,} drawn of {n_full:,}."
        if any(problems):
            msg += " A drawn layer does not match the plot data (see Audit); export is refused."
        msg += "".join(f"\n{n}" for n in p.notes if n.startswith("Interval band withheld"))   # EXT-A3-03: visible
        self.status.setText(msg)
        self._trace("drawn", payload=p.payload_id[:12])
        self._update_actions()
        if any(problems):
            self.export_btn.setEnabled(False)
        self._fill_audit()
        self._remember_recent()
        for r in res:
            for w in r["warnings"]:
                self.status.setText(self.status.text() + f"\nR: {w}")

    def _tooltip(self, p: P.Payload, frames, px: float, py: float) -> str | None:
        hit = R.locate(p, frames, px, py)
        if hit is None:
            return None
        from ...core import numfmt

        num = numfmt.raw if numfmt.show_exact() else numfmt.fmt_num        # A11 display precision / exact view
        vals = ", ".join(f"{k} = {num(v)}" if isinstance(v, float) else f"{k} = {v}" for k, v in hit["values"].items()
                         if v is not None)
        return f"{hit['label']} (layer {hit['layer']}, row {hit['row']}): {vals}"

    def _failed(self, gen: int, msg: str, folder: Path | None) -> None:
        if folder is not None:
            shutil.rmtree(folder, ignore_errors=True)    # EXT-A4-17: a failed drawing leaves no files
        if gen != self.generation:
            self._trace("failure_stale", error=str(msg)[:200])
            self._answer_stale(gen)
            return
        self._trace("failed", error=str(msg)[:200])
        self._show_error(msg)

    def _answer_stale(self, gen: int) -> None:
        """A09: the reply of the newest requested drawing arrived after a project / data change made it stale (no newer
        drawing was requested): say so instead of leaving 'Drawing…' on screen."""
        if gen == getattr(self, "_requested_gen", None) and self.status.text() in ("Drawing…", GRID_STATUS):
            self._trace("dropped", reason=self._last_invalidation or "a newer request")
            self._refusal(DROPPED_STATUS.format(why=self._last_invalidation or "a newer request was made"))

    def _refusal(self, msg: str) -> None:
        """A refusal / failure line: shown in the status of the Preview tab, which is brought forward (B3-MAN-03 audit:
        a reason written while another output tab is selected was never seen)."""
        self.status.setText(msg)
        self.tabs.setCurrentIndex(self.tabs.indexOf(self.status.parentWidget()))

    def _show_error(self, msg: str) -> None:
        self.view_a.clear(); self.view_b.clear()
        self.last = {}
        self._clean_previews(keep=None)
        self.export_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self._refusal("Not drawn: " + msg)
        self._update_actions()       # A08 follow-up: a snapshot refusal line from before the failure is reset

    def _style_changed_redraw(self) -> None:
        self._update_actions()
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
        disc = P.disclosure(p, choices[0].engine if choices else "")
        priv = (" " + disc["text"] + " Copying or exporting them shares individual observed values."
                if disc["consent_needed"] else "")
        self.table_note.setText(f"{len(t):,} drawn elements of payload {p.payload_id[:12]}. Numbers are the exact "
                                f"values drawn (shown to 10 significant digits; copy gives full precision).{priv}")
        html = T.explain(p, choices[0].engine)
        if self.grid_out is not None and self.grid_out.get("payload") is p:
            html += self._effects_html()
        self.teach.setHtml(html)
        code = "\n\n".join(f"# ---- {ENGINE_CHOICES[c.engine]} ----\n" + R.replay_script(p, s, c.engine, "png")
                            for c in choices)
        data = ("flexplot_data.csv" if any(c.engine == "flexplot" for c in choices) else "plot_data.csv")
        self.code.setPlainText(f"# Renderer replay: run with the export folder (figure + {data}) as the working "
                               "directory.\n# The numbers come from the payload; the script fits nothing.\n\n" + code)

    def _effects_html(self) -> str:
        from html import escape

        g = self.grid_out or {}
        me, ct = g.get("marginal") or {}, g.get("contrast")
        from ...core import numfmt

        num = numfmt.raw if numfmt.show_exact() else numfmt.fmt_num        # A11 display precision / exact view
        f = lambda v: escape(num(v)) if isinstance(v, (int, float)) else escape(str(v))  # noqa: E731
        out = ""
        if me:
            # pre-beta (42A-03): class slopes carry a "class" column; the basis route states its method (step h)
            cls = me.get("class")
            rows = "".join(f"<tr><td>{f(x)}</td>" + (f"<td>{escape(str(c))}</td>" if cls is not None else "")
                           + f"<td>{f(e)}</td><td>{f(a)}</td><td>{f(b)}</td></tr>"
                           for x, c, e, a, b in zip(me.get("x", []), cls if cls is not None else me.get("x", []),
                                                    me.get("effect", []), me.get("lo", []), me.get("hi", []))
                           if None not in (x, e, a, b))
            meth = f" {escape(me['method'])}." if me.get("method") else ""
            out = (f"<h3>Marginal effect (slope) of the stored fit</h3><p>{escape(me.get('units', ''))}; "
                   f"{escape(me.get('interval', ''))}.{meth}</p><table border=1 cellspacing=0 cellpadding=2><tr><th>x</th>"
                   + ("<th>category</th>" if cls is not None else "")
                   + f"<th>effect</th><th>lower</th><th>upper</th></tr>{rows}</table>")
        if ct and ct.get("classes") is not None:
            rows = "".join(f"<tr><td>{escape(str(r['class']))}</td><td>{f(r['estimate'])}</td><td>{f(r['lo'])}</td>"
                           f"<td>{f(r['hi'])}</td></tr>" for r in ct["classes"])
            out += (f"<h3>Contrast</h3><p>{escape(ct['measure'])} from {f(ct['from'])} to {f(ct['to'])} "
                    f"({escape(ct['interval'])}).</p><table border=1 cellspacing=0 cellpadding=2><tr><th>category</th>"
                    f"<th>difference</th><th>lower</th><th>upper</th></tr>{rows}</table>")
        elif ct:
            out += (f"<h3>Contrast</h3><p>{escape(ct['measure'])} from {f(ct['from'])} to {f(ct['to'])}: "
                    f"{f(ct['estimate'])} [{f(ct['lo'])}, {f(ct['hi'])}] ({escape(ct['interval'])}).</p>")
        return out

    def _fill_audit(self) -> None:
        if not self.last:
            return
        p, s = self.last["payload"], self.last["style"]
        snap = self.last.get("snapshot") or {}
        L = [f"payload schema      {P.SCHEMA}", f"payload id          {p.payload_id}",
             f"mode / type         {p.mode} / {p.plot_type}", f"source              {json.dumps(p.source)}",
             f"spec                {json.dumps(p.spec)}", f"scale               {p.scale}",
             f"interval            {p.interval}", f"n full / plotted    {p.n_full()} / {p.n_plotted()}",
             f"display cap seed    {p.seed}",
             f"snapshot            project {snap.get('project')}; settings {snap.get('key')}"]
        for c in p.verification:
            L.append(f"source check        {c}")
        for c, r, bad in zip(self.last["choices"], self.last["results"], self.last["problems"]):
            ok_text = ("flexplot: raw points and its own summaries verified against independent computations"
                       if c.engine == "flexplot" else "OK: every drawn coordinate equals the payload")
            L += [f"engine              requested {self.engine.currentData()} → effective {c.engine}",
                  f"  reason            {c.reason}",
                  f"  presentation id   {S.presentation_id(s, c.engine)}",
                  f"  versions          {json.dumps(r['versions'])}",
                  f"  drawn data sha256 {(r.get('drawn') or {}).get('data_sha256')}",
                  f"  layer check       {ok_text if not bad else '; '.join(bad)}"]
        L.append(f"R drawing calls     {self.render_calls} (model fits: none — the Studio never fits a model)")
        self.audit.setPlainText("\n".join(L))

    def copy_rows(self) -> None:
        """Copy the selected rows of the plot-data table (full precision; text cells spreadsheet-safe, one cell each).
        EXT-A4-04: rows of a layer with individual observed values are copied only after confirmation."""
        model = self.table.model()
        if model is None or self.table.selectionModel() is None:
            return
        rows = sorted({i.row() for i in self.table.selectionModel().selectedIndexes()})
        if not rows:
            return
        p = self.last.get("payload") if self.last else self.payload
        if p is None:                   # EXT-A7-03: no current drawing or payload: nothing of an old one is copied
            return
        sensitive = {ly.id for ly in (P.row_level_layers(p) + P.extreme_value_layers(p))} if p is not None else set()
        hit = sorted({model.item(r, 0).text() for r in rows if model.item(r, 0) is not None} & sensitive)
        last, ctx = self.last, self.state.context()      # beta.2: the drawing / data the confirmation is about
        if hit and not self.confirm_copy(hit):
            return
        if hit and (self.table.model() is not model or self.last is not last or not self.state.is_current(ctx)):
            self._refusal("Nothing was copied: the drawing or the project changed while the question was open.")
            return
        lines = ["\t".join(_clip_cell(model.horizontalHeaderItem(j).text()) for j in range(model.columnCount()))]
        for r in rows:
            cells = []
            for j in range(model.columnCount()):
                it = model.item(r, j)
                v = it.data(Qt.UserRole) if it is not None else None
                cells.append(_clip_cell(v) if isinstance(v, float) else _clip_cell(it.text() if it is not None else ""))
            lines.append("\t".join(cells))
        QGuiApplication.clipboard().setText("\n".join(lines) + "\n")

    def confirm_copy(self, layers: list[str]) -> bool:
        return QMessageBox.question(
            self, "Copy individual values",
            "The selected rows include individual observed values (layers: " + ", ".join(layers) + "). Copy them to "
            "the clipboard?") == QMessageBox.Yes

    # ---- export -------------------------------------------------------------------------------------------------------
    def export_dialog(self) -> None:
        from PySide6.QtWidgets import QDialog, QDialogButtonBox

        why = self.snapshot_problem()
        if why:
            QMessageBox.warning(self, "Export", f"The plot on screen is out of date ({why}).{self._generate_hint(why)}")
            self._update_actions()
            return
        p, s = self.last["payload"], self.last["style"]
        c = self.last["choices"][0]
        disc = P.disclosure(p, c.engine)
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
        data_file = "flexplot_data.csv + plot_data.csv" if c.engine == "flexplot" else "plot_data.csv"
        data = QCheckBox(f"Also write the exact replay data ({data_file}) so the R script can replay the figure")
        sheet = QCheckBox("Also write a spreadsheet-safe copy of the plot data (plot_data_spreadsheet.csv)")
        consent = QCheckBox("I consent: these files contain individual observed values (see below)")
        consent.setVisible(disc["consent_needed"])
        f.addRow("Format", fmt)
        f.addRow("Resolution (raster)", dpi)
        f.addRow(data)
        f.addRow(sheet)
        f.addRow(consent)
        note = QLabel("A new folder is created with the figure (verified against the plot data), the R replay script "
                      "and a manifest with SHA-256 checksums. Replay data files are exact and NOT protected for "
                      "spreadsheets; the spreadsheet copy is. " + disc["text"]
                      + (" A figure of raw points can itself show individual rows." if disc["row_level"] else ""))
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
        self.start_export(Path(parent), fmt.currentData(), dpi=dpi.currentData(), include_data=data.isChecked(),
                          spreadsheet_copy=sheet.isChecked(), consent=consent.isChecked())

    def start_export(self, parent: Path, fmt: str, **args) -> bool:
        """Export the CURRENT snapshot (refused when stale). Runs in the background; returns False when refused."""
        from ...viz import export as X

        why = self.snapshot_problem()
        if why:
            self._refusal(f"Export refused: the plot on screen is out of date ({why}).")
            return False
        p, s = self.last["payload"], self.last["style"]
        c = self.last["choices"][0]
        snap = dict(self.last.get("snapshot") or {})
        gen = self.generation
        self._export_cancel = False
        snap_ok = lambda: not self._export_cancel and gen == self.generation  # noqa: E731
        self.state.run_r(lambda ses: X.export(ses.worker, p, s, c.engine, Path(parent), fmt, reason=c.reason,
                                              cancel=lambda: not snap_ok(), snapshot=snap, **args),
                         self._exported, self._export_failed, keep_on_cancel=True)   # a finished export is on disk
        return True

    def cancel_export(self) -> None:
        self._export_cancel = True

    def _export_failed(self, msg: str) -> None:
        self._refusal("Export not completed (nothing was left in the destination): " + msg)
        if "cancel" not in msg.lower():
            QMessageBox.warning(self, "Export failed", msg)

    def _exported(self, out) -> None:
        self.last_export = out
        msg = f"Exported to {out['folder']}"
        self.status.setText(msg)
        QMessageBox.information(self, "Export", msg)

    # ---- saved / favourite / recent plots (REQ-06) ------------------------------------------------------------------------
    def _viz_settings(self) -> dict[str, Any]:
        p = self.state.project
        return p.settings.setdefault("viz", {}) if p else {}

    def _saved_list(self) -> list[dict[str, Any]]:
        p = self.state.project
        return (p.settings.get("viz") or {}).get("saved", []) if p else []

    def _recent_list(self) -> list[dict[str, Any]]:
        p = self.state.project
        return (p.settings.get("viz") or {}).get("recent", []) if p else []

    def _shown(self) -> list[tuple[str, int]]:
        """(list name, index) of each shown row, for the current filter."""
        f = self.saved_filter.currentData()
        if f == "recent":
            return [("recent", i) for i in range(len(self._recent_list()))]
        return [("saved", i) for i, r in enumerate(self._saved_list()) if f != "favourites" or r.get("favourite")]

    def _fill_saved(self) -> None:
        self.saved.clear()
        for name, i in self._shown():
            sp = (self._recent_list() if name == "recent" else self._saved_list())[i]
            star = "★ " if sp.get("favourite") else ""
            it = QListWidgetItem(f"{star}{sp.get('name')}  ({sp.get('mode')}, {sp.get('engine')}, {sp.get('created')})")
            it.setData(Qt.AccessibleTextRole, ("favourite: " if star else "") + str(sp.get("name")))
            self.saved.addItem(it)
        recent = self.saved_filter.currentData() == "recent"
        self.fav_btn.setEnabled(not recent)
        self.fav_btn.setToolTip("Unavailable: recent plots cannot be favourites; save the plot first (Ctrl+Shift+S)"
                                if recent else "Mark / unmark the selected saved plot as a favourite (Ctrl+D)")
        if recent:
            self.fav_note.refuse("UI-STUDIO-FAVOURITE", "recent plots cannot be favourites; save the plot first "
                                 "(Ctrl+Shift+S)", self.fav_btn)
        else:
            self.fav_note.allow(self.fav_btn)

    def _record(self, name: str) -> dict[str, Any]:
        """The saved settings of the SNAPSHOT on screen (EXT-A4-16: never the controls as edited since)."""
        snap = self.last["snapshot"]
        p = self.last["payload"]
        base = self._inherited()
        rec = {"schema": 1, "name": name, "mode": snap["mode"],
               "engine": snap["requested"][0], "engine_b": (snap["requested"][1:] or [self.engine_b.currentData()])[0],
               "overrides": {k: v for k, v in snap["style"].items() if base.get(k) != v},
               "payload_id": p.payload_id, "created": _dt.datetime.now().isoformat(timespec="seconds")}
        if snap.get("raw_spec"):
            rec["raw_spec"] = snap["raw_spec"]
        if snap.get("result_id") is not None:
            rec["result_id"], rec["panel"] = snap["result_id"], snap["panel"]
            if snap.get("grid"):
                rec["grid"] = snap["grid"]
        if snap.get("models"):
            rec["models"] = snap["models"]
        return rec

    def _mark_plot_metadata(self) -> None:
        """Owner decision 8: the plot list is project metadata only (no data, fit, sample or result changes)."""
        self.state.mark_plot_metadata_changed()
        win = self.window()
        if hasattr(win, "_update_title"):
            win._update_title()

    def _save_clicked(self, *_signal_args) -> None:
        """EXT-A6-01: the Save button / Ctrl+Shift+S. Signal arguments (clicked's `checked`) are ignored: the user is
        always asked for the name."""
        if self.save_btn.isEnabled():
            self.save_plot()

    def save_plot(self, name: str | None = None) -> bool:
        """Save the drawing on screen in the project (None: ask for the name). True when saved. EXT-A6-01: every
        outcome is visible, and the lists / dirty state change only after a successful save."""
        if name is not None and not isinstance(name, str):
            raise TypeError(f"save_plot(name) takes a str or None, not {type(name).__name__}")
        if not self.last or self.state.project is None:
            self._refusal("Nothing to save: draw a plot first (Generate).")
            QMessageBox.information(self, "Save plot", "There is no drawn plot to save: press Generate first.")
            return False
        why = self.snapshot_problem()
        if why:
            QMessageBox.warning(self, "Save plot", f"The plot on screen is out of date ({why}).{self._generate_hint(why)}")
            self._update_actions()
            return False
        if name is None:
            name, ok = QInputDialog.getText(self, "Save plot", "Name:", text=self.last["payload"].title or "plot")
            if not ok:
                self.status.setText("Save plot cancelled: nothing was saved.")
                return False
        name = (name or "").strip()[:120]
        if not name:
            self._refusal("Not saved: a saved plot needs a name.")
            QMessageBox.warning(self, "Save plot", "A saved plot needs a name: nothing was saved.")
            return False
        try:
            rec = self._record(name)
            self._viz_settings().setdefault("saved", []).append(rec)
        except Exception as e:  # noqa: BLE001 - a failed save is reported, never silent
            self._refusal(f"The plot was NOT saved: {e}")
            QMessageBox.warning(self, "Save plot", f"The plot could not be saved: {e}")
            return False
        self._mark_plot_metadata()
        if self.saved_filter.currentData() != "saved":
            self.saved_filter.setCurrentIndex(self.saved_filter.findData("saved"))   # show the new entry
        self._fill_saved()
        self.saved.setCurrentRow(len(self._saved_list()) - 1)
        self.status.setText(f"Saved plot '{name}' in the project (it is kept when the project is saved).")
        return True

    def _remember_recent(self) -> None:
        """REQ-06: the last RECENT_MAX drawings of this project (newest first; the same plot is listed once)."""
        if self.state.project is None or not self.last:
            return
        try:
            rec = self._record(self.last["payload"].title or self.last["payload"].plot_type)
        except (KeyError, TypeError):
            return
        lst = [r for r in self._recent_list() if not (r.get("payload_id") == rec["payload_id"]
                                                       and r.get("overrides") == rec["overrides"])]
        self._viz_settings()["recent"] = ([rec] + lst)[:RECENT_MAX]
        self._mark_plot_metadata()          # REQ-06 / decision 8: the plot history is saved with the project
        if self.saved_filter.currentData() == "recent":
            self._fill_saved()

    def toggle_favourite(self) -> None:
        shown = self._shown()
        i = self.saved.currentRow()
        if not 0 <= i < len(shown) or shown[i][0] != "saved":
            return
        rec = self._saved_list()[shown[i][1]]
        rec["favourite"] = not rec.get("favourite")
        self._mark_plot_metadata()
        self._fill_saved()
        self.saved.setCurrentRow(min(i, self.saved.count() - 1))

    def open_saved(self) -> None:
        shown = self._shown()
        i = self.saved.currentRow()
        if not 0 <= i < len(shown):
            return
        name, j = shown[i]
        rec = (self._recent_list() if name == "recent" else self._saved_list())[j]
        self.mode.setCurrentIndex(max(0, self.mode.findData(rec.get("mode"))))
        if rec.get("raw_spec"):
            rs = P.RawSpec.from_dict(rec["raw_spec"])
            self.ptype.setCurrentIndex(max(0, self.ptype.findData(rs.plot_type)))
            self._fill_vars()
            for role in ("x", "y", "group", "panel"):
                c = self.role_combo[role]
                k = c.findData(getattr(rs, role))
                if k >= 0:
                    c.setCurrentIndex(k)
            self.conf.setValue(rs.conf)
            self.bins.setValue(rs.bins or 0)
            self.trend.setChecked(rs.trend)
            self.points.setChecked(rs.show_points)
            self.cap.setValue(rs.cap)
        elif rec.get("models"):
            for k in range(self.models_list.count()):
                it = self.models_list.item(k)
                it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in rec["models"] else Qt.Unchecked)
        else:
            self._fill_results()
            self.result_combo.setCurrentIndex(max(0, self.result_combo.findData(rec.get("result_id"))))
            self.panel_combo.setCurrentIndex(max(0, self.panel_combo.findData(rec.get("panel"))))
            g = rec.get("grid")
            if g:
                txt = lambda v: v if isinstance(v, str) else repr(float(v))  # noqa: E731
                self.grid_focal.setCurrentIndex(max(0, self.grid_focal.findData(g.get("focal"))))
                self.grid_target.setCurrentIndex(max(0, self.grid_target.findData(g.get("target") or "conditional")))
                self.grid_settings.setText("; ".join(f"{k} = {txt(v)}" for k, v in (g.get("settings") or {}).items()))
                self.grid_values.setText(", ".join(txt(v) for v in g.get("values") or []))
                self.grid_expo.setValue(float(g.get("exposure") or 1.0))
                self.grid_pi.setChecked(g.get("interval") == "prediction")
                c = g.get("contrast")
                self.grid_c1.setText("" if not c else txt(c[0]))
                self.grid_c2.setText("" if not c else txt(c[1]))
        for combo, k in ((self.engine, "engine"), (self.engine_b, "engine_b")):
            combo.setCurrentIndex(max(0, combo.findData(rec.get(k))))
        s = self._inherited()
        s.update(S.lenient(rec.get("overrides")))
        self.set_style(s)
        if self.panel_combo.currentData() == GRID and self.mode.currentData() == "result":
            self.generate()
            return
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
        shown = self._shown()
        i = self.saved.currentRow()
        if not 0 <= i < len(shown):
            return
        name, j = shown[i]
        lst = self._recent_list() if name == "recent" else self._saved_list()
        del lst[j]
        self._mark_plot_metadata()          # REQ-06: removing a plot is a (plot-metadata) project change too
        self._fill_saved()
