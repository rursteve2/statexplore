"""v1.8.0 Meta-analysis page: steps, views, choices with consequences, run / stop / out-of-date, undo, saved syntheses, large
tables, keyboard and names. Expected behavior: tests/fixtures/v180/rules (MA-002, 004, 005, 009, 023, 031, 032, 034, 035)."""
from __future__ import annotations

import gc
import json
import os
import threading
import time
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QCheckBox, QComboBox, QLineEdit, QMessageBox,  # noqa: E402
                               QPushButton, QRadioButton)

from statexplore.analysis.meta.model import Decision, ExclusionSet, Synthesis  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.gui.meta import controller as C  # noqa: E402
from statexplore.gui.meta import decisions as D  # noqa: E402
from statexplore.gui.meta import wording as W  # noqa: E402
from tests.v180_gc import collector_guard  # noqa: E402, F401
from tests.v180_rlib import need_meta_r  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "v180"
BIN = {"study": "study", "event_t": "event_T", "total_t": "total_T", "event_c": "event_C", "total_c": "total_C"}
GEN = {"study": "study", "yi": "yi", "se": "se"}


def data(name):
    return import_file(FIX / "inputs" / f"{name}.csv")


def reference(name, case):
    return json.loads((FIX / "reference" / f"{name}.json").read_text(encoding="utf-8"))["cases"][case]


@pytest.fixture
def make(qtbot):
    """make(dataset, **settings) -> a visible page with that synthesis."""
    from statexplore.gui.meta.page import MetaPage
    from statexplore.gui.state import AppState

    made = []

    def build(ds, **kw):
        st = AppState()
        st.set_project(Project(ds))
        p = MetaPage(st)
        qtbot.addWidget(p)
        p.resize(1230, 740)
        p.show()
        made.append((st, p))
        if kw:
            assert p.ctl.set(Synthesis(**{"direction_confirmed": True, "leave_one_out": False, **kw}))
        return p

    yield build
    for st, p in made:
        st.wait_idle()
        st.dirty = False
        st.cleanup()
        p.close()
    made.clear()
    gc.collect()                                                           # old Qt objects go here, on the GUI thread


def choose(page, rid, cid, rows=None, reason="", option=None):
    """Work on a finding as a person does: select it, choose, look at the consequence, confirm."""
    page.go("Check")
    assert page.check.select_issue(rid), [i.rid for i in page.check.model.shown]
    box = page.check.box
    found = D.choices(box.issue, box.ck)
    box.group.buttons()[[c.id for c in found].index(cid)].setChecked(True)
    if option:
        box.option.setCurrentIndex(box.option.findData(option))
        box.option.activated.emit(box.option.currentIndex())
    if rows is not None:
        box.picker.set_on(rows)
    box.preview()
    shown = box.effect.text()
    box.reason.setText(reason)
    assert box.ok.isEnabled()
    box.ok.click()
    return shown


def type_in(edit, text):
    edit.selectAll()
    edit.insert(text)                                                      # as typing does: marks the field as edited


def shown_texts(area):
    from PySide6.QtWidgets import QLabel

    return "\n".join(x.text() for x in area.widget().findChildren(QLabel))


def wait_run(qtbot, page, ms=90000):
    qtbot.waitUntil(lambda: page.ctl.running is None, timeout=ms)


# ---- steps, mapping -----------------------------------------------------------------------------------------------------------

def test_new_page_has_no_synthesis_and_the_first_edit_makes_one(make):
    p = make(data("restraints"))
    assert p.ctl.slot is None and len(p.state.project.meta) == 0 and not p.btn["undo"].isEnabled()
    assert [b.text().split()[1] for b in p.steps.values()] == list(W.STEPS)
    type_in(p.define.edits["outcome"], "restraint")
    p.define.edits["outcome"].editingFinished.emit()
    assert p.ctl.syn.question == {"outcome": "restraint"} and len(p.state.project.meta) == 1


def test_no_dataset_gives_a_plain_message(qtbot):
    from statexplore.gui.meta.page import MetaPage
    from statexplore.gui.state import AppState

    p = MetaPage(AppState())
    qtbot.addWidget(p)
    p.show()
    for s in W.STEPS:
        p.go(s)
    assert "Open a dataset" in p.head.text() and not p.run.run.isEnabled()
    assert not p.ctl.change(level=0.9) and "Open a dataset" in p.refusal.text()
    p.state.cleanup()


def test_suggestions_are_shown_and_never_assigned_or_confirmed_by_themselves(make):
    p = make(data("restraints"))
    p.go("Map")
    assert "event_T" in p.map.suggestion.text() and p.ctl.syn.columns == {} and p.ctl.slot is None
    assert "not assigned" in p.map.problem.text()
    p.map.use.click()
    assert {**BIN, "cohort": "cohort", "time": "days"} == p.ctl.syn.columns
    assert not p.ctl.syn.direction_confirmed and not p.map.confirm.isChecked()
    p.go("Run")
    assert not p.run.run.isEnabled() and "direction" in p.run.why.text()
    p.go("Map")
    p.map.confirm.setChecked(True)
    p.go("Run")
    assert p.run.run.isEnabled() and not p.run.why.isVisible()


@pytest.mark.parametrize("columns,kind,expected", [
    (["author", "ai", "n1i", "ci", "n2i"], "binary", {"study": "author", "event_t": "ai", "total_t": "n1i", "event_c": "ci",
                                                      "total_c": "n2i"}),
    (["Study", "eventsTreatment", "totalTreatment", "eventsControl", "totalControl"], "binary",
     {"study": "Study", "event_t": "eventsTreatment", "total_t": "totalTreatment", "event_c": "eventsControl",
      "total_c": "totalControl"}),
    (["trial", "mean_int", "sd_int", "n_int", "mean_ctl", "sd_ctl", "n_ctl"], "continuous",
     {"study": "trial", "mean_t": "mean_int", "sd_t": "sd_int", "n_t": "n_int", "mean_c": "mean_ctl", "sd_c": "sd_ctl",
      "n_c": "n_ctl"}),
    (["study", "trial", "logrr", "se"], "generic", {"yi": "logrr", "se": "se"}),          # two study columns: none suggested
])
def test_suggestions_from_names(columns, kind, expected):
    m = {"binary": "RR", "continuous": "MD", "generic": "GEN"}[kind]
    assert W.suggest(Synthesis(kind=kind, measure=m), columns) == expected


