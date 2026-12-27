"""Main window: persistent left sidebar + stacked workspaces, import, project files."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel,
    QApplication, QListWidget, QPushButton,
    QMainWindow, QMessageBox, QPlainTextEdit, QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

from ..core.importers import (
    CSV_DELIMITERS, CSV_ENCODINGS, CsvOptions, ImportError_, SUPPORTED_EXTENSIONS, detect_format,
    import_file, list_sheets,
)
from .. import __version__
from ..core.project import Project, ProjectError
from .pages.analysis_builder import AnalysisBuilderPage
from .pages.assistant import AssistantPage
from .pages.comparison import ComparisonPage
from .pages.dataset_explorer import DatasetExplorerPage
from .pages.discovery import DiscoveryPage
from .pages.missing_data import MissingDataPage
from .pages.mixed import MixedPage
from .pages.eda import EdaPage
from .pages.r_console import RConsolePage
from .pages.reports import ReportsPage
from .pages.simple import DashboardPage, PlannedPage, SettingsPage
from .pages.research_design import ResearchDesignPage
from .pages.screening import ScreeningPage
from .pages.teaching import TeachingPage
from .pages.teaching_studio import TeachingStudio2Page
from .pages.survey import SurveyPage
from .pages.studio import StudioPage
from .pages.validation import ValidationPage
from .state import AppState
from .widgets.a11y import FOCUS_STYLE, order_focus
from .widgets.layout import PanelSplit, main_splitter, wrap_words_only

SECTIONS = [
    "Dashboard", "Dataset Explorer", "Guided Assistant", "Exploratory Data Analysis", "Visualization Studio",
    "Analysis Builder", "Missing Data & Imputation", "Statistical Screening", "Research Design",
    "Automated Model Discovery", "Model Comparison", "Validation & Uncertainty", "Mixed & Longitudinal Models",
    "Survey Analysis", "Teaching Studio 2.0", "Teaching Studio", "R Console", "Reports", "Settings",
]
# v1.6.0: workspaces registered by the extension modules (hook GUI_PAGES, docs/v1.6.0/EXTENDING.md), each inserted
# after its anchor section; every existing index lookup (SECTIONS.index) stays correct.
from statexplore import extensions as _ext  # noqa: E402

SECTIONS = _ext.sections(SECTIONS)
PLANNED: dict[str, tuple[int, str]] = {}
# EXT-A5-05: pages with a list / options / result layout -> (result pane index in the page's main splitter, the share of
# the width the result pane keeps in automatic layouts, preferred widths of the other panes in logical px -- the
# pages' own designed widths). The Guided Assistant's question pane is its main work area.
PANEL_PAGES: dict[str, tuple[int, float, tuple[int, ...]]] = {
    "Guided Assistant": (-1, 0.4, (760,)), "Exploratory Data Analysis": (-1, 0.5, (360,)),
    "Visualization Studio": (-1, 0.5, (430,)), "Analysis Builder": (-1, 0.45, (220, 440)),
    "Statistical Screening": (-1, 0.5, (480,)), "Research Design": (-1, 0.5, (380,)),
    "Automated Model Discovery": (-1, 0.5, (460,)), "Model Comparison": (-1, 0.5, (480,)),
    "Validation & Uncertainty": (-1, 0.5, (460,)), "Mixed & Longitudinal Models": (-1, 0.5, (460,)),
    "Survey Analysis": (-1, 0.5, (460,)), "Teaching Studio": (-1, 0.5, (460,)),
    "Teaching Studio 2.0": (-1, 0.62, (300,)),
}
PANEL_PAGES.update({p.title: p.panel for p in _ext.pages() if p.panel is not None})
SIDEBAR_WIDE, SIDEBAR_COMPACT, SIDEBAR_COMPACT_BELOW = 270, 220, 1400   # logical px
FILE_FILTER = "Datasets (*.csv *.sav *.xlsx);;CSV (*.csv);;SPSS (*.sav);;Excel (*.xlsx)"
PROJECT_FILTER = "StatExplore project (*.sxp)"
# owner decision 8: the unsaved-changes prompt when only the Studio's plot list changed
PLOT_METADATA_ONLY_PROMPT = (
    "Only the Visualization Studio's plot list of this project changed (recent, favourite or saved plots).\n"
    "No data, model fit, sample or result changed.\n\n"
    "Save: keep the plot list in the project file.\n"
    "Discard: drop only these plot-list changes.\n"
    "Cancel: go back.")

STYLE = """
QListWidget#sidebar { background: #12263f; color: #dfe9f5; border: none; font-size: 14px; }
QListWidget#sidebar::item { padding: 10px 14px; }
QListWidget#sidebar[compact="true"] { font-size: 13px; }
QListWidget#sidebar[compact="true"]::item { padding: 6px 10px; }
QListWidget#sidebar::item:selected { background: #2b5d8c; color: white; }
QListWidget#sidebar::item:disabled { color: #7d8ea3; }
QLabel#pageTitle { font-size: 20px; font-weight: 600; color: #12263f; padding: 4px 0 8px 0; }
QLabel#hint { color: #2b5d8c; }
"""


class CsvOptionsDialog(QDialog):
    def __init__(self, path: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Import CSV — {Path(path).name}")
        self.resize(700, 420)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.delim = QComboBox()
        for label, value in CSV_DELIMITERS.items():
            self.delim.addItem(label, value)
        self.enc = QComboBox()
        self.enc.addItem("Auto-detect", None)
        for e in CSV_ENCODINGS:
            self.enc.addItem(e, e)
        form.addRow("Delimiter", self.delim)
        form.addRow("Encoding", self.enc)
        lay.addLayout(form)
        preview = QPlainTextEdit()
        preview.setReadOnly(True)
        with open(path, "rb") as f:
            preview.setPlainText(f.read(4000).decode("utf-8", errors="replace"))
        lay.addWidget(QLabel("File preview (first lines):"))
        lay.addWidget(preview)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def options(self) -> CsvOptions:
        return CsvOptions(delimiter=self.delim.currentData(), encoding=self.enc.currentData())


class MainWindow(QMainWindow):
    def __init__(self, state: AppState | None = None):
        super().__init__()
        self.state = state or AppState()
        from .preferences import apply_display_policy
        from .widgets import precision

        apply_display_policy(self.state.settings)          # A11: the saved display precision (presentation only)
        app = QApplication.instance()
        if app is not None:
            precision.install(app)                         # exact-value context menus on result tables / views
        self.setWindowTitle(f"StatExplore {__version__}")
        self.resize(1360, 860)
        self.setAcceptDrops(True)
        self.setStyleSheet(STYLE + FOCUS_STYLE)

        self.sidebar = QListWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(SIDEBAR_WIDE)
        self.sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sidebar.setTextElideMode(Qt.ElideRight)
        self.sidebar.setAccessibleName("Workspaces")
        self.stack = QStackedWidget()
        pages: dict[str, QWidget] = {
            "Dashboard": DashboardPage(self.state, self.import_dialog, self.open_dialog),
            "Dataset Explorer": DatasetExplorerPage(self.state),
            "Guided Assistant": AssistantPage(self.state),
            "Exploratory Data Analysis": EdaPage(self.state),
            "Visualization Studio": StudioPage(self.state),
            "Analysis Builder": AnalysisBuilderPage(self.state),
            "Missing Data & Imputation": MissingDataPage(self.state),      # v1.5.0 M01-M13 (migui)
            "Statistical Screening": ScreeningPage(self.state),
            "Research Design": ResearchDesignPage(self.state),
            "Automated Model Discovery": DiscoveryPage(self.state),
            "Model Comparison": ComparisonPage(self.state),
            "Teaching Studio": TeachingPage(self.state),
            "Teaching Studio 2.0": TeachingStudio2Page(self.state),
            "Mixed & Longitudinal Models": MixedPage(self.state),
            "Survey Analysis": SurveyPage(self.state),
            "R Console": RConsolePage(self.state),
            "Validation & Uncertainty": ValidationPage(self.state),
            "Reports": ReportsPage(self.state),
            "Settings": SettingsPage(self.state),
        }
        from .integration import attach as _attach_links

        for entry in _ext.pages():                        # v1.6.0 extension workspaces
            pages[entry.title] = entry.make(self.state)
            _attach_links(pages[entry.title], entry.title)   # J: "Learn about this…" / Studio for the shown result
        from .integration import RELATED, attach_related

        for origin in RELATED:                            # J: entry points from inherited workspaces (show only)
            attach_related(pages[origin], origin, set(pages))
        for name in SECTIONS:
            page = pages.get(name) or PlannedPage(name, *PLANNED[name])
            self.stack.addWidget(page)
            self.sidebar.addItem(name if name not in PLANNED else f"{name}  (Phase {PLANNED[name][0]})")
            self.sidebar.item(self.sidebar.count() - 1).setToolTip(name)     # full name when the list is compact
        self.sidebar.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.sidebar.setCurrentRow(0)
        self.pages = pages
        # EXT-A5-05: responsive list / options / result panels, word-boundary wrapping in result views, wrapping titles
        self.panels: dict[str, PanelSplit] = {}
        for name, (result, share, preferred) in PANEL_PAGES.items():
            split = main_splitter(pages[name])
            if split is not None:
                self.panels[name] = PanelSplit(split, result, share=share, preferred=preferred)
                split.splitterMoved.connect(lambda *_: self._sync_view_actions())
        for page in pages.values():
            wrap_words_only(page)
            for title in page.findChildren(QLabel, "pageTitle"):
                title.setWordWrap(True)      # a long dataset path wraps (or is cut) instead of widening the window
                title.setMinimumWidth(200)
        self._expanded = False

        central = QWidget()
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.sidebar)
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.addWidget(self.stack)
        h.addWidget(body, 1)
        self.setCentralWidget(central)

        self._build_menu()
        self._build_view_menu()
        self.sidebar.currentRowChanged.connect(self._page_changed)
        self.r_label = QLabel("Starting R…")
        self.r_label.setAccessibleName("R status")
        self.r_label.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.r_label.setFocusPolicy(Qt.TabFocus)       # A08: a start failure (with its id) is reachable by keyboard
        self.statusBar().addPermanentWidget(self.r_label)
        self.state.r_status_changed.connect(self.r_label.setText)
        # Start R in the background now, so the first analysis is fast and the status bar shows
        # whether R is available.
        QTimer.singleShot(300, self._warm_up_r)
        # W1.09 persistence: autosave recovery copies (never over the user's file) and rolling backups on save
        import uuid

        self._session = uuid.uuid4().hex
        self.autosave_timer = QTimer(self)
        self.autosave_timer.timeout.connect(self._autosave)
        self.apply_persistence_settings()
        QTimer.singleShot(1000, self._announce_recovery)
        self.stop_r_btn = QPushButton("Stop R")
        self.stop_r_btn.setToolTip("Stop the running R computation (a long model fit, for example) and the ones waiting "
                                   "behind it. Nothing is recorded "
                                   "for the stopped analysis, except that an AMD validation keeps its completed parts "
                                   "(marked as cancelled). R restarts on next use. Discovery searches have their own "
                                   "Stop button.")
        self.stop_r_btn.setEnabled(False)
        self.stop_r_btn.clicked.connect(self._stop_r)
        self.statusBar().addPermanentWidget(self.stop_r_btn)
        self.state.r_cancellable_changed.connect(self.stop_r_btn.setEnabled)
        self.state.busy_changed.connect(
            lambda b: self.statusBar().showMessage("Working…" if b else "Ready", 0 if b else 3000))
        self.state.show_in_teaching.connect(
            lambda _m: self.sidebar.setCurrentRow(SECTIONS.index("Teaching Studio")))
        self.state.show_in_mixed.connect(
            lambda _m: self.sidebar.setCurrentRow(SECTIONS.index("Mixed & Longitudinal Models")))
        self.state.show_in_studio.connect(self._to_studio)
        self.state.send_to_discovery.connect(
            lambda _p: self.sidebar.setCurrentRow(SECTIONS.index("Automated Model Discovery")))
        self.state.open_preconfigured.connect(self.open_preconfigured)
        # v1.5 Teaching Studio 2.0: "Learn about this" from any result surface, and back navigation to it
        self.state.show_lesson.connect(self._to_lesson)
        self.pages["Teaching Studio 2.0"].back_requested.connect(self._back_from_lesson)
        self.state.project_changed.connect(self._update_title)
        self.state.metadata_changed.connect(self._update_title)
        self.state.result_added.connect(lambda _r: self._update_title())

    # ---- responsive layout (EXT-A5-05) --------------------------------------------------------------------------
    def _build_view_menu(self) -> None:
        """View menu + always-visible toggle buttons (menu-bar corner): navigation sidebar, the current page's list /
        options panes and an expanded result view. Every page stays reachable from the Go menu, also while the
        navigation sidebar is hidden."""
        m = self.menuBar().addMenu("&View")
        self.act_nav = QAction("&Navigation", self, checkable=True, checked=True)
        self.act_nav.setShortcut(QKeySequence("Ctrl+B"))
        self.act_nav.toggled.connect(self._set_sidebar)
        self.act_options = QAction("&Options", self, checkable=True, checked=True)
        self.act_options.setShortcut(QKeySequence("Ctrl+Shift+O"))
        self.act_options.toggled.connect(self._set_options)
        self.act_expand = QAction("&Expand results", self, checkable=True)
        self.act_expand.setShortcut(QKeySequence("Ctrl+Shift+M"))
        self.act_nav.setToolTip("Show / hide the navigation sidebar (Ctrl+B); every page is also in the Go menu")
        self.act_expand.setToolTip("Expand results: hide the navigation sidebar and this page's list / options panes "
                                   "so the results use the whole window (Ctrl+Shift+M again restores them)")
        self.act_expand.toggled.connect(self._set_expanded)
        self.act_reset = QAction("&Reset panel layout", self)
        self.act_reset.triggered.connect(self.reset_layout)
        for a in (self.act_nav, self.act_options, self.act_expand):
            a.setShortcutContext(Qt.WindowShortcut)
            m.addAction(a)
        m.addSeparator()
        m.addAction(self.act_reset)
        # A11: exact (raw) values on result views and tables; view-time only, stored values and exports unchanged
        from ..core import numfmt

        self.act_exact = QAction("E&xact values", self, checkable=True, checked=numfmt.exact_view())
        self.act_exact.setShortcut(QKeySequence("Ctrl+Shift+X"))
        self.act_exact.setShortcutContext(Qt.WindowShortcut)
        self.act_exact.setToolTip("Show the stored values at full precision (round-trip) instead of the display "
                                  "precision (Settings > Display precision); nothing stored or exported changes")
        self.act_exact.toggled.connect(numfmt.set_exact_view)
        m.addSeparator()
        m.addAction(self.act_exact)

        def sync_exact() -> None:
            try:
                if self.act_exact.isChecked() != numfmt.exact_view():
                    self.act_exact.setChecked(numfmt.exact_view())
            except RuntimeError:       # window gone
                unsubscribe()
        unsubscribe = numfmt.subscribe(sync_exact)
        self.destroyed.connect(lambda *_: unsubscribe())
        go = self.menuBar().addMenu("&Go")
        for i, name in enumerate(SECTIONS):
            act = QAction(name, self)
            act.triggered.connect(lambda _c=False, i=i: self.sidebar.setCurrentRow(i))
            go.addAction(act)
        corner = QWidget()
        cl = QHBoxLayout(corner)
        cl.setContentsMargins(0, 0, 4, 0)
        cl.setSpacing(2)
        self.toggle_buttons: dict[str, QToolButton] = {}
        for key, act, name in (("nav", self.act_nav, "Show or hide the navigation sidebar"),
                               ("options", self.act_options, "Show or hide the list and options panes"),
                               ("expand", self.act_expand, "Expand results")):
            b = QToolButton()
            b.setDefaultAction(act)         # text, check state, enabled state and tooltip follow the action
            b.setAccessibleName(name)
            b.setFocusPolicy(Qt.TabFocus)
            b.setAutoRaise(True)
            cl.addWidget(b)
            self.toggle_buttons[key] = b
        from .widgets.refusal_note import RefusalNote

        self.options_note = RefusalNote("Options pane toggle")   # A08: the disabled toggle's reason, visible
        self.options_note.setWordWrap(False)
        cl.insertWidget(0, self.options_note)
        self.view_corner = corner        # kept referenced: PySide does not take ownership of a corner widget
        self.menuBar().setCornerWidget(corner, Qt.TopRightCorner)
        order_focus(corner)
        self._sync_view_actions()

    def current_panels(self) -> PanelSplit | None:
        row = self.sidebar.currentRow()
        return self.panels.get(SECTIONS[row]) if 0 <= row < len(SECTIONS) else None

    def _sync_view_actions(self) -> None:
        try:
            self._sync_view_actions_now()
        except RuntimeError:        # the window is being destroyed (its buttons are already gone)
            pass

    def _sync_view_actions_now(self) -> None:
        p = self.current_panels()
        for a, on in ((self.act_nav, not self.sidebar.isHidden()),
                      (self.act_options, p is not None and not p.sides_collapsed()),
                      (self.act_expand, self._expanded)):
            a.blockSignals(True)
            a.setChecked(on)
            a.blockSignals(False)
        self.act_options.setEnabled(p is not None)
        self.act_options.setToolTip("Show / hide this page's list and options panes (Ctrl+Shift+O)" if p is not None
                                    else "Unavailable: this page has no separate list / options pane")
        if p is None:
            self.options_note.refuse("UI-VIEW-OPTIONS", "Options - this page has no separate list / options pane",
                                     self.toggle_buttons["options"])
        else:
            self.options_note.allow(self.toggle_buttons["options"], description="")
        if self.view_corner.width() != self.view_corner.sizeHint().width():
            # the menu bar places its corner widget only on a resize: after one on a page without this note, the note
            # and the toggle buttons were cut off on the next page (44C)
            self.menuBar().setCornerWidget(self.view_corner, Qt.TopRightCorner)

    def _set_sidebar(self, on: bool) -> None:
        self.sidebar.setVisible(on)
        if on and self._expanded:
            self._expanded = False
        self._sync_view_actions()

    def _set_options(self, on: bool) -> None:
        p = self.current_panels()
        if p is not None and on == p.sides_collapsed():
            p.toggle_sides()
        if on and self._expanded:
            self._expanded = False
        self._sync_view_actions()

    def _set_expanded(self, on: bool) -> None:
        self._expanded = on
        self.sidebar.setVisible(not on)
        p = self.current_panels()
        if p is not None:
            p.collapse_sides() if on else p.restore_sides()
        self._sync_view_actions()

    def _page_changed(self, _row: int) -> None:
        if self._expanded:          # the expanded view follows the user to the next page
            p = self.current_panels()
            if p is not None:
                p.collapse_sides()
        self._sync_view_actions()
        self._sync_save_as_key()

    def _sync_save_as_key(self) -> None:
        """EXT-A6-01: Ctrl+Shift+S is the Visualization Studio's 'Save plot to project' key, and on Windows it is also
        the standard Save As key (QKeySequence.SaveAs). Two active shortcuts with one key make Qt fire NEITHER (an
        ambiguous shortcut), so in the real window Ctrl+Shift+S did nothing on the Studio page. While the Studio is
        shown, File > Save Project As keeps its menu entry without the key; on every other page it has it again."""
        act = getattr(self, "_save_as_action", None)
        if act is None:
            return
        row = self.sidebar.currentRow()
        studio = 0 <= row < len(SECTIONS) and SECTIONS[row] == "Visualization Studio"
        act.setShortcut(QKeySequence() if studio else QKeySequence(QKeySequence.SaveAs))

    def reset_layout(self) -> None:
        """Navigation shown, every page's panels back to the automatic layout."""
        self._expanded = False
        self.sidebar.setVisible(True)
        for p in self.panels.values():
            p.reset()
        self._sync_view_actions()

    def focusNextPrevChild(self, forward: bool) -> bool:  # noqa: N802 - Qt API
        """Tab / Shift+Tab: pages rebuild parts of themselves, so the reading order is checked at every step (44D)."""
        page = self.stack.currentWidget()
        if page is not None:
            order_focus(page)
        return super().focusNextPrevChild(forward)

    def resizeEvent(self, e) -> None:  # noqa: N802 - Qt API
        width = SIDEBAR_WIDE if e.size().width() >= SIDEBAR_COMPACT_BELOW else SIDEBAR_COMPACT
        if self.sidebar.width() != width:
            self.sidebar.setFixedWidth(width)
            self.sidebar.setProperty("compact", width == SIDEBAR_COMPACT)
            self.sidebar.style().unpolish(self.sidebar)       # re-apply the compact / wide item style
            self.sidebar.style().polish(self.sidebar)
        super().resizeEvent(e)

    def show_fitted(self) -> None:
        """Start maximized when the default size does not fit the screen's available area (small or scaled screens)."""
        screen = self.screen()
        avail = screen.availableGeometry() if screen is not None else None
        if avail is not None and (avail.width() < self.width() + 16 or avail.height() < self.height() + 40):
            self.showMaximized()
        else:
            self.show()

    def _to_lesson(self, request) -> None:
        self.sidebar.setCurrentRow(SECTIONS.index("Teaching Studio 2.0"))
        self.pages["Teaching Studio 2.0"].open_request(request)

    def _back_from_lesson(self, section: str) -> None:
        if section in SECTIONS:
            self.sidebar.setCurrentRow(SECTIONS.index(section))

    def _to_studio(self, result) -> None:
        self.sidebar.setCurrentRow(SECTIONS.index("Visualization Studio"))
        self.pages["Visualization Studio"].open_result(result)

    def _warm_up_r(self) -> None:
        def ok(info) -> None:
            self.r_label.setText(f"R ready: {info.get('r_version', '')}")
            self.r_label.setToolTip("")
            self.r_label.setAccessibleDescription("")

        def failed(msg: str) -> None:
            if msg.startswith("Cancelled by the user"):         # Stop during the start-up check: R is not missing
                self.r_label.setText("R stopped by the user (restarts automatically when needed)")
                return
            # A08: the start failure is stated in the status bar itself (stable id + first line), not only as a tooltip
            from .widgets.refusal_note import refusal_text

            first = next((ln.strip() for ln in str(msg).splitlines() if ln.strip()), "unknown error")
            first = first if len(first) <= 160 else first[:157] + "..."
            self.r_label.setText(refusal_text("UI-R-START", first, lead="R not available") + " — see Settings")
            self.r_label.setToolTip(msg)
            self.r_label.setAccessibleDescription(str(msg))

        self.state.run_r(lambda s: s.worker.ready_info, ok, failed)

    def _stop_r(self) -> None:
        self.state.cancel_r()
        if self.state._r_busy:              # until the stopped work has ended ("Ready" follows)
            self.statusBar().showMessage("Stopping…")

    def open_preconfigured(self, page: str, target: dict) -> None:
        """C-07: show `page` with the analysis preselected (Analysis Builder key, Mixed family / estimator, Survey kind).
        Only a selection: nothing is fitted."""
        if page not in self.pages:
            return
        self.sidebar.setCurrentRow(SECTIONS.index(page))
        if page == "CFA / SEM" and (target or {}).get("sem_model") is not None:     # v1.7.0: EFA -> CFA copy
            self.pages[page].receive(target)
            return
        key = (target or {}).get("key") or ""
        if not key:
            return
        w = self.pages[page]
        if page == "Analysis Builder":
            w.select_analysis(key)
        elif page == "Mixed & Longitudinal Models":
            w.preselect(key, (target or {}).get("estimator") or "mixed")
        elif page == "Survey Analysis":
            w.preselect_kind(key)

    def _build_menu(self) -> None:
        m = self.menuBar().addMenu("&File")
        for text, slot, key in [
            ("&Import Dataset…", self.import_dialog, QKeySequence("Ctrl+I")),
            ("&Open Project…", self.open_dialog, QKeySequence.Open),
            ("&Save Project", self.save_project, QKeySequence.Save),
            ("Save Project &As…", self.save_project_as, QKeySequence.SaveAs),
            ("&Recover Unsaved Work…", self.recover_dialog, QKeySequence()),
            ("E&xit", self.close, QKeySequence.Quit),
        ]:
            act = QAction(text, self)
            act.setShortcut(key)
            act.triggered.connect(slot)
            m.addAction(act)
            if slot == self.save_project_as:
                self._save_as_action = act

    def _update_title(self) -> None:
        p = self.state.project
        name = (p.path.name if p and p.path else "Untitled project") if p else ""
        star = " *" if self.state.dirty else ""
        self.setWindowTitle(f"StatExplore {__version__} — {name}{star}" if p else f"StatExplore {__version__}")

    # ---- import -----------------------------------------------------
    def import_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import dataset", "", FILE_FILTER)
        if path:
            self.import_path(path)

    def import_path(self, path: str) -> None:
        # beta.2 AUD-04: a Discard answer removes the recovery copy only when the import really replaces the project
        ok, discard = self._discard_answer()
        if not ok:
            return
        # beta.2 AUD-04: the answer just given covers exactly the project state of this moment (identity AND revision of
        # its complete content); anything that changes later - also while the options below are open - needs a new
        # answer before the import may replace the project
        auth = (self.state.context(), self.state.revision)
        try:
            fmt = detect_format(path)
        except ImportError_ as e:
            QMessageBox.warning(self, "Import", str(e))
            return
        csv_opts, sheet = None, None
        if fmt == "csv":
            dlg = CsvOptionsDialog(path, self)
            if dlg.exec() != QDialog.Accepted:
                return
            csv_opts = dlg.options()
        elif fmt == "xlsx":
            try:
                sheets = list_sheets(path)
            except Exception as e:
                QMessageBox.warning(self, "Import", f"Could not read workbook: {e}")
                return
            if len(sheets) > 1:
                sheet, ok = QInputDialog.getItem(self, "Select worksheet", "Worksheet:", sheets, 0, False)
                if not ok:
                    return
        # AUD-04: only the most recently requested import may open; an earlier one still running is superseded
        self._import_seq = seq = getattr(self, "_import_seq", 0) + 1
        name = Path(path).name
        self.state.run_io(
            lambda: Project(import_file(path, csv_options=csv_opts, sheet=sheet)),
            lambda project: self._imported(project, auth, seq, name, discard),
            lambda msg: self._import_failed(msg, seq, name),
        )

    IMPORT_SUPERSEDED = ("The import of {name} finished after a newer import was started (or the window was closed); "
                         "it was not opened.")
    IMPORT_KEPT = ("The import of {name} finished, but the open project was not replaced (you kept it); "
                   "nothing was changed.")

    def _import_current(self, seq) -> bool:
        return seq is None or (seq == getattr(self, "_import_seq", 0) and not getattr(self, "_closing", False))

    def _import_failed(self, msg: str, seq=None, name: str = "") -> None:
        if not self._import_current(seq):
            self.statusBar().showMessage(f"An earlier import of {name} failed after it was superseded: {msg}", 8000)
            return
        QMessageBox.warning(self, "Import failed", msg)

    def _imported(self, project: Project, auth=None, seq=None, name: str = "the file", discard=None) -> None:
        """Open a finished background import - only while the authorization given when it was requested still covers
        the open project (beta.2 AUD-04), otherwise after a renewed explicit answer.

        - A newer import (or closing the window) supersedes this one: it is dropped and nothing changes.
        - Unchanged project state since the request (same identity, same revision): it opens (the request's answer).
        - Changed since (edits, results, searches, validation records, metadata, plot list, another project opened /
          recovered / imported): with unsaved changes the user is asked again (Save / Discard / Cancel); a project
          opened meanwhile without unsaved changes is replaced only after an explicit Yes; the same project with every
          later change saved loses nothing and opens. Cancel / No keeps the project and its contents unchanged.
        - The answer is re-validated (a further completion inside the question can change the project again)."""
        if not self._import_current(seq):
            self.statusBar().showMessage(self.IMPORT_SUPERSEDED.format(name=name), 8000)
            return
        if auth is not None and not isinstance(auth, tuple):        # pre-beta.2 callers passed a context only
            auth = (auth, None)
        for _attempt in range(5):
            st = self.state
            now = (st.context(), st.revision)
            if auth is None or st.project is None or (now[0] == auth[0] and (auth[1] is None or now[1] == auth[1])):
                break                                         # the request's answer still covers this exact state
            same_identity = now[0].same_project(auth[0])
            if st.dirty:
                r = QMessageBox.question(
                    self, "Import finished — unsaved changes",
                    f"The import of {name} finished, but the open project "
                    + ("has changed since the import was started" if same_identity else
                       "was opened or replaced after the import was started")
                    + " and has unsaved changes.\n\nSave the current project first?\n\nSave: save it, then open the "
                    "import. Discard: open the import without saving. Cancel: keep the current project; the import "
                    "is not opened.",
                    QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel)
                if r == QMessageBox.Save:
                    ok = self.save_project()
                elif r == QMessageBox.Discard:
                    ok = True
                    discard_path = st.project.path if st.project is not None else None
                else:
                    ok = False
            elif same_identity:
                ok, r = True, None                            # every later change is saved: nothing can be lost
            else:
                r = QMessageBox.question(
                    self, "Import finished",
                    f"The import of {name} finished after another project was opened.\n\nReplace the open project "
                    "with the imported data? No: keep the open project; the import is not opened.",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                ok = r == QMessageBox.Yes
            if not self._import_current(seq):
                self.statusBar().showMessage(self.IMPORT_SUPERSEDED.format(name=name), 8000)
                return
            if not ok:
                self.statusBar().showMessage(self.IMPORT_KEPT.format(name=name), 8000)
                return
            after = (st.context(), st.revision)
            if after != now:                                  # changed while the question was open: ask again
                continue
            if r == QMessageBox.Discard:
                self._clear_autosave(discard_path)
            break
        else:
            self.statusBar().showMessage(self.IMPORT_KEPT.format(name=name), 8000)
            return
        if discard is not None:
            self._clear_autosave(discard[0])
        self.state.set_project(project)
        self.state.dirty = True
        self._update_title()
        self.sidebar.setCurrentRow(SECTIONS.index("Dataset Explorer"))

    def dragEnterEvent(self, e) -> None:
        urls = e.mimeData().urls()
        if len(urls) == 1 and Path(urls[0].toLocalFile()).suffix.lower() in SUPPORTED_EXTENSIONS:
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        self.import_path(e.mimeData().urls()[0].toLocalFile())

    # ---- projects ---------------------------------------------------
    def _mark(self):
        """Beta.2 AUD-04 / systemic audit: the exact project state an answer is given for (identity + revision)."""
        return self.state.context(), self.state.revision

    def _discard_answer(self) -> tuple[bool, tuple | None]:
        """_confirm_discard with the deferred clear (beta.2 AUD-04 / BETA2-AUD-10): (go on?, the recovery copy to clear
        once the project has really been replaced - None when nothing was discarded)."""
        self._deferred_discard = None
        ok = self._confirm_discard(defer_clear=True)
        discard, self._deferred_discard = self._deferred_discard, None
        return ok, discard if ok else None

    def open_dialog(self) -> None:
        ok, discard = self._discard_answer()
        if not ok:
            return
        mark = self._mark()
        path, _ = QFileDialog.getOpenFileName(self, "Open project", "", PROJECT_FILTER)
        if not path:        # BETA2-AUD-10: cancelled - the unsaved project and its recovery copy are both kept
            return
        # the discard answer covers the state it was given for; a change inside the file dialog is asked about again
        if self._mark() != mark:
            ok, discard = self._discard_answer()
            if not ok:
                return
        if self.open_project(path) and discard is not None:
            self._clear_autosave(discard[0])      # only now: the discarded project has really been replaced

    def open_project(self, path: str) -> bool:
        try:
            self.state.set_project(Project.open(path))
        except ProjectError as e:
            QMessageBox.warning(self, "Open project", str(e))
            return False
        self._restore_forms()
        self._update_title()
        if self.state.project.loaded_version < 2:
            self.statusBar().showMessage("This project was saved by StatExplore 1.0. It opens unchanged; the first save "
                                         "in the 1.1 format keeps a backup copy of the original file.", 15000)
        return True

    def save_project(self) -> bool:
        p = self.state.project
        if p is None:
            return False
        if p.path is None:
            return self.save_project_as()
        return self._save_to(p.path)

    def save_project_as(self) -> bool:
        if self.state.project is None:
            return False
        ctx = self.state.context()          # beta.2 systemic audit: the file name is chosen for THIS project
        path, _ = QFileDialog.getSaveFileName(self, "Save project", "", PROJECT_FILTER)
        if not path:
            return False
        if not self.state.is_current(ctx, data=False):
            QMessageBox.information(self, "Save project", "Not saved: another project was opened while the save dialog "
                                    "was open. Save it again under the name you want.")
            return False
        if not path.lower().endswith(".sxp"):
            path += ".sxp"
        return self._save_to(Path(path))

    def _collect_forms(self) -> None:
        """UI-48 / CD-12: the current settings of pages with a form (outcome, predictors, cluster, workflow, ...) are
        saved with the project and restored when it is opened."""
        forms = self.state.project.settings.setdefault("forms", {})
        for name, page in self.pages.items():
            fn = getattr(page, "form_state", None)
            if fn is not None:
                try:
                    forms[name] = fn()
                except Exception:  # noqa: BLE001 - an incomplete form must never block saving
                    pass

    def _restore_forms(self) -> None:
        forms = (self.state.project.settings.get("forms") or {}) if self.state.project else {}
        for name, page in self.pages.items():
            fn = getattr(page, "restore_form", None)
            if fn is not None and forms.get(name):
                try:
                    fn(forms[name])
                except Exception:  # noqa: BLE001 - variables may have been removed since
                    pass

    # ---- persistence (W1.09) ----------------------------------------
    def persistence_setting(self, key: str) -> int:
        from ..core import persistence

        default = {"autosave_minutes": persistence.DEFAULT_AUTOSAVE_MINUTES, "backups": persistence.DEFAULT_BACKUPS}[key]
        try:
            return max(0, int(self.state.settings.value(f"persistence/{key}", default)))
        except (TypeError, ValueError):
            return default

    def apply_persistence_settings(self) -> None:
        minutes = self.persistence_setting("autosave_minutes")
        self.autosave_timer.stop()
        if minutes > 0:
            self.autosave_timer.start(minutes * 60_000)

    def _autosave(self) -> None:
        from ..core import persistence

        p = self.state.project
        if p is None or not self.state.dirty or self.state._busy:   # never while a task may be changing the project
            return
        try:
            self._collect_forms()
            persistence.autosave(p, p.path, self._session)
        except Exception as e:  # noqa: BLE001 - autosave must never interrupt work
            self.statusBar().showMessage(f"Autosave failed: {e}", 8000)
            return
        self._drop_recovered_entry()
        self.statusBar().showMessage("Autosaved a recovery copy (your project file is unchanged).", 4000)

    def _drop_recovered_entry(self) -> None:
        from ..core import persistence

        e = getattr(self, "_recovered_entry", None)
        if e is not None:
            try:
                persistence.discard(e)
            except OSError:
                pass
            self._recovered_entry = None

    def _clear_autosave(self, path: Path | None) -> None:
        from ..core import persistence

        try:
            persistence.clear_autosave(path, self._session)
        except OSError:
            pass

    def _announce_recovery(self) -> None:
        from ..core import persistence

        # AUD8-02: a copy another running window is still autosaving is that window's work, not an earlier session's
        if any(not e.get("possibly_live") for e in persistence.recoverable(exclude_session=self._session)):
            self.statusBar().showMessage("Unsaved work from an earlier session can be recovered: File > Recover Unsaved "
                                         "Work…", 20000)

    def recover_dialog(self) -> None:
        from ..core import persistence

        entries = persistence.recoverable(exclude_session=self._session)
        if not entries:
            QMessageBox.information(self, "Recover unsaved work", "There is no unsaved work to recover.")
            return
        for e in entries:
            name = e.get("original") or "an untitled project"
            live = bool(e.get("possibly_live"))
            r = QMessageBox.question(
                self, "Recover unsaved work",
                f"Recovery copy of {name}, autosaved {e.get('saved_at')} ({e.get('results', '?')} results).\n\n"
                + ("Another StatExplore window may still be using this copy; it can be opened but not deleted here.\n\n"
                   if live else "")
                + "Open it? It opens as an unsaved project; your original file is changed only if you save.\n"
                + ("No / Cancel: keep it." if live else "No: delete this recovery copy. Cancel: keep it for later."),
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes)
            if r == QMessageBox.Cancel:
                continue
            if r == QMessageBox.No:
                if not live:
                    persistence.discard(e)
                continue
            ok, discard = self._discard_answer()      # BETA2-AUD-10: cleared only once the copy really opened
            if not ok:
                return
            try:
                proj = Project.open(e["file"])
            except Exception as err:  # noqa: BLE001 - a damaged recovery copy is reported, never fatal (AUD4B-11)
                QMessageBox.warning(self, "Recover unsaved work", f"The recovery copy cannot be opened: {err}")
                return
            # AUD5-05: sidecar values are validated; malformed ones fall back to safe defaults
            orig = e.get("original")
            proj.path = Path(orig) if isinstance(orig, str) and orig else None
            lv = e.get("loaded_version")
            if not (isinstance(lv, int) and not isinstance(lv, bool) and lv > 0) and proj.path is not None:
                lv = persistence.file_version(proj.path)   # AUD6-06: older sidecars lack it -- ask the original file
            # AUD4B-07: the original file's format decides whether its one-time migration backup is still due
            if isinstance(lv, int) and 0 < lv <= proj.loaded_version:
                proj.loaded_version = lv
            self.state.set_project(proj)
            if discard is not None:
                self._clear_autosave(discard[0])
            # kept until this work is saved or autosaved again (AUD4B-12); AUD8-01: another live window's copy is
            # only read here, never adopted, so saving / autosaving this window cannot delete it
            self._recovered_entry = None if live else e
            self.state.dirty = True
            self._restore_forms()
            self._update_title()
            return

    def _save_to(self, path: Path) -> bool:
        old = self.state.project.path
        try:
            self._collect_forms()
            self.state.project.save(path, backups=self.persistence_setting("backups"))
        except Exception as e:
            QMessageBox.warning(self, "Save project", f"Could not save: {e}")
            return False
        self._clear_autosave(old)
        self._clear_autosave(path)
        self._drop_recovered_entry()
        self.state.dirty = False
        self._update_title()
        backup = self.state.project.backup_path
        self.statusBar().showMessage(f"Saved {path}" + (f" (the 1.0 file was kept as {backup.name})" if backup else ""),
                                     8000)
        return True

    def _confirm_discard(self, defer_clear: bool = False) -> bool:
        """`defer_clear` (import): a Discard answer does not delete the recovery copy now; its path is left in
        `_deferred_discard` (a 1-tuple) for the caller to clear when the project is really replaced."""
        if not (self.state.project and self.state.dirty):
            return True
        mark = self._mark()
        if self.state.plot_metadata_only:           # owner decision 8: say exactly what is unsaved
            r = QMessageBox.question(
                self, "Unsaved plot list", PLOT_METADATA_ONLY_PROMPT,
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        else:
            r = QMessageBox.question(self, "Unsaved changes", "Save the current project first?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if self._mark() != mark:            # beta.2: the project changed inside the question: the answer is void
            self.statusBar().showMessage("The project changed while the question was open; nothing was done. "
                                         "Try again.", 8000)
            return False
        if r == QMessageBox.Save:
            return self.save_project()
        if r == QMessageBox.Discard:
            if defer_clear:
                self._deferred_discard = (self.state.project.path,)
            else:
                self._clear_autosave(self.state.project.path)
            return True
        return False

    def closeEvent(self, e) -> None:
        ok, discard = self._discard_answer()
        if not ok:
            e.ignore()
            return
        self._closing = True            # AUD-04: an import finishing after the window closed never opens
        self.pages["R Console"].shutdown()
        self.state.wait_idle(5000)
        self.state.cleanup()
        if discard is not None:         # BETA2-AUD-10: the discarded work's copy goes only as the window really closes
            self._clear_autosave(discard[0])
        e.accept()
