"""Beta.2 statistical coverage, directive section 6: C01, C24 / G08 / A-02 (Fisher), A-02 / C23 / C27 (typed records of
the retained legacy association analyses), C47 (mediation), and the corrections B2-STAT-D01 (fisher_mc 2 x 2 label)
and B2-STAT-D02 (mediation failed bootstrap draws).

Every value is the APP's output through run_analysis (the Analysis Builder's own entry point) and, where the analysis
is typed, its typed record (core.typed_result.typed_record, also what exports write); expected values come from
INDEPENDENT oracles: own Python math (exact enumeration, noncentral-t inversion, OLS), SciPy / statsmodels, or a FRESH
R process (b2_stat_util.rscript). Tolerances are the existing approved ones, named at each use:
  - C01 d / g estimate rel 1e-9, interval rel 1e-8: tests/test_alpha3_d12_d14.py (REL; _check_d_g)
  - t / p / CI of the mean rel 1e-9: tests/test_w1_02_ttests.py (REL)
  - Fisher p rel 1e-10, chi-square rel 1e-10, chi-square p rel 1e-8, V rel 1e-10, OR / RR rel 1e-12 with CIs rel 1e-10,
    RD rel 1e-12 with CI rel 1e-8, conditional OR rel 1e-4 with CI rel 2e-4, phi rel 1e-12: tests/test_association.py
  - mediation paths and bootstrap quantities rel 1e-6: tests/test_analyses.py (REL, test_mediation)
"""
from __future__ import annotations

import itertools
import math

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st
from scipy import integrate, optimize, special
from scipy.stats.contingency import odds_ratio
from statsmodels.stats.contingency_tables import Table2x2
from statsmodels.stats.proportion import confint_proportions_2indep

from b2_stat_util import check, control, fit, load, rjson, rpath, runtime, sha256, table
from statexplore.analysis.framework import AnalysisInputError
from statexplore.core.typed_result import typed_record

pytestmark = pytest.mark.r

T_SRC = "tests/test_alpha3_d12_d14.py REL 1e-9 (estimate) / _check_d_g rel 1e-8 (interval)"
TT_SRC = "tests/test_w1_02_ttests.py REL 1e-9"
AS_SRC = "tests/test_association.py"
MED_SRC = "tests/test_analyses.py REL 1e-6 (test_mediation)"


def _node(request) -> str:
    return request.node.nodeid


# ================================================================================================ C01 one-sample t

def _nct_bounds(t: float, df: float, conf: float) -> tuple[float, float]:
    """Own oracle: invert SciPy's (Boost) noncentral-t CDF with Brent's method; negative t by exact symmetry."""
    if t < 0:
        lo, hi = _nct_bounds(-t, df, conf)
        return -hi, -lo
    w = 10 * math.sqrt(1 + t * t / (2 * df)) + 5
    f = lambda nc, p: st.nct.cdf(t, df, nc) - p  # noqa: E731
    lo = optimize.brentq(f, t - w, t + w, args=(1 - (1 - conf) / 2,), xtol=1e-14, rtol=1e-15)
    hi = optimize.brentq(f, t - w, t + w, args=((1 - conf) / 2,), xtol=1e-14, rtol=1e-15)
    return lo, hi


def _quad_cdf(t: float, df: float, ncp: float) -> float:
    """Second, independent CDF: E[Phi(t sqrt(V/df) - ncp)], V ~ chi-square(df), adaptive quadrature."""
    g = lambda v: st.norm.cdf(t * math.sqrt(v / df) - ncp) * st.chi2.pdf(v, df)  # noqa: E731
    pts = sorted({st.chi2.ppf(1e-15, df), df * (ncp / t) ** 2 if t else df, st.chi2.ppf(1 - 1e-15, df)})
    return sum(integrate.quad(g, a, b, epsabs=1e-17, epsrel=1e-12, limit=500)[0] for a, b in zip(pts, pts[1:]))


def _J(df: float) -> float:
    return math.exp(special.gammaln(df / 2) - math.log(math.sqrt(df / 2)) - special.gammaln((df - 1) / 2))


def _scaled(n: int, mean: float, sd: float, seed: int) -> np.ndarray:
    z = np.random.default_rng(seed).normal(size=n)
    return np.round(mean + sd * (z - z.mean()) / z.std(ddof=1), 10)


C01_CASES = {   # id: (values, mu, alternative, conf) -- t about 1.0, 0.002, -2.7, 32.9
    "n3_boundary_nonzero_null": (np.array([1.5, 2.25, 4.0]), 1.0, "two.sided", 0.95),
    "near_zero_effect": (_scaled(12, 10.001, 2.0, 101), 10.0, "two.sided", 0.95),
    "negative_moderate_less_90": (_scaled(25, 4.2, 1.5, 102), 5.0, "less", 0.90),
    "large_positive_greater_99": (_scaled(30, 3.0, 0.5, 103), 0.0, "greater", 0.99),
}


