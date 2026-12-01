"""W1.03 rank and distribution tests C28-C37 (Milestone A section 4.1, owner decision A-02).

R0 anchors (exact configuration, archived per-key tolerance):
  - PF002 (SX006): u_exact_untied, u_exact_tied (conditional exact, forced), u_tied_asymptotic, signed_exact_untied,
    signed_exact_tied (conditional exact, forced), signed_tied_asymptotic, sign_test, friedman_ties; status
    signed_all_zero;
  - PF011 (SX001 / SX002): PF011_kw epsilon2, PF011_friedman kendall_w, PF011_cliff estimate, PF011_matched_rank
    estimate + nonzero;
  - PF012 (SX001 / SX002): Dunn Score and OrdinalRating (z, raw, Holm, BH, rejections), pairwise Mann-Whitney (U, raw,
    Holm, BH, rejections), paired signed-rank families paired_cont / paired_tied / paired_complete (blocks, W+,
    nonzero, z, raw, Holm, BH); statuses PF012_constant, PF012_all_zero;
  - PF023 (SX001): ks.D (Control vs Education), ks.small (exact, untied).
Independent oracles: SciPy (wilcoxon, mannwhitneyu, kruskal, friedmanchisquare, ks_2samp, binomtest, rankdata),
statsmodels multipletests, and direct enumeration of permutation distributions (itertools) for small tied samples.
Expected values are never taken from application output.
"""
from __future__ import annotations

import itertools
import math

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st
from w103_util import close, errors, load, pf_keys, pinned, rows, run, tab

from statexplore.analysis.framework import AnalysisInputError
from statexplore.core.schema import Status

SR, MW = "Wilcoxon signed-rank test", "Mann-Whitney U test"


def _pf002():
    return {(r["case"], r["metric"]): (float(r["value"]), float(r["abs_tol"]), float(r["rel_tol"]))
            for r in rows("PF002/expected.csv")}


def _pf010_012():
    return {(r["case"], r["metric"]): (float(r["value"]) if r["kind"] != "status" else r["value"],
                                       float(r["abs_tol"] or 0), float(r["rel_tol"] or 0))
            for r in rows("PF010_012/expected.csv")}


def _ind(tmp_path):
    return load(tmp_path, pinned("PF002/SX006_Independent.csv"),
                {"Untied": "continuous", "Tied": "continuous", "Missing": "continuous", "Constant": "continuous"})


def _pai(tmp_path):
    return load(tmp_path, pinned("PF002/SX006_Paired.csv"),
                {c: "continuous" for c in ("Pre", "PostUntied", "PostTied", "PostZero", "PostMissing", "Visit1", "Visit2",
                                           "Visit3")})


def _sx001(tmp_path):
    return load(tmp_path, pinned("PF019_031/SX001_Independent_Groups.csv"),
                {"Score": "continuous", "OrdinalRating": "continuous"})


def _sx002(tmp_path):
    cols = ("Pre", "Post", "Followup", "Rank_Pre", "Rank_Post", "Rank_Followup", "Followup_Missing")
    return load(tmp_path, pinned("PF019_031/SX002_Paired_Repeated.csv"), {c: "continuous" for c in cols})


# ------------------------------------------------------------------------------------------------------------ PF002

@pytest.mark.parametrize("case,col,method,label", [
    ("u_exact_untied", "Untied", "auto", "exact permutation"),
    ("u_exact_tied", "Tied", "exact", "exact conditional permutation (tied average ranks)"),
    ("u_tied_asymptotic", "Tied", "asymptotic", "asymptotic normal, tie-corrected variance, no continuity correction"),
    ("u_tied_asymptotic", "Tied", "auto", "asymptotic normal, tie-corrected variance, no continuity correction"),
])
def test_pf002_mann_whitney(r_session, tmp_path, case, col, method, label):
    exp = _pf002()
    res = run(r_session, _ind(tmp_path), "mann_whitney", {"dependent": [col], "group": ["Group"]}, {"method": method})
    t = tab(res, MW)[0]
    assert t["U"] == exp[(case, "statistic")][0] and t["method"] == label
    assert close(t["p"], *exp[(case, "p_value")])
    if (case, "permutations") in exp:
        assert math.comb(t["n1"] + t["n2"], t["n1"]) == exp[(case, "permutations")][0]


