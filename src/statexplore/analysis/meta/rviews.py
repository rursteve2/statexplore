"""The five R views of a meta-analysis (export.code_views).

* complete       the recorded code of the result with the study numbers written into it: one file, no path, no other data.
                 It is rebuilt from the contract and compared with the recorded script; if they differ, there is no view.
* educational    short metafor code for the main result, with a check against the stored numbers (1e-6).
* visualization  the complete code, then forest, funnel and bubble plot from the same fit.
* sensitivity    the complete code, then one table of all selected new fits, a failed one included.
* design         not available: this is not a planning calculation.

A result without numbers has no code. User text appears only in R strings and in one-line comments. All package functions
are called as metafor::..., so the package is never attached (attaching it in an interactive session asks CRAN for its
version).
"""
from __future__ import annotations

import re
from typing import Any

from ...rbridge.codegen import r_num, r_str, r_vec
from . import check as CK
from . import engine as E
from .model import CONTINUOUS_ROLES, ENGINE_PIN, MEASURE_NAMES, MODELS, Synthesis

MARKER = "# ---- StatExplore: meta-analysis (metafor) ----"
EDU_MAX = 200
_HASH = re.compile(r"^(# Definition \(SHA-256 of its canonical text\): )\S+$", re.M)
_COL = re.compile(r'as\.numeric\((?:sx_raw\[\["[^"]+"\]\]\[[^\]]+\]'
                  r'|dat\[\["[^"]+"\]\]\[match\([^,]+, as\.integer\(rownames\(dat\)\)\)\])\)')


# ---- the recorded code from the contract -----------------------------------------------------------------------------

class _Columns:
    """Stands for the dataset: each role is its own column name."""

    class _V:
        is_categorical = False

        def __init__(self, alias: str):
            self.alias = alias

    def var(self, name: str) -> "_Columns._V":
        return self._V(name)

    def is_derived(self, _name: str) -> bool:
        return False


def _check(c: dict[str, Any]) -> CK.Check:
    syn = Synthesis.from_dict(c["synthesis"])
    syn = syn.with_(columns={r: r for r in syn.columns})
    names = CK.Row.__dataclass_fields__
    rows = [CK.Row(**{k: v for k, v in x.items() if k in names}) for x in c["studies"]]
    m = c["moderator"]
    plan = CK.ModeratorPlan(m["kind"], tuple(m["rows"]), tuple(m["left_out"]), tuple(m["groups"]), dict(m["group_k"]),
                            m["needed"], m["test"])
    inc = [r for r in rows if r.state == CK.INCLUDED]
    return CK.Check(syn, rows, [], dict(c["counts"]), plan, CK.egger_rules(inc, syn))


def body(c: dict[str, Any]) -> str:
    """The analysis code of the engine for this contract; columns are named by their role."""
    ck = _check(c)
    if ck.k == 1 and ck.synthesis.model == "mh":                  # as engine.fit: the study's own interval
        ck.synthesis = ck.synthesis.with_(model="common")
    return _HASH.sub(lambda m: m.group(1) + c["model_hash"], E.build_body(_Columns(), ck))


def _same_code(result: Any) -> bool:
    """Is the rebuilt code, apart from the column names, exactly the code that ran?"""
    recorded = (result.script or "").partition(MARKER)
    if not recorded[1]:
        return False
    rebuilt = body(result.values["meta"])
    return _COL.sub("COLUMN", MARKER + recorded[2]).strip() == _COL.sub("COLUMN", rebuilt).strip()


def _used_roles(s: Synthesis) -> list[str]:
    out = [r for r in s.required_roles() if r != "study"]
    return out + (["moderator"] if s.moderator_type == "continuous" else [])


def _head(c: dict[str, Any], what: str) -> list[str]:
    from ...teaching_library.examples_meta import INVENTED, is_example_result

    s, v = c["synthesis"], c.get("versions") or {}
    L = [f"# Meta-analysis: {MEASURE_NAMES[s['measure']]}, {MODELS[s['model']]}", f"# {what}"]
    if is_example_result(c):
        L.append(f"# {INVENTED}")
    return L + [f"# Calculated with {v.get('r', 'R')}, metafor {v.get('metafor', '')}. The code uses no network and "
                "installs nothing.",
                'if (!requireNamespace("metafor", quietly = TRUE)) stop("This code needs the R package metafor.", '
                "call. = FALSE)"]