@pytest.mark.parametrize("case", list(C01_CASES))
def test_c01_one_sample_d_g_interval_vs_independent_oracles(r_session, tmp_path, request, case):
    x, mu, alt, conf = C01_CASES[case]
    ds, path = load(tmp_path, pd.DataFrame({"y": x}), measures={"y": "continuous"})
    opts = {"mu": mu, "alternative": alt, "conf": conf}
    res = fit(r_session, ds, "t_one_sample", opts, dependent="y")
    assert res.status.value in ("ok", "warning"), res.messages
    rec = typed_record(res)
    common = dict(fixture=f"synthetic C01 {case} (n={len(x)})", fixture_sha256=sha256(path), options=str(opts),
                  rt=runtime(res), node=_node(request))
    n, s = len(x), x.std(ddof=1)
    t = (x.mean() - mu) / (s / math.sqrt(n))
    # the mean test itself (one/two-sided) vs SciPy
    ref = st.ttest_1samp(x, mu, alternative={"two.sided": "two-sided"}.get(alt, alt))
    ci = ref.confidence_interval(conf)
    tt = table(res, "One-sample t-test").iloc[0]
    check("C01", "t", tt["t"], ref.statistic, rtol=1e-9, tol_source=TT_SRC, oracle="scipy.stats.ttest_1samp", **common)
    check("C01", "p", tt["p"], ref.pvalue, rtol=1e-9, tol_source=TT_SRC, oracle="scipy.stats.ttest_1samp", **common)
    for side, want in (("ci_low", ci.low), ("ci_high", ci.high)):
        if math.isfinite(want):
            check("C01", f"mean {side} ({alt})", tt[side], want, rtol=1e-9, tol_source=TT_SRC,
                  oracle="scipy ttest_1samp confidence_interval", **common)
        else:
            control("C01", f"mean {side} ({alt}) unbounded", tt[side] is None or not math.isfinite(tt[side]),
                    expected="unbounded side", observed=repr(tt[side]), oracle="one-sided interval", kind="positive",
                    **common)
    # standardized effects: point d / g and the two-sided noncentral-t interval (contract: effect CIs two-sided)
    lo, hi = _nct_bounds(t, n - 1, conf)
    qt_, qlo, qhi = (-t, -hi, -lo) if t < 0 else (t, lo, hi)
    assert _quad_cdf(qt_, n - 1, qlo) == pytest.approx(1 - (1 - conf) / 2, abs=1e-9)   # oracle self-check
    assert _quad_cdf(qt_, n - 1, qhi) == pytest.approx((1 - conf) / 2, abs=1e-9)
    J, hn = _J(n - 1), 1 / n
    eff = table(res, "Effect size").set_index("measure")
    want = {"Cohen's d": ((x.mean() - mu) / s, lo * math.sqrt(hn), hi * math.sqrt(hn)),
            "Hedges' g": (J * (x.mean() - mu) / s, J * lo * math.sqrt(hn), J * hi * math.sqrt(hn))}
    tr = {e["measure"]: e for e in rec["effects"]}
    for m, (est, low, high) in want.items():
        o = "own: SciPy nct CDF + Brent inversion (checked by quadrature CDF); J = Gamma-function exact correction"
        check("C01", f"{m} estimate", eff.loc[m, "estimate"], est, rtol=1e-9, tol_source=T_SRC, oracle=o, **common)
        check("C01", f"{m} ci_low", eff.loc[m, "ci_low"], low, rtol=1e-8, tol_source=T_SRC, oracle=o, **common)
        check("C01", f"{m} ci_high", eff.loc[m, "ci_high"], high, rtol=1e-8, tol_source=T_SRC, oracle=o, **common)
        tm = tr["Cohen's d" if m == "Cohen's d" else "Hedges' g"]
        control("C01", f"{m} typed record = table", tm["estimate"] == eff.loc[m, "estimate"]
                and tm["ci"]["low"] == eff.loc[m, "ci_low"] and tm["ci"]["high"] == eff.loc[m, "ci_high"]
                and tm["ci"]["sides"] == "two.sided", expected="typed estimate/interval identical, two-sided",
                observed=f"{tm['estimate']} [{tm['ci']['low']}, {tm['ci']['high']}] {tm['ci']['sides']}",
                oracle="typed record vs result table", kind="positive", **common)
    control("C01", "sign of d follows mean - mu", math.copysign(1, eff.loc["Cohen's d", "estimate"])
            == math.copysign(1, x.mean() - mu), expected=f"sign {np.sign(x.mean() - mu):+.0f}",
            observed=f"{eff.loc['Cohen' + chr(39) + 's d', 'estimate']:+.6g}", oracle="definition", kind="positive",
            **common)
    if max(abs(lo), abs(hi)) < 37:   # R's pt(ncp =) is accurate below ncp ~ 37.6 (W0-D14): fresh-R oracle, same interval
        code = (f"x <- c({', '.join(repr(float(v)) for v in x)}); mu <- {mu!r}; conf <- {conf!r}\n"
                "n <- length(x); s <- sd(x); t <- (mean(x) - mu) / (s / sqrt(n)); df <- n - 1\n"
                "g <- function(p) uniroot(function(nc) pt(t, df, ncp = nc) - p, c(t - 30, t + 30), tol = 1e-13)$root\n"
                "ci <- c(g(1 - (1 - conf) / 2), g((1 - conf) / 2)) / sqrt(n)\n"
                "d <- effectsize::cohens_d(x, mu = mu, ci = conf); gg <- effectsize::hedges_g(x, mu = mu, ci = conf)\n"
                "out <- list(d = d$Cohens_d, g = gg$Hedges_g, lo = ci[1], hi = ci[2],\n"
                "  ver = paste(R.version.string, 'effectsize', packageVersion('effectsize')))")
        o = rjson(code, tmp_path, "c01.R")
        ro = f"fresh R: effectsize::cohens_d / hedges_g (point); uniroot over stats::pt(ncp) (interval) [{o['ver']}]"
        check("C01", "Cohen's d estimate (R)", eff.loc["Cohen's d", "estimate"], o["d"], rtol=1e-9, tol_source=T_SRC,
              oracle=ro, **common)
        check("C01", "Hedges' g estimate (R)", eff.loc["Hedges' g", "estimate"], o["g"], rtol=1e-9, tol_source=T_SRC,
              oracle=ro, **common)
        check("C01", "Cohen's d ci_low (R)", eff.loc["Cohen's d", "ci_low"], o["lo"], rtol=1e-8, tol_source=T_SRC,
              oracle=ro, **common)
        check("C01", "Cohen's d ci_high (R)", eff.loc["Cohen's d", "ci_high"], o["hi"], rtol=1e-8, tol_source=T_SRC,
              oracle=ro, **common)


def test_c01_invalid_inputs_are_refused(r_session, tmp_path, request):
    ds, path = load(tmp_path, pd.DataFrame({"y": [1.0, 2.5, 3.1, 4.7, 2.2], "t": list("abcde")}),
                    measures={"y": "continuous"})
    common = dict(fixture="synthetic C01 invalid-input frame (n=5)", fixture_sha256=sha256(path), rt="validate (no R)",
                  node=_node(request), oracle="framework.validate refusal")
    for opts, msg in (({"mu": float("inf")}, "finite"), ({"mu": float("nan")}, "finite"),
                      ({"conf": 1.5}, "between"), ({"conf": 0.0}, "between"), ({"alternative": "bogus"}, "invalid")):
        with pytest.raises(AnalysisInputError, match=msg) as e:
            fit(r_session, ds, "t_one_sample", opts, dependent="y")
        control("C01", f"refused {opts}", True, expected=f"AnalysisInputError ~ {msg!r}", observed=str(e.value),
                options=str(opts), **common)
    with pytest.raises(AnalysisInputError, match="must be continuous") as e:
        fit(r_session, ds, "t_one_sample", {}, dependent="t")
    control("C01", "text outcome refused", True, expected="must be continuous", observed=str(e.value), options="{}",
            **common)
    with pytest.raises(AnalysisInputError, match="same value in every row") as e:
        fit(r_session, load(tmp_path, pd.DataFrame({"y": [7.25] * 6}), "k.csv", {"y": "continuous"})[0],
            "t_one_sample", {"mu": 7.25},
            dependent="y")
    control("C01", "constant outcome refused before R", True, expected="same value in every row", observed=str(e.value),
            options="{'mu': 7.25}", **common)
    ds2, p2 = load(tmp_path, pd.DataFrame({"y": [1.5, 2.75, np.nan]}), "n2.csv", {"y": "continuous"})
    res = fit(r_session, ds2, "t_one_sample", {}, dependent="y")
    rec = typed_record(res)
    control("C01", "n=2 refused (invalid, no p / effects)", rec["status"] == "invalid" and not rec["hypotheses"]
            and not rec["effects"] and "Fewer than 3" in rec["unavailable_reason"],
            expected="status invalid, 'Fewer than 3', no hypotheses / effects",
            observed=f"{rec['status']}: {rec['unavailable_reason']}", options="{}",
            **dict(common, fixture="synthetic n=2", fixture_sha256=sha256(p2), rt=runtime(res)))


