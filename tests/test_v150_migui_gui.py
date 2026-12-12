"""v1.5.0 Missing Data & Imputation workspace (migui) through REAL widget interaction (offscreen Qt) and real mice runs.

Full flow (M01-M13): freeze view -> overview / patterns / Little -> recommend -> adjust -> confirm -> run -> diagnostics
-> pooled analysis (MI-R03) -> educational code / teaching link / code & audit -> save / reopen (format 3). Adverse /
guard paths: cancel (explicitly incomplete set, pooling refused), stale context (project switch during a run), delete a
set with a dependent result (result stays viewable, replay unavailable), export consent, refusals with ids, keyboard.
No mocks of fits: every set comes from the mi engine (mice 3.20.0) and every pooled result from mi.routes.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json  # noqa: E402
import zipfile  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from tests.v150_migui_data import dataset  # noqa: E402

pytestmark = pytest.mark.r
SECTION = "Missing Data & Imputation"


@pytest.fixture
def settings_dir(tmp_path):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    return tmp_path


@pytest.fixture
def window(qtbot, settings_dir):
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


def _open(window, tmp_path, seed: int = 1555, n: int = 80):
    from statexplore.core.project import Project

    ds = dataset(tmp_path, seed, n)
    window.state.set_project(Project(ds))
    page = window.pages[SECTION]
    from statexplore.gui.main_window import SECTIONS

    window.sidebar.setCurrentRow(SECTIONS.index(SECTION))
    return page


def _freeze_and_plan(page, *, maxit: int = 2, m: int = 2):
    page.freeze_btn.click()
    assert page.view is not None
    page.maxit.setValue(maxit)
    page.seed.setValue(15101)
    page.recommend_btn.click()
    assert page.plan is not None
    page.m_spin.setValue(m)
    page.apply_btn.click()
    assert page.plan.m == m
    page.confirm_btn.click()
    assert page.confirmed_id == page.plan.plan_id


def _run(page, qtbot):
    assert page.run_btn.isEnabled(), page.run_note.text()
    page.run_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    return page.current_set


def _pooled_lm(page, qtbot):
    page.analysis.setCurrentIndex(page.analysis.findData("lm"))
    dep = page.slot_widgets["dependent"]
    dep.combo.setCurrentIndex(dep.combo.findData("y"))
    page.slot_widgets["predictors"].selector.set_selected(["x", "g"])
    page._sync()
    assert page.pool_btn.isEnabled(), page.pool_note.text()
    page.pool_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    return page.current_result


# ---- the full flow ----------------------------------------------------------------------------------------------------

def test_M01_M13_full_flow_missingness_plan_run_pooled_code_and_persistence(window, qtbot, tmp_path):
    from statexplore.core.project import Project
    from statexplore.export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD
    from statexplore.mi import records

    page = _open(window, tmp_path)
    # no view yet: every later step states why it is unavailable
    assert not page.recommend_btn.isEnabled() and "[UI-MI-NO-VIEW]" in page.recommend_note.text()
    assert not page.run_btn.isEnabled() and "[UI-MI-NO-PLAN]" in page.run_note.text()
    page.freeze_btn.click()
    ov = page.overview_view.toPlainText()
    assert "not a mechanism classifier" in ov and "MAR and MNAR cannot be distinguished" in ov
    assert "% of eligible" in ov and "% of all rows" in ov and "Holm" in ov
    assert "Co-missingness" in page.patterns_view.toPlainText()
    # the map draws exactly the payload's non-observed cells; the text alternative lists them
    page.map_canvas.grab()
    pl = page.map_canvas.payload
    drawn = [m[2] for m in page.map_canvas.marks]
    assert drawn == list(zip(pl.layers[0].rows["x"], pl.layers[0].rows["y"])) and len(drawn) == 63
    assert "Missingness map" in page.map_alt.toPlainText()
    # Little's MCAR test (continuous variables of the view)
    page.mcar_btn.click()
    t = page.mcar_view.toPlainText()
    assert "does not prove MCAR" in t and "statistic" in t and page.mcar_result.status == "ok"
    # plan: recommended, shown with rationale, flags and estimate, NOT confirmed
    page.maxit.setValue(2)
    page.seed.setValue(15101)
    page.recommend_btn.click()
    pv = page.plan_view.toPlainText()
    assert "Not confirmed" in pv and "Rationale" in pv and "Size and time estimate" in pv and "Estimand context" in pv
    assert page.plan.m == page.rec.m_rule["m_recommended"] == 58
    assert not page.run_btn.isEnabled() and "[UI-MI-UNCONFIRMED]" in page.run_note.text()
    # adjust: m and one target's method; the change is recorded as an override and needs a confirmation
    page.m_spin.setValue(2)
    row = [page.target_table.item(i, 0).data(Qt.UserRole) for i in range(page.target_table.rowCount())].index("y")
    combo = page.target_table.cellWidget(row, 1)
    combo.setCurrentIndex(combo.findData("norm"))
    page.apply_btn.click()
    assert page.plan.target("y").method == "norm" and ("m", 58, 2) in page.plan.user_overrides
    assert "Your overrides" in page.plan_view.toPlainText()
    combo = page.target_table.cellWidget(row, 1)
    combo.setCurrentIndex(combo.findData("pmm"))
    page.apply_btn.click()
    page.confirm_btn.click()
    assert "Confirmed plan" in page.plan_view.toPlainText() and page.run_btn.isEnabled()
    # run
    s = _run(page, qtbot)
    assert s is not None and s.is_complete and s.m == 2, page.run_status.text() + page.status.text()
    p = window.state.project
    assert s.set_id in p.imputation_sets.entries and window.state.dirty
    assert "complete, 2 of 2 imputations" in page.run_status.text()
    # diagnostics: payload drawn, alternatives and donors / events
    page.diag_var.setCurrentIndex(page.diag_var.findData("y"))
    page.diag_kind.setCurrentIndex(page.diag_kind.findData("trace"))
    page.diag_canvas.grab()
    assert page.diag_canvas.payload.plot_type == "mi_trace" and len(page.diag_canvas.marks) == 2 * 2 * 2
    page.diag_kind.setCurrentIndex(page.diag_kind.findData("density"))
    assert page.diag_canvas.payload.plot_type == "mi_density" and "observed (n =" in page.diag_alt.toPlainText()
    page.diag_kind.setCurrentIndex(page.diag_kind.findData("categories"))
    assert "[UI-MI-NO-RESULT]" in page.diag_note.text()          # not a categorical variable: refused, with id
    dv = page.diag_view.toPlainText()
    assert "PMM donors: y" in dv and "mice logged no events" in dv
    # pooled analysis: MI-R03 linear regression
    res = _pooled_lm(page, qtbot)
    assert res is not None and res.kind == "mi_pooled" and res in p.results
    rec = records.verify(res.values["mi_pooled"])
    assert rec["route_id"] == "MI-R03" and rec["m"] == 2 and rec["identity"]["set_id"] == s.set_id
    pv = page.pooled_view.toPlainText()
    for want in ("Pooled estimates", "Within / between / total variance", "Per-imputation estimates", "FMI", "lambda",
                 "Sample flow", "Replay: available", "mi.metric.r_squared"):
        assert want in pv, want
    # stored tables were written with the v1.4 profile (never the user's display setting)
    assert res.tables[0].name.startswith("Pooled estimates") and res.values["imputation_set"]["set_id"] == s.set_id
    # educational code (Code & Audit): bound, labelled, never "exact" for the draws
    assert page.edu_panel is not None and page.edu_panel.edu.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD
    assert "imputation draws differ" in page.edu_panel.status_label.text()
    page.code_kind.setCurrentIndex(page.code_kind.findData("pooled"))
    assert page.code_view.toPlainText() == res.script and "sx_mi_body" in res.script
    page.code_kind.setCurrentIndex(page.code_kind.findData("set"))
    assert "sx_chain(k, 15101L, 2L)" in page.code_view.toPlainText()
    # "Learn about this" sends the stored result (route lesson first)
    got = []
    window.state.show_lesson.connect(got.append)
    page.pool_learn.click()
    assert got and got[-1].result is res
    from statexplore.teaching_library.render import lessons_for_result

    link = lessons_for_result(res)
    assert link.specific and link.routes[0] == "mi:MI-R03" and "mi.MI09" in link.lessons
    # save -> format 3 -> reopen: set, trust root and the pooled result come back
    path = tmp_path / "mi_project.sxp"
    assert window._save_to(path)
    from statexplore.core import persistence

    assert persistence.file_version(path) == 3
    window.state.set_project(Project.open(path))
    p2 = window.state.project
    assert s.set_id in p2.imputation_sets.entries and len(p2.imputation_sets) == 1
    s2 = p2.imputation_sets.get(s.set_id)
    assert s2.manifest_sha256 == s.manifest_sha256 and s2.completed(1).equals(s.completed(1))
    r2 = next(r for r in p2.results if r.id == res.id)
    assert records.verify(r2.values["mi_pooled"]) == rec
    assert page.history.findData(res.id) >= 0
    page.history.setCurrentIndex(page.history.findData(res.id))
    page.history.activated.emit(page.history.currentIndex())
    assert "Pooled estimates" in page.pooled_view.toPlainText() and page.current_result.id == res.id


# ---- cancel ----------------------------------------------------------------------------------------------------------

def test_M07_cancel_gives_explicitly_incomplete_set_and_pooling_is_refused(window, qtbot, tmp_path):
    page = _open(window, tmp_path)
    _freeze_and_plan(page, maxit=40, m=8)
    page.run_btn.click()
    assert page.cancel_btn.isEnabled() and not page.run_btn.isEnabled()
    assert "[UI-MI-RUNNING]" in page.run_note.text()
    qtbot.waitUntil(lambda: page.progress.value() >= 1, timeout=180000)
    page.cancel_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    s = page.current_set
    assert s is not None and s.status == "incomplete" and not s.eligible_for_pooling and 1 <= s.m < 8
    assert "Not eligible for pooling" in page.run_status.text() and "[mi.store.incomplete]" in page.run_status.text()
    page.pool_set.setCurrentIndex(page.pool_set.findData(s.set_id))
    page.analysis.setCurrentIndex(page.analysis.findData("lm"))
    page._sync()
    assert not page.pool_btn.isEnabled() and "[mi.store.incomplete]" in page.pool_note.text()


# ---- stale context ---------------------------------------------------------------------------------------------------

def test_EXT_A7_03_project_switch_during_run_discards_the_completion(window, qtbot, tmp_path):
    from statexplore.core.project import Project

    page = _open(window, tmp_path)
    _freeze_and_plan(page, maxit=5, m=4)
    first = window.state.project
    page.run_btn.click()
    (tmp_path / "other").mkdir(exist_ok=True)
    other = Project(dataset(tmp_path / "other", 77, 40))
    window.state.set_project(other)                 # real project switch while the run is in flight
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    window.state.wait_idle(60000)
    assert len(other.imputation_sets) == 0 and len(first.imputation_sets) == 0
    assert page.current_set is None and page.view is None
    assert "discarded" in page.status.text()


# ---- delete with a dependent result ----------------------------------------------------------------------------------

def test_M06_delete_set_with_dependent_result_keeps_result_viewable_and_marks_replay_unavailable(window, qtbot, tmp_path):
    page = _open(window, tmp_path)
    _freeze_and_plan(page)
    s = _run(page, qtbot)
    res = _pooled_lm(page, qtbot)
    page.sets_table.selectRow(0)
    assert page._selected_set_id() == s.set_id
    assert not page.delete_btn.isEnabled() and "[mi.store.delete_dependents]" in page.delete_note.text()
    assert "1 stored result(s) depend" in page.delete_note.text()
    page.delete_confirm.setChecked(True)
    page._sync()
    assert page.delete_btn.isEnabled()
    page.delete_btn.click()
    p = window.state.project
    e = p.imputation_sets.entries[s.set_id]
    assert e.archive is None and e.tombstone["dependents"] == [res.id]
    assert res in p.results                                        # the dependent result stays
    assert "deleted" in page.sets_table.item(0, 1).text() and "[mi.store.deleted]" in page.sets_table.item(0, 6).text()
    page.show_result(res)
    assert "Replay unavailable [mi.store.deleted]" in page.pooled_view.toPlainText()
    assert "Pooled estimates" in page.pooled_view.toPlainText()     # stored values unchanged
    page.pool_set.setCurrentIndex(page.pool_set.findData(s.set_id))
    page._sync()
    assert not page.pool_btn.isEnabled() and "[mi.store.deleted]" in page.pool_note.text()


# ---- export consent --------------------------------------------------------------------------------------------------

def test_M06_export_needs_explicit_consent_and_original_rows_only_when_opted_in(window, qtbot, tmp_path):
    import pandas as pd

    page = _open(window, tmp_path)
    _freeze_and_plan(page)
    s = _run(page, qtbot)
    page.sets_table.selectRow(0)
    assert not page.export_btn.isEnabled() and "[mi.store.export_consent]" in page.export_note.text()
    assert not page.inspect_btn.isEnabled() and "[mi.store.export_consent]" in page.inspect_note.text()
    page.inspect_consent.setChecked(True)
    page._sync()
    page.inspect_btn.click()
    assert page.inspect_view.rowCount() == 80 and page.inspect_view.horizontalHeaderItem(0).text() == "row id"
    out = tmp_path / "exports"
    out.mkdir()
    page.export_folder.setText(str(out))
    page.export_consent.setChecked(True)
    page._sync()
    assert page.export_btn.isEnabled()
    page.export_btn.click()
    folders = list(out.iterdir())
    assert len(folders) == 1
    long = pd.read_csv(folders[0] / "imputations_long.csv")
    assert list(long.columns[:2]) == [".imp", ".id"] and sorted(long[".imp"].unique()) == [1, 2]   # no .imp = 0
    inv = json.loads((folders[0] / "bundle_inventory.json").read_text(encoding="utf-8"))
    assert inv["data_consent"] is True and any(f["path"] == "imputations_long.csv" and f["kind"] == "data"
                                               for f in inv["files"])
    page.export_original.setChecked(True)
    page.export_btn.click()
    newest = max(out.iterdir(), key=lambda q: q.stat().st_mtime_ns)
    long0 = pd.read_csv(newest / "imputations_long.csv")
    assert sorted(long0[".imp"].unique()) == [0, 1, 2] and long0[long0[".imp"] == 0]["y"].isna().sum() == 17


# ---- refusals with ids -----------------------------------------------------------------------------------------------

def test_A08_M05_refusals_are_visible_with_ids(window, qtbot, tmp_path):
    page = _open(window, tmp_path)
    assert "[UI-MI-NO-VIEW]" in page.mcar_note.text() and not page.mcar_note.isHidden()
    page.freeze_btn.click()
    # Little's test with one variable -> refused with its capability id (no statistic)
    for i in range(page.mcar_vars.count()):
        page.mcar_vars.item(i).setCheckState(Qt.Checked if i == 0 else Qt.Unchecked)
    page.mcar_btn.click()
    assert "[mi.mcar.too_few_variables]" in page.mcar_note.text() and "statistic" not in page.mcar_view.toPlainText()
    # budget: recommended m 58 > configured limit 20 -> blocking with id; an explicit smaller plan, unconfirmed
    page.max_m.setValue(20)
    page.maxit.setValue(2)
    page.recommend_btn.click()
    assert "[mi.plan.budget_exceeded]" in page.plan_note.text() and not page.confirm_btn.isEnabled()
    assert not page.smaller_btn.isHidden() and "m = 20" in page.smaller_btn.text()
    page.smaller_btn.click()
    assert page.plan.m == 20 and ("m", 58, 20) in page.plan.user_overrides and page.confirmed_id is None
    assert page.confirm_btn.isEnabled() and "mi.plan.budget_exceeded" not in page.plan_note.text()
    # m = 1 is never pooled MI
    page.m_spin.setValue(1)
    page.apply_btn.click()
    assert "[mi.plan.m_one]" in page.plan_note.text() and page.plan.m == 20 and page.confirmed_id is None
    # refused analysis: a rank method -> MI-R22 id from the registry hook
    page.analysis.setCurrentIndex(page.analysis.findData("mann_whitney"))
    page._sync()
    assert not page.pool_btn.isEnabled() and "[mi.route.r22.refused]" in page.pool_note.text()
    txt = page.refused_view.text()
    for rid in ("mi.route.r12.refused", "mi.route.r13.refused", "mi.route.r14.refused", "mi.route.r20.refused",
                "mi.route.r18.refused", "mi.route.r19.refused"):
        assert f"[{rid}]" in txt
    assert "[mi.mnar.unsupported_type]" in page.refused_mnar.text()
    assert "[UI-MI-NO-RESULT]" in page.sens_note.text()


def test_A08_registry_mi_pool_operation_matches_the_route_registry():
    from statexplore.core import registry as R
    from statexplore.mi import routes

    for key, cap in R.registry().items():
        assert cap.operations["mi_pool"] is routes.mi_pool_allowed(key)
        cid, why = R.mi_pool_refusal(key)
        assert (cid == "") is routes.mi_pool_allowed(key)
        assert R.refusal(key, "mi_pool") == (f"{why} [{cid}]" if cid else "")
    assert R.allows("lm", "mi_pool") and not R.allows("mann_whitney", "mi_pool")
    assert R.refusal_id("mi.store.incomplete") and R.refusal_id("mi.route.r22.refused")
    with pytest.raises(R.RegistryError):
        R.refusal_id("mi.not.an.id")


# ---- keyboard --------------------------------------------------------------------------------------------------------

def test_A08_keyboard_reaches_refusals_and_actions_have_accessible_names(window, qtbot, tmp_path):
    from PySide6.QtTest import QTest

    from statexplore.gui.widgets.refusal_note import RefusalNote

    page = _open(window, tmp_path)
    window.show()
    page.tabs.setCurrentIndex(0)
    page.freeze_btn.setFocus()
    QTest.keyClick(page.freeze_btn, Qt.Key_Space)                  # keyboard activation of the action
    assert page.view is not None
    for b in (page.freeze_btn, page.recommend_btn, page.confirm_btn, page.run_btn, page.cancel_btn, page.pool_btn,
              page.export_btn, page.delete_btn, page.lock_btn, page.delta_btn):
        assert b.accessibleName(), b.text()
    for n in page.findChildren(RefusalNote):
        assert n.focusPolicy() == Qt.StrongFocus and n.accessibleName()
    assert page.run_btn.accessibleDescription().startswith("Unavailable:") and "[UI-MI-NO-PLAN]" in \
        page.run_btn.accessibleDescription()
    assert page.map_canvas.accessibleDescription().startswith("Missingness map")
    QApplication.processEvents()
