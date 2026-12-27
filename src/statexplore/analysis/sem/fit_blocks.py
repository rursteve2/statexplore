"""v170/cfa (group B): R output blocks of a fitted CFA / SEM (registered in engine.OUTPUT_BLOCKS by cfa.py).

Every block runs after a successful lavaan fit inside the engine's tryCatch (a failure is reported in the contract as
`{"error": ...}`, never hidden). Matrices travel as {names, rows}; R identifiers are mapped back to model names by the
parsers. Nothing here judges the numbers: cfa.py does that from the parsed payloads.

    fit_full      every lavaan fitMeasures() value + the lavaan test list (standard / scaled / shifted variants);
                  multigroup WLSMV: without the robust CFI / TLI / NNFI / RNI (robust_wls.py, NUM-1)
    admissibility df, npar, information-matrix eigenvalues, vcov check, theta / psi / latent correlations per group
    rsquare       R^2 of the endogenous variables per group (lavInspect "r2")
    residuals     residual correlations (Bentler; "cor" for ordered data) and standardized (z) residuals per group
    implied       model-implied covariance (correlation for ordered data) and means per group
    std_solution  standardizedSolution() with delta-method SE / CI, std.lv and std.all
"""
from __future__ import annotations

from typing import Any

from ...rbridge.codegen import r_num, r_vec
from . import robust_wls as RW

# R helpers shared by the blocks (defined once per script by the first block, idempotent)
_HELPERS = [
    "sx_g <- function(x) if (lavaan::lavInspect(sx_fit, \"ngroups\") == 1L) list(x) else unname(x)",
    "sx_mat <- function(M) { M <- as.matrix(M); list(rnames = I(as.character(rownames(M))),",
    "  cnames = I(as.character(colnames(M))),",
    "  rows = lapply(seq_len(nrow(M)), function(i) I(unname(as.numeric(M[i, ])))) ) }",
    "sx_n1 <- function(x) if (is.null(x) || length(x) == 0L) NA_real_ else as.numeric(x)[1]",
]


def _with_helpers(lines: list[str]) -> list[str]:
    return list(_HELPERS) + lines


# ---- fit_full -------------------------------------------------------------------------------------------------------

def fit_full_r(ctx: Any) -> list[str]:
    if ctx.preflight.saturated_unavailable:          # v171/pre: no saturated model, so no fitMeasures()
        return ["sx_ll <- sx_fit@loglik",
                "sx_blocks[[\"fit_full\"]] <- list(names = I(c(\"npar\", \"logl\", \"aic\", \"bic\")),",
                "  values = I(c(sx_ll$npar, sx_ll$loglik,",
                "    sx_ll$AIC, sx_ll$BIC)), tests = list(),",
                "  ntotal = lavaan::lavInspect(sx_fit, \"ntotal\"), ngroups = lavaan::lavInspect(sx_fit, \"ngroups\"),",
                "  npar = lavaan::lavInspect(sx_fit, \"npar\"))"]
    return _with_helpers([
        "sx_fm <- lavaan::fitMeasures(sx_fit)",
        *([f"sx_fm <- sx_fm[!names(sx_fm) %in% {r_vec(list(RW.KEYS))}]  # not correct for several groups"]
          if RW.applies(ctx.model.options.to_dict()) else []),
        "sx_ts <- lavaan::lavInspect(sx_fit, \"test\")",
        "sx_blocks[[\"fit_full\"]] <- list(names = I(names(sx_fm)), values = I(unname(as.numeric(sx_fm))),",
        "  tests = lapply(unname(sx_ts), function(t) list(test = t$test, stat = sx_n1(t$stat), df = sx_n1(t$df),",
        "    pvalue = sx_n1(t$pvalue), scaling_factor = sx_n1(t$scaling.factor), shift = sx_n1(t$shift.parameter),",
        "    trace_UGamma = sx_n1(t$trace.UGamma), label = if (is.null(t$label)) \"\" else as.character(t$label))),",
        "  ntotal = lavaan::lavInspect(sx_fit, \"ntotal\"), ngroups = lavaan::lavInspect(sx_fit, \"ngroups\"),",
        "  npar = lavaan::lavInspect(sx_fit, \"npar\"))",
    ])


