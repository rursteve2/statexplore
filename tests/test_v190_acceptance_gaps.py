"""v1.9.0: checks of the acceptance list that no other test file covers: SX19-S15, C15, D16, I09 and I10."""
from __future__ import annotations

import pandas as pd
import pytest

from statexplore.analysis.builders import BY_KEY
from statexplore.core import registry as R
from statexplore.teaching_library.datasets import to_dataset
from tests import test_v190_accuracy as A
from tests import test_v190_counts as N
from tests import test_v190_survival_integration as S

NEW = sorted(k for k in BY_KEY if k.startswith(("surv_", "cnt_", "dx_")))


@pytest.mark.r
def test_S15_censor_marks_and_counts_equal_the_source(r_session, tmp_path):
    from statexplore.core.typed_result import typed_record
    from statexplore.viz.survival_viz import payloads

    ds = to_dataset(S.DS, tmp_path)
    r = S.result(r_session, ds, "km")
    raw = ds.analysis_frame()
    v, o = S.BASE, S.CODES
    t, st = raw[v["time"][0]], raw[v["status"][0]].astype(str)
    event = st == str(o["event"])
    curve = next(t for t in r.tables if t.name == "Survival curve")
    c = pd.DataFrame(curve.rows, columns=curve.columns)
    assert c.events.sum() == event.sum() and c.censored.sum() == (~event).sum()
    marks = next(x for p in payloads(r, typed_record(r, origin="at_fit"), "stored") for x in p.layers if x.id == "censored")
    assert set(map(float, marks.rows["x"])) == {float(x) for x in c.time[c.censored > 0]} == {float(x) for x in t[~event]}


@pytest.mark.r
def test_C15_models_are_compared_on_the_same_rows_and_quasi_poisson_has_no_aic(r_session, tmp_path):
    r, _ = N.run(r_session, N.load(tmp_path, "nurses"), "cnt_zi", "nb2", ["group"], ["group"])
    t = next(t for t in r.tables if t.name == "Models compared")
    c = pd.DataFrame(t.rows, columns=t.columns)
    assert not c.iloc[:, 0].astype(str).str.contains("quasi", case=False).any() and c.AIC.notna().all()
    text = " ".join(map(str, t.notes)) if isinstance(t.notes, list) else str(t.notes)
    assert "Same rows" in text and "no AIC" in text and "does not choose" in text


@pytest.mark.r
def test_D16_predictive_values_name_the_sample(r_session, tmp_path):
    r = A.run(r_session, A.load(tmp_path, "roc200"), "dx_table", score="scoreA", cutoff="6")
    t = next(t for t in r.tables if t.name == "Accuracy")
    assert sum("(this sample)" in str(x[0]) for x in t.rows) == 2
    text = " ".join(map(str, t.notes)) if isinstance(t.notes, list) else str(t.notes)
    assert "selected on purpose" in text and "do not hold elsewhere" in text


@pytest.mark.parametrize("key", NEW)
def test_I09_imputed_data_are_refused_and_no_weight_is_taken(key):
    cid, why = R.mi_pool_refusal(key)
    assert cid and why
    assert not [s.key for s in BY_KEY[key].slots if "weight" in s.key]


def test_I09_assistant_says_it_with_every_answer():
    from statexplore.analysis import assistant_v190 as V

    for answers in ({}, {"topic": "time", "goal": "describe", "rows": "repeated"}, {"topic": "counts", "count_rows": "repeated"}):
        assert any("survey weights" in c and "imputed" in c for c in V.recommend(answers).caveats)


@pytest.mark.r
def test_I10_stop_then_run_again(qtbot, tmp_path):
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    qtbot.addWidget(w)
    try:
        w.state.set_project(Project(to_dataset("ds.agitation_screening", tmp_path)))
        ab = w.pages["Analysis Builder"]
        assert ab.select_analysis("dx_roc")
        for slot, name in (("reference", "rating"), ("score", "short_score"), ("score2", "long_score"), ("id", "person")):
            c = ab.slot_widgets[slot].combo
            c.setCurrentIndex(c.findData(name))
        for k, v in (("case", "Agitated"), ("noncase", "Not agitated")):
            c = ab.option_widgets[k]
            c.setCurrentIndex(c.findData(v))
        ab._run()
        assert ab._pending is not None
        ab._cancel()
        qtbot.waitUntil(lambda: ab._pending is None and w.state._busy == 0, timeout=60000)
        assert ab.current is None and w.state.project.results == []                    # nothing recorded, nothing shown
        ab._run()
        qtbot.waitUntil(lambda: ab.current is not None, timeout=60000)
        assert len(w.state.project.results) == 1 and ab.current[0].status.value in ("ok", "warning")
    finally:
        w.state.dirty = False
        w.close()
