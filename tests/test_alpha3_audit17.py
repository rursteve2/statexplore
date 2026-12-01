"""ALPHA3-AUD17 corrections (docs/w1/W1_08_09_REPORT.md, "AUD17 corrections"). Each test failed on 77602ab and passes
now; with them the auditor's surviving mutants Z16, Y04, Y05, Y07, Y08, Y11, Y21, Y23 and Y34 are killed.

Oracles: a FRESH Rscript refit (lme4::glmer / geepack::geeglm, X V X' at the stored grid rows) for the interval bands;
the stored data and R's own fingerprints for coordinates; known text for labels.
"""
from __future__ import annotations

import copy
import os
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.analysis import reporting as rp  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


def _load(tmp_path, df, name="d.csv", cont=()):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in cont:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _frame(seed=1, n=40, T=4, binary=False, text_time=False):
    rng = np.random.default_rng(seed)
    ids = np.repeat(np.arange(1, n + 1), T)
    t = np.tile(np.arange(T), n).astype(float)
    g = np.repeat(rng.choice(["ctl", "trt"], n), T)
    h = rng.choice(["a", "b"], n * T)
    x = rng.normal(2, 1, n * T).round(3)
    site = np.repeat(rng.integers(1, 7, n), T)
    eta = 0.1 + 0.3 * t + 0.6 * (g == "trt") + 0.2 * x + 0.3 * (h == "b") + np.repeat(rng.normal(0, 1, n), T)
    y = ((rng.uniform(size=n * T) < 1 / (1 + np.exp(-(eta - 1.5)))).astype(float) if binary
         else (eta + rng.normal(0, 1, n * T)).round(4))
    df = pd.DataFrame({"id": ids, "t": t, "g": g, "h": h, "x": x, "site": site, "y": y})
    if text_time:
        df["t"] = np.tile(np.array(["pre", "mid", "post", "late"])[:T], n)
    return df


def _fit(r_session, tmp_path, name, binary=False, gee=False, time_type="continuous", text_time=False,
         cluster=False, predictors=("g", "x", "h")):
    from statexplore.analysis import mixed

    df = _frame(binary=binary, text_time=text_time)
    cont = ["x"] + ([] if binary else ["y"]) + ([] if text_time else ["t"])
    ds = _load(tmp_path, df, name, cont=cont)
    spec = mixed.MixedSpec("y", "id", "t", predictors=list(predictors), interactions="none", time_type=time_type,
                           family="binomial" if binary else "gaussian", event=1.0 if binary else None,
                           cluster="site" if cluster else None)
    if gee:
        spec = mixed.normalize_gee(mixed.MixedSpec(**{**spec.to_dict(), "estimator": "gee"}))
    res, _ = mixed.run(r_session, ds, spec)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert std.verify(res) == [], std.verify(res)
    return res, df


def _flagged(res, edit):
    bad = copy.deepcopy(res)
    edit(bad.values["plot_data"])
    return std.verify(bad)


