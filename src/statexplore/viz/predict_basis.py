"""Prediction grids from a STORED prediction basis (REQ-10 / D-10, alpha.7 owner decision 3).

`analysis.pred_basis` stores, in the same R run as the fit, the fixed-effect terms with their predvars (spline knots,
polynomial coefficients, centring constants), the factor levels and contrasts, the coefficients and the covariance the
result reports, and the analysed rows' predictor values. Nothing is refitted and no basis is refitted on a grid: R
rebuilds design rows through the stored terms (`pred_basis.MM_R`), and the rebuilt design of the stored analysed rows
must reproduce the fit's own design EXACTLY (column sums, sums of squares and row-weighted sums recorded at fit time)
before any prediction is accepted.

Routes (model class x target x interval):

=================  ==========================================================================================
class              estimand (conditional on the displayed values of the other predictors)
=================  ==========================================================================================
lm / glm (splines) the conditional mean through the stored spline basis; Wald interval on the link scale with the
                   result's covariance (t on the residual df where the result uses t); lm: optional prediction
                   interval (sigma^2 + se^2, t df)
lmer / lme         population-level prediction: fixed effects only, random effects set to 0. For the identity link
                   this is also the marginal (population-averaged) mean. Fixed-effect (model-based) covariance,
                   normal quantile (as the result's trajectory band); no random-effect or residual variance
glmer              conditional on random effects = 0 (a cluster with zero random effects): NOT the population-averaged
                   probability. Marginal-over-random-effects targets are refused (PRED-MIXED-MARGINAL): no automatic
                   random-effect integration
geeglm             population-averaged (marginal) mean, the robust sandwich covariance the fit reports, normal quantile
svyglm             design-based conditional mean: the design-based covariance and the residual design df
                   (degf - p + 1) the result's own coefficient intervals use; the survey weights are unchanged
clm                class probabilities P(Y = k), k in the stored category order, summing to one; delta-method SEs on
                   the probability scale; intervals on the logit scale of each probability, transformed (bounded)
multinom           class probabilities of the baseline-category logit model, reference category first; as clm
=================  ==========================================================================================

Pre-beta (REQ-10 / owner decision 42A-03) adds, for every class above and for mmrm (marginal mean), clmm and mblogit
(class probabilities with random effects = 0):

* the STANDARDIZED target ("average"): the class's prediction for every stored analysed row with the focal predictor set
  to the grid value, averaged over the rows (average of the inverse link / of the class probabilities, never the inverse
  link of an average); svyglm: weighted by the fit's survey weights, uncertainty from the design-based coefficient
  covariance with the analysed sample's covariate values and weights held fixed (labelled; the design variance of the
  averaging population, svypredmeans' second component, is not included: PRED-SURVEY-MARGIN-VARIANCE in the label);
  mixed models with random effects: each row's prediction with random effects = 0 (labelled, NOT marginal over them).
  Delta-method SE from the Jacobian of the averaged quantity in the coefficients;
* contrasts of class probabilities (one difference per class, to minus from, with the joint Jacobian; the differences
  sum to zero) and contrasts of standardized means (response scale);
* slopes (derivative contrasts) of the conditional or standardized mean / class probabilities in a numeric focal
  predictor: a central difference through the stored basis (step h stated), its Jacobian and delta-method SE.

Refused with stable identifiers: marginal-over-random-effects targets of non-identity mixed models
(PRED-MIXED-MARGINAL), prediction intervals except for the Gaussian identity lm (PRED-PI-UNSUPPORTED), survey
standardized predictions from a fit that stored no row weights (PRED-SURVEY-AVERAGE: fitted with alpha.7), links other
than identity / log / logit (PRED-LINK), a basis that is missing / unavailable / not bound to the result
(PRED-NO-BASIS), analysed rows not stored (PRED-NO-ROWS: more than 20,000 analysed rows; a budget refusal), grids
beyond the row budget (PRED-BUDGET), a stored basis that does not reproduce the fit's design (PRED-BASIS-MISMATCH).

Verification (D-14): R's output must have the requested grid exactly; every estimate, SE and bound is recomputed in
Python from R's design rows, the stored coefficients and covariance within first-order roundoff bounds (the same
helpers as the alpha.6 route); design rows of plain numeric / factor / raw-polynomial terms are also rebuilt in Python
(`DesignSpec`), and rows of spline / transformed terms are covered by the exact design reproduction above (declared).
Averaged quantities: with plain terms every row is rebuilt and averaged in Python; with spline / I() terms the row
averages (and their Jacobians) come from R through the stored basis and only the arithmetic built on them is
recomputed in Python (declared in `payload.verification`; the independent check is a native-R refit in the tests).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

MEAN_CLASSES = ("lm", "glm", "lmer", "lme", "glmer", "geeglm", "svyglm", "mmrm")
PROB_CLASSES = ("clm", "multinom", "clmm", "mblogit")
CUMLOGIT = ("clm", "clmm")                       # cumulative-logit (proportional-odds) class probabilities
BCL = ("multinom", "mblogit")                    # baseline-category logit class probabilities
RE_ZERO = ("lmer", "lme", "glmer", "clmm", "mblogit")       # predictions of the fixed part: random effects = 0
NONLINEAR_RE = ("glmer", "clmm", "mblogit")      # RE = 0 is NOT the population-averaged quantity
POPULATION = ("lmer", "lme", "geeglm", "mmrm")   # classes whose fixed-part mean IS the population-averaged mean
LINKS = ("identity", "log", "logit")
STEP = 1e-5                                      # slope: central-difference step = STEP x observed focal range

_ESTIMAND = {
    "lm": "conditional mean (stored spline basis)",
    "glm": "conditional mean (stored spline basis)",
    "lmer": "population-level prediction: fixed effects only, random effects = 0 (identity link: equal to the "
            "population-averaged mean)",
    "lme": "population-level prediction: fixed effects only, random effects = 0 (identity link: equal to the "
           "population-averaged mean)",
    "glmer": "conditional on random effects = 0 (a cluster with zero random effects); NOT marginal over the random "
             "effects (not the population-averaged probability)",
    "geeglm": "population-averaged (marginal) mean of the GEE model",
    "svyglm": "design-based (survey-weighted) conditional mean",
    "clm": "class probabilities of the proportional-odds model",
    "multinom": "class probabilities of the baseline-category logit model",
    "mmrm": "population (marginal) mean of the MMRM: fixed effects of a marginal model (no random effects)",
    "clmm": "class probabilities of the mixed proportional-odds model for a participant with random effects = 0; NOT "
            "marginal over the random effects",
    "mblogit": "class probabilities of the mixed baseline-category logit model (PQL) for a participant with random "
               "effects = 0; NOT marginal over the random effects",
}
_COV = {"lm": "the result's covariance", "glm": "the result's covariance",
        "lmer": "fixed-effect (model-based) covariance", "lme": "fixed-effect (model-based) covariance",
        "glmer": "fixed-effect (model-based) covariance", "geeglm": "robust sandwich covariance of the GEE fit",
        "svyglm": "design-based covariance", "clm": "model-based (Hessian) covariance of thresholds and slopes",
        "multinom": "model-based (Hessian) covariance", "mmrm": "fixed-effect covariance the MMRM result reports",
        "clmm": "model-based covariance of thresholds and fixed slopes (Laplace / AGQ fit)",
        "mblogit": "PQL covariance of the fixed coefficients the result reports"}


@dataclass
class BasisDesign:
    """Duck-typed like viz.design.DesignSpec for the Studio controls (variables, types, levels)."""
    variables: list[str]
    types: dict[str, str]
    levels: dict[str, list[str]]
    x_names: list[str]
    spec: Any = None            # DesignSpec when the terms are plain (rows then rebuilt in Python too)
    labels: dict[str, str] = field(default_factory=dict)


def basis_of(result) -> dict[str, Any] | None:
    v = result.values if isinstance(getattr(result, "values", None), dict) else {}
    b = v.get("pred_basis")
    return b if isinstance(b, dict) else None


def has_basis(result) -> bool:
    b = basis_of(result)
    return bool(b and b.get("status") == "ok")


def _finite_list(xs: Any) -> bool:
    return isinstance(xs, list) and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
                                        for x in xs)


def assess(result):
    """predict.Eligibility of the basis route (route = "basis")."""
    from ..analysis.plots import covariance_problems
    from .binding import rows_identity
    from .design import DesignError, DesignSpec
    from .predict import Eligibility

    b = basis_of(result)
    if b is None:
        return Eligibility(False, "PRED-NO-BASIS", "no prediction basis is stored with this result (fitted before "
                           "alpha.7, or a model class without one): run the analysis again")
    if b.get("status") != "ok":
        return Eligibility(False, "PRED-NO-BASIS", f"the prediction basis could not be stored: {b.get('reason')}")
    cls = b.get("class")
    if cls not in MEAN_CLASSES + PROB_CLASSES:
        return Eligibility(False, "PRED-NO-BASIS", f"unknown prediction-basis class {cls!r}")
    bind = b.get("binding") if isinstance(b.get("binding"), dict) else {}
    if bind.get("result_id") != result.id or not bind.get("rows") or bind.get("rows") != _rows_fp(result):
        return Eligibility(False, "PRED-NO-BASIS", "the stored prediction basis is not bound to this result and its "
                           "analysed rows")
    if cls in MEAN_CLASSES and b.get("link") not in LINKS:
        return Eligibility(False, "PRED-LINK", f"the {b.get('link')} link is not supported for predictions here")
    vs, types = b.get("variables") or [], b.get("types") or []
    lv = b.get("levels") or []
    if len(types) != len(vs) or len(lv) != len(vs):
        return Eligibility(False, "PRED-NO-BASIS", "the stored prediction basis is malformed")
    ty = dict(zip(vs, types))
    if any(t not in ("numeric", "factor") for t in ty.values()):
        return Eligibility(False, "PRED-VARIABLE-TYPE", "a predictor is neither numeric nor a factor")
    if not vs:
        return Eligibility(False, "PRED-REQUEST", "the model has no predictor")
    rows = b.get("rows")
    n = getattr(result, "n_used", None)
    if not isinstance(rows, dict) or any(not isinstance(rows.get(v), list) for v in vs):
        return Eligibility(False, "PRED-NO-ROWS", "the analysed rows are not stored with this fit (n above the storage "
                           "limit): the stored basis cannot be checked against the fit's design")
    if b.get("n") != n or any(len(rows[v]) != n for v in vs):
        return Eligibility(False, "PRED-NO-BASIS", "the stored analysed rows differ in number from the result's n")
    xn = [str(x) for x in b.get("X_names") or []]
    sums = b.get("X_sums") or {}
    if any(not _finite_list(sums.get(k)) or len(sums[k]) != len(xn) for k in ("s1", "s2", "s3")):
        return Eligibility(False, "PRED-NO-BASIS", "the stored design check sums are missing")
    p = _n_params(b, xn)
    if p is None:
        return Eligibility(False, "PRED-NO-BASIS", "the stored coefficients do not match the design columns")
    V, cbad = covariance_problems(b.get("vcov"), p)
    if V is None or cbad:
        return Eligibility(False, "PRED-NO-COVARIANCE", "the stored covariance is not valid: " + "; ".join(cbad[:2]))
    levels = {v: [str(x) for x in l_] for v, l_ in zip(vs, lv)}
    spec = None
    try:
        spec = DesignSpec.from_plot_data({"design": {**b, "status": "ok", "weighted": False}})
    except (DesignError, ValueError, TypeError):
        spec = None
    labels = dict(b.get("labels") or {})
    des = BasisDesign(variables=list(vs), types=ty, levels=levels, x_names=xn, spec=spec, labels=labels)
    e = Eligibility(True, "PRED-OK", f"{_ESTIMAND[cls]}: predictions from the stored basis of the fit (no refit)", des)
    e.route, e.basis = "basis", b
    return e


def _rows_fp(result) -> Any:
    from .binding import rows_identity

    v = result.values if isinstance(result.values, dict) else {}
    si = v.get("sample_identity") if isinstance(v.get("sample_identity"), dict) else {}
    return rows_identity(result) or si.get("rows")


def _n_params(b: dict[str, Any], xn: list[str]) -> int | None:
    cls = b.get("class")
    names = [str(x) for x in b.get("coef_names") or []]
    if cls in MEAN_CLASSES:
        coef = b.get("coef")
        return len(xn) if names == xn and _finite_list(coef) and len(coef) == len(xn) else None
    if cls in CUMLOGIT:
        th, coef = b.get("theta"), b.get("coef")
        cl = b.get("classes") or []
        if not xn or xn[0] != "(Intercept)" or names != xn[1:] or not _finite_list(coef) or len(coef) != len(names):
            return None
        if not _finite_list(th) or len(th) != len(cl) - 1 or len(cl) < 2 or any(a >= c for a, c in zip(th, th[1:])):
            return None
        vn = [str(x) for x in b.get("vcov_names") or []]
        if vn and vn[len(th):] != names:
            return None
        return len(th) + len(coef)
    if cls in BCL:
        B, cl, rows = b.get("coef"), b.get("classes") or [], [str(x) for x in b.get("coef_rows") or []]
        if names != xn or len(cl) < 3 or rows != [str(c) for c in cl[1:]] or not isinstance(B, list) or \
                len(B) != len(cl) - 1 or any(not _finite_list(r) or len(r) != len(xn) for r in B):
            return None
        vn = [str(x) for x in b.get("vcov_names") or []]
        if vn and vn != [f"{c}:{t}" for c in rows for t in names]:
            return None
        return len(B) * len(xn)
    return None


# ---- request ----------------------------------------------------------------------------------------------------------
def conf_level(result) -> float:
    """The interval level of the result (its analysis options / specification), default 0.95."""
    v = result.values if isinstance(result.values, dict) else {}
    pd_ = v.get("plot_data") if isinstance(v.get("plot_data"), dict) else {}
    b = v.get("pred_basis") if isinstance(v.get("pred_basis"), dict) else {}
    inp = result.inputs if isinstance(result.inputs, dict) else {}
    for c in (b.get("conf"), pd_.get("conf"), (inp.get("options") or {}).get("conf"), (inp.get("spec") or {}).get("conf")):
        if isinstance(c, (int, float)) and not isinstance(c, bool) and 0 < c < 1:
            return float(c)
    return 0.95


def default_settings(e, focal: str) -> dict[str, Any]:
    rows = e.basis["rows"]
    out = {}
    for v in e.design.variables:
        if v == focal:
            continue
        out[v] = e.design.levels[v][0] if e.design.types[v] == "factor" else math.fsum(rows[v]) / len(rows[v])
    return out


def row_weights(e) -> list[float] | None:
    """The averaging weights of a standardized prediction: the fit's survey weights (svyglm, stored since pre-beta) or
    None (equal weights). Raises PredictionError when a survey fit stored none."""
    from .predict import PredictionError

    b = e.basis
    if b["class"] != "svyglm":
        return None
    w = b.get("row_weights")
    n = b.get("n")
    if not _finite_list(w) or len(w) != n or any(x < 0 for x in w) or not math.fsum(w) > 0:
        raise PredictionError("PRED-SURVEY-AVERAGE", "this survey fit stored no row weights with its prediction basis "
                              "(fitted with alpha.7): a survey-weighted standardized prediction needs them; run the "
                              "analysis again (a new result; the stored result is not changed)")
    return [float(x) for x in w]


def step(e, focal: str) -> float:
    """The central-difference step of a slope: STEP x the observed range of the focal predictor (STEP x max(1, |mean|)
    when the range is 0)."""
    obs = [float(x) for x in e.basis["rows"][focal]]
    r = max(obs) - min(obs)
    return STEP * r if r > 0 else STEP * max(1.0, abs(math.fsum(obs) / len(obs)))


def slopes_on(e, gs) -> bool:
    """Slopes (central differences) are computed for every numeric focal predictor on this route."""
    return e.design.types[gs.focal] == "numeric"


def validate(result, e, gs):
    """The checked, completed request of the basis route, or PredictionError with a capability id."""
    from .predict import MAX_GRID, ROW_BUDGET, GridSpec, PredictionError, _finite, _focal_value

    b, des = e.basis, e.design
    cls = b["class"]
    focal = gs.focal or des.variables[0]
    if focal not in des.variables:
        raise PredictionError("PRED-REQUEST", f"{focal!r} is not a predictor of this model")
    if gs.target == "population":
        if cls in NONLINEAR_RE:
            raise PredictionError("PRED-MIXED-MARGINAL", "a population-averaged (marginal over the random effects) "
                                  "prediction of a mixed model with a non-identity link needs integration over the "
                                  "random-effect distribution, which is not done automatically; the offered targets are "
                                  "conditional on random effects = 0 (at stated values, or averaged over the analysed "
                                  "rows)")
        if cls not in POPULATION:
            raise PredictionError("PRED-REQUEST", "the population-averaged target applies to mixed, MMRM and GEE models")
    elif gs.target not in ("conditional", "average"):
        raise PredictionError("PRED-REQUEST", f"unknown prediction target {gs.target!r}")
    if gs.interval == "prediction":
        if cls != "lm" or b.get("sigma") is None or b.get("link") != "identity" or b.get("df") is None:
            raise PredictionError("PRED-PI-UNSUPPORTED", _pi_refusal(cls))
        if gs.target != "conditional":
            raise PredictionError("PRED-PI-UNSUPPORTED", "a prediction interval is defined for a conditional prediction "
                                  "(one new observation at stated values), not for a standardized mean")
    elif gs.interval != "confidence":
        raise PredictionError("PRED-REQUEST", f"unknown interval type {gs.interval!r}")
    if not isinstance(gs.values, (list, tuple)) or not 1 <= len(gs.values) <= MAX_GRID:
        raise PredictionError("PRED-REQUEST", f"the grid needs 1 to {MAX_GRID} focal values")
    vals = [_focal_value(des, focal, v, "a grid value") for v in gs.values]
    if len(set(vals)) != len(vals):
        raise PredictionError("PRED-REQUEST", "the grid values must be distinct")
    expo = _finite(gs.exposure, "the exposure")
    if not expo > 0 or not math.isfinite(math.log(expo)):
        raise PredictionError("PRED-REQUEST", "the exposure must be a positive finite number")
    if not b.get("offset_variables") and expo != 1.0:
        raise PredictionError("PRED-REQUEST", "this model has no offset: an exposure cannot be set")
    if cls in PROB_CLASSES and expo != 1.0:
        raise PredictionError("PRED-REQUEST", "class probabilities have no exposure")
    unknown = set(gs.settings) - set(des.variables)
    if unknown or focal in gs.settings:
        raise PredictionError("PRED-REQUEST", f"settings for variables that are not other predictors: "
                              f"{sorted(unknown | ({focal} & set(gs.settings)))}")
    settings = {}
    if gs.target == "average":
        if gs.settings:
            raise PredictionError("PRED-REQUEST", "a standardized prediction averages over the analysed rows: other "
                                  "predictors are not set")
        row_weights(e)                            # survey: the weights must be stored (PRED-SURVEY-AVERAGE)
        n = len(b["rows"][des.variables[0]])
        per = 3 if des.types[focal] == "numeric" else 1      # a numeric focal also gets its slope (2 more points)
        if n * (len(vals) * per + (2 if gs.contrast is not None else 0)) > ROW_BUDGET:
            raise PredictionError("PRED-BUDGET", f"{n:,} rows x {len(vals)} grid values"
                                  + (" (x 3 with the slopes)" if per == 3 else "") + f" exceed the budget of "
                                  f"{ROW_BUDGET:,} row predictions: use fewer grid values")
    else:
        defaults = default_settings(e, focal)
        for v in des.variables:
            if v == focal:
                continue
            val = gs.settings.get(v, defaults.get(v))
            settings[v] = str(val) if des.types[v] == "factor" else _finite(val, f"the value of {v}")
            if des.types[v] == "factor" and settings[v] not in des.levels[v]:
                raise PredictionError("PRED-REQUEST", f"{val!r} is not a level of {v}")
    con = None
    if gs.contrast is not None:
        if not isinstance(gs.contrast, (list, tuple)) or len(gs.contrast) != 2:
            raise PredictionError("PRED-REQUEST", "a contrast needs two focal values")
        con = tuple(_focal_value(des, focal, c, "a contrast end point") for c in gs.contrast)
        if con[0] == con[1]:
            raise PredictionError("PRED-REQUEST", "a contrast needs two different focal values")
        if des.types[focal] == "numeric" and not math.isfinite(con[1] - con[0]):
            raise PredictionError("PRED-OVERFLOW", "the contrast's difference overflows: choose end points of a "
                                  "representable distance")
    out = GridSpec(values=vals, exposure=expo, contrast=con, focal=focal, settings=settings, target=gs.target,
                   interval=gs.interval)
    pts = list(vals) + (list(con) if con else [])
    if slopes_on(e, out):
        h = step(e, focal)
        pts += [x for v in vals for x in (v + h, v - h)]
        if any(not math.isfinite(x) for x in pts) or any((v + h) - (v - h) <= 0 for v in vals):
            raise PredictionError("PRED-OVERFLOW", "a slope step around a grid value is not representable")
    if des.spec is not None:                      # plain terms: every design row and linear predictor finite before R
        rows = b["rows"]
        others = ([{w: rows[w][i] for w in des.variables} for i in range(len(rows[focal]))]
                  if out.target == "average" else [settings])
        for v in pts:
            for d in others:
                row = des.spec.row({**d, focal: v})
                if any(not math.isfinite(x) for x in row):
                    raise PredictionError("PRED-OVERFLOW", f"the design row at {v!r} overflows")
    return e, out


def _pi_refusal(cls: str) -> str:
    if cls == "mmrm":
        return ("no prediction interval for the MMRM: a new-observation interval would need the visit-specific residual "
                "variance for a stated visit and participant (new or existing), which is not offered (D-10, 42A-01)")
    if cls in ("lmer", "lme", "glmer"):
        return ("no prediction interval for mixed models: a predictive variance would need the random-effect and "
                "residual variances for a stated new cluster / observation, which is not offered (D-10)")
    if cls == "geeglm":
        return "no prediction interval for GEE: the model defines no predictive distribution of a new observation"
    if cls == "svyglm":
        return "no prediction interval for survey-weighted models: there is no design-based predictive variance"
    if cls in PROB_CLASSES:
        return "no prediction interval for class probabilities (the outcome is a category)"
    return "a prediction interval needs a Gaussian identity-link lm with its residual variance (sigma) and t df"


# ---- R code -----------------------------------------------------------------------------------------------------------
def _r_num(xs) -> str:
    return "c(" + ", ".join(repr(float(x)) for x in xs) + ")"


def _r_strs(xs) -> str:
    from ..rbridge.codegen import r_str

    return "c(" + ", ".join(r_str(str(x)) for x in xs) + ")"


def _r_list(d: dict[str, Any], f) -> str:
    from ..rbridge.codegen import r_str

    return "list(" + ", ".join(f"{r_str(k)} = {f(v)}" for k, v in d.items()) + ")"


def _quantile_r(b: dict[str, Any], conf: float) -> str:
    df = b.get("df")
    return f"stats::qt({(1 + conf) / 2!r}, {float(df)!r})" if df is not None else f"stats::qnorm({(1 + conf) / 2!r})"


def r_code(result, e, gs) -> str:
    """Worker code of the basis route: no fit, no data file; rebuilds the stored rows' design (check sums) and the grid
    rows through the stored terms, and computes the class-specific estimates from the stored parameters.

    Pre-beta (42A-03): `sx_pt(x)` evaluates the target at one focal value as (E, J): the class's mean (1 value) or class
    probabilities (K values) and their Jacobian in the coefficients, for one row with the other predictors at their
    stated values (conditional) or averaged over the stored analysed rows with the averaging weights (standardized:
    the average of the inverse link / of the probabilities, never the inverse link of an average). Standardized grids,
    contrasts of standardized means and of class probabilities, and slopes (central differences) are built on it."""
    from ..analysis.pred_basis import MM_R
    from ..rbridge.codegen import r_str

    b, des = e.basis, e.design
    cls = b["class"]
    conf = conf_level(result)
    focal = gs.focal
    avg = gs.target == "average"
    col = (lambda v, xs: _r_strs(xs) if des.types[v] == "factor" else _r_num(xs))
    rows = b["rows"]
    V = b["vcov"]
    p = len(V)
    L = [
        "sx_result <- local({",
        MM_R.rstrip("\n"),
        f"sx_ft <- {r_str(b['formula'])}; sx_pv <- {r_str(b['predvars'])}",
        "sx_xlev <- " + _r_list(b.get("xlev") or {}, _r_strs),
        "sx_ctr <- " + _r_list(b.get("contrasts") or {}, r_str),
        f"sx_ov <- {_r_strs(b.get('offset_variables') or []) if b.get('offset_variables') else 'character()'}",
        f"sx_xn <- {_r_strs(des.x_names)}",
        "sx_mm <- function(nd) { X <- sx_pb_mm(sx_ft, sx_pv, sx_xlev, sx_ctr, nd, sx_ov)",
        "  if (!identical(colnames(X), sx_xn)) stop(\"the rebuilt design columns differ from the fit's\")",
        "  unname(X[, , drop = FALSE]) }",
        "sx_rows <- data.frame(" + ", ".join(f"{r_str(v)} = {col(v, rows[v])}" for v in des.variables)
        + ", stringsAsFactors = FALSE, check.names = FALSE)",
        "sx_X0 <- sx_mm(sx_rows)   # the analysed rows: must reproduce the fit's own design (exact check sums)",
        "sx_chk <- list(s1 = I(colSums(sx_X0)), s2 = I(colSums(sx_X0 * sx_X0)), s3 = I(colSums(sx_X0 * "
        "seq_len(nrow(sx_X0)))))",
        f"sx_V <- matrix({_r_num([x for row in V for x in row])}, nrow = {p}, byrow = TRUE)",
        f"sx_q <- {_quantile_r(b, conf)}",
        "sx_nd <- function(x) { nd <- data.frame(sx_f = x, stringsAsFactors = FALSE); "
        f"names(nd) <- {r_str(focal)}",
    ]
    for v in des.variables:
        if v != focal and v in gs.settings:
            val = gs.settings[v]
            L.append(f"  nd[[{r_str(v)}]] <- " + (r_str(str(val)) if des.types[v] == "factor" else repr(float(val))))
    L += ["  nd }", f"sx_x <- {col(focal, gs.values)}",
          "sx_qf <- function(G) sqrt(rowSums((G %*% sx_V) * G))   # g'Vg per row; never clamped"]
    if cls in MEAN_CLASSES:
        inv = {"identity": "function(e) e", "log": "exp", "logit": "stats::plogis"}[b["link"]]
        lnk = {"identity": "function(m) m", "log": "log", "logit": "stats::qlogis"}[b["link"]]
        d1 = {"identity": "function(m) rep(1, length(m))", "log": "function(m) m",
              "logit": "function(m) m * (1 - m)"}[b["link"]]
        L.append(f"sx_b <- {_r_num(b['coef'])}; sx_inv <- {inv}; sx_lnk <- {lnk}; sx_d1 <- {d1}; "
                 f"sx_off <- log({float(gs.exposure)!r})")
    elif cls in CUMLOGIT:
        L.append(f"sx_th <- {_r_num(b['theta'])}; sx_b <- {_r_num(b['coef'])}")
    else:
        B = b["coef"]
        L.append(f"sx_B <- matrix({_r_num([x for row in B for x in row])}, nrow = {len(B)}, byrow = TRUE)")
    # ---- conditional grid (alpha.7 code, unchanged)
    if not avg:
        L.append("sx_X <- sx_mm(sx_nd(sx_x))")
        if cls in MEAN_CLASSES:
            L += [
                "sx_eta <- drop(sx_X %*% sx_b) + sx_off; sx_se <- sx_qf(sx_X)",
                "sx_out <- list(x = I(sx_x), X = sx_X, chk = sx_chk, quantile = sx_q, eta = I(sx_eta), se = I(sx_se),",
                "  fit = I(sx_inv(sx_eta)), lo = I(sx_inv(sx_eta - sx_q * sx_se)), hi = I(sx_inv(sx_eta + sx_q * sx_se)))",
            ]
            if gs.interval == "prediction":
                L += [f"sx_sig <- {float(b['sigma'])!r}; sx_sp <- sqrt(sx_se^2 + sx_sig^2)",
                      "sx_out$se_pred <- I(sx_sp); sx_out$plo <- I(sx_eta - sx_q * sx_sp); "
                      "sx_out$phi <- I(sx_eta + sx_q * sx_sp)"]
            if gs.contrast is not None:
                ca, cb = col(focal, [gs.contrast[0]]), col(focal, [gs.contrast[1]])
                L += [f"sx_D <- sx_mm(sx_nd({cb})) - sx_mm(sx_nd({ca})); sx_ce <- drop(sx_D %*% sx_b); "
                      "sx_cs <- sx_qf(sx_D)",
                      "sx_out$contrast <- list(link = sx_ce, se = sx_cs, lo = sx_ce - sx_q * sx_cs, hi = sx_ce + sx_q * "
                      "sx_cs,", "  D = I(drop(sx_D)))"]
        elif cls in CUMLOGIT:
            k1 = len(b["theta"])
            L += [
                "sx_Z <- sx_X[, -1, drop = FALSE]; sx_eta <- drop(sx_Z %*% sx_b)",
                "sx_one <- function(i) { F <- stats::plogis(sx_th - sx_eta[i]); f <- F * (1 - F)",
                f"  GF <- cbind(diag(f, {k1}), -outer(f, sx_Z[i, ]))     # d F_j / d (theta, beta)",
                f"  G <- rbind(GF, 0) - rbind(0, GF); P <- c(F, 1) - c(0, F)",
                "  list(p = P, se = sx_qf(G)) }",
            ]
        else:
            L += [
                "sx_E <- sx_X %*% t(sx_B)",
                "sx_one <- function(i) { e <- c(0, sx_E[i, ]); m <- max(e); P <- exp(e - m) / sum(exp(e - m))",
                "  K <- length(P); x <- sx_X[i, ]",
                "  G <- do.call(rbind, lapply(seq_len(K), function(k) unlist(lapply(2:K, function(j)",
                "    P[k] * ((k == j) - P[j]) * x))))   # d p_k / d b_j, class-major as the covariance",
                "  list(p = P, se = sx_qf(G)) }",
            ]
        if cls in PROB_CLASSES:
            L += [
                "sx_all <- lapply(seq_along(sx_x), sx_one)",
                "sx_P <- do.call(rbind, lapply(sx_all, function(a) a$p)); sx_S <- do.call(rbind, lapply(sx_all, "
                "function(a) a$se))",
                "sx_l <- stats::qlogis(sx_P); sx_sl <- sx_S / (sx_P * (1 - sx_P))   # delta method onto the logit scale",
                "sx_out <- list(x = I(sx_x), X = sx_X, chk = sx_chk, quantile = sx_q, p = sx_P, se = sx_S,",
                "  lo = stats::plogis(sx_l - sx_q * sx_sl), hi = stats::plogis(sx_l + sx_q * sx_sl))",
            ]
    generic = avg or slopes_on(e, gs) or (gs.contrast is not None and cls in PROB_CLASSES)
    if generic:
        if avg:
            w = row_weights(e)
            L += [f"sx_wt <- {_r_num(w) if w is not None else 'rep(1, nrow(sx_rows))'}; sx_wt <- sx_wt / sum(sx_wt)"
                  + ("   # the fit's survey weights" if w is not None else "   # equal weights"),
                  "sx_ndt <- function(x) { nd <- sx_rows; nd[[" + r_str(focal) + "]] <- rep(x, nrow(nd)); nd }"]
        else:
            L += ["sx_wt <- 1; sx_ndt <- sx_nd"]
        L.append("# (E, J) of the target at focal value x: estimate(s) and Jacobian in the coefficients")
        if cls in MEAN_CLASSES:
            L += ["sx_pt <- function(x) { X <- sx_mm(sx_ndt(x)); eta <- drop(X %*% sx_b) + sx_off; mu <- sx_inv(eta)",
                  "  list(E = sum(sx_wt * mu), J = matrix(colSums(X * (sx_wt * sx_d1(mu))), nrow = 1), X = X) }"]
        elif cls in CUMLOGIT:
            L += ["sx_pt <- function(x) { X <- sx_mm(sx_ndt(x)); Z <- X[, -1, drop = FALSE]; eta <- drop(Z %*% sx_b)",
                  "  F <- stats::plogis(outer(-eta, sx_th, \"+\")); f <- F * (1 - F)",
                  "  Fb <- colSums(sx_wt * F); GF <- cbind(diag(colSums(sx_wt * f), length(sx_th)), "
                  "-crossprod(f, sx_wt * Z))",
                  "  list(E = c(Fb, 1) - c(0, Fb), J = rbind(GF, 0) - rbind(0, GF), X = X) }"]
        else:
            L += ["sx_pt <- function(x) { X <- sx_mm(sx_ndt(x)); E <- cbind(0, X %*% t(sx_B)); E <- E - apply(E, 1, max)",
                  "  P <- exp(E); P <- P / rowSums(P); K <- ncol(P)",
                  "  J <- do.call(rbind, lapply(seq_len(K), function(k) unlist(lapply(2:K, function(j)",
                  "    colSums((sx_wt * P[, k] * ((k == j) - P[, j])) * X)))))",
                  "  list(E = colSums(sx_wt * P), J = J, X = X) }"]
        L.append("sx_pk <- function(a) c(list(E = I(a$E), J = I(as.vector(t(a$J)))), " +
                 ("list())" if avg else "list(X = I(drop(a$X))))"))
    # ---- standardized grid
    if avg:
        L.append("sx_A <- lapply(sx_x, sx_pt)")
        if cls in MEAN_CLASSES:
            L += [
                "sx_m <- vapply(sx_A, function(a) a$E, 0); sx_G <- do.call(rbind, lapply(sx_A, function(a) a$J))",
                "sx_sem <- sx_qf(sx_G)                                   # SE of the averaged mean (response scale)",
                "sx_lk <- sx_lnk(sx_m); sx_sel <- sx_sem / sx_d1(sx_m)  # delta method onto the link scale",
                "sx_out <- list(x = I(sx_x), chk = sx_chk, quantile = sx_q, fit = I(sx_m), se_response = I(sx_sem),",
                "  link = I(sx_lk), se = I(sx_sel), lo = I(sx_inv(sx_lk - sx_q * sx_sel)), hi = I(sx_inv(sx_lk + sx_q * "
                "sx_sel)), G = sx_G)",
            ]
        else:
            L += [
                "sx_P <- do.call(rbind, lapply(sx_A, function(a) a$E)); sx_S <- do.call(rbind, lapply(sx_A, function(a) "
                "sx_qf(a$J)))",
                "sx_JJ <- do.call(rbind, lapply(sx_A, function(a) as.vector(t(a$J))))   # per grid value, class-major",
                "sx_l <- stats::qlogis(sx_P); sx_sl <- sx_S / (sx_P * (1 - sx_P))   # delta method onto the logit scale",
                "sx_out <- list(x = I(sx_x), chk = sx_chk, quantile = sx_q, p = sx_P, se = sx_S, J = sx_JJ,",
                "  lo = stats::plogis(sx_l - sx_q * sx_sl), hi = stats::plogis(sx_l + sx_q * sx_sl))",
            ]
    # ---- contrasts of standardized means / class probabilities (response / probability scale)
    if gs.contrast is not None and (avg or cls in PROB_CLASSES):
        ca, cb = col(focal, [gs.contrast[0]]), col(focal, [gs.contrast[1]])
        L += [f"sx_ca <- sx_pt({ca}); sx_cb <- sx_pt({cb}); sx_cd <- sx_cb$E - sx_ca$E; sx_cJ <- sx_cb$J - sx_ca$J",
              "sx_cs <- sx_qf(sx_cJ)",
              "sx_out$contrast <- list(response = I(sx_cd), se = I(sx_cs), lo = I(sx_cd - sx_q * sx_cs), "
              "hi = I(sx_cd + sx_q * sx_cs),", "  pa = sx_pk(sx_ca), pb = sx_pk(sx_cb))"]
    # ---- slopes: central differences of the target through the stored basis
    if slopes_on(e, gs):
        L += [
            f"sx_h <- {step(e, focal)!r}",
            "sx_SL <- lapply(sx_x, function(x) { a <- sx_pt(x + sx_h); z <- sx_pt(x - sx_h); d <- (x + sx_h) - (x - sx_h)",
            "  list(s = (a$E - z$E) / d, G = (a$J - z$J) / d, a = sx_pk(a), z = sx_pk(z)) })",
            "sx_ms <- do.call(rbind, lapply(sx_SL, function(a) a$s)); sx_mse <- do.call(rbind, lapply(sx_SL, function(a) "
            "sx_qf(a$G)))",
            "sx_out$me <- list(x = I(sx_x), h = sx_h, est = sx_ms, se = sx_mse, lo = sx_ms - sx_q * sx_mse, "
            "hi = sx_ms + sx_q * sx_mse,",
            "  pa = lapply(sx_SL, function(a) a$a), pz = lapply(sx_SL, function(a) a$z))",
        ]
    L += ["sx_out", "})", ""]
    return "\n".join(L)


# ---- verification -----------------------------------------------------------------------------------------------------
def _mat(v: Any, n: int, p: int, what: str) -> list[list[float]]:
    from .predict import _mat as m

    return m(v, n, p, what)


def verify_output(result, e, gs, res: Any) -> dict[str, Any]:
    """Every number of R's output recomputed independently in Python (first-order roundoff bounds)."""
    import scipy.stats as st

    from .predict import PredictionError, _Link, _Num, _U, _dot, _ok, _qform, _sqrt, _vec

    if not isinstance(res, dict):
        raise PredictionError("PRED-OUTPUT", "the computation returned no result: not shown")
    b, des = e.basis, e.design
    cls = b["class"]
    conf = conf_level(result)
    df = b.get("df")
    q = float(st.t.ppf((1 + conf) / 2, df) if df is not None else st.norm.ppf((1 + conf) / 2))
    rq = res.get("quantile")
    if not isinstance(rq, (int, float)) or isinstance(rq, bool) or abs(rq - q) > 1e-12 * q:
        raise PredictionError("PRED-OUTPUT", "the computation used another interval quantile: not shown")
    q = float(rq)
    n = len(gs.values)
    avg = gs.target == "average"
    factor = des.types[gs.focal] == "factor"
    xr = res.get("x")
    xr = [xr] if n == 1 and not isinstance(xr, list) else xr
    try:
        got_x = [str(a) if factor else float(a) for a in xr] if isinstance(xr, list) else None
    except (TypeError, ValueError):
        got_x = None
    if got_x != list(gs.values):
        raise PredictionError("PRED-OUTPUT", "the computed grid is not the requested grid (order, number or values "
                              "differ): not shown")
    chk = res.get("chk") if isinstance(res.get("chk"), dict) else {}
    pcols = len(des.x_names)
    for k in ("s1", "s2", "s3"):
        got = _vec(chk.get(k), pcols, "design check sum")
        if got != [float(x) for x in b["X_sums"][k]]:
            raise PredictionError("PRED-BASIS-MISMATCH", "the stored terms do not rebuild the fit's own design matrix "
                                  "from the stored analysed rows: not shown")
    rows_checked = des.spec is not None
    V = [[float(x) for x in r] for r in b["vcov"]]
    out: dict[str, Any] = {"x": list(gs.values), "rows_rebuilt_in_python": rows_checked, "quantile": q,
                           "averages_rebuilt_in_python": rows_checked if avg else None}
    if avg:
        _verify_average(e, gs, res, out, V, q)
    else:
        X = _mat(res.get("X"), n, pcols, "design rows")
        if rows_checked:
            for v, xrow in zip(gs.values, X):
                py = des.spec.row({**gs.settings, gs.focal: v})
                if any(abs(a - c) > 16 * _U * abs(c) for a, c in zip(xrow, py)):
                    raise PredictionError("PRED-OUTPUT", "R's design rows differ from the design rebuilt "
                                          "independently: not shown")
        if cls in MEAN_CLASSES:
            _verify_conditional_mean(e, gs, res, out, X, V, q)
        else:
            _verify_conditional_probs(e, gs, res, out, X, V, q)
    # ---- contrasts
    c = res.get("contrast")
    if gs.contrast is None:
        if c is not None:
            raise PredictionError("PRED-OUTPUT", "the computation returned a contrast that was not requested: not shown")
    elif cls in MEAN_CLASSES and not avg:
        _verify_link_contrast(e, gs, c, out, V, q, conf)
    else:
        if not isinstance(c, dict):
            raise PredictionError("PRED-OUTPUT", "the contrast is missing from the computation: not shown")
        pa = _point(e, gs, gs.contrast[0], c.get("pa"), "contrast end point")
        pb = _point(e, gs, gs.contrast[1], c.get("pb"), "contrast end point")
        K = len(pa[0])
        d = [_Num(y.v - x.v, x.e + y.e + 2 * _U * abs(y.v - x.v)) for x, y in zip(pa[0], pb[0])]
        G = [[_Num(y.v - x.v, x.e + y.e + 2 * _U * abs(y.v - x.v)) for x, y in zip(ra, rb)]
             for ra, rb in zip(pa[1], pb[1])]
        est, se, lo, hi = (_vec(c.get(k), K, f"contrast {k}") for k in ("response", "se", "lo", "hi"))
        for k in range(K):
            _ok(est[k], d[k].v, d[k].e, "contrast")
            s = _sqrt(_qform([g.v for g in G[k]], [g.e for g in G[k]], V), "contrast")
            _ok(se[k], s.v, s.e, "contrast standard error")
            _ok(lo[k], d[k].v - q * s.v, d[k].e + q * s.e, "contrast bound")
            _ok(hi[k], d[k].v + q * s.v, d[k].e + q * s.e, "contrast bound")
        iv = f"{conf:.0%} delta-method Wald interval on the " + ("probability scale (joint Jacobian of the class "
                                                                 "probabilities)" if cls in PROB_CLASSES else
                                                                 "response scale")
        if cls in PROB_CLASSES:
            _class_sums(d, G, "differences", 2 * (b["n"] if avg else 1))
            classes = [str(x) for x in b["classes"]]
            out["contrast"] = {"from": gs.contrast[0], "to": gs.contrast[1],
                               "measure": "difference in class probability (to minus from)" + (
                                   ", standardized" if avg else ""),
                               "classes": [{"class": classes[k], "estimate": est[k], "se": se[k], "lo": lo[k],
                                            "hi": hi[k]} for k in range(K)],
                               "estimate": None, "lo": None, "hi": None, "interval": iv}
        else:
            out["contrast"] = {"from": gs.contrast[0], "to": gs.contrast[1],
                               "measure": "difference of the standardized means (response scale)", "estimate": est[0],
                               "lo": lo[0], "hi": hi[0], "se": se[0], "interval": iv}
    # ---- slopes (central differences)
    me = res.get("me")
    if not slopes_on(e, gs):
        if me is not None:
            raise PredictionError("PRED-OUTPUT", "the computation returned slopes that were not requested: not shown")
        return out
    if not isinstance(me, dict):
        raise PredictionError("PRED-OUTPUT", "the slopes are missing from the computation: not shown")
    h = step(e, gs.focal)
    if not isinstance(me.get("h"), (int, float)) or float(me["h"]) != h:
        raise PredictionError("PRED-OUTPUT", "the slopes used another step: not shown")
    pas, pzs = me.get("pa"), me.get("pz")
    if not isinstance(pas, list) or not isinstance(pzs, list) or len(pas) != n or len(pzs) != n:
        raise PredictionError("PRED-OUTPUT", "the slope evaluations are missing: not shown")
    K = 1 if cls in MEAN_CLASSES else len(b["classes"])
    ests, ses, los, his = (_mat(me.get(k), n, K, f"slope {k}") for k in ("est", "se", "lo", "hi"))
    rows_out = []
    for i, v in enumerate(gs.values):
        up, dn = v + h, v - h
        den = up - dn
        pa = _point(e, gs, up, pas[i], "slope evaluation")
        pz = _point(e, gs, dn, pzs[i], "slope evaluation")
        sl = [_Num((a.v - z.v) / den, (a.e + z.e + 2 * _U * abs(a.v - z.v)) / den + 2 * _U * abs((a.v - z.v) / den))
              for a, z in zip(pa[0], pz[0])]
        G = [[_Num((a.v - z.v) / den, (a.e + z.e + 2 * _U * abs(a.v - z.v)) / den + 2 * _U * abs((a.v - z.v) / den))
              for a, z in zip(ra, rz)] for ra, rz in zip(pa[1], pz[1])]
        for k in range(K):
            _ok(ests[i][k], sl[k].v, sl[k].e, f"slope at {v!r}")
            s = _sqrt(_qform([g.v for g in G[k]], [g.e for g in G[k]], V), f"slope at {v!r}")
            _ok(ses[i][k], s.v, s.e, f"slope standard error at {v!r}")
            _ok(los[i][k], sl[k].v - q * s.v, sl[k].e + q * s.e, f"slope bound at {v!r}")
            _ok(his[i][k], sl[k].v + q * s.v, sl[k].e + q * s.e, f"slope bound at {v!r}")
        if K > 1:
            _class_sums(sl, G, "slopes", 2 * (b["n"] if avg else 1), den)
        rows_out.append((v, ests[i], ses[i], los[i], his[i]))
    out["me"] = {"x": list(gs.values), "h": h, "rows": rows_out}
    return out