@pytest.mark.parametrize("case,col,method,label", [
    ("signed_exact_untied", "PostUntied", "auto", "exact permutation"),
    ("signed_exact_tied", "PostTied", "exact", "exact conditional permutation (tied average ranks)"),
    ("signed_tied_asymptotic", "PostTied", "asymptotic", "asymptotic normal, tie-corrected variance, no continuity correction"),
])
def test_pf002_signed_rank(r_session, tmp_path, case, col, method, label):
    exp = _pf002()
    res = run(r_session, _pai(tmp_path), "wilcoxon_paired", {"first": [col], "second": ["Pre"]}, {"method": method})
    t = tab(res, SR)[0]
    assert t["V"] == exp[(case, "statistic")][0] and t["method"] == label and t["zeros"] == 2
    assert close(t["p"], *exp[(case, "p_value")])
    if (case, "nonzero_n") in exp:
        assert t["n_nonzero"] == exp[(case, "nonzero_n")][0] and 2 ** t["n_nonzero"] == exp[(case, "permutations")][0]


def test_pf002_sign_test_and_all_zero_status(r_session, tmp_path):
    exp = _pf002()
    t = tab(run(r_session, _pai(tmp_path), "sign_paired", {"first": ["PostTied"], "second": ["Pre"]}), "Sign test")[0]
    assert t["positive"] == exp[("sign_test", "statistic")][0] and t["nonzero"] == exp[("sign_test", "nonzero_n")][0]
    assert close(t["p"], *exp[("sign_test", "p_value")]) and t["zeros"] == 2
    status = {r["case"]: r["status"] for r in rows("PF002/expected_status.csv")}
    assert status["signed_all_zero"] == "NO_NONZERO_DIFFERENCES"
    for key in ("wilcoxon_paired", "sign_paired"):
        res = run(r_session, _pai(tmp_path), key, {"first": ["PostZero"], "second": ["Pre"]})
        assert res.status is Status.FAILED and "Not estimable (no_nonzero_differences)" in errors(res) and not res.tables


def test_pf002_friedman_ties(r_session, tmp_path):
    exp = _pf002()
    t = tab(run(r_session, _pai(tmp_path), "friedman", {"conditions": ["Visit1", "Visit2", "Visit3"]}), "Friedman test")[0]
    assert close(t["Q"], *exp[("friedman_ties", "statistic")]) and close(t["p"], *exp[("friedman_ties", "p_value")])
    assert close(t["kendalls_W"], *exp[("friedman_ties", "kendall_w")]) and t["blocks"] == 8


# ------------------------------------------------------------------------------------------------------------ PF011

def test_pf011_rank_effects(r_session, tmp_path):
    exp = _pf010_012()
    kw = tab(run(r_session, _sx001(tmp_path), "kruskal_wallis", {"dependent": ["OrdinalRating"], "group": ["Group"]}),
             "Kruskal-Wallis test")[0]
    assert close(kw["epsilon_squared"], *exp[("PF011_kw", "epsilon2")])
    fr = tab(run(r_session, _sx002(tmp_path), "friedman", {"conditions": ["Rank_Pre", "Rank_Post", "Rank_Followup"]}),
             "Friedman test")[0]
    assert close(fr["kendalls_W"], *exp[("PF011_friedman", "kendall_w")])
    mw = run(r_session, _sx001(tmp_path), "mann_whitney", {"dependent": ["OrdinalRating"], "group": ["Group"]},
             {"group1": "Simulation", "group2": "Control"})
    eff = {e["measure"]: e["estimate"] for e in tab(mw, "Effect size")}
    assert close(eff["Rank-biserial correlation (= Cliff's delta)"], *exp[("PF011_cliff", "estimate")])
    sr = run(r_session, _sx002(tmp_path), "wilcoxon_paired", {"first": ["Rank_Post"], "second": ["Rank_Pre"]})
    assert close(tab(sr, "Effect size")[0]["estimate"], *exp[("PF011_matched_rank", "estimate")])
    assert tab(sr, SR)[0]["n_nonzero"] == exp[("PF011_matched_rank", "nonzero")][0]


