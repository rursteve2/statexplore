"""Meta-analysis engine: generated metafor code run through the R bridge, parsed into the contract `sx-meta-result/1`.

The recorded script reads the project's own rows, derives every effect in R from the raw cells, and fits. It replays in a
fresh `Rscript --vanilla`. Python calculates the study effects and weights separately; a difference withholds the result.
Rules: no automatic change of method; an engine error or warning withholds the affected result (two fixed Mantel-Haenszel
study notes are exempt); REML is accepted only when no other between-study variance has a higher likelihood.
"""
from __future__ import annotations

import json
import math
from typing import Any

from ...core.schema import AnalysisResult, EngineInfo, Status
from ...rbridge.codegen import r_num, r_str, r_vec
from . import check as CK
from . import effects as FX
from .model import BINARY_ROLES, ENGINE_PIN, TESTS, Synthesis
from .refusals import MetaRefused

KIND = "meta_analysis"
RESULT_SCHEMA = "sx-meta-result/1"
PACKAGES = ["metafor"]
MATCH_TOL = 1e-10                    # study effects, R against Python, relative to the value or its standard error
# rma.mh about single studies with a zero cell: they have no estimate of their own, the pooled estimate uses their counts
MH_STUDY_NOTES = ("Some yi/vi values are NA.", "Some 'yi' and/or 'vi' values equal to +-Inf. Recoded to NAs.")

R_FUNCTIONS = r'''# ---- helpers: every fit records its own error and warnings; nothing is replaced by another method ----
sx_call <- function(expr) {
  w <- character()
  v <- tryCatch(withCallingHandlers(expr, warning = function(c) {
    w <<- c(w, conditionMessage(c)); invokeRestart("muffleWarning") }), error = function(e) e)
  if (inherits(v, "error")) list(error = conditionMessage(v), warnings = I(w)) else c(v, list(warnings = I(w)))
}
sx_l10 <- function(lp) (lp + log(2)) / log(10)                       # log10 of a two-sided p from a log tail
sx_ll <- function(tau2, y, v, D) {                                   # restricted log-likelihood without constants
  w <- 1 / (v + tau2)
  A <- crossprod(D * sqrt(w)); b <- solve(A, crossprod(D, w * y)); r <- y - as.vector(D %*% b)
  -0.5 * (sum(log(v + tau2)) + as.numeric(determinant(A)$modulus) + sum(w * r^2))
}
sx_highest <- function(tau2, y, v, D) {                              # gain of the best other tau^2 over the fitted one
  D <- sweep(D, 2, apply(abs(D), 2, max), "/")
  g <- c(0, exp(seq(log(min(v) * 1e-4), log(100 * max(v, stats::var(y))), length.out = 200)))
  l <- vapply(g, sx_ll, 0, y = y, v = v, D = D); i <- which.max(l)
  o <- stats::optimize(sx_ll, c(g[max(1, i - 1)], g[min(length(g), i + 1)]), y = y, v = v, D = D, maximum = TRUE,
                       tol = 1e-12)
  max(l[i], o$objective) - sx_ll(tau2, y, v, D)
}
sx_iv <- function(y, v, model, test, level, X = NULL) sx_call({     # inverse variance: "FE", "REML" or "DL"
  # The engine's stopping rule is absolute, so the fit runs in units of a typical standard error and is scaled back. A
  # power of two makes both steps exact.
  u <- 2^round(log2(stats::median(v)) / 2); y <- y / u; v <- v / u^2
  a <- list(yi = y, vi = v, method = model, test = if (model == "FE") "z" else test, level = 100 * level,
            control = list(threshold = 1e-10, maxiter = 2000))
  if (!is.null(X)) a$mods <- X
  m <- do.call(metafor::rma.uni, a)
  w <- 1 / (v + m$tau2); Xm <- cbind(rep(1, length(y)), X)
  r <- y - as.vector(Xm %*% m$beta); df <- length(y) - ncol(Xm)
  tz <- as.numeric(m$beta) / m$se
  lp <- if (m$test == "z") stats::pnorm(abs(tz), lower.tail = FALSE, log.p = TRUE) else
    stats::pt(abs(tz), df, lower.tail = FALSE, log.p = TRUE)
  out <- list(b = I(u * as.numeric(m$beta)), se = I(u * m$se), lb = I(u * m$ci.lb), ub = I(u * m$ci.ub),
              stat = I(tz), p = I(m$pval),
              log10p = I(sx_l10(lp)), k = m$k, coefs = ncol(Xm), df = df, tau2 = u^2 * m$tau2, se_tau2 = u^2 * m$se.tau2,
              Q = m$QE, Q_df = df, Q_p = stats::pchisq(m$QE, df, lower.tail = FALSE),
              Q_log10p = stats::pchisq(m$QE, df, lower.tail = FALSE, log.p = TRUE) / log(10),
              factor = sum(w * r^2) / df, weights = I(w / sum(w)))
  out$no_spread <- m$test == "knha" && out$factor <= max(1e-20, (1e-14 * max(abs(y)))^2)   # width zero
  if (model != "FE" && is.null(X) && length(y) >= 5) {               # prediction interval: t with k - 2 df
    h <- stats::qt(0.5 + level / 2, length(y) - 2) * sqrt(m$tau2 + m$se^2)
    out$pi <- list(lb = u * as.numeric(m$beta - h), ub = u * as.numeric(m$beta + h))
  }
  if (model == "REML") out$gain <- sx_highest(m$tau2, y, v, Xm)
  if (!is.null(X)) out$vcov <- u^2 * unname(as.matrix(stats::vcov(m)))
  if (!is.null(X)) out$omnibus <- list(stat = as.numeric(m$QM), df1 = m$QMdf[1], df2 = m$QMdf[2], p = m$QMp)
  out
})
sx_mh <- function(d, measure, level) sx_call({                       # Mantel-Haenszel, original counts
  # studies without a contribution were removed (and listed) before; the second drop00 stays FALSE, so that the
  # labelled comparison with all-event studies really contains them
  m <- metafor::rma.mh(measure = measure, ai = d$a, bi = d$n1 - d$a, ci = d$c, di = d$n2 - d$c, add = c(0, 0),
                       to = c("none", "none"), drop00 = c(TRUE, FALSE), level = 100 * level)
  if (!is.finite(m$beta) || !is.finite(m$se)) stop("the Mantel-Haenszel estimate does not exist for these counts")
  w <- if (measure == "RR") d$c * d$n1 / (d$n1 + d$n2) else (d$n1 - d$a) * d$c / (d$n1 + d$n2)
  z <- as.numeric(m$beta) / m$se
  list(b = I(as.numeric(m$beta)), se = I(m$se), lb = I(m$ci.lb), ub = I(m$ci.ub), stat = I(z), p = I(m$pval),
       log10p = I(sx_l10(stats::pnorm(abs(z), lower.tail = FALSE, log.p = TRUE))), k = m$k, coefs = 1L,
       weights = I(w / sum(w)))
})
'''


