"""Corrections of the independent audits ALPHA3-AUD2 (AUD-A3 re-audit, C13 / C14, C43–C46) and ALPHA3-AUD3 (W1.03),
reports in docs/w1/. Each test reproduces the audited failure on the faulty code (red) and pins the correction.

Oracles: statsmodels / SciPy, a fresh Rscript regenerating bootstrap draws independently, hand-made data with a known
answer. Expected values are never taken from application output.
"""
from __future__ import annotations

from conftest import close_main_window  # noqa: E402

import math
import os
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.analysis.framework import AnalysisInputError
from statexplore.core.schema import Status
from w103_util import errors, load, run, tab

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
CONT = "continuous"


def _num(tmp_path, df, name="d.csv"):
    return load(tmp_path, df, {c: CONT for c in df.columns if pd.api.types.is_numeric_dtype(df[c])}, name)


# ============================================================================================ AUD2-01 .. AUD2-04 (GLMs)

@pytest.mark.parametrize("key", ["glm_poisson", "glm_quasipoisson"])
def test_aud2_01_large_counts_converge_without_false_warnings(r_session, tmp_path, key):
    import statsmodels.api as sm

    rng = np.random.default_rng(201)
    n = 1000
    x = rng.normal(size=n)
    g = rng.choice(list("abcde"), n)
    y = rng.poisson(np.exp(13 + 0.3 * x)).astype(float)          # counts ~ 4e5 (the audited configuration)
    df = pd.DataFrame({"y": y, "x": x, "g": g})
    res = run(r_session, load(tmp_path, df, {"y": CONT, "x": CONT}), key, {"dependent": ["y"], "predictors": ["x", "g"]})
    assert res.status is Status.OK, res.messages                  # no "did not converge"
    fit = tab(res, "Model fit")[0]
    assert fit["converged"] is True
    X = sm.add_constant(pd.DataFrame({"x": x} | {f"g{c}": (g == c) * 1.0 for c in "bcde"}))
    ref = sm.GLM(y, X, family=sm.families.Poisson()).fit(tol=1e-13)
    b = {r["term"]: r["B"] for r in tab(res, "Coefficients")}
    assert b["x"] == pytest.approx(ref.params["x"], rel=1e-9)


