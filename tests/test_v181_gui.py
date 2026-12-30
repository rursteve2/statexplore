"""v1.8.1 page: the choices for shared study arms and for unknown decimals, a stored result whose input is held now, and the keyboard
row of MA-028 on the real plots."""
from __future__ import annotations

import pytest

pytest.importorskip("pytestqt")

from PySide6.QtCore import Qt  # noqa: E402

import pandas as pd  # noqa: E402

from statexplore.analysis.meta import check as CK  # noqa: E402
from statexplore.analysis.meta import state as S  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.gui.meta import decisions as D  # noqa: E402
from statexplore.gui.meta import wording as W  # noqa: E402
from tests.test_v180_meta_gui import BIN, choose, data, make, wait_run  # noqa: E402, F401
from tests.v180_gc import collector_guard  # noqa: E402, F401
from tests.v180_rlib import need_meta_r  # noqa: E402

HEAD = "study,event_T,total_T,event_C,total_C,arm_t,arm_c\n"
ARMS = {**BIN, "arm_t": "arm_t", "arm_c": "arm_c"}
LIMITS = dict(kind="generic", measure="GEN", scale="difference", uncertainty="ci", ci_normal_confirmed=True,
              columns={x: x for x in ("study", "yi", "ci_low", "ci_high")})


def arms(tmp_path):
    p = tmp_path / "arms.csv"
    p.write_text(HEAD + "S1,5,50,8,52,A,Usual care\nS2,8,52,9,61,usual  care,D\nS3,3,40,6,41,E,F\n", encoding="utf-8")
    return import_file(p)


def test_a_shared_group_is_named_and_a_local_label_needs_a_reason(make, tmp_path):  # noqa: F811
    p = make(arms(tmp_path), columns=ARMS)
    p.go("Check")
    assert p.check.select_issue("meta.dep.arm")
    box = p.check.box
    assert "Usual care in S1 (row 1, comparison), S2 (row 2, intervention)" in box.head.text()
    assert [c.id for c in D.choices(box.issue, box.ck)] == ["local_arm", "exclude"]
    box.group.buttons()[0].setChecked(True)
    box.preview()
    assert not box.ok.isEnabled()                                          # no reason yet
    shown = choose(p, "meta.dep.arm", "local_arm", reason="each hospital has its own patients")
    assert "0 now, 3 afterwards" in shown or "1 now, 3 afterwards" in shown
    assert [(x.name, x.reason, x.studies) for x in p.ctl.syn.local_arms] == [("usual care", "each hospital has its own patients", ("S1", "S2"))] and not p.ctl.check()[0].blocked
    (text, back), = [x for x in D.made(p.ctl.syn) if "group name" in x[0]]
    assert "usual care" in text and back == {"local_arms": ()}
    p.ctl.undo()
    assert p.ctl.syn.local_arms == () and p.ctl.check()[0].blocked


def test_the_picker_shows_both_groups_of_each_row(make, tmp_path):  # noqa: F811
    p = make(arms(tmp_path), columns=ARMS)
    choose(p, "meta.dep.arm", "exclude", rows=[2], reason="same patients as S1")
    assert [(d.row, d.reason) for d in p.ctl.syn.decisions] == [(2, "same patients as S1")] and p.ctl.check()[0].k == 2


def test_unknown_decimals_are_shown_and_stated(make, tmp_path):  # noqa: F811
    pd.DataFrame([["A", 2.0, 1.0, 4.0], ["B", 3.0, 2.0, 4.0]], columns=["study", "yi", "ci_low", "ci_high"]).to_excel(
        tmp_path / "t.xlsx", index=False)
    p = make(import_file(tmp_path / "t.xlsx"), **LIMITS)
    p.go("Check")
    assert p.check.select_issue("meta.row.ci_precision") and "0 decimals visible" in p.check.box.head.text()
    shown = choose(p, "meta.row.ci_precision", "decimals", option="2")
    assert p.ctl.syn.ci_decimals == 2 and [i.rid for i in p.ctl.check()[0].blockers()] == ["meta.row.ci_asymmetric"], shown
    p.ctl.undo()
    choose(p, "meta.row.ci_precision", "as_shown")
    ck = p.ctl.check()[0]
    assert not ck.blocked and any("confirmed by the user" in x for x in W.formula(p.ctl.syn, ck.rows[0]))


