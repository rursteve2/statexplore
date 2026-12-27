"""v170/cfa (group B): CFA estimation, fit reporting and admissibility on top of the SEM foundation.

Registered at import by engine.py (one delimited line):
* output blocks fit_full, admissibility, rsquare, residuals, implied, std_solution (fit_blocks.py) and modindices
  (modindex.py; exploratory prompts only);
* a structure check (WLSMV parameterization) and a dataset check (mixed ordered / continuous indicators refused);
* the post-fit hook `enrich`: contract fields `specification`, `assumptions`, `fit_report`, `admissibility`,
  `ordinal` (WLSMV), `exploration` (EFA -> CFA copies) — and the status is lowered to WARNING with an explanation
  whenever the solution is not interpretable (non-convergence, under-identification, inadmissible estimates);
* result tables built from those contract fields.

Nothing here changes a model or the data: a model is fitted exactly as specified; modifications need modindex.apply.
"""
from __future__ import annotations

import math
from typing import Any

from ...core.schema import Status, Table
from . import binding as B
from . import numerics as N
from . import engine as E
from . import fit_blocks as FB
from . import model as M
from . import robust_wls as RW
from .estimators import optimizer_note
from .refusals import SemRefused, declare

for _rid, _reason, _alt in (
    ("sem.cfa.mixed_indicators", "ordered and continuous observed variables cannot be combined in one model in this "
     "version (mixed-type routes are not qualified)", "declare every model variable ordered (WLSMV), or analyse the "
     "ordered items explicitly as continuous (ML / MLR) by listing them in 'treat as continuous'"),
    ("sem.cfa.se_unreliable", "the standard errors of this solution are not usable: the covariance matrix of the "
     "estimates (under MLR the robust sandwich matrix) is singular or undefined; the point estimates and the "
     "identification are not affected", "use ML (model-based standard errors) or bootstrap intervals, or more / more "
     "varied cases; the standard errors, z / p values and confidence intervals are withheld"),
    ("sem.cfa.bad_parameterization", "the parameterization must be 'delta' or 'theta' and applies only to ordered "
     "indicators with WLSMV", "use delta (default) or theta with WLSMV and ordered indicators"),
):
    declare(_rid, _reason, _alt)

ESTIMATOR_TEXT = {
    "ML": {"distribution": "multivariate normal indicators (normal-theory ML); standard errors from the observed "
                           "information (Hessian); the chi-square test assumes multivariate normality",
           "tests": "standard (normal-theory) chi-square only; no scaled or robust variants are computed"},
    "MLR": {"distribution": "ML point estimates (normal likelihood) with Huber-White robust standard errors "
                            "(observed-information bread) and a Yuan-Bentler (Mplus variant) scaled test: robust to "
                            "non-normality of the indicators, still assumes a correctly specified covariance "
                            "structure and independent rows",
            "tests": "standard and scaled (Yuan-Bentler) chi-square; CFI / TLI / RMSEA in standard, scaled and "
                     "robust (Brosseau-Liard / Savalei) variants"},
    "WLSMV": {"distribution": "ordered indicators as thresholds of normal latent responses (probit link); "
                              "polychoric (tetrachoric for binary) correlations; diagonally weighted least squares "
                              "with robust standard errors and a mean- and variance-adjusted (scaled-shifted) test",
              "tests": "standard DWLS chi-square and scaled-shifted chi-square; no likelihood"},
}
MISSING_TEXT = {
    "listwise": "complete cases on every model variable (listwise deletion): valid if the data are missing completely "
                "at random (MCAR); cases with any missing model value are excluded and counted below",
    "fiml": "full-information ML (lavaan missing = \"ml\"): every case with at least one observed model variable "
            "contributes (lavaan's rule; a case whose predictors are observed but whose outcomes are all missing is "
            "kept and counted below); valid under missing at random (MAR) given the model variables and multivariate "
            "normality; cases with a missing exogenous observed predictor are excluded (fixed.x) and counted below",
}


# ---- model checks -----------------------------------------------------------------------------------------------------

def _check_parameterization(m: M.SemModel) -> None:
    o = m.options
    par = getattr(o, "parameterization", "delta")
    if par not in ("delta", "theta"):
        raise SemRefused("sem.cfa.bad_parameterization", repr(par))
    if par != "delta" and (o.estimator != "WLSMV" or not o.ordered):
        raise SemRefused("sem.cfa.bad_parameterization", f"{par} with estimator {o.estimator}"
                         + ("" if o.ordered else " and no ordered indicators"))


def _check_iter_max(m: M.SemModel) -> None:
    it = getattr(m.options, "iter_max", None)
    if it is not None and (isinstance(it, bool) or not isinstance(it, int) or not 1 <= it <= 100000):
        raise SemRefused("sem.options.unsupported", f"iteration limit {it!r} (a whole number 1..100000)")


def _check_mixed(m: M.SemModel, ds: Any) -> None:
    o = m.options
    if not o.ordered:
        return
    cont = [n for n in m.observed() if n not in o.ordered]
    if cont:
        raise SemRefused("sem.cfa.mixed_indicators", "continuous: " + ", ".join(cont) + "; ordered: "
                         + ", ".join(o.ordered))


M.STRUCTURE_CHECKS += [_check_parameterization, _check_iter_max]
B.DATASET_CHECKS.append(_check_mixed)


# ---- blocks -----------------------------------------------------------------------------------------------------------

def _is_cat(m: M.SemModel) -> bool:
    return bool(m.options.ordered)


for _blk in (E.OutputBlock("fit_full", FB.fit_full_r, FB.fit_full_parse),
             E.OutputBlock("admissibility", FB.admissibility_r, FB.admissibility_parse),
             E.OutputBlock("rsquare", FB.rsquare_r, FB.rsquare_parse),
             E.OutputBlock("residuals", FB.residuals_r, FB.residuals_parse),
             E.OutputBlock("implied", FB.implied_r, FB.implied_parse),
             E.OutputBlock("std_solution", FB.std_r, FB.std_parse)):
    E.register_block(_blk)

from . import modindex as _modindex  # noqa: E402,F401  (registers the exploratory modindices block)


# ---- specification ----------------------------------------------------------------------------------------------------