def test_aud2_01_nb2_ordinary_theta_runs_cleanly(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(202)
    x = rng.normal(size=1500)
    mu = np.exp(1.0 + 0.4 * x)
    y = rng.negative_binomial(20, 20 / (20 + mu)).astype(float)    # theta 20
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": y, "x": x})), "glm_nb2", {"dependent": ["y"], "predictors": ["x"]})
    assert res.status is Status.OK, res.messages                  # no "alternation limit reached"
    fit = tab(res, "Model fit")[0]
    ref = sm.NegativeBinomial(y, sm.add_constant(x), loglike_method="nb2").fit(disp=0, maxiter=200, tol=1e-12)
    assert 1 / fit["theta"] == pytest.approx(ref.params[-1], rel=1e-3)     # alpha (MASS default control)
    assert fit["log_likelihood"] == pytest.approx(ref.llf, rel=1e-8)


@pytest.mark.parametrize("cols", [("x", "x3"), ("g", "gb")])
def test_aud2_01_exact_aliasing_is_refused_with_the_designed_message(r_session, tmp_path, cols):
    rng = np.random.default_rng(203)
    n = 60
    x = rng.normal(size=n)
    g = rng.choice(["a", "b"], n)
    df = pd.DataFrame({"y": rng.poisson(3, n).astype(float), "x": x, "x3": 3 * x - 2, "g": g, "gb": (g == "b") * 1.0})
    res = run(r_session, load(tmp_path, df, {"y": CONT, "x": CONT, "x3": CONT, "gb": CONT}), "glm_poisson",
              {"dependent": ["y"], "predictors": list(cols)})
    assert res.status is Status.FAILED and "not identifiable (aliased" in errors(res), res.messages


def test_aud2_02_all_zero_count_level_is_refused(r_session, tmp_path):
    rng = np.random.default_rng(204)
    g = np.repeat(["a", "b", "c"], 20)
    y = np.where(g == "c", 0, rng.poisson(3, 60)).astype(float)
    with pytest.raises(AnalysisInputError, match="separate .* zero count"):     # exact LP check, before R (AUD5-01)
        run(r_session, load(tmp_path, pd.DataFrame({"y": y, "grp": g}), {"y": CONT}), "glm_poisson",
            {"dependent": ["y"], "predictors": ["grp"]})
    # AUD2-10 (names, not internal aliases) is covered by a failure that R itself reports:
    res = run(r_session, load(tmp_path, pd.DataFrame({"y": y + 1, "grp": g, "x": np.arange(60.0)}), {"y": CONT, "x": CONT},
                              "n.csv"), "glm_gamma", {"dependent": ["y"], "predictors": ["grp", "x"]}, {"interactions": "full"})
    assert "v00" not in errors(res)


def test_aud2_03_degenerate_dispersion_is_refused(r_session, tmp_path):
    x = np.arange(1.0, 7.0)
    perfect = pd.DataFrame({"y": 2.0 ** x, "x": x})                # log(y) exactly linear: Pearson X2 = 0
    res = run(r_session, _num(tmp_path, perfect), "glm_quasipoisson", {"dependent": ["y"], "predictors": ["x"]})
    assert res.status is Status.FAILED and "fits the data exactly" in errors(res), res.messages
    tiny = pd.DataFrame({"y": [1.2, 3.4, 2.2], "x": [0.0, 1.0, 2.5], "g": ["a", "b", "b"]})   # n = 3 parameters
    res2 = run(r_session, load(tmp_path, tiny, {"y": CONT, "x": CONT}, "t.csv"), "glm_gamma",
               {"dependent": ["y"], "predictors": ["x", "g"]})
    assert res2.status is Status.FAILED and "no residual degrees of freedom" in errors(res2), res2.messages


def test_aud2_04_nb2_at_the_boundary_on_pf009_count_poisson(r_session):
    from statexplore.core.importers import import_file

    ds = import_file(Path(__file__).parent / "fixtures" / "a3" / "PF009" / "SX003_Count_Regression.csv")
    for v in ("Intervention", "Workload", "ExposureDays", "Count_Poisson"):
        if ds.var(v).measure.value != CONT:
            ds.set_variable_field(v, "measure", CONT)
    res = run(r_session, ds, "glm_nb2", {"dependent": ["Count_Poisson"], "predictors": ["Intervention", "Workload"],
                                         "exposure": ["ExposureDays"]}, {"interactions": "two_way"})
    assert res.status is Status.FAILED and "Not estimable as NB2" in errors(res)   # no logLik below the Poisson limit


def test_aud2_08_glm_log10_p_is_direct_when_p_underflows(r_session, tmp_path):
    rng = np.random.default_rng(205)
    x = rng.normal(size=2000)
    y = rng.poisson(np.exp(1 + 1.5 * x)).astype(float)
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": y, "x": x})), "glm_poisson", {"dependent": ["y"], "predictors": ["x"]})
    r = next(r for r in tab(res, "Coefficients") if r["term"] == "x")
    z = r["z"]
    assert r["p"] == 0.0                                           # ordinary p underflows ...
    want = (math.log(2) + st.norm.logsf(abs(z))) / math.log(10)
    assert r["log10_p"] == pytest.approx(want, rel=1e-10) and r["log10_p"] < -320   # ... the log tail does not


@pytest.mark.parametrize("exposure,label", [(True, "rate"), (False, "Expected count")])
def test_aud2_08_prediction_labels_follow_the_exposure(r_session, tmp_path, exposure, label):
    rng = np.random.default_rng(206)
    x = rng.normal(size=80)
    e = rng.uniform(1, 5, 80)
    df = pd.DataFrame({"y": rng.poisson(np.exp(0.2 + 0.3 * x) * e).astype(float), "x": x, "e": e})
    vars_ = {"dependent": ["y"], "predictors": ["x"]} | ({"exposure": ["e"]} if exposure else {})
    res = run(r_session, _num(tmp_path, df), "glm_poisson", vars_)
    note = next(t.notes for t in res.tables if t.name == "Predicted means")
    assert label in note and (("per 1 unit of exposure" in note) == exposure)


# ============================================================================================ AUD2-05 / -06 (t-tests)

def test_aud2_05_hedges_g_is_not_reported_at_df_1(r_session, tmp_path):
    df = pd.DataFrame({"y": [3.1, 1.2, 2.0], "g": ["a", "b", "b"]})
    res = run(r_session, load(tmp_path, df, {"y": CONT}), "t_independent", {"dependent": ["y"], "group": ["g"]})
    e = {r["measure"]: r for r in tab(res, "Effect size")}
    sp = np.sqrt(((np.array([1.2, 2.0]) - 1.6) ** 2).sum() / 1)
    assert e["Cohen's d"]["estimate"] == pytest.approx((3.1 - 1.6) / sp, rel=1e-12)
    assert e["Hedges' g"]["estimate"] is None and e["Hedges' g"]["ci_low"] is None   # J(1) undefined, not 0


@pytest.mark.parametrize("values,mu", [([1.0, 2.5, 2.0, 3.5], 1e300), ([1e300, 1.1e300, 0.9e300, 1.05e300], 0.0)])
def test_aud2_06_values_beyond_double_precision_are_not_estimable(r_session, tmp_path, values, mu):
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": values})), "t_one_sample", {"dependent": ["y"]}, {"mu": mu})
    assert res.status is Status.FAILED and "Not estimable" in errors(res), res.messages


# ============================================================================================ AUD2-07 / -11 / -12

def test_aud2_07_withdrawn_code_is_not_in_xlsx_or_docx(r_session, tmp_path, monkeypatch):
    import dataclasses

    import openpyxl
    from docx import Document

    from statexplore.core import registry as reg
    from statexplore.core.project import Project
    from statexplore.export.exporters import export

    df = pd.DataFrame({"y": np.r_[np.arange(10.0), np.arange(10.0) + 2], "g": ["a"] * 10 + ["b"] * 10})
    ds = load(tmp_path, df, {"y": CONT})
    res = run(r_session, ds, "t_welch", {"dependent": ["y"], "group": ["g"]})
    proj = Project(ds)
    proj.add_result(res)
    caps = dict(reg.registry())
    caps["t_welch"] = dataclasses.replace(caps["t_welch"], operations=reg._ops(ordinary=True))
    monkeypatch.setattr(reg, "_REGISTRY", caps)
    out = export(proj, [res.id], tmp_path / "x", {"xlsx", "docx"}, include_history=False, include_data=False)
    wb = openpyxl.load_workbook(next(p for p in out if p.suffix == ".xlsx"))
    code_sheet = next(ws for ws in wb.worksheets if ws.title.endswith("code"))
    cells = [c.value for row in code_sheet.iter_rows() for c in row if c.value]
    assert not any("t.test" in str(v) for v in cells) and any("not exported" in str(v) for v in cells)
    text = "\n".join(p.text for p in Document(next(p for p in out if p.suffix == ".docx")).paragraphs)
    assert "t.test" not in text and "not exported" in text


def test_aud2_11_contrast_omission_is_stated_and_bootstrap_constant_wording(r_session, tmp_path):
    rng = np.random.default_rng(207)
    df = pd.DataFrame({"y": rng.normal(size=40), "x": rng.normal(size=40), "g": rng.choice(["a", "b", "c"], 40)})
    res = run(r_session, load(tmp_path, df, {"y": CONT, "x": CONT}), "lm_robust", {"dependent": ["y"], "predictors": ["x", "g"]},
              {"interactions": "two_way"})
    assert any("not reported for models with interactions" in n for n in res.values.get("notes", []))
    const = run(r_session, _num(tmp_path, pd.DataFrame({"y": [2.0] * 6}), "c.csv"), "boot_mean", {"dependent": ["y"]},
                {"boot_draws": 1000})
    assert const.status is Status.FAILED and "no variation" in errors(const)


def test_aud2_12_bootstrap_work_is_bounded(r_session, tmp_path):
    ds = _num(tmp_path, pd.DataFrame({"y": np.arange(5000.0)}))
    with pytest.raises(AnalysisInputError, match="work limit"):
        run(r_session, ds, "boot_mean", {"dependent": ["y"]}, {"boot_draws": 100000})


# ============================================================================================ AUD2-08 bootstrap oracles

def test_aud2_08_bootstrap_draws_regenerated_independently_in_fresh_r(r_session, tmp_path):
    """Catches resampling from the pooled sample (a spec negative control): a separate Rscript implements the declared
    algorithm (per draw: first group, then second group, sample.int) and must give bit-identical draws."""
    from statexplore.rbridge.locate import find_rscript

    a = [5.1, 4.2, 6.3, 5.5, 4.9, 5.8, 6.0]
    b = [7.4, 9.9, 6.1, 8.8, 12.0, 7.7, 9.1, 10.4, 8.2]
    df = pd.DataFrame({"y": a + b, "g": ["a"] * 7 + ["b"] * 9})
    res = run(r_session, load(tmp_path, df, {"y": CONT}), "boot_two_group", {"dependent": ["y"], "group": ["g"]},
              {"boot_draws": 1000, "seed": 11})
    code = ("set.seed(11, kind = 'Mersenne-Twister', normal.kind = 'Inversion', sample.kind = 'Rejection')\n"
            f"a <- c({', '.join(map(repr, a))}); b <- c({', '.join(map(repr, b))})\n"
            "s <- vapply(1:1000, function(i) mean(a[sample.int(7, 7, TRUE)]) - mean(b[sample.int(9, 9, TRUE)]), 0)\n"
            "cat(sprintf('%.17g', s), sep = '\\n')\n")
    (tmp_path / "o.R").write_text(code, encoding="utf-8")
    out = subprocess.run([str(find_rscript()), "--vanilla", "o.R"], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    want = [float(v) for v in out.stdout.split()]
    assert res.values["bootstrap_draws"] == want


def test_aud2_08_bca_strict_z0_and_its_refusal_with_frozen_draws(r_session, tmp_path):
    """z0 = qnorm(mean(theta* < theta)) with STRICT less-than (draws tied with the estimate are not counted), and BCa is
    refused when every draw is on one side. Frozen manifests make both cases deterministic (verification route)."""
    x = np.array([1.0, 2.0, 3.0, 4.0, 10.0])
    ds = _num(tmp_path, pd.DataFrame({"y": x}))
    ident = [[1, 2, 3, 4, 5]] * 40                                   # theta* == theta exactly
    low = [[1, 1, 2, 3, 4]] * 30 + [[2, 2, 3, 4, 4]] * 30           # below theta
    high = [[5, 5, 1, 2, 3]] * 50
    for name, rows in (("tied", ident + low + high), ("one_side", ident)):
        f = tmp_path / f"{name}.csv"
        f.write_text("\n".join(",".join(map(str, r)) for r in rows) + "\n", encoding="utf-8")
        from statexplore.analysis.builders import BY_KEY
        from statexplore.analysis.framework import run_analysis

        res, _ = run_analysis(r_session, ds, BY_KEY["boot_mean"], {"dependent": ["y"]}, {}, internal={"index_file": f.as_posix()})
        rows_ = {r["interval"]: r for r in tab(res, "Bootstrap confidence intervals")}
        star = np.array(res.values["bootstrap_draws"])
        if name == "one_side":
            assert rows_["BCa"]["status"] == "unavailable" and "undefined" in rows_["BCa"]["reason"]
        else:
            z0 = tab(res, "BCa parameters")[0]["z0"]
            assert z0 == pytest.approx(st.norm.ppf(np.mean(star < x.mean())), rel=1e-12)
            assert z0 != pytest.approx(st.norm.ppf(np.mean(star <= x.mean())), rel=1e-6)


# ============================================================================================ AUD3

def test_aud3_01_ordinal_sign_test_uses_the_reference_category(r_session, tmp_path):
    codes = [0, 1, 2, 2, 2, 3, 4, 3, 4, 2, 1, 3]                  # codes 0..4, reference code 2
    ds = load(tmp_path, pd.DataFrame({"y": codes}), {"y": "ordinal"})
    res = run(r_session, ds, "sign_one_sample", {"dependent": ["y"]}, {"mu": 2.0})
    pos = sum(c > 2 for c in codes)
    neg = sum(c < 2 for c in codes)
    want = st.binomtest(pos, pos + neg, 0.5).pvalue
    t = tab(res, "Sign test")[0]
    assert (t["positive"], t["negative"], t["zeros"]) == (pos, neg, codes.count(2))   # 4 / 3 here, not positions
    assert t["p"] == pytest.approx(want, rel=1e-12)
    assert any(t.name == "Ordinal category positions" for t in res.tables)        # AUD3-05 mapping stated
    assert next(r for r in res.tables if r.name == "Ordinal category positions").rows


def test_aud3_02_margin_entry_keeps_ten_decimals(qtbot):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    page = AnalysisBuilderPage(AppState())
    qtbot.addWidget(page)
    opts = {o.key: o for o in BY_KEY["equivalence_tost"].options}
    assert opts["lower"].decimals >= 10 and opts["upper"].decimals >= 10
    assert {o.key: o for o in BY_KEY["noninferiority"].options}["margin"].decimals >= 10


def test_aud3_03_control_characters_in_text_options_are_refused(r_session, tmp_path):
    ds = _num(tmp_path, pd.DataFrame({"y": [1.0, 2.0, 1.5, 2.2, 1.8]}))
    with pytest.raises(AnalysisInputError, match="control characters"):
        run(r_session, ds, "equivalence_tost", {"dependent": ["y"]},
            {"lower": -1.0, "upper": 1.0, "rationale": "prior study\x0bsee table"})
    ok = run(r_session, ds, "equivalence_tost", {"dependent": ["y"]},
             {"lower": -1.0, "upper": 1.0, "rationale": "prior study\nsee table\t2"})
    assert ok.status in (Status.OK, Status.WARNING)


def test_aud3_04_mcnemar_event_seen_only_at_the_second_measurement(r_session, tmp_path):
    first = ["no"] * 12
    second = ["yes"] * 5 + ["no"] * 7                                 # incidence: nobody had the event at baseline
    ds = load(tmp_path, pd.DataFrame({"pre": first, "post": second}))
    res = run(r_session, ds, "mcnemar", {"first": ["pre"], "second": ["post"]}, {"event": "yes"})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    r = tab(res, next(t.name for t in res.tables if "McNemar" in t.name))[0]
    assert (r["b"], r["c"]) == (0, 5)                                # b = event at first only, c = at second only
    assert r["p"] == pytest.approx(st.binomtest(0, 5, 0.5).pvalue, rel=1e-12)


@pytest.mark.parametrize("n,expect", [(49, "exact"), (50, "asymptotic")])
def test_aud3_08_auto_exact_threshold_is_pinned(r_session, tmp_path, n, expect):
    d = np.linspace(0.37, 9.1, n) * np.where(np.arange(n) % 3 == 0, -1, 1)    # untied, nonzero differences
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": d})), "wilcoxon_one_sample", {"dependent": ["y"]}, {"mu": 0.0})
    t = tab(res, res.tables[0].name)[0]
    method = " ".join(str(v) for v in t.values() if isinstance(v, str)).lower()
    assert expect in method and ("asymptotic" not in method if expect == "exact" else True)


# ============================================================================================ ALPHA3-AUD4A

def test_aud4a_01_zero_cell_only_refused_when_its_term_is_in_the_model(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(301)
    n = 240
    a = rng.choice(["a1", "a2"], n)
    b = rng.choice(["b1", "b2"], n)
    y = rng.poisson(3, n).astype(float)
    y[(a == "a2") & (b == "b2")] = 0                               # an empty A x B cell, every margin non-zero
    ds = load(tmp_path, pd.DataFrame({"y": y, "A": a, "B": b}), {"y": CONT})
    main = run(r_session, ds, "glm_poisson", {"dependent": ["y"], "predictors": ["A", "B"]})
    assert main.status in (Status.OK, Status.WARNING), main.messages            # finite MLE without A:B
    X = sm.add_constant(pd.DataFrame({"A": (a == "a2") * 1.0, "B": (b == "b2") * 1.0}))
    ref = sm.GLM(y, X, family=sm.families.Poisson()).fit(tol=1e-13)
    coef = {r["term"]: r["B"] for r in tab(main, "Coefficients")}
    assert coef["A=a2"] == pytest.approx(ref.params["A"], rel=1e-8)
    with pytest.raises(AnalysisInputError, match="separate"):
        run(r_session, ds, "glm_poisson", {"dependent": ["y"], "predictors": ["A", "B"]}, {"interactions": "two_way"})


def test_aud4a_02_10_nb2_large_mean_overdispersion_is_accepted(r_session, tmp_path):
    rng = np.random.default_rng(302)
    x = rng.normal(size=400)
    mu = 4e5 * np.exp(0.05 * x)
    theta = 1e6
    y = rng.negative_binomial(theta, theta / (theta + mu)).astype(float)
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": y, "x": x})), "glm_nb2", {"dependent": ["y"], "predictors": ["x"]})
    assert res.status in (Status.OK, Status.WARNING), res.messages              # gain over Poisson is large: not a boundary
    fit = tab(res, "Model fit")[0]
    assert 1e5 < fit["theta"] < 1e7
    eq = rng.poisson(3, 400).astype(float)                                       # equidispersed: still refused,
    r2 = run(r_session, _num(tmp_path, pd.DataFrame({"y": eq, "x": x}), "e.csv"), "glm_nb2", {"dependent": ["y"], "predictors": ["x"]})
    assert r2.status is Status.FAILED and "Not estimable as NB2" in errors(r2) and "-0.0" not in errors(r2)  # no impossible gain


def test_aud4a_03_bca_jackknife_is_linear_and_unchanged(r_session, tmp_path):
    x = np.random.default_rng(303).exponential(2.0, 3000)
    import time

    t0 = time.perf_counter()
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": x})), "boot_mean", {"dependent": ["y"]}, {"boot_draws": 1000})
    assert time.perf_counter() - t0 < 60
    star = np.array(res.values["bootstrap_draws"])
    jack = (x.sum() - x) / (len(x) - 1)
    d = jack.mean() - jack
    acc = np.sum(d ** 3) / (6 * np.sum(d ** 2) ** 1.5)
    assert tab(res, "BCa parameters")[0]["acceleration"] == pytest.approx(acc, rel=1e-9, abs=1e-15)
    assert star.size == 1000


def test_aud4a_04_text_coded_ordinal_reference_is_refused_cleanly(r_session, tmp_path):
    ds = load(tmp_path, pd.DataFrame({"y": ["low", "mid", "high", "mid", "low", "high", "mid"]}), {"y": "ordinal"})
    with pytest.raises(AnalysisInputError, match="categories are text"):
        run(r_session, ds, "sign_one_sample", {"dependent": ["y"]}, {"mu": 1.0})


def test_aud4a_06_labelled_ordinal_grouping_variable(r_session, tmp_path):
    rng = np.random.default_rng(306)
    df = pd.DataFrame({"y": rng.normal(size=40), "grp": ["low"] * 20 + ["high"] * 20})
    ds = load(tmp_path, df, {"y": CONT, "grp": "ordinal"})
    res = run(r_session, ds, "mann_whitney", {"dependent": ["y"], "group": ["grp"]})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert not any(t.name == "Ordinal category positions" for t in res.tables)   # the group is not ranked


def test_aud4a_08_failed_reduced_refit_keeps_the_analysis(r_session, tmp_path):
    rng = np.random.default_rng(44)                                              # the auditor's gamma_fail data
    n, shape = 50, 0.3
    x = rng.normal(size=n); z = rng.uniform(size=n); g = rng.choice(["a", "b", "c"], n)
    eta = 1.0 + 0.8 * x - 0.5 * z + 0.3 * (g == "b") + 1e-3 * (g == "c")
    y = np.maximum(rng.gamma(shape, np.exp(eta) / shape), 1e-300)
    ds = load(tmp_path, pd.DataFrame({"y": y, "x": x, "z": z, "g": g}), {"y": CONT, "x": CONT, "z": CONT})
    res = run(r_session, ds, "glm_gamma", {"dependent": ["y"], "predictors": ["x", "z", "g"]})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    rows = tab(res, "Term tests (deviance F)")
    assert all(r["status"] == "ok" or r["status"].startswith("not computable") for r in rows)


def test_aud4a_09_uncentred_full_rank_covariate_is_fitted(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(309)
    x = 1e6 + rng.normal(0, 1e-3, 300)
    y = rng.poisson(np.exp(1 + 300 * (x - 1e6))).astype(float)
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": y, "x": x})), "glm_poisson", {"dependent": ["y"], "predictors": ["x"]})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    ref = sm.GLM(y, sm.add_constant(x - 1e6), family=sm.families.Poisson()).fit(tol=1e-13)
    c = {r["term"]: r for r in tab(res, "Coefficients")}["x"]
    # R's native fit of the uncentred design (condition number ~1e18) is the reported estimate; it agrees with the
    # centred MLE to a small fraction of its standard error
    assert abs(c["B"] - ref.params[1]) < 0.05 * c["se"]
    assert all(r["link_se"] is not None for r in tab(res, "Predicted means"))


@pytest.mark.parametrize("bad", ["\ufffe", "\uffff", "\x85"])
def test_aud3_03_residual_xml_incompatible_characters(r_session, tmp_path, bad):
    ds = _num(tmp_path, pd.DataFrame({"y": [1.0, 2.0, 1.5, 2.2, 1.8]}))
    with pytest.raises(AnalysisInputError, match="control characters"):
        run(r_session, ds, "equivalence_tost", {"dependent": ["y"]}, {"lower": -1.0, "upper": 1.0, "rationale": f"a{bad}b"})


def test_aud4a_mutant_guards_gui_decimals_and_in_between_reference(r_session, tmp_path, qtbot):
    """N09: the margin WIDGET keeps 10 decimals; N08: a reference between two codes sits strictly between positions."""
    from PySide6.QtWidgets import QDoubleSpinBox

    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    from statexplore.core.project import Project

    page = AnalysisBuilderPage(AppState())
    qtbot.addWidget(page)
    page.state.set_project(Project(_num(tmp_path, pd.DataFrame({"y": [1.0, 2.0, 1.5, 2.2]}), "g.csv")))
    item = next(page.tree.topLevelItem(i).child(j) for i in range(page.tree.topLevelItemCount())
                for j in range(page.tree.topLevelItem(i).childCount())
                if page.tree.topLevelItem(i).child(j).data(0, 0x0100) == "equivalence_tost")
    page.tree.setCurrentItem(item)
    w = page.option_widgets["lower"]
    assert isinstance(w, QDoubleSpinBox) and w.decimals() >= 10
    codes = [0, 1, 1, 3, 3, 3, 0, 1, 3]                             # reference 2 lies between codes 1 and 3
    ds = load(tmp_path, pd.DataFrame({"y": codes}), {"y": "ordinal"})
    t = tab(run(r_session, ds, "sign_one_sample", {"dependent": ["y"]}, {"mu": 2.0}), "Sign test")[0]
    assert (t["positive"], t["negative"], t["zeros"]) == (4, 5, 0)


# ============================================================================================ ALPHA3-AUD5

def test_aud5_01_infinite_estimates_beyond_zero_sums_are_refused(r_session, tmp_path):
    """2 x 2 x 2 with zeros in two opposite cells and a two-way model: every two-way margin has positive counts, yet
    the MLE is infinite (the zero-sum check passed it). A numeric 0/1 indicator of all-zero counts likewise."""
    rng = np.random.default_rng(501)
    n = 400
    a, b, c = (rng.choice(["0", "1"], n) for _ in range(3))
    y = rng.poisson(3, n).astype(float)
    y[(a == "0") & (b == "0") & (c == "0")] = 0
    y[(a == "1") & (b == "1") & (c == "1")] = 0
    ds = load(tmp_path, pd.DataFrame({"y": y, "A": a, "B": b, "C": c}), {"y": CONT})
    from statexplore.analysis.glm import infinite_estimates

    full = infinite_estimates(ds, {"dependent": ["y"], "predictors": ["A", "B", "C"]}, {"interactions": "full"})
    assert full > 0                       # the three-way cells are empty: infinite under the full model
    with pytest.raises(AnalysisInputError, match="separate"):
        run(r_session, ds, "glm_poisson", {"dependent": ["y"], "predictors": ["A", "B", "C"]}, {"interactions": "full"})
    d = rng.integers(0, 2, n).astype(float)
    y2 = np.where(d == 1, 0.0, rng.poisson(3, n))
    ds2 = load(tmp_path, pd.DataFrame({"y": y2, "d": d}), {"y": CONT, "d": CONT}, "i.csv")
    with pytest.raises(AnalysisInputError, match="separate"):
        run(r_session, ds2, "glm_nb2", {"dependent": ["y"], "predictors": ["d"]})


def test_aud5_01_lp_check_never_refuses_finite_estimates(r_session, tmp_path):
    import statsmodels.api as sm

    from statexplore.analysis.glm import infinite_estimates

    rng = np.random.default_rng(502)
    for trial in range(5):
        n = 200
        g = rng.choice(["a", "b", "c"], n)
        x = rng.normal(size=n)
        y = rng.poisson(np.exp(-1 + 0.5 * x + (g == "b"))).astype(float)    # many zeros, finite MLE
        ds = load(tmp_path, pd.DataFrame({"y": y, "g": g, "x": x}), {"y": CONT, "x": CONT}, f"f{trial}.csv")
        assert infinite_estimates(ds, {"dependent": ["y"], "predictors": ["g", "x"]}, {"interactions": "two_way"}) == 0
        X = pd.get_dummies(pd.DataFrame({"g": g}), drop_first=True).astype(float).assign(x=x)
        ref = sm.GLM(y, sm.add_constant(X), family=sm.families.Poisson()).fit()
        assert np.all(np.abs(ref.params) < 20)


def test_aud5_02_nb2_reduced_boundary_row_keeps_the_analysis():
    """The term-test row for a reduced NB2 model at its boundary is a well-formed 8-column row (no stray column)."""
    import re

    from statexplore.analysis import glm

    src = Path(glm.__file__).read_text(encoding="utf-8")
    row = src[src.index("if (!is.finite(sx_r$SE.theta)) return(data.frame("):]
    row = row[:row.index('))"]')]
    assert len(re.findall(r"\b(term|df|LR_chi2|p|log10_p|reduced_log_likelihood|reduced_theta|status) =", row)) == 8
    assert '\\"not computable: the reduced NB2 model' in row or "not computable: the reduced NB2 model" in row


def test_aud5_03_two_proportions_minimal_n_is_exhaustive():
    from statexplore.design.power import DesignSpec, power, solve_n

    spec = DesignSpec("two_prop", 0.10, p0=0.01, ratio=0.17, alpha=0.2, target=0.5)   # the audited non-monotone case
    ss = solve_n(spec)
    first = next(n for n in range(4, 200) if power(spec, n) >= spec.target)
    assert ss.min_n == first == 10


def test_aud5_04_failed_backup_copy_leaves_no_partial_backup(tmp_path, monkeypatch):
    import shutil as _sh

    from statexplore.core import persistence
    from statexplore.core.project import Project
    from statexplore.core.schema import AnalysisResult, EngineInfo

    csv = tmp_path / "d.csv"
    pd.DataFrame({"y": [1.0, 2.0, 4.0]}).to_csv(csv, index=False)
    from statexplore.core.importers import import_file

    p = Project(import_file(csv))
    f = tmp_path / "p.sxp"
    for i in range(3):
        p.settings["i"] = i
        p.save(f, backups=2)
    before = [b.name for b in persistence.backups(f)]

    def broken_copy(src, dst, *a, **k):
        Path(dst).write_bytes(b"x" * 100)                  # partial write, then the disk fills
        raise OSError("disk full")

    monkeypatch.setattr(_sh, "copy2", broken_copy)
    p.settings["i"] = 9
    p.save(f, backups=2)                                    # the save itself still succeeds (backup is best effort)
    assert [b.name for b in persistence.backups(f)] == before
    assert not list(persistence.backup_dir(f).glob(".*partial"))


def test_aud5_05_08_recovery_dialog_robustness(tmp_path, monkeypatch, qtbot):
    import json

    from PySide6.QtWidgets import QMessageBox

    from statexplore.core import persistence
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow

    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "rec"))
    csv = tmp_path / "d.csv"
    pd.DataFrame({"y": [1.0, 2.0, 4.0]}).to_csv(csv, index=False)
    p = Project(import_file(csv))
    persistence.autosave(p, tmp_path / "x.sxp", "other")
    (info,) = (tmp_path / "rec").glob("*.json")
    meta = json.loads(info.read_text(encoding="utf-8"))
    meta.update(loaded_version="abc", original=123)
    info.write_text(json.dumps(meta), encoding="utf-8")
    w = MainWindow()
    qtbot.addWidget(w)
    persistence.autosave(p, tmp_path / "mine.sxp", w._session)          # this session's own copy is not offered
    assert [e["session"] for e in persistence.recoverable(exclude_session=w._session)] == ["other"]
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    w.recover_dialog()                                                   # malformed values: no exception
    assert w.state.project is not None and w.state.project.path is None
    close_main_window(w, qtbot)


def test_aud5_06_spearman_label_at_1290_and_1291(r_session, tmp_path):
    rng = np.random.default_rng(506)
    for n, want in ((1290, "AS 89 Edgeworth"), (1291, "asymptotic t")):
        x = rng.normal(size=n)
        df = pd.DataFrame({"x": x, "y": 0.05 * x + rng.normal(size=n)})
        res = run(r_session, _num(tmp_path, df, f"s{n}.csv"), "cor_pair", {"x": ["x"], "y": ["y"]}, {"method": "spearman"})
        assert tab(res, "Spearman correlation")[0]["p_method"].startswith(want), n


# ============================================================================================ ALPHA3-AUD6

def test_aud6_01_migration_backup_is_atomic(tmp_path, monkeypatch):
    import shutil as _sh

    from statexplore.core.project import Project

    f = tmp_path / "old.sxp"
    _sh.copy2(Path(__file__).parent / "fixtures" / "v1_0_project.sxp", f)
    original = f.read_bytes()
    p = Project.open(f)
    real = _sh.copy2

    def partial(src, dst, *a, **k):
        Path(dst).write_bytes(b"x" * 100)
        raise OSError("disk full")

    monkeypatch.setattr(_sh, "copy2", partial)
    with pytest.raises(OSError):
        p.save(f)
    assert not (tmp_path / "old.v1-backup.sxp").exists() and f.read_bytes() == original   # nothing half-written
    monkeypatch.setattr(_sh, "copy2", real)
    p.save(f)
    assert (tmp_path / "old.v1-backup.sxp").read_bytes() == original


def test_aud6_02_05_lp_runs_in_the_worker_and_after_input_validation(r_session, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import validate

    g = np.repeat(["a", "b"], 10)
    ds = load(tmp_path, pd.DataFrame({"y": np.where(g == "b", 0.0, 3.0), "g": g}), {"y": CONT})
    validate(BY_KEY["glm_poisson"], ds, {"dependent": ["y"], "predictors": ["g"]}, {})   # GUI pre-run check: no LP
    with pytest.raises(AnalysisInputError, match="separate"):
        run(r_session, ds, "glm_poisson", {"dependent": ["y"], "predictors": ["g"]})
    with pytest.raises(AnalysisInputError, match="separate"):                         # quasi-Poisson is checked too
        run(r_session, ds, "glm_quasipoisson", {"dependent": ["y"], "predictors": ["g"]})
    bad = load(tmp_path, pd.DataFrame({"y": np.where(g == "b", 0.0, -1.0), "g": g}), {"y": CONT}, "b.csv")
    res = run(r_session, bad, "glm_poisson", {"dependent": ["y"], "predictors": ["g"]})
    assert res.status is Status.FAILED and "Invalid outcome" in errors(res)            # the designed message, not the LP's


def test_aud6_mutant_two_way_model_with_one_empty_three_way_cell_is_fitted(r_session, tmp_path):
    rng = np.random.default_rng(601)
    n = 400
    a, b, c = (rng.choice(["0", "1"], n) for _ in range(3))
    y = rng.poisson(3, n).astype(float)
    y[(a == "1") & (b == "1") & (c == "1")] = 0                 # only a 3-way cell is empty: finite under two-way
    ds = load(tmp_path, pd.DataFrame({"y": y, "A": a, "B": b, "C": c}), {"y": CONT})
    res = run(r_session, ds, "glm_poisson", {"dependent": ["y"], "predictors": ["A", "B", "C"]}, {"interactions": "two_way"})
    assert res.status in (Status.OK, Status.WARNING), res.messages


def test_aud6_03_theta_limit_message_is_one_line():
    from statexplore.analysis import glm

    src = Path(glm.__file__).read_text(encoding="utf-8")
    block = src[src.index("if (isTRUE(sx_nb_limit))"):]
    block = block[:block.index('if family == "nb2" else []')]
    assert "paste0(" in block.split("\n")[0]                       # one check element, not three


def test_aud6_06_old_sidecar_without_version_still_gets_migration_backup(tmp_path, monkeypatch, qtbot):
    import json
    import shutil as _sh

    from PySide6.QtWidgets import QMessageBox

    from statexplore.core import persistence
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow

    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "rec"))
    f = tmp_path / "old.sxp"
    _sh.copy2(Path(__file__).parent / "fixtures" / "v1_0_project.sxp", f)
    original = f.read_bytes()
    persistence.autosave(Project.open(f), f, "crashed")
    (info,) = (tmp_path / "rec").glob("*.json")
    meta = json.loads(info.read_text(encoding="utf-8"))
    meta.pop("loaded_version")                                      # a sidecar written before f8ea89d
    info.write_text(json.dumps(meta), encoding="utf-8")
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    w.recover_dialog()
    assert w._save_to(f) and (tmp_path / "old.v1-backup.sxp").read_bytes() == original
    close_main_window(w, qtbot)


def test_aud6_07_one_letter_queries_keep_their_words(qtbot):
    from PySide6.QtCore import Qt

    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    page = AnalysisBuilderPage(AppState())
    qtbot.addWidget(page)
    total = sum(page.tree.topLevelItem(i).childCount() for i in range(page.tree.topLevelItemCount()))
    page.analysis_search.setText("η²")
    shown = sum(1 for i in range(page.tree.topLevelItemCount()) for j in range(page.tree.topLevelItem(i).childCount())
                if not page.tree.topLevelItem(i).isHidden() and not page.tree.topLevelItem(i).child(j).isHidden())
    assert shown < total


# ============================================================================================ ALPHA3-AUD7

def test_aud7_01_no_stale_verdict_after_measure_change_and_undo(r_session, tmp_path):
    """The auditor's sequence (ALPHA3-AUD7 test_aud7_e2e): x = 1 has only zero counts. As a NUMBER the slope is finite;
    as a CATEGORY level 1's coefficient is infinite. ordinal -> continuous -> run -> undo -> nominal -> run: a verdict
    cached on id / change count was reused at the same count and the infinite-MLE model ran with status OK."""
    x = np.repeat([1, 2, 3, 4], 10)
    rng = np.random.default_rng(7)
    y = rng.poisson(4, 40).astype(float)
    y[x == 1] = 0
    y[np.where(x == 3)[0][:2]] = 0
    y[np.where(x == 4)[0][:2]] = 0
    ds = load(tmp_path, pd.DataFrame({"y": y, "x": x}), {"y": CONT, "x": "ordinal"})
    vars_ = {"dependent": ["y"], "predictors": ["x"]}
    ds.set_variable_field("x", "measure", "continuous")
    assert run(r_session, ds, "glm_poisson", vars_).status in (Status.OK, Status.WARNING)
    ds.undo()
    ds.set_variable_field("x", "measure", "nominal")
    with pytest.raises(AnalysisInputError, match="separate"):
        run(r_session, ds, "glm_poisson", vars_)


def test_aud7_02_recovery_listing_never_fails_and_never_deletes_live_copies(tmp_path, monkeypatch, qtbot):
    import json
    import os as _os

    from PySide6.QtWidgets import QMessageBox

    from statexplore.core import persistence
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow

    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "rec"))
    csv = tmp_path / "d.csv"
    pd.DataFrame({"y": [1.0, 2.0, 4.0]}).to_csv(csv, index=False)
    p = Project(import_file(csv))
    persistence.autosave(p, tmp_path / "a.sxp", "s1")
    persistence.autosave(p, tmp_path / "b.sxp", "s2")
    infos = sorted((tmp_path / "rec").glob("*.json"))
    for info, pid in zip(infos, (2 ** 40, _os.getppid())):          # absurd pid; a live (parent) process
        meta = json.loads(info.read_text(encoding="utf-8"))
        meta["pid"] = pid
        info.write_text(json.dumps(meta), encoding="utf-8")
    entries = persistence.recoverable()
    assert len(entries) == 2 and sum(e["possibly_live"] for e in entries) == 1
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    w.recover_dialog()                                                # "No" deletes only the copy of a dead session
    left = persistence.recoverable()
    assert len(left) == 1 and left[0]["possibly_live"]
    close_main_window(w, qtbot)


