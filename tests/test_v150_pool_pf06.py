"""V15-PF06 (M08 / M10): Rubin scalar / vector pooling, Barnard-Rubin df, FMI, p / log p, contrasts, D1 and D2 of
statexplore.mi.pooling against the pinned two-oracle reference (native mice 3.20.0 / mitml 0.4-5 and exact rational
arithmetic) and the inherited PF043 anchor. Pure Python: no R needed."""
from __future__ import annotations

import csv
import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.mi import pooling as P

FX = Path(__file__).parent / "fixtures" / "v150" / "V15-PF06"
CASES = json.loads((FX / "cases.json").read_text(encoding="utf-8"))
EXPECTED = list(csv.DictReader((FX / "expected.csv").open(encoding="utf-8")))
TOL = {"alg": (1e-12, 0.0), "cond": (1e-6, 0.0), "tail": (1e-10, 1e-14), "tailp": (1e-10, 1e-300)}


def _num(x):
    if isinstance(x, str):
        return float(x)
    return float(x)


def _val(text: str) -> float:
    if text in ("Inf", "-Inf", "NaN"):
        return float(text)
    if "/" in text:
        return float(Fraction(text))
    return float(text)


def _close(actual, expected: float, cls: str) -> bool:
    if actual is None:
        return False
    actual = float(actual)
    if math.isinf(expected) or math.isinf(actual):
        return actual == expected
    rel, ab = TOL[cls]
    return abs(actual - expected) <= max(ab, rel * max(abs(actual), abs(expected)))


def _expected(case: str) -> dict[str, tuple[float, str]]:
    return {r["key"]: (_val(r["expected"]), r["tolerance_class"]) for r in EXPECTED if r["case"] == case
            and r["tolerance_class"] != "status"}


SCALAR_KEYS = {"m": "m", "qbar": "qbar", "ubar": "ubar", "b": "b", "t": "t", "riv": "riv", "lambda": "lambda_",
               "df": "df", "fmi": "fmi", "se": "se", "stat": "stat", "ci_low": "ci_low", "ci_high": "ci_high",
               "logp": "log_p", "p": "p"}


def _check_scalar(res: P.ScalarPool, case: str) -> int:
    exp = _expected(case)
    assert exp, case
    n = 0
    for key, (value, cls) in exp.items():
        attr = SCALAR_KEYS[key]
        if key == "p" and value == 0.0:      # underflow: only log p carries the value (checked as logp)
            assert res.p == 0.0
            continue
        assert _close(getattr(res, attr), value, cls), (case, key, getattr(res, attr), value, cls)
        n += 1
    return n


def _scalar_case(cs):
    return P.pool_scalar([_num(x) for x in cs["Q"]], [_num(x) for x in cs["U"]], _num(cs["dfcom"]),
                         null=_num(cs.get("null", 0)), alternative=cs.get("alternative", "two.sided"))


@pytest.mark.parametrize("cs", [c for c in CASES["scalar"] if c["status"] == "ok"], ids=lambda c: c["id"])
def test_M08_rubin_scalar_matches_native_and_exact_oracles(cs):
    res = _scalar_case(cs)
    assert res.status == "ok", (res.reason, res.notes)
    assert _check_scalar(res, cs["id"]) >= 9


@pytest.mark.parametrize("cs", [c for c in CASES["scalar"] if c["status"] != "ok"], ids=lambda c: c["id"])
def test_M08_rubin_scalar_adverse_controlled_status(cs):
    res = _scalar_case(cs)
    assert (res.status, res.reason) == (cs["status"], cs["reason"])
    # never a fake finite variance, df or test
    assert res.t is None and res.df is None and res.p is None and res.log_p is None and res.ci_low is None
    assert res.message and res.message != res.reason


def test_M08_lambda_and_fmi_are_distinct_quantities():
    res = _scalar_case(next(c for c in CASES["scalar"] if c["id"] == "S01"))
    assert res.lambda_ == pytest.approx(4 / 7, rel=1e-15)
    assert abs(res.fmi - res.lambda_) > 0.1
    d = res.to_dict()
    assert d["lambda"] != d["fmi"] and "fmi_convention" in d and "df_convention" in d


