"""v1.7.0 workstream gui, independent review G round 1 (review170/G/REVIEW_G.md): one red/green test per finding.

G-1 a fit finishing while another model version is selected; G-2 estimator switch must not change FIML silently;
G-3 ID detection (token-based names, sequential 1..n columns, explicit override; foundation binding); G-4 backtick
column names; G-5 unapplied builder / syntax edits kept; G-6 typed stale reason (data changed during a fit); G-7
diagram keyboard route; G-9 builder column width; G-10 Reports marks stale SEM results, compare copies own their meta.
No R (stand-in engine output through the controller's real completion path, as in test_v170_gui_model.py).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("pytestqt")

from statexplore.analysis.sem import SemRefused, emit, parse  # noqa: E402
from statexplore.analysis.sem.binding import data_identity  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
SEM = CFA + "B ~ A\n"


def _page(path):
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(Project(import_file(path)))
    p = SemPage(st)
    p.resize(1500, 950)
    return p


@pytest.fixture
def page(qtbot):
    p = _page(INPUTS / "continuous.csv")
    yield p
    p.state.dirty = False
    p.close()
    p.state.cleanup()


def _done(p, slot, model, data=None):
    """Stand-in engine output of `model` (fitted on `data` identity, default the current data) delivered through the
    controller's real completion path for `slot`."""
    ds = p.ctl.dataset
    r = AnalysisResult(kind="sem", title="stand-in fit", engine=EngineInfo("R", "test stand-in"), script="",
                       inputs={"analysis": "sem"}, status=Status.OK)
    r.values["sem"] = {"schema": "sx-sem-result/1", "state": "fitted", "model": model.to_dict(),
                       "model_hash": model.model_hash(), "data_identity": data or data_identity(ds),
                       "options": model.options.to_dict(), "sample": {"analysis_n": len(ds.raw)},
                       "blocks": {"parameters": [{"lhs": "A", "op": "=~", "rhs": "a1", "est": 1.0}]}}
    p.ctl.fitting = True
    p.ctl._fit_done((r, {}), slot, model)
    return r


def _copy_csv(tmp_path, edit, name="continuous.csv"):
    df = pd.read_csv(INPUTS / name)
    df = edit(df)
    path = tmp_path / f"mut_{name}"
    df.to_csv(path, index=False)
    return path


# ---- G-1 ---------------------------------------------------------------------------------------------------------------

def test_R1_G1_fit_of_another_version_is_not_shown_as_current(page):
    c = page.ctl
    assert c.edit_syntax(SEM)
    a, m = c.slot, c.model
    cp = c.compare_copy()
    assert c.edit_syntax(SEM + "a2 ~~ b2\n")
    r = _done(page, a, m)                              # model 1's fit ends while the copy is selected
    assert c.slot is cp
    assert page.results.result is not r and page.current is not r
    assert not page.results.banner.text().startswith("Current")
    assert "not fitted yet" in page.status.text() and repr(a.name) in page.status.text()
    st = c.result_status(r)                            # shown under the copy it would be a previous result
    assert st.state == "stale" and a.name in st.reasons[0]
    c.select(a.id)                                     # under its own version it is current
    assert page.results.result is r and page.results.banner.text().startswith("Current result")


def test_R1_G1_version_switching_locked_while_a_fit_runs(page):
    c = page.ctl
    assert c.edit_syntax(SEM)
    c.fitting = True
    page._update_buttons()
    assert not page.btn["copy"].isEnabled() and not page.btn["new"].isEnabled()
    assert not page.slot_combo.isEnabled() and not page.btn["rename"].isEnabled()
    c.fitting = False
    page._update_buttons()
    assert page.btn["copy"].isEnabled() and page.slot_combo.isEnabled()


# ---- G-2 ---------------------------------------------------------------------------------------------------------------

