"""Integrated standard plots (B-07).

The plot data of a result is computed in the SAME R run as the fit, from the fitted object itself (`sx_fit` / `sx_tt`
and the analysed rows `sx_d`), and stored with the result (`values["plot_data"]`, schema sx-plot-data/1). Drawing,
styling, resizing or opening the Plots window only reads that stored data: nothing is refitted, and nothing runs R.
A result fitted before Alpha.3 has no plot data and says so (it is never refitted to make one).

Every panel states what it shows: raw data vs model-based values, the scale (response / link, rate per unit exposure),
the interval type and level, and the grid / conditioning of a fitted line. `verify` checks the stored coordinates
against the result's own tables (n, the estimate and interval of the test).
"""
from __future__ import annotations

import math
from typing import Any

SCHEMA = "sx-plot-data/1"
MAX_POINTS = 20000          # above this the per-row points are not stored (stated); summaries still are
T_KINDS = ("t_one_sample", "t_independent", "t_welch", "t_paired")
MODEL_KINDS = ("lm", "lm_robust", "logistic", "glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma")
ANOVA_KINDS = ("anova_oneway", "anova_factorial", "anova_welch")
KINDS = T_KINDS + MODEL_KINDS + ANOVA_KINDS
MIXED_ENGINES = ("lme4", "nlme", "glmer", "geepack")     # standard plots of Mixed & Longitudinal results
RESULT_KINDS = KINDS + ("mixed_model",)
# the covariance the RESULT reports (objects left in the worker by earlier runs are never consulted)
_COV = {"lm": "stats::vcov(sx_fit)", "logistic": "stats::vcov(sx_fit)", "lm_robust": "sx_V",
        "glm_poisson": "sx_V", "glm_nb2": "sx_V", "glm_quasipoisson": "sx_V", "glm_gamma": "sx_V"}
_QUANT = {"lm": "t", "lm_robust": "t", "logistic": "z", "glm_poisson": "z", "glm_nb2": "z", "glm_quasipoisson": "t",
          "glm_gamma": "t"}
_COV_LABEL = {"lm": "model-based (OLS) covariance", "lm_robust": "the result's HC robust covariance",
              "logistic": "model-based (ML) covariance", "glm_poisson": "model-based covariance (dispersion 1)",
              "glm_nb2": "model-based covariance (conditional on theta)",
              "glm_quasipoisson": "covariance scaled by the Pearson dispersion",
              "glm_gamma": "covariance scaled by the Pearson dispersion"}


def _cap(expr: str) -> str:
    return f"if (length({expr}) <= {MAX_POINTS}) I(unname(as.numeric({expr}))) else \"omitted\""


# Alpha.6 (EXT-A3-03 / REQ-10): the design STRUCTURE of the fit (variables, factor levels, terms, coding, contrasts,
# design-column names) and, up to MAX_POINTS rows, the analysed rows' names and their predictor / exposure values as
# they entered the fit. They let the verifier recompute the fit's own design and row fingerprints (exact exposure,
# predictor and response values) and let the Studio build prediction rows without the fitted object. A failure here
# never costs the plot data: it is recorded as unavailable (and then nothing that needs it is claimed or drawn).
_DESIGN_R = [
    "sx_pd_rn0 <- rownames(sx_pd_mf)",
    "sx_pd_dv <- intersect(all.vars(sx_pd_tt), names(sx_d))   # the variables the fit identity hashes",
    "sx_pd_design <- tryCatch(local({",
    "  mm <- stats::model.matrix(sx_fit); fac <- attr(sx_pd_tt, \"factors\"); tl <- attr(sx_pd_tt, \"term.labels\")",
    "  pv <- setdiff(sx_pd_dv, sx_pd_off_vars)",
    "  list(status = \"ok\", variables = I(pv), offset_variables = I(intersect(sx_pd_off_vars, sx_pd_dv)),",
    "    offset_terms = I(if (is.null(attr(sx_pd_tt, \"offset\"))) character() else",
    "      vapply(attr(sx_pd_tt, \"offset\"), function(k) deparse(attr(sx_pd_tt, \"variables\")[[k + 1]]), \"\")),",
    "    types = I(unname(vapply(pv, function(v) if (is.factor(sx_d[[v]])) \"factor\" else if (is.numeric(sx_d[[v]]))",
    "      \"numeric\" else \"other\", \"\"))),",
    "    levels = lapply(pv, function(v) I(if (is.factor(sx_d[[v]])) levels(sx_d[[v]]) else character())),",
    "    term_labels = I(tl), intercept = attr(sx_pd_tt, \"intercept\"),",
    "    term_vars = lapply(tl, function(t) I(rownames(fac)[fac[, t] > 0])),",
    "    term_coding = lapply(tl, function(t) I(unname(fac[fac[, t] > 0, t]))),",
    "    contrasts = lapply(attr(mm, \"contrasts\"), function(z) if (is.character(z)) z else \"(matrix)\"),",
    "    X_names = I(colnames(mm)), weighted = !is.null(stats::model.weights(sx_pd_mf)))",
    "}), error = function(e) list(status = \"unavailable\", reason = conditionMessage(e)))",
    f"sx_pd_rn <- if (length(sx_pd_rn0) <= {MAX_POINTS}) I(sx_pd_rn0) else \"omitted\"",
    f"sx_pd_rows <- if (length(sx_pd_rn0) <= {MAX_POINTS}) lapply(stats::setNames(sx_pd_dv, sx_pd_dv), function(v) {{",
    "  x <- sx_d[[v]][match(sx_pd_rn0, rownames(sx_d))]",
    "  I(if (is.factor(x)) as.character(x) else unname(as.numeric(x))) }) else \"omitted\"",
]


def payload_r(key: str, ctx) -> str:
    """R code appended after the analysis body: `sx_result$plot_data` from the fitted object, never fatal."""
    from .builders import EMM_NOTES_R
    if key not in KINDS:
        return ""
    conf = ctx.num("conf") if "conf" in ctx.opts else "0.95"
    head = f"list(status = \"ok\", schema = \"{SCHEMA}\", "
    if key in ("t_independent", "t_welch"):
        y, g = ctx.one("dependent"), ctx.one("group")
        body = [
            f"sx_pd_lv <- levels(sx_d${g})",
            f"sx_pd_s <- lapply(sx_pd_lv, function(l) {{ x <- sx_d${y}[sx_d${g} == l]; n <- length(x); m <- mean(x)",
            f"  h <- if (n > 1) stats::qt((1 + {conf}) / 2, n - 1) * stats::sd(x) / sqrt(n) else NA_real_",
            "  c(n = n, mean = m, lo = m - h, hi = m + h) })",
            "sx_pd_m <- do.call(rbind, sx_pd_s)",
            head + f"kind = \"two_groups\", n = nrow(sx_d), conf = {conf},",
            "  groups = I(sx_pd_lv), group_n = I(unname(sx_pd_m[, \"n\"])), group_mean = I(unname(sx_pd_m[, \"mean\"])),",
            "  group_lo = I(unname(sx_pd_m[, \"lo\"])), group_hi = I(unname(sx_pd_m[, \"hi\"])),",
            f"  raw_group = if (nrow(sx_d) <= {MAX_POINTS}) I(as.character(sx_d${g})) else \"omitted\",",
            f"  raw_y = {_cap(f'sx_d${y}')},",
            "  estimate = unname(sx_tt$estimate[1] - sx_tt$estimate[2]), est_lo = sx_tt$conf.int[1],",
            "  est_hi = sx_tt$conf.int[2], alternative = sx_tt$alternative)",
        ]
    elif key == "t_one_sample":
        body = [
            head + f"kind = \"one_sample\", n = length(sx_x), conf = {conf},",
            f"  raw_y = {_cap('sx_x')}, mu = {ctx.num('mu')}, estimate = unname(sx_tt$estimate),",
            "  est_lo = sx_tt$conf.int[1], est_hi = sx_tt$conf.int[2], alternative = sx_tt$alternative)",
        ]
    elif key == "t_paired":
        a, b = ctx.one("first"), ctx.one("second")
        body = [
            head + f"kind = \"paired\", n = length(sx_diff), conf = {conf},",
            f"  raw_first = {_cap(f'sx_d${a}')}, raw_second = {_cap(f'sx_d${b}')}, raw_diff = {_cap('sx_diff')},",
            "  estimate = unname(sx_tt$estimate), est_lo = sx_tt$conf.int[1], est_hi = sx_tt$conf.int[2],",
            "  alternative = sx_tt$alternative)",
        ]
    elif key in ("anova_oneway", "anova_factorial"):
        y, fs = ctx.one("dependent"), ctx.aliases("factors")
        fv = "c(" + ", ".join(f'"{f}"' for f in fs) + ")"
        body = [
            f"sx_pd_fs <- {fv}",
            "# model-based cell means of the fitted ANOVA (emmeans on the afex fit: pooled error variance, df_error)",
            *EMM_NOTES_R,   # ATA-X14-F02: a note of this emmeans call goes to the result's notes (shown), not stderr
            f"sx_pd_em <- as.data.frame(sx_emq(emmeans::emmeans(sx_fit, specs = sx_pd_fs, level = {conf})))",
            "if (length(sx_emn)) sx_result$notes <<- c(sx_result$notes, paste0(\"emmeans reported (plot data): \", sx_emn))",
            "sx_pd_key <- function(d) do.call(paste, c(lapply(sx_pd_fs, function(f) as.character(d[[f]])), sep = \"\\r\"))",
            "sx_pd_k <- sx_pd_key(sx_pd_em); sx_pd_kr <- sx_pd_key(sx_d)",
            f"sx_pd_raw_n <- vapply(sx_pd_k, function(k) sum(sx_pd_kr == k), 0)",
            f"sx_pd_raw_m <- vapply(sx_pd_k, function(k) mean(sx_d${y}[sx_pd_kr == k]), 0)",
            head + f"kind = \"cells\", n = nrow(sx_d), conf = {conf}, factors = I(sx_pd_fs),",
            "  factor_names = I(unname(vapply(sx_pd_fs, function(f) sx_names[[f]], \"\"))),",
            "  levels = lapply(sx_pd_fs, function(f) I(as.character(sx_pd_em[[f]]))),",
            "  mean = I(unname(sx_pd_em$emmean)), lo = I(unname(sx_pd_em$lower.CL)), hi = I(unname(sx_pd_em$upper.CL)),",
            "  df = I(unname(sx_pd_em$df)), raw_n = I(unname(sx_pd_raw_n)), raw_mean = I(unname(sx_pd_raw_m)),",
            "  interval = \"model-based (pooled error variance)\")",
        ]
    elif key == "anova_welch":
        y, g = ctx.one("dependent"), ctx.one("factor")
        body = [
            f"sx_pd_lv <- levels(sx_d${g})",
            f"sx_pd_s <- t(vapply(sx_pd_lv, function(l) {{ x <- sx_d${y}[sx_d${g} == l]; n <- length(x); m <- mean(x)",
            f"  h <- if (n > 1) stats::qt((1 + {conf}) / 2, n - 1) * stats::sd(x) / sqrt(n) else NA_real_",
            "  c(n, m, m - h, m + h, n - 1) }, numeric(5)))",
            head + f"kind = \"cells\", n = nrow(sx_d), conf = {conf}, factors = I(\"{g}\"), levels = list(I(sx_pd_lv)),",
            f"  factor_names = I(sx_names[[\"{g}\"]]),",
            "  mean = I(unname(sx_pd_s[, 2])), lo = I(unname(sx_pd_s[, 3])), hi = I(unname(sx_pd_s[, 4])),",
            "  df = I(unname(sx_pd_s[, 5])), raw_n = I(unname(sx_pd_s[, 1])), raw_mean = I(unname(sx_pd_s[, 2])),",
            "  interval = \"per-group t interval (each group's own SD; no pooled variance)\")",
        ]
    else:
        q = (f"stats::qt((1 + {conf}) / 2, stats::df.residual(sx_fit))" if _QUANT[key] == "t"
             else f"stats::qnorm((1 + {conf}) / 2)")
        body = [
            f"sx_pd_V <- {_COV[key]}   # the covariance the result reports (stored for verification, EXT-A3-03)",
            "sx_pd_mf <- stats::model.frame(sx_fit)",
            "sx_pd_y <- stats::model.response(sx_pd_mf)",
            "sx_pd_ylev <- if (is.factor(sx_pd_y)) I(levels(sx_pd_y)) else NULL",
            "if (is.factor(sx_pd_y)) sx_pd_y <- as.integer(sx_pd_y) - 1L",
            "if (is.logical(sx_pd_y)) sx_pd_y <- as.integer(sx_pd_y)",
            "sx_pd_off <- stats::model.offset(sx_pd_mf)",
            "sx_pd_expo <- if (is.null(sx_pd_off)) NULL else exp(sx_pd_off)",
            "sx_pd_fit <- unname(stats::fitted(sx_fit))",
            "sx_pd_res <- unname(if (inherits(sx_fit, \"glm\")) stats::residuals(sx_fit, type = \"pearson\") else "
            "stats::residuals(sx_fit))",
            "sx_pd_tt <- stats::delete.response(stats::terms(sx_fit))",
            "sx_pd_off_vars <- if (is.null(attr(sx_pd_tt, \"offset\"))) character() else",
            "  all.vars(attr(sx_pd_tt, \"variables\")[[attr(sx_pd_tt, \"offset\") + 1]])",
            "sx_pd_pred <- setdiff(all.vars(sx_pd_tt), sx_pd_off_vars)",
            "sx_pd_grid <- NULL; sx_pd_grid_why <- \"\"",
            "if (length(sx_pd_pred) != 1) {",
            "  sx_pd_grid_why <- paste0(\"the model has \", length(sx_pd_pred), \" predictor variables: a fitted line would \",",
            "    \"have to hold the others at chosen values (the Teaching Studio draws those conditional plots)\")",
            "} else if (!is.numeric(sx_pd_mf[[sx_pd_pred]])) {",
            "  sx_pd_grid_why <- \"the predictor is categorical: see the coefficient panel (level contrasts)\"",
            "} else {",
            "  sx_pd_nd <- data.frame(seq(min(sx_pd_mf[[sx_pd_pred]]), max(sx_pd_mf[[sx_pd_pred]]), length.out = 60))",
            "  names(sx_pd_nd) <- sx_pd_pred",
            "  # the offset column must exist for model.frame(); model.matrix() leaves the offset out, so the band is at",
            "  # offset 0 = the rate per ONE unit of exposure whatever value is filled in here (AUD9-07e)",
            "  for (v in sx_pd_off_vars) sx_pd_nd[[v]] <- 1",
            "  sx_pd_X <- stats::model.matrix(sx_pd_tt, sx_pd_nd)",
            "  sx_pd_eta <- drop(sx_pd_X %*% stats::coef(sx_fit))",
            "  sx_pd_se <- sqrt(pmax(rowSums((sx_pd_X %*% sx_pd_V) * sx_pd_X), 0))",
            f"  sx_pd_q <- {q}",
            "  sx_pd_inv <- if (inherits(sx_fit, \"glm\")) stats::family(sx_fit)$linkinv else identity",
            "  sx_pd_grid <- list(x = I(sx_pd_nd[[sx_pd_pred]]), fit = I(sx_pd_inv(sx_pd_eta)),",
            "    lo = I(sx_pd_inv(sx_pd_eta - sx_pd_q * sx_pd_se)), hi = I(sx_pd_inv(sx_pd_eta + sx_pd_q * sx_pd_se)),",
            "    eta = I(sx_pd_eta), se_link = I(sx_pd_se), quantile = sx_pd_q, predictor = sx_pd_pred,",
            "    X = unname(sx_pd_X), X_names = I(colnames(sx_pd_X)),",
            "    raw_x = " + _cap("sx_pd_mf[[sx_pd_pred]]") + ")",
            "}",
            *_DESIGN_R,
            head + f"kind = \"model\", n = nrow(sx_pd_mf), conf = {conf},",
            "  family = if (inherits(sx_fit, \"glm\")) stats::family(sx_fit)$family else \"gaussian\",",
            "  link = if (inherits(sx_fit, \"glm\")) stats::family(sx_fit)$link else \"identity\",",
            f"  observed = {_cap('sx_pd_y')}, fitted = {_cap('sx_pd_fit')}, residual = {_cap('sx_pd_res')},",
            "  exposure = if (is.null(sx_pd_expo)) NULL else " + _cap("sx_pd_expo") + ",",
            "  has_offset = !is.null(sx_pd_off),",
            "  residual_type = if (inherits(sx_fit, \"glm\")) \"Pearson\" else \"raw (y - fitted)\",",
            "  coef = I(unname(stats::coef(sx_fit))), coef_names = I(names(stats::coef(sx_fit))),",
            "  vcov = unname(as.matrix(sx_pd_V)),   # EXT-A3-03: the covariance of the band, checked against the table",
            "  quantile_df = " + ("stats::df.residual(sx_fit)" if _QUANT[key] == "t" else "NULL") + ",",
            # alpha.7 (REQ-10): the residual SD of an ordinary lm, the variance source of an opt-in prediction interval
            "  sigma = " + ("stats::sigma(sx_fit)" if key == "lm" else "NULL") + ",",
            "  grid = sx_pd_grid, grid_unavailable = sx_pd_grid_why,",
            "  design = sx_pd_design, rownames = sx_pd_rn, row_vars = sx_pd_rows, response_levels = sx_pd_ylev)",
        ]
    return ("\n# ---- StatExplore: standard plot data from the fitted object above (B-07; no refit) ----\n"
            "sx_result$plot_data <- tryCatch(local({\n" + "\n".join("  " + ln for ln in body) + "\n}), error = "
            "function(e) list(status = \"failed\", reason = conditionMessage(e)))\n")