def _class_sums(E, J, what: str, nrows: int, den: float = 1.0) -> None:
    """Class probabilities (or their differences / slopes): the K values sum to one (zero) and the Jacobian's columns sum
    to zero, so the joint covariance J V J' is singular along the all-ones direction (structural check; the tolerance
    covers the roundoff of averaging `nrows` rows and of dividing by a slope's step `den`)."""
    from .predict import PredictionError, _U

    K = len(E)
    target = 1.0 if what == "probabilities" else 0.0
    tol = 64 * (nrows + K + 2) * _U / den + math.fsum(x.e for x in E)
    if abs(math.fsum(x.v for x in E) - target) > tol:
        raise PredictionError("PRED-OUTPUT", f"the class {what} do not sum to {target:g}: not shown")
    for j in range(len(J[0]) if J else 0):
        colv = [J[k][j] for k in range(K)]
        sc = math.fsum(abs(x.v) for x in colv)
        if abs(math.fsum(x.v for x in colv)) > 1e-8 * max(1.0, sc) + math.fsum(x.e for x in colv):
            raise PredictionError("PRED-OUTPUT", f"the class Jacobian of the {what} does not sum to zero over the "
                                  "classes (joint covariance check): not shown")


def _eval_rows(e, rows: list[list[float]], w: list[float] | None, off: float):
    """(E, J) of the target from design rows: the class's mean / class probabilities for each row and their gradients
    in the coefficients, averaged with the normalized weights w (None = equal), with first-order roundoff bounds."""
    from .predict import _Link, _Num, _U, _dot, _gam

    b = e.basis
    cls = b["class"]
    n = len(rows)
    W = math.fsum(w) if w is not None else float(n)
    wn = [x / W for x in w] if w is not None else [1.0 / n] * n
    Ev: list[list[float]] = []
    Ee: list[list[float]] = []
    Jv: list[list[list[float]]] = []
    Je: list[list[list[float]]] = []
    Em: list[list[float]] = []                    # magnitudes R sums: |F_k| + |F_k-1| for cumulative-logit classes
    Jm: list[list[list[float]]] = []
    if cls in MEAN_CLASSES:
        L = _Link(b["link"])
        beta = [float(x) for x in b["coef"]]
        for row in rows:
            m = L.mu(_dot(row, beta, off))
            d1 = L.d1(m.v)
            de = abs(L.dd1(m.v)) * m.e + 4 * _U * abs(d1)
            Ev.append([m.v]); Ee.append([m.e])
            Jv.append([[d1 * x for x in row]]); Je.append([[abs(x) * de + 2 * _U * abs(d1 * x) for x in row]])
        Em, Jm = [[abs(r[0])] for r in Ev], [[[abs(x) for x in r[0]]] for r in Jv]
    elif cls in CUMLOGIT:
        # R averages the cumulative probabilities F_j and their gradients over the rows FIRST and differences the
        # averages (P_k = Fbar_k - Fbar_k-1): its summation roundoff scales with |F_k| + |F_k-1|, not with |P_k|
        for row in rows:
            probs, grads, pm, gm = _clm_point(b, row, magnitudes=True)
            Ev.append([p_.v for p_ in probs]); Ee.append([p_.e for p_ in probs])
            Jv.append([[g.v for g in gk] for gk in grads]); Je.append([[g.e for g in gk] for gk in grads])
            Em.append(pm); Jm.append(gm)
    else:
        for row in rows:
            probs, grads = _mn_point(b, row)
            Ev.append([p_.v for p_ in probs]); Ee.append([p_.e for p_ in probs])
            Jv.append([[g.v for g in gk] for gk in grads]); Je.append([[g.e for g in gk] for gk in grads])
            Em.append([abs(p_.v) for p_ in probs]); Jm.append([[abs(g.v) for g in gk] for gk in grads])
    K, P = len(Ev[0]), len(Jv[0][0])
    fac = 3 * _gam(n + 2) + 8 * _U

    def avg_(vals, errs, mags):
        return _Num(math.fsum(a * x for a, x in zip(wn, vals)),
                    math.fsum(a * x for a, x in zip(wn, errs)) + fac * math.fsum(a * x for a, x in zip(wn, mags)))
    E = [avg_([r[k] for r in Ev], [r[k] for r in Ee], [r[k] for r in Em]) for k in range(K)]
    J = [[avg_([r[k][j] for r in Jv], [r[k][j] for r in Je], [r[k][j] for r in Jm]) for j in range(P)]
         for k in range(K)]
    return E, J