def complete_text(c: dict[str, Any]) -> str:
    """One self-contained script from a (redacted) contract."""
    from ...export.exporters import wrap_script

    ck = _check(c)
    inc = ck.included
    cols = [f"row = {E._r_rows(r.row for r in inc)}", f"study = {r_vec([r.label for r in inc])}"]
    for role in _used_roles(ck.synthesis):
        cols.append(f"{role} = c(" + ", ".join(r_num(r.moderator if role == "moderator" else r.raw[role]) for r in inc) + ")")
    L = _head(c, "Complete code. It holds the study numbers; no other file is needed.")
    L += ["", "# The included studies as entered (row = row of the imported table)", "sx_in <- data.frame("]
    L += [f"  {x}," for x in cols] + ["  stringsAsFactors = FALSE)",
          "sx_raw <- sx_in[match(seq_len(max(sx_in$row)), sx_in$row), , drop = FALSE]", "", body(c).rstrip("\n"), "",
          "# ---- Main numbers with 17 significant digits; ratios are on the log scale ----",
          "sx_17 <- function(x) paste(sprintf(\"%.17g\", as.numeric(x)), collapse = \" \")",
          "sx_res <- if (is.null(sx_out$main)) sx_out$single else sx_out$main",
          "cat(\"estimate, lower, upper:\", sx_17(c(sx_res$b, sx_res$lb, sx_res$ub)), \"\\n\")",
          "if (!is.null(sx_res$tau2)) cat(\"tau2:\", sx_17(sx_res$tau2), \"\\n\")",
          "if (!is.null(sx_res$Q)) cat(\"I2 from Q, in percent:\", sx_17(if (sx_res$Q > 0) 100 * max(0, 1 - sx_res$Q_df / sx_res$Q) "
          "else 0), \"\\n\")"]
    return wrap_script("\n".join(L) + "\n")


# ---- visualization ---------------------------------------------------------------------------------------------------