# ---- code generation -------------------------------------------------------------------------------------------------

def _column(ds: Any, name: str, rows: str = "sx_rows") -> str:
    v = ds.var(name)
    if ds.is_derived(name):
        if v.is_categorical:
            raise MetaRefused("meta.model.invalid", f"set the measurement level of {name} to continuous")
        return f"as.numeric(dat[[{r_str(v.alias)}]][match({rows}, as.integer(rownames(dat)))])"
    return f"as.numeric(sx_raw[[{r_str(v.alias)}]][{rows}])"


def _data_lines(ds: Any, ck: CK.Check) -> list[str]:
    s, rows = ck.synthesis, ck.included

    def col(role: str) -> str:
        return _column(ds, s.columns[role])

    t, c = ("c", "t") if s.swap_arms else ("t", "c")
    L = ["# Imported row numbers of the included studies", f"sx_rows <- c({', '.join(str(r.row) + 'L' for r in rows)})",
         f"sx_level <- {r_num(s.level)}"]
    if s.swap_arms:
        L.append("# The comparison is reversed: intervention and comparator change places")
    if s.kind == "binary":
        L += ["sx_d <- data.frame(row = sx_rows,",
              f"  a = {col('event_' + t)}, n1 = {col('total_' + t)},",
              f"  c = {col('event_' + c)}, n2 = {col('total_' + c)})"]
        if s.totals_are_nonevents:
            L.append("sx_d$n1 <- sx_d$n1 + sx_d$a; sx_d$n2 <- sx_d$n2 + sx_d$c  # the columns hold event-free counts")
        if s.model != "mh":
            add = "0" if not any(r.corrected for r in rows) else \
                f"ifelse(sx_d$row %in% c({', '.join(str(r.row) + 'L' for r in rows if r.corrected)}), 0.5, 0)"
            L += [f"sx_d$add <- {add}  # added to all four cells of a study",
                  f"sx_e <- metafor::escalc(measure = {r_str(s.measure)}, ai = sx_d$a + sx_d$add, "
                  "bi = sx_d$n1 - sx_d$a + sx_d$add,",
                  "  ci = sx_d$c + sx_d$add, di = sx_d$n2 - sx_d$c + sx_d$add, add = 0, to = \"none\")",
                  "sx_d$yi <- as.numeric(sx_e$yi); sx_d$vi <- as.numeric(sx_e$vi)"]
    elif s.kind == "continuous":
        L += ["sx_d <- data.frame(row = sx_rows,",
              f"  m1 = {col('mean_' + t)}, sd1 = {col('sd_' + t)}, n1 = {col('n_' + t)},",
              f"  m2 = {col('mean_' + c)}, sd2 = {col('sd_' + c)}, n2 = {col('n_' + c)})"]
        if s.measure == "MD":
            L += ["sx_e <- metafor::escalc(measure = \"MD\", m1i = sx_d$m1, sd1i = sx_d$sd1, n1i = sx_d$n1,",
                  "  m2i = sx_d$m2, sd2i = sx_d$sd2, n2i = sx_d$n2)",
                  "sx_d$yi <- as.numeric(sx_e$yi); sx_d$vi <- as.numeric(sx_e$vi)"]
        else:
            L += ["# Hedges g with the exact factor J. escalc() takes J from two large log gammas, which loses digits in very",
                  "# large studies; above 1000 df the asymptotic series is accurate (same definition, LS variance)",
                  "sx_f <- sx_d$n1 + sx_d$n2 - 2",
                  "sx_J <- ifelse(sx_f > 1000, 1 - 3 / (4 * sx_f) - 7 / (32 * sx_f^2) - 9 / (128 * sx_f^3),",
                  "  exp(lgamma(sx_f / 2) - log(sx_f / 2) / 2 - lgamma((sx_f - 1) / 2)))",
                  "sx_d$yi <- sx_J * (sx_d$m1 - sx_d$m2) /",
                  "  sqrt(((sx_d$n1 - 1) * sx_d$sd1^2 + (sx_d$n2 - 1) * sx_d$sd2^2) / sx_f)",
                  "sx_d$vi <- 1 / sx_d$n1 + 1 / sx_d$n2 + sx_d$yi^2 / (2 * (sx_d$n1 + sx_d$n2))"]
    else:
        f = "log" if s.scale == "ratio" else ""
        y = f"{f}({col('yi')})"
        if s.uncertainty == "se":
            v = f"({col('se')})^2"
        elif s.uncertainty == "variance":
            v = col("vi")
        else:
            v = f"(({f}({col('ci_high')}) - {f}({col('ci_low')})) / (2 * stats::qnorm({r_num(0.5 + s.ci_level / 2)})))^2"
        L += [f"sx_d <- data.frame(row = sx_rows, yi = {'-' if s.swap_arms else ''}{y},", f"  vi = {v})"]
    return L


