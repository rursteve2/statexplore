"""T05 / V15-PF14: Teaching Studio simulations SIM01-SIM11 against independent references.

References: tests/fixtures/v150/V15-PF14/sim_reference.json (native R, pinned before the implementation), analytic
formulas stated in each test, and native R refits of single simulated samples. Monte Carlo checks use predeclared
acceptance regions (README of the fixture): exact binomial two-sided 1e-4 for proportions, 4.5 MC SE for means.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from statexplore.teaching_library import simulate as sim

REF = json.loads((Path(__file__).parent / "fixtures" / "v150" / "V15-PF14" / "sim_reference.json").read_text())
RSCRIPT = Path(r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe")


def binom_ok(q: dict, p: float, alpha: float = 1e-4) -> bool:
    n, k = q["reps"], q["count"]
    lo, hi = stats.binom.ppf(alpha / 2, n, p), stats.binom.isf(alpha / 2, n, p)
    return lo <= k <= hi


def mean_ok(q: dict, ref: float, z: float = 4.5) -> bool:
    return abs(q["estimate"] - ref) <= z * q["mc_se"]


# ---- generic contract for every simulation ------------------------------------------------------------------------

@pytest.mark.parametrize("sim_id", sorted(sim.CATALOG))
def test_T05_sim_default_runs_and_records(sim_id):
    small = {"reps": 120} if sim_id != "SIM10" else {"reps": 60, "n": 100, "m": 5}
    r = sim.run(sim_id, small, seed=7)
    rec = r.record()
    assert rec["sim_id"] == sim_id and rec["seed"] == 7 and "PCG64" in rec["rng"]
    assert rec["reps_requested"] == small["reps"] and 0 < rec["reps_completed"] <= small["reps"]
    assert set(rec["params"]) == {c.key for c in sim.CATALOG[sim_id].controls}
    assert r.empirical and r.reference and r.payload["layers"] and r.payload["alt_text"]
    for q in r.empirical.values():
        assert math.isfinite(q["estimate"]) and q["mc_se"] >= 0
    assert r.notes[0] == sim.CATALOG[sim_id].assumptions


@pytest.mark.parametrize("sim_id", sorted(sim.CATALOG))
def test_T05_sim_seed_replay_and_change(sim_id):
    small = {"reps": 120} if sim_id != "SIM10" else {"reps": 60, "n": 100, "m": 5}
    a, b = sim.run(sim_id, small, seed=11), sim.run(sim_id, small, seed=11)
    c = sim.run(sim_id, small, seed=12)
    assert a.empirical == b.empirical and a.one_sample == b.one_sample and a.payload == b.payload
    assert a.empirical != c.empirical


@pytest.mark.parametrize("sim_id", sorted(sim.CATALOG))
def test_T05_sim_cancel_returns_nothing(sim_id):
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 1          # cancel after the first chunk

    with pytest.raises(sim.SimCancelled):
        sim.run(sim_id, {"reps": 2000} if sim_id != "SIM10" else {"reps": 600, "n": 50, "m": 2}, seed=1,
                cancel=cancel)


@pytest.mark.parametrize("sim_id,bad,needle", [
    ("SIM01", {"n": 0}, "Sample size"), ("SIM01", {"n": 2.5}, "whole number"), ("SIM01", {"n": float("nan")}, "finite"),
    ("SIM01", {"reps": 10 ** 7}, "replications"), ("SIM01", {"population": "gamma"}, "not one of"),
    ("SIM02", {"sd": 0.0}, "SD"), ("SIM02", {"sd": -1.0}, "SD"), ("SIM02", {"conf": 1.0}, "Confidence"),
    ("SIM03", {"sd": float("inf")}, "finite"), ("SIM03", {"alpha": 0.0}, "alpha"),
    ("SIM08", {"rho": 1.0}, "correlation"), ("SIM08", {"icc": -0.1}, "Intraclass"),
    ("SIM09", {"m0": 30, "m": 20}, "cannot exceed"), ("SIM10", {"rho": 0.99}, "Correlation"),
    ("SIM10", {"m": 1}, "Imputations"), ("SIM11", {"margin": 0.0}, "margin"),
    ("SIM04", {"leverage": 1}, "true or false"), ("SIM05", {"n": "100"}, "number"),
    ("SIM01", {"bogus": 1}, "unknown control"), ("SIM03", {"n": 2000, "reps": 20000}, "budget"),
])
def test_T05_sim_invalid_controls_refused(sim_id, bad, needle):
    with pytest.raises(sim.SimError) as e:
        sim.run(sim_id, bad, seed=1)
    assert needle.lower() in str(e.value).lower()


def test_T05_sim_invalid_seed_refused():
    for s in (-1, 1.5, "x", True):
        with pytest.raises(sim.SimError):
            sim.run("SIM01", {"reps": 100}, seed=s)


def test_T05_sim_unknown_id_refused():
    with pytest.raises(sim.SimError):
        sim.run("SIM99", {})


# ---- independent references ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("pop", ["normal", "uniform", "exponential", "lognormal", "t3"])
def test_T05_SIM01_mean_and_se_match_theory(pop):
    n = 12
    r = sim.run("SIM01", {"population": pop, "n": n, "reps": 20000}, seed=101)
    mu, sigma = sim.POP_MOMENTS[pop]
    if pop == "lognormal":
        assert mu == pytest.approx(REF["sim01_lognormal_mean"], rel=1e-14)
        assert sigma == pytest.approx(REF["sim01_lognormal_sd"], rel=1e-14)
    if pop == "uniform":
        assert sigma == pytest.approx(REF["sim01_uniform_sd"], rel=1e-14)
    if pop == "t3":
        assert sigma == pytest.approx(REF["sim01_t3_sd"], rel=1e-14)
    assert r.reference["theoretical_se"]["value"] == pytest.approx(sigma / math.sqrt(n), rel=1e-14)
    assert mean_ok(r.empirical["mean_of_means"], mu)
    # SD of the means vs sigma / sqrt(n): relative band 6 % at R = 20000 (heavy-tailed t3 / lognormal SD estimates are
    # noisier than the normal-theory MC SE; band fixed before running)
    assert abs(r.empirical["sd_of_means"]["estimate"] / (sigma / math.sqrt(n)) - 1) < 0.06


def test_T05_SIM01_cauchy_has_no_standard_error():
    r = sim.run("SIM01", {"population": "cauchy", "n": 50, "reps": 500}, seed=3)
    assert r.reference["theoretical_se"]["value"] is None
    assert any("Cauchy" in n for n in r.notes)


@pytest.mark.parametrize("n,conf", [(5, 0.95), (15, 0.90), (40, 0.99)])
def test_T05_SIM02_normal_coverage_is_nominal(n, conf):
    r = sim.run("SIM02", {"population": "normal", "n": n, "sd": 2.0, "conf": conf, "reps": 20000}, seed=202)
    assert binom_ok(r.empirical["coverage"], conf)


def test_T05_SIM02_skewed_small_n_undercovers():
    r = sim.run("SIM02", {"population": "exponential", "n": 5, "conf": 0.95, "reps": 20000}, seed=203)
    assert r.empirical["coverage"]["hi"] < 0.95          # known undercoverage of the t interval for skewed data


@pytest.mark.parametrize("n,d,key", [(20, 0.5, "sim03_power_two_n20_d0.5"), (64, 0.5, "sim03_power_two_n64_d0.5"),
                                     (30, 0.8, "sim03_power_two_n30_d0.8"), (10, 1.0, "sim03_power_two_n10_d1")])
def test_T05_SIM03_analytic_power_matches_R(n, d, key):
    assert sim.analytic_power_t2(n, d, 1.0, 0.05, "two") == pytest.approx(REF[key], abs=1e-9)


def test_T05_SIM03_one_sided_power_matches_R():
    assert sim.analytic_power_t2(20, 0.5, 1.0, 0.05, "greater") == pytest.approx(
        REF["sim03_power_one_sided_n20_d0.5"], abs=1e-9)


@pytest.mark.parametrize("n,d,sides", [(20, 0.5, "two"), (10, 1.0, "two"), (20, 0.5, "greater")])
def test_T05_SIM03_rejection_rates_match_alpha_and_power(n, d, sides):
    r = sim.run("SIM03", {"n": n, "delta": d, "sd": 1.0, "alpha": 0.05, "sides": sides, "reps": 20000}, seed=303)
    assert binom_ok(r.empirical["type_I_error"], 0.05)
    assert binom_ok(r.empirical["power"], sim.analytic_power_t2(n, d, 1.0, 0.05, sides))


def _rscript(code: str, tmp_path: Path) -> dict:
    if not RSCRIPT.is_file() and shutil.which("Rscript") is None:
        pytest.fail("R is required for the native R reference (not a skip: the reference is mandatory)")
    f = tmp_path / "ref.R"
    lib = (Path(__file__).resolve().parents[1] / "r" / "library").as_posix()
    f.write_text(f'.libPaths("{lib}")\n' + code, encoding="utf-8")
    out = subprocess.run([str(RSCRIPT), str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _rvec(v) -> str:
    return "c(" + ", ".join(repr(float(x)) for x in v) + ")"


@pytest.mark.parametrize("params", [{"n": 25, "slope": 0.7, "noise": 2.0, "x_range": 5.0},
                                    {"n": 30, "slope": -0.2, "curvature": 0.3, "leverage": True}])
def test_T05_SIM04_one_sample_slope_matches_native_R(params, tmp_path):
    r = sim.run("SIM04", dict(params, reps=100), seed=404)
    o = r.one_sample
    got = _rscript(f"x <- {_rvec(o['x'])}; y <- {_rvec(o['y'])}; f <- lm(y ~ x); ci <- confint(f)['x', ]\n"
                   "cat(jsonlite::toJSON(list(b = unname(coef(f)[2]), se = unname(sqrt(vcov(f)[2, 2])), "
                   "lo = unname(ci[1]), hi = unname(ci[2]), r = cor(x, y)), digits = I(17), auto_unbox = TRUE))",
                   tmp_path)
    assert o["slope"] == pytest.approx(got["b"], rel=1e-10)
    assert o["se"] == pytest.approx(got["se"], rel=1e-10)
    assert o["ci_low"] == pytest.approx(got["lo"], rel=1e-9) and o["ci_high"] == pytest.approx(got["hi"], rel=1e-9)
    assert o["r"] == pytest.approx(got["r"], rel=1e-10)


def test_T05_SIM04_linear_slope_unbiased_with_analytic_se():
    r = sim.run("SIM04", {"n": 20, "slope": 0.5, "noise": 1.0, "x_range": 10.0, "reps": 20000}, seed=405)
    assert mean_ok(r.empirical["mean_slope"], 0.5)
    se = r.reference["theoretical_se"]["value"]
    x = np.linspace(0, 10, 20)
    assert se == pytest.approx(1.0 / math.sqrt(((x - x.mean()) ** 2).sum()), rel=1e-14)
    assert abs(r.empirical["sd_slope"]["estimate"] / se - 1) < 0.04


@pytest.mark.parametrize("a,c,b", [(1.0, 1.0, 0.0), (0.5, -1.0, 0.3), (2.0, 0.5, 1.0)])
def test_T05_SIM05_confounded_and_adjusted_slopes(a, c, b):
    r = sim.run("SIM05", {"n": 200, "effect": b, "z_to_x": a, "z_to_y": c, "reps": 4000}, seed=505)
    assert mean_ok(r.empirical["adjusted_slope"], b)
    assert mean_ok(r.empirical["unadjusted_slope"], b + c * a / (a * a + 1))
    assert r.reference["unadjusted_slope"]["value"] == pytest.approx(b + c * a / (a * a + 1), rel=1e-14)


@pytest.mark.parametrize("mod", ["binary", "continuous"])
def test_T05_SIM06_conditional_slopes_match_native_R(mod, tmp_path):
    r = sim.run("SIM06", {"n": 60, "slope": 0.4, "interaction": 0.6, "moderator": mod, "reps": 100}, seed=606)
    o = r.one_sample
    levels = list(o["conditional_slopes"])
    got = _rscript(f"x <- {_rvec(o['x'])}; m <- {_rvec(o['m'])}; y <- {_rvec(o['y'])}; f <- lm(y ~ x * m)\n"
                   f"lv <- {_rvec([float(v) for v in levels])}; V <- vcov(f); b <- coef(f)\n"
                   "s <- sapply(lv, function(v) b[['x']] + v * b[['x:m']]); "
                   "se <- sapply(lv, function(v) sqrt(V['x','x'] + 2 * v * V['x','x:m'] + v^2 * V['x:m','x:m']))\n"
                   "cat(jsonlite::toJSON(list(s = s, se = se, int = b[['x:m']]), digits = I(17)))", tmp_path)
    for i, lv in enumerate(levels):
        assert o["conditional_slopes"][lv]["slope"] == pytest.approx(got["s"][i], rel=1e-9)
        assert o["conditional_slopes"][lv]["se"] == pytest.approx(got["se"][i], rel=1e-9)
    assert o["interaction"] == pytest.approx(got["int"][0], rel=1e-9)


def test_T05_SIM06_interaction_unbiased():
    r = sim.run("SIM06", {"n": 100, "interaction": -0.4, "reps": 2000}, seed=607)
    assert mean_ok(r.empirical["interaction"], -0.4)


def test_T05_SIM07_indirect_effect_and_confounding_bias():
    ok = sim.run("SIM07", {"n": 300, "a": 0.5, "b": 0.4, "reps": 3000}, seed=707)
    # the product of two unbiased, independent estimators is unbiased for a x b (X randomised, no confounding)
    assert mean_ok(ok.empirical["indirect"], 0.2)
    bad = sim.run("SIM07", {"n": 300, "a": 0.5, "b": 0.4, "confounder": 1.0, "reps": 3000}, seed=708)
    q = bad.empirical["indirect"]
    assert abs(q["estimate"] - 0.2) > 10 * q["mc_se"]        # visible bias from the unmeasured M-Y confounder


def test_T05_SIM07_non_pd_refused():
    with pytest.raises(sim.SimError):
        sim.validate("SIM07", {"a": float("nan")})


def test_T05_SIM08_cluster_means_exact_alpha_naive_inflated():
    r = sim.run("SIM08", {"mode": "cluster", "clusters": 10, "m": 20, "icc": 0.05, "effect": 0.0, "reps": 4000},
                seed=808)
    assert r.reference["design_effect"]["value"] == pytest.approx(REF["sim08_deff_m20_icc0.05"], rel=1e-14)
    assert r.reference["naive_type_I_approx"]["value"] == pytest.approx(REF["sim08_naive_typeI_m20_icc0.05"],
                                                                        rel=1e-12)
    assert binom_ok(r.empirical["rejection_cluster_means"], 0.05)
    assert r.empirical["rejection_naive"]["lo"] > 0.05           # pseudoreplication inflates the type I error


def test_T05_SIM08_prepost_paired_exact_alpha():
    r = sim.run("SIM08", {"mode": "prepost", "n": 20, "rho": 0.7, "effect": 0.0, "reps": 8000}, seed=809)
    assert binom_ok(r.empirical["rejection_paired_t"], 0.05)
    assert r.reference["sd_ratio_paired_vs_independent"]["value"] == pytest.approx(math.sqrt(0.3))


def test_T05_SIM09_fwer_fdr_references():
    r = sim.run("SIM09", {"m": 20, "m0": 10, "effect": 3.0, "rho": 0.0, "alpha": 0.05, "reps": 8000}, seed=909)
    assert r.reference["FWER_unadjusted_independent"]["value"] == pytest.approx(REF["sim09_fwer_unadj_m0_10"],
                                                                                rel=1e-12)
    assert binom_ok(r.empirical["FWER_unadjusted"], REF["sim09_fwer_unadj_m0_10"])
    for proc in ("bonferroni", "holm"):
        assert r.empirical[f"FWER_{proc}"]["lo"] <= 0.05          # controlled at alpha (bound)
    assert mean_ok(r.empirical["FDR_bh"], 0.05 * 10 / 20)       # BH: FDR = alpha m0 / m under independence
    assert r.empirical["power_holm"]["estimate"] >= r.empirical["power_bonferroni"]["estimate"]


def test_T05_SIM09_holm_bh_match_R_p_adjust(tmp_path):
    rng = np.random.default_rng(5)
    p = rng.uniform(size=(6, 12)) ** 3
    got = _rscript("p <- matrix(" + _rvec(p.ravel()) + ", nrow = 6, byrow = TRUE)\n"
                   "h <- t(apply(p, 1, function(r) p.adjust(r, 'holm') <= 0.05)); "
                   "b <- t(apply(p, 1, function(r) p.adjust(r, 'BH') <= 0.05))\n"
                   "cat(jsonlite::toJSON(list(h = h, b = b)))", tmp_path)
    assert sim.holm_reject(p, 0.05).tolist() == got["h"]
    assert sim.bh_reject(p, 0.05).tolist() == got["b"]


def test_T05_SIM10_mcar_cc_unbiased_mar_mi_unbiased_cc_biased():
    mcar = sim.run("SIM10", {"mechanism": "MCAR", "n": 200, "frac": 0.3, "m": 10, "reps": 300}, seed=1010)
    assert mean_ok(mcar.empirical["bias_complete_case"], 0.0)
    assert mean_ok(mcar.empirical["bias_MI"], 0.0)
    mar = sim.run("SIM10", {"mechanism": "MAR", "n": 200, "rho": 0.6, "strength": 1.5, "frac": 0.3, "m": 10,
                            "reps": 300}, seed=1011)
    assert mean_ok(mar.empirical["bias_MI"], 0.0)
    cc = mar.empirical["bias_complete_case"]
    assert abs(cc["estimate"]) > 8 * cc["mc_se"]
    # independent value of the complete-case bias: E[Y | observed] = rho E[X | observed] by 1-D quadrature
    g0 = mar.one_sample["intercept_of_missingness_model"]
    xs = np.linspace(-9, 9, 40001)
    w = stats.norm.pdf(xs) * (1 - 1 / (1 + np.exp(-(g0 + 1.5 * xs))))
    expect = 0.6 * float((xs * w).sum() / w.sum())
    assert mean_ok(cc, expect)
    # coverage of the MI interval: binomial band around 0.95 (allowing the known slight conservativeness of Rubin's
    # rules: only undercoverage beyond the band would fail)
    assert mar.empirical["coverage_MI"]["hi"] >= 0.95 - 0.0


def test_T05_SIM10_mnar_biases_both_and_delta_shifts():
    r = sim.run("SIM10", {"mechanism": "MNAR", "n": 200, "strength": 1.5, "frac": 0.3, "m": 10, "delta": 0.5,
                          "reps": 200}, seed=1012)
    for k in ("bias_complete_case", "bias_MI"):
        assert abs(r.empirical[k]["estimate"]) > 6 * r.empirical[k]["mc_se"]
    # a delta added to every imputed value shifts the pooled mean by delta x (fraction missing) on average
    shift = r.empirical["bias_MI_delta"]["estimate"] - r.empirical["bias_MI"]["estimate"]
    assert shift == pytest.approx(0.5 * r.empirical["fraction_missing"]["estimate"], abs=0.02)


def test_T05_SIM10_rubin_pooling_matches_mice_pool_scalar(tmp_path):
    rng = np.random.default_rng(8)
    x = rng.normal(size=60)
    y = 0.5 * x + rng.normal(size=60)
    miss = rng.uniform(size=60) < 0.3
    qb, t, nu, lam, b, ub = sim.mi_norm_mean(x, y, miss, 5, np.random.default_rng(9))
    # recompute the per-imputation Q / U with the same RNG stream, then pool in R with mice::pool.scalar
    g = np.random.default_rng(9)
    obs = ~miss
    X1 = np.column_stack([np.ones(obs.sum()), x[obs]])
    bh = np.linalg.lstsq(X1, y[obs], rcond=None)[0]
    res = y[obs] - X1 @ bh
    ch = np.linalg.cholesky(np.linalg.inv(X1.T @ X1))
    Q, U = [], []
    for _ in range(5):
        s = math.sqrt(float(res @ res) / g.chisquare(obs.sum() - 2))
        bs = bh + s * ch @ g.normal(size=2)
        yy = y.copy()
        yy[miss] = np.column_stack([np.ones(miss.sum()), x[miss]]) @ bs + g.normal(0, s, miss.sum())
        Q.append(yy.mean())
        U.append(yy.var(ddof=1) / 60)
    got = _rscript('suppressMessages(library(mice))\n'
                   f"p <- pool.scalar({_rvec(Q)}, {_rvec(U)}, n = 60, k = 1)\n"
                   "cat(jsonlite::toJSON(list(qbar = p$qbar, t = p$t, df = p$df, lambda = p$lambda, b = p$b, "
                   "ubar = p$ubar), digits = I(17), auto_unbox = TRUE))", tmp_path)
    assert qb == pytest.approx(got["qbar"], rel=1e-12)
    assert t == pytest.approx(got["t"], rel=1e-12)
    assert b == pytest.approx(got["b"], rel=1e-12) and ub == pytest.approx(got["ubar"], rel=1e-12)
    assert lam == pytest.approx((1 + 1 / 5) * got["b"] / got["t"], rel=1e-12)
    assert nu == pytest.approx(got["df"], rel=1e-10)


@pytest.mark.parametrize("n,d,key", [(30, 0.0, "sim11_tost_power_n30_m0.5_d0"),
                                     (100, 0.0, "sim11_tost_power_n100_m0.5_d0")])
def test_T05_SIM11_tost_rate_matches_R_power(n, d, key):
    r = sim.run("SIM11", {"n": n, "delta": d, "sd": 1.0, "margin": 0.5, "alpha": 0.05, "reps": 20000}, seed=1111)
    assert binom_ok(r.empirical["equivalence_declared_TOST"], REF[key])


def test_T05_SIM11_size_at_margin_and_nonsignificance_is_not_equivalence():
    r = sim.run("SIM11", {"n": 30, "delta": 0.5, "sd": 1.0, "margin": 0.5, "alpha": 0.05, "reps": 20000}, seed=1112)
    assert binom_ok(r.empirical["equivalence_declared_TOST"], REF["sim11_tost_size_n30_m0.5_dm"])
    assert r.empirical["equivalence_declared_TOST"]["estimate"] <= 0.05 + 0.01
    # with the true difference AT the margin the ordinary test is often non-significant: not evidence of equivalence
    assert r.empirical["nonsignificant_ordinary_t"]["estimate"] > 0.4
