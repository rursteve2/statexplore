"""Pre-beta corrections after v1.4.0-alpha.7, workstream TEACH (Teaching Studio).

EXT-A7-03 (P1): Teaching Studio output (graph, report, code, artifacts, actions) is bound to the project / data state and
             request generation it was computed for; a project switch / new / open / replacement or data change clears
             it before it can be seen or used, and older completions are dropped.
EXT-A7-01 (P2): Teaching Studio inputs are validated before any R code or worker (controlled TeachingInputError).
EXT-A7-02 (P2): the Teaching Example Finder lists only POSITIVE problems (structured assessment statuses, else a
             clause-level message classification); neutral / negated / missing / unknown messages are not problems.

Synthetic data only; every file is written under tmp_path.
"""
from __future__ import annotations

import hashlib
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import teaching  # noqa: E402
from statexplore.analysis.models import ModelSpec  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402

N = 90
INTER = ModelSpec("y", [("x1", "x2")], "gaussian")
FULL = ModelSpec("y", [("x1", "x2"), ("c",), ("h",)], "gaussian")


# ---------------------------------------------------------------- fixtures / helpers

def _frame(shift: float = 0.0) -> pd.DataFrame:
    rng = np.random.default_rng(7314)
    df = pd.DataFrame({"x1": rng.normal(size=N).round(6), "x2": rng.normal(1, 2, N).round(6),
                       "c": rng.normal(size=N).round(6), "h": rng.choice(["p", "q", "r"], N)})
    df["y"] = (10 + 0.5 * df.x1 + 0.3 * df.x2 - 0.02 * df.x1 * df.x2 + 0.4 * df.c
               + np.where(df.h == "q", 0.8, 0.0) + rng.normal(size=N)).round(6)
    df["y"] = df["y"] + shift
    return df


def _write(tmp_path, name: str, df: pd.DataFrame):
    p = tmp_path / name
    p.write_bytes(df.to_csv(index=False, float_format="%.6f", lineterminator="\n").encode())
    return p


@pytest.fixture
def projects(tmp_path):
    """Project A and project B: same schema, B's outcome is A's outcome + 100 exactly (in the written decimals)."""
    pa = _write(tmp_path, "Synthetic_A.csv", _frame())
    pb = _write(tmp_path, "Synthetic_B.csv", _frame(100.0))
    return Project(import_file(pa)), Project(import_file(pb)), pa, pb


def _raw_hash(project: Project) -> str:
    return hashlib.sha256(pd.util.hash_pandas_object(project.dataset.analysis_frame(list(project.dataset.variables)),
                                                     index=True).values.tobytes()).hexdigest()


@pytest.fixture
def studio(qtbot, r_worker, r_session, monkeypatch):
    """A real AppState (real signals) using the session's R worker, and the real TeachingPage."""
    from statexplore.gui.pages import teaching as page_mod
    from statexplore.gui.state import AppState

    state = AppState()
    state._worker, state._session = r_worker, r_session      # share the test worker (never stopped here)
    page = page_mod.TeachingPage(state)
    qtbot.addWidget(page)
    rec = {"msgs": [], "code": [], "runs": 0, "saves": []}
    monkeypatch.setattr(page_mod.QMessageBox, "information", staticmethod(lambda *a, **k: rec["msgs"].append(a[2])))

    class _Code:
        def __init__(self, result, parent=None, dataset=None, **k):
            rec["code"].append((result, dataset))

        def exec(self):
            return 0

    monkeypatch.setattr(page_mod, "CodeDialog", _Code)
    orig = state.run_r

    def counting(*a, **k):
        rec["runs"] += 1
        return orig(*a, **k)

    monkeypatch.setattr(state, "run_r", counting)
    yield state, page, rec
    state.wait_idle(120000)
    qtbot.waitUntil(lambda: state._busy == 0, timeout=120000)


def _click_draw(qtbot, page):
    from PySide6.QtCore import Qt

    qtbot.waitUntil(page.draw_btn.isEnabled, timeout=60000)
    qtbot.mouseClick(page.draw_btn, Qt.LeftButton)


def _draw(qtbot, state, page):
    _click_draw(qtbot, page)
    qtbot.waitUntil(lambda: page.current is not None or "color:#c62828" in page.output.toHtml(), timeout=120000)
    qtbot.waitUntil(lambda: state._busy == 0, timeout=120000)
    assert page.current is not None, page.output.toPlainText()
    return page.current


