"""v1.7.1 workstream pre: the CFA / SEM page with an uncovered item and with extreme units (AUD170-001, AUD170-002): the
preflight view, the refused fit, nothing stale after it, and recovery when a good dataset is opened again."""
from __future__ import annotations

import pytest

pytest.importorskip("pytestqt")

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from tests.test_v171_pre_preflight import CFA, STRICT, absent, frame, overlap  # noqa: E402
from tests.v170_rlib import need_sem_r  # noqa: E402


@pytest.fixture
def page(qtbot, tmp_path):
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.state import AppState

    st = AppState()
    p = SemPage(st)
    p.resize(1500, 950)

    def load(df, **options):
        path = tmp_path / "input.csv"
        df.to_csv(path, index=False)
        st.set_project(Project(import_file(path)))
        assert p.ctl.edit_syntax(CFA)
        assert p.ctl.apply_options("options", missing="fiml", group="group", **options)
        p.preflight.refresh()
        return p.preflight.view.toPlainText()

    p.load = load
    yield p
    st.dirty = False
    p.close()
    st.cleanup()


def _fit(qtbot, page):
    assert page.fit()
    qtbot.waitUntil(lambda: not page.ctl.fitting, timeout=300000)
    return page.results.result


@pytest.mark.r
def test_PRE_page_refuses_then_recovers(page, qtbot):
    need_sem_r()
    assert "No zero-variance" in page.load(frame())
    good = _fit(qtbot, page)
    assert good.values["sem"]["state"] == "fitted" and page.ctl.status().current
    first = good.values["sem"]["fit"]["chisq"]
    bad = frame()
    bad["a1"] *= 1e200
    for df, rid in ((absent(frame()), "sem.data.item_not_observed"), (bad, "sem.data.scale_unsupported")):
        text = page.load(df)                                     # the view is rendered, never an exception
        assert rid in text and "No zero-variance" not in text and "Item coverage" in text
        res = _fit(qtbot, page)
        assert res.status.value == "invalid" and res.values["refusal"]["id"] == rid
        assert not page.ctl.status().current and page.ctl.slot.fitted is None    # no estimate counts as current
        assert not page.results.pub_btn.isEnabled()
    assert "No zero-variance" in page.load(frame())
    again = _fit(qtbot, page)
    assert again.values["sem"]["fit"]["chisq"] == first and page.ctl.status().current
    assert page.results.pub_btn.isEnabled()


@pytest.mark.r
def test_PRE_refused_refit_never_leaves_the_earlier_fit_current(page, qtbot):
    """A row filter set after a successful fit removes every observed value of a1 in group B."""
    from statexplore.core.derive import FilterSpec

    need_sem_r()
    df = frame()
    df["wave"] = [1.0, 2.0] * 600
    df.loc[(df.group == "B") & (df.wave == 1.0), "a1"] = float("nan")
    page.load(df)
    fitted = _fit(qtbot, page)
    assert fitted.values["sem"]["state"] == "fitted" and page.ctl.status().current
    page.ctl.dataset.add_filter(FilterSpec("wave", "==", 1.0))
    page.ctl.state.metadata_changed.emit()
    assert "sem.data.item_not_observed" in page.preflight.view.toPlainText()
    res = _fit(qtbot, page)
    assert res.values["refusal"]["id"] == "sem.data.item_not_observed" and not page.ctl.status().current
    assert not page.results.pub_btn.isEnabled()


@pytest.mark.r
def test_PRE_page_shows_an_identified_gap_without_fit_statistics(page, qtbot):
    need_sem_r()
    text = page.load(absent(frame()), group_equal=STRICT)
    assert "sem.data.item_not_observed_constrained" in text and "Blocking problems" not in text
    res = _fit(qtbot, page)
    assert res.values["sem"]["state"] == "fitted" and page.ctl.status().current
    shown = page.results.report.narrative_text()
    assert "No chi-square test and no fit index exist" in shown and "0 of 600" in shown
    assert "No chi-square test and no fit index exist" in page.results.report.explanation_text("beginner")


def test_PRE_page_overlap_view(page):
    text = page.load(overlap(frame()))
    assert "No zero-variance" in text and "complete rows 0" in text and "a1" in text