def test_R1_G2_estimator_switch_never_changes_fiml_silently(qtbot):
    p = _page(INPUTS / "missing.csv")
    try:
        c, b = p.ctl, p.builder
        b.add_factor("A", ["a1", "a2", "a3"])
        b.set_options(estimator="ML", missing="fiml")
        b.request_apply()
        assert c.model.options.missing == "fiml"
        h = c.model.model_hash()
        b.estimator.setCurrentIndex(b.estimator.findData("WLSMV"))       # as a user would
        assert b.missing.currentData() == "fiml"                         # kept, not replaced by listwise
        assert b.offered_missing() == ["listwise"]
        assert "not available with WLSMV" in b.missing_note.text() and "analysis N may change" in b.missing_note.text()
        b.request_apply()
        e = c.last_refusal
        assert e is not None and e.rid == "sem.options.unsupported" and "fiml" in e.detail
        assert c.model.model_hash() == h and c.model.options.missing == "fiml"
        # the explicit choice is applied, and the preflight shows the changed N
        b.missing.setCurrentIndex(b.missing.findData("listwise"))
        assert b.missing_note.text() == ""
        b.request_apply()
        # v170/cfa successor edit: WLSMV now requires ordered indicators (continuous items are refused explicitly);
        # the refusal keeps the previous valid model unchanged
        e = c.last_refusal
        assert e is not None and e.rid == "sem.options.unsupported" and "needs ordered indicators" in e.detail
        assert c.model.model_hash() == h and c.model.options.missing == "fiml"
        p.close()
    finally:
        p.state.dirty = False
        p.state.cleanup()


def test_R1_G2_ordered_with_fiml_gives_the_foundation_reason(page):
    assert page.ctl.edit_syntax(CFA)
    m = page.ctl.model.with_options(estimator="WLSMV", missing="fiml", ordered=("a1",))
    assert not page.ctl.apply(m, "builder")
    assert page.ctl.last_refusal.rid == "sem.options.ordinal_fiml"


# ---- G-3 (foundation binding) -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("name, is_id", [
    ("patient_id", True), ("subject_id", True), ("ID_number", True), ("subjectID", True), ("record-id", True),
    ("PatientIdentifier", True), ("id", True),
    ("idea", False), ("valid", False), ("acid", False), ("ideal_score", False), ("video", False), ("a1", False),
])
def test_R1_G3_token_based_id_names(name, is_id):
    from types import SimpleNamespace

    from statexplore.analysis.sem.binding import _looks_like_id
    from statexplore.core.variables import Role

    assert _looks_like_id(SimpleNamespace(name=name, label="", role=Role.NONE)) is is_id


def test_R1_G3_id_label_and_names_refused_as_indicators(qtbot, tmp_path):
    path = _copy_csv(tmp_path, lambda df: df.assign(patient_id=np.arange(1001, 1001 + len(df)),
                                                    subjectID=np.arange(len(df))[::-1] * 7))
    p = _page(path)
    try:
        for n in ("patient_id", "subjectID"):
            assert not p.ctl.edit_syntax(f"A =~ a1 + a2 + a3 + {n}\n")
            assert p.ctl.last_refusal.rid == "sem.model.id_as_indicator"
        rows = {p.builder.vars.item(r, 0).text(): r for r in range(p.builder.vars.rowCount())}
        assert p.builder.vars.item(rows["patient_id"], 4).text().startswith("no: identifier")
        p.close()
    finally:
        p.state.dirty = False
        p.state.cleanup()


def test_R1_G3_sequential_integer_column_needs_explicit_confirmation(tmp_path):
    rng = np.random.default_rng(3)

    def edit(df):
        n = len(df)
        return df.assign(record=np.arange(1, n + 1),                     # 1..n: looks like a record number
                         likert=rng.integers(1, 6, n),                    # a legit 1..5 item (repeats)
                         spaced=np.arange(n) * 2)                         # distinct, not consecutive
    p = _page(_copy_csv(tmp_path, edit))
    try:
        c, b = p.ctl, p.builder
        from statexplore.core.variables import Measure

        c.dataset.set_variable_field("likert", "measure", Measure.CONTINUOUS)
        p.state.notify_metadata_changed()
        assert not c.edit_syntax("A =~ a1 + a2 + a3 + record\n")
        assert c.last_refusal.rid == "sem.model.sequential_id"
        assert c.edit_syntax("A =~ a1 + a2 + a3 + likert + spaced\n")    # negatives: accepted
        h = c.model.model_hash()
        assert "not_identifiers" not in c.model.canonical_json()        # earlier models keep their hash
        rows = {b.vars.item(r, 0).text(): r for r in range(b.vars.rowCount())}
        assert b.vars.item(rows["record"], 4).text().startswith("check:")
        assert b.vars.item(rows["likert"], 4).text() == "yes"
        b.load_model()
        b.add_factor("A", ["record"])
        b.request_apply()
        assert c.last_refusal.rid == "sem.model.sequential_id" and c.model.model_hash() == h
        b.confirm_not_identifiers(["record", "a1"])                       # explicit override (a1 is not sequential)
        assert b.draft.not_identifiers == ["record"]
        b.request_apply()
        assert c.model.options.not_identifiers == ("record",) and "record" in c.model.observed()
        assert parse(emit(c.model), c.model.options).model_hash() == c.model.model_hash()
        p.close()
    finally:
        p.state.dirty = False
        p.state.cleanup()