def test_a_change_of_the_comparison_withdraws_its_confirmation(make):
    p = make(data("restraints"), columns=BIN)
    p.go("Map")
    before = p.map.direction.text()
    p.map.swap.click()
    assert p.ctl.syn.swap_arms and not p.ctl.syn.direction_confirmed and p.map.direction.text() != before
    assert "Ward-01: 21 of 95 with the intervention" in p.map.direction.text()
    p.map.confirm.setChecked(True)
    p.ctl.change(level=0.9)
    assert p.ctl.syn.direction_confirmed                                   # an unrelated setting keeps it
    p.ctl.change(measure="OR")
    assert not p.ctl.syn.direction_confirmed


def test_formula_of_the_selected_row(make):
    p = make(data("restraints"), columns=BIN)
    p.go("Map")
    p.map.table.go_to(2)
    t = p.map.formula.text()
    assert "Ward-02" in t and "(18 / 110) / (24 / 112) = 0.7636" in t


def test_converted_interval_shows_the_rounding_range(make, tmp_path):
    f = tmp_path / "ci.csv"
    f.write_text("study,rr,lower,upper\nA,1.8,1.1,3.2\nB,0.1,0.1,0.2\nC,1.80,1.10,3.20\n")
    ds = import_file(f)
    p = make(ds, kind="generic", measure="GEN", scale="ratio", uncertainty="ci",
             columns={"study": "study", "yi": "rr", "ci_low": "lower", "ci_high": "upper"})
    p.go("Check")
    assert p.check.select_issue("meta.row.ci_unconfirmed")
    shown = choose(p, "meta.row.ci_unconfirmed", "ci_normal")
    assert "If you confirm this" in shown and p.ctl.syn.ci_normal_confirmed
    r = p.ctl.check()[0].rows[0]
    assert r.se_range and any("Rounding of the entered digits" in x for x in W.formula(p.ctl.syn, r))
    p.ctl.change(ci_level=0.9)
    assert not p.ctl.syn.ci_normal_confirmed                               # the confirmed statement named the level


# ---- views ---------------------------------------------------------------------------------------------------------------------

def test_switching_views_changes_no_setting(make):
    p = make(data("Z01"), columns={**BIN, "moderator": "setting"}, moderator_type="subgroup", level=0.9, test="knha",
             sensitivities=("DL",), exclusion_sets=(ExclusionSet("s", (3,), "why"),))
    before, undo = p.ctl.syn, len(p.ctl.slot.undo_stack)
    for on in (True, False, True, False):
        p.view_btn.click()
        assert p.advanced is on
        for s in W.STEPS:
            p.go(s)
    assert p.ctl.syn is before and len(p.ctl.slot.undo_stack) == undo
    p.set_view(True)
    p.go("Specify")
    p.specify.level.setValue(95)                                           # the same parts edit the same synthesis
    p.set_view(False)
    p.go("Specify")
    assert p.ctl.syn.level == 0.95 and p.specify.level.value() == 95 and p.specify.level.isVisible()


# ---- choices ---------------------------------------------------------------------------------------------------------------------

def test_MA009_zero_cell_choices_show_their_consequence_first(make):
    p = make(data("Z01"), columns=BIN)
    p.go("Check")
    box = p.check.box
    assert [c.id for c in D.choices(box.issue, box.ck)] == ["mh", "add_half", "exclude"]
    assert not any(b.isChecked() for b in box.group.buttons()) and not box.ok.isVisible()      # nothing is preselected
    before = p.ctl.syn
    shown = choose(p, "meta.sparse.pause", "add_half")
    assert "11 now, 12 afterwards" in shown and "Mantel-Haenszel" in shown and "Ward-01" in shown
    assert before.sparse == "pause" and p.ctl.syn.sparse == "add_half" and p.ctl.check()[0].k == 12
    assert p.ctl.check()[0].rows[0].raw["event_t"] == 0                    # entered cells stay
    p.check.made.setCurrentRow(0)
    p.check.back.click()
    assert p.ctl.syn.sparse == "pause"
    shown = choose(p, "meta.sparse.pause", "mh")
    assert "one common ratio" in shown and p.ctl.syn.model == "mh" and not p.ctl.check()[0].blocked


@pytest.mark.parametrize("name,measure,ids", [("Z02", "RD", ["zero_variance", "exclude"]), ("Z03", "RR", ["mh", "zero_variance", "exclude"]),
                                              ("FX180-all_vs_none", "RD", ["add_half", "zero_variance", "exclude"])])
def test_MA009_zero_variance(make, name, measure, ids):
    p = make(data(name), columns=BIN, measure=measure)
    p.go("Check")
    assert p.check.select_issue("meta.sparse.zero_variance")
    assert [c.id for c in D.choices(p.check.box.issue, p.check.box.ck)] == ids
    shown = choose(p, "meta.sparse.zero_variance", "zero_variance")
    assert ("away from zero" in shown) == (measure == "RD") and p.ctl.check()[0].k == 11
    p.ctl.change(measure="OR")
    assert not p.ctl.syn.zero_variance_excluded                            # confirmed for the other measure only


