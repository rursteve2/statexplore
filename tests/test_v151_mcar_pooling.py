"""v1.5.1 mcar workstream: pooling boundary defects SX150-AUD-003 / -004 / -006 / -010 and adjacent pooling findings.

Oracles (never the app's output), fixture tests/fixtures/v151/SX150-AUD-POOL (cases.json, README.md):
* expected_exact.json -- oracle_exact.py, exact rational arithmetic (fractions.Fraction) for every rational quantity
  (Barnard-Rubin df, FMI, Reiter 2007 df, Li et al. df), 60-digit decimals for D2; values beyond binary64 are "Inf"
  with their base-10 exponent.
* expected_native.json -- oracle_pool.R, native mice 3.20.0 pool.scalar / D2.chisq and mitml 0.4-5 .D1, plus R's
  pt / qt / pnorm / qnorm / pf / pchisq evaluated at the EXACT statistic and df ("at_exact").
* SX150-AUD-004: R covariance matrices of the routes' own kinds (asym_matrices.json, oracle_asym.R) and closed-form
  correlation-scale algebra.
Tolerance classes are the predeclared V15-PF06 classes (alg 1e-12 relative; cond 1e-6; p 1e-10 relative + 1e-14).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from statexplore.mi import pooling as P

FX = Path(__file__).parent / "fixtures" / "v151" / "SX150-AUD-POOL"
CASES = json.loads((FX / "cases.json").read_text(encoding="utf-8"))
EXACT = json.loads((FX / "expected_exact.json").read_text(encoding="utf-8"))
NATIVE = json.loads((FX / "expected_native.json").read_text(encoding="utf-8"))
ALG, COND = 1e-12, 1e-6


def _num(x):
    if isinstance(x, dict):                       # {"value": "Inf", "log10": ...}: beyond binary64
        return math.inf if x["value"] == "Inf" else -math.inf
    if x == "Inf":
        return math.inf
    if x == "-Inf":
        return -math.inf
    return float(x)


def _rel(a, b, tol):
    a, b = float(a), _num(b)
    if math.isinf(b) or math.isinf(a):
        return a == b
    return abs(a - b) <= tol * max(abs(a), abs(b))


def _p(a, b):
    b = _num(b)
    return abs(a - b) <= 1e-10 * abs(b) + 1e-14


def _scalar(cid):
    c = next(c for c in CASES["scalar"] if c["id"] == cid)
    return c, P.pool_scalar(c["Q"], c["U"], math.inf if c["dfcom"] is None else c["dfcom"])


# ---------------------------------------------------------------------------------------- SX150-AUD-003 (scalar)

def test_SX150_AUD_003_tiny_positive_lambda_gives_normal_limit_not_ZeroDivisionError():
    c, r = _scalar("AUD003-S1")                       # the audit's counterexample
    e, n = EXACT["scalar"]["AUD003-S1"], NATIVE["at_exact"]["scalar"]["AUD003-S1"]
    assert r.ok and r.reason == ""
    assert e["df"]["value"] == "Inf" and e["df"]["log10"] > 308                     # exact df is beyond binary64
    assert math.isinf(r.df) and r.to_dict()["df"] == "Inf"
    assert _rel(r.qbar, e["qbar"], ALG) and _rel(r.t, e["t"], ALG) and _rel(r.b, e["b"], ALG)
    assert _rel(r.lambda_, e["lambda"], ALG) and _rel(r.fmi, e["fmi"], ALG)         # FMI = lambda (normal limit)
    assert _p(r.p, n["p"]) and _rel(r.ci_low, n["ci_low"], ALG) and _rel(r.ci_high, n["ci_high"], ALG)
    assert any("exceeds the double-precision range" in x for x in r.notes)
    assert not any("identical across imputations" in x for x in r.notes)           # b > 0: not "identical"


@pytest.mark.parametrize("cid", [c["id"] for c in CASES["scalar"] if c["id"] != "AUD003-S10"])
def test_SX150_AUD_003_scalar_boundary_grid_matches_exact_algebra_and_R_tails(cid):
    c, r = _scalar(cid)
    e, n = EXACT["scalar"][cid], NATIVE["at_exact"]["scalar"][cid]
    assert r.ok, (r.status, r.reason)
    assert _rel(r.df, e["df"], ALG), (r.df, e["df"])
    assert _rel(r.qbar, e["qbar"], ALG) and _rel(r.t, e["t"], ALG)
    # FMI: relative where it is a normal double; absolute 1e-300 where the exact value is subnormal (S4 / S5)
    assert _rel(r.fmi, e["fmi"], ALG) or abs(r.fmi - _num(e["fmi"])) < 1e-300, (r.fmi, e["fmi"])
    assert _p(r.p, n["p"]), (r.p, n["p"])
    assert _rel(r.ci_low, n["ci_low"], ALG) and _rel(r.ci_high, n["ci_high"], ALG)
    for k in ("df", "fmi", "p", "ci_low", "ci_high", "se", "riv", "lambda"):
        v = r.to_dict()[k]
        assert v is not None and (isinstance(v, str) or math.isfinite(v)), (k, v)   # never NaN in a record


def test_SX150_AUD_003_exact_zero_b_and_underflowed_b_are_reported_differently():
    _c, same = _scalar("AUD003-S6")                     # identical estimates: exact b = 0
    _c, under = _scalar("AUD003-S5")                    # estimates differ, (1e-170)^2 underflows: b = 0 in arithmetic
    assert EXACT["scalar"]["AUD003-S6"]["estimates_identical"] and not EXACT["scalar"]["AUD003-S5"]["estimates_identical"]
    assert same.b == 0.0 and under.b == 0.0
    assert any("identical across imputations" in x for x in same.notes)
    assert not any("identical across imputations" in x for x in under.notes)
    assert any("below the double-precision range" in x for x in under.notes)
    # zero within variance: the reason follows the estimates, not the underflowed b
    z = P.pool_scalar([0.0, 1e-170], [0.0, 0.0], math.inf)
    assert (z.status, z.reason) == ("nonestimable", "zero_within_variance")
    z0 = P.pool_scalar([1.0, 1.0], [0.0, 0.0], math.inf)
    assert (z0.status, z0.reason) == ("nonestimable", "zero_total_variance")


def test_SX150_AUD_003_df_tending_to_zero_gives_unbounded_interval_and_p_one():
    """S10: riv overflows and the exact df is 1.13e-319. R's qt / pt are not usable there (qt returns 3e-110); the
    reference is the analytic limit df -> 0+: P(|T_df| > x) -> 1 for every x and the quantile -> infinity."""
    _c, r = _scalar("AUD003-S10")
    # the exact df is subnormal (spacing 4.9e-324): agreement to a few subnormal units, not 1e-12 relative
    assert r.ok and abs(r.df - _num(EXACT["scalar"]["AUD003-S10"]["df"])) <= 8 * 5e-324
    assert _rel(r.fmi, EXACT["scalar"]["AUD003-S10"]["fmi"], ALG)                   # exact FMI 1 (no NaN)
    assert r.p == pytest.approx(1.0, abs=1e-12) and math.isinf(r.ci_low) and math.isinf(r.ci_high)


def test_SX150_AUD_003_adjacent_nu_obs_overflow_and_riv_overflow_give_exact_values_not_nan():
    """Adjacent findings in barnard_rubin_df / FMI (same overflow class): complete-data df 1e200 made
    (1 - lambda)(1 + nu)nu overflow (inf / inf = NaN df, native mice NaN too); a subnormal ubar made riv overflow and
    FMI NaN (native mice NaN). Exact rational references: df 60.5 and FMI 1."""
    for cid in ("AUD003-S8", "AUD003-S9"):
        _c, r = _scalar(cid)
        e = EXACT["scalar"][cid]
        assert r.ok and _rel(r.df, e["df"], ALG) and _rel(r.fmi, e["fmi"], ALG), (cid, r.df, r.fmi)
    assert NATIVE["scalar"]["AUD003-S8"]["df"] == "NaN" and NATIVE["scalar"]["AUD003-S9"]["fmi"] == "NaN"


def test_SX150_AUD_003_adjacent_between_variance_overflow_is_typed_not_nan():
    """Adjacent: estimates 1e200 apart make b = (1e200)^2 / 2 overflow; v1.5.0 returned status ok with NaN lambda /
    df / p. The pooled variance is not representable: typed nonestimable, no numbers (exact b = 5e399 > 1.8e308)."""
    r = P.pool_scalar([0.0, 1e200], [1.0, 1.0], 30)
    assert (r.status, r.reason) == ("nonestimable", "not_representable")
    assert r.t is None and r.df is None and r.p is None and r.ci_low is None and r.qbar == 5e199
    assert "double-precision range" in r.message


def test_SX150_AUD_003_positive_controls_equal_native_mice():
    for cid in ("AUD003-S11", "AUD003-S12", "AUD003-S7"):
        _c, r = _scalar(cid)
        nat = NATIVE["scalar"][cid]
        for key, val in (("df", r.df), ("fmi", r.fmi), ("t", r.t), ("p", r.p), ("ci_low", r.ci_low)):
            assert _rel(val, nat[key], 1e-12) or abs(val - _num(nat[key])) < 1e-14, (cid, key, val, nat[key])


def test_SX150_AUD_003_vector_and_contrast_paths_inherit_the_stable_df():
    Q = [[0.0, 1.0], [1e-90, 1.3]]
    U = [np.eye(2), np.eye(2)]
    vp = P.pool_vector(Q, U, math.inf, ["a", "b"])
    assert vp.ok and math.isinf(vp.scalars[0].df) and math.isfinite(vp.scalars[1].df)
    c = P.contrast(vp, [1.0, 0.0])
    assert c.ok and math.isinf(c.df) and c.p == pytest.approx(1.0, abs=1e-15)


# ---------------------------------------------------------------------------------------- SX150-AUD-006 (D1)

def _d1_inputs(des, dfc, lab):
    k, m = des["k"], des["m"]
    center = CASES["d1"]["center"]
    kind, val = lab.split("=")
    val = float(val)
    Q = np.empty((m, k))
    for i in range(m):
        for j in range(k):
            e = (1 if i % 2 == 0 else -1) * (j + 1)
            Q[i, j] = center[j] + val * e if kind == "spread" else val * (center[j] + e)
    return Q, np.tile(np.eye(k), (m, 1, 1))


def _c2_exact(des, dfc, lab):
    """c2 = v* - 4(1 + a) of the Reiter df in exact rationals from the binary64 inputs (U_i = I, so ubar = I).
    v1.5.1 fix workstream (G5-N1, owner decision OWN-151-03): the df is refused whenever c2 <= 0."""
    from fractions import Fraction as Fr
    Q, _U = _d1_inputs(des, dfc, lab)
    m, k = Q.shape
    Qf = [[Fr(float(x)) for x in row] for row in Q]
    qbar = [sum(Qf[i][j] for i in range(m)) / m for j in range(k)]
    r = (1 + Fr(1, m)) * sum(sum((Qf[i][j] - qbar[j]) ** 2 for i in range(m)) / (m - 1) for j in range(k)) / k
    t = k * (m - 1)
    d = Fr(dfc)
    return (d + 1) / (d + 3) * d - 4 * (1 + r * t / (t - 2))


_D1_IDS = [(des, dfc, lab) for des in CASES["d1"]["designs"] for dfc in CASES["d1"]["dfcom"]
           for lab in [f"spread={s:g}" for s in CASES["d1"]["spread"]] + [f"tiny={s:g}" for s in CASES["d1"]["tiny_scale"]]]


@pytest.mark.parametrize("des,dfc,lab", _D1_IDS, ids=[f"{d['id']}-df{f}-{l}" for d, f, l in _D1_IDS])
def test_SX150_AUD_006_D1_reiter_df_matches_exact_rational_reference(des, dfc, lab):
    cid = f"{des['id']}|dfcom={dfc:g}|{lab}"
    e = EXACT["d1"][cid]
    Q, U = _d1_inputs(des, dfc, lab)
    r = P.d1(Q, U, dfc)
    if not e["df2_positive"] or _c2_exact(des, dfc, lab) <= 0:
        # outside the derivation domain c2 > 0 (OWN-151-03; this includes every point where the expression is <= 0):
        # a typed refusal, never an invented df (v1.5.0: reiter_t_lt_4 by accident of the final check,
        # ZeroDivisionError, or the erratic expression value; the fix workstream changed this branch from
        # "df2 <= 0 only" to "c2 <= 0")
        assert (r.status, r.reason) == ("nonestimable", "reiter_domain") and r.p is None and r.df2 is None
        return
    assert r.ok, (r.status, r.reason)
    assert _rel(r.F, e["F"], ALG) and _rel(r.df2, e["df2"], ALG), (r.df2, e["df2"], e["df2_rule"])
    assert _p(r.p, NATIVE["at_exact"]["d1"][cid]["p"])


def test_SX150_AUD_006_audit_counterexample_is_a_typed_refusal_outside_the_domain():
    # v1.5.1 fix workstream (G5-N1 / OWN-151-03): dfcom = 3 gives v* = (3 + 1)/(3 + 3) * 3 = 2, so c2 = v* - 4 = -2 <= 0
    # even at a = 0: outside the derivation domain -> typed refusal (the mcar workstream had returned the limit v* = 2)
    r = P.d1(np.tile([1.0, 2.0], (20, 1)), np.tile(np.eye(2), (20, 1, 1)), 3)
    assert (r.status, r.reason, r.df2, r.p) == ("nonestimable", "reiter_domain", None, None)
    assert NATIVE["d1"]["k2m20|dfcom=3|spread=0"]["df2"] == "NaN"   # mitml divides 0 by 0 here
    # inside the domain the a = 0 limit is kept: dfcom = 10, v* = 110 / 13
    r10 = P.d1(np.tile([1.0, 2.0], (20, 1)), np.tile(np.eye(2), (20, 1, 1)), 10)
    assert r10.ok and r10.df2 == pytest.approx(110 / 13, rel=1e-15)


def test_SX150_AUD_006_tiny_r_next_to_vstar_2_is_refused_where_mitml_jumps_to_4():
    """dfcom = 3 (v* = 2) and r = 2.8e-160: mitml forms c1 = v* - 2(1 + a) = 0 (1 + a rounds to 1) and returns 4; the
    expression's exact value is 2 - O(a). v1.5.1 fix workstream (G5-N1 / OWN-151-03): c2 = -2 - 4a <= 0, outside the
    derivation domain, so the D1 df is refused (no value, neither mitml's 4 nor the expression's 2)."""
    cid = "k2m20|dfcom=3|tiny=1e-80"
    Q, U = _d1_inputs(CASES["d1"]["designs"][0], 3, "tiny=1e-80")
    r = P.d1(Q, U, 3)
    assert NATIVE["d1"][cid]["df2"] == 4 and _num(EXACT["d1"][cid]["df2"]) == pytest.approx(2.0, rel=1e-12)
    assert (r.status, r.reason) == ("nonestimable", "reiter_domain")


def test_SX150_AUD_006_reiter_df_poles_and_limits_closed_form():
    # exact pole c2 = 0: v* = 4(1 + a) -> limit 4 (|z| -> infinity); exact pole c1 = 0 likewise
    dfc = 6.0                                       # v* = 42/9
    t = 5
    a = (42.0 / 9.0) / 4.0 - 1.0                    # c2 = 0
    r = a * (t - 2) / t
    # v1.5.1 fix workstream (G5-N1 / OWN-151-03): c2 <= 0 is outside the derivation domain -> NaN (caller refuses);
    # the mcar workstream had returned the pole limit 4 here and v* = 2 for dfcom = 3
    assert math.isnan(P.reiter_df(r, t, dfc))
    assert P.reiter_df(0.0, 38, 10.0) == pytest.approx(10 * 11 / 13, rel=1e-15)     # a = 0: v*
    assert math.isnan(P.reiter_df(0.0, 38, 3.0))
    assert math.isnan(P.reiter_df(1e-300, 38, 3.0))
    a2 = (42.0 / 9.0) / 4.0 - 1.0 - 1e-13             # c2 tiny positive next to the pole: v -> 4 from above
    assert 4.0 <= P.reiter_df(a2 * (t - 2) / t, t, dfc) < 4.001


def test_SX150_AUD_006_positive_control_pf06_regular_values_unchanged():
    # V15-PF06 regular D1 cases are pinned by tests/test_v150_pool_pf06.py; here a direct mitml comparison
    regular = [cid for cid, e in EXACT["d1"].items() if "spread=0.3" in cid or "spread=1|" in cid + "|"
               if e["df2_positive"] and e["df2_rule"] == "expression" and isinstance(NATIVE["d1"][cid]["df2"], float)
               and _c2_exact(next(d for d in CASES["d1"]["designs"] if d["id"] == cid.split("|")[0]),
                             float(cid.split("|")[1].split("=")[1]), cid.split("|")[2]) > 0]   # G5-N1 domain
    assert len(regular) >= 10
    for cid in regular:
        des = next(d for d in CASES["d1"]["designs"] if d["id"] == cid.split("|")[0])
        dfc = float(cid.split("|")[1].split("=")[1])
        Q, U = _d1_inputs(des, dfc, cid.split("|")[2])
        r = P.d1(Q, U, dfc)
        nat = NATIVE["d1"][cid]
        assert r.ok and _rel(r.df2, nat["df2"], 1e-12) and _rel(r.F, nat["F"], 1e-12) and _p(r.p, nat["p"])


# ---------------------------------------------------------------------------------------- SX150-AUD-010 (D2)

@pytest.mark.parametrize("cid", [c["id"] for c in CASES["d2"]])
def test_SX150_AUD_010_D2_tiny_equal_ordinary_large_statistics(cid):
    c = next(c for c in CASES["d2"] if c["id"] == cid)
    e, nat, at = EXACT["d2"][cid], NATIVE["d2"][cid], NATIVE["at_exact"]["d2"][cid]
    r = P.d2(c["d"], c["k"])
    assert r.ok
    if cid == "AUD010-D2-7":
        # 1e300-sized statistics: sqrt differences sit at one ulp, so riv itself is ill-conditioned in double
        # (exact riv 4.1e267, native 5.0e268); the app reproduces the native arithmetic -- recorded, not an
        # overflow defect (see WS_MCAR_NOTES.md, adjacent observation)
        assert _rel(r.F, nat["F"], 1e-12) and _rel(r.df2, nat["df2"], 1e-12) and _p(r.p, nat["p"])
        return
    assert _rel(r.F, e["F"], COND)
    assert _rel(r.riv, e["riv"], COND) or abs(r.riv - e["riv"]) < 1e-30
    if e["df2"] == "Inf" or (e["df2_log10"] or 0) > 17:
        # df2 beyond 1e17: F(k, df2) equals chi-square(k)/k to double precision; the app may give inf (r below the
        # double range of 1 / r^2) or the exact huge df -- the p must be the chi-square limit either way
        assert r.df2 > 1e17
    else:
        assert _rel(r.df2, e["df2"], COND)
    assert _p(r.p, at["p"]) and _p(r.p, nat["p_chisq_limit"] if r.df2 > 1e17 else nat["p"])


def test_SX150_AUD_010_audit_counterexample_overflow():
    r = P.d2([1e-160, 2e-160], 1)
    assert r.ok and math.isinf(r.df2) and r.to_dict()["df2"] == "Inf"
    assert EXACT["d2"]["AUD010-D2-1"]["df2_log10"] > 308
    assert any("exceeds the double-precision range" in n for n in r.notes)
    assert _p(r.p, NATIVE["d2"]["AUD010-D2-1"]["p_chisq_limit"])


def test_SX150_AUD_010_adjacent_D1_infinite_dfcom_tiny_r_overflow():
    """Same overflow in d1 when the complete-data df is infinite (Li et al. 1991: (1 + (1 - 2/t)/r)^2)."""
    des = next(d for d in CASES["d1"]["designs"] if d["id"] == "k2m20")
    Q, U = _d1_inputs(des, None, "tiny=1e-80")
    r = P.d1(Q, U, math.inf)
    e, nat = EXACT["d1"]["AUD010-D1INF-1"], NATIVE["d1"]["AUD010-D1INF-1"]
    assert e["df2"]["value"] == "Inf" and nat["df2"] == "Inf"
    assert r.ok and math.isinf(r.df2) and _rel(r.F, e["F"], ALG) and _p(r.p, nat["p_chisq"])
    assert any("exceeds the double-precision range" in n for n in r.notes)


# ---------------------------------------------------------------------------------------- SX150-AUD-004 (symmetry)

ASYM = json.loads((Path(__file__).parent / "fixtures" / "v151" / "SX150-AUD-004" / "asym_matrices.json")
                  .read_text(encoding="utf-8"))["matrices"]


def test_SX150_AUD_004_gross_asymmetry_refused_at_every_scale():
    A = np.array([[1e-16, 1e-16], [0.0, 1e-16]])                  # the audit's counterexample: 100 % asymmetric
    for s in (1.0, 1e16, 2.0 ** -900, 2.0 ** 900):
        assert P.check_covariance(A * s) == "asymmetric_covariance", s


def test_SX150_AUD_004_valid_route_covariances_from_R_are_accepted():
    """688 covariances of the routes' kinds from R (lm, glm, clm, HC0 / HC3 sandwich as analysis/robust.py,
    multinom as sx_mn_vcov; predictor units 2^-20 .. 2^20, rho up to 0.99999). Every one is a valid covariance
    (R's own symmetric-to-rounding output). v1.5.0 refused 102 of them (HC / multinom with collinear predictors) and a
    purely relative 64 eps rule would refuse 117: both are false refusals."""
    bad = [(m["kind"], m["scale"], m["rho"], P.check_covariance(np.array(m["V"]))) for m in ASYM
           if P.check_covariance(np.array(m["V"]))]
    assert len(ASYM) >= 600 and not bad, bad[:5]
    assert max(m["rel_corr"] / max(1.0, m["kappa"]) for m in ASYM) < 64          # the declared bound holds in R


def test_SX150_AUD_004_check_is_invariant_to_units_of_each_parameter():
    rng = np.random.default_rng(151004)
    for m in ASYM[::7]:
        A = np.array(m["V"])
        base = P.check_covariance(A)
        for _ in range(3):
            d = 2.0 ** rng.integers(-30, 31, size=A.shape[0]).astype(float)      # exact power-of-two units
            assert P.check_covariance(A * np.outer(d, d)) == base
        Bad = A.copy()
        Bad[0, 1] = Bad[0, 1] + 1e-3 * math.sqrt(A[0, 0] * A[1, 1])             # gross asymmetry
        assert P.check_covariance(Bad) == "asymmetric_covariance"
        assert P.check_covariance(Bad * 2.0 ** -600) == "asymmetric_covariance"


def test_SX150_AUD_004_closed_form_threshold_and_zero_matrix():
    eps = float(np.finfo(float).eps)
    assert P.check_covariance(np.zeros((3, 3))) == ""                          # safe zero matrix
    Z = np.zeros((2, 2))
    Z[0, 1] = 1e-300                                                           # asymmetry in a zero-variance row
    assert P.check_covariance(Z) == "asymmetric_covariance"
    for rho in (0.0, 0.9, 0.999):
        kappa = (1 + rho) / (1 - rho)                                          # eigenvalues 1 +- rho
        tol = min(64 * eps * max(1.0, kappa), P.SYM_CORR_CAP)
        ok = np.array([[1.0, rho + 0.5 * tol], [rho, 1.0]])
        bad = np.array([[1.0, rho + 2.0 * tol], [rho, 1.0]])
        for s in (1.0, 2.0 ** -500, 2.0 ** 500):
            assert P.check_covariance(ok * s) == "" and P.check_covariance(bad * s) == "asymmetric_covariance"


# ---------------------------------------------------------------------------------------- adjacent: OverflowError class

def test_SX150_AUD_003_adjacent_deep_tail_with_huge_finite_df_no_OverflowError():
    """log_p_t's Stirling series used y2 ** 3 (OverflowError for df ~1e100, reached by pool_scalar with a huge finite
    df and |stat| > ~38). Oracle: R log(2) + pt(-50, 1e100, log.p = TRUE) = -1254.1382139588602."""
    assert P.log_p_t(50.0, 1e100) == pytest.approx(-1254.1382139588602, rel=1e-13)
    r = P.pool_scalar([60.0, 60.0], [1.0, 1.0], 1e100)                    # b = 0: df = nu_obs ~ 1e100 (finite)
    assert r.ok and math.isfinite(r.df) and r.df > 1e99 and r.log_p < -700


def test_SX150_AUD_003_adjacent_fsum_intermediate_overflow_is_typed():
    """math.fsum raises OverflowError on an intermediate overflow; v1.5.0 crashed (pool_scalar, pool_vector, d2)."""
    s = P.pool_scalar([1e308, 1e308], [1.0, 1.0], 10)
    assert (s.status, s.reason) == ("nonestimable", "not_representable") and s.p is None
    v = P.pool_vector([[1e308], [1e308]], [[[1.0]], [[1.0]]], 10, ["a"])
    assert (v.status, v.reason) == ("nonestimable", "not_representable") and v.T is None
    w = P.d2([1e308, 1e308], 1)
    assert (w.status, w.reason) == ("nonestimable", "not_representable") and w.p is None
