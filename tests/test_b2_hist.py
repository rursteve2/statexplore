"""Beta.2 historical regression controls (directive 45C.2 section 7, workstream hist).

Each historical ID closed at alpha.3 without a named regression test gets discriminating executed controls here:
AUD2-09, AUD3-07, AUD3-06, AUD4A-07, AUD4B-12 (a / b / c), AUD4B-14, AUD5-07, AUD6-04 and AUD23-03. Registry metadata
is checked against what the application actually does by running it, not by reading the registry alone.

Oracles: SciPy / statsmodels / NumPy formulas written here, hand-made data with a known answer, and datasets found by a
separate MASS::glm.nb search (fixed literal vectors below; see docs/v1.4.0-beta.2/WS_HIST_NOTES.md). Expected values are
never taken from application output. Each control names the historical surviving mutant it kills, where there was one
(mutant runs: docs/v1.4.0-beta.2/WS_HIST_NOTES.md).
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.analysis.builders import BY_KEY  # noqa: E402
from statexplore.analysis.framework import AnalysisInputError  # noqa: E402
from statexplore.core import registry as reg  # noqa: E402
from statexplore.core.schema import Status  # noqa: E402
from w103_util import errors, load, run, tab  # noqa: E402

CONT = "continuous"
GLM_KEYS = ("glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma")
COUNT_KEYS = ("glm_poisson", "glm_nb2", "glm_quasipoisson")


def _num(tmp_path, df, name="d.csv"):
    return load(tmp_path, df, {c: CONT for c in df.columns if pd.api.types.is_numeric_dtype(df[c])}, name)


def _vec(s: str) -> list[float]:
    return [float(v) for v in s.split(",")]


def _glm_data(seed: int = 9, n: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    g = rng.choice(["a", "b", "c"], n)
    mu = np.exp(1.0 + 0.4 * x + np.where(g == "b", 0.3, 0.0))
    y = rng.negative_binomial(4, 4 / (4 + mu)).astype(float)          # overdispersed counts (theta 4)
    return pd.DataFrame({"y": y, "y_pos": y + 0.5, "x": x, "g": g})


# ======================================================================================================== AUD2-09
# Registry honesty: GLM prediction operation, per-family estimator, C43 / C44 / C14 limitations, C13 orientation and the
# Gamma sample policy. Every statement below is checked against an executed fit or refusal.

@pytest.mark.parametrize("key", GLM_KEYS)
def test_aud2_09_glm_prediction_operation_is_the_predicted_means_table(r_session, tmp_path, key):
    cap = reg.capability(key)
    assert cap.operations["prediction"] is True and reg.allows(key, "prediction")
    df = _glm_data()
    y = "y_pos" if key == "glm_gamma" else "y"
    res = run(r_session, _num(tmp_path, df), key, {"dependent": [y], "predictors": ["x", "g"]})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    pm = tab(res, "Predicted means")
    assert pm and all(r["expected"] == pytest.approx(np.exp(r["link"]), rel=1e-12) for r in pm)
    assert all(r["ci_low"] < r["expected"] < r["ci_high"] for r in pm)
    note = next(t for t in res.tables if t.name == "Predicted means").notes
    assert "Not a prediction interval for a new observation" in note           # mean response only, as declared


def test_aud2_09_prediction_operation_is_false_where_no_prediction_is_produced(r_session, tmp_path):
    """Negative control: lm_robust declares no prediction operation and produces no predicted-means table."""
    assert reg.capability("lm_robust").operations["prediction"] is False
    df = _glm_data()
    res = run(r_session, _num(tmp_path, df), "lm_robust", {"dependent": ["x"], "predictors": ["y", "g"]})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert not any(t.name == "Predicted means" for t in res.tables)


def _prediction_case(tmp_path, key):
    rng = np.random.default_rng(2009)
    n = 90
    x = rng.normal(size=n)
    lin = 0.8 * x
    df = pd.DataFrame({"x": x, "y": 1 + lin + rng.normal(size=n),
                       "b": np.where(lin + rng.logistic(size=n) > 0, "yes", "no"),
                       "o": np.digitize(lin + rng.logistic(size=n), [-1.0, 0.0, 1.0]).astype(float) + 1,
                       "m": np.array(["p", "q", "r"])[np.digitize(lin + rng.normal(size=n), [-0.5, 0.5])]})
    ds = load(tmp_path, df, {"x": CONT, "y": CONT, "o": "ordinal"}, f"{key}.csv")
    dep = {"lm": "y", "logistic": "b", "ordinal_reg": "o", "likert_sensitivity": "o", "multinom_reg": "m"}[key]
    return ds, {"dependent": [dep], "predictors": ["x"]}, ({"predict_at": "x = -1, 0, 1"} if key == "lm" else {})


@pytest.mark.parametrize("key", ["lm", "logistic", "ordinal_reg", "multinom_reg", "likert_sensitivity",
                                 "t_welch", "anova_oneway", "cor_pair"])
def test_aud2_09_prediction_operation_is_exactly_where_a_prediction_table_is_produced(r_session, tmp_path, key):
    """B2-HIST-D03 (red on beta.1): the registry's `prediction` operation was False for every analysis because the
    derived surfaces never set it (the AUD2-09 GLM correction was overwritten). It is now the builder fact 'the ordinary
    result carries a model-prediction table', checked here by running the analysis (GLMs: the test above)."""
    produced = key in ("lm", "logistic", "ordinal_reg", "multinom_reg", "likert_sensitivity")
    assert reg.capability(key).operations["prediction"] is produced
    if produced:
        ds, vars_, opts = _prediction_case(tmp_path, key)
    else:
        rng = np.random.default_rng(3)
        df = pd.DataFrame({"y": rng.normal(size=40), "x": rng.normal(size=40), "g": np.repeat(["a", "b"], 20)})
        ds = _num(tmp_path, df)
        vars_ = {"t_welch": {"dependent": ["y"], "group": ["g"]}, "anova_oneway": {"dependent": ["y"], "factors": ["g"]},
                 "cor_pair": {"x": ["x"], "y": ["y"]}}[key]
        opts = {}
    res = run(r_session, ds, key, vars_, opts)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    pred = [t for t in res.tables if t.name.startswith("Predict") and t.rows]
    assert bool(pred) is produced, [t.name for t in res.tables]