def specification(b: B.Binding) -> dict[str, Any]:
    """What the model says, in the user's names: form, scaling, markers, cross-loadings, residual covariances,
    fixed / free / equality-constrained parameters, means and intercepts."""
    m, o = b.model, b.model.options
    lat = m.latents()
    obs = set(m.observed())
    loads: dict[str, list[M.Param]] = {f: [p for p in m.params if p.op == "=~" and p.lhs == f] for f in lat}
    higher = [f for f in lat if any(p.rhs in lat for p in loads[f])]
    first = [f for f in lat if f not in higher]
    ind_of: dict[str, list[str]] = {}
    for p in m.params:
        if p.op == "=~" and p.rhs in obs:
            ind_of.setdefault(p.rhs, []).append(p.lhs)
    cross = [{"indicator": i, "factors": fs} for i, fs in ind_of.items() if len(fs) > 1]
    rescov = [{"lhs": p.lhs, "rhs": p.rhs} for p in m.params if p.op == "~~" and p.lhs != p.rhs
              and p.lhs in obs and p.rhs in obs]
    regress = [p for p in m.params if p.op == "~"]
    lv_cov = [p for p in m.params if p.op == "~~" and p.lhs != p.rhs and p.lhs in lat and p.rhs in lat]
    if regress:
        form = "structural (latent / observed regressions)"
    elif higher:
        form = "second-order (higher-order) CFA"
    elif len(first) == 1:
        form = "one-factor CFA"
    else:
        form = "correlated-factor CFA" if not any(_fixed_zero(p) for p in lv_cov) else \
            "multi-factor CFA (some factor covariances fixed)"
    scaling = []
    for f in lat:
        ps = loads[f]
        if o.std_lv:
            scaling.append({"factor": f, "rule": "unit variance (factor variance fixed to 1; all loadings free)"})
        else:
            fixed = [p for p in ps if p.value is not None and all(v is not None for v in p.value)]
            mk = fixed[0] if fixed else (ps[0] if ps and ps[0].value is None else None)
            scaling.append({"factor": f, "rule": "marker indicator", "marker": mk.rhs if mk else None,
                            "marker_value": (mk.value[0] if mk and mk.value else 1.0) if mk else None})
    fixed_p = [{"parameter": p.text(), "value": list(p.value)} for p in m.params
               if p.value is not None and all(v is not None for v in p.value)]
    freed = [p.text() for p in m.params if p.value is not None and any(v is None for v in p.value)]
    eq: dict[str, list[str]] = {}
    for p in m.params:
        for lab in p.label or ():                    # a label used more than once = an equality constraint
            eq.setdefault(lab, []).append(p.text())
    equal = [{"label": k, "parameters": sorted(set(v)), "occurrences": len(v)} for k, v in eq.items() if len(v) > 1]
    means = [p.text() for p in m.params if p.op == "~1"]
    return {"form": form, "factors": lat, "first_order": first, "higher_order": higher,
            "indicators": {f: [p.rhs for p in loads[f]] for f in lat}, "scaling": scaling,
            "cross_loadings": cross, "residual_covariances": rescov,
            "factor_covariances": [{"lhs": p.lhs, "rhs": p.rhs, "fixed": p.value} for p in lv_cov],
            "fixed_parameters": fixed_p, "explicitly_freed": freed, "equality_labels": equal,
            "constraints": [f"{c.lhs} {c.op} {c.rhs}" for c in m.constraints],
            "defined": [f"{d.name} := {d.expr}" for d in m.defined],
            "group_equal": list(o.group_equal), "group_partial": list(o.group_partial),
            "means": {"explicit": means,
                      "rule": "mean structure modelled (meanstructure = TRUE): observed intercepts free"
                              + (" (thresholds for ordered items)" if o.ordered else "")
                              + "; latent means fixed to 0" + (" in the first group (freed in later groups only by "
                                                                "intercept equality)" if o.group else "")}}


def _fixed_zero(p: M.Param) -> bool:
    return p.value is not None and all(v == 0 for v in p.value)


# ---- fit report -------------------------------------------------------------------------------------------------------

