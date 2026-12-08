"""Stored prediction basis of a fit (REQ-10 / D-10, alpha.7 owner decision 3).

Written in the SAME R run as the fit, from the fitted object, so that the Visualization Studio can later compute
predictions WITHOUT the fitted object and without refitting (`viz.predict_basis`):

* the model's fixed-effect terms with their ``predvars`` (R's `makepredictcall`: spline knots and boundary knots,
  orthogonal-polynomial coefficients, centring constants), deparsed with exact hexadecimal numbers, so a new design row
  uses the STORED basis (a basis is never refitted on a grid);
* the factor levels and contrast functions, the design-column names;
* the coefficients (for a proportional-odds model: thresholds and slopes; for a multinomial model: the coefficient
  matrix) and the covariance the result reports (model-based for lm / lmer / lme / glmer / clm / multinom; robust
  sandwich for GEE; design-based for svyglm), the interval quantile basis (t df or normal), sigma for lm;
* the analysed rows' predictor values (up to `plots.MAX_POINTS` rows) and the exact column sums of the fit's own design
  matrix rebuilt from them.

The record is produced only when the design rebuilt from the stored terms on the analysed rows equals the fit's own
design matrix EXACTLY (same dimensions, names and every entry); otherwise it says "unavailable" with the reason, and the
Studio refuses predictions. A failure or warning here never costs the analysis (tryCatch).
"""
from __future__ import annotations

from typing import Any

SCHEMA = "sx-pred-basis/1"
CLASSES = ("lm", "glm", "lmer", "lme", "glmer", "geeglm", "svyglm", "clm", "multinom",
           # pre-beta (REQ-10 / 42A-03): mmrm (marginal mean), clmm and mblogit (fixed part, random effects = 0)
           "mmrm", "clmm", "mblogit")

# The design builder used both at fit time (to prove the stored terms reproduce the fit's design) and in the Studio's
# prediction code (one definition: the same R function builds both).
MM_R = (
    "sx_pb_mm <- function(ft, pv, xlev, ctr, nd, ov) {\n"
    "  tp <- stats::terms(stats::as.formula(ft)); attr(tp, \"predvars\") <- str2lang(pv)\n"
    "  for (v in names(xlev)) nd[[v]] <- factor(as.character(nd[[v]]), levels = xlev[[v]])\n"
    "  for (v in ov) if (is.null(nd[[v]])) nd[[v]] <- rep(1, nrow(nd))\n"
    "  mf <- stats::model.frame(tp, nd, xlev = xlev, na.action = stats::na.fail)\n"
    "  stats::model.matrix(tp, mf, contrasts.arg = if (length(ctr)) ctr else NULL)\n"
    "}\n"
)