def test_a_confirmation_ends_with_the_column_it_was_given_for():
    from statexplore.analysis.meta.model import LocalArm, Synthesis

    s = Synthesis(columns=ARMS, local_arms=(LocalArm("b", "r", ("S1",)),))
    assert D.changed(s, {"columns": {**ARMS, "arm_c": "other"}})["local_arms"] == ()
    assert "local_arms" not in D.changed(s, {"level": 0.9})
    s = Synthesis(**LIMITS, ci_decimals_confirmed=True)
    assert D.changed(s, {"columns": {**LIMITS["columns"], "yi": "other"}})["ci_decimals_confirmed"] is False
    assert D.changed(Synthesis(**LIMITS, ci_decimals=2), {"columns": {**LIMITS["columns"], "yi": "other"}})["ci_decimals"] is None


def test_a_result_on_held_input_is_shown_as_out_of_date_and_not_exported(make, tmp_path, qtbot, monkeypatch):  # noqa: F811
    need_meta_r()
    rule = CK._arms
    monkeypatch.setattr(CK, "_arms", lambda *_a: None)
    S._HELD.clear()
    p = make(arms(tmp_path), columns=ARMS)
    assert p.ctl.run()
    wait_run(qtbot, p)
    assert p.ctl.status(p.ctl.result()).current and p.results.export.isEnabled()
    monkeypatch.setattr(CK, "_arms", rule)
    S._HELD.clear()
    st = p.ctl.status(p.ctl.result())
    assert st.state == "stale" and "stops this analysis" in st.reasons[0]
    p.go("Interpret")
    p.results.load()
    assert "OUT OF DATE" in p.results.banner.text() and not p.results.export.isEnabled()
    S._HELD.clear()


def test_MA028_keyboard_row_on_the_real_forest_plot(make, qtbot):  # noqa: F811
    """Tab reaches the plot, the arrows move through the studies, Enter opens one, Esc leaves it; the focus can be seen."""
    from statexplore.gui.widgets.a11y import FOCUS_STYLE

    need_meta_r()
    p = make(data("restraints"), columns=BIN)
    p.setStyleSheet(FOCUS_STYLE)                                           # the main window gives it to every page
    assert p.ctl.run()
    wait_run(qtbot, p)
    p.go("Interpret")
    with qtbot.waitActive(p, timeout=5000):                                # :focus styles need an active window
        p.activateWindow()
    tab = p.results.plots["forest"]
    p.results.tabs.setCurrentWidget(tab)
    qtbot.waitUntil(lambda: not tab.waiting and tab.view.has_image(), timeout=30000)
    v, opened = tab.view, []
    tab.study_opened.connect(opened.append)
    tab.sort.setFocus()
    qtbot.keyClick(tab.sort, Qt.Key_Tab)
    assert p.window().focusWidget() is v and v.focusPolicy() & Qt.TabFocus
    qtbot.waitUntil(v.hasFocus, timeout=5000)
    with_focus = v.grab().toImage()
    rows = []
    for _ in range(3):
        qtbot.keyClick(v, Qt.Key_Down)
        rows.append(tab.row)
    qtbot.keyClick(v, Qt.Key_Up)
    assert len(set(rows)) == 3 and tab.row == rows[1] and v.mark is not None and tab.selected.text()
    qtbot.keyClick(v, Qt.Key_Return)
    assert opened == [rows[1]]
    if p.window().focusWidget() is not v:
        p.go("Interpret")
        p.results.tabs.setCurrentWidget(tab)
        v.setFocus()
    qtbot.keyClick(v, Qt.Key_Escape)
    assert tab.row is None and v.mark is None
    tab.sort.setFocus()
    assert v.grab().toImage() != with_focus
