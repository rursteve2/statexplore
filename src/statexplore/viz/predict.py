"""Editable prediction grids, standardized predictions, contrasts and marginal effects of stored model results
(REQ-10 / D-10, EXT-A5-02).

Nothing is refitted. A prediction at a user-chosen grid needs only what the fit stored with its plot data in the same R
run: the coefficients, the covariance the result reports (`vcov`, EXT-A3-03), the link, and (Alpha.6) the design
structure and the analysed rows' predictor values (`analysis.plots._DESIGN_R`). The result must first pass the Studio's
complete verification (binding, data identity, script fingerprint, covariance, design / row / exposure fingerprints).

Targets (declared before anything is computed):

* ``conditional`` - the mean at the grid value of the focal predictor with every other predictor held at an explicit,
  displayed value (default: the analysed-sample mean of a numeric predictor, the reference level of a factor);
* ``average`` - the standardized (marginal) mean: the model's mean for every analysed row with the focal predictor set
  to the grid value, averaged over the analysed rows (average of the inverse link, not the inverse link of the
  average). Its interval is the delta-method Wald interval on the link scale of the averaged mean, transformed.

Exposure: offset models predict the expected count for the stated exposure (default 1 = the rate per one unit of
exposure), for every row of a standardized prediction. Effects: the slope of the mean in a numeric focal predictor
(response scale, delta method; only when the focal predictor enters every term linearly), and a contrast between two
focal values or factor levels (conditional: on the link scale, as a difference / rate ratio / odds ratio; average: the
difference of the averaged means, delta method).

Generation and verification (EXT-A5-02): the request is validated BEFORE R runs (focal values finite or existing levels,
distinct, 1..1000 in the requested order; settings complete and valid; exposure finite and positive; contrast endpoints
valid, their difference finite; every linear predictor and mean finite: an overflow is refused); R then builds the
design rows NATIVELY with model.matrix from the stored term structure and computes the grid; the output must have
exactly the requested order and cardinality, finite values, and agree with an independent Python computation
(`DesignSpec` rows, the same formulas) within roundoff bounds. Reproducing the stored band is NOT the acceptance test.

Refused with a stable capability identifier and reason: mixed models and GEE (PRED-MIXED, PRED-GEE), ordinal /
multinomial class probabilities (PRED-CLASS-PROB), ANOVA cell means (PRED-ANOVA-EMM), survey-weighted models
(PRED-SURVEY), other analyses (PRED-NOT-MODEL), links other than identity / log / logit (PRED-LINK), fits without the
stored covariance (PRED-NO-COVARIANCE) or design (PRED-NO-DESIGN: only the one-linear-predictor grid of an earlier
fit), non-reconstructible terms (PRED-TERM-UNSUPPORTED), non-treatment contrasts (PRED-CONTRASTS), standardized
predictions without stored rows or with prior weights (PRED-NO-ROWS, PRED-WEIGHTED), slopes of a focal predictor
that enters non-linearly (PRED-SLOPE-NONLINEAR), grids beyond the budget (PRED-BUDGET), invalid requests
(PRED-REQUEST) and overflow (PRED-OVERFLOW). No prediction intervals, no simultaneous intervals.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from .design import DesignError, DesignSpec
from .payload import Layer, Payload, PayloadError

ELIGIBLE_KINDS = ("lm", "lm_robust", "logistic", "glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma")
# alpha.7: kinds that may carry a stored prediction basis (analysis.pred_basis) for the viz.predict_basis route
BASIS_KINDS = ("mixed_model", "ordinal_reg", "multinom_reg", "survey")
# pre-beta (42A-03): the basis route also offers standardized targets, class-probability contrasts and slopes
# (viz.predict_basis); mmrm / clmm / mblogit fits store a basis too
LINKS = ("identity", "log", "logit")
MAX_GRID = 1000
ROW_BUDGET = 200_000          # standardized predictions: analysed rows x grid values computed in one request
TARGETS = {"conditional": "conditional mean at the stated values of the other predictors",
           "average": "standardized mean: averaged over the analysed rows (average of the inverse link)",
           # alpha.7 (REQ-10, decision 3): mixed / MMRM / GEE only (viz.predict_basis); refused for GLMM / CLMM /
           # mblogit (PRED-MIXED-MARGINAL)
           "population": "population-averaged mean (marginal over random effects / clusters) at the stated values"}
INTERVALS = {"confidence": "confidence interval of the mean (default)",
             # alpha.7: opt-in only; Gaussian identity-link lm with its residual variance (sigma^2 + se^2, t df)
             "prediction": "prediction interval for one new observation (lm only)"}
REFUSED_KINDS = {
    "mixed_model": ("PRED-MIXED", "this mixed model has no stored prediction basis: a historical result (lme4 / nlme "
                    "/ glmer fitted before alpha.7; mmrm / clmm / mblogit fitted before the pre-beta release) is kept "
                    "unchanged and the Studio never refits it; run the analysis again (an explicit refit, a separate "
                    "new result) for predictions"),
    "ordinal_reg": ("PRED-CLASS-PROB", "this ordinal model has no stored prediction basis (thresholds, slopes and "
                    "their covariance; fitted before alpha.7): run the analysis again"),
    "multinom_reg": ("PRED-CLASS-PROB", "this multinomial model has no stored prediction basis (fitted before "
                     "alpha.7): run the analysis again"),
    "anova_oneway": ("PRED-ANOVA-EMM", "ANOVA cell means come from emmeans on the fitted object; use the stored cell "
                     "means panel"),
    "anova_factorial": ("PRED-ANOVA-EMM", "ANOVA cell means come from emmeans on the fitted object; use the stored "
                        "cell means panel"),
    "anova_welch": ("PRED-ANOVA-EMM", "Welch ANOVA has separate variances per group; use the stored group means panel"),
    "survey": ("PRED-SURVEY", "this survey result has no stored prediction basis (only survey-weighted linear and "
               "logistic regressions fitted since alpha.7 have one); no unverified weighted prediction is drawn"),
}


class PredictionError(PayloadError):
    def __init__(self, capability: str, message: str):
        super().__init__(f"{message} [{capability}]")
        self.capability = capability


@dataclass
class GridSpec:
    values: list[Any] = field(default_factory=list)      # focal values: numbers (numeric) or level labels (factor)
    exposure: float = 1.0                                 # offset models: predictions for this exposure
    contrast: tuple[Any, Any] | None = None               # (a, b): effect of moving the focal value from a to b
    focal: str | None = None                              # alias; default: the stored grid predictor / first predictor
    settings: dict[str, Any] = field(default_factory=dict)   # alias -> value of the other predictors (conditional)
    target: str = "conditional"
    interval: str = "confidence"                          # alpha.7: "prediction" is opt-in (lm only)

    def to_dict(self) -> dict[str, Any]:
        d = {"values": [v if isinstance(v, str) else float(v) for v in self.values],
             "exposure": float(self.exposure), "contrast": list(self.contrast) if self.contrast else None,
             "focal": self.focal, "settings": dict(sorted(self.settings.items())), "target": self.target}
        if self.interval != "confidence":                 # alpha.6 requests keep their identity
            d["interval"] = self.interval
        return d


@dataclass
class Eligibility:
    ok: bool
    capability: str
    reason: str
    design: DesignSpec | None = None
    legacy: bool = False                 # an earlier fit: one linear predictor, no stored design (conditional only)
    route: str = "design"                # alpha.7: "basis" = the stored prediction basis (viz.predict_basis)
    basis: dict[str, Any] | None = None


def assess(result) -> Eligibility:
    """Eligibility of `result` for editable predictions, with a stable capability identifier."""
    from . import predict_basis as PB

    kind = getattr(result, "kind", None)
    v = result.values if isinstance(result.values, dict) else {}
    if kind in BASIS_KINDS and PB.basis_of(result) is not None:
        return PB.assess(result)          # alpha.7: mixed / GEE / survey / class probabilities from the stored basis
    if kind in REFUSED_KINDS:
        cap, why = REFUSED_KINDS[kind]
        eng = str((result.inputs or {}).get("engine", "") or ((result.inputs or {}).get("spec") or {}).get("engine", "")
                  if isinstance(result.inputs, dict) else "")
        if kind == "mixed_model" and eng.startswith("gee") or \
                kind == "mixed_model" and (v.get("plot_data") or {}).get("estimator") == "gee":
            cap, why = "PRED-GEE", ("this GEE model has no stored prediction basis (a historical result fitted before "
                                    "alpha.7, kept unchanged): run the analysis again (a separate new result); the "
                                    "Studio never refits")
        elif kind == "mixed_model" and eng in ("mmrm", "clmm", "mblogit"):
            why = (f"this {eng} fit has no stored prediction basis (a historical result fitted before the pre-beta "
                   "release, kept unchanged; new fits store one): run the analysis again (a separate new result); the "
                   "Studio never refits")
        return Eligibility(False, cap, why)
    if kind not in ELIGIBLE_KINDS:
        return Eligibility(False, "PRED-NOT-MODEL", f"editable predictions are defined for ordinary regression models, "
                           f"not for a {kind} result")
    pd_ = v.get("plot_data")
    if not isinstance(pd_, dict) or pd_.get("status") != "ok" or pd_.get("kind") != "model":
        return Eligibility(False, "PRED-NO-DESIGN", "this result has no stored model plot data")
    if pd_.get("vcov") is None or not pd_.get("coef_names"):
        return Eligibility(False, "PRED-NO-COVARIANCE", "this result was fitted before the coefficient covariance was "
                           "stored with its plot data; run the analysis again to predict from it")
    if pd_.get("link") not in LINKS:
        return Eligibility(False, "PRED-LINK", f"the {pd_.get('link')} link is not supported for predictions here")
    try:
        spec = DesignSpec.from_plot_data(pd_)
    except DesignError as e:
        if e.capability == "PRED-TERM-UNSUPPORTED" and PB.basis_of(result) is not None:
            return PB.assess(result)      # alpha.7: spline terms through the stored basis (knots stored)
        if e.capability == "PRED-NO-DESIGN" and _legacy_linear(pd_):
            g = pd_["grid"]
            spec = DesignSpec(variables=[g["predictor"]], types={g["predictor"]: "numeric"}, levels={},
                              terms=[(g["predictor"], [(g["predictor"], 1)])], intercept=True,
                              x_names=["(Intercept)", g["predictor"]])
            spec._cols = spec._columns()
            return Eligibility(True, "PRED-LEGACY-LINEAR", "an earlier fit: predictions over its one linear predictor "
                               "(conditional only; no stored rows)", spec, legacy=True)
        return Eligibility(False, e.capability, str(e))
    if not _coef_matches_design(result, pd_, spec):
        return Eligibility(False, "PRED-NO-DESIGN", "the stored coefficients are not in the order of the design columns "
                           "(e.g. an aliased coefficient): predictions are not computed")
    if not spec.variables:
        return Eligibility(False, "PRED-REQUEST", "the model has no predictor")
    return Eligibility(True, "PRED-OK", "predictions of the stored fit (no refit): conditional or standardized "
                       "targets, contrasts and slopes", spec)


def _canon(name: str) -> str:
    """R's sx_canon_names: interaction parts sorted (the identity's canonical design-column names)."""
    return ":".join(sorted(name.replace("sx_timef", "sx_time").split(":")))


def _coef_matches_design(result, pd_: dict[str, Any], spec: DesignSpec) -> bool:
    """One finite coefficient per rebuilt design column (no aliased coefficient), and the rebuilt columns are the fit
    identity's design columns (canonical names)."""
    coef = pd_.get("coef") or []
    if len(coef) != len(spec.x_names) or len(pd_.get("coef_names") or []) != len(coef) or any(
            not isinstance(c, (int, float)) or isinstance(c, bool) or not math.isfinite(c) for c in coef):
        return False
    ident = result.values.get("identity") if isinstance(result.values.get("identity"), dict) else {}
    cols = ident.get("design_columns")
    cols = cols if isinstance(cols, list) else [cols]
    return sorted(_canon(n) for n in spec.x_names) == sorted(str(c) for c in cols)


