"""v1.5.1 workstream `routes`: the corrected MI routes through the real Missing Data & Imputation page (offscreen Qt,
real mice runs, real pooled fits): one-sided alternative on screen and in stored tables (SX150-AUD-007), imputed
group refused with its id (AUD-008), sensitivity lock bound to its base result / term (AUD-011), margin test shown
(AUD-013), MI ANOVA option list without Tukey (AUD-014)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from tests.test_v150_migui_gui import _freeze_and_plan, _open, _pooled_lm, _run, settings_dir, window  # noqa: E402,F401

pytestmark = pytest.mark.r


def _pooled(page, qtbot, key, slots, options=None):
    page.analysis.setCurrentIndex(page.analysis.findData(key))
    for slot, val in slots.items():
        w = page.slot_widgets[slot]
        if w.multi:
            w.selector.set_selected(val)
        else:
            w.combo.setCurrentIndex(w.combo.findData(val))
    for k, v in (options or {}).items():
        w = page.option_widgets[k]
        if hasattr(w, "findData"):
            i = w.findData(v)
            assert i >= 0, (k, v)
            w.setCurrentIndex(i)
        else:
            w.setValue(v)
    page._sync()
    assert page.pool_btn.isEnabled(), page.pool_note.text()
    page.pool_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    return page.current_result


def test_SX150_AUD_007_008_013_014_routes_through_the_gui(window, qtbot, tmp_path):  # noqa: F811
    from statexplore.mi import records

    page = _open(window, tmp_path)
    _freeze_and_plan(page)
    _run(page, qtbot)
    # AUD-014: the MI ANOVA offers exactly the implemented adjustments (no Tukey)
    page.analysis.setCurrentIndex(page.analysis.findData("anova_oneway"))
    adj = page.option_widgets["adjust"]
    assert [adj.itemData(i) for i in range(adj.count())] == ["holm", "bonferroni", "none"]
    # AUD-007: the selected one-sided alternative is pooled and labelled on screen and in the stored tables
    res = _pooled(page, qtbot, "t_independent", {"dependent": "y", "group": "g"}, {"alternative": "greater"})
    rec = records.verify(res.values["mi_pooled"])
    assert rec["alternative"] == "greater" and rec["terms"][0]["alternative"] == "greater"
    assert rec["terms"][0]["ci_high"] == "Inf"
    txt = page.pooled_view.toPlainText()
    assert "one-sided CI (greater)" in txt and "Alternative hypothesis as selected: greater" in txt
    assert res.tables[0].columns[3] == "95% one-sided CI (greater)"
    # AUD-008: a group variable with imputed membership (ev is an imputation target) is refused with its id
    res = _pooled(page, qtbot, "t_independent", {"dependent": "y", "group": "ev"})
    rec = records.verify(res.values["mi_pooled"])
    assert (rec["status"], rec["capability_id"]) == ("refused", "mi.option.group_imputed")
    assert "[mi.option.group_imputed]" in page.pooled_view.toPlainText()
    # AUD-013: the margin test (the conclusion) is on screen and in the stored / exported tables
    res = _pooled(page, qtbot, "equivalence_tost", {"dependent": "y", "group": "g"},
                  {"design": "welch", "lower": -2.0, "upper": 2.0})
    rec = records.verify(res.values["mi_pooled"])
    assert rec["status"] in ("ok", "warning") and rec["margin_test"]["status"] == "ok"
    txt = page.pooled_view.toPlainText()
    assert "Equivalence / noninferiority test" in txt and rec["margin_test"]["decision"] in txt
    assert "Equivalence / noninferiority test (pooled)" in [t.name for t in res.tables]


def test_SX150_AUD_011_locked_grid_is_not_reused_after_switching_term_or_result(window, qtbot, tmp_path):  # noqa: F811
    page = _open(window, tmp_path)
    _freeze_and_plan(page)
    _run(page, qtbot)
    res = _pooled_lm(page, qtbot)
    page.delta_target.setCurrentIndex(page.delta_target.findData("y"))
    page.delta_term.setCurrentIndex(page.delta_term.findText("x"))
    page.delta_grid.setText("-1, 0, 1")
    page.lock_btn.click()
    sp = page.sens_plan
    assert sp is not None and dict(sp.binding)["term"] == page.delta_term.currentData()
    assert page.delta_btn.isEnabled()
    # switching the compared term after locking: the lock does not apply (no silent reuse)
    other = next(i for i in range(page.delta_term.count()) if page.delta_term.itemText(i) != "x")
    page.delta_term.setCurrentIndex(other)
    assert not page.delta_btn.isEnabled() and "compared term" in page.sens_note.text()
    n = len(window.state.project.results)
    page.run_delta()                                                     # a direct call does not run either
    assert page.running is None and len(window.state.project.results) == n
    assert "[UI-MI-SENS-UNLOCKED]" in page.sens_note.text()
    page.delta_term.setCurrentIndex(page.delta_term.findText("x"))
    assert page.delta_btn.isEnabled()
    # switching to another pooled result after locking
    res2 = _pooled(page, qtbot, "lm", {"dependent": "y", "predictors": ["x"]})
    assert page.current_result is res2 and res2 is not res
    page.delta_term.setCurrentIndex(page.delta_term.findText("x"))
    page._sync()
    assert not page.delta_btn.isEnabled() and "pooled result" in page.sens_note.text()