def _r_rows(rows: Any) -> str:
    return "c(" + ", ".join(f"{int(r)}L" for r in rows) + ")"


def comparisons(ck: CK.Check) -> list[dict[str, Any]]:
    """The comparison analyses of this definition: requested ones plus those the approved rules always show."""
    s, rows, out = ck.synthesis, ck.included, []
    if s.model != "mh":
        want = set(s.sensitivities) - ({"common"} if s.model == "common" else set())
        if s.model == "random" and s.test in want:
            want.discard(s.test)
        if len(rows) == 2 and s.model == "random":
            want.add("common")
        name = {"DL": f"Random effects, DerSimonian-Laird, {TESTS[s.test]}", "common": "Common effect, normal limits",
                **{t: f"Random effects, REML, {TESTS[t]}" for t in ("knha", "z")}}
        for x in ("DL", "knha", "z", "common"):
            if x in want:
                out.append({"id": x, "name": name[x], "engine": "iv",
                            "method": {"DL": "DL", "common": "FE"}.get(x, "REML"),
                            "test": s.test if x == "DL" else ("z" if x == "common" else x), "rows": None,
                            "reason": "comparison of methods"})
        if any(r.corrected for r in rows):
            out.append({"id": "uncorrected", "name": "Without the corrected studies", "engine": "main", "rows":
                        [r.row for r in rows if not r.corrected], "reason": "0.5 was added to zero cells"})
            if s.measure in ("RR", "OR"):
                out.append({"id": "mh", "name": "Mantel-Haenszel, original counts", "engine": "mh", "rows": None,
                            "reason": "0.5 was added to zero cells"})
    elif s.measure == "RR":
        extra = [r for r in ck.rows if r.state == CK.NO_CONTRIBUTION and r.reason_id == "meta.sparse.double_all"]
        if extra:
            out.append({"id": "mh_double_all", "name": "With studies in which every participant had the event",
                        "engine": "mh", "rows": None, "extra": [r.row for r in extra],
                        "reason": "these studies are left out of the main result"})
    known = {r.row for r in rows}
    for i, x in enumerate(s.exclusion_sets):
        gone = len(set(x.rows) - known)
        out.append({"id": f"set{i + 1}", "name": x.name, "engine": "main", "rows": sorted(known - set(x.rows)),
                    "no_change": not known & set(x.rows), "reason": x.reason + (
                        f" ({gone} of these studies are not in the main analysis anyway)" if gone else "") + (" (decided after seeing results)" if x.post_hoc else "")})
    return out