def basis_r(cls: str, *, formula: str, data: str, xfit: str, beta: str, vcov: str, link: str, family: str,
            df: str = "NULL", sigma: str = "NULL", theta: str = "NULL", classes: str = "NULL",
            match_rows_of: str | None = None, max_points: int | None = None, conf: float | None = None,
            row_weights: str | None = None, prelude: str = "") -> str:
    """R code that sets `sx_result$pred_basis` (never fatal: an error or warning gives status "unavailable").

    `formula`: the fit's (fixed-effect) formula; `data`: the analysed rows (or, with `match_rows_of`, a frame whose rows
    are matched to the row names of that fit's model frame); `xfit`: the fit's own design matrix; `beta`: the (fixed)
    coefficients in design-column order (multinom: the coefficient matrix); `vcov`: the covariance the result reports;
    `row_weights` (pre-beta, svyglm only): the fit's weight of every analysed row, in the analysed-row order (the
    averaging weights of a survey-weighted standardized prediction); stored only with the rows."""
    from .plots import MAX_POINTS

    if cls not in CLASSES:
        raise ValueError(cls)
    cap = max_points or MAX_POINTS
    d0 = (f"{data}[match(rownames(stats::model.frame({match_rows_of})), rownames({data})), , drop = FALSE]"
          if match_rows_of else data)
    body = [
        *[ln for ln in prelude.split("\n") if ln],
        MM_R.rstrip("\n"),
        f"tf <- stats::delete.response(stats::terms({formula}))",
        "off <- attr(tf, \"offset\")",
        "ov <- if (is.null(off)) character() else unique(unlist(lapply(off, function(k) "
        "all.vars(attr(tf, \"variables\")[[k + 1]]))))",
        "dv <- all.vars(tf)",
        f"d0 <- {d0}",
        "if (!all(dv %in% names(d0))) stop(\"a model variable is not in the analysed rows\")",
        "d0 <- d0[, dv, drop = FALSE]",
        "mf <- stats::model.frame(tf, d0, na.action = stats::na.fail)",
        "tp <- attr(mf, \"terms\")",
        "dc <- c(\"keepNA\", \"keepInteger\", \"niceNames\", \"showAttributes\", \"hexNumeric\")",
        "ft <- paste(deparse(stats::formula(tp), width.cutoff = 500L, control = dc), collapse = \" \")",
        "pv <- paste(deparse(attr(tp, \"predvars\"), width.cutoff = 500L, control = dc), collapse = \" \")",
        "pd <- setdiff(dv, ov)",
        "fac <- pd[vapply(pd, function(v) is.factor(d0[[v]]), TRUE)]",
        "xlev <- lapply(stats::setNames(fac, fac), function(v) levels(d0[[v]]))",
        "X0 <- stats::model.matrix(tp, mf)",
        "ctr <- attr(X0, \"contrasts\")",
        "if (length(ctr) && !all(vapply(ctr, is.character, TRUE))) stop(\"a factor is coded with a contrast matrix\")",
        "Xr <- sx_pb_mm(ft, pv, xlev, ctr, d0, ov)",
        f"Xf <- as.matrix({xfit})",
        "if (!(identical(dim(Xr), dim(Xf)) && identical(colnames(Xr), colnames(Xf)) && all(Xr == Xf)))",
        "  stop(\"the fit's design matrix is not reproduced exactly from its stored terms\")",
        f"b <- {beta}",
        f"V <- as.matrix({vcov})",
        "fct <- attr(tp, \"factors\"); tl <- attr(tp, \"term.labels\")",
        "rn <- rownames(d0)",
        "list(status = \"ok\", schema = \"" + SCHEMA + "\", class = \"" + cls + "\",",
        f"  link = {link}, family = {family}, formula = ft, predvars = pv,",
        "  xlev = lapply(xlev, I), contrasts = lapply(ctr, I), variables = I(pd), offset_variables = I(ov),",
        "  types = I(unname(vapply(pd, function(v) if (is.factor(d0[[v]])) \"factor\" else if (is.numeric(d0[[v]]))",
        "    \"numeric\" else \"other\", \"\"))),",
        "  levels = lapply(pd, function(v) I(if (is.factor(d0[[v]])) levels(d0[[v]]) else character())),",
        "  term_labels = I(tl), intercept = attr(tp, \"intercept\"),",
        "  term_vars = lapply(tl, function(t) I(rownames(fct)[fct[, t] > 0])),",
        "  term_coding = lapply(tl, function(t) I(unname(fct[fct[, t] > 0, t]))),",
        "  X_names = I(colnames(Xr)),",
        "  coef = if (is.matrix(b)) unname(b) else I(unname(b)),",
        "  coef_names = I(if (is.matrix(b)) colnames(b) else names(b)),",
        "  coef_rows = if (is.matrix(b)) I(rownames(b)) else NULL,",
        "  vcov = unname(V), vcov_names = I(if (is.null(colnames(V))) character() else colnames(V)),",
        f"  df = {df}, sigma = {sigma}, theta = {theta}, classes = {classes},",
        f"  conf = {repr(float(conf)) if conf is not None else 'NULL'},   # the result's interval level",
        "  X_sums = list(s1 = I(unname(colSums(Xr))), s2 = I(unname(colSums(Xr * Xr))),",
        "    s3 = I(unname(colSums(Xr * seq_len(nrow(Xr)))))),",
        f"  n = nrow(d0), rownames = if (length(rn) <= {cap}) I(rn) else \"omitted\",",
        f"  rows = if (length(rn) <= {cap}) lapply(stats::setNames(pd, pd), function(v) {{ x <- d0[[v]]",
        "    I(if (is.factor(x)) as.character(x) else unname(as.numeric(x))) }) else \"omitted\"" + ("," if row_weights
                                                                                                   else ")"),
    ]
    if row_weights:
        at = next(i for i, ln in enumerate(body) if ln.startswith("list(status = "))
        body[at:at] = [f"rw <- as.numeric({row_weights})",
                       "if (length(rw) != nrow(d0) || any(!is.finite(rw)) || any(rw < 0) || !(sum(rw) > 0))",
                       "  stop(\"the fit's row weights do not match its analysed rows\")"]
        body.append(f"  row_weights = if (length(rn) <= {cap}) I(unname(rw)) else \"omitted\")")
    return ("\n# ---- StatExplore: stored prediction basis of the fitted object above (REQ-10; no refit) ----\n"
            "sx_result$pred_basis <- tryCatch(local({\n" + "\n".join("  " + ln for ln in body) + "\n}), error = "
            "function(e) list(status = \"unavailable\", reason = conditionMessage(e)), warning = function(w) "
            "list(status = \"unavailable\", reason = paste(\"warning:\", conditionMessage(w))))\n")


