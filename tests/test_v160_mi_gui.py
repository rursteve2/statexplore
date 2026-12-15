"""v1.6.0 workstream I GUI surfaces other than the I07 editor (offscreen Qt, real mice runs): I01 PMM guidance in the
Imputation Plan tab (guidance table, warnings with ids, declared analysis terms), the explicit norm alternative plan
(new, unconfirmed plan; original set unchanged) and the side-by-side comparison of imputed values in the Imputation
Sets tab; the guidance is carried into the stored pooled result's messages."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402

from tests.v150_migui_data import dataset  # noqa: E402

pytestmark = pytest.mark.r
SECTION = "Missing Data & Imputation"


@pytest.fixture
def window(qtbot, tmp_path):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    yield w
    page = w.pages[SECTION]
    if page.running is not None:
        page.running["cancel"].set()
    qtbot.waitUntil(lambda: page.running is None, timeout=120000)
    w.state.wait_idle(120000)
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def _open(window, tmp_path):
    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS

    window.state.set_project(Project(dataset(tmp_path, 1555, 80)))
    window.sidebar.setCurrentRow(SECTIONS.index(SECTION))
    return window.pages[SECTION]


def _plan(page, m=2):
    page.freeze_btn.click()
    page.maxit.setValue(2)
    page.seed.setValue(16011)
    page.subst_edit.setText("x*y")
    page.recommend_btn.click()
    assert page.plan is not None
    page.m_spin.setValue(m)
    page.apply_btn.click()


def _run(page, qtbot):
    page.confirm_btn.click()
    assert page.run_btn.isEnabled(), page.run_note.text()
    page.run_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    return page.current_set


def test_I01_gui_guidance_norm_alternative_and_comparison(window, qtbot, tmp_path):
    page = _open(window, tmp_path)
    _plan(page)
    pmm = [t.name for t in page.plan.targets if t.method == "pmm"]
    assert pmm, "the recommended plan has a PMM target"
    text = page.plan_view.toPlainText()
    assert "PMM guidance (I01)" in text and "mi.plan.pmm_interaction_risk" in text
    assert any(k.startswith("pmm_guidance:") for k, _ in page.plan.rationale)
    s1 = _run(page, qtbot)
    assert any(k.startswith("pmm_guidance:") for k, _ in s1.manifest["plan_rationale"])
    # explicit norm alternative: a NEW unconfirmed plan, recorded overrides, the first set unchanged
    page.norm_btn.click()
    assert all(page.plan.target(n).method == "norm" for n in pmm)
    assert page.confirmed_id != page.plan.plan_id and "norm alternative" in page.status.text()
    assert any(u[0] == f"method:{pmm[0]}" for u in page.plan.user_overrides)
    s2 = _run(page, qtbot)
    assert s2.set_id != s1.set_id and s1.manifest["plan"]["targets"][0]["method"] in ("pmm", "logreg", "polyreg",
                                                                                       "polr")
    page._refresh_sets(select=s1.set_id)
    page.cmp_set.setCurrentIndex(page.cmp_set.findData(s2.set_id))
    page.cmp_btn.click()
    info = page.set_info.toPlainText()
    assert "Imputed values compared" in info and "norm" in info and "pmm" in info
    # a second click without a different set is refused with its id
    page.cmp_set.setCurrentIndex(page.cmp_set.findData(s1.set_id))
    page.cmp_btn.click()
    assert "[UI-MI-NO-SET]" in page.cmp_note.text()
    # the pooled result of the PMM set carries the guidance in its messages
    page.pool_set.setCurrentIndex(page.pool_set.findData(s1.set_id))
    page.analysis.setCurrentIndex(page.analysis.findData("lm"))
    dep = page.slot_widgets["dependent"]
    dep.combo.setCurrentIndex(dep.combo.findData("y"))
    page.slot_widgets["predictors"].selector.set_selected(["x", "g"])
    page._sync()
    page.pool_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    assert any("PMM guidance for" in m for m in page.current_result.messages)


def test_I01_gui_norm_button_refuses_without_plan_and_unknown_terms(window, qtbot, tmp_path):
    page = _open(window, tmp_path)
    page.norm_btn.click()
    assert "[UI-MI-PMM-NO-PLAN]" in page.norm_note.text()
    page.freeze_btn.click()
    page.subst_edit.setText("x*nope")
    page.recommend_btn.click()
    assert page.plan is not None and page.guidance is None      # an unknown term gives no guidance, never a crash
    assert "[mi.view.unknown_variable]" in page.recommend_note.text() and "nope" in page.recommend_note.text()
    assert page.norm_btn.accessibleName() or page.norm_btn.text()
