"""Beta.2 workstream ISO: BETA1-AUD-06 - stale model-editor outcome coding (event / reference category) across a
dataset / project replacement, and the O-3 model dialogs (Model Comparison "New model" / "Edit a copy", Validation
"New model") accepted after a switch.

The switch is a real background import (real ``run_io`` thread, barrier-released) or a real ``open_project``; the
Teaching Studio and Model Comparison pages are the real pages of a real MainWindow. R-backed checks verify the FITTED
event, the coefficient sign and value against an independent numpy maximum-likelihood oracle, the generated R code and
- for the reference-category route - the class order produced by the generated coding function and the baseline-category
coefficients against closed-form log odds ratios. Synthetic data only."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from b2_iso_util import (  # noqa: E402
    ImportGate, Recorder, Script, close_window, dialog_open, frame, make_window, track_imports, wait_until, write_data,
)
from statexplore.analysis.models import ModelSpec  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402

TERMS = [("x",), ("g",), ("x", "g")]


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    w, st = make_window(monkeypatch, tmp_path)
    gate = ImportGate(monkeypatch)
    infos: list = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: infos.append(a[2])))
    yield w, st, gate, infos
    for p in list(gate.started):
        gate.release(p)
    close_window(w)


def _b_frame(variant: str) -> pd.DataFrame:
    df = frame(shift=100.0, seed=99, n=80)
    if variant == "different_categories":
        df["resp"] = df["resp"].map({"No": "lo", "Yes": "hi"})       # same outcome name, other categories
    return df


def _switch_by_import(w, st, gate, f):
    seen = track_imports(w)
    st.dirty = False
    w.import_path(str(f))
    gate.release(f)
    wait_until(lambda: len(seen) == 1)
    QApplication.processEvents()


def _editor_choose(ed, outcome: str, preds=("x", "g"), inter=True) -> None:
    ed.outcome.setCurrentIndex(ed.outcome.findData(outcome))
    for i in range(ed.vars.count()):
        it = ed.vars.item(i)
        if it.data(Qt.UserRole) in preds:
            it.setCheckState(Qt.Checked)
    if inter:
        for i in range(ed.inters.count()):
            ed.inters.item(i).setCheckState(Qt.Checked)


def _logit_oracle(df: pd.DataFrame, event) -> np.ndarray:
    """Independent ML fit (Newton-Raphson) of event ~ x + g + x:g with g reference 'a' (R treatment coding)."""
    y = (df["resp"] == event).astype(float).to_numpy()
    gb = (df["g"] == "b").astype(float).to_numpy()
    x = df["x"].to_numpy(float)
    X = np.column_stack([np.ones_like(x), x, gb, x * gb])
    b = np.zeros(4)
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ b))
        step = np.linalg.solve(X.T @ (X * (p * (1 - p))[:, None]), X.T @ (y - p))
        b += step
        if np.max(np.abs(step)) < 1e-12:
            break
    return b


def _draw(page, rec, r_session):
    page.draw_btn.click()
    assert len(rec.jobs) == 1, "Draw submitted no request"
    fn, done, _err = rec.jobs.pop()
    out = fn(r_session)
    done(out)
    return out[0]


def _interaction(res) -> float:
    t = next(t for t in res.tables if t.name == "Interaction coefficient(s)")
    assert len(t.rows) == 1
    return float(t.rows[0][t.columns.index("estimate")])


def _a_with_explicit_event(w, st, tmp_path, event="No"):
    a_file = write_data(tmp_path, "A", frame(n=80))
    a = Project(import_file(a_file))
    st.set_project(a)
    page = w.pages["Teaching Studio"]
    page.show_model(ModelSpec("resp", list(TERMS), "binomial", event=event, label="A model"))
    assert page.editor.model().event == event
    return a, a_file, page


@pytest.mark.parametrize("variant", ["same_categories", "different_categories"])
def test_beta1_aud_06_invalid_editor_before_switch_does_not_carry_event_into_new_project(win, tmp_path, variant):
    """Audit scenario: explicit event 'No' in A, outcome set to '- choose -' (no valid model), switch to B (same outcome
    name), choose the outcome again: the model uses B's DEFAULT event (no carried coding)."""
    w, st, gate, infos = win
    a, _f, page = _a_with_explicit_event(w, st, tmp_path)
    page.editor.outcome.setCurrentIndex(0)                       # invalid editor model before the switch
    with pytest.raises(ValueError):
        page.editor.model()
    _switch_by_import(w, st, gate, write_data(tmp_path, "B", _b_frame(variant)))
    assert st.project is not a
    _editor_choose(page.editor, "resp")
    m = page.editor.model()
    assert m.event is None and m.reference is None, f"stale coding carried into B: {m.event!r}"
    assert m.source == "manual" and m.selected_from is None and m.sample_vars == []