# ---- AUD17-03 (P2): bands recomputed from the stored covariance; fresh-R oracle ------------------------------------------------
@pytest.mark.parametrize("kind", ["glmer", "gee"])
def test_aud17_03_band_recomputed_and_matches_a_fresh_r_refit(r_session, tmp_path, kind):
    from statexplore.rbridge.locate import find_rscript

    res, df = _fit(r_session, tmp_path, f"{kind}.csv", binary=True, gee=kind == "gee", predictors=("g", "x"))
    _bad, done = std.verify_report(res)
    assert any("interval band from the stored coefficient covariance" in d for d in done)
    assert not any("NOT checked: the interval band" in d for d in done)
    tr = res.values["plot_data"]["traj"]
    assert _flagged(res, lambda p: p["traj"]["lo"].__setitem__(3, p["traj"]["fit"][3] - 1e-6))       # narrowed
    assert _flagged(res, lambda p: p["traj"].update(lo=[v + 0.02 for v in p["traj"]["lo"]],
                                                    hi=[v + 0.02 for v in p["traj"]["hi"]]))      # shifted
    # independent oracle: fresh Rscript refit, X V X' at the stored grid rows
    work = tmp_path / f"fresh_{kind}"
    work.mkdir()
    df.sort_values(["id", "t"]).to_csv(work / "d.csv", index=False)
    pd.DataFrame(tr["X"]).to_csv(work / "X.csv", index=False, header=False)
    fit = ("m <- lme4::glmer(y ~ t + g + x + (1 | id), data = d, family = binomial())\n"
           "b <- lme4::fixef(m); V <- as.matrix(vcov(m))\n" if kind == "glmer" else
           "m <- geepack::geeglm(y ~ t + g + x, id = id, data = d, family = binomial(), corstr = 'exchangeable')\n"
           "b <- coef(m); V <- as.matrix(m$geese$vbeta)\n")
    (work / "o.R").write_text(
        "d <- read.csv('d.csv'); d$g <- factor(d$g)\n" + fit +
        "X <- as.matrix(read.csv('X.csv', header = FALSE)); eta <- drop(X %*% b)\n"
        "se <- sqrt(rowSums((X %*% V) * X)); z <- qnorm(0.975)\n"
        "write.csv(data.frame(lo = plogis(eta - z * se), hi = plogis(eta + z * se)), 'band.csv', row.names = FALSE)\n",
        encoding="utf-8")
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    run = subprocess.run([str(find_rscript()), "--vanilla", "o.R"], cwd=work, capture_output=True, text=True,
                         timeout=600, env=dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib)))
    assert run.returncode == 0, run.stderr[-2000:]
    band = pd.read_csv(work / "band.csv")
    assert band.lo.tolist() == pytest.approx(tr["lo"], rel=1e-6, abs=1e-9)
    assert band.hi.tolist() == pytest.approx(tr["hi"], rel=1e-6, abs=1e-9)


def test_aud17_z16_fit_change_inside_the_band_is_caught(r_session, tmp_path):
    res, _ = _fit(r_session, tmp_path, "z16.csv", predictors=("g", "x"))
    bad = _flagged(res, lambda p: p["traj"]["fit"].__setitem__(5, p["traj"]["fit"][5] + 1e-3))
    assert any("is not the model's prediction from its coefficients" in b for b in bad)


# ---- AUD17-01 (P2): every x checked, or declared ----------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["lme4", "glmer", "gee"])
def test_aud17_01_reference_time_level_x(r_session, tmp_path, kind):
    res, _ = _fit(r_session, tmp_path, f"c_{kind}.csv", binary=kind != "lme4", gee=kind == "gee",
                  time_type="categorical", predictors=("g", "x"))
    _bad, done = std.verify_report(res)
    assert any("x positions" in d for d in done if not d.startswith("NOT"))
    tr = res.values["plot_data"]["traj"]
    ref = [i for i, x in enumerate(tr["x"]) if x == min(tr["x"])]
    assert _flagged(res, lambda p: [p["traj"]["x"].__setitem__(i, p["traj"]["x"][i] + 10) for i in ref])
    assert _flagged(res, lambda p: p["traj"]["x"].__setitem__(ref[0], p["traj"]["x"][ref[0]] + 0.5))


def test_aud17_01_text_time_levels_exact_mapping(r_session, tmp_path):
    res, _ = _fit(r_session, tmp_path, "txt.csv", time_type="categorical", text_time=True, predictors=("g", "x"))
    tr = res.values["plot_data"]["traj"]
    levels = res.values["plot_data"]["time_levels"]
    vals = dict(zip(levels, res.values["plot_data"]["time_level_values"]))

    def swap(a, b):
        def edit(p):
            p["traj"]["x"] = [vals[b] if x == vals[a] else vals[a] if x == vals[b] else x for x in p["traj"]["x"]]
        return edit
    assert _flagged(res, swap("post", "pre"))                     # a consistent exchange is still a wrong mapping
    assert _flagged(res, swap(levels[0], "post"))                 # the reference level included
    assert len(set(tr["x"])) == len(levels)