def _arr(v: Any) -> list[float | None] | str | None:
    if v is None:
        return None
    if isinstance(v, str):
        return v
    if not isinstance(v, list):
        v = [v]
    return [None if x is None else float(x) for x in v]


_ARRAYS = {"group_n", "group_mean", "group_lo", "group_hi", "raw_y", "raw_first", "raw_second", "raw_diff", "observed",
           "fitted", "residual", "exposure", "coef", "mean", "lo", "hi", "df", "raw_n", "raw_mean", "time",
           "fitted_population", "fitted_subject"}
_GRID_ARRAYS = {"x", "fit", "lo", "hi", "eta", "se_link", "raw_x"}


def parse(raw: Any, key: str) -> dict[str, Any]:
    """Normalize the R payload (length-1 vectors arrive as scalars; NA as None)."""
    if not isinstance(raw, dict):
        return {"schema": SCHEMA, "status": "failed", "reason": "no plot data returned"}
    if raw.get("status") != "ok":
        st = "unavailable" if raw.get("status") == "unavailable" else "failed"
        return {"schema": SCHEMA, "status": st, "reason": str(raw.get("reason") or "unknown")}
    out: dict[str, Any] = {"analysis": key}
    for k, v in raw.items():
        if isinstance(v, dict) and not v:      # R NULL arrives as {} (jsonlite)
            v = None
        if k == "held_levels" and isinstance(v, (list, dict)):
            vals = list(v.values()) if isinstance(v, dict) else v
            out[k] = [x if isinstance(x, list) else ([] if x in (None, {}) else [x]) for x in vals]
            continue
        if k == "time_level_values":
            out[k] = _arr(v)
            continue
        if k == "traj" and isinstance(v, dict):
            out[k] = {tk: (_arr(tv) if tk in ("x", "fit", "lo", "hi") else (tv if isinstance(tv, list) else [tv]))
                      for tk, tv in v.items()}
            continue
        if k == "grid":
            out[k] = None if not isinstance(v, dict) else {gk: (_arr(gv) if gk in _GRID_ARRAYS else gv)
                                                          for gk, gv in v.items()}
        elif k in ("groups", "raw_group", "coef_names", "factors", "id", "held", "held_names", "rownames",
                   "factor_names", "time_levels", "series_levels", "cluster"):
            out[k] = v if isinstance(v, (list, str)) else [v]
        elif k == "levels":
            out[k] = [x if isinstance(x, list) else [x] for x in (v if isinstance(v, list) and v and isinstance(v[0], list)
                                                                   else [v])]
        elif k in _ARRAYS:
            out[k] = _arr(v)
        else:
            out[k] = v
    out["schema"], out["status"] = SCHEMA, "ok"
    return out


# ---- panels (what the Plots window draws; pure data) ----------------------------------------------------------------------
def panels(result) -> list[dict[str, Any]]:
    """Plot-ready panels from the stored plot data (+ the coefficient table): every coordinate is a stored value."""
    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else None
    if not isinstance(pd_, dict) or pd_.get("status") != "ok":
        return []
    lvl = f"{(pd_.get('conf') or 0.95) * 100:g}%"
    k = pd_.get("kind")
    out: list[dict[str, Any]] = []
    if k == "two_groups":
        out.append({"id": "group_means", "type": "points_ci", "title": "Group means (raw data) with per-group t intervals",
                    "x": list(pd_["groups"]), "y": pd_["group_mean"], "lo": pd_["group_lo"], "hi": pd_["group_hi"],
                    "raw": None if pd_.get("raw_y") == "omitted" else (pd_.get("raw_group"), pd_.get("raw_y")),
                    "scale": "outcome units (raw data)", "interval": f"{lvl} t interval of each group mean "
                    "(descriptive; the test's interval is the next panel)"})
    if k in ("two_groups", "one_sample", "paired"):
        null = pd_.get("mu") if k == "one_sample" else 0.0
        g = pd_.get("groups") or ["", ""]
        what = {"two_groups": f"difference in means ({g[0]} minus {g[-1]})", "one_sample": "mean",
                "paired": "mean of the paired differences (first minus second)"}[k]
        out.append({"id": "estimate", "type": "estimate_ci", "title": f"Estimate with the test's interval: {what}",
                    "y": pd_.get("estimate"), "lo": pd_.get("est_lo"), "hi": pd_.get("est_hi"), "null": null,
                    "scale": "outcome units", "interval": f"{lvl} t interval ({pd_.get('alternative')}); an infinite "
                    "bound of a one-sided interval is drawn open"})
    if k in ("one_sample", "paired"):
        vals = pd_.get("raw_diff") if k == "paired" else pd_.get("raw_y")
        if vals != "omitted" and vals:
            out.append({"id": "raw", "type": "strip", "title": "Paired differences (raw data)" if k == "paired" else
                        "Raw values", "y": vals, "ref": pd_.get("mu") if k == "one_sample" else 0.0,
                        "scale": "outcome units (raw data)", "interval": "none"})
    if k == "paired" and pd_.get("raw_first") not in (None, "omitted"):
        out.append({"id": "trajectories", "type": "pairs", "title": "Paired trajectories (raw data)",
                    "a": pd_["raw_first"], "b": pd_["raw_second"], "scale": "outcome units (raw data)",
                    "interval": "none"})
    if k == "model":
        expo = pd_.get("exposure")
        if pd_.get("observed") != "omitted":
            obs, fit = pd_["observed"], pd_["fitted"]
            scale = "response scale"
            if isinstance(expo, list):
                obs = [o / e for o, e in zip(obs, expo)]
                fit = [f / e for f, e in zip(fit, expo)]
                scale = "rate per unit of exposure (observed count / exposure vs fitted mean / exposure)"
            out.append({"id": "observed_fitted", "type": "scatter", "title": "Observed vs fitted (raw vs model)",
                        "x": fit, "y": obs, "identity_line": True, "xlab": "fitted", "ylab": "observed",
                        "scale": scale, "interval": "none"})
            out.append({"id": "residuals", "type": "scatter", "title": f"{pd_.get('residual_type')} residuals vs fitted",
                        "x": pd_["fitted"], "y": pd_["residual"], "hline": 0.0, "xlab": "fitted (response scale)",
                        "ylab": "residual", "scale": "response scale", "interval": "none"})
        g = pd_.get("grid")
        if isinstance(g, dict):
            held = band_withheld(result)          # EXT-A3-03: an unverifiable band is withheld, the line is drawn
            lo, hi = (g["lo"], g["hi"]) if not held else ([None] * len(g["x"]), [None] * len(g["x"]))
            out.append({"id": "fitted_line", "type": "line_band", "title": f"Fitted relationship: {_names(result).get(g.get('predictor'), g.get('predictor'))}",
                        "x": g["x"], "y": g["fit"], "lo": lo, "hi": hi, "band_withheld": held,
                        "scale": ("response scale" if pd_.get("link") == "identity" else
                                  f"response scale (inverse {pd_.get('link')} link)")
                        + ("; rate per ONE unit of exposure" if pd_.get("has_offset") or isinstance(expo, list)
                           else ""),
                        "interval": f"none drawn ({held})" if held else
                        f"{lvl} Wald interval of the fitted mean on the link scale, transformed; "
                        f"{_COV_LABEL.get(result.kind, 'model covariance')}; not a prediction interval"})
        coef = _coef_panel(result)
        if coef:
            out.append(coef)
    if k == "cells":
        out.append(_cells_panel(result, pd_, lvl))
    if k == "longitudinal":
        out += _longitudinal_panels(result, pd_, lvl)
    return out


def _names(result) -> dict[str, str]:
    """alias -> variable name, from the result's own inputs (the stored plot data keeps R's aliases)."""
    out = {}
    for vs in (result.inputs.get("variables") or {}).values():
        for v in vs:
            if isinstance(v, dict) and v.get("alias"):
                out[v["alias"]] = v.get("name", v["alias"])
    return out


def _cells_panel(result, pd_: dict[str, Any], lvl: str) -> dict[str, Any]:
    nm = _names(result)
    fs = list(pd_["factor_names"]) if isinstance(pd_.get("factor_names"), list) else [nm.get(f, f) for f in pd_["factors"]]
    levels = pd_["levels"]
    first = list(dict.fromkeys(levels[0]))
    keys = [" × ".join(str(levels[j][i]) for j in range(1, len(levels))) or "all" for i in range(len(levels[0]))]
    series = []
    for name in dict.fromkeys(keys):
        idx = [i for i, k in enumerate(keys) if k == name]
        pos = {levels[0][i]: i for i in idx}
        series.append({"name": name, "y": [pd_["mean"][pos[c]] if c in pos else None for c in first],
                       "lo": [pd_["lo"][pos[c]] if c in pos else None for c in first],
                       "hi": [pd_["hi"][pos[c]] if c in pos else None for c in first]})
    return {"id": "cell_means", "type": "interaction", "categories": first, "series": series,
            "title": ("Interaction plot: cell means of " + " × ".join(fs)) if len(fs) > 1 else f"Group means by {fs[0]}",
            "xlab": fs[0], "legend": " × ".join(fs[1:]),
            "scale": "outcome units", "interval": f"{lvl} " + str(pd_.get("interval"))}


def _longitudinal_panels(result, pd_: dict[str, Any], lvl: str) -> list[dict[str, Any]]:
    gee = pd_.get("estimator") == "gee"
    tr = pd_["traj"]
    withheld = band_withheld(result)              # EXT-A3-03: an unverifiable band is withheld, the line is drawn
    series = []
    for name in dict.fromkeys(tr["series"]):
        idx = [i for i, s_ in enumerate(tr["series"]) if s_ == name]
        series.append({"name": name, "x": [tr["x"][i] for i in idx], "y": [tr["fit"][i] for i in idx],
                       "lo": [None if withheld else tr["lo"][i] for i in idx],
                       "hi": [None if withheld else tr["hi"][i] for i in idx]})
    raw: dict[str, tuple[list, list]] = {}
    if pd_.get("id") != "omitted" and pd_.get("observed") != "omitted":
        for i, t, y in zip(pd_["id"], pd_["time"], pd_["observed"]):
            raw.setdefault(i, ([], []))
            raw[i][0].append(t)
            raw[i][1].append(y)
    held = ", ".join(f"{_names(result).get(n, n)} = {v}" for n, v in zip(pd_.get("held_names") or [],
                                                                           pd_.get("held") or []))
    scale = "probability of the event" if pd_.get("family") == "binomial" else "outcome units"
    out = [{"id": "trajectories", "type": "trajectories", "series": series, "raw": raw,
            "title": ("Marginal (population-average) predictions over time — GEE" if gee else
                      "Population-level trajectory (random effects = 0)"
                      + (": conditional, not marginal, for this logit model" if pd_.get("family") == "binomial" else
                         ": with an identity link this is also the marginal mean")),
            "scale": scale + ("" if not held else f"; other predictors held at {held}") + "; grey: observed data",
            "band_withheld": withheld,
            "interval": f"none drawn ({withheld})" if withheld else f"{lvl} Wald interval on the linear-predictor scale, "
            "transformed; " + ("robust (sandwich) covariance" if gee else "model-based fixed-effect covariance")}]
    if pd_.get("family") == "gaussian" and pd_.get("observed") != "omitted":
        fit = pd_.get("fitted_subject") or pd_.get("fitted_population")
        out.append({"id": "observed_fitted", "type": "scatter", "title": "Observed vs fitted ("
                    + ("marginal" if gee else "participant-specific, including random effects") + ")",
                    "x": fit, "y": pd_["observed"], "identity_line": True, "xlab": "fitted", "ylab": "observed",
                    "scale": "outcome units", "interval": "none"})
    return out