@pytest.mark.parametrize("key", GLM_KEYS)
def test_aud2_09_glm_estimator_wording_matches_the_likelihood_that_exists(r_session, tmp_path, key):
    import statsmodels.api as sm

    cap = reg.capability(key)
    df = _glm_data()
    y = "y_pos" if key == "glm_gamma" else "y"
    res = run(r_session, _num(tmp_path, df), key, {"dependent": [y], "predictors": ["x"]})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    fit = tab(res, "Model fit")[0]
    if key in ("glm_poisson", "glm_nb2"):
        assert cap.estimator.startswith("maximum likelihood") and "quasi" not in cap.estimator
        X = sm.add_constant(df["x"].to_numpy())
        if key == "glm_poisson":
            ref = sm.GLM(df["y"], X, family=sm.families.Poisson()).fit(tol=1e-13).llf
        else:                                    # NB2 log-likelihood at the app's theta, from its own formula
            mu = np.exp(X @ np.array([r["B"] for r in tab(res, "Coefficients")]))
            th, yy = fit["theta"], df["y"].to_numpy()
            from scipy.special import gammaln
            ref = float(np.sum(gammaln(yy + th) - gammaln(th) - gammaln(yy + 1) + th * np.log(th / (th + mu))
                               + yy * np.log(mu / (th + mu))))
        assert fit["log_likelihood"] == pytest.approx(ref, rel=1e-8)
        assert not any(t.name == "Unavailable fit criteria" for t in res.tables)
    else:
        assert "quasi-likelihood" in cap.estimator and "maximum likelihood" not in cap.estimator
        assert "log_likelihood" not in fit and "AIC" not in fit
        crit = {r["criterion"]: r["status"] for r in tab(res, "Unavailable fit criteria")}
        assert crit == dict.fromkeys(("log_likelihood", "AIC", "BIC", "likelihood_ratio_test"), "unavailable")
        assert any("logLik / AIC / BIC / LRT unavailable" in x for x in cap.limitations)
        # the Pearson-scaled dispersion the estimator wording names (phi = X2 / df_resid)
        assert fit["inference_dispersion"] == pytest.approx(fit["pearson_chisq"] / fit["df_residual"], rel=1e-12)


@pytest.mark.parametrize("key", COUNT_KEYS)
def test_aud2_09_count_glm_limitations_name_the_refusals_they_perform(r_session, tmp_path, key):
    """C43 / C44 / C45 limitations: log link only, and an all-zero count level / cell is refused (infinite estimate).
    B2-HIST-D02: C44 and C45 performed this refusal without declaring it (red on beta.1)."""
    cap = reg.capability(key)
    assert any("all-zero count level / cell is refused" in x for x in cap.limitations), cap.limitations
    assert any("log link only" in x for x in cap.limitations)
    assert "link" not in {o.key for o in BY_KEY[key].options} and "link = \"log\"" in cap.engine.replace("link = log",
                                                                                                         "link = \"log\"")
    rng = np.random.default_rng(204)
    g = np.repeat(["a", "b", "c"], 20)
    y = np.where(g == "c", 0, rng.poisson(3, 60)).astype(float)
    with pytest.raises(AnalysisInputError, match="separate some zero counts"):
        run(r_session, load(tmp_path, pd.DataFrame({"y": y, "grp": g}), {"y": CONT}), key,
            {"dependent": ["y"], "predictors": ["grp"]})
    # positive control: zeros spread over every level (finite MLE) are fitted
    ok = run(r_session, _num(tmp_path, _glm_data(), "c.csv"), key, {"dependent": ["y"], "predictors": ["x", "g"]})
    assert ok.status in (Status.OK, Status.WARNING) and tab(ok, "Coefficients"), ok.messages


def test_aud2_09_nb2_boundary_limitation_is_the_refusal_rule(r_session, tmp_path):
    """C44: 'theta at the Poisson boundary is refused: no finite SE of theta, or an NB2 log-likelihood not above the
    Poisson one by more than 1e-6'. Under-dispersed counts put theta at the boundary: refused with that rule."""
    lim = " ".join(reg.capability("glm_nb2").limitations)
    assert "Poisson boundary is refused" in lim and "1e-6" in lim and "no Poisson-vs-NB2 boundary test" in lim
    x = np.tile(np.arange(10.0), 3)
    y = np.tile([2, 3, 2, 3, 2, 3, 2, 3, 2, 3], 3).astype(float)            # variance < mean: no overdispersion
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": y, "x": x})), "glm_nb2", {"dependent": ["y"],
                                                                                     "predictors": ["x"]})
    assert res.status is Status.FAILED and "Not estimable as NB2" in errors(res) and "1e-6" in errors(res)


def test_aud2_09_gamma_sample_policy_takes_no_exposure_and_counts_refuse_missing_exposure(r_session, tmp_path):
    gam, poi = reg.capability("glm_gamma"), reg.capability("glm_poisson")
    assert "Gamma takes no exposure" in gam.sample_policy and "exposure" not in gam.roles
    assert "missing exposure on an otherwise complete row refused" in poi.sample_policy
    assert "exposure" not in {s.key for s in BY_KEY["glm_gamma"].slots}
    df = _glm_data()
    df["t"] = 1.0 + np.arange(len(df)) % 3
    with pytest.raises(AnalysisInputError, match="takes no exposure"):          # (kills AUD7 mutant N05 for Gamma)
        run(r_session, _num(tmp_path, df), "glm_gamma", {"dependent": ["y_pos"], "predictors": ["x"],
                                                        "exposure": ["t"]})
    df.loc[3, "t"] = np.nan                                                       # an otherwise complete row
    res = run(r_session, _num(tmp_path, df, "m.csv"), "glm_poisson", {"dependent": ["y"], "predictors": ["x"],
                                                                      "exposure": ["t"]})
    assert res.status is Status.FAILED and "1 otherwise complete row(s) have no exposure value" in errors(res)