# ------------------------------------------------------------------------------------------------------------ PF012

def _family_checks(case, exp, got_raw, adjusted: dict[str, list[float]]):
    for i in (1, 2, 3):
        assert close(got_raw[i - 1], *exp[(case, f"raw.{i}")]), (case, "raw", i)
        for method, vals in adjusted.items():
            assert close(vals[i - 1], *exp[(case, f"{method}.{i}")]), (case, method, i, vals[i - 1])
            assert int(vals[i - 1] <= 0.05) == exp[(case, f"{method}.reject.{i}")][0]


@pytest.mark.parametrize("col", ["Score", "OrdinalRating"])
def test_pf012_dunn(r_session, tmp_path, col):
    exp, case = _pf010_012(), f"PF012_dunn_{col}"
    ds = _sx001(tmp_path)
    out = {}
    for adjust, key in (("holm", "holm"), ("BH", "fdr_bh")):
        res = run(r_session, ds, "dunn", {"dependent": [col], "group": ["Group"]}, {"adjust": adjust})
        d = tab(res, "Dunn pairwise comparisons")
        assert [(r["group_1"], r["group_2"]) for r in d] == [("Control", "Education"), ("Control", "Simulation"),
                                                            ("Education", "Simulation")]
        for i, r in enumerate(d, start=1):
            assert close(r["z"], *exp[(case, f"z.{i}")])
        out[key] = [r["p_adjusted"] for r in d]
        raw = [r["p"] for r in d]
    _family_checks(case, exp, raw, out)


@pytest.mark.parametrize("col", ["Score", "OrdinalRating"])
def test_pf012_pairwise_mann_whitney(r_session, tmp_path, col):
    exp, case = _pf010_012(), f"PF012_mw_{col}"
    ds = _sx001(tmp_path)
    out = {}
    for adjust, key in (("holm", "holm"), ("BH", "fdr_bh")):
        res = run(r_session, ds, "pairwise_wilcoxon", {"dependent": [col], "group": ["Group"]},
                  {"design": "independent", "method": "asymptotic", "adjust": adjust})
        pw = tab(res, "Pairwise Wilcoxon tests")
        for i, r in enumerate(pw, start=1):
            assert close(r["U"], *exp[(case, f"U.{i}")])
        out[key] = [r["p_adjusted"] for r in pw]
        raw = [r["p"] for r in pw]
    _family_checks(case, exp, raw, out)


@pytest.mark.parametrize("case,cols", [("PF012_paired_cont", ["Pre", "Post", "Followup"]),
                                       ("PF012_paired_tied", ["Rank_Pre", "Rank_Post", "Rank_Followup"]),
                                       ("PF012_paired_complete", ["Pre", "Post", "Followup_Missing"])])
def test_pf012_pairwise_signed_rank(r_session, tmp_path, case, cols):
    exp = _pf010_012()
    ds = _sx002(tmp_path)
    out = {}
    for adjust, key in (("holm", "holm"), ("BH", "fdr_bh")):
        res = run(r_session, ds, "pairwise_wilcoxon", {"conditions": cols},
                  {"design": "paired", "method": "asymptotic", "adjust": adjust})
        pw = tab(res, "Pairwise Wilcoxon tests")
        assert res.n_used == exp[(case, "blocks")][0] and all(r["blocks"] == exp[(case, "blocks")][0] for r in pw)
        for i, r in enumerate(pw, start=1):
            assert close(r["V"], *exp[(case, f"Wplus.{i}")]) and r["n_nonzero"] == exp[(case, f"nonzero.{i}")][0]
            assert close(r["z"], *exp[(case, f"z.{i}")])
        out[key] = [r["p_adjusted"] for r in pw]
        raw = [r["p"] for r in pw]
    _family_checks(case, exp, raw, out)