def _fit_r(s: Synthesis, d: str, method: str | None = None, test: str | None = None, engine: str = "main") -> str:
    if engine == "mh" or (engine == "main" and s.model == "mh"):
        return f"sx_mh({d}, {r_str(s.measure)}, sx_level)"
    m = method or {"random": "REML", "common": "FE"}[s.model]
    return f"sx_iv({d}$yi, {d}$vi, {r_str(m)}, {r_str(test or s.test)}, sx_level)"


def build_body(ds: Any, ck: CK.Check) -> str:
    s, rows, k = ck.synthesis, ck.included, ck.k
    L = ["# ---- StatExplore: meta-analysis (metafor) ----",
         f"# Definition (SHA-256 of its canonical text): {s.model_hash()}",
         "# Row numbers -> study labels"]
    L += [f"#   {r.row} = {json.dumps(r.label, ensure_ascii=False)}" for r in rows]
    L += _data_lines(ds, ck)
    L.append(R_FUNCTIONS.rstrip("\n"))
    L.append("sx_out <- list(rows = I(sx_d$row))")
    if s.model != "mh":
        L.append("sx_out$yi <- I(sx_d$yi); sx_out$vi <- I(sx_d$vi)")
    if k == 1:
        if s.model != "mh":
            L += ["sx_h <- stats::qnorm(0.5 + sx_level / 2) * sqrt(sx_d$vi)",
                  "sx_out$single <- list(b = sx_d$yi, se = sqrt(sx_d$vi), lb = sx_d$yi - sx_h, ub = sx_d$yi + sx_h)"]
    else:
        L += ["", "# Main analysis", f"sx_out$main <- {_fit_r(s, 'sx_d')}"]
        cmp_ = comparisons(ck)
        if cmp_:
            L += ["", "# Comparison analyses", "sx_out$compare <- list()"]
        for c in cmp_:
            d = "sx_d"
            if c.get("extra"):
                x = [r for r in ck.rows if r.row in c["extra"]]
                vals = [r_vec([r.cells[k2] for r in x]) for k2 in BINARY_ROLES]
                L.append(f"sx_x <- rbind(sx_d[, c(\"row\", \"a\", \"n1\", \"c\", \"n2\")], data.frame(row = {_r_rows(c['extra'])}, "
                         f"a = {vals[0]}, n1 = {vals[1]}, c = {vals[2]}, n2 = {vals[3]}))")
                d = "sx_x"
            elif c["rows"] is not None:
                if len(c["rows"]) < 2 or c.get("no_change"):
                    continue
                L.append(f"sx_x <- sx_d[sx_d$row %in% {_r_rows(c['rows'])}, , drop = FALSE]")
                d = "sx_x"
            L.append(f"sx_out$compare[[{r_str(c['id'])}]] <- {_fit_r(s, d, c.get('method'), c.get('test'), c['engine'])}"
                     f"  # {json.dumps(c['name'], ensure_ascii=False)}")
        if s.leave_one_out and k >= 3:
            L += ["", "# Leave-one-out: a complete new fit without each study",
                  "sx_out$loo <- lapply(seq_len(nrow(sx_d)), function(i) { sx_x <- sx_d[-i, , drop = FALSE]",
                  f"  sx_f <- {_fit_r(s, 'sx_x')}; sx_f$weights <- NULL; c(list(row = sx_d$row[i]), sx_f) }})"]
        L += _moderator_lines(ds, ck)
        if s.egger and not ck.egger_withheld:
            L += ["", "# Egger regression: yi/SE on 1/SE; the intercept is the test of small-study effects",
                  "sx_out$egger <- sx_call({ sx_s <- sqrt(sx_d$vi); sx_lm <- stats::lm(I(sx_d$yi / sx_s) ~ I(1 / sx_s))",
                  "  sx_c <- summary(sx_lm)$coefficients; sx_q <- stats::qt(0.5 + sx_level / 2, sx_lm$df.residual)",
                  "  list(b = I(unname(sx_c[, 1])), se = I(unname(sx_c[, 2])), lb = I(unname(sx_c[, 1] - sx_q * sx_c[, 2])),",
                  "    ub = I(unname(sx_c[, 1] + sx_q * sx_c[, 2])), stat = I(unname(sx_c[, 3])), p = I(unname(sx_c[, 4])),",
                  "    df = sx_lm$df.residual) })"]
    L += ["", "sx_out$versions <- list(metafor = as.character(utils::packageVersion(\"metafor\")), r = R.version.string)",
          "sx_result <- sx_out"]
    return "\n".join(L) + "\n"


