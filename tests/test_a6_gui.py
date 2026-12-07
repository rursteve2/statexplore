"""alpha.6 workstream E (GUI): EXT-A5-05 responsive layout, REQ-06 Studio favourites / recents / persistence, and
isolated profiles (directive section 6). Offscreen Qt; geometry at simulated scale factors runs in subprocesses with
QT_SCALE_FACTOR (simulated display scaling: physical DPI is checked on the owner's real display)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")     # real glyph widths (lessons: Screenshots)

import pytest  # noqa: E402

FX = Path(__file__).parent / "fixtures"
V10 = FX / "v1_0_project.sxp"          # four historical results (Analysis Builder linear regression among them)

# ---- EXT-A5-05: geometry at common sizes and simulated scaling ---------------------------------------------------

# Uses only MainWindow / SECTIONS (no alpha.6 API), so the same check shows the defect on alpha.5 code.
GEOMETRY_SCRIPT = r'''
import json, os, sys
import PySide6.QtCore as qc
_Base = qc.QSettings
class _Isolated(_Base):      # belt and braces (also for older code without profiles): never the registry
    def __init__(self, *a, **k):
        super().__init__(os.path.join(os.environ["STATEXPLORE_PROFILE_DIR"], "iso.ini"), _Base.IniFormat)
qc.QSettings = _Isolated
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QSplitter
app = QApplication(sys.argv)
from statexplore.gui.main_window import MainWindow, SECTIONS
from statexplore.gui.state import AppState
W, H, project, out, shot = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
w = MainWindow(AppState()); w.resize(W, H); w.show(); app.processEvents()
w.open_project(project); app.processEvents()
ab = w.pages["Analysis Builder"]
ab.select_analysis("lm")
for k in range(ab.history.count()):
    if "Linear regression" in ab.history.itemText(k):
        ab.history.setCurrentIndex(k); ab._show_history(k); break

def main_split(page):
    for s in page.findChildren(QSplitter):
        if s.orientation() != Qt.Horizontal:
            continue
        p, nested = s.parentWidget(), False
        while p is not None and p is not page:
            nested = nested or isinstance(p, QSplitter); p = p.parentWidget()
        if not nested:
            return s
info = {"win": [w.width(), w.height()], "min": [w.minimumSizeHint().width(), w.minimumSizeHint().height()],
        "dpr": app.devicePixelRatio(), "pages": {}}
for i, name in enumerate(SECTIONS):
    w.sidebar.setCurrentRow(i); app.processEvents(); app.processEvents()
    page = w.stack.currentWidget()
    s = main_split(page)
    info["pages"][name] = {"w": page.width(), "min": page.minimumSizeHint().width(),
                           "split": s.sizes() if s is not None and s.isVisible() else None}
    if name == "Analysis Builder" and shot:
        w.grab().save(shot)
json.dump(info, open(out, "w"))
w.state.dirty = False; w.state.shutdown_r(); w.close()
'''

PANEL_PAGES = ["Guided Assistant", "Exploratory Data Analysis", "Visualization Studio", "Analysis Builder",
               "Statistical Screening", "Research Design", "Automated Model Discovery", "Model Comparison",
               "Validation & Uncertainty", "Mixed & Longitudinal Models", "Survey Analysis", "Teaching Studio"]


def _geometry(tmp_path, width, height, scale):
    tag = f"{width}x{height}_{scale}"
    proj = tmp_path / f"p_{tag}.sxp"
    shutil.copy(V10, proj)
    (tmp_path / "geo.py").write_text(GEOMETRY_SCRIPT, encoding="utf-8")
    shot = tmp_path / f"ab_{tag}.png"
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=str(scale),
               QT_QPA_FONTDIR=os.environ.get("QT_QPA_FONTDIR", r"C:\Windows\Fonts"),
               STATEXPLORE_PROFILE_DIR=str(tmp_path / f"profile_{tag}"))
    r = subprocess.run([sys.executable, str(tmp_path / "geo.py"), str(width), str(height), str(proj),
                        str(tmp_path / f"{tag}.json"), str(shot)], capture_output=True, text=True, timeout=600, env=env)
    assert r.returncode == 0, r.stderr[-3000:]
    evidence = os.environ.get("STATEXPLORE_EVIDENCE")
    if evidence:
        Path(evidence).mkdir(parents=True, exist_ok=True)
        shutil.copy(shot, Path(evidence) / f"EXT-A5-05_AB_{tag}_simulated.png")
    return json.loads((tmp_path / f"{tag}.json").read_text())


# logical sizes: 1920x1080 at 125 % = 1536x864, at 150 % = 1280x720; 1366x768 at 100 % and 125 % (1093x614);
# 1280x720 at 100 %; 2560x1440 at 100 % (passed before; must keep passing)
@pytest.mark.parametrize("width,height,scale", [(1536, 864, 1.25), (1280, 720, 1.5), (1366, 768, 1),
                                                (1093, 614, 1.25), (1280, 720, 1), (2560, 1440, 1)])
def test_ext_a5_05_every_page_fits_and_results_keep_their_width(tmp_path, width, height, scale):
    info = _geometry(tmp_path, width, height, scale)
    # the window fits the (logical) screen: alpha.5 forced 1289 x 744 at 1280 x 720
    assert info["win"][0] <= width and info["win"][1] <= height, info["win"]
    for name, p in info["pages"].items():
        assert p["min"] <= p["w"], f"{name}: content needs {p['min']} px but the page has {p['w']} (clipped)"
    for name in PANEL_PAGES:
        sizes = info["pages"][name]["split"]
        assert sizes, name
        result, total = sizes[-1], sum(sizes)
        # alpha.5 at 1536 x 864: Analysis Builder 372 px (clipped page), Guided Assistant 138 px
        assert result >= 360, (name, sizes)
        assert result >= 0.4 * total - 2, (name, sizes)


# ---- EXT-A5-05: toggles, shortcuts, navigation, accessibility (in process) ---------------------------------------

@pytest.fixture
def window(qtbot, tmp_path):
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    w.resize(1536, 864)
    w.show()
    qtbot.waitExposed(w)
    yield w
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def _go(w, qtbot, name):
    from statexplore.gui.main_window import SECTIONS

    w.sidebar.setCurrentRow(SECTIONS.index(name))
    qtbot.wait(30)


def test_ext_a5_05_toggle_buttons_shortcuts_and_expanded_results(window, qtbot):
    from PySide6.QtGui import QKeySequence

    w = window
    _go(w, qtbot, "Analysis Builder")
    p = w.panels["Analysis Builder"]
    assert not p.sides_collapsed()
    # visible, named toggle buttons with shortcuts
    for key, seq in (("nav", "Ctrl+B"), ("options", "Ctrl+Shift+O"), ("expand", "Ctrl+Shift+M")):
        b = w.toggle_buttons[key]
        assert b.isVisible() and b.accessibleName() and seq in b.toolTip()
        assert b.defaultAction().shortcut() == QKeySequence(seq)
    # options pane: collapse and restore (shortcut through the window's action)
    w.act_options.trigger()
    qtbot.wait(30)
    sizes = p.split.sizes()
    assert p.sides_collapsed() and sizes[-1] == sum(sizes) and not w.act_options.isChecked()
    w.act_options.trigger()
    qtbot.wait(30)
    assert not p.sides_collapsed() and all(s > 0 for s in p.split.sizes())
    # navigation sidebar
    w.act_nav.trigger()
    assert w.sidebar.isHidden()
    w.act_nav.trigger()
    assert not w.sidebar.isHidden()
    # expanded results: sidebar and options hidden, follows page changes, restores everything
    before = p.split.sizes()
    w.act_expand.trigger()
    qtbot.wait(30)
    assert w.sidebar.isHidden() and p.sides_collapsed()
    _go(w, qtbot, "Automated Model Discovery")
    assert w.panels["Automated Model Discovery"].sides_collapsed()
    _go(w, qtbot, "Analysis Builder")
    w.act_expand.trigger()
    qtbot.wait(30)
    assert not w.sidebar.isHidden() and not p.sides_collapsed()
    assert abs(p.split.sizes()[-1] - before[-1]) <= 4
    # a page without list / options panes: the toggle is disabled WITH its reason
    _go(w, qtbot, "Dashboard")
    assert not w.act_options.isEnabled() and "Unavailable" in w.act_options.toolTip()


def test_ext_a5_05_keyboard_shortcuts_reach_the_actions(window, qtbot):
    from PySide6.QtCore import Qt

    w = window
    _go(w, qtbot, "Teaching Studio")
    w.activateWindow()
    w.sidebar.setFocus()
    qtbot.keyClick(w.sidebar, Qt.Key_B, Qt.ControlModifier)
    assert w.sidebar.isHidden()
    qtbot.keyClick(w, Qt.Key_B, Qt.ControlModifier)
    assert not w.sidebar.isHidden()
    qtbot.keyClick(w.sidebar, Qt.Key_O, Qt.ControlModifier | Qt.ShiftModifier)
    qtbot.wait(30)
    assert w.panels["Teaching Studio"].sides_collapsed()
    qtbot.keyClick(w.sidebar, Qt.Key_M, Qt.ControlModifier | Qt.ShiftModifier)
    qtbot.wait(30)
    assert w.sidebar.isHidden() and w.act_expand.isChecked()
    qtbot.keyClick(w, Qt.Key_M, Qt.ControlModifier | Qt.ShiftModifier)
    qtbot.wait(30)
    assert not w.sidebar.isHidden()


def test_ext_a5_05_every_page_reachable_without_the_sidebar(window, qtbot):
    from statexplore.gui.main_window import SECTIONS

    w = window
    w.act_nav.trigger()
    assert w.sidebar.isHidden()
    go = next(m for m in w.menuBar().actions() if m.text() == "&Go").menu()
    acts = go.actions()
    assert [a.text() for a in acts] == SECTIONS
    for i, a in enumerate(acts):
        a.trigger()
        assert w.stack.currentIndex() == i


def test_ext_a5_05_user_layout_is_kept_and_reset_restores_the_automatic_layout(window, qtbot):
    w = window
    _go(w, qtbot, "Survey Analysis")
    p = w.panels["Survey Analysis"]
    qtbot.wait(30)
    auto = p.split.sizes()
    p.split.splitterMoved.emit(500, 1)            # a user drag
    p.split.setSizes([700, sum(auto) - 700])
    w.resize(1400, 860)
    qtbot.wait(50)
    assert p.user_adjusted and p.split.sizes()[0] >= 600       # the user's wide options pane is not overridden
    w.resize(1536, 864)
    w.reset_layout()
    qtbot.wait(30)
    assert not p.user_adjusted and abs(p.split.sizes()[0] - auto[0]) <= 4
    # the result pane can never be dragged below its minimum, the options pane may collapse completely
    assert not p.split.isCollapsible(p.result) and p.split.widget(p.result).minimumWidth() >= 360
    assert all(p.split.isCollapsible(i) for i in p.sides())


def test_ext_a5_05_results_scroll_instead_of_breaking_words(window, qtbot):
    """Narrow result views keep table cells at word width and scroll horizontally (no character-by-character
    wrapping); every list / options pane scrolls instead of clipping its controls."""
    from PySide6.QtGui import QTextOption
    from PySide6.QtWidgets import QAbstractScrollArea, QTextBrowser

    w = window
    for name in ("Analysis Builder", "Survey Analysis", "Teaching Studio", "Model Comparison"):
        p = w.panels[name]
        for i in p.sides():
            assert isinstance(p.split.widget(i), QAbstractScrollArea), (name, i)
    out = w.pages["Teaching Studio"].output
    assert isinstance(out, QTextBrowser) and out.wordWrapMode() == QTextOption.WordWrap
    _go(w, qtbot, "Teaching Studio")
    row = "".join(f"<td>VeryLongUnbreakableColumnHeading{k}</td>" for k in range(8))
    out.setHtml(f"<table border=1><tr>{row}</tr></table>")
    w.panels["Teaching Studio"].split.setSizes([900, 360])
    qtbot.wait(50)
    bar = out.horizontalScrollBar()
    assert bar.maximum() > 0                       # reachable by scrolling ...
    doc_w = out.document().idealWidth()
    assert doc_w > out.viewport().width()          # ... because words were not broken to fit


def test_ext_a5_05_action_rows_wrap_instead_of_widening_the_panel(qtbot):
    from PySide6.QtWidgets import QPushButton

    from statexplore.gui.widgets.result_actions import ResultActions

    ra = ResultActions()
    for k in range(6):
        ra.add(f"k{k}", f"Rather long action {k}…", "help", lambda: None)
    qtbot.addWidget(ra)
    widest = max(b.sizeHint().width() for b in ra.findChildren(QPushButton))
    assert ra.minimumSizeHint().width() <= widest + 20      # alpha.5: the sum of all six buttons
    assert ra.row.heightForWidth(widest + 10) > ra.row.heightForWidth(10 * widest)   # wraps onto more lines
    ra.resize(widest + 10, ra.row.heightForWidth(widest + 10) + 40)
    ra.show()
    qtbot.wait(20)
    for b in ra.findChildren(QPushButton):           # no button is cut off
        assert b.geometry().right() <= ra.width() and b.width() >= b.minimumSizeHint().width()


def test_ext_a5_05_accessible_names_and_focus(window, qtbot):
    from PySide6.QtCore import Qt

    w = window
    assert w.sidebar.accessibleName() == "Workspaces"
    for k in range(w.sidebar.count()):
        assert w.sidebar.item(k).toolTip()          # full names while the compact sidebar elides
    for b in w.toggle_buttons.values():
        assert b.accessibleName() and b.focusPolicy() & Qt.TabFocus
    # compact sidebar on smaller windows, wide again on large ones
    w.resize(1280, 720)
    qtbot.wait(30)
    assert w.width() < 1400 and w.sidebar.width() == 220
    w.resize(1920, 1080)
    qtbot.wait(30)
    assert w.sidebar.width() == 270


# ---- isolated profiles (directive section 6) -------------------------------------------------------------------------

def test_profile_settings_recovery_snapshots_and_user_library_stay_in_the_profile(tmp_path, monkeypatch, qtbot):
    from PySide6.QtCore import QSettings

    from statexplore.core import console_import, persistence
    from statexplore.gui.settings import app_settings
    from statexplore.rbridge import package_manager

    lad = tmp_path / "localappdata"
    lad.mkdir()
    prof = tmp_path / "profile"
    monkeypatch.setenv("LOCALAPPDATA", str(lad))
    monkeypatch.setenv("STATEXPLORE_PROFILE_DIR", str(prof))
    monkeypatch.delenv("STATEXPLORE_RECOVERY_DIR", raising=False)
    monkeypatch.delenv("STATEXPLORE_USER_LIB_ROOT", raising=False)
    s = app_settings()
    assert s.format() == QSettings.IniFormat and Path(s.fileName()) == prof / "settings.ini"
    s.setValue("a6/probe", "x")
    s.sync()
    assert (prof / "settings.ini").is_file() and app_settings().value("a6/probe") == "x"
    assert persistence.recovery_dir() == prof / "recovery"

    class _P:
        path = None
    assert console_import.snapshot_dir(_P()) == prof / "snapshots"
    assert package_manager.user_library("4.6.2") == prof / "StatExplore" / "R" / "4.6" / "user-library"
    # a whole window session with settings writes leaves nothing in %LOCALAPPDATA%
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    assert Path(w.state.settings.fileName()) == prof / "settings.ini"
    w.state.settings.setValue("persistence/backups", 2)
    w.pages["Mixed & Longitudinal Models"].main_split.splitterMoved.emit(10, 1)   # saves the layout
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()
    assert list(lad.iterdir()) == []


def test_profile_precedence_and_default_unchanged(tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings

    from statexplore.core import persistence
    from statexplore.gui.settings import app_settings
    from statexplore.rbridge import package_manager

    monkeypatch.setenv("STATEXPLORE_PROFILE_DIR", str(tmp_path / "profile"))
    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "explicit_rec"))
    monkeypatch.setenv("STATEXPLORE_USER_LIB_ROOT", str(tmp_path / "explicit_lib"))
    assert persistence.recovery_dir() == tmp_path / "explicit_rec"          # explicit variables keep precedence
    assert package_manager.user_library("4.6.2").is_relative_to(tmp_path / "explicit_lib")
    # without a profile: exactly the earlier locations (registry settings object, %LOCALAPPDATA% folders)
    monkeypatch.delenv("STATEXPLORE_PROFILE_DIR")
    monkeypatch.delenv("STATEXPLORE_RECOVERY_DIR")
    monkeypatch.delenv("STATEXPLORE_USER_LIB_ROOT")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lad"))
    s = app_settings()          # constructed only; nothing is read or written
    assert (s.organizationName(), s.applicationName()) == ("StatExplore", "StatExplore")
    assert s.format() == QSettings.NativeFormat
    assert persistence.recovery_dir() == tmp_path / "lad" / "StatExplore" / "recovery"
    assert package_manager.user_library("4.6.2") == tmp_path / "lad" / "StatExplore" / "R" / "4.6" / "user-library"


def test_profile_command_line_argument(tmp_path, monkeypatch):
    from statexplore.core.profile import PROFILE_ENV, take_profile_argument

    monkeypatch.delenv(PROFILE_ENV, raising=False)
    rest = take_profile_argument(["--profile", str(tmp_path / "p1"), "data.csv"])
    assert rest == ["data.csv"] and Path(os.environ[PROFILE_ENV]) == (tmp_path / "p1").resolve()
    assert (tmp_path / "p1").is_dir()
    assert take_profile_argument([f"--profile={tmp_path / 'p2'}", "--selftest"]) == ["--selftest"]
    assert Path(os.environ[PROFILE_ENV]) == (tmp_path / "p2").resolve()
    for bad in (["--profile"], ["--profile", "--selftest"], ["--profile="]):
        with pytest.raises(ValueError, match="needs a directory"):
            take_profile_argument(bad)


def test_profile_missing_directory_is_refused_without_stderr(monkeypatch):
    """A windowed (frozen) build has no stderr (lessons): the refusal must not crash."""
    from statexplore import __main__ as entry

    monkeypatch.setattr(sys, "argv", ["statexplore", "--profile"])
    monkeypatch.setattr(sys, "stderr", None)
    assert entry.main() == 2


def test_profile_every_settings_object_comes_from_the_factory():
    """No module constructs its own QSettings (a missed one would still write to the registry under a profile)."""
    import re

    src = Path(__file__).resolve().parents[1] / "src" / "statexplore"
    offenders = []
    for f in src.rglob("*.py"):
        if f.name in ("settings.py", "ata_gui.py"):
            continue
        if re.search(r"QSettings\(\s*[\"']", f.read_text(encoding="utf-8")):
            offenders.append(str(f.relative_to(src)))
    assert offenders == []


# ---- REQ-06: Studio favourites / recents, persistence and project isolation -------------------------------------

def _studio(qtbot, tmp_path, name):
    import numpy as np
    import pandas as pd

    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.gui.pages.studio import StudioPage
    from statexplore.gui.state import AppState

    rng = np.random.default_rng(3)
    p = tmp_path / f"{name}.csv"
    pd.DataFrame({"x": rng.normal(size=30), "y": rng.normal(size=30), "g": rng.choice(["a", "b"], 30)}).to_csv(
        p, index=False)
    st = AppState()
    st.set_project(Project(import_file(p)))
    page = StudioPage(st)
    qtbot.addWidget(page)
    return st, page


def _rec(name, fav=False):
    return {"schema": 1, "name": name, "mode": "raw", "engine": "auto", "engine_b": "auto", "overrides": {},
            "payload_id": f"pid-{name}", "created": "2026-12-07T10:00:00", "favourite": fav,
            "raw_spec": {"plot_type": "scatter", "x": "x", "y": "y"}}


def test_req_06_studio_saved_favourites_and_recents_survive_save_and_reopen_per_project(qtbot, tmp_path):
    from statexplore.core.project import Project

    st, page = _studio(qtbot, tmp_path, "one")
    viz = st.project.settings.setdefault("viz", {})
    viz["saved"] = [_rec("first"), _rec("second")]
    viz["recent"] = [_rec("recent-a"), _rec("recent-b")]
    page.refresh()
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("saved"))
    page.saved.setCurrentRow(1)
    st.dirty = False
    page.toggle_favourite()
    assert st.dirty and viz["saved"][1]["favourite"] is True
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("recent"))
    page.saved.setCurrentRow(0)
    st.dirty = False
    page.remove_saved()                               # removing a recent plot is a project change (saved with it)
    assert st.dirty and [r["name"] for r in viz["recent"]] == ["recent-b"]
    assert not page.fav_btn.isEnabled() and "Unavailable" in page.fav_btn.toolTip()
    path = tmp_path / "one.sxp"
    st.project.save(path)
    # reopen: saved / favourite / recent are back
    st2, page2 = _studio(qtbot, tmp_path, "two")
    st2.set_project(Project.open(path))
    page2.saved_filter.setCurrentIndex(page2.saved_filter.findData("favourites"))
    assert page2.saved.count() == 1 and page2.saved.item(0).text().startswith("★ second")
    page2.saved_filter.setCurrentIndex(page2.saved_filter.findData("recent"))
    assert page2.saved.count() == 1 and "recent-b" in page2.saved.item(0).text()
    # project isolation: another project shows none of them
    st3, page3 = _studio(qtbot, tmp_path, "three")
    for f in ("saved", "favourites", "recent"):
        page3.saved_filter.setCurrentIndex(page3.saved_filter.findData(f))
        assert page3.saved.count() == 0
    for s in (st, st2, st3):
        s.cleanup()


def test_req_06_drawing_a_plot_records_it_as_recent_and_marks_the_project_changed(qtbot, tmp_path):
    from types import SimpleNamespace

    st, page = _studio(qtbot, tmp_path, "rec")
    snap = {"mode": "raw", "requested": ["auto"], "style": {}, "raw_spec": {"plot_type": "scatter"}}
    page.last = {"snapshot": snap, "payload": SimpleNamespace(title="scatter", plot_type="scatter", payload_id="pid")}
    st.dirty = False
    page._remember_recent()
    assert st.dirty and st.project.settings["viz"]["recent"][0]["payload_id"] == "pid"
    st.cleanup()


def test_req_06_studio_list_choice_and_keyboard(qtbot, tmp_path):
    from PySide6.QtCore import Qt

    st, page = _studio(qtbot, tmp_path, "kb")
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("recent"))
    st2, page2 = _studio(qtbot, tmp_path, "kb2")       # a later session (same profile) shows the same list
    assert page2.saved_filter.currentData() == "recent"
    page2.saved_filter.setCurrentIndex(page2.saved_filter.findData("saved"))
    st.project.settings.setdefault("viz", {})["saved"] = [_rec("k1")]
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("saved"))
    page.refresh()
    page.show()
    qtbot.waitExposed(page)
    page.activateWindow()
    qtbot.waitUntil(lambda: page.isActiveWindow(), timeout=3000)
    page.saved.setCurrentRow(0)
    page.saved.setFocus()
    qtbot.keyClick(page.saved, Qt.Key_D, Qt.ControlModifier)          # Ctrl+D: favourite
    assert st.project.settings["viz"]["saved"][0]["favourite"] is True
    qtbot.keyClick(page.saved, Qt.Key_Delete)                          # Delete: remove
    assert st.project.settings["viz"]["saved"] == []
    assert page.saved.accessibleName() and page.saved_filter.accessibleName()
    for s in (st, st2):
        s.cleanup()


def test_req_06_builder_favourites_and_recents_persist_per_profile_not_per_project(tmp_path, monkeypatch):
    """Analysis Builder favourites / recents are user preferences: kept across sessions in the profile's settings,
    separate for another profile (and never part of a project or result)."""
    from statexplore.gui.preferences import BuilderPreferences
    from statexplore.gui.settings import app_settings

    monkeypatch.setenv("STATEXPLORE_PROFILE_DIR", str(tmp_path / "pa"))
    BuilderPreferences(app_settings()).toggle_favourite("lm")
    BuilderPreferences(app_settings()).add_recent("anova_oneway")
    later = BuilderPreferences(app_settings())
    assert later.favourites() == ["lm"] and later.recents() == ["anova_oneway"]
    monkeypatch.setenv("STATEXPLORE_PROFILE_DIR", str(tmp_path / "pb"))
    other = BuilderPreferences(app_settings())
    assert other.favourites() == [] and other.recents() == []
