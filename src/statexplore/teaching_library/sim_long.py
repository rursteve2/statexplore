"""SIM16 (v1.6.0, workstream F, T02): within-person and between-person effects, the contextual effect and sign
reversal. A separate module (the shared catalog in ``simulate.py`` only registers it), following the SIM01-SIM14
contract: controls validated before computing (SimError, never a silent clamp), numpy Generator(PCG64)(seed),
cancellable chunks, one sample vs Monte Carlo quantities with MC standard errors vs analytic population values,
deterministic plot payload and text alternative, parameter-dependent labels and explanations.

Data-generating process (person i = 1..n, observation j = 1..m):
  person mean of x  mu_i = s_b z_i;   x_ij = mu_i + s_w e_ij;
  y_ij = beta_w (x_ij - mu_i) + beta_b mu_i + tau u_i + sigma eps_ij      (z, u, e, eps independent standard normal).
  Draw order (documented so tests can rebuild the data independently): one sample = standard_normal(n) [z], then
  standard_normal(n) [u], standard_normal((n, m)) [e], standard_normal((n, m)) [eps]; each Monte Carlo chunk of k
  replications draws the same four blocks with a leading k dimension, in the same order.

Population values (closed forms; the tests recompute them independently):
  within slope beta_w; contextual effect beta_b - beta_w (defined only when s_b > 0);
  pooled (single-level) slope of y on x over all observations: (beta_w s_w^2 + beta_b s_b^2) / (s_w^2 + s_b^2);
  slope of the person sample means ybar_i on xbar_i (m observations each):
      (beta_b s_b^2 + beta_w s_w^2 / m) / (s_b^2 + s_w^2 / m)  -> beta_b as m grows; = beta_w when s_b = 0.
Monte Carlo: the within-person OLS slope (person-mean-centred x and y) is exactly unbiased for beta_w; the OLS slope of
ybar_i on xbar_i is unbiased for the between-means value above (jointly normal x and y); the pooled OLS slope is shown
against its large-sample value only (with clustered x it is not exactly unbiased in finite samples, so it is not used
as a reference). tau (the random intercept of y) changes no slope; it only adds noise to the person means.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

SIM_ID = "SIM16"
SHOW_PERSONS = 8
MAX_POINTS = 400


def _spec():
    from .simulate import MAX_REPS, SimSpec, _c

    return SimSpec(
        SIM_ID, "Within- and between-person effects: contextual effect and sign reversal",
        "how an association within persons (a person's deviation from their own mean) can differ from - even have the "
        "opposite sign of - the association between persons (their means), why a single pooled slope mixes the two, "
        "and why the observed person means estimate the between effect with attenuation when each person has few "
        "observations",
        (_c("beta_w", "Within-person effect (beta_w)", "float", 0.6, -5.0, 5.0),
         _c("beta_b", "Between-person effect (beta_b)", "float", -0.8, -5.0, 5.0),
         _c("sd_b", "SD of the person means of x (s_b)", "float", 1.5, 0.0, 5.0),
         _c("sd_w", "Within-person SD of x (s_w)", "float", 1.0, 0.0, 5.0, open_lo=True),
         _c("tau", "Random-intercept SD of y (tau)", "float", 0.8, 0.0, 5.0),
         _c("sigma", "Residual SD of y (sigma)", "float", 1.0, 0.0, 5.0, open_lo=True),
         _c("persons", "Number of persons n", "int", 40, 3, 500),
         _c("obs", "Observations per person m", "int", 5, 2, 50),
         _c("reps", "Repeated samples (replications)", "int", 1000, 100, MAX_REPS)),
        "Normal two-level model: x has a person-level and a within-person component; y depends on each with its own "
        "slope; the population values are exact closed forms of that model.",
        "A demonstration for this model only: within- and between-person associations are associations, not causal "
        "effects, and the simulated slopes say nothing about a real population.")


def population(p: dict[str, Any]) -> dict[str, Any]:
    bw, bb, sb2, sw2, m = p["beta_w"], p["beta_b"], p["sd_b"] ** 2, p["sd_w"] ** 2, p["obs"]
    return {"within": bw,
            "contextual": (bb - bw) if sb2 > 0 else None,
            "between": bb if sb2 > 0 else None,
            "pooled": (bw * sw2 + bb * sb2) / (sw2 + sb2),
            "between_means": (bb * sb2 + bw * sw2 / m) / (sb2 + sw2 / m),
            "reliability_means": sb2 / (sb2 + sw2 / m)}


def draws(p: dict[str, Any]) -> int:
    return (p["reps"] + 1) * p["persons"] * (2 + 2 * p["obs"])


def _gen(p, z, u, e, eps):
    mu = p["sd_b"] * z
    x = mu[..., None] + p["sd_w"] * e
    y = p["beta_w"] * (x - mu[..., None]) + p["beta_b"] * mu[..., None] + p["tau"] * u[..., None] + p["sigma"] * eps
    return x, y


def _slopes(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(within, between-means, pooled) OLS slopes over the last two axes (persons, observations)."""
    xm, ym = x.mean(axis=-1), y.mean(axis=-1)
    xc, yc = x - xm[..., None], y - ym[..., None]
    within = (xc * yc).sum(axis=(-2, -1)) / (xc * xc).sum(axis=(-2, -1))
    xbc, ybc = xm - xm.mean(axis=-1, keepdims=True), ym - ym.mean(axis=-1, keepdims=True)
    between = (xbc * ybc).sum(axis=-1) / (xbc * xbc).sum(axis=-1)
    xa = x.reshape(x.shape[:-2] + (-1,))
    ya = y.reshape(y.shape[:-2] + (-1,))
    xac, yac = xa - xa.mean(axis=-1, keepdims=True), ya - ya.mean(axis=-1, keepdims=True)
    pooled = (xac * yac).sum(axis=-1) / (xac * xac).sum(axis=-1)
    return within, between, pooled


