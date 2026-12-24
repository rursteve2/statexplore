"""v1.7.0 fix2: final review surfaces (FINAL/REVIEW_FINAL.md S part) through the real SemPage (offscreen, real R).

* F-7: the Compare tab marks a non-interpretable current fit;
* F-8: the modification box offers nothing from a non-converged / non-interpretable fit;
* F-9: invariance and nested panels are labelled PREVIOUS after a data or model change; a stale nested result fails
  the export guard; the reports list marks both kinds;
* F-11: "Save R code" writes no session temp path.
Red on d5a6570c, green after."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

pytest.importorskip("pytestqt")

from statexplore.analysis.sem import SemOptions, SemRefused, parse  # noqa: E402
from statexplore.core.derive import FilterSpec  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
NI = "NOT INTERPRETABLE"


@pytest.fixture
def page(qtbot):
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(Project(import_file(INPUTS / "continuous.csv")))
    p = SemPage(st)
    p.resize(1500, 950)
    yield p
    st.dirty = False
    p.close()
    st.cleanup()


def _fit(qtbot, page):
    assert page.fit()
    qtbot.waitUntil(lambda: not page.ctl.fitting, timeout=300000)
    r = page.results.result
    assert r is not None and r.values["sem"]["state"] == "fitted", r.messages
    return r


@pytest.mark.r
def test_FX2_F7_F8_compare_tab_and_modification_box_on_nonconverged_fit(page, qtbot, tmp_path):
    from statexplore.gui.pages.reports import _sem_mark
    from statexplore.gui.sem.page import compare_html

    c = page.ctl
    assert c.apply(parse(CFA, SemOptions(iter_max=2)), "syntax")
    r = _fit(qtbot, page)
    assert r.values["sem"]["admissibility"]["interpretable"] is False
    assert all(NI in (t.notes or "") or t.name == "Admissibility" for t in page.results.tables)     # F-5
    html = compare_html(c, c.slot, c.slot)
    assert NI in html
    mb = page.results.modification
    assert mb is not None and mb.rows                              # rows exist, but nothing is offered
    assert not mb.apply_btn.isEnabled() and not mb.combo.isEnabled() and "Not offered" in mb.note.text()
    mb.confirm.setChecked(True)
    n0 = len(c.slots())
    assert mb.apply_selected() is None and len(c.slots()) == n0
    assert c.last_refusal is not None and c.last_refusal.rid == "sem.cfa.modification_not_interpretable"
    assert NI in _sem_mark(c.project, r)
    p = page.results.report.save_code_to(tmp_path / "v.R", "complete")              # F-11
    text = p.read_text(encoding="utf-8")
    assert 'sx_data_file <- "data.csv"' in text and "statexplore_" not in text
    assert not re.search(r"[A-Za-z]:[\\/]", text.replace("http://", "").replace("https://", ""))


@pytest.mark.r
def test_FX2_F7_control_interpretable_fit_unmarked(page, qtbot):
    from statexplore.gui.sem.page import compare_html

    c = page.ctl
    assert c.edit_syntax(CFA)
    _fit(qtbot, page)
    assert NI not in compare_html(c, c.slot, c.slot)
    assert page.results.modification.apply_btn.isEnabled()


@pytest.mark.r
def test_FX2_F9_invariance_and_nested_panels_go_stale(page, qtbot, tmp_path):
    from statexplore.analysis.sem import state as S
    from statexplore.export import exporters
    from statexplore.gui.pages.reports import _sem_mark

    c, st = page.ctl, page.state
    got = []
    c.analysis_finished.connect(lambda k, res: got.append((k, res)))
    assert c.apply(parse(CFA, SemOptions(group="group")), "syntax")
    _fit(qtbot, page)
    assert page.invariance.run()
    qtbot.waitUntil(lambda: any(k == "invariance" for k, _ in got), timeout=400000)
    inv = next(r for k, r in got if k == "invariance")
    assert "Invariance sequence" in page.invariance.out.text() and "PREVIOUS" not in page.invariance.out.text()
    assert _sem_mark(st.project, inv) == " — current"
    # nested: a second version, both fitted, test
    a = c.slot
    cp = c.compare_copy()
    assert c.apply(parse(CFA + "a1 ~~ b1\n", SemOptions(group="group")), "syntax")
    _fit(qtbot, page)
    page.cmp_a.setCurrentIndex(page.cmp_a.findData(a.id))
    page.cmp_b.setCurrentIndex(page.cmp_b.findData(cp.id))
    assert page.nested.run()
    qtbot.waitUntil(lambda: any(k == "nested" for k, _ in got), timeout=300000)
    nres = next(r for k, r in got if k == "nested")
    assert nres.values["sem_nested"]["state"] == "computed"
    assert "PREVIOUS" not in page.nested.out.text()
    S.export_guard(st.project, [nres])                                # current: allowed
    # data change -> both panels labelled PREVIOUS, export of either refused
    st.dataset.add_filter(FilterSpec("a1", ">", -1.0))
    st.notify_metadata_changed()
    assert "PREVIOUS RESULT" in page.invariance.out.text() and "Invariance sequence" in page.invariance.out.text()
    assert "PREVIOUS RESULT" in page.nested.out.text()
    for res in (inv, nres):
        with pytest.raises(SemRefused) as e:
            S.export_guard(st.project, [res])
        assert e.value.rid == "sem.state.stale"
        assert "PREVIOUS" in _sem_mark(st.project, res)
    with pytest.raises(Exception):
        exporters.export(st.project, [nres.id], tmp_path / "x", {"xlsx"})
    # back to the fitted data: current again
    st.dataset.remove_filter(0)
    st.notify_metadata_changed()
    assert "PREVIOUS" not in page.invariance.out.text() and "PREVIOUS" not in page.nested.out.text()
    # model change of the compared version -> nested PREVIOUS
    c.select(cp.id)
    assert c.apply(parse(CFA + "a2 ~~ b2\n", SemOptions(group="group")), "syntax")
    assert "PREVIOUS RESULT" in page.nested.out.text()
    with pytest.raises(SemRefused):
        S.export_guard(st.project, [nres])