def _num(x: Any) -> float | None:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def fit_report(c: dict[str, Any], est: str) -> dict[str, Any]:
    ff = (c.get("blocks") or {}).get("fit_full") or {}
    fm = ff.get("measures") or {}
    g = lambda k: _num(fm.get(k))  # noqa: E731
    df = g("df")
    rep: dict[str, Any] = {"estimator": est, "df": df, "npar": g("npar"), "ntotal": ff.get("ntotal"),
                           "tests_text": ESTIMATOR_TEXT.get(est, {}).get("tests", ""), "unavailable": []}
    tests = [{"variant": "standard", "label": "ML chi-square (normal theory)" if est != "WLSMV" else
              "DWLS chi-square (unadjusted; not for inference)", "chisq": g("chisq"), "df": df,
              "pvalue": g("pvalue")}]
    shift = next((t.get("shift") for t in ff.get("tests") or [] if t.get("test") == "scaled.shifted"), None)
    if est == "MLR":
        tests.append({"variant": "scaled", "label": "Yuan-Bentler scaled chi-square (Mplus variant)",
                      "chisq": g("chisq.scaled"), "df": g("df.scaled"), "pvalue": g("pvalue.scaled"),
                      "scaling_factor": g("chisq.scaling.factor")})
    elif est == "WLSMV":
        tests.append({"variant": "scaled", "label": "scaled-shifted chi-square (mean- and variance-adjusted)",
                      "chisq": g("chisq.scaled"), "df": g("df.scaled"), "pvalue": g("pvalue.scaled"),
                      "scaling_factor": g("chisq.scaling.factor"), "shift": _num(shift)})
    rep["tests"] = tests
    rep["baseline"] = {"standard": {"chisq": g("baseline.chisq"), "df": g("baseline.df"),
                                    "pvalue": g("baseline.pvalue")}}
    if est in ("MLR", "WLSMV"):
        rep["baseline"]["scaled"] = {"chisq": g("baseline.chisq.scaled"), "df": g("baseline.df.scaled"),
                                     "pvalue": g("baseline.pvalue.scaled"),
                                     "scaling_factor": g("baseline.chisq.scaling.factor")}
    idx = {"standard": {"cfi": g("cfi"), "tli": g("tli"), "rmsea": g("rmsea"), "rmsea_ci_lower": g("rmsea.ci.lower"),
                        "rmsea_ci_upper": g("rmsea.ci.upper"), "rmsea_pvalue": g("rmsea.pvalue"),
                        "srmr": g("srmr")}}
    if est in ("MLR", "WLSMV"):
        for v in ("scaled", "robust"):
            idx[v] = {"cfi": g(f"cfi.{v}"), "tli": g(f"tli.{v}"), "rmsea": g(f"rmsea.{v}"),
                      "rmsea_ci_lower": g(f"rmsea.ci.lower.{v}"), "rmsea_ci_upper": g(f"rmsea.ci.upper.{v}"),
                      "rmsea_pvalue": g(f"rmsea.pvalue.{v}")}
    rep["indices"] = idx
    rep["index_variants"] = {
        "standard": "computed from the standard chi-square" + (" (normal theory)" if est != "WLSMV" else
                                                                " (DWLS; descriptive)"),
        "scaled": "the standard formulas applied to the scaled test statistics (naive scaled indices)",
        "robust": "population-corrected robust indices (Brosseau-Liard & Savalei 2014; Savalei 2018 for WLSMV); "
                  "R-replay verified only, no independent reference"}
    # likelihood criteria
    if est in ("ML", "MLR"):
        rep["likelihood"] = {"valid": True, "loglik": g("logl"), "loglik_unrestricted": g("unrestricted.logl"),
                             "aic": g("aic"), "bic": g("bic"), "sabic": g("bic2"),
                             "note": "normal-theory likelihood" + (" (FIML)" if c["options"].get("missing") == "fiml"
                                                                    else "") + (": with MLR the criteria are the ML "
                                                                                "ones (not robust)" if est == "MLR"
                                                                                else "")}
    else:
        rep["likelihood"] = {"valid": False, "reason": "WLSMV is a least-squares estimator: there is no likelihood, "
                                                       "so loglik, AIC and BIC are not defined"}
        rep["unavailable"].append({"quantity": "loglik / AIC / BIC", "reason": rep["likelihood"]["reason"]})
    if est == "ML":
        rep["unavailable"].append({"quantity": "scaled / robust test and indices",
                                   "reason": "not computed under ML (normal theory); choose MLR for a scaled test "
                                             "and robust standard errors"})
    if est == "WLSMV":
        rep["unavailable"].append({"quantity": "SRMR (Bentler, covariance)", "reason": "ordered indicators: SRMR "
                                   "is computed on the polychoric correlation residuals"})
    withheld = ff.get("withheld") or {}                      # v1.7.1 NUM-1: listed with their own reason
    rep["unavailable"] += [{"quantity": k.replace(".robust", " (robust)"), "reason": why} for k, why in withheld.items()]
    for v, d in idx.items():
        for k, val in d.items():
            if val is None and f"{k}.{v}" not in withheld:
                rep["unavailable"].append({"quantity": f"{k} ({v})", "reason": _why_missing(k, df, est)})
    rep["zero_df"] = df == 0
    if df is not None and df < 0:
        rep["judgment"] = None
        rep["judgment_note"] = f"df = {df:g} < 0: the model is not identified; no fit statistic can be interpreted"
    elif df == 0:
        rep["judgment"] = None
        rep["judgment_note"] = ("df = 0: the model is just identified (saturated); it reproduces the observed "
                                "moments exactly, so chi-square, CFI, TLI, RMSEA and SRMR cannot evaluate its fit. "
                                "No fit judgment is given.")
    else:
        rep["judgment"] = "descriptive"
        rep["judgment_note"] = ("Fit statistics are descriptive: no universal cutoffs; a good fit does not prove "
                                "the model, and several models can fit equally well.")
    return rep


def _why_missing(k: str, df: float | None, est: str) -> str:
    if df == 0:
        return "df = 0 (saturated model): the index is undefined"
    if k.startswith("rmsea_ci") or k == "rmsea_pvalue":
        return "not returned by lavaan for this variant"
    return f"not defined or not returned by lavaan for {est} with these data"


# ---- admissibility ----------------------------------------------------------------------------------------------------

HEYWOOD_TEXT = ("A negative residual variance (Heywood case) means the model implies that the factor(s) explain more "
                "than 100 % of that indicator's variance. Possible sources: sampling fluctuation around a true value near "
                "0, a misspecified model, too few indicators per factor, very high loadings, outliers or a small "
                "sample. The solution is inadmissible: do not interpret its estimates or fit; the variance is never "
                "fixed or bounded automatically. Re-examine the model and data.")
UNIDENT_TEXT = ("The model is not identified: {why}. Its parameters have no unique values, so neither the estimates "
                "nor the fit can be interpreted. Add indicators (at least three per factor, or two per factor with "
                "correlated factors), fix a scale for every factor, or remove free parameters.")


UNCHECKED_TEXT = ("Whether the model is identified could not be checked: the information matrix of this fit is not available. The "
                  "solution is not presented as interpretable.")


NONCONV_TEXT = ("The estimation did not converge: the estimates are not a solution of the model and are not "
                 "interpretable. Check the specification, scaling and starting values; nothing was changed "
                 "automatically.")


INFINITE_TEXT = ("No finite solution was found: the loadings of {items} grow without limit (largest estimate {est:.3g}), because "
                 "the data fit best with no residual variance for them (a Heywood case, seen under the theta "
                 "parameterization). Where the optimizer stopped is arbitrary; the estimates and their standard errors "
                 "are not interpretable. Check the item(s), the number of indicators and the sample size; the delta "
                 "parameterization shows the negative residual variance.")


ACTIVE_TOL = 1e-4            # NUMERICAL_PROTOCOL_CONSTRAINTS.md: slack in units of the parameters' own scale


