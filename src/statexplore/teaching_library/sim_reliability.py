"""SIM12 (v1.6.0, workstream B, T02): alpha and omega versus the number of items, the inter-item correlation and
multidimensionality. A separate module (the shared catalog in ``simulate.py`` only registers it), following the SIM01-SIM11
contract exactly: controls validated before computing (SimError, never a silent clamp), numpy Generator(PCG64)(seed),
cancellable chunks, one sample vs Monte Carlo quantities with MC standard errors vs analytic population values,
deterministic plot payload and text alternative, parameter-dependent explanations.

Data-generating process (population, standardized items): G correlated group factors (equal correlation phi), item j
loads lambda_j on its group (items split into G contiguous groups of near-equal size), lambda_j = loading + spread *
t_j with t_j equally spaced in [-1, 1] (0 when k = 1 per group), the first ``reversed`` items negatively keyed and NOT
reversed (loading sign flipped), unique variance 1 - lambda_j^2. Sigma = Lambda Phi Lambda' + Psi.

Population values (closed forms; the tests recompute them independently):
- alpha = k/(k-1) (1 - tr Sigma / 1'Sigma 1)
- reliability of the unit-weighted sum (omega total of the TRUE model) = 1'Lambda Phi Lambda'1 / 1'Sigma 1
- omega hierarchical of the higher-order model with equal second-order loadings sqrt(phi): (sum_j lambda_j sqrt(phi))^2
  / 1'Sigma 1, defined for G = 1 (= omega total) and G >= 3; NOT identified for G = 2 (stated, never computed).
- E[sample alpha] for tau-equivalent normal items (G = 1, spread 0, no reversed items): W = (1 - alpha)/(1 - alpha_hat)
  ~ F(n - 1, (n - 1)(k - 1)) (Feldt 1965; the convention of the app's Feldt interval), so 1 - alpha_hat = (1 - alpha)/W
  with 1/W ~ F((n - 1)(k - 1), n - 1) and E[alpha_hat] = 1 - (1 - alpha)(n - 1)/(n - 3), n > 3.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

SIM_ID = "SIM12"
MAX_ITEMS = 40


def _spec():
    from .simulate import MAX_REPS, SimSpec, _c

    return SimSpec(
        SIM_ID, "Alpha and omega: number of items, correlation and multidimensionality",
        "how alpha and omega change with the number of items, the size of the loadings (inter-item correlation), "
        "negatively keyed items and several correlated factors; reliability is not unidimensionality or validity",
        (_c("k", "Number of items k", "int", 6, 2, MAX_ITEMS),
         _c("loading", "Average loading (sqrt of the inter-item correlation within a factor)", "float", 0.6, 0.0,
            0.95),
         _c("spread", "Spread of the loadings (0 = equal: tau-equivalent)", "float", 0.0, 0.0, 0.5),
         _c("groups", "Number of factors G (1 = unidimensional)", "int", 1, 1, 6),
         _c("phi", "Correlation between the factors (G > 1)", "float", 0.5, 0.0, 1.0),
         _c("reversed", "Negatively keyed items left unreversed", "int", 0, 0, MAX_ITEMS),
         _c("n", "Sample size n", "int", 100, 5, 5000),
         _c("reps", "Repeated samples (replications)", "int", 2000, 100, MAX_REPS)),
        "Multivariate normal standardized items from the stated factor model; the population values are exact "
        "closed forms of that model.",
        "A demonstration for this model only: alpha equals the reliability of the sum only for tau-equivalent "
        "unidimensional items; no value of alpha or omega shows that the items are unidimensional or valid, and there "
        "is no universal cutoff.")


def loadings(p: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """(signed loadings lambda_j, group index of item j)."""
    k, g = p["k"], p["groups"]
    grp = np.array([j * g // k for j in range(k)])
    t = np.linspace(-1.0, 1.0, k) if k > 1 else np.zeros(1)
    lam = p["loading"] + p["spread"] * t
    sign = np.where(np.arange(k) < p["reversed"], -1.0, 1.0)
    return lam * sign, grp


def sigma(p: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """(Sigma, true-score covariance Lambda Phi Lambda')."""
    lam, grp = loadings(p)
    k, g = p["k"], p["groups"]
    L = np.zeros((k, g))
    L[np.arange(k), grp] = lam
    Phi = np.full((g, g), p["phi"])
    np.fill_diagonal(Phi, 1.0)
    T = L @ Phi @ L.T
    S = T.copy()
    S[np.diag_indices(k)] = 1.0
    return S, T


def population(p: dict[str, Any]) -> dict[str, Any]:
    S, T = sigma(p)
    k = p["k"]
    tot = S.sum()
    lam, _ = loadings(p)
    out = {"alpha": k / (k - 1) * (1 - np.trace(S) / tot), "reliability_sum": T.sum() / tot, "total_variance": tot}
    g = p["groups"]
    if g == 1:
        out["omega_h"] = out["reliability_sum"]
    elif g >= 3:
        out["omega_h"] = (lam.sum() * math.sqrt(p["phi"])) ** 2 / tot
    else:
        out["omega_h"] = None
    return out


def expected_alpha_hat(alpha: float, n: int, k: int) -> float | None:
    """Feldt: E[alpha_hat] for tau-equivalent normal items (None when the mean of 1/W does not exist, n <= 3)."""
    d1 = n - 1
    return None if d1 <= 2 else 1 - (1 - alpha) * d1 / (d1 - 2)


def cross_checks(p: dict[str, Any]) -> None:
    from .simulate import SimError

    if p["groups"] > p["k"]:
        raise SimError("Number of factors G: cannot exceed the number of items k")
    if p["reversed"] > p["k"]:
        raise SimError("Negatively keyed items: cannot exceed the number of items k")
    lam, _ = loadings(p)
    if np.max(np.abs(lam)) > 0.95 + 1e-12:
        raise SimError("Spread of the loadings: average loading +/- spread gives a loading above 0.95 in absolute value "
                       "(a unique variance of 0 or less); lower the spread or the loading")
    if p["groups"] > 1 and min(np.bincount(loadings(p)[1])) < 1:
        raise SimError("Number of factors G: every factor needs at least one item")


def draws(p: dict[str, Any]) -> int:
    return (p["reps"] + 1) * p["n"] * p["k"]


def _alpha_batch(X: np.ndarray) -> np.ndarray:
    """Sample alpha of each sample in a (reps, n, k) array (n - 1 variances; any divisor cancels)."""
    k = X.shape[2]
    iv = X.var(axis=1, ddof=1).sum(axis=1)
    tv = X.sum(axis=2).var(axis=1, ddof=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        a = k / (k - 1) * (1 - iv / tv)
    return np.where(tv > 0, a, np.nan)


def _one_factor_omega(X: np.ndarray) -> float | None:
    """omega total of ONE sample from a one-factor ML fit of its correlation matrix (observed denominator, correlation
    metric); None when the fit is at the boundary (Heywood) or k < 3. Teaching display only."""
    from scipy import optimize

    k = X.shape[1]
    if k < 3:
        return None
    R = np.corrcoef(X, rowvar=False)

    def lam_of(psi):
        s = 1 / np.sqrt(psi)
        e, V = np.linalg.eigh(R * np.outer(s, s))
        return np.sqrt(psi) * V[:, -1] * math.sqrt(max(e[-1] - 1, 0))

    def f(psi):
        lam = lam_of(psi)
        Sg = np.outer(lam, lam) + np.diag(psi)
        return np.linalg.slogdet(Sg)[1] + np.trace(R @ np.linalg.inv(Sg))
    x0 = np.clip(1 / np.diag(np.linalg.inv(R)), 0.01, 0.99)
    r = optimize.minimize(f, x0, method="L-BFGS-B", bounds=[(0.005, 1.0)] * k)
    if np.any(r.x < 0.005 + 1e-4):
        return None
    lam = lam_of(r.x)
    lam = -lam if lam.sum() < 0 else lam
    return float(lam.sum() ** 2 / R.sum())


def notes(p: dict[str, Any], pop: dict[str, Any]) -> list[str]:
    """Explanations derived from THIS setting (never a fixed text)."""
    from ..core import numfmt

    f = numfmt.fmt_param
    a, rel = pop["alpha"], pop["reliability_sum"]
    out = []
    if p["loading"] == 0:
        out.append("With loading 0 the items share no common variance: the population alpha and the reliability of the "
                   "sum are 0, and sample alphas scatter around a slightly negative value (they can be clearly "
                   "negative in small samples). A negative sample alpha is reported as computed.")
    if p["reversed"] > 0:
        out.append(f"{p['reversed']} item(s) are negatively keyed and were not reversed: their covariances with the "
                   f"other items are negative, which lowers alpha (population alpha here {f(a)}; it can be below 0). "
                   "Reverse-score such items explicitly in the scale's scoring; StatExplore never reverses items by "
                   "itself.")
    if p["reversed"] > 0:
        out.append(f"Until the negatively keyed items are reversed, neither alpha nor the sum score means what it "
                   f"should: the reliability of this (unreversed) sum is {f(rel)}.")
    elif abs(rel - a) > 1e-12:
        out.append(f"Alpha ({f(a)}) differs from the reliability of the unit-weighted sum under the true model "
                   f"({f(rel)}): alpha equals it only for tau-equivalent, unidimensional items with uncorrelated "
                   "errors; here alpha is a lower bound.")
    else:
        out.append(f"Here the items are tau-equivalent and unidimensional, so alpha equals the reliability of the sum "
                   f"({f(a)}).")
    if p["groups"] > 1:
        out.append(f"The items measure {p['groups']} correlated factors (correlation {f(p['phi'])}). Alpha is still "
                   f"{f(a)}: a high alpha does not show that the items are unidimensional.")
        if pop["omega_h"] is None:
            out.append("With exactly 2 group factors the general factor (omega hierarchical) is not identified without "
                       "an arbitrary equality constraint; it is not shown (StatExplore refuses it, "
                       "r03.omega_h.two_group_factors).")
        else:
            out.append(f"Omega hierarchical (general factor of the higher-order model) is {f(pop['omega_h'])}, the share "
                       f"of total-score variance due to what all items have in common, against {f(rel)} for all "
                       "common factors together.")
    out.append("Adding items raises alpha for the same inter-item correlation (Spearman-Brown); a longer scale is "
               "not automatically a better or more valid one.")
    return out


def run(p, rng, ctl):
    from .simulate import _blank, _hist, _mean_q, _payload, _vline
    from ..core import numfmt

    S, _ = sigma(p)
    C = np.linalg.cholesky(S)
    n, k = p["n"], p["k"]
    one = rng.standard_normal((n, k)) @ C.T
    vals = []
    for m in ctl.chunks():
        X = rng.standard_normal((m, n, k)) @ C.T
        vals.append(_alpha_batch(X))
    a = np.concatenate(vals)
    bad = ~np.isfinite(a)
    pop = population(p)
    r = _blank()
    r.reps_completed = int(len(a))
    r.failures = int(bad.sum())
    if r.failures:
        r.failure_notes = [f"{r.failures} sample(s) had a constant total score: alpha undefined, excluded"]
    ok = a[~bad]
    r.one_sample = {"alpha": float(_alpha_batch(one[None])[0]),
                    "std_alpha": float(k * (rb := np.corrcoef(one, rowvar=False)[np.triu_indices(k, 1)].mean())
                                       / (1 + (k - 1) * rb)),
                    "mean_inter_item_r": float(rb)}
    om = _one_factor_omega(one) if p["groups"] == 1 and p["reversed"] == 0 else None
    if om is not None:
        r.one_sample["omega_one_factor"] = om
    r.labels = {"alpha": "sample alpha (raw)", "std_alpha": "sample standardized alpha",
                "mean_inter_item_r": "mean inter-item correlation (sample)",
                "omega_one_factor": "sample omega total (one-factor ML fit, observed denominator)",
                "mean_sample_alpha": "average sample alpha over the repeated samples",
                "sd_sample_alpha": "SD of sample alpha (its sampling variability)"}
    r.empirical = {"mean_sample_alpha": _mean_q(ok)}
    sd = float(ok.std(ddof=1))
    r.empirical["sd_sample_alpha"] = {"estimate": sd, "mc_se": sd / math.sqrt(2 * (len(ok) - 1))}
    r.reference = {"population_alpha": {"value": float(pop["alpha"]), "kind": "analytic (population alpha)"},
                   "reliability_of_sum": {"value": float(pop["reliability_sum"]),
                                          "kind": "analytic (omega total of the true model)"}}
    if pop["omega_h"] is None:
        r.reference["omega_hierarchical"] = {"value": None, "kind": "not identified (2 group factors)"}
    else:
        r.reference["omega_hierarchical"] = {"value": float(pop["omega_h"]), "kind": "analytic (higher-order model)"}
    tau_eq = p["groups"] == 1 and p["spread"] == 0 and p["reversed"] == 0
    if tau_eq:
        e = expected_alpha_hat(float(pop["alpha"]), n, k)
        if e is not None:
            r.reference["expected_sample_alpha"] = {"value": e, "kind": "analytic (Feldt F distribution, "
                                                                        "tau-equivalent normal items)"}
    r.notes = notes(p, pop)
    lay = [_hist(ok, label="sample alpha"), _vline(pop["alpha"], "population alpha"),
           _vline(pop["reliability_sum"], "reliability of the sum (true model)")]
    fp = numfmt.fmt_param
    r.payload = _payload(f"Sample alpha in {len(ok):,} samples (k = {k}, n = {n}, G = {p['groups']})", "sample alpha",
                         lay, f"Histogram of {len(ok):,} sample alphas; population alpha {fp(pop['alpha'])}, "
                              f"reliability of the sum {fp(pop['reliability_sum'])}.")
    return r


def register(catalog: dict, runners: dict, checks: dict, budget: dict) -> None:
    if SIM_ID in catalog or SIM_ID in runners:
        raise ValueError(f"{SIM_ID} registered twice")
    catalog[SIM_ID] = _spec()
    runners[SIM_ID] = run
    checks[SIM_ID] = cross_checks
    budget[SIM_ID] = draws