# ---- per-producer R -------------------------------------------------------------------------------------------------------
_ORD_COV = {"lm": "stats::vcov(sx_fit)", "logistic": "stats::vcov(sx_fit)", "lm_robust": "sx_V",
            "glm_poisson": "sx_V", "glm_nb2": "sx_V", "glm_quasipoisson": "sx_V", "glm_gamma": "sx_V"}
_ORD_T = ("lm", "lm_robust", "glm_quasipoisson", "glm_gamma")


def _conf(ctx) -> float | None:
    try:
        return float(ctx.opts["conf"]) if "conf" in ctx.opts else None
    except (TypeError, ValueError):
        return None


def ordinary_r(key: str, ctx) -> str:
    """Ordinary regression kinds whose design the alpha.6 route cannot rebuild (natural-spline terms), ordinal and
    multinomial regression. Other ordinary fits keep their alpha.6 route (the design structure in the plot data)."""
    if key in _ORD_COV:
        if not (ctx.opts.get("nl_type") == "spline" and "nonlinear" in ctx.vars and ctx.vars["nonlinear"]):
            return ""
        glm = "inherits(sx_fit, \"glm\")"
        return basis_r(
            "lm" if key in ("lm", "lm_robust") else "glm", formula="stats::formula(sx_fit)", data="sx_d",
            match_rows_of="sx_fit", xfit="stats::model.matrix(sx_fit)", beta="stats::coef(sx_fit)",
            vcov=_ORD_COV[key], link=f"if ({glm}) stats::family(sx_fit)$link else \"identity\"",
            family=f"if ({glm}) stats::family(sx_fit)$family else \"gaussian\"",
            df="stats::df.residual(sx_fit)" if key in _ORD_T else "NULL",
            sigma="stats::sigma(sx_fit)" if key == "lm" else "NULL", conf=_conf(ctx))
    y = ctx.one("dependent") if "dependent" in ctx.vars else None
    if key == "ordinal_reg":
        return basis_r("clm", formula="sx_form", data="sx_d", xfit="stats::model.matrix(sx_fit)$X",
                       beta="sx_fit$beta", vcov="stats::vcov(sx_fit)", link="\"logit\"", family="\"cumulative logit\"",
                       theta="I(unname(sx_fit$alpha))", classes=f"I(levels(sx_d${y}))", conf=_conf(ctx))
    if key == "multinom_reg":
        return basis_r("multinom", formula="sx_form", data="sx_d", xfit="stats::model.matrix(sx_fit)",
                       beta="sx_cf", vcov="sx_V", link="\"logit\"", family="\"multinomial (baseline-category logit)\"",
                       classes=f"I(levels(sx_d${y}))", conf=_conf(ctx))
    return ""