def _point(e, gs, x, raw: Any, what: str):
    """The (E, J) of R's evaluation `raw` = list(E, J[, X]) at focal value x, checked against an independent Python
    evaluation: conditional - from R's design row (checked against the Python rebuild when the terms are plain);
    standardized with plain terms - from every analysed row rebuilt in Python; standardized with spline / I() terms -
    R's averages are taken as computed through the stored basis (declared) and only checked for shape and the class
    sum / Jacobian structure."""
    from .predict import PredictionError, _Num, _U, _ok, _vec

    b, des = e.basis, e.design
    cls = b["class"]
    K = 1 if cls in MEAN_CLASSES else len(b["classes"])
    P = len(b["vcov"])
    if not isinstance(raw, dict):
        raise PredictionError("PRED-OUTPUT", f"the {what} is missing from the computation: not shown")
    Er = _vec(raw.get("E"), K, what)
    Jflat = _vec(raw.get("J"), K * P, what)
    Jr = [Jflat[k * P:(k + 1) * P] for k in range(K)]
    off = math.log(gs.exposure) if cls in MEAN_CLASSES else 0.0
    rows = None
    if gs.target != "average":
        xrow = _vec(raw.get("X"), len(des.x_names), what + " design row")
        if des.spec is not None:
            py = des.spec.row({**gs.settings, gs.focal: x})
            if any(abs(a - c) > 16 * _U * abs(c) for a, c in zip(xrow, py)):
                raise PredictionError("PRED-OUTPUT", "R's design rows differ from the design rebuilt independently: "
                                      "not shown")
        rows = [xrow]
        w = None
    elif des.spec is not None:
        rv = b["rows"]
        rows = [des.spec.row({**{v: rv[v][i] for v in des.variables}, gs.focal: x})
                for i in range(len(rv[gs.focal]))]
        w = row_weights(e)
    if rows is None:
        E = [_Num(v, 0.0) for v in Er]
        J = [[_Num(v, 0.0) for v in r] for r in Jr]
    else:
        E, J = _eval_rows(e, rows, w, off)
        for k in range(K):
            _ok(Er[k], E[k].v, E[k].e, f"{what} at {x!r}")
            for j in range(P):
                _ok(Jr[k][j], J[k][j].v, J[k][j].e, f"{what} gradient at {x!r}")
        E = [_Num(r_, py.e + abs(r_ - py.v)) for r_, py in zip(Er, E)]
        J = [[_Num(r_, py.e + abs(r_ - py.v)) for r_, py in zip(rr, pr)] for rr, pr in zip(Jr, J)]
    if cls in PROB_CLASSES:
        _class_sums(E, J, "probabilities", len(rows) if rows is not None else b["n"])
    return E, J