def _moderator_lines(ds: Any, ck: CK.Check) -> list[str]:
    s, p = ck.synthesis, ck.moderator
    if p.kind == "none" or not p.rows or s.model == "mh":
        return []
    L = ["", "# Studies with a moderator value", f"sx_m <- sx_d[sx_d$row %in% {_r_rows(p.rows)}, , drop = FALSE]"]
    if p.kind == "subgroup":
        g = {r.row: r.moderator for r in ck.included}
        L += [f"sx_m$group <- factor({r_vec([g[r] for r in p.rows])}, levels = {r_vec(list(p.groups))})",
              "sx_out$groups <- lapply(levels(sx_m$group), function(g) { sx_x <- sx_m[sx_m$group == g, , drop = FALSE]",
              "  if (nrow(sx_x) < 2) return(list(k = nrow(sx_x), single = TRUE))",
              f"  sx_f <- {_fit_r(s, 'sx_x')}; sx_f$weights <- NULL; sx_f }})"]
        if p.test:
            L += ["# Joint test of the subgroup difference: one model, one shared tau^2",
                  "sx_X <- stats::model.matrix(~ sx_m$group)[, -1, drop = FALSE]; colnames(sx_X) <- NULL",
                  f"sx_out$regression <- sx_iv(sx_m$yi, sx_m$vi, \"REML\", {r_str(s.test)}, sx_level, sx_X)"]
    elif p.test:
        L += [f"sx_m$x <- {_column(ds, s.columns['moderator'], 'sx_m$row')} - {r_num(s.moderator_center)}",
              f"sx_out$regression <- sx_iv(sx_m$yi, sx_m$vi, \"REML\", {r_str(s.test)}, sx_level, matrix(sx_m$x, ncol = 1))"]
    return L


# ---- reading the answer ----------------------------------------------------------------------------------------------

def _list(x: Any) -> list[Any]:
    return [] if x is None else (x if isinstance(x, list) else [x])