def _tab(res, name) -> pd.DataFrame:
    t = next(t for t in res.tables if t.name.startswith(name))
    return pd.DataFrame(t.rows, columns=t.columns)


def _assert_cleared(page, rec, tmp_path, label: str, old=None):
    """No old graph / report / code / artifact is visible or usable, whatever the button state."""
    from PySide6.QtWidgets import QFileDialog

    assert page.current is None and getattr(page, "_current_ctx", None) is None
    assert not page.code_btn.isEnabled() and not page.save_btn.isEnabled()
    text = page.output.toPlainText()
    assert "Interpretation" not in text and "Interaction test" not in text and "Plotted predictions" not in text
    assert "<img" not in page.output.toHtml()
    n_code = len(rec["code"])
    page.code_btn.click()                       # a disabled button does nothing
    getattr(page, "_view_code", lambda: None)()  # the action itself is guarded too
    assert len(rec["code"]) == n_code
    target = tmp_path / f"stale_{label}.png"
    orig = QFileDialog.getSaveFileName
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(target), "*.png"))
    try:
        page._save_graph()
    finally:
        QFileDialog.getSaveFileName = orig
    assert not target.exists()
    if old is not None:
        # an old (result, artifacts) pair put back by mistake is still refused by the guard
        page.current, page._current_ctx = old
        getattr(page, "_view_code", page.code_btn.click)()
        assert len(rec["code"]) == n_code and page.current is None


# ================================================================ EXT-A7-03

@pytest.mark.r
def test_ext_a7_03_switch_a_to_b_clears_output_guards_actions_and_b_draw_is_b(studio, projects, qtbot, tmp_path,
                                                                             monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    state, page, rec = studio
    A, B, pa, pb = projects
    ha, hb = _raw_hash(A), _raw_hash(B)
    state.set_project(A)
    state.show_in_teaching.emit(INTER)                       # real signal (Comparison / Discovery route)
    assert page.x.currentData() == "x1" and page.group.currentData() == "x2"
    res_a, art_a = _draw(qtbot, state, page)
    assert [r.id for r in A.results] == [res_a.id] and res_a.n_used == N
    assert '"Synthetic_A.csv"' in res_a.script
    # valid same-project actions work: View Code and Save graph give A's own result / bytes
    assert page.code_btn.isEnabled() and page.save_btn.isEnabled()
    page.code_btn.click()
    assert rec["code"][-1][0] is res_a and rec["code"][-1][1] is A.dataset
    out_a = tmp_path / "a.png"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(out_a), "*.png")))
    page.save_btn.click()
    key = res_a.plots[0]
    assert out_a.read_bytes() == art_a[key] and out_a.read_bytes()[:4] == b"\x89PNG"
    sha_a = hashlib.sha256(art_a[key]).hexdigest()
    old = (page.current, getattr(page, "_current_ctx", None))
    runs = rec["runs"]

    state.set_project(B)                                     # real project_changed
    assert "different project" in page.output.toPlainText()
    _assert_cleared(page, rec, tmp_path, "a_to_b", old)
    assert rec["runs"] == runs and B.results == [] and state._busy == 0      # no hidden fit
    assert page.editor.model().outcome == "y"                # settings carried over, nothing drawn

    res_b, art_b = _draw(qtbot, state, page)                 # explicit Draw in B
    assert [r.id for r in B.results] == [res_b.id] and [r.id for r in A.results] == [res_a.id]
    assert '"Synthetic_B.csv"' in res_b.script and '"Synthetic_A.csv"' not in res_b.script
    page.code_btn.click()
    assert rec["code"][-1][0] is res_b and rec["code"][-1][1] is B.dataset
    assert hashlib.sha256(art_b[res_b.plots[0]]).hexdigest() != sha_a
    # exact dataset and numbers: mean(y) shifted by exactly 100; same slopes / interaction, predictions + 100
    ya, yb = A.dataset.analysis_frame(["y"])["y"], B.dataset.analysis_frame(["y"])["y"]
    assert yb.mean() - ya.mean() == pytest.approx(100.0, abs=1e-9)
    ia, ib = _tab(res_a, "Interaction coefficient(s)"), _tab(res_b, "Interaction coefficient(s)")
    assert ib["estimate"].iloc[0] == pytest.approx(ia["estimate"].iloc[0], abs=1e-9)
    pa_, pb_ = _tab(res_a, "Plotted predictions"), _tab(res_b, "Plotted predictions")
    np.testing.assert_allclose(pb_["predicted"] - pa_["predicted"], 100.0, atol=1e-8)
    # independent OLS on B's file: intercept = A's + 100, and the plotted predictions are B's model
    fb = pd.read_csv(pb)
    X = np.column_stack([np.ones(N), fb.x1, fb.x2, fb.x1 * fb.x2])
    beta_b = np.linalg.lstsq(X, fb.y, rcond=None)[0]
    fa = pd.read_csv(pa)
    beta_a = np.linalg.lstsq(X, fa.y, rcond=None)[0]
    assert beta_b[0] - beta_a[0] == pytest.approx(100.0, abs=1e-8)
    np.testing.assert_allclose(beta_b[1:], beta_a[1:], atol=1e-8)
    grid = np.column_stack([np.ones(len(pb_)), pb_.x1, pb_.x2, pb_.x1 * pb_.x2])
    np.testing.assert_allclose(pb_["predicted"], grid @ beta_b, rtol=1e-9)
    assert _raw_hash(A) == ha and _raw_hash(B) == hb          # no data mutation