def test_MA002_repeat_reports(make):
    cols = {**BIN, "cohort": "cohort", "report": "doi", "time": "timepoint_days", "note": "report"}
    p = make(data("FX180-repeat_reports"), columns=cols)
    p.go("Check")
    rids = [(i.rid, i.rows) for i in p.check.model.shown]
    assert ("meta.dep.cohort", (1, 2)) in rids and ("meta.dep.cohort", (3, 4)) in rids
    assert ("meta.dep.report_linked", (5, 6)) in rids
    assert p.check.select_issue("meta.dep.cohort") and p.check.box.picker.on == set()          # the program picks no row
    assert not p.check.box.ok.isEnabled()
    choose(p, "meta.dep.cohort", "exclude", [2], "other time point of the same cohort")
    choose(p, "meta.dep.cohort", "exclude", [4], "other report of the same cohort")
    ck = p.ctl.check()[0]
    assert [r.row for r in ck.included] == [1, 3, 5, 6, 7] and not ck.blocked
    p.check.rows_kind.setCurrentIndex(p.check.rows_kind.findData("excluded"))
    p.check._filter_rows()
    m = p.check.table.model_
    remark = m.frame.columns.get_loc("remark")
    assert [m.index(i, remark).data() for i in range(m.rowCount())] == ["other time point of the same cohort",
                                                                       "other report of the same cohort"]
    p.check.table.go_to(2)
    p.check.again.click()
    assert [(d.row, d.label) for d in p.ctl.syn.decisions] == [(4, "Elm follow-up")]


def test_a_reason_is_required_and_typing_does_not_run_the_check(make, monkeypatch):
    p = make(data("Z04"), columns=BIN)
    p.go("Check")
    assert p.check.select_issue("meta.row.count")
    box = p.check.box
    box.preview()
    assert box.picker.on == {1} and "Left out by you: Ward-01" in box.effect.text() and not box.ok.isEnabled()
    calls = []
    real = D.CK.run
    monkeypatch.setattr(D.CK, "run", lambda *a: calls.append(1) or real(*a))
    for i in range(1, 9):
        box.reason.setText("typing..."[:i])
    assert calls == [] and box.ok.isEnabled()
    box.reason.setText("   ")
    assert not box.ok.isEnabled()


def test_time_points_can_be_combined_with_a_reason_or_reduced_to_one(make):
    p = make(data("Z09"), columns={**BIN, "time": "days"})
    p.go("Check")
    p.check.select_issue("meta.cmp.time")
    box = p.check.box
    box.group.buttons()[1].setChecked(True)
    box.keep.setCurrentIndex(box.keep.findData("30"))
    box.keep.activated.emit(box.keep.currentIndex())
    assert box.picker.on == {1}
    choose(p, "meta.cmp.time", "combine", reason="harmonized in the protocol")
    assert p.ctl.syn.time_reason == "harmonized in the protocol" and not p.ctl.check()[0].blocked


def test_MA005_cluster_design(make):
    p = make(data("Z12"), columns={**BIN, "design": "design"})
    shown = choose(p, "meta.dep.cluster", "exclude", [1], "cluster design, not adjusted")
    assert "11 afterwards" in shown and p.ctl.check()[0].k == 11 and not p.ctl.check()[0].blocked


def test_unknown_design_gets_its_meaning(make, tmp_path):
    df = pd.read_csv(FIX / "inputs" / "restraints.csv").assign(design="parallel")
    df.loc[0, "design"] = "stepped wedge"
    df.to_csv(tmp_path / "d.csv", index=False)
    p = make(import_file(tmp_path / "d.csv"), columns={**BIN, "design": "design"})
    shown = choose(p, "meta.dep.design", "design", option="cluster_unadjusted")
    assert "need a choice: 1 now, 1 afterwards" in shown and p.ctl.syn.design_classes == {"stepped wedge": "cluster_unadjusted"}


@pytest.mark.parametrize("cid,rows", [("move", [(3, "Ward-02")]), ("keep_row", [(2, "New")]), ("forget", [])])
def test_a_saved_exclusion_follows_its_study_only_by_choice(make, tmp_path, cid, rows):
    df = pd.read_csv(FIX / "inputs" / "restraints.csv")
    new = pd.concat([df.iloc[:1], df.iloc[:1].assign(study="New", cohort="C99"), df.iloc[1:]])       # every row moves by one
    new.to_csv(tmp_path / "moved.csv", index=False)
    p = make(import_file(tmp_path / "moved.csv"), columns=BIN, decisions=(Decision(2, "exclude", "why", False, "Ward-02"),),
             exclusion_sets=(ExclusionSet("s", (4,), "r", True, ("Ward-04",)),))      # row 4 holds Ward-03 now
    p.go("Check")
    assert [i.rid for i in p.check.model.shown] == ["meta.decision.unknown"] * 2 and p.ctl.why_not_run()
    assert [c.id for c in D.choices(p.check.box.issue, p.check.box.ck)] == ["move", "move_all", "keep_row", "forget"]
    choose(p, "meta.decision.unknown", cid)
    assert [(d.row, d.label) for d in p.ctl.syn.decisions] == rows
    choose(p, "meta.decision.unknown", "move")
    assert p.ctl.syn.exclusion_sets[0].rows == (5,) and p.ctl.syn.exclusion_sets[0].labels == ("Ward-04",)
    assert p.ctl.why_not_run() == ""


def test_filtered_rows_and_a_holdout_are_explained(make, qtbot):
    from statexplore.core.dataset import HoldoutSpec
    from statexplore.core.derive import FilterSpec

    ds = data("restraints")
    p = make(ds, columns=BIN)
    ds.add_filter(FilterSpec(variable="study", op="!=", value="Ward-01"))
    p.state.notify_metadata_changed()
    p.go("Check")
    assert "left out by a filter" in p.check.summary.text() and "left out by you" not in p.check.summary.text()
    p.check.table.go_to(1)
    assert not p.check.again.isEnabled() and p.check.select_issue("meta.row.filtered")
    with qtbot.waitSignal(p.state.open_preconfigured) as s:
        p.check.box.go.click()
    assert s.args[0] == "Dataset Explorer"
    ds.remove_filter(0)
    ds.set_holdout(HoldoutSpec(0.2, 1))
    p.state.notify_metadata_changed()
    assert "holdout" in p.ctl.why_not_run() and p.check.select_issue("meta.map.holdout") and p.check.box.go.isVisible()


