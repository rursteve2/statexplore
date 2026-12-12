"""v1.5.0 migui: plan editors (declared codes, structural rules, passive grammar, predictor matrix, visit order,
methods, bounds) and two R routes of the workspace: M05 extension on new streams and MI-R17 pooled prediction grid.
Real widget interaction; real mice runs for the R parts."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402

from tests.test_v150_migui_gui import _freeze_and_plan, _open, _run, settings_dir, window  # noqa: E402,F401


def test_M01_M04_declared_codes_structural_rules_and_plan_editors(window, tmp_path):  # noqa: F811
    from statexplore.gui.pages.missing_data import parse_expr
    from statexplore.mi.missingness import CellState

    page = _open(window, tmp_path)
    page.declared_edit.setText("expo = 3")
    page.rules_edit.setText("y2: g == b")
    page.freeze_btn.click()
    v = page.view
    assert int((v.state("expo") == CellState.DECLARED).sum()) > 0
    assert int((v.state("y2") == CellState.STRUCTURAL).sum()) > 0
    assert "structural" in page.overview_view.toPlainText()
    page.rules_edit.setText("y2 g ==")                       # malformed rule: refused with an id, view unchanged
    page.freeze_btn.click()
    assert "[mi.view.invalid_rule]" in page.freeze_note.text() and page.view is v
    # passive grammar: closed, never R text
    assert parse_expr("y / x^2 + log(cnt)", ["x", "y", "cnt"]).describe() == "((y / (x ^ 2.0)) + log(cnt))"
    with pytest.raises(ValueError):
        parse_expr("system('x')", ["x"])
    page.rules_edit.setText("")
    page.declared_edit.setText("")
    page.freeze_btn.click()
    page.passive_edit.setText("z = unknown_var * 2")
    page.recommend_btn.click()
    assert "[mi.plan.passive_invalid]" in page.recommend_note.text() and page.plan is None
    page.passive_edit.setText("")
    page.maxit.setValue(2)
    page.recommend_btn.click()
    assert page.plan is not None
    # predictor matrix: untick x as predictor of y; visit order: y earlier; bounds on cnt
    names = list(page.plan.variables)
    rows = [page.target_table.item(i, 0).data(Qt.UserRole) for i in range(page.target_table.rowCount())]
    iy = rows.index("y")
    page.pred_table.item(iy, names.index("x")).setCheckState(Qt.Unchecked)
    ic = rows.index("cnt")
    page.target_table.cellWidget(ic, 3).setText("0")
    page.apply_btn.click()
    assert "x" not in page.plan.target("y").predictors and page.plan.target("cnt").lower == 0.0
    iy = [t.name for t in page.plan.targets].index("y")
    page.target_table.setCurrentCell(iy, 0)
    page.up_btn.click()
    assert page.plan.visit_sequence()[iy - 1] == "y" and page.confirmed_id is None
    page.target_table.cellWidget(ic, 3).setText("abc")         # not a number: refused, plan unchanged
    before = page.plan.plan_id
    page.apply_btn.click()
    assert "[mi.plan.constraint_impossible]" in page.plan_note.text() and page.plan.plan_id == before


@pytest.mark.r
def test_M05_extend_set_on_new_streams_and_MI_R17_prediction_grid(window, qtbot, tmp_path):  # noqa: F811
    from statexplore.mi import records

    page = _open(window, tmp_path)
    _freeze_and_plan(page)
    s = _run(page, qtbot)
    page.sets_table.selectRow(0)
    page.extend_n.setValue(2)
    page._sync()
    assert page.extend_btn.isEnabled(), page.extend_note.text()
    page.extend_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    s2 = page.current_set
    assert s2.set_id != s.set_id and s2.m == 4 and s2.manifest["streams"] == [1, 2, 3, 4]
    assert s2.manifest["lineage"]["parent_set_id"] == s.set_id and s2.completed(1).equals(s.completed(1))
    assert len(window.state.project.imputation_sets) == 2
    # MI-R17: pooled predictions at an explicit grid (lm)
    page.pool_set.setCurrentIndex(page.pool_set.findData(s2.set_id))
    page.analysis.setCurrentIndex(page.analysis.findData("lm"))
    dep = page.slot_widgets["dependent"]
    dep.combo.setCurrentIndex(dep.combo.findData("y"))
    page.slot_widgets["predictors"].selector.set_selected(["x", "g"])
    page.grid_edit.setText("x = 0, g = a; x = 1, g = b")
    page._sync()
    assert page.pool_btn.isEnabled(), page.pool_note.text()
    page.pool_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    rec = records.verify(page.current_result.values["mi_pooled"])
    assert rec["status"] in ("ok", "warning") and rec["m"] == 4 and rec.get("predictions"), rec.get("message")
    assert "Monte Carlo precision" in page.pooled_view.toPlainText()
    page.grid_edit.setText("x 0")                                # malformed grid: refused with an id
    page._sync()
    assert not page.pool_btn.isEnabled() and "[UI-MI-NO-ANALYSIS]" in page.pool_note.text()