def active_inequalities(c: dict[str, Any], b: B.Binding) -> list[dict[str, Any]]:
    """v1.7.1 R3-1: the model's inequalities that hold with (scale-free) zero slack, or are violated, at the solution. Judged
    from the estimates, not from the engine's SE output. An inequality that cannot be evaluated counts as active."""
    from .mediation import evaluate

    ineq = [x for x in b.model.constraints if x.op != "=="]
    if not ineq:
        return []
    params, blocks = c.get("parameters") or [], c.get("blocks") or {}
    sd: dict[tuple[str, int], float] = {}
    lv = (blocks.get("admissibility") or {}).get("cov_lv") or []
    for mats in ([x.get("cov") for x in blocks.get("implied") or [] if isinstance(x, dict)]
                 if isinstance(blocks.get("implied"), list) else [], lv):
        for g, mx in enumerate(mats, 1):
            for i, n in enumerate((mx or {}).get("rnames") or []):
                v = mx["rows"][i][i]
                if isinstance(v, (int, float)) and v > 0:
                    sd[(n, g)] = math.sqrt(v)
    val: dict[str, float] = {}
    unit: dict[str, float] = {}
    for p in params:
        if p.get("label") and p["op"] in ("=~", "~", "~~", "~1") and isinstance(p.get("est"), (int, float)):
            g, one = int(p.get("group") or 1) or 1, 1.0
            sl, sr = sd.get((p["lhs"], g), one), sd.get((p.get("rhs") or "", g), one)
            u = {"=~": sr / sl, "~": sl / sr, "~~": sl * sr, "~1": sl}[p["op"]]
            val[p["label"]], unit[p["label"]] = float(p["est"]), max(u, unit.get(p["label"], 0.0))
    defs = [(d.name, d.expr) for d in b.model.defined]

    def slack(x: Any, v: dict[str, float]) -> float:
        env = dict(v)
        for n, e in defs:
            env[n] = evaluate(e, env)
        d = evaluate(x.lhs, env) - evaluate(x.rhs, env)
        return d if x.op == ">" else -d

    out = []
    for x in ineq:
        text = f"{x.lhs} {x.op} {x.rhs}"
        try:
            s0 = slack(x, val)
            scale = sum(abs(slack(x, {**val, n: val[n] + 1e-6 * u}) - slack(x, {**val, n: val[n] - 1e-6 * u})) / 2e-6
                        for n, u in unit.items())
            if not (s0 > ACTIVE_TOL * scale):
                out.append({"constraint": text, "slack": s0, "unit": scale})
        except (ArithmeticError, KeyError, SemRefused):
            out.append({"constraint": text, "slack": None, "unit": None})
    return out


def _no_finite_solution(params: list[dict[str, Any]], b: B.Binding, parameterization: Any) -> list[str]:
    """v1.7.1 R2-5: ordered items whose standardized loading is 1 to 4 decimals under theta (residual share < 1e-4)."""
    if parameterization != "theta":
        return []
    return sorted({p["rhs"] for p in params if p["op"] == "=~" and p["rhs"] in b.model.options.ordered and isinstance(
        p.get("std_all"), (int, float)) and abs(p["std_all"]) > 0.99995})