_PLOTS = r'''
# ---- Plots from the fit above: one PDF, 40 studies per page ----
sx_z <- stats::qnorm(0.5 + sx_level / 2)
sx_p <- data.frame(study = sx_in$study[match(sx_d$row, sx_in$row)], yi = sx_yi, se = sqrt(sx_vi), stringsAsFactors = FALSE)
sx_p$lo <- sx_p$yi - sx_z * sx_p$se; sx_p$hi <- sx_p$yi + sx_z * sx_p$se
sx_w <- if (is.null(sx_out$main$weights)) rep(1, nrow(sx_p)) else as.numeric(sx_out$main$weights)
sx_pi <- if (is.null(sx_out$main$pi)) NULL else c(sx_out$main$pi$lb, sx_out$main$pi$ub)
sx_txt <- function(x) if (sx_ratio) formatC(exp(x), digits = 2, format = "f") else formatC(x, digits = 3, format = "g")
sx_axis <- function(side, lim) {
  if (sx_ratio) { t <- grDevices::axisTicks(lim / log(10), log = TRUE, nint = 5); graphics::axis(side, at = log(t), labels = t) }
  else graphics::axis(side)
}
sx_all <- c(sx_p$lo, sx_p$hi, sx_res$lb, sx_res$ub, sx_pi, 0)
sx_lim <- range(pmin(pmax(sx_all[is.finite(sx_all)], -20), 20))
if (!sx_ratio) sx_lim <- range(sx_all[is.finite(sx_all)])
sx_lim <- sx_lim + c(-0.04, 0.04) * diff(sx_lim)
if (capabilities("cairo")) grDevices::cairo_pdf("meta_plots.pdf", width = 10, height = 11, onefile = TRUE) else
  grDevices::pdf("meta_plots.pdf", width = 10, height = 11, onefile = TRUE)
sx_pages <- split(seq_len(nrow(sx_p)), (seq_len(nrow(sx_p)) - 1) %/% 40)
for (sx_i in seq_along(sx_pages)) {
  s <- sx_p[sx_pages[[sx_i]], ]; w <- sx_w[sx_pages[[sx_i]]]; n <- nrow(s); last <- sx_i == length(sx_pages)
  graphics::par(mar = c(5, 16, 3, 10)); graphics::plot.new(); graphics::plot.window(sx_lim, c(-1.5, n + 0.5))
  sx_axis(1, sx_lim); graphics::title(xlab = sx_label, main = sprintf("Forest plot, page %d of %d", sx_i, length(sx_pages)))
  graphics::segments(0, -1.5, 0, n + 0.5, lty = 2)
  y <- n:1; ok <- is.finite(s$lo) & is.finite(s$hi)
  a <- pmax(s$lo, sx_lim[1]); b <- pmin(s$hi, sx_lim[2])
  graphics::segments(a[ok], y[ok], b[ok], y[ok])
  cut <- ok & s$lo < sx_lim[1]; if (any(cut)) graphics::text(sx_lim[1], y[cut], "<", xpd = NA)
  cut <- ok & s$hi > sx_lim[2]; if (any(cut)) graphics::text(sx_lim[2], y[cut], ">", xpd = NA)
  graphics::points(s$yi[ok], y[ok], pch = 15, cex = 2 * sqrt(w[ok] / max(sx_w)))      # area = weight
  graphics::mtext(ifelse(nchar(s$study) > 34, paste0(substr(s$study, 1, 33), "~"), s$study), 2, at = y, las = 1, line = 1, cex = 0.8)
  graphics::mtext(ifelse(ok, paste0(sx_txt(s$yi), " [", sx_txt(s$lo), ", ", sx_txt(s$hi), "]"), "no own interval"), 4,
                  at = y, las = 1, line = 0.5, cex = 0.8)
  if (last) {
    graphics::polygon(c(sx_res$lb, sx_res$b, sx_res$ub, sx_res$b), c(0, 0.3, 0, -0.3), col = "grey30")
    graphics::mtext("Pooled", 2, at = 0, las = 1, line = 1, font = 2, cex = 0.8)
    graphics::mtext(paste0(sx_txt(sx_res$b), " [", sx_txt(sx_res$lb), ", ", sx_txt(sx_res$ub), "]"), 4, at = 0, las = 1, line = 0.5,
                    font = 2, cex = 0.8)
    if (!is.null(sx_pi)) {
      graphics::arrows(sx_pi[1], -1, sx_pi[2], -1, angle = 90, code = 3, length = 0.05, lwd = 2)
      graphics::mtext("Prediction interval", 2, at = -1, las = 1, line = 1, cex = 0.8)
      graphics::mtext(paste0("[", sx_txt(sx_pi[1]), ", ", sx_txt(sx_pi[2]), "]"), 4, at = -1, las = 1, line = 0.5, cex = 0.8)
    }
  }
}
ok <- is.finite(sx_p$yi) & is.finite(sx_p$se); top <- max(sx_p$se[ok]) * 1.05
graphics::par(mar = c(5, 5, 3, 2)); graphics::plot.new()
sx_fx <- range(sx_p$yi[ok], sx_res$b + c(-1, 1) * sx_z * top); graphics::plot.window(sx_fx, c(top, 0))
sx_axis(1, sx_fx); graphics::axis(2, las = 1); graphics::box()
graphics::title(xlab = sx_label, ylab = "Standard error", main = "Funnel plot. Center: pooled estimate. Limits without tau^2")
graphics::segments(sx_res$b, 0, sx_res$b, top); graphics::lines(sx_res$b + sx_z * c(-top, 0, top), c(top, 0, top), lty = 2)
graphics::points(sx_p$yi[ok], sx_p$se[ok], pch = 19)
'''
_BUBBLE = r'''
sx_x <- range(sx_m$x); graphics::plot(sx_m$x, sx_m$yi, cex = 2 * sqrt(sx_m$vi)^-1 / max(sqrt(sx_m$vi)^-1), pch = 1, xlab = sx_xlab,
  ylab = "Effect on the analysis scale", main = "Meta-regression: larger circles are more precise studies")
graphics::lines(sx_x, sx_out$regression$b[1] + sx_out$regression$b[2] * sx_x)
'''