# ======================================================================================== C24 / G08 / A-02 Fisher

def _tables_with_margins(rows: list[int], cols: list[int]):
    """Every r x c table of non-negative integers with these margins (exact enumeration)."""
    r, c = len(rows), len(cols)

    def rec(i, colrem):
        if i == r - 1:
            yield [list(colrem)]
            return
        def fill(j, left, cur):
            if j == c - 1:
                if left <= colrem[j]:
                    yield cur + [left]
                return
            for v in range(min(left, colrem[j]) + 1):
                yield from fill(j + 1, left - v, cur + [v])
        for row in fill(0, rows[i], []):
            for rest in rec(i + 1, [a - b for a, b in zip(colrem, row)]):
                yield [row] + rest
    if sum(rows) != sum(cols):
        raise ValueError
    yield from rec(0, list(cols))


def fisher_exact_rxc(obs: np.ndarray) -> tuple[float, int]:
    """Two-sided Fisher p by full enumeration: sum of P(T) over tables with P(T) <= P(obs) (1 + 1e-7), R's relErr."""
    rows, cols, n = obs.sum(1).tolist(), obs.sum(0).tolist(), int(obs.sum())
    const = sum(special.gammaln(np.array(rows) + 1)) + sum(special.gammaln(np.array(cols) + 1)) - special.gammaln(n + 1)
    logp = lambda t: const - sum(special.gammaln(np.array(t).ravel() + 1))  # noqa: E731
    lp_obs = logp(obs)
    p, k = 0.0, 0
    for t in _tables_with_margins(rows, cols):
        k += 1
        lp = logp(t)
        if lp <= lp_obs + math.log1p(1e-7):
            p += math.exp(lp)
    return min(p, 1.0), k


def _rxc(rowcounts: list[list[int]]) -> pd.DataFrame:
    out = []
    for i, r in enumerate(rowcounts):
        for j, k in enumerate(r):
            out += [(f"r{i + 1}", f"c{j + 1}")] * k
    return pd.DataFrame(out, columns=["r", "c"])


FISHER_TABLES = {
    "2x3": [[3, 1, 4], [0, 5, 2]],
    "3x3": [[2, 0, 3], [1, 4, 0], [3, 1, 2]],
    "3x4_sparse_zero_cells": [[0, 2, 1, 3], [4, 0, 0, 1], [1, 2, 3, 0]],
}


@pytest.mark.parametrize("name", list(FISHER_TABLES))
def test_c24_fisher_rxc_exact_p_vs_enumeration_and_fresh_r(r_session, tmp_path, request, name):
    obs = np.array(FISHER_TABLES[name])
    ds, path = load(tmp_path, _rxc(FISHER_TABLES[name]), measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {"test": "fisher"}, row="r", col="c")
    common = dict(fixture=f"synthetic r x c {name} {obs.tolist()}", fixture_sha256=sha256(path),
                  options="{'test': 'fisher'}", rt=runtime(res), node=_node(request))
    tab = table(res, "Contingency table (observed counts)")
    control("C24", "observed table", tab.drop(index="Total", columns="Total").to_numpy().tolist() == obs.tolist(),
            expected=str(obs.tolist()), observed=str(tab.drop(index="Total", columns="Total").to_numpy().tolist()),
            oracle="input counts", kind="positive", **common)
    tests = table(res, "Test of independence")
    fisher = tests[tests["test"].str.startswith("Fisher")].iloc[0]
    p_enum, ntab = fisher_exact_rxc(obs)
    check("C24", "Fisher exact r x c p", fisher["p"], p_enum, rtol=1e-10, tol_source=AS_SRC + " Fisher p rel 1e-10",
          oracle=f"own exact enumeration of all {ntab} tables with the observed margins (hypergeometric probability, "
                 "relErr 1 + 1e-7)", **common)
    o = rjson(f"m <- matrix(c({', '.join(map(str, obs.ravel(order='F')))}), nrow = {obs.shape[0]})\n"
              "out <- list(p = fisher.test(m, workspace = 2e7)$p.value, ver = R.version.string)", tmp_path, "f.R")
    check("C24", "Fisher exact r x c p (R)", fisher["p"], o["p"], rtol=1e-10, tol_source=AS_SRC + " Fisher p rel 1e-10",
          oracle=f"fresh R stats::fisher.test [{o['ver']}]", **common)
    control("C24", "exact label (not simulated)", fisher["test"] == "Fisher's exact test", expected="Fisher's exact test",
            observed=fisher["test"], oracle="builder label contract (C24: MC labelled approximate)", kind="positive",
            **common)
    rec = typed_record(res)
    h = next(x for x in rec["hypotheses"] if x["key"] == "fisher")
    control("C24", "typed record: exact method, same p", h["method"] == "exact" and h["p_raw"] == fisher["p"]
            and rec["capability_id"] == "C24" and rec["feature_status"] == "retained_legacy",
            expected="C24 retained_legacy, method exact, p identical", observed=f"{rec['capability_id']} "
            f"{rec['feature_status']} {h['method']} {h['p_raw']}", oracle="typed record vs result table",
            kind="positive", **common)


def test_c24_zero_margin_category_is_omitted_not_inferred(r_session, tmp_path, request):
    """G08 / C24 'no zero-margin inference': a category with no complete rows is omitted (stated), never a zero row."""
    d = _rxc([[2, 3, 1], [4, 0, 2]])
    d = pd.concat([d, pd.DataFrame({"r": ["r3", "r3"], "c": [np.nan, np.nan]})], ignore_index=True)
    ds, path = load(tmp_path, d, measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {"test": "fisher"}, row="r", col="c")
    common = dict(fixture="synthetic 2x3 + category r3 present only with missing column", fixture_sha256=sha256(path),
                  options="{'test': 'fisher'}", rt=runtime(res), node=_node(request))
    tab = table(res, "Contingency table (observed counts)")
    control("G08", "zero-margin row omitted", list(tab.index) == ["r1", "r2", "Total"] and "omitted" in next(
            t for t in res.tables if t.name == "Contingency table (observed counts)").notes,
            expected="rows r1, r2, Total; note 'omitted'", observed=str(list(tab.index)), oracle="definition",
            kind="adverse", **common)
    p = table(res, "Test of independence").iloc[0]["p"]
    check("G08", "Fisher p on the observed categories", p, fisher_exact_rxc(np.array([[2, 3, 1], [4, 0, 2]]))[0],
          rtol=1e-10, tol_source=AS_SRC + " Fisher p rel 1e-10", oracle="own exact enumeration (2x3)", **common)