def _verify_conditional_mean(e, gs, res, out, X, V, q) -> None:
    from .predict import PredictionError, _Link, _Num, _U, _dot, _ok, _qform, _sqrt, _vec

    b = e.basis
    n, pcols = len(gs.values), len(e.design.x_names)
    L = _Link(b["link"])
    beta = [float(x) for x in b["coef"]]
    off = math.log(gs.exposure)
    eta_r = _vec(res.get("eta"), n, "linear predictor")
    fit, lo, hi, se = (_vec(res.get(k), n, k) for k in ("fit", "lo", "hi", "se"))
    pi = gs.interval == "prediction"
    if pi:
        sp, plo, phi = (_vec(res.get(k), n, k) for k in ("se_pred", "plo", "phi"))
        sig = float(b["sigma"])
    elif any(k in res for k in ("plo", "phi", "se_pred")):
        raise PredictionError("PRED-OUTPUT", "the computation returned a prediction interval that was not requested: "
                              "not shown")
    for i, (v, row) in enumerate(zip(gs.values, X)):
        eta = _dot(row, beta, off)
        _ok(eta_r[i], eta.v, eta.e, f"linear predictor at {v!r}")
        s = _sqrt(_qform(row, [0.0] * pcols, V), f"prediction at {v!r}")
        _ok(se[i], s.v, s.e, f"standard error at {v!r}")
        m = L.mu(eta)
        _ok(fit[i], m.v, m.e, f"mean at {v!r}")
        for val, sg, what in ((lo[i], -1, "lower"), (hi[i], 1, "upper")):
            bz = L.inv(eta.v + sg * q * s.v)
            _ok(val, bz, abs(L.d1(bz)) * (eta.e + q * s.e) * (1 + 1e-6) + 4 * _U * abs(bz), f"{what} bound at {v!r}")
        if not lo[i] <= fit[i] <= hi[i]:
            raise PredictionError("PRED-OUTPUT", f"the interval at {v!r} does not contain its estimate: not shown")
        if pi:
            var = _Num(s.v * s.v + sig * sig, 2 * s.v * s.e + 4 * _U * (s.v * s.v + sig * sig))
            spn = _sqrt(var, f"prediction interval at {v!r}")
            _ok(sp[i], spn.v, spn.e, f"predictive standard error at {v!r}")
            _ok(plo[i], eta.v - q * spn.v, eta.e + q * spn.e + 4 * _U * abs(eta.v), f"prediction bound at {v!r}")
            _ok(phi[i], eta.v + q * spn.v, eta.e + q * spn.e + 4 * _U * abs(eta.v), f"prediction bound at {v!r}")
    out.update({"fit": fit, "lo": lo, "hi": hi, "se": se})
    if pi:
        out.update({"plo": plo, "phi": phi, "se_pred": sp})