def test_aud7_03_eta_queries_find_effect_size_analyses(qtbot):
    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    page = AnalysisBuilderPage(AppState())
    qtbot.addWidget(page)
    page.analysis_search.setText("η² anova")
    shown = sum(1 for i in range(page.tree.topLevelItemCount()) for j in range(page.tree.topLevelItem(i).childCount())
                if not page.tree.topLevelItem(i).isHidden() and not page.tree.topLevelItem(i).child(j).isHidden())
    assert shown > 0


# ============================================================================================ ALPHA3-AUD8

def _aud8_frame():
    x = np.repeat([1, 2, 3, 4], 10)
    rng = np.random.default_rng(7)
    y = rng.poisson(4, 40).astype(float)
    y[x == 1] = 0
    y[np.where(x == 3)[0][:2]] = 0
    y[np.where(x == 4)[0][:2]] = 0
    return pd.DataFrame({"y": y, "x": x, "g": np.tile(["a", "b"], 20), "k": np.where(x == 1, "drop", "keep")})


@pytest.mark.parametrize("key", ["glm_poisson", "glm_quasipoisson"])
@pytest.mark.parametrize("first,second,second_infinite", [("k", "g", True), ("g", "k", False)])
def test_aud8_04_no_stale_verdict_after_filter_swap_and_undo(r_session, tmp_path, key, first, second,
                                                             second_infinite):
    """The auditor's filter-swap sequence (AUD8 M03): x nominal; filter -> run -> undo -> another filter -> run. The
    change and filter counts are equal at both runs; only the filter's content differs. Keeping k = "keep" drops the
    all-zero level x = 1 (finite); keeping g = "a" keeps it (infinite)."""
    from statexplore.core.derive import FilterSpec

    flt = {"k": FilterSpec("k", "in", ["keep"]), "g": FilterSpec("g", "in", ["a"])}
    vars_ = {"dependent": ["y"], "predictors": ["x"]}
    ds = load(tmp_path, _aud8_frame(), {"y": CONT, "x": "nominal"})

    def outcome():
        try:
            return run(r_session, ds, key, vars_).status
        except AnalysisInputError:
            return "REFUSED"

    ds.add_filter(flt[first])
    assert (outcome() == "REFUSED") == (not second_infinite)
    ds.undo()
    ds.add_filter(flt[second])
    assert (outcome() == "REFUSED") == second_infinite