def _fit(raw: Any, ratio: bool, *, mh: bool = False) -> dict[str, Any]:
    """One fit as a record: either numbers, or `withheld` with a refusal. Never both."""
    raw = raw or {}
    warn = [str(w) for w in _list(raw.get("warnings"))]
    notes = [w for w in warn if mh and w.strip() in MH_STUDY_NOTES]
    warn = [w for w in warn if w not in notes]

    def no(rid: str, detail: str = "") -> dict[str, Any]:
        return {"withheld": MetaRefused(rid, detail).as_dict(), "warnings": warn}

    if raw.get("error") or "b" not in raw:
        return no("meta.fit.failed", str(raw.get("error") or "no answer from R"))
    if warn:
        return no("meta.fit.warning", "; ".join(warn))
    vec = {k: _list(raw.get(k)) for k in ("b", "se", "lb", "ub", "stat", "p", "log10p")}
    # a zero SE first: its limits and statistic are not usable either
    if raw.get("no_spread") or any(x is not None and x <= 0 for x in vec["se"]):
        return no("meta.fit.degenerate")
    if any(x is None or not math.isfinite(x) for k in ("b", "se", "lb", "ub") for x in vec[k]):
        return no("meta.fit.failed", "the result is not a finite number")
    if raw.get("gain") is not None and raw["gain"] > 1e-6:
        return no("meta.fit.not_highest", f"log-likelihood higher by {raw['gain']:.3g}")
    f: dict[str, Any] = {**vec, "k": raw.get("k"), "coefs": raw.get("coefs"), "df": raw.get("df"),
                         "study_notes": notes, "weights": _list(raw.get("weights"))}
    if len(vec["b"]) == 1:
        f.update(estimate=vec["b"][0], se_used=vec["se"][0], low=vec["lb"][0], high=vec["ub"][0],
                 estimate_shown=FX.display(vec["b"][0], ratio), low_shown=FX.display(vec["lb"][0], ratio),
                 high_shown=FX.display(vec["ub"][0], ratio))
    if not mh:
        q, df = raw.get("Q"), raw.get("Q_df")
        t2 = raw.get("tau2")
        factor = raw.get("factor")
        f.update(tau2=t2, tau=math.sqrt(t2) if t2 is not None else None, se_tau2=raw.get("se_tau2"), Q=q, Q_df=df,
                 Q_p=raw.get("Q_p"), Q_log10p=raw.get("Q_log10p"),
                 I2=(100 * max(0.0, 1 - df / q) if q else 0.0) if q is not None and df else None,
                 H=math.sqrt(max(1.0, q / df)) if q is not None and df else None,
                 factor=factor, floor_used=factor is not None and factor < 1)
    p = raw.get("pi")
    f["prediction"] = {"low": p["lb"], "high": p["ub"], "df": raw["k"] - 2, "low_shown": FX.display(p["lb"], ratio),
                       "high_shown": FX.display(p["ub"], ratio)} if p else None
    if raw.get("omnibus"):
        f["omnibus"] = dict(raw["omnibus"])
        f["vcov"] = raw.get("vcov")
    return f


def _agree(a: Any, b: Any, scale: float = 0.0) -> bool:
    return a is not None and b is not None and abs(a - b) <= MATCH_TOL * max(scale, abs(b))


def contract_base(ds: Any, ck: CK.Check) -> dict[str, Any]:
    from ..sem.binding import data_identity

    s = ck.synthesis
    z = FX.z_value(s.level)
    studies = []
    for r in ck.rows:
        se = r.se if r.vi else None
        lo, hi = (r.yi - z * se, r.yi + z * se) if se and r.yi is not None else (None, None)
        studies.append({**r.to_dict(), "se": se, "low": lo, "high": hi, "shown": FX.display(r.yi, s.is_ratio),
                        "low_shown": FX.display(lo, s.is_ratio), "high_shown": FX.display(hi, s.is_ratio), "weight": None,
                        "weight_raw": None})
    return {"schema": RESULT_SCHEMA, "state": "not_run", "synthesis": s.to_dict(), "model_hash": s.model_hash(),
            "engine_pin": ENGINE_PIN, "data_identity": data_identity(ds), "input_digest": ck.input_digest(), "counts": dict(ck.counts),
            "issues": [i.to_dict() for i in ck.issues], "studies": studies, "ratio": s.is_ratio, "null": s.null,
            "level": s.level, "main": None, "single": None, "prediction": None, "compare": [], "leave_one_out": None,
            "moderator": ck.moderator.to_dict(), "groups": [], "regression": None, "egger": None}


def _not_run(ds: Any, syn: Synthesis, title: str, ref: MetaRefused, ck: CK.Check | None) -> AnalysisResult:
    res = AnalysisResult(kind=KIND, title=title, engine=EngineInfo("R", "not run"), script="",
                         inputs={"analysis": KIND, "synthesis": syn.to_dict()}, status=Status.INVALID, messages=[ref.text()])
    c = contract_base(ds, ck) if ck else {"schema": RESULT_SCHEMA, "synthesis": syn.to_dict(),
                                          "model_hash": syn.model_hash()}
    c.update(state="refused", refusal=ref.as_dict())
    res.values.update(meta=c, refusal=ref.as_dict())
    return res