def test_findings_filter_and_links(make):
    p = make(data("Z02"), columns={**BIN, "cohort": "cohort"})
    p.go("Check")
    p.check.kind.setCurrentIndex(p.check.kind.findData("block"))
    p.check._findings()
    assert p.check.model.rowCount() == 0
    p.check.kind.setCurrentIndex(0)
    p.check._findings()
    assert p.check.model.rowCount() == 1
    p.check.show_rows.click()
    assert p.check.table.rows() == (1,) and p.check.table.model_.rowCount() == 1
    p.check.search.setText("nothing like this")
    assert p.check.model.rowCount() == 0


# ---- specify -----------------------------------------------------------------------------------------------------------------------

def test_specify_states_what_is_possible(make):
    p = make(data("FX180-three_groups_19"), kind="generic", measure="GEN", columns={**GEN, "moderator": "group"},
             moderator_type="subgroup")
    p.go("Specify")
    assert "needs 20 studies" in p.specify.mod_note.text() and "19 of 20" in p.specify.mod_note.text()
    p = make(data("restraints"), columns=BIN)
    p.go("Specify")
    assert not p.specify.egger.isEnabled() and "mean differences" in p.specify.egger_note.text()
    p.specify.models["mh"].setChecked(True)
    assert p.ctl.syn.model == "mh" and not p.specify.test.isEnabled()
    assert not any(b.isEnabled() for b in p.specify.sens.values())
    ok = p.ctl.change(measure="RD")
    assert not ok and p.ctl.syn.measure == "RR" and "Mantel-Haenszel" in p.refusal.text()       # refused, nothing switched


def test_MA035_leave_one_out_asks_above_100(make):
    ds = data("FX180-scale_1000")
    p = make(ds, kind="generic", measure="GEN", columns=GEN, leave_one_out=True)
    p.go("Specify")
    assert p.specify.loo_ok.isVisible() and "minutes" in p.specify.loo_ok.text()
    assert "Leave-one-out" in p.ctl.why_not_run() and not p.ctl.run()
    choose(p, "meta.fit.loo_confirm", "loo_off")
    assert not p.ctl.syn.leave_one_out and p.ctl.why_not_run() == ""


def test_comparison_without_studies_dialog(make, qtbot):
    from statexplore.gui.meta.specify import SetDialog

    p = make(data("restraints"), columns=BIN)
    d = SetDialog(p, p.ctl.check()[0], {"used"}, seen=True)
    qtbot.addWidget(d)
    ok = d.box.buttons()[0]
    d.name.setText("used")
    assert "used already" in d.note.text() and not ok.isEnabled()
    d.name.setText("without large")
    d.picker.set_on([11])
    d.reason.setText("largest study")
    assert ok.isEnabled() and d.value() == ExclusionSet("without large", (11,), "largest study", True, ("Ward-11",))


# ---- saved syntheses, undo -----------------------------------------------------------------------------------------------------------

def test_new_copy_rename_delete_undo(make, monkeypatch):
    p = make(data("restraints"), columns=BIN)
    p.btn["copy"].click()
    assert [s.name for s in p.state.project.meta.slots] == ["Synthesis 1", "Synthesis 1 (copy)"]
    p.ctl.change(level=0.8)
    assert p.state.project.meta.slots[0].synthesis.level == 0.95
    p.ctl.rename("  Second\nname ")
    assert p.slots.currentText() == "Second name"
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Cancel)
    p.btn["delete"].click()
    assert len(p.state.project.meta) == 2
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    p.btn["delete"].click()
    assert len(p.state.project.meta) == 1 and p.ctl.slot.name == "Synthesis 1"
    p.btn["undo"].click()
    assert len(p.state.project.meta) == 2 and p.ctl.slot.name == "Second name" and p.ctl.syn.level == 0.8
    p.btn["undo"].click()
    assert p.ctl.syn.level == 0.95
    p.slots.setCurrentIndex(0)
    p.slots.activated.emit(0)
    assert p.ctl.slot.name == "Synthesis 1"


def test_MA032_draft_is_saved_with_typed_text_and_open_findings(make, tmp_path):
    p = make(data("Z08"), columns={**BIN, "cohort": "cohort"})
    p.go("Define")
    type_in(p.define.edits["outcome"], "typed, field not left")
    assert p.state.dirty
    p.set_view(True)
    p.state.project.settings["forms"] = {"Meta-analysis": p.form_state()}
    p.state.project.save(tmp_path / "a.sxp")
    q = make(data("restraints"))
    q.state.set_project(Project.open(tmp_path / "a.sxp"))
    q.restore_form(q.state.project.settings["forms"]["Meta-analysis"])
    assert q.ctl.syn.to_dict() == p.ctl.syn.to_dict() and q.ctl.syn.question["outcome"] == "typed, field not left"
    assert q.advanced and [i.rid for i in q.ctl.check()[0].blockers()] == ["meta.dep.cohort"] and q.ctl.syn.decisions == ()


def test_a_project_without_a_synthesis_gets_nothing_from_this_page(make):
    p = make(data("restraints"))
    for s in W.STEPS:
        p.go(s)
    with pytest.raises(LookupError):
        p.form_state()
    assert p.state.project.settings == {} and not p.state.dirty and len(p.state.project.meta) == 0