def admissibility(c: dict[str, Any], b: B.Binding) -> dict[str, Any]:
    blk = (c.get("blocks") or {}).get("admissibility") or {}
    conv = c.get("convergence") or {}
    params = c.get("parameters") or []
    lat = set(b.model.latents())
    checks: list[dict[str, Any]] = []
    explain: list[str] = []

    def add(name: str, ok: bool | None, detail: str) -> None:
        checks.append({"check": name, "ok": ok, "detail": detail})

    if not blk or "error" in blk:          # fail closed: an unchecked solution is never presented as interpretable
        err = blk.get("error") if isinstance(blk, dict) else "no admissibility output"
        converged = bool(conv.get("converged"))
        add("convergence", converged, f"converged after {conv.get('iterations')} iterations" if converged else
            "the optimizer did not converge")
        add("admissibility checks", False, f"could not be computed: {err}")
        expl = ([] if converged else [NONCONV_TEXT]) + [
            f"The admissibility checks could not be computed ({err}); the solution is not presented as "
            f"interpretable."]
        return {"converged": converged, "identified": None, "admissible": None, "interpretable": False,
                "checks": checks, "explanations": expl, "reasons": list(expl), "negative_residual_variances": [],
                "negative_latent_variances": [], "factor_correlations_out_of_range": [], "information_rank": None,
                "information_dim": None, "information_min_eigenvalue": None, "df": (c.get("fit") or {}).get("df")}

    converged = bool(conv.get("converged"))
    add("convergence", converged, f"converged after {conv.get('iterations')} iterations" if converged else
        "the optimizer did not converge")
    if not converged:
        explain.append(NONCONV_TEXT)
    df = blk.get("df")
    if df is None:
        df = (c.get("fit") or {}).get("df")
    df_ok = df is not None and df >= 0
    add("degrees of freedom", df_ok, f"df = {df}" + ("" if df_ok else " (< 0: more free parameters than moments)"))
    ev = [x for x in blk.get("info_eigen") or [] if isinstance(x, (int, float))]
    neq = blk.get("n_eq_constraints") or 0
    dim = blk.get("info_dim")
    vc_ok = bool(blk.get("vcov_ok"))
    info = information_check(blk)
    rank = info["rank"]
    if info["basis"] == "raw":                 # older payload without the equilibrated spectra (fallback)
        tol = max(abs(x) for x in ev) * max(len(ev), 1) * 2.220446049250313e-16 * 1e3 if ev else 0.0
        rank = sum(1 for x in ev if x > tol) if ev else None
        info["full_rank"] = rank is not None and dim is not None and rank >= dim - int(neq)
        info["rank"] = rank
        info["detail"] = ((f"rank {rank} of {dim}" + (f" ({neq} equality constraints)" if neq else "")
                           if rank is not None else "not available") + (f"; smallest eigenvalue {min(ev):.3g}"
                                                                        if ev else ""))
    separate_se = "vcov_finite" in blk          # v170/fix2 (re-review F-13): the SE check is its own check
    # re-review 2 F-16: a full-rank analytic expected information means the model IS identified; a failing observed
    # (numerically differentiated) information beside it is a numerical-conditioning problem, not non-identification
    numeric_bad = separate_se and info["basis"] == "expected" and info["full_rank"] and info["near_singular"]
    if separate_se:
        info_ok = info["full_rank"] and not info["near_singular"]
        add("information matrix", info_ok, info["detail"] + ("; identified (the expected information has full rank); "
                                                             "numerical problem in the observed information"
                                                             if numeric_bad else ""))
        if numeric_bad:
            info_ok = True
    else:                                       # older payload: the inherited combined check
        info_ok = vc_ok and info["full_rank"] and not info["near_singular"]
        add("information matrix", info_ok, info["detail"] + ("; standard errors computed" if vc_ok else
                                                             "; the variance-covariance matrix of the estimates "
                                                             "could not be computed (singular information)"))
    # v1.8.0 (review P3-2): without any spectrum nothing is known about identification: neither passed nor "singular"
    unknown = info["basis"] == "raw" and (rank is None or dim is None)
    identified = None if unknown and df_ok else df_ok and info_ok
    if identified is None:
        explain.append(UNCHECKED_TEXT)
    se = se_check(blk, vc_ok, c) if separate_se else {"ok": True, "reason": ""}
    sol = N.verdict(blk.get("solution"))        # v171/pre: verified for this fit, without reference to units
    if sol is not None:
        add("solution at the maximum", sol["stationary"], f"distance {sol['distance_se']:.2g} standard errors (limit "
            f"{sol['limit_se']:g})" if sol["distance_se"] is not None else sol["reason"])
        if se["ok"] and sol["stationary"] and not sol["accurate_hessian"]:
            why = (f"the numerical differentiation of the likelihood is not accurate (relative asymmetry of the Hessian "
                   f"{sol['asymmetry']:.2g})" if sol["asymmetry"] is not None else "the Hessian could not be computed")
            se = {"ok": False, "ratio": se.get("ratio"), "detail": "FAILED: " + why, "reason": SE_TEXT.format(
                why=why, robust="", alt="Re-examine the model and data.")}
    if converged and sol is not None and not sol["stationary"]:
        # nothing about identification, numerics or standard errors can be concluded away from the maximum
        identified = None
        explain.append(NOT_AT_MAXIMUM.format(why=sol["reason"]))
        numeric_bad = False
    active = active_inequalities(c, b) if converged else []
    if active:                                  # v1.7.1 R3-1: whatever the engine printed for this solution
        why = ("the inequality constraint " if len(active) == 1 else "the inequality constraints ") + ", ".join(
            x["constraint"] for x in active) + (" is" if len(active) == 1 else " are") + (
            " active: the solution lies on the boundary that the constraint sets, where the usual standard errors, "
            "intervals and tests are not valid")
        se = {"ok": False, "ratio": se.get("ratio"), "detail": "FAILED: " + why, "reason": SE_TEXT.format(
            why=why, robust=" and the model test", alt="Compare with the model without the constraint.")}
    if separate_se or active:
        add("standard errors", se["ok"], se["detail"])
    if identified is False:
        why = []
        if not df_ok:
            why.append(f"df = {df} is negative (more free parameters than observed moments)")
        if not ((vc_ok or separate_se) and info["full_rank"]):
            why.append("the information matrix is singular (rank deficient): at least one parameter (combination) "
                       "is not determined by the data (" + ("structural" if info["basis"] == "expected" and
                                                            not info["full_rank"] else "empirical") +
                       " under-identification)")
        elif info["near_singular"]:
            why.append(info["near_reason"])
        far = _no_finite_solution(params, b, (c.get("lavaan_options") or {}).get("parameterization")) if df_ok else []
        explain.append(INFINITE_TEXT.format(items=", ".join(far), est=max(abs(p["est"]) for p in params if isinstance(
            p.get("est"), (int, float)))) if far else UNIDENT_TEXT.format(why="; ".join(why)))
    # variances
    neg_res, neg_lv = [], []
    for p in params:
        if p["op"] == "~~" and p["lhs"] == p["rhs"] and isinstance(p.get("est"), (int, float)) and p["est"] < 0:
            (neg_lv if p["lhs"] in lat else neg_res).append({"variable": p["lhs"], "group": p.get("group_label", ""),
                                                             "est": p["est"]})
    for th in blk.get("theta") or []:                 # ordered (delta): residual variances are not parameters
        if th:
            for i, n in enumerate(th["rnames"]):
                v = th["rows"][i][i]
                if isinstance(v, (int, float)) and v < 0 and not any(x["variable"] == n for x in neg_res):
                    neg_res.append({"variable": n, "group": "", "est": v})
    add("residual variances", not neg_res, "all non-negative" if not neg_res else "negative: " + ", ".join(
        f"{x['variable']}{' (' + x['group'] + ')' if x['group'] else ''} = {x['est']:.4g}" for x in neg_res))
    if neg_res:
        explain.append(HEYWOOD_TEXT)
    add("latent variances", not neg_lv, "all non-negative" if not neg_lv else "negative: " + ", ".join(
        f"{x['variable']} = {x['est']:.4g}" for x in neg_lv))
    if neg_lv:
        explain.append("A negative latent (co)variance matrix entry on the diagonal: the factor has no admissible "
                       "variance; the solution is inadmissible.")
    bad_r = []
    for g, cr in enumerate(blk.get("cor_lv") or [], 1):
        if not cr:
            continue
        for i, a in enumerate(cr["rnames"]):
            for j in range(i):
                r = cr["rows"][i][j]
                if isinstance(r, (int, float)) and abs(r) >= 1.0:
                    bad_r.append({"lhs": a, "rhs": cr["cnames"][j], "group": g, "r": r})
    add("factor correlations", not bad_r, "all |r| < 1" if not bad_r else "|r| >= 1: " + ", ".join(
        f"{x['lhs']}-{x['rhs']} = {x['r']:.4g}" for x in bad_r))
    if bad_r:
        explain.append("A factor correlation of magnitude 1 or more is impossible for distinct factors (the latent "
                       "covariance matrix is not positive definite): the factors are not distinguishable or the "
                       "model is misspecified. Inadmissible.")
    pd_bad = []
    for name, mats in (("theta", blk.get("theta") or []), ("latent covariance", blk.get("cov_lv") or [])):
        for g, mx in enumerate(mats, 1):
            ev_ = _eig_min(mx)
            if ev_ is not None and ev_ < -1e-10:
                pd_bad.append(f"{name} (group {g}) smallest eigenvalue {ev_:.3g}")
    add("positive definiteness", not pd_bad, "residual and latent covariance matrices positive semi-definite" if
        not pd_bad else "; ".join(pd_bad))
    post = bool(conv.get("post_check"))
    add("lavaan post-check", post, "passed" if post else "failed (lavaan lavInspect(fit, 'post.check'))")
    admissible = not (neg_res or neg_lv or bad_r or pd_bad) and post
    if not post and admissible is False and not (neg_res or neg_lv or bad_r or pd_bad):
        explain.append("lavaan's post-estimation check failed: the solution is not admissible.")
    if numeric_bad and identified:
        explain.append(NUMERIC_TEXT.format(why=info["near_reason"].split(":")[0]))
    if identified and not se["ok"]:
        explain.append(se["reason"])
    interpretable = bool(converged and identified and admissible and se["ok"] and not numeric_bad)
    return {"standard_errors_usable": se["ok"], "standard_errors_reason": se["reason"] if not se["ok"] else "","converged": converged, "identified": identified, "admissible": admissible,
            "active_inequalities": active, "interpretable": interpretable, "checks": checks, "explanations": explain, "reasons": list(explain),
            "negative_residual_variances": neg_res, "negative_latent_variances": neg_lv,
            "factor_correlations_out_of_range": bad_r, "information_rank": rank,
            "information_dim": info["dim"] if info["basis"] != "raw" else dim,
            "information_min_eigenvalue": min(ev) if ev else None, "information": info, "df": df}