def eligibility(result) -> tuple[bool, str]:
    """(eligible, reason) for an editable prediction grid of `result` (kept for callers of earlier releases)."""
    e = assess(result)
    return e.ok, e.reason if e.ok else f"{e.reason} [{e.capability}]"


def _legacy_linear(pd_: dict[str, Any]) -> bool:
    g = pd_.get("grid")
    if not isinstance(g, dict):
        return False
    X = g.get("X")
    names = ["(Intercept)", g.get("predictor")]
    return (len(pd_.get("coef") or []) == 2 and list(g.get("X_names") or []) == names
            and isinstance(X, list) and len(X) == len(g.get("x") or [])
            and all(isinstance(r, list) and r == [1.0, x] for r, x in zip(X, g["x"])))


def has_prediction_basis(result) -> bool:
    """alpha.7: a result of a basis kind (ordinal / multinomial / mixed / survey) with a stored prediction basis (the
    Studio lists it even without plot data; eligibility is still decided by `assess`)."""
    from .predict_basis import has_basis

    return getattr(result, "kind", None) in BASIS_KINDS and has_basis(result)


def has_offset(result) -> bool:
    e = assess(result)
    if e.ok and e.route == "basis":
        return bool(e.basis.get("offset_variables"))
    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else None
    return bool(isinstance(pd_, dict) and pd_.get("has_offset"))


def observed_values(result, focal: str) -> list | None:
    """The analysed values of the focal predictor (grid range), from the stored rows of either route."""
    e = assess(result)
    if e.ok and e.route == "basis":
        return (e.basis.get("rows") or {}).get(focal)
    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else {}
    rows = pd_.get("row_vars")
    return rows.get(focal) if isinstance(rows, dict) else (pd_.get("grid") or {}).get("x")


def default_focal(result) -> str | None:
    e = assess(result)
    if not e.ok:
        return None
    if e.route == "basis":
        return e.design.variables[0]
    g = result.values["plot_data"].get("grid")
    if isinstance(g, dict) and g.get("predictor") in e.design.variables:
        return g["predictor"]
    return e.design.variables[0]


def default_settings(result, focal: str) -> dict[str, Any]:
    """The displayed default values of the other predictors: the analysed-sample mean (numeric) / reference level."""
    e = assess(result)
    if not e.ok:
        return {}
    if e.route == "basis":
        from .predict_basis import default_settings as basis_defaults

        return basis_defaults(e, focal)
    rows = result.values["plot_data"].get("row_vars")
    out = {}
    for v in e.design.variables:
        if v == focal:
            continue
        if e.design.types[v] == "factor":
            out[v] = e.design.levels[v][0]
        elif isinstance(rows, dict) and isinstance(rows.get(v), list) and rows[v]:
            out[v] = math.fsum(rows[v]) / len(rows[v])
    return out


# ---- request validation (before R) --------------------------------------------------------------------------------------

def _finite(v: Any, what: str) -> float:
    if isinstance(v, bool) or v is None:
        raise PredictionError("PRED-REQUEST", f"{what} must be a finite number")
    try:
        f = float(v)
    except (TypeError, ValueError, OverflowError):
        raise PredictionError("PRED-REQUEST", f"{what} must be a finite number") from None
    if not math.isfinite(f):
        raise PredictionError("PRED-REQUEST", f"{what} must be a finite number (got {v!r})")
    return f


