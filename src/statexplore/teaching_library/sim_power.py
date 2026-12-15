"""SIM17 (v1.6.0, workstream H, T02): refitted power of a cluster-randomized design with repeated visits, with Monte
Carlo uncertainty. A separate module (the shared catalog in ``simulate.py`` only registers it), following the SIM01-SIM16
contract: controls validated before computing (SimError, never a silent clamp), numpy Generator(PCG64)(seed),
cancellable chunks, one sample vs Monte Carlo quantities with MC standard errors vs analytic values, deterministic plot
payload and text alternative, parameter-dependent labels and explanations. Also defines the teaching route ids of the
model-refitting power and planning routes (``teaching_routes``; extensions hook TEACHING_ROUTES of ws_power).

Data-generating process (two arms, J clusters per arm, T visits per cluster, total outcome variance 1):
  cluster c = 1..2J (1..J control, J+1..2J treatment), visit v = 1..T;
  y_cv = effect x trt_c + sqrt(ICC) u_c + sqrt(1 - ICC) e_cv,  u_c, e_cv iid N(0, 1)
  (so tau^2 = ICC, sigma^2 = 1 - ICC, and `effect` is in units of the total SD).
  Draw order (documented so tests can rebuild the data independently): one sample = standard_normal(2J) then
  standard_normal((2J, T)); each Monte Carlo chunk of k replications = standard_normal((k, 2J)) then
  standard_normal((k, 2J, T)).

Analysis of every replicate (the planned test of this teaching design): the pooled two-sample t test on the 2J cluster
means, df 2J - 2. Exact relation to the refitted random-intercept mixed model y ~ trt + (1 | cluster) (REML,
Satterthwaite or Kenward-Roger df): for this balanced design both give the SAME estimate, SE, t, df (2J - 2) and p
WHENEVER the REML cluster variance is positive, i.e. the between-cluster (within-arm) mean square MSB = T s^2(cluster
means) exceeds the within-cluster mean square MSW. When MSB <= MSW the REML variance estimate is on the boundary 0 (a
singular fit); the mixed model then uses the pooled residual variance and other df (Satterthwaite N - 2), so its test
differs from the cluster-level test (verified against lmerTest in tests/fixtures/v160/PF127_power_teaching). Those replicates are counted ("boundary") and the power shown is the cluster-level test's power.
Population values (closed forms; the tests recompute them independently and in native R):
  exact power of the cluster-level t test = P(|T'| > t_{1-alpha/2, 2J-2}), T' noncentral t(2J - 2, ncp), ncp = effect /
  sqrt(2 (ICC + (1 - ICC)/T) / J);
  known-variance z power (true variances plugged in; algebraically the design-effect normal approximation with
  DE = 1 + (T - 1) ICC): Phi(|ncp| - z_{1-alpha/2}) + Phi(-|ncp| - z_{1-alpha/2}) - overstates the planned test's power;
  P(boundary) = P(F(2J - 2, 2J(T - 1)) <= 1 / (1 + T ICC / (1 - ICC))).
Monte Carlo: the rejection rate with the pinned MC interval of design.simulate.interval (Wilson; Clopper-Pearson at 0 or
all rejections) and MCSE sqrt(p (1 - p) / R).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

SIM_ID = "SIM17"

ROUTES = (
    "simpower:refit_lmm", "simpower:refit_glmm", "simpower:gee", "simpower:known_cov", "simpower:type1",
    "simpower:failures", "simpower:adaptive", "simpower:curve", "simpower:recruitment", "simpower:attrition",
    "simpower:icc_precision", "simpower:icc_power", "simpower:alpha_precision", "simpower:kappa_precision",
    "simpower:loa_precision", "simpower:factor_recovery", "simpower:refuse.design_effect",
    "simpower:refuse.true_variance", "simpower:refuse.universal_ratio", "simpower:refuse.stop_on_power",
)


def teaching_routes() -> list[str]:
    """Teaching route ids of workstream H (hook TEACHING_ROUTES); lessons method.P01 / P03 / P04 / P05 / P06 map them."""
    return list(ROUTES)


# ------------------------------------------------------------------------------------------------ SIM17

def spec():
    from .simulate import MAX_REPS, SimSpec, _c

    return SimSpec(
        SIM_ID, "Refitted power of a cluster-randomized design with visits (Monte Carlo uncertainty)",
        "how the number of clusters, the ICC, the effect and the number of visits per cluster drive the power of the "
        "planned cluster-level test, why more visits help less than more clusters when the ICC is not 0, why a power "
        "estimate from a simulation has its own Monte Carlo interval, why the known-variance (design-effect) normal "
        "approximation overstates the power with few clusters, and how often the refitted mixed model's variance "
        "estimate sits on the boundary 0",
        (_c("clusters", "Clusters per arm (J)", "int", 8, 2, 100),
         _c("visits", "Visits (observations) per cluster (T)", "int", 4, 2, 50),
         _c("icc", "ICC (share of the outcome variance between clusters)", "float", 0.05, 0.0, 0.95),
         _c("effect", "Treatment effect (in total-SD units)", "float", 0.5, -3.0, 3.0),
         _c("alpha", "Significance level alpha (two-sided)", "float", 0.05, 0.001, 0.2),
         _c("reps", "Simulated trials (replications)", "int", 1000, 100, MAX_REPS)),
        "Balanced two-arm cluster-randomized design: J clusters per arm, T visits per cluster, normal random cluster "
        "intercepts and normal residuals (total variance 1), treatment assigned by cluster, no missing visits. Each "
        "simulated trial is analysed by the pooled t test on the cluster means (df 2J - 2), which equals the REML "
        "random-intercept mixed model's test whenever its cluster-variance estimate is positive.",
        "A teaching demonstration for this balanced design only: it shows how the design drives power and Monte Carlo "
        "uncertainty. Plan a real study with the Simulation Power workspace, which refits the planned mixed model to "
        "every simulated dataset (unequal clusters, attrition, other families) - never with a fixed design effect.")


def cross_checks(p: dict[str, Any]) -> None:
    """No constraint couples the controls (each range is checked by simulate.validate; ICC < 1 keeps sigma > 0)."""
    return None


def draws(p: dict[str, Any]) -> int:
    return (p["reps"] + 1) * 2 * p["clusters"] * (p["visits"] + 1)


def generate(p: dict[str, Any], zu: np.ndarray, e: np.ndarray) -> np.ndarray:
    """y (..., 2J, T) from standard normals zu (..., 2J) and e (..., 2J, T)."""
    J = p["clusters"]
    trt = np.r_[np.zeros(J), np.ones(J)]
    return (p["effect"] * trt[:, None] + math.sqrt(p["icc"]) * zu[..., :, None]
            + math.sqrt(1.0 - p["icc"]) * e)


def analyse(Y: np.ndarray, alpha: float) -> dict[str, np.ndarray]:
    """Cluster-level analysis of datasets Y (..., 2J, T) (first J clusters control): estimate, SE, t, df, p, reject and
    the REML boundary indicator (MSB <= MSW), with the REML / ANOVA variance estimates (interior: tau2 = (MSB - MSW)/T,
    sigma2 = MSW)."""
    from scipy import stats

    Y = np.asarray(Y, float)
    n_cl, T = Y.shape[-2], Y.shape[-1]
    J = n_cl // 2
    cm = Y.mean(axis=-1)
    m0, m1 = cm[..., :J].mean(axis=-1), cm[..., J:].mean(axis=-1)
    ss_b = ((cm[..., :J] - m0[..., None]) ** 2).sum(axis=-1) + ((cm[..., J:] - m1[..., None]) ** 2).sum(axis=-1)
    df = 2 * J - 2
    s2 = ss_b / df
    est = m1 - m0
    se = np.sqrt(s2 * 2.0 / J)
    t = est / se
    pval = 2.0 * stats.t.sf(np.abs(t), df)
    msb = T * s2
    msw = ((Y - cm[..., None]) ** 2).sum(axis=(-2, -1)) / (n_cl * (T - 1))
    return {"estimate": est, "se": se, "t": t, "df": df, "p": pval, "reject": pval < alpha, "msb": msb, "msw": msw,
            "boundary": msb <= msw, "tau2_reml": np.maximum(0.0, (msb - msw) / T),
            "sigma2_reml_interior": msw}


def ncp(p: dict[str, Any]) -> float:
    J, T, icc = p["clusters"], p["visits"], p["icc"]
    return p["effect"] / math.sqrt(2.0 * (icc + (1.0 - icc) / T) / J)


def design_effect(p: dict[str, Any]) -> float:
    return 1.0 + (p["visits"] - 1) * p["icc"]


def power_t(p: dict[str, Any]) -> float:
    """Exact power of the two-sided pooled t test on the cluster means (noncentral t, df 2J - 2)."""
    from scipy import stats

    df = 2 * p["clusters"] - 2
    q = stats.t.ppf(1 - p["alpha"] / 2, df)
    d = abs(ncp(p))
    return float(stats.nct.sf(q, df, d) + stats.nct.cdf(-q, df, d))


def power_z_known(p: dict[str, Any]) -> float:
    """Known-variance z power = the design-effect normal approximation (true variances plugged in)."""
    from scipy import stats

    z = stats.norm.ppf(1 - p["alpha"] / 2)
    d = abs(ncp(p))
    return float(stats.norm.sf(z - d) + stats.norm.cdf(-z - d))


def p_boundary(p: dict[str, Any]) -> float:
    """P(MSB <= MSW): MSB / MSW ~ (1 + T ICC / (1 - ICC)) F(2J - 2, 2J (T - 1))."""
    from scipy import stats

    J, T, icc = p["clusters"], p["visits"], p["icc"]
    return float(stats.f.cdf(1.0 / (1.0 + T * icc / (1.0 - icc)), 2 * J - 2, 2 * J * (T - 1)))


def _q(hits: np.ndarray, conf: float = 0.95) -> dict[str, Any]:
    from ..design.simulate import interval

    k, n = int(np.sum(hits)), len(hits)
    ph = k / n
    iv = interval(k, n, conf)
    return {"estimate": ph, "mc_se": math.sqrt(ph * (1 - ph) / n), "lo": iv["low"], "hi": iv["high"],
            "method": iv["method"], "count": k, "reps": n}


def notes(p: dict[str, Any], pw: dict[str, Any], bd: dict[str, Any], refs: dict[str, float]) -> list[str]:
    """Explanations derived from THIS setting (never a fixed text)."""
    from ..core import numfmt

    fp = numfmt.fmt_param

    def f(x):
        return numfmt.fmt_num(x, kind="probability")

    def fd(x):
        return numfmt.fmt_num(x)

    J, T, icc = p["clusters"], p["visits"], p["icc"]
    df = 2 * J - 2
    out = [f"Each simulated trial has {J} + {J} clusters with {T} visits each ({2 * J * T} observations), but the "
           f"treatment comparison rests on the {2 * J} cluster means: the planned test is the pooled t test on the "
           f"cluster means with {df} df. Design effect 1 + (T - 1) ICC = {fd(refs['design_effect'])}."]
    out.append(f"Simulated power {f(pw['estimate'])} ({pw['count']} of {pw['reps']} trials rejected), 95 % "
               f"{pw['method']} interval {f(pw['lo'])} to {f(pw['hi'])}, Monte Carlo SE {fd(pw['mc_se'])}. The interval "
               "describes the simulation's own uncertainty; more replications narrow it, they do not change the "
               "true power of the design.")
    out.append(f"Exact power of this test (noncentral t): {f(refs['power_t'])}. The known-variance z calculation, "
               f"which is the same as the design-effect normal approximation, gives {f(refs['power_z'])}"
               + (": it treats the variances as known and ignores that only "
                  f"{df} df are available, so it overstates the power of the planned analysis."
                  if refs["power_z"] - refs["power_t"] > 0.005 else
                  "; with this many clusters the two are close, but the planned analysis still estimates the "
                  "variances."))
    out.append(f"Refitted mixed model y ~ trt + (1 | cluster) (REML): in {bd['count']} of {bd['reps']} trials "
               f"({f(bd['estimate'])}; expected {f(refs['p_boundary'])}) its cluster variance estimate is on the "
               "boundary 0 (singular fit, MSB <= MSW). In every other trial its estimate, SE, t, df and p are exactly "
               f"those of the cluster-level t test; in a boundary trial the model uses the pooled residual variance "
               f"(Satterthwaite df {2 * J * T - 2} instead of {df}), so the mixed model's power is not exactly the "
               "power shown here.")
    if icc == 0:
        out.append("ICC 0: the clusters do not differ; the cluster-level test is still valid (it uses only the "
                   "cluster means) and the mixed model's variance estimate is on the boundary in about half of the "
                   "trials.")
    if T > 1 and icc > 0:
        more_visits = dict(p, visits=2 * T)
        more_clusters = dict(p, clusters=2 * J)
        out.append(f"Doubling the visits per cluster (T = {2 * T}) would give exact power "
                   f"{f(power_t(more_visits))}; doubling the clusters per arm instead (J = {2 * J}, the same total number "
                   f"of observations) would give {f(power_t(more_clusters))}. With ICC > 0 extra visits cannot remove the "
                   "between-cluster variance.")
    if p["effect"] == 0:
        out.append(f"Effect 0: the rejection rate estimates the Type I error of the planned test, whose nominal "
                   f"value is alpha = {fp(p['alpha'])}.")
    return out


def run(p, rng, ctl):
    from scipy import stats

    from ..core import numfmt
    from .simulate import _blank, _hist, _payload, _vline

    J, T = p["clusters"], p["visits"]
    y = generate(p, rng.standard_normal(2 * J), rng.standard_normal((2 * J, T)))
    one = analyse(y, p["alpha"])
    rej, bnd, ts = [], [], []
    for k in ctl.chunks():
        a = analyse(generate(p, rng.standard_normal((k, 2 * J)), rng.standard_normal((k, 2 * J, T))), p["alpha"])
        rej.append(a["reject"])
        bnd.append(a["boundary"])
        ts.append(a["t"])
    rej, bnd, ts = np.concatenate(rej), np.concatenate(bnd), np.concatenate(ts)
    fp = numfmt.fmt_param

    def fq(x):
        return numfmt.fmt_num(x, kind="probability")

    refs = {"power_t": power_t(p), "power_z": power_z_known(p), "p_boundary": p_boundary(p),
            "design_effect": design_effect(p)}
    r = _blank()
    r.reps_completed = int(len(rej))
    df = 2 * J - 2
    r.one_sample = {"y": y.tolist(), "cluster_means": y.mean(axis=1).tolist(), "estimate": float(one["estimate"]),
                    "se": float(one["se"]), "t": float(one["t"]), "df": df, "p": float(one["p"]),
                    "rejected": bool(one["reject"]), "boundary": bool(one["boundary"]),
                    "tau2_reml": float(one["tau2_reml"]), "msb": float(one["msb"]), "msw": float(one["msw"])}
    pw, bd = _q(rej), _q(bnd)
    what = "Type I error" if p["effect"] == 0 else "power"
    r.empirical = {"power": pw, "boundary_share": bd}
    r.labels = {
        "power": f"simulated {what} (rejection rate of the cluster-level t test, df {df}); 95 % {pw['method']} "
                 f"interval {fq(pw['lo'])} to {fq(pw['hi'])}",
        "boundary_share": f"share of trials whose REML cluster variance is 0 (boundary); 95 % {bd['method']} interval "
                          f"{fq(bd['lo'])} to {fq(bd['hi'])}",
        "power_t": f"exact {what} of the cluster-level t test (df {df})",
        "power_z_known": f"known-variance z / design-effect normal approximation ({what}; not the planned test)",
        "p_boundary": "probability of a boundary (singular) REML fit",
        "design_effect": "design effect 1 + (T - 1) ICC",
        "estimate": "one trial: difference of arm means (treatment - control)", "se": "one trial: SE of the difference",
        "t": "one trial: t statistic", "df": "one trial: df", "p": "one trial: two-sided p",
        "tau2_reml": "one trial: REML cluster variance (0 = boundary)", "msb": "one trial: between-cluster mean square",
        "msw": "one trial: within-cluster mean square"}
    r.reference = {
        "power_t": {"value": refs["power_t"], "kind": "analytic (noncentral t, exact for this test)"},
        "power_z_known": {"value": refs["power_z"], "kind": "analytic normal approximation with the true variances"},
        "p_boundary": {"value": refs["p_boundary"], "kind": "analytic P(F(2J - 2, 2J(T - 1)) <= 1 / (1 + T ICC / "
                                                             "(1 - ICC)))"},
        "design_effect": {"value": refs["design_effect"], "kind": "analytic"}}
    r.notes = notes(p, pw, bd, refs)
    q = float(stats.t.ppf(1 - p["alpha"] / 2, df))
    lay = [_hist(ts, label="t statistic of the cluster-level test in the simulated trials"),
           _vline(q, "critical value", "critical"), _vline(-q, "critical value", "critical")]
    r.payload = _payload(f"Cluster-level t statistics of {len(ts)} simulated trials (J = {J} per arm, T = {T}, "
                         f"ICC = {fp(p['icc'])}, effect = {fp(p['effect'])})", "t statistic (df " + str(df) + ")",
                         lay, f"Rejected in {pw['count']} of {pw['reps']} simulated trials: {what} "
                              f"{fq(pw['estimate'])} (95 % interval {fq(pw['lo'])} to {fq(pw['hi'])}); exact "
                              f"{fq(refs['power_t'])}.")
    return r


def register(catalog: dict, runners: dict, checks: dict, budget: dict) -> None:
    if SIM_ID in catalog or SIM_ID in runners:
        raise ValueError(f"{SIM_ID} registered twice")
    catalog[SIM_ID] = spec()
    runners[SIM_ID] = run
    checks[SIM_ID] = cross_checks
    budget[SIM_ID] = draws
