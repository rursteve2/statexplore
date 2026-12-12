"""v1.5.0 M11 (migui Sensitivity tab) through real widget interaction and real mice runs: complete-case comparator
(labelled distinct sample), alternative plan comparison, MNAR delta grid prespecified and hashed BEFORE results, tipping
table, refusals with ids, and the "Learn about this" link of a sensitivity result."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from tests.test_v150_migui_gui import _freeze_and_plan, _open, _pooled_lm, _run, settings_dir, window  # noqa: E402,F401

pytestmark = pytest.mark.r


def test_M11_complete_case_alternative_plan_and_delta_grid(window, qtbot, tmp_path):  # noqa: F811
    from statexplore.mi import results as RS
    from statexplore.teaching_library.render import routes_for_result

    page = _open(window, tmp_path)
    _freeze_and_plan(page)
    s1 = _run(page, qtbot)
    res = _pooled_lm(page, qtbot)
    p = window.state.project
    # delta scenarios are refused until the grid is locked (prespecified)
    assert not page.delta_btn.isEnabled() and "[UI-MI-SENS-UNLOCKED]" in page.sens_note.text()
    # complete-case comparator: same analysis, labelled different sample with both n
    page.cc_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    cc = page.sens_result
    assert cc is not None and cc.kind == "mi_sensitivity" and cc in p.results
    t = page.sens_view.toPlainText()
    assert "different samples" in t and "n = 80" in t and "complete-case estimate" in t
    body = RS.verify_sensitivity(cc.values["mi_sensitivity"])
    assert body["cc_rows"] < body["mi_rows"] == 80 and cc.values["imputation_set"]["set_id"] == s1.set_id
    # invalid grid -> refused with its id, nothing locked
    page.delta_target.setCurrentIndex(page.delta_target.findData("y"))
    page.delta_term.setCurrentIndex(page.delta_term.findText("x"))
    page.delta_grid.setText("-1, nan")
    page.lock_btn.click()
    assert page.sens_plan is None and "[mi.mnar.delta_invalid]" in page.delta_note.text()
    # binary target allowed (log-odds); a categorical non-binary target is not offered (only plan targets)
    page.delta_grid.setText("-1, 0, 1")
    page.delta_rationale.setText("plausible shift of up to one outcome unit")
    page.lock_btn.click()
    sp = page.sens_plan
    assert sp is not None and sp.deltas == (-1.0, 0.0, 1.0) and sp.scale == "outcome_units"
    assert f"plan hash {sp.plan_hash()}" in page.sens_view.toPlainText()        # hash shown BEFORE any result
    assert page.delta_btn.isEnabled()
    page.delta_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=300000)
    dr = page.sens_result
    assert dr is not None and dr.inputs["kind"] == "delta"
    rec = RS.verify_sensitivity(dr.values["mi_sensitivity"])
    assert rec["status"] == "ok" and rec["plan"]["plan_hash"] == sp.plan_hash()
    assert [r["delta"] for r in rec["scenarios"]] == [-1.0, 0.0, 1.0]
    assert len({x["scenario_hash"] for x in rec["scenario_sets"]}) == 3
    est = [r["estimate"] for r in rec["scenarios"]]
    assert est == sorted(est) or est == sorted(est, reverse=True)              # monotone in delta for this term
    tv = page.sens_view.toPlainText()
    assert "Delta-adjusted scenarios" in tv and "Tipping point" in tv and "not" in rec["disclaimer"].lower()
    assert routes_for_result(dr) == ["mi:MI-R21", "mi:MI11"]
    # alternative plan: a second set with another seed, same analysis, compared term by term
    page.plan_seed.setValue(999)
    page.apply_btn.click()
    page.confirm_btn.click()
    s2 = _run(page, qtbot)
    assert s2.set_id != s1.set_id
    page.show_result(res)
    page.pool_set.setCurrentIndex(page.pool_set.findData(s1.set_id))
    page.alt_set.setCurrentIndex(page.alt_set.findData(s2.set_id))
    page._sync()
    assert page.alt_btn.isEnabled(), page.sens_note.text()
    page.alt_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    alt = RS.verify_sensitivity(page.sens_result.values["mi_sensitivity"])
    assert alt["kind"] == "alternative_plan" and alt["status"] == "ok" and len(alt["terms"]) == 3
    assert "Alternative imputation plan" in page.sens_view.toPlainText()
