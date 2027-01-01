"""v1.9.0 Guided Assistant, rule set v190-1: every path ends in a recommendation with a lesson or in a reason with an alternative."""
from __future__ import annotations

import pytest

from statexplore.analysis import assistant_v190 as A9
from statexplore.teaching_library import load


def test_every_path_ends_in_a_recommendation_or_a_reason():
    lib, seen = load(), set()
    leaves = list(A9.iter_leaves())
    assert len(leaves) == (1 + 2 + 2) + (1 + 2 + 4)
    for leaf in leaves:
        adv = A9.recommend(leaf)
        if adv.status == "unsupported":
            assert not adv.recommendations and "Supported alternative" in adv.reason
            continue
        (r,) = adv.recommendations
        seen.add(r.target.key)
        assert adv.status == "recommend" and lib.lessons_for_route(r.target.route) and r.assumptions and r.limitations and r.not_offered
        assert all(lib.lessons_for_route(t.route) for t, _n, _w in r.alternatives)
    assert seen == set(A9.KEYS)


@pytest.mark.parametrize("goal,competing,key", [("describe", "no", "surv_km"), ("describe", "yes", "surv_cif"),
                                                ("relate", "no", "surv_cox"), ("relate", "yes", "surv_cox")])
def test_routes(goal, competing, key):
    a = {"goal": goal, "rows": "one", "timing": "exact", "competing": competing, "known": "start"}
    r = A9.recommend(a).recommendations[0]
    assert r.target.key == key
    assert ("cause-specific" in r.reason) == (goal == "relate" and competing == "yes")


def test_invalid_and_incomplete_answers():
    assert A9.recommend({}).status == "incomplete" and A9.recommend({"goal": "x"}).status == "clarify"
    assert [q.key for q in A9.next_questions({"goal": "describe"})] == ["rows"]


def test_tab_opens_the_builder_with_the_analysis_selected(qapp, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from statexplore.gui.main_window import SECTIONS, MainWindow

    w = MainWindow()
    try:
        page = w.pages["Guided Assistant"]
        tab = page.v190
        page.tabs.setCurrentWidget(tab)
        for k, v in (("goal", "describe"), ("rows", "repeated")):
            tab.answer(k, v)
        assert tab.advice.status == "unsupported" and tab.open_buttons == []
        tab.why_btn.click()
        assert w.pages["Teaching Studio 2.0"].lesson_id == "unsupported.survival"
        for k, v in (("rows", "one"), ("timing", "exact"), ("competing", "yes")):
            tab.answer(k, v)
        tab.learn_buttons[0][0].click()
        assert w.pages["Teaching Studio 2.0"].lesson_id == "method.S02"
        asked = []
        monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: asked.append(a[2]) or QMessageBox.Yes)
        tab.open_buttons[0][0].click()
        assert "Nothing is fitted" in asked[0] and w.sidebar.currentRow() == SECTIONS.index("Analysis Builder")
        assert w.pages["Analysis Builder"].spec.key == "surv_cif"
    finally:
        w.close()