def has_panels(result) -> bool:
    """Cheap check (no panel is built): does this result carry usable plot data?"""
    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else None
    return result.kind in RESULT_KINDS and isinstance(pd_, dict) and pd_.get("status") == "ok"


def unavailable(result) -> list[str]:
    """Reasons for panels that are not drawn (shown in the Plots window)."""
    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else None
    if result.kind not in RESULT_KINDS:
        return ["no standard plots are defined for this analysis yet"]
    if not isinstance(pd_, dict):
        return ["this result has no plot data (fitted before Alpha.3 or by another route); it is not refitted to make "
                "one: run the analysis again for a new result with plots"]
    if pd_.get("status") != "ok":
        return [f"plot data {pd_.get('status')}: {pd_.get('reason')}"]
    out = []
    if any(pd_.get(k) == "omitted" for k in ("raw_y", "observed", "raw_diff", "time")):
        out.append(f"per-row points not stored (n > {MAX_POINTS:,}); summaries are drawn")
    if pd_.get("kind") == "model" and _coef_panel(result) is None:
        out.append("coefficient panel: the coefficient table has no interval columns")
    tr = pd_.get("traj") if pd_.get("kind") == "longitudinal" else None
    if isinstance(tr, dict) and isinstance(tr.get("lo"), list) and None in tr["lo"]:      # AUD20-01: GEE has no table
        from .covstruct import ILL_CONDITIONED_CAUSE

        k = sum(v is None for v in tr["lo"])
        out.append(f"interval band not drawn at {k} of {len(tr['lo'])} grid points: the Wald variance there is too "
                   f"ill-conditioned to be reliable ({ILL_CONDITIONED_CAUSE})")
    if pd_.get("kind") == "model" and not isinstance(pd_.get("grid"), dict):
        out.append("fitted relationship: " + str(pd_.get("grid_unavailable") or "not available"))
    held = band_withheld(result)
    if held:
        out.append("interval band: " + held)
    return out


BAND_UNVERIFIED = "BAND-UNVERIFIED-NO-COVARIANCE"


def band_withheld(result) -> str:
    """EXT-A3-03 (alpha.7): why the interval band of the fitted line / trajectory is withheld ('' = it is drawn).
    A historical fit stored no coefficient covariance with its plot data, so its band cannot be recomputed; its stored
    bounds are checked for possibility only (finite, paired, ordered, symmetric on the link scale: `verify_report`).
    Covariance is never invented: the band is UNVERIFIED and withheld, the fitted line and the result's own tables stay
    readable. A fit whose script stored the covariance and lost it is refused instead (`_cov_required`)."""
    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else None
    if not isinstance(pd_, dict) or pd_.get("status") != "ok":
        return ""
    k = pd_.get("kind")
    if k == "model":
        if not isinstance(pd_.get("grid"), dict) or pd_.get("vcov") is not None or _cov_required(result):
            return ""
    elif k == "longitudinal":
        tr = pd_.get("traj") if isinstance(pd_.get("traj"), dict) else {}
        V = tr.get("V")
        if isinstance(V, list) and V or _table(result, "Population-level trajectory") is not None:
            return ""
    else:
        return ""
    return (f"UNVERIFIED [{BAND_UNVERIFIED}]: this result was fitted before the coefficient covariance was stored with "
            "its plot data, so the interval band cannot be recomputed and is not drawn (only the fitted line is). "
            "Run the analysis again for a verified band; the result's own tables are unchanged.")


def _coef_panel(result) -> dict[str, Any] | None:
    t = next((t for t in result.tables if t.name.startswith("Coefficients")), None)
    if t is None:
        return None
    c = t.columns
    est = next((x for x in ("estimate", "B") if x in c), None)
    if est is None or "term" not in c:
        return None
    rows = [r for r in t.rows if r[c.index("term")] != "(Intercept)"]
    ratio = next((x for x in ("odds_ratio", "rate_ratio", "count_ratio", "mean_ratio") if x in c), None)
    lo_r = next((x for x in ("ratio_ci_low", "or_ci_low") if x in c), None)
    hi_r = next((x for x in ("ratio_ci_high", "or_ci_high") if x in c), None)
    if ratio and lo_r and hi_r:          # logistic: odds ratios with their (profile) intervals (AUD9-07d)
        return {"id": "coefficients", "type": "forest", "title": f"{ratio.replace('_', ' ')}s with intervals (from the "
                "coefficient table)", "labels": [r[c.index("term")] for r in rows], "y": [r[c.index(ratio)] for r in rows],
                "lo": [r[c.index(lo_r)] for r in rows], "hi": [r[c.index(hi_r)] for r in rows], "null": 1.0,
                "log": True, "scale": "ratio scale (log axis)", "interval": t.notes or "as in the coefficient table"}
    if "ci_low" not in c or "ci_high" not in c:
        return None
    return {"id": "coefficients", "type": "forest", "title": "Coefficients with intervals (from the coefficient table)",
            "labels": [r[c.index("term")] for r in rows], "y": [r[c.index(est)] for r in rows],
            "lo": [r[c.index("ci_low")] for r in rows], "hi": [r[c.index("ci_high")] for r in rows], "null": 0.0,
            "log": False, "scale": "coefficient scale", "interval": t.notes or "as in the coefficient table"}


def _close(a: Any, b: Any, rel: float = 1e-10, abs_: float = 1e-12) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(float(a), float(b), rel_tol=rel, abs_tol=abs_)


def _table(result, *names):
    return next((t for t in result.tables if t.name in names and t.rows), None)


def bind(pd_: dict[str, Any], result) -> dict[str, Any]:
    """Tie stored plot data to the result it was computed with (AUD9-04): result ID and the analysed-row identity."""
    if pd_.get("status") == "ok":
        rows = (result.values.get("sample_flow") or {}).get("row_positions_sha256") or \
            (result.values.get("identity") or {}).get("rows")
        pd_["binding"] = {"result_id": result.id, "rows": rows}
    return pd_


def verify_report(result) -> tuple[list[str], list[str]]:
    """(problems, checks actually performed) between the stored plot data and the result's own record. The Plots window
    states exactly the checks performed and never claims more (AUD9-04)."""
    pd_ = result.values.get("plot_data") or {}
    if pd_.get("status") != "ok":
        return [], []
    bad: list[str] = []
    done: list[str] = []
    k = pd_.get("kind")
    b = pd_.get("binding")
    rows = (result.values.get("sample_flow") or {}).get("row_positions_sha256") or \
        (result.values.get("identity") or {}).get("rows")
    if not isinstance(b, dict) or b.get("result_id") != result.id or (rows and b.get("rows") != rows):
        bad.append("the plot data is not bound to this result (result ID / analysed rows)")
    done.append("bound to this result and its analysed rows")
    if pd_.get("n") != result.n_used:
        bad.append(f"plot data n {pd_.get('n')} differs from n used {result.n_used}")
    done.append("n")
    if k in ("two_groups", "one_sample", "paired"):
        test = next((t for t in result.tables if t.rows and ("difference" in t.columns or "mean_difference" in t.columns
                                                            or t.name == "One-sample t-test")), None)
        if test is not None:
            r = dict(zip(test.columns, test.rows[0]))
            est = r.get("difference", r.get("mean_difference", r.get("mean")))
            for a, b2, what in ((pd_.get("estimate"), est, "estimate"), (pd_.get("est_lo"), r.get("ci_low"), "ci_low"),
                                (pd_.get("est_hi"), r.get("ci_high"), "ci_high")):
                if not _close(a, b2, 1e-12):
                    bad.append(f"plotted {what} {a} differs from the table's {b2}")
            done.append("the test estimate and interval")
    missing = [f for f in _REQUIRED.get(k, ()) if f not in pd_ or pd_.get(f) is None and f not in _NULLABLE]
    if missing:                                          # EXT-A3-03: a required drawn value is missing -> refused
        bad.append("required plot values are missing: " + ", ".join(missing))
    if k == "two_groups":
        gt = _table(result, "Group descriptives")
        if gt is not None:
            c = gt.columns
            tab = [(r[c.index("group")], r[c.index("n")], r[c.index("mean")]) for r in gt.rows]
            got = list(zip(pd_.get("groups") or [], pd_.get("group_n") or [], pd_.get("group_mean") or []))
            if len(tab) != len(got) or any(a[0] != b2[0] or not _close(a[1], b2[1]) or not _close(a[2], b2[2], 1e-12)
                                           for a, b2 in zip(tab, got)):
                bad.append("plotted group means / sizes differ from 'Group descriptives'")
            done.append("group means and sizes")
            if "sd" in c:                                # EXT-A3-03: each group's interval from its own n, mean, SD
                import scipy.stats as st

                conf = pd_.get("conf") or 0.95
                los, his = pd_.get("group_lo") or [], pd_.get("group_hi") or []
                for i, r in enumerate(gt.rows):
                    n, m, sd = r[c.index("n")], r[c.index("mean")], r[c.index("sd")]
                    lo, hi = (los[i] if i < len(los) else None), (his[i] if i < len(his) else None)
                    if n is not None and n > 1 and sd is not None:
                        h = st.t.ppf((1 + conf) / 2, n - 1) * sd / math.sqrt(n)
                        if not _close(lo, m - h, 1e-9) or not _close(hi, m + h, 1e-9):
                            bad.append(f"plotted interval of group {r[c.index('group')]} is not its t interval "
                                       "from 'Group descriptives'")
                    elif lo is not None or hi is not None:
                        bad.append(f"group {r[c.index('group')]} has an interval although it has no SD")
                done.append("each group's t interval recomputed from 'Group descriptives'")
    if k == "cells" and isinstance(pd_.get("raw_n"), list):
        _verify_cells(result, pd_, bad, done)
    if k == "longitudinal":
        _verify_longitudinal(result, pd_, bad, done)
    if k == "model":
        _verify_model(result, pd_, bad, done)
    return bad, done


_REQUIRED = {"two_groups": ("groups", "group_n", "group_mean", "group_lo", "group_hi", "estimate", "est_lo", "est_hi",
                             "raw_y", "raw_group"),
             "one_sample": ("estimate", "est_lo", "est_hi", "raw_y", "mu"),
             "paired": ("estimate", "est_lo", "est_hi", "raw_first", "raw_second", "raw_diff"),
             "model": ("coef", "coef_names", "observed", "fitted", "residual", "family", "link"),
             "cells": ("factors", "levels", "mean", "lo", "hi"),
             "longitudinal": ("traj", "observed")}
_NULLABLE = {"est_lo", "est_hi"}          # one-sided intervals have an infinite (null) bound
_EMM_STATS = ("emmean", "SE", "df", "lower.CL", "upper.CL", "asymp.LCL", "asymp.UCL")


def _verify_cells(result, pd_, bad: list[str], done: list[str]) -> None:
    """Every DRAWN cell value (mean, lo, hi, label) against the result's own table (AUD11-04)."""
    if sum(pd_["raw_n"]) != result.n_used:
        bad.append(f"cell sizes add up to {sum(pd_['raw_n'])}, not n used {result.n_used}")
    levels = pd_.get("levels") or []
    cells = list(zip(*levels)) if levels else []
    k = len(levels)
    if pd_.get("analysis") == "anova_welch" or (str(pd_.get("interval") or "").startswith("per-group")):
        gt = _table(result, "Group descriptives")
        if gt is None:
            return
        import scipy.stats as st

        c = gt.columns
        tab = {str(r[c.index("group")]): r for r in gt.rows}
        conf = pd_.get("conf") or 0.95
        for i, (lv,) in enumerate(cells):
            r = tab.get(str(lv))
            if r is None:
                bad.append(f"plotted group {lv} is not in 'Group descriptives'")
                continue
            n, m, sd = r[c.index("n")], r[c.index("mean")], r[c.index("sd")]
            h = st.t.ppf((1 + conf) / 2, n - 1) * sd / math.sqrt(n) if n and n > 1 else None
            if not _close(pd_["mean"][i], m, 1e-12) or (h is not None and (
                    not _close(pd_["lo"][i], m - h, 1e-9) or not _close(pd_["hi"][i], m + h, 1e-9))):
                bad.append(f"plotted group {lv} (mean / interval) differs from 'Group descriptives' and its t interval")
        if len(tab) != len(cells):
            bad.append("plotted groups differ from 'Group descriptives'")
        done.append("each group's mean and t interval recomputed from 'Group descriptives'")
        return
    em = next((t for t in result.tables if t.rows and t.name == ("Estimated marginal means: all cells" if k > 1 else "")),
              None) if k > 1 else next((t for t in result.tables if t.name.startswith("Estimated marginal means")
                                        and t.rows), None)
    if em is None:
        return
    c = em.columns
    fcols = [x for x in c if x not in _EMM_STATS]
    if len(fcols) != k:
        bad.append(f"'{em.name}' does not have the plotted factors")
        return
    fn = pd_.get("factor_names")
    if isinstance(fn, list) and [str(x) for x in fn] != fcols:       # AUD14-02d: axis / legend order
        bad.append(f"plotted factor order {fn} differs from '{em.name}' ({fcols})")
    if not isinstance(fn, list) and k > 1:
        done.append("NOT checked: the factor order of the axis and legend (fitted before the factor names were stored)")
    tab = {tuple(str(r[c.index(f)]) for f in fcols): r for r in em.rows}
    for i, cell in enumerate(cells):
        r = tab.get(tuple(str(x) for x in cell))
        if r is None or not _close(r[c.index("emmean")], pd_["mean"][i]) or \
                not _close(r[c.index("lower.CL")], pd_["lo"][i], 1e-9) or \
                not _close(r[c.index("upper.CL")], pd_["hi"][i], 1e-9):
            bad.append(f"plotted cell {' × '.join(map(str, cell))} differs from '{em.name}'")
    if len(tab) != len(cells):
        bad.append(f"plotted cells differ from '{em.name}'")
    done.append(f"every cell's mean, interval and labels against '{em.name}'")


def _r_num_bytes(values: list) -> bytes:
    import struct

    return struct.pack("<i", len(values)) + bytes(1 if v is None else 0 for v in values) + b"".join(
        struct.pack("<d", 0.0 if v is None else float(v)) for v in values)