@pytest.mark.r
def test_ext_a7_03_b_to_a_replacement_empty_and_same_name_identity(studio, projects, qtbot, tmp_path):
    state, page, rec = studio
    A, B, pa, _pb = projects
    state.set_project(B)
    state.show_in_teaching.emit(INTER)
    _draw(qtbot, state, page)
    old = (page.current, getattr(page, "_current_ctx", None))
    state.set_project(A)                                     # B -> A
    _assert_cleared(page, rec, tmp_path, "b_to_a", old)
    assert A.results == []

    _draw(qtbot, state, page)
    old = (page.current, getattr(page, "_current_ctx", None))
    state.set_project(A)                                     # replacement: the same object set again
    _assert_cleared(page, rec, tmp_path, "replace", old)
    assert len(A.results) == 1                               # the saved result is not deleted

    _draw(qtbot, state, page)
    old = (page.current, getattr(page, "_current_ctx", None))
    same_name = Project(import_file(pa))                     # same name and data, different identity
    state.set_project(same_name)
    _assert_cleared(page, rec, tmp_path, "same_name", old)
    assert same_name.results == []

    _draw(qtbot, state, page)
    old = (page.current, getattr(page, "_current_ctx", None))
    runs = rec["runs"]
    state.set_project(None)                                  # empty project
    _assert_cleared(page, rec, tmp_path, "empty", old)
    page.draw_btn.click()
    page._add_to_set()
    assert rec["runs"] == runs and page.current is None


@pytest.mark.r
def test_ext_a7_03_metadata_and_view_changes_invalidate_output(studio, projects, qtbot, tmp_path):
    from statexplore.core.derive import FilterSpec

    state, page, rec = studio
    A = projects[0]
    state.set_project(A)
    state.show_in_teaching.emit(INTER)
    _draw(qtbot, state, page)
    old = (page.current, getattr(page, "_current_ctx", None))
    A.dataset.set_variable_field("x1", "display_name", "Renamed x1")
    state.notify_metadata_changed()                          # real metadata_changed
    assert "data or variable settings changed" in page.output.toPlainText()
    _assert_cleared(page, rec, tmp_path, "meta", old)
    assert len(A.results) == 1

    _draw(qtbot, state, page)
    old = (page.current, getattr(page, "_current_ctx", None))
    A.dataset.add_filter(FilterSpec("c", ">", -1.0))         # changed analysis view
    state.notify_metadata_changed()
    _assert_cleared(page, rec, tmp_path, "view", old)
    res, _ = _draw(qtbot, state, page)                       # explicit draw on the new view
    assert res.n_used == int((A.dataset.analysis_frame(["c"])["c"] > -1.0).sum()) < N


