"""W1.03 categorical tests C19-C22, C25, C26 (Milestone A section 3.3, owner decision A-02).

R0 anchors (exact configuration, archived per-key tolerance):
  - PF022 (PF019_031/expected.csv): binom.{0.20, 7.20, 20.20, 35.80}.1-6 (proportion, exact p vs p0 = .4, Clopper-Pearson
    limits, Wilson limits = prop.test(correct = FALSE)), two.prop.1-2 (pooled score chi-square and p for
    [[18, 42], [9, 51]]), rd.1-4 (estimate, unpooled SE, Wald limits), rr.1-3 (Katz log), gof.1-2
    (counts 18 / 30 / 12 vs .25 / .5 / .25), cochran.1-3 (SX002 Event_Pre / Event_Post / Event_Followup);
  - PF002 (SX006): binomial_boundary (0 of 8 vs .5), mcnemar_exact (BinaryPre vs BinaryPost), mcnemar_no_discordance
    (status NO_INFORMATIVE_PAIRS).
Independent oracles: SciPy (binomtest, chisquare) and statsmodels (proportion_confint, proportions_ztest,
confint_proportions_2indep, mcnemar, cochrans_q). Expected values are never taken from application output.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st
from w103_util import close, errors, load, pf_keys, pinned, rows, run, tab

from statexplore.analysis.framework import AnalysisInputError
from statexplore.core.importers import import_file
from statexplore.core.schema import Status


def _labelled_binary(tmp_path, k, n, name="b.sav"):
    """k events (code 1) among n rows, both categories value-labelled (an unobserved category stays choosable)."""
    import pyreadstat

    df = pd.DataFrame({"y": [1.0] * k + [0.0] * (n - k)})
    p = tmp_path / name
    pyreadstat.write_sav(df, str(p), variable_value_labels={"y": {0.0: "no", 1.0: "yes"}},
                         variable_measure={"y": "nominal"})
    return import_file(p)


def _counts_frame(tmp_path, counts: dict[str, int], col="y"):
    vals = [c for c, k in counts.items() for _ in range(k)]
    return load(tmp_path, pd.DataFrame({col: vals}))


# ------------------------------------------------------------------------------------------------------- C21 / C19

@pytest.mark.parametrize("k,n", [(0, 20), (7, 20), (20, 20), (35, 80)])
def test_pf022_binomial_and_wilson_every_key(r_session, tmp_path, k, n):
    keys = pf_keys("PF019_031/expected.csv", "PF022", f"binom.{k}.{n}.")
    assert len(keys) == 6
    ds = _labelled_binary(tmp_path, k, n)
    ex = tab(run(r_session, ds, "binom_exact", {"outcome": ["y"]}, {"event": 1.0, "p0": 0.4}), "Exact binomial test")[0]
    sc = run(r_session, ds, "prop_one", {"outcome": ["y"]}, {"event": 1.0, "p0": 0.4})
    s = tab(sc, "One-proportion score test")[0]
    got = {1: ex["proportion"], 2: ex["p"], 3: ex["ci_low"], 4: ex["ci_high"], 5: s["ci_low"], 6: s["ci_high"]}
    for i, want in ((i, keys[f"binom.{k}.{n}.{i}"]) for i in range(1, 7)):
        assert close(got[i], *want), f"binom.{k}.{n}.{i}: app {got[i]!r} vs PF022 {want[0]!r}"
    assert ex["events"] == k and ex["n"] == n and s["ci_method"] == "Wilson score"


def test_pf002_binomial_boundary(r_session, tmp_path):
    exp = {r["metric"]: r for r in rows("PF002/expected.csv") if r["case"] == "binomial_boundary"}
    ds = _labelled_binary(tmp_path, 0, 8)
    r = tab(run(r_session, ds, "binom_exact", {"outcome": ["y"]}, {"event": 1.0, "p0": 0.5}), "Exact binomial test")[0]
    assert r["events"] == int(float(exp["successes"]["value"])) and r["n"] == int(float(exp["n"]["value"]))
    assert close(r["p"], float(exp["p_value"]["value"]), 0, float(exp["p_value"]["rel_tol"]))


@pytest.mark.parametrize("k,n,p0,alt", [(3, 17, 0.4, "two.sided"), (13, 17, 0.5, "greater"), (2, 40, 0.2, "less"),
                                        (0, 12, 0.3, "two.sided"), (12, 12, 0.7, "less")])
def test_binomial_vs_scipy_all_alternatives(r_session, tmp_path, k, n, p0, alt):
    ds = _labelled_binary(tmp_path, k, n)
    r = tab(run(r_session, ds, "binom_exact", {"outcome": ["y"]}, {"event": 1.0, "p0": p0, "alternative": alt,
                                                                    "conf": 0.9}), "Exact binomial test")[0]
    ref = st.binomtest(k, n, p0, alternative=alt.replace(".", "-"))
    ci = ref.proportion_ci(confidence_level=0.9, method="exact")
    assert r["p"] == pytest.approx(ref.pvalue, rel=1e-10)
    assert r["ci_low"] == pytest.approx(ci.low, rel=1e-8, abs=1e-12) and r["ci_high"] == pytest.approx(ci.high, rel=1e-8, abs=1e-12)
    assert r["log10_p"] == pytest.approx(math.log10(ref.pvalue), rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("k,n,p0,alt,correct", [(7, 20, 0.4, "two.sided", False), (35, 80, 0.5, "greater", False),
                                                (9, 50, 0.3, "less", False), (7, 20, 0.4, "two.sided", True),
                                                (35, 80, 0.5, "greater", True)])
def test_one_proportion_score_vs_independent_formula(r_session, tmp_path, k, n, p0, alt, correct):
    from statsmodels.stats.proportion import proportion_confint

    ds = _labelled_binary(tmp_path, k, n)
    res = run(r_session, ds, "prop_one", {"outcome": ["y"]}, {"event": 1.0, "p0": p0, "alternative": alt, "correct": correct})
    r = tab(res, "One-proportion score test")[0]
    dev = abs(k - n * p0)
    stat = (dev - (min(0.5, dev) if correct else 0.0)) ** 2 / (n * p0 * (1 - p0))
    if alt == "two.sided":
        p = st.chi2.sf(stat, 1)
    else:
        z = math.copysign(math.sqrt(stat), k / n - p0)
        p = st.norm.cdf(z) if alt == "less" else st.norm.sf(z)
    assert r["chi_square"] == pytest.approx(stat, rel=1e-10) and r["p"] == pytest.approx(p, rel=1e-9)
    assert ("no continuity correction" in r["test_method"]) is (not correct) and ("continuity" in r["ci_method"]) is correct
    if not correct and alt == "two.sided":
        lo, hi = proportion_confint(k, n, alpha=0.05, method="wilson")
        assert r["ci_low"] == pytest.approx(lo, rel=1e-9) and r["ci_high"] == pytest.approx(hi, rel=1e-9)
    if correct:                                             # continuity-corrected Wilson is wider than the plain one
        lo, hi = proportion_confint(k, n, alpha=0.05, method="wilson")
        assert alt != "two.sided" or (r["ci_low"] < lo and r["ci_high"] > hi)


def test_one_proportion_small_counts_warn_without_substitution(r_session, tmp_path):
    res = run(r_session, _labelled_binary(tmp_path, 1, 9), "prop_one", {"outcome": ["y"]}, {"event": 1.0, "p0": 0.3})
    assert res.status is Status.WARNING and "exact binomial test is available" in errors(res)
    assert [t.name for t in res.tables] == ["One-proportion score test"]


def test_multicategory_outcome_pools_non_events_explicitly(r_session, tmp_path):
    ds = _counts_frame(tmp_path, {"red": 6, "green": 9, "blue": 5})
    res = run(r_session, ds, "binom_exact", {"outcome": ["y"]}, {"event": "green", "p0": 0.5})
    r = tab(res, "Exact binomial test")[0]
    assert r["events"] == 9 and r["n"] == 20 and r["p"] == pytest.approx(st.binomtest(9, 20, 0.5).pvalue, rel=1e-10)
    assert "2 other categories pooled" in res.tables[0].notes


# ------------------------------------------------------------------------------------------------------------- C20

def _two_by_two(tmp_path, e1, n1, e2, n2):
    g = ["A"] * n1 + ["B"] * n2
    y = ["event"] * e1 + ["none"] * (n1 - e1) + ["event"] * e2 + ["none"] * (n2 - e2)
    return load(tmp_path, pd.DataFrame({"y": y, "g": g}))


def test_pf022_two_proportions_rd_rr(r_session, tmp_path):
    keys = pf_keys("PF019_031/expected.csv", "PF022")
    res = run(r_session, _two_by_two(tmp_path, 18, 60, 9, 60), "prop_two", {"outcome": ["y"], "group": ["g"]},
              {"event": "event", "group1": "A", "group2": "B"})
    assert res.status is Status.OK, errors(res)
    t = tab(res, "Two-proportion test")[0]
    assert close(t["chi_square"], *keys["two.prop.1"]) and close(t["p"], *keys["two.prop.2"])
    eff = tab(res, "Effect measures (unadjusted)")
    wald = next(e for e in eff if e["measure"] == "Risk difference" and e["ci_method"].startswith("Wald"))
    for i, v in enumerate((wald["estimate"], wald["se"], wald["ci_low"], wald["ci_high"]), start=1):
        assert close(v, *keys[f"rd.{i}"]), (f"rd.{i}", v)
    rr = next(e for e in eff if e["measure"] == "Risk ratio")
    for i, v in enumerate((rr["estimate"], rr["ci_low"], rr["ci_high"]), start=1):
        assert close(v, *keys[f"rr.{i}"]), (f"rr.{i}", v)


@pytest.mark.parametrize("e1,n1,e2,n2,alt", [(18, 60, 9, 60, "two.sided"), (5, 23, 14, 31, "less"),
                                             (30, 41, 12, 37, "greater")])
def test_two_proportions_vs_statsmodels(r_session, tmp_path, e1, n1, e2, n2, alt):
    from statsmodels.stats.proportion import confint_proportions_2indep, proportions_ztest

    res = run(r_session, _two_by_two(tmp_path, e1, n1, e2, n2), "prop_two", {"outcome": ["y"], "group": ["g"]},
              {"event": "event", "alternative": alt})
    t = tab(res, "Two-proportion test")[0]
    z, _p = proportions_ztest([e1, e2], [n1, n2])
    p = {"two.sided": 2 * st.norm.sf(abs(z)), "less": st.norm.cdf(z), "greater": st.norm.sf(z)}[alt]
    assert t["chi_square"] == pytest.approx(z * z, rel=1e-10) and t["p"] == pytest.approx(p, rel=1e-9)
    eff = {(e["measure"], e["ci_method"].split(" ")[0]): e for e in tab(res, "Effect measures (unadjusted)")}
    for (meas, word), (compare, method) in {("Risk difference", "Newcombe"): ("diff", "newcomb"),
                                            ("Risk difference", "Wald,"): ("diff", "wald"),
                                            ("Risk ratio", "Katz"): ("ratio", "log"),
                                            ("Odds ratio", "Woolf"): ("odds-ratio", "logit")}.items():
        lo, hi = confint_proportions_2indep(e1, n1, e2, n2, method=method, compare=compare)
        e = eff[(meas, word)]
        assert e["ci_low"] == pytest.approx(lo, rel=1e-8) and e["ci_high"] == pytest.approx(hi, rel=1e-8), (meas, word)


def test_two_proportions_zero_cell_and_no_variation(r_session, tmp_path):
    res = run(r_session, _two_by_two(tmp_path, 0, 15, 6, 14), "prop_two", {"outcome": ["y"], "group": ["g"]},
              {"event": "event"})
    eff = {e["measure"] + e["ci_method"][:4]: e for e in tab(res, "Effect measures (unadjusted)")}
    assert eff["Risk ratioKatz"]["estimate"] is None and eff["Risk ratioKatz"]["status"].startswith("unavailable")
    assert eff["Odds ratioWool"]["estimate"] is None and "zero cell" in eff["Odds ratioWool"]["status"]
    assert res.status is Status.OK or "Small expected" in errors(res)
    res = run(r_session, load(tmp_path, pd.DataFrame({"y": ["event"] * 10 + ["none"], "g": ["A"] * 5 + ["B"] * 6})),
              "prop_two", {"outcome": ["y"], "group": ["g"]}, {"event": "event"})
    assert res.status is Status.OK or res.status is Status.WARNING
    res = run(r_session, load(tmp_path, pd.DataFrame({"y": ["event"] * 10 + ["none"], "g": ["A"] * 5 + ["B"] * 5 + ["C"]})),
              "prop_two", {"outcome": ["y"], "group": ["g"]}, {"event": "event", "group1": "A", "group2": "B"})
    assert res.status is Status.FAILED and "Not estimable (no_outcome_variation)" in errors(res)


def test_two_proportions_group_choice_required_for_three_groups(tmp_path):
    ds = load(tmp_path, pd.DataFrame({"y": list("xyxyxyxyx"), "g": list("abcabcabc")}))
    with pytest.raises(AnalysisInputError, match="choose the two groups"):
        run(None, ds, "prop_two", {"outcome": ["y"], "group": ["g"]}, {"event": "x"})


# ------------------------------------------------------------------------------------------------------------- C22

def test_pf022_goodness_of_fit(r_session, tmp_path):
    keys = pf_keys("PF019_031/expected.csv", "PF022", "gof.")
    res = run(r_session, _counts_frame(tmp_path, {"a": 18, "b": 30, "c": 12}), "gof_chisq", {"variable": ["y"]},
              {"probs": "0.25, 0.5, 0.25"})
    t = tab(res, "Chi-square goodness-of-fit test")[0]
    assert close(t["chi_square"], *keys["gof.1"]) and close(t["p"], *keys["gof.2"]) and t["df"] == 2
    cats = tab(res, "Goodness-of-fit categories")
    assert [c["expected"] for c in cats] == [15.0, 30.0, 15.0]
    assert t["cohens_w"] == pytest.approx(math.sqrt(keys["gof.1"][0] / 60), rel=1e-9)


@pytest.mark.parametrize("probs,counts", [("", {"a": 7, "b": 11, "c": 2, "d": 9}), ("1/6, 1/3, 1/2", {"x": 3, "y": 12, "z": 21})])
def test_goodness_of_fit_vs_scipy_and_sparse_warning(r_session, tmp_path, probs, counts):
    res = run(r_session, _counts_frame(tmp_path, counts), "gof_chisq", {"variable": ["y"]}, {"probs": probs})
    obs = np.array(list(counts.values()), dtype=float)
    pr = np.full(len(obs), 1 / len(obs)) if not probs else np.array([1 / 6, 1 / 3, 1 / 2])
    ref = st.chisquare(obs, obs.sum() * pr)
    t = tab(res, "Chi-square goodness-of-fit test")[0]
    assert t["chi_square"] == pytest.approx(ref.statistic, rel=1e-10) and t["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    resid = [c["pearson_residual"] for c in tab(res, "Goodness-of-fit categories")]
    assert resid == pytest.approx(list((obs - obs.sum() * pr) / np.sqrt(obs.sum() * pr)), rel=1e-10)
    assert (res.status is Status.WARNING) is bool((obs.sum() * pr < 5).any())


def test_goodness_of_fit_counts_labelled_unobserved_category(r_session, tmp_path):
    import pyreadstat

    df = pd.DataFrame({"y": [1.0] * 9 + [2.0] * 14})
    p = tmp_path / "g.sav"
    pyreadstat.write_sav(df, str(p), variable_value_labels={"y": {1.0: "low", 2.0: "mid", 3.0: "high"}},
                         variable_measure={"y": "nominal"})
    res = run(r_session, import_file(p), "gof_chisq", {"variable": ["y"]}, {"probs": "0.4, 0.4, 0.2"})
    cats = tab(res, "Goodness-of-fit categories")
    assert [(c["category"], c["observed"]) for c in cats] == [("low", 9), ("mid", 14), ("high", 0)]
    ref = st.chisquare([9, 14, 0], [23 * 0.4, 23 * 0.4, 23 * 0.2])
    assert tab(res, "Chi-square goodness-of-fit test")[0]["p"] == pytest.approx(ref.pvalue, rel=1e-9)


@pytest.mark.parametrize("probs,match", [("0.5, 0.5", "2 values for 3"), ("0.2, 0.3, 0.4", "sum to 1"),
                                         ("0.5, 0.5, 0", "> 0"), ("a, b, c", "could not read")])
def test_goodness_of_fit_invalid_probabilities_refused(tmp_path, probs, match):
    with pytest.raises(AnalysisInputError, match=match):
        run(None, _counts_frame(tmp_path, {"a": 5, "b": 6, "c": 7}), "gof_chisq", {"variable": ["y"]}, {"probs": probs})


# ------------------------------------------------------------------------------------------------------------- C25

def _sx006_paired(tmp_path):
    return load(tmp_path, pinned("PF002/SX006_Paired.csv"),
                {"BinaryPre": "nominal", "BinaryPost": "nominal", "BinarySame": "nominal"})


def test_pf002_mcnemar_exact_and_no_discordance(r_session, tmp_path):
    exp = {(r["case"], r["metric"]): r for r in rows("PF002/expected.csv")}
    status = {r["case"]: r["status"] for r in rows("PF002/expected_status.csv")}
    ds = _sx006_paired(tmp_path)
    res = run(r_session, ds, "mcnemar", {"first": ["BinaryPre"], "second": ["BinaryPost"]}, {"event": 1.0})
    t = tab(res, "McNemar test")[0]
    # PF002 n01 = Pre 0 & Post 1 = c (event in second only), n10 = b
    assert t["c"] == float(exp[("mcnemar_exact", "n01")]["value"]) and t["b"] == float(exp[("mcnemar_exact", "n10")]["value"])
    assert close(t["p"], float(exp[("mcnemar_exact", "p_value")]["value"]), 0, 1e-7)
    res = run(r_session, ds, "mcnemar", {"first": ["BinaryPre"], "second": ["BinarySame"]}, {"event": 1.0})
    t = tab(res, "McNemar test")[0]
    assert status["mcnemar_no_discordance"] == "NO_INFORMATIVE_PAIRS"
    assert (t["b"], t["c"], t["status"], t["p"]) == (0, 0, "no_informative_pairs", None)
    assert res.status is Status.WARNING and "not evidence" in errors(res)


@pytest.mark.parametrize("method,correct", [("exact", False), ("asymptotic", False), ("asymptotic", True)])
def test_mcnemar_vs_statsmodels_and_paired_effects(r_session, tmp_path, method, correct):
    from statsmodels.stats.contingency_tables import mcnemar

    rng = np.random.default_rng(25)
    a = rng.integers(0, 2, 70)
    b = np.where(rng.random(70) < 0.3, 1 - a, a)
    b[:6] = 1
    df = pd.DataFrame({"a": np.where(a == 1, "yes", "no"), "b": np.where(b == 1, "yes", "no")})
    df.loc[[10, 11], "b"] = None                                        # incomplete pairs are excluded
    res = run(r_session, load(tmp_path, df), "mcnemar", {"first": ["a"], "second": ["b"]},
              {"event": "yes", "method": method, "correct": correct})
    cc = df.dropna()
    ya, yb = (cc.a == "yes").to_numpy(), (cc.b == "yes").to_numpy()
    tbl = np.array([[(ya & yb).sum(), (ya & ~yb).sum()], [(~ya & yb).sum(), (~ya & ~yb).sum()]])
    ref = mcnemar(tbl, exact=method == "exact", correction=correct)
    t = tab(res, "McNemar test")[0]
    assert t["b"] == tbl[0, 1] and t["c"] == tbl[1, 0] and res.n_used == len(cc) == 68
    assert t["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    eff = {e["measure"]: e for e in tab(res, "Paired effect measures")}
    assert eff["Paired risk difference"]["estimate"] == pytest.approx((tbl[0, 1] - tbl[1, 0]) / len(cc))
    assert eff["Matched odds ratio"]["estimate"] == pytest.approx(tbl[0, 1] / tbl[1, 0])
    assert eff["Matched odds ratio"]["ci"].startswith("unavailable")


def test_mcnemar_refusals(tmp_path, r_session):
    df = pd.DataFrame({"a": list("xyxyxyxy"), "b": list("xxyyzzxy")})
    res = run(r_session, load(tmp_path, df), "mcnemar", {"first": ["a"], "second": ["b"]}, {"event": "x"})
    assert res.status is Status.FAILED and "share the same two categories" in errors(res)
    with pytest.raises(AnalysisInputError, match="applies only to the asymptotic"):
        run(None, load(tmp_path, df), "mcnemar", {"first": ["a"], "second": ["b"]},
            {"event": "x", "method": "exact", "correct": True})


# ------------------------------------------------------------------------------------------------------------- C26

def test_pf022_cochran_q(r_session, tmp_path):
    keys = pf_keys("PF019_031/expected.csv", "PF022", "cochran.")
    ds = load(tmp_path, pinned("PF019_031/SX002_Paired_Repeated.csv"),
              {v: "nominal" for v in ("Event_Pre", "Event_Post", "Event_Followup")})
    res = run(r_session, ds, "cochran_q", {"conditions": ["Event_Pre", "Event_Post", "Event_Followup"]}, {"event": 1.0})
    t = tab(res, "Cochran's Q test")[0]
    for i, col in ((1, "Q"), (2, "df"), (3, "p")):
        assert close(t[col], *keys[f"cochran.{i}"]), (col, t[col])


@pytest.mark.parametrize("adjust", ["holm", "BH"])
def test_cochran_vs_statsmodels_with_missing_blocks_and_pairwise(r_session, tmp_path, adjust):
    from statsmodels.stats.contingency_tables import cochrans_q
    from statsmodels.stats.multitest import multipletests

    rng = np.random.default_rng(26)
    Y = (rng.random((60, 4)) < [0.3, 0.45, 0.6, 0.5]).astype(int)
    df = pd.DataFrame(Y, columns=list("pqrs")).astype(float)
    df.loc[[3, 9], "r"] = np.nan
    res = run(r_session, load(tmp_path, df, {c: "nominal" for c in "pqrs"}), "cochran_q", {"conditions": list("pqrs")},
              {"event": 1.0, "pairwise": "mcnemar_exact", "adjust": adjust})
    cc = df.dropna().astype(int).to_numpy()
    ref = cochrans_q(cc)
    t = tab(res, "Cochran's Q test")[0]
    assert t["blocks"] == 58 and res.n_used == 58
    assert t["Q"] == pytest.approx(ref.statistic, rel=1e-10) and t["p"] == pytest.approx(ref.pvalue, rel=1e-9)
    pw = tab(res, "Pairwise McNemar tests (exact)")
    raw = []
    for i in range(4):
        for j in range(i + 1, 4):
            b = int(((cc[:, i] == 1) & (cc[:, j] == 0)).sum())
            c = int(((cc[:, i] == 0) & (cc[:, j] == 1)).sum())
            raw.append(st.binomtest(b, b + c, 0.5).pvalue)
    assert [r["p"] for r in pw] == pytest.approx(raw, rel=1e-10)
    adj = multipletests(raw, method={"holm": "holm", "BH": "fdr_bh"}[adjust])[1]
    assert [r["p_adjusted"] for r in pw] == pytest.approx(list(adj), rel=1e-9)


def test_cochran_no_informative_blocks_and_mismatched_coding(r_session, tmp_path):
    df = pd.DataFrame({"a": [1, 0, 1, 0, 1], "b": [1, 0, 1, 0, 1], "c": [1, 0, 1, 0, 1]}).astype(float)
    res = run(r_session, load(tmp_path, df, {c: "nominal" for c in "abc"}), "cochran_q", {"conditions": list("abc")},
              {"event": 1.0})
    t = tab(res, "Cochran's Q test")[0]
    assert t["status"] == "no_informative_blocks" and t["Q"] is None and res.status is Status.WARNING
    df = pd.DataFrame({"a": [1, 0, 1, 0, 1], "b": [1, 0, 2, 0, 1], "c": [1, 0, 1, 1, 1]}).astype(float)
    res = run(r_session, load(tmp_path, df, {c: "nominal" for c in "abc"}), "cochran_q", {"conditions": list("abc")},
              {"event": 1.0})
    assert res.status is Status.FAILED and "same two categories" in errors(res)


def test_fixture_files_are_pinned():
    for rel in ("PF019_031/expected.csv", "PF019_031/SX002_Paired_Repeated.csv", "PF002/SX006_Paired.csv",
                "PF002/expected.csv", "PF002/expected_status.csv"):
        pinned(rel)