def _r_num_sha(values: list) -> str:
    """The SHA-256 R's sx_put_num writes (int32 length, NA flags, little-endian doubles): the response fingerprint."""
    import hashlib
    import struct

    b = struct.pack("<i", len(values)) + bytes(1 if v is None else 0 for v in values) + b"".join(
        struct.pack("<d", 0.0 if v is None else float(v)) for v in values)
    return hashlib.sha256(b).hexdigest()


def _verify_longitudinal(result, pd_, bad: list[str], done: list[str]) -> None:
    obs = pd_.get("observed")
    if isinstance(obs, list) and len(obs) != result.n_used:
        bad.append("plot data rows differ from n used")
    ident = result.values.get("identity") or {}
    rn = pd_.get("rownames")
    if isinstance(obs, list) and isinstance(rn, list) and ident.get("response") and len(rn) == len(obs):
        try:
            order = sorted(range(len(rn)), key=lambda i: float(rn[i]))
            if _r_num_sha([obs[i] for i in order]) != ident["response"]:
                bad.append("the plotted observed values are not the fitted outcome (response fingerprint differs)")
            done.append("observed values against the fit's response fingerprint")
        except ValueError:
            pass                    # non-numeric row names: the canonical order is R's locale order (not re-derived)
    tr = pd_.get("traj") or {}
    tab = next((t for t in result.tables if t.name == "Population-level trajectory"), None)
    if tab is not None and isinstance(tr.get("fit"), list):   # same grid as the result's own trajectory table
        c = tab.columns
        if len(tab.rows) != len(tr["fit"]):
            bad.append("plotted trajectory grid differs from the result's trajectory table")
        else:
            for i, r in enumerate(tab.rows):
                for col, key in (("predicted", "fit"), ("ci_low", "lo"), ("ci_high", "hi")):
                    v, w = r[c.index(col)], tr[key][i]
                    if not _close(v, w, 1e-9):
                        bad.append(f"plotted trajectory {key}[{i}] {w} differs from the table's {v}")
                        break
            sv = pd_.get("series_variable")
            if sv and sv in c and isinstance(tr.get("series"), list):
                if [str(r[c.index(sv)]) for r in tab.rows] != [str(x) for x in tr["series"]]:
                    bad.append("plotted series labels differ from the trajectory table")
        done.append("the trajectory (fit, interval, series) against the result's 'Population-level trajectory' table")
    X, xn = tr.get("X"), tr.get("X_names")
    coef_t = next((t for t in result.tables if t.name.startswith(("Fixed effects", "Coefficients")) and "term" in t.columns),
                  None)
    inv = _LINKINV.get(pd_.get("link") or "identity")
    band_checked = tab is not None
    x_ok = series_ok = held_ok = False
    if isinstance(X, list) and isinstance(xn, list) and coef_t is not None and inv is not None:
        c = coef_t.columns
        est = next((x for x in ("estimate", "B", "log_odds") if x in c), None)
        beta = {str(r[c.index("term")]): r[c.index(est)] for r in coef_t.rows} if est else {}
        if set(beta) != set(xn):
            bad.append(f"the trajectory design columns {sorted(xn)} differ from the coefficient table {sorted(beta)}")
        else:
            b = [beta[n] for n in xn]
            for i, row in enumerate(X):
                try:
                    f = inv(sum(bb * v for bb, v in zip(b, row)))
                except OverflowError:
                    f = float("nan")
                if not _close(f, tr["fit"][i], 1e-8, 1e-10):
                    bad.append(f"plotted trajectory fit[{i}] is not the model's prediction from its coefficients")
                    break
            what = ["fit"]
            if _check_band(pd_, X, b, inv, tr, bad, done, result):
                what.append("interval band from the stored coefficient covariance")
                band_checked = True
            x_ok = _check_x(pd_, X, xn, tr, bad)
            if x_ok:
                what.append("x positions")
            series_ok = _check_series(pd_, X, xn, tr, bad)
            if series_ok:
                what.append("series labels")
            held_ok = _check_held(pd_, X, xn, bad)
            if held_ok:
                what.append("held-at values")
            done.append("the trajectory recomputed from the coefficient table and its design rows ("
                        + ", ".join(what) + ")")
    # AUD17-01 / -02: whatever is drawn but not checked is declared
    if not x_ok:
        done.append("NOT checked: the x positions of the trajectory")
    if pd_.get("series_variable") and not series_ok:
        done.append("NOT checked: the series labels")
    if pd_.get("held_names") and not held_ok:
        done.append("NOT checked: the held-at values")
    lo, hi, fit = tr.get("lo"), tr.get("hi"), tr.get("fit")
    if not band_checked and all(isinstance(v, list) for v in (lo, hi, fit)):
        if len({len(lo), len(hi), len(fit)}) != 1 or any((a is None) != (b is None) for a, b in zip(lo, hi)):
            bad.append("the stored interval band has unpaired bounds (one bound missing)")       # EXT-A3-03
        elif any(not _real(v) for a, b in zip(lo, hi) if a is not None for v in (a, b)):
            bad.append("the stored interval band has a non-finite or non-numeric bound")
        elif any(a is not None and b is not None and f is not None and not (a - 1e-12 <= f <= b + 1e-12)
                 for a, f, b in zip(lo, fit, hi)):
            bad.append("the plotted interval band does not contain the plotted fit")
        done.append("NOT checked: the interval band beyond containing the fit with finite, paired bounds (no "
                    "coefficient covariance stored with this result: fitted before it was stored); the band is "
                    "WITHHELD, not drawn")
    _check_raw_rows(result, pd_, bad, done)
    if pd_.get("family") == "gaussian" and isinstance(obs, list):        # the observed-vs-fitted panel is drawn
        done.append("NOT checked: the fitted values of the observed-vs-fitted panel (no stored per-row design)")


def _check_band(pd_, X, b, inv, tr, bad, done, result=None) -> bool:
    """AUD17-03: lo / hi = linkinv(eta -+ z sqrt(x V x')) with the coefficient covariance V stored at fit time.
    AUD19-04: x V x' sums n^2 terms that cancel on an ill-conditioned design (a raw quadratic in uncentred calendar
    years: terms 1e13 times the result), so R and Python agree only within the rounding bound of that sum,
    4 (n^2 + 2) u sum|x_j V_jk x_k| (u = 2^-53), and the stored V itself is then inaccurate: R reports no band (NA)
    where sum|x_j V_jk x_k| > WALD_COND_MAX x V x' (sx_pred_var). A withheld row must be ill-conditioned, a drawn one
    must not be."""
    from statistics import NormalDist

    from .covstruct import ILL_CONDITIONED_CAUSE, WALD_COND_MAX

    V = tr.get("V")
    if not (isinstance(V, list) and V and isinstance(V[0], list) and len(V) == len(b)):
        return False
    V, cbad = covariance_problems(V, len(b))          # EXT-A3-03: finite, symmetric, PSD up to roundoff
    if cbad or V is None:
        bad += [f"the trajectory's coefficient covariance: {c}" for c in cbad]
        return True
    z = NormalDist().inv_cdf((1 + (pd_.get("conf") or 0.95)) / 2)
    u = 2.0 ** -53
    withheld = 0
    # a row may be withheld above the threshold the fit itself used; a drawn row is judged by the current threshold.
    # EXT-A3-01 / AUD22-01: the threshold the fit used is read from the fit's OWN executed script (its sx_pred_var
    # definition), never from the plot-data metadata alone: deleting or editing `cond_max` cannot give a current fit
    # the 1e8 legacy exemption. A stored cond_max must equal the script's threshold.
    if result is None:          # unit-level use without a result (no provenance): the stored claim, known values only
        stored = pd_.get("cond_max")
        if stored is None:
            fit_max = 1e8
        elif isinstance(stored, (int, float)) and not isinstance(stored, bool) and float(stored) in (1e8, WALD_COND_MAX):
            fit_max = float(stored)
        else:
            bad.append(f"the stored band-withholding threshold {stored!r} is not one this program uses (1e8, "
                       f"{WALD_COND_MAX:g})")
            return True
    else:
        fit_max, why = fit_threshold(result, pd_)
        if why:
            bad.append(why)
            if fit_max is None and "script" in why:
                return True
    for i, row in enumerate(X):
        n = len(row)
        eta = sum(bb * v for bb, v in zip(b, row))
        terms = [row[j] * V[j][k] * row[k] for j in range(n) for k in range(n)]
        var, a = sum(terms), sum(abs(t) for t in terms)
        lo_r, hi_r = tr["lo"][i], tr["hi"][i]
        if lo_r is None and hi_r is None and fit_max is not None and not a <= fit_max * (1 - 1e-3) * var:
            withheld += 1                       # R's NA: ill-conditioned here too (margin: the two roundings of a / var)
            continue
        if lo_r is None or hi_r is None:
            bad.append(f"the interval band at grid row {i} is missing although its Wald variance is well conditioned")
            break
        if not a <= WALD_COND_MAX * (1 + 1e-3) * var:
            bad.append(f"the plotted interval band at grid row {i} cannot be computed reliably from the coefficient "
                       f"covariance (sum |x_j V_jk x_k| = {a / var if var > 0 else math.inf:.1e} x V x'): "
                       + ILL_CONDITIONED_CAUSE)
            break
        tol = 4 * (n * n + 2) * u * a           # rounding bound of x V x' (any summation order, both sides)
        _, _, why = derived_variance(list(row), V)  # EXT-A3-03: a materially negative variance is refused, not clamped
        if why:
            bad.append(f"the interval band at grid row {i}: {why}")
            break
        try:
            ses = [math.sqrt(max(var + d, 0.0)) for d in (-tol, 0.0, tol)]
            los, his = [inv(eta - z * se) for se in ses], [inv(eta + z * se) for se in ses]
        except OverflowError:
            los = his = [float("nan")]
        if not _within(lo_r, los) or not _within(hi_r, his):
            bad.append(f"the plotted interval band at grid row {i} is not the model's Wald band")
            break
    if withheld:
        done.append(f"the absence of the interval band at {withheld} of {len(X)} grid rows (its Wald variance is too "
                    "ill-conditioned there to be reliable: " + ILL_CONDITIONED_CAUSE + ")")
    return True


_PRED_VAR_RE = None


def fit_threshold(result, pd_: dict[str, Any]) -> tuple[float | None, str]:
    """(threshold the fit used to withhold bands, problem). Provenance = the fit's executed script: its sx_pred_var
    definition `ifelse(a <= <T> * q, q, NA_real_)` (1e8 from 8243e2f, WALD_COND_MAX from 77ee814); a script without
    sx_pred_var withheld nothing (None: every missing band is a problem). A stored `cond_max` must equal T, and a fit
    whose script stored it (`cond_max = ` in its plot-data block) must still carry it."""
    import re

    from .covstruct import WALD_COND_MAX

    global _PRED_VAR_RE
    if _PRED_VAR_RE is None:
        _PRED_VAR_RE = re.compile(r"sx_pred_var <- function\(X, V\) \{[^}]*?ifelse\(a <= ([0-9.eE+-]+) \* q, q, "
                                  r"NA_real_\)")
    script = getattr(result, "script", "") or ""
    found = {float(m.group(1)) for m in _PRED_VAR_RE.finditer(script)}
    stored = pd_.get("cond_max")
    if len(found) > 1:
        return None, "the fit's script defines more than one band-withholding threshold"
    t = next(iter(found), None)
    if t is not None and t not in (1e8, WALD_COND_MAX):
        return None, f"the fit's script withholds bands at {t:g}, a threshold no version of this program used"
    if stored is not None:
        if not isinstance(stored, (int, float)) or isinstance(stored, bool) or t is None or float(stored) != t:
            return t, (f"the stored band-withholding threshold {stored!r} is not the threshold the fit's own code "
                       f"used ({'none' if t is None else format(t, 'g')})")
    elif re.search(r"\bcond_max = [0-9.eE+-]+,", script):
        return t, "the band-withholding threshold this fit stored has been removed from its plot data"
    return t, ""


def _within(v: float, ends: list[float]) -> bool:
    """v equals one of the ends (rel 1e-8) or lies between them."""
    return any(_close(v, e, 1e-8, 1e-12) for e in ends) or min(ends) <= v <= max(ends)


def _check_x(pd_, X, xn, tr, bad) -> bool:
    """Every x is checked or nothing is claimed (AUD17-01). Continuous time: the design's sx_time column (or the first
    column of a raw polynomial in sx_time) equals x. Categorical time: each row's level is read from its design dummies
    (none = the reference, the first level) and x must equal that level's stored time value - reference and text
    levels included. Not checkable -> False (declared by the caller)."""
    import re

    raw = tr.get("X_names_raw") if isinstance(tr.get("X_names_raw"), list) else None
    if raw is None or len(raw) != len(xn):
        return False
    if not pd_.get("time_categorical"):
        j = raw.index("sx_time") if "sx_time" in raw else next(
            (k for k, n in enumerate(raw) if re.fullmatch(r"poly\(sx_time, \d+, raw = TRUE\)1", n)), None)
        shift = 0.0
        if j is None:          # AUD19-04: centred time, column = time - c (I(sx_time - c) or its raw polynomial)
            hit = next(((k, m) for k, n in enumerate(raw) for m in [re.fullmatch(
                r"(?:poly\()?I\(sx_time - ([-0-9.e+]+)\)(?:, \d+, raw = TRUE\)1)?", n)] if m), None)
            if hit is None:
                return False
            j, shift = hit[0], float(hit[1].group(1))
        if len(X) != len(tr["x"]) or any(not _close(row[j] + shift, x) for row, x in zip(X, tr["x"])):
            bad.append("plotted trajectory x positions differ from the time values the prediction used")
        return True
    levels, values = pd_.get("time_levels"), pd_.get("time_level_values")
    if not (isinstance(levels, list) and isinstance(values, list) and len(levels) == len(values) and levels):
        return False                                   # results fitted before the levels were stored
    col = _factor_columns(raw, xn, None, levels)
    mains = {raw[j] for j in (col or {}).values()}
    if col is None or any(n.startswith("sx_time") and n not in mains and not _interacts(n, mains) for n in raw):
        bad.append("the trajectory design's time columns are not the stored time levels")
        return True
    val = dict(zip(levels, values))
    for row, x in zip(X, tr["x"]):
        on = [lv for lv, j in col.items() if _close(row[j], 1.0)]
        off = all(_close(row[j], 0.0) for lv, j in col.items() if lv not in on)
        lab = on[0] if len(on) == 1 and off else (levels[0] if not on and off else None)
        if lab is None or not _close(val.get(lab), x):
            bad.append(f"plotted trajectory x {x} is not the time value of its design row's level {lab}")
            break
    return True