# ---- G-4 ---------------------------------------------------------------------------------------------------------------

def test_R1_G4_backtick_column_not_eligible_and_builder_refusal_typed(tmp_path):
    p = _page(_copy_csv(tmp_path, lambda df: df.assign(**{"x`y": df["a1"] * 0.5 + df["a2"]})))
    try:
        from statexplore.gui.sem.builder import ineligible_reason

        assert "backtick" in ineligible_reason(p.ctl.dataset, "x`y")
        assert "x`y" not in [n for n, _t in p.diagram._eligible()]
        b = p.builder
        b.draft.factors = [("A", ["a1", "a2", "x`y"])]                     # forced past the table (API route)
        b.request_apply()                                                  # no exception escapes the slot
        assert p.ctl.model is None and p.ctl.last_refusal.rid == "sem.syntax.bad_name"
        assert "sem.syntax.bad_name" in p.refusal.text()
        p.close()
    finally:
        p.state.dirty = False
        p.state.cleanup()


# ---- G-5 ---------------------------------------------------------------------------------------------------------------

def test_R1_G5_unapplied_builder_draft_kept_and_merged(page):
    c, b = page.ctl, page.builder
    assert c.edit_syntax("A =~ a1 + a2 + a3\n")
    b.add_factor("B", ["b1", "b2", "b3"])                                  # not applied
    page.syntax.editor.setPlainText(emit(c.model) + "a1 ~~ a2\n")
    assert page.syntax.apply()
    assert ("B", ["b1", "b2", "b3"]) in b.draft.factors                   # kept
    assert ("a1", "a2") in b.draft.covariances                            # and rebased onto the new model
    assert "Unapplied builder edits kept" in b.note.text()
    b.request_apply()                                                      # adds the edits, reverts nothing
    assert c.model.params == parse("A =~ a1 + a2 + a3\na1 ~~ a2\nB =~ b1 + b2 + b3\n").params
    assert b.note.text() == ""
    # removal in the draft is carried as a removal
    b.add_regression("B", "A")
    b.request_apply()
    b.draft.covariances.remove(("a1", "a2"))
    b._render()
    assert page.diagram.connect("~~", "b1", "b2")
    assert ("a1", "a2") not in b.draft.covariances and ("b1", "b2") in b.draft.covariances
    b.request_apply()
    keys = {p.key() for p in c.model.params}
    assert ("~~", "a1", "a2") not in keys and ("~~", "b1", "b2") in keys and ("~", "B", "A") in keys


def test_R1_G5_unapplied_syntax_kept_after_other_view_edit(page):
    c = page.ctl
    assert c.edit_syntax(SEM)
    typed = emit(c.model) + "a1 ~~ a3\n"
    page.syntax.editor.setPlainText(typed)                                 # typed, not applied
    assert page.diagram.connect("~~", "b1", "b3")
    assert page.syntax.editor.toPlainText() == typed
    assert "unapplied syntax is kept" in page.syntax.status.text()
    page.syntax.show_model()                                               # explicit revert
    assert page.syntax.editor.toPlainText() == emit(c.model)


def test_R1_G5_switching_version_discards_with_a_note(page):
    c, b = page.ctl, page.builder
    assert c.edit_syntax(SEM)
    first = c.slot
    c.compare_copy()
    b.add_factor("C", ["a1", "b1"])
    page.syntax.editor.setPlainText("typed\n")
    c.select(first.id)
    assert "discarded" in b.note.text() and "discarded" in page.syntax.status.text()
    assert all(f != "C" for f, _ in b.draft.factors)


