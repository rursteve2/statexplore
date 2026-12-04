"""Editable prediction grids and marginal effects for stored model results (REQ-10, eligible core).

Nothing is refitted. A prediction at a user-chosen grid needs only what the fit itself stored with its plot data, in
the same R run: the coefficients, the covariance the result reports (`vcov`, EXT-A3-03) and the link. The worker
computes eta = X b (+ log exposure), se = sqrt(x V x'), the Wald interval on the link scale (t quantile on the
residual df, or z), transformed by the inverse link - exactly the formula of the stored band (analysis/plots.py
payload_r) - and the REQUIRED self-check reproduces the stored band at the stored grid before anything is shown.

Eligible: ordinary models (lm, robust lm, logistic, Poisson, NB2, quasi-Poisson, Gamma) with ONE numeric predictor
entered linearly (design columns exactly "(Intercept)" and the predictor), fitted by a version that stored the
covariance. Refused with a stated reason: several predictors (other predictors would have to be held at values the fit
did not store), categorical predictors (use the coefficient panel's contrasts), polynomial / spline terms, mixed and
GEE models, ANOVA cell means (emmeans needs the fitted object), results without a stored covariance.

Marginal effects: the slope of the mean on the response scale at each grid x (identity: b1; log: b1 mu; logit:
b1 mu (1 - mu)), with a delta-method Wald interval on the response scale; and a contrast between two x values on the
link scale, reported as a difference (identity), rate / mean ratio (log) or odds ratio (logit).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from .payload import Layer, Payload, PayloadError

ELIGIBLE_KINDS = ("lm", "lm_robust", "logistic", "glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma")


@dataclass
class GridSpec:
    values: list[float] = field(default_factory=list)    # the x values (edited by the user)
    exposure: float = 1.0                                 # offset models: predictions for this exposure
    contrast: tuple[float, float] | None = None           # (x1, x2): effect of moving x from x1 to x2

    def to_dict(self) -> dict[str, Any]:
        return {"values": [float(v) for v in self.values], "exposure": float(self.exposure),
                "contrast": list(self.contrast) if self.contrast else None}


def eligibility(result) -> tuple[bool, str]:
    """(eligible, reason) for an editable prediction grid of `result`."""
    v = result.values if isinstance(result.values, dict) else {}
    pd_ = v.get("plot_data")
    if result.kind not in ELIGIBLE_KINDS:
        return False, (f"editable prediction grids are available for ordinary regression models; a {result.kind} "
                       "result would need its fitted object (mixed / GEE / ANOVA cell means via emmeans), which is not "
                       "stored, and the Studio never refits")
    if not isinstance(pd_, dict) or pd_.get("status") != "ok" or pd_.get("kind") != "model":
        return False, "this result has no stored model plot data"
    g = pd_.get("grid")
    if not isinstance(g, dict):
        return False, ("no prediction grid can be edited: " + str(pd_.get("grid_unavailable") or
                                                                   "the model has no single numeric predictor"))
    names = list(pd_.get("coef_names") or [])
    if g.get("X_names") is None or pd_.get("vcov") is None:
        return False, ("this result was fitted before the coefficient covariance was stored with its plot data; run "
                       "the analysis again to edit its prediction grid")
    X = g.get("X")
    xn = list(g.get("X_names") or [])
    linear = (len(names) == 2 and names[0] == "(Intercept)" and len(xn) == 2 and xn[0] == "(Intercept)"
              and isinstance(X, list) and len(X) == len(g.get("x") or [])
              and all(isinstance(r, list) and len(r) == 2 and r[0] == 1.0 and r[1] == x for r, x in zip(X, g["x"])))
    if not linear:                                   # the design rows must be exactly (1, x) at the stored grid
        return False, ("the predictor does not enter as one linear term with an intercept (e.g. a polynomial, "
                       "spline or transformed term); its grid is not editable here")
    if pd_.get("link") not in ("identity", "log", "logit"):
        return False, f"the {pd_.get('link')} link is not supported for editable grids"
    return True, f"predictions of the stored fit over {g.get('predictor')} (no refit)"


def _r_vec(xs) -> str:
    return "c(" + ", ".join("NA" if x is None else repr(float(x)) for x in xs) + ")"


def r_code(result, spec: GridSpec) -> str:
    """The worker code: base-R matrix algebra on the stored coefficients and covariance (fits nothing)."""
    pd_ = result.values["plot_data"]
    g = pd_["grid"]
    b = pd_["coef"]
    V = pd_["vcov"] if isinstance(pd_["vcov"][0], list) else [pd_["vcov"]]
    conf = pd_.get("conf") or 0.95
    df = pd_.get("quantile_df")
    q = f"stats::qt({(1 + conf) / 2!r}, {float(df)!r})" if df is not None else f"stats::qnorm({(1 + conf) / 2!r})"
    inv = {"identity": "identity", "log": "exp", "logit": "stats::plogis"}[pd_["link"]]
    dmu = {"identity": "function(m) rep(1, length(m))", "log": "function(m) m", "logit": "function(m) m * (1 - m)"}[
        pd_["link"]]
    d2 = {"identity": "function(m) rep(0, length(m))", "log": "function(m) m",
          "logit": "function(m) m * (1 - m) * (1 - 2 * m)"}[pd_["link"]]
    off = math.log(spec.exposure) if pd_.get("has_offset") else 0.0
    c = spec.contrast
    return "\n".join([
        "sx_result <- local({",
        f"sx_b <- {_r_vec(b)}",
        f"sx_V <- matrix({_r_vec([x for row in V for x in row])}, nrow = {len(b)}, byrow = TRUE)",
        f"sx_q <- {q}; sx_inv <- {inv}; sx_d1 <- {dmu}; sx_d2 <- {d2}; sx_off <- {off!r}",
        "sx_pred <- function(x, off = sx_off) { X <- cbind(1, x); eta <- drop(X %*% sx_b) + off",
        "  se <- sqrt(pmax(rowSums((X %*% sx_V) * X), 0))",
        "  list(x = I(x), fit = I(sx_inv(eta)), lo = I(sx_inv(eta - sx_q * se)), hi = I(sx_inv(eta + sx_q * se)),",
        "       eta = I(eta), se = I(se)) }",
        "sx_me <- function(x) { m <- sx_inv(drop(cbind(1, x) %*% sx_b) + sx_off)",
        "  g <- cbind(sx_b[2] * sx_d2(m), sx_d1(m) + sx_b[2] * x * sx_d2(m))   # gradient of b1 * dmu/deta",
        "  me <- sx_b[2] * sx_d1(m); se <- sqrt(pmax(rowSums((g %*% sx_V) * g), 0))",
        "  list(x = I(x), me = I(me), lo = I(me - sx_q * se), hi = I(me + sx_q * se), se = I(se)) }",
        f"sx_check <- sx_pred({_r_vec(g['x'])}, 0)   # the stored band: offset 0 = per ONE unit of exposure",
        f"sx_out <- list(check = sx_check, grid = sx_pred({_r_vec(spec.values)}), me = sx_me({_r_vec(spec.values)}),",
        "  quantile = sx_q)",
        *([f"sx_dx <- c(0, {float(c[1]) - float(c[0])!r}); sx_ce <- sum(sx_dx * sx_b); "
           "sx_cs <- sqrt(drop(t(sx_dx) %*% sx_V %*% sx_dx))",
           "sx_out$contrast <- list(link = sx_ce, lo = sx_ce - sx_q * sx_cs, hi = sx_ce + sx_q * sx_cs, se = sx_cs)"]
          if c else []),
        "sx_out", "})", ""])


def _close(a, b, rel=1e-9, abs_=1e-12) -> bool:
    return a is not None and b is not None and math.isclose(a, b, rel_tol=rel, abs_tol=abs_)


def build(worker, result, spec: GridSpec, timeout: float = 60.0) -> dict[str, Any]:
    """Run the grid in the worker, verify the self-check, and return {"payload", "marginal", "contrast", "notes"}."""
    from .binding import verify_result

    ok, why = eligibility(result)
    if not ok:
        raise PayloadError(why)
    problems, _ = verify_result(result)
    if problems:
        raise PayloadError("the stored model data failed verification: " + "; ".join(problems[:3]))
    vals = [float(v) for v in spec.values]
    if not 2 <= len(vals) <= 1000 or any(not math.isfinite(v) for v in vals):
        raise PayloadError("the grid needs 2 to 1000 finite x values")
    if not (math.isfinite(spec.exposure) and spec.exposure > 0):
        raise PayloadError("the exposure must be a positive number")
    pd_ = result.values["plot_data"]
    if not pd_.get("has_offset") and spec.exposure != 1.0:
        raise PayloadError("this model has no offset: an exposure cannot be set")
    if spec.contrast is not None and (len(spec.contrast) != 2 or spec.contrast[0] == spec.contrast[1]):
        raise PayloadError("a contrast needs two different x values")
    resp = worker.run(r_code(result, GridSpec(vals, spec.exposure, spec.contrast)), packages=[], timeout=timeout)
    res = resp.result if isinstance(resp.result, dict) else {}
    g = pd_["grid"]
    chk = res.get("check") or {}
    for key in ("fit", "lo", "hi"):                    # required: the stored band at the stored grid
        got = chk.get(key) or []
        if not isinstance(got, list):
            got = [got]
        if len(got) != len(g[key]) or any(not _close(a, b, 1e-9) for a, b in zip(got, g[key])):
            raise PayloadError("the grid computation does not reproduce the stored band: not shown")
    return _assemble(result, spec, res)


def _assemble(result, spec: GridSpec, res: dict[str, Any]) -> dict[str, Any]:
    pd_ = result.values["plot_data"]
    g = pd_["grid"]
    gr, me = res.get("grid") or {}, res.get("me") or {}
    link = pd_["link"]
    conf = pd_.get("conf") or 0.95
    expo = spec.exposure if pd_.get("has_offset") else None
    unit = ("expected count for an exposure of " + format(expo, "g") if expo is not None else
            {"identity": "mean outcome", "log": "mean outcome", "logit": "probability of the event"}[link])
    from .binding import rows_identity

    source = {"kind": "result_prediction", "result_id": result.id, "result_kind": result.kind,
              "binding": pd_.get("binding"), "rows": rows_identity(result)}
    p = Payload(plot_type="fitted_prediction_grid", mode="fitted", title=f"Predictions over {g.get('predictor')}",
                source=source, spec={"result_id": result.id, "grid": spec.to_dict()}, layers=[],
                xlab=str(g.get("predictor")), ylab=unit,
                scale=("response scale" if link == "identity" else f"response scale (inverse {link} link)")
                + (f"; for an exposure of {expo:g}" if expo is not None else ""),
                interval=f"{conf:.0%} Wald interval of the mean on the link scale, transformed; the result's own "
                         "covariance; not a prediction interval", teaching_key="fitted_line_band")
    xs = [float(v) for v in gr.get("x") or []]
    p.layers.append(Layer("band", "ribbon", "model", "interval of the predicted mean",
                          {"x": xs, "lo": list(gr.get("lo") or []), "hi": list(gr.get("hi") or [])}))
    p.layers.append(Layer("fit", "line", "model", "predicted mean (stored fit)", {"x": xs, "y": list(gr.get("fit") or [])}))
    lo_x, hi_x = (min(g["x"]), max(g["x"])) if g.get("x") else (None, None)
    if lo_x is not None and any(x < lo_x or x > hi_x for x in xs):
        p.notes.append(f"Part of the grid lies outside the observed range of {g.get('predictor')} ({lo_x:g} to "
                       f"{hi_x:g}): those predictions are extrapolations.")
    p.notes.append(f"Computed from the stored coefficients and covariance of result {result.id}; nothing is refitted. "
                   "The computation reproduced the stored band at the stored grid.")
    marginal = {"x": xs, "effect": list(me.get("me") or []), "lo": list(me.get("lo") or []),
                "hi": list(me.get("hi") or []),
                "units": (f"change in the {unit} per one unit of {g.get('predictor')}"),
                "interval": f"{conf:.0%} delta-method Wald interval on the response scale"}
    contrast = None
    c = res.get("contrast")
    if spec.contrast is not None and isinstance(c, dict):
        tr = {"identity": (lambda v: v, "difference in the mean"),
              "log": (math.exp, "ratio of the means (rate ratio)"),
              "logit": (math.exp, "odds ratio")}[link]
        contrast = {"from": spec.contrast[0], "to": spec.contrast[1], "measure": tr[1],
                    "estimate": tr[0](c["link"]), "lo": tr[0](c["lo"]), "hi": tr[0](c["hi"]),
                    "interval": f"{conf:.0%} Wald interval on the link scale, transformed"}
    return {"payload": p, "marginal": marginal, "contrast": contrast}