def visualization_text(c: dict[str, Any]) -> str:
    s = c["synthesis"]
    pre = [f"sx_ratio <- {'TRUE' if c['ratio'] else 'FALSE'}",
           f"sx_label <- {r_str(MEASURE_NAMES[s['measure']][0].upper() + MEASURE_NAMES[s['measure']][1:])}"]
    if s["model"] == "mh":
        pre += ["# Each study's own estimate; a study with a zero cell has none",
                f"sx_e <- suppressWarnings(metafor::escalc(measure = {r_str(s['measure'])}, ai = sx_d$a, n1i = sx_d$n1, ci = sx_d$c, n2i = sx_d$n2,",
                "  add = 0, to = \"none\"))", "sx_yi <- as.numeric(sx_e$yi); sx_vi <- as.numeric(sx_e$vi)",
                "sx_yi[!is.finite(sx_yi) | !is.finite(sx_vi) | sx_vi <= 0] <- NA; sx_vi[is.na(sx_yi)] <- NA"]
    else:
        pre.append("sx_yi <- sx_d$yi; sx_vi <- sx_d$vi")
    r = c.get("regression")
    out = "\n" + "\n".join(pre) + _PLOTS
    if s["moderator_type"] == "continuous" and r and "withheld" not in r:
        out += f"sx_xlab <- {r_str(s['columns']['moderator'])}" + _BUBBLE
    return complete_text(c).rstrip("\n") + "\n" + out + "invisible(grDevices::dev.off())\ncat(\"Written: meta_plots.pdf\\n\")\n"


# ---- sensitivity -----------------------------------------------------------------------------------------------------

_SENS = r'''
# ---- All selected new fits. Estimates are on the analysis scale (log for ratios) ----
sx_line <- function(name, row, f) {
  why <- if (!is.null(f$error)) f$error else if (length(f$warnings) && !all(trimws(f$warnings) %in% sx_known)) paste(f$warnings, collapse = "; ") else
    if (is.null(f$b) || any(!is.finite(c(f$b, f$se, f$lb, f$ub))) || isTRUE(f$no_spread) || any(f$se <= 0)) "no usable result" else
    if (!is.null(f$gain) && f$gain > 1e-6) "another between-study variance fits better" else ""
  g <- function(x) if (nzchar(why) || is.null(x)) NA_real_ else as.numeric(x)
  data.frame(analysis = name, row_left_out = row, k = g(f$k), estimate = g(f$b), lower = g(f$lb), upper = g(f$ub), tau2 = g(f$tau2),
             problem = why, stringsAsFactors = FALSE)
}
'''


def sensitivity_text(c: dict[str, Any]) -> str:
    L = [_SENS.rstrip("\n"), f"sx_known <- {r_vec(E.MH_STUDY_NOTES)}", "sx_table <- list(sx_line(\"Main result\", NA, sx_out$main))"]
    for x in c["compare"]:
        why = (x["fit"].get("withheld") or {})
        if why.get("id") in ("meta.fit.one_study", "meta.set.no_change"):          # not fitted, so not in the code
            L.append(f"sx_table[[length(sx_table) + 1]] <- sx_line({r_str(x['name'])}, NA, list(error = {r_str(why['reason'])}))")
        else:
            L.append(f"sx_table[[length(sx_table) + 1]] <- sx_line({r_str(x['name'])}, NA, sx_out$compare[[{r_str(x['id'])}]])")
    if (c.get("leave_one_out") or {}).get("fits"):
        L += ["for (sx_f in sx_out$loo) sx_table[[length(sx_table) + 1]] <-",
              "  sx_line(paste(\"Without\", sx_in$study[match(sx_f$row, sx_in$row)]), sx_f$row, sx_f)"]
    L += ["sx_table <- do.call(rbind, sx_table)", "sx_old <- options(width = 200)", "print(sx_table, digits = 8, row.names = FALSE)", "options(sx_old)"]
    return complete_text(c).rstrip("\n") + "\n" + "\n".join(L) + "\n"