def _focal_value(spec: DesignSpec, focal: str, v: Any, what: str) -> Any:
    if spec.types[focal] == "factor":
        if str(v) not in spec.levels[focal]:
            raise PredictionError("PRED-REQUEST", f"{what}: {v!r} is not a level of the focal predictor in the fit")
        return str(v)
    return _finite(v, what)


def validate(result, gs: GridSpec) -> tuple[Eligibility, GridSpec]:
    """The checked, completed request (settings filled with the displayed defaults) or PredictionError."""
    e = assess(result)
    if not e.ok:
        raise PredictionError(e.capability, e.reason)
    if e.route == "basis":
        from .predict_basis import validate as basis_validate

        return basis_validate(result, e, gs)
    spec, pd_ = e.design, result.values["plot_data"]
    focal = gs.focal or default_focal(result)
    if focal not in spec.variables:
        raise PredictionError("PRED-REQUEST", f"{focal!r} is not a predictor of this model")
    if gs.target not in TARGETS:
        raise PredictionError("PRED-REQUEST", f"unknown prediction target {gs.target!r}")
    if not isinstance(gs.values, (list, tuple)) or not 1 <= len(gs.values) <= MAX_GRID:
        raise PredictionError("PRED-REQUEST", f"the grid needs 1 to {MAX_GRID} focal values")
    vals = [_focal_value(spec, focal, v, "a grid value") for v in gs.values]
    if len(set(vals)) != len(vals):
        raise PredictionError("PRED-REQUEST", "the grid values must be distinct")
    expo = _finite(gs.exposure, "the exposure")
    if not expo > 0 or not math.isfinite(math.log(expo)):
        raise PredictionError("PRED-REQUEST", "the exposure must be a positive finite number")
    if not pd_.get("has_offset") and expo != 1.0:
        raise PredictionError("PRED-REQUEST", "this model has no offset: an exposure cannot be set")
    settings = {}
    unknown = set(gs.settings) - set(spec.variables)
    if unknown or focal in gs.settings:
        raise PredictionError("PRED-REQUEST", f"settings for variables that are not other predictors: "
                              f"{sorted(unknown | ({focal} & set(gs.settings)))}")
    if gs.target == "conditional":
        defaults = default_settings(result, focal)
        for v in spec.variables:
            if v == focal:
                continue
            val = gs.settings.get(v, defaults.get(v))
            if val is None:
                raise PredictionError("PRED-REQUEST", f"choose a value for {v}")
            settings[v] = (str(val) if spec.types[v] == "factor" else _finite(val, f"the value of {v}"))
            if spec.types[v] == "factor" and settings[v] not in spec.levels[v]:
                raise PredictionError("PRED-REQUEST", f"{val!r} is not a level of {v}")
    else:
        if e.legacy:
            raise PredictionError("PRED-NO-ROWS", "standardized predictions need the analysed rows stored with the fit "
                                  "(fitted before Alpha.6)")
        if gs.settings:
            raise PredictionError("PRED-REQUEST", "a standardized prediction averages over the analysed rows: other "
                                  "predictors are not set")
        d = pd_.get("design") or {}
        if d.get("weighted"):
            raise PredictionError("PRED-WEIGHTED", "the fit has prior weights: an unweighted average over its rows is "
                                  "not its standardized mean")
        rows = pd_.get("row_vars")
        if not isinstance(rows, dict) or any(not isinstance(rows.get(v), list) for v in spec.variables):
            raise PredictionError("PRED-NO-ROWS", "the analysed rows are not stored with this fit (n above "
                                  "the storage limit): standardized predictions are not available")
        n = len(rows[spec.variables[0]])
        if n * (len(vals) + (2 if gs.contrast else 0)) > ROW_BUDGET:
            raise PredictionError("PRED-BUDGET", f"{n:,} rows x {len(vals)} grid values exceed the budget of "
                                  f"{ROW_BUDGET:,} row predictions: use fewer grid values")
    con = None
    if gs.contrast is not None:
        if not isinstance(gs.contrast, (list, tuple)) or len(gs.contrast) != 2:
            raise PredictionError("PRED-REQUEST", "a contrast needs two focal values")
        con = tuple(_focal_value(spec, focal, c, "a contrast end point") for c in gs.contrast)
        if con[0] == con[1]:
            raise PredictionError("PRED-REQUEST", "a contrast needs two different focal values")
        if spec.types[focal] == "numeric" and not math.isfinite(con[1] - con[0]):
            raise PredictionError("PRED-OVERFLOW", "the contrast's difference overflows: choose end points of a "
                                  "representable distance")
    _pi_check(result, e, gs)
    out = GridSpec(values=vals, exposure=expo, contrast=con, focal=focal, settings=settings, target=gs.target,
                   interval=gs.interval)
    _overflow_check(result, e, out)
    return e, out


def _pi_check(result, e: Eligibility, gs: GridSpec) -> None:
    """alpha.7 (REQ-10, decision 3): a prediction interval is opt-in and needs a predictive variance source: only the
    Gaussian identity-link ordinary lm (unweighted), conditional target, with its residual SD stored at fit time, which
    must agree with the stored residuals (sum of squares / residual df)."""
    if gs.interval == "confidence":
        return
    if gs.interval != "prediction":
        raise PredictionError("PRED-REQUEST", f"unknown interval type {gs.interval!r}")
    pd_ = result.values["plot_data"]
    if result.kind != "lm" or pd_.get("link") != "identity":
        raise PredictionError("PRED-PI-UNSUPPORTED", "a prediction interval needs a predictive variance source: only "
                              "the Gaussian identity-link ordinary lm (residual variance, t df) has one here"
                              + (" (robust lm: its HC covariance does not define a constant residual variance)"
                                 if result.kind == "lm_robust" else ""))
    if gs.target != "conditional":
        raise PredictionError("PRED-PI-UNSUPPORTED", "a prediction interval is defined for a conditional prediction "
                              "(one new observation at stated values), not for a standardized mean")
    if (pd_.get("design") or {}).get("weighted"):
        raise PredictionError("PRED-PI-UNSUPPORTED", "the fit has prior weights: the variance of a new observation "
                              "depends on its weight, which is not defined here")
    sig, df = pd_.get("sigma"), pd_.get("quantile_df")
    if not isinstance(sig, (int, float)) or isinstance(sig, bool) or not math.isfinite(sig) or sig < 0 or df is None:
        raise PredictionError("PRED-PI-NO-VARIANCE", "the residual SD (sigma) is not stored with this fit (fitted "
                              "before alpha.7): run the analysis again for a prediction interval")
    res = pd_.get("residual")
    if isinstance(res, list) and res and all(isinstance(r, (int, float)) for r in res):
        ss = math.fsum(r * r for r in res) / float(df)
        bound = (2 * _gam(len(res) + 1) + 8 * _U) * ss
        if abs(sig * sig - ss) > bound:
            raise PredictionError("PRED-PI-NO-VARIANCE", "the stored residual SD does not agree with the stored "
                                  "residuals (sum of squares / residual df): no prediction interval")


def _overflow_check(result, e: Eligibility, gs: GridSpec) -> None:
    """Every design row, linear predictor and mean of the request is finite (before R)."""
    pd_ = result.values["plot_data"]
    b, inv, off = pd_["coef"], _INV[pd_["link"]], math.log(gs.exposure)
    for v in list(gs.values) + (list(gs.contrast) if gs.contrast else []):
        for row in _rows_for(result, e, gs, v):
            _eta_mu(row, b, off, inv, v)