def test_aud17_01_quadratic_time_x(r_session, tmp_path):
    res, _ = _fit(r_session, tmp_path, "q.csv", time_type="quadratic", predictors=("g", "x"))
    _bad, done = std.verify_report(res)
    assert any("x positions" in d for d in done if not d.startswith("NOT"))
    assert _flagged(res, lambda p: p["traj"].__setitem__("x", [v + 1 for v in p["traj"]["x"]]))
    assert _flagged(res, lambda p: p["traj"]["x"].__setitem__(0, p["traj"]["x"][0] + 0.5))


def test_aud17_01_clustered_grey_participants(r_session, tmp_path):
    res, _ = _fit(r_session, tmp_path, "cl.csv", cluster=True, predictors=("g", "x"))
    _bad, done = std.verify_report(res)
    assert any("grey observed trajectories' rows and participants" in d for d in done)
    ids = res.values["plot_data"]["id"]
    other = next(i for i in ids if i != ids[0])
    assert any("participants" in b for b in _flagged(res, lambda p: p["id"].__setitem__(0, other)))


def test_aud17_01_y05_unchecked_x_is_declared_not_claimed(r_session, tmp_path):
    res, _ = _fit(r_session, tmp_path, "y05.csv", time_type="categorical", predictors=("g", "x"))
    old = copy.deepcopy(res)
    del old.values["plot_data"]["time_levels"]                       # a result fitted before the levels were stored
    _bad, done = std.verify_report(old)
    assert not any("x positions" in d for d in done if not d.startswith("NOT"))
    assert "NOT checked: the x positions of the trajectory" in done


# ---- AUD17-02 (P3): labels ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["glmer", "gee"])
def test_aud17_02_reference_series_and_held_values(r_session, tmp_path, kind):
    res, _ = _fit(r_session, tmp_path, f"l_{kind}.csv", binary=True, gee=kind == "gee")
    assert _flagged(res, lambda p: p["traj"].__setitem__("series", ["placebo" if s == "ctl" else s
                                                                     for s in p["traj"]["series"]]))
    pd_ = res.values["plot_data"]
    hi = pd_["held_names"].index("h")
    xi = pd_["held_names"].index("x")
    assert any("is not a level" in b for b in _flagged(res, lambda p: p["held"].__setitem__(hi, "zz")))
    other = next(lv for lv in pd_["held_levels"][hi] if lv != pd_["held"][hi])
    assert any("is not the level the prediction used" in b                                         # Y07
               for b in _flagged(res, lambda p: p["held"].__setitem__(hi, other)))
    shown = float(pd_["held"][xi])
    step = 10 ** (np.floor(np.log10(abs(shown))) - 3)
    assert _flagged(res, lambda p: p["held"].__setitem__(xi, f"{shown + step:.4g}"))               # one shown digit
    unchecked = copy.deepcopy(res)
    unchecked.values["plot_data"]["held"][xi] = "about 2"
    bad, done = std.verify_report(unchecked)
    assert "NOT checked: the held-at values" in done                                                 # Y08
    assert not any("held-at values" in d for d in done if not d.startswith("NOT"))