def _check_series(pd_, X, xn, tr, bad) -> bool:
    """Every series label against its design row: its own dummy is 1, all others 0; the reference label (all
    dummies 0) must be the factor's first stored level (AUD17-02)."""
    sv = pd_.get("series_variable")
    levels = pd_.get("series_levels")
    raw = tr.get("X_names_raw")
    if not sv or not isinstance(tr.get("series"), list) or not isinstance(levels, list) or not levels or not (
            isinstance(raw, list) and len(raw) == len(xn)):
        return False
    col = _factor_columns(raw, xn, sv, levels)
    if col is None:
        bad.append(f"the trajectory design's columns for {sv} are not its stored levels")
        return True
    for row, lab in zip(X, tr["series"]):      # its own dummy 1, every other 0 (the reference: all 0)
        if lab not in levels or any(not _close(row[j], 1.0 if lv == lab else 0.0) for lv, j in col.items()):
            bad.append(f"plotted series label {lab} does not match the prediction's design row")
            break
    return True


def _factor_columns(raw: list, xn: list, name: str | None, levels: list) -> dict[str, int] | None:
    """{level: design column} of a factor's main-effect dummies (levels[1:]), found by EXACT name - never by dropping
    names that contain ':' (a level may contain ':', AUD19-03). Time (name None): R's 'sx_time<level>'. A predictor:
    R's '<alias><level>' (alias v + 3-4 digits) whose display name is '<name>=<level>' ('<name><level>' when the level
    starts with a separator). None when a level has no such column."""
    import re

    col = {}
    for lv in levels[1:]:
        js = [j for j, n in enumerate(raw) if (n == "sx_time" + lv if name is None else (
            n.endswith(lv) and re.fullmatch(r"v\d{3,4}", n[:len(n) - len(lv)]) is not None
            and xn[j] in (f"{name}={lv}", f"{name}{lv}")))]
        if len(js) != 1:
            return None
        col[lv] = js[0]
    return col


def _interacts(n: str, mains: set) -> bool:
    """R names an interaction column by joining its factors' columns with ':' (sx_time09:00:v003trt)."""
    return any(n.startswith(m + ":") or n.endswith(":" + m) or f":{m}:" in n for m in mains)


def _check_held(pd_, X, xn, bad) -> bool:
    """The 'held at' values shown in the panel are the prediction's values (AUD17-02): a number is the design value
    rounded to the 4 significant digits shown; levels must exist and match the dummies (reference = first level).
    False = not checked (declared by the caller)."""
    names, vals = pd_.get("held_names") or [], pd_.get("held") or []
    levels = pd_.get("held_levels")
    raw = (pd_.get("traj") or {}).get("X_names_raw")
    if not names or len(names) != len(vals) or not isinstance(levels, list) or len(levels) != len(names):
        return False
    for n, v, lv in zip(names, vals, levels):
        if lv:                                          # a factor held at a level
            if v not in lv:
                bad.append(f"the held-at value {n} = {v} is not a level of {n}")
                continue
            col = _factor_columns(raw, xn, n, lv) if isinstance(raw, list) and len(raw) == len(xn) else None
            if col is None:
                return False
            if any(not _close(row[j], 1.0 if l2 == v else 0.0) for row in X for l2, j in col.items()):
                bad.append(f"the held-at value {n} = {v} is not the level the prediction used")
        else:
            if n not in xn:
                return False
            try:
                shown = float(v)
            except ValueError:
                return False
            j = xn.index(n)
            if any(not _rounds_to(row[j], shown) for row in X):
                bad.append(f"the held-at value {n} = {v} is not the value the prediction used")
    return True


def _rounds_to(v: float, shown: float) -> bool:
    """`shown` (R's format(signif(v, 4))) is v to 4 significant digits (AUD19-01: not equality with Python's own
    rounding - R's signif rounds some ties the other way, 3.0785 -> 3.078, Python 3.079): |v - shown| is at most half
    a unit of the 4th significant digit of BOTH v and the text (+1e-9 relative for the binary representation of a
    5th-digit tie). AUD20-02: v's unit alone accepted a finer text from the decade below (100.04 vs "99.99"); the
    text's unit alone would accept a power of ten for a value just below it (9.996 vs "10"). The correct rounding
    always passes: its unit is v's or, rounded up to a power of ten, ten times v's. signif() gives 0 only for 0."""
    if v == 0 or shown == 0 or not math.isfinite(shown) or not math.isfinite(v):
        return shown == v
    e = min(math.floor(math.log10(abs(v))), math.floor(math.log10(abs(shown))))
    return abs(v - shown) <= 0.5 * 10.0 ** (e - 3) * (1 + 1e-9)


def _r_txt_sha(values: list) -> str:
    """SHA-256 of R's sx_put_txt (int32 count, then '<bytes>:<text>' for every string)."""
    import hashlib
    import struct

    enc = [str(v).encode("utf-8") for v in values]
    return hashlib.sha256(struct.pack("<i", len(enc)) + b"".join(str(len(e)).encode() + b":" + e for e in enc)).hexdigest()


def _check_raw_rows(result, pd_, bad, done) -> None:
    """The grey observed trajectories: their rows against the fit's row fingerprint and their participants against
    its grouping fingerprint; their time values have no stored fingerprint and are declared (AUD14-02c)."""
    ident = result.values.get("identity") or {}
    rn, ids = pd_.get("rownames"), pd_.get("id")
    if not (isinstance(rn, list) and isinstance(ids, list) and len(rn) == len(ids)):
        return
    try:
        order = sorted(range(len(rn)), key=lambda i: float(rn[i]))
    except ValueError:
        return
    checked = []
    if ident.get("rows"):
        if _r_txt_sha([rn[i] for i in order]) != ident["rows"]:
            bad.append("the plotted rows are not the fit's analysed rows (row fingerprint differs)")
        checked.append("rows")
    spec = (result.inputs.get("spec") or {}) if isinstance(result.inputs, dict) else {}
    clusters = pd_.get("cluster")
    # R hashes the cluster block only when the cluster has its own variance (mixed.py: s.cluster and s.cluster_random);
    # cluster_random=False keeps composite (cluster, ID) participants under one grouping (AUD19-02)
    by_cluster = bool(spec.get("cluster")) and spec.get("cluster_random", True) is not False
    if ident.get("groups") and (not by_cluster or (isinstance(clusters, list) and len(clusters) == len(rn))):
        blocks = b""                                  # R writes one sx_put_num block per grouping (id, then cluster)
        for col in [ids] + ([clusters] if by_cluster else []):
            first: dict[str, int] = {}
            blocks += _r_num_bytes([first.setdefault(str(col[i]), len(first) + 1) for i in order])
        import hashlib

        if hashlib.sha256(blocks).hexdigest() != ident["groups"]:
            bad.append("the participants of the grey observed trajectories differ from the fit's grouping")
        checked.append("participants")
    else:
        done.append("NOT checked: the participants of the grey observed trajectories")
    if checked:
        done.append("the grey observed trajectories' " + " and ".join(checked) + " against the fit's fingerprints")
    done.append("NOT checked: the time values of the grey observed trajectories (no stored fingerprint)")


_LINKINV = {"identity": lambda e: e, "log": math.exp, "logit": lambda e: 1 / (1 + math.exp(-e))}
_VAR = {"poisson": lambda m: m, "quasipoisson": lambda m: m, "binomial": lambda m: m * (1 - m), "Gamma": lambda m: m * m}


def _verify_model(result, pd_, bad: list[str], done: list[str]) -> None:
    t = next((t for t in result.tables if t.name.startswith("Coefficients") and "term" in t.columns), None)
    names = list(pd_.get("coef_names") or [])
    coef = list(pd_.get("coef") or [])
    if t is not None:
        col = next((x for x in ("estimate", "B") if x in t.columns), None)
        tab = {r[t.columns.index("term")]: r[t.columns.index(col)] for r in t.rows} if col else {}
        if set(tab) != set(names) or len(names) != len(coef):
            bad.append(f"plotted coefficient keys {sorted(names)} differ from the coefficient table {sorted(tab)}")
        for name, v in zip(names, coef):
            if name in tab and not _close(v, tab[name]):
                bad.append(f"plotted model coefficient {name} {v} differs from the table's {tab[name]}")
        done.append("coefficients (values and the exact key set)")
    _verify_model_cov(result, pd_, t, names, coef, bad, done)
    g = pd_.get("grid")
    inv = _LINKINV.get(pd_.get("link"))
    if isinstance(g, dict) and inv is not None and len(names) == 2 and names[0] == "(Intercept)" and len(coef) == 2:
        try:
            ok = all(_close(inv(coef[0] + coef[1] * x), f, 1e-9) for x, f in zip(g["x"], g["fit"]))
        except OverflowError:
            ok = False
        if not ok or len(g["x"]) != len(g["fit"]):
            bad.append("the plotted fitted line is not the model's prediction from its coefficients")
        done.append("the fitted line recomputed from the coefficients")
    obs, fit, res = pd_.get("observed"), pd_.get("fitted"), pd_.get("residual")
    if all(isinstance(v, list) for v in (obs, fit, res)):
        fam = pd_.get("family")
        if fam == "gaussian":
            r_of = lambda o, f: o - f  # noqa: E731
        elif fam in _VAR:
            r_of = lambda o, f, v=_VAR[fam]: (o - f) / math.sqrt(v(f)) if v(f) > 0 else float("nan")  # noqa: E731
        else:
            r_of = None              # NB2 Pearson residuals need theta: not re-derived here (stated, not claimed)
        if r_of is not None:
            if len(obs) != len(fit) or len(fit) != len(res) or any(
                    not _close(r_of(o, f), e, 1e-7, 1e-9) for o, f, e in zip(obs, fit, res)):
                bad.append("plotted fitted values / residuals are inconsistent with the observed values")
            done.append("fitted values against observed values and residuals")


def _cov_required(result) -> bool:
    """Provenance (EXT-A3-01 / -03): a fit whose own script stored the covariance must still carry it."""
    return "vcov = unname(as.matrix(sx_pd_V))" in (getattr(result, "script", "") or "")


def _design_required(result) -> bool:
    """Provenance (Alpha.6): a fit whose own script stored its design structure and rows must still carry them."""
    return "design = sx_pd_design, rownames = sx_pd_rn" in (getattr(result, "script", "") or "")


# ---- numerical tolerances of the plot verifier (EXT-A3-03) ---------------------------------------------------------------
# u = 2^-53 is the unit roundoff of IEEE doubles. Every tolerance below is a ROUNDOFF bound, never a statistical one:
#  * a sum of k products computed in any order differs from the exact value by at most gamma_k * sum|terms| with
#    gamma_k = k u / (1 - k u) (Higham, Accuracy and Stability of Numerical Algorithms, 2nd ed., eq. 3.5); R (BLAS) and
#    Python each make that error, so two computations of x'b differ by at most 2 gamma_p sum|x_j b_j| and two
#    computations of x'Vx by 2 gamma_{p^2} sum|x_j V_jk x_k| (the existing 4 (p^2 + 2) u bound is this with margin);
#  * a covariance matrix is judged on the CORRELATION scale C_jk = V_jk / sqrt(V_jj V_kk), which does not depend on
#    the units of the predictors. A backward-stable computation (QR / Cholesky inverse, sandwich products B M B)
#    perturbs the entries of C by about u kappa, kappa = lambda_max / lambda_min of C (measured: HC sandwich
#    covariances of a predictor at 2000 +- 0.05 / 0.5 / 5 had asymmetries 0.33 / 0.44 / 0.14 u kappa). Accepted:
#    asymmetry |C_jk - C_kj| <= 64 p u kappa (kappa of the symmetric part, at most 1 / u), and a smallest eigenvalue
#    of the symmetric part >= -COV_TAU lambda_max with COV_TAU = sqrt(u) = 2^-26: roundoff can push an exactly
#    semi-definite matrix below zero only by about u kappa lambda_max, which reaches sqrt(u) only beyond
#    kappa = 1 / sqrt(u) (6.7e7), where no Wald computation in double precision is reliable; a material defect (a
#    correlation beyond +-1, an edited entry) gives an eigenvalue of order -0.1 .. -1;
#  * a derived variance x'Vx may then be below zero by at most  2 gamma_{p^2} sum|x_j V_jk x_k| + p COV_TAU
#    sum_j x_j^2 V_jj (Weyl: lambda_min(C) >= -COV_TAU lambda_max, lambda_max <= p); anything more negative is an
#    invalid (materially negative) variance and is refused, never clamped. Only values inside that bound are treated
#    as zero (the R band uses pmax(., 0) for the same roundoff).
_U = 2.0 ** -53
COV_TAU = 2.0 ** -26


def _gamma(k: int) -> float:
    return k * _U / (1 - k * _U)


def covariance_problems(V: Any, p: int) -> tuple[list[list[float]] | None, list[str]]:
    """(V as a p x p list, problems): finite, square, positive diagonal, symmetric and positive semi-definite on the
    correlation scale up to COV_TAU (see above). EXT-A3-03."""
    if p == 1 and isinstance(V, list) and V and not isinstance(V[0], list):
        V = [V]
    if isinstance(V, (int, float)) and not isinstance(V, bool) and p == 1:
        V = [[V]]
    if not (isinstance(V, list) and len(V) == p and all(isinstance(r, list) and len(r) == p for r in V)):
        return None, ["the stored covariance does not have one row and column per coefficient"]
    if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) for r in V for x in r):
        return None, ["the stored covariance has a missing or non-finite entry"]
    V = [[float(x) for x in r] for r in V]
    if any(V[i][i] <= 0 for i in range(p)):
        return None, ["the stored covariance has a variance that is not positive"]
    s = [math.sqrt(V[i][i]) for i in range(p)]
    C = [[V[i][j] / (s[i] * s[j]) for j in range(p)] for i in range(p)]
    bad = []
    if p > 1:
        import numpy as np

        lam = np.linalg.eigvalsh((np.array(C) + np.array(C).T) / 2)
        lmin, lmax = float(lam[0]), float(lam[-1])
        kappa = lmax / max(lmin, _U * lmax)
        tau = 64 * p * _U * kappa
        if any(abs(C[i][j] - C[j][i]) > tau for i in range(p) for j in range(i)):
            bad.append("the stored covariance is not symmetric (beyond the roundoff of its conditioning, on the "
                       "correlation scale)")
        if lmin < -COV_TAU * lmax:
            bad.append(f"the stored covariance is not positive semi-definite (smallest eigenvalue {lmin:.3g} on the "
                       "correlation scale)")
    return V, bad