def test_typed_text_stays_with_its_synthesis(make):
    p = make(data("restraints"), columns=BIN, question={"outcome": "first"})
    p.btn["copy"].click()
    p.go("Define")
    type_in(p.define.edits["outcome"], "second")
    p.slots.setCurrentIndex(0)
    p.slots.activated.emit(0)                                              # the typed text goes to the copy, not to this one
    assert [s.synthesis.question["outcome"] for s in p.state.project.meta.slots] == ["first", "second"]
    p.go("Check")
    p.ctl.change(question={"outcome": "changed elsewhere"})
    p.go("Run")
    assert p.ctl.syn.question == {"outcome": "changed elsewhere"}          # a hidden panel does not write back old text
    p.go("Define")
    type_in(p.define.edits["outcome"], "for the old project")
    p.state.set_project(Project(data("Z01")))
    p.go("Map")
    assert p.ctl.slot is None


# ---- running (no R): stop, superseded answers ---------------------------------------------------------------------------------------------

@pytest.fixture
def held(make, monkeypatch):
    """A page whose calculation waits for `go` and gives a finished result without R."""
    from statexplore.core.schema import AnalysisResult, EngineInfo

    p = make(data("restraints"), columns=BIN)
    p.gate = threading.Event()

    def fit(_session, ds, syn, **_kw):
        p.gate.wait(20)
        c = C.E.contract_base(ds, C.CK.run(ds, syn))
        c["state"] = "single"
        c["single"] = {"row": 1, "estimate": 0.0, "se_used": 1.0, "low": -1.0, "high": 1.0, "estimate_shown": 1.0,
                       "low_shown": 0.4, "high_shown": 2.7}
        r = AnalysisResult(kind="meta_analysis", title="t", engine=EngineInfo("R", "x"), script="", inputs={})
        r.values["meta"] = c
        return r, {}

    monkeypatch.setattr(C.E, "fit", fit)
    monkeypatch.setattr(p.state, "r_session", lambda: None)
    yield p
    p.gate.set()


def test_MA034_stop_returns_to_the_draft_and_the_late_answer_is_dropped(held, qtbot):
    p, syn = held, held.ctl.syn
    p.ctl.stop()                                                           # nothing runs: no error
    p.go("Run")
    p.run.run.click()
    assert p.run.stop.isEnabled() and p.run.bar.isVisible() and not p.run.run.isEnabled() and not p.btn["new"].isEnabled()
    qtbot.waitUntil(lambda: p.ctl.stage == "Calculating in R", timeout=5000)
    p.run.stop.click()
    p.run.stop.click()
    assert p.ctl.running is None and "Stopped" in p.run.message.text() and p.ctl.syn is syn and p.run.run.isEnabled()
    p.run.run.click()                                                      # the next run waits behind the ended one
    second = p.ctl.running
    p.gate.set()
    wait_run(qtbot, p, 20000)
    assert second is not None and len(p.state.project.results) == 1        # only the second answer was taken
    assert p.step == "Interpret" and "Current result" in p.results.banner.text()


def test_MA031_a_change_during_the_run_is_never_current(held, qtbot):
    p = held
    p.go("Run")
    p.run.run.click()
    p.ctl.change(level=0.9)
    p.gate.set()
    wait_run(qtbot, p, 20000)
    assert p.ctl.slot.fitted is None and "OUT OF DATE" in p.results.banner.text() and not p.results.export.isEnabled()
    assert p.results.contract["level"] == 0.95                             # shown with the settings it started with


def test_an_answer_for_a_closed_project_is_dropped(held, qtbot):
    p = held
    assert p.ctl.run()
    p.state.set_project(Project(data("Z01")))
    assert p.ctl.running is None
    p.gate.set()
    p.state.wait_idle()
    qtbot.wait(100)
    assert p.state.project.results == [] and p.ctl.result() is None


# ---- running with R ---------------------------------------------------------------------------------------------------------------------------

def test_fit_history_and_out_of_date(make, qtbot, tmp_path):
    need_meta_r()
    p = make(data("restraints"), columns={**BIN, "moderator": "setting"}, moderator_type="subgroup",
             question={"outcome": "restraint"}, leave_one_out=True)
    p.go("Run")
    p.run.run.click()
    wait_run(qtbot, p)
    r1 = p.results.result
    for kind in ("forest", "leave_one_out", "funnel"):                     # the real plots
        tab = p.results.plots[kind]
        p.results.tabs.setCurrentWidget(tab)
        qtbot.waitUntil(lambda t=tab: not t.waiting, timeout=30000)
        assert tab.view.has_image() and tab.note.text() == "", (kind, tab.note.text())
        qtbot.keyClick(tab.view, Qt.Key_Down)
        assert tab.row in tab.plot.order and tab.view.mark is not None and p.ctl.syn.decisions == ()
    assert not p.results.tabs.isTabVisible(p.results.tabs.indexOf(p.results.plots["bubble"]))
    ref = reference("pools", "restraints|RR|none|REML")
    assert r1.values["meta"]["main"]["estimate"] == pytest.approx(ref["estimate"], abs=1e-6)
    assert "Current result" in p.results.banner.text() and "Interpret (current)" in p.steps["Interpret"].text()
    names = [t.name for t in p.results.tables]
    assert {"Pooled result", "Study effects", "Leave-one-out", "Subgroups"} <= set(names)
    p.results.show_study(1)
    assert "of all weights" in p.results.calc["studies"].text() and p.results.calc["compare"].text() == p.results.calc["studies"].text()
    for i in range(p.results.tabs.count()):                                # every tab opens, also without the other parts
        p.results.tabs.setCurrentIndex(i)
    # views, notes: no; question, level: yes; undo: current again
    p.set_view(True)
    p.set_view(False)
    p.ctl.change(notes="free text")
    assert p.ctl.status(r1).current
    for kw in ({"question": {"outcome": "other"}}, {"level": 0.9}):
        p.ctl.change(**kw)
        p.go("Interpret")
        assert "OUT OF DATE" in p.results.banner.text() and p.results.result is r1 and not p.results.export.isEnabled()
        p.ctl.undo()
        assert "Current result" in p.results.banner.text()
    # another synthesis never shows this result
    p.btn["copy"].click()
    p.go("Interpret")
    assert p.results.result is None and "No result yet" in p.results.banner.text()
    p.ctl.select(p.state.project.meta.slots[0].id)
    # saved and opened again: current without a new fit; earlier results stay in the history
    p.state.project.save(tmp_path / "f.sxp")
    q = make(data("Z01"))
    q.state.set_project(Project.open(tmp_path / "f.sxp"))
    q.go("Interpret")
    assert "Current result" in q.results.banner.text() and q.results.contract["main"] == p.results.contract["main"]
    assert p.results.calc is not None and "0.71 [0.56, 0.90], 95% confidence interval" in shown_texts(p.results.pages["summary"])
    p.ctl.change(model="common", moderator_type="none")
    assert p.ctl.run()
    wait_run(qtbot, p)
    assert [x.id for x in p.ctl.history()] == [p.results.result.id, r1.id] and p.results.which.isVisible()
    p.results.which.setCurrentIndex(1)
    p.results.which.activated.emit(1)
    assert p.results.result is r1 and "OUT OF DATE" in p.results.banner.text()
    p.ctl.undo()                                                           # the earlier result fits this definition again
    assert p.ctl.result() is r1 and p.ctl.status(r1).current and "Current result" in p.results.banner.text()
    from statexplore.gui.pages.reports import _meta_mark

    marks = [_meta_mark(p.state.project, x) for x in p.state.project.results]
    assert marks[0] == " — current" and "PREVIOUS result" in marks[1]