# ---- G-6 ---------------------------------------------------------------------------------------------------------------

def test_R1_G6_data_change_during_fit_labelled_data_changed(page):
    c = page.ctl
    assert c.edit_syntax(SEM)
    before = data_identity(c.dataset)
    c.dataset.set_variable_field("b3", "display_name", "B three")         # changed while the fit "ran"
    page.state.notify_metadata_changed()
    r = _done(page, c.slot, c.model, data=before)
    assert c.slot.fitted is None and page.results.result is r
    assert page.results.banner.text().startswith("Previous results — data changed")
    assert "model changed" not in page.results.banner.text()
    # an unbound result of the same model and data says what it is, not "model changed"
    from statexplore.analysis.sem.state import SlotStatus
    from statexplore.gui.sem.results import status_text

    txt, _ = status_text(SlotStatus("stale", ("a previous result: not this model version's current fit",)))
    assert txt.startswith("Previous results (not this model version's current fit)")


# ---- G-7 ---------------------------------------------------------------------------------------------------------------

def test_R1_G7_diagram_keyboard_route(page, qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QGraphicsItem

    assert page.ctl.edit_syntax(SEM + "a1 ~~ b1\n")
    page.show()
    d = page.diagram
    node = d.nodes["a1"]
    assert node.flags() & QGraphicsItem.ItemIsFocusable
    d.view.setFocus()
    d.scene.setFocusItem(node)
    qtbot.keyClick(d.view.viewport(), Qt.Key_Space)
    assert node.isSelected()
    d.scene.clearSelection()
    d.select_edge(("~~", "a1", "b1"))
    qtbot.keyClick(d.view, Qt.Key_Delete)
    assert ("~~", "a1", "b1") not in {p.key() for p in page.ctl.model.params}
    assert d.buttons["zin"].accessibleName() == "Zoom in"


# ---- G-9 ---------------------------------------------------------------------------------------------------------------

def test_R1_G9_builder_buttons_fit_the_column(page):
    b = page.builder
    for w in (b.add_factor_btn, b.assign_btn, b.remove_btn, b.confirm_btn):
        assert len(w.text()) <= 28, w.text()          # (pixel widths are checked by test_a6_gui at 1093 x 614)
    assert page.left.widget(0).minimumWidth() >= 360


# ---- G-10 --------------------------------------------------------------------------------------------------------------

def test_R1_G10_reports_page_marks_sem_results_and_copy_meta_is_own(page):
    from statexplore.gui.pages.reports import ReportsPage

    c = page.ctl
    assert c.edit_syntax(SEM)
    _done(page, c.slot, c.model)
    rp = ReportsPage(page.state)
    try:
        assert rp.results.item(0).text().endswith("— current SEM fit")
        assert c.edit_syntax(SEM + "a1 ~~ b1\n")
        rp._reload()
        assert "PREVIOUS result" in rp.results.item(0).text()
    finally:
        rp.close()
    cp = c.compare_copy()
    orig = next(s for s in c.slots() if s is not cp)
    assert cp.model.meta == orig.model.meta and cp.model.meta is not orig.model.meta


def test_R1_G6_fit_whose_data_changed_while_running_is_never_bound(page):
    """Probe g2 race 2: the worker may read the data before or after a change made during the fit; whichever it read,
    a fit whose data changed after the request is never bound as the current fit."""
    c = page.ctl
    assert c.edit_syntax(SEM)
    requested = data_identity(c.dataset)
    c.dataset.set_variable_field("b3", "display_name", "B three")
    page.state.notify_metadata_changed()
    m = c.model
    r = AnalysisResult(kind="sem", title="read after the change", engine=EngineInfo("R", "x"), script="",
                       inputs={}, status=Status.OK)
    r.values["sem"] = {"state": "fitted", "model": m.to_dict(), "model_hash": m.model_hash(),
                       "data_identity": data_identity(c.dataset)}      # consistent with the CURRENT data
    c.fitting = True
    c._fit_done((r, {}), c.slot, m, requested)
    assert c.slot.fitted is None and c.status().state == "unfitted"
    assert page.results.banner.text().startswith("Previous results — data changed")
    assert "while the fit ran" in page.results.banner.text()