def derived_variance(x: list[float], V: list[list[float]]) -> tuple[float, float, str]:
    """(x'Vx, its roundoff half-width, problem): x'Vx below -(roundoff + p COV_TAU sum x_j^2 V_jj) is an invalid
    derived variance (refused); a nonfinite one too."""
    p = len(x)
    terms = [x[j] * V[j][k] * x[k] for j in range(p) for k in range(p)]
    var, a = math.fsum(terms), math.fsum(abs(t) for t in terms)
    tol = 2 * _gamma(p * p) * a + p * COV_TAU * math.fsum(x[j] * x[j] * V[j][j] for j in range(p))
    if not math.isfinite(var) or not math.isfinite(tol):
        return var, tol, "a derived variance is not finite"
    if var < -tol:
        return var, tol, f"a derived variance x'Vx = {var:.3g} is negative beyond roundoff ({tol:.1g})"
    return var, tol, ""


def _band_ends(inv, eta: float, deta: float, q: float, var: float, tol: float) -> tuple[list, list, list]:
    """Candidate fit / lo / hi values at the ends of the roundoff ranges of eta and of the variance (monotone link)."""
    ses = [math.sqrt(max(var + d, 0.0)) for d in (-tol, tol)]
    etas = [eta - deta, eta + deta]
    fits = [inv(e) for e in etas]
    los = [inv(e - q * se) for e in etas for se in ses]
    his = [inv(e + q * se) for e in etas for se in ses]
    return fits, los, his


def _in_range(v: Any, ends: list[float]) -> bool:
    """v (stored) lies within [min, max] of the candidate values, widened by 4 u relative for the inverse link's own
    rounding in R and Python."""
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        return False
    lo, hi = min(ends), max(ends)
    w = 4 * _U * max(abs(lo), abs(hi))
    return lo - w <= v <= hi + w


def _real(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


# link function g and |v g'(v)| (the factor by which a relative rounding of v moves g(v)), for monotone links
_LINKFUN = {"identity": (lambda m: m, lambda m: abs(m)), "log": (math.log, lambda m: 1.0),
            "logit": (lambda m: math.log(m / (1 - m)), lambda m: 1 / (1 - m))}
_LINK_DOMAIN = {"identity": lambda m: True, "log": lambda m: m > 0, "logit": lambda m: 0 < m < 1}


def legacy_band_problems(pd_: dict[str, Any], g: dict[str, Any]) -> list[str]:
    """EXT-A3-03 (alpha.7): the bounds of a fitted-line band that CANNOT be recomputed (no stored covariance) must
    still be possible for a Wald band of a monotone link: every row finite, both bounds present or both absent,
    lower <= fitted <= upper, inside the link's range, symmetric about the fitted value on the link scale, and -- when
    the fit stored them -- equal to linkinv(eta -+ q se) with eta = link(fitted), se >= 0 and q not below the normal
    quantile of the level. Tolerances are roundoff bounds (16 u per operand), never statistical ones."""
    u = _U
    cols = {k: g.get(k) for k in _GRID_COLS}
    n = len(cols["x"]) if isinstance(cols["x"], list) else -1
    if n < 1 or any(not isinstance(v, list) or len(v) != n for v in cols.values()):
        return ["the stored band (x, fit, lo, hi) does not have one value per grid point"]
    link = pd_.get("link")
    fun = _LINKFUN.get(link)
    dom = _LINK_DOMAIN.get(link)
    eta, se = g.get("eta"), g.get("se_link")
    q = g.get("quantile")
    for key, v in (("eta", eta), ("se_link", se)):
        if v is not None and (not isinstance(v, list) or len(v) != n):
            return [f"the stored {key} of the band does not have one value per grid point"]
    if (eta is None) != (se is None) or (se is not None and q is None):
        return ["the band's stored linear predictor, standard error and quantile are incomplete"]
    if q is not None:
        from statistics import NormalDist

        z = NormalDist().inv_cdf((1 + (pd_.get("conf") or 0.95)) / 2)
        if not _real(q) or q < z * (1 - 1e-12):
            return [f"the band's stored quantile {q!r} is not a valid quantile for its level (at least {z:.6g})"]
    for i in range(n):
        x, f, lo, hi = (cols[k][i] for k in _GRID_COLS)
        if not _real(x) or not _real(f):
            return [f"the fitted line at grid row {i} is missing or not finite"]
        if (lo is None) != (hi is None):
            return [f"the band at grid row {i} has only one bound (unpaired interval)"]
        if lo is None:
            continue
        if not _real(lo) or not _real(hi):
            return [f"the band at grid row {i} has a non-finite or non-numeric bound"]
        w = 4 * u * max(abs(lo), abs(f), abs(hi))
        if not (lo - w <= f <= hi + w):
            return [f"the band at grid row {i} is not ordered (lower {lo!r} <= fitted {f!r} <= upper {hi!r} fails): "
                    "impossible for a Wald interval"]
        if fun is None:
            continue
        if not (dom(lo) and dom(f) and dom(hi)):
            return [f"the band at grid row {i} lies outside the range of the {link} link"]
        gfun, slope = fun
        el, ef, eh = gfun(lo), gfun(f), gfun(hi)
        tol = 16 * u * (abs(el) + abs(ef) + abs(eh) + slope(lo) + slope(f) + slope(hi))
        if abs((ef - el) - (eh - ef)) > tol:
            return [f"the band at grid row {i} is not symmetric about the fitted value on the {link} scale, as the "
                    "model's Wald band is"]
        if se is not None:
            e_i, s_i = eta[i], se[i]
            if not _real(e_i) or not _real(s_i) or s_i < 0:
                return [f"the stored linear predictor / standard error at grid row {i} is missing, negative or not "
                        "finite"]
            if abs(ef - e_i) > tol + 16 * u * abs(e_i):
                return [f"the fitted line at grid row {i} is not the inverse link of its stored linear predictor"]
            half = (eh - el) / 2
            if abs(half - q * s_i) > tol + 16 * u * abs(q * s_i):
                return [f"the band at grid row {i} is not the stored linear predictor -+ quantile x standard error"]
    return []


def _verify_model_cov(result, pd_, t, names, coef, bad: list[str], done: list[str]) -> None:
    """EXT-A3-03: the stored covariance (finite, symmetric, PSD up to roundoff; its diagonal = the table's squared SEs;
    the full matrix = the 'Coefficient covariance' table when the result has one), the band of the fitted line
    (eta = X b, se = sqrt(x V x'), lo / hi = linkinv(eta -+ q se), q from the stored df; EVERY grid row must have both
    bounds), the design rows of the grid, and the exposure (`_verify_model_rows`)."""
    V = pd_.get("vcov")
    g = pd_.get("grid") if isinstance(pd_.get("grid"), dict) else None
    inv = _LINKINV.get(pd_.get("link"))
    p = len(coef)
    if V is None:
        if _cov_required(result):
            bad.append("the covariance this fit stored with its plot data is missing")
        elif g is not None:                          # EXT-A3-03 (alpha.7): historical band, no covariance
            lb = legacy_band_problems(pd_, g)
            bad += lb
            if not lb:
                done.append("the stored band's bounds: finite, paired, ordered and symmetric about the fitted line on "
                            "the link scale, consistent with its stored linear predictor, standard error and quantile "
                            "(possibility only)")
            done.append("NOT verified: the band's width (no covariance stored with this fit: fitted before it was "
                        "stored); the band is WITHHELD, not drawn")
        else:
            done.append("NOT checked: the band's covariance (fitted before the covariance was stored)")
    else:
        V, cbad = covariance_problems(V, p)
        bad += cbad
        if V is None:
            return
        done.append("the covariance: finite, symmetric and positive semi-definite up to roundoff")
        if t is not None and "se" in t.columns:
            se = {r[t.columns.index("term")]: r[t.columns.index("se")] for r in t.rows}
            for i, n in enumerate(names):
                if n in se and se[n] is not None and not _close(math.sqrt(V[i][i]), se[n], 1e-8, 1e-300):
                    bad.append(f"the stored covariance of {n} does not give the table's standard error")
                    break
            done.append("the covariance diagonal against the coefficient table's standard errors")
        ct = _table(result, "Coefficient covariance")
        if ct is not None and {"row", "col", "covariance"} <= set(ct.columns):
            c = ct.columns
            ix = {n: i for i, n in enumerate(names)}
            seen = set()
            for r in ct.rows:
                i, j = ix.get(r[c.index("row")]), ix.get(r[c.index("col")])
                if i is None or j is None or not _close(V[i][j], r[c.index("covariance")], 1e-12, 1e-300):
                    bad.append("the stored covariance differs from the result's 'Coefficient covariance' table")
                    break
                seen.add((i, j))
            else:
                if len(seen) != p * p:
                    bad.append("the stored covariance and the 'Coefficient covariance' table do not have the same "
                               "entries")
            done.append("every covariance entry against the 'Coefficient covariance' table")
        if g is not None:
            _verify_grid_band(result, pd_, g, coef, V, inv, bad, done)
    _verify_model_rows(result, pd_, coef, bad, done)


_GRID_COLS = ("x", "fit", "lo", "hi")


def _verify_grid_band(result, pd_, g, coef, V, inv, bad, done) -> None:
    p = len(coef)
    X = g.get("X")
    if not isinstance(X, list):
        if _cov_required(result):
            bad.append("the design rows of the fitted line are missing")
        return
    if inv is None:
        done.append(f"NOT checked: the band of the {pd_.get('link')} link")
        return
    q = g.get("quantile")
    df = pd_.get("quantile_df")
    conf = pd_.get("conf") or 0.95
    try:
        import scipy.stats as st

        q_want = st.t.ppf((1 + conf) / 2, df) if df is not None else st.norm.ppf((1 + conf) / 2)
    except Exception:          # noqa: BLE001
        q_want = None
    if q_want is None or not isinstance(q, (int, float)) or not _close(q, q_want, 1e-9):
        bad.append(f"the band's quantile {q} is not the {conf:g} quantile of its reference distribution")
        return
    n = len(X)
    cols = {k: g.get(k) for k in _GRID_COLS}
    if any(not isinstance(v, list) or len(v) != n for v in cols.values()) or \
            any(not isinstance(r, list) or len(r) != p for r in X):
        bad.append("the fitted line's grid (x, fit, lo, hi) and its design rows do not have one row per grid point")
        return
    for key in ("eta", "se_link"):
        if g.get(key) is not None and (not isinstance(g[key], list) or len(g[key]) != n):
            bad.append(f"the stored {key} of the grid does not have one value per grid point")
            return
    for i, row in enumerate(X):
        if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) for v in row):
            bad.append(f"the fitted line's design row {i} is not finite")
            return
        for key in _GRID_COLS:
            if cols[key][i] is None:                     # a model grid has no legitimate withholding
                bad.append(f"the fitted line's {'interval' if key in ('lo', 'hi') else key} at grid row {i} is missing")
                return
        eta = math.fsum(b * v for b, v in zip(coef, row))
        deta = 2 * _gamma(p) * math.fsum(abs(b * v) for b, v in zip(coef, row))
        var, tol, why = derived_variance(row, V)
        if why:
            bad.append(f"the fitted line's band at grid row {i}: {why}")
            return
        try:
            fits, los, his = _band_ends(inv, eta, deta, q, var, tol)
        except (OverflowError, ValueError):
            bad.append(f"the fitted line's band at grid row {i} cannot be recomputed")
            return
        if not _in_range(cols["fit"][i], fits) or not _in_range(cols["lo"][i], los) or \
                not _in_range(cols["hi"][i], his):
            bad.append(f"the fitted line or its band at grid row {i} is not the model's Wald band from the stored "
                       "coefficients and covariance")
            return
        if isinstance(g.get("eta"), list) and not _in_range(g["eta"][i], [eta - deta, eta + deta]):
            bad.append(f"the stored linear predictor at grid row {i} is not x'b")
            return
        if isinstance(g.get("se_link"), list):
            se_ends = [math.sqrt(max(var - tol, 0.0)), math.sqrt(max(var + tol, 0.0))]
            if not _in_range(g["se_link"][i], se_ends):
                bad.append(f"the stored standard error at grid row {i} is not sqrt(x'Vx)")
                return
    done.append("the fitted line, its band, linear predictor and standard errors at every grid row recomputed from the "
                "coefficients and the stored covariance (roundoff bounds only)")
    _check_grid_x(pd_, g, X, bad, done)


def _check_grid_x(pd_, g, X, bad, done) -> None:
    """The grid's x positions are the predictor values in its design rows (exact design rebuilt from the stored
    structure; a historical result without it: the plain (1, x) design only)."""
    from ..viz.design import DesignError, DesignSpec

    pred = g.get("predictor")
    try:
        spec = DesignSpec.from_plot_data(pd_)
    except DesignError:
        spec = None
    xs = g["x"]
    if spec is not None and pred in spec.variables and spec.types.get(pred) == "numeric" and len(spec.variables) == 1:
        for i, (row, x) in enumerate(zip(X, xs)):
            want = spec.row({pred: x})
            if any(not _close(a, b, 1e-12, 1e-300) for a, b in zip(row, want)):
                bad.append(f"the fitted line's design row {i} is not the design at x = {x}")
                return
        done.append("the grid's x positions against its design rows")
    elif g.get("X_names") == ["(Intercept)", pred]:
        if any(row != [1.0, x] for row, x in zip(X, xs)):
            bad.append("the fitted line's design rows are not (1, x) at its grid")
            return
        done.append("the grid's x positions against its design rows")
    else:
        done.append("NOT checked: the grid's x positions against its design rows (historical result)")


# ---- per-row values: rows, response, predictors and exposure against the fit's fingerprints ------------------------------

def _put_txt(values: list) -> bytes:
    import struct

    enc = [str(v).encode("utf-8") for v in values]
    return struct.pack("<i", len(enc)) + b"".join(str(len(e)).encode() + b":" + e for e in enc)


def _canonical_order(rn: list) -> list[int] | None:
    """R's canonical row order of the identity fingerprints: by numeric row name (None if a name is not numeric: the
    locale order R would use is not re-derived)."""
    try:
        return sorted(range(len(rn)), key=lambda i: float(rn[i]))
    except (TypeError, ValueError):
        return None