def _eta_mu(row: list[float], b: list[float], off: float, inv, v: Any) -> tuple[float, float]:
    try:
        if any(not math.isfinite(x) for x in row):
            raise OverflowError
        eta = math.fsum(x * c for x, c in zip(row, b)) + off
        mu = inv(eta)
        if not (math.isfinite(eta) and math.isfinite(mu)):
            raise OverflowError
    except OverflowError:
        raise PredictionError("PRED-OVERFLOW", f"the prediction at {v!r} overflows (its linear predictor or mean is not "
                              "a finite number)") from None
    return eta, mu


def _values_for(result, e: Eligibility, gs: GridSpec, v: Any) -> list[dict[str, Any]]:
    """The predictor values of every row the prediction at focal value v averages over (conditional: one row)."""
    if gs.target == "conditional":
        return [{**gs.settings, gs.focal: v}]
    rows = result.values["plot_data"]["row_vars"]
    n = len(rows[e.design.variables[0]])
    return [{**{w: rows[w][i] for w in e.design.variables}, gs.focal: v} for i in range(n)]


def _rows_for(result, e: Eligibility, gs: GridSpec, v: Any) -> list[list[float]]:
    try:
        return [e.design.row(d) for d in _values_for(result, e, gs, v)]
    except (DesignError, OverflowError, ValueError) as err:
        raise PredictionError("PRED-OVERFLOW" if isinstance(err, OverflowError) else "PRED-REQUEST",
                              f"the design row at {v!r} cannot be built: {err}") from None


# ---- R code (native model.matrix + matrix algebra on the stored coefficients and covariance) ---------------------------

_INV = {"identity": lambda e: e, "log": math.exp, "logit": lambda e: 1 / (1 + math.exp(-e))}
_D1 = {"identity": lambda m: 1.0, "log": lambda m: m, "logit": lambda m: m * (1 - m)}             # dmu/deta (by mu)
_D2 = {"identity": lambda m: 0.0, "log": lambda m: m, "logit": lambda m: m * (1 - m) * (1 - 2 * m)}
_LINKF = {"identity": lambda m: m, "log": math.log, "logit": lambda m: math.log(m / (1 - m))}


def _r_num(xs) -> str:
    return "c(" + ", ".join(repr(float(x)) for x in xs) + ")"


def _r_str(xs) -> str:
    from ..rbridge.codegen import r_str

    return "c(" + ", ".join(r_str(str(x)) for x in xs) + ")"


def _r_col(spec: DesignSpec, v: str, vals: list) -> str:
    return _r_str(vals) if spec.types[v] == "factor" else _r_num(vals)


def slope_ok(spec: DesignSpec, focal: str) -> bool:
    """The focal predictor enters every design column at most linearly (numeric, no polynomial term)."""
    if spec.types.get(focal) != "numeric":
        return False
    return not any(v != focal and v.startswith("poly(") and f"({focal}," in v for _, parts in spec.terms
                   for v, _ in parts)


def r_code(result, e: Eligibility, gs: GridSpec) -> str:
    """The worker code: builds the design rows natively (model.matrix of the stored terms, factor levels and treatment
    contrasts) and computes predictions, intervals, slopes and contrasts from the stored coefficients and covariance.
    It fits nothing and reads no data file."""
    from ..rbridge.codegen import r_str

    pd_ = result.values["plot_data"]
    spec = e.design
    b = pd_["coef"]
    p = len(b)
    V = pd_["vcov"] if p > 1 or isinstance(pd_["vcov"][0], list) else [pd_["vcov"]]
    conf = pd_.get("conf") or 0.95
    df = pd_.get("quantile_df")
    q = f"stats::qt({(1 + conf) / 2!r}, {float(df)!r})" if df is not None else f"stats::qnorm({(1 + conf) / 2!r})"
    link = pd_["link"]
    inv = {"identity": "function(e) e", "log": "exp", "logit": "stats::plogis"}[link]
    lnk = {"identity": "function(m) m", "log": "log", "logit": "stats::qlogis"}[link]
    d1 = {"identity": "function(m) rep(1, length(m))", "log": "function(m) m", "logit": "function(m) m * (1 - m)"}[link]
    d2 = {"identity": "function(m) rep(0, length(m))", "log": "function(m) m",
          "logit": "function(m) m * (1 - m) * (1 - 2 * m)"}[link]
    lv = {v: spec.levels[v] for v in spec.variables if spec.types[v] == "factor"}
    tl = [t for t, _ in spec.terms]
    L = [
        "sx_result <- local({",
        f"sx_b <- {_r_num(b)}",
        f"sx_V <- matrix({_r_num([x for row in V for x in row])}, nrow = {p}, byrow = TRUE)",
        f"sx_q <- {q}; sx_inv <- {inv}; sx_lnk <- {lnk}; sx_d1 <- {d1}; sx_d2 <- {d2}",
        f"sx_off <- log({float(gs.exposure)!r})",
        "sx_lv <- list(" + ", ".join(f"{v} = {_r_str(l_)}" for v, l_ in lv.items()) + ")",
        f"sx_tf <- stats::reformulate({_r_str(tl) if tl else 'character()'}, intercept = "
        f"{'TRUE' if spec.intercept else 'FALSE'})",
        f"sx_xn <- {_r_str(spec.x_names)}",
        "sx_mm <- function(nd) { for (v in names(sx_lv)) nd[[v]] <- factor(nd[[v]], levels = sx_lv[[v]])",
        "  X <- stats::model.matrix(sx_tf, nd, contrasts.arg = if (length(sx_lv)) lapply(sx_lv, function(l) "
        "\"contr.treatment\") else NULL)",
        "  if (!identical(colnames(X), sx_xn)) stop(\"the rebuilt design columns differ from the fit's\")",
        "  unname(X[, , drop = FALSE]) }",
        "sx_qf <- function(G) sqrt(rowSums((G %*% sx_V) * G))   # x'Vx per row; never clamped",
    ]
    focal = gs.focal
    others = [v for v in spec.variables if v != focal]
    if gs.target == "conditional":
        L.append("sx_nd <- function(x) { nd <- data.frame(sx_f = x, stringsAsFactors = FALSE); "
                 f"names(nd) <- {r_str(focal)}")
        for v in others:
            val = gs.settings[v]
            L.append(f"  nd[[{r_str(v)}]] <- " + (r_str(str(val)) if spec.types[v] == "factor" else repr(float(val))))
        L.append("  nd }")
    else:
        rows = pd_["row_vars"]
        L.append("sx_rows <- data.frame(" + ", ".join(f"{v} = {_r_col(spec, v, rows[v])}" for v in spec.variables)
                 + ", stringsAsFactors = FALSE)")
        L.append("sx_nd <- function(x) { nd <- sx_rows; nd[[" + r_str(focal) + "]] <- rep(x, nrow(nd)); nd }")
    gv = _r_col(spec, focal, gs.values)
    if gs.target == "conditional":
        L += [
            f"sx_x <- {gv}",
            "sx_X <- sx_mm(sx_nd(sx_x)); sx_eta <- drop(sx_X %*% sx_b) + sx_off; sx_se <- sx_qf(sx_X)",
            "sx_out <- list(x = I(sx_x), eta = I(sx_eta), se = I(sx_se), fit = I(sx_inv(sx_eta)),",
            "  lo = I(sx_inv(sx_eta - sx_q * sx_se)), hi = I(sx_inv(sx_eta + sx_q * sx_se)), quantile = sx_q,",
            "  X = sx_X)",
        ]
        if gs.interval == "prediction":       # alpha.7: opt-in PI of the Gaussian lm (sigma^2 + se^2, t df)
            L += [f"sx_sig <- {float(pd_['sigma'])!r}; sx_sp <- sqrt(sx_se^2 + sx_sig^2)",
                  "sx_out$se_pred <- I(sx_sp); sx_out$plo <- I(sx_eta - sx_q * sx_sp); "
                  "sx_out$phi <- I(sx_eta + sx_q * sx_sp)"]
    else:
        L += [
            f"sx_x <- {gv}",
            "sx_avg <- function(x) { X <- sx_mm(sx_nd(x)); eta <- drop(X %*% sx_b) + sx_off; m <- sx_inv(eta)",
            "  g <- colMeans(X * sx_d1(m)); mm <- mean(m); list(m = mm, g = g) }",
            "sx_av <- lapply(as.list(sx_x), sx_avg)",
            "sx_m <- vapply(sx_av, function(a) a$m, 0); sx_G <- do.call(rbind, lapply(sx_av, function(a) a$g))",
            "sx_sem <- sx_qf(sx_G)                                   # SE of the averaged mean (response scale)",
            "sx_lk <- sx_lnk(sx_m); sx_sel <- sx_sem / sx_d1(sx_m)  # delta method onto the link scale",
            "sx_out <- list(x = I(sx_x), fit = I(sx_m), se_response = I(sx_sem), link = I(sx_lk), se = I(sx_sel),",
            "  lo = I(sx_inv(sx_lk - sx_q * sx_sel)), hi = I(sx_inv(sx_lk + sx_q * sx_sel)), quantile = sx_q,",
            "  G = sx_G)",
        ]
    if slope_ok(spec, focal):
        L += [
            "sx_B <- function(nd) { a <- nd; a[[" + r_str(focal) + "]] <- 1; z <- nd; z[[" + r_str(focal)
            + "]] <- 0; sx_mm(a) - sx_mm(z) }   # d x / d focal (linear in the focal predictor)",
            "sx_me1 <- function(x) { nd <- sx_nd(x); X <- sx_mm(nd); B <- sx_B(nd); eta <- drop(X %*% sx_b) + sx_off",
            "  m <- sx_inv(eta); s <- drop(B %*% sx_b); me <- sx_d1(m) * s",
            "  g <- X * (sx_d2(m) * s) + B * sx_d1(m)                # gradient of dmu/dx in the coefficients",
            "  list(me = mean(me), g = colMeans(g)) }",
            "sx_mes <- lapply(as.list(sx_x), sx_me1)",
            "sx_me <- vapply(sx_mes, function(a) a$me, 0); sx_MG <- do.call(rbind, lapply(sx_mes, function(a) a$g))",
            "sx_mse <- sx_qf(sx_MG)",
            "sx_out$me <- list(x = I(sx_x), me = I(sx_me), se = I(sx_mse), lo = I(sx_me - sx_q * sx_mse),",
            "  hi = I(sx_me + sx_q * sx_mse))",
        ]
    if gs.contrast is not None:
        ca = _r_col(spec, focal, [gs.contrast[0]])
        cb = _r_col(spec, focal, [gs.contrast[1]])
        if gs.target == "conditional":
            L += [
                f"sx_D <- sx_mm(sx_nd({cb})) - sx_mm(sx_nd({ca})); sx_ce <- drop(sx_D %*% sx_b); sx_cs <- sx_qf(sx_D)",
                "sx_out$contrast <- list(link = sx_ce, se = sx_cs, lo = sx_ce - sx_q * sx_cs, hi = sx_ce + sx_q * sx_cs,",
                "  D = I(drop(sx_D)))",
            ]
        else:
            L += [
                f"sx_ca <- sx_avg({ca}); sx_cb <- sx_avg({cb}); sx_ce <- sx_cb$m - sx_ca$m",
                "sx_cg <- sx_cb$g - sx_ca$g; sx_cs <- sqrt(drop(t(sx_cg) %*% sx_V %*% sx_cg))",
                "sx_out$contrast <- list(response = sx_ce, se = sx_cs, lo = sx_ce - sx_q * sx_cs, hi = sx_ce + sx_q * "
                "sx_cs, g = I(sx_cg))",
            ]
    L += ["sx_out", "})", ""]
    return "\n".join(L)