def test_M08_zero_between_variance_conventions():
    s06 = _scalar_case(next(c for c in CASES["scalar"] if c["id"] == "S06"))
    s07 = _scalar_case(next(c for c in CASES["scalar"] if c["id"] == "S07"))
    assert s06.b == 0 and s06.df == pytest.approx(420 / 23, rel=1e-14)          # = nu_obs at b = 0
    assert s06.fmi == pytest.approx(2 / (420 / 23 + 3), rel=1e-14)              # BR FMI > 0 although b = 0 (disclosed)
    assert s07.b == 0 and math.isinf(s07.df) and s07.fmi == 0.0                # normal reference
    assert s07.to_dict()["df"] == "Inf"
    assert any("normal reference" in n for n in s07.notes)


def test_M08_no_small_lambda_guard_like_mice_3_20_0():
    """mice 3.20.0 barnard.rubin has no lambda floor (earlier versions used 1e-4): a floored implementation would give
    df = 4e8 in S08 instead of ~1e18 and must fail the pinned reference (mutation control)."""
    cs = next(c for c in CASES["scalar"] if c["id"] == "S08")
    res = _scalar_case(cs)
    exp_df = _expected("S08")["df"][0]
    assert _close(res.df, exp_df, "cond") and res.df > 1e17
    lam_floor = max(res.lambda_, 1e-4)
    floored = (res.m - 1) / lam_floor ** 2
    assert not _close(floored, exp_df, "cond")
    s09 = _scalar_case(next(c for c in CASES["scalar"] if c["id"] == "S09"))
    nu_obs = 51 / 53 * 50 * (1 - s09.lambda_)
    assert s09.df == pytest.approx(nu_obs, rel=1e-12)


def test_M08_lambda_near_one_no_cancellation():
    """S10: 1 - lambda = 7.5e-13; the app forms it as ubar / t and matches the exact df to 1e-12 (mice's subtraction
    is off by 8.9e-5, the disclosed native limitation)."""
    res = _scalar_case(next(c for c in CASES["scalar"] if c["id"] == "S10"))
    assert _close(res.df, _expected("S10")["df"][0], "alg")
    assert math.isinf(res.ci_low) and math.isinf(res.ci_high) and res.to_dict()["ci_high"] == "Inf"
    assert any("unbounded" in n for n in res.notes)


def test_M08_log_p_exact_when_p_underflows():
    for cid in ("S12", "S13"):
        res = _scalar_case(next(c for c in CASES["scalar"] if c["id"] == cid))
        assert res.p == 0.0 and res.log_p < -1e6
        assert _close(res.log_p, _expected(cid)["logp"][0], "tail")
        assert any("log" in n for n in res.notes)


@pytest.mark.parametrize("row", list(csv.DictReader((FX / "tail_grid.csv").open(encoding="utf-8"))),
                         ids=lambda r: f"{r['dist']}-{r['df']}-{r['x']}")
def test_M08_log_tail_matches_100_digit_oracle(row):
    """log p over the whole range (t: df 2.1e-11 ... 1.8e36, |t| up to 5000, p down to 1e-5428516; F: df2 up to 1e9)
    against mpmath at 100 digits: |delta log p| <= max(1e-10 |log p|, 1e-14)."""
    truth = float(row["log_upper_p"])
    if row["dist"] == "t":
        got = P.log_p_t(float(row["x"]), float(row["df"]))
    else:
        d1_, d2_ = map(float, row["df"].split(","))
        got = P.log_p_f(float(row["x"]), d1_, d2_)
    assert abs(got - truth) <= max(1e-10 * abs(truth), 1e-14), (got, truth)