# v170/fix2 (review F-1): identification on a scale-free criterion, the same for every scaling and estimator.
# Both information matrices come equilibrated (D^-1/2 I D^-1/2) and projected onto the equality-constraint null space
# (fit_blocks.admissibility_r), so their eigenvalue ratios do not depend on the units of the parameters.
# * structural: the analytic EXPECTED information is exactly singular for a model that is not (locally) identified at
#   any parameter value; an eigenvalue below RANK_TOL x the largest is a rank deficit (the oracle's B06 criterion).
# * numerical: the OBSERVED information is lavaan's numerically differentiated Hessian (relative accuracy about
#   sqrt(machine eps)); an eigenvalue below NEAR_TOL x the largest cannot be told from 0, so the estimates are not
#   determined by the data (near-singular -> not interpretable, with the reason).
RANK_TOL = 1e-9
NEAR_TOL = 2.220446049250313e-16 ** 0.5


def information_check(blk: dict[str, Any]) -> dict[str, Any]:
    exp, obs = blk.get("info_expected_eq"), blk.get("info_observed_eq")
    out: dict[str, Any] = {"basis": "raw", "rank": None, "dim": None, "full_rank": False, "near_singular": False,
                           "near_reason": "", "rank_tol": RANK_TOL, "near_tol": NEAR_TOL, "expected_ratio": None,
                           "observed_ratio": None, "detail": "not available"}
    parts = []

    def spec(e: Any) -> tuple[list[float], int, Any] | None:
        if not isinstance(e, dict):
            return None
        return [float(x) for x in e.get("eigen") or []], int(e.get("nonpositive_diagonal") or 0), e.get("dim")

    se, so = spec(exp), spec(obs)
    base = se if se is not None and (se[0] or se[1]) else so if so is not None and (so[0] or so[1]) else None
    if base is not None:
        out["basis"] = "expected" if base is se else "observed"
        ev, nonpos, d = base
        out["dim"] = d if d is not None else len(ev)
        if nonpos:
            out["rank"], out["full_rank"] = None, False
            parts.append(f"{out['basis']} information: {nonpos} parameter(s) with no information (zero diagonal)")
        else:
            top = max(ev)
            out["rank"] = sum(1 for x in ev if x > RANK_TOL * top) if top > 0 else 0
            out["full_rank"] = top > 0 and out["rank"] == len(ev)
            out[f"{out['basis']}_ratio"] = min(ev) / top if top > 0 else None
            parts.append(f"rank {out['rank']} of {len(ev)} ({out['basis']} information, equilibrated"
                         + ("; equality constraints projected out" if (exp if base is se else obs).get("projected")
                            else "") + f"; smallest / largest eigenvalue {min(ev) / top:.3g})" if top > 0 else
                         f"{out['basis']} information is zero")
    if so is not None and (so[0] or so[1]):
        ev, nonpos, _d = so
        top = max(ev) if ev else 0.0
        ratio = min(ev) / top if ev and top > 0 else None
        out["observed_ratio"] = ratio
        if nonpos or ratio is None or ratio < NEAR_TOL:
            out["near_singular"] = True
            out["near_reason"] = ("the observed information matrix is " + (
                "not positive definite (a parameter with non-positive curvature)" if nonpos or ratio is None or
                ratio <= 0 else f"nearly singular (smallest / largest eigenvalue {ratio:.3g} < {NEAR_TOL:.2g}, "
                                "the accuracy of the numerically differentiated information)") +
                ": the estimates are not determined by the data (empirical under-identification); their standard "
                "errors are meaningless")
            if base is not so:
                parts.append(f"observed information: smallest / largest eigenvalue "
                             + (f"{ratio:.3g}" if ratio is not None else "undefined") + " (nearly singular)")
        elif base is not so:
            parts.append(f"observed information: smallest / largest eigenvalue {ratio:.3g}")
    if parts:
        out["detail"] = "; ".join(parts)
    return out


SE_TEXT = ("Standard errors unreliable [sem.cfa.se_unreliable]: {why}. The model is identified and the point estimates "
           "are not affected, but the standard errors, z / p values and confidence intervals{robust} cannot be used; "
           "they are withheld. {alt}")


NUMERIC_TEXT = ("Numerical problem: {why}, although the model is identified (the analytic expected information has "
                "full rank). The numerically differentiated information breaks down, typically because the variables' "
                "scales differ by many orders of magnitude or because a predictor's mean is very far from 0 compared "
                "with its standard deviation (e.g. a calendar year); standard errors and tests of this solution cannot "
                "be trusted. Rescale the variables (e.g. thousands instead of units, or standardize) or center the "
                "predictor, and refit; nothing was changed automatically.")


NOT_AT_MAXIMUM = ("The optimizer stopped at a point that is not the solution of the model: {why}. The estimates, the "
                  "chi-square and everything derived from them are wrong for this model and must not be used; this says "
                  "nothing about whether the model is right or identified. Check starting values and the units of the "
                  "variables, or simplify the model, and fit again.")

BASELINE_MEASURES = ("baseline.", "cfi", "tli", "nnfi", "rfi", "nfi", "pnfi", "ifi", "rni")
SE_KEYS = ("se", "z", "pvalue", "ci_lower", "ci_upper")


def _withhold_se(x: Any) -> None:
    """Set SE, z, p and CI to None in every dict (at any depth) that carries an 'se' key."""
    if isinstance(x, dict):
        if "se" in x:
            x.update({k: None for k in SE_KEYS if k in x})
        for v in x.values():
            if isinstance(v, (dict, list)):
                _withhold_se(v)
    elif isinstance(x, list):
        for v in x:
            _withhold_se(v)