def _mc_case(r_session, tmp_path, seed):
    obs = np.array(FISHER_TABLES["3x4_sparse_zero_cells"])
    ds, path = load(tmp_path, _rxc(obs.tolist()), f"mc{seed}.csv", measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {"test": "fisher_mc", "seed": seed}, row="r", col="c")
    return obs, path, res


def test_c24_fisher_mc_b100000_seed_replay_and_fresh_r(r_session, tmp_path, request):
    obs, path, res = _mc_case(r_session, tmp_path, 20261209)
    common = dict(fixture="synthetic 3x4 sparse " + str(obs.tolist()), fixture_sha256=sha256(path),
                  options="{'test': 'fisher_mc', 'seed': 20261209}", rt=runtime(res), node=_node(request),
                  seed="20261209; B = 100000")
    fr = table(res, "Test of independence").iloc[0]
    control("C24", "Monte Carlo label with B and seed", fr["test"] ==
            "Fisher's exact test (Monte Carlo p, 100,000 tables, seed 20261209)",
            expected="Fisher's exact test (Monte Carlo p, 100,000 tables, seed 20261209)", observed=fr["test"],
            oracle="builder contract", kind="positive", **common)
    o = rjson(f"m <- matrix(c({', '.join(map(str, obs.ravel(order='F')))}), nrow = {obs.shape[0]})\n"
              "set.seed(20261209); mc <- fisher.test(m, workspace = 2e7, simulate.p.value = TRUE, B = 1e5)\n"
              "out <- list(p = mc$p.value, method = mc$method, rng = paste(RNGkind(), collapse = '/'),\n"
              "  ver = R.version.string)", tmp_path, "mc.R")
    check("C24", "fisher_mc p = fresh R, same seed / B / table", fr["p"], o["p"], rtol=0.0, atol=0.0,
          tol_source="exact: same R version, same RNG kind and seed, same algorithm (no approved MC tolerance needed)",
          oracle=f"fresh R set.seed(20261209); fisher.test(simulate.p.value = TRUE, B = 1e5) [{o['ver']}; RNG "
                 f"{o['rng']}; {o['method']}]", **common)
    again = table(_mc_case(r_session, tmp_path, 20261209)[2], "Test of independence").iloc[0]["p"]
    check("C24", "fisher_mc reproducible (same seed, second run)", again, fr["p"], rtol=0.0, atol=0.0,
          tol_source="exact (seeded replay)", oracle="the app's own first run", kind="replay", **common)
    other = table(_mc_case(r_session, tmp_path, 7)[2], "Test of independence").iloc[0]["p"]
    control("C24", "different seed gives a different simulation", other != fr["p"], expected="p(seed 7) != p(seed "
            "20261209)", observed=f"{other} vs {fr['p']}", oracle="RNG stream", kind="adverse", **common)
    p_exact, _ = fisher_exact_rxc(obs)
    se = math.sqrt(p_exact * (1 - p_exact) / 1e5)
    check("C24", "fisher_mc estimates the exact p (simulation, not exact inference)", fr["p"], p_exact, atol=4 * se,
          tol_source="statistical consistency bound 4 x binomial Monte Carlo SE sqrt(p(1-p)/B) (NOT a numerical "
                     "tolerance; positive control that the simulation targets the exact p)",
          oracle="own exact enumeration", kind="consistency", **common)
    rec = typed_record(res)
    h = next(x for x in rec["hypotheses"] if x["key"] == "fisher")
    control("C24", "typed record: monte_carlo, B, seed", h["method"] == "monte_carlo" and h["replicates"] == 100000
            and h["seed"] == 20261209 and h["p_raw"] == fr["p"] and rec["config_id"] == "C24:assoc_table:cfg1:test=fisher_mc",
            expected="method monte_carlo, replicates 100000, seed 20261209", observed=f"{h['method']} {h['replicates']} "
            f"{h['seed']} {rec['config_id']}", oracle="typed record vs request", kind="positive", **common)


def test_b2_stat_d01_fisher_mc_2x2_is_exact_and_labelled_exact(r_session, tmp_path, request):
    """B2-STAT-D01: R never simulates a 2 x 2 table; beta.1 labelled its exact p 'Monte Carlo p, 100,000 tables'."""
    obs = np.array([[2, 1], [0, 3]])
    ds, path = load(tmp_path, _rxc(obs.tolist()), measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {"test": "fisher_mc", "seed": 7}, row="r", col="c")
    common = dict(fixture="synthetic 2x2 [[2,1],[0,3]]", fixture_sha256=sha256(path),
                  options="{'test': 'fisher_mc', 'seed': 7}", rt=runtime(res), node=_node(request), kind="adverse")
    fr = table(res, "Test of independence").iloc[0]
    check("C24", "fisher_mc on 2x2: p is the exact p", fr["p"], st.fisher_exact(obs).pvalue, rtol=1e-10,
          tol_source=AS_SRC + " Fisher p rel 1e-10", oracle="scipy.stats.fisher_exact", **common)
    control("B2-STAT-D01", "2x2 fisher_mc labelled exact, not Monte Carlo", "Monte Carlo p" not in fr["test"]
            and fr["test"].startswith("Fisher's exact test (exact p"), expected="exact label",
            observed=fr["test"], oracle="R stats::fisher.test semantics (simulate.p.value only for > 2 x 2)", **common)