@pytest.mark.r
def test_ext_a7_03_delayed_previous_generation_completions_are_dropped(studio, projects, qtbot, tmp_path, monkeypatch,
                                                                     r_session):
    state, page, rec = studio
    A, B, _pa, _pb = projects
    # (1) real asynchronous run: switch while the A request is still running
    state.set_project(A)
    state.show_in_teaching.emit(INTER)
    _click_draw(qtbot, page)
    assert state._busy                                       # the R request is in flight
    state.set_project(B)
    state.wait_idle(120000)
    qtbot.waitUntil(lambda: state._busy == 0, timeout=120000)
    qtbot.wait(50)
    _assert_cleared(page, rec, tmp_path, "async")
    assert A.results == [] and B.results == []               # recorded nowhere (A is closed; never into B)

    # (2) a held completion: the A callback is delivered after the switch
    held = []
    monkeypatch.setattr(state, "run_r", lambda fn, done, err: held.append((fn, done, err)))
    state.set_project(A)
    page._draw()
    fn, done, err = held.pop()
    out = fn(r_session)                                      # the real A computation
    state.set_project(B)
    done(out)
    err("late failure of the A request")
    _assert_cleared(page, rec, tmp_path, "held")
    assert "late failure" not in page.output.toPlainText() and A.results == [] and B.results == []

    # (3) same project, superseded request: only the latest generation is shown
    page._draw()
    first = held.pop()
    page._draw()
    second = held.pop()
    out1 = first[0](r_session)
    first[1](out1)
    assert page.current is None and B.results == []
    out2 = second[0](r_session)
    second[1](out2)
    assert page.current is not None and page.current[0] is out2[0] and [r.id for r in B.results] == [out2[0].id]
    assert '"Synthetic_B.csv"' in out2[0].script


@pytest.mark.r
def test_ext_a7_03_save_reopen_keeps_saved_teaching_result_without_retrieval(studio, projects, qtbot, tmp_path):
    state, page, rec = studio
    A, B, _pa, _pb = projects
    state.set_project(A)
    state.show_in_teaching.emit(INTER)
    res, art = _draw(qtbot, state, page)
    key = res.plots[0]
    sha = hashlib.sha256(art[key]).hexdigest()
    path = tmp_path / "a.sxp"
    A.save(path)
    state.set_project(B)
    reopened = Project.open(path)
    runs = rec["runs"]
    state.set_project(reopened)
    _assert_cleared(page, rec, tmp_path, "reopen")
    assert rec["runs"] == runs                               # no implicit fit / retrieval on open
    again = [r for r in reopened.results if r.kind == "teaching_plot"]
    assert [r.id for r in again] == [res.id]
    assert hashlib.sha256(reopened.artifacts[key]).hexdigest() == sha


def test_ext_a7_03_show_in_teaching_refuses_model_of_other_dataset_and_examples_close(qtbot, tmp_path, monkeypatch):
    from statexplore.gui.pages import teaching as page_mod
    from statexplore.gui.state import AppState

    state = AppState()
    page = page_mod.TeachingPage(state)
    qtbot.addWidget(page)
    msgs = []
    monkeypatch.setattr(page_mod.QMessageBox, "information", staticmethod(lambda *a, **k: msgs.append(a[2])))
    A = Project(import_file(_write(tmp_path, "A.csv", _frame())))
    other = pd.DataFrame({"u": np.arange(10.0), "v": np.arange(10.0) % 3, "w": np.arange(10.0) ** 0.5})
    O = Project(import_file(_write(tmp_path, "O.csv", other)))
    state.set_project(A)
    state.show_in_teaching.emit(INTER)
    before = page.editor.model()
    state.show_in_teaching.emit(ModelSpec("u", [("v", "w")], "gaussian"))   # a model of another dataset
    assert msgs and "does not belong to the open dataset" in msgs[-1]
    after = page.editor.model()
    assert (after.outcome, after.terms) == (before.outcome, before.terms)
    # the provenance of A's model never carries into another project
    page.editor._selected_from, page.editor._sample_vars, page.editor._source = 99, ["c"], "search abc #1"
    B = Project(import_file(_write(tmp_path, "B.csv", _frame(100.0))))
    state.set_project(B)
    m = page.editor.model()
    assert m.selected_from is None and m.sample_vars == [] and m.source == "manual"
    # the example list of a project is closed when another project opens
    page.show_examples()
    assert page._examples_dialog is not None and page._examples_dialog.isVisible()
    dlg = page._examples_dialog
    state.set_project(O)
    assert not dlg.isVisible() and page._examples_dialog is None
    state.set_project(None)


# ================================================================ EXT-A7-01

@pytest.fixture
def full_ds(tmp_path):
    return import_file(_write(tmp_path, "F.csv", _frame()))