# ---- educational -----------------------------------------------------------------------------------------------------

def _nums(vals: Any) -> str:
    return "c(" + ", ".join(str(int(v)) if float(v).is_integer() and abs(v) < 1e15 else r_num(v) for v in vals) + ")"


def educational(c: dict[str, Any]) -> tuple[str, str]:
    """(code, reason): exactly one of them is empty."""
    from ...export.exporters import wrap_script

    s, ck = c["synthesis"], _check(c)
    inc = ck.included
    if len(inc) > EDU_MAX:
        return "", f"the short code lists every study; it is written for up to {EDU_MAX} studies. Use the complete code"
    if s["measure"] == "SMD" and any(r.cells["n_t"] + r.cells["n_c"] > 1e8 for r in inc):
        return "", "with such large studies the package function for Hedges g is not accurate enough. Use the complete code"
    m, ratio, single = s["measure"], c["ratio"], c["state"] == "single"
    if single and any(not r.vi for r in inc):
        return "", "this study has no interval of its own"
    lev = r_num(s["level"])
    L = _head(c, "Short code for the main result, for reading and learning.") + [""]
    cells = [r.cells for r in inc]
    names = [f"  study = {r_vec([r.label for r in inc])},"]
    if s["kind"] == "binary":
        cols = {"events_t": "event_t", "total_t": "total_t", "events_c": "event_c", "total_c": "total_c"}
        add = any(r.corrected for r in inc) and s["model"] != "mh"
        L += ["# t = intervention, c = comparison", "studies <- data.frame(", *names,
              *[f"  {a} = {_nums(x[b] for x in cells)}," for a, b in cols.items()]]
        if add:
            L.append(f"  add = {_nums(0.5 if r.corrected else 0 for r in inc)},   # 0.5 for studies with a zero cell (your choice)")
        L[-1] = re.sub(r",(\s+#.*)?$", lambda x: ")" + (x.group(1) or ""), L[-1])
        p = " + add" if add else ""
        four = [f"ai = events_t{p}, bi = total_t - events_t{p},", f"  ci = events_c{p}, di = total_c - events_c{p}, data = studies"]
        if s["model"] != "mh" or single:
            L += ["", f"# One {MEASURE_NAMES[m]} per study" + (", on the log scale" if ratio else ""),
                  f"studies <- metafor::escalc(measure = {r_str(m)}, {four[0]}", f"{four[1]}, add = 0, to = \"none\")"]
    elif s["kind"] == "continuous":
        L += ["# t = intervention, c = comparison", "studies <- data.frame(", *names,
              *[f"  {r} = {_nums(x[r] for x in cells)}," for r in CONTINUOUS_ROLES]]
        L[-1] = L[-1][:-1] + ")"
        L += ["", f"# One {MEASURE_NAMES[m]} per study", f"studies <- metafor::escalc(measure = {r_str(m)}, vtype = \"LS\",",
              "  m1i = mean_t, sd1i = sd_t, n1i = n_t, m2i = mean_c, sd2i = sd_c, n2i = n_c, data = studies)"]
    else:
        L += ["# Published effects" + (" on the log scale" if ratio else "") + ": yi = estimate, vi = variance (SE squared)",
              "studies <- data.frame(", *names, f"  yi = c({', '.join(r_num(r.yi) for r in inc)}),",
              f"  vi = c({', '.join(r_num(r.vi) for r in inc)}))"]
    rec = c["single"] if single else c["main"]
    want = [rec["estimate"], rec["low"], rec["high"]]
    if single:
        L += ["", "# One study: nothing is pooled. Its interval uses normal limits", f"half <- qnorm(0.5 + {lev} / 2) * sqrt(studies$vi)",
              "result <- c(estimate = studies$yi[1], lower = studies$yi[1] - half, upper = studies$yi[1] + half)"]
    elif s["model"] == "mh":
        L += ["", "# Mantel-Haenszel: pools the counts of all studies",
              f"fit <- metafor::rma.mh(measure = {r_str(m)}, {four[0]}", f"{four[1]},",
              f"  add = c(0, 0), to = c(\"none\", \"none\"), drop00 = c(TRUE, FALSE), level = 100 * {lev})"]
    else:
        how = {"random": "REML", "common": "FE"}[s["model"]]
        test = f", test = {r_str(s['test'])}" if s["model"] == "random" else ""
        opts = f"method = {r_str(how)}{test}, level = 100 * {lev},\n  control = list(threshold = 1e-10, maxiter = 2000))"
        L += ["", "# Random effects: REML for the between-study variance" + {
            "adhoc": ", modified Knapp-Hartung interval", "knha": ", plain Knapp-Hartung interval", "z": ", normal limits"}[s["test"]]
              if s["model"] == "random" else "# Common effect: inverse-variance weights", f"fit <- metafor::rma(yi, vi, data = studies, {opts}"]
    if not single:
        L.append("result <- c(estimate = as.numeric(fit$beta), lower = fit$ci.lb, upper = fit$ci.ub)")
    L.append("print(exp(result))   # back to the ratio" if ratio else "print(result)")
    if not single and s["model"] != "mh":
        L += ["", "# I2 from Q. The package prints another I2, based on tau2",
              "Q <- fit$QE; cat(\"I2 from Q (percent):\", if (Q > 0) 100 * max(0, 1 - (fit$k - 1) / Q) else 0, \"\\n\")"]
        if s["model"] == "random":
            want.append(rec["tau2"])
            L += ["cat(\"tau2:\", fit$tau2, \"\\n\"); result <- c(result, tau2 = fit$tau2)"]
        if (c.get("prediction") or {}).get("low") is not None:
            want += [c["prediction"]["low"], c["prediction"]["high"]]
            L += ["", "# Prediction interval for the true effect of a new, similar study: t with k - 2 degrees of freedom",
                  f"half <- qt(0.5 + {lev} / 2, fit$k - 2) * sqrt(fit$tau2 + fit$se^2)",
                  "prediction <- c(lower = as.numeric(fit$beta) - half, upper = as.numeric(fit$beta) + half)",
                  "print(exp(prediction))" if ratio else "print(prediction)", "result <- c(result, prediction)"]
        r = c.get("regression")
        if r and "withheld" not in r:
            by = {x.row: x.moderator for x in inc}
            if s["moderator_type"] == "subgroup":
                g = c["moderator"]["groups"]
                L += ["", "# Test of the subgroup difference: one model with one shared tau2",
                      f"studies$group <- factor({r_vec([by[x.row] if by[x.row] is not None else '' for x in inc])},",
                      f"  levels = {r_vec(g)})", "with_group <- studies[!is.na(studies$group), ]"]
                mods = "~ group"
            else:
                L += ["", "# Meta-regression", f"studies$x <- c({', '.join(r_num(by[x.row]) for x in inc)}) - {r_num(s['moderator_center'])}",
                      "with_group <- studies[!is.na(studies$x), ]"]
                mods = "~ x"
            L += [f"fit_mod <- metafor::rma(yi, vi, mods = {mods}, data = with_group, {opts}",
                  "print(c(statistic = as.numeric(fit_mod$QM), p = as.numeric(fit_mod$QMp)))",
                  "result <- c(result, as.numeric(fit_mod$beta), fit_mod$QM)"]
            want += [*r["b"], r["omnibus"]["stat"]]
        e = c.get("egger")
        if e and "withheld" not in e:
            L += ["", "# Egger regression: the intercept is the test of asymmetry",
                  "egger <- summary(lm(I(yi / sqrt(vi)) ~ I(1 / sqrt(vi)), data = studies))$coefficients",
                  "print(egger)", "result <- c(result, egger[, 1])"]
            want += e["b"]
    L += ["", "# Compare with the stored result (limit 1e-6)", f"stored <- c({', '.join(r_num(x) for x in want)})",
          "stopifnot(\"differs from the stored result\" = all(abs(result - stored) <= 1e-6 * pmax(1, abs(stored))))",
          "cat(\"Agrees with the stored result.\\n\")"]
    code = wrap_script("\n".join(L) + "\n")
    from ...export.edu_code_routes.static import check as static_check

    bad = static_check(code)
    return ("", "the code did not pass the safety check (" + "; ".join(bad) + ")") if bad else (code, "")


