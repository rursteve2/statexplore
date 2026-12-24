"""v1.7.0 workstream gui (A03 GUI side, with R): the CFA / SEM page fits in the background through AppState.run_r,
records the fit on the model slot only when it is exactly the current model on the current data, exports a CURRENT
result, refuses to export it after a model edit (sem.state.stale) until a successful refit, and a cancelled fit
records nothing.

Oracle: the foundation's fitted-state rules (analysis/sem/state.py) and the exporter's export_guard; lavaan's numbers
are verified against independent references by workstreams oracle / B, not here (here only: the GUI shows the
contract's parameter table and the fit is converged).
"""
from __future__ import annotations

import threading
from pathlib import Path

import pytest

pytest.importorskip("pytestqt")

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
SEM = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\nB ~ A\n"


@pytest.fixture
def page(qtbot):
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(Project(import_file(INPUTS / "continuous.csv")))
    p = SemPage(st)
    yield p
    st.dirty = False
    p.close()
    st.cleanup()


def _wait_fit(qtbot, page):
    qtbot.waitUntil(lambda: not page.ctl.fitting, timeout=240000)


def test_GUI_A03_fit_current_export_then_stale_refused(page, qtbot, tmp_path):
    from statexplore.export.bundle import ExportError

    c = page.ctl
    assert c.edit_syntax(SEM)
    assert page.btn["fit"].isEnabled() and not page.btn["cancel"].isEnabled()
    assert page.fit()
    assert page.btn["cancel"].isEnabled() and not page.btn["fit"].isEnabled()
    _wait_fit(qtbot, page)
    r = page.results.result
    assert r is not None and r.status.value in ("ok", "warning"), r.messages
    sem = r.values["sem"]
    assert sem["state"] == "fitted" and sem["convergence"]["converged"]
    assert c.slot.fitted.result_id == r.id and c.status().current
    assert r in c.project.results and page.current is r
    assert page.results.banner.text().startswith("Current result")
    assert "Parameter estimates" in [t.name for t in page.results.tables]
    est = {(row[0], row[1], row[2]): row for row in next(t for t in page.results.tables
                                                         if t.name == "Parameter estimates").rows}
    assert ("B", "~", "A") in est
    out = tmp_path / "current"
    out.mkdir()
    paths = page.results.export_to(out)                    # current: exported
    assert paths
    # model edit -> previous result: export refused before anything is written
    assert c.edit_syntax(SEM + "a1 ~~ b1\n")
    assert page.results.banner.text().startswith("Previous results — model changed")
    stale = tmp_path / "stale"
    stale.mkdir()
    with pytest.raises(ExportError, match="sem.state.stale"):
        page.results.export_to(stale)
    assert list(stale.iterdir()) == []
    # a successful refit makes the new model current
    assert page.fit()
    _wait_fit(qtbot, page)
    r2 = page.results.result
    assert r2.id != r.id and c.slot.fitted.result_id == r2.id and c.status().current
    assert page.results.banner.text().startswith("Current result")


def test_GUI_cancelled_fit_records_nothing(page, qtbot, monkeypatch):
    from statexplore.gui.sem import controller as C

    c = page.ctl
    assert c.edit_syntax(SEM)
    started = threading.Event()

    def slow_fit(session, ds, model, title=None):          # a long R request, then cancelled from the GUI
        started.set()
        return session.run(ds, kind="sem", title="slow", body="Sys.sleep(120)\n", packages=[], inputs={})

    monkeypatch.setattr(C.E, "fit", slow_fit)
    msgs = []
    c.fit_failed.connect(msgs.append)
    assert page.fit()
    assert started.wait(120)
    qtbot.waitUntil(lambda: page.state._r_busy > 0 and page.state._worker is not None, timeout=60000)
    qtbot.wait(500)                                         # the request is in R
    assert page.btn["cancel"].isEnabled()
    page.btn["cancel"].click()
    _wait_fit(qtbot, page)
    assert msgs and msgs[-1].startswith("Cancelled by the user")
    assert c.slot.fitted is None and c.status().state == "unfitted"
    assert not [r for r in c.project.results if r.kind == "sem"]
    assert "Fit not completed: Cancelled" in page.status.text()
    assert not page.btn["cancel"].isEnabled() and page.btn["fit"].isEnabled()