def test_aud8_01_02_a_live_windows_copy_survives_recovery_save_and_autosave(tmp_path, monkeypatch, qtbot):
    import json
    import os as _os

    from PySide6.QtWidgets import QMessageBox

    from statexplore.core import persistence
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow

    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "rec"))
    csv = tmp_path / "d.csv"
    pd.DataFrame({"y": [1.0, 2.0, 4.0]}).to_csv(csv, index=False)
    persistence.autosave(Project(import_file(csv)), tmp_path / "other.sxp", "other-live")
    (info,) = (tmp_path / "rec").glob("*.json")
    meta = json.loads(info.read_text(encoding="utf-8"))
    assert meta["pid"] == _os.getpid()                               # AUD8-04 / N18: the sidecar records the pid
    meta["pid"] = _os.getppid()                                       # a live process other than this one
    info.write_text(json.dumps(meta), encoding="utf-8")
    w = MainWindow()
    qtbot.addWidget(w)
    w.statusBar().clearMessage()
    w._announce_recovery()                                            # AUD8-02: not "an earlier session"
    assert "earlier session" not in w.statusBar().currentMessage()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    w.recover_dialog()
    assert w.state.project is not None and w.state.dirty
    w._autosave()                                                     # AUD8-01: adopting must not delete it
    assert w._save_to(tmp_path / "mine.sxp")
    assert [e["session"] for e in persistence.recoverable(exclude_session=w._session)] == ["other-live"]
    close_main_window(w, qtbot)


