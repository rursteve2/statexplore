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
    assert set(WIDE_SLOTS) | set(LONG_SLOTS) == set(BY_KEY), set(BY_KEY) ^ (set(WIDE_SLOTS) | set(LONG_SLOTS))
    for key in BY_KEY:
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