def design_fingerprint(design_columns: list, row_vars: dict[str, list], levels: dict[str, list], rn: list) -> str | None:
    """The fit identity's `design` SHA-256 (codegen.IDENTITY_R_HELPERS sx_identity) recomputed from the stored per-row
    values: canonical design-column names, variable names, and the SHA-256 of every variable's values in canonical row
    order (a factor as its level labels + integer codes). None if it cannot be recomputed."""
    import hashlib

    o = _canonical_order(rn)
    if o is None:
        return None
    vh = {}
    for v, vals in row_vars.items():
        if not isinstance(vals, list) or len(vals) != len(rn):
            return None
        if v in levels and levels[v]:
            lv = [str(x) for x in levels[v]]
            try:
                codes = [lv.index(str(vals[i])) + 1 for i in o]
            except ValueError:
                return None
            b = _put_txt(lv) + _r_num_bytes(codes)
        else:
            if any(x is not None and not isinstance(x, (int, float)) for x in vals):
                return None
            b = _r_num_bytes([vals[i] for i in o])
        vh[v] = hashlib.sha256(b).hexdigest()
    vn = sorted(vh)
    return hashlib.sha256(_put_txt([str(c) for c in design_columns]) + _put_txt(vn) + _put_txt([vh[v] for v in vn])
                          ).hexdigest()


def _verify_model_rows(result, pd_, coef, bad: list[str], done: list[str]) -> None:
    """EXT-A3-03: the ACTUAL exposure values and the per-row predictor / response values (Alpha.6 fits: exactly, via
    the fit identity's row, response and design fingerprints), the stored exposure = exp(log exposure) of those
    values, and every fitted value = linkinv(x_i'b + log exposure_i) (roundoff bounds). A tenfold exposure changes
    the design fingerprint and every fitted value. Historical fits: the fitted values of a one-predictor fit from its
    stored predictor values; an offset model whose exposure cannot be verified this way is refused."""
    expo = pd_.get("exposure")
    has_off = bool(pd_.get("has_offset"))
    n = pd_.get("n") or 0
    if not has_off and expo is not None:
        bad.append("exposure values are stored for a model without an offset")
        return
    if has_off and expo != "omitted":
        if not isinstance(expo, list) or len(expo) != n or any(
                not isinstance(e, (int, float)) or isinstance(e, bool) or not math.isfinite(e) or not e > 0
                for e in expo):
            bad.append("the exposure of this offset model is missing or not positive and finite for every row")
            return
    ident = result.values.get("identity") if isinstance(result.values.get("identity"), dict) else {}
    rn, rows = pd_.get("rownames"), pd_.get("row_vars")
    d0 = pd_.get("design") if isinstance(pd_.get("design"), dict) else {}
    if rows is None and isinstance(rn, list) and d0.get("status") == "ok" and not d0.get("variables") \
            and not d0.get("offset_variables"):
        rows = {}                                     # an intercept-only model has no per-row predictor values
    if rn == "omitted" or rows == "omitted":
        done.append(f"NOT checked: the per-row values (n > {MAX_POINTS:,}: not stored, and not drawn)")
        return
    if not isinstance(rn, list) or not isinstance(rows, dict):
        if _design_required(result):
            bad.append("the per-row values this fit stored with its plot data are missing")
            return
        _verify_rows_historical(result, pd_, coef, expo, has_off, bad, done)
        return
    if len(rn) != n:
        bad.append("the stored row names do not have one entry per analysed row")
        return
    # rows and response against the fit identity
    o = _canonical_order(rn)
    if o is None:
        bad.append("the stored row names are not the source row numbers: the rows cannot be verified")
        return
    if _r_txt_sha([rn[i] for i in o]) != ident.get("rows"):
        bad.append("the stored rows are not the fit's analysed rows (row fingerprint differs)")
        return
    obs = pd_.get("observed")
    if isinstance(obs, list) and len(obs) == n and ident.get("response"):
        import hashlib

        ylev = pd_.get("response_levels")
        try:
            if isinstance(ylev, list) and ylev:
                b = _put_txt(ylev) + _r_num_bytes([int(obs[i]) + 1 for i in o])
            else:
                b = _r_num_bytes([obs[i] for i in o])
        except (TypeError, ValueError):
            b = b""
        if hashlib.sha256(b).hexdigest() != ident["response"]:
            bad.append("the plotted observed values are not the fit's outcome (response fingerprint differs)")
            return
        done.append("the observed values against the fit's response fingerprint")
    d = pd_.get("design") if isinstance(pd_.get("design"), dict) else {}
    lv = {}
    if d.get("status") == "ok":
        vs, lvs = d.get("variables"), d.get("levels")
        vs = vs if isinstance(vs, list) else [vs] if vs else []
        lvs = lvs if isinstance(lvs, list) else []
        lv = {v: (x if isinstance(x, list) else [x] if x not in (None, {}) else []) for v, x in zip(vs, lvs)}
    cols = ident.get("design_columns")
    cols = cols if isinstance(cols, list) else [cols]
    sha = design_fingerprint(cols, rows, lv, rn) if d.get("status") == "ok" else None
    if sha is None or sha != ident.get("design"):
        bad.append("the stored per-row predictor and exposure values are not the fit's design (design fingerprint "
                   + ("differs" if sha is not None else "cannot be recomputed") + ")")
        return
    done.append("the analysed rows and every predictor and exposure value against the fit's row and design "
                "fingerprints")
    offs = d.get("offset_terms")
    offs = offs if isinstance(offs, list) else [offs] if offs else []
    ov = d.get("offset_variables")
    ov = ov if isinstance(ov, list) else [ov] if ov else []
    if has_off:
        if len(ov) != 1 or offs != [f"offset(log({ov[0]}))"]:
            bad.append("the offset of this model is not log(exposure) of one variable: its exposure cannot be verified")
            return
        raw = rows.get(ov[0])
        if expo != "omitted":
            for i, (e, r) in enumerate(zip(expo, raw)):
                if not isinstance(r, (int, float)) or not r > 0 or \
                        abs(e - r) > 4 * _U * (abs(math.log(r)) + 2) * r:
                    bad.append(f"the stored exposure of row {rn[i]} is not the exposure the fit used ({r!r})")
                    return
            done.append("the stored exposure equals the fit's exposure on every row")
    _check_fitted_from_design(pd_, coef, rows, ov[0] if has_off else None, bad, done)


def _check_fitted_from_design(pd_, coef, rows, expo_var, bad, done) -> None:
    from ..viz.design import DesignError, DesignSpec

    fam, link = pd_.get("family"), pd_.get("link")
    fit = pd_.get("fitted")
    inv = _LINKINV.get(link)
    if not isinstance(fit, list) or inv is None or (fam == "gaussian" and link == "identity" and expo_var is None):
        # lm: fitted values come from the QR decomposition, not from X b (roundoff then depends on the conditioning)
        done.append("NOT checked: fitted values against x'b (" + ("least-squares fit" if inv else f"{link} link") + ")")
        return
    try:
        spec = DesignSpec.from_plot_data(pd_)
    except DesignError as e:
        done.append(f"NOT checked: fitted values against x'b ({e})")
        return
    p = len(coef)
    for i, f in enumerate(fit):
        try:
            row = spec.row({v: rows[v][i] for v in spec.variables})
        except (DesignError, KeyError, IndexError) as e:
            bad.append(f"the design of row {i} cannot be rebuilt ({e})")
            return
        off = math.log(rows[expo_var][i]) if expo_var else 0.0
        eta = math.fsum(b * x for b, x in zip(coef, row)) + off
        deta = 2 * _gamma(p + 1) * (math.fsum(abs(b * x) for b, x in zip(coef, row)) + abs(off)) + 2 * _U * abs(off)
        try:
            ends = [inv(eta - deta), inv(eta + deta)]
        except OverflowError:
            ends = [math.inf]
        if not _in_range(f, ends):
            bad.append(f"the fitted value of row {i} is not linkinv(x'b" + (" + log exposure" if expo_var else "")
                       + ") of the stored coefficients")
            return
    done.append("every fitted value = linkinv(x'b" + (" + log exposure" if expo_var else "") + ") from the stored "
                "coefficients and per-row values")


def _verify_rows_historical(result, pd_, coef, expo, has_off, bad, done) -> None:
    """A fit before Alpha.6 (no stored rows): a one-predictor GLM's fitted values from its stored predictor values,
    which also verifies the exposure; an offset model that cannot be checked this way is refused."""
    g = pd_.get("grid") if isinstance(pd_.get("grid"), dict) else {}
    rx, fit = g.get("raw_x"), pd_.get("fitted")
    inv = _LINKINV.get(pd_.get("link"))
    simple = (g.get("X_names") == ["(Intercept)", g.get("predictor")] and len(coef) == 2 and isinstance(rx, list)
              and isinstance(fit, list) and len(rx) == len(fit) and inv is not None)
    if has_off and expo == "omitted":
        done.append("NOT checked: the exposure (n too large to store it; the rate panel is not drawn)")
        return
    if simple and (pd_.get("family") != "gaussian" or has_off):
        for i, (x, f) in enumerate(zip(rx, fit)):
            off = math.log(expo[i]) if has_off else 0.0
            if not isinstance(x, (int, float)):
                bad.append(f"the stored predictor value of row {i} is missing")
                return
            eta = coef[0] + coef[1] * x + off
            deta = 2 * _gamma(3) * (abs(coef[0]) + abs(coef[1] * x) + abs(off)) + 2 * _U * abs(off)
            try:
                ends = [inv(eta - deta), inv(eta + deta)]
            except OverflowError:
                ends = [math.inf]
            if not _in_range(f, ends):
                bad.append(f"the fitted value of row {i} is not linkinv(b0 + b1 x" + (" + log exposure" if has_off else "")
                           + ") (exposure or fitted values changed)")
                return
        done.append("every fitted value from the coefficients and stored predictor values"
                    + (", which verifies the exposure values" if has_off else ""))
    elif has_off:
        bad.append("the exposure values of this offset model cannot be verified against the fit (no per-row design "
                   "is stored: fitted before Alpha.6); its plots are not drawn: run the analysis again")
    else:
        done.append("NOT checked: the per-row values against the fit's fingerprints (fitted before Alpha.6)")


def verify(result) -> list[str]:
    """Problems between the stored plot data and the result's own record ([] = consistent)."""
    return verify_report(result)[0]


# ---- visualization code view (B-06) ------------------------------------------------------------------------------------------
def drawing_code(result) -> str:
    """Base-R drawing of `sx_result$plot_data` (the exact script above computes it from its own fit). EXT-A3-04: EVERY
    panel the result displays (`panels(result)`: two groups, one sample, paired, model, ANOVA cells, longitudinal) is
    drawn, each under a `# ---- panel <id>` marker, and every panel that is not displayed is listed with its reason."""
    from ..rbridge.codegen import r_str

    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else None
    if not isinstance(pd_, dict) or pd_.get("status") != "ok":
        return ""
    shown = panels(result)
    L = ["sx_pd <- sx_result$plot_data", "stopifnot(identical(sx_pd$status, \"ok\"))",
         f"# Panels displayed for this result ({len(shown)}); each is drawn below from the plot data of this run:"]
    L += [f"#   {pn['id']}: {pn.get('title', '')}" for pn in shown]
    for why in unavailable(result):
        L.append(f"#   NOT displayed (not drawn here either): {why}")
    if not shown:
        return "\n".join(L) + "\n"
    L.append(f"op <- par(mfrow = grDevices::n2mfrow({len(shown)}))")
    for pn in shown:
        L.append(f"# ---- panel {pn['id']}: {pn.get('title', '')}")
        L += _panel_code(pn, pd_, r_str)
    L.append("par(op)")
    return "\n".join(L) + "\n"


