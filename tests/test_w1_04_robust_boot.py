"""W1.04 robust (C13) and bootstrap (C14) inference.

C13 R0 anchors: PF010 (Permanent Fixtures v0.16.0): Score ~ Stress + (Age - 40) / 10 + Group on SX001 (full, complete
cases of Score_MAR, and the high-leverage variant Stress = 20 at ID 1), classical and HC0 / HC1 / HC2 / HC3 / HC4 / HC4m
/ HC5: every covariance element, coefficient estimate / SE / t / residual-df p / natural-log p / Wald t CI, and the
contrast Simulation minus Education, at the archive's own per-key tolerance; refusal statuses for rank-deficient and
unit-leverage designs. The z-based keys of PF010 are not offered by the application (t on residual df only, A-03).
Fixture files are byte copies pinned by SHA-256 (tests/fixtures/a3/PF010_012).

C14: intervals recomputed by an independent numpy implementation from the application's own recorded draws (percentile /
basic type-7 quantiles, BCa with strict-less-than bias and the leave-one-out jackknife acceleration); seed
reproducibility; degenerate data refused; the resampling unit (pairs, within-group) checked by its consequences.
"""
from __future__ import annotations

import csv
import hashlib
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import AnalysisInputError, run_analysis
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

FIX = Path(__file__).parent / "fixtures" / "a3" / "PF010_012"
PINS = {"SX001_Independent_Groups.csv": "d3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f",
        "expected.csv": "1789e43ae90282bd13c9b4ef1de2388793b3844cb1402a5850f081753cf5a0c2",
        "expected_status.csv": "93fcda9416ec8a4d0557ff93bf18fd34b142586c4a9f9f23571d82a11a048705"}
TYPES = ("HC0", "HC1", "HC2", "HC3", "HC4", "HC4m", "HC5")
TERMS = ["(Intercept)", "Stress", "Age10", "Group=Education", "Group=Simulation"]


def test_pf010_fixture_files_are_the_pinned_bytes():
    for name, sha in PINS.items():
        assert hashlib.sha256((FIX / name).read_bytes()).hexdigest() == sha, name


def _expected():
    out: dict[str, dict[str, tuple[float, str, float, float]]] = {}
    with open(FIX / "expected.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["case"], {})[r["metric"]] = (float(r["value"]), r["kind"], float(r["abs_tol"]),
                                                          float(r["rel_tol"]))
    return out


def _ok(got, want) -> bool:
    value, kind, atol, rtol = want
    if kind == "count":
        return got == value
    return abs(got - value) <= atol + rtol * abs(value)


def _pf010_data(tmp_path, case: str) -> Path:
    d = pd.read_csv(FIX / "SX001_Independent_Groups.csv")
    outcome = "Score_MAR" if case == "PF010_missing" else "Score"
    if case == "PF010_high_leverage":
        d.loc[d.ID == 1, "Stress"] = 20.0
    d["Age10"] = (d["Age"] - 40) / 10            # same IEEE operations as the reference's (Age - 40) / 10
    d["Y"] = d[outcome]
    p = tmp_path / f"{case}.csv"
    d[["ID", "Y", "Stress", "Age10", "Group"]].to_csv(p, index=False)
    return p