def test_aud2_09_count_outcome_must_be_whole_numbers(r_session, tmp_path):
    """C43 role 'count (integer >= 0)' is enforced, never rounded (kills AUD7 mutant N06, non-integer guard)."""
    assert reg.capability("glm_poisson").roles["dependent"] == "count (integer >= 0)"
    df = pd.DataFrame({"y": [0.0, 1.0, 2.5, 3.0, 1.0, 0.0, 2.0, 4.0], "x": np.arange(8.0)})
    res = run(r_session, _num(tmp_path, df), "glm_poisson", {"dependent": ["y"], "predictors": ["x"]})
    assert res.status is Status.FAILED and "counts must be finite whole numbers" in errors(res)


def test_aud2_09_c13_orientation_is_every_pair_later_minus_earlier(r_session, tmp_path):
    import statsmodels.formula.api as smf

    cap = reg.capability("lm_robust")
    assert "every pair of levels (later minus earlier)" in cap.orientation
    rng = np.random.default_rng(13)
    n = 90
    g = np.repeat(["a", "b", "c"], 30)
    x = rng.normal(size=n)
    y = 1 + 0.5 * x + np.select([g == "b", g == "c"], [1.5, -0.7], 0.0) + rng.normal(0, 1 + (g == "c"), n)
    df = pd.DataFrame({"y": y, "x": x, "g": g})
    res = run(r_session, _num(tmp_path, df), "lm_robust", {"dependent": ["y"], "predictors": ["x", "g"]})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    ref = smf.ols("y ~ x + C(g)", df).fit(cov_type="HC3")
    b = {"a": 0.0, "b": ref.params["C(g)[T.b]"], "c": ref.params["C(g)[T.c]"]}
    V = ref.cov_params()
    col = {"a": None, "b": "C(g)[T.b]", "c": "C(g)[T.c]"}
    got = {r["contrast"]: r for r in tab(res, "Robust pairwise level contrasts")}
    assert set(got) == {"b - a", "c - a", "c - b"}                         # every pair, later level first
    for later, earlier in (("b", "a"), ("c", "a"), ("c", "b")):
        a = pd.Series(0.0, index=V.index)
        if col[later]:
            a[col[later]] += 1
        if col[earlier]:
            a[col[earlier]] -= 1
        r = got[f"{later} - {earlier}"]
        assert r["estimate"] == pytest.approx(b[later] - b[earlier], rel=1e-9)
        assert r["robust_se"] == pytest.approx(float(np.sqrt(a @ V @ a)), rel=1e-7)


def test_aud2_09_c14_design_limitations_and_bca_scope(r_session, tmp_path):
    from statexplore.analysis import robust

    for key in ("boot_mean", "boot_paired", "boot_two_group"):
        cap = reg.capability(key)
        assert cap.capability_id == "C14" and "no cluster, block or survey bootstrap" in cap.design
        assert not {s.key for s in BY_KEY[key].slots} & {"cluster", "weights", "strata", "id"}
        lim = " ".join(cap.limitations)
        assert "BCa only for the one-sample / paired mean" in lim and "B x n <= 2e8" in lim
    assert "BCa" not in reg.capability("boot_two_group").interval.replace("BCa unavailable", "")
    rng = np.random.default_rng(14)
    df = pd.DataFrame({"y": rng.gamma(2.0, 1.0, 40), "g": np.repeat(["a", "b"], 20)})
    two = run(r_session, _num(tmp_path, df), "boot_two_group", {"dependent": ["y"], "group": ["g"]},
              {"boot_draws": 1000, "seed": 3})
    ci = {r["interval"]: r for r in tab(two, "Bootstrap confidence intervals")}
    bca = [r for k, r in ci.items() if "bca" in str(k).lower()]
    assert bca and all(r["status"] == "unavailable" and r["ci_low"] is None for r in bca)
    one = run(r_session, _num(tmp_path, df, "o.csv"), "boot_mean", {"dependent": ["y"]}, {"boot_draws": 1000, "seed": 3})
    ci1 = [r for r in tab(one, "Bootstrap confidence intervals") if "bca" in str(r["interval"]).lower()]
    assert ci1 and ci1[0]["status"] == "ok"
    # work bound B x n <= 2e8: refused before R one row above it, accepted exactly at it (never truncated)
    assert robust.BOOT_WORK_LIMIT == 200_000_000
    big = _num(tmp_path, pd.DataFrame({"y": rng.normal(size=2001)}), "big.csv")
    with pytest.raises(AnalysisInputError, match="exceeds the bootstrap work limit"):
        run(r_session, big, "boot_mean", {"dependent": ["y"]}, {"boot_draws": 100000})
    edge = _num(tmp_path, pd.DataFrame({"y": rng.normal(size=2000)}), "edge.csv")
    robust._boot_budget(edge, {"dependent": ["y"]}, {"boot_draws": 100000})


# ======================================================================================================== AUD3-07
# Rank tests: registry roles say where ordinal variables are refused (signed-rank C30 / C31 / C37 paired) and where
# they are analysed by category position (C28 sign test with the reference mapped to its position, C29, C32-C36, C37
# independent). Every role statement is executed.