def mixed_r(engine: str, family: str, conf: float | None = None) -> str:
    """lme4 / nlme / glmer / geepack fits of analysis.mixed (sx_fixed, sx_d, sx_beta, sx_V)."""
    if engine == "lme4":
        return basis_r("lmer", formula="sx_fixed", data="sx_d", xfit="lme4::getME(sx_fit, \"X\")", beta="sx_beta",
                       vcov="sx_V", link="\"identity\"", family="\"gaussian\"", conf=conf)
    if engine == "nlme":
        return basis_r("lme", formula="sx_fixed", data="sx_d", xfit="stats::model.matrix(sx_fixed, sx_d)",
                       beta="sx_beta", vcov="sx_V", link="\"identity\"", family="\"gaussian\"", conf=conf)
    if engine == "glmer":
        return basis_r("glmer", formula="sx_fixed", data="sx_d", xfit="lme4::getME(sx_fit, \"X\")", beta="sx_beta",
                       vcov="sx_V", link="stats::family(sx_fit)$link", family="stats::family(sx_fit)$family", conf=conf)
    if engine == "geepack":
        return basis_r("geeglm", formula="sx_fixed", data="sx_d", xfit="stats::model.matrix(sx_fit)", beta="sx_beta",
                       vcov="sx_V", link="sx_fit$family$link", family="sx_fit$family$family", conf=conf)
    # pre-beta (REQ-10 / 42A-03): the three engines that alpha.7 left without a basis
    if engine == "mmrm":            # marginal model: X b is its population mean; the covariance the result reports
        return basis_r("mmrm", formula="sx_fixed", data="sx_d", xfit="mmrm::component(sx_fit, \"x_matrix\")",
                       beta="sx_beta", vcov="sx_V", link="\"identity\"", family="\"gaussian\"", conf=conf)
    if engine == "clmm":            # thresholds + fixed slopes and their block of the reported covariance (RE = 0)
        return basis_r("clmm", formula="sx_fixed", data="sx_d", xfit="stats::model.matrix(sx_fixed, sx_d)",
                       beta="sx_fit$beta",
                       vcov="as.matrix(stats::vcov(sx_fit))[c(names(sx_fit$alpha), names(sx_fit$beta)), "
                            "c(names(sx_fit$alpha), names(sx_fit$beta)), drop = FALSE]",
                       link="\"logit\"", family="\"cumulative logit (mixed; random effects = 0)\"",
                       theta="I(unname(sx_fit$alpha))", classes="I(levels(sx_d$sx_y))", conf=conf)
    if engine == "mblogit":         # coefficient matrix (category x term) and the reported covariance, class-major
        return basis_r("mblogit", formula="sx_fixed", data="sx_d", xfit="stats::model.matrix(sx_fixed, sx_d)",
                       beta="sx_pb_B", vcov="sx_pb_V", link="\"logit\"",
                       family="\"multinomial baseline-category logit (mixed, PQL; random effects = 0)\"",
                       classes="I(levels(sx_d$sx_y))", conf=conf, prelude=_MBLOGIT_R)
    return ""


# mblogit stores its coefficients term-major ("2~(Intercept)", "3~(Intercept)", "2~x", ...) and their covariance in
# that order: the basis holds the category x term matrix and the covariance reordered class-major ("2:(Intercept)",
# "2:x", ..., "3:(Intercept)", ...), as for multinom. The reorder is checked by name, never by position.
_MBLOGIT_R = (
    "sx_pb_B <- as.matrix(sx_fit$coefmat)\n"
    "sx_pb_cf <- stats::coef(sx_fit)\n"
    "sx_pb_nm <- paste0(rep(rownames(sx_pb_B), each = ncol(sx_pb_B)), \"~\", rep(colnames(sx_pb_B), nrow(sx_pb_B)))\n"
    "if (!setequal(sx_pb_nm, names(sx_pb_cf)) || !identical(colnames(sx_Vb), names(sx_pb_cf)))\n"
    "  stop(\"the mblogit coefficients cannot be matched to the coefficient matrix\")\n"
    "if (!isTRUE(all(sx_pb_cf[sx_pb_nm] == as.vector(t(sx_pb_B))))) stop(\"the mblogit coefficient matrix is inconsistent\")\n"
    "sx_pb_V <- sx_Vb[sx_pb_nm, sx_pb_nm, drop = FALSE]\n"
    "dimnames(sx_pb_V) <- rep(list(sub(\"~\", \":\", sx_pb_nm, fixed = TRUE)), 2)\n"
)