def test_M08_one_sided_tails_and_quantile_guard():
    from scipy import stats

    assert P.log_p_t(-2.0, 10, "greater") == pytest.approx(math.log(stats.t.sf(-2.0, 10)), rel=1e-12)
    assert P.log_p_t(-2.0, 10, "less") == pytest.approx(math.log(stats.t.cdf(-2.0, 10)), rel=1e-12)
    assert P.log_p_t(2.0, math.inf, "greater") == pytest.approx(math.log(stats.norm.sf(2.0)), rel=1e-14)
    # quantile reproduces its tail; at df -> 0 it exceeds the double range: unbounded, never a garbage finite number
    assert P.t_quantile(0.975, 30) == pytest.approx(stats.t.ppf(0.975, 30), rel=1e-14)
    assert P.t_quantile(0.975, 4.44e11) == pytest.approx(1.959963984540054, rel=1e-9)
    assert math.isinf(P.t_quantile(0.975, 2.1e-11))


def _vec_inputs(cs):
    if cs.get("source") == "PF043":
        f = json.loads((FX / "pf043_fits.json").read_text(encoding="utf-8"))
        return f["terms"], f["Q"], f["U"]
    terms = cs.get("terms_per_imp") or cs["terms"]
    return terms, [[_num(x) for x in q] for q in cs["Q"]], [[[_num(x) for x in r] for r in u] for u in cs["U"]]


@pytest.mark.parametrize("cs", [c for c in CASES["vector"] if c["status"] == "ok"], ids=lambda c: c["id"])
def test_M08_M10_rubin_vector_contrasts_and_D1(cs):
    terms, Q, U = _vec_inputs(cs)
    vp = P.pool_vector(Q, U, _num(cs["dfcom"]), terms)
    assert vp.ok, (vp.reason, vp.notes)
    n = 0
    if not cs.get("d1_only"):
        for j, name in enumerate(vp.terms):
            n += _check_scalar(vp.scalars[j], f"{cs['id']}.{name}")
            for c, name2 in enumerate(vp.terms):
                exp = _expected(cs["id"])[f"T[{name},{name2}]"]
                assert _close(vp.T[j, c], *exp), (name, name2)
        for ct in cs.get("contrasts", []):
            res = P.contrast(vp, [_num(x) for x in ct["L"]])
            n += _check_scalar(res, f"{cs['id']}.{ct['id']}")
            L = np.array([_num(x) for x in ct["L"]])
            assert res.t == pytest.approx(float(L @ vp.T @ L), rel=1e-12)      # same Q / U: L'TL
    for sub in [vp.terms] + cs.get("d1_subsets", []):
        lab = f"{cs['id']}.D1[{','.join(sub)}]"
        test = P.joint(vp, names=sub)
        status = [r for r in EXPECTED if r["case"] == lab and r["key"] == "status"]
        if status:
            reason = next(r["expected"] for r in EXPECTED if r["case"] == lab and r["key"] == "reason")
            assert (test.status, test.reason) == (status[0]["expected"], reason)
            assert test.F is None and test.p is None
            n += 1
            continue
        exp = _expected(lab)
        for key, attr in (("F", "F"), ("df1", "df1"), ("df2", "df2"), ("riv", "riv"), ("logp", "log_p"),
                          ("p", "p")):
            if key in exp:
                assert _close(getattr(test, attr), *exp[key]), (lab, key, getattr(test, attr), exp[key])
                n += 1
    assert n > 0


@pytest.mark.parametrize("cs", [c for c in CASES["vector"] if c["status"] != "ok"], ids=lambda c: c["id"])
def test_M08_rubin_vector_adverse_refused(cs):
    terms, Q, U = _vec_inputs(cs)
    vp = P.pool_vector(Q, U, _num(cs["dfcom"]), terms)
    assert (vp.status, vp.reason) == (cs["status"], cs["reason"])
    assert vp.T is None and not vp.scalars


def test_M08_vector_alignment_by_name_not_position():
    cs = next(c for c in CASES["vector"] if c["id"] == "V01")
    terms, Q, U = _vec_inputs(cs)
    ref = P.pool_vector(Q, U, 30, terms)
    # imputation 2 reports its parameters in the other order: aligned by name, identical pooled result
    Q2 = [list(q) for q in Q]
    U2 = [np.array(u) for u in U]
    Q2[1] = Q2[1][::-1]
    U2[1] = U2[1][::-1, ::-1]
    per = [["a", "b"], ["b", "a"], ["a", "b"]]
    got = P.pool_vector(Q2, U2, 30, per)
    assert got.ok and np.allclose(got.T, ref.T, rtol=0, atol=0) and np.array_equal(got.qbar, ref.qbar)
    # positional pooling would have mixed a and b: the mutation must differ
    bad = P.pool_vector(Q2, U2, 30, terms)
    assert not np.allclose(bad.qbar, ref.qbar)