def _ordinal_frame(tmp_path, name="o.csv"):
    rng = np.random.default_rng(37)
    n = 30
    cols = {f"o{i}": np.r_[[1, 2, 3, 4, 5], rng.integers(1, 6, n - 5)].astype(float) for i in range(1, 4)}
    cols["grp"] = np.tile(["g1", "g2", "g3"], n // 3)
    cols["two"] = np.tile(["u", "v"], n // 2)
    df = pd.DataFrame(cols)
    return load(tmp_path, df, {f"o{i}": "ordinal" for i in range(1, 4)}, name)


_ROLE_CASES = [
    # key, slot whose role is checked, vars, options
    ("sign_one_sample", "dependent", {"dependent": ["o1"]}, {"mu": 3.0}),
    ("sign_paired", "first", {"first": ["o1"], "second": ["o2"]}, {}),
    ("wilcoxon_one_sample", "dependent", {"dependent": ["o1"]}, {"mu": 3.0}),
    ("wilcoxon_paired", "first", {"first": ["o1"], "second": ["o2"]}, {}),
    ("mann_whitney", "dependent", {"dependent": ["o1"], "group": ["two"]}, {}),
    ("kruskal_wallis", "dependent", {"dependent": ["o1"], "group": ["grp"]}, {}),
    ("friedman", "conditions", {"conditions": ["o1", "o2", "o3"]}, {}),
    ("ks_two_sample", "dependent", {"dependent": ["o1"], "group": ["two"]}, {}),
    ("dunn", "dependent", {"dependent": ["o1"], "group": ["grp"]}, {}),
    ("pairwise_wilcoxon", "dependent", {"dependent": ["o1"], "group": ["grp"]}, {"design": "independent"}),
    ("pairwise_wilcoxon", "conditions", {"conditions": ["o1", "o2", "o3"]}, {"design": "paired"}),
]


@pytest.mark.parametrize("key,slot,vars_,opts", _ROLE_CASES, ids=[f"{c[0]}-{c[1]}" for c in _ROLE_CASES])
def test_aud3_07_rank_roles_state_exactly_where_ordinal_is_refused(r_session, tmp_path, key, slot, vars_, opts):
    role = reg.capability(key).roles[slot]
    refused = "ordinal refused" in role
    assert refused or "ordinal" in role, role            # every rank role states its ordinal policy
    ds = _ordinal_frame(tmp_path)
    if refused:
        with pytest.raises(AnalysisInputError, match="is ordinal: a signed-rank test ranks the sizes"):
            run(r_session, ds, key, vars_, opts)
    else:
        res = run(r_session, ds, key, vars_, opts)
        assert res.status in (Status.OK, Status.WARNING), res.messages
        assert any(t.name == "Ordinal category positions" for t in res.tables)
    # the same configuration with the variables treated as continuous always runs (the refusal is about the scale)
    cont = load(tmp_path, pd.DataFrame({c: ds.raw[c] for c in ds.raw.columns if c != "sx_row"}),
                {f"o{i}": CONT for i in range(1, 4)}, "c.csv")
    res = run(r_session, cont, key, vars_, opts)
    assert res.status in (Status.OK, Status.WARNING), res.messages


@pytest.mark.parametrize("mu,position", [(5.0, 3.0), (3.0, 2.5), (-1.0, 0.5), (9.0, 4.0), (10.0, 4.5)])
def test_aud3_07_c28_reference_maps_to_its_category_position(r_session, tmp_path, mu, position):
    """C28 role 'continuous or ordinal (ordinal: reference mapped to its category position)'. Codes 0, 2, 5, 9 are
    positions 1..4; a reference between two codes lies halfway between their positions, so the sign of every
    observation equals its sign on the code scale (kills AUD3 mutant N08, between-codes mapping). AUD3-05: the
    positions table states the exact code -> position mapping."""
    from statexplore.analysis import rank

    assert "reference mapped to its category position" in reg.capability("sign_one_sample").roles["dependent"]
    codes = [0, 2, 5, 9, 2, 5, 5, 9, 9, 0, 2, 5, 9, 9, 5, 2]
    ds = load(tmp_path, pd.DataFrame({"y": [float(c) for c in codes]}), {"y": "ordinal"})
    res = run(r_session, ds, "sign_one_sample", {"dependent": ["y"]}, {"mu": mu})
    pos, neg = sum(c > mu for c in codes), sum(c < mu for c in codes)
    t = tab(res, "Sign test")[0]
    assert (t["positive"], t["negative"], t["zeros"]) == (pos, neg, codes.count(mu))
    assert t["p"] == pytest.approx(st.binomtest(pos, pos + neg, 0.5).pvalue, rel=1e-12)
    m = tab(res, "Ordinal category positions")
    assert [(float(r["code"]), r["position"]) for r in m] == [(0.0, 1), (2.0, 2), (5.0, 3), (9.0, 4)]
    class _C:                                       # _ordinal_position reads only ctx.ds
        pass
    c = _C()
    c.ds = ds
    assert rank._ordinal_position(c, "y", mu) == position


# ======================================================================================================== AUD3-06
def test_aud3_06_noninferiority_direction_has_no_default_and_the_registry_says_so(r_session, tmp_path):
    cap = reg.capability("noninferiority")
    assert "the direction must be stated (no default)" in cap.limitations
    assert BY_KEY["noninferiority"].options[[o.key for o in BY_KEY["noninferiority"].options].index("direction")].default \
        == "unstated"
    with pytest.raises(reg.RegistryError, match="not a declared configuration"):
        reg.configured("noninferiority", {"direction": "unstated", "margin": -0.5})
    assert reg.configured("noninferiority", {"direction": "higher_better", "margin": -0.5}).alternatives == ("greater",)
    assert reg.configured("noninferiority", {"direction": "lower_better", "margin": 0.5}).alternatives == ("less",)
    rng = np.random.default_rng(306)
    y = rng.normal(0.2, 1.0, 40)
    ds = _num(tmp_path, pd.DataFrame({"y": y}))
    for opts in ({"margin": -0.5}, {"margin": -0.5, "direction": "unstated"}):
        with pytest.raises(AnalysisInputError, match="State which direction is better"):
            run(r_session, ds, "noninferiority", {"dependent": ["y"]}, opts)
    with pytest.raises(AnalysisInputError, match="margin of 0"):                 # limitation: margin 0 refused
        run(r_session, ds, "noninferiority", {"dependent": ["y"]}, {"margin": 0.0, "direction": "higher_better"})
    se = y.std(ddof=1) / np.sqrt(len(y))
    for direction, M, upper in (("higher_better", -0.5, True), ("lower_better", 0.5, False)):
        res = run(r_session, ds, "noninferiority", {"dependent": ["y"]}, {"margin": M, "direction": direction})
        r = tab(res, "Noninferiority test (raw-unit margin)")[0]
        tt = (y.mean() - M) / se
        want = st.t.sf(tt, len(y) - 1) if upper else st.t.cdf(tt, len(y) - 1)
        assert r["p"] == pytest.approx(want, rel=1e-9) and r["bound_side"] == ("lower" if upper else "upper")
        if not r["noninferior"]:
            assert "not evidence of inferiority" in r["decision"]
    # the recorded specification gaps are true: no plot of the interval against the margins
    assert reg.capability("noninferiority").operations["plot"] is False and BY_KEY["noninferiority"].n_plots == 0
    assert any("no plot of the interval against the margins" in x for x in cap.limitations)


# ======================================================================================================== AUD4A-07
# Weakly identified NB2 theta: typed check messages on real fits (found by a MASS::glm.nb search: probe nbsearch.R).
_NB = {
    "weak": ("0,0,0,0,0,0,3,1,1,1,1,0,0,2,0,2,0,1,2,0,1,2,0,1,0,0,0,1,3,0",
             "-3.28,-2.196,1.694,-0.553,-1.159,-0.149,1.041,0.186,-0.438,-0.05,0.469,-0.384,-0.043,-2.139,-0.258,-0.446,"
             "-0.833,0.364,-1.262,-1.573,-0.789,0.395,1.098,-2.203,0.972,0.248,-0.49,-0.142,0.899,0.246",
             3.66939, 6.85899),
    "limit_small_theta": ("0,0,0,0,1,1,0,0,0,1,5,8,1,1,0,0,1,4,2,3,0,1,0,1,0,2,1,0,0,0",
                          "-0.523,0.169,-0.66,-1.354,-0.872,0.777,-0.291,-0.93,-0.007,0.838,1.859,1.079,0.511,0.998,"
                          "-0.483,-1.28,-1.175,-2.122,-0.515,-1.368,0.297,-1.954,-0.405,-0.725,-0.49,0.918,0.552,0.357,"
                          "-0.604,-0.463", 0.797342, 0.443716),
    "limit_and_weak_large_theta": ("70,74,37,39,44,49,69,46,63,51,57,49,90,33,52,77,46,65,84,43",
                                   "0.586,0.616,-1.281,-0.993,0.027,-0.105,1.179,-0.06,0.751,-1.012,-0.421,-0.885,0.786,"
                                   "-1.423,-0.443,0.998,-0.294,-0.149,1.43,-1.013", 883.998, 4380.4),
    "clean": ("0,0,0,1,15,0,0,0,0,14,8,0,1,0,0,0,3,4,5,2",
              "0.531,-0.962,1.585,0.968,0.126,-0.71,-0.912,1.052,-0.753,-1.44,-0.286,-1.034,-0.028,-0.366,-1.115,"
              "-0.976,1.121,0.324,-0.568,-1.034", 0.259627, 0.119228),
}
_WEAK, _LIMIT, _POISSON_LIMIT = "theta is weakly identified (SE", "theta estimation reached its iteration limit", \
    "(the data are close to the Poisson limit); the coefficient"


@pytest.mark.parametrize("case", list(_NB))
def test_aud4a_07_weak_theta_and_iteration_limit_messages(r_session, tmp_path, case):
    """Kills AUD5 M14 (weak-theta message never shown), AUD6 M20 (theta-limit message never shown) and AUD7 N12
    ('Poisson limit' wording always): each message appears exactly on the fits whose MASS state calls for it."""
    ys, xs, theta, se = _NB[case]
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": _vec(ys), "x": _vec(xs)})), "glm_nb2",
              {"dependent": ["y"], "predictors": ["x"]})
    fit = tab(res, "Model fit")[0]
    # the fit is the separate MASS search's fit (same engine, independent run), and is accepted (not refused)
    assert fit["theta"] == pytest.approx(theta, rel=1e-5) and fit["theta_se"] == pytest.approx(se, rel=1e-5)
    assert res.status in (Status.OK, Status.WARNING) and tab(res, "Coefficients")
    msgs = errors(res)
    weak = [m for m in res.messages if _WEAK in m]
    limit = [m for m in res.messages if _LIMIT in m]
    assert bool(weak) is (fit["theta_se"] > fit["theta"]), msgs
    assert bool(limit) is ("limit" in case), msgs
    if weak:
        (w,) = weak
        se_txt, th_txt = re.search(r"\(SE (\S+) > theta (\S+)\)", w).groups()      # R format(digits = 3)
        assert float(se_txt) == pytest.approx(fit["theta_se"], rel=5e-3)
        assert float(th_txt) == pytest.approx(fit["theta"], rel=5e-3)
        assert w.startswith("Check: ") and "coefficient SEs condition on the estimated theta" in w
    if limit:
        (m,) = limit
        assert m.startswith("Check: ") and "poorly identified" in m and "interpret theta with caution" in m
        assert (_POISSON_LIMIT in m) is (fit["theta"] > 100), m
    if case == "clean":
        assert res.status is Status.OK and res.messages == []


# ======================================================================================================== AUD4B-12
def _project(tmp_path):
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project

    csv = tmp_path / "d.csv"
    pd.DataFrame({"y": [1.0, 2.0, 4.0]}).to_csv(csv, index=False)
    return Project(import_file(csv))


def _age(p: Path, hours: float) -> None:
    t = time.time() - hours * 3600
    os.utime(p, (t, t))


def test_aud4b_12b_stale_temps_cleaned_only_within_their_age_and_name_scope(tmp_path):
    """(b) After a save, our own crash leftovers 'tmp*.sxp.tmp' older than 24 h are removed. Everything else stays:
    fresh (possibly in-progress) temps of another save, other names, the project and its backups, sub-folders, and
    files in other folders. Kills AUD5 mutant M07 (no stale-temp cleaning)."""
    proj_dir = tmp_path / "proj"
    other_dir = tmp_path / "other"
    proj_dir.mkdir()
    other_dir.mkdir()
    stale = [proj_dir / "tmpab12cd.sxp.tmp", proj_dir / "tmp_x9k2.sxp.tmp"]
    keep = {
        "fresh (in-progress save)": proj_dir / "tmpfresh.sxp.tmp",
        "just under 24 h": proj_dir / "tmpyoung.sxp.tmp",
        "not our prefix": proj_dir / "mytmp.sxp.tmp",
        "other suffix": proj_dir / "tmpq.sxp.tmp.keep",
        "user data": proj_dir / "data.tmp",
        "a project": proj_dir / "tmpq.sxp",
        "other folder": other_dir / "tmpold.sxp.tmp",
    }
    for p in [*stale, *keep.values()]:
        p.write_bytes(b"partial sqlite bytes")
        _age(p, 30)
    _age(keep["fresh (in-progress save)"], 0)
    _age(keep["just under 24 h"], 23.5)
    sub = proj_dir / "tmpsub.sxp.tmp"                      # a folder with the temp pattern: never touched
    sub.mkdir()
    (sub / "inside.txt").write_bytes(b"x")
    _age(sub, 30)
    p = _project(tmp_path)
    f = proj_dir / "p.sxp"
    p.save(f, backups=2)
    assert f.is_file()
    assert not any(s.exists() for s in stale), [s.name for s in stale if s.exists()]
    for why, k in keep.items():
        assert k.exists(), why
    assert (sub / "inside.txt").exists()
    assert not [x for x in proj_dir.iterdir() if x.name.lower().startswith("tmp") and x.name.lower().endswith(".sxp.tmp")
                and x.is_file() and x not in keep.values()]


def test_aud4b_12b_one_undeletable_entry_does_not_stop_the_cleaning(tmp_path, monkeypatch):
    """B2-HIST-D01 (red on beta.1): one stale entry that cannot be removed (an old directory with the temp name, a
    read-only or locked file) ended the loop, so every other stale temp in the folder stayed forever."""
    from statexplore.core import persistence

    d = tmp_path / "proj"
    d.mkdir()
    blocker = d / "tmp000.sxp.tmp"
    blocker.mkdir()                                          # sorted first; unlink() raises on a directory
    _age(blocker, 30)
    locked = d / "tmp111.sxp.tmp"
    locked.write_bytes(b"x")
    _age(locked, 30)
    stale = [d / f"tmp{i}zz.sxp.tmp" for i in range(2, 6)]
    for s in stale:
        s.write_bytes(b"x")
        _age(s, 30)
    real_unlink = Path.unlink

    def unlink(self, missing_ok=False):
        if self.name == locked.name:
            raise PermissionError("locked by another process")
        return real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink)
    persistence.clean_stale_temps(d)
    assert blocker.is_dir() and locked.exists()             # left alone (a folder; a locked file), no exception
    assert not any(s.exists() for s in stale), [s.name for s in stale if s.exists()]


