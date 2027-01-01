"""Diagnostic accuracy (v1.9.0, group C): one cutoff or a yes/no test against a reference, and ROC curves with AUC.

Conventions (docs/v1.9.0/PLAN_v1.9.0.md, approved handoff D5):
  - the reference has a code for "condition present" and one for "absent"; a third code can mean "not clear, or follow-up not finished".
    Such rows are left out and counted, never read as absent; a code without a meaning is refused;
  - a cutoff is inclusive, and the user says which direction means positive; the direction is never chosen from the data;
  - proportions: Wilson limits without correction; likelihood ratios and the diagnostic odds ratio: limits on the log scale, no cell is
    changed; 0, infinite and undefined ratios are told apart;
  - predictive values at an assumed prevalence carry over sensitivity and specificity; their limits treat the prevalence as known;
  - AUC: ties count one half; DeLong variance; paired comparison on the people with both scores, independent comparison of two groups with
    the normal distribution; no interval and no test when the variance is 0 or a class has one person;
  - Youden: every cutoff with the largest value is listed (compared in whole numbers, so that rounding cannot hide a tie);
  - bootstrap: people are drawn within the classes, with both scores together; seed and failures are kept.
Engine: the R code below; no package. pROC is used in the tests only.
"""
from __future__ import annotations

import re
from typing import Any

from ..rbridge.codegen import factor_label, r_str, r_vec
from .framework import CONF, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot
from .survival import _refuse, _rows

FAMILY = "Diagnostic accuracy"
KEYS = ("dx_table", "dx_roc")
_MISSING = "People with a clear reference and a test result; everybody left out is counted with the reason."
_REF = Slot("reference", "Reference: does the person have the condition?", "categorical", help="The best available answer, found without knowing the test result.")
_ID = Slot("id", "Person (optional, checks for repeated rows)", "any", 0, 1)
_CASE = Option("case", "Condition present", "level", None, slot="reference")
_NON = Option("noncase", "Condition absent", "level", None, slot="reference")
_UNCLEAR = Option("unclear", "Not clear, or follow-up not finished (left out, never counted as absent)", "level", None, slot="reference", required=False)
DIRECTION = [("higher", "Higher scores mean positive"), ("lower", "Lower scores mean positive")]


def prevalences(text: Any) -> list[float]:
    """'1, 10, 35' (percent) -> [0.01, 0.1, 0.35]."""
    out = []
    if re.search(r"\d,\d", str(text or "")):                         # "2,5": two numbers or a decimal comma?
        _refuse("d04.prevalence.invalid", "Use a decimal point, and a comma with a space between two numbers.")
    for x in str(text or "").replace(";", ",").replace("%", "").split(","):
        if not x.strip():
            continue
        try:
            v = float(x)
        except ValueError:
            v = -1.0
        if not 0 < v < 100:
            _refuse("d04.prevalence.invalid", f"{x.strip()!r}.")
        out.append(v / 100)
    if len(out) > 8:
        raise AnalysisInputError("At most 8 assumed prevalences.")
    return out