@pytest.mark.parametrize("held, text", [
    ({"c": float("nan")}, "finite"), ({"c": float("inf")}, "finite"), ({"c": float("-inf")}, "finite"),
    ({"c": True}, "must be a number"), ({"c": "1.5"}, "must be a number"), ({"c": None}, "must be a number"),
    ({"h": "zzz"}, "not a category"), ({"h": 1}, "choose one of its categories"),
    ({"zz": 1.0}, "not a variable"), ({"x1": 1.0}, "not a held predictor"),
])
def test_ext_a7_01_held_values_refused(full_ds, held, text):
    with pytest.raises(teaching.TeachingInputError, match=text):
        teaching.validate(full_ds, FULL, teaching.PlotSpec(x="x1", group="x2", held=held))


@pytest.mark.parametrize("conf", [0, 1, 1.5, -0.1, float("nan"), float("inf"), "0.9", True, None])
def test_ext_a7_01_confidence_level_refused(full_ds, conf):
    with pytest.raises(teaching.TeachingInputError, match="strictly between 0 and 1"):
        teaching.validate(full_ds, FULL, teaching.PlotSpec(x="x1", group="x2", conf=conf))


@pytest.mark.parametrize("kw, text", [
    ({"moderator_values": "median"}, "Unknown moderator values"), ({"moderator_values": None}, "Unknown moderator"),
    ({"backend": "lattice"}, "Unknown backend or format"), ({"fmt": "jpeg"}, "Unknown backend or format"),
    ({"fmt": ["png"]}, "Unknown backend or format"),
    ({"x": "zzz"}, "not a variable of this dataset"), ({"x": None}, "Choose the x-axis"),
    ({"x": "c", "group": "zzz"}, "not a variable of this dataset"),
    ({"group": "x1"}, "must be different"), ({"panel": "x2"}, "must be different"),
    ({"ci": "yes"}, "true or false"), ({"title": 5}, "must be text"), ({"held": [("c", 1.0)]}, "per predictor"),
])
def test_ext_a7_01_settings_refused(full_ds, kw, text):
    base = {"x": "x1", "group": "x2"}
    base.update(kw)
    with pytest.raises(teaching.TeachingInputError, match=text):
        teaching.validate(full_ds, FULL, teaching.PlotSpec(**base))


def test_ext_a7_01_parse_number_and_exact_category_levels(tmp_path):
    for t in ("nan", "NaN", "inf", "-inf", "Infinity", "1e999", "", "abc", "1_0", "1,5", "0x10"):
        with pytest.raises(teaching.TeachingInputError, match="finite number"):
            teaching.parse_number(t, "c")
    assert teaching.parse_number(" -1.5e2 ") == -150.0 and teaching.parse_number(".5") == 0.5
    # duplicated value labels: the exact (distinct) R level is required, an ambiguous label is refused
    from statexplore.rbridge.codegen import factor_label

    df = pd.DataFrame({"k": [1.0, 2.0, 3.0] * 10, "y": np.arange(30.0)})
    ds = import_file(_write(tmp_path, "k.csv", df))
    ds.set_variable_field("k", "measure", "nominal")
    ds.var("k").value_labels = {1.0: "Same", 2.0: "Same", 3.0: "Other"}     # duplicated labels (as in a .sav)
    exact = [factor_label(ds, "k", c) for c in ds.levels("k")]
    assert len(set(exact)) == 3 and exact[0] == "Same" and exact[1] != "Same"      # R's de-duplicated levels
    assert teaching.held_level(ds, "k", "Same") == "Same"            # the first code's own R level
    assert teaching.held_level(ds, "k", exact[1]) == exact[1]        # the second is reachable (was not before)
    assert teaching.held_level(ds, "k", "Other") == "Other"
    with pytest.raises(teaching.TeachingInputError, match="not a category"):
        teaching.held_level(ds, "k", "Same [9]")


def test_ext_a7_01_valid_settings_still_validate(full_ds):
    for p in (teaching.PlotSpec(x="x1", group="x2", conf=0.9, held={"c": 1.5, "h": "q"}),
              teaching.PlotSpec(x="x1", group="x2", conf=np.float64(0.8), held={"c": np.int64(2)}),
              teaching.PlotSpec(x="h", group="x1", moderator_values="quantiles", backend="base", fmt="svg"),
              teaching.PlotSpec(x="x1", panel="x2", held={"c": -3}, fmt="pdf")):
        teaching.validate(full_ds, FULL, p)