def test_c24_exact_failure_refused_with_pointer_never_auto_switched(r_session, tmp_path, request):
    rng = np.random.default_rng(1)
    d = pd.DataFrame({"r": rng.choice(list("abcdefg"), 400), "c": rng.choice(list("uvwxyz"), 400)})
    ds, path = load(tmp_path, d)
    res = fit(r_session, ds, "assoc_table", {"test": "fisher"}, row="r", col="c")
    control("C24", "exact Fisher beyond workspace: refused, no MC substitution", res.status.value == "failed"
            and "Choose the Monte Carlo version" in res.messages[0] and not res.tables,
            expected="failed, 'Choose the Monte Carlo version', no tables", observed=f"{res.status.value}: "
            f"{res.messages[0][:120]}", oracle="C24 contract 'no auto switch to MC'", fixture="synthetic 7x6 n=400 "
            "(seed 1)", fixture_sha256=sha256(path), options="{'test': 'fisher'}", rt=runtime(res),
            node=_node(request), kind="adverse")
    for opts, msg in (({"test": "fisher_mc", "seed": 0}, "between"), ({"test": "fisher_mc", "seed": 2.5}, "whole")):
        with pytest.raises(AnalysisInputError, match=msg) as e:
            fit(r_session, ds, "assoc_table", opts, row="r", col="c")
        control("C24", f"invalid seed refused {opts}", True, expected=msg, observed=str(e.value),
                oracle="framework.validate", fixture="synthetic 7x6", fixture_sha256=sha256(path), options=str(opts),
                rt="validate (no R)", node=_node(request))


# ======================================================================= A-02 / C23 / C27 typed records + references

C23_TABLES = {"2x2": [[30, 70], [15, 85]], "3x4": [[12, 5, 9, 4], [7, 11, 6, 10], [3, 8, 14, 6]],
              "2x2_zero_cell": [[0, 20], [6, 14]]}


@pytest.mark.parametrize("test", ["chisq", "chisq_yates", "fisher"])
@pytest.mark.parametrize("name", list(C23_TABLES))
def test_c23_chisq_yates_rxc_cramers_v_typed_vs_scipy(r_session, tmp_path, request, name, test):
    obs = np.array(C23_TABLES[name])
    ds, path = load(tmp_path, _rxc(obs.tolist()), measures={"r": "nominal", "c": "nominal"})
    res = fit(r_session, ds, "assoc_table", {"test": test}, row="r", col="c")
    rec = typed_record(res)
    is2 = obs.shape == (2, 2)
    req = "C24" if test == "fisher" else "C23"
    common = dict(fixture=f"synthetic {name} {obs.tolist()}", fixture_sha256=sha256(path), options=f"{{'test': '{test}'}}",
                  rt=runtime(res), node=_node(request))
    yates = test == "chisq_yates" and is2
    chi2, p, dof, _ = st.chi2_contingency(obs, correction=yates)
    h = next(x for x in rec["hypotheses"] if x["key"] == "chisq")
    tests = table(res, "Test of independence")
    row = tests[~tests["test"].str.startswith("Fisher")].iloc[0]
    o = "scipy.stats.chi2_contingency(correction=" + str(yates) + ")"
    check(req, "chi-square statistic", row["statistic"], chi2, rtol=1e-10, tol_source=AS_SRC + " rel 1e-10", oracle=o,
          **common)
    check(req, "chi-square p", row["p"], p, rtol=1e-8, tol_source=AS_SRC + " rel 1e-8", oracle=o, **common)
    check(req, "chi-square df", row["df"], float(dof), tol_source="exact", oracle=o, **common)
    control(req, "Yates only when chosen and 2x2", ("Yates" in row["test"]) == yates and h["method"] ==
            ("yates" if yates else "pearson"), expected="yates" if yates else "pearson", observed=f"{row['test']} / "
            f"typed {h['method']}", oracle="C23 contract (explicit Yates only 2x2)", kind="positive", **common)
    v = table(res, "Association measures").set_index("measure")
    from scipy.stats.contingency import association
    check(req, "Cramer's V", v.loc["Cramer's V", "estimate"], association(obs, method="cramer"), rtol=1e-10,
          tol_source=AS_SRC + " V rel 1e-10 (test_G_rxc_table_cramers_v)",
          oracle="scipy.stats.contingency.association(cramer) (uncorrected chi-square)", **common)
    if is2:
        a, b, c, d = obs.ravel()
        phi = (a * d - b * c) / math.sqrt((a + b) * (c + d) * (a + c) * (b + d))
        check(req, "phi (signed, table orientation)", v.loc["Phi coefficient", "estimate"], phi, rtol=1e-12,
              tol_source=AS_SRC + " phi rel 1e-12", oracle="own closed form (ad - bc) / sqrt(margins)", **common)
    typed = {e["effect_id"]: e["estimate"] for e in rec["effects"]}
    control(req, "typed effects = table values", typed.get("assoc.cramer_v") == v.loc["Cramer's V", "estimate"]
            and (typed.get("assoc.phi") == v.loc["Phi coefficient", "estimate"] if is2 else "assoc.phi" not in typed)
            and h["p_raw"] == row["p"] and h["statistic"]["value"] == row["statistic"],
            expected="identical", observed=str(typed), oracle="typed record vs result table", kind="positive", **common)
    control(req, "typed configuration", rec["capability_id"] == req and rec["feature_status"] == "retained_legacy"
            and rec["config_id"] == f"{req}:assoc_table:cfg1:test={test}", expected=f"{req} retained_legacy",
            observed=f"{rec['config_id']} {rec['feature_status']}", oracle="registry (Rev4 A2, section 2.2)",
            kind="positive", **common)


def _two(a, b, c, d):
    rows = [("e", "x")] * a + [("r", "x")] * b + [("e", "y")] * c + [("r", "y")] * d
    return pd.DataFrame(rows, columns=["y", "g"])


C27_CASES = {   # id: (a, b, c, d, exposed, comparison, event, reference, test, zero_cells)
    "base_fisher": (30, 70, 15, 85, "x", "y", "e", "r", "fisher", "none"),
    "reversed_groups": (30, 70, 15, 85, "y", "x", "e", "r", "chisq", "none"),
    "reversed_event": (30, 70, 15, 85, "x", "y", "r", "e", "chisq_yates", "none"),
    "zero_cell_none": (0, 20, 6, 14, "x", "y", "e", "r", "fisher", "none"),
    "zero_cell_haldane": (0, 20, 6, 14, "x", "y", "e", "r", "fisher", "haldane"),
}