def _panel_code(pn: dict[str, Any], pd_: dict[str, Any], r_str) -> list[str]:
    t = pn["type"]
    main = r_str(pn.get("title", ""))
    if t == "points_ci":
        return ["plot(seq_along(sx_pd$groups), sx_pd$group_mean, xlim = c(0.5, length(sx_pd$groups) + 0.5),",
                "  ylim = range(c(sx_pd$group_lo, sx_pd$group_hi, if (is.numeric(sx_pd$raw_y)) sx_pd$raw_y), na.rm = TRUE),",
                f"  xaxt = \"n\", pch = 19, xlab = \"\", ylab = \"outcome\", main = {main})",
                "axis(1, seq_along(sx_pd$groups), sx_pd$groups)",
                "if (is.numeric(sx_pd$raw_y)) points(jitter(match(sx_pd$raw_group, sx_pd$groups), 0.4), sx_pd$raw_y, col = \"grey60\")",
                "arrows(seq_along(sx_pd$groups), sx_pd$group_lo, seq_along(sx_pd$groups), sx_pd$group_hi, angle = 90, code = 3,",
                "  length = 0.05)",
                "print(data.frame(group = sx_pd$groups, mean = sx_pd$group_mean, lo = sx_pd$group_lo, hi = sx_pd$group_hi))"]
    if t == "estimate_ci":
        ref = "sx_pd$mu" if pd_.get("kind") == "one_sample" else "0"
        return [f"plot(1, sx_pd$estimate, ylim = range(c({ref}, sx_pd$estimate, sx_pd$est_lo, sx_pd$est_hi), finite = TRUE),",
                f"  pch = 19, xaxt = \"n\", xlab = \"\", ylab = \"estimate\", main = {main})",
                f"abline(h = {ref}, lty = 2)",
                "arrows(1, max(sx_pd$est_lo, par(\"usr\")[3]), 1, min(sx_pd$est_hi, par(\"usr\")[4]), angle = 90, code = 3,",
                "  length = 0.05)   # an infinite bound of a one-sided interval is drawn open (to the plot edge)",
                "print(c(estimate = sx_pd$estimate, lo = sx_pd$est_lo, hi = sx_pd$est_hi))"]
    if t == "strip":
        vals, ref = ("sx_pd$raw_diff", "0") if pd_.get("kind") == "paired" else ("sx_pd$raw_y", "sx_pd$mu")
        return [f"stripchart({vals}, method = \"jitter\", vertical = TRUE, main = {main})", f"abline(h = {ref}, lty = 2)"]
    if t == "pairs":
        return ["matplot(rbind(1, 2), rbind(sx_pd$raw_first, sx_pd$raw_second), type = \"l\", lty = 1, col = \"grey50\",",
                f"  xaxt = \"n\", xlab = \"\", ylab = \"value\", main = {main})",
                "axis(1, 1:2, c(\"first\", \"second\"))"]
    if t == "scatter" and pd_.get("kind") == "model" and pn["id"] == "observed_fitted":
        return ["sx_ox <- sx_pd$fitted; sx_oy <- sx_pd$observed",
                "if (!is.null(sx_pd$exposure)) { sx_ox <- sx_ox / sx_pd$exposure; sx_oy <- sx_oy / sx_pd$exposure }",
                f"plot(sx_ox, sx_oy, xlab = \"fitted\", ylab = \"observed\", main = {main}); abline(0, 1, lty = 2)"]
    if t == "scatter" and pn["id"] == "residuals":
        return [f"plot(sx_pd$fitted, sx_pd$residual, xlab = \"fitted\", ylab = \"residual\", main = {main})",
                "abline(h = 0, lty = 2)"]
    if t == "scatter":                                   # longitudinal observed vs fitted
        return ["sx_fx <- if (!is.null(sx_pd$fitted_subject)) sx_pd$fitted_subject else sx_pd$fitted_population",
                f"plot(sx_fx, sx_pd$observed, xlab = \"fitted\", ylab = \"observed\", main = {main}); abline(0, 1, lty = 2)"]
    if t == "line_band" and pn.get("band_withheld"):
        return [f"# interval band NOT drawn: {pn['band_withheld']}", "g <- sx_pd$grid",
                f"plot(g$x, g$fit, type = \"l\", xlab = g$predictor, ylab = \"fitted mean\", main = {main})",
                "print(head(data.frame(x = g$x, fit = g$fit)))"]
    if t == "line_band":
        return ["g <- sx_pd$grid",
                f"plot(g$x, g$fit, type = \"l\", ylim = range(c(g$lo, g$hi)), xlab = g$predictor, ylab = \"fitted mean\",",
                f"  main = {main}); lines(g$x, g$lo, lty = 2); lines(g$x, g$hi, lty = 2)",
                "print(head(data.frame(x = g$x, fit = g$fit, lo = g$lo, hi = g$hi)))"]
    if t == "forest":
        labs = "c(" + ", ".join(r_str(x) for x in pn["labels"]) + ")"
        num = lambda v: "c(" + ", ".join("NA" if x is None else repr(float(x)) for x in v) + ")"  # noqa: E731
        return ["# the coefficient panel is drawn from the result's coefficient table (values as displayed)",
                f"sx_cf <- data.frame(term = {labs}, est = {num(pn['y'])}, lo = {num(pn['lo'])}, hi = {num(pn['hi'])})",
                f"plot(seq_len(nrow(sx_cf)), sx_cf$est, ylim = range(c(sx_cf$lo, sx_cf$hi, {pn.get('null', 0)!r}), na.rm = TRUE),",
                f"  log = {r_str('y' if pn.get('log') else '')}, pch = 19, xaxt = \"n\", xlab = \"\", ylab = \"estimate\", main = {main})",
                "axis(1, seq_len(nrow(sx_cf)), sx_cf$term, las = 2, cex.axis = 0.7)",
                "arrows(seq_len(nrow(sx_cf)), sx_cf$lo, seq_len(nrow(sx_cf)), sx_cf$hi, angle = 90, code = 3, length = 0.04)",
                f"abline(h = {pn.get('null', 0)!r}, lty = 2)"]
    if t == "interaction":
        return ["sx_lv <- sx_pd$levels; if (!is.list(sx_lv)) sx_lv <- list(sx_lv)",
                "sx_x <- factor(sx_lv[[1]], levels = unique(sx_lv[[1]]))",
                "sx_s <- if (length(sx_lv) > 1) do.call(paste, c(sx_lv[-1], sep = \" \\u00d7 \")) else rep(\"all\", length(sx_x))",
                "plot(NA, xlim = c(0.5, nlevels(sx_x) + 0.5), ylim = range(c(sx_pd$lo, sx_pd$hi), na.rm = TRUE), xaxt = \"n\",",
                f"  xlab = {r_str(pn.get('xlab', ''))}, ylab = \"mean\", main = {main})",
                "axis(1, seq_len(nlevels(sx_x)), levels(sx_x))",
                "for (sx_i in seq_along(unique(sx_s))) { sx_j <- sx_s == unique(sx_s)[sx_i]",
                "  sx_o <- order(as.integer(sx_x[sx_j])); sx_xx <- as.integer(sx_x[sx_j])[sx_o]",
                "  points(sx_xx, sx_pd$mean[sx_j][sx_o], pch = 19, col = sx_i)",
                "  if (length(unique(sx_s)) > 1) lines(sx_xx, sx_pd$mean[sx_j][sx_o], col = sx_i)",
                "  arrows(sx_xx, sx_pd$lo[sx_j][sx_o], sx_xx, sx_pd$hi[sx_j][sx_o], angle = 90, code = 3, length = 0.04, col = sx_i) }",
                "print(data.frame(cell = paste(sx_x, sx_s), mean = sx_pd$mean, lo = sx_pd$lo, hi = sx_pd$hi))"]
    if t == "trajectories" and pn.get("band_withheld"):
        return [f"# interval band NOT drawn: {pn['band_withheld']}"] + _panel_code(
            {k: v for k, v in pn.items() if k != "band_withheld"}, pd_, r_str)[:1] + \
            ["sx_tr$lo[] <- NA_real_; sx_tr$hi[] <- NA_real_"] + _panel_code(
            {k: v for k, v in pn.items() if k != "band_withheld"}, pd_, r_str)[1:]
    if t == "trajectories":
        return ["sx_tr <- sx_pd$traj",
                "plot(NA, xlim = range(c(sx_tr$x, if (is.numeric(sx_pd$time)) sx_pd$time)), ylim = range(c(sx_tr$lo, sx_tr$hi,",
                f"  sx_tr$fit, if (is.numeric(sx_pd$observed)) sx_pd$observed), na.rm = TRUE), xlab = \"time\", ylab = \"predicted mean\", main = {main})",
                "if (is.numeric(sx_pd$observed) && !identical(sx_pd$id, \"omitted\")) for (sx_i in unique(sx_pd$id)) {",
                "  sx_j <- sx_pd$id == sx_i; lines(sx_pd$time[sx_j], sx_pd$observed[sx_j], col = \"grey80\") }",
                "for (sx_i in seq_along(unique(sx_tr$series))) { sx_j <- sx_tr$series == unique(sx_tr$series)[sx_i]",
                "  lines(sx_tr$x[sx_j], sx_tr$fit[sx_j], col = sx_i, lwd = 2)",
                "  lines(sx_tr$x[sx_j], sx_tr$lo[sx_j], col = sx_i, lty = 2); lines(sx_tr$x[sx_j], sx_tr$hi[sx_j], col = sx_i, lty = 2) }",
                "print(head(data.frame(series = sx_tr$series, x = sx_tr$x, fit = sx_tr$fit, lo = sx_tr$lo, hi = sx_tr$hi)))"]
    return [f"# panel type {t!r}: UNAVAILABLE in this code view (no base-R drawing defined); see the Plots window"]


# ---- Mixed & Longitudinal results (B-07): trajectories and GEE marginal predictions --------------------------------------
def mixed_payload_r(ds, s) -> str:
    """Appended to a Mixed & Longitudinal fit (analysis.mixed.run): per-row observed / fitted values and the
    population-level (mixed: random effects = 0, conditional; GEE: marginal) prediction grid over time with a Wald band
    from the fit's own covariance (sx_V: model-based for mixed, robust sandwich for GEE), from the same fitted object."""
    from ..rbridge.codegen import alias, r_num, r_str, r_vec
    from .covstruct import WALD_COND_MAX

    if s.engine not in MIXED_ENGINES or not s.time or s.family not in ("gaussian", "binomial"):
        return ("\n# ---- StatExplore: no standard plot data for this engine / family (B-07) ----\n"
                "sx_result$plot_data <- list(status = \"unavailable\", reason = \"standard plots are defined for Gaussian "
                "and binary models fitted by lme4, nlme, glmer or geepack with a time variable\")\n")
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    group = next((p for p in s.predictors if ds.var(p).is_categorical), None)
    g = a(group) if group else None
    others = [a(p) for p in s.predictors if p != group]
    conf = r_num(s.conf)
    pop = {"lme4": "stats::predict(sx_fit, re.form = NA, type = \"response\")",
           "glmer": "stats::predict(sx_fit, re.form = NA, type = \"response\")",
           "nlme": "stats::fitted(sx_fit, level = 0)", "geepack": "stats::fitted(sx_fit)"}[s.engine]
    subj = "NULL" if s.engine == "geepack" else "stats::fitted(sx_fit)"
    inv = "stats::plogis" if s.family == "binomial" else "identity"
    body = [
        "sx_pd_n <- nrow(sx_d)",
        f"sx_pd_y <- if (is.null(sx_d$sx_y)) sx_d${a(s.outcome)} else sx_d$sx_y   # the modelled response",
        "stopifnot(is.numeric(sx_pd_y), length(sx_pd_y) == sx_pd_n)",
        "sx_pd_pop <- unname(as.numeric(" + pop + "))",
        "sx_pd_sub <- " + subj,
        "if (!is.null(sx_pd_sub)) sx_pd_sub <- unname(as.numeric(sx_pd_sub))",
        "stopifnot(length(sx_pd_pop) == sx_pd_n)",
        "sx_pd_tv <- if (is.factor(sx_d$sx_time)) factor(levels(sx_d$sx_time), levels = levels(sx_d$sx_time)) else",
        "  seq(min(sx_d$sx_time), max(sx_d$sx_time), length.out = 50)   # the grid of the result's trajectory table",
        "sx_pd_grid <- list(sx_time = sx_pd_tv)",
        *([f"sx_pd_grid${g} <- factor(levels(sx_d${g}), levels = levels(sx_d${g}))"] if g else []),
        f"sx_pd_held <- lapply(sx_d[, {r_vec(others) if others else 'character(0)'}, drop = FALSE],",
        "  function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
        "sx_pd_nd <- do.call(expand.grid, c(sx_pd_grid, sx_pd_held, list(KEEP.OUT.ATTRS = FALSE, stringsAsFactors = FALSE)))",
        # categorical time: each level's occasion value is looked up from the analysed rows (text levels have no
        # numeric value of their own; coercing them warned and turned a clean fit into WARNING, OWNER-DQ-02)
        "sx_pd_nd$sx_tnum <- if (is.factor(sx_pd_nd$sx_time)) sx_d$sx_tnum[match(as.character(sx_pd_nd$sx_time),",
        "  as.character(sx_d$sx_time))] else sx_pd_nd$sx_time",
        "sx_pd_tt <- stats::delete.response(stats::terms(sx_fixed))",
        "sx_pd_xl <- lapply(Filter(is.factor, sx_d[, intersect(names(sx_d), all.vars(sx_pd_tt)), drop = FALSE]), levels)",
        "sx_pd_X <- stats::model.matrix(sx_pd_tt, stats::model.frame(sx_pd_tt, sx_pd_nd, xlev = sx_pd_xl))",
        "sx_pd_X <- sx_pd_X[, names(sx_beta), drop = FALSE]",
        "sx_pd_eta <- as.vector(sx_pd_X %*% sx_beta)",
        "sx_pd_se <- sqrt(sx_pred_var(sx_pd_X, sx_V))   # NA (no band drawn) where ill-conditioned, AUD19-04",
        f"sx_pd_z <- stats::qnorm((1 + {conf}) / 2)",
        f"sx_pd_inv <- {inv}",
        f"list(status = \"ok\", schema = \"{SCHEMA}\", kind = \"longitudinal\", n = sx_pd_n, conf = {conf},",
        f"  cond_max = {WALD_COND_MAX:g},   # the band-withholding threshold this fit used (AUD20-01)",
        f"  engine = \"{s.engine}\", estimator = \"{s.estimator}\", family = \"{s.family}\",",
        "  id = if (sx_pd_n <= " + str(MAX_POINTS) + ") I(as.character(sx_d$sx_id)) else \"omitted\",",
        "  time = " + _cap("sx_d$sx_tnum") + ", observed = " + _cap("sx_pd_y") + ",",
        "  fitted_population = " + _cap("sx_pd_pop") + ",",
        "  fitted_subject = if (is.null(sx_pd_sub)) NULL else " + _cap("sx_pd_sub") + ",",
        "  time_categorical = is.factor(sx_d$sx_time),",
        "  rownames = if (sx_pd_n <= " + str(MAX_POINTS) + ") I(rownames(sx_d)) else \"omitted\",",
        "  traj = list(x = I(as.numeric(sx_pd_nd$sx_tnum)), fit = I(sx_pd_inv(sx_pd_eta)),",
        "    X = unname(sx_pd_X), X_names = I(colnames(sx_pd_X)), V = unname(as.matrix(sx_V)),",   # in coefficient order, as X
        "    lo = I(sx_pd_inv(sx_pd_eta - sx_pd_z * sx_pd_se)), hi = I(sx_pd_inv(sx_pd_eta + sx_pd_z * sx_pd_se)),",
        "    series = I(" + (f"as.character(sx_pd_nd${g})" if g else "rep(\"all\", nrow(sx_pd_nd))") + ")),",
        "  series_variable = " + (r_str(ds.var(group).display_name) if group else "NULL") + ",",
        "  link = " + ("\"logit\"" if s.family == "binomial" else "\"identity\"") + ",",
        f"  time_name = {r_str(ds.var(s.time).display_name)},",
        "  held = I(vapply(sx_pd_held, function(v) if (is.factor(v)) as.character(v) else format(signif(v, 4)), \"\")),",
        "  held_names = I(names(sx_pd_held)),",
        "  held_levels = lapply(sx_pd_held, function(v) if (is.factor(v)) I(levels(v)) else I(character(0))),",
        "  time_levels = if (is.factor(sx_d$sx_time)) I(levels(sx_d$sx_time)) else NULL,",
        "  time_level_values = if (is.factor(sx_d$sx_time)) I(sx_d$sx_tnum[match(levels(sx_d$sx_time), "
        "as.character(sx_d$sx_time))]) else NULL,",
        "  series_levels = " + (f"I(levels(sx_d${g}))" if g else "NULL") + ",",
        "  cluster = " + ("if (sx_pd_n <= " + str(MAX_POINTS) + ") I(as.character(sx_d$sx_cluster)) else \"omitted\""
                         if s.cluster else "NULL") + ")",
    ]
    return ("\n# ---- StatExplore: standard plot data from the fitted object above (B-07; no refit) ----\n"
            "sx_result$plot_data <- tryCatch(local({\n" + "\n".join("  " + ln for ln in body) + "\n}), error = "
            "function(e) list(status = \"failed\", reason = conditionMessage(e)))\n")
