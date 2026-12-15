"""v1.6.0 workstream G - the Multilevel Mediation & Moderation workspace (GUI_PAGES): form generated from the specs,
a run through the GUI with the path diagram and the estimand table drawn from the stored result, and visible typed
refusals (id, reason, supported alternative; nothing computed). Numbers are verified in test_v160_med_mediation.py."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from PySide6.QtCore import QSettings

from statexplore.core.importers import import_file

pytestmark = pytest.mark.r
FIX = Path(__file__).parent / "fixtures" / "v160" / "PF117_mlmed"
TITLE = "Multilevel Mediation & Moderation"


@pytest.fixture
def window(qtbot, tmp_path):
    """The page on its own AppState (the full MainWindow cannot start on dev/v160 29ec016: 'Scale Development' is
    registered by both ws_infra and ws_reliability -> ExtensionError; reported to the integrator)."""
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    from types import SimpleNamespace

    from statexplore.gui.pages.mlmed import MlmedPage
    from statexplore.gui.state import AppState

    st = AppState()
    page = MlmedPage(st)
    qtbot.addWidget(page)
    yield SimpleNamespace(state=st, pages={TITLE: page})
    st.wait_idle(120000)
    st.dirty = False
    st.shutdown_r()


def _project(window, tmp_path, name):
    from statexplore.core.project import Project

    df = pd.read_csv(FIX / f"{name}.csv")
    p = tmp_path / f"{name}.csv"
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    for c in df.columns:
        ds.set_variable_field(c, "measure", "nominal" if c == "cluster" else "continuous")
    window.state.set_project(Project(ds))
    return window.pages[TITLE]


def test_M0x_gui_workspace_run_diagram_estimands_and_refusal(window, qtbot, tmp_path):
    from statexplore.extensions import ws_med

    assert [(p.title, p.after) for p in ws_med.GUI_PAGES] == [(TITLE, "Survey Analysis")]
    page = _project(window, tmp_path, "med111_opp")
    page.set_request(dict(outcome=["y"], predictor=["x"], mediator=["m"], cluster=["cluster"]),
                     dict(interval="mc_independent", R=2000))
    # refused configuration first: visible id + reason + alternative, nothing computed
    page.set_request({}, dict(decomposition="none"))
    page._run()
    assert "m01.conflated_levels" in page.output.toPlainText() and "Supported alternative" in page.output.toPlainText()
    assert page.refusal.isVisible() or not page.refusal.isHidden()
    assert "m01.conflated_levels" in page.refusal.text() and page.current is None
    page.set_request({}, dict(decomposition="within_between"))
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    res = page.current
    assert res.kind == "mlmed_mediation" and res.status.value in ("ok", "warning")
    assert page.refusal.isHidden()
    page.tabs.setCurrentWidget(page.diagram)
    page.diagram.resize(700, 520)
    page.diagram.grab()                     # renders through paintEvent (offscreen)
    titles = [v for k, v in page.diagram.labels if k == "title"]
    assert titles == ["Within clusters", "Between clusters"]
    from statexplore.core import numfmt

    q = res.values["mlmed"]["quantities"]
    ind = [v for k, v in page.diagram.labels if k == "indirect"]
    assert ind[0].startswith(f"indirect = {numfmt.fmt_num(q['ind.within'])}")
    assert ind[1].startswith(f"indirect = {numfmt.fmt_num(q['ind.between'])}")
    html = page.estimands.toPlainText()
    assert "a_w b_w" in html and "a_b b_b" in html and "414 observations in 40 clusters" in html
    assert "No unmeasured confounding of the M-Y relation" in html


def test_M05_gui_moderation_route(window, qtbot, tmp_path):
    page = _project(window, tmp_path, "mod_cross")
    page.route.setCurrentIndex(page.route.findData("mlmed_moderation"))
    page.set_request(dict(outcome=["y"], predictor=["x"], moderator=["w"], cluster=["cluster"]),
                     dict(w_values="-1, 0, 1", random_slope=True))
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    assert page.current.kind == "mlmed_moderation"
    text = page.estimands.toPlainText()
    assert "cross-level moderation" in text and "conditional effect of X" in text
    page.set_request({}, dict(note="w causes the slope to change"))
    page.current = None
    page._run()
    assert "m05.causal_language" in page.refusal.text()


def test_M0x_gui_diagram_screenshot(window, qtbot, tmp_path):
    """Evidence image of the path diagram (written under the basetemp; inspected by eye during development)."""
    page = _project(window, tmp_path, "modmed_first")
    page.set_request(dict(outcome=["y"], predictor=["x"], mediator=["m"], cluster=["cluster"], moderator=["w"]),
                     dict(interval="mc_independent", R=2000, stage="first", w_values="-1, 0, 1"))
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    page.diagram.resize(720, 540)
    img = page.diagram.grab()
    assert img.save(str(tmp_path / "mlmed_diagram.png"))
    assert ("w", "w") in page.diagram.labels
    assert [v for k, v in page.diagram.labels if k == "a"][0].startswith("a_w = ")
    assert [v for k, v in page.diagram.labels if k == "indirect"][0].startswith("indirect at W = 0 = ")