# ---- independent recomputation and verification of the R output ---------------------------------------------------------
# EXT-A5-02: R's output is accepted only if every number agrees with an independent Python computation within a ROUNDOFF
# bound propagated to first order through the same formulas (u = 2^-53; a sum of k terms: gamma_k sum|terms|, Higham
# eq. 3.5; each elementary operation or library function: a few u relative). No statistical tolerance is involved: a
# wrong design row, coefficient, covariance, exposure, quantile, scale, order or edited output fails.

_U = 2.0 ** -53
_DD1 = {"identity": lambda m: 0.0, "log": lambda m: 1.0, "logit": lambda m: 1 - 2 * m}           # d(dmu/deta)/dmu
_DD2 = {"identity": lambda m: 0.0, "log": lambda m: 1.0, "logit": lambda m: 1 - 6 * m + 6 * m * m}


def _gam(k: int) -> float:
    return k * _U / (1 - k * _U)


def _vec(v: Any, n: int, what: str) -> list[float]:
    """A finite numeric vector of exactly n values from the R output (malformed output is refused)."""
    if n == 1 and isinstance(v, (int, float)) and not isinstance(v, bool):
        v = [v]
    if not isinstance(v, list) or len(v) != n or any(
            not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) for x in v):
        raise PredictionError("PRED-OUTPUT", f"the computed {what} is missing, has the wrong length or is not finite: "
                              "not shown")
    return [float(x) for x in v]


def _mat(v: Any, n: int, p: int, what: str) -> list[list[float]]:
    if n == 1 and isinstance(v, list) and len(v) == p and not any(isinstance(x, list) for x in v):
        v = [v]
    if not isinstance(v, list) or len(v) != n:
        raise PredictionError("PRED-OUTPUT", f"the computed {what} is missing or has the wrong shape: not shown")
    return [_vec(r, p, what) for r in v]


def _ok(r: float, py: float, err: float, what: str) -> None:
    if not abs(r - py) <= err + 4 * _U * max(abs(r), abs(py)):
        raise PredictionError("PRED-OUTPUT", f"the computed {what} ({r!r}) does not agree with the independent "
                              f"recomputation ({py!r}): not shown")


class _Num:
    """Value with a first-order roundoff bound."""
    __slots__ = ("v", "e")

    def __init__(self, v: float, e: float):
        self.v, self.e = v, e


def _dot(x: list[float], b: list[float], off: float = 0.0) -> _Num:
    """x'b + off; R and Python each round the sum (2 gamma), and the design entries themselves may differ by a few
    units in the last place between R's model.matrix and the Python rebuild (16 u relative)."""
    s = math.fsum(abs(a * c) for a, c in zip(x, b)) + abs(off)
    return _Num(math.fsum(a * c for a, c in zip(x, b)) + off, (2 * _gam(len(x) + 1) + 16 * _U) * s + 2 * _U * abs(off))


def _qform(g: list[float], ge: list[float], V: list[list[float]]) -> _Num:
    """g'Vg with g known to within ge: roundoff of the double sum + propagated gradient error."""
    p = len(g)
    t = [g[j] * V[j][k] * g[k] for j in range(p) for k in range(p)]
    prop = 2 * math.fsum(abs(V[j][k]) * abs(g[k]) * ge[j] for j in range(p) for k in range(p))
    return _Num(math.fsum(t), 2 * _gam(p * p + 2) * math.fsum(abs(x) for x in t) + prop)