def se_check(blk: dict[str, Any], vc_ok: bool, c: dict[str, Any]) -> dict[str, Any]:
    """v170/fix2 (re-review F-13): the covariance matrix of the estimates (the robust sandwich under MLR) must be
    finite with positive variances and not singular on the same scale-free rule as the information (equilibrated,
    constraint-projected; smallest / largest eigenvalue >= NEAR_TOL). Independent of identification."""
    se_kind = str(((c.get("lavaan_options") or {}).get("se")) or "")
    robust = se_kind.startswith("robust")
    e = blk.get("vcov_eq") if isinstance(blk.get("vcov_eq"), dict) else None
    why = ""
    ratio = None
    if not blk.get("vcov_finite") or e is None:
        why = "the covariance matrix of the estimates could not be computed (non-finite entries)"
    elif e.get("nonpositive_diagonal") or not vc_ok:
        why = (f"{e.get('nonpositive_diagonal') or 'some'} parameter(s) have a zero or undefined sampling variance")
    else:
        ev = [float(x) for x in e.get("eigen") or []]
        top = max(ev) if ev else 0.0
        ratio = min(ev) / top if ev and top > 0 else None
        if ratio is None or ratio < NEAR_TOL:
            why = ("the covariance matrix of the estimates is singular (equilibrated smallest / largest eigenvalue "
                   + (f"{ratio:.3g}" if ratio is not None else "undefined") + f" < {NEAR_TOL:.2g})")
    if not why:
        return {"ok": True, "reason": "", "ratio": ratio,
                "detail": f"{'robust (sandwich)' if robust else 'model-based'} covariance of the estimates: "
                          f"equilibrated smallest / largest eigenvalue {ratio:.3g}"}
    if robust:
        why += ("; under MLR this is the robust (sandwich) matrix: its middle part is estimated from the cases' "
                "score contributions and is rank deficient when the cases do not vary enough (e.g. fewer distinct "
                "cases than free parameters)")
    alt = ("Use ML (model-based standard errors) or bootstrap intervals, or more / more varied cases." if robust else
           "Re-examine the model and data.")
    return {"ok": False, "ratio": ratio, "detail": "FAILED: " + why,
            "reason": SE_TEXT.format(why=why, robust=" and the scaled (robust) test" if robust else "", alt=alt)}


def _eig_min(mx: dict[str, Any] | None) -> float | None:
    if not mx or not mx.get("rows"):
        return None
    import numpy as np

    a = np.array([[x if isinstance(x, (int, float)) else np.nan for x in r] for r in mx["rows"]], dtype=float)
    if a.size == 0 or not np.isfinite(a).all():
        return None
    d = np.sqrt(np.abs(np.diag(a)))                 # v171/pre: free of the variables' units (rounding of a large
    d[d == 0] = 1.0                                 # variance is not a negative eigenvalue of a small one)
    a = a / np.outer(d, d)
    return float(np.linalg.eigvalsh((a + a.T) / 2).min())


# ---- ordinal disclosure -----------------------------------------------------------------------------------------------

def ordinal_report(c: dict[str, Any], b: B.Binding) -> dict[str, Any]:
    o = b.model.options
    lo = c.get("lavaan_options") or {}
    items = []
    for n in o.ordered:
        labs = b.level_labels.get(n, [])
        th = [p for p in c.get("parameters") or [] if p["op"] == "|" and p["lhs"] == n]
        groups = sorted({p["group"] for p in th}) or [1]
        per_group = []
        for g in groups:
            tg = sorted((p for p in th if p["group"] == g), key=lambda p: int(str(p["rhs"]).lstrip("t") or 0))
            est = [p["est"] for p in tg]
            ordered_ok = all(isinstance(a, (int, float)) and isinstance(z, (int, float)) and a < z
                             for a, z in zip(est, est[1:]))
            per_group.append({"group": g, "group_label": tg[0]["group_label"] if tg else "",
                              "thresholds": [{"name": p["rhs"], "between": [labs[k], labs[k + 1]]
                                              if k + 1 < len(labs) else None, "est": p["est"], "se": p["se"]}
                                             for k, p in enumerate(tg)], "increasing": ordered_ok})
        items.append({"variable": n, "levels": labs, "n_levels": len(labs), "binary": len(labs) == 2,
                      "n_thresholds": max(len(labs) - 1, 0), "per_group": per_group})
    binary = [x["variable"] for x in items if x["binary"]]
    par = lo.get("parameterization") or getattr(o, "parameterization", "delta")
    return {"link": "probit", "parameterization": par,
            "parameterization_text": "delta: latent response variances fixed to 1 (residual variances implied, not "
                                     "estimated)" if par == "delta" else
            "theta: residual variances of the latent responses fixed to 1 (scale factors implied)",
            "correlations": "polychoric (tetrachoric for binary items), two-step (thresholds first)",
            "missing": "complete cases on every model variable (listwise); pairwise-present correlations are NOT "
                       "used, and FIML is not available for ordered indicators with this engine",
            "items": items, "binary": binary,
            "binary_text": ("binary items: one threshold each; correlations are tetrachoric; the 0/1 (or other) "
                            "codes are never recoded - the threshold refers to the boundary between the two "
                            "declared categories in their declared order") if binary else "",
            "thresholds_increasing": all(pg["increasing"] for x in items for pg in x["per_group"])}


# ---- post-fit hook ----------------------------------------------------------------------------------------------------

def assumptions(c: dict[str, Any], b: B.Binding) -> dict[str, Any]:
    o = b.model.options
    pre = c.get("preflight") or {}
    excl = [r for r in pre.get("reasons") or [] if "exogenous" in r or "listwise" in r or "endogenous" in r]
    return {"estimator": o.estimator, "distribution": ESTIMATOR_TEXT[o.estimator]["distribution"],
            "missing": o.missing, "missing_text": MISSING_TEXT[o.missing], "analysis_n": pre.get("analysis_n"),
            "imported_n": pre.get("imported_n"), "excluded": excl, "rule": pre.get("rule"),
            "exogenous_observed": b.model.exogenous_observed(),
            "treated_continuous": list(o.treat_continuous)}