def test_stop_a_real_calculation_then_the_next_fit_works(make, qtbot):
    need_meta_r()
    p = make(data("FX180-scale_1000"), kind="generic", measure="GEN", columns=GEN, leave_one_out=True,
             leave_one_out_confirmed=True)
    assert p.ctl.run()
    qtbot.waitUntil(lambda: p.ctl.stage == "Calculating in R" and p.state._worker is not None, timeout=60000)
    qtbot.wait(1500)
    p.go("Run")
    t = time.monotonic()
    p.run.stop.click()
    assert time.monotonic() - t < 1 and p.state.project.results == [] and "Stopped" in p.run.message.text()
    qtbot.wait(1)                                                          # now AppState ends the R process
    print("ending R took", round(time.monotonic() - t, 2), "s")
    qtbot.waitUntil(lambda: not p.state._r_tasks, timeout=10000)
    p.state.set_project(Project(data("Z01")))
    p.ctl.set(Synthesis(columns=BIN, direction_confirmed=True, sparse="add_half", leave_one_out=False))
    assert p.ctl.run()
    wait_run(qtbot, p)
    ref = reference("pools", "Z01|RR|half|REML")
    assert p.ctl.result().values["meta"]["main"]["estimate"] == pytest.approx(ref["estimate"], abs=1e-6)


# ---- plots (the interface of viz.meta_plots, without its drawing) ----------------------------------------------------------------------------

class FakePlot:
    """Two pages of studies in equal lines; the shape of viz.meta_plots.MetaPlot."""
    ok, reason, pages, alt, sizes = True, "", 2, "Forest plot of 12 studies.", [(8.5, 11.0)] * 2

    def __init__(self, c, options):
        from statexplore.core.schema import Table

        self.options = options
        self.order = [x["row"] for x in c["studies"]]
        self.table = Table("Forest plot", ["row", "study"], [[x["row"], x["label"]] for x in c["studies"]])

    def render(self, fmt, page, dpi):
        from PySide6.QtCore import QBuffer
        from PySide6.QtGui import QImage

        self.dpi = [*getattr(self, "dpi", []), (page, dpi)]
        img, b = QImage(int(8.5 * dpi), int(11 * dpi), QImage.Format_RGB32), QBuffer()
        img.fill(Qt.white)
        img.save(b, "PNG")
        return bytes(b.data())

    def locate(self, row):
        i = self.order.index(row)
        return i // 6, (0.0, (i % 6) / 6, 1.0, (i % 6 + 1) / 6)

    def pick(self, page, fx, fy):
        return self.order[page * 6 + min(5, int(fy * 6))]

    def tooltip(self, row):
        return f"study in row {row}"


def test_MA028_plot_and_table_share_one_selection(held, qtbot, monkeypatch):
    import types

    from statexplore.gui.meta import adapters

    p = held
    made = []
    monkeypatch.setitem(__import__("sys").modules, "statexplore.viz.meta_plots", types.SimpleNamespace(
        forest=lambda c, o: made.append(FakePlot(c, o)) or made[-1], funnel=lambda c, o: 1 / 0))
    p.gate.set()
    assert p.ctl.run()
    wait_run(qtbot, p, 20000)
    tab = p.results.plots["forest"]
    assert made == []                                                      # drawn only when looked at
    ready = lambda t=tab: qtbot.waitUntil(lambda: not t.waiting, timeout=10000)      # noqa: E731
    p.results.tabs.setCurrentWidget(tab)
    assert tab.note.text() == "Drawing…"                                   # in the background; the window stays free
    ready()
    assert len(made) == 1 and tab.view.has_image() and tab.where.text() == "Page 1 of 2"
    v = tab.view
    qtbot.keyClick(v, Qt.Key_Down)
    assert tab.row == 1 and v.mark is not None and "row 1" in tab.selected.text()
    assert tab.table.selectionModel().selectedRows()[0].row() == 0
    tab.table.selectRow(8)
    ready()
    assert tab.row == 9 and tab.page == 1 and tab.where.text() == "Page 2 of 2" and v.mark is not None
    qtbot.keyClick(v, Qt.Key_Return)
    assert p.results.tabs.currentIndex() == 1 and "Ward-09" in p.results.calc["studies"].text()
    p.results.tabs.setCurrentWidget(tab)
    qtbot.keyClick(v, Qt.Key_Escape)
    assert tab.row is None and p.ctl.syn.decisions == ()                   # selecting removes nothing
    qtbot.keyClick(v, Qt.Key_PageUp)
    ready()
    assert tab.page == 0 and not tab.buttons["prev"].isEnabled()
    settled = lambda: qtbot.waitUntil(lambda: not tab.waiting and not tab.again.isActive(), timeout=10000)      # noqa: E731
    settled()
    wide = made[-1].dpi[-1][1]
    for key, bigger in (("in", True), ("fit", False), ("wide", None)):     # drawn anew at the size that is shown
        tab.buttons[key].click()
        settled()
        dpi = made[-1].dpi[-1][1]
        assert v.zoom == 1.0 and (dpi > wide if bigger else dpi < wide if bigger is False else dpi == wide), key
    n = len(made[-1].dpi)
    for width in (1100, 1050, 1000):                                       # several steps of one resize: one drawing
        p.resize(width, 740)
    settled()
    assert len(made[-1].dpi) == n + 1 and made[-1].dpi[-1][1] < wide and v.zoom == 1.0
    tab.sort.setCurrentIndex(tab.sort.findData("weight"))
    tab.sort.activated.emit(tab.sort.currentIndex())
    ready()
    assert made[-1].options["sort"] == "weight" and made[-1].options["stale_reasons"] == ()
    p.ctl.change(level=0.9)
    ready()
    assert made[-1].options["stale_reasons"] == ("the definition changed after the analysis",)
    p.results.tabs.setCurrentWidget(p.results.plots["funnel"])             # a part that fails says so
    ready(p.results.plots["funnel"])
    assert "could not be drawn" in p.results.plots["funnel"].note.text()
    assert adapters.plot("bubble", {}, {})[1].endswith("The numbers are in the tables.")


