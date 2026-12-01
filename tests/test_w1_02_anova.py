"""W1.02 ANOVA family enhancements (Milestone A C05, C06, C09, C10; owner decision A-01).

Oracles: statsmodels OLS + anova_lm (one-way sums of squares), SciPy Welch t tests with statsmodels multipletests
(pairwise family), and an own numpy implementation of the univariate repeated-measures F with Greenhouse-Geisser and
Huynh-Feldt epsilons (orthonormal contrasts). Expected values are never copied from application output.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

REL = 1e-9


def _load(tmp_path, df, name="a.csv"):
    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if v in ("y", "score") and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _tab(res, name):
    t = next(t for t in res.tables if t.name == name)
    return [dict(zip(t.columns, r)) for r in t.rows], t.notes


@pytest.mark.parametrize("shift", [0.9, 0.0])          # a real effect, and none (omega^2 then negative: not truncated)
def test_c05_one_way_eta2_and_untruncated_omega2(r_session, tmp_path, shift):
    import statsmodels.api as sm
    from statsmodels.formula.api import ols

    rng = np.random.default_rng(91)
    g = np.repeat(["a", "b", "c"], [9, 12, 7])
    y = rng.normal(0, 1, len(g)) + np.where(g == "b", shift, 0.0)
    if shift == 0.0:
        y = y - np.array([y[g == lv].mean() for lv in g]) + y.mean()   # identical group means: SS_effect ~ 0
        y[0] += 0.05
    df = pd.DataFrame({"y": y, "g": g})
    res, _ = run_analysis(r_session, _load(tmp_path, df), BY_KEY["anova_oneway"], {"dependent": ["y"], "factors": ["g"]}, {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert "Effect sizes (one-way)" not in [t.name for t in res.tables]   # accepted adapter inventory (ATA-003) kept
    (row,), notes = _tab(res, "ANOVA table")
    a = sm.stats.anova_lm(ols("y ~ C(g)", df).fit(), typ=1)
    sse, ssr, mse, dfe = a.sum_sq.iloc[0], a.sum_sq.iloc[1], a.mean_sq.iloc[1], a.df.iloc[0]
    e = {"eta squared": row["eta2"], "omega squared": row["omega2"]}
    assert e["eta squared"] == pytest.approx(sse / (sse + ssr), rel=REL)
    assert e["omega squared"] == pytest.approx((sse - dfe * mse) / (sse + ssr + mse), rel=1e-8, abs=1e-12)
    if shift == 0.0:
        assert e["omega squared"] < 0                       # unbiased estimate kept as computed
    assert "not truncated" in notes and "clinical" in notes


@pytest.mark.parametrize("adjust,method", [("holm", "holm"), ("BH", "fdr_bh"), ("bonferroni", "bonferroni"), ("none", None)])
def test_c06_welch_anova_pairwise_welch_tests(r_session, tmp_path, adjust, method):
    from statsmodels.stats.multitest import multipletests

    rng = np.random.default_rng(92)
    sizes, sds, means = {"a": 10, "b": 16, "c": 8, "d": 13}, {"a": 1, "b": 3, "c": 0.5, "d": 2}, {"a": 0, "b": 1.2, "c": 0.4, "d": 2}
    df = pd.DataFrame({"y": np.concatenate([rng.normal(means[k], sds[k], n) for k, n in sizes.items()]),
                       "g": np.concatenate([[k] * n for k, n in sizes.items()])})
    res, _ = run_analysis(r_session, _load(tmp_path, df), BY_KEY["anova_welch"], {"dependent": ["y"], "factor": ["g"]},
                          {"adjust": adjust, "conf": 0.9})
    rows, notes = _tab(res, "Pairwise Welch t-tests")
    pairs = list(itertools.combinations("abcd", 2))
    assert [(r["first"], r["second"]) for r in rows] == pairs
    raw = []
    for r, (u, v) in zip(rows, pairs):
        x1, x2 = df.y[df.g == u].to_numpy(), df.y[df.g == v].to_numpy()
        ref = st.ttest_ind(x1, x2, equal_var=False)
        ci = ref.confidence_interval(0.9)
        assert r["difference"] == pytest.approx(x1.mean() - x2.mean(), rel=REL)
        assert (r["t"], r["df"], r["p"]) == (pytest.approx(ref.statistic, rel=REL), pytest.approx(ref.df, rel=REL),
                                             pytest.approx(ref.pvalue, rel=REL))
        assert (r["ci_low"], r["ci_high"]) == (pytest.approx(ci.low, rel=REL), pytest.approx(ci.high, rel=REL))
        assert r["log10_p"] == pytest.approx(np.log10(ref.pvalue), rel=1e-9)
        raw.append(ref.pvalue)
    want = raw if method is None else multipletests(raw, method=method)[1]
    assert [r["p_adjusted"] for r in rows] == [pytest.approx(w, rel=1e-9) for w in want]
    assert "unadjusted" in notes and adjust in notes
    assert BY_KEY["anova_welch"].options[0].key == "adjust" and "tukey" not in [c[0] for c in BY_KEY["anova_welch"].options[0].choices]


def _rm_oracle(Y: np.ndarray):
    """Univariate RM ANOVA for one within factor (n subjects x k levels) with GG and HF epsilons."""
    n, k = Y.shape
    gm = Y.mean()
    ss_cond = n * ((Y.mean(axis=0) - gm) ** 2).sum()
    ss_subj = k * ((Y.mean(axis=1) - gm) ** 2).sum()
    ss_err = ((Y - gm) ** 2).sum() - ss_cond - ss_subj
    df1, df2 = k - 1, (k - 1) * (n - 1)
    F = (ss_cond / df1) / (ss_err / df2)
    # orthonormal contrasts (Helmert, normalized)
    C = np.zeros((k - 1, k))
    for i in range(1, k):
        C[i - 1, :i] = 1.0
        C[i - 1, i] = -i
        C[i - 1] /= np.linalg.norm(C[i - 1])
    S = np.cov(Y @ C.T, rowvar=False)
    gg = np.trace(S) ** 2 / ((k - 1) * np.trace(S @ S))
    hf = (n * (k - 1) * gg - 2) / ((k - 1) * (n - 1 - (k - 1) * gg))
    p = st.f.sf(F, df1, df2)
    return F, df1, df2, p, gg, st.f.sf(F, gg * df1, gg * df2), hf, st.f.sf(F, min(1, hf) * df1, min(1, hf) * df2)


def test_c09_uncorrected_gg_and_hf_side_by_side(r_session, tmp_path):
    rng = np.random.default_rng(93)
    n, k = 14, 4
    subj = rng.normal(0, 2, n)[:, None]
    Y = subj + np.array([0, 0.4, 0.9, 1.0]) + rng.normal(0, 1, (n, k)) * np.array([0.5, 1, 1.5, 2.5])   # non-spherical
    long = pd.DataFrame({"id": np.repeat(np.arange(n), k), "cond": np.tile(["t1", "t2", "t3", "t4"], n), "y": Y.ravel()})
    res, _ = run_analysis(r_session, _load(tmp_path, long), BY_KEY["anova_rm"],
                          {"dependent": ["y"], "id": ["id"], "within": ["cond"]}, {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    (row,), notes = _tab(res, "Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt")
    F, df1, df2, p, gg, p_gg, hf, p_hf = _rm_oracle(Y)
    assert row["F"] == pytest.approx(F, rel=1e-9) and (row["df1"], row["df2"]) == (df1, df2)
    assert row["p_uncorrected"] == pytest.approx(p, rel=1e-8)
    assert row["GG_epsilon"] == pytest.approx(gg, rel=1e-9) and row["p_GG"] == pytest.approx(p_gg, rel=1e-8)
    assert row["df1_GG"] == pytest.approx(gg * df1, rel=1e-9) and row["df2_GG"] == pytest.approx(gg * df2, rel=1e-9)
    assert row["HF_epsilon"] == pytest.approx(hf, rel=1e-9) and row["p_HF"] == pytest.approx(p_hf, rel=1e-8)
    assert "primary" in notes
    (main,), _ = _tab(res, "ANOVA table")
    assert main["p"] == pytest.approx(p_gg, rel=1e-8)               # the ANOVA table keeps GG as the default


@pytest.mark.parametrize("adjust,expect", [("holm", "simultaneous"), ("tukey", "tukey"), ("none", "unadjusted")])
def test_c10_pairwise_notes_state_the_interval_adjustment_separately(r_session, tmp_path, adjust, expect):
    rng = np.random.default_rng(94)
    g = np.repeat(["a", "b", "c"], 10)
    df = pd.DataFrame({"y": rng.normal(0, 1, 30) + (g == "c"), "g": g})
    res, _ = run_analysis(r_session, _load(tmp_path, df), BY_KEY["anova_oneway"], {"dependent": ["y"], "factors": ["g"]},
                          {"adjust": adjust})
    _, notes = _tab(res, "Pairwise comparisons: g")
    assert f"p-values adjusted: {adjust}" in notes and "Confidence intervals: " in notes
    assert expect in notes.split("Confidence intervals: ")[1].lower()


# ------------------------------------------------------------------------------------------- C17 partial correlation

def test_c17_partial_pearson_ci_and_small_sample_refusal(r_session, tmp_path):
    rng = np.random.default_rng(95)
    n = 30
    z1, z2 = rng.normal(0, 1, n), rng.normal(0, 1, n)
    x = 0.6 * z1 + rng.normal(0, 1, n)
    y = 0.4 * x - 0.5 * z2 + rng.normal(0, 1, n)
    df = pd.DataFrame({"x": x, "score": y, "z1": z1, "z2": z2})
    ds = _load(tmp_path, df)
    for v in ("x", "z1", "z2"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["cor_partial"], {"x": ["x"], "y": ["score"], "controls": ["z1", "z2"]},
                          {"conf": 0.9})
    (row,), notes = _tab(res, "Partial correlation")
    Z = np.column_stack([np.ones(n), z1, z2])
    rx = x - Z @ np.linalg.lstsq(Z, x, rcond=None)[0]
    ry = y - Z @ np.linalg.lstsq(Z, y, rcond=None)[0]
    r = np.corrcoef(rx, ry)[0, 1]                               # residual correlation (independent oracle)
    se = 1 / np.sqrt(n - 3 - 2)
    zc = st.norm.ppf(0.95)
    assert row["r_partial"] == pytest.approx(r, rel=1e-9)
    assert (row["ci_low"], row["ci_high"]) == (pytest.approx(np.tanh(np.arctanh(r) - zc * se), rel=1e-9),
                                               pytest.approx(np.tanh(np.arctanh(r) + zc * se), rel=1e-9))
    t = r * np.sqrt((n - 2 - 2) / (1 - r * r))
    assert row["statistic"] == pytest.approx(t, rel=1e-8) and row["p"] == pytest.approx(2 * st.t.sf(abs(t), n - 4), rel=1e-7)
    small = df.iloc[:5]                                         # n - 3 - k = 0: no interval, stated
    res2, _ = run_analysis(r_session, _load(tmp_path, small, "s.csv"), BY_KEY["cor_partial"],
                           {"x": ["x"], "y": ["score"], "controls": ["z1", "z2"]}, {})
    assert res2.status in (Status.OK, Status.WARNING), res2.messages     # the test itself is still reported
    (row2,), notes2 = _tab(res2, "Partial correlation")
    assert row2["ci_low"] is None and row2["ci_high"] is None and "n - 3 - k > 0" in notes2


# ------------------------------------------------------------------------------------------- C12 nested OLS (PF018)

def test_c12_hierarchical_step_matches_pf018_nested_keys(r_session, tmp_path):
    from pathlib import Path

    fix = Path(__file__).parent / "fixtures" / "a3" / "PF010_012" / "SX001_Independent_Groups.csv"   # same SX001 bytes
    d = pd.read_csv(fix)
    d = d[d[["Score_MAR", "Stress", "Age"]].notna().all(axis=1)].copy()
    d["z"] = (d["Age"] - 50) / 10
    p = tmp_path / "pf018.csv"
    d[["Score_MAR", "Stress", "z"]].to_csv(p, index=False)
    ds = import_file(p)
    for v in ("Score_MAR", "Stress", "z"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["lm_hierarchical"],
                          {"dependent": ["Score_MAR"], "block1": ["Stress"], "block2": ["z"]}, {})
    rows, notes = _tab(res, "Hierarchical steps")
    s2 = rows[1]
    # PF018 (PF013_018/evidence/expected.csv, tolerance 1e-8 abs + 2e-7 rel there)
    want = {"full_r2": 0.054470804461976385, "reduced_r2": 0.048635711131888693, "delta_r2": 0.0058350933300876928,
            "F": 1.5674965012570667, "p": 0.21172261483753221, "partial_r2": 0.0061333953758448958, "f2": 0.006171246067941262}
    got = {"full_r2": s2["R2"], "reduced_r2": rows[0]["R2"], "delta_r2": s2["delta_R2"], "F": s2["F_change"],
           "p": s2["p_change"], "partial_r2": s2["partial_R2"], "f2": s2["f2"]}
    for k, v in want.items():
        assert got[k] == pytest.approx(v, rel=2e-7, abs=1e-8), k
    assert res.n_used == 257 and s2["df1"] == 1
    assert s2["log10_p_change"] == pytest.approx(np.log10(0.21172261483753221), rel=1e-7)
    assert "INCREMENTAL f2" in notes and "not the change in R2" in notes


# ------------------------------------------------------------------------------------------- C15 / C16 correlations

@pytest.mark.parametrize("method,ties,n", [("pearson", False, 25), ("spearman", False, 7), ("spearman", False, 25),
                                          ("spearman", True, 25), ("spearman", False, 1400)])
def test_c15_c16_p_method_is_recorded(r_session, tmp_path, method, ties, n):
    rng = np.random.default_rng(96)
    x = rng.normal(0, 1, n)
    y = 0.3 * x + rng.normal(0, 1, n)
    if ties:
        x = np.round(x, 0)
    df = pd.DataFrame({"x": x, "score": y})
    ds = _load(tmp_path, df)
    if ds.var("x").measure.value != "continuous":
        ds.set_variable_field("x", "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["cor_pair"], {"x": ["x"], "y": ["score"]}, {"method": method})
    (row,), _ = _tab(res, f"{method.capitalize()} correlation")
    if method == "pearson":
        ref = st.pearsonr(x, y)
        assert row["p_method"] == "t on n - 2 df" and row["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    else:
        assert row["r"] == pytest.approx(st.spearmanr(x, y).statistic, rel=1e-12)
        # R's AS 89 is exact only up to n = 9; Edgeworth below 1290; asymptotic t from 1290 (ALPHA3-AUD4B AUD4B-13)
        want = ("asymptotic t" if ties or n >= 1290 else "exact (AS 89" if n <= 9 else "AS 89 Edgeworth")
        assert row["p_method"].startswith(want)
        if n <= 9 and not ties:                                     # exact means exact: full permutation enumeration
            import itertools

            ry, rx = st.rankdata(y), st.rankdata(x)
            obs = abs(np.corrcoef(rx, ry)[0, 1])
            perms = [abs(np.corrcoef(rx, np.array(q))[0, 1]) for q in itertools.permutations(ry)]
            assert row["p"] == pytest.approx(np.mean(np.array(perms) >= obs - 1e-12), rel=1e-9)
        if ties:
            r = row["r"]
            t = r * np.sqrt((n - 2) / (1 - r * r))
            assert row["p"] == pytest.approx(2 * st.t.sf(abs(t), n - 2), rel=1e-9)


def test_c15_perfect_correlation_is_stated(r_session, tmp_path):
    df = pd.DataFrame({"x": np.arange(10, dtype=float), "score": 2 * np.arange(10, dtype=float) + 1})
    ds = _load(tmp_path, df)
    if ds.var("x").measure.value != "continuous":
        ds.set_variable_field("x", "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["cor_pair"], {"x": ["x"], "y": ["score"]}, {})
    (row,), _ = _tab(res, "Pearson correlation")
    assert row["r"] == pytest.approx(1.0) and row["ci_low"] is None and res.status is Status.WARNING
    assert any("Perfect correlation" in m for m in res.messages)


# ------------------------------------------------------------------------------------------- C18 Kendall tau-b

def test_c18_kendall_pf023_tied_asymptotic(r_session, tmp_path):
    """PF023 kendall.1 / .2: Stress vs OrdinalRating on SX001, tau-b, asymptotic, no continuity (PF023 tolerance)."""
    from pathlib import Path

    fix = Path(__file__).parent / "fixtures" / "a3" / "PF010_012" / "SX001_Independent_Groups.csv"
    d = pd.read_csv(fix)[["Stress", "OrdinalRating"]]
    ds = import_file(fix)
    for v in ("Stress", "OrdinalRating"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["cor_pair"], {"x": ["Stress"], "y": ["OrdinalRating"]}, {"method": "kendall"})
    (row,), notes = _tab(res, "Kendall tau-b correlation")
    assert row["r"] == pytest.approx(0.29646837497549589, rel=2e-6, abs=2e-9)
    assert row["p"] == pytest.approx(3.3780705359156921e-12, rel=2e-6)
    ref = st.kendalltau(d.Stress, d.OrdinalRating, variant="b", method="asymptotic")   # independent tau-b oracle
    assert row["r"] == pytest.approx(ref.statistic, rel=1e-12) and row["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    assert row["p_method"].startswith("asymptotic normal, tie-corrected") and row["ci_low"] is None


def test_c18_kendall_exact_without_ties(r_session, tmp_path):
    rng = np.random.default_rng(97)
    x = rng.normal(size=20)
    y = 0.5 * x + rng.normal(size=20)
    ds = _load(tmp_path, pd.DataFrame({"x": x, "score": y}))
    if ds.var("x").measure.value != "continuous":
        ds.set_variable_field("x", "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["cor_pair"], {"x": ["x"], "y": ["score"]}, {"method": "kendall"})
    (row,), _ = _tab(res, "Kendall tau-b correlation")
    ref = st.kendalltau(x, y, method="exact")
    assert row["r"] == pytest.approx(ref.statistic, rel=1e-12) and row["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    assert row["p_method"].startswith("exact permutation")