def _classes(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> Any:
    """Frame with all variables of the analysis, after the checks of the reference and of repeated people."""
    codes = [opts.get(k) for k in ("case", "noncase", "unclear") if opts.get(k) is not None]
    if len(codes) != len(set(codes)):
        raise AnalysisInputError("Present, absent and not clear must be three different codes.")
    ref = vars_["reference"][0]
    f = ds.analysis_frame(list(dict.fromkeys(n for v in vars_.values() for n in v)))
    odd = f[ref].notna() & ~f[ref].isin(codes)
    if odd.any():
        found = sorted({str(ds.level_label(ref, c)) for c in f.loc[odd, ref].unique()})
        _refuse("d01.reference.unmapped", f"{', '.join(found[:8])}: {_rows(odd)}.")
    if vars_.get("id"):
        pid = f[vars_["id"][0]]
        rep = pid.notna() & pid.duplicated(keep=False)
        if rep.any():
            extra = ""
            if vars_.get("group"):
                n = int((f[rep].groupby(vars_["id"][0], observed=True)[vars_["group"][0]].nunique() > 1).sum())
                extra = f" {n} persons are in more than one group."
            _refuse("d01.rows.repeated", f"{_rows(rep)}.{extra}")
    return f


def _both(f: Any, ref: str, opts: dict[str, Any], where: str = "") -> None:
    for k, word in (("case", "with the condition"), ("noncase", "without the condition")):
        if not (f[ref] == opts[k]).any():
            _refuse("d01.class.empty", f"Nobody {word} has a usable test result{where}.")


def _table_check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    score, res = vars_.get("score") or [], vars_.get("result") or []
    if len(score) + len(res) != 1:
        raise AnalysisInputError("Choose either a score (with a cutoff) or a test result with categories.")
    f = _classes(ds, vars_, opts)
    prevalences(opts.get("prevalence"))
    if score:
        if str(opts.get("cutoff") or "").strip() == "":
            _refuse("d02.cutoff.missing")
        _cutoff(opts)
    else:
        pos, neg = opts.get("positive"), opts.get("negative")
        if pos is None or neg is None or pos == neg:
            raise AnalysisInputError("Choose the category of a positive and of a negative test result.")
        v = f[res[0]]
        codes = [x for x in (pos, neg, opts.get("no_result")) if x is not None]
        odd = v.notna() & ~v.isin(codes)
        if odd.any():
            _refuse("d02.result.unmapped", f"{', '.join(sorted({str(ds.level_label(res[0], c)) for c in v[odd].unique()})[:8])}: {_rows(odd)}.")
        f = f[v.isin([pos, neg])]
    _both(f.dropna(subset=score + res), vars_["reference"][0], opts)


def _cutoff(opts: dict[str, Any]) -> float:
    import math

    try:
        v = float(str(opts.get("cutoff")).strip())
    except ValueError:
        v = math.nan
    if not math.isfinite(v):
        raise AnalysisInputError("The cutoff must be a number. Use a decimal point, for example 5.5.")
    return v


def _roc_check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    two, grp = vars_.get("score2") or [], vars_.get("group") or []
    if two and grp:
        raise AnalysisInputError("Compare either two scores of the same people or one score in two groups, not both.")
    f = _classes(ds, vars_, opts)
    ref = vars_["reference"][0]
    d = f.dropna(subset=[vars_["score"][0], *two, *grp])
    if grp:
        if d[grp[0]].nunique() != 2:
            raise AnalysisInputError(f"{ds.var(grp[0]).display_name} must have exactly two groups.")
        for g, x in d.groupby(grp[0], observed=True):
            _both(x, ref, opts, f" in group {ds.level_label(grp[0], g)}")
    else:
        _both(d, ref, opts)


# ---- R --------------------------------------------------------------------------------------------------------------

def _head(ctx: Ctx) -> list[str]:
    ref = ctx.one("reference")
    lab = lambda k: factor_label(ctx.ds, ctx.vars["reference"][0], ctx.opts[k])  # noqa: E731
    return ["sx_checks <- character(); sx_tabs <- list(); sx_add <- function(...) sx_tabs[[length(sx_tabs) + 1]] <<- sx_table(...)",
            f"sx_raw <- as.character(dat${ref}); sx_ref <- ifelse(sx_raw == {r_str(lab('case'))}, 1, ifelse(sx_raw == {r_str(lab('noncase'))}, 0, NA))",
            "sx_why <- ifelse(is.na(sx_raw), \"reference missing\", ifelse(is.na(sx_ref), \"reference not clear or follow-up not finished\", \"\"))",
            "sx_rows <- function(i) { r <- rownames(dat)[i]; paste0(paste(utils::head(r, 20), collapse = \", \"), if (length(r) > 20) paste(\" and\", length(r) - 20, \"more\") else \"\") }",
            "sx_left <- function(why) { u <- unique(why[why != \"\"]); d <- data.frame(reason = c(\"used\", u), people = c(sum(why == \"\"), vapply(u, function(x) sum(why == x), 0)), rows = c(\"\", vapply(u, function(x) sx_rows(why == x), \"\")), row.names = NULL)",
            "  sx_add(\"People used and left out\", d, notes = \"Everybody is counted once, with the first reason that applies. People without a clear reference are never counted as free of the condition.\")",
            "  if (mean(why != \"\") > 0.1) sx_checks <<- c(sx_checks, paste0(format(100 * mean(why != \"\"), digits = 2), \" percent of the people are left out. If they differ from the others, all results are biased.\")) }"]


def _table(ctx: Ctx) -> str:
    conf, prev = ctx.num("conf"), prevalences(ctx.opts.get("prevalence"))
    L = _head(ctx)
    if ctx.aliases("score"):
        up = ctx.opts["direction"] == "higher"
        cut = repr(_cutoff(ctx.opts))
        L += [f"sx_v <- signif(as.numeric(dat${ctx.one('score')}), 12); sx_pos <- sx_v {'>=' if up else '<='} signif({cut}, 12)   # 12 digits: 0.1 + 0.2 counts as 0.3",
              "sx_why[sx_why == \"\" & is.na(sx_v)] <- \"test result missing\""]
        rule = f"positive: score {'at or above' if up else 'at or below'} {float(cut):.12g}"
    else:
        v = ctx.vars["result"][0]
        none = ctx.opts.get("no_result")
        L += [f"sx_v <- as.character(dat${ctx.one('result')}); sx_pos <- ifelse(sx_v == {r_str(factor_label(ctx.ds, v, ctx.opts['positive']))}, TRUE, ifelse(sx_v == {r_str(factor_label(ctx.ds, v, ctx.opts['negative']))}, FALSE, NA))",
              "sx_why[sx_why == \"\" & is.na(sx_v)] <- \"test result missing\""]
        if none is not None:
            L.append("sx_why[sx_why == \"\" & is.na(sx_pos)] <- \"test result not clear\"")
        rule = "positive: the chosen category of the test"
    L += ["sx_left(sx_why); sx_k <- sx_why == \"\"; sx_r <- sx_ref[sx_k] == 1; sx_t <- sx_pos[sx_k]; sx_n <- length(sx_r)",
          "TP <- sum(sx_r & sx_t); FN <- sum(sx_r & !sx_t); FP <- sum(!sx_r & sx_t); TN <- sum(!sx_r & !sx_t)",
          f"sx_add(\"Test against reference\", data.frame(test = c(\"positive\", \"negative\", \"total\"), condition_present = c(TP, FN, TP + FN), condition_absent = c(FP, TN, FP + TN), total = c(TP + FP, FN + TN, sx_n)), notes = {r_str(rule + '.')})",
          f"sx_crit <- stats::qnorm(1 - (1 - {conf}) / 2)",
          "sx_wil <- function(x, n) { if (n == 0) return(c(NA, NA, NA)); p <- x / n; z2 <- sx_crit^2; m <- (p + z2 / (2 * n)) / (1 + z2 / n); h <- sx_crit * sqrt(p * (1 - p) / n + z2 / (4 * n^2)) / (1 + z2 / n)",
          "  c(p, if (x == 0) 0 else m - h, if (x == n) 1 else m + h) }",
          "sx_pr <- rbind(sx_wil(TP, TP + FN), sx_wil(TN, FP + TN), sx_wil(TP, TP + FP), sx_wil(TN, FN + TN), sx_wil(TP + TN, sx_n))",
          "sx_add(\"Accuracy\", data.frame(measure = c(\"sensitivity\", \"specificity\", \"positive predictive value (this sample)\", \"negative predictive value (this sample)\", \"share classified correctly\"),",
          "  count = c(TP, TN, TP, TN, TP + TN), of = c(TP + FN, FP + TN, TP + FP, FN + TN, sx_n), estimate = sx_pr[, 1], ci_low = sx_pr[, 2], ci_high = sx_pr[, 3]),",
          "  notes = \"Wilson limits. Predictive values and the share classified correctly depend on how common the condition is in this sample; if people with the condition were selected on purpose, they do not hold elsewhere.\")",
          "sx_lr <- function(a, n1, b, n0) { x <- a / n1; y <- b / n0; if (x == 0 && y == 0) return(list(NA, NA, NA, NA, \"undefined (0 / 0)\")); if (y == 0) return(list(NA, NA, NA, NA, \"infinite (division by 0)\")); if (x == 0) return(list(0, NA, NA, NA, \"0, no limits\"))",
          "  s <- sqrt(1 / a - 1 / n1 + 1 / b - 1 / n0); if (s == 0) return(list(x / y, NA, NA, NA, \"no limits: everybody has the same test result\")); list(x / y, s, x / y * exp(-sx_crit * s), x / y * exp(sx_crit * s), \"\") }",
          "sx_or <- if (TP * TN == 0 && FP * FN == 0) list(NA, NA, NA, NA, \"undefined (0 / 0)\") else if (FP * FN == 0) list(NA, NA, NA, NA, \"infinite (division by 0)\") else if (TP * TN == 0) list(0, NA, NA, NA, \"0, no limits\") else {",
          "  s <- sqrt(1 / TP + 1 / FN + 1 / FP + 1 / TN); o <- TP * TN / (FP * FN); list(o, s, o * exp(-sx_crit * s), o * exp(sx_crit * s), \"\") }",
          "sx_lp <- sx_lr(TP, TP + FN, FP, FP + TN); sx_ln <- sx_lr(FN, TP + FN, TN, FP + TN); sx_cb <- function(i) vapply(list(sx_lp, sx_ln, sx_or), function(x) as.numeric(x[[i]]), 0)",
          "sx_add(\"Likelihood ratios\", data.frame(measure = c(\"positive likelihood ratio\", \"negative likelihood ratio\", \"diagnostic odds ratio\"), estimate = sx_cb(1), se_log = sx_cb(2), ci_low = sx_cb(3), ci_high = sx_cb(4),",
          "  remark = vapply(list(sx_lp, sx_ln, sx_or), function(x) x[[5]], \"\")), notes = \"Limits on the log scale. No cell is changed: with a zero cell the ratio is 0, infinite or undefined, and the remark says which.\")",
          "if (any(c(TP, FN, FP, TN) == 0)) sx_checks <- c(sx_checks, \"At least one of the four cells is 0. Some ratios or limits do not exist; see the remarks. This does not mean that the test makes no errors.\")",
          "if (min(TP + FN, FP + TN) < 10) sx_checks <- c(sx_checks, \"Fewer than 10 people with or without the condition: the limits are very wide.\")"]
    if prev:
        L += [f"sx_pv <- {r_vec(prev)}; sx_po <- function(l, d) {{ e <- stats::qlogis(sx_pv) * d + (if (is.na(l[[1]])) if (startsWith(l[[5]], \"inf\")) d * Inf else NA else d * log(l[[1]])); s <- if (is.na(l[[2]])) NA else l[[2]]; list(stats::plogis(e), stats::plogis(e - sx_crit * s), stats::plogis(e + sx_crit * s)) }}",
              "sx_p1 <- sx_po(sx_lp, 1); sx_p2 <- { e <- -stats::qlogis(sx_pv) - (if (is.na(sx_ln[[1]])) if (startsWith(sx_ln[[5]], \"inf\")) Inf else NA else log(sx_ln[[1]])); s <- sx_ln[[2]]; list(stats::plogis(e), stats::plogis(e - sx_crit * s), stats::plogis(e + sx_crit * s)) }",
              "sx_add(\"Predictive values at an assumed prevalence\", data.frame(assumed_prevalence = sx_pv, positive_predictive_value = sx_p1[[1]], ppv_ci_low = sx_p1[[2]], ppv_ci_high = sx_p1[[3]], negative_predictive_value = sx_p2[[1]], npv_ci_low = sx_p2[[2]], npv_ci_high = sx_p2[[3]],",
              "  remark = paste0(ifelse(sx_p1[[1]] %in% c(0, 1), \"positive value rests on a cell of 0, not certain. \", \"\"), ifelse(sx_p2[[1]] %in% c(0, 1), \"negative value rests on a cell of 0, not certain.\", \"\"))),",
              "  notes = \"Scenario, not an estimate from these data: it assumes that sensitivity and specificity stay the same where the condition is this common. The limits treat the prevalence as known.\")"]
    L += [f"grDevices::png({r_str(ctx.plot_paths[0])}, width = 1300, height = 800, res = 170); graphics::par(mar = c(4, 12, 1, 1), las = 1)",
          "sx_ix <- 2:1; graphics::plot(NA, xlim = c(0, 1), ylim = c(0.5, 2.5), yaxt = \"n\", ylab = \"\", xlab = \"Estimate with limits\"); graphics::axis(2, 2:1, c(\"Sensitivity\", \"Specificity\"))",
          "graphics::segments(sx_pr[1:2, 2], sx_ix, sx_pr[1:2, 3], sx_ix, lwd = 3, col = \"#0072B2\"); graphics::points(sx_pr[1:2, 1], sx_ix, pch = 19, cex = 1.5, col = \"#0072B2\"); invisible(grDevices::dev.off())",
          "sx_result <- list(tables = sx_tabs, checks = sx_checks, n_used = sx_n, n_excluded = nrow(dat) - sx_n)"]
    return "\n".join(L) + "\n"


_ROC = r"""
sx_place <- function(s, r) { m <- sum(r == 1); n <- sum(r == 0); k <- rank(s); list(c = (k[r == 1] - rank(s[r == 1])) / n, d = 1 - (k[r == 0] - rank(s[r == 0])) / m, m = m, n = n) }   # DeLong placements
sx_auc <- function(s, r) { p <- sx_place(s, r); mean(p$c) }
sx_cov <- function(p, q) if (p$m < 2 || p$n < 2) NA_real_ else stats::cov(p$c, q$c) / p$m + stats::cov(p$d, q$d) / p$n
sx_lim <- function(a, v) { if (is.na(v)) return(list(NA, NA, NA, NA, NA, "no interval: a class has only one person")); if (v < 1e-15) return(list(NA, NA, NA, NA, NA, "no interval: the variance is 0"))
  s <- sqrt(v); g <- s / (a * (1 - a)); list(s, max(0, a - sx_crit * s), min(1, a + sx_crit * s), stats::plogis(stats::qlogis(a) - sx_crit * g), stats::plogis(stats::qlogis(a) + sx_crit * g), "") }
sx_diff <- function(d, v, same) { if (is.na(v) || v < 1e-15) return(data.frame(difference = d, se = NA_real_, z = NA_real_, p = NA_real_, log10_p = NA_real_, ci_low = NA_real_, ci_high = NA_real_, remark = "no test: the variance of the difference is 0 or unknown"))
  s <- sqrt(v); z <- d / s; lp <- log(2) + stats::pnorm(abs(z), lower.tail = FALSE, log.p = TRUE)
  data.frame(difference = d, se = s, z = z, p = exp(lp), log10_p = lp / log(10), ci_low = d - sx_crit * s, ci_high = d + sx_crit * s, remark = "") }
sx_curve <- function(s, r, sign) { u <- sort(unique(s), decreasing = TRUE); m <- sum(r == 1); n <- sum(r == 0)
  tp <- cumsum(tabulate(match(s[r == 1], u), length(u))); fp <- cumsum(tabulate(match(s[r == 0], u), length(u)))
  data.frame(cutoff = c(NA, sign * u), true_positive = c(0, tp), false_positive = c(0, fp), sensitivity = c(0, tp) / m, specificity = 1 - c(0, fp) / n, best = c(0, tp) * n - c(0, fp) * m) }
"""


def _roc(ctx: Ctx) -> str:
    conf, B = ctx.num("conf"), int(ctx.opts.get("boot") or 0)
    s1, two, grp = ctx.one("score"), ctx.aliases("score2"), ctx.aliases("group")
    sg = {"higher": "1", "lower": "-1"}
    L = [*_head(ctx), _ROC, f"sx_crit <- stats::qnorm(1 - (1 - {conf}) / 2)",
         f"sx_s <- list({sg[ctx.opts['direction']]} * signif(as.numeric(dat${s1}), 12){', ' + sg[ctx.opts['direction2']] + ' * signif(as.numeric(dat$' + two[0] + '), 12)' if two else ''}); sx_sg <- c({sg[ctx.opts['direction']]}{', ' + sg[ctx.opts['direction2']] if two else ''})",
         f"sx_sn <- unname(sx_names[c({r_str(s1)}{', ' + r_str(two[0]) if two else ''})])"]
    if two:
        L += ["sx_m1 <- is.na(sx_s[[1]]); sx_m2 <- is.na(sx_s[[2]]); sx_ok <- sx_why == \"\"",
              "sx_why[sx_ok & sx_m1 & sx_m2] <- \"both scores missing\"; sx_why[sx_ok & sx_m1 & !sx_m2] <- paste(sx_sn[1], \"missing\"); sx_why[sx_ok & !sx_m1 & sx_m2] <- paste(sx_sn[2], \"missing\")"]
    else:
        L.append("sx_why[sx_why == \"\" & is.na(sx_s[[1]])] <- \"score missing\"")
    if grp:
        L.append(f"sx_why[sx_why == \"\" & is.na(dat${grp[0]})] <- \"group missing\"")
    L += ["sx_left(sx_why); sx_k <- sx_why == \"\"; sx_r <- sx_ref[sx_k]; sx_s <- lapply(sx_s, function(v) v[sx_k])"]
    if grp:
        L += [f"sx_g <- droplevels(factor(dat${grp[0]}[sx_k])); sx_lab <- levels(sx_g); sx_set <- lapply(sx_lab, function(l) list(s = sx_s[[1]][sx_g == l], r = sx_r[sx_g == l])); sx_sg <- rep(sx_sg, 2)"]
    else:
        L += ["sx_lab <- sx_sn; sx_set <- lapply(sx_s, function(v) list(s = v, r = sx_r))"]
    L += ["sx_pl <- lapply(sx_set, function(x) sx_place(x$s, x$r)); sx_a <- vapply(sx_pl, function(p) mean(p$c), 0); sx_v <- vapply(sx_pl, function(p) sx_cov(p, p), 0)",
          "sx_li <- Map(sx_lim, sx_a, sx_v); sx_c <- function(i) vapply(sx_li, function(x) as.numeric(x[[i]]), 0)",
          "sx_add(\"Area under the curve\", data.frame(curve = sx_lab, with_condition = vapply(sx_pl, function(p) p$m, 0), without_condition = vapply(sx_pl, function(p) p$n, 0), auc = sx_a, se = sx_c(1), ci_low = sx_c(2), ci_high = sx_c(3),",
          "  logit_ci_low = sx_c(4), logit_ci_high = sx_c(5), remark = vapply(sx_li, function(x) x[[6]], \"\")), notes = \"Probability that a person with the condition has a more positive score than a person without it; ties count one half. "
          "0.5 means no better than chance. DeLong standard error. Limits on the AUC scale, cut at 0 and 1; the logit limits stay inside 0 and 1 and are better near the ends.\")",
          "for (i in seq_along(sx_a)) { if (sx_a[i] < 0.5) sx_checks <- c(sx_checks, paste0(sx_lab[i], \": the AUC is below 0.5. Check the direction. The program does not change it, because a direction chosen from the data makes the result look better than it is.\"))",
          "  if (nzchar(sx_li[[i]][[6]])) sx_checks <- c(sx_checks, paste0(sx_lab[i], \": \", sx_li[[i]][[6]], \". An AUC of 1 or 0.5 in such data does not mean certainty.\")) }",
          "if (any(vapply(sx_pl, function(p) min(p$m, p$n), 0) < 10)) sx_checks <- c(sx_checks, \"Fewer than 10 people with or without the condition: the limits are very uncertain.\")"]
    if two or grp:
        cv = "sx_cov(sx_pl[[1]], sx_pl[[2]])" if two else "0"
        note = ("Same people, both scores: DeLong test with the covariance of the two curves." if two else
                "Different people in the two groups: the variances add up. Normal distribution (some programs use a t distribution and give a slightly larger p).")
        L.append(f"sx_add(\"Comparison\", data.frame(comparison = paste(sx_lab[1], \"minus\", sx_lab[2]), sx_diff(sx_a[1] - sx_a[2], sx_v[1] + sx_v[2] - 2 * {cv})), notes = {r_str(note)})")
    L += ["sx_cu <- Map(function(x, g) sx_curve(x$s, x$r, g), sx_set, sx_sg); sx_all <- do.call(rbind, Map(function(l, d) data.frame(curve = l, d[, 1:5]), sx_lab, sx_cu)); rownames(sx_all) <- NULL",
          "sx_by <- do.call(rbind, Map(function(l, d) { k <- which(d$best == max(d$best) & !is.na(d$cutoff)); if (!length(k)) return(NULL); data.frame(curve = l, cutoff = d$cutoff[k], sensitivity = d$sensitivity[k], specificity = d$specificity[k], youden = d$sensitivity[k] + d$specificity[k] - 1) }, sx_lab, sx_cu))",
          "if (!is.null(sx_by)) { rownames(sx_by) <- NULL; sx_add(\"Cutoffs with the largest Youden index\", sx_by, notes = \"Youden index = sensitivity + specificity - 1. All cutoffs that share the largest value. Found in the same data, so the values are too good: "
          "a cutoff for practice needs new data. The index gives both kinds of error the same weight, which may be wrong for your question.\")",
          "  if (any(sx_by$youden < 1e-12)) sx_checks <- c(sx_checks, \"The largest Youden index is 0: no cutoff separates the people better than chance, so the listed cutoffs mean nothing.\")",
          "  if (any(duplicated(sx_by$curve))) sx_checks <- c(sx_checks, \"Several cutoffs share the largest Youden index. The data do not prefer one of them.\") }",
          "sx_add(\"ROC curve\", sx_all, notes = \"Every observed value as an inclusive cutoff, from strict to lenient. The first row means that nobody is positive.\")"]
    if B:
        L += [f"set.seed({int(ctx.opts['seed'])}, kind = \"Mersenne-Twister\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
              "sx_draw <- function(r) { i <- which(r == 1); j <- which(r == 0); c(i[sample.int(length(i), replace = TRUE)], j[sample.int(length(j), replace = TRUE)]) }"]
        if grp:
            L.append(f"sx_bt <- t(vapply(seq_len({B}), function(b) vapply(sx_set, function(x) {{ k <- sx_draw(x$r); sx_auc(x$s[k], x$r[k]) }}, 0), numeric(2)))")
        else:
            L.append(f"sx_bt <- matrix(vapply(seq_len({B}), function(b) {{ k <- sx_draw(sx_r); vapply(sx_set, function(x) sx_auc(x$s[k], x$r[k]), 0) }}, numeric(length(sx_set))), ncol = length(sx_set), byrow = TRUE)")
        L += [f"sx_bq <- function(v) {{ ok <- is.finite(v); q <- stats::quantile(v[ok], c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2), names = FALSE, type = 7); if (!(stats::sd(v[ok]) > 1e-12)) q <- c(NA_real_, NA_real_); data.frame(ci_low = q[1], ci_high = q[2], bootstrap_se = stats::sd(v[ok]), valid = sum(ok), failed = sum(!ok)) }}",
              "sx_bd <- do.call(rbind, lapply(seq_along(sx_lab), function(i) data.frame(quantity = paste(\"AUC\", sx_lab[i]), estimate = sx_a[i], sx_bq(sx_bt[, i]))))"]
        if two or grp:
            L.append("sx_bd <- rbind(sx_bd, data.frame(quantity = \"difference\", estimate = sx_a[1] - sx_a[2], sx_bq(sx_bt[, 1] - sx_bt[, 2])))")
        L.append(f"sx_nl <- which(vapply(sx_li, function(x) nzchar(x[[6]]), TRUE)); if (length(sx_nl)) sx_bd[c(sx_nl, if (nrow(sx_bd) > length(sx_lab)) nrow(sx_bd)), c(\"ci_low\", \"ci_high\", \"bootstrap_se\")] <- NA_real_   # as for DeLong\nsx_add(\"Bootstrap\", sx_bd, notes = {r_str(f'{B} samples of people, drawn separately among those with and without the condition' + (', each person with both scores' if two else '') + '. Percentile limits. Seed ' + str(int(ctx.opts['seed'])) + '.')})")
    L += [f"grDevices::png({r_str(ctx.plot_paths[0])}, width = 1100, height = 1100, res = 170); graphics::par(mar = c(4.2, 4.4, 1, 1), las = 1, pty = \"s\")",
          "graphics::plot(NA, xlim = c(0, 1), ylim = c(0, 1), xlab = \"1 - specificity\", ylab = \"Sensitivity\"); graphics::abline(0, 1, lty = 3, col = \"grey50\"); sx_co <- c(\"#0072B2\", \"#D55E00\")",
          "for (i in seq_along(sx_cu)) { graphics::lines(1 - sx_cu[[i]]$specificity, sx_cu[[i]]$sensitivity, col = sx_co[i], lty = i, lwd = 2); graphics::points(1 - sx_cu[[i]]$specificity, sx_cu[[i]]$sensitivity, col = sx_co[i], pch = 20, cex = 0.6) }",
          "sx_lb <- ifelse(nchar(sx_lab) > 24, paste0(substr(sx_lab, 1, 22), \"...\"), sx_lab); graphics::legend(\"bottomright\", sprintf(\"%s: AUC %.3f\", sx_lb, sx_a), col = sx_co[seq_along(sx_a)], lty = seq_along(sx_a), lwd = 2, bty = \"n\"); invisible(grDevices::dev.off())",
          "sx_result <- list(tables = sx_tabs, checks = sx_checks, n_used = sum(sx_k), n_excluded = nrow(dat) - sum(sx_k))"]
    return "\n".join(L) + "\n"


# ---- registration ---------------------------------------------------------------------------------------------------

def specs() -> list[AnalysisSpec]:
    return [
        AnalysisSpec("dx_table", FAMILY, "Diagnostic accuracy at one cutoff",
                     "Sensitivity, specificity, predictive values and likelihood ratios of a test against a reference.",
                     [_REF, Slot("score", "Score of the test (needs a cutoff)", "continuous", 0, 1),
                      Slot("result", "Or: test result with categories", "categorical", 0, 1), _ID],
                     [_CASE, _NON, _UNCLEAR, Option("cutoff", "Cutoff for the score (this value is positive)", "text", ""),
                      Option("direction", "Direction of the score", "choice", "higher", DIRECTION),
                      Option("positive", "Category of a positive result", "level", None, slot="result", required=False),
                      Option("negative", "Category of a negative result", "level", None, slot="result", required=False),
                      Option("no_result", "Category of an unclear result (left out and counted)", "level", None, slot="result", required=False),
                      Option("prevalence", "Assumed prevalences in percent, for example 1, 10, 35 (optional)", "text", ""), CONF],
                     ["stats"], _table, n_plots=1, missing_data=_MISSING, track_data=True, check=_table_check, many_levels_ok=("id",), constant_ok=("result", "score")),
        AnalysisSpec("dx_roc", FAMILY, "ROC curve and AUC",
                     "How well a score separates people with and without a condition, over all cutoffs; comparison of two scores or two groups.",
                     [_REF, Slot("score", "Score", "continuous"), Slot("score2", "Second score of the same people (optional)", "continuous", 0, 1),
                      Slot("group", "Or: two groups of different people (optional)", "categorical", 0, 1), _ID],
                     [_CASE, _NON, _UNCLEAR, Option("direction", "Direction of the score", "choice", "higher", DIRECTION),
                      Option("direction2", "Direction of the second score", "choice", "higher", DIRECTION),
                      Option("boot", "Bootstrap samples (0 = none)", "int", 0, min=0, max=20000), Option("seed", "Seed of the bootstrap", "int", 20261231, min=0, max=2147483647), CONF],
                     ["stats"], _roc, n_plots=1, missing_data=_MISSING, track_data=True, check=_roc_check, many_levels_ok=("id",), constant_ok=("score", "score2")),
    ]


def capabilities() -> dict[str, Any]:
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    spec = {s.key: s for s in specs()}
    common = ("one row per person", "no survey weights and no imputed data", "no correction for a reference that was only applied to some people",
              "censored follow-up is not an outcome here")

    def cap(cid: str, key: str, **kw: Any) -> Any:
        return Capability(cid, key, FeatureStatus.IMPLEMENTED_UNVERIFIED, FAMILY, design="independent persons, one row each",
                          roles={s.key: s.kind for s in spec[key].slots}, engine="R (own code)", packages=("stats",), alternatives=("two.sided",),
                          operations=_ops(ordinary=True, code=True), sample_policy=_MISSING, contract_id=f"CON-{cid}", limitations=common, **kw)

    return {"dx_table": cap("D01", "dx_table", estimator="observed shares of the four cells", inference="none", interval="Wilson; log scale for ratios",
                            estimand="sensitivity, specificity, predictive values and likelihood ratios at one cutoff"),
            "dx_roc": cap("D02", "dx_roc", estimator="empirical ROC curve, ties one half", inference="DeLong z", interval="DeLong; bootstrap percentile on request",
                          estimand="probability that a person with the condition has the more positive score")}


TABLES = ("People used and left out", "Test against reference", "Accuracy", "Likelihood ratios", "Predictive values at an assumed prevalence",
          "Area under the curve", "Comparison", "Cutoffs with the largest Youden index", "ROC curve", "Bootstrap")


def typed_body(result: Any, cap: Any, opts: dict[str, Any]) -> dict[str, Any]:
    from ..core.typed_result import TypedResultError, inference_metadata

    have = {t.name: {"columns": list(t.columns), "rows": [list(r) for r in t.rows]} for t in result.tables}
    if not {"Accuracy", "Area under the curve"} & set(have):
        raise TypedResultError(f"{result.kind}: no stored accuracy table")
    return {"inference": inference_metadata(opts.get("conf")), "sample": {"n": result.n_used, "n_excluded": result.values.get("n_excluded", 0), "rule": _MISSING},
            "estimand": {"quantity": cap.estimand, "confidence_level": opts.get("conf"), "case": str(opts.get("case")), "noncase": str(opts.get("noncase")),
                         "direction": opts.get("direction"), "cutoff": str(opts.get("cutoff") or "") or None, "seed": opts.get("seed") if opts.get("boot") else None},
            "descriptives": {"accuracy": {n: have[n] for n in TABLES if n in have}},
            "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]}


def typed_kinds() -> dict[str, Any]:
    from ..core.typed_result import TypedKind

    return {k: TypedKind(typed_body, {"estimand": ("quantity",)}) for k in KEYS}