EXPLAIN = (("metafor::escalc", "Calculates one effect and its variance per study."),
           ("metafor::rma", "Fits the model. REML estimates the variance between studies."),
           ("metafor::rma.mh", "Pools the counts of all studies without a correction."),
           ("control", "A stricter stopping rule, as in the program."), ("stored", "The numbers saved with the result."))


# ---- the views -------------------------------------------------------------------------------------------------------

def _no_numbers(c: dict[str, Any]) -> str:
    ref = c.get("refusal") or {}
    return ("the analysis was not run" if c.get("state") == "refused" else "the result is withheld") + ". " + \
        str(ref.get("reason", "")) + (f": {ref['detail']}" if ref.get("detail") else "")


def prepare(result: Any, project: Any = None, fields: Any = None) -> tuple[dict[str, Any], str]:
    """(contract with the selected fields only, why there is no code or "")."""
    from ...export import meta_fields as MF

    c = (getattr(result, "values", None) or {}).get("meta") or {}
    if "synthesis" not in c:
        return {}, "not a meta-analysis result"
    red = MF.redact(c, MF.fields_of(project) if fields is None else fields)
    if c.get("state") not in ("fitted", "single"):
        return red, _no_numbers(red)
    if c.get("engine_pin") != ENGINE_PIN or not _same_code(result):
        return red, "the recorded script cannot be rebuilt by this version. Run the analysis again"
    return red, ""