def test_aud4b_12c_a_file_occupying_the_backup_folder_never_blocks_the_save(tmp_path):
    """(c) outer branch: the backups folder name is taken by a FILE (mkdir fails). The save succeeds, the file is not
    touched, and no partial backup appears (the inner copy failure is test_aud5_04)."""
    from statexplore.core import persistence

    p = _project(tmp_path)
    f = tmp_path / "p.sxp"
    p.save(f, backups=2)
    occupier = persistence.backup_dir(f)
    occupier.write_bytes(b"not a folder")
    p.settings["i"] = 2
    p.save(f, backups=2)
    from statexplore.core.project import Project

    assert Project.open(f).settings["i"] == 2 and occupier.read_bytes() == b"not a folder"
    assert persistence.backups(f) == []


# ======================================================================================================== AUD4B-14
def _helmert(k: int) -> np.ndarray:
    C = np.zeros((k - 1, k))
    for i in range(1, k):
        C[i - 1, :i] = 1.0
        C[i - 1, i] = -i
        C[i - 1] /= np.linalg.norm(C[i - 1])
    return C


def test_aud4b_14_mixed_design_hf_is_the_lecoutre_epsilon_the_note_names(r_session, tmp_path):
    """Independent mixed-design oracle: GG from the pooled within-group error SSP on orthonormal contrasts; Huynh-Feldt
    in Lecoutre's (1991) correction ((N - g + 1)(k - 1)GG - 2) / ((k - 1)(N - g - (k - 1)GG)), which differs here from
    the original Huynh-Feldt numerator N(k - 1)GG. p_HF uses min(epsilon, 1). The display note and the typed record
    must name the Lecoutre-corrected statistic that is actually computed."""
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.typed_result import typed_record

    rng = np.random.default_rng(414)
    G, n_g, k = 2, 7, 3
    N = G * n_g
    grp = np.repeat(["ctl", "trt"], n_g)
    subj = rng.normal(0, 2, N)[:, None]
    Y = subj + np.array([0.0, 0.5, 1.0]) + (grp == "trt")[:, None] * np.array([0, 0.3, 0.9]) \
        + rng.normal(0, 1, (N, k)) * np.array([0.4, 1.0, 2.6])          # strongly non-spherical errors
    long = pd.DataFrame({"id": np.repeat(np.arange(N), k), "grp": np.repeat(grp, k),
                         "cond": np.tile(["c1", "c2", "c3"], N), "y": Y.ravel()})
    ds = load(tmp_path, long, {"y": CONT})
    res, _ = run_analysis(r_session, ds, BY_KEY["anova_mixed"], {"dependent": ["y"], "id": ["id"], "within": ["cond"],
                                                                  "between": ["grp"]}, {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    t = next(t for t in res.tables if t.name == "Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt")
    rows = {r[t.columns.index("effect")]: dict(zip(t.columns, r)) for r in t.rows}
    # oracle
    E = sum(((Y[grp == g] - Y[grp == g].mean(axis=0)).T @ (Y[grp == g] - Y[grp == g].mean(axis=0))) for g in ("ctl", "trt"))
    C = _helmert(k)
    Ec = C @ E @ C.T
    p_, dfe = k - 1, N - G
    gg = np.trace(Ec) ** 2 / (p_ * np.trace(Ec @ Ec))
    hf_lecoutre = ((dfe + 1) * p_ * gg - 2) / (p_ * (dfe - p_ * gg))
    hf_original = (N * p_ * gg - 2) / (p_ * (dfe - p_ * gg))
    assert abs(hf_lecoutre - hf_original) > 0.02                  # the data discriminate the two conventions
    assert hf_lecoutre < 1                                        # and the cap at 1 is not what decides p_HF
    gm = Y.mean()
    F_w = (N * ((Y.mean(axis=0) - gm) ** 2).sum() / p_) / (np.trace(Ec) / (p_ * dfe))
    w = rows["cond"]
    assert w["F"] == pytest.approx(F_w, rel=1e-9) and (w["df1"], w["df2"]) == (p_, p_ * dfe)
    for eff in ("cond", "grp:cond"):
        r = rows[eff]
        assert r["GG_epsilon"] == pytest.approx(gg, rel=1e-9), eff
        assert r["HF_epsilon"] == pytest.approx(hf_lecoutre, rel=1e-9), eff
        assert r["HF_epsilon"] != pytest.approx(hf_original, rel=1e-3), eff
        e = min(1.0, hf_lecoutre)
        assert r["p_HF"] == pytest.approx(st.f.sf(r["F"], e * r["df1"], e * r["df2"]), rel=1e-8), eff
    assert "with between-subject factors it is the Lecoutre-corrected version" in t.notes
    rec = typed_record(res)
    hf_notes = {json_note for json_note in _find(rec, "huynh_feldt")}
    assert hf_notes and all("Lecoutre-corrected with between factors" in n for n in hf_notes)


def _find(obj, key):
    """Every 'note' of every `key` object anywhere in a typed record."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key and isinstance(v, dict) and "note" in v:
                yield v["note"]
            else:
                yield from _find(v, key)
    elif isinstance(obj, list):
        for v in obj:
            yield from _find(v, key)


# ======================================================================================================== AUD5-07
_GAMMA_NONCONV = (
    "0.00565278,6.32546,8.85184,0.881112,1.91172,202.19,1.93683,4.92555,671.224,0.000150243,0.050454,33.4035,0.236899,"
    "0.0066936,30.0238,0.385664,1.69482,0.153121,0.00730948,0.133393,0.0783229,1.44723,0.15582,0.00585088,8.56328,"
    "0.0641469,2428.93,0.215491,0.0743433,3.19521",
    "-1.289,-0.348,-0.522,1.273,1.825,-1.511,0.111,-0.761,-0.67,0.275,-1.023,-1.819,-0.668,-0.059,0.88,0.269,-0.02,"
    "-0.525,-1.409,-1.834,-0.158,0.754,-0.912,0.8,1.491,-1.096,-0.534,-1.421,-1.243,0.232")
_HINT = "The design is ill-conditioned (e.g. a covariate far from 0 relative to its spread); centring it usually " \
        "removes this warning."


def _uncentred(seed: int, c: float, s: float, n: int = 50):
    rng = np.random.default_rng(seed)
    z = rng.normal(size=n)
    return z, c + s * z, rng.poisson(np.exp(1 + 0.3 * z)).astype(float)


def _cond(x: np.ndarray) -> float:
    return float(np.linalg.cond(np.column_stack([np.ones_like(x), x])))


def test_aud5_07_ill_conditioned_nonconvergence_names_the_cause_and_is_not_refused(r_session, tmp_path):
    """Positive control (kills AUD6 mutant M19, hint never shown): x = 1e6 + N(0, 1e-3), condition number far above
    the existing 1e12 criterion; R stops at its relative-deviance floor. The fit is reported (WARNING, not FAILED) and
    agrees with the centred oracle; the check names ill-conditioning and suggests centring."""
    import statsmodels.api as sm

    z, x, y = _uncentred(1, 1e6, 1e-3)
    assert _cond(x) > 1e14
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": y, "x": x})), "glm_poisson", {"dependent": ["y"],
                                                                                         "predictors": ["x"]})
    assert res.status is Status.WARNING and tab(res, "Model fit")[0]["converged"] is False
    assert f"Check: The model did not converge. {_HINT}" in res.messages
    ref = sm.GLM(y, sm.add_constant(x - 1e6), family=sm.families.Poisson()).fit(tol=1e-13)
    c = {r["term"]: r for r in tab(res, "Coefficients")}["x"]
    assert abs(c["B"] - ref.params[1]) < 1e-3 * c["se"]


def test_aud5_07_negative_controls_no_hint_without_both_conditions(r_session, tmp_path):
    """(1) the same data centred: converged, no message; (2) an ill-conditioned design that converged
    (x = 1e9 + N(0, 1)): no message and status OK (no new refusal, no warning); (3) a well-conditioned Gamma fit that
    did not converge: 'did not converge' WITHOUT the ill-conditioning hint (kills a hint-always mutant)."""
    z, x, y = _uncentred(1, 1e6, 1e-3)
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": y, "x": z})), "glm_poisson", {"dependent": ["y"],
                                                                                         "predictors": ["x"]})
    assert res.status is Status.OK and res.messages == [] and tab(res, "Model fit")[0]["converged"] is True
    z9, x9, y9 = _uncentred(1, 1e9, 1.0)
    assert _cond(x9) > 1e14
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": y9, "x": x9}), "u.csv"), "glm_poisson",
              {"dependent": ["y"], "predictors": ["x"]})
    assert res.status is Status.OK and res.messages == [] and tab(res, "Model fit")[0]["converged"] is True
    gy, gx = (np.array(_vec(s)) for s in _GAMMA_NONCONV)
    assert _cond(gx) < 10
    res = run(r_session, _num(tmp_path, pd.DataFrame({"y": gy, "x": gx}), "g.csv"), "glm_gamma",
              {"dependent": ["y"], "predictors": ["x"]})
    assert tab(res, "Model fit")[0]["converged"] is False and res.status is Status.WARNING
    assert "Check: The model did not converge." in res.messages and "ill-conditioned" not in errors(res)


# ======================================================================================================== AUD6-04
_SEPARATION = ("Not estimable: the predictors separate some zero counts from the rest (e.g. a category or category "
               "combination with only zero counts), so some coefficients are infinite (the fitted mean goes to 0). Merge "
               "or remove the category, or simplify the model.")


def _aud6_04_frame():
    """The AUD6 auditor's minimal case: A(a1, a2, a3) + B(b1, b2) main effects, positive counts only at (a1, b1) and
    (a2, b1), 40 zero rows. All 40 zeros have mu -> 0, but the LP vertex 'counted' 30 of them."""
    rows = []
    for a in ("a1", "a2", "a3"):
        for b in ("b1", "b2"):
            for i in range(10):
                pos = (a, b) in (("a1", "b1"), ("a2", "b1"))
                rows.append({"A": a, "B": b, "y": float(2 + i % 3) if pos else 0.0})
    return pd.DataFrame(rows)


@pytest.mark.parametrize("key", COUNT_KEYS)
def test_aud6_04_separation_refusal_states_no_count(r_session, tmp_path, key):
    """The refusal text is exactly the designed sentence: no number (an LP vertex need not show every separated row).
    An adverse mutation that restores 'separate {k} zero count(s)' fails here (kills AUD7 / AUD8 mutant N11)."""
    from statexplore.analysis import glm

    df = _aud6_04_frame()
    ds = load(tmp_path, df, {"y": CONT})
    vars_ = {"dependent": ["y"], "predictors": ["A", "B"]}
    assert glm.infinite_estimates(ds, vars_, {}) == 1              # a flag, not a count (the decision is unchanged)
    with pytest.raises(AnalysisInputError) as e:
        run(r_session, ds, key, vars_)
    assert str(e.value) == _SEPARATION
    assert not re.search(r"\d", str(e.value).replace("goes to 0)", ""))       # no count anywhere
    # decision semantics unchanged: the same design without the empty-cell pattern is fitted
    df2 = df.copy()
    df2["y"] = np.random.default_rng(604).negative_binomial(2, 0.4, len(df2)).astype(float)   # zeros, none separated
    assert (df2.groupby(["A", "B"]).y.max() > 0).all()
    ok = run(r_session, load(tmp_path, df2, {"y": CONT}, "ok.csv"), key, vars_)
    assert ok.status in (Status.OK, Status.WARNING), ok.messages
    assert glm.infinite_estimates(load(tmp_path, df2, {"y": CONT}, "ok2.csv"), vars_, {}) == 0


# ======================================================================================================== AUD23-03
# The reviewer's 11 controls (AUD23_03_controls.json / Verify_AUD23_03.py, Priority 45C audit) were not supplied to the
# developer. The controls below are re-created from the AUD23-03 description: (a) mutant B1 'unavailable may keep
# ci_low', (b) mutant P3 'invalid cond_max silently falls back to 1e8 (not fail closed)', plus the original red values.

def _genuine_boot_paired():
    import json

    from statexplore.core.schema import AnalysisResult

    a3 = Path(__file__).parent / "fixtures" / "a3"
    return AnalysisResult.from_dict(json.loads((a3 / "r3fe9a94" / "3fe9a94_records.json").read_text(encoding="utf-8"))
                                    ["boot_paired"]["result"])


def _set(res, row, **vals):
    t = next(t for t in res.tables if t.name == "Bootstrap confidence intervals")
    for c, v in vals.items():
        t.rows[row][t.columns.index(c)] = v


@pytest.mark.parametrize("row", [0, 1, 2])
@pytest.mark.parametrize("keep", ["ci_low", "ci_high", "both"])
def test_aud23_03_an_unavailable_interval_keeps_no_limit(row, keep):
    """B1: status 'unavailable' with ci_low set and ci_high None was not tested (only the reverse, B3)."""
    from statexplore.core.typed_result import TypedResultError, typed_record

    res = _genuine_boot_paired()
    t = next(t for t in res.tables if t.name == "Bootstrap confidence intervals")
    lo, hi = t.rows[row][t.columns.index("ci_low")], t.rows[row][t.columns.index("ci_high")]
    if lo is None:                                    # BCa may already be unavailable in the genuine record
        lo, hi = 0.1, 0.2
    _set(res, row, status="unavailable", ci_low=lo if keep in ("ci_low", "both") else None,
         ci_high=hi if keep in ("ci_high", "both") else None)
    with pytest.raises(TypedResultError, match="has status 'unavailable'"):
        typed_record(res)


def test_aud23_03_unavailable_without_limits_is_accepted():
    """Positive control: an interval that is unavailable with neither limit types cleanly (the rule, not a blanket
    refusal of 'unavailable')."""
    from statexplore.core.typed_result import typed_record

    res = _genuine_boot_paired()
    t = next(t for t in res.tables if t.name == "Bootstrap confidence intervals")
    bca_row = 2
    _set(res, bca_row, status="unavailable", ci_low=None, ci_high=None)
    res.tables = [x for x in res.tables if x.name != "BCa parameters"]
    rec = typed_record(res)
    assert rec is not None and t.rows[bca_row][t.columns.index("status")] == "unavailable"


def _unit_band(cond_max):
    """A one-row band whose limits are withheld (None), checked without a result (unit use: the stored claim is the
    only provenance)."""
    from statexplore.analysis import plots

    pd_ = {"conf": 0.95, "traj": {}}
    if cond_max != "absent":
        pd_["cond_max"] = cond_max
    tr = {"V": [[1.0, 0.0], [0.0, 1.0]], "lo": [None], "hi": [None]}
    bad, done = [], []
    plots._check_band(pd_, [[1.0, 0.5]], [0.2, 0.1], lambda e: e, tr, bad, done, None)
    return bad


@pytest.mark.parametrize("cm", [1.0, 1e-300, 0, 1e9, -1e10, True, 1e12, float("inf"), float("nan"), "1e10", [1e10]])
def test_aud23_03_invalid_stored_threshold_fails_closed_with_its_reason(cm):
    """P3: an invalid stored cond_max must produce the fail-closed problem, never a silent 1e8 fallback."""
    bad = _unit_band(cm)
    assert any("is not one this program uses (1e8, 1e+10)" in b for b in bad), bad


@pytest.mark.parametrize("cm", [1e8, 1e10, "absent"])
def test_aud23_03_known_thresholds_are_not_reported_as_invalid(cm):
    bad = _unit_band(cm)
    assert not any("is not one this program uses" in b for b in bad), bad


def test_aud23_03_evidence_docstring_states_the_true_red_set():
    """Evidence correction (text only): test_aud22_01's docstring claimed red on 07d7365 for 0 and 1e9, which passed
    there; the red set was 1.0, 1e-300, True and -1e10 (ALPHA3_AUDIT23_REPORT.md, red_07d7365.txt)."""
    import test_alpha3_audit22 as a22

    doc = a22.test_aud22_01_a_tampered_threshold_cannot_excuse_a_missing_band.__doc__
    assert "1.0 / 1e-300 / True / -1e10" in doc and "0 and 1e9" in doc and "passed" in doc