# ---- damaged and unreadable content -----------------------------------------------------------------------------------------------------------

def test_a_damaged_result_shows_only_its_reason(held, qtbot, monkeypatch):
    p = held
    p.gate.set()
    assert p.ctl.run()
    wait_run(qtbot, p, 20000)
    r = p.results.result
    assert p.results.tabs.isVisible()
    monkeypatch.setattr(C.S, "readable", lambda x: "the main result is missing" if x is r else "")
    p.ctl._damaged.clear()
    r.values["meta"] = {"state": "fitted", "studies": "text"}
    p.ctl.changed.emit("data")
    assert p.results.banner.text() == "This stored result cannot be read: the main result is missing"
    assert not p.results.tabs.isVisible() and not p.results.export.isEnabled() and "no result" in p.steps["Interpret"].text()
    from statexplore.gui.pages.reports import ReportsPage

    page = ReportsPage(p.state)
    qtbot.addWidget(page)
    page.refresh() if hasattr(page, "refresh") else None
    assert "CANNOT BE READ" in page.results.item(0).text()


def test_an_unreadable_synthesis_is_listed_read_only(make, monkeypatch):
    p = make(data("restraints"), columns=BIN)
    st = p.state.project.meta
    payload = st.to_payload()
    payload["syntheses"].append({"schema": "sx-meta-slot/9", "name": "From the future", "id": "f"})
    p.state.project.meta = C.S.MetaStore.from_payload(payload)
    p.state.project_changed.emit()
    assert p.slots.count() == 2 and "cannot be read" in p.slots.itemText(1)
    p.slots.setCurrentIndex(1)
    p.slots.activated.emit(1)
    assert p.unread.isVisible() and "From the future" in p.unread.text() and not p.steps["Map"].isVisible()
    assert [k for k, b in p.btn.items() if b.isEnabled()] == ["new", "delete", "save"]
    p.slots.setCurrentIndex(0)
    p.slots.activated.emit(0)
    assert p.steps["Map"].isVisible() and p.btn["copy"].isEnabled()
    p.slots.setCurrentIndex(1)
    p.slots.activated.emit(1)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Cancel)
    p.btn["delete"].click()
    assert p.slots.count() == 2
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    p.btn["delete"].click()
    assert p.slots.count() == 1 and p.state.project.meta.unreadable == [] and p.ctl.slot is not None


# ---- wording ------------------------------------------------------------------------------------------------------------------------------------

def test_findings_name_columns_and_not_internal_words(make):
    p = make(data("Z07"), columns=BIN)
    p.go("Check")
    shown = " ".join([p.check.model.index(0, 1).data(), p.check.box.head.text(), p.ctl.why_not_run(),
                      str(list(p.check.table.model_.frame["remark"])), p.map.formula.text()])
    assert "Events, intervention (column event_T)" in shown and "event_t" not in shown
    p.ctl.change(model="mh", sensitivities=("knha",))
    assert any("Plain Knapp-Hartung" in p.check.model.index(i, 1).data() for i in range(p.check.model.rowCount()))


def test_reports_and_groups_are_counted_only_when_columns_name_them():
    from statexplore.gui.meta.results import table_words

    rows = [{"ids": {"arm_c": a}} for a in ("K1", "k1", "K2", "")]
    c = {"counts": {"reports": 4, "cohorts": 4}, "studies": rows}
    assert table_words(c, Synthesis(columns={"arm_c": "g"})) == \
        "The table has 4 rows. 2 rows share a comparison group with another row."
    c = {"counts": {"reports": 3, "cohorts": 2}, "studies": [{"ids": {}}] * 4}
    assert table_words(c, Synthesis(columns={"report": "r", "cohort": "c"})) == \
        "The table has 4 rows from 3 reports and 2 groups of participants."


# ---- size, keyboard, names -----------------------------------------------------------------------------------------------------------------------

def big_table(path, n):
    pd.DataFrame({"study": [f"S{i:05d}" for i in range(1, n + 1)], "yi": [(i % 40) / 50 for i in range(n)],
                  "se": [0.0 if i == n - 2 else 0.05 + (i % 9) / 100 for i in range(n)]}).to_csv(path, index=False)
    return import_file(path)