@pytest.mark.parametrize("query", ["η²", "η2", "eta", "eta squared", "eta²", "eta2", "partial η²", "ω", "ω²", "omega",
                                   "omega squared"])
def test_aud8_03_effect_size_spellings_find_exactly_the_anova_family(qtbot, query):
    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    page = AnalysisBuilderPage(AppState())
    qtbot.addWidget(page)
    page.analysis_search.setText(query)
    shown = {page.tree.topLevelItem(i).child(j).data(0, 0x0100) for i in range(page.tree.topLevelItemCount())
             for j in range(page.tree.topLevelItem(i).childCount())
             if not page.tree.topLevelItem(i).isHidden() and not page.tree.topLevelItem(i).child(j).isHidden()}
    anova = {"anova_oneway", "anova_welch", "anova_factorial", "anova_rm", "anova_mixed", "ancova"}
    # v1.6.0 successor rule (docs/v1.6.0/WS_FREEZE_NOTES.md section 5): the plain word "omega" now also names McDonald's
    # omega reliability routes (rel_omega, rel_omega_h, rel_ordinal); every ANOVA-family member must still be found and
    # nothing else; every other spelling (incl. "ω", "ω²", "omega squared") stays exactly the ANOVA family
    extra = {"rel_omega", "rel_omega_h", "rel_ordinal"} if query == "omega" else set()
    assert shown == anova | extra


@pytest.mark.parametrize("query", ["χ²", "chi²", "chi"])
def test_aud8_03_chi_square_spellings(qtbot, query):
    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage
    from statexplore.gui.state import AppState

    page = AnalysisBuilderPage(AppState())
    qtbot.addWidget(page)
    page.analysis_search.setText(query)
    shown = {page.tree.topLevelItem(i).child(j).data(0, 0x0100) for i in range(page.tree.topLevelItemCount())
             for j in range(page.tree.topLevelItem(i).childCount())
             if not page.tree.topLevelItem(i).isHidden() and not page.tree.topLevelItem(i).child(j).isHidden()}
    assert shown == {"assoc_table", "gof_chisq"}
