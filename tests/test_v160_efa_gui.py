"""v1.6.0 workstream D: the Factor Analysis workspace (offscreen Qt): registered page, refusals shown with id / reason /
alternative before R, a real EFA run rendered with the pattern / structure heat map (numbers = the stored values),
compare & select (explicit, recorded in the project), automatic deletion disabled with its refusal id."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("pytestqt")

from PySide6.QtCore import Qt  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.gui.state import AppState  # noqa: E402

F111 = Path(__file__).parent / "fixtures" / "v160" / "PF111_factor_matrices"


@pytest.fixture
def page(qtbot):
    from statexplore.gui.pages.factor import FactorPage

    st = AppState()
    st.set_project(Project(import_file(F111 / "cont12.csv")))
    pg = FactorPage(st)
    qtbot.addWidget(pg)
    pg.items.set_selected(list(st.dataset.variables))
    yield pg
    st.wait_idle(60000)
    st.shutdown_r()


def _set(w, value):
    from PySide6.QtWidgets import QCheckBox, QComboBox

    if isinstance(w, QComboBox):
        w.setCurrentIndex(w.findData(value))
    elif isinstance(w, QCheckBox):
        w.setChecked(bool(value))
    else:
        w.setValue(value)


def test_F_gui_page_registered_after_analysis_builder():
    from statexplore.gui.main_window import SECTIONS

    assert "Factor Analysis" in SECTIONS
    assert SECTIONS.index("Factor Analysis") > SECTIONS.index("Analysis Builder")


def test_F_gui_tabs_and_automatic_deletion_disabled_with_id(page):
    titles = [page.tabs.tabText(i) for i in range(page.tabs.count())]
    assert titles == ["1 Matrix & suitability", "2 Number of factors", "3 PCA", "4 EFA", "5 Compare & select"]
    assert not page.auto_btn.isEnabled() and "f09.auto_delete" in page.auto_note.ids()


def test_F02_gui_refusal_shown_before_r(page):
    _set(page.route_widgets["fa_efa"]["n_factors"], 10)
    page._run("fa_efa")
    html = page.output.toHtml()
    assert "f02.efa.too_many_factors" in html and "Supported alternative" in html and "Nothing was computed" in html
    assert "f02.efa.too_many_factors" in page.note.ids()
    assert page.state.project.results == []


def test_F05_gui_auto_select_refused(page):
    _set(page.route_widgets["fa_retention"]["auto_select"], True)
    page._run("fa_retention")
    assert "f05.retention.auto_select" in page.output.toHtml()


def test_F07_F09_gui_efa_heat_map_compare_and_select(page, qtbot):
    w = page.route_widgets["fa_efa"]
    _set(w["n_factors"], 3)
    _set(w["rotation"], "oblimin")
    page._run("fa_efa")
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    res = page.current
    assert res.kind == "fa_efa" and res.values.get("refusal") is None
    sup = res.values["supplement"]["factor"]
    P, Phi = np.array(sup["pattern"]), np.array(sup["phi"])
    items, facs, vals, label = page.heat_cells()
    assert facs == ["F1", "F2", "F3"] and len(items) == 12 and "PATTERN" in label
    assert np.allclose(vals, P)
    assert page.heat.rowCount() == 12 and page.heat.columnCount() == 3
    page.heat_kind.setCurrentIndex(page.heat_kind.findData("structure"))
    _items, _f, vals_s, label_s = page.heat_cells()
    assert "STRUCTURE" in label_s and np.allclose(vals_s, P @ Phi)
    assert "STRUCTURE" in page.heat_label.text()
    # a second, orthogonal solution; then compare & select
    _set(w["rotation"], "varimax")
    page.current = None
    page._run("fa_efa")
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    assert page.result_list.count() == 2
    for i in range(2):
        page.result_list.item(i).setCheckState(Qt.Checked)
    page._compare()
    assert "Side-by-side comparison" in page.output.toHtml() and "same sample as the reference" in page.output.toHtml()
    page.sel_reason.setText("three factors as designed")
    page._record_selection()                                       # not confirmed: nothing recorded
    assert "sx_factor_selection" not in page.state.project.settings
    page.sel_confirm.setChecked(True)
    page._record_selection()
    rec = page.state.project.settings["sx_factor_selection"]
    assert rec["payload"] == "sx-factor-selection/1" and rec["entries"][0]["reason"] == "three factors as designed"
    page._publication()
    assert "Publication table" in page.output.toHtml()