def _verify_link_contrast(e, gs, c, out, V, q, conf) -> None:
    """Conditional mean classes: the alpha.7 contrast on the link scale (difference / rate ratio / odds ratio)."""
    from .predict import PredictionError, _U, _dot, _ok, _qform, _sqrt, _vec

    b, des = e.basis, e.design
    pcols = len(des.x_names)
    beta = [float(x) for x in b["coef"]]
    if not isinstance(c, dict):
        raise PredictionError("PRED-OUTPUT", "the contrast is missing from the computation: not shown")
    D = _vec(c.get("D"), pcols, "contrast design difference")
    if des.spec is not None:
        ra = des.spec.row({**gs.settings, gs.focal: gs.contrast[0]})
        rb = des.spec.row({**gs.settings, gs.focal: gs.contrast[1]})
        if any(abs(d - (y - x)) > 34 * _U * (abs(x) + abs(y)) for d, x, y in zip(D, ra, rb)):
            raise PredictionError("PRED-OUTPUT", "R's contrast design differs from the independent rebuild: not shown")
    ce = _vec(c.get("link"), 1, "contrast")[0]
    cs = _vec(c.get("se"), 1, "contrast standard error")[0]
    clo, chi = _vec(c.get("lo"), 1, "contrast bound")[0], _vec(c.get("hi"), 1, "contrast bound")[0]
    est = _dot(D, beta)
    _ok(ce, est.v, est.e, "contrast")
    s = _sqrt(_qform(D, [0.0] * pcols, V), "contrast")
    _ok(cs, s.v, s.e, "contrast standard error")
    _ok(clo, est.v - q * s.v, est.e + q * s.e, "contrast bound")
    _ok(chi, est.v + q * s.v, est.e + q * s.e, "contrast bound")
    link = b["link"]
    tr = (lambda z: z) if link == "identity" else math.exp
    try:
        cval = {"estimate": tr(ce), "lo": tr(clo), "hi": tr(chi)}
    except OverflowError:
        raise PredictionError("PRED-OVERFLOW", "the contrast's ratio overflows") from None
    meas = {"identity": "difference in the mean", "log": "ratio of the means (rate ratio)", "logit": "odds ratio"}[link]
    out["contrast"] = {"from": gs.contrast[0], "to": gs.contrast[1], "measure": meas, **cval, "se_link": cs,
                       "interval": f"{conf:.0%} Wald interval on the link scale, transformed"}