def _sqrt(var: _Num, what: str) -> _Num:
    if var.v < -var.e:
        raise PredictionError("PRED-OUTPUT", f"the variance of the {what} is negative ({var.v:.3g}): not shown")
    lo, hi = math.sqrt(max(var.v - var.e, 0.0)), math.sqrt(max(var.v + var.e, 0.0))
    return _Num((lo + hi) / 2, (hi - lo) / 2 + 2 * _U * hi)


def _mean(xs: list[_Num]) -> _Num:
    n = len(xs)
    return _Num(math.fsum(x.v for x in xs) / n, math.fsum(x.e for x in xs) / n
                + 2 * _gam(n + 1) * math.fsum(abs(x.v) for x in xs) / n)


class _Link:
    def __init__(self, link: str):
        self.inv, self.d1, self.d2, self.dd1, self.dd2, self.f = (_INV[link], _D1[link], _D2[link], _DD1[link],
                                                                  _DD2[link], _LINKF[link])

    def mu(self, eta: _Num) -> _Num:
        m = self.inv(eta.v)
        return _Num(m, abs(self.d1(m)) * eta.e * (1 + 1e-6) + 4 * _U * abs(m))


def _rows_r(res: Any, n: int, p: int, X_py: list[list[float]], what: str) -> None:
    """R's natively built design rows equal the Python rebuild (16 u relative per entry: products / powers of the same
    stored values)."""
    X = _mat(res, n, p, what)
    for r_row, py in zip(X, X_py):
        if any(abs(a - c) > 16 * _U * abs(c) for a, c in zip(r_row, py)):
            raise PredictionError("PRED-OUTPUT", "R's design rows differ from the design rebuilt independently: not "
                                  "shown")


def _pred_point(rows, b, off, L: _Link, avg: bool) -> tuple[_Num, list[_Num]]:
    """(mean, gradient of the mean in the coefficients) of one grid value: one row (conditional) or the average."""
    mus, grads = [], [[] for _ in b]
    for row in rows:
        m = L.mu(_dot(row, b, off))
        mus.append(m)
        d1 = L.d1(m.v)
        de = abs(L.dd1(m.v)) * m.e + 4 * _U * abs(d1)
        for j, x in enumerate(row):
            grads[j].append(_Num(d1 * x, abs(x) * de + 2 * _U * abs(d1 * x)))
    return _mean(mus), [_mean(g) for g in grads]


def _slope_point(spec: DesignSpec, focal: str, vals: list[dict], rows, b, off, L: _Link) -> tuple[_Num, list[_Num]]:
    """(averaged d mu / d focal, its gradient in the coefficients); the focal predictor enters linearly, so
    d x / d focal = row(focal = 1) - row(focal = 0) exactly."""
    mes, grads = [], [[] for _ in b]
    for d, row in zip(vals, rows):
        B = [a - c for a, c in zip(spec.row({**d, focal: 1.0}), spec.row({**d, focal: 0.0}))]
        m = L.mu(_dot(row, b, off))
        s = _dot(B, b)
        d1, d2 = L.d1(m.v), L.d2(m.v)
        mes.append(_Num(d1 * s.v, abs(L.dd1(m.v)) * m.e * abs(s.v) + abs(d1) * s.e + 4 * _U * abs(d1 * s.v)))
        for j, x in enumerate(row):
            t = x * d2 * s.v + B[j] * d1
            e = abs(x) * (abs(L.dd2(m.v)) * m.e * abs(s.v) + abs(d2) * s.e) + abs(B[j]) * abs(L.dd1(m.v)) * m.e
            grads[j].append(_Num(t, e + 8 * _U * (abs(x * d2 * s.v) + abs(B[j] * d1))))
    return _mean(mes), [_mean(g) for g in grads]