def timeout_for(ck: CK.Check) -> float:
    """Seconds R may need. One fit of 1,000 studies takes 2 to 16 s, depending on the load, and the time grows a little
    faster than k squared."""
    k, s = ck.k, ck.synthesis
    one = 0.05 + 7.0 * (k / 1000) ** 2.2
    fits = 6 + len(s.exclusion_sets) + len(s.sensitivities) + len(ck.moderator.groups) + (
        k if s.leave_one_out else 0)
    return max(120.0, 60 + 4 * fits * one)


def title_of(s: Synthesis) -> str:
    from .model import MEASURE_NAMES, MODELS

    what = s.question.get("outcome", "").strip()
    return f"Meta-analysis: {MEASURE_NAMES[s.measure]}, {MODELS[s.model]}" + (f" - {what}" if what else "")


def fit(session: Any, ds: Any, syn: Synthesis, *, title: str | None = None) -> tuple[AnalysisResult, dict[str, bytes]]:
    """Check and run. Findings that block return an INVALID result without starting R."""
    title = title or title_of(syn)
    try:
        ck = CK.run(ds, syn)
    except MetaRefused as e:
        return _not_run(ds, syn, title, e, None), {}
    if ck.blocked:
        b = ck.blockers()[0]
        return _not_run(ds, syn, title, MetaRefused(b.rid, b.detail, rows=list(b.rows)), ck), {}
    if ck.k == 1 and not ck.included[0].vi:             # Mantel-Haenszel, one study with a zero cell
        return _not_run(ds, syn, title, MetaRefused("meta.mh.not_estimable"), ck), {}
    try:
        if ck.k == 1 and syn.model == "mh":             # the study's own interval, original counts
            ck.synthesis = syn.with_(model="common")
        body = build_body(ds, ck)
    except MetaRefused as e:
        return _not_run(ds, syn, title, e, ck), {}
    finally:
        ck.synthesis = syn
    from ..sem.engine import input_check

    body = input_check(session, ds).replace("this SEM result", "this result") + body
    inputs = {"analysis": KIND, "synthesis": syn.to_dict(), "model_hash": syn.model_hash()}
    result, raw = session.run(ds, kind=KIND, title=title, body=body, packages=PACKAGES, inputs=inputs,
                              timeout=timeout_for(ck))
    c = contract_base(ds, ck)
    result.values["meta"] = c
    c["engine"] = {"R": result.engine.version, "packages": dict(result.engine.packages)}
    result.missing_data = "included studies only; every other row is listed with its reason"
    result.n_used = ck.k
    if raw is None:
        _withhold(result, c, MetaRefused("meta.fit.failed", "R stopped with an error"))
        return result, {}
    read_answer(result, c, ck, raw)
    from .report import tables

    result.tables = tables(c)
    return result, {}


def _withhold(result: AnalysisResult, c: dict[str, Any], ref: MetaRefused) -> None:
    c.update(state="withheld", refusal=ref.as_dict())
    result.status = Status.FAILED
    result.values["refusal"] = ref.as_dict()
    result.messages.insert(0, ref.text())