@pytest.mark.r
def test_ext_a7_01_valid_controls_generate_parsable_code_and_native_intervals(full_ds, r_session, r_worker, tmp_path):
    import statsmodels.formula.api as smf

    from statexplore.rbridge.codegen import r_str

    specs = [teaching.PlotSpec(x="x1", group="x2", conf=0.9, held={"c": 1.5, "h": "q"}),
             teaching.PlotSpec(x="h", group="x1", moderator_values="quantiles", backend="base", fmt="svg",
                               held={"c": -0.25}),
             teaching.PlotSpec(x="x1", panel="x2", held={"h": "r"}, fmt="pdf")]
    for p in specs:
        code = teaching.build(full_ds, FULL, p, (tmp_path / "plot.png").as_posix())
        ok = r_worker.run(f"sx_result <- {{ invisible(parse(text = {r_str(code)})); TRUE }}").result
        assert ok is True
    res, art = teaching.run(r_session, full_ds, FULL, specs[0])
    assert res.status.value in ("ok", "warning") and art
    pred = _tab(res, "Plotted predictions")
    assert set(pred["c"]) == {1.5} and set(pred["h"]) == {"q"}
    df = _frame()
    ref = smf.ols("y ~ x1 * x2 + c + C(h)", df).fit()
    sf = ref.get_prediction(pred[["x1", "x2", "c", "h"]]).summary_frame(alpha=0.10)   # 90% CI
    np.testing.assert_allclose(pred["predicted"], sf["mean"], rtol=1e-9)
    np.testing.assert_allclose(pred["ci_low"], sf["mean_ci_lower"], rtol=1e-9)
    np.testing.assert_allclose(pred["ci_high"], sf["mean_ci_upper"], rtol=1e-9)
    assert "90% CI" in res.values["interpretation"]


@pytest.mark.r
def test_ext_a7_01_gui_refusals_no_worker_no_stale_display_results_unchanged(studio, projects, qtbot, tmp_path,
                                                                            monkeypatch):
    state, page, rec = studio
    A = projects[0]
    state.set_project(A)
    state.show_in_teaching.emit(FULL)
    assert set(page.held_widgets) == {"c", "h"}
    res0, _ = _draw(qtbot, state, page)                      # a prior stored result
    ids = [r.id for r in A.results]
    c = page.held_widgets["c"]
    for bad in ("nan", "inf", "-inf", "1e999", "abc"):
        runs, nmsg = rec["runs"], len(rec["msgs"])
        c.lineEdit().clear()
        qtbot.keyClicks(c.lineEdit(), bad)
        _click_draw(qtbot, page)
        assert rec["runs"] == runs, bad                      # no worker invocation
        assert len(rec["msgs"]) == nmsg + 1 and "finite number" in rec["msgs"][-1]
        _assert_cleared(page, rec, tmp_path, f"held_{bad}")
        assert "Not drawn" in page.output.toPlainText()
        assert [r.id for r in A.results] == ids and A.results[0] is res0
    c.lineEdit().clear()
    # confidence level and moderator mode have no widget: the Draw route still refuses them before any worker
    orig = page._plotspec
    for kw, text in (({"conf": 1.5}, "strictly between 0 and 1"), ({"conf": float("nan")}, "strictly between"),
                     ({"conf": "0.9"}, "strictly between"), ({"moderator_values": "median"}, "Unknown moderator")):
        def patched(kw=kw):
            p = orig()
            for k, v in kw.items():
                setattr(p, k, v)
            return p

        monkeypatch.setattr(page, "_plotspec", patched)
        runs = rec["runs"]
        _click_draw(qtbot, page)
        assert rec["runs"] == runs and text in rec["msgs"][-1]
        _assert_cleared(page, rec, tmp_path, "conf")
    monkeypatch.setattr(page, "_plotspec", orig)
    # real positives through the widgets: a typed number and a real category
    qtbot.keyClicks(c.lineEdit(), "1.5")
    h = page.held_widgets["h"]
    h.setCurrentIndex(h.findText("q"))
    res, _ = _draw(qtbot, state, page)
    pred = _tab(res, "Plotted predictions")
    assert set(pred["c"]) == {1.5} and set(pred["h"]) == {"q"}
    assert [r.id for r in A.results] == ids + [res.id]


# ================================================================ EXT-A7-02