def _verify_conditional_probs(e, gs, res, out, X, V, q) -> None:
    from .predict import PredictionError, _Link, _Num, _U, _ok, _qform, _sqrt

    b = e.basis
    cls = b["class"]
    n = len(gs.values)
    classes = [str(x) for x in b["classes"]]
    K = len(classes)
    P = _mat(res.get("p"), n, K, "class probabilities")
    S = _mat(res.get("se"), n, K, "class probability standard errors")
    LO = _mat(res.get("lo"), n, K, "class probability bounds")
    HI = _mat(res.get("hi"), n, K, "class probability bounds")
    for i, (v, row) in enumerate(zip(gs.values, X)):
        probs, grads = (_clm_point if cls in CUMLOGIT else _mn_point)(b, row)
        if abs(math.fsum(P[i]) - 1.0) > 8 * K * _U:
            raise PredictionError("PRED-OUTPUT", f"the class probabilities at {v!r} do not sum to one: not shown")
        for k in range(K):
            _ok(P[i][k], probs[k].v, probs[k].e, f"probability of {classes[k]} at {v!r}")
            s = _sqrt(_qform([g.v for g in grads[k]], [g.e for g in grads[k]], V), f"probability at {v!r}")
            _ok(S[i][k], s.v, s.e, f"standard error of {classes[k]} at {v!r}")
        _prob_bounds(P[i], LO[i], HI[i], probs, grads, classes, v, q, V)
    out.update({"classes": classes, "p": P, "se": S, "lo": LO, "hi": HI})


def _prob_bounds(Pi, LOi, HIi, probs, grads, classes, v, q, V) -> None:
    """Logit-scale (bounded) interval of each class probability from its verified value and SE."""
    from .predict import PredictionError, _Link, _Num, _U, _ok, _qform, _sqrt

    lg = _Link("logit")
    for k in range(len(classes)):
        if not 0 < Pi[k] < 1:
            raise PredictionError("PRED-OUTPUT", f"the probability of {classes[k]} at {v!r} is not inside (0, 1): "
                                  "not shown")
        s = _sqrt(_qform([g.v for g in grads[k]], [g.e for g in grads[k]], V), f"probability at {v!r}")
        pk = probs[k]
        d1 = pk.v * (1 - pk.v)
        lk = _Num(math.log(pk.v / (1 - pk.v)), pk.e / d1 + 4 * _U * abs(math.log(pk.v / (1 - pk.v))))
        sel = _Num(s.v / d1, s.e / d1 + s.v * abs(1 - 2 * pk.v) * pk.e / (d1 * d1) + 4 * _U * s.v / d1)
        for val, sg, what in ((LOi[k], -1, "lower"), (HIi[k], 1, "upper")):
            bz = lg.inv(lk.v + sg * q * sel.v)
            _ok(val, bz, abs(lg.d1(bz)) * (lk.e + q * sel.e) * (1 + 1e-6) + 4 * _U * abs(bz),
                f"{what} bound of {classes[k]} at {v!r}")
        if not LOi[k] <= Pi[k] <= HIi[k]:
            raise PredictionError("PRED-OUTPUT", f"the interval of {classes[k]} at {v!r} does not contain its "
                                  "estimate: not shown")