def test_pf012_statuses(r_session, tmp_path):
    st_ = {(r["case"], r["metric"]): r["status"] for r in rows("PF010_012/expected_status.csv")}
    assert st_[("PF012_constant", "dunn_policy")] == "undefined" and st_[("PF012_all_zero", "signed_rank_policy")] == "undefined"
    res = run(r_session, _ind(tmp_path), "dunn", {"dependent": ["Constant"], "group": ["Group"]})
    assert res.status is Status.FAILED and "Not estimable (all_values_identical)" in errors(res)
    res = run(r_session, _pai(tmp_path), "wilcoxon_paired", {"first": ["PostZero"], "second": ["Pre"]})
    assert res.status is Status.FAILED and "no_nonzero_differences" in errors(res)


# ------------------------------------------------------------------------------------------------------------ PF023

def test_pf023_kolmogorov_smirnov(r_session, tmp_path):
    keys = pf_keys("PF019_031/expected.csv", "PF023", "ks.")
    res = run(r_session, _sx001(tmp_path), "ks_two_sample", {"dependent": ["Score"], "group": ["Group"]},
              {"group1": "Control", "group2": "Education", "method": "asymptotic"})
    assert close(tab(res, "Two-sample Kolmogorov-Smirnov test")[0]["D"], *keys["ks.D"])
    ds = load(tmp_path, pd.DataFrame({"y": [1, 3, 7, 9, 2, 4, 5, 6, 8], "g": list("aaaabbbbb")}).astype({"y": float}),
              {"y": "continuous"})
    t = tab(run(r_session, ds, "ks_two_sample", {"dependent": ["y"], "group": ["g"]}, {"method": "exact"}),
            "Two-sample Kolmogorov-Smirnov test")[0]
    assert close(t["D"], *keys["ks.small.1"]) and close(t["p"], *keys["ks.small.2"])
    assert t["method"] == "exact (continuous null, no ties)"


# ----------------------------------------------------------------------------------------------- independent oracles

def _enum_signed(d, alt="two-sided"):
    """Exact conditional signed-rank p by enumerating all 2^n sign patterns of the tied average ranks."""
    r = st.rankdata(np.abs(d))
    v = r[d > 0].sum()
    sums = np.array([sum(r[i] for i in range(len(r)) if s[i]) for s in itertools.product([0, 1], repeat=len(r))])
    lo, hi = np.mean(sums <= v + 1e-9), np.mean(sums >= v - 1e-9)
    return {"two-sided": min(1, 2 * min(lo, hi)), "less": lo, "greater": hi}[alt], v


def _enum_ranksum(x, y, alt="two-sided"):
    r = st.rankdata(np.r_[x, y])
    n1 = len(x)
    w = r[:n1].sum()
    sums = np.array([r[list(c)].sum() for c in itertools.combinations(range(len(r)), n1)])
    lo, hi = np.mean(sums <= w + 1e-9), np.mean(sums >= w - 1e-9)
    return {"two-sided": min(1, 2 * min(lo, hi)), "less": lo, "greater": hi}[alt], w - n1 * (n1 + 1) / 2


@pytest.mark.parametrize("alt", ["two.sided", "less", "greater"])
def test_exact_conditional_signed_rank_vs_enumeration(r_session, tmp_path, alt):
    a = np.array([3.0, 5, 5, 2, 8, 6, 6, 4, 7, 1, 9, 5, 4])
    b = np.array([2.0, 3, 6, 2, 5, 4, 5, 5, 4, 2, 5, 3, 1])
    ds = load(tmp_path, pd.DataFrame({"a": a, "b": b}), {"a": "continuous", "b": "continuous"})
    t = tab(run(r_session, ds, "wilcoxon_paired", {"first": ["a"], "second": ["b"]}, {"method": "exact", "alternative": alt}),
            SR)[0]
    d = (a - b)[a != b]
    p, v = _enum_signed(d, alt.replace(".", "-"))
    assert t["V"] == v and t["p"] == pytest.approx(p, rel=1e-12) and t["ties"] is True and t["zeros"] == 1