def _load(p):
    ds = import_file(p)
    for v in ("Y", "Stress", "Age10"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _tab(res, name):
    t = next(t for t in res.tables if t.name == name)
    return [dict(zip(t.columns, r)) for r in t.rows]


@pytest.fixture(scope="module")
def pf010(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    tmp = tmp_path_factory.mktemp("pf010")
    s = RSession(r_worker, tmp / "rs")
    out = {}
    for case in ("PF010_full", "PF010_missing", "PF010_high_leverage"):
        ds = _load(_pf010_data(tmp, case))
        for hc in TYPES:
            res, _ = run_analysis(s, ds, BY_KEY["lm_robust"], {"dependent": ["Y"], "predictors": ["Stress", "Age10", "Group"]},
                                  {"hc_type": hc})
            out[case, hc] = res
    return out


@pytest.mark.parametrize("case", ["PF010_full", "PF010_missing", "PF010_high_leverage"])
@pytest.mark.parametrize("hc", TYPES)
def test_pf010_every_archived_key(pf010, case, hc):
    res = pf010[case, hc]
    assert res.status is Status.OK, res.messages
    exp = _expected()
    base, keys = exp[case], exp[f"{case}_{hc}"]
    fit = _tab(res, "Model fit")[0]
    coefs = {r["term"]: r for r in _tab(res, f"Coefficients ({hc} robust)")}
    cov = {(r["row"], r["col"]): r["covariance"] for r in _tab(res, f"Robust covariance ({hc})")}
    contrast = next(r for r in _tab(res, "Robust pairwise level contrasts") if r["contrast"] == "Simulation - Education")
    got = {"n": fit["n"], "rank": fit["rank"], "df": fit["df_residual"], "max_h": fit["max_leverage"], "rss": fit["rss"]}
    for i, t in enumerate(TERMS, start=1):
        c = coefs[t]
        got[f"beta.{i}"] = c["estimate"]
        got.update({f"estimate.{i}": c["estimate"], f"se.{i}": c["robust_se"], f"statistic.{i}": c["t"],
                    f"t.p.{i}": c["p"], f"t.logp.{i}": c["log10_p"] * math.log(10), f"t.lo.{i}": c["ci_low"],
                    f"t.hi.{i}": c["ci_high"]})
        for j, t2 in enumerate(TERMS, start=1):
            got[f"cov.{i}.{j}"] = cov[(t, t2)]
    got.update({"estimate.6": contrast["estimate"], "se.6": contrast["robust_se"], "statistic.6": contrast["t"],
                "t.p.6": contrast["p"], "t.logp.6": contrast["log10_p"] * math.log(10), "t.lo.6": contrast["ci_low"],
                "t.hi.6": contrast["ci_high"]})
    n_checked = 0
    for metric, want in list(base.items()) + list(keys.items()):
        if metric.startswith("z."):
            continue                                   # normal-reference inference is not an application option
        assert metric in got, metric
        assert _ok(got[metric], want), f"{case} {hc} {metric}: {got[metric]!r} vs {want[0]!r}"
        n_checked += 1
    assert n_checked == 5 + 5 + 25 + 6 * 7 or n_checked == 5 + 5 + 25 + 6 * 7  # base + beta + cov + 6 x (est, se, t, p, logp, lo, hi)


def test_pf010_classical_se_column_is_the_ols_standard_error(pf010):
    exp = _expected()["PF010_full_classical"]
    coefs = {r["term"]: r for r in _tab(pf010["PF010_full", "HC3"], "Coefficients (HC3 robust)")}
    for i, t in enumerate(TERMS, start=1):
        assert _ok(coefs[t]["classical_se"], exp[f"se.{i}"]), t


def test_pf010_refusal_policies(r_session, tmp_path):
    status = {(r["case"], r["metric"]): r["status"] for r in csv.DictReader(open(FIX / "expected_status.csv", encoding="utf-8"))}
    assert status[("PF010_rank_deficient", "robust_policy")] == "refuse_full_covariance"
    assert status[("PF010_unit_leverage", "HC2_HC5_policy")] == "refuse_undefined"
    # rank deficiency: a predictor duplicated under another name
    d = pd.read_csv(FIX / "SX001_Independent_Groups.csv")[["Score", "Stress"]].assign(Stress2=lambda f: f.Stress * 2.0)
    p = tmp_path / "rd.csv"
    d.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("Score", "Stress", "Stress2"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["lm_robust"], {"dependent": ["Score"], "predictors": ["Stress", "Stress2"]}, {})
    assert res.status is Status.FAILED and any("rank-deficient" in m for m in res.messages)
    # unit leverage: a level observed in exactly one row (PF010: intercept + indicator of one observation)
    u = pd.DataFrame({"y": [1.0, 2.5, 2.0, 3.5, 7.0, 4.0], "g": ["a", "a", "a", "a", "z", "a"]})
    p2 = tmp_path / "ul.csv"
    u.to_csv(p2, index=False)
    ds2 = import_file(p2)
    if ds2.var("y").measure.value != "continuous":
        ds2.set_variable_field("y", "measure", "continuous")
    for hc in TYPES:
        res, _ = run_analysis(r_session, ds2, BY_KEY["lm_robust"], {"dependent": ["y"], "predictors": ["g"]}, {"hc_type": hc})
        if hc in ("HC0", "HC1"):
            assert res.status in (Status.OK, Status.WARNING), (hc, res.messages)
        else:
            assert res.status is Status.FAILED and any("leverage 1" in m for m in res.messages), (hc, res.messages)


def test_interaction_models_have_no_level_contrast_table(r_session, tmp_path):
    ds = _load(_pf010_data(tmp_path, "PF010_full"))
    res, _ = run_analysis(r_session, ds, BY_KEY["lm_robust"], {"dependent": ["Y"], "predictors": ["Stress", "Group"]},
                          {"interactions": "two_way"})
    assert res.status is Status.OK and "Robust pairwise level contrasts" not in [t.name for t in res.tables]


# ============================================================================================ C14 bootstrap

def _np_intervals(theta, star, conf, jack=None):
    """Independent numpy implementation (type-7 quantile = numpy 'linear')."""
    a = 1 - conf
    lo, hi = np.quantile(star, [a / 2, 1 - a / 2], method="linear")
    out = {"percentile": (lo, hi), "basic": (2 * theta - hi, 2 * theta - lo)}
    if jack is not None:
        z0 = st.norm.ppf(np.mean(star < theta))
        d = jack.mean() - jack
        acc = np.sum(d ** 3) / (6 * np.sum(d ** 2) ** 1.5)
        zz = st.norm.ppf([a / 2, 1 - a / 2])
        a12 = st.norm.cdf(z0 + (z0 + zz) / (1 - acc * (z0 + zz)))
        out["BCa"] = tuple(np.quantile(star, a12, method="linear"))
    return out


def _ds(tmp_path, df, name="b.csv"):
    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


@pytest.mark.parametrize("conf", [0.95, 0.9])
def test_boot_paired_intervals_recomputed_from_recorded_draws(r_session, tmp_path, conf):
    rng = np.random.default_rng(71)
    pre = rng.normal(10, 2, 25)
    post = pre + rng.gamma(2.0, 0.6, 25)                       # skewed differences: BCa differs from percentile
    df = pd.DataFrame({"pre": pre, "post": post})
    df.loc[3, "pre"] = np.nan                                  # one incomplete pair is excluded, not resampled
    res, _ = run_analysis(r_session, _ds(tmp_path, df), BY_KEY["boot_paired"], {"first": ["post"], "second": ["pre"]},
                          {"boot_draws": 2000, "seed": 7, "conf": conf})
    assert res.status is Status.OK, res.messages
    d = (df.post - df.pre).dropna().to_numpy()
    star = np.array(res.values["bootstrap_draws"])
    assert len(star) == 2000 and res.n_used == 24
    theta = d.mean()
    jack = np.array([np.delete(d, i).mean() for i in range(len(d))])
    want = _np_intervals(theta, star, conf, jack)
    rows = {r["interval"]: r for r in _tab(res, "Bootstrap confidence intervals")}
    for k, (lo, hi) in want.items():
        assert rows[k]["status"] == "ok" and rows[k]["estimate"] == pytest.approx(theta, rel=1e-12)
        assert rows[k]["ci_low"] == pytest.approx(lo, rel=1e-10) and rows[k]["ci_high"] == pytest.approx(hi, rel=1e-10), k
    assert rows["BCa"]["ci_low"] != pytest.approx(rows["percentile"]["ci_low"], rel=1e-6)
    # every draw is a mean of 24 resampled differences: each lies within the range of the differences
    assert star.min() >= d.min() - 1e-12 and star.max() <= d.max() + 1e-12
    settings = _tab(res, "Bootstrap settings")[0]
    assert (settings["draws_requested"], settings["draws_successful"], settings["draws_failed"], settings["seed"]) == (2000, 2000, 0, 7)
    assert "Mersenne-Twister" in settings["rng"] and settings["bootstrap_se"] == pytest.approx(star.std(ddof=1), rel=1e-10)


def test_boot_seed_reproducibility_and_change(r_session, tmp_path):
    x = pd.DataFrame({"y": np.random.default_rng(72).exponential(3.0, 30)})
    ds = _ds(tmp_path, x)
    runs = [run_analysis(r_session, ds, BY_KEY["boot_mean"], {"dependent": ["y"]}, {"boot_draws": 1000, "seed": s})[0]
            for s in (1, 1, 2)]
    a, b, c = (np.array(r.values["bootstrap_draws"]) for r in runs)
    assert np.array_equal(a, b) and not np.array_equal(a, c)
    want = _np_intervals(x.y.mean(), a, 0.95, np.array([np.delete(x.y.to_numpy(), i).mean() for i in range(30)]))
    rows = {r["interval"]: r for r in _tab(runs[0], "Bootstrap confidence intervals")}
    assert rows["BCa"]["ci_low"] == pytest.approx(want["BCa"][0], rel=1e-10)


def test_boot_two_group_resamples_within_groups(r_session, tmp_path):
    rng = np.random.default_rng(73)
    df = pd.DataFrame({"y": np.r_[rng.normal(5, 1, 12), rng.normal(8, 3, 20)], "g": ["a"] * 12 + ["b"] * 20})
    res, _ = run_analysis(r_session, _ds(tmp_path, df), BY_KEY["boot_two_group"], {"dependent": ["y"], "group": ["g"]},
                          {"boot_draws": 1500, "seed": 3})
    star = np.array(res.values["bootstrap_draws"])
    a, b = df.y[df.g == "a"].to_numpy(), df.y[df.g == "b"].to_numpy()
    want = _np_intervals(a.mean() - b.mean(), star, 0.95)
    rows = {r["interval"]: r for r in _tab(res, "Bootstrap confidence intervals")}
    for k in ("percentile", "basic"):
        assert (rows[k]["ci_low"], rows[k]["ci_high"]) == (pytest.approx(want[k][0], rel=1e-10), pytest.approx(want[k][1], rel=1e-10))
    assert rows["BCa"]["status"] == "unavailable" and rows["BCa"]["ci_low"] is None and "not verified" in rows["BCa"]["reason"]
    # within-group resampling preserves group sizes: each draw = mean of 12 a-values - mean of 20 b-values
    assert star.min() >= a.min() - b.max() - 1e-12 and star.max() <= a.max() - b.min() + 1e-12


def test_boot_degenerate_data_refused_and_bca_unavailable_when_undefined(r_session, tmp_path):
    res, _ = run_analysis(r_session, _ds(tmp_path, pd.DataFrame({"pre": [1.0, 2, 3, 4], "post": [2.0, 3, 4, 5]})),
                          BY_KEY["boot_paired"], {"first": ["post"], "second": ["pre"]}, {"boot_draws": 1000})
    assert res.status is Status.FAILED and any("no variation" in m for m in res.messages) and not res.tables
    # 3 values, two identical: some draws equal the estimate; z0 stays finite; a two-point sample far from symmetric
    res2, _ = run_analysis(r_session, _ds(tmp_path, pd.DataFrame({"y": [0.0, 0.0, 0.0, 0.0, 1.0]}), "c.csv"),
                           BY_KEY["boot_mean"], {"dependent": ["y"]}, {"boot_draws": 1000, "seed": 5})
    rows = {r["interval"]: r for r in _tab(res2, "Bootstrap confidence intervals")}
    star = np.array(res2.values["bootstrap_draws"])
    if np.mean(star < 0.2) in (0.0, 1.0):
        assert rows["BCa"]["status"] == "unavailable"
    else:
        assert rows["BCa"]["status"] == "ok"


def test_boot_draw_bounds_are_validated(r_session, tmp_path):
    ds = _ds(tmp_path, pd.DataFrame({"y": [1.0, 2.0, 4.0, 3.5]}))
    with pytest.raises(AnalysisInputError, match="between"):
        run_analysis(r_session, ds, BY_KEY["boot_mean"], {"dependent": ["y"]}, {"boot_draws": 10})


# ------------------------------------------------------------------------------------------- PF017 frozen draws

PF017 = Path(__file__).parent / "fixtures" / "a3" / "PF013_018"
PF017_PINS = {"PF017_Paired_Indices.csv": "9d5e0737b70a14368100a610ceeb9c5753632ebbec1cc9c94a0ce7e9f28db53d",
              "SX002_Paired_Repeated.csv": "77e15168b85d1ab35fac89680c955888079c8200ff8a99bcb4e227da8278c90b",
              "expected.csv": "699390d22cb60456600d8606b6dece74824d774f6780c8d0ff42b1dd5f255e2e"}


def test_pf017_paired_mean_bca_with_the_frozen_draw_manifest(r_session, tmp_path):
    """PF017: SX002 Post - Pre, 600 fixed participant resamples (verification route only: the internal index manifest
    replaces the RNG). Every draw, percentile / basic / BCa limits, z0, acceleration and adjusted levels."""
    for name, sha in PF017_PINS.items():
        assert hashlib.sha256((PF017 / name).read_bytes()).hexdigest() == sha, name
    exp = {}
    with open(PF017 / "expected.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["campaign"] == "PF017":
                exp[r["metric"]] = (float(r["value"]), "number", float(r["abs_tol"]), float(r["rel_tol"]))
    ds = import_file(PF017 / "SX002_Paired_Repeated.csv")
    for v in ("Pre", "Post"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["boot_paired"], {"first": ["Post"], "second": ["Pre"]}, {},
                          internal={"index_file": (PF017 / "PF017_Paired_Indices.csv").as_posix()})
    assert res.status is Status.OK, res.messages
    star = res.values["bootstrap_draws"]
    rows = {r["interval"]: r for r in _tab(res, "Bootstrap confidence intervals")}
    bca = _tab(res, "BCa parameters")[0]
    got = {"estimate": rows["percentile"]["estimate"], "percentile_lo": rows["percentile"]["ci_low"],
           "percentile_hi": rows["percentile"]["ci_high"], "basic_lo": rows["basic"]["ci_low"],
           "basic_hi": rows["basic"]["ci_high"], "bca_lo": rows["BCa"]["ci_low"], "bca_hi": rows["BCa"]["ci_high"],
           "z0": bca["z0"], "acceleration": bca["acceleration"], "bca_prob_lo": bca["adjusted_level_low"],
           "bca_prob_hi": bca["adjusted_level_high"]}
    got.update({f"draw{i}": v for i, v in enumerate(star, start=1)})
    assert len(star) == 600 and set(got) == set(exp)
    for k, want in exp.items():
        assert _ok(got[k], want), f"{k}: {got[k]!r} vs {want[0]!r}"
    assert _tab(res, "Bootstrap settings")[0]["rng"] == "frozen index manifest (verification only)"
