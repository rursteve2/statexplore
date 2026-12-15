"""Alpha.5 corrective release, workstream D (teaching, reporting, research design, effect sizes, longitudinal time).

Every correction has a red/green test named after its finding ID. Statistical numbers are checked against an
independent oracle (SciPy / statsmodels in this process, or a fresh R script); report text is checked by reading the
rendered sections, formatted with the display rule (reporting.fmt_number / fmt_p_text).
"""
from __future__ import annotations

import math
import os
import re
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.analysis import reporting as rep  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


# ---------------------------------------------------------------------------------------------------- helpers

def _load(tmp_path, df, name="d.csv", measures=None):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    for v, m in (measures or {}).items():
        ds.set_variable_field(v, "measure", m)
    return ds


def _run(r_session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


def _all_text(res, ds=None):
    """Every section of every level and style (the report must render for all of them)."""
    out = {}
    for level in rep.LEVELS:
        for style in rep.STYLES:
            out[level, style] = rep.render(res, level, style, dataset=ds)
    return out


def _bare(res_kind="t_one_sample", tables=(), inputs=None, status=Status.OK, values=None, n_used=10):
    r = AnalysisResult(kind=res_kind, title="t", engine=EngineInfo(engine="R", version="R 4.x"), script="",
                       inputs=inputs if inputs is not None else {}, status=status)
    r.tables.extend(tables)
    r.n_used = n_used
    r.values.update(values or {})
    return r


# ============================================================================================ EXT-A3-05

@pytest.fixture(scope="module")
def three_groups():
    rng = np.random.default_rng(20261203)
    return pd.DataFrame({"y": np.r_[rng.normal(10, 2, 20), rng.normal(11, 3, 25), rng.normal(13, 1, 18)].round(4),
                         "g": ["low"] * 20 + ["mid"] * 25 + ["high"] * 18})


@pytest.mark.r
def test_EXT_A3_05_welch_pairwise_report_names_both_groups_direction_and_multiplicity(r_session, tmp_path,
                                                                                       three_groups):
    df = three_groups
    ds = _load(tmp_path, df)
    res = _run(r_session, ds, "anova_welch", {"adjust": "holm"}, dependent="y", factor="g")
    pw = next(t for t in res.tables if t.name == "Pairwise Welch t-tests")
    rows = [dict(zip(pw.columns, r)) for r in pw.rows]
    # independent oracle: SciPy Welch t for each stored pair (first minus second), Holm over the family
    raw = []
    for r in rows:
        a, b = df.y[df.g == r["first"]].to_numpy(), df.y[df.g == r["second"]].to_numpy()
        tt = st.ttest_ind(a, b, equal_var=False)
        ci = tt.confidence_interval(0.95)
        assert r["difference"] == pytest.approx(a.mean() - b.mean(), rel=1e-10)
        assert (r["ci_low"], r["ci_high"]) == pytest.approx((ci.low, ci.high), rel=1e-8)
        raw.append(tt.pvalue)
    order = np.argsort(raw)
    holm = np.empty(len(raw))
    run_max = 0.0
    for i, j in enumerate(order):
        run_max = max(run_max, min(1.0, (len(raw) - i) * raw[j]))
        holm[j] = run_max
    for r, h in zip(rows, holm):
        assert r["p_adjusted"] == pytest.approx(h, rel=1e-8)
    for (level, style), report in _all_text(res, ds).items():
        results, interp = report.sections["Results"], report.sections["Interpretation"]
        assert not re.search(r"(?<!\()Pairwise Welch t-tests:", results)         # never an unnamed row
        for r, h in zip(rows if level != "beginner" else rows[:2], holm):   # beginner: the first rows only
            name = f"{r['first']} minus {r['second']} (Pairwise Welch t-tests)"
            assert name in results and rep.fmt_number(r["difference"]) in results, (level, style, name)
            assert rep.fmt_p_text(h).replace("p = ", "") in results
        assert "3 comparisons form one family" in results and "adjusted by holm" in results
        assert "per-comparison (unadjusted)" in results
        if level != "beginner":
            assert "per-comparison (unadjusted) interval; the adjusted p" in interp
    # 'none': the report must not claim an adjustment
    res2 = _run(r_session, ds, "anova_welch", {"adjust": "none"}, dependent="y", factor="g")
    txt = rep.render(res2, "intermediate", "apa", dataset=ds).sections["Results"]
    assert "NOT adjusted for multiplicity" in txt and "adjusted by none" not in txt


# ============================================================================================ EXT-A4-08

def _survey_tables():
    return [Table("Survey design", ["rows_analysed", "PSUs", "strata", "design_df"], [[120, 20, 5, 15]]),
            Table("Weighted means", ["variable", "mean", "se", "ci_low", "ci_high"], [["y", 2.1, 0.1, 1.9, 2.3]],
                  notes="Taylor linearization.")]


@pytest.mark.parametrize("variables", [
    ["y", "x"],                                              # current survey results store a list of names
    [{"name": "y"}, {"name": "x", "label": "X"}],            # list of variable records
    {"outcome": "y", "variables": ["x"]},                    # role -> single name
    "y",                                                     # one name
    None,                                                    # not recorded
])
def test_EXT_A4_08_survey_reports_with_list_form_variables_render_every_level_and_style(variables):
    inputs = {"design": {"weight": "w", "psu": "psu", "strata": "stratum", "lonely_psu": "fail",
                         "replicate_weights": []}, "analysis": "mean", "variables": variables, "outcome": None,
              "filters": ["age >= 18"]}
    res = _bare("survey", _survey_tables(), inputs=inputs, values={"n_excluded": [3]}, n_used=[117])
    for (level, style), report in _all_text(res).items():
        assert report.sections["Results"] and report.sections["Methods"]
        if variables:
            assert "y" in report.sections["Methods"]
        assert "Declared survey design: weight = w; psu = psu; strata = stratum" in report.sections["Methods"]
        assert "3 rows excluded" in report.sections["Methods"] and "117" in report.sections["Methods"]


@pytest.mark.r
def test_EXT_A4_08_current_survey_results_render_every_level_and_style(r_session, tmp_path):
    from statexplore.analysis import survey as S

    rng = np.random.default_rng(8)
    rows = []
    for h in range(1, 4):
        for c in range(1, 4):
            for _ in range(10):
                x = rng.normal()
                rows.append((h, h * 10 + c, rng.uniform(0.5, 3), x, 1 + 0.4 * x + rng.normal(), rng.integers(0, 2),
                             rng.choice(["a", "b", "c"])))
    df = pd.DataFrame(rows, columns=["stratum", "psu", "w", "x", "y", "g", "cat"])
    ds = _load(tmp_path, df, measures={"g": "nominal", "cat": "nominal", "stratum": "nominal", "psu": "nominal"})
    D = S.SurveyDesign(weight="w", psu="psu", strata="stratum")
    for kind, variables, outcome in (("mean", ["y", "x"], None), ("proportion", ["cat"], None),
                                     ("crosstab", ["cat", "g"], None), ("linear", ["y", "x"], "y"),
                                     ("logistic", ["g", "x"], "g")):
        res, _ = S.run(r_session, ds, D, kind, variables, outcome)
        assert res.status in (Status.OK, Status.WARNING), (kind, res.messages)
        assert isinstance(res.inputs["variables"], list)                 # the list form that crashed the report
        for (level, style), report in _all_text(res, ds).items():
            assert report.sections["Methods"] and report.sections["Results"], (kind, level, style)
            assert "Declared survey design" in report.sections["Methods"]


# ------------------------------------------------------------------- every level x style for every result kind

WIDE_SLOTS = {
    "t_one_sample": dict(dependent="y"), "t_independent": dict(dependent="y", group="g2"),
    "t_welch": dict(dependent="y", group="g2"), "t_paired": dict(first="y", second="y2"),
    "cor_pair": dict(x="x", y="y"), "cor_partial": dict(x="x", y="y", controls=["x2"]),
    "cor_matrix": dict(variables=["x", "y", "x2"]), "anova_oneway": dict(dependent="y", factors="g3"),
    "anova_welch": dict(dependent="y", factor="g3"), "anova_factorial": dict(dependent="y", factors=["g3", "g2"]),
    "ancova": dict(dependent="y", factors="g3", covariates="x"), "lm": dict(dependent="y", predictors=["x", "g3"]),
    "lm_hierarchical": dict(dependent="y", block1="x", block2="g3"), "logistic": dict(dependent="b", predictors="x"),
    "ordinal_reg": dict(dependent="ord", predictors="x"), "likert_sensitivity": dict(dependent="ord", predictors="x"),
    "multinom_reg": dict(dependent="g3", predictors="x"), "assoc_table": dict(row="g3", col="b"),
    "assoc_2x2": dict(outcome="b", group="g2"), "mediation": dict(x="x", mediator="x2", dependent="y"),
    "alpha": dict(items=["i1", "i2", "i3"]), "glm_poisson": dict(dependent="count", predictors="x"),
    "glm_nb2": dict(dependent="count", predictors="x"), "glm_quasipoisson": dict(dependent="count", predictors="x"),
    "glm_gamma": dict(dependent="y", predictors="x"), "lm_robust": dict(dependent="y", predictors="x"),
    "boot_mean": dict(dependent="y"), "boot_paired": dict(first="y", second="y2"),
    "boot_two_group": dict(dependent="y", group="g2"), "equivalence_tost": dict(first="y", second="y2"),
    "noninferiority": dict(first="y", second="y2"), "prop_one": dict(outcome="b"), "binom_exact": dict(outcome="b"),
    "prop_two": dict(outcome="b", group="g2"), "gof_chisq": dict(variable="g3"), "mcnemar": dict(first="b", second="b2"),
    "cochran_q": dict(conditions=["b", "b2", "b3"]), "sign_one_sample": dict(dependent="y"),
    "sign_paired": dict(first="y", second="y2"), "wilcoxon_one_sample": dict(dependent="y"),
    "wilcoxon_paired": dict(first="y", second="y2"), "mann_whitney": dict(dependent="y", group="g2"),
    "kruskal_wallis": dict(dependent="y", group="g3"), "friedman": dict(conditions=["y", "y2", "x2"]),
    "ks_two_sample": dict(dependent="y", group="g2"), "dunn": dict(dependent="y", group="g3"),
    "pairwise_wilcoxon": dict(dependent="y", group="g3"),
}
LONG_SLOTS = {"anova_rm": dict(dependent="y", id="id", within="cond"),
              "anova_mixed": dict(dependent="y", id="id", within="cond", between="grp")}


def _options(ds, key):
    lv = lambda v, i: ds.levels(v)[i]  # noqa: E731
    table = {"logistic": lambda: {"event": lv("b", 1)}, "multinom_reg": lambda: {"reference": lv("g3", 0)},
             "assoc_2x2": lambda: {"event": lv("b", 1), "outcome_ref": lv("b", 0), "exposed": lv("g2", 0),
                                   "comparison": lv("g2", 1)},
             "equivalence_tost": lambda: {"design": "paired", "lower": -1.0, "upper": 1.0},
             "noninferiority": lambda: {"design": "paired", "margin": -1.0, "direction": "higher_better"},
             "prop_one": lambda: {"event": lv("b", 1)}, "binom_exact": lambda: {"event": lv("b", 1)},
             "prop_two": lambda: {"event": lv("b", 1), "group1": lv("g2", 0), "group2": lv("g2", 1)},
             "mcnemar": lambda: {"event": lv("b", 1)}, "cochran_q": lambda: {"event": lv("b", 1)},
             "mann_whitney": lambda: {"group1": lv("g2", 0), "group2": lv("g2", 1)},
             "ks_two_sample": lambda: {"group1": lv("g2", 0), "group2": lv("g2", 1)},
             "boot_mean": lambda: {"boot_draws": 1000}, "boot_paired": lambda: {"boot_draws": 1000},
             "boot_two_group": lambda: {"boot_draws": 1000}, "mediation": lambda: {"boot": 200}}
    return table[key]() if key in table else {}


def _check_report(res, ds, key):
    for (level, style), report in _all_text(res, ds).items():
        body = report.text()
        for k in rep.REPORT_SECTIONS:
            assert report.sections.get(k, "").strip(), (key, level, style, k)
        assert "None" not in body.replace("None (", ""), (key, level, style)
        assert not re.search(r"\bnan\b", body), (key, level, style)


@pytest.mark.r
def test_EXT_A4_08_every_level_and_style_renders_for_every_analysis_kind(r_session, tmp_path):
    from statexplore.analysis.builders import BY_KEY

    rng = np.random.default_rng(31)
    n = 90
    x = rng.normal(0, 1, n)
    df = pd.DataFrame({"y": (10 + x + rng.normal(0, 1.5, n)).round(4), "y2": (9.6 + x + rng.normal(0, 1.5, n)).round(4),
                       "x": x.round(4), "x2": rng.normal(0, 1, n).round(4),
                       "count": rng.poisson(np.exp(0.5 + 0.3 * x)), "g2": rng.choice(["ctl", "trt"], n),
                       "g3": rng.choice(["a", "b", "c"], n), "b": rng.choice(["no", "yes"], n),
                       "b2": rng.choice(["no", "yes"], n), "b3": rng.choice(["no", "yes"], n),
                       "ord": rng.integers(1, 5, n), "i1": rng.integers(1, 6, n), "i2": rng.integers(1, 6, n),
                       "i3": rng.integers(1, 6, n)})
    ds = _load(tmp_path, df, measures={"ord": "ordinal"})
    long = pd.DataFrame({"id": np.repeat(np.arange(1, 21), 3), "cond": np.tile(["t1", "t2", "t3"], 20),
                         "grp": np.repeat(rng.choice(["p", "q"], 20), 3)})
    long["y"] = (rng.normal(0, 1, 20).repeat(3) + np.tile([0, 0.5, 1.0], 20) + rng.normal(0, 0.7, 60)).round(4)
    dl = _load(tmp_path, long, name="long.csv", measures={"id": "nominal"})
    # v1.6.0 (integration round 2, docs/v1.6.0/WS_IFIX_NOTES.md): the slot inventory is the HISTORICAL inherited subset
    # (every analysis key not registered by a v1.6.0 extension module); every v1.6.0 kind is rendered at every level and
    # style by tests/test_v160_ifix_report.py::test_EXT_A4_08_v160_every_level_and_style_renders_for_every_v160_kind.
    from statexplore import extensions as _ext

    added = {sp.key for _m, specs in _ext._values("ANALYSIS_SPECS") for sp in specs}
    inherited = [k for k in BY_KEY if k not in added]
    assert set(WIDE_SLOTS) | set(LONG_SLOTS) == set(inherited), set(inherited) ^ (set(WIDE_SLOTS) | set(LONG_SLOTS))
    for key in inherited:
        d = dl if key in LONG_SLOTS else ds
        vars_ = (LONG_SLOTS | WIDE_SLOTS)[key]
        res = _run(r_session, d, key, _options(d, key), **vars_)
        _check_report(res, d, key)
    # a failed result renders at every level / style with the reason and no number
    failed = _bare("t_welch", (), inputs={"variables": {"dependent": ["y"]}}, status=Status.FAILED)
    failed.messages.append("Not estimable: zero variance.")
    for report in _all_text(failed).values():
        assert "did not complete" in report.sections["Results"] and "zero variance" in report.sections["Limitations"]


# ============================================================================================ EXT-A4-09

def _tost_oracle(d, lo, hi, alpha):
    n = len(d)
    est, se, df_ = d.mean(), d.std(ddof=1) / math.sqrt(n), n - 1
    pl = st.t.sf((est - lo) / se, df_)
    pu = st.t.cdf((est - hi) / se, df_)
    q = st.t.ppf(1 - alpha, df_)
    return est, se, pl, pu, (est - q * se, est + q * se)


@pytest.mark.r
@pytest.mark.parametrize("below,above,equivalent", [(0.05, 1.5, False), (1.5, 1.5, True)])
def test_EXT_A4_09_tost_results_state_margins_both_tests_max_p_matching_ci_and_conclusion(r_session, tmp_path, below,
                                                                                          above, equivalent):
    rng = np.random.default_rng(9)
    df = pd.DataFrame({"a": rng.normal(10, 2, 60).round(4)})
    df["b"] = (df.a - 0.7 + rng.normal(0, 2.5, 60)).round(4)
    ds = _load(tmp_path, df)
    d0 = float((df.a - df.b).mean())
    lo, hi = round(d0 - below, 3), round(d0 + above, 3)
    res = _run(r_session, ds, "equivalence_tost", {"design": "paired", "lower": lo, "upper": hi, "alpha": 0.05},
               first="a", second="b")
    est, se, pl, pu, ci = _tost_oracle((df.a - df.b).to_numpy(), lo, hi, 0.05)
    assert bool(max(pl, pu) < 0.05) is equivalent
    for (level, style), report in _all_text(res, ds).items():
        r, i = report.sections["Results"], report.sections["Interpretation"]
        assert f"L = {rep.fmt_number(lo)} and U = {rep.fmt_number(hi)}" in r
        assert rep.fmt_p_text(pl).replace("p ", "p_lower ", 1) in r and rep.fmt_p_text(pu).replace("p ", "p_upper ", 1) in r
        assert f"TOST p = max(p_lower, p_upper): {rep.fmt_p_text(max(pl, pu))}" in r
        assert f"90% CI [{rep.fmt_number(ci[0])}, {rep.fmt_number(ci[1])}]" in r
        assert rep.fmt_number(est) in r and rep.fmt_number(se) in r
        assert ("Conclusion: equivalence demonstrated" in r) is equivalent
        assert "context only and NOT an equivalence test" in r
        assert ("shown to lie within the prespecified margins" in i) is equivalent
        assert ("Equivalence was not demonstrated" in i) is (not equivalent)
        assert "neither establishes nor refutes equivalence" in i
        # the conventional test is never the headline, and no "includes the null value 0" reading of the TOST CI
        assert r.index("Equivalence test (TOST)") < r.index("Conventional two-sided test")
        assert "includes the null value 0" not in i


@pytest.mark.r
def test_EXT_A4_09_noninferiority_results_state_margin_direction_bound_and_conclusion(r_session, tmp_path):
    rng = np.random.default_rng(10)
    df = pd.DataFrame({"a": rng.normal(10, 2, 50).round(4)})
    df["b"] = (df.a + rng.normal(0, 2, 50)).round(4)
    ds = _load(tmp_path, df)
    res = _run(r_session, ds, "noninferiority", {"design": "paired", "margin": -1.0, "direction": "higher_better"},
               first="a", second="b")
    d = (df.a - df.b).to_numpy()
    n = len(d)
    est, se = d.mean(), d.std(ddof=1) / math.sqrt(n)
    p = st.t.sf((est + 1.0) / se, n - 1)
    bound = est - st.t.ppf(0.95, n - 1) * se
    for (level, style), report in _all_text(res, ds).items():
        r = report.sections["Results"]
        assert "margin M = -1" in r and "higher is better" in r
        assert rep.fmt_p_text(p) in r and f"one-sided lower 95% bound = {rep.fmt_number(bound)}" in r
        assert ("Conclusion: noninferiority demonstrated" in r) is bool(p < 0.05)
        assert "reject (" not in r                                    # the decision code is not a row label


# ============================================================================================ EXT-A4-12

@pytest.mark.r
@pytest.mark.parametrize("alt", ["greater", "less"])
def test_EXT_A4_12_one_sided_bounds_direction_and_level_in_every_style(r_session, tmp_path, alt):
    rng = np.random.default_rng(12)
    df = pd.DataFrame({"y": rng.normal(10, 2, 40).round(4), "ev": rng.choice(["no", "yes"], 40)})
    ds = _load(tmp_path, df)
    res = _run(r_session, ds, "t_one_sample", {"mu": 9.5, "alternative": alt, "conf": 0.9}, dependent="y")
    ci = st.ttest_1samp(df.y, 9.5, alternative=alt).confidence_interval(0.9)
    finite = ci.low if alt == "greater" else ci.high
    assert math.isinf(ci.high if alt == "greater" else ci.low)
    shown = rep.fmt_number(finite)
    inf = "∞" if alt == "greater" else "−∞"
    for (level, style), report in _all_text(res, ds).items():
        r = report.sections["Results"]
        assert shown in r and "no interval is available" not in r, (level, style)
        assert "90%" in r and "one-sided" in r and (f"'{alt}'" in r or f"alternative: {alt}" in r), (level, style)
        if style != "plain":
            assert inf in r
        else:
            assert ("upward" if alt == "greater" else "up to") in r
        # the effect-size intervals beside a one-sided test are labelled two-sided
        assert "two-sided" in r
    ev = ds.levels("ev")[1]
    res2 = _run(r_session, ds, "binom_exact", {"event": ev, "p0": 0.4, "alternative": alt}, outcome="ev")
    k = int((df.ev == "yes").sum())
    bt = st.binomtest(k, 40, 0.4, alternative=alt).proportion_ci(0.95, method="exact")
    for style in rep.STYLES:
        r = rep.render(res2, "intermediate", style, dataset=ds).sections["Results"]
        assert rep.fmt_number(bt.low) in r and rep.fmt_number(bt.high) in r and "one-sided" in r, style


def test_EXT_A4_12_a_missing_bound_of_a_two_sided_interval_is_never_shown_as_infinite():
    t = Table("Coefficients", ["term", "estimate", "ci_low", "ci_high", "p"], [["x", 1.2, 0.4, None, 0.01]])
    res = _bare("lm", [t], inputs={"options": {"conf": 0.95}})
    for style in rep.STYLES:
        r = rep.render(res, "intermediate", style).sections["Results"]
        assert "∞" not in r and "not available" in r, style
    t2 = Table("One-sample t-test", ["mean", "t", "df", "p", "ci_low", "ci_high"], [[3.0, 2.0, 9, 0.04, 2.1, float("inf")]])
    res2 = _bare("t_one_sample", [t2], inputs={"options": {"conf": 0.95, "alternative": "greater"}})
    for style in ("apa", "biomedical", "technical"):
        assert "95% one-sided CI" in rep.render(res2, "beginner", style).sections["Results"]


@pytest.mark.r
def test_EXT_A4_12_teaching_studio_interpretation_states_the_level_it_was_computed_at(r_session, tmp_path):
    from statexplore.analysis import teaching
    from statexplore.analysis.models import ModelSpec

    rng = np.random.default_rng(21)
    n = 150
    df = pd.DataFrame({"x": rng.normal(size=n), "m": rng.normal(size=n)})
    df["y"] = (1 + 0.5 * df.x + 0.3 * df.m + 0.4 * df.x * df.m + rng.normal(size=n)).round(5)
    ds = _load(tmp_path, df)
    m = ModelSpec("y", [("x", "m")], "gaussian")
    res, _ = teaching.run(r_session, ds, m, teaching.PlotSpec(x="x", group="m", conf=0.9))
    txt = res.values["interpretation"]
    assert "(90% CI" in txt and "95% CI" not in txt
    slopes = next(t for t in res.tables if t.name == "Conditional slopes")
    row = dict(zip(slopes.columns, slopes.rows[0]))
    # oracle: the slope of x at m = mean - SD and its 90% t interval, from statsmodels' OLS covariance
    import statsmodels.formula.api as smf

    fit = smf.ols("y ~ x * m", df).fit()
    mv = df.m.mean() - df.m.std()
    g = np.array([0, 1, 0, mv])
    est, se = float(g @ fit.params.values), float(np.sqrt(g @ fit.cov_params().values @ g))
    q = st.t.ppf(0.95, fit.df_resid)
    assert row["x.trend"] == pytest.approx(est, rel=1e-8)
    assert (row["lower.CL"], row["upper.CL"]) == pytest.approx((est - q * se, est + q * se), rel=1e-8)


# ============================================================================================ EXT-A3-07

from statexplore.design.power import DesignError, DesignSpec, mde as design_mde, power as design_power  # noqa: E402
from statexplore.design.power import report as design_report  # noqa: E402


@pytest.mark.parametrize("kw,n,match", [
    (dict(design="anova", effect=0.3, k=2.5), None, "whole number"),
    (dict(design="anova", effect=0.3, k=True), None, "whole number"),
    (dict(design="regression_incremental", effect=0.1, k=4, u=1.5), None, "whole number"),
    (dict(design="one_t", effect=0.5, sides=True), None, "sides"),
    (dict(design="one_t", effect=0.5, sides=1.5), None, "sides"),
    (dict(design="one_t", effect=0.5, sides="2"), None, "sides"),
    (dict(design="one_t", effect=0.5, cluster_size=2.5, icc=0.1), None, "whole number"),
    (dict(design="one_t", effect=0.5, cluster_size=True, icc=0.1), None, "whole number"),
    (dict(design="one_t", effect=0.5, cluster_size=10 ** 400, icc=0.1), None, "between"),
    (dict(design="anova", effect=0.3, k=10 ** 30), None, "between"),
    (dict(design="chi_square", effect=0.3, u=10 ** 6), None, "between"),
    (dict(design="one_t", effect=1e308), None, "supported range"),
    (dict(design="one_t", effect="0.5"), None, "finite number"),
    (dict(design="one_t", effect=True), None, "finite number"),
    (dict(design="two_t", effect=0.5, ratio=float("inf")), None, "finite number"),
    (dict(design="one_prop", effect=0.4, p0=None), None, "finite number"),
    (dict(design=["one_t"], effect=0.5), None, "Unknown design"),
    (dict(design="one_t", effect=0.5), 10 ** 30, "between"),
    (dict(design="one_t", effect=0.5), 4.5, "whole number"),
    (dict(design="one_t", effect=0.5), True, "whole number"),
    (dict(design="one_t", effect=0.5), "100", "whole number"),
    (dict(design="anova", effect=0.3, k=3), 100, "multiple of k"),
])
def test_EXT_A3_07_invalid_types_fractions_booleans_and_overflow_are_refused_with_a_reason(kw, n, match):
    with pytest.raises(DesignError, match=match):
        design_report(DesignSpec(**kw), n)


def test_EXT_A3_07_integral_floats_are_whole_numbers_and_give_the_same_design():
    a = design_report(DesignSpec("anova", 0.25, k=4.0, cluster_size=8.0, icc=0.05), 100.0)
    b = design_report(DesignSpec("anova", 0.25, k=4, cluster_size=8, icc=0.05), 100)
    assert a["sample_size"] == b["sample_size"] and a["power_at_n"] == b["power_at_n"]
    with pytest.raises(DesignError, match="whole number"):
        design_mde(DesignSpec("one_t", 0.5), 30.5)


# ============================================================================================ REQ-12

def _prop_power_oracle(design, p0, p1, n, alpha=0.05, sides=2, ratio=1.0):
    """Independent restatement of the declared P04 / P05 normal-approximation power (module docstring)."""
    z = st.norm.isf(alpha / sides)
    p1 = np.asarray(p1, dtype=float)
    if design == "one_prop":
        s0, s1 = np.sqrt(p0 * (1 - p0) / n), np.sqrt(p1 * (1 - p1) / n)
    else:
        n2 = math.ceil(ratio * n)
        pbar = (n * p0 + n2 * p1) / (n + n2)
        s0 = np.sqrt(pbar * (1 - pbar) * (1 / n + 1 / n2))
        s1 = np.sqrt(p0 * (1 - p0) / n + p1 * (1 - p1) / n2)
    d = p1 - p0
    up, lo = st.norm.sf((z * s0 - d) / s1), st.norm.cdf((-z * s0 - d) / s1)
    return up + lo if sides == 2 else np.where(d > 0, up, lo)


@pytest.mark.parametrize("design,p0,p1,n,sides,ratio", [
    ("one_prop", 0.30, 0.45, 80, 2, 1.0), ("one_prop", 0.30, 0.20, 150, 2, 1.0), ("one_prop", 0.5, 0.6, 120, 1, 1.0),
    ("one_prop", 0.5, 0.4, 120, 1, 1.0), ("two_prop", 0.50, 0.35, 100, 2, 2.0), ("two_prop", 0.20, 0.30, 250, 2, 1.0),
    ("two_prop", 0.40, 0.55, 140, 1, 0.5),
])
def test_REQ_12_proportion_mde_inverts_the_app_power_in_the_entered_direction(design, p0, p1, n, sides, ratio):
    spec = DesignSpec(design, p1, p0=p0, sides=sides, ratio=ratio)
    m, pw = design_mde(spec, n)
    assert (m > p0) is (p1 > p0)                                       # direction preserved
    assert pw == pytest.approx(0.8, abs=1e-9)
    assert float(_prop_power_oracle(design, p0, m, n, sides=sides, ratio=ratio)) == pytest.approx(0.8, abs=1e-9)
    # oracle: a dense brute-force scan from p0 outward finds the same first crossing (to the scan step)
    sgn = 1 if p1 > p0 else -1
    ps = p0 + sgn * np.linspace(1e-5, (1 - p0 if sgn > 0 else p0) - 1e-5, 200001)
    first = ps[np.flatnonzero(_prop_power_oracle(design, p0, ps, n, sides=sides, ratio=ratio) >= 0.8)[0]]
    assert abs(first - m) <= abs(ps[1] - ps[0]) + 1e-12
    rep_ = design_report(spec, n)
    assert rep_["mde"]["effect"] == m


def test_REQ_12_proportion_mde_is_refused_outside_the_validated_domain_with_a_reason():
    # a tiny planned sample: the crossing lies where expected counts are below 5
    rep_ = design_report(DesignSpec("one_prop", 0.03, p0=0.01), 20)
    assert "outside the validated domain" in rep_["mde"]["unavailable"] and "effect" not in rep_["mde"]
    assert rep_["power_at_n"]["power"] == pytest.approx(float(_prop_power_oracle("one_prop", 0.01, 0.03, 20)))
    with pytest.raises(DesignError, match="No proportion|outside"):
        design_mde(DesignSpec("one_prop", 0.9, p0=0.5, target=0.99), 4)


# ============================================================================================ EXT-A4-20

def _rscript_out(code: str, tmp_path: Path) -> str:
    from statexplore.rbridge.locate import find_rscript

    rs = find_rscript()
    if rs is None:
        pytest.skip("R is not installed")
    from statexplore.rbridge.locate import r_library

    lib = "invisible(.libPaths(c(Sys.getenv('STATEXPLORE_R_LIB'), .libPaths())))  # the bundled packages\n"
    (tmp_path / "design.R").write_text(lib + code, encoding="utf-8")
    run = subprocess.run([str(rs), "--vanilla", "design.R"], cwd=tmp_path, capture_output=True, text=True, timeout=600,
                         env={**os.environ, "STATEXPLORE_R_LIB": str(r_library())})
    assert run.returncode == 0, run.stderr[-2000:]
    return run.stdout


@pytest.mark.r
@pytest.mark.parametrize("spec,n", [
    (DesignSpec("two_t", 0.4, ratio=1.5, attrition=0.15, cluster_size=8, icc=0.05), 120),
    (DesignSpec("paired_t", -0.35, sides=1), 60),
    (DesignSpec("one_t", 3.0), 500),                         # noncentrality far beyond R's exact pt() range
    (DesignSpec("anova", 0.25, k=4, attrition=0.1, cluster_size=5, icc=0.02), 100),
    (DesignSpec("regression_incremental", 0.08, k=5, u=2), 150),
    (DesignSpec("regression_overall", 0.1, k=3), 90),
    (DesignSpec("chi_square", 0.3, u=3), 80),
    (DesignSpec("correlation", 0.5, target=0.99), 4),        # MDE unavailable: the replay says so
    (DesignSpec("one_prop", 0.45, p0=0.3, attrition=0.1), 80),
    (DesignSpec("two_prop", 0.35, p0=0.5, ratio=2.0), 100),
    (DesignSpec("one_prop", 0.03, p0=0.01), 20),             # MDE outside the domain: refused in both
])
def test_EXT_A4_20_generated_r_reproduces_power_counts_mde_and_the_displayed_curve(tmp_path, spec, n):
    rep_ = design_report(spec, n)
    out = _rscript_out(rep_["r_code"], tmp_path)
    checks = [x for x in out.splitlines() if x.startswith("check ")]
    assert checks and all(": OK (" in x for x in checks), [x for x in checks if ": OK (" not in x]
    lines = out.splitlines()
    ss = rep_["sample_size"]
    first = next(x for x in lines if x.startswith("minimal n:")).split()
    assert int(first[2]) == ss["min_n"] and float(first[4]) == pytest.approx(ss["power_at_min"], rel=1e-6)
    planned = next(x for x in lines if x.startswith("planned n:")).split()
    assert int(planned[2]) == n and float(planned[4]) == pytest.approx(rep_["power_at_n"]["power"], rel=1e-6)
    pc = next(x for x in lines if x.startswith("planned counts:")).split()
    assert int(pc[-1]) == rep_["power_at_n"]["counts"]["recruited"] and int(pc[5]) == rep_["power_at_n"]["counts"]["n2"]
    if rep_["power_at_n"].get("cluster"):
        assert int(next(x for x in lines if x.startswith("planned clusters:")).split()[2]) == \
            rep_["power_at_n"]["cluster"]["clusters"]
    curve = [x.split() for x in lines if x.startswith("curve:")]
    assert [int(c[1]) for c in curve] == [p for p, _ in rep_["curve"]]
    assert [float(c[2]) for c in curve] == pytest.approx([v for _, v in rep_["curve"]], rel=1e-6, abs=1e-9)
    mline = next(x for x in lines if x.startswith("MDE at n ="))
    if "effect" in rep_["mde"]:
        assert float(mline.split()[-1]) == pytest.approx(rep_["mde"]["effect"], rel=1e-6)
    else:
        assert "not available" in mline


def test_EXT_A4_20_curve_view_reuses_the_replayed_power_function():
    from statexplore.export.code_views import design_views

    rep_ = design_report(DesignSpec("two_prop", 0.35, p0=0.5), 100)
    views = design_views(rep_)
    assert "curve_n <- c(" in views["design"].text and "check(\"MDE\"" in views["design"].text
    assert views["visualization"].text.startswith(rep_["r_code"].rstrip("\n"))


def test_REQ_12_research_design_page_shows_the_proportion_mde_and_planned_counts(qtbot):
    from statexplore.gui.pages.research_design import ResearchDesignPage
    from statexplore.gui.state import AppState

    page = ResearchDesignPage(AppState())
    qtbot.addWidget(page)
    page.design.setCurrentIndex(page.design.findData("two_prop"))
    page.p0.setValue(0.5)
    page.effect.setValue(0.35)
    page.ratio.setValue(2.0)
    page.attrition.setValue(0.1)
    page.use_n.setChecked(True)
    page.n.setValue(100)
    page.calc.click()
    txt = page.out.toPlainText()
    m, _ = design_mde(DesignSpec("two_prop", 0.35, p0=0.5, ratio=2.0, attrition=0.1), 100)
    from statexplore.core.numfmt import fmt_num        # A11 (v1.5): the MDE is shown in the display precision
    shown = fmt_num(m)
    assert shown in txt and "not available" not in txt
    assert abs(float(shown) - m) <= 0.5 * 10.0 ** -len(shown.split(".")[1])   # the shown digits are m's own
    assert "Recruit for the planned n" in txt and str(math.ceil(100 / 0.9) + math.ceil(200 / 0.9)) in txt
    assert "check(\"MDE\"" in page.last["r_code"]


# ============================================================================================ AUD10-06

@pytest.mark.r
def test_AUD10_06_separate_effect_size_table_displayed_and_exported_without_changing_the_frozen_inventory(
        r_session, tmp_path, qtbot):
    import scipy.optimize as so
    from PySide6.QtGui import QTextDocument

    from statexplore.analysis.effect_table import TITLE, effect_rows
    from statexplore.ata_gui import displayed_tables
    from statexplore.export.exporters import write_docx, write_xlsx
    from statexplore.gui.result_view import build_html

    rng = np.random.default_rng(4)
    df = pd.DataFrame({"Group": np.repeat(["a", "b", "c"], 20),
                       "y": np.r_[rng.normal(0, 1, 20), rng.normal(.6, 1, 20), rng.normal(1, 1, 20)].round(5)})
    ds = _load(tmp_path, df)
    res = _run(r_session, ds, "anova_oneway", {"conf": 0.9}, dependent="y", factors="Group")
    frozen = ["ANOVA table", "Estimated marginal means: Group", "Pairwise comparisons: Group",
              "Levene's test (median-centred, across cells)"]
    assert [t.name for t in res.tables] == frozen                          # ATA-003 stored inventory unchanged
    # oracle: invert the noncentral F at the observed F (SciPy), two-sided 90%
    F, d1, d2, N = st.f_oneway(*[df.y[df.Group == k] for k in "abc"]).statistic, 2, 57, 60
    lam = lambda p: so.brentq(lambda l: st.ncf.cdf(F, d1, d2, l) - p, 1e-9, 500) if st.f.cdf(F, d1, d2) >= p else 0
    lo, hi = lam(0.95) / (lam(0.95) + N), lam(0.05) / (lam(0.05) + N)
    rows = {r["effect"]: r for r in effect_rows(res)}
    eta = rows["eta squared"]
    assert (eta["ci_low"], eta["ci_high"]) == pytest.approx((lo, hi), rel=1e-6)
    assert eta["ci_level"] == 0.9 and eta["sidedness"] == "two-sided" and "noncentral F inversion" in eta["ci_method"]
    assert eta["definition"] == "SS_effect / SS_total"
    for name in ("omega squared", "partial eta squared", "generalized eta squared"):
        assert rows[name]["ci_status"] == "unavailable" and rows[name]["reason"]      # genuine reasons, no numbers
    # displayed: the frozen tables in order under their headings; the effect table has no heading of its own
    doc = QTextDocument()
    doc.setHtml(build_html(doc, res, {}))
    shown = displayed_tables(doc)
    assert [t["title"] for t in shown if t["title"] is not None] == frozen
    eff = [t for t in shown if t["title"] is None and t["rows"] and t["rows"][0][0] == "effect"]
    assert len(eff) == 1 and TITLE in doc.toPlainText()
    row = next(r for r in eff[0]["rows"] if r[0] == "eta squared")
    head = eff[0]["rows"][0]
    assert row[head.index("ci_low")] == rep.fmt_number(lo) and row[head.index("ci_high")] == rep.fmt_number(hi)
    assert row[head.index("ci_level")] == "90%" and row[head.index("sidedness")] == "two-sided"
    om = next(r for r in eff[0]["rows"] if r[0] == "omega squared")
    # alpha.6 reporting: the reason is a numbered note under the table (word for word), the cell holds its marker
    assert om[head.index("ci_low")] == "not available" and om[head.index("note")].startswith("[")
    assert f"{om[head.index('note')]} omega squared:" in doc.toPlainText() and "anchored" in doc.toPlainText()
    # exported: its own xlsx sheet and docx section
    import openpyxl

    write_xlsx([res], tmp_path / "r.xlsx")
    wb = openpyxl.load_workbook(tmp_path / "r.xlsx")
    ws = wb[next(n for n in wb.sheetnames if n.endswith("effect sizes"))]
    cells = [[c.value for c in r] for r in ws.iter_rows()]
    hdr = cells[0]
    er = next(r for r in cells if r[0] == "eta squared")
    assert er[hdr.index("ci_low")] == pytest.approx(lo, rel=1e-6) and er[hdr.index("sidedness")] == "two-sided"
    assert not any(n.endswith("effect sizes") is False and "Effect sizes" in n for n in wb.sheetnames)
    write_docx([res], {}, tmp_path / "r.docx", include_code=False)
    import docx

    d = docx.Document(str(tmp_path / "r.docx"))
    assert any(p.text == TITLE for p in d.paragraphs)


def test_AUD10_06_results_without_typed_effects_have_no_effect_table():
    from statexplore.analysis.effect_table import effect_html, effect_rows

    r = _bare("survey", _survey_tables(), inputs={"variables": ["y"]})
    assert effect_rows(r) == [] and effect_html(r) == ""


# ============================================================================================ AUD10-07

@pytest.mark.r
@pytest.mark.parametrize("hetero", [False, True])
def test_AUD10_07_prediction_interval_carries_the_screens_of_its_own_fit(r_session, tmp_path, hetero):
    import statsmodels.api as sm
    from statsmodels.stats.diagnostic import het_breuschpagan

    from statexplore.core.typed_result import typed_record

    rng = np.random.default_rng(77)
    n = 120
    x = rng.uniform(-2, 2, n)
    e = rng.normal(0, 1, n) * (np.exp(0.9 * x) if hetero else 1.0)
    df = pd.DataFrame({"x": x.round(5), "y": (2 + 1.5 * x + e).round(5)})
    ds = _load(tmp_path, df)
    res = _run(r_session, ds, "lm", {"predict_at": "x = -1, 0, 5"}, dependent="y", predictors="x")
    t = next(t for t in res.tables if t.name.startswith("Predictions: "))
    rows = [dict(zip(t.columns, r)) for r in t.rows]
    # oracles: statsmodels OLS prediction interval, Koenker (studentized) Breusch-Pagan, SciPy Shapiro-Wilk
    X = sm.add_constant(df.x.to_numpy())
    fit = sm.OLS(df.y.to_numpy(), X).fit()
    pr = fit.get_prediction(sm.add_constant(np.array([-1.0, 0.0, 5.0]), has_constant="add")).summary_frame(alpha=0.05)
    bp = het_breuschpagan(fit.resid, X, robust=True)[1]
    sw = st.shapiro(fit.resid).pvalue
    for r, (_, o) in zip(rows, pr.iterrows()):
        assert (r["pi_low"], r["pi_high"]) == pytest.approx((o["obs_ci_lower"], o["obs_ci_upper"]), rel=1e-8)
    flagged = bool(bp < 0.05 or sw < 0.05)
    assert flagged is hetero
    for r, xv in zip(rows, (-1.0, 0.0, 5.0)):
        want = "review_recommended" if (flagged or xv == 5.0) else "no_detected_concern"
        assert r["pi_status"] == want, (r, bp, sw)
        assert ("extrapolation" in r["pi_review"]) is (xv == 5.0)
        assert ("Breusch-Pagan p = " in r["pi_review"]) is bool(bp < 0.05)
    assert f"{bp:.3g}" in t.notes and "Independence of the observations is a design fact" in t.notes
    rec = typed_record(res, "derived")
    pis = [p["prediction_interval"] for p in rec["predictions"]["rows"]]
    assert [p["status"] for p in pis] == [r["pi_status"] for r in rows]
    assert all("pi_status" not in p["at"] for p in rec["predictions"]["rows"])


def test_AUD10_07_prediction_uncertainty_refuses_families_without_a_valid_interval(tmp_path):
    from statexplore.analysis import validation
    from statexplore.analysis.models import ModelSpec

    rng = np.random.default_rng(3)
    df = pd.DataFrame({"x": rng.normal(size=50).round(4), "o": rng.integers(1, 4, 50)})
    ds = _load(tmp_path, df, measures={"o": "ordinal"})
    with pytest.raises(validation.ValidationInputError, match="ordinal model"):
        validation.prediction_uncertainty(None, ds, ModelSpec("o", [("x",)], "ordinal"))


# ============================================================================================ OWNER-DQ-02

def _text_time_data(tmp_path, order=None):
    rng = np.random.default_rng(5)
    ids = np.repeat(np.arange(1, 31), 3)
    occ = np.tile(["pre", "mid", "post"], 30)
    y = 5 + rng.normal(0, 1, 30).repeat(3) + np.tile([0, 1.0, 1.5], 30) + rng.normal(0, 1, 90)
    df = pd.DataFrame({"id": ids, "t": occ, "y": y.round(4), "tn": np.tile([0, 3, 12], 30)})
    ds = _load(tmp_path, df.drop(columns="tn"))
    if order:
        ds.set_variable_field("t", "category_order", order)
    return ds, df


@pytest.mark.parametrize("kw,order,match", [
    (dict(random="slope"), None, "equally spaced"),
    (dict(random="slope"), ["pre", "mid", "post"], "equally spaced"),          # an order is not a spacing
    (dict(random="slope_uncorrelated"), ["pre", "mid", "post"], "equally spaced"),
    (dict(residual="car1"), ["pre", "mid", "post"], "actual time values"),
    (dict(residual="ar1"), None, "mid → post → pre"),
    (dict(estimator="gee", gee_corstr="ar1", random="none"), None, "no declared order"),
])
def test_OWNER_DQ_02_inference_never_uses_alphabetical_order_or_spacing_from_text(tmp_path, kw, order, match):
    from statexplore.analysis import mixed

    ds, _ = _text_time_data(tmp_path, order)
    spec = mixed.MixedSpec(outcome="y", id="id", time="t", time_type="categorical", **kw)
    with pytest.raises(mixed.MixedInputError, match=match):
        mixed.validate(ds, spec)


@pytest.mark.parametrize("kw,order", [
    (dict(), None),                                                       # one mean per occasion: order-free
    (dict(residual="unstructured", random="none"), None),
    (dict(residual="ar1"), ["pre", "mid", "post"]),                       # declared chronology
    (dict(estimator="gee", gee_corstr="ar1", random="none"), ["pre", "mid", "post"]),
    (dict(estimator="gee", gee_corstr="exchangeable", random="none"), None),
])
def test_OWNER_DQ_02_order_free_or_declared_specifications_are_accepted(tmp_path, kw, order):
    from statexplore.analysis import mixed

    ds, _ = _text_time_data(tmp_path, order)
    mixed.validate(ds, mixed.MixedSpec(outcome="y", id="id", time="t", time_type="categorical", **kw))
    w = mixed.text_time_order_warning(ds, "t")
    assert (w == "") is bool(order) and (not w or "no test of this model depends on that order" in w)


@pytest.mark.r
def test_OWNER_DQ_02_declared_chronology_is_the_ar1_occasion_order(r_session, tmp_path):
    from statexplore.analysis import mixed

    ds, df = _text_time_data(tmp_path, ["pre", "mid", "post"])
    res, _ = mixed.run(r_session, ds, mixed.MixedSpec(outcome="y", id="id", time="t", time_type="categorical",
                                                       residual="ar1"))
    assert res.status is Status.OK, res.messages
    fit = dict(zip(*[next(t for t in res.tables if t.name == "Model fit").columns,
                     next(t for t in res.tables if t.name == "Model fit").rows[0]]))
    phi = next(t for t in res.tables if t.name == "Residual autocorrelation").rows[0][1]
    df.to_csv(tmp_path / "long.csv", index=False)
    code = ("d <- read.csv('long.csv'); d$tf <- factor(d$t, levels = c('pre', 'mid', 'post')); d$occ <- as.integer(d$tf)\n"
            "m <- nlme::lme(y ~ tf, random = ~ 1 | id, correlation = nlme::corAR1(form = ~ occ | id), data = d, "
            "method = 'REML')\n"
            "d$alpha <- as.integer(factor(d$t))  # the alphabetical order: a different model\n"
            "m2 <- nlme::lme(y ~ tf, random = ~ 1 | id, correlation = nlme::corAR1(form = ~ alpha | id), data = d, "
            "method = 'REML')\n"
            "cat(sprintf('%.15g', c(logLik(m), coef(m$modelStruct$corStruct, unconstrained = FALSE), logLik(m2))), '\\n')\n")
    ll, ph, ll_alpha = map(float, _rscript_out(code, tmp_path).split())
    assert fit["logLik"] == pytest.approx(ll, rel=1e-7) and phi == pytest.approx(ph, rel=1e-5, abs=1e-7)
    assert abs(ll - ll_alpha) > 1e-4               # the order matters for this structure: it must be declared


# ============================================================================================ AUD19-04

def _calendar_data(tmp_path):
    rng = np.random.default_rng(19)
    n, years = 60, np.arange(2000, 2012, 2)
    ids, yr = np.repeat(np.arange(1, n + 1), len(years)), np.tile(years, n)
    y = 20 + rng.normal(0, 1, n).repeat(len(years)) + 0.5 * (yr - 2006) - 0.08 * (yr - 2006) ** 2 + \
        rng.normal(0, 1, len(yr))
    df = pd.DataFrame({"id": ids, "year": yr, "y": y.round(4)})
    return _load(tmp_path, df), df


@pytest.mark.r
def test_AUD19_04_centred_polynomial_time_is_saved_hierarchical_and_predicts_on_the_original_scale(r_session,
                                                                                                  tmp_path):
    from statexplore.analysis import mixed
    from statexplore.analysis.plots import verify_report

    ds, df = _calendar_data(tmp_path)
    res, _ = mixed.run(r_session, ds, mixed.MixedSpec(outcome="y", id="id", time="year", time_type="quadratic",
                                                      centre_time=True))
    assert res.status is Status.OK, res.messages
    tt = res.values["time_transform"]
    c = float(df.year.mean())
    assert tt["centre"] == pytest.approx(c, rel=1e-6) and tt["degree"] == 2 and "exact reparametrization" in tt["note"]
    assert "sx_tc <- signif(mean(sx_d$sx_tnum), 6)" in res.script               # the script recomputes it exactly
    fx = {r[0]: r[1] for r in next(t for t in res.tables if t.name == "Fixed effects").rows}
    fit = dict(zip(*[next(t for t in res.tables if t.name == "Model fit").columns,
                     next(t for t in res.tables if t.name == "Model fit").rows[0]]))
    # oracle: a fresh lme4 fit on hand-centred time (and the raw polynomial: the same model)
    df.to_csv(tmp_path / "cal.csv", index=False)
    code = ("d <- read.csv('cal.csv'); d$tc <- d$year - " + repr(tt["centre"]) + "\n"
            "m <- lme4::lmer(y ~ tc + I(tc^2) + (1 | id), data = d, REML = TRUE)\n"
            "nd <- data.frame(year = c(2000, 2003.5, 2010)); nd$tc <- nd$year - " + repr(tt["centre"]) + "\n"
            "X <- model.matrix(~ tc + I(tc^2), nd); p <- as.vector(X %*% lme4::fixef(m))\n"
            "cat(sprintf('%.15g', c(lme4::fixef(m), logLik(m), p)), '\\n')\n")
    o = [float(v) for v in _rscript_out(code, tmp_path).split()]
    b = list(fx.values())
    assert b == pytest.approx(o[:3], rel=1e-6) and fit["logLik"] == pytest.approx(o[3], rel=1e-8)
    traj = next(t for t in res.tables if t.name == "Population-level trajectory")
    cols = traj.columns
    rows = {r[cols.index("year")]: r for r in traj.rows}
    pred = {x: b[0] + b[1] * (x - tt["centre"]) + b[2] * (x - tt["centre"]) ** 2 for x in rows}
    for x, r in rows.items():
        assert r[cols.index("predicted")] == pytest.approx(pred[x], rel=1e-10)       # original time scale
        assert r[cols.index("ci_low")] is not None                                     # well conditioned: shown
    assert rows[2000.0][cols.index("predicted")] == pytest.approx(o[4], rel=1e-6)
    assert rows[2010.0][cols.index("predicted")] == pytest.approx(o[6], rel=1e-6)
    problems, done = verify_report(res)
    assert problems == [] and done, problems                                     # plot x positions checked
    # hierarchy: an explicit term list is refused without the linear term, and centred custom terms are fitted
    bad = mixed.MixedSpec(outcome="y", id="id", time="year", time_type="quadratic", centre_time=True,
                          terms=[["year^2"]], interactions="custom")
    with pytest.raises(mixed.MixedInputError, match="needs the linear time term"):
        mixed.validate(ds, bad)
    res2, _ = mixed.run(r_session, ds, mixed.MixedSpec(outcome="y", id="id", time="year", time_type="quadratic",
                                                       centre_time=True, terms=[["year"], ["year^2"]],
                                                       interactions="custom"))
    b2 = [r[1] for r in next(t for t in res2.tables if t.name == "Fixed effects").rows]
    assert res2.status is Status.OK and b2 == pytest.approx(b, rel=1e-6)


@pytest.mark.r
def test_AUD19_04_historical_raw_polynomial_keeps_its_form_and_withholding(r_session, tmp_path):
    from statexplore.analysis import mixed

    ds, _ = _calendar_data(tmp_path)
    old = {k: v for k, v in mixed.MixedSpec(outcome="y", id="id", time="year", time_type="quadratic").to_dict().items()
           if k != "centre_time"}                                                # a stored pre-alpha.5 specification
    spec = mixed.MixedSpec(**old)
    assert spec.centre_time is False and "time_centring" not in mixed.canonical_spec(ds, spec)
    res, _ = mixed.run(r_session, ds, spec)
    assert "poly(sx_time, 2, raw = TRUE)" in res.script and "time_transform" not in res.values
    traj = next(t for t in res.tables if t.name == "Population-level trajectory")
    assert all(r[traj.columns.index("ci_low")] is None for r in traj.rows)        # still withheld (ill-conditioned)
    # a refit of that model with centring is a MODIFIED model in its lineage, never "verified"
    centred = mixed.MixedSpec(**{**old, "centre_time": True})
    assert any("time centring" in d for d in mixed.spec_diff(old, centred))
    with pytest.raises(mixed.MixedInputError, match="Time centring applies"):
        mixed.validate(ds, mixed.MixedSpec(outcome="y", id="id", time="year", time_type="categorical",
                                           centre_time=True))


@pytest.mark.r
def test_AUD19_04_time_form_comparison_with_centred_time_nests_column_by_column(r_session, tmp_path):
    from statexplore.analysis import mixed

    ds, _ = _calendar_data(tmp_path)
    for est in ("mixed", "gee"):
        base = mixed.MixedSpec(outcome="y", id="id", time="year", time_type="quadratic", centre_time=True,
                               estimator=est, random="intercept" if est == "mixed" else "none")
        res, _ = mixed.compare_specs(r_session, ds, base, "time")
        assert res.status in (Status.OK, Status.WARNING), res.messages
        tests = next(t for t in res.tables if "test" in t.name.lower() or "comparison" in t.name.lower() and
                     "status" in t.columns and t is not res.tables[0])
        st_col = tests.columns.index("status")
        assert any(r[st_col] == "tested" for r in tests.rows), (est, tests.rows)


# ============================================================================================ F-04 / QUAL-04 guards

_QA = Path(__file__).resolve().parents[1] / "qa" / "ata_adapter"


@pytest.mark.r
def test_F_04_declared_irls_control_and_the_30_matched_tolerance_keys_are_retained(r_session, tmp_path):
    import csv

    from statexplore.analysis import glm

    assert glm.CONTROL == "epsilon = 1e-11, maxit = 200" and glm.CONTROL_NB == "maxit = 25"
    rng = np.random.default_rng(2)
    x = rng.normal(size=80)
    df = pd.DataFrame({"x": x.round(4), "count": rng.poisson(np.exp(0.3 + 0.4 * x)), "pos": rng.gamma(2, 1, 80).round(4)})
    ds = _load(tmp_path, df)
    for key, dv in (("glm_poisson", "count"), ("glm_quasipoisson", "count"), ("glm_gamma", "pos")):
        res = _run(r_session, ds, key, dependent=dv, predictors="x")
        assert "control = stats::glm.control(epsilon = 1e-11, maxit = 200)" in res.script, key
    res = _run(r_session, ds, "glm_nb2", dependent="count", predictors="x")
    assert "control = stats::glm.control(maxit = 25)" in res.script
    # the key-specific bounds: exactly 30 keys moved to the declared-criterion class; every other key keeps its
    # 1.4.2 tolerance (no general relaxation)
    read = lambda n: {(r["case_id"], r["key"]): r for r in csv.DictReader(open(_QA / "reference" / "x14" / n,  # noqa: E731
                                                                              encoding="utf-8"))}
    x142, x143 = read("ATA_X142_glm_expected.csv"), read("ATA_X143_glm_expected.csv")
    assert set(x142) == set(x143) and len(x143) == 147
    decl = [k for k, r in x143.items() if r["class"] == "GLM_DECL"]
    assert len(decl) == 30
    for k, r in x143.items():
        old = x142[k]
        assert r["expected"] == old["expected"], k
        if r["class"] == "GLM_DECL":
            assert float(r["rel_tol"]) > float(old["rel_tol"]) or float(r["abs_tol"]) > float(old["abs_tol"]), k
        else:
            assert (r["abs_tol"], r["rel_tol"], r["class"]) == (old["abs_tol"], old["rel_tol"], old["class"]), k


def test_QUAL_04_only_the_r_uninstall_log_may_be_omitted_from_a_qa_build():
    import importlib
    import sys

    sys.path.insert(0, str(_QA))
    try:
        adapter = importlib.import_module("controller.adapter")
    finally:
        sys.path.remove(str(_QA))
    assert adapter.OPTIONAL_RUNTIME == {"r/unins000.dat", "r/unins000.exe"}
    src = (_QA / "controller" / "adapter.py").read_text(encoding="utf-8")
    uses = [ln for ln in src.splitlines() if "in OPTIONAL_RUNTIME" in ln]
    assert len(uses) == 1 and "and not path.exists()" in uses[0]       # absent allowed, never different


@pytest.mark.r
def test_EXT_A4_08_every_level_and_style_renders_for_longitudinal_and_teaching_results(r_session, tmp_path):
    from statexplore.analysis import mixed, teaching
    from statexplore.analysis.models import ModelSpec

    ds, _ = _calendar_data(tmp_path)
    for kw in (dict(), dict(centre_time=True, time_type="quadratic"), dict(estimator="gee", random="none"),
               dict(residual="ar1")):
        spec = mixed.MixedSpec(outcome="y", id="id", time="year", **{"time_type": "continuous", **kw})
        res, _ = mixed.run(r_session, ds, spec)
        assert res.status in (Status.OK, Status.WARNING), (kw, res.messages)
        _check_report(res, ds, f"mixed {kw}")
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"x": rng.normal(size=80).round(4), "m": rng.normal(size=80).round(4)})
    df["y"] = (df.x + df.m + 0.5 * df.x * df.m + rng.normal(size=80)).round(4)
    d2 = _load(tmp_path, df, name="tp.csv")
    res, _ = teaching.run(r_session, d2, ModelSpec("y", [("x", "m")], "gaussian"), teaching.PlotSpec(x="x", group="m"))
    _check_report(res, d2, "teaching_plot")