@pytest.mark.r
@pytest.mark.parametrize("variant", ["same_categories", "different_categories"])
def test_beta1_aud_06_fitted_event_sign_and_code_after_switch(win, tmp_path, r_session, variant):
    """The Teaching Studio fit in B models B's default event (second category): the generated code, the recorded model
    and the interaction coefficient (sign and value) agree with an independent ML fit for that event."""
    w, st, gate, infos = win
    rec = Recorder(st)
    a, _f, page = _a_with_explicit_event(w, st, tmp_path)
    page.editor.outcome.setCurrentIndex(0)
    b_df = _b_frame(variant)
    _switch_by_import(w, st, gate, write_data(tmp_path, "B", b_df))
    _editor_choose(page.editor, "resp")
    res = _draw(page, rec, r_session)
    assert res.status.value in ("ok", "warning"), res.messages
    assert res.inputs["model"]["event"] is None
    assert "sx_lv[2]" in res.script and '== "No"' not in res.script
    second = sorted(b_df["resp"].unique())[1]                    # R: sort(unique()) / factor levels -> 2nd = event
    oracle = _logit_oracle(b_df, second)
    assert abs(_interaction(res) - oracle[3]) < 1e-5
    assert res in st.project.results and a.results == []


@pytest.mark.r
def test_beta1_aud_06_explicit_valid_coding_is_preserved_in_the_same_project(win, tmp_path, r_session):
    """Positive control: explicit event 'No' in A is used for the fit (coefficient = minus the 'Yes' fit), also after a
    same-project data / metadata change and after the editor was temporarily invalid; it is never replaced."""
    w, st, gate, infos = win
    rec = Recorder(st)
    a, _f, page = _a_with_explicit_event(w, st, tmp_path)
    a_df = frame(n=80)
    # no value of an earlier draw may survive in the persistent R session (beta.1 labelled the axis with a leftover
    # sx_lv and failed without one: "object 'sx_lv' not found")
    r_session.worker.run("if (exists('sx_lv', envir = globalenv())) "
                         "rm('sx_lv', envir = globalenv()); sx_result <- TRUE")
    res = _draw(page, rec, r_session)
    assert res.status.value in ("ok", "warning"), res.messages
    assert res.inputs["model"]["event"] == "No" and '== "No"' in res.script
    assert "sx_lv" not in res.script and '" = ", "No", ")"' in res.script     # the y label names the modelled event
    yes = _logit_oracle(a_df, "Yes")
    no = _logit_oracle(a_df, "No")
    assert abs(_interaction(res) - no[3]) < 1e-5 and abs(no[3] + yes[3]) < 1e-8
    page.editor.outcome.setCurrentIndex(0)                       # invalid, then a same-project metadata change
    st.project.dataset.var("x").label = "x relabelled"
    st.notify_metadata_changed()
    _editor_choose(page.editor, "resp")
    assert page.editor.model().event == "No"
    res2 = _draw(page, rec, r_session)
    assert res2.inputs["model"]["event"] == "No" and abs(_interaction(res2) - no[3]) < 1e-5


