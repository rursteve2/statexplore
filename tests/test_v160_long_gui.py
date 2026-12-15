"""v1.6.0 workstream F - GUI of L06-L08: the Longitudinal Growth & Covariance workspace (growth builder with explicit
time / units / knots, residual structures, within-between builder on D04 variables, nonlinear curves), visible typed
refusals and the plots drawn from the stored result values (viz.long_viz). Numbers: test_v160_long_fit.py."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QMessageBox

from statexplore.core.importers import import_file
from statexplore.viz.payload import check as payload_check

pytestmark = pytest.mark.r
F115 = Path(__file__).parent / "fixtures" / "v160" / "PF115_within_growth"
F116 = Path(__file__).parent / "fixtures" / "v160" / "PF116_covariance"
IDS = {"pid", "sid", "subj", "arm", "plant", "unit"}


class _Host:
    """The page on its own AppState (the MainWindow cannot start on dev/v160 29ec016: GUI_PAGES 'Scale Development' is
    registered by both ws_infra and ws_reliability -> ExtensionError; reported to the integrator)."""

    def __init__(self, state, page):
        self.state, self.page = state, page


@pytest.fixture
def window(qtbot, tmp_path):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    from statexplore.gui.pages.long_builder import LongBuilderPage
    from statexplore.gui.state import AppState

    st = AppState()
    page = LongBuilderPage(st)
    qtbot.addWidget(page)
    h = _Host(st, page)
    yield h
    st.wait_idle(120000)
    st.dirty = False
    st.shutdown_r()


def _project(window, tmp_path, folder, name):
    from statexplore.core.project import Project

    p = tmp_path / name
    shutil.copyfile(folder / name, p)
    ds = import_file(p)
    for c in ds.variables:
        ds.set_variable_field(c, "measure", "nominal" if c in IDS else "continuous")
    window.state.set_project(Project(ds))
    return window.page


def _set(combo, data):
    i = combo.findData(data)
    assert i >= 0, data
    combo.setCurrentIndex(i)


def test_L07_L08_growth_workspace_preview_fit_plots_and_refusal(window, qtbot, tmp_path):
    from statexplore.extensions import ws_long

    assert [(p.title, p.factory, p.after) for p in ws_long.GUI_PAGES] == [
        ("Longitudinal Growth & Covariance", "statexplore.gui.pages.long_builder:LongBuilderPage",
         "Structured Mixed Models")]
    page = _project(window, tmp_path, F115, "growth.csv")
    _set(page.mode, "growth")
    _set(page.outcome, "score")
    _set(page.subject, "sid")
    _set(page.time, "week")
    page.units.setText("weeks")
    _set(page.form, "piecewise")
    page.knots.setText("4")
    page.by.set_selected(["arm"])
    _set(page.random, "linear")
    page.times.setText("0; 4; 8")
    assert page.method.currentData() == "REML" and page.inference.currentData() == "satterthwaite"   # visible defaults
    page._preview()
    text = page.output.toPlainText()
    assert "Model equation" in text and "change in slope at 4 weeks" in text and "Engine: lmer" in text
    # a knot outside the analysed range: refused with id, reason and alternative; nothing computed
    page.knots.setText("12")
    page._run()
    assert "l07.knot_outside_range" in page.output.toPlainText() and "Supported alternative" in page.output.toPlainText()
    assert "l07.knot_outside_range" in page.note.text()
    page.knots.setText("4")
    page.current = None
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    res = page.current
    assert res.kind == "mixed_longitudinal" and res.status.value in ("ok", "warning"), res.messages
    out = page.output.toPlainText()
    assert "Growth: slopes and derivatives" in out and "Fitted model equation" in out
    titles = [page.tabs.tabText(i) for i in range(page.tabs.count())]
    assert "Individual trajectories and fixed curve" in titles and "Fixed curve at the declared times" in titles
    for c in page.canvases:
        assert payload_check(c.payload) == [], c.payload.title
    traces = next(c.payload for c in page.canvases if c.payload.title.startswith("Individual"))
    fixed = next(ly for ly in traces.layers if ly.id == "fixed")
    assert set(fixed.rows["series"]) == {"arm = A", "arm = B"}       # one curve per declared profile


def test_L08_residual_structure_workspace_refusal_then_fit(window, qtbot, tmp_path):
    page = _project(window, tmp_path, F116, "irregular.csv")
    _set(page.outcome, "y")
    _set(page.subject, "subj")
    _set(page.time, "time")
    page.units.setText("months")
    _set(page.random, "none")
    _set(page.residual, "ar1")
    page._run()
    assert "l08.resid.ar1_irregular" in page.output.toPlainText()
    _set(page.residual, "car1")
    assert [page.inference.itemData(i) for i in range(page.inference.count())] == ["satterthwaite", "kenward_roger", "z"]
    _set(page.random, "intercept")
    assert [page.inference.itemData(i) for i in range(page.inference.count())] == ["z"]   # nlme lme: z only
    page.current = None
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    assert page.current.values["engine_choice"] == "lme"
    assert "Residual covariance matrix (by occasion)" in page.output.toPlainText()


def test_L06_within_between_workspace(window, qtbot, tmp_path, monkeypatch):
    page = _project(window, tmp_path, F115, "wb.csv")
    _set(page.mode, "wb")
    _set(page.outcome, "y")
    _set(page.subject, "pid")
    _set(page.wb_x, "x")
    page._run()
    assert "Create the within / between variables first" in page.output.toPlainText()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    page._make_wb()
    assert "x_within_pid" not in window.state.dataset.variables          # nothing created without confirmation
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    page._make_wb()
    assert "x_within_pid" in window.state.dataset.variables and "x_mean_pid" in page.wb_info.text()
    page.covariates.set_selected(["z"])
    page.current = None
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    out = page.output.toPlainText()
    assert "Within-between and contextual effects" in out and "contextual effect" in out
    titles = [page.tabs.tabText(i) for i in range(page.tabs.count())]
    assert any(t.startswith("Between pid") for t in titles) and any(t.startswith("Within pid") for t in titles)
    for c in page.canvases:
        assert payload_check(c.payload) == [], c.payload.title


def test_L08_nonlinear_workspace(window, qtbot, tmp_path):
    page = _project(window, tmp_path, F116, "asymp.csv")
    _set(page.mode, "nonlinear")
    _set(page.outcome, "height")
    _set(page.subject, "plant")
    _set(page.time, "day")
    page.units.setText("days")
    page.times.setText("0; 4")
    assert [page.method.itemData(i) for i in range(page.method.count())] == ["ML"]
    page.current = None
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    assert page.current.status.value in ("ok", "warning"), page.current.messages
    assert "Asym + u[plant]" in page.output.toPlainText()
