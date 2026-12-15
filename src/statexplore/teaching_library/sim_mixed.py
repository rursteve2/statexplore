"""SIM14 (v1.6.0, workstream E, T02): random intercept / slope trajectories and their covariance. A separate module
(the shared catalog in ``simulate.py`` only registers it), following the SIM01-SIM12 contract exactly: controls
validated before computing (SimError, never a silent clamp), numpy Generator(PCG64)(seed), cancellable chunks, one
sample vs Monte Carlo quantities with MC standard errors vs analytic population values, deterministic plot payload and
text alternative, parameter-dependent labels and explanations.

Data-generating process (balanced design, person i = 1..n, occasion j = 1..T):
  time t_j = j - 1 (origin "first": the intercept is the person's level at the first occasion) or
  t_j = j - 1 - (T - 1)/2 (origin "centre": the intercept is the level at the middle of the observed period);
  b0_i = tau0 z1_i,  b1_i = tau1 (rho z1_i + sqrt(1 - rho^2) z2_i)  (so Var b0 = tau00 = tau0^2, Var b1 = tau11 =
  tau1^2, Cov = tau01 = rho tau0 tau1; valid also at rho = +/-1, where G is singular);
  y_ij = beta1 t_j + b0_i + b1_i t_j + sigma e_ij  (fixed intercept 0, fixed slope beta1).
  Draw order (documented so tests can rebuild the data independently): one sample = standard_normal((n, 2)) then
  standard_normal((n, T)); each Monte Carlo chunk of k replications = standard_normal((k, n, 2)) then
  standard_normal((k, n, T)).

Population values (closed forms; the tests recompute them independently):
  Var(y_t) = tau00 + 2 t tau01 + t^2 tau11 + sigma^2;  Cov(y_s, y_t) = tau00 + (s + t) tau01 + s t tau11 (s != t);
  VPC(t) = (Var(y_t) - sigma^2) / Var(y_t) (the share of the variance at time t that is between persons);
  the between-person variance is smallest at t* = -tau01 / tau11 = -rho tau0 / tau1 (tau1 > 0), where it equals
  tau00 (1 - rho^2); recentring time at c changes the intercept-slope covariance to tau01 + c tau11.
Monte Carlo: the sample variance across persons at an occasion (n - 1 divisor) and the sample covariance between the
first and last occasion are unbiased for the population values, so their replication means are compared with them.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

SIM_ID = "SIM14"
SHOW_PERSONS = 12


def _spec():
    from .simulate import MAX_REPS, SimSpec, _c

    return SimSpec(
        SIM_ID, "Random intercept and slope trajectories: variance over time",
        "how random intercepts, random slopes and their correlation shape person trajectories (fan-in, fan-out, "
        "parallel lines), why the between-person variance and the VPC change over time with random slopes (no single "
        "ICC), and why the intercept-slope correlation depends on where time zero is",
        (_c("tau0", "Random-intercept SD (tau0)", "float", 1.0, 0.0, 5.0),
         _c("tau1", "Random-slope SD per time unit (tau1)", "float", 0.3, 0.0, 2.0),
         _c("rho", "Intercept-slope correlation (rho)", "float", 0.0, -1.0, 1.0),
         _c("sigma", "Residual SD (sigma)", "float", 0.5, 0.0, 5.0, open_lo=True),
         _c("slope", "Average (fixed) slope", "float", 0.5, -5.0, 5.0),
         _c("persons", "Number of persons n", "int", 30, 2, 500),
         _c("occasions", "Number of occasions T", "int", 5, 1, 20),
         _c("origin", "Time zero", "choice", "first", choices=(("first", "first occasion (t = 0, 1, ...)"),
                                                              ("centre", "middle of the observed period"))),
         _c("reps", "Repeated samples (replications)", "int", 1000, 100, MAX_REPS)),
        "Balanced normal linear mixed model with a random intercept and a random slope on time per person, "
        "independent normal residuals; the population values are exact closed forms of that model.",
        "A demonstration for this model only: it shows how the variance components act, it does not estimate them "
        "(no model is fitted here) and it says nothing about a real population or a clinical course.")


def times(p: dict[str, Any]) -> np.ndarray:
    t = np.arange(p["occasions"], dtype=float)
    return t - (p["occasions"] - 1) / 2.0 if p["origin"] == "centre" else t


def components(p: dict[str, Any]) -> dict[str, float]:
    tau00, tau11 = p["tau0"] ** 2, p["tau1"] ** 2
    return {"tau00": tau00, "tau11": tau11, "tau01": p["rho"] * p["tau0"] * p["tau1"], "sigma2": p["sigma"] ** 2}


def population(p: dict[str, Any]) -> dict[str, Any]:
    """Closed-form population values at the observed occasions (and the turning point of the variance curve)."""
    c = components(p)
    t = times(p)
    between = c["tau00"] + 2 * t * c["tau01"] + t ** 2 * c["tau11"]
    var = between + c["sigma2"]
    out: dict[str, Any] = {"t": t, "between": between, "var": var, "vpc": between / var}
    out["cov_first_last"] = (c["tau00"] + (t[0] + t[-1]) * c["tau01"] + t[0] * t[-1] * c["tau11"]
                             if len(t) > 1 else None)
    if c["tau11"] > 0:
        ts = -c["tau01"] / c["tau11"] + 0.0       # + 0.0: no "-0"
        out["t_min"] = ts
        out["between_min"] = c["tau00"] - c["tau01"] ** 2 / c["tau11"]
    else:
        out["t_min"] = None
        out["between_min"] = None
    out["pattern"] = pattern(p, out["t_min"])
    return out


def pattern(p: dict[str, Any], t_min: float | None) -> str:
    """parallel | fan_out | fan_in | fan_in_out | single (one occasion) over the OBSERVED time range."""
    t = times(p)
    if len(t) == 1:
        return "single"
    if p["tau1"] == 0:
        return "parallel"
    if t_min <= t[0] + 1e-12:
        return "fan_out"
    if t_min >= t[-1] - 1e-12:
        return "fan_in"
    return "fan_in_out"


def corr_at(p: dict[str, Any], c0: float) -> float | None:
    """Intercept-slope correlation when time zero is moved to c0 (on the current time scale)."""
    c = components(p)
    v0 = c["tau00"] + 2 * c0 * c["tau01"] + c0 ** 2 * c["tau11"]
    if v0 <= 0 or c["tau11"] <= 0:
        return None
    return (c["tau01"] + c0 * c["tau11"]) / math.sqrt(v0 * c["tau11"])


def cross_checks(p: dict[str, Any]) -> None:
    from .simulate import SimError

    if p["tau0"] == 0 and p["tau1"] == 0:
        raise SimError("Random-intercept SD and random-slope SD: at least one must be > 0 (with both 0 there are no "
                       "random effects and nothing to show; use SIM08 for independent observations)")


def draws(p: dict[str, Any]) -> int:
    return (p["reps"] + 1) * p["persons"] * (2 + p["occasions"])


def _gen(p: dict[str, Any], z: np.ndarray, e: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(b0, b1, y) from standard normals z (..., n, 2) and e (..., n, T)."""
    rho = p["rho"]
    b0 = p["tau0"] * z[..., 0]
    b1 = p["tau1"] * (rho * z[..., 0] + math.sqrt(max(0.0, 1.0 - rho * rho)) * z[..., 1])
    t = times(p)
    y = (p["slope"] * t + b0[..., None] + b1[..., None] * t) + p["sigma"] * e
    return b0, b1, y


