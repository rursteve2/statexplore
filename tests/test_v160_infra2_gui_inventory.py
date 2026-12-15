"""v1.6.0 INT-160-02: versioned GUI inventory. The inherited 19 sections stay unchanged and in order; every other
section is a workspace registered through the GUI_PAGES hook (docs/v1.6.0/EXTENDING.md), inserted after its anchor.
Supersedes the "== 19" pins of tests/test_gui.py::test_sidebar_sections and
tests/test_acceptance_workflow.py (kept there as historical checks of the inherited subset).

The inherited list is written out here (v1.5.1 build 2d8f5fd gui/main_window.py SECTIONS), not imported."""
from __future__ import annotations

import pytest

pytest.importorskip("pytestqt")

INHERITED_19 = [
    "Dashboard", "Dataset Explorer", "Guided Assistant", "Exploratory Data Analysis", "Visualization Studio",
    "Analysis Builder", "Missing Data & Imputation", "Statistical Screening", "Research Design",
    "Automated Model Discovery", "Model Comparison", "Validation & Uncertainty", "Mixed & Longitudinal Models",
    "Survey Analysis", "Teaching Studio 2.0", "Teaching Studio", "R Console", "Reports", "Settings",
]


@pytest.fixture
def window(qtbot):
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    yield w
    w.state.dirty = False
    w.close()


def test_INT_160_02_inventory_is_inherited_19_plus_registered_workspaces(window):
    from statexplore import extensions as ext
    from statexplore.gui.main_window import SECTIONS

    registered = [p.title for p in ext.pages()]
    assert len(INHERITED_19) == 19 and len(set(INHERITED_19)) == 19
    assert [s for s in SECTIONS if s in INHERITED_19] == INHERITED_19          # unchanged, in order
    assert sorted(set(SECTIONS) - set(INHERITED_19)) == sorted(registered)    # nothing unregistered added
    assert len(SECTIONS) == len(set(SECTIONS)) == 19 + len(registered)
    assert SECTIONS == ext.sections(INHERITED_19)                             # each page at its anchor
    for p in ext.pages():
        assert SECTIONS.index(p.title) > SECTIONS.index(p.after)
    assert window.sidebar.count() == len(SECTIONS)
    for i, name in enumerate(SECTIONS):
        window.sidebar.setCurrentRow(i)
        assert window.stack.currentIndex() == i and window.sidebar.item(i).text().startswith(name)
        assert window.stack.currentWidget() is window.pages[name]
    go = next(m for m in window.menuBar().actions() if m.text() == "&Go").menu()
    assert [a.text() for a in go.actions()] == SECTIONS                        # every section reachable from Go


def test_INT_160_02_D02_scale_development_workspace_and_explorer_shortcut(window, qtbot):
    from PySide6.QtCore import Qt

    from statexplore.gui.main_window import SECTIONS
    from statexplore.gui.pages.scale import ScalePage, ScaleWorkspace

    assert "Scale Development" in SECTIONS
    assert SECTIONS.index("Scale Development") == SECTIONS.index("Exploratory Data Analysis") + 1
    ws = window.pages["Scale Development"]
    assert isinstance(ws, ScaleWorkspace) and isinstance(ws.score, ScalePage)
    assert [ws.tabs.tabText(i) for i in range(ws.tabs.count())] == ["Development assistant", "Score definition"]   # R10 + D02 (integration)
    explorer = window.pages["Dataset Explorer"]
    tabs = [explorer.tabs.tabText(i) for i in range(explorer.tabs.count())]
    assert tabs[-1] == "Scale scoring" and not explorer.findChildren(ScalePage)   # one editor only
    window.sidebar.setCurrentRow(SECTIONS.index("Dataset Explorer"))
    qtbot.mouseClick(explorer.scale_shortcut.open_btn, Qt.LeftButton)
    assert window.stack.currentWidget() is ws