@pytest.mark.parametrize("case", list(C27_CASES))
def test_c27_rd_or_rr_orientation_zero_cells_typed_vs_references(r_session, tmp_path, request, case):
    a0, b0, c0, d0, ex, cmp_, ev, rf, test, zc = C27_CASES[case]
    ds, path = load(tmp_path, _two(a0, b0, c0, d0), measures={"y": "nominal", "g": "nominal"})
    opts = {"event": ev, "outcome_ref": rf, "exposed": ex, "comparison": cmp_, "test": test, "zero_cells": zc}
    res = fit(r_session, ds, "assoc_2x2", opts, outcome="y", group="g")
    rec = typed_record(res)
    common = dict(fixture=f"synthetic 2x2 (x: e={a0}, r={b0}; y: e={c0}, r={d0})", fixture_sha256=sha256(path),
                  options=str(opts), rt=runtime(res), node=_node(request))
    full = {("x", "e"): a0, ("x", "r"): b0, ("y", "e"): c0, ("y", "r"): d0}
    a, b, c, d = full[(ex, ev)], full[(ex, rf)], full[(cmp_, ev)], full[(cmp_, rf)]   # oriented cells
    shown = next(t for t in res.tables if t.name == "2x2 table")
    control("C27", "orientation of the shown table", [r[:2] for r in shown.rows[:2]] == [[a, b], [c, d]]
            and shown.row_names[:2] == [f"Exposed: {ex}", f"Comparison: {cmp_}"],
            expected=f"[[{a},{b}],[{c},{d}]] exposed {ex}", observed=str([r[:2] for r in shown.rows[:2]]),
            oracle="user's explicit event / exposure choice", kind="positive", **common)
    m = table(res, "Effect measures (unadjusted)").set_index("measure")
    te = {e["effect_id"]: e for e in rec["effects"]}
    zero = 0 in (a, b, c, d)
    adj = 0.5 if zero and zc == "haldane" else 0.0
    if not zero or adj:
        t = Table2x2(np.array([[a, b], [c, d]], dtype=float) + adj)
        for meas, eid, est, ci in (("Odds ratio (sample)", "ratio.odds_ratio.woolf", t.oddsratio,
                                    t.oddsratio_confint(0.05)),
                                   ("Risk ratio", "ratio.risk_ratio", t.riskratio, t.riskratio_confint(0.05))):
            o = "statsmodels Table2x2" + (" on cells + 0.5 (Haldane-Anscombe)" if adj else "")
            check("C27", f"{meas}", m.loc[meas, "estimate"], est, rtol=1e-12, tol_source=AS_SRC + " rel 1e-12",
                  oracle=o, **common)
            check("C27", f"{meas} ci_low", m.loc[meas, "ci_low"], ci[0], rtol=1e-10, tol_source=AS_SRC + " rel 1e-10",
                  oracle=o, **common)
            check("C27", f"{meas} ci_high", m.loc[meas, "ci_high"], ci[1], rtol=1e-10, tol_source=AS_SRC + " rel 1e-10",
                  oracle=o, **common)
            control("C27", f"typed {meas} = table", te[eid]["estimate"] == m.loc[meas, "estimate"]
                    and te[eid]["ci"]["low"] == m.loc[meas, "ci_low"], expected="identical",
                    observed=f"{te[eid]['estimate']}", oracle="typed record vs table", kind="positive", **common)
    else:
        for meas, eid in (("Odds ratio (sample)", "ratio.odds_ratio.woolf"),):
            control("C27", f"zero cell, no correction: {meas} typed nonestimable, never 0 as an estimate",
                    te[eid]["status"] == "nonestimable" and te[eid]["estimate"] is None
                    and pd.isna(m.loc[meas, "ci_low"]) and "zero" in m.loc[meas, "note"],
                    expected="nonestimable; table interval undefined with note", observed=f"{te[eid]['status']}; table "
                    f"{m.loc[meas, 'estimate']} [{m.loc[meas, 'ci_low']}, {m.loc[meas, 'ci_high']}]",
                    oracle="C27 contract (correction explicit, never silent)", kind="adverse", **common)
    rd = a / (a + b) - c / (c + d)
    rd_ci = confint_proportions_2indep(a, a + b, c, c + d, method="newcomb", compare="diff")
    o = "statsmodels confint_proportions_2indep(newcomb) on the observed (uncorrected) cells"
    check("C27", "risk difference (exposed - comparison)", m.loc["Risk difference", "estimate"], rd, rtol=1e-12,
          atol=1e-15, tol_source=AS_SRC + " rel 1e-12", oracle="own p1 - p0", **common)
    check("C27", "RD ci_low", m.loc["Risk difference", "ci_low"], rd_ci[0], rtol=1e-8, tol_source=AS_SRC + " rel 1e-8",
          oracle=o, **common)
    check("C27", "RD ci_high", m.loc["Risk difference", "ci_high"], rd_ci[1], rtol=1e-8, tol_source=AS_SRC + " rel 1e-8",
          oracle=o, **common)
    control("C27", "typed RD = table and oriented", te["diff.risk_difference"]["estimate"] ==
            m.loc["Risk difference", "estimate"] and rec["contrast"]["exposed"] == ex and rec["contrast"]["event"] == ev
            and rec["contrast"]["zero_cell_correction"] == zc, expected=f"exposed {ex}, event {ev}, correction {zc}",
            observed=str({k: rec['contrast'][k] for k in ('exposed', 'event', 'zero_cell_correction')}),
            oracle="typed record vs request", kind="positive", **common)
    phi = (a * d - b * c) / math.sqrt((a + b) * (c + d) * (a + c) * (b + d))
    check("C27", "phi (signed)", m.loc["Phi coefficient", "estimate"], phi, rtol=1e-12, tol_source=AS_SRC + " rel 1e-12",
          oracle="own closed form", **common)
    cond = odds_ratio(np.array([[a, b], [c, d]]), kind="conditional")
    if not zero:
        ci = cond.confidence_interval(0.95)
        o = "scipy.stats.contingency.odds_ratio(kind='conditional')"
        check("C27", "conditional OR", m.loc["Odds ratio (conditional MLE)", "estimate"], cond.statistic, rtol=1e-4,
              tol_source=AS_SRC + " rel 1e-4 (root finder)", oracle=o, **common)
        check("C27", "conditional OR ci_low", m.loc["Odds ratio (conditional MLE)", "ci_low"], ci.low, rtol=2e-4,
              tol_source=AS_SRC + " rel 2e-4", oracle=o, **common)
        check("C27", "conditional OR ci_high", m.loc["Odds ratio (conditional MLE)", "ci_high"], ci.high, rtol=2e-4,
              tol_source=AS_SRC + " rel 2e-4", oracle=o, **common)
    else:
        control("C27", "zero cell: conditional OR on the boundary, typed nonestimable; exact interval kept in table",
                te["ratio.odds_ratio.conditional"]["status"] == "nonestimable"
                and m.loc["Odds ratio (conditional MLE)", "ci_low"] == 0,
                expected="nonestimable typed; table CI low 0", observed=f"{te['ratio.odds_ratio.conditional']['status']}"
                f"; table {m.loc['Odds ratio (conditional MLE)', 'estimate']}", oracle="scipy conditional OR = 0",
                kind="adverse", **common)
    trow = table(res, "Test").iloc[0]
    if test == "fisher":
        check("C27", "Fisher p", trow["p"], st.fisher_exact([[a, b], [c, d]]).pvalue, rtol=1e-10,
              tol_source=AS_SRC + " rel 1e-10", oracle="scipy.stats.fisher_exact", **common)
    else:
        chi2, p, _, _ = st.chi2_contingency([[a, b], [c, d]], correction=test == "chisq_yates")
        check("C27", f"{test} statistic", trow["statistic"], chi2, rtol=1e-10, tol_source=AS_SRC + " rel 1e-10",
              oracle="scipy chi2_contingency", **common)
        check("C27", f"{test} p", trow["p"], p, rtol=1e-8, tol_source=AS_SRC + " rel 1e-8",
              oracle="scipy chi2_contingency", **common)
    control("C27", "typed configuration", rec["capability_id"] == "C27" and rec["feature_status"] == "retained_legacy"
            and rec["config_id"] == f"C27:assoc_2x2:cfg1:zero_cells={zc}" and rec["hypotheses"][0]["p_raw"] == trow["p"],
            expected=f"C27 retained_legacy zero_cells={zc}", observed=f"{rec['config_id']} {rec['feature_status']}",
            oracle="registry (Rev4 A2, section 2.2)", kind="positive", **common)