def verify_output(result, e: Eligibility, gs: GridSpec, res: Any) -> dict[str, Any]:
    """Check the R output against an independent Python computation; returns the verified numbers (EXT-A5-02)."""
    if not isinstance(res, dict):
        raise PredictionError("PRED-OUTPUT", "the computation returned no result: not shown")
    from ..analysis.plots import covariance_problems
    import scipy.stats as st

    pd_ = result.values["plot_data"]
    link = pd_["link"]
    L = _Link(link)
    b = [float(x) for x in pd_["coef"]]
    p = len(b)
    V, cbad = covariance_problems(pd_["vcov"], p)
    if V is None or cbad:
        raise PredictionError("PRED-NO-COVARIANCE", "the stored covariance is not valid: " + "; ".join(cbad))
    conf = pd_.get("conf") or 0.95
    df = pd_.get("quantile_df")
    q = float(st.t.ppf((1 + conf) / 2, df) if df is not None else st.norm.ppf((1 + conf) / 2))
    rq = res.get("quantile")
    # R's qt / qnorm and scipy's t.ppf / norm.ppf are independent implementations of the same quantile, each accurate
    # to about 1e-14 relative: R's value must agree within 1e-12 and is then used in the recomputation (the bounds
    # below are roundoff bounds of the remaining arithmetic only)
    if not isinstance(rq, (int, float)) or isinstance(rq, bool) or abs(rq - q) > 1e-12 * q:
        raise PredictionError("PRED-OUTPUT", "the computation used another interval quantile: not shown")
    q = float(rq)
    n = len(gs.values)
    off = math.log(gs.exposure)
    factor = e.design.types[gs.focal] == "factor"
    xr = res.get("x")
    xr = [xr] if n == 1 and not isinstance(xr, list) else xr
    try:
        got_x = [str(a) if factor else float(a) for a in xr] if isinstance(xr, list) else None
    except (TypeError, ValueError):
        got_x = None
    if got_x != list(gs.values):
        raise PredictionError("PRED-OUTPUT", "the computed grid is not the requested grid (order, number or values "
                              "differ): not shown")
    fit, lo, hi, se = (_vec(res.get(k), n, k) for k in ("fit", "lo", "hi", "se"))
    avg = gs.target == "average"
    if avg:
        G = _mat(res.get("G"), n, p, "gradient of the standardized mean")
        sem = _vec(res.get("se_response"), n, "standard error (response scale)")
        lk_r = _vec(res.get("link"), n, "link-scale mean")
    else:
        _rows_r(res.get("X"), n, p, [_rows_for(result, e, gs, v)[0] for v in gs.values], "design rows")
        eta_r = _vec(res.get("eta"), n, "linear predictor")
    for i, v in enumerate(gs.values):
        rows = _rows_for(result, e, gs, v)
        m, g = _pred_point(rows, b, off, L, avg)
        if not avg:
            eta = _dot(rows[0], b, off)
            _ok(eta_r[i], eta.v, eta.e, f"linear predictor at {v!r}")
            s = _sqrt(_qform(rows[0], [0.0] * p, V), f"prediction at {v!r}")
            _ok(se[i], s.v, s.e, f"standard error at {v!r}")
            _ok(fit[i], m.v, m.e, f"mean at {v!r}")
            for val, sg, what in ((lo[i], -1, "lower"), (hi[i], 1, "upper")):
                z = eta.v + sg * q * s.v
                bz = L.inv(z)
                _ok(val, bz, abs(L.d1(bz)) * (eta.e + q * s.e) * (1 + 1e-6) + 4 * _U * abs(bz), f"{what} bound at {v!r}")
            if gs.interval == "prediction":
                if i == 0:
                    sp, plo, phi = (_vec(res.get(k), n, k) for k in ("se_pred", "plo", "phi"))
                    sig = float(pd_["sigma"])
                var = _Num(s.v * s.v + sig * sig, 2 * s.v * s.e + 4 * _U * (s.v * s.v + sig * sig))
                spn = _sqrt(var, f"prediction interval at {v!r}")
                _ok(sp[i], spn.v, spn.e, f"predictive standard error at {v!r}")
                _ok(plo[i], eta.v - q * spn.v, eta.e + q * spn.e + 4 * _U * abs(eta.v), f"prediction bound at {v!r}")
                _ok(phi[i], eta.v + q * spn.v, eta.e + q * spn.e + 4 * _U * abs(eta.v), f"prediction bound at {v!r}")
        else:
            for j in range(p):
                _ok(G[i][j], g[j].v, g[j].e, f"gradient at {v!r}")
            _ok(fit[i], m.v, m.e, f"standardized mean at {v!r}")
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
                _ok(val, bz, abs(L.d1(bz)) * (lk.e + q * sel.e) * (1 + 1e-6) + 4 * _U * abs(bz), f"{what} bound at {v!r}")
        if not lo[i] <= fit[i] <= hi[i]:
            raise PredictionError("PRED-OUTPUT", f"the interval at {v!r} does not contain its estimate: not shown")
    out: dict[str, Any] = {"x": list(gs.values), "fit": fit, "lo": lo, "hi": hi, "se": se}
    if gs.interval == "prediction":
        out.update({"plo": plo, "phi": phi, "se_pred": sp})
    elif any(k in res for k in ("plo", "phi", "se_pred")):
        raise PredictionError("PRED-OUTPUT", "the computation returned a prediction interval that was not requested: "
                              "not shown")
    me = res.get("me")
    if slope_ok(e.design, gs.focal):
        if not isinstance(me, dict):
            raise PredictionError("PRED-OUTPUT", "the slopes are missing from the computation: not shown")
        xm = me.get("x")
        xm = [xm] if n == 1 and not isinstance(xm, list) else xm
        if not isinstance(xm, list) or [float(a) for a in xm] != list(gs.values):
            raise PredictionError("PRED-OUTPUT", "the slopes are not at the requested grid: not shown")
        mes, ses = _vec(me.get("me"), n, "slope"), _vec(me.get("se"), n, "slope standard error")
        mlo, mhi = _vec(me.get("lo"), n, "slope bound"), _vec(me.get("hi"), n, "slope bound")
        for i, v in enumerate(gs.values):
            vals = _values_for(result, e, gs, v)
            sl, g = _slope_point(e.design, gs.focal, vals, _rows_for(result, e, gs, v), b, off, L)
            _ok(mes[i], sl.v, sl.e, f"slope at {v!r}")
            s = _sqrt(_qform([x.v for x in g], [x.e for x in g], V), f"slope at {v!r}")
            _ok(ses[i], s.v, s.e, f"slope standard error at {v!r}")
            _ok(mlo[i], sl.v - q * s.v, sl.e + q * s.e, f"slope bound at {v!r}")
            _ok(mhi[i], sl.v + q * s.v, sl.e + q * s.e, f"slope bound at {v!r}")
        out["me"] = {"x": list(gs.values), "effect": mes, "se": ses, "lo": mlo, "hi": mhi}
    elif me is not None:
        raise PredictionError("PRED-OUTPUT", "the computation returned slopes that were not requested: not shown")
    c = res.get("contrast")
    if gs.contrast is not None:
        if not isinstance(c, dict):
            raise PredictionError("PRED-OUTPUT", "the contrast is missing from the computation: not shown")
        ra, rb = (_rows_for(result, e, gs, x) for x in gs.contrast)
        cs = _vec(c.get("se"), 1, "contrast standard error")[0]
        clo, chi = _vec(c.get("lo"), 1, "contrast bound")[0], _vec(c.get("hi"), 1, "contrast bound")[0]
        if not avg:
            D = [x2 - x1 for x1, x2 in zip(ra[0], rb[0])]
            De = [2 * _U * (abs(x1) + abs(x2)) + 16 * _U * (abs(x1) + abs(x2)) for x1, x2 in zip(ra[0], rb[0])]
            Dr = _vec(c.get("D"), p, "contrast design difference")
            if any(abs(a - d) > de + 4 * _U * abs(d) for a, d, de in zip(Dr, D, De)):
                raise PredictionError("PRED-OUTPUT", "R's contrast design differs from the independent rebuild: not shown")
            ce = _vec(c.get("link"), 1, "contrast")[0]
            est = _dot(D, b)
            est.e += math.fsum(abs(x) * de for x, de in zip(b, De))
            _ok(ce, est.v, est.e, "contrast")
            s = _sqrt(_qform(D, De, V), "contrast")
            meas = {"identity": "difference in the mean", "log": "ratio of the means (rate ratio)",
                    "logit": "odds ratio"}[link]
            tr = (lambda z: z) if link == "identity" else math.exp
            try:
                cval = {"estimate": tr(ce), "lo": tr(clo), "hi": tr(chi)}
            except OverflowError:
                raise PredictionError("PRED-OVERFLOW", "the contrast's ratio overflows") from None
            if not all(math.isfinite(x) for x in cval.values()):
                raise PredictionError("PRED-OVERFLOW", "the contrast's ratio overflows")
            out["contrast"] = {"from": gs.contrast[0], "to": gs.contrast[1], "measure": meas, **cval,
                               "se_link": cs, "interval": f"{conf:.0%} Wald interval on the link scale, transformed"}
        else:
            ma, ga = _pred_point(ra, b, off, L, True)
            mb, gb = _pred_point(rb, b, off, L, True)
            ce = _vec(c.get("response"), 1, "contrast")[0]
            est = _Num(mb.v - ma.v, ma.e + mb.e + 2 * _U * abs(mb.v - ma.v))
            _ok(ce, est.v, est.e, "contrast")
            s = _sqrt(_qform([y.v - x.v for x, y in zip(ga, gb)], [x.e + y.e for x, y in zip(ga, gb)], V), "contrast")
            out["contrast"] = {"from": gs.contrast[0], "to": gs.contrast[1],
                               "measure": "difference of the standardized means (response scale)", "estimate": ce,
                               "lo": clo, "hi": chi, "interval": f"{conf:.0%} delta-method Wald interval on the "
                               "response scale"}
        _ok(cs, s.v, s.e, "contrast standard error")
        _ok(clo, est.v - q * s.v, est.e + q * s.e, "contrast bound")
        _ok(chi, est.v + q * s.v, est.e + q * s.e, "contrast bound")
    elif c is not None:
        raise PredictionError("PRED-OUTPUT", "the computation returned a contrast that was not requested: not shown")
    return out


# ---- build ------------------------------------------------------------------------------------------------------------

def build(worker, result, spec: GridSpec, timeout: float = 120.0) -> dict[str, Any]:
    """Validate, run in the worker, verify the output independently, and return {"payload", "marginal",
    "contrast", "request"} (PredictionError with a capability id otherwise)."""
    e = assess(result)
    if not e.ok:
        raise PredictionError(e.capability, e.reason)
    problems = source_problems(result, e)
    if problems:
        raise PredictionError("PRED-UNVERIFIED", "the stored model data failed verification: " + "; ".join(problems[:3]))
    e, gs = validate(result, spec)
    if e.route == "basis":
        from . import predict_basis as PB

        code = PB.r_code(result, e, gs)
        resp = worker.run(code, packages=[], timeout=timeout)   # self-isolated: sx_result <- local({...})
        res = PB.verify_output(result, e, gs, resp.result if isinstance(resp.result, dict) else None)
        return _checked(PB.assemble(result, e, gs, res))
    code = r_code(result, e, gs)
    resp = worker.run(code, packages=[], timeout=timeout)       # self-isolated: sx_result <- local({...})
    res = verify_output(result, e, gs, resp.result if isinstance(resp.result, dict) else None)
    out = _assemble(result, e, gs, res)
    out["code"] = code
    return _checked(out)