def mark(result: Any, project: Any) -> str:
    """Comment line of a result that is not current ("" when it is, or without a project)."""
    from .state import MetaStore, result_status

    if project is None or getattr(project, "dataset", None) is None:
        return ""
    st = result_status(result, getattr(project, "meta", None) or MetaStore(), project.dataset)
    return "" if st.current else f"# OUT OF DATE: {'; '.join(st.reasons)}. Run the analysis again before you use this code.\n"


def views(result: Any, project: Any = None, fields: Any = None) -> dict[str, Any]:
    from ...export.code_views import View, design_view

    c, why = prepare(result, project, fields)
    if why:
        return {**{k: View(reason=why) for k in ("complete", "educational", "visualization", "sensitivity")},
                "design": design_view(result)}
    head = mark(result, project)
    code, no = educational(c)
    refits = c["compare"] or (c.get("leave_one_out") or {}).get("fits")
    return {"complete": View(head + complete_text(c)),
            "educational": View(head + code) if code else View(reason=no),
            "visualization": View(head + visualization_text(c)) if c["state"] == "fitted" else
            View(reason="one study: there is no pooled result to draw"),
            "sensitivity": View(head + sensitivity_text(c)) if c["state"] == "fitted" and refits else
            View(reason="no comparison, exclusion set or leave-one-out was selected for this result"),
            "design": design_view(result)}


def edu_code(result: Any, project: Any = None) -> Any:
    """The educational view as export.edu_code.EduCode."""
    from ...export.edu_code import EXACT_EQUIVALENT, NOT_AVAILABLE, EduCode

    c, why = prepare(result, project)
    code = ""
    if not why:
        code, why = educational(c)
    if why:
        return EduCode(route_id="edu.meta", status=NOT_AVAILABLE, code="", reason=why)
    return EduCode(route_id="edu.meta", status=EXACT_EQUIVALENT, code=mark(result, project) + code,
                   explanation=tuple(x for x in EXPLAIN if x[0] in code), packages=(("metafor", ENGINE_PIN.split(" ")[1]),),
                   data_note="The code holds the study numbers of this result.")