def _verify_average(e, gs, res, out, V, q) -> None:
    """Standardized grids: each grid value's averaged (E, J) - recomputed from every rebuilt row (plain terms) or taken
    from R (spline / I() terms, declared) - and the SEs and bounds built on them."""
    from .predict import PredictionError, _Link, _Num, _U, _ok, _qform, _sqrt, _vec

    b = e.basis
    cls = b["class"]
    n, P = len(gs.values), len(b["vcov"])
    if cls in MEAN_CLASSES:
        L = _Link(b["link"])
        link = b["link"]
        fit, lo, hi, se = (_vec(res.get(k), n, k) for k in ("fit", "lo", "hi", "se"))
        sem = _vec(res.get("se_response"), n, "standard error (response scale)")
        lk_r = _vec(res.get("link"), n, "link-scale mean")
        G = _mat(res.get("G"), n, P, "gradient of the standardized mean")
        for i, v in enumerate(gs.values):
            E, J = _point(e, gs, v, {"E": fit[i], "J": G[i]}, "standardized mean")
            m, g = E[0], J[0]
            s = _sqrt(_qform([x.v for x in g], [x.e for x in g], V), f"standardized mean at {v!r}")
            _ok(sem[i], s.v, s.e, f"standard error at {v!r}")
            if link == "logit" and not 0 < m.v < 1 or link == "log" and not m.v > 0:
                raise PredictionError("PRED-OUTPUT", f"the standardized mean at {v!r} is outside its range: not shown")
            d1 = L.d1(m.v)
            lk = _Num(L.f(m.v), m.e / abs(d1) + 4 * _U * abs(L.f(m.v)) if link != "identity" else m.e)
            sel = _Num(s.v / d1, s.e / abs(d1) + s.v * abs(L.dd1(m.v)) * m.e / (d1 * d1) + 4 * _U * abs(s.v / d1))
            _ok(lk_r[i], lk.v, lk.e, f"link-scale mean at {v!r}")
            _ok(se[i], sel.v, sel.e, f"link-scale standard error at {v!r}")
            for val, sg, what in ((lo[i], -1, "lower"), (hi[i], 1, "upper")):
                bz = L.inv(lk.v + sg * q * sel.v)
                _ok(val, bz, abs(L.d1(bz)) * (lk.e + q * sel.e) * (1 + 1e-6) + 4 * _U * abs(bz),
                    f"{what} bound at {v!r}")
            if not lo[i] <= fit[i] <= hi[i]:
                raise PredictionError("PRED-OUTPUT", f"the interval at {v!r} does not contain its estimate: not shown")
        out.update({"fit": fit, "lo": lo, "hi": hi, "se": se, "se_response": sem})
        return
    classes = [str(x) for x in b["classes"]]
    K = len(classes)
    Pm = _mat(res.get("p"), n, K, "class probabilities")
    S = _mat(res.get("se"), n, K, "class probability standard errors")
    LO = _mat(res.get("lo"), n, K, "class probability bounds")
    HI = _mat(res.get("hi"), n, K, "class probability bounds")
    JJ = _mat(res.get("J"), n, K * P, "class probability Jacobians")
    for i, v in enumerate(gs.values):
        E, J = _point(e, gs, v, {"E": Pm[i], "J": JJ[i]}, "standardized class probabilities")
        for k in range(K):
            s = _sqrt(_qform([g.v for g in J[k]], [g.e for g in J[k]], V), f"probability at {v!r}")
            _ok(S[i][k], s.v, s.e, f"standard error of {classes[k]} at {v!r}")
        _prob_bounds(Pm[i], LO[i], HI[i], E, J, classes, v, q, V)
    out.update({"classes": classes, "p": Pm, "se": S, "lo": LO, "hi": HI})


def _clm_point(b: dict[str, Any], row: list[float], magnitudes: bool = False):
    """P(Y = k) of the cumulative-logit model at design row `row` (with its intercept column), gradients in
    (thresholds, slopes) order, with first-order roundoff bounds."""
    from .predict import _Link, _Num, _U, _dot

    th = [float(x) for x in b["theta"]]
    beta = [float(x) for x in b["coef"]]
    z = row[1:]
    eta = _dot(z, beta)
    lg = _Link("logit")
    k1 = len(th)
    F, gF = [], []
    for j, t in enumerate(th):
        a = _Num(t - eta.v, eta.e + 2 * _U * (abs(t) + abs(eta.v)))
        Fj = lg.mu(a)
        f = Fj.v * (1 - Fj.v)
        fe = abs(1 - 2 * Fj.v) * Fj.e + 4 * _U * f
        F.append(Fj)
        gF.append([_Num(f if i == j else 0.0, fe if i == j else 0.0) for i in range(k1)]
                  + [_Num(-f * x, abs(x) * fe + 2 * _U * abs(f * x)) for x in z])
    zero = [_Num(0.0, 0.0)] * (k1 + len(z))
    Fs = [_Num(0.0, 0.0)] + F + [_Num(1.0, 0.0)]
    gs_ = [zero] + gF + [zero]
    probs = [_Num(Fs[k + 1].v - Fs[k].v, Fs[k + 1].e + Fs[k].e + 2 * _U * (Fs[k + 1].v + Fs[k].v))
             for k in range(k1 + 1)]
    grads = [[_Num(a.v - c.v, a.e + c.e + 2 * _U * (abs(a.v) + abs(c.v))) for a, c in zip(gs_[k + 1], gs_[k])]
             for k in range(k1 + 1)]
    if magnitudes:            # |F_k| + |F_k-1| and the same for the gradients (the terms R sums before differencing)
        return (probs, grads, [abs(Fs[k + 1].v) + abs(Fs[k].v) for k in range(k1 + 1)],
                [[abs(a.v) + abs(c.v) for a, c in zip(gs_[k + 1], gs_[k])] for k in range(k1 + 1)])
    return probs, grads


def _mn_point(b: dict[str, Any], row: list[float]):
    """Class probabilities of the baseline-category logit model (reference first) and their gradients in the
    class-major coefficient order, with first-order roundoff bounds."""
    from .predict import _Num, _U, _dot

    B = [[float(x) for x in r] for r in b["coef"]]
    es = [_Num(0.0, 0.0)] + [_dot(row, r) for r in B]
    m = max(e.v for e in es)
    ex = [math.exp(e.v - m) for e in es]
    s = math.fsum(ex)
    emax = max(e.e for e in es)
    K = len(es)
    probs = [_Num(x / s, 2 * emax * (x / s) + 8 * K * _U * (x / s)) for x in ex]
    pv = [p.v for p in probs]
    pe = max(p.e for p in probs)
    grads = []
    for k in range(K):
        g = []
        for j in range(1, K):
            c = pv[k] * ((1.0 if k == j else 0.0) - pv[j])
            ce = 3 * pe
            g += [_Num(c * x, abs(x) * ce + 4 * _U * abs(c * x)) for x in row]
        grads.append(g)
    return probs, grads


# ---- payload ----------------------------------------------------------------------------------------------------------
def label(e, alias: str) -> str:
    return e.design.labels.get(alias, alias)


def _z_note(cls: str) -> str | None:
    """42A-01: the large-sample label of normal-quantile intervals (no false exact small-sample claim)."""
    if cls in RE_ZERO or cls == "mmrm":
        return ("Interval: model-based normal-quantile (z) Wald interval with the fixed-effect covariance the result "
                "reports - a large-sample approximation. No Satterthwaite / Kenward-Roger small-sample adjustment is "
                "applied to predictions (the result's coefficient table may use one), so with few participants the "
                "interval can be too narrow; it is not an exact small-sample interval.")
    if cls == "geeglm":
        return ("Interval: robust (sandwich) normal-quantile (z) Wald interval - a large-sample approximation that can "
                "be too narrow with few clusters; not an exact small-sample interval.")
    return None


def _target_text(e, gs, n_rows: int) -> str:
    cls = e.basis["class"]
    if gs.target != "average":
        return _ESTIMAND[cls] + (" [population-averaged target]" if gs.target == "population" else "")
    base = (f"standardized: averaged over the {n_rows:,} analysed rows" + (" weighted by the fit's survey weights"
                                                                           if cls == "svyglm" else "")
            + " with the focal predictor set to each grid value (" + (
                "average of the class probabilities" if cls in PROB_CLASSES else
                "average of the inverse link, not the inverse link of the average") + ")")
    if cls in RE_ZERO:
        base += "; each row's prediction has random effects = 0" + (
            " (identity link: the population-averaged mean)" if cls in ("lmer", "lme") else
            " - NOT marginal over the random effects")
    return base + f" [{_ESTIMAND[cls]}]"