def _sign(v: float) -> int:
    return 0 if v == 0 else (1 if v > 0 else -1)


def notes(p: dict[str, Any], pop: dict[str, Any]) -> list[str]:
    """Explanations derived from THIS setting (never a fixed text)."""
    from ..core import numfmt

    f = numfmt.fmt_param
    out = [f"Within persons, y changes by {f(pop['within'])} per unit of x above a person's own mean; the pooled "
           f"(single-level) slope over all observations is {f(pop['pooled'])}, a variance-weighted mix of the within "
           "and between effects."]
    if p["sd_b"] == 0:
        out.append("Person-mean SD 0: all persons have the same usual x, so there is no between-person variation to "
                   "learn from; the between and contextual effects are not identified (the person sample means vary "
                   f"only by chance, and their slope estimates the within effect {f(pop['within'])}).")
        return out
    out.append(f"Between persons, y changes by {f(pop['between'])} per unit of the person mean of x; the contextual "
               f"effect (between - within) is {f(pop['contextual'])}.")
    if p["beta_w"] == p["beta_b"]:
        out.append("Within and between effects are equal: the contextual effect is 0 and the pooled slope equals both; "
                   "decomposing x changes nothing here.")
    else:
        sw, sb, sp = _sign(pop["within"]), _sign(pop["between"]), _sign(pop["pooled"])
        if sw * sb < 0:
            out.append("Sign reversal: the within-person and between-person associations have opposite signs. "
                       + ("The pooled slope follows the between-person direction; it would misdescribe what happens "
                          "within a person." if sp == sb else
                          "The pooled slope follows the within-person direction; it would misdescribe how persons "
                          "differ." if sp == sw else "The pooled slope is 0: the two associations cancel."))
    rel = pop["reliability_means"]
    out.append(f"With {p['obs']} observations per person the observed person means carry within-person noise: their "
               f"reliability is {f(rel)}, and the slope of the person means is {f(pop['between_means'])} instead of "
               f"{f(pop['between'])} (pulled towards the within effect). More observations per person reduce this.")
    if p["tau"] > 0:
        out.append(f"The random intercept of y (SD {f(p['tau'])}) adds person-level noise to y but changes none of the "
                   "slopes.")
    out.append("These are associations within and between persons, not causal effects.")
    return out


def cross_checks(p: dict[str, Any]) -> None:
    return None