def survey_r(conf: float | None = None) -> str:
    """survey::svyglm (linear / quasibinomial logistic): design-based covariance and the residual design df that the
    result's coefficient tests and intervals use (degf - p + 1)."""
    return basis_r("svyglm", formula="stats::formula(sx_fit)", data="stats::model.frame(sx_fit)",
                   xfit="stats::model.matrix(sx_fit)", beta="stats::coef(sx_fit)", vcov="stats::vcov(sx_fit)",
                   link="stats::family(sx_fit)$link", family="stats::family(sx_fit)$family",
                   df="sx_fit$df.residual", conf=conf,
                   # pre-beta (REQ-10 / 42A-03): the survey weights svyglm used for each analysed row (its prior
                   # weights = sampling weights rescaled to mean 1; a weighted average does not depend on the scale)
                   row_weights="stats::weights(sx_fit, \"prior\")")


# ---- parse ----------------------------------------------------------------------------------------------------------------
def _list(v: Any) -> list:
    if v is None or v == {}:
        return []
    return v if isinstance(v, list) else [v]


def parse(raw: Any, labels: dict[str, str] | None = None) -> dict[str, Any] | None:
    """Normalize the R record (length-1 vectors arrive as scalars; R NULL as {}); None when nothing was written."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        return {"schema": SCHEMA, "status": "unavailable", "reason": "malformed prediction basis"}
    if raw.get("status") != "ok":
        return {"schema": SCHEMA, "status": "unavailable", "reason": str(raw.get("reason") or "unknown")}
    out = dict(raw)
    for k in ("variables", "offset_variables", "types", "term_labels", "X_names", "coef_names", "vcov_names",
              "classes", "coef_rows", "theta", "rownames", "row_weights"):
        if out.get(k) == "omitted":
            continue
        out[k] = [] if out.get(k) in (None, {}) else _list(out.get(k))
    for k in ("xlev", "contrasts", "rows"):
        v = out.get(k)
        if v == "omitted":
            continue
        v = {} if v in (None, []) else v
        out[k] = {kk: (vv if not isinstance(vv, list) else vv) for kk, vv in v.items()} if isinstance(v, dict) else v
    for k in ("levels", "term_vars", "term_coding"):
        v = out.get(k)
        out[k] = [x if isinstance(x, list) else ([] if x in (None, {}) else [x]) for x in _list(v)]
    for k in ("df", "sigma", "conf"):
        if out.get(k) in ({}, []):
            out[k] = None
    if isinstance(out.get("rows"), dict):
        out["rows"] = {k: _list(v) for k, v in out["rows"].items()}
    if isinstance(out.get("xlev"), dict):
        out["xlev"] = {k: [str(x) for x in _list(v)] for k, v in out["xlev"].items()}
    if isinstance(out.get("contrasts"), dict):
        out["contrasts"] = {k: str(_list(v)[0]) if _list(v) else "" for k, v in out["contrasts"].items()}
    xs = out.get("X_sums") if isinstance(out.get("X_sums"), dict) else {}
    out["X_sums"] = {k: _list(xs.get(k)) for k in ("s1", "s2", "s3")}
    if out.get("class") not in ("multinom", "mblogit"):
        out["coef"] = _list(out.get("coef"))
    elif isinstance(out.get("coef"), list) and out["coef"] and not isinstance(out["coef"][0], list):
        out["coef"] = [out["coef"]]           # one non-reference class: a 1 x p matrix arrives as a vector
    v = out.get("vcov")
    if isinstance(v, (int, float)):
        out["vcov"] = [[v]]
    out["labels"] = dict(labels or {})
    out["schema"] = SCHEMA
    return out


def bind(basis: dict[str, Any] | None, result) -> dict[str, Any] | None:
    """Tie the basis to its result (result id + analysed-row fingerprint), as plots.bind does for plot data."""
    if isinstance(basis, dict) and basis.get("status") == "ok":
        v = result.values if isinstance(result.values, dict) else {}
        flow = v.get("sample_flow") if isinstance(v.get("sample_flow"), dict) else {}
        ident = v.get("identity") if isinstance(v.get("identity"), dict) else {}
        si = v.get("sample_identity") if isinstance(v.get("sample_identity"), dict) else {}
        basis["binding"] = {"result_id": result.id,
                            "rows": flow.get("row_positions_sha256") or ident.get("rows") or si.get("rows")}
    return basis