# ================================================================================================= C47 mediation

def _ols(X, y):
    return np.linalg.lstsq(X, y, rcond=None)[0]


def _med_frame(n, seed, binary_x=False):
    rng = np.random.default_rng(seed)
    x = (rng.random(n) < 0.17).astype(float) if binary_x else rng.normal(size=n)
    z = rng.normal(size=n)
    m = 0.6 * x + 0.3 * z + rng.normal(size=n)
    y = 0.5 * m + 0.2 * x - 0.2 * z + rng.normal(size=n)
    return pd.DataFrame({"x": x, "m": m, "y": y, "z": z})


def _boot_reference(d: pd.DataFrame, cov: bool, B: int, seed: int, conf: float, tmp_path) -> dict:
    """Matched draws: the resampling indices come from a FRESH R with the app's protocol (set.seed; B x
    sample.int(n, replace = TRUE)); a*b per draw, the percentile interval (type 7) and the SD by own numpy OLS."""
    n = len(d)
    o = rjson(f"set.seed({seed}); idx <- replicate({B}, sample.int({n}, replace = TRUE))\n"
              "write.csv(idx, 'idx.csv', row.names = FALSE)\nout <- list(ver = R.version.string)", tmp_path, "idx.R")
    idx = pd.read_csv(tmp_path / "idx.csv").to_numpy() - 1      # n x B, 0-based
    X, M, Y = d.x.to_numpy(), d.m.to_numpy(), d.y.to_numpy()
    Z = d.z.to_numpy() if cov else None
    ab = []
    for b in range(idx.shape[1]):
        i = idx[:, b]
        Xa = np.c_[np.ones(n), X[i]] if Z is None else np.c_[np.ones(n), X[i], Z[i]]
        Xb = np.c_[np.ones(n), X[i], M[i]] if Z is None else np.c_[np.ones(n), X[i], M[i], Z[i]]
        if np.linalg.matrix_rank(Xa) < Xa.shape[1]:     # X (or a covariate) constant: lm gives NA -> failed draw
            ab.append(np.nan)
            continue
        ab.append(_ols(Xa, M[i])[1] * _ols(Xb, Y[i])[2])
    ab = np.array(ab)
    ok = ab[np.isfinite(ab)]
    q = np.quantile(ok, [(1 - conf) / 2, 1 - (1 - conf) / 2])     # numpy 'linear' = R quantile type 7
    return {"lo": q[0], "hi": q[1], "sd": ok.std(ddof=1), "valid": len(ok), "failed": int(np.isnan(ab).sum()),
            "ver": o["ver"]}


@pytest.mark.parametrize("cov", [False, True])
def test_c47_mediation_paths_and_bootstrap_percentile_ci_matched_draws(r_session, tmp_path, request, cov):
    d = _med_frame(60, 47)
    d.loc[[3, 11], "m"] = np.nan                     # missing mediator: complete cases only (n_used, n_excluded)
    ds, path = load(tmp_path, d, measures={c: "continuous" for c in d})
    B, seed, conf = 400, 4711, 0.95
    vars_ = dict(x="x", mediator="m", dependent="y", **({"covariates": ["z"]} if cov else {}))
    res = fit(r_session, ds, "mediation", {"boot": B, "seed": seed, "conf": conf}, **vars_)
    cc = d.dropna().reset_index(drop=True)
    common = dict(fixture=f"synthetic mediation n=60 (2 missing m){' + covariate z' if cov else ''}",
                  fixture_sha256=sha256(path), options=f"boot={B}, seed={seed}, conf={conf}", rt=runtime(res),
                  node=_node(request), seed=f"{seed}; B = {B}")
    control("C47", "sample identity (complete cases)", res.n_used == 58 and res.values.get("n_excluded") == 2,
            expected="n_used 58, n_excluded 2", observed=f"{res.n_used}, {res.values.get('n_excluded')}",
            oracle="complete-case count", kind="positive", **common)
    paths = table(res, "Mediation paths").set_index("path")
    one = np.ones(len(cc))
    ZZ = [cc.z.to_numpy()] if cov else []
    a = _ols(np.c_[one, cc.x, *ZZ], cc.m)[1]
    bb = _ols(np.c_[one, cc.x, cc.m, *ZZ], cc.y)
    c = _ols(np.c_[one, cc.x, *ZZ], cc.y)[1]
    for lab, want in (("a: X -> M", a), ("b: M -> Y (given X)", bb[2]), ("c': direct effect X -> Y", bb[1]),
                      ("c: total effect X -> Y", c), ("a*b: indirect effect", a * bb[2])):
        check("C47", lab, paths.loc[lab, "estimate"], want, rtol=1e-6, tol_source=MED_SRC,
              oracle="own numpy least squares on the complete cases", **common)
    ref = _boot_reference(cc, cov, B, seed, conf, tmp_path)
    o = f"matched draws: fresh-R indices ({ref['ver']}), own numpy OLS per draw, numpy linear (type 7) quantile"
    ind = paths.loc["a*b: indirect effect"]
    check("C47", "percentile CI low", ind["ci_low"], ref["lo"], rtol=1e-6, tol_source=MED_SRC, oracle=o, **common)
    check("C47", "percentile CI high", ind["ci_high"], ref["hi"], rtol=1e-6, tol_source=MED_SRC, oracle=o, **common)
    check("C47", "bootstrap SD", ind["se"], ref["sd"], rtol=1e-6, tol_source=MED_SRC, oracle=o, **common)
    s = table(res, "Summary").iloc[0]
    check("C47", "valid draws (denominator)", s["boot_valid"], float(ref["valid"]), tol_source="exact count", oracle=o,
          **common)
    check("C47", "failed draws", s["boot_failed"], float(ref["failed"]), tol_source="exact count", oracle=o, **common)
    again = table(fit(r_session, ds, "mediation", {"boot": B, "seed": seed, "conf": conf}, **vars_),
                  "Mediation paths").set_index("path").loc["a*b: indirect effect"]
    check("C47", "seeded replay CI low", again["ci_low"], ind["ci_low"], tol_source="exact (seeded replay)",
          oracle="the app's first run", kind="replay", **common)