def _fmt_t(t: float) -> str:
    return f"{t:g}"


def notes(p: dict[str, Any], pop: dict[str, Any]) -> list[str]:
    """Explanations derived from THIS setting (never a fixed text)."""
    from ..core import numfmt

    f = numfmt.fmt_param
    c = components(p)
    t = pop["t"]
    out = [f"Variance of y at time t: Var(y_t) = tau00 + 2 t tau01 + t^2 tau11 + sigma^2 = {f(c['tau00'])} + 2 t "
           f"({f(c['tau01'])}) + t^2 ({f(c['tau11'])}) + {f(c['sigma2'])}."]
    if len(t) == 1:
        out.append(f"With one occasion every person contributes one value: the data show only the total variance "
                   f"{f(pop['var'][0])}. A random slope (and even the split of that total into tau00 and sigma^2) is "
                   "not identified from such data; a mixed model with a random slope cannot be fitted to them "
                   "(l03.slope.non_varying, l01.re.levels_ge_obs). No trajectory pattern is shown.")
        return out
    out.append(f"At the first occasion (t = {_fmt_t(t[0])}) Var(y) = {f(pop['var'][0])} and the VPC (between-person "
               f"share) is {f(pop['vpc'][0])}; at the last (t = {_fmt_t(t[-1])}) Var(y) = {f(pop['var'][-1])} and the "
               f"VPC is {f(pop['vpc'][-1])}.")
    pat = pop["pattern"]
    if pat == "parallel":
        out.append("Random-slope SD 0: all person lines are parallel, the between-person variance is the same at every "
                   f"time ({f(c['tau00'])}) and one VPC applies to every occasion. The correlation control has no "
                   "effect: without slope variance there is no intercept-slope covariance (a fitted model would show "
                   "a boundary / singular fit, l02.singular, if a random slope were included).")
    else:
        if pat == "fan_out":
            out.append(f"Fan-out: the between-person variance increases over the observed period (it would be "
                       f"smallest at t = {_fmt_t(pop['t_min'])}, at or before the first occasion).")
        elif pat == "fan_in":
            out.append(f"Fan-in: the between-person variance decreases over the observed period (it would be smallest "
                       f"at t = {_fmt_t(pop['t_min'])}, at or after the last occasion): persons who start high tend "
                       "to rise less (negative intercept-slope covariance).")
        else:
            out.append(f"Fan-in then fan-out: the between-person variance is smallest at t = {_fmt_t(pop['t_min'])} "
                       f"(between-person variance {f(pop['between_min'])}) inside the observed period.")
        out.append("Because the VPC changes with time, there is no single ICC for this model; StatExplore reports the "
                   "VPC at declared time values only (l10.vpc.universal_scalar).")
        if p["tau0"] == 0:
            out.append("Random-intercept SD 0: everybody starts from the same point at t = 0 and the correlation "
                       "control has no effect (no intercept variance to correlate with).")
        elif abs(p["rho"]) == 1:
            out.append(f"Correlation {'+' if p['rho'] > 0 else '-'}1: the random-effect covariance matrix G is singular "
                       f"(rank 1). Every person's line passes through one common point at t = {_fmt_t(pop['t_min'])}, "
                       "where the between-person variance is 0. A fitted model with such an estimate is a boundary "
                       "(singular) fit (l02.singular); it is reported, never simplified automatically.")
        if p["origin"] == "centre":
            r2, where = corr_at(p, float(t[0])), "the first occasion"
        else:
            r2, where = corr_at(p, (p["occasions"] - 1) / 2.0), "the middle of the observed period"
        if r2 is not None and p["tau0"] > 0:
            out.append(f"The intercept-slope correlation depends on where time zero is: here rho = {f(p['rho'])} at "
                       f"the chosen origin, but with time zero at {where} the same trajectories have correlation "
                       f"{f(r2)}. The variance curve over the real time axis does not change.")
    return out