def test_MA035_ten_thousand_rows(make, qtbot, tmp_path):
    p = make(big_table(tmp_path / "b.csv", 10000), kind="generic", measure="GEN", columns=GEN)
    widgets = len(p.findChildren(QPushButton))
    slow = {}
    for s in ("Map", "Check", "Specify", "Run"):
        t = time.monotonic()
        p.go(s)
        slow[s] = time.monotonic() - t
    p.go("Check")
    assert p.check.select_issue("meta.row.se") and p.check.box.issue.rows == (9999,)
    assert p.check.table.rows() == (9999,)                                 # reachable from the finding
    t = time.monotonic()
    choose(p, "meta.row.se", "exclude", reason="no usable standard error")
    slow["choice"] = time.monotonic() - t
    t = time.monotonic()
    p.check.table.model_.set_query("S0777")
    slow["search"] = time.monotonic() - t
    assert p.check.table.model_.rowCount() == 10
    assert "1,000 studies" in p.ctl.why_not_run() and not p.ctl.run()
    p.go("Interpret")
    assert p.results.tabs.isTabVisible(1) and p.results.contract["state"] == "refused"       # studies without a fit
    for kind in ("forest", "funnel"):                                      # drawn in the background, page by page
        tab, t = p.results.plots[kind], time.monotonic()
        p.results.tabs.setCurrentWidget(tab)
        slow[f"{kind}, window blocked"] = time.monotonic() - t
        qtbot.waitUntil(lambda t=tab: not t.waiting, timeout=60000)
        slow[f"{kind}, shown"] = time.monotonic() - t
        assert tab.view.has_image() and (kind == "funnel" or tab.plot.pages > 100)
    assert len(p.findChildren(QPushButton)) <= widgets + 5
    print(slow)
    assert all(v < 5 for k, v in slow.items() if "shown" not in k), slow


def test_keyboard_only(make, qtbot):
    p = make(data("Z01"), columns=BIN)
    p.activateWindow()
    p.go("Check")
    box = p.check.box
    b = box.group.buttons()[2]
    b.setFocus()
    qtbot.keyClick(b, Qt.Key_Space)
    v = box.pick_view
    assert box.picker.on == {1}
    v.setCurrentIndex(box.picker.index(0, 2))
    qtbot.keyClick(v, Qt.Key_Space)
    assert box.picker.on == set()
    qtbot.keyClick(v, Qt.Key_Space)
    box.preview()
    qtbot.keyClicks(box.reason, "zero events")
    qtbot.keyClick(box.reason, Qt.Key_Return)
    assert [(d.row, d.reason) for d in p.ctl.syn.decisions] == [(1, "zero events")]
    for t in p.findChildren(QAbstractItemView):
        if hasattr(t, "tabKeyNavigation") and t.window() is p.window():
            assert not t.tabKeyNavigation(), t.accessibleName()            # Tab leaves every table
    # Tab goes around the visible controls of a step and comes back
    p.go("Specify")
    p.steps["Specify"].setFocus()
    seen, w = [], p.focusWidget()
    for _ in range(80):
        qtbot.keyClick(w, Qt.Key_Tab)
        w = p.window().focusWidget()
        if w in seen:
            break
        seen.append(w)
    assert p.specify.test in seen and p.specify.add in seen and p.next in seen


@pytest.mark.parametrize("advanced", [False, True])
def test_MA040_page_in_use_is_accessible_and_fits(make, qtbot, advanced):
    """The shared audits (44C, 44D) on the page with findings, choices and a finished result, not only when it is empty."""
    from tests.v180_a11y import assert_accessible, prepare
    from tests.v180_layout import layout_findings

    need_meta_r()
    p = make(data("Z01"), columns={**BIN, "moderator": "setting"}, moderator_type="subgroup", leave_one_out=True)
    p.set_view(advanced)
    prepare(p)
    p.go("Check")
    assert p.check.select_issue("meta.sparse.pause")

    def look():
        assert_accessible(p)
        found = layout_findings(p)
        assert not found, "\n".join(map(str, found))

    for step in W.STEPS if not advanced else ("Check",):
        p.go(step)
        qtbot.wait(30)
        look()
    choose(p, "meta.sparse.pause", D.choices(p.check.box.issue, p.check.box.ck)[1].id)
    p.ctl.run()
    wait_run(qtbot, p)
    p.go("Interpret")
    qtbot.wait(300)
    look()


def test_every_control_has_a_name_and_no_page_is_wider_than_the_window(make):
    p = make(data("Z01"), columns={**BIN, "moderator": "setting"}, moderator_type="subgroup")
    for s in W.STEPS:
        p.go(s)
        assert p.minimumSizeHint().width() <= 800, (s, p.minimumSizeHint())
        assert p.minimumSizeHint().height() <= 560, (s, p.minimumSizeHint())
    for cls in (QPushButton, QComboBox, QCheckBox, QRadioButton, QLineEdit, QAbstractSpinBox, QAbstractItemView):
        for w in p.findChildren(cls):
            inner = w.parent()
            if isinstance(inner, (QComboBox, QAbstractSpinBox)) or w.objectName().startswith("qt_") or \
                    type(inner).__name__ in ("QComboBoxPrivateContainer", "QTabBar", "QTableView", "StudyTable", "PickerView"):
                continue
            text = w.text() if hasattr(w, "text") and not isinstance(w, QLineEdit) else ""
            assert w.accessibleName() or text or not w.isVisible(), (type(w).__name__, type(inner).__name__)


def test_every_qt_model_of_the_page_has_a_parent(make):
    p = make(data("restraints"), columns=BIN)
    for m in (p.ctl, p.map.columns, p.map.table.model_, p.check.model, p.check.table.model_, p.check.box.picker,
              *(t.model for t in p.results.plots.values())):
        assert m.parent() is not None, m


def test_page_is_registered():
    from statexplore import extensions as ext
    from statexplore.gui.main_window import SECTIONS

    assert SECTIONS.index("Meta-analysis") == SECTIONS.index("CFA / SEM") + 1
    assert "statexplore.gui.meta.page:MetaPage" in [e.factory for e in ext.pages()]