def test_aud17_02_factor_order_declared_for_older_results_and_y34_title(r_session, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    rng = np.random.default_rng(2)
    df = pd.DataFrame({"y": rng.normal(0, 1, 48).round(3), "A": np.repeat(["a1", "a2"], 24),
                       "B": np.tile(np.repeat(["b1", "b2"], 12), 2)})
    ds = _load(tmp_path, df, "fa.csv", cont=("y",))
    fa, _ = run_analysis(r_session, ds, BY_KEY["anova_factorial"], {"dependent": ["y"], "factors": ["A", "B"]}, {})
    old = copy.deepcopy(fa)
    del old.values["plot_data"]["factor_names"]
    _bad, done = std.verify_report(old)
    assert any(d.startswith("NOT checked: the factor order") for d in done)
    renamed = copy.deepcopy(fa)
    renamed.values["plot_data"]["factor_names"] = ["Alpha", "Beta"]
    assert "Alpha × Beta" in next(p for p in std.panels(renamed) if p["id"] == "cell_means")["title"]   # Y34


# ---- Y11 / Y21 / Y23 ----------------------------------------------------------------------------------------------------------
def test_aud17_y11_row_fingerprint_message(r_session, tmp_path):
    res, _ = _fit(r_session, tmp_path, "y11.csv", predictors=("g", "x"))
    bad = _flagged(res, lambda p: p["rownames"].__setitem__(0, "99999"))
    assert any("row fingerprint differs" in b for b in bad)


def test_aud17_y21_y23_plots_csv_labels(qtbot):
    from statexplore.gui.widgets.plot_view import PlotsDialog

    r = AnalysisResult(kind="lm", title="x", engine=EngineInfo("R", "x"), script="", inputs={}, status=Status.OK,
                       tables=[], n_used=1)
    dlg = PlotsDialog(r)
    qtbot.addWidget(dlg)
    dlg.panels = [{"id": "s", "type": "interaction", "title": "t", "categories": ["=c"],
                   "series": [{"name": "=s", "y": [1.0], "lo": [0.5], "hi": [1.5]}], "scale": "", "interval": ""},
                  {"id": "f", "type": "forest", "title": "t", "labels": ["@x", "-1"], "y": [1.0, 2.0], "lo": [0.5, 1.5],
                   "hi": [1.5, 2.5], "null": 0.0, "log": False, "scale": "", "interval": ""}]
    dlg.choice.addItem("s", "s")
    dlg.choice.addItem("f", "f")
    dlg.choice.setCurrentIndex(0)
    assert dlg.panel_csv().splitlines()[1].startswith("'=s,'=c,")                                    # Y21
    dlg.choice.setCurrentIndex(1)
    lines = dlg.panel_csv().splitlines()
    assert lines[1].startswith("'@x,") and lines[2].startswith("-1,")                                # Y23


# ---- AUD17-04 (P3) ------------------------------------------------------------------------------------------------------------
def test_aud17_04_only_plain_ascii_numbers_are_exempt():
    from statexplore.export.safe_text import neutralize

    for t in ("-inf", "+inf", "-nan", "-Infinity", "-1_000", "+1_0", "-1e309", "-١"):
        assert neutralize(t) == "'" + t, t
    for t in ("-1", "+2", "-1.5e3", "-.5", "+3."):
        assert neutralize(t) == t, t


# ---- AUD17-05 (P3): the level in the compare-mixed text; binary row wording -------------------------------------------------
def test_aud17_05_compare_mixed_level_and_binary_wording():
    side = Table("Fixed effects side by side", ["approach", "estimand", "term", "estimate", "ci_low", "ci_high",
                                                "ratio", "ratio_ci_low", "ratio_ci_high", "statistic_name", "statistic",
                                                "p"],
                 [["Mixed model (ML)", "conditional", "t", 0.4, 0.3, 0.5, None, None, None, "t", 8.0, 1e-6],
                  ["Mixed model (ML)", "conditional", "g", -0.547, None, None, 0.579, 0.4, 0.8, "z", -3.0, 0.003]])
    r = AnalysisResult(kind="approach_comparison", title="c", engine=EngineInfo("R", "x"), script="",
                       inputs={"options": {"conf": 0.9}}, status=Status.OK, tables=[side])
    rep = rp.render(r, "intermediate", "plain")
    assert "90% interval" in rep.sections["Interpretation"]
    assert "CI not available" not in rep.sections["Results"] and "estimated estimate" not in rep.sections["Results"]


def test_aud17_05_compare_mixed_records_the_level():
    from statexplore.analysis import compare_mixed as cm
    from statexplore.analysis.mixed import MixedSpec

    src = AnalysisResult(kind="mixed_model", title="s", engine=EngineInfo("R", "x"), script="",
                         inputs={"spec": MixedSpec("y", "id", "t", conf=0.9).to_dict()}, status=Status.OK)
    cmp = cm.summarize("c", src, [])
    assert cmp.inputs["options"]["conf"] == 0.9