def test_M08_psd_tolerance_is_rounding_only():
    good = np.array([[1.0, 1.0], [1.0, 1.0 + 1e-15]])        # PSD up to rounding: accepted
    assert P.check_covariance(good) == ""
    bad = np.array([[1.0, 1.0], [1.0, 1.0 - 1e-6]])         # eigenvalue -5e-7: a real defect, refused
    assert P.check_covariance(bad) == "not_psd"
    asym = np.array([[1.0, 0.5], [0.5 + 1e-9, 1.0]])
    assert P.check_covariance(asym) == "asymmetric_covariance"


@pytest.mark.parametrize("cs", CASES["d2"], ids=lambda c: c["id"])
def test_M10_D2_matches_mice_D2_chisq(cs):
    res = P.d2([_num(x) for x in cs["d"]], cs["k"])
    if cs["status"] != "ok":
        assert (res.status, res.reason) == (cs["status"], cs["reason"]) and res.F is None
        return
    exp = _expected(cs["id"])
    for key, attr in (("F", "F"), ("F_untruncated", "F_untruncated"), ("df1", "df1"), ("df2", "df2"),
                      ("riv", "riv"), ("p", "p"), ("logp", "log_p")):
        if key in exp:
            assert _close(getattr(res, attr), *exp[key]), (cs["id"], key, getattr(res, attr), exp[key])
    if cs["id"] == "D203":
        assert res.F == 0.0 and res.F_untruncated < 0 and res.p == 1.0


def test_M08_PF043_inherited_anchor_values():
    """The inherited PF043 v0.16.0 accepted values (pooled1..3: qbar ... logp) under their own tolerances (atol 1e-9,
    rtol 1e-7; p relative only), from the app's pooling of the native PF043 lm fits."""
    f = json.loads((FX / "pf043_fits.json").read_text(encoding="utf-8"))
    vp = P.pool_vector(f["Q"], f["U"], f["df_residual"], f["terms"])
    rows = list(csv.reader((FX / "inputs" / "PF043_expected_v0160.csv").open(encoding="utf-8")))
    n = 0
    for _camp, key, exp, atol, rtol in rows:
        if not key.startswith("pooled"):
            continue
        j = int(key[6]) - 1
        name = key.split(".", 1)[1]
        s = vp.scalars[j]
        actual = {"qbar": s.qbar, "ubar": s.ubar, "b": s.b, "t": s.t, "r": s.riv, "lambda_": s.lambda_, "df": s.df,
                  "fmi": s.fmi, "se": s.se, "lo": s.ci_low, "hi": s.ci_high, "p": s.p, "logp": s.log_p}[name]
        assert abs(actual - float(exp)) <= float(atol) + float(rtol) * abs(float(exp)), (key, actual, exp)
        n += 1
    assert n == 39


def test_M08_PF043_fit_inputs_independent_of_R():
    """The Q / U taken from R's lm in pf043_fits.json agree with an independent numpy least-squares fit of the
    inherited completions (so V04 / V05 do not rest on R alone)."""
    f = json.loads((FX / "pf043_fits.json").read_text(encoding="utf-8"))
    c = pd.read_csv(FX / "inputs" / "PF043_Fixed_Completions.csv")
    for i in range(5):
        d = c[c.imputation == i + 1]
        X = np.column_stack([np.ones(len(d)), d.x, d.group])
        beta, *_ = np.linalg.lstsq(X, d.y.to_numpy(), rcond=None)
        res = d.y.to_numpy() - X @ beta
        s2 = res @ res / (len(d) - 3)
        V = s2 * np.linalg.inv(X.T @ X)
        assert np.allclose(beta, f["Q"][i], rtol=1e-10, atol=0)
        assert np.allclose(V, np.array(f["U"][i]), rtol=1e-9, atol=1e-15)
    assert f["df_residual"] == 237