def run(p, rng, ctl):
    from ..core import numfmt
    from .simulate import _blank, _mean_q, _payload

    n, m = p["persons"], p["obs"]
    x, y = _gen(p, rng.standard_normal(n), rng.standard_normal(n), rng.standard_normal((n, m)),
                rng.standard_normal((n, m)))
    w1, b1, p1 = _slopes(x, y)
    W, B, P = [], [], []
    for k in ctl.chunks():
        X, Y = _gen(p, rng.standard_normal((k, n)), rng.standard_normal((k, n)), rng.standard_normal((k, n, m)),
                    rng.standard_normal((k, n, m)))
        w, b, pl = _slopes(X, Y)
        W.append(w)
        B.append(b)
        P.append(pl)
    pop = population(p)
    fp = numfmt.fmt_param
    r = _blank()
    Wc = np.concatenate(W)
    r.reps_completed = int(len(Wc))
    r.one_sample = {"x": x.tolist(), "y": y.tolist(), "within_slope": float(w1), "between_means_slope": float(b1),
                    "pooled_slope": float(p1)}
    r.labels = {"within_slope": "within-person slope (one sample)",
                "between_means_slope": "slope of the person means (one sample)",
                "pooled_slope": "pooled single-level slope (one sample)",
                "mean_within": "average within-person slope", "mean_between_means": "average slope of the person means",
                "mean_pooled": "average pooled slope",
                "within": "within-person effect beta_w", "between_means": f"slope of person means with m = {m}",
                "between": "between-person effect beta_b", "contextual": "contextual effect beta_b - beta_w",
                "pooled": "pooled slope (large-sample value)"}
    r.empirical = {"mean_within": _mean_q(Wc), "mean_between_means": _mean_q(np.concatenate(B)),
                   "mean_pooled": _mean_q(np.concatenate(P))}
    r.reference = {"within": {"value": float(pop["within"]), "kind": "known truth (beta_w)"},
                   "between_means": {"value": float(pop["between_means"]),
                                     "kind": "analytic (beta_b s_b^2 + beta_w s_w^2 / m) / (s_b^2 + s_w^2 / m)"},
                   "pooled": {"value": float(pop["pooled"]),
                              "kind": "analytic large-sample (beta_w s_w^2 + beta_b s_b^2) / (s_w^2 + s_b^2)"}}
    if pop["between"] is None:
        r.reference["between"] = {"value": None, "kind": "not identified (SD of the person means 0)"}
        r.reference["contextual"] = {"value": None, "kind": "not identified (SD of the person means 0)"}
    else:
        r.reference["between"] = {"value": float(pop["between"]), "kind": "known truth (beta_b)"}
        r.reference["contextual"] = {"value": float(pop["contextual"]), "kind": "known truth (beta_b - beta_w)"}
    r.notes = notes(p, pop)
    show = min(n, SHOW_PERSONS)
    xm, ym = x.mean(axis=1), y.mean(axis=1)
    npts = min(n * m, MAX_POINTS)
    lay: list[dict[str, Any]] = [{"kind": "points", "label": "observations", "x": [float(v) for v in x.ravel()[:npts]],
                                  "y": [float(v) for v in y.ravel()[:npts]]},
                                 {"kind": "points", "label": "person means", "x": [float(v) for v in xm],
                                  "y": [float(v) for v in ym], "role": "summary"}]
    for i in range(show):
        lo, hi = float(x[i].min()), float(x[i].max())
        lay.append({"kind": "lines", "label": f"person {i + 1}: within slope", "x": [lo, hi],
                    "y": [float(ym[i] + w1 * (lo - xm[i])), float(ym[i] + w1 * (hi - xm[i]))]})
    lo, hi = float(x.min()), float(x.max())
    mx, my = float(x.mean()), float(y.mean())
    lay.append({"kind": "lines", "label": "pooled slope", "x": [lo, hi],
                "y": [my + float(p1) * (lo - mx), my + float(p1) * (hi - mx)], "role": "reference"})
    if p["sd_b"] > 0:
        lay.append({"kind": "lines", "label": "slope of the person means", "x": [float(xm.min()), float(xm.max())],
                    "y": [float(ym.mean() + b1 * (xm.min() - xm.mean())), float(ym.mean() + b1 * (xm.max() - xm.mean()))],
                    "role": "reference"})
    rev = p["sd_b"] > 0 and _sign(pop["within"]) * _sign(pop["between"]) < 0
    title = (f"Within vs between persons, one sample (beta_w = {fp(p['beta_w'])}, beta_b = {fp(p['beta_b'])}"
             + ("; sign reversal" if rev else "") + ")")
    alt = (f"Scatter of x and y for {n} persons with {m} observations each: within-person slope {fp(float(w1))}, slope "
           f"of the person means {fp(float(b1))}, pooled slope {fp(float(p1))} in this sample"
           + (" (within and between associations have opposite signs)." if rev else "."))
    r.payload = _payload(title, "x", lay, alt)
    return r


def register(catalog: dict, runners: dict, checks: dict, budget: dict) -> None:
    if SIM_ID in catalog or SIM_ID in runners:
        raise ValueError(f"{SIM_ID} registered twice")
    catalog[SIM_ID] = _spec()
    runners[SIM_ID] = run
    checks[SIM_ID] = cross_checks
    budget[SIM_ID] = draws