def read_answer(result: AnalysisResult, c: dict[str, Any], ck: CK.Check, raw: dict[str, Any]) -> None:
    s, inc = ck.synthesis, ck.included
    ratio, by_row = s.is_ratio, {x["row"]: x for x in c["studies"]}
    c["versions"] = raw.get("versions")
    stray = [m for m in result.messages if m.startswith("R warning")]      # outside a recorded fit, e.g. escalc
    if stray:
        return _withhold(result, c, MetaRefused("meta.fit.warning", "; ".join(stray)))
    ok = [int(r) for r in _list(raw.get("rows"))] == [r.row for r in inc]
    if ok and "yi" in raw:
        ok = all(_agree(y, r.yi, r.se) and _agree(v, r.vi) for y, v, r in zip(_list(raw["yi"]), _list(raw["vi"]), inc))
    if not ok:
        return _withhold(result, c, MetaRefused("meta.fit.mismatch"))
    if ck.k == 1:
        x = raw.get("single") or {}
        c["single"] = {"row": inc[0].row, "estimate": x.get("b"), "se_used": x.get("se"), "low": x.get("lb"),
                       "high": x.get("ub"), "estimate_shown": FX.display(x.get("b"), ratio),
                       "low_shown": FX.display(x.get("lb"), ratio), "high_shown": FX.display(x.get("ub"), ratio)}
        c["state"] = "single"
        result.status = Status.WARNING
        from .report import warnings_of

        result.messages += ["One study: its own estimate and interval are shown. Nothing was pooled.", *warnings_of(c)]
        return None
    mh = s.model == "mh"
    main = _fit(raw.get("main"), ratio, mh=mh)
    c["main"] = main
    if main.get("withheld"):
        w = main["withheld"]
        return _withhold(result, c, MetaRefused(w["id"], w["detail"]))
    if main["k"] != ck.k or len(main["weights"]) != ck.k:
        return _withhold(result, c, MetaRefused("meta.fit.mismatch", "number of studies"))
    if mh:
        raw_w = [r.cells["event_c"] * r.cells["total_t"] / (r.cells["total_t"] + r.cells["total_c"]) if s.measure == "RR"
                 else (r.cells["total_t"] - r.cells["event_t"]) * r.cells["event_c"]
                 / (r.cells["total_t"] + r.cells["total_c"]) for r in inc]
    else:
        raw_w = [1 / (r.vi + main["tau2"]) for r in inc]
    total = math.fsum(raw_w)
    for r, w, x in zip(inc, main["weights"], raw_w):
        if not _agree(w, x / total):
            return _withhold(result, c, MetaRefused("meta.fit.mismatch", "study weights"))
        by_row[r.row].update(weight=w, weight_raw=x)
    c["state"] = "fitted"
    c["prediction"] = _prediction(s, ck, main)
    out = raw.get("compare") or {}
    for d in comparisons(ck):
        f = _fit(out[d["id"]], ratio, mh=d["engine"] == "mh" or (d["engine"] == "main" and mh)) if d["id"] in out else \
            {
            "withheld": MetaRefused("meta.set.no_change" if d.get("no_change") else "meta.fit.one_study").as_dict(),
            "warnings": []}
        f.pop("weights", None)
        c["compare"].append({k: d.get(k) for k in ("id", "name", "reason", "rows", "extra")} | {"fit": f})
    c["leave_one_out"] = _loo(raw, s, ck, ratio, mh)
    if ck.moderator.kind == "subgroup" and raw.get("groups"):
        for g, x in zip(ck.moderator.groups, raw["groups"]):
            own = [r for r in inc if r.moderator == g]
            f = {"single": own[0].row} if x.get("single") else _fit(x, ratio)
            f.pop("weights", None)
            c["groups"].append({"group": g, "k": len(own), "rows": [r.row for r in own], "fit": f})
    if raw.get("regression"):
        c["regression"] = _fit(raw["regression"], False)
        c["regression"].pop("weights", None)
    if s.egger:
        if ck.egger_withheld:
            c["egger"] = {"withheld": ck.egger_withheld[0].to_dict()}
        else:
            e = raw.get("egger") or {}
            bad = e.get("error") or "; ".join(_list(e.get("warnings")))
            c["egger"] = {"withheld": MetaRefused("meta.fit.failed", bad).as_dict()} if bad or "b" not in e else \
                {k: _list(e[k]) for k in ("b", "se", "lb", "ub", "stat", "p")} | {"df": e["df"]}
    from .report import warnings_of

    result.messages += warnings_of(c)
    if result.status is Status.OK and warnings_of(c):
        result.status = Status.WARNING
    return None


def _prediction(s: Synthesis, ck: CK.Check, main: dict[str, Any]) -> dict[str, Any]:
    if not main["prediction"]:
        why = "no random-effects model" if s.model != "random" else f"{ck.k} studies"
        return {"withheld": MetaRefused("meta.pi.unavailable", why).as_dict()}
    return dict(main["prediction"])


def _loo(raw: dict[str, Any], s: Synthesis, ck: CK.Check, ratio: bool, mh: bool) -> dict[str, Any] | None:
    if not s.leave_one_out:
        return None
    if ck.k < 3:
        return {"withheld": MetaRefused("meta.fit.loo_small").as_dict()}
    fits = []
    for r, x in zip(ck.included, _list(raw.get("loo"))):
        if int(x.get("row", -1)) != r.row:
            return {"withheld": MetaRefused("meta.fit.mismatch", "leave-one-out order").as_dict()}
        fits.append({"row": r.row, "label": r.label, "fit": _fit(x, ratio, mh=mh)})
    if len(fits) != ck.k:
        return {"withheld": MetaRefused("meta.fit.failed", "leave-one-out is incomplete").as_dict()}
    return {"fits": fits}
