"""v1.6.0 workstream H: the Simulation Power workspace (offscreen Qt): registered after Research Design, typed refusals
shown with id / reason / alternative before any R run, planning results, a background simulation (GUI not blocked)
with progress, a power curve with MC intervals, and cancellation -> PARTIAL, not final."""
from __future__ import annotations

import pytest

pytest.importorskip("pytestqt")

from statexplore.design import planning as PL  # noqa: E402
from statexplore.gui.state import AppState  # noqa: E402


@pytest.fixture
def page(qtbot):
    from statexplore.gui.pages.sim_power import SimPowerPage

    st = AppState()
    pg = SimPowerPage(st)
    qtbot.addWidget(pg)
    yield pg
    if pg.running:
        pg.cancel()
    st.wait_idle(60000)
    st.shutdown_r()


def _small(pg, reps=8):
    pg.mode.setCurrentIndex(pg.mode.findData("fixed"))
    pg.reps.setValue(reps)
    pg.batch.setValue(4)
    pg.arm0.setValue(5); pg.arm1.setValue(5)
    pg.sizes.setText("4")


def test_P06_gui_page_registered_after_research_design():
    """The hook entry (anchor, factory) and title uniqueness across every ws module. The merged SECTIONS list itself is
    checked by tests/test_v160_infra2_gui_inventory.py (blocked on dev/v160 29ec016 by an inherited 'Scale Development'
    title collision between ws_infra and ws_reliability, reported to the integrator)."""
    import importlib
    import pkgutil

    import statexplore.extensions as ext
    from statexplore.extensions import ws_power

    (pe,) = ws_power.GUI_PAGES
    assert (pe.title, pe.after) == ("Simulation Power", "Research Design")
    mod, fn = pe.factory.split(":")
    assert callable(getattr(importlib.import_module(mod), fn))
    titles = []
    for m in pkgutil.iter_modules(ext.__path__):
        if m.name.startswith("ws_"):
            titles += [p.title for p in getattr(importlib.import_module(f"statexplore.extensions.{m.name}"), "GUI_PAGES", [])]
    assert titles.count("Simulation Power") == 1


@pytest.mark.parametrize("box,rid", [("true_var", "p01.true_variance_in_analysis"),
                                     ("deff", "p01.design_effect_substitution"),
                                     ("stop_power", "p06.stop_on_power")])
def test_P01_P06_gui_refusals_shown_with_id_reason_alternative(page, box, rid):
    getattr(page, box).setChecked(True)
    page.run_sim()
    assert page.running is None and not page.refusal.isHidden()
    t = page.refusal.text()
    assert f"[{rid}]" in t and "Supported alternative:" in t


def test_P02_gui_rare_outcome_refused(page):
    page.family.setCurrentIndex(page.family.findData("binomial"))
    page.b0.setValue(-4.0)
    page.sizes.setText("5")
    page.run_sim()
    assert "[p02.rare_outcome]" in page.refusal.text()


def test_P05_gui_universal_ratio_refused(page):
    page.fa_ratio.setChecked(True)
    page.run_factor()
    assert "[p05.universal_ratio]" in page.refusal.text()


def test_P04_gui_icc_type_incompatible_and_planning_numbers(page):
    page.icc_atype.setCurrentIndex(page.icc_atype.findData("ICC_C1"))
    page._plan("icc_width")
    assert "[p04.icc_type_incompatible]" in page.refusal.text()
    page.icc_atype.setCurrentIndex(page.icc_atype.findData("ICC1"))
    page._plan("icc_width")
    r = PL.icc_n_for_width(0.7, 3, 0.2)
    assert page.last["result"]["n"] == r["n"] and f"Smallest n with expected exact-F CI width" in page.out.toPlainText()
    assert f": {r['n']} (expected width" in page.out.toPlainText()


def test_P03_gui_recruitment_table(page):
    page.rc_arms.setText("21, 30"); page.rc_att.setText("0.3"); page.rc_cap.setValue(10)
    page._plan("recruit")
    arms = page.last["result"]["arms"]
    assert [a["recruited"] for a in arms] == [30, 43] and [a["clusters"] for a in arms] == [3, 5]


def test_P06_gui_simulation_runs_in_background_with_result(page, qtbot):
    _small(page)
    page.run_sim()
    assert page.running is not None and page.cancel_btn.isEnabled() and not page.run_btn.isEnabled()
    qtbot.waitUntil(lambda: page.running is None, timeout=120000)
    r = page.last["result"]
    assert r.status == "complete" and r.summary["attempts"] == 8
    h = page.out.toHtml()
    assert "Unconditional" in h and "Conditional on a valid fit" in h and "Seed 20261215" in h


def test_P06_gui_cancel_gives_partial_not_final(page, qtbot):
    _small(page, reps=4000)
    page.run_sim()
    qtbot.waitUntil(lambda: page.progress.value() > 0 or page.running is None, timeout=120000)
    page.cancel()
    qtbot.waitUntil(lambda: page.running is None, timeout=120000)
    r = page.last["result"]
    assert r.status == "partial" and not r.final and "PARTIAL" in page.out.toHtml()


def test_P06_gui_power_curve_with_intervals(page, qtbot):
    _small(page, reps=8)
    page.grid.setText("3, 5")
    page.run_curve()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    c = page.last["result"]
    assert [p["n"] for p in c["points"]] == [3, 5] and all(p["low"] <= p["power"] <= p["high"] for p in c["points"])
    assert page.curve.points == c["points"] and "Decision" in page.out.toHtml()
    code, data = page.curve_plot_code()
    assert "fits nothing" in code and "geom_" in code
    import csv
    import io

    rows = [r for r in csv.DictReader(io.StringIO(data)) if r["layer"] == "interval"]
    assert [float(r["lo"]) for r in rows] == [p["low"] for p in c["points"]]