def run(p, rng, ctl):
    from .simulate import _blank, _mean_q, _payload
    from ..core import numfmt

    n, T = p["persons"], p["occasions"]
    t = times(p)
    b0, b1, y = _gen(p, rng.standard_normal((n, 2)), rng.standard_normal((n, T)))
    v_first, v_last, c_fl = [], [], []
    for k in ctl.chunks():
        _, _, Y = _gen(p, rng.standard_normal((k, n, 2)), rng.standard_normal((k, n, T)))
        Yc = Y - Y.mean(axis=1, keepdims=True)
        v_first.append((Yc[:, :, 0] ** 2).sum(axis=1) / (n - 1))
        if T > 1:
            v_last.append((Yc[:, :, -1] ** 2).sum(axis=1) / (n - 1))
            c_fl.append((Yc[:, :, 0] * Yc[:, :, -1]).sum(axis=1) / (n - 1))
    pop = population(p)
    fp = numfmt.fmt_param
    r = _blank()
    vf = np.concatenate(v_first)
    r.reps_completed = int(len(vf))
    yc = y - y.mean(axis=0)
    var_occ = ((yc ** 2).sum(axis=0) / (n - 1)).tolist()
    r.one_sample = {"times": t.tolist(), "y": y.tolist(), "b0": b0.tolist(), "b1": b1.tolist(),
                    "var_by_occasion": var_occ, "sample_var_first": float(var_occ[0])}
    lab_f, lab_l = f"t = {_fmt_t(t[0])} (first occasion)", f"t = {_fmt_t(t[-1])} (last occasion)"
    r.labels = {"sample_var_first": f"sample variance of y at {lab_f}",
                "mean_var_first": f"average sample variance of y at {lab_f}",
                "var_first": f"Var(y) at {lab_f}", "vpc_first": f"VPC (between-person share) at {lab_f}"}
    r.empirical = {"mean_var_first": _mean_q(vf)}
    r.reference = {"var_first": {"value": float(pop["var"][0]), "kind": "analytic tau00 + 2t tau01 + t^2 tau11 + "
                                                                       "sigma^2"},
                   "vpc_first": {"value": float(pop["vpc"][0]), "kind": "analytic (between-person variance / "
                                                                       "Var(y_t))"}}
    if T > 1:
        vl, cf = np.concatenate(v_last), np.concatenate(c_fl)
        r.one_sample["sample_var_last"] = float(var_occ[-1])
        r.empirical["mean_var_last"] = _mean_q(vl)
        r.empirical["mean_cov_first_last"] = _mean_q(cf)
        r.reference["var_last"] = {"value": float(pop["var"][-1]), "kind": "analytic tau00 + 2t tau01 + t^2 tau11 + "
                                                                          "sigma^2"}
        r.reference["vpc_last"] = {"value": float(pop["vpc"][-1]), "kind": "analytic (between-person variance / "
                                                                         "Var(y_t))"}
        r.reference["cov_first_last"] = {"value": float(pop["cov_first_last"]),
                                         "kind": "analytic tau00 + (s + t) tau01 + s t tau11"}
        if pop["t_min"] is None:
            r.reference["t_min_variance"] = {"value": None, "kind": "undefined (random-slope SD 0: the between-person "
                                                                    "variance is the same at every time)"}
        else:
            r.reference["t_min_variance"] = {"value": float(pop["t_min"]), "kind": "analytic -tau01 / tau11"}
        r.labels.update({"sample_var_last": f"sample variance of y at {lab_l}",
                         "mean_var_last": f"average sample variance of y at {lab_l}",
                         "mean_cov_first_last": "average sample covariance of y between the first and last occasion",
                         "var_last": f"Var(y) at {lab_l}", "vpc_last": f"VPC (between-person share) at {lab_l}",
                         "cov_first_last": "Cov(y) between the first and last occasion",
                         "t_min_variance": "time with the smallest between-person variance"})
    r.notes = notes(p, pop)
    show = min(n, SHOW_PERSONS)
    tl = t.tolist()
    if T == 1:
        lay = [{"kind": "points", "x": [tl[0]] * show, "y": [float(v) for v in y[:show, 0]]}]
    else:
        lay = [{"kind": "lines", "label": f"person {i + 1}", "x": tl,
                "y": [float(v) for v in (p["slope"] * t + b0[i] + b1[i] * t)]} for i in range(show)]
        lay.append({"kind": "lines", "label": "average (fixed) trajectory", "x": tl,
                    "y": [float(v) for v in p["slope"] * t], "role": "reference"})
    pat_txt = {"single": "one occasion (no trajectory)", "parallel": "parallel lines", "fan_out": "fan-out",
               "fan_in": "fan-in", "fan_in_out": "fan-in then fan-out"}[pop["pattern"]]
    alt = (f"Person-specific lines (without residual noise) of {show} of {n} simulated persons over {T} occasion(s): "
           f"{pat_txt}. Var(y) {fp(pop['var'][0])} at the first occasion"
           + (f" and {fp(pop['var'][-1])} at the last." if T > 1 else "."))
    r.payload = _payload(f"Person trajectories, one sample (tau0 = {fp(p['tau0'])}, tau1 = {fp(p['tau1'])}, "
                         f"rho = {fp(p['rho'])}; {pat_txt})", "time", lay, alt)
    return r


def register(catalog: dict, runners: dict, checks: dict, budget: dict) -> None:
    if SIM_ID in catalog or SIM_ID in runners:
        raise ValueError(f"{SIM_ID} registered twice")
    catalog[SIM_ID] = _spec()
    runners[SIM_ID] = run
    checks[SIM_ID] = cross_checks
    budget[SIM_ID] = draws