@pytest.mark.parametrize("text, topic, verdict", [
    ("Levene's test found no unequal variance", "assumption", "neutral"),
    ("No convergence problems", "unstable", "neutral"),
    ("no evidence of heteroscedasticity (Breusch-Pagan p = 0.6)", "assumption", "neutral"),
    ("Levene's test: p = 0.43", "assumption", "neutral"),
    ("Complete separation was not detected", "unstable", "neutral"),
    ("The fit is not singular", "unstable", "neutral"),
    ("The model did not converge.", "unstable", "positive"),
    ("The model did not converge (iteration limit reached).", "unstable", "positive"),
    ("Separation detected (infinite estimates for: x)", "unstable", "positive"),
    ("singular fit (a random-effect variance is ~ 0 or a correlation is +/-1)", "unstable", "positive"),
    ("ill-conditioned Hessian (condition number 1234567)", "unstable", "positive"),
    ("The proportional-odds assumption is doubtful for: x (p < .05).", "assumption", "positive"),
    ("Residuals are not normally distributed", "assumption", "positive"),
    ("Levene's test p = 0.012", "assumption", "positive"),
    ("No convergence problems; boundary (singular) fit", "unstable", "positive"),      # mixed status
    ("Proportional-odds check: not tested for x (too few rows).", "assumption", "missing"),
    ("Sphericity (Mauchly) could not be computed for: w", "assumption", "missing"),
    ("Levene's test", "assumption", "unknown"),                                        # a named test only
    ("Check convergence", "unstable", "unknown"),
    ("Model converged normally", "unstable", "unknown"),
])
def test_ext_a7_02_message_classification(text, topic, verdict):
    from statexplore.analysis.teaching_finder import classify

    assert classify(text, topic) == verdict


def _ds_cont(tmp_path, name, df):
    ds = import_file(_write(tmp_path, name, df))
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _fit(r_session, ds, key, inputs):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, art = run_analysis(r_session, ds, BY_KEY[key], inputs, {})
    assert res.status.value in ("ok", "warning"), res.messages
    return res, art


@pytest.fixture
def finder_projects(r_session, tmp_path):
    """Real saved diagnostics: equal-variance ANOVA (neutral), unequal-variance ANOVA (structured positive),
    heteroscedastic regression (mixed: one flagged item, others not), converged logistic with neutral / negated /
    missing / ambiguous messages, and a logistic fit with a real non-convergence / separation warning."""
    rng = np.random.default_rng(42)
    g = np.repeat(["a", "b", "c"], 40)
    eq = pd.DataFrame({"g": g, "y": rng.normal(0, 1, 120).round(6)})
    uneq = pd.DataFrame({"g": g, "y": (rng.normal(0, 1, 120) * np.repeat([1.0, 1.0, 8.0], 40)).round(6)})
    x = rng.normal(size=200)
    het = pd.DataFrame({"x": x.round(6), "y": (x + rng.normal(size=200) * (0.2 + 3 * np.abs(x))).round(6)})
    lx = rng.normal(size=150)
    lg = pd.DataFrame({"x": lx.round(6), "y": (rng.random(150) < 1 / (1 + np.exp(-lx))).astype(float)})
    sep = pd.DataFrame({"x": np.arange(1.0, 41.0), "y": (np.arange(1.0, 41.0) > 20).astype(float)})

    neutral = Project(_ds_cont(tmp_path, "eq.csv", eq))
    r_eq, _ = _fit(r_session, neutral.dataset, "anova_oneway", {"dependent": ["y"], "factors": ["g"]})
    r_eq.messages.append("Check: Levene's test found no unequal variance.")              # neutral probe
    neutral.add_result(r_eq)
    d_lg = _ds_cont(tmp_path, "lg.csv", lg)
    d_lg.set_variable_field("y", "measure", "nominal")
    r_lg, _ = _fit(r_session, d_lg, "logistic", {"dependent": ["y"], "predictors": ["x"]})
    r_lg.messages += ["Check: No convergence problems.", "Check: Complete separation was not detected.",
                      "Check: Proportional-odds check: not tested for x (no ordinal outcome).", "Check: Levene's test"]
    neutral.add_result(r_lg)

    positive = Project(_ds_cont(tmp_path, "uneq.csv", uneq))
    r_un, _ = _fit(r_session, positive.dataset, "anova_oneway", {"dependent": ["y"], "factors": ["g"]})
    positive.add_result(r_un)
    r_het, _ = _fit(r_session, _ds_cont(tmp_path, "het.csv", het), "lm", {"dependent": ["y"], "predictors": ["x"]})
    positive.add_result(r_het)
    d_sep = _ds_cont(tmp_path, "sep.csv", sep)
    d_sep.set_variable_field("y", "measure", "nominal")
    r_sep, _ = _fit(r_session, d_sep, "logistic", {"dependent": ["y"], "predictors": ["x"]})
    positive.add_result(r_sep)
    r_mix, _ = _fit(r_session, d_lg, "logistic", {"dependent": ["y"], "predictors": ["x"]})
    r_mix.messages.append("Check: No convergence problems; boundary (singular) fit.")     # mixed status
    positive.add_result(r_mix)
    return neutral, positive, {"eq": r_eq, "lg": r_lg, "un": r_un, "het": r_het, "sep": r_sep, "mix": r_mix}