@pytest.mark.r
def test_beta1_aud_06_return_to_a_and_persisted_historical_fit(win, tmp_path, r_session):
    """A -> B -> A (A's file imported again: same values, new identity): the editor starts from the default coding; the
    historical fit recorded in A (event 'No') stays unchanged in the saved project; loading A's saved model restores its
    explicit coding."""
    w, st, gate, infos = win
    rec = Recorder(st)
    a, a_file, page = _a_with_explicit_event(w, st, tmp_path)
    st.add_model(ModelSpec("resp", list(TERMS), "binomial", event="No", label="saved A model"))
    hist = _draw(page, rec, r_session)
    assert w._save_to(tmp_path / "A.sxp")
    page.editor.outcome.setCurrentIndex(0)
    _switch_by_import(w, st, gate, write_data(tmp_path, "B", _b_frame("same_categories")))
    gate2 = gate
    _switch_by_import(w, st, gate2, a_file)
    _editor_choose(page.editor, "resp")
    assert page.editor.model().event is None
    again = Project.open(tmp_path / "A.sxp")
    old = next(r for r in again.results if r.id == hist.id)
    assert old.inputs["model"]["event"] == "No" and old.script == hist.script
    assert next(m for m in again.models if m.label == "saved A model").event == "No"
    w.open_project(str(tmp_path / "A.sxp"))
    page.show_model(next(m for m in st.project.models if m.label == "saved A model"))
    assert page.editor.model().event == "No"


def test_beta1_aud_06_reference_coding_is_cleared_and_never_offered_by_the_editor(win, tmp_path):
    """Reference-category route of the editor: a multinomial model shown in the editor keeps its reference only for
    that dataset; the editor does not offer multinomial outcomes (no ModelEditor expansion) so no model can carry it."""
    w, st, gate, infos = win
    df = frame(n=80)
    df["cls"] = np.array(["k1", "k2", "k3"] * 30)[:80]
    a = Project(import_file(write_data(tmp_path, "A", df)))
    st.set_project(a)
    ed = w.pages["Teaching Studio"].editor
    assert ed.outcome.findData("cls") < 0
    ed.set_model(ModelSpec("cls", [("x",)], "multinomial", reference="k2"))
    assert ed._coding == ("cls", None, "k2")
    with pytest.raises(ValueError):
        ed.model()
    _switch_by_import(w, st, gate, write_data(tmp_path, "B", df))
    assert ed._coding is None


@pytest.mark.r
def test_beta1_aud_06_model_comparison_reference_route_class_order_and_sign(tmp_path, r_session):
    """Model Comparison with an explicit multinomial reference category (a supported comparison-set route): the
    generated coding function puts the chosen reference first, and the baseline-category coefficients fitted on that
    coding equal the closed-form log odds ratios of the saturated one-factor model (sign / orientation)."""
    from statexplore.analysis import comparison

    rng = np.random.default_rng(5)
    n = 120
    g = np.where(np.arange(n) % 2 == 0, "a", "b")
    cls = rng.choice(["k1", "k2", "k3"], size=n, p=[0.3, 0.3, 0.4])
    df = pd.DataFrame({"g": g, "cls": cls, "x": rng.normal(size=n).round(4)})
    ds = import_file(write_data(tmp_path, "M", df))
    m1 = ModelSpec("cls", [("g",)], "multinomial", reference="k2", label="g")
    m2 = ModelSpec("cls", [("g",), ("x",)], "multinomial", reference="k2", label="g+x")
    res, _art = comparison.compare(r_session, ds, [m1, m2], common_sample=True)
    assert res.status.value in ("ok", "warning"), res.messages
    code = res.script
    assert 'ref = "k2"' in code
    start = code.index("sx_code_y <- function(d) {")
    fun = code[start:code.index("\n}", start) + 2]
    y = next(line for line in fun.splitlines() if "relevel" in line).split("d$")[1].split(" ")[0]
    r_df = "data.frame(" + f"{y} = c({', '.join(repr(v) for v in df['cls'])}), g = c({', '.join(repr(v) for v in df['g'])}))"
    script = (f"{fun}\nsx_d <- sx_code_y({r_df})\nsx_lv <- levels(sx_d${y})\n"
              f"sx_f <- nnet::multinom(stats::as.formula(paste('{y}', '~ g')), data = sx_d, trace = FALSE)\n"
              "sx_result <- list(levels = sx_lv, coef = as.vector(t(stats::coef(sx_f))), rows = rownames(stats::coef(sx_f)))")
    out = r_session.worker.run(script, packages=["nnet"]).result
    assert out["levels"][0] == "k2" and list(out["rows"]) == ["k1", "k3"]
    tab = pd.crosstab(df["cls"], df["g"])
    for i, k in enumerate(["k1", "k3"]):
        icpt = np.log(tab.loc[k, "a"] / tab.loc["k2", "a"])
        lor = np.log(tab.loc[k, "b"] * tab.loc["k2", "a"] / (tab.loc[k, "a"] * tab.loc["k2", "b"]))
        assert abs(out["coef"][2 * i] - icpt) < 1e-4 and abs(out["coef"][2 * i + 1] - lor) < 1e-4


