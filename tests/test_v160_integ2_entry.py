"""v1.6.0 workstream J (integ2): entry points from the inherited Research Design, Automated Model Discovery and
Statistical Screening workspaces into the verified v1.6.0 workspaces (real MainWindow, offscreen).

A link only SHOWS the v1.6.0 workspace: nothing is transferred, preselected or fitted, no result or setting of the
project changes, and the inherited page keeps its own controls (the bar is an addition below them; the ATA page checks
of ATA-201 / ATA-202 read the page's own form, buttons and results, which are unchanged)."""
from __future__ import annotations

import pytest

LINKS = {"Research Design": "Simulation Power", "Automated Model Discovery": "Structured Model Discovery",
         "Statistical Screening": "Structured Mixed Models"}


@pytest.fixture
def window(qtbot, tmp_path):
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    csv = tmp_path / "d.csv"
    csv.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    w = MainWindow(AppState())
    w.state.set_project(Project(import_file(csv)))
    yield w
    w.state.dirty = False
    w.close()


@pytest.mark.parametrize("origin", sorted(LINKS))
def test_J_E_inherited_workspace_links_show_the_v160_workspace_only(window, origin):
    import json

    from statexplore.gui.main_window import SECTIONS

    target = LINKS[origin]
    window.sidebar.setCurrentRow(SECTIONS.index(origin))
    bar = window.pages[origin].related_workspaces
    assert list(bar.buttons) == [target]
    before = (len(window.state.project.results), json.dumps(window.state.project.settings, sort_keys=True, default=str),
              window.state.dirty)
    bar.buttons[target].click()
    assert window.sidebar.currentRow() == SECTIONS.index(target)
    after = (len(window.state.project.results), json.dumps(window.state.project.settings, sort_keys=True, default=str),
             window.state.dirty)
    assert after == before


def test_J_E_inherited_page_controls_are_unchanged(window):
    """The inherited pages' own widgets come first, the bar last; the Guided Assistant's ATA-202 surfaces (boxes,
    open_buttons, status_label) are the inherited ones."""
    for origin in LINKS:
        lay = window.pages[origin].layout()
        assert lay.itemAt(lay.count() - 1).widget() is window.pages[origin].related_workspaces
    ga = window.pages["Guided Assistant"]
    ga.answer("objective", "compare")
    assert ga.boxes["survey"].isVisibleTo(ga) and ga.status_label.text().startswith("<b>")