def _status(project, result, check_prefix):
    items = project.assessment(result)["items"]
    return [x["status"] for x in items if x["check"].startswith(check_prefix)]


@pytest.mark.r
def test_ext_a7_02_finder_uses_saved_diagnostics(finder_projects, tmp_path):
    from statexplore.analysis.teaching_finder import find

    neutral, positive, r = finder_projects
    # the saved structured statuses the finder relies on
    assert _status(neutral, r["eq"], "Equal variances") == ["no_detected_concern"]
    assert _status(positive, r["un"], "Equal variances") == ["review_recommended"]
    assert _status(positive, r["het"], "Constant residual variance") == ["review_recommended"]
    assert _status(neutral, r["lg"], "Convergence") == ["no_detected_concern"]
    # neutral / negated / unavailable / ambiguous: nothing listed
    assert find(neutral) == []
    ex = find(positive)
    by = {(e.category, e.source) for e in ex}
    assert ("Assumption problem flagged", f"result {r['un'].id}") in by
    assert ("Assumption problem flagged", f"result {r['het'].id}") in by
    assert ("Unstable estimates", f"result {r['sep'].id}") in by
    assert ("Unstable estimates", f"result {r['mix'].id}") in by
    un = next(e for e in ex if e.source == f"result {r['un'].id}")
    assert un.detail.startswith("Equal variances (across cells): review recommended") and "p = " in un.detail
    het = next(e for e in ex if e.source == f"result {r['het'].id}")
    assert het.detail.startswith("Constant residual variance: review recommended")
    mix = next(e for e in ex if e.source == f"result {r['mix'].id}" and e.category == "Unstable estimates")
    assert "singular" in mix.detail and not mix.detail.lower().startswith("no convergence")
    assert all(e.source != f"result {r['mix'].id}" or e.category == "Unstable estimates" for e in ex)
    # deterministic and identical after save / reopen (source identities kept)
    assert [(e.category, e.title, e.detail, e.source) for e in find(positive)] == \
        [(e.category, e.title, e.detail, e.source) for e in ex]
    p = tmp_path / "pos.sxp"
    positive.save(p)
    assert [(e.category, e.detail, e.source) for e in find(Project.open(p))] == \
        [(e.category, e.detail, e.source) for e in ex]
    q = tmp_path / "neu.sxp"
    neutral.save(q)
    assert find(Project.open(q)) == []


@pytest.mark.r
def test_ext_a7_02_finder_gui_positive_and_negative_controls(finder_projects, qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTableWidget

    from statexplore.gui.pages.teaching import TeachingPage
    from statexplore.gui.state import AppState

    neutral, positive, r = finder_projects
    state = AppState()
    page = TeachingPage(state)
    qtbot.addWidget(page)
    state.set_project(positive)
    qtbot.mouseClick(page.finder_btn, Qt.LeftButton)
    tab = page._examples_dialog.findChild(QTableWidget)
    rows = [(tab.item(i, 0).text(), tab.item(i, 3).text()) for i in range(tab.rowCount())]
    assert ("Assumption problem flagged", f"result {r['un'].id}") in rows
    assert ("Unstable estimates", f"result {r['sep'].id}") in rows
    state.set_project(neutral)
    assert page._examples_dialog is None
    qtbot.mouseClick(page.finder_btn, Qt.LeftButton)
    tab = page._examples_dialog.findChild(QTableWidget)
    assert tab.rowCount() == 0
    page._examples_dialog.close()
    state.set_project(None)