def fit_full_parse(raw: Any, ctx: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    names, vals = _list(raw.get("names")), _list(raw.get("values"))
    return {"measures": {k: v for k, v in zip(names, vals)},
            "tests": [{k: t.get(k) for k in ("test", "stat", "df", "pvalue", "scaling_factor", "shift",
                                             "trace_UGamma", "label")} for t in _list(raw.get("tests"))],
            "ntotal": raw.get("ntotal"), "ngroups": raw.get("ngroups"), "npar": raw.get("npar"),
            **({"withheld": dict.fromkeys(RW.KEYS, RW.REASON)} if RW.applies(ctx.model.options.to_dict()) else {})}


# ---- admissibility --------------------------------------------------------------------------------------------------

def admissibility_r(ctx: Any) -> list[str]:
    # v171/pre: lavaan counts moments that have no data; the preflight's count holds the observed ones only
    df = (f"{ctx.preflight.identification['df']}" if ctx.preflight.saturated_unavailable else
          'sx_n1(lavaan::fitMeasures(sx_fit, "df"))')
    return _with_helpers([
        "sx_info <- tryCatch(lavaan::lavInspect(sx_fit, \"information\"), error = function(e) NULL)",
        "sx_ev <- if (is.null(sx_info) || any(!is.finite(sx_info))) NULL else",
        "  eigen(sx_info, symmetric = TRUE, only.values = TRUE)$values",
        # v170/fix2 (review F-1): identification on a scale-free criterion. The analytic EXPECTED information
        # (Delta' W Delta) is exactly singular for a structurally unidentified model at any parameter value, whatever
        # the scaling or estimator; the numerically differentiated observed information is not (BFGS noise). Both are
        # projected onto the null space of the equality-constraint Jacobian and equilibrated (D^-1/2 I D^-1/2: free
        # of the parameters' units) before their eigenvalues are taken.
        "sx_iexp <- tryCatch(lavaan::lavInspect(sx_fit, \"information.expected\"), error = function(e) NULL)",
        "sx_ceq <- tryCatch(sx_fit@Model@ceq.JAC, error = function(e) NULL)",
        # v171/pre: the units are removed BEFORE the projection (a constraint basis mixes parameters of different units);
        # a covariance matrix is put in units of the model-based standard errors, so a robust variance that is zero
        # up to rounding shows as zero
        # `keep` (the N of sx_solution): M is taken in coordinates in which a parameter moves together with the intercepts
        # that keep the implied means, so that a predictor far from 0 is not mistaken for missing information.
        # An invertible change of coordinates cannot hide a singularity, and the limits stay the same.
        "sx_eqev <- function(M, unit = NULL, keep = NULL, cov = FALSE) {",
        "  if (is.null(M) || length(M) == 0L || any(!is.finite(M))) return(NULL)",
        "  M <- as.matrix(M); proj <- FALSE; J <- sx_ceq",
        "  if (!is.null(keep) && ncol(keep) == ncol(M) && any(keep != 0)) {",
        "    E <- diag(ncol(M)); M <- if (cov) (E - keep) %*% M %*% t(E - keep) else crossprod(E + keep, M %*% (E + keep))",
        "    M <- (M + t(M)) / 2; if (!is.null(J) && NROW(J) > 0L && NCOL(J) == ncol(M)) J <- J %*% (E + keep)",
        "  }",
        "  if (is.null(unit)) { u <- 1 / sqrt(abs(diag(M))); u[!is.finite(u)] <- 1; M <- M * outer(u, u) } else {",
        "    u <- if (length(unit) == ncol(M)) unit else rep(1, ncol(M)); M <- M / outer(u, u) }",
        "  if (!is.null(J) && NROW(J) > 0L && NCOL(J) == ncol(M)) {",
        "    J <- sweep(J, 2, u, \"*\"); J <- J / sqrt(rowSums(J^2))",
        "    q <- qr(t(J)); Z <- qr.Q(q, complete = TRUE)",
        "    Z <- Z[, setdiff(seq_len(ncol(M)), seq_len(q$rank)), drop = FALSE]",
        "    M <- crossprod(Z, M %*% Z); proj <- TRUE",
        "  }",
        "  d <- diag(M)",
        "  if (length(d) == 0L || any(d <= 0)) return(list(ev = I(numeric(0)), nonpos = sum(d <= 0), dim = nrow(M),",
        "    projected = proj))",
        "  s <- if (is.null(unit)) 1 / sqrt(d) else rep(1, length(d))",
        "  list(ev = I(eigen(M * outer(s, s), symmetric = TRUE, only.values = TRUE)$values), nonpos = 0L,",
        "    dim = nrow(M), projected = proj)",
        "}",
        "sx_sol <- tryCatch(sx_solution(sx_fit), error = function(e) list(distance = NA_real_, min_eigen = NA_real_,",
        "  asymmetry = NA_real_, n = NA_real_))",       # v171/pre: is the reported point the maximum?
        "sx_vc <- tryCatch(suppressWarnings(lavaan::lavInspect(sx_fit, \"vcov\")), error = function(e) NULL)",
        # v1.8.0 (PRE-R3-5): a parameter that the equalities determine completely (`l2 == 0.8`) is a fixed value: its
        # sampling variance is 0 by definition, like that of `0.8*a2`
        "sx_vd <- if (is.null(sx_vc)) numeric(0) else diag(sx_vc)",
        "if (length(sx_vd) && !is.null(sx_ceq) && NROW(sx_ceq) > 0L && NCOL(sx_ceq) == length(sx_vd)) sx_vd <- sx_vd[",
        "  rowSums(abs(sx_num_null(sweep(sx_ceq, 2, sx_num_unit(sx_fit@Model, sx_fit@SampleStats), \"*\")))) > 1e-8]",
        "sx_vc_ok <- length(sx_vd) > 0L && all(is.finite(sx_vd)) && all(sx_vd > 0)",
        "sx_th <- sx_g(lavaan::lavInspect(sx_fit, \"theta\"))",
        "sx_cl <- tryCatch(sx_g(lavaan::lavInspect(sx_fit, \"cov.lv\")), error = function(e) NULL)",
        "sx_rl <- tryCatch(sx_g(lavaan::lavInspect(sx_fit, \"cor.lv\")), error = function(e) NULL)",
        "sx_blocks[[\"admissibility\"]] <- list(solution = sx_sol[c(\"distance\", \"min_eigen\", \"asymmetry\", \"n\")],",
        # v171/pre: the independence model behind CFI / TLI is verified too (when the fit has one)
        "  baseline_solution = if (!length(sx_fit@baseline$test)) NULL else tryCatch(suppressWarnings(suppressMessages(",
        "    sx_solution(lavaan:::lav_object_independence(object = sx_fit))$distance)), error = function(e) NA_real_),",
        "  baseline = length(sx_fit@baseline$test) > 0L, baseline_chisq = if (length(sx_fit@baseline$test))",
        "    sx_n1(sx_fit@baseline$test[[1]]$stat) else NULL,",
        "  npar = lavaan::lavInspect(sx_fit, \"npar\"), df = " + df + ",",
        "  n_eq_constraints = tryCatch(NROW(sx_fit@Model@ceq.JAC), error = function(e) NA_integer_),",
        "  info_dim = if (is.null(sx_info)) NA_integer_ else nrow(sx_info),",
        "  info_eigen = I(if (is.null(sx_ev)) numeric(0) else sx_ev), vcov_ok = sx_vc_ok,",
        "  info_expected_eq = sx_eqev(sx_iexp, keep = sx_sol$directions),",
        "  info_observed_eq = sx_eqev(sx_info, keep = sx_sol$directions),",
        # v170/fix2 (re-review F-13): the estimates' (robust) covariance matrix itself, same scale-free spectrum
        "  vcov_eq = if (is.null(sx_vc) || length(sx_vc) == 0L) NULL else sx_eqev(sx_vc, sx_sol$unit,",
        "    sx_sol$directions, TRUE),",
        "  vcov_finite = !is.null(sx_vc) && length(sx_vc) > 0L && all(is.finite(sx_vc)),",
        "  theta = lapply(sx_th, sx_mat), cov_lv = if (is.null(sx_cl)) list() else lapply(sx_cl, sx_mat),",
        "  cor_lv = if (is.null(sx_rl)) list() else lapply(sx_rl, sx_mat))",
    ])


def admissibility_parse(raw: Any, ctx: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    back = ctx.binding.names.from_r
    sol = raw.get("solution")
    if isinstance(sol, dict):
        sol = {**sol, "baseline": bool(raw.get("baseline")), "baseline_distance": raw.get("baseline_solution"),
               "baseline_chisq": raw.get("baseline_chisq")}
    return {"solution": sol, "npar": raw.get("npar"), "df": raw.get("df"),
            "n_eq_constraints": raw.get("n_eq_constraints") or 0, "info_dim": raw.get("info_dim"),
            "info_eigen": _list(raw.get("info_eigen")), "vcov_ok": bool(raw.get("vcov_ok")),
            "info_expected_eq": _eqev(raw.get("info_expected_eq")),
            "info_observed_eq": _eqev(raw.get("info_observed_eq")),
            "vcov_eq": _eqev(raw.get("vcov_eq")), "vcov_finite": raw.get("vcov_finite"),
            "theta": [mat(x, back) for x in _list(raw.get("theta"))],
            "cov_lv": [mat(x, back) for x in _list(raw.get("cov_lv"))],
            "cor_lv": [mat(x, back) for x in _list(raw.get("cor_lv"))]}


def _eqev(raw: Any) -> dict[str, Any] | None:
    """Equilibrated (and constraint-projected) information eigenvalues; None when lavaan could not provide it."""
    if not isinstance(raw, dict):
        return None
    return {"eigen": [x for x in _list(raw.get("ev")) if isinstance(x, (int, float))],
            "nonpositive_diagonal": int(raw.get("nonpos") or 0), "dim": raw.get("dim"),
            "projected": bool(raw.get("projected"))}


# ---- rsquare --------------------------------------------------------------------------------------------------------

def rsquare_r(ctx: Any) -> list[str]:
    return _with_helpers([
        "sx_r2 <- sx_g(lavaan::lavInspect(sx_fit, \"r2\"))",
        "sx_blocks[[\"rsquare\"]] <- lapply(sx_r2, function(v) list(names = I(names(v)), values = I(unname(v))))",
    ])


def rsquare_parse(raw: Any, ctx: Any) -> list[dict[str, Any]]:
    back, glab = ctx.binding.names.from_r, ctx.binding.group_labels or [""]
    out = []
    for g, x in enumerate(_list(raw), 1):
        for n, v in zip(_list(x.get("names")), _list(x.get("values"))):
            out.append({"group": g, "group_label": glab[g - 1] if g <= len(glab) else "", "variable": back.get(n, n),
                        "r2": v})
    return out


# ---- residuals ------------------------------------------------------------------------------------------------------

def residuals_r(ctx: Any) -> list[str]:
    cat = any(k == "ordered" for k in ctx.binding.kinds.values())
    rtype = "cor" if cat else "cor.bentler"
    return _with_helpers([
        f"sx_rc <- sx_g(lavaan::lavResiduals(sx_fit, type = \"{rtype}\", se = FALSE, zstat = FALSE, summary = FALSE))",
        "sx_rz <- tryCatch(sx_g(lavaan::lavResiduals(sx_fit, type = \"raw\", se = FALSE, zstat = TRUE,",
        "  summary = FALSE)), error = function(e) NULL)",
        f"sx_blocks[[\"residuals\"]] <- list(type = \"{rtype}\", cor = lapply(sx_rc, function(r) sx_mat(r$cov)),",
        "  z = if (is.null(sx_rz)) list() else lapply(sx_rz, function(r) if (is.null(r$cov.z)) NULL else sx_mat(r$cov.z)))",
    ])


def residuals_parse(raw: Any, ctx: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    back = ctx.binding.names.from_r
    return {"type": raw.get("type"), "cor": [mat(x, back) for x in _list(raw.get("cor"))],
            "z": [mat(x, back) if x else None for x in _list(raw.get("z"))]}


# ---- implied --------------------------------------------------------------------------------------------------------

def implied_r(ctx: Any) -> list[str]:
    return _with_helpers([
        "sx_im <- sx_g(lavaan::lavInspect(sx_fit, \"implied\"))",
        "sx_blocks[[\"implied\"]] <- lapply(sx_im, function(s) list(cov = sx_mat(s$cov),",
        "  mean = if (is.null(s$mean)) NULL else list(names = I(names(s$mean)), values = I(unname(as.numeric(s$mean))))))",
    ])


def implied_parse(raw: Any, ctx: Any) -> list[dict[str, Any]]:
    back = ctx.binding.names.from_r
    out = []
    for x in _list(raw):
        m = x.get("mean")
        out.append({"cov": mat(x.get("cov"), back),
                    "mean": {back.get(n, n): v for n, v in zip(_list(m.get("names")), _list(m.get("values")))}
                    if isinstance(m, dict) else None})
    return out


# ---- standardized solution ------------------------------------------------------------------------------------------

def std_r(ctx: Any) -> list[str]:
    conf = r_num(ctx.model.options.conf)
    L = _with_helpers([])
    L.append("sx_stds <- list()")
    for typ in ("std.lv", "std.all"):
        L += [f"sx_ss <- lavaan::standardizedSolution(sx_fit, type = \"{typ}\", se = TRUE, zstat = FALSE,",
              f"  pvalue = FALSE, ci = TRUE, level = {conf}, remove.eq = TRUE, remove.ineq = TRUE, remove.def = FALSE,",
              "  output = \"data.frame\")",
              "if (is.null(sx_ss$group)) sx_ss$group <- 1L",
              f"sx_stds[[\"{typ}\"]] <- list(lhs = I(sx_ss$lhs), op = I(sx_ss$op), rhs = I(sx_ss$rhs),",
              "  group = I(as.integer(sx_ss$group)), est = I(sx_ss$est.std), se = I(sx_ss$se),",
              "  ci_lower = I(sx_ss$ci.lower), ci_upper = I(sx_ss$ci.upper))"]
    L.append("sx_blocks[[\"std_solution\"]] <- sx_stds")
    return L


def std_parse(raw: Any, ctx: Any) -> dict[str, list[dict[str, Any]]]:
    from .engine import _cols

    back = ctx.binding.names.from_r
    out: dict[str, list[dict[str, Any]]] = {}
    for typ, cols in (raw or {}).items():
        out[typ] = [{"lhs": back.get(r["lhs"], r["lhs"]), "op": r["op"],
                     "rhs": back.get(r["rhs"], r["rhs"]) if r["rhs"] else "", "group": int(r["group"] or 0),
                     "est": r["est"], "se": r["se"], "ci_lower": r["ci_lower"], "ci_upper": r["ci_upper"]}
                    for r in _cols(cols)]
    return out


# ---- helpers --------------------------------------------------------------------------------------------------------

def _list(x: Any) -> list[Any]:
    return [] if x is None else (x if isinstance(x, list) else [x])


def mat(x: Any, back: dict[str, str]) -> dict[str, Any] | None:
    """{names, rows} from an R matrix payload, names mapped back to model names."""
    if not isinstance(x, dict):
        return None
    rn = [back.get(n, n) for n in _list(x.get("rnames"))]
    cn = [back.get(n, n) for n in _list(x.get("cnames"))] or rn
    return {"rnames": rn, "cnames": cn, "rows": [_list(r) for r in _list(x.get("rows"))]}