@pytest.mark.parametrize("alt", ["two.sided", "less", "greater"])
def test_exact_conditional_rank_sum_vs_enumeration(r_session, tmp_path, alt):
    x = np.array([1.0, 2, 2, 4, 5, 5, 7])
    y = np.array([2.0, 3, 5, 6, 6, 8, 8, 9])
    ds = load(tmp_path, pd.DataFrame({"y": np.r_[x, y], "g": ["p"] * 7 + ["q"] * 8}), {"y": "continuous"})
    t = tab(run(r_session, ds, "mann_whitney", {"dependent": ["y"], "group": ["g"]}, {"method": "exact", "alternative": alt}),
            MW)[0]
    p, u = _enum_ranksum(x, y, alt.replace(".", "-"))
    assert t["U"] == u and t["p"] == pytest.approx(p, rel=1e-12)


@pytest.mark.parametrize("method", ["auto", "asymptotic"])
@pytest.mark.parametrize("alt", ["two.sided", "less", "greater"])
def test_signed_rank_and_mann_whitney_vs_scipy(r_session, tmp_path, method, alt):
    rng = np.random.default_rng(31)
    a, b = rng.normal(0.3, 1, 24), rng.normal(0, 1, 24)
    salt = alt.replace(".", "-")
    smeth = "exact" if method == "auto" else "approx"
    ds = load(tmp_path, pd.DataFrame({"a": a, "b": b}), {"a": "continuous", "b": "continuous"})
    t = tab(run(r_session, ds, "wilcoxon_paired", {"first": ["a"], "second": ["b"]}, {"method": method, "alternative": alt}), SR)[0]
    ref = st.wilcoxon(a - b, zero_method="wilcox", correction=False, alternative=salt, method=smeth)
    assert t["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    assert t["V"] == st.rankdata(np.abs(a - b))[(a - b) > 0].sum()
    ds = load(tmp_path, pd.DataFrame({"y": np.r_[a, b + 0.01], "g": ["x"] * 24 + ["y"] * 24}), {"y": "continuous"})
    t = tab(run(r_session, ds, "mann_whitney", {"dependent": ["y"], "group": ["g"]}, {"method": method, "alternative": alt}), MW)[0]
    ref = st.mannwhitneyu(a, b + 0.01, use_continuity=False, alternative=salt,
                          method="exact" if method == "auto" else "asymptotic")
    assert t["U"] == ref.statistic and t["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    if method == "asymptotic":
        z = (t["U"] - 24 * 24 / 2) / math.sqrt(24 * 24 * 49 / 12)
        lp = {"two.sided": math.log(2) + st.norm.logsf(abs(z)), "less": st.norm.logcdf(z), "greater": st.norm.logsf(z)}[alt]
        assert t["log10_p"] == pytest.approx(lp / math.log(10), rel=1e-10)


def test_one_sample_sign_and_signed_rank_vs_scipy(r_session, tmp_path):
    x = np.array([4.2, 5.1, 3.3, 5.0, 6.8, 5.0, 4.9, 7.2, 5.6, 3.1, 6.6, 5.0, 4.4])
    ds = load(tmp_path, pd.DataFrame({"x": x}), {"x": "continuous"})
    t = tab(run(r_session, ds, "sign_one_sample", {"dependent": ["x"]}, {"mu": 5.0, "alternative": "greater"}), "Sign test")[0]
    d = x - 5.0
    ref = st.binomtest(int((d > 0).sum()), int((d != 0).sum()), 0.5, alternative="greater")
    assert (t["zeros"], t["positive"], t["negative"]) == (3, 5, 5) and t["p"] == pytest.approx(ref.pvalue, rel=1e-12)
    ci = st.binomtest(5, 10, 0.5).proportion_ci(0.95, "exact")
    t2 = tab(run(r_session, ds, "sign_one_sample", {"dependent": ["x"]}, {"mu": 5.0}), "Sign test")[0]
    assert t2["ci_low"] == pytest.approx(ci.low, rel=1e-9) and t2["ci_high"] == pytest.approx(ci.high, rel=1e-9)
    t = tab(run(r_session, ds, "wilcoxon_one_sample", {"dependent": ["x"]}, {"mu": 5.0, "method": "asymptotic"}), SR)[0]
    ref = st.wilcoxon(d, zero_method="wilcox", correction=False, method="approx")
    assert t["zeros"] == 3 and t["n_nonzero"] == 10 and t["p"] == pytest.approx(ref.pvalue, rel=1e-9)


def test_kruskal_friedman_vs_scipy_with_missing_and_unbalanced(r_session, tmp_path):
    rng = np.random.default_rng(33)
    y = np.round(np.r_[rng.normal(0, 1, 9), rng.normal(0.8, 1, 23), rng.normal(0.2, 2, 14)], 1)
    g = ["c"] * 9 + ["a"] * 23 + ["b"] * 14
    df = pd.DataFrame({"y": y, "g": g})
    df.loc[[2, 30], "y"] = np.nan
    res = run(r_session, load(tmp_path, df, {"y": "continuous"}), "kruskal_wallis", {"dependent": ["y"], "group": ["g"]})
    cc = df.dropna()
    ref = st.kruskal(*[cc.y[cc.g == k] for k in ("a", "b", "c")])
    t = tab(res, "Kruskal-Wallis test")[0]
    assert t["H"] == pytest.approx(ref.statistic, rel=1e-10) and t["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    assert t["epsilon_squared"] == pytest.approx((ref.statistic - 2) / (len(cc) - 3), rel=1e-10) and res.n_used == 44
    M = np.round(rng.normal(0, 1, (15, 4)) + [0, 0.4, 0.9, 0.2], 0)
    dfm = pd.DataFrame(M, columns=list("pqrs"))
    dfm.loc[4, "q"] = np.nan
    res = run(r_session, load(tmp_path, dfm, {c: "continuous" for c in "pqrs"}), "friedman", {"conditions": list("pqrs")})
    cm = dfm.dropna().to_numpy()
    ref = st.friedmanchisquare(*cm.T)
    t = tab(res, "Friedman test")[0]
    assert t["blocks"] == 14 and t["Q"] == pytest.approx(ref.statistic, rel=1e-10) and t["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    assert t["kendalls_W"] == pytest.approx(ref.statistic / (14 * 3), rel=1e-10)


def test_kruskal_negative_epsilon_is_not_truncated(r_session, tmp_path):
    df = pd.DataFrame({"y": [1.0, 4, 2, 5, 3, 6, 2.5, 4.5, 3.5], "g": list("abcabcabc")})
    t = tab(run(r_session, load(tmp_path, df, {"y": "continuous"}), "kruskal_wallis", {"dependent": ["y"], "group": ["g"]}),
            "Kruskal-Wallis test")[0]
    ref = st.kruskal(*[df.y[df.g == k] for k in "abc"])
    assert t["epsilon_squared"] == pytest.approx((ref.statistic - 2) / 6, rel=1e-10) and t["epsilon_squared"] < 0


@pytest.mark.parametrize("adjust", ["holm", "BH", "bonferroni", "none"])
def test_dunn_vs_independent_formula(r_session, tmp_path, adjust):
    from statsmodels.stats.multitest import multipletests

    rng = np.random.default_rng(36)
    y = np.round(np.r_[rng.normal(0, 1, 12), rng.normal(1, 1, 17), rng.normal(0.4, 1, 10), rng.normal(1.3, 1, 8)], 1)
    g = np.array(["w"] * 12 + ["x"] * 17 + ["y"] * 10 + ["z"] * 8)
    res = run(r_session, load(tmp_path, pd.DataFrame({"y": y, "g": g}), {"y": "continuous"}), "dunn",
              {"dependent": ["y"], "group": ["g"]}, {"adjust": adjust})
    r = st.rankdata(y)
    N = len(y)
    _, t = np.unique(y, return_counts=True)
    var = N * (N + 1) / 12 - (t ** 3 - t).sum() / (12 * (N - 1))
    lv = ["w", "x", "y", "z"]
    raw, zs = [], []
    for i, j in itertools.combinations(range(4), 2):
        a, b = g == lv[i], g == lv[j]
        z = (r[a].mean() - r[b].mean()) / math.sqrt(var * (1 / a.sum() + 1 / b.sum()))
        zs.append(z)
        raw.append(2 * st.norm.sf(abs(z)))
    d = tab(res, "Dunn pairwise comparisons")
    assert [x["z"] for x in d] == pytest.approx(zs, rel=1e-10) and [x["p"] for x in d] == pytest.approx(raw, rel=1e-9)
    adj = raw if adjust == "none" else multipletests(raw, method={"holm": "holm", "BH": "fdr_bh", "bonferroni": "bonferroni"}[adjust])[1]
    assert [x["p_adjusted"] for x in d] == pytest.approx(list(adj), rel=1e-9)


def test_ks_vs_scipy_and_ties_policy(r_session, tmp_path):
    rng = np.random.default_rng(35)
    x, y = rng.normal(0, 1, 30), rng.normal(0.5, 1.4, 41)
    ds = load(tmp_path, pd.DataFrame({"y": np.r_[x, y], "g": ["a"] * 30 + ["b"] * 41}), {"y": "continuous"})
    for method, smeth in (("auto", "exact"), ("exact", "exact")):
        t = tab(run(r_session, ds, "ks_two_sample", {"dependent": ["y"], "group": ["g"]}, {"method": method}),
                "Two-sample Kolmogorov-Smirnov test")[0]
        ref = st.ks_2samp(x, y, method=smeth)
        assert t["D"] == pytest.approx(ref.statistic, rel=1e-12) and t["p"] == pytest.approx(ref.pvalue, rel=1e-6)
    t = tab(run(r_session, ds, "ks_two_sample", {"dependent": ["y"], "group": ["g"]}, {"method": "asymptotic"}),
            "Two-sample Kolmogorov-Smirnov test")[0]
    en = 30 * 41 / 71
    assert t["p"] == pytest.approx(st.kstwobign.sf(math.sqrt(en) * t["D"]), rel=1e-6)    # Kolmogorov limit
    tied = load(tmp_path, pd.DataFrame({"y": [1.0, 2, 2, 3, 4, 2, 3, 3, 5, 6], "g": list("aaaaabbbbb")}), {"y": "continuous"})
    res = run(r_session, tied, "ks_two_sample", {"dependent": ["y"], "group": ["g"]}, {"method": "exact"})
    assert res.status is Status.FAILED and "Exact p-value refused" in errors(res)
    res = run(r_session, tied, "ks_two_sample", {"dependent": ["y"], "group": ["g"]}, {"method": "auto"})
    t = tab(res, "Two-sample Kolmogorov-Smirnov test")[0]
    assert t["method"] == "asymptotic Kolmogorov limit" and t["ties"] is True and res.status is Status.WARNING
    assert t["D"] == pytest.approx(st.ks_2samp([1, 2, 2, 3, 4], [2, 3, 3, 5, 6]).statistic, rel=1e-12)


def test_ordinal_variable_ranked_by_category_order(r_session, tmp_path):
    """An ordinal variable is ranked by its category positions (explicit order), never by raw codes."""
    df = pd.DataFrame({"y": [1, 2, 3, 1, 3, 3, 2, 1, 2, 3, 1, 1], "g": list("aaaaaabbbbbb")}).astype({"y": float})
    ds = load(tmp_path, df, {"y": "ordinal"})
    ds.set_variable_field("y", "category_order", [3.0, 1.0, 2.0])
    t = tab(run(r_session, ds, "mann_whitney", {"dependent": ["y"], "group": ["g"]}, {"method": "asymptotic"}), MW)[0]
    pos = df.y.map({3.0: 1, 1.0: 2, 2.0: 3})
    ref = st.mannwhitneyu(pos[:6], pos[6:], use_continuity=False, method="asymptotic")
    assert t["U"] == ref.statistic and t["p"] == pytest.approx(ref.pvalue, rel=1e-9)


def test_ordinal_scale_policy_for_within_case_designs(r_session, tmp_path):
    df = pd.DataFrame({"v1": [1, 2, 3, 2, 1, 3], "v2": [2, 2, 3, 3, 1, 2], "v3": [2, 3, 3, 3, 2, 3]}).astype(float)
    ds = load(tmp_path, df, {c: "ordinal" for c in df.columns})
    with pytest.raises(AnalysisInputError, match="share one category scale"):        # v3 has categories 2, 3 only
        run(None, ds, "friedman", {"conditions": ["v1", "v2", "v3"]})
    with pytest.raises(AnalysisInputError, match="needs interval values"):
        run(None, ds, "wilcoxon_paired", {"first": ["v1"], "second": ["v2"]})
    t = tab(run(r_session, ds, "sign_paired", {"first": ["v1"], "second": ["v2"]}), "Sign test")[0]
    assert (t["positive"], t["negative"], t["zeros"]) == (1, 2, 3)      # positions on the shared scale 1 < 2 < 3


def test_forced_exact_beyond_limit_is_refused_not_switched(r_session, tmp_path):
    rng = np.random.default_rng(37)
    ds = load(tmp_path, pd.DataFrame({"y": rng.normal(0, 1, 120), "g": ["a"] * 60 + ["b"] * 60}), {"y": "continuous"})
    res = run(r_session, ds, "mann_whitney", {"dependent": ["y"], "group": ["g"]}, {"method": "exact"})
    assert res.status is Status.FAILED and "Exact p-value refused" in errors(res) and not res.tables


def test_pairwise_paired_family_untested_pair_and_design_checks(r_session, tmp_path):
    df = pd.DataFrame({"a": [1.0, 2, 3, 4, 5, 6], "b": [1.0, 2, 3, 4, 5, 6], "c": [2.0, 2.5, 4, 3, 7, 9]})
    res = run(r_session, load(tmp_path, df, {c: "continuous" for c in "abc"}), "pairwise_wilcoxon",
              {"conditions": list("abc")}, {"design": "paired"})
    pw = tab(res, "Pairwise Wilcoxon tests")
    assert pw[0]["p"] is None and pw[0]["method"].startswith("untested") and pw[0]["p_adjusted"] is None
    tested = [r["p"] for r in pw[1:]]
    from statsmodels.stats.multitest import multipletests
    assert [r["p_adjusted"] for r in pw[1:]] == pytest.approx(list(multipletests(tested, method="holm")[1]), rel=1e-9)
    ds = load(tmp_path, pd.DataFrame({"y": [1.0, 2, 3, 4], "g": list("abab"), "c": [1.0, 2, 3, 5]}),
              {"y": "continuous", "c": "continuous"})
    with pytest.raises(AnalysisInputError, match="independent design needs"):
        run(None, ds, "pairwise_wilcoxon", {"conditions": ["y", "c"]}, {"design": "independent"})
    with pytest.raises(AnalysisInputError, match="paired design needs 3"):
        run(None, ds, "pairwise_wilcoxon", {"dependent": ["y"], "group": ["g"]}, {"design": "paired"})


def test_fixture_files_are_pinned():
    for rel in ("PF002/SX006_Independent.csv", "PF002/SX006_Paired.csv", "PF002/expected.csv", "PF002/expected_status.csv",
                "PF010_012/expected.csv", "PF010_012/expected_status.csv", "PF019_031/SX001_Independent_Groups.csv",
                "PF019_031/SX002_Paired_Repeated.csv", "PF019_031/expected.csv"):
        pinned(rel)