# ---- O-3: model dialogs accepted after a switch ---------------------------------------------------------------------

@pytest.mark.parametrize("route", ["comparison_new", "comparison_edit_copy", "validation_new"])
def test_o3_model_dialog_accepted_after_switch_adds_nothing(win, tmp_path, route):
    w, st, gate, infos = win
    a_file = write_data(tmp_path, "A", frame(n=80))
    a = Project(import_file(a_file))
    st.set_project(a)
    base = ModelSpec("resp", [("x",)], "binomial", event="No", label="A model")
    st.add_model(base)
    assert w._save_to(tmp_path / "A.sxp")
    b_file = write_data(tmp_path, "B", _b_frame("same_categories"))
    seen = track_imports(w)
    w.import_path(str(b_file))
    gate.wait_started(b_file)
    from statexplore.gui.model_editor import ModelDialog

    def fill_and_ok():
        dlg = QApplication.activeModalWidget()
        if route != "comparison_edit_copy":
            _editor_choose(dlg.editor, "y", preds=("x",), inter=False)
        dlg._ok()
    s = Script([(dialog_open(ModelDialog), lambda: gate.release(b_file), "release the import inside the model dialog"),
                (lambda: len(seen) == 1 and st.project is not a, fill_and_ok, "OK after the switch")]).start()
    if route == "comparison_new":
        w.pages["Model Comparison"]._new()
    elif route == "comparison_edit_copy":
        cmp = w.pages["Model Comparison"]
        cmp._refresh() if hasattr(cmp, "_refresh") else None
        cmp.list.setCurrentRow(0)
        cmp._edit_copy()
    else:
        w.pages["Validation & Uncertainty"]._new_model()
    s.check()
    assert st.project is not a and st.project.models == [], "a model built on A's data was added to B"
    assert a.models == [base]
    assert infos and "was not added" in infos[-1]


def test_o3_model_dialog_positive_control_same_project(win, tmp_path):
    w, st, gate, infos = win
    a = Project(import_file(write_data(tmp_path, "A", frame(n=80))))
    st.set_project(a)
    from statexplore.gui.model_editor import ModelDialog

    def fill_and_ok():
        dlg = QApplication.activeModalWidget()
        _editor_choose(dlg.editor, "y", preds=("x",), inter=False)
        dlg._ok()
    s = Script([(dialog_open(ModelDialog), fill_and_ok, "OK")]).start()
    w.pages["Model Comparison"]._new()
    s.check()
    assert len(a.models) == 1 and a.models[0].outcome == "y"


def test_beta1_aud_06_same_project_coding_of_a_missing_category_is_not_kept(win, tmp_path):
    """Same project, the coded event category no longer exists after a data / metadata change: the reloaded model does
    not keep it (the editor says so); a still-existing category is kept (positive control above)."""
    w, st, gate, infos = win
    a = Project(import_file(write_data(tmp_path, "A", frame(n=80))))
    st.set_project(a)
    page = w.pages["Teaching Studio"]
    page.show_model(ModelSpec("resp", list(TERMS), "binomial", event="Maybe", label="stale"))
    assert page.editor.model().event == "Maybe"          # set explicitly (a category that is not in the data)
    st.project.dataset.var("x").label = "x relabelled"
    st.notify_metadata_changed()
    m = page.editor.model()
    assert m.event is None and m.outcome == "resp" and len(m.terms) == 3
    assert "no longer exists" in page.editor.msg.text()