def enrich(result: Any, c: dict[str, Any], ctx: Any) -> None:
    b = ctx.binding
    est = b.model.options.estimator
    c["specification"] = specification(b)
    c["assumptions"] = assumptions(c, b)
    sol = N.verdict(((c.get("blocks") or {}).get("admissibility") or {}).get("solution"))
    if sol is not None and not sol["baseline_ok"]:       # v171/pre: indices that compare with the independence model
        for d in (c.get("fit"), (c["blocks"].get("fit_full") or {}).get("measures")):
            for k in [k for k in d or {} if k.startswith(BASELINE_MEASURES)]:
                d[k] = None
        result.messages.append("CFI, TLI and the baseline chi-square are withheld: the independence model they compare "
                               "with could not be verified at its maximum.")
    c["fit_report"] = fit_report(c, est)
    if optimizer_note(b.model):                         # v1.7.1 R2-4
        c["optimizer_note"] = optimizer_note(b.model)
        result.messages.append(c["optimizer_note"])
    ad = admissibility(c, b)
    c["admissibility"] = ad
    if ad.get("standard_errors_usable") is False:      # v170/fix2 (re-review F-13): never shown as usable
        c["standard_errors_withheld"] = ad["standard_errors_reason"]
        _withhold_se(c.get("parameters") or [])
        for name, blk in (c.get("blocks") or {}).items():
            if name != "bootstrap":             # re-review 2 F-15: every block that carries delta-method SEs
                _withhold_se(blk)               # (defined effects, standardized solution, ...); bootstrap
                                                # percentile intervals do not use the covariance matrix
    if b.model.options.ordered:
        c["ordinal"] = ordinal_report(c, b)
        if not c["ordinal"]["thresholds_increasing"]:
            result.messages.append("Check: estimated thresholds are not strictly increasing for at least one item.")
    from .cfa_copy import exploration_check

    exp = exploration_check(b.model, c)
    if exp:
        c["exploration"] = exp
        if exp.get("warning"):
            result.messages.append(exp["warning"])
    if c.get("fit_unavailable"):                       # v171/pre: nothing to judge the fit with
        c["fit_report"]["judgment"] = None
        c["fit_report"]["judgment_note"] = c["fit_unavailable"] + "."
        c["fit_report"]["tests"], c["fit_report"]["baseline"] = [], {}
        c["fit_report"]["indices"], c["fit_report"]["unavailable"] = {}, [
            {"quantity": "chi-square, CFI, TLI, RMSEA, SRMR", "reason": "no saturated model"}]
    if not ad["interpretable"]:
        # review B P3-1: no fit judgment for a solution that is not interpretable
        c["fit_report"]["judgment"] = None
        c["fit_report"]["judgment_note"] = ("Not interpretable: the fit statistics of this solution are not "
                                            "evaluated (see Admissibility). " + " ".join(ad["explanations"]))
        if result.status is Status.OK:
            result.status = Status.WARNING
        result.messages.insert(0, "NOT INTERPRETABLE: " + " ".join(ad["explanations"] or
                                                                    ["the solution failed an admissibility check."]))
    note = c["fit_report"].get("judgment_note")
    if c["fit_report"].get("zero_df"):
        result.messages.append(note)


E.POST_FIT.append(enrich)


# ---- tables -----------------------------------------------------------------------------------------------------------

def _adm_table(c: dict[str, Any]) -> list[Table]:
    ad = c.get("admissibility")
    if not ad:
        return []
    rows = [[x["check"], "ok" if x["ok"] else "FAILED", x["detail"]] for x in ad["checks"]]
    from .stored_notices import reasons

    if reasons(c):                                           # v1.7.1: the stored verdict is known to be wrong
        return [Table("Admissibility", ["check", "result", "detail"], rows, notes="Solution: NOT interpretable. " + " ".join(
            reasons(c)))]
    verdict = "interpretable" if ad["interpretable"] else "NOT interpretable"
    return [Table("Admissibility", ["check", "result", "detail"], rows,
                  notes=f"Solution: {verdict}. " + " ".join(ad["explanations"]))]


def _fit_report_table(c: dict[str, Any]) -> list[Table]:
    fr = c.get("fit_report")
    if not fr:
        return []
    rows = []
    for t in fr["tests"]:
        rows.append([f"model chi-square ({t['variant']})", t["chisq"], t["df"], t["pvalue"], t["label"]])
    for v, bl in fr["baseline"].items():
        rows.append([f"baseline chi-square ({v})", bl["chisq"], bl["df"], bl["pvalue"], "independence model"])
    for v, d in fr["indices"].items():
        for k, val in d.items():
            rows.append([f"{k} ({v})", val, None, None, fr["index_variants"].get(v, "")])
    lk = fr["likelihood"]
    if lk["valid"]:
        for k in ("loglik", "loglik_unrestricted", "aic", "bic", "sabic"):
            rows.append([k, lk[k], None, None, lk["note"]])
    by: dict[str, list[str]] = {}                            # one text per reason (NUM-1: four indices share one)
    for u in fr["unavailable"]:
        by.setdefault(u["reason"], []).append(u["quantity"])
    notes = fr["judgment_note"] + (" Unavailable: " + "; ".join(f"{', '.join(q)}: {why}" for why, q in by.items())
                                   if by else "")
    from .stored_notices import text as stored_text

    if stored_text(c):                                       # a stored v1.7.0 result, unchanged
        notes = stored_text(c) + " " + notes
    return [Table("Fit statistics (standard / scaled / robust)", ["statistic", "value", "df", "p", "variant"], rows,
                  notes=notes)]


def _r2_table(c: dict[str, Any]) -> list[Table]:
    r2 = (c.get("blocks") or {}).get("rsquare")
    if not isinstance(r2, list) or not r2:
        return []
    return [Table("R-squared", ["group", "variable", "r2"], [[x["group_label"], x["variable"], x["r2"]] for x in r2])]


def _thr_table(c: dict[str, Any]) -> list[Table]:
    od = c.get("ordinal")
    if not od:
        return []
    rows = [[pg["group_label"], it["variable"], t["name"], " | ".join(t["between"] or []), t["est"], t["se"]]
            for it in od["items"] for pg in it["per_group"] for t in pg["thresholds"]]
    return [Table("Thresholds (ordered indicators)", ["group", "item", "threshold", "between categories", "est",
                                                      "se"], rows,
                  notes=f"Link: {od['link']}; parameterization: {od['parameterization_text']}; {od['missing']}. "
                        + od["binary_text"])]


E.TABLE_BUILDERS[:0] = [_adm_table]
E.TABLE_BUILDERS.extend([_fit_report_table, _r2_table, _thr_table, _modindex._mi_table])
