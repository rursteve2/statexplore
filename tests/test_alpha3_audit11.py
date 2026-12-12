"""ALPHA3-AUD11 corrections (docs/w1/W1_08_09_REPORT.md, "AUD11 corrections"). Each test failed on 17a3148 and passes
now; they also kill the auditor's surviving mutants N03, N04, N11, N15, N17, N19 and N21.

Oracles: statsmodels MNLogit (multinomial intervals), statsmodels MixedLM / GEE, SciPy t intervals, openpyxl (cell
types), independent recomputation; never the application's own output.
"""
from __future__ import annotations

import copy
import math
import os
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.analysis import reporting as rp  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402

F = rp.fmt_number


def _load(tmp_path, df, name="d.csv", cont=()):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in cont:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _run(r_session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


def _sentences(txt):
    return re.split(r"(?<=\.) (?=[A-Z(])", txt)


def _interval_in(sentence):
    m = re.search(r"\[(−?-?[\d.]+), (−?-?[\d.]+)\]", sentence)
    return float(m.group(1).replace("−", "-")), float(m.group(2).replace("−", "-"))


@pytest.fixture(scope="module")
def mn_frame():
    rng = np.random.default_rng(101)
    n = 300
    x = rng.normal(0, 1, n).round(4)
    pr = np.column_stack([np.ones(n), np.exp(0.0 * x), np.exp(-0.2 + 1.0 * x)])
    pr /= pr.sum(1, keepdims=True)
    cat = np.array([rng.choice(["A", "B", "C"], p=p_) for p_ in pr])
    ids = np.repeat(np.arange(60), 5)
    return pd.DataFrame({"cat": cat, "x": x, "id": ids, "t": np.tile(np.arange(5), 60).astype(float)})


def _check_multinomial(res, ds, oracle_ci):
    rep = rp.render(res, "intermediate", "apa", dataset=ds)
    interp = rep.sections["Interpretation"]
    for cat_, includes in (("B", True), ("C", False)):
        s = next(x for x in re.split(r"(?=\b[a-z] \[[A-Z] vs )", interp) if x.startswith(f"x [{cat_} vs "))
        lo, hi = _interval_in(s)
        olo, ohi = np.exp(oracle_ci[cat_])
        assert (lo, hi) == (pytest.approx(olo, rel=0.03), pytest.approx(ohi, rel=0.03)), (s, olo, ohi)
        assert "on the ratio scale" in s
        assert ("includes the null value 1" in s) is includes and (includes or "positive (above 1)" in s)
    assert "null value 0" not in interp                      # never the RRR interval against 0
    for style in rp.STYLES:                                  # B is never paired with the RRR interval
        res_txt = rp.render(res, "beginner", style, dataset=ds).sections["Results"]
        assert not re.search(r"B = −?-?[\d.]+ \(95% CI \[0\.", res_txt), (style, res_txt)
    kf = rep.sections["Key facts (from this result)"]
    assert not re.search(r"B = −?-?[\d.]+, 95% CI \[0\.", kf)


def _mnlogit_ci(df):
    import statsmodels.api as sm

    y = pd.Categorical(df.cat, categories=["A", "B", "C"]).codes
    m = sm.MNLogit(y, sm.add_constant(df.x)).fit(disp=0)
    ci = m.conf_int()
    return {"B": tuple(ci.loc[("1", "x")]), "C": tuple(ci.loc[("2", "x")])}


# ---- AUD11-01 (P1) -----------------------------------------------------------------------------------------------------------
def test_aud11_01_multinomial_regression_rrr_interval_vs_mnlogit(r_session, tmp_path, mn_frame):
    ds = _load(tmp_path, mn_frame[["cat", "x"]], cont=("x",))
    res = _run(r_session, ds, "multinom_reg", dependent="cat", predictors="x")
    _check_multinomial(res, ds, _mnlogit_ci(mn_frame))


def test_aud11_01_multinomial_mixed_model_rrr_interval_vs_mnlogit(r_session, tmp_path, mn_frame):
    from statexplore.analysis import mixed

    ds = _load(tmp_path, mn_frame, "mm.csv", cont=("x", "t"))
    res, _ = mixed.run(r_session, ds, mixed.MixedSpec("cat", "id", "t", predictors=["x"], interactions="none",
                                                      time_type="continuous", family="multinomial"))
    assert res.status in (Status.OK, Status.WARNING), res.messages
    _check_multinomial(res, ds, _mnlogit_ci(mn_frame))     # no participant / time effect in the data: MNLogit oracle


def test_aud11_01_log_named_and_superiority_measures():
    def one(measure, est, lo, hi):
        t = Table("Effect measures", ["measure", "estimate", "ci_low", "ci_high"], [[measure, est, lo, hi]])
        r = AnalysisResult(kind="x", title="x", engine=EngineInfo("R", "x"), script="", inputs={}, tables=[t])
        return rp.render(r).sections["Interpretation"]
    assert "includes the null value 0" in one("Log odds ratio", 0.4, -0.1, 0.9)        # latent case: log scale
    assert "includes the null value 0" in one("Difference in log odds", 0.4, -0.1, 0.9)
    assert "includes the null value 0.5000" in one("Probability of superiority", 0.6, 0.45, 0.75)   # N11
    assert "positive (above 0.5000)" in one("Probability of superiority", 0.65, 0.55, 0.8)   # A11 (v1.5) display precision


# ---- AUD11-02 (P2): Kenward-Roger sources ------------------------------------------------------------------------------------
def _long(seed=1, n=40, T=4):
    rng = np.random.default_rng(seed)
    ids = np.repeat(np.arange(1, n + 1), T)
    t = np.tile(np.arange(T), n).astype(float)
    d = np.repeat(rng.integers(1, 3, n), T).astype(float)
    y = (0.3 + 0.4 * t + 0.5 * d + np.repeat(rng.normal(0, 1, n), T) + rng.normal(0, 1, n * T)).round(4)
    return pd.DataFrame({"id": ids, "t": t, "d": d, "y": y})


def test_aud11_02_kenward_roger_source_runs_with_a_declared_ml_inference(r_session, tmp_path):
    from statexplore.analysis import compare_mixed as cm
    from statexplore.analysis import mixed

    ds = _load(tmp_path, _long(), cont=("t", "d", "y"))
    base = mixed.MixedSpec("y", "id", "t", predictors=["d"], interactions="none", inference="kenward_roger")
    plan = cm.check_plan(ds, base)                       # refused before R if impossible; here it is possible
    ml = next(s for lb, s, k in plan if k == "mixed_ml")
    assert ml.method == "ML" and ml.inference == "satterthwaite" and "Satterthwaite" in plan[1][0]
    src, _ = mixed.run(r_session, ds, base)
    out = cm.run(r_session, ds, src, cm.spec_of(src))
    assert len(out) == 5 and all(r.status in (Status.OK, Status.WARNING) for r, _ in out[:-1])


# ---- AUD11-03 (P2) + N03 / N04 -------------------------------------------------------------------------------------------------
def test_aud11_03_measure_change_is_not_reported_as_the_same_model(r_session, tmp_path):
    from statexplore.analysis import compare_mixed as cm
    from statexplore.analysis import mixed

    ds = _load(tmp_path, _long(seed=4), cont=("t", "d", "y"))
    src, _ = mixed.run(r_session, ds, mixed.MixedSpec("y", "id", "t", predictors=["d"], interactions="none"))
    ok = cm.run(r_session, ds, src, cm.spec_of(src))[-1][0]
    assert not any("differ from the current refit" in m for m in ok.messages)          # control
    roster = pd.DataFrame(ok.tables[0].rows, columns=ok.tables[0].columns)
    assert roster.approach.iloc[1] == "Mixed model (REML, as fitted)"
    ds.set_variable_field("d", "measure", "nominal")                                 # same rows, other design
    cmp = cm.run(r_session, ds, src, cm.spec_of(src))[-1][0]
    assert any("differ from the current refit" in m and "design" in m for m in cmp.messages)
    roster = pd.DataFrame(cmp.tables[0].rows, columns=cmp.tables[0].columns)
    assert "refitted on the current data / coding" in roster.approach.iloc[1]
    ov = pd.DataFrame(cmp.tables[1].rows, columns=cmp.tables[1].columns)
    assert ov.same_rows_as_fits.iloc[0] in (False, 0)


def test_aud11_03_n03_n04_fits_with_other_outcome_values_are_not_compared():
    from statexplore.analysis import compare_mixed as cm
    from statexplore.analysis.mixed import MixedSpec

    def fit(label, kind, resp):
        r = AnalysisResult(kind="mixed_model", title=label, engine=EngineInfo("R", "x"), script="", inputs={},
                           status=Status.OK, n_used=10,
                           tables=[Table("Model fit", ["logLik", "AIC", "BIC", "QIC"], [[-5.0, 20.0, 22.0, 9.0]])])
        r.values["identity"] = {"rows": "R", "response": resp, "design": "D"}
        return (label, kind, MixedSpec("y", "id", "t"), r, {})
    src = fit("src", "mixed_reml", "Y")[3]
    fits = [fit("ML a", "mixed_ml", "Y"), fit("ML b", "mixed_ml", "Y2")]
    cmp = cm.summarize("c1", src, fits)
    assert any("different rows, outcome values" in m for m in cmp.messages)        # N03
    crit = pd.DataFrame(cmp.tables[3].rows, columns=cmp.tables[3].columns)
    assert crit.delta_AIC.isna().all()
    assert cmp.tables[2].name == "Fixed effects side by side" and cmp.tables[2].notes == cm.CAUTION   # N04


# ---- AUD11-04 (P2) + N15 / N17 / N21 -------------------------------------------------------------------------------------------
def test_aud11_04_factorial_and_welch_cells_are_verified(r_session, tmp_path):
    rng = np.random.default_rng(21)
    a = np.repeat(["a1", "a2"], 30)
    b = np.tile(np.repeat(["b1", "b2"], 15), 2)
    df = pd.DataFrame({"y": (rng.normal(0, 1, 60)).round(4), "A": a, "B": b})
    ds = _load(tmp_path, df, cont=("y",))
    fa = _run(r_session, ds, "anova_factorial", dependent="y", factors=["A", "B"])
    assert std.verify(fa) == []
    for name, edit in (("mean", lambda p: p["mean"].__setitem__(0, p["mean"][0] + 5)),
                       ("lo", lambda p: p["lo"].__setitem__(2, p["lo"][2] - 5)),
                       ("labels", lambda p: p["levels"][1].reverse())):
        bad = copy.deepcopy(fa)
        edit(bad.values["plot_data"])
        assert std.verify(bad), name                          # N17
    _p, checks = std.verify_report(fa)
    assert any("all cells" in c for c in checks)
    w = _run(r_session, ds, "anova_welch", dependent="y", factor="A")
    assert std.verify(w) == []
    for name, edit in (("mean", lambda p: p["mean"].__setitem__(0, p["mean"][0] + 5)),
                       ("hi", lambda p: p["hi"].__setitem__(1, p["hi"][1] + 5))):
        bad = copy.deepcopy(w)
        edit(bad.values["plot_data"])
        assert std.verify(bad), name                          # N21
    bad = copy.deepcopy(w)
    bad.values["plot_data"]["binding"]["rows"] = "0" * 64
    assert any("not bound" in x for x in std.verify(bad))   # N15


def _long_g(seed=1, n=45, T=5, binary=False):
    rng = np.random.default_rng(seed)
    ids = np.repeat(np.arange(1, n + 1), T)
    t = np.tile(np.arange(T), n).astype(float)
    g = np.repeat(rng.choice(["ctl", "trt"], n), T)
    eta = 0.2 + 0.3 * t + 0.6 * (g == "trt") + np.repeat(rng.normal(0, 1, n), T)
    y = ((rng.uniform(size=n * T) < 1 / (1 + np.exp(-(eta - 1)))).astype(float) if binary
         else (eta + rng.normal(0, 1, n * T)).round(4))
    return pd.DataFrame({"id": ids, "t": t, "g": g, "y": y})


@pytest.mark.parametrize("kind", ["lme4", "glmer", "gee"])
def test_aud11_04_trajectories_are_verified(r_session, tmp_path, kind, qtbot):
    from statexplore.analysis import mixed
    from statexplore.gui.widgets.plot_view import PlotsDialog

    binary = kind != "lme4"
    ds = _load(tmp_path, _long_g(seed=3, binary=binary), cont=("t",) if binary else ("t", "y"))
    spec = mixed.MixedSpec("y", "id", "t", predictors=["g"], interactions="none",
                           family="binomial" if binary else "gaussian", event=1.0 if binary else None)
    if kind == "gee":
        spec = mixed.normalize_gee(mixed.MixedSpec(**{**spec.to_dict(), "estimator": "gee"}))
    res, _ = mixed.run(r_session, ds, spec)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert std.verify(res) == [], std.verify(res)
    edits = [("fit", lambda p: p["traj"].__setitem__("fit", [v + 0.2 if binary else v + 1 for v in p["traj"]["fit"]])),
             ("x", lambda p: p["traj"].__setitem__("x", [v + 1 for v in p["traj"]["x"]])),
             ("series", lambda p: p["traj"].__setitem__("series", ["trt" if s == "ctl" else "ctl"
                                                                    for s in p["traj"]["series"]])),
             ("observed", lambda p: p.__setitem__("observed", [v + 3 for v in p["observed"]]))]
    for name, edit in edits:
        bad = copy.deepcopy(res)
        edit(bad.values["plot_data"])
        assert std.verify(bad), (kind, name)
    dlg = PlotsDialog(res)
    qtbot.addWidget(dlg)
    assert "Checked against this result:" in dlg.note.text()
    # AUD14-02: declared only for panels that are drawn (Gaussian observed-vs-fitted) / bands not recomputed
    assert ("NOT checked: the fitted values" in dlg.note.text()) is (not binary)
    assert "NOT checked: the interval band" not in dlg.note.text()     # AUD17-03: recomputed from the stored V


# ---- AUD11-05 (P2 xlsx / P3 text) --------------------------------------------------------------------------------------------
def test_aud11_05_formula_labels_stay_text(r_session, tmp_path, qtbot):
    import openpyxl
    from PySide6.QtWidgets import QApplication

    from statexplore.analysis.interpret import tables_tsv
    from statexplore.core.project import Project
    from statexplore.export.exporters import export
    from statexplore.gui.widgets.result_actions import ResultTablesDialog, table_csv

    rng = np.random.default_rng(5)
    df = pd.DataFrame({"y": rng.normal(0, 1, 40).round(3), "g": ["=1+1"] * 20 + ["@SUM(A1)"] * 20})
    ds = _load(tmp_path, df, cont=("y",))
    res = _run(r_session, ds, "t_welch", dependent="y", group="g")
    gd = next(t for t in res.tables if t.name == "Group descriptives")
    assert [r[0] for r in gd.rows] == ["=1+1", "@SUM(A1)"]                  # stored verbatim
    pr = Project(ds)
    pr.add_result(res)
    export(pr, [res.id], tmp_path / "ex", {"xlsx"}, include_history=True)
    wb = openpyxl.load_workbook(next((tmp_path / "ex").rglob("*.xlsx")))
    cells = [c for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value in ("=1+1", "@SUM(A1)")]
    assert cells and all(c.data_type == "s" for c in cells)
    assert not [c for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.data_type == "f"]
    assert "'=1+1" in table_csv(gd) and "'=1+1" in tables_tsv(res)
    dlg = ResultTablesDialog(res)
    qtbot.addWidget(dlg)
    dlg.choice.setCurrentIndex(dlg.choice.findText("Group descriptives"))
    dlg.copy()
    assert "\n'=1+1\t" in QApplication.clipboard().text()
    assert gd.rows[0][0] == "=1+1"                                          # unchanged


# ---- AUD11-06 (P3) -------------------------------------------------------------------------------------------------------------
def test_aud11_06_decimal_labels_are_not_reported_as_differently_oriented(r_session, tmp_path):
    from statexplore.analysis import compare_approaches as ca

    rng = np.random.default_rng(9)
    df = pd.DataFrame({"y": rng.normal(0, 1, 40).round(3), "dose": ["0.5"] * 20 + ["1.5"] * 20})
    ds = _load(tmp_path, df, cont=("y",))
    ds.set_variable_field("dose", "measure", "nominal")
    src = _run(r_session, ds, "t_welch", dependent="y", group="dose")
    cmp = ca.run(r_session, ca.plan(src, ds))[-1][0]
    assert not any("oriented differently" in m for m in cmp.messages), cmp.messages
    roster = pd.DataFrame(cmp.tables[0].rows, columns=cmp.tables[0].columns)
    assert all(o.startswith("0.5 vs 1.5") for o in roster.orientation.iloc[1:] if o)


# ---- AUD11-07 / -08 (P3) -------------------------------------------------------------------------------------------------------
def test_aud11_07_08_comparison_presentation_and_labels(r_session, tmp_path):
    from statexplore.analysis import compare_mixed as cm
    from statexplore.analysis import mixed
    from statexplore.export.code_views import result_views

    df = _long_g(seed=6)
    df["x"] = np.random.default_rng(1).normal(5, 2, len(df)).round(3)
    ds = _load(tmp_path, df, cont=("t", "y", "x"))
    src, _ = mixed.run(r_session, ds, mixed.MixedSpec("y", "id", "t", predictors=["g", "x"], interactions="none"))
    p = next(q for q in std.panels(src) if q["id"] == "trajectories")
    assert "x = " in p["scale"] and not re.search(r"\bv\d{3}\b", p["scale"]) and "not marginal" not in p["title"]
    assert not re.search(r"\d\.\d{8,}", p["scale"])                       # not printed to 15 digits
    assert "sx_pd_" not in result_views(src, ds)["educational"].text and "sx_pd_" in src.script
    cmp = cm.run(r_session, ds, src, cm.spec_of(src))[-1][0]
    crit = pd.DataFrame(cmp.tables[3].rows, columns=cmp.tables[3].columns).set_index("approach")
    reml = crit.loc["Mixed model (REML, as fitted)"]
    assert pd.isna(reml.AIC) and "not comparable" in reml.REML_values_not_comparable
    roster = pd.DataFrame(cmp.tables[0].rows, columns=cmp.tables[0].columns)
    assert "diagnostics" in roster.columns and roster.diagnostics.iloc[1]
    kf = rp.render(cmp).sections["Key facts (from this result)"]
    assert "(Intercept)" not in kf.split("First test")[1].split("\n")[0]
    gee = rp.render(cmp, "intermediate", "apa").sections["Results"]
    assert "statistic statistic" not in gee and "Wald_chi2" in gee


def test_aud11_07_binary_mixed_rows_keep_their_interval(r_session, tmp_path):
    from statexplore.analysis import compare_mixed as cm
    from statexplore.analysis import mixed

    ds = _load(tmp_path, _long_g(seed=8, binary=True), cont=("t",))
    src, _ = mixed.run(r_session, ds, mixed.MixedSpec("y", "id", "t", predictors=["g"], interactions="none",
                                                     family="binomial", event=1.0))
    cmp = cm.run(r_session, ds, src, cm.spec_of(src))[-1][0]
    side = pd.DataFrame(cmp.tables[2].rows, columns=cmp.tables[2].columns)
    mx = side[side.approach.str.startswith("Mixed")]
    assert (mx.estimate_scale == "log-odds").all()
    assert mx.ratio_ci_low.notna().all() or mx.ci_low.notna().all()


# ---- AUD11-09 (P3) + N19 -------------------------------------------------------------------------------------------------------
def test_aud11_09_every_effect_row_is_a_key_fact():
    rows = [[e, 1.0, 2.0, 50.0, 0.1 * (i + 1)] for i, e in enumerate(["a", "b", "c", "a:b", "a:c", "b:c", "a:b:c"])]
    t = Table("ANOVA table", ["effect", "df1", "F", "df2", "eta2"], [[r[0], r[1], r[2], r[3], r[4]] for r in rows])
    r = AnalysisResult(kind="anova_factorial", title="x", engine=EngineInfo("R", "x"), script="", inputs={}, tables=[t])
    kf = rp.key_facts(rp.gather(r))
    assert any("a:b:c" in f and "eta2 = 0.700" in f for f in kf)