def assemble(result, e, gs, res: dict[str, Any]) -> dict[str, Any]:
    from .binding import rows_identity
    from .payload import Layer, Payload, _dodge
    from .predict import TARGETS

    b, des = e.basis, e.design
    cls = b["class"]
    conf = conf_level(result)
    focal = gs.focal
    fname = label(e, focal)
    avg = gs.target == "average"
    n_rows = int(b.get("n") or 0)
    held = ", ".join(f"{label(e, v)} = {x:g}" if isinstance(x, float) else f"{label(e, v)} = {x}"
                     for v, x in gs.settings.items())
    df = b.get("df")
    dfs = (f"t quantile on {df:g} df" + (" (residual design df: degf - p + 1)" if cls == "svyglm" else
                                          " (residual df)")) if df is not None else \
        "normal quantile (large-sample Wald; no df)"
    source = {"kind": "result_prediction", "result_id": result.id, "result_kind": result.kind,
              "basis": {"class": cls, "binding": b.get("binding"), "formula": b.get("formula"),
                        "predvars": b.get("predvars")},
              "rows": rows_identity(result) or _rows_fp(result),
              "script_sha256": ((result.values.get("analysis_provenance") or {}).get("script_sha256"))}
    factor = des.types[focal] == "factor"
    estimand = _target_text(e, gs, n_rows)
    table: list[dict[str, Any]] = []
    status = "verified: recomputed independently" + ("" if res["rows_rebuilt_in_python"] else
                                                       " (design rows of spline / transformed terms from the stored "
                                                       "basis, which reproduces the fit's design exactly)")
    if avg and not res["rows_rebuilt_in_python"]:
        status += "; row averages computed in R through the stored basis (not rebuilt in Python)"
    survey_avg = (" The analysed sample's covariate values and survey weights are held fixed: the interval reflects "
                  "the design-based uncertainty of the coefficients only and does not include the design variance of "
                  "the averaging population (the second component of survey::svypredmeans) "
                  "[PRED-SURVEY-MARGIN-VARIANCE].") if avg and cls == "svyglm" else ""
    if cls in MEAN_CLASSES:
        link = b["link"]
        has_off = bool(b.get("offset_variables"))
        unit = ("expected count for an exposure of " + format(gs.exposure, "g") if has_off else
                {"identity": "mean outcome", "log": "mean outcome", "logit": "probability of the event"}[link])
        scale = ("response scale" if link == "identity" else f"response scale (inverse {link} link)") + \
            (f"; expected count for an exposure of {gs.exposure:g}" if has_off else "")
        if avg:
            interval = (f"{conf:.0%} delta-method Wald interval of the standardized mean on the link scale, "
                        f"transformed (Jacobian of the averaged mean); {_COV[cls]}; {dfs}; not a prediction interval."
                        + survey_avg)
        else:
            interval = (f"{conf:.0%} Wald interval of the mean on the link scale, transformed; {_COV[cls]}; {dfs}; not "
                        "a prediction interval")
        if gs.interval == "prediction":
            interval = (f"{conf:.0%} PREDICTION interval for one new observation (variance sigma^2 + se^2 of the "
                        f"mean, sigma = {float(b['sigma']):.6g}; {dfs}) drawn with the {conf:.0%} confidence interval of "
                        f"the mean ({_COV[cls]})")
        p = Payload(plot_type="fitted_prediction_grid", mode="fitted",
                    title=f"Predictions over {fname}: {estimand}" + (f" at {held}" if held else ""), source=source,
                    spec={"result_id": result.id, "grid": gs.to_dict(), "route": "basis"}, layers=[], xlab=fname,
                    ylab=unit, scale=scale, interval=interval, teaching_key="fitted_prediction_grid")
        if factor:
            cats = [str(v) for v in gs.values]
            xs = [i + 1.0 for i in range(len(cats))]
            p.x_categories = cats
            p.layers.append(Layer("pred", "pointrange", "model", f"predicted mean with its {conf:.0%} confidence "
                                  "interval", {"x": xs, "xd": xs, "y": res["fit"], "lo": res["lo"], "hi": res["hi"]}))
            if gs.interval == "prediction":
                xd = [x + 0.2 for x in xs]
                p.layers.append(Layer("pi", "pointrange", "model", f"{conf:.0%} prediction interval (new observation)",
                                      {"x": xs, "xd": xd, "y": res["fit"], "lo": res["plo"], "hi": res["phi"]}))
        else:
            xs = [float(v) for v in gs.values]
            if gs.interval == "prediction":
                p.layers.append(Layer("pband", "ribbon", "model", f"{conf:.0%} prediction interval (new observation)",
                                      {"x": xs, "lo": res["plo"], "hi": res["phi"]}))
            p.layers.append(Layer("band", "ribbon", "model", f"{conf:.0%} confidence interval of the mean",
                                  {"x": xs, "lo": res["lo"], "hi": res["hi"]}))
            p.layers.append(Layer("fit", "line", "model", f"predicted {estimand}", {"x": xs, "y": res["fit"]}))
        for i, v in enumerate(gs.values):
            table.append({"x": v, "class": None, "estimate": res["fit"][i], "se": res["se"][i], "se_scale":
                          "link" if link != "identity" else "response", "lower": res["lo"][i], "upper": res["hi"][i],
                          "scale": scale, "interval": "confidence (standardized mean)" if avg else "confidence (mean)",
                          "df": df, "status": status})
            if gs.interval == "prediction":
                table.append({"x": v, "class": None, "estimate": res["fit"][i], "se": res["se_pred"][i],
                              "se_scale": "response", "lower": res["plo"][i], "upper": res["phi"][i], "scale": scale,
                              "interval": "prediction (new observation)", "df": df, "status": status})
    else:
        classes = res["classes"]
        K = len(classes)
        scale = "probability scale (class probabilities sum to one)"
        interval = (f"{conf:.0%} delta-method interval of each class probability on its logit scale, transformed "
                    f"(bounded); {_COV[cls]}; {dfs}; SE on the probability scale"
                    + ("; standardized: Jacobian of the averaged class probabilities" if avg else ""))
        p = Payload(plot_type="fitted_prediction_grid", mode="fitted",
                    title=f"Class probabilities over {fname}: {estimand}" + (f" at {held}" if held else ""),
                    source=source, spec={"result_id": result.id, "grid": gs.to_dict(), "route": "basis",
                                         "classes": classes},
                    layers=[], xlab=fname, ylab="probability", scale=scale, interval=interval,
                    teaching_key="fitted_prediction_grid")
        p.series_order = classes
        p.series_title = "category"
        rows = {c: [] for c in ("series", "x", "xd", "y", "lo", "hi")}
        if factor:
            p.x_categories = [str(v) for v in gs.values]
        for k, cname in enumerate(classes):
            for i in range(len(gs.values)):
                x = i + 1.0 if factor else float(gs.values[i])
                rows["series"].append(cname)
                rows["x"].append(x)
                rows["xd"].append(x + _dodge(K, k) if factor else x)
                rows["y"].append(res["p"][i][k]); rows["lo"].append(res["lo"][i][k]); rows["hi"].append(res["hi"][i][k])
        if factor:
            p.layers.append(Layer("pred", "pointrange", "model", "class probability with its interval", rows))
        else:
            p.layers.append(Layer("band", "ribbon", "model", "interval of the class probability",
                                  {c: rows[c] for c in ("series", "x", "lo", "hi")}))
            p.layers.append(Layer("fit", "line", "model", "predicted class probability",
                                  {c: rows[c] for c in ("series", "x", "y")}))
        for i, v in enumerate(gs.values):
            for k, cname in enumerate(classes):
                table.append({"x": v, "class": cname, "estimate": res["p"][i][k], "se": res["se"][i][k],
                              "se_scale": "probability", "lower": res["lo"][i][k], "upper": res["hi"][i][k],
                              "scale": scale, "interval": "confidence (standardized class probability)" if avg else
                              "confidence (class probability)", "df": df, "status": status})
        p.notes.append("Category order: " + " < ".join(classes) + (" (ordered)." if cls in CUMLOGIT else
                                                                     f" (reference category: {classes[0]})."))
    if not factor:
        obs = b["rows"].get(focal)
        xs = [float(v) for v in gs.values]
        if obs:
            lo_x, hi_x = min(obs), max(obs)
            if any(x < lo_x or x > hi_x for x in xs):
                p.notes.append(f"Part of the grid lies outside the observed range of {fname} ({lo_x:g} to "
                               f"{hi_x:g}): those predictions are extrapolations.")
    p.notes.append(f"Target: {estimand}." + (f" Other predictors held at: {held}." if held else ""))
    if cls in NONLINEAR_RE:
        p.notes.append("This is the prediction for a participant / cluster whose random effects are 0, not the "
                       "population-averaged " + ("probability" if cls == "glmer" else "class probabilities")
                       + "; the marginal target is refused [PRED-MIXED-MARGINAL]. No prediction interval."
                       + (" PQL fit: an approximation." if cls == "mblogit" else ""))
    if cls in ("lmer", "lme"):
        p.notes.append("Random effects are set to 0 (fixed effects only); with an identity link this equals the "
                       "population-averaged mean. The interval reflects the fixed-effect uncertainty only (no random-"
                       "effect or residual variance); it is not a prediction interval.")
    if cls == "mmrm":
        p.notes.append("MMRM: a marginal model without random effects; the prediction is its population mean. The "
                       "interval reflects the fixed-effect uncertainty only; it is not a prediction interval.")
    zn = _z_note(cls)
    if zn:
        p.notes.append(zn)
    if cls == "svyglm":
        p.notes.append("Survey weights and design are those of the fit (unchanged); intervals use the design-based "
                       "covariance and the residual design df." + survey_avg)
    p.notes.append(f"Computed from the stored prediction basis, coefficients and covariance of result {result.id}; "
                   "nothing is refitted. " + status + ".")
    if gs.target == "population":
        p.notes.append(f"{TARGETS['population']}.")
    p.verification = ["design reproduction: the stored terms rebuild the fit's own design on its analysed rows "
                      "(exact check sums)", "estimates, SEs and bounds recomputed independently in Python",
                      "design rows rebuilt in Python" if res["rows_rebuilt_in_python"] else
                      "design rows of spline / transformed terms: NOT rebuilt in Python (stored basis, R)"]
    if avg:
        p.verification.append("standardized averages: every analysed row rebuilt and averaged in Python"
                              if res["rows_rebuilt_in_python"] else
                              "standardized averages and their Jacobians over spline / transformed rows: computed in R "
                              "through the stored basis, NOT rebuilt in Python (SEs and bounds built on them are)")
    if cls in PROB_CLASSES:
        p.verification.append("class probabilities sum to one and their Jacobian columns sum to zero (joint covariance "
                              "singular along the all-ones direction)")
    marginal = None
    me = res.get("me")
    if me:
        h = me["h"]
        if cls in MEAN_CLASSES:
            marginal = {"x": [r[0] for r in me["rows"]], "effect": [r[1][0] for r in me["rows"]],
                        "se": [r[2][0] for r in me["rows"]], "lo": [r[3][0] for r in me["rows"]],
                        "hi": [r[4][0] for r in me["rows"]],
                        "units": f"change in the {p.ylab} per one unit of {fname}"
                        + (" (standardized: averaged over the analysed rows)" if avg else ""),
                        "method": f"central difference of the {'standardized ' if avg else ''}mean through the "
                                  f"stored basis, step h = {h:.6g} (truncation O(h^2); exact for a focal predictor "
                                  "entering linearly with the identity link, apart from rounding)",
                        "interval": f"{conf:.0%} delta-method Wald interval on the response scale ({dfs})"}
        else:
            classes = res["classes"]
            xs, cl, ef, se_, lo_, hi_ = [], [], [], [], [], []
            for v, est, se, lo, hi in me["rows"]:
                for k, c in enumerate(classes):
                    xs.append(v); cl.append(c); ef.append(est[k]); se_.append(se[k]); lo_.append(lo[k]); hi_.append(hi[k])
            marginal = {"x": xs, "class": cl, "classes": classes, "effect": ef, "se": se_, "lo": lo_, "hi": hi_,
                        "units": f"change in each class probability per one unit of {fname}"
                        + (" (standardized: averaged over the analysed rows)" if avg else ""),
                        "method": f"central difference of the {'standardized ' if avg else ''}class probabilities "
                                  f"through the stored basis, step h = {h:.6g} (truncation O(h^2)); the class slopes "
                                  "sum to zero",
                        "interval": f"{conf:.0%} delta-method Wald interval on the probability scale ({dfs})"}
    return {"payload": p, "marginal": marginal, "contrast": res.get("contrast"), "request": gs.to_dict(),
            "table": table, "code": r_code(result, e, gs)}