def test_b2_stat_d02_mediation_failed_draws_are_counted_and_disclosed(r_session, tmp_path, request):
    """B2-STAT-D02: beta.1 dropped resamples whose a*b was NA (X constant in the resample) silently: SE NA, percentile CI
    from fewer draws, note '200 resamples', status OK."""
    d = _med_frame(14, 5, binary_x=True)
    ds, path = load(tmp_path, d[["x", "m", "y"]], measures={"x": "continuous", "m": "continuous", "y": "continuous"})
    B, seed = 300, 5
    res = fit(r_session, ds, "mediation", {"boot": B, "seed": seed}, x="x", mediator="m", dependent="y")
    common = dict(fixture="synthetic n=14, binary-coded X (17% ones)", fixture_sha256=sha256(path),
                  options=f"boot={B}, seed={seed}", rt=runtime(res), node=_node(request), seed=f"{seed}; B = {B}",
                  kind="adverse")
    ref = _boot_reference(d, False, B, seed, 0.95, tmp_path)
    assert ref["failed"] > 0, "fixture must produce failed draws"
    s = table(res, "Summary").iloc[0]
    o = "matched draws (fresh-R indices, own rank check: X constant -> lm NA)"
    check("B2-STAT-D02", "failed draws counted", s.get("boot_failed"), float(ref["failed"]), tol_source="exact count",
          oracle=o, **common)
    check("B2-STAT-D02", "valid draws = denominator", s.get("boot_valid"), float(ref["valid"]),
          tol_source="exact count", oracle=o, **common)
    ind = table(res, "Mediation paths").set_index("path").loc["a*b: indirect effect"]
    check("B2-STAT-D02", "bootstrap SD over valid draws", ind["se"], ref["sd"], rtol=1e-6, tol_source=MED_SRC, oracle=o,
          **common)
    check("B2-STAT-D02", "percentile CI low over valid draws", ind["ci_low"], ref["lo"], rtol=1e-6, tol_source=MED_SRC,
          oracle=o, **common)
    note = next(t for t in res.tables if t.name == "Mediation paths").notes
    control("B2-STAT-D02", "disclosed (status, check, note)", res.status.value == "warning"
            and any(f"{ref['failed']} of {B} bootstrap resamples failed" in m for m in res.messages)
            and f"{ref['valid']} valid of {B} resamples" in note, expected=f"warning; '{ref['failed']} of {B} ... "
            f"failed'; note '{ref['valid']} valid of {B}'", observed=f"{res.status.value}; {res.messages}; {note[:90]}",
            oracle="directive C47: failed draws with denominators", **common)


def test_c47_invalid_roles_refused(r_session, tmp_path, request):
    d = _med_frame(30, 9).assign(g=list("ab") * 15)
    ds, path = load(tmp_path, d, measures={c: "continuous" for c in "xmyz"})
    common = dict(fixture="synthetic n=30", fixture_sha256=sha256(path), rt="validate (no R)", node=_node(request),
                  oracle="framework.validate refusal")
    for opts, vars_, msg in (({"boot": 200}, dict(x="m", mediator="m", dependent="y"), "used in both"),
                             ({"boot": 200}, dict(x="g", mediator="m", dependent="y"), "must be continuous"),
                             ({"boot": 100}, dict(x="x", mediator="m", dependent="y"), "between 200 and 20000"),
                             ({"boot": 200, "seed": 0}, dict(x="x", mediator="m", dependent="y"), "between 1")):
        with pytest.raises(AnalysisInputError, match=msg) as e:
            fit(r_session, ds, "mediation", opts, **vars_)
        control("C47", f"refused {vars_} {opts}", True, expected=msg, observed=str(e.value), options=str(opts), **common)


def test_c27_c24_2x2_vs_archived_pf022(r_session, tmp_path, request):
    """Archived PF022 2x2 table [[18, 42], [9, 51]] (Permanent Fixtures v0.16.0, PF019_031/expected.csv): Katz RR and
    interval, Fisher exact p, conditional MLE odds ratio and its exact interval (independent noncentral-hypergeometric
    inversion). Per-key archived tolerance atol 2e-9 / rtol 2e-6, except the conditional OR / CI which the app takes
    from stats::fisher.test (uniroot): rel 1e-4 / 2e-4 (tests/test_association.py root-finder tolerance)."""
    from w103_util import pf_keys

    keys = pf_keys("PF019_031/expected.csv", "PF022")
    ds, path = load(tmp_path, _two(18, 42, 9, 51), measures={"y": "nominal", "g": "nominal"})
    opts = {"event": "e", "outcome_ref": "r", "exposed": "x", "comparison": "y", "test": "fisher"}
    res = fit(r_session, ds, "assoc_2x2", opts, outcome="y", group="g")
    m = table(res, "Effect measures (unadjusted)").set_index("measure")
    common = dict(fixture="PF022 2x2 [[18, 42], [9, 51]] (synthetic rows)", fixture_sha256=sha256(path),
                  options=str(opts), rt=runtime(res), node=_node(request), oracle="archived PF022 (calculate_R.R)")
    src = "PF022 expected.csv per-key atol 2e-9 / rtol 2e-6"
    for col, key in (("estimate", "rr.1"), ("ci_low", "rr.2"), ("ci_high", "rr.3")):
        v, atol, rtol = keys[key]
        check("C27", f"RR {col} (PF022 {key})", m.loc["Risk ratio", col], v, atol=atol, rtol=rtol, tol_source=src,
              **common)
    v, atol, rtol = keys["fisher.1"]
    check("C24", "Fisher p (PF022 fisher.1)", table(res, "Test").iloc[0]["p"], v, atol=atol, rtol=rtol, tol_source=src,
          **common)
    for col, key, rt_ in (("estimate", "fisher.2", 1e-4), ("ci_low", "fisher.3", 2e-4), ("ci_high", "fisher.4", 2e-4)):
        check("C27", f"conditional OR {col} (PF022 {key})", m.loc["Odds ratio (conditional MLE)", col], keys[key][0],
              rtol=rt_, tol_source=AS_SRC + f" rel {rt_:g} (stats::fisher.test uniroot; archived key tolerance is "
              "for the reference's own inversion)", **common)