def _checked(out: dict[str, Any]) -> dict[str, Any]:
    """The assembled payload passes the structural roster (`payload.check`) and the class-specific prediction checks
    (`payload.prediction_problems`: class probabilities sum to one in their order, PI only when requested and enclosing
    the CI, scale / interval stated) before it is returned."""
    from .payload import check, effect_problems, prediction_problems

    bad = (check(out["payload"]) + prediction_problems(out["payload"])
           + effect_problems(out["payload"], out.get("contrast"), out.get("marginal")))
    if bad:
        raise PredictionError("PRED-OUTPUT", "the prediction payload failed its checks: " + "; ".join(bad[:3]))
    return out


def source_problems(result, e: Eligibility) -> list[str]:
    """The result's own verification before predicting: plot-data results the full Studio verification; results
    without plot data (ordinal / multinomial / survey / mixed without a time variable) provenance and sample metadata
    (EXT-A4-07 rules: data identity, script fingerprint, n, analysed-row fingerprint)."""
    from .binding import sample_problems, table_sample_problems, verify_result

    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else None
    if isinstance(pd_, dict) and pd_.get("status") == "ok":
        return verify_result(result)[0]
    if e.route != "basis":
        return ["the result has no usable stored plot data"]
    if result.kind == "survey":
        return table_sample_problems(result)
    return sample_problems(result)


def _label(result, alias: str) -> str:
    from ..analysis.plots import _names

    return _names(result).get(alias, alias)


def _assemble(result, e: Eligibility, gs: GridSpec, res: dict[str, Any]) -> dict[str, Any]:
    from .binding import rows_identity

    pd_ = result.values["plot_data"]
    link = pd_["link"]
    conf = pd_.get("conf") or 0.95
    has_off = bool(pd_.get("has_offset"))
    focal = gs.focal
    fname = _label(result, focal)
    unit = ("expected count for an exposure of " + format(gs.exposure, "g") if has_off else
            {"identity": "mean outcome", "log": "mean outcome", "logit": "probability of the event"}[link])
    held = ", ".join(f"{_label(result, v)} = {x:g}" if isinstance(x, float) else f"{_label(result, v)} = {x}"
                     for v, x in gs.settings.items())
    source = {"kind": "result_prediction", "result_id": result.id, "result_kind": result.kind,
              "binding": pd_.get("binding"), "rows": rows_identity(result),
              "script_sha256": ((result.values.get("analysis_provenance") or {}).get("script_sha256"))}
    scale = ("response scale" if link == "identity" else f"response scale (inverse {link} link)") + \
        (f"; expected count for an exposure of {gs.exposure:g}" if has_off else "")
    if gs.target == "conditional":
        interval = (f"{conf:.0%} Wald interval of the mean on the link scale, transformed; the result's own "
                    "covariance; not a prediction interval")
        what = "conditional mean" + (f" at {held}" if held else "")
    else:
        interval = (f"{conf:.0%} delta-method Wald interval of the standardized mean on the link scale, transformed; "
                    "the result's own covariance; not a prediction interval")
        what = f"standardized mean over the {result.n_used} analysed rows"
    p = Payload(plot_type="fitted_prediction_grid", mode="fitted", title=f"Predictions over {fname}: {what}",
                source=source, spec={"result_id": result.id, "grid": gs.to_dict()}, layers=[], xlab=fname, ylab=unit,
                scale=scale, interval=interval, teaching_key="fitted_prediction_grid")
    factor = e.design.types[focal] == "factor"
    pi = gs.interval == "prediction"
    if pi:                                # alpha.7: opt-in, labelled; the confidence interval stays drawn
        p.interval = (f"{conf:.0%} PREDICTION interval for one new observation (variance sigma^2 + se^2 of the mean, "
                      f"sigma = {float(pd_['sigma']):.6g}, t quantile on {float(pd_['quantile_df']):g} residual df), "
                      f"drawn with the {conf:.0%} confidence interval of the mean (the result's own covariance)")
    if factor:
        cats = [str(v) for v in gs.values]
        xs = [i + 1.0 for i in range(len(cats))]
        p.x_categories = cats
        p.layers.append(Layer("pred", "pointrange", "model", f"predicted {what} with its interval",
                              {"x": xs, "xd": xs, "y": res["fit"], "lo": res["lo"], "hi": res["hi"]}))
        if pi:
            p.layers.append(Layer("pi", "pointrange", "model", f"{conf:.0%} prediction interval (new observation)",
                                  {"x": xs, "xd": [x + 0.2 for x in xs], "y": res["fit"], "lo": res["plo"],
                                   "hi": res["phi"]}))
    else:
        xs = [float(v) for v in gs.values]
        if pi:
            p.layers.append(Layer("pband", "ribbon", "model", f"{conf:.0%} prediction interval (new observation)",
                                  {"x": xs, "lo": res["plo"], "hi": res["phi"]}))
        p.layers.append(Layer("band", "ribbon", "model", "interval of the predicted mean",
                              {"x": xs, "lo": res["lo"], "hi": res["hi"]}))
        p.layers.append(Layer("fit", "line", "model", f"predicted {what} (stored fit)", {"x": xs, "y": res["fit"]}))
        rows = pd_.get("row_vars")
        obs = rows.get(focal) if isinstance(rows, dict) else (pd_.get("grid") or {}).get("x")
        if isinstance(obs, list) and obs:
            lo_x, hi_x = min(obs), max(obs)
            if any(x < lo_x or x > hi_x for x in xs):
                p.notes.append(f"Part of the grid lies outside the observed range of {fname} ({lo_x:g} to {hi_x:g}): "
                               "those predictions are extrapolations.")
    p.notes.append(f"Target: {TARGETS[gs.target]}." + (f" Other predictors held at: {held}." if held else ""))
    p.notes.append(f"Computed from the stored coefficients and covariance of result {result.id}; nothing is refitted. "
                   "R built the design rows natively; every number was checked against an independent recomputation.")
    table = [{"x": v, "class": None, "estimate": res["fit"][i], "se": res["se"][i],
              "se_scale": "link" if link != "identity" else "response",
              "lower": res["lo"][i], "upper": res["hi"][i], "scale": scale, "interval": "confidence (mean)",
              "df": pd_.get("quantile_df"), "status": "verified: recomputed independently"}
             for i, v in enumerate(gs.values)]
    if pi:
        table += [{"x": v, "class": None, "estimate": res["fit"][i], "se": res["se_pred"][i], "se_scale": "response",
                   "lower": res["plo"][i], "upper": res["phi"][i], "scale": scale,
                   "interval": "prediction (new observation)", "df": pd_.get("quantile_df"),
                   "status": "verified: recomputed independently"} for i, v in enumerate(gs.values)]
    marginal = None
    if "me" in res:
        marginal = {"x": res["me"]["x"], "effect": res["me"]["effect"], "lo": res["me"]["lo"],
                    "hi": res["me"]["hi"], "units": f"change in the {unit} per one unit of {fname}"
                    + (" (averaged over the analysed rows)" if gs.target == "average" else ""),
                    "interval": f"{conf:.0%} delta-method Wald interval on the response scale"}
    elif not factor:
        p.notes.append(f"No slope is shown: {fname} enters the model non-linearly (polynomial) "
                       "[PRED-SLOPE-NONLINEAR]; use a contrast between two values.")
    return {"payload": p, "marginal": marginal, "contrast": res.get("contrast"), "request": gs.to_dict(),
            "table": table}
