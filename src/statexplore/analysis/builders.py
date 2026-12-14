"""Phase 2 analyses: R code builders and their specs.

Conventions for every body:
  - `sx_d` is the complete-case analysis data (see sx_complete in codegen.R_HELPERS)
  - the body assigns `sx_result <- list(tables = list(sx_table(...)), n_used, n_excluded,
    notes, checks)`; `checks` holds data problems that warrant a warning status.
  - effect-size CIs are two-sided at the chosen confidence level.
"""
from __future__ import annotations

import math
from typing import Any

from ..core.variables import Measure
from ..rbridge.codegen import factor_label, r_num, r_str, r_vec
from .framework import (
    ADJUST, ALTERNATIVE, CONF, INTERACTIONS, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot,
)

COMMON_TAIL = "n_used = nrow(sx_d), n_excluded = nrow(dat) - nrow(sx_d)"


def _prologue(ctx: Ctx, *slots: str) -> list[str]:
    used = ctx.used(*slots)
    extra = [a for a in ctx.opts.get("complete_on", []) if a not in used]
    if extra:  # same rows as a discovery search's shared complete-case sample
        sample = [f"sx_d <- droplevels(sx_complete(dat, c(sx_used, {r_vec(extra)}))[, sx_used, drop = FALSE])"]
    else:
        sample = ["sx_d <- sx_complete(dat, sx_used)"]
    return [
        f"sx_used <- {r_vec(used)}",
        *sample,
        "if (nrow(sx_d) < 3) stop(\"Fewer than 3 complete cases for these variables.\")",
    ]


def _require_levels(var: str, n: int | None = None, at_least: int = 2) -> str:
    if n is not None:
        return (f"if (nlevels(sx_d${var}) != {n}) stop(sx_names[[\"{var}\"]], \" must have exactly {n} "
                f"groups in the analysed data; it has \", nlevels(sx_d${var}), \".\")")
    return (f"if (nlevels(sx_d${var}) < {at_least}) stop(sx_names[[\"{var}\"]], \" needs at least {at_least} "
            f"groups with data.\")")


# ============================================================================ t-tests

# Exact noncentral-t CDF and confidence interval for a noncentrality parameter (W0-Q01 for d_z; W0-D14 for d / g).
_NCT_R = [
    "sx_pnct <- function(t, df, ncp) {   # t >= 0",
    "  f <- function(v) stats::pnorm(t * sqrt(v / df) - ncp) * stats::dchisq(v, df)",
    "  q <- c(stats::qchisq(c(1e-15, 1e-3, 0.5, 0.999), df), stats::qchisq(1e-15, df, lower.tail = FALSE))",
    "  # break points across the whole pnorm transition (t * sqrt(v / df) - ncp = -40 ... 40) and the chi-square body, so a",
    "  # narrow transition is always sampled and no sub-interval is degenerate (W0 DEC-10 / DEC-11)",
    "  tr <- if (t > 0) df * (pmax(ncp + c(-40, -8, -2, 0, 2, 8, 40), 0) / t)^2 else numeric(0)",
    "  pts <- sort(unique(c(q, tr[tr > q[1] & tr < q[5]])))",
    "  sum(vapply(seq_len(length(pts) - 1), function(i) stats::integrate(f, pts[i], pts[i + 1], rel.tol = 1e-10,",
    "    abs.tol = 1e-17, subdivisions = 2000L)$value, numeric(1))) }",
    "sx_nct_ci <- function(t, df, conf) {",
    "  if (t < 0) return(-rev(sx_nct_ci(-t, df, conf)))   # symmetry: P(T <= t; ncp) = P(T >= -t; -ncp)",
    "  w <- 8 * sqrt(1 + t^2 / (2 * df)) + 1",
    "  g <- function(p) stats::uniroot(function(nc) sx_pnct(t, df, nc) - p, c(t - w, t + w), extendInt = \"yes\",",
    "    tol = 1e-12)$root",
    "  c(g(1 - (1 - conf) / 2), g((1 - conf) / 2)) }",
    "# AUD-A3-02: at astronomically large |t| (precise values far from the null) the integration cannot resolve the CDF;",
    "# the interval is then reported as not computable (labelled), and the test itself is unaffected.",
    "sx_ci_label <- \"noncentral t\"",
    "sx_nct_ci_safe <- function(t, df, conf) tryCatch(sx_nct_ci(t, df, conf), error = function(e) {",
    "  sx_ci_label <<- paste0(\"not computable: the noncentral-t inversion failed at |t| = \", format(abs(t), digits = 4))",
    "  c(NA_real_, NA_real_) })",
]
# AUD-A3-07: the t statistic must be finite (a test value far beyond the data's precision)
_T_FINITE = ("if (!is.finite(unname(sx_tt$statistic)) || any(abs(c(unlist(sx_tt[c(\"estimate\", \"null.value\")]))) > 1e150)) "
             "stop(\"Not estimable: the t statistic is not finite \",\n"
             "  \"or the means / test value exceed 1e150 in magnitude (squares overflow double precision).\")")


def _d_g_lines(conf: str) -> list[str]:
    """Cohen's d and Hedges' g with two-sided noncentral-t CIs, from `sx_dd` (difference minus test value), `sx_s`
    (standardizer), `sx_se`, `sx_df1` and `sx_hn` set by the caller. Same estimator, standardizer, df and Hedges J as
    effectsize 1.0.3 (whose values these replace), but the noncentrality interval is the exact inversion sx_nct_ci:
    effectsize inverts R's qt(ncp = ) with optim(), which approximates above ncp ~ 37.6 (W0-D14)."""
    return [
        "sx_t1 <- sx_dd / sx_se",
        f"sx_dci <- if (is.finite(sx_t1) && is.finite(sx_df1)) sx_nct_ci_safe(sx_t1, sx_df1, {conf}) * sqrt(sx_hn) else c(NA_real_, NA_real_)",
        "# Hedges' exact correction J(df); undefined for df <= 1 (gamma((df - 1) / 2) has a pole): g is then not reported",
        "sx_J <- if (sx_df1 > 1) exp(lgamma(sx_df1 / 2) - log(sqrt(sx_df1 / 2)) - lgamma((sx_df1 - 1) / 2)) else NA_real_",
        "sx_es <- list(Cohens_d = sx_dd / sx_s, CI_low = sx_dci[1], CI_high = sx_dci[2])",
        "sx_g <- list(Hedges_g = sx_J * sx_dd / sx_s, CI_low = sx_J * sx_dci[1], CI_high = sx_J * sx_dci[2])",
    ]


def _one_sample(ctx: Ctx) -> str:
    x = ctx.one("dependent")
    L = _prologue(ctx, "dependent") + [
        f"sx_x <- sx_d${x}",
        f"sx_tt <- stats::t.test(sx_x, mu = {ctx.num('mu')}, alternative = {ctx.str_('alternative')}, "
        f"conf.level = {ctx.num('conf')})",
        _T_FINITE,
        *_NCT_R,
        f"sx_dd <- mean(sx_x) - {ctx.num('mu')}; sx_s <- stats::sd(sx_x); sx_hn <- 1 / length(sx_x)",
        "sx_se <- sx_s * sqrt(sx_hn); sx_df1 <- length(sx_x) - 1",
        *_d_g_lines(ctx.num('conf')),
        "sx_sw <- sx_shapiro(sx_x)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"One-sample t-test\", data.frame(n = length(sx_x), mean = mean(sx_x), sd = stats::sd(sx_x),",
        f"    test_value = {ctx.num('mu')}, t = unname(sx_tt$statistic), df = unname(sx_tt$parameter),",
        "    p = sx_tt$p.value, ci_low = sx_tt$conf.int[1], ci_high = sx_tt$conf.int[2]),",
        "    notes = paste0(\"CI is for the mean (\", sx_tt$alternative, \").\")),",
        "  sx_table(\"Effect size\", data.frame(measure = c(\"Cohen's d\", \"Hedges' g\"),",
        "    estimate = c(sx_es$Cohens_d, sx_g$Hedges_g), ci_low = c(sx_es$CI_low, sx_g$CI_low),",
        "    ci_high = c(sx_es$CI_high, sx_g$CI_high), ci_method = sx_ci_label), notes = paste0(\"d = (mean - test value) / SD; \",",
        "    \"g = d x Hedges' exact correction J(n - 1). Two-sided CIs by exact inversion of the noncentral t distribution \",",
        "    \"(numerically integrated CDF); the g limits are the d limits x J.\")),",
        "  sx_table(\"Assumption check\", data.frame(check = \"Shapiro-Wilk normality\", W = sx_sw[[\"W\"]],",
        "    p = sx_sw[[\"p\"]]), notes = \"Reported for 3 <= n <= 5000. With large n, small deviations are 'significant'.\")),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _independent(ctx: Ctx, welch: bool) -> str:
    y, g = ctx.one("dependent"), ctx.one("group")
    eq = "FALSE" if welch else "TRUE"
    L = _prologue(ctx, "dependent", "group") + [
        _require_levels(g, 2),
        f"sx_tt <- stats::t.test({y} ~ {g}, data = sx_d, var.equal = {eq}, alternative = {ctx.str_('alternative')}, "
        f"conf.level = {ctx.num('conf')})",
        _T_FINITE,
        *_NCT_R,
        f"sx_a <- sx_d${y}[sx_d${g} == levels(sx_d${g})[1]]; sx_b <- sx_d${y}[sx_d${g} == levels(sx_d${g})[2]]",
        "sx_n1 <- length(sx_a); sx_n2 <- length(sx_b); sx_v1 <- stats::var(sx_a); sx_v2 <- stats::var(sx_b)",
        "sx_dd <- mean(sx_a) - mean(sx_b)",
        *(["# unpooled: RMS of the two SDs; Welch SE and df (effectsize pooled_sd = FALSE convention)",
           "sx_s <- sqrt((sx_v1 + sx_v2) / 2); sx_hn <- 2 * (sx_n2 * sx_v1 + sx_n1 * sx_v2) / (sx_n1 * sx_n2 * (sx_v1 + sx_v2))",
           "sx_se <- sqrt(sx_v1 / sx_n1 + sx_v2 / sx_n2)",
           "sx_df1 <- sx_se^4 / ((sx_v1 / sx_n1)^2 / (sx_n1 - 1) + (sx_v2 / sx_n2)^2 / (sx_n2 - 1))"] if welch else
          ["# pooled SD from the within-group sums of squares: a one-observation group contributes 0 (var() is NA)",
           "sx_s <- sqrt((sum((sx_a - mean(sx_a))^2) + sum((sx_b - mean(sx_b))^2)) / (sx_n1 + sx_n2 - 2))",
           "sx_hn <- 1 / sx_n1 + 1 / sx_n2; sx_se <- sx_s * sqrt(sx_hn); sx_df1 <- sx_n1 + sx_n2 - 2"]),
        *_d_g_lines(ctx.num('conf')),
        f"sx_lev <- car::leveneTest({y} ~ {g}, data = sx_d, center = stats::median)",
        f"sx_lv <- levels(sx_d${g})",
        f"sx_desc <- do.call(rbind, lapply(sx_lv, function(l) {{ x <- sx_d${y}[sx_d${g} == l]; sw <- sx_shapiro(x)",
        "  data.frame(group = l, n = length(x), mean = mean(x), sd = stats::sd(x), shapiro_W = sw[[\"W\"]], shapiro_p = sw[[\"p\"]]) }))",
        "sx_result <- list(tables = list(",
        f"  sx_table({r_str('Welch t-test' if welch else 'Independent-samples t-test (Student)')}, data.frame(",
        "    difference = unname(sx_tt$estimate[1] - sx_tt$estimate[2]), t = unname(sx_tt$statistic),",
        "    df = unname(sx_tt$parameter), p = sx_tt$p.value, ci_low = sx_tt$conf.int[1], ci_high = sx_tt$conf.int[2]),",
        "    notes = paste0(\"Difference = \", sx_lv[1], \" minus \", sx_lv[2], \"; \", "
        + ("\"Welch: variances not assumed equal.\"" if welch else "\"Student: equal variances assumed.\"") + ")),",
        "  sx_table(\"Group descriptives\", sx_desc),",
        "  sx_table(\"Effect size\", data.frame(measure = c(\"Cohen's d\", \"Hedges' g\"),",
        "    estimate = c(sx_es$Cohens_d, sx_g$Hedges_g), ci_low = c(sx_es$CI_low, sx_g$CI_low),",
        "    ci_high = c(sx_es$CI_high, sx_g$CI_high), ci_method = sx_ci_label), notes = paste0("
        + ("\"Standardized by the unpooled (average) SD; noncentrality from the Welch t and df. \", "
           if welch else "\"Standardized by the pooled SD. \", ")
        + "\"g = d x Hedges' exact correction J(df). Two-sided CIs by exact inversion of the noncentral t distribution \","
        "\"(numerically integrated CDF); the g limits are the d limits x J.\")),",
        "  sx_table(\"Levene's test (median-centred)\", data.frame(F = sx_lev[1, \"F value\"], df1 = sx_lev[1, \"Df\"],",
        "    df2 = sx_lev[2, \"Df\"], p = sx_lev[1, \"Pr(>F)\"]))),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _paired(ctx: Ctx) -> str:
    a, b = ctx.one("first"), ctx.one("second")
    L = _prologue(ctx, "first", "second") + [
        f"sx_tt <- stats::t.test(sx_d${a}, sx_d${b}, paired = TRUE, alternative = {ctx.str_('alternative')}, "
        f"conf.level = {ctx.num('conf')})",
        _T_FINITE,
        f"sx_diff <- sx_d${a} - sx_d${b}",
        "# Cohen's d_z = mean / SD of the paired differences, with its two-sided noncentral-t confidence interval",
        "# (owner decision W0-Q01; accepted PF026 / PF037): the noncentrality interval of the paired t statistic, divided by",
        "# sqrt(n). The noncentral-t CDF is integrated exactly, P(T <= t) = E[pnorm(t * sqrt(V / df) - ncp)], V ~ chi-square(df):",
        "# R's pt(ncp = ) switches to an approximation for ncp > 37.62, which made large effects' intervals wrong (W0 DEC-01).",
        *_NCT_R,
        "sx_n <- length(sx_diff); sx_t1 <- mean(sx_diff) / (stats::sd(sx_diff) / sqrt(sx_n))",
        f"sx_dz <- list(d = mean(sx_diff) / stats::sd(sx_diff), ci = sx_nct_ci_safe(sx_t1, sx_n - 1, {ctx.num('conf')}) / sqrt(sx_n))",
        "sx_sw <- sx_shapiro(sx_diff)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Paired-samples t-test\", data.frame(n_pairs = length(sx_diff), mean_difference = mean(sx_diff),",
        "    sd_difference = stats::sd(sx_diff), t = unname(sx_tt$statistic), df = unname(sx_tt$parameter),",
        "    p = sx_tt$p.value, ci_low = sx_tt$conf.int[1], ci_high = sx_tt$conf.int[2]),",
        f"    notes = paste0(\"Difference = \", sx_names[[\"{a}\"]], \" minus \", sx_names[[\"{b}\"]], \".\")),",
        "  sx_table(\"Effect size\", data.frame(measure = \"Cohen's d_z\", estimate = sx_dz$d, ci_low = sx_dz$ci[1],",
        "    ci_high = sx_dz$ci[2], ci_method = sx_ci_label), notes = paste0(\"d_z = mean difference / SD of differences \",",
        f"    \"(no small-sample correction). Its \", format(100 * {ctx.num('conf')}), \"% CI is two-sided, by exact inversion of \",",
        "    \"the noncentral t distribution of the paired t statistic (numerically integrated CDF).\")),",
        "  sx_table(\"Assumption check\", data.frame(check = \"Shapiro-Wilk on differences\", W = sx_sw[[\"W\"]], p = sx_sw[[\"p\"]]))),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


# ======================================================================= correlations

METHOD = Option("method", "Method", "choice", "pearson", [("pearson", "Pearson"), ("spearman", "Spearman")],
                help="Spearman uses ranks: ordinal variables are ranked by their category order. Pearson needs "
                     "interval values: an ordinal variable must be treated as continuous for the analysis.")


# C18 (W1.03): Kendall's tau-b for the two-variable correlation only (partial / matrix keep Pearson / Spearman)
METHOD_PAIR = Option("method", "Method", "choice", "pearson",
                     [("pearson", "Pearson"), ("spearman", "Spearman"), ("kendall", "Kendall tau-b")],
                     help=METHOD.help + " Kendall's tau-b counts concordant and discordant pairs, corrected for ties.")


def _cor_check(ds, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    """§8.5: Spearman accepts ordinal variables; Pearson needs an explicit numeric treatment."""
    if opts.get("method") != "pearson":
        return
    for n in [n for names in vars_.values() for n in names]:
        v = ds.var(n)
        if v.measure is Measure.ORDINAL:
            raise AnalysisInputError(
                f"Pearson correlation treats values as interval measurements, but {v.display_name} is ordinal. "
                f"Choose Spearman (it ranks the categories in their order), or tick \"Treat {v.display_name} as "
                "continuous for this analysis\".")


def _rank_ordinal(ctx: Ctx, frame: str, slots: tuple[str, ...]) -> list[str]:
    """Spearman: ordinal factors -> category positions 1..k in the category order (explicit
    label mapping; never as.numeric(factor), whose level order a reference level may change)."""
    from .eda import category_codes

    out = []
    for n in [n for s in slots for n in ctx.vars.get(s, [])]:
        if ctx.ds.var(n).measure is Measure.ORDINAL:
            a = ctx.a(n)
            _codes, labels = category_codes(ctx.ds, n)
            out.append(f"{frame}${a} <- match(as.character({frame}${a}), {r_vec(labels)})  "
                       "# ordinal: category positions (Spearman ranks them)")
    return out


def _cor_pair(ctx: Ctx) -> str:
    x, y = ctx.one("x"), ctx.one("y")
    L = _prologue(ctx, "x", "y") + _rank_ordinal(ctx, "sx_d", ("x", "y")) + [
        f"sx_exact <- if ({ctx.str_('method')} != \"pearson\") !(anyDuplicated(sx_d${x}) || anyDuplicated(sx_d${y})) else NULL",
        f"if ({ctx.str_('method')} == \"kendall\" && isTRUE(sx_exact) && nrow(sx_d) >= 50) sx_exact <- FALSE   # R's exact limit",
        f"sx_ct <- stats::cor.test(sx_d${x}, sx_d${y}, method = {ctx.str_('method')}, conf.level = {ctx.num('conf')}, exact = sx_exact,",
        "  continuity = FALSE)   # owner decision A-02: no continuity correction for asymptotic rank procedures",
        "sx_ci <- if (is.null(sx_ct$conf.int)) c(NA_real_, NA_real_) else sx_ct$conf.int",
        "# C15 / C16: the p-value method actually used, and perfect correlation stated (no Fisher-z interval at |r| = 1)",
        f"sx_pm <- if ({ctx.str_('method')} == \"pearson\") \"t on n - 2 df\" else if ({ctx.str_('method')} == \"kendall\") "
        "(if (isTRUE(sx_exact)) \"exact permutation distribution (no ties, n < 50)\" else "
        "\"asymptotic normal, tie-corrected variance, no continuity correction\") else if (isTRUE(sx_exact)) "
        "(if (nrow(sx_d) <= 9) \"exact (AS 89, complete enumeration; no ties)\" else if (nrow(sx_d) <= 1290) "
        "\"AS 89 Edgeworth series approximation (no ties)\" else \"asymptotic t approximation (no ties, n > 1290)\") else "
        "\"asymptotic t approximation (ties present: average ranks)\"",
        "sx_checks <- character()",
        "if (isTRUE(abs(unname(sx_ct$estimate)) >= 1 - 1e-12)) { sx_ci <- c(NA_real_, NA_real_)   # 1 up to rounding",
        "  sx_checks <- \"Perfect correlation (|r| = 1): the test is degenerate and no confidence interval is reported.\" }",
        "sx_result <- list(tables = list(",
        f"  sx_table(switch({ctx.str_('method')}, pearson = \"Pearson correlation\", spearman = \"Spearman correlation\",",
        "    kendall = \"Kendall tau-b correlation\"), data.frame(",
        "    n = nrow(sx_d), r = unname(sx_ct$estimate), statistic = unname(sx_ct$statistic),",
        "    df = if (is.null(sx_ct$parameter)) NA_real_ else unname(sx_ct$parameter), p = sx_ct$p.value,",
        "    ci_low = sx_ci[1], ci_high = sx_ci[2], p_method = sx_pm),",
        "    notes = \"Pearson CI uses Fisher's z; no CI is reported for Spearman's rho or Kendall's tau-b.\")),",
        f"  checks = sx_checks, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _cor_partial(ctx: Ctx) -> str:
    x, y = ctx.one("x"), ctx.one("y")
    z = ctx.aliases("controls")
    L = _prologue(ctx, "x", "y", "controls") + _rank_ordinal(ctx, "sx_d", ("x", "y", "controls")) + [
        f"sx_k <- {len(z)}",
        "# C17: the test's df n - 2 - k needs k linearly independent controls (on the analysed scale: ranks for Spearman),",
        "# x and y must not be explained exactly by them, and n - 2 - k >= 1",
        f"sx_rk <- function(v) if ({ctx.str_('method')} == \"spearman\") rank(v) else v",
        f"sx_Z <- cbind(1, sapply(sx_d[, {r_vec(z)}, drop = FALSE], sx_rk))",
        "if (qr(sx_Z)$rank < ncol(sx_Z)) stop(\"Not estimable: the control variables are collinear (linearly dependent), \",",
        "  \"so the partial correlation's df n - 2 - k would be wrong. Remove a redundant control.\")",
        "if (nrow(sx_d) - 2 - sx_k < 1) stop(\"Not estimable: n - 2 - k = \", nrow(sx_d) - 2 - sx_k, \" leaves no df for the test.\")",
        f"for (sx_v in c({r_str(x)}, {r_str(y)})) {{ sx_e <- stats::lm.fit(sx_Z, sx_rk(sx_d[[sx_v]]))$residuals",
        "  if (sum(sx_e^2) <= 1e-24 * sum((sx_rk(sx_d[[sx_v]]) - mean(sx_rk(sx_d[[sx_v]])))^2)) stop(\"Not estimable: \",",
        "    sx_names[[sx_v]], \" is an exact linear function of the controls (zero residual variance).\") }",
        f"sx_pc <- ppcor::pcor.test(sx_d${x}, sx_d${y}, sx_d[, {r_vec(z)}, drop = FALSE], method = {ctx.str_('method')})",
        f"sx_zc <- stats::qnorm(1 - (1 - {ctx.num('conf')}) / 2)",
        "# C17: Fisher-z interval only when n - 3 - k > 0 and |r| < 1 (otherwise no interval, with the reason)",
        f"sx_ci_ok <- {ctx.str_('method')} == \"pearson\" && nrow(sx_d) - 3 - sx_k > 0 && abs(sx_pc$estimate) < 1",
        "sx_ci <- if (sx_ci_ok) tanh(atanh(sx_pc$estimate) + c(-1, 1) * sx_zc / sqrt(nrow(sx_d) - 3 - sx_k)) else c(NA_real_, NA_real_)",
        f"sx_ci_note <- if (sx_ci_ok) \"Pearson CI uses Fisher's z with n - 3 - k.\" else if ({ctx.str_('method')} != \"pearson\") "
        "\"No CI is reported for a partial Spearman correlation.\" else \"No CI: Fisher's z needs n - 3 - k > 0 and |r| < 1.\"",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Partial correlation\", data.frame(n = nrow(sx_d), controls = sx_k, r_partial = sx_pc$estimate,",
        "    statistic = sx_pc$statistic, p = sx_pc$p.value, ci_low = sx_ci[1], ci_high = sx_ci[2], df = nrow(sx_d) - 2 - sx_k),",
        f"    notes = paste0(\"Controlling for: \", paste(sx_names[{r_vec(z)}], collapse = \", \"), \". \", sx_ci_note))),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _cor_matrix(ctx: Ctx) -> str:
    vs = ctx.aliases("variables")
    L = [
        f"sx_used <- {r_vec(vs)}",
        "sx_d <- dat[, sx_used, drop = FALSE]  # pairwise deletion",
        *_rank_ordinal(ctx, "sx_d", ("variables",)),
        f"sx_ct <- psych::corr.test(sx_d, use = \"pairwise\", method = {ctx.str_('method')}, adjust = {ctx.str_('adjust')})",
        "sx_pairs <- utils::combn(seq_along(sx_used), 2)",
        "sx_n <- function(i, j) if (is.matrix(sx_ct$n)) sx_ct$n[i, j] else sx_ct$n",
        "sx_tab <- do.call(rbind, lapply(seq_len(ncol(sx_pairs)), function(k) { i <- sx_pairs[1, k]; j <- sx_pairs[2, k]",
        "  r <- sx_ct$r[i, j]; n <- sx_n(i, j)",
        f"  ci <- if ({ctx.str_('method')} == \"pearson\" && n > 3) tanh(atanh(r) + c(-1, 1) * stats::qnorm(0.975) / sqrt(n - 3)) else c(NA, NA)",
        "  data.frame(variable_1 = sx_used[i], variable_2 = sx_used[j], r = r, n = n,",
        "    p_raw = sx_ct$p[j, i], p_adjusted = sx_ct$p[i, j], ci_low = ci[1], ci_high = ci[2]) }))",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Correlation matrix (pairs)\", sx_tab, notes = paste0(\"psych::corr.test, pairwise deletion; p_adjusted uses \",",
        f"    {ctx.str_('adjust')}, \" across all \", nrow(sx_tab), \" pairs. 95% CI (Fisher z) for Pearson only.\"))),",
        "  n_used = sum(stats::complete.cases(sx_d)), n_excluded = 0,",
        "  notes = \"n_used = rows complete on every variable; each r uses all rows complete on that pair.\")",
    ]
    return "\n".join(L) + "\n"


# ============================================================================ ANOVA

def _cells_check(factors: list[str]) -> list[str]:
    return [
        f"sx_cells <- table(sx_d[, {r_vec(factors)}, drop = FALSE])",
        "if (any(sx_cells == 0)) stop(\"Some combinations of factor levels have no observations, so the \",",
        "  \"factorial model is not estimable. Collapse levels or remove a factor.\")",
    ]


# W1.02: zero residual variance (every observation equals its fitted value) leaves no error term: the F / t / p would
# be Inf / 0 / degenerate. Stopped as NOT ESTIMABLE before any test (R's own summary.lm "essentially perfect fit"
# criterion; also no residual df). Never a zero or a fake p.
_PERFECT_FIT_R = [
    "sx_perfect <- function(m) { f <- stats::fitted(m); r <- stats::df.residual(m)",
    "  r < 1 || sum(stats::residuals(m)^2) / r < (mean(f)^2 + (if (length(f) > 1) stats::var(f) else 0)) * 1e-30 }",
]
_PERFECT_STOP = ("stop(\"Not estimable: the residual variance is zero (every observation equals its cell / fitted "
                 "value) or no residual df is left, so no F test or p-value can be computed.\")")


# B-01 assumption assessment rows (diagnostic statistic of the EXACT fit + a declared status rule). Status vocabulary
# (B annex): no_detected_concern, review_recommended, serious_concern, not_assessable, not_applicable (+ unavailable /
# failed in the typed record). A non-significant diagnostic is "no detected concern", never "assumption holds"; no row
# ever changes the method, the sample or the variables.
ASSESS_R = [
    "sx_st_p <- function(p) if (is.na(p)) \"not_assessable\" else if (p < 0.05) \"review_recommended\" else \"no_detected_concern\"",
    "sx_arow <- function(check, algorithm, status, rule, statistic_name = NA_character_, statistic = NA_real_, df = NA_real_,",
    "  p = NA_real_, value = NA_real_, n = NA_real_) data.frame(check = check, algorithm = algorithm,",
    "  statistic_name = statistic_name, statistic = statistic, df = df, p = p, value = value, n = n, status = status,",
    "  rule = rule, stringsAsFactors = FALSE)",
    "sx_rule_p <- \"p < .05 at this diagnostic's own test: review recommended (a larger p is no detected concern, not proof)\"",
]
ASSESS_NOTE = ("paste0(\"Diagnostics of the fitted model. A non-significant check means no concern was detected, not that \", "
               "\"the assumption holds; nothing here changes the analysis. Independence is a property of the design.\")")


def _residual_normality(model: str) -> list[str]:
    return [f"sx_rsw <- sx_shapiro(stats::residuals({model}))",
            "sx_assess <- rbind(sx_assess, sx_arow(\"Residual normality\", \"stats::shapiro.test on the model residuals (3 <= n <= 5000)\",",
            "  sx_st_p(sx_rsw[[\"p\"]]), sx_rule_p, \"W\", sx_rsw[[\"W\"]], p = sx_rsw[[\"p\"]],",
            f"  n = length(stats::residuals({model}))))"]


def _perfect_fit_guard(formula: str) -> list[str]:
    return _PERFECT_FIT_R + [f"if (sx_perfect(stats::lm({formula}, data = sx_d))) {_PERFECT_STOP}"]


_CI_ADJ_R = ("sx_ci_adj <- function(s) { m <- attr(s, \"mesg\"); m <- m[grepl(\"^Conf-level adjustment\", m)]",
             "  if (length(m)) sub(\"^Conf-level adjustment: \", \"simultaneous, \", m[1]) else \"unadjusted (per comparison)\" }")


# ATA-X14-F02 (W1.07 "every native warning is shown"): a note emmeans writes while computing marginal means / trends (e.g.
# "NOTE: Results may be misleading due to involvement in interactions") went to R's stderr, which the user never sees. It
# is captured (muffled only after it is recorded) and shown verbatim with the output it concerns: the notes of that table
# (here, Teaching Studio's simple effects / slopes) or, for the plot data, the result's notes (analysis.plots).
EMM_NOTES_R = _EMM_NOTES_R = (
    "sx_emn <- character()",
    "sx_emq <- function(expr) { sx_emn <<- character(); withCallingHandlers(expr, message = function(m) {",
    "  sx_emn <<- unique(c(sx_emn, trimws(conditionMessage(m)))); invokeRestart(\"muffleMessage\") }) }",
    "sx_emnote <- function(base) paste(c(base[nzchar(base)], if (length(sx_emn)) paste0(\"emmeans reported: \", sx_emn)),",
    "  collapse = \" \")",
)


def _emm_tables(fit: str, factors: list[str], adjust: str, conf: str, label_suffix: str = "",
                weights: str = "", emm_note: str = "", shift: str = "", scale: str = "",
                pair_fits: dict[str, tuple[str, str]] | None = None) -> list[str]:
    """`weights`: "" = emmeans' default (equal weights), or "proportional" (C08 option); `emm_note`: R expression of the
    marginal-means table notes (C08 declares the covariate reference and the weights). A model fitted to a centred /
    rescaled outcome (C09, AUD12-01 / AUD13-01): `scale` and `shift` map its means back to the user's units;
    `pair_fits`: factor -> (fit, scale) whose pairwise contrasts are used instead (C09 within-subject factors: the
    participant-centred fit, AUD13-02)."""
    L = list(_CI_ADJ_R) + list(_EMM_NOTES_R) + [
        "sx_units <- function(t, s, m = 0) { for (cc in intersect(c(\"emmean\", \"estimate\", \"lower.CL\", \"upper.CL\"), "
        "names(t))) t[[cc]] <- t[[cc]] * s + m; if (\"SE\" %in% names(t)) t$SE <- t$SE * s; t }"]
    w = f", weights = {r_str(weights)}" if weights else ""
    sc, sh = scale or "1", shift or "0"
    base = emm_note or '""'
    for f in factors:
        pfit, psc = (pair_fits or {}).get(f, (fit, sc))
        own = pfit != fit         # contrasts from another fit: its own emmeans notes go with the contrasts table
        L += [
            f"sx_em <- sx_emq(emmeans::emmeans({fit}, ~ {f}{w}))",
            f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table(paste0(\"Estimated marginal means: \", sx_names[[\"{f}\"]]{label_suffix}),",
            f"  sx_units(as.data.frame(summary(sx_em, level = {conf})), {sc}, {sh}), notes = sx_emnote({base}))",
            *([f"sx_em <- sx_emq(emmeans::emmeans({pfit}, ~ {f}{w}))"] if own else []),
            f"sx_pw <- summary(pairs(sx_em, adjust = {adjust}), infer = c(TRUE, TRUE), level = {conf})",
            f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table(paste0(\"Pairwise comparisons: \", sx_names[[\"{f}\"]]),",
            f"  sx_units(as.data.frame(sx_pw), {psc}), notes = {'sx_emnote(' if own else ''}paste0(\"p-values adjusted: \", {adjust}, \" (family: all pairs of this \",",
            "  \"factor). Confidence intervals: \", sx_ci_adj(sx_pw), \".\")" + (")" if own else "") + ")",
        ]
    if len(factors) > 1:
        L += [
            f"sx_em <- sx_emq(emmeans::emmeans({fit}, ~ {' * '.join(factors)}))",
            "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Estimated marginal means: all cells\",",
            f"  sx_units(as.data.frame(summary(sx_em, level = {conf})), {sc}, {sh}), notes = sx_emnote(\"\"))",
        ]
    return L


def _anova_table(fit: str, note: str, extra: str = "", extra_note: str = "") -> list[str]:
    """`extra`: further columns of the ANOVA table (R data.frame arguments); kept in this table (no new table), so the
    accepted adapter's table inventory for the inherited ANOVA output is unchanged."""
    return [
        f"sx_at <- as.data.frame({fit}$anova_table)",
        "sx_tabs <- list(sx_table(\"ANOVA table\", data.frame(effect = rownames(sx_at), df1 = sx_at[[\"num Df\"]],",
        "  df2 = sx_at[[\"den Df\"]], MSE = sx_at$MSE, F = sx_at$F, p = sx_at[[\"Pr(>F)\"]], partial_eta2 = sx_at$pes,",
        f"  generalized_eta2 = sx_at$ges{', ' + extra if extra else ''}), notes = paste0({r_str(note)}{', ' + extra_note if extra_note else ''})))",
    ]


# C05 (one factor): eta^2 = SS_effect / SS_total and omega^2 = (SS_effect - df_effect MSE) / (SS_total + MSE), reported
# untruncated (a negative omega^2 is a valid unbiased estimate, never set to 0), as columns of the ANOVA table.
_ONEWAY_SS = [
    "sx_ow1 <- summary(stats::aov(stats::as.formula(paste(sx_used[1], \"~\", sx_used[2])), data = sx_d))[[1]]",
    "sx_sse <- sx_ow1[[\"Sum Sq\"]][1]; sx_ssr <- sx_ow1[[\"Sum Sq\"]][2]; sx_mse <- sx_ow1[[\"Mean Sq\"]][2]",
]
_ONEWAY_COLS = ("eta2 = sx_sse / (sx_sse + sx_ssr), omega2 = (sx_sse - sx_ow1$Df[1] * sx_mse) / (sx_sse + sx_ssr + sx_mse), "
                "SS_effect = sx_sse, SS_total = sx_sse + sx_ssr")
_ONEWAY_NOTE = ("\" eta2 = SS_effect / SS_total; omega2 = (SS_effect - df1 x MSE) / (SS_total + MSE), not truncated at 0. \", "
                "\"Magnitudes describe this sample; they are not clinical or practical importance thresholds.\"")


# C05: two-sided interval for eta^2 by inverting the noncentral F at the observed F (PF026 convention): lambda bounds at
# P(F <= F_obs; lambda) = 1 - alpha/2 and alpha/2, eta^2 = lambda / (lambda + N); a bound whose central-F probability is
# already below its target is 0. Delivered as a supplementary value (the ANOVA table inventory is frozen, ATA-003).
_ETA2_CI = [
    "sx_ncf_bound <- function(F, d1, d2, target) { if (stats::pf(F, d1, d2) < target) return(0)",
    "  stats::uniroot(function(l) stats::pf(F, d1, d2, ncp = l) - target, c(0, max(10, 4 * F * d1)), extendInt = \"downX\",",
    "    tol = 1e-10)$root }",
]


def _eta2_ci_lines(conf: str) -> list[str]:
    return _ETA2_CI + [
        "sx_F1 <- sx_ow1[[\"F value\"]][1]; sx_N1 <- nrow(sx_d)",
        f"sx_eta_ci <- tryCatch(vapply(c(1 - (1 - {conf}) / 2, (1 - {conf}) / 2), function(p) {{",
        "  l <- sx_ncf_bound(sx_F1, sx_ow1$Df[1], sx_ow1$Df[2], p); l / (l + sx_N1) }, 0), error = function(e) c(NA_real_, NA_real_))",
        "sx_values <- list(eta2_ci_low = sx_eta_ci[1], eta2_ci_high = sx_eta_ci[2], eta2_ci_method = if (anyNA(sx_eta_ci))",
        "  \"not computable: the noncentral F inversion failed\" else \"noncentral F inversion (two-sided), lambda / (lambda + N)\")",
    ]


# EXT-A5-04: observed (raw) group descriptives of the ANALYSED complete cases, by the actual factor identities of sx_d
# (never inferred from the total n or the degrees of freedom): n, mean, SD, SE = SD / sqrt(n) and each group's own t
# interval. Delivered as a supplementary value (values$group_descriptives, a list of sx_table records), so the frozen
# table inventories of the inherited ANOVA outputs (ATA-003 / ATA-113 one-way, ATA-102 factorial) are unchanged.
_GDESC_R = [
    "sx_gdesc <- function(y, g, conf) do.call(rbind, lapply(levels(g), function(l) { x <- y[g == l]; n <- length(x)",
    "  m <- if (n > 0) mean(x) else NA_real_; s <- if (n > 1) stats::sd(x) else NA_real_; se <- s / sqrt(n)",
    "  h <- if (n > 1) stats::qt(1 - (1 - conf) / 2, n - 1) * se else NA_real_",
    "  data.frame(n = n, mean = m, sd = s, se = se, ci_low = m - h, ci_high = m + h) }))",
    "sx_gd_unused <- function(f) if (is.factor(dat[[f]])) setdiff(levels(dat[[f]]), levels(sx_d[[f]])) else character()",
]


_EMM_SEE = "The model-based means, SEs and intervals (pooled error variance) are in the 'Estimated marginal means' tables."


def _group_desc_lines(y: str, fs: list[str], conf: str, model_note: str) -> list[str]:
    """R lines defining sx_gd: one sx_table per factor (marginal over the other factors) and, with two or more factors,
    one for all cells. `model_note`: where the model-based (EMM) means are."""
    note = ("paste0(\"Observed (raw) descriptives of the analysed complete cases: n, mean and SD per group; SE = SD / \", "
            "\"sqrt(n) and a \", format(100 * " + conf + "), \"% t interval from the group's own SD (n - 1 df). \", "
            + r_str(model_note) + ")")
    L = list(_GDESC_R) + ["sx_gd <- list()"]
    for f in fs:
        L += [
            f"sx_gd_u <- sx_gd_unused(\"{f}\")",
            f"sx_gd[[length(sx_gd) + 1]] <- sx_table(paste0(\"Group descriptives (observed): \", sx_names[[\"{f}\"]]),",
            f"  data.frame(group = levels(sx_d${f}), sx_gdesc(sx_d${y}, sx_d${f}, {conf}), check.names = FALSE),",
            f"  notes = paste0({note}, if (length(sx_gd_u)) paste0(\" Levels without analysed rows (not shown): \",",
            "    paste(sx_gd_u, collapse = \", \"), \".\") else \"\"))",
        ]
    if len(fs) > 1:
        L += [
            f"sx_gd_cell <- interaction(sx_d[{r_vec(fs)}], drop = TRUE, lex.order = TRUE, sep = \"\\r\")",
            f"sx_gd_key <- sx_d[match(levels(sx_gd_cell), as.character(sx_gd_cell)), {r_vec(fs)}, drop = FALSE]",
            "sx_gd[[length(sx_gd) + 1]] <- sx_table(\"Group descriptives (observed): all cells\",",
            f"  data.frame(lapply(sx_gd_key, as.character), sx_gdesc(sx_d${y}, sx_gd_cell, {conf}), check.names = FALSE,",
            f"    row.names = NULL), notes = paste0({note}, \" Marginal rows above pool the raw rows of the other factors \",",
            "    \"(weighted by the cell sizes); in an unbalanced design they differ from the equally weighted marginal means.\"))",
        ]
    return L


# C07 (owner decision A-01): Type III with sum-to-zero contrasts stays the default; Type II and Type I on explicit
# choice only, each with its own estimand label. afex gives Type III / II; Type I (sequential, factor order) comes
# from stats::anova on the same full-factorial lm (Type I SS do not depend on the contrast coding).
SS_TYPE = Option("ss_type", "Sums of squares (hypotheses tested)", "choice", "3",
                 [("3", "Type III (sum-to-zero contrasts; default)"), ("2", "Type II (marginality)"),
                  ("1", "Type I (sequential, in factor order)")],
                 help="Type III tests each term adjusted for all others; Type II adjusts each term only for terms not "
                      "containing it; Type I is sequential and depends on the factor order. They agree in balanced "
                      "designs and answer different questions in unbalanced ones.")
_SS_NOTE = {"3": "Type III sums of squares with sum-to-zero contrasts (afex).",
            "2": "Type II sums of squares (afex / car): each term adjusted for every term that does not contain it. "
                 "With an interaction present, main-effect tests average over it in a sample-size-weighted way.",
            "1": "Type I (sequential) sums of squares in the factor order shown: each term is adjusted only for the "
                 "terms above it, so the tests depend on the order in unbalanced designs. partial and generalized "
                 "eta^2 = SS_term / (SS_term + SS_error) (all factors manipulated)."}
_TYPE1_TABLE = [
    "sx_a1 <- stats::anova(sx_lm0); sx_k <- nrow(sx_a1) - 1; sx_e <- sx_a1[sx_k + 1, ]",
    "sx_tabs <- list(sx_table(\"ANOVA table\", data.frame(effect = rownames(sx_a1)[seq_len(sx_k)], df1 = sx_a1$Df[seq_len(sx_k)],",
    "  df2 = sx_e$Df, MSE = sx_e[[\"Mean Sq\"]], F = sx_a1[[\"F value\"]][seq_len(sx_k)], p = sx_a1[[\"Pr(>F)\"]][seq_len(sx_k)],",
    "  partial_eta2 = sx_a1[[\"Sum Sq\"]][seq_len(sx_k)] / (sx_a1[[\"Sum Sq\"]][seq_len(sx_k)] + sx_e[[\"Sum Sq\"]]),",
    "  generalized_eta2 = sx_a1[[\"Sum Sq\"]][seq_len(sx_k)] / (sx_a1[[\"Sum Sq\"]][seq_len(sx_k)] + sx_e[[\"Sum Sq\"]])),",
    f"  notes = {r_str(_SS_NOTE['1'])}))",
]


def _anova_between(ctx: Ctx) -> str:
    y = ctx.one("dependent")
    fs = ctx.aliases("factors")
    adj, conf = ctx.str_("adjust"), ctx.num("conf")
    ss = str(ctx.opts.get("ss_type", "3")) if len(fs) > 1 else "3"   # one factor: every SS type is identical
    full = f"{y} ~ {' * '.join(fs)}"
    L = _prologue(ctx, "dependent", "factors") + [_require_levels(f) for f in fs] + _cells_check(fs) + [
        "sx_d$sx_id <- factor(seq_len(nrow(sx_d)))",
        f"sx_lm0 <- stats::lm({full}, data = sx_d, contrasts = stats::setNames(rep(list(\"contr.sum\"), {len(fs)}), {r_vec(fs)}))",
        *_PERFECT_FIT_R, f"if (sx_perfect(sx_lm0)) {_PERFECT_STOP}",
        f"sx_fit <- afex::aov_car({full} + Error(sx_id), data = sx_d, type = {3 if ss == '1' else int(ss)},",
        "  anova_table = list(es = c(\"pes\", \"ges\")))",
    ] + (_ONEWAY_SS if len(fs) == 1 else []) + (_TYPE1_TABLE if ss == "1" else _anova_table(
        "sx_fit", _SS_NOTE[ss], *((_ONEWAY_COLS, _ONEWAY_NOTE) if len(fs) == 1 else ()))) + _emm_tables(
        "sx_fit", fs, adj, conf) + (_eta2_ci_lines(conf) if len(fs) == 1 else []) + [
        f"sx_lev <- car::leveneTest({y} ~ interaction({', '.join(fs)}), data = sx_d, center = stats::median)",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Levene's test (median-centred, across cells)\",",
        "  data.frame(F = sx_lev[1, \"F value\"], df1 = sx_lev[1, \"Df\"], df2 = sx_lev[2, \"Df\"], p = sx_lev[1, \"Pr(>F)\"]))",
        *ASSESS_R, "sx_assess <- NULL", *_residual_normality("sx_lm0"),
        *(["sx_values$assessment <- sx_assess   # one-way: the ANOVA inventory is frozen (ATA-003): no new table"]
          if len(fs) == 1 else [f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Assumption assessment\", data.frame(sx_assess, row.names = NULL), notes = {ASSESS_NOTE})"]),
        *_group_desc_lines(y, fs, conf, _EMM_SEE),
        *(["sx_values$group_descriptives <- sx_gd"] if len(fs) == 1 else ["sx_values <- list(group_descriptives = sx_gd)"]),
        f"sx_result <- list(tables = sx_tabs, values = sx_values, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _anova_welch(ctx: Ctx) -> str:
    y, g = ctx.one("dependent"), ctx.one("factor")
    L = _prologue(ctx, "dependent", "factor") + [
        _require_levels(g),
        "# C06: Welch weights are n / s^2; a group with one observation or zero variance makes them undefined (NaN F)",
        f"sx_gv <- tapply(sx_d${y}, sx_d${g}, function(x) if (length(x) < 2) NA_real_ else stats::var(x))",
        f"sx_bad <- names(sx_gv)[!is.finite(sx_gv) | sx_gv <= 1e-30 * (mean(sx_d${y})^2 + stats::var(sx_d${y}))]",
        "if (length(sx_bad)) stop(\"Not estimable: the Welch test needs at least two observations and a nonzero variance \",",
        "  \"in every group; not satisfied for: \", paste(sx_bad, collapse = \", \"), \".\")",
        f"sx_ow <- stats::oneway.test({y} ~ {g}, data = sx_d, var.equal = FALSE)",
        f"sx_es <- suppressMessages(effectsize::effectsize(sx_ow, ci = {ctx.num('conf')}))",
        f"sx_desc <- do.call(rbind, lapply(levels(sx_d${g}), function(l) {{ x <- sx_d${y}[sx_d${g} == l]",
        "  data.frame(group = l, n = length(x), mean = mean(x), sd = stats::sd(x)) }))",
        "# EXT-A5-04: each group's SE = SD / sqrt(n) and its own t interval (added columns; the inventory is frozen, ATA-101)",
        f"sx_desc$se <- sx_desc$sd / sqrt(sx_desc$n); sx_desc_h <- stats::qt(1 - (1 - {ctx.num('conf')}) / 2, sx_desc$n - 1) * sx_desc$se",
        "sx_desc$ci_low <- sx_desc$mean - sx_desc_h; sx_desc$ci_high <- sx_desc$mean + sx_desc_h",
        f"sx_lv <- levels(sx_d${g}); sx_pairs <- utils::combn(length(sx_lv), 2)",
        "sx_pw <- do.call(rbind, lapply(seq_len(ncol(sx_pairs)), function(j) { i1 <- sx_pairs[1, j]; i2 <- sx_pairs[2, j]",
        f"  tt <- stats::t.test(sx_d${y}[sx_d${g} == sx_lv[i1]], sx_d${y}[sx_d${g} == sx_lv[i2]], var.equal = FALSE,",
        f"    conf.level = {ctx.num('conf')})",
        "  lp <- log(2) + stats::pt(abs(unname(tt$statistic)), unname(tt$parameter), lower.tail = FALSE, log.p = TRUE)",
        "  data.frame(first = sx_lv[i1], second = sx_lv[i2], difference = unname(tt$estimate[1] - tt$estimate[2]),",
        "    t = unname(tt$statistic), df = unname(tt$parameter), p = tt$p.value, log10_p = lp / log(10),",
        "    ci_low = tt$conf.int[1], ci_high = tt$conf.int[2]) }))",
        f"sx_pw$p_adjusted <- stats::p.adjust(sx_pw$p, method = {ctx.str_('adjust')})",
        "rownames(sx_pw) <- NULL",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Welch one-way ANOVA\", data.frame(F = unname(sx_ow$statistic), df1 = unname(sx_ow$parameter[1]),",
        "    df2 = unname(sx_ow$parameter[2]), p = sx_ow$p.value), notes = \"Does not assume equal variances.\"),",
        "  sx_table(\"Effect size\", data.frame(measure = \"eta squared (approximation)\", estimate = sx_es$Eta2,",
        "    ci_low = sx_es$CI_low, ci_high = sx_es$CI_high), notes = paste0(\"effectsize: eta^2 from Welch F is an approximation.\",",
        "    if (isTRUE(sx_es$CI_high == 1)) paste0(\" The interval is ONE-SIDED: \", 100 * sx_es$CI, \"% lower bound; the upper \",",
        "      \"limit 1 is fixed by effectsize's default (not a two-sided interval; AUD22-04).\") else \"\")),",
        "  sx_table(\"Group descriptives\", sx_desc, notes = paste0(\"Observed (raw) descriptives of the analysed \",",
        f"    \"complete cases; SE = SD / sqrt(n); \", format(100 * {ctx.num('conf')}), \"% t interval from each group's own \",",
        "    \"SD (n - 1 df), no pooled variance.\")),",
        f"  sx_table(\"Pairwise Welch t-tests\", sx_pw, notes = paste0(\"Each pair of the original groups by a Welch t test \",",
        f"    \"(no pooled variance). p adjusted over all \", nrow(sx_pw), \" pairs: \", {ctx.str_('adjust')}, \". The \",",
        "    format(100 * " + ctx.num('conf') + "), \"% CIs are per comparison (unadjusted). Difference = first minus second group.\"))),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


# alpha.7 (disclosed alpha.6 gap, ANOVA-GROUPS): observed CELL descriptives of repeated-measures / mixed ANOVA, from the
# ANALYSED participants (afex keeps only participants with every within-subject cell). Each participant contributes ONE
# value per cell (their row, or the mean of their rows in that cell: afex aggregates replicates the same way), so a
# cell's mean is an ordinary mean of n_participants independent values and its own t interval (n_participants - 1 df)
# is valid FOR THAT CELL ALONE; cells share participants (dependent), so the intervals are not for comparing cells.
# participants and observations (rows) are counted separately. Delivered as a supplementary block
# (values$cell_descriptives): the result's table inventory is unchanged.
def _rm_cell_desc_lines(y: str, idv: str, fs: list[str], conf: str) -> list[str]:
    note = ("paste0(\"Observed (raw) cell descriptives of the analysed participants (those with every within-subject \", "
            "\"cell; afex). n_participants = participants contributing to the cell; n_observations = analysed data rows \", "
            "\"in the cell. Each participant contributes one value per cell (the mean of their rows in that cell if they \", "
            "\"have several, as analysed): mean and SD across participants, SE = SD / sqrt(n_participants) and a \", "
            "format(100 * " + conf + "), \"% t interval (n_participants - 1 df) for that cell's mean ON ITS OWN. The cells \", "
            "\"are measured on the same participants (dependent), so these intervals ignore the within-participant \", "
            "\"correlation and must not be used to compare cells (overlap is not a test): compare conditions with the \", "
            "\"within-subject tests and the pairwise comparisons. Observed means, not model-based: the estimated \", "
            "\"marginal means (EMMs) and their model SEs are in the 'Estimated marginal means' tables.\")")
    return [
        "sx_cd_keep <- as.character(sx_d[[\"" + idv + "\"]]) %in% as.character(sx_fit$data$wide[[\"" + idv + "\"]])",
        "sx_cd_d <- sx_d[sx_cd_keep, , drop = FALSE]",
        f"sx_cd_f <- {r_vec(fs)}",
        "sx_cd_lev <- stats::setNames(lapply(sx_cd_f, function(f) if (is.factor(sx_d[[f]])) levels(sx_d[[f]]) else",
        "  sort(unique(as.character(sx_d[[f]])))), sx_cd_f)",
        "sx_cd_key <- rev(expand.grid(rev(sx_cd_lev), KEEP.OUT.ATTRS = FALSE, stringsAsFactors = FALSE))  # first factor slowest",
        "sx_cd_rows <- lapply(seq_len(nrow(sx_cd_key)), function(i) { sel <- rep(TRUE, nrow(sx_cd_d))",
        "  for (f in sx_cd_f) sel <- sel & as.character(sx_cd_d[[f]]) == sx_cd_key[[f]][i]",
        f"  pm <- if (any(sel)) as.numeric(tapply(sx_cd_d${y}[sel], as.character(sx_cd_d${idv}[sel]), mean)) else numeric(0)",
        "  k <- length(pm); m <- if (k > 0) mean(pm) else NA_real_; s <- if (k > 1) stats::sd(pm) else NA_real_",
        f"  se <- s / sqrt(k); h <- if (k > 1) stats::qt(1 - (1 - {conf}) / 2, k - 1) * se else NA_real_",
        "  data.frame(n_participants = k, n_observations = sum(sel), mean = m, sd = s, se = se, ci_low = m - h,",
        "    ci_high = m + h) })",
        "sx_cd <- data.frame(sx_cd_key, do.call(rbind, sx_cd_rows), check.names = FALSE, row.names = NULL)",
        "sx_cd_gone <- if (any(sx_cd$n_participants == 0)) apply(sx_cd_key[sx_cd$n_participants == 0, , drop = FALSE], 1,",
        "  paste, collapse = \" x \") else character()",
        "sx_cd <- sx_cd[sx_cd$n_participants > 0, , drop = FALSE]; rownames(sx_cd) <- NULL",
        "sx_cdesc <- list(sx_table(\"Cell descriptives (observed): participants per cell\", sx_cd, notes = paste0(" + note + ",",
        "  if (any(sx_cd$n_observations > sx_cd$n_participants)) paste0(\" Some participants have more than one row in a \",",
        "    \"cell: n_observations counts the rows; mean, SD, SE and the interval use each participant's cell mean.\") else \"\",",
        "  if (length(sx_cd_gone)) paste0(\" Cells without analysed participants (not shown): \", paste(sx_cd_gone,",
        "    collapse = \"; \"), \".\") else \"\")))",
    ]


def _anova_rm(ctx: Ctx, mixed: bool) -> str:
    y, idv = ctx.one("dependent"), ctx.one("id")
    within = ctx.aliases("within")
    between = ctx.aliases("between") if mixed else []
    adj, conf = ctx.str_("adjust"), ctx.num("conf")
    L = _prologue(ctx, "dependent", "id", "within", "between") + [_require_levels(w) for w in within + between] + [
        "# AUD12-01 / AUD13-01: numerically exact strata at any scale. Between-subject terms and the marginal means come",
        "# from a fit to the grand-mean-centred outcome; within-subject terms (F, df, p, partial eta^2, sphericity, GG / HF",
        "# and the within pairwise contrasts) from a fit to the participant-centred outcome, where each participant's",
        "# own level cancels exactly. Both are divided by their SD first: every F, p, epsilon and eta^2 is scale-invariant,",
        "# and car's ABSOLUTE singularity tolerance can no longer drop GG / HF / Mauchly for data in small units. MSE,",
        "# means, SEs and intervals are mapped back to the user's units (x SD, + mean).",
        f"sx_ybar <- mean(sx_d${y}); sx_d$sx_y0 <- sx_d${y} - sx_ybar",
        f"sx_d$sx_yw <- sx_d${y} - stats::ave(sx_d${y}, sx_d${idv})",
        "# the within fit is scaled by its ERROR SD (participant-centred values minus their cell means), so that car's",
        "# absolute singularity tolerance applies to an error SSP of order n whatever the units or the signal-to-noise",
        f"sx_cell <- interaction(sx_d[, {r_vec(within + between)}, drop = FALSE], drop = TRUE)",
        "sx_sg <- stats::sd(sx_d$sx_y0); sx_sw <- stats::sd(sx_d$sx_yw - stats::ave(sx_d$sx_yw, sx_cell))",
        "if (!is.finite(sx_sw) || sx_sw <= 0) sx_sw <- stats::sd(sx_d$sx_yw)",
        "if (!is.finite(sx_sg) || sx_sg <= 0) sx_sg <- 1; if (!is.finite(sx_sw) || sx_sw <= 0) sx_sw <- 1",
        "sx_d$sx_y0 <- sx_d$sx_y0 / sx_sg; sx_d$sx_yw <- sx_d$sx_yw / sx_sw",
        f"sx_aov <- function(dv) afex::aov_ez(id = \"{idv}\", dv = dv, data = sx_d, within = {r_vec(within)},"
        + (f" between = {r_vec(between)}," if between else "") + " anova_table = list(es = c(\"pes\", \"ges\"), correction = \"GG\"))",
        "# AUD13-07: afex's data warnings (missing cells, aggregation) are raised once, by a fit to the user's own values;",
        "# the two centred fits repeat them with transformed numbers and are silenced for exactly those warnings",
        "sx_centred <- function(expr) withCallingHandlers(expr, warning = function(w) {",
        "  m <- conditionMessage(w)",
        "  if (grepl(\"error SSP matrix\", m)) invokeRestart(\"muffleWarning\")   # judged below from finite values",
        "  if (grepl(\"^Missing values for|^More than one observation|aggregat\", m)) invokeRestart(\"muffleWarning\") })",
        f"invisible(tryCatch(withCallingHandlers(afex::aov_ez(id = \"{idv}\", dv = \"{y}\", data = sx_d, within = {r_vec(within)},"
        + (f" between = {r_vec(between)}," if between else "") + "),",
        "  warning = function(w) if (grepl(\"error SSP matrix\", conditionMessage(w))) invokeRestart(\"muffleWarning\")),",
        "  error = function(e) NULL))   # only for its data warnings; any error surfaces from the centred fits below",
        "sx_fit <- sx_centred(sx_aov(\"sx_y0\"))",
        "sx_fitW <- sx_centred(sx_aov(\"sx_yw\"))",
        f"sx_win <- {r_vec(within)}",
        "sx_atG <- as.data.frame(sx_fit$anova_table); sx_atW <- as.data.frame(sx_fitW$anova_table)",
        "sx_atG$MSE <- sx_atG$MSE * sx_sg^2; sx_atW$MSE <- sx_atW$MSE * sx_sw^2",
        "sx_isw <- vapply(rownames(sx_atG), function(e) any(strsplit(e, \":\")[[1]] %in% sx_win), TRUE)",
        "sx_cols <- c(\"num Df\", \"den Df\", \"MSE\", \"F\", \"Pr(>F)\", \"pes\")",
        "sx_at <- sx_atG; sx_at[sx_isw, sx_cols] <- sx_atW[rownames(sx_atG)[sx_isw], sx_cols]",
        "# AUD10-01 / AUD12-01 / AUD13-06: an error stratum without variance leaves the F undefined. Judged against the",
        "# rounding floor of the user's values only (the strata are exact), so neither an added constant, the between-",
        "# participant spread nor a very high signal-to-noise ratio can trigger it; exact zeros stay not estimable.",
        f"sx_floor <- 100 * (max(abs(sx_d${y})) * .Machine$double.eps)^2",
        "if (any(!is.finite(sx_at$F)) || any(!is.finite(sx_at$MSE)) || any(sx_at$MSE <= sx_floor)) stop(\"Not estimable: \",",
        "  \"an error stratum has zero residual variance (every participant shows the same condition differences, or every \",",
        "  \"participant has the same mean within a group), so the F test and its p-value are undefined.\")",
        "# generalized eta^2 (all factors manipulated): SS_effect / (SS_effect + every error stratum's SS), exact strata",
        "sx_sseff <- sx_at$F * sx_at$MSE * sx_at[[\"num Df\"]]; sx_sserr <- sx_at$MSE * sx_at[[\"den Df\"]]",
        "sx_key <- vapply(rownames(sx_at), function(e) paste(sort(intersect(strsplit(e, \":\")[[1]], sx_win)), collapse = \":\"), \"\")",
        "sx_wide <- as.matrix(sx_fit$data$wide[, vapply(sx_fit$data$wide, is.numeric, TRUE), drop = FALSE]) * sx_sg",
        "sx_errtot <- sum(sx_sserr[!duplicated(sx_key)]) + (if (any(sx_key == \"\")) 0 else",
        "  ncol(sx_wide) * sum((rowMeans(sx_wide) - mean(sx_wide))^2))   # no between term: the participants' stratum",
        "sx_at$ges <- sx_sseff / (sx_sseff + sx_errtot)",
        "sx_fitT <- list(anova_table = sx_at)",
        "sx_ids_all <- length(unique(sx_d[[sx_used[2]]]))",
        "sx_ids_used <- nrow(sx_fit$data$wide)",
    ] + _anova_table("sx_fitT", "Type III; within-subject effects use the Greenhouse-Geisser correction (afex default).") + [
        "sx_sum <- sx_centred(summary(sx_fitW))   # within-subject strata: the participant-centred fit",
        "# AUD15-01 / -02 / -05: sphericity is AVAILABLE for a term only when car returned a finite GG epsilon and a",
        "# Mauchly W for it (car keeps NA rows when every term is singular); a term needs it only when it has more than",
        "# one WITHIN contrast (product of (levels - 1) over its within factors; between df do not count). Mauchly's p is",
        "# stats::mauchly.test applied to the term's own orthonormal contrasts (Anderson's second-order term with the number",
        "# of contrasts pp; car's summary, and mauchly.test called with M / X on all cells, put the number of cells there).",
        "sx_wcon <- function(e) prod(vapply(intersect(strsplit(e, \":\")[[1]], sx_win), function(f)",
        "  length(unique(sx_d[[f]])) - 1, 0))",
        "sx_mauchly_p <- function(W, pp, n) { rho <- 1 - (2 * pp^2 + pp + 2) / (6 * pp * n)",
        "  w2 <- (pp + 2) * (pp - 1) * (pp - 2) * (2 * pp^3 + 6 * pp^2 + 3 * pp + 2) / (288 * (n * pp * rho)^2)",
        "  z <- -n * rho * log(W); f <- pp * (pp + 1) / 2 - 1",
        "  p1 <- stats::pchisq(z, f, lower.tail = FALSE); p1 + w2 * (stats::pchisq(z, f + 4, lower.tail = FALSE) - p1) }",
        "sx_adj <- if (length(sx_sum$pval.adjustments)) as.data.frame(unclass(sx_sum$pval.adjustments)) else data.frame()",
        "sx_sph <- if (length(sx_sum$sphericity.tests)) as.data.frame(unclass(sx_sum$sphericity.tests)) else data.frame()",
        "sx_ok <- if (ncol(sx_adj) && ncol(sx_sph)) intersect(rownames(sx_adj)[is.finite(sx_adj[[1]])],",
        "  rownames(sx_sph)[is.finite(sx_sph[[1]])]) else character()",
        "if (length(sx_ok)) {",
        "  sx_adj <- sx_adj[sx_ok, , drop = FALSE]; sx_sph <- sx_sph[sx_ok, , drop = FALSE]",
        "  sx_nerr <- stats::df.residual(sx_fitW$lm)",
        "  sx_mp <- vapply(sx_ok, function(e) sx_mauchly_p(sx_sph[e, 1], sx_wcon(e), sx_nerr), 0)",
        "  sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Sphericity (Mauchly) and corrections\", data.frame(effect = sx_ok,",
        "    mauchly_W = sx_sph[[1]], mauchly_p = sx_mp, GG_epsilon = sx_adj[[1]], HF_epsilon = sx_adj[[3]]),",
        "    notes = paste0(\"Only defined for within factors with more than two levels. Mauchly p as R's \",",
        "    \"stats::mauchly.test (chi-square approximation with its second-order term).\"))",
        "  sx_uni <- as.data.frame(unclass(sx_sum$univariate.tests))",
        "  sx_e <- sx_ok",
        "  sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt\",",
        "    data.frame(effect = sx_e, F = sx_uni[sx_e, \"F value\"], df1 = sx_uni[sx_e, \"num Df\"], df2 = sx_uni[sx_e, \"den Df\"],",
        "      p_uncorrected = sx_uni[sx_e, \"Pr(>F)\"], GG_epsilon = sx_adj[[1]], df1_GG = sx_adj[[1]] * sx_uni[sx_e, \"num Df\"],",
        "      df2_GG = sx_adj[[1]] * sx_uni[sx_e, \"den Df\"], p_GG = sx_adj[[2]], HF_epsilon = sx_adj[[3]], p_HF = sx_adj[[4]]),",
        "    notes = paste0(\"Greenhouse-Geisser is the primary (default) correction shown in the ANOVA table. Huynh-Feldt \",",
        "    \"epsilon is car's (with between-subject factors it is the Lecoutre-corrected version); it can exceed 1 and car \",",
        "    \"computes its p with epsilon capped at 1. Two-level \",",
        "    \"within factors need no correction and are not listed.\"))",
        "}",
        "# AUD13-01 / AUD15-01: a term with more than one within contrast but no sphericity output is stated: its df and p",
        "# are UNCORRECTED (the ANOVA note says so) and the result is a warning; never typed as 'two levels'",
        "sx_nosph <- rownames(sx_at)[sx_isw & vapply(rownames(sx_at), sx_wcon, 0) > 1 & !(rownames(sx_at) %in% sx_ok)]",
        "sx_checks <- if (length(sx_nosph)) paste0(\"Sphericity (Mauchly, Greenhouse-Geisser, Huynh-Feldt) could not be computed \",",
        "  \"for: \", paste(sx_nosph, collapse = \", \"), \" (e.g. fewer participants than conditions, or an error confined to \",",
        "  \"some contrasts). Their df and p in the ANOVA table are UNCORRECTED.\") else character()",
        "if (length(sx_nosph)) sx_tabs[[1]]$notes <- paste0(\"Type III. UNCORRECTED df and p for \", paste(sx_nosph, collapse = \", \"),",
        "  \" (sphericity could not be computed)\", if (length(sx_ok)) \"; other within-subject effects with more than one \"",
        "  else \"\", if (length(sx_ok)) \"contrast use the Greenhouse-Geisser correction.\" else \".\")",
    ] + _emm_tables("sx_fit", within + between, adj, conf, shift="sx_ybar", scale="sx_sg",
                    pair_fits={w: ("sx_fitW", "sx_sw") for w in within}) + _rm_cell_desc_lines(y, idv, within + between, conf) + [
        "sx_result <- list(tables = sx_tabs, values = list(cell_descriptives = sx_cdesc), checks = sx_checks,",
        "  n_used = sx_ids_used, n_excluded = sx_ids_all - sx_ids_used,",
        "  notes = c(paste0(\"n counts participants. \", sx_ids_all - sx_ids_used, \" participant(s) with a missing \",",
        "    \"within-subject cell were excluded (afex requires complete data per participant).\"),",
        "    \"Data must be in long format: one row per participant per within-level.\"))",
    ]
    return "\n".join(L) + "\n"


def _ancova(ctx: Ctx) -> str:
    y = ctx.one("dependent")
    fs, cs = ctx.aliases("factors"), ctx.aliases("covariates")
    adj, conf = ctx.str_("adjust"), ctx.num("conf")
    weights = ctx.opts.get("emm_weights", "equal")
    emm_note = ("paste0(\"Adjusted means: model predictions at the covariate means of the analysed rows (\", "
                f"paste(sx_names[{r_vec(cs)}], collapse = \", \"), \" mean-centred), \", "
                + (r_str("weights proportional to the observed level frequencies of the other factor.") if weights ==
                   "proportional" else r_str("equal weights over the levels of any other factor.")) + ")")
    L = _prologue(ctx, "dependent", "factors", "covariates") + [_require_levels(f) for f in fs] + _cells_check(fs) + [
        f"for (sx_c in {r_vec(cs)}) sx_d[[sx_c]] <- sx_d[[sx_c]] - mean(sx_d[[sx_c]])  # mean-centre covariates",
        "sx_d$sx_id <- factor(seq_len(nrow(sx_d)))",
        *_perfect_fit_guard(f"{y} ~ {' * '.join(fs)} + {' + '.join(cs)}"),
        f"sx_fit <- afex::aov_car({y} ~ {' * '.join(fs)} + {' + '.join(cs)} + Error(sx_id), data = sx_d, type = 3,",
        "  factorize = FALSE, anova_table = list(es = c(\"pes\", \"ges\")))",
    ] + _anova_table("sx_fit", "Type III, sum-to-zero contrasts; covariates mean-centred.") + _emm_tables(
        "sx_fit", fs, adj, conf, label_suffix=", \" (adjusted for covariates)\"",
        weights="proportional" if weights == "proportional" else "", emm_note=emm_note) + [
        "# Homogeneity of regression slopes: does any factor interact with a covariate?",
        f"sx_h0 <- stats::lm({y} ~ {' * '.join(fs)} + {' + '.join(cs)}, data = sx_d)",
        f"sx_h1 <- stats::lm({y} ~ ({' * '.join(fs)}) * ({' + '.join(cs)}), data = sx_d)",
        "sx_hs <- stats::anova(sx_h0, sx_h1)",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Homogeneity of regression slopes\", data.frame(",
        "  F = sx_hs$F[2], df1 = sx_hs$Df[2], df2 = sx_hs$Res.Df[2], p = sx_hs[[\"Pr(>F)\"]][2]),",
        "  notes = \"Tests all factor-by-covariate interactions together. A small p suggests slopes differ across groups.\")",
        *ASSESS_R, "sx_assess <- NULL", *_residual_normality("sx_h0"),
        "sx_assess <- rbind(sx_assess, sx_arow(\"Homogeneity of regression slopes\",",
        "  \"stats::anova(common slopes vs all factor x covariate interactions)\", sx_st_p(sx_hs[[\"Pr(>F)\"]][2]), sx_rule_p, \"F\", sx_hs$F[2], sx_hs$Df[2],",
        "  sx_hs[[\"Pr(>F)\"]][2], n = nrow(sx_d)))",
        f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Assumption assessment\", data.frame(sx_assess, row.names = NULL), notes = {ASSESS_NOTE})",
        *_group_desc_lines(y, fs, conf, "These are NOT adjusted for the covariates; the covariate-adjusted means are in "
                                        "the 'Estimated marginal means' tables."),
        f"sx_result <- list(tables = sx_tabs, values = list(group_descriptives = sx_gd), {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


# ======================================================================= regression

def _rhs(ctx: Ctx, slot: str = "predictors") -> str:
    if ctx.opts.get("rhs"):
        return ctx.opts["rhs"]
    preds = ctx.aliases(slot)
    mode = ctx.opts.get("interactions", "none")
    if mode == "none" or len(preds) == 1:
        rhs = " + ".join(preds)
    elif mode == "two_way":
        rhs = f"({' + '.join(preds)})^2"
    else:
        if len(preds) > 4:
            raise AnalysisInputError("Full factorial is limited to 4 predictors.")
        rhs = " * ".join(preds)
    nl = ctx.aliases("nonlinear") if "nonlinear" in ctx.vars else []
    if nl:
        k = int(ctx.opts.get("nl_degree", 2))
        term = (f"poly({nl[0]}, {k}, raw = TRUE)" if ctx.opts.get("nl_type", "poly") == "poly"
                else f"splines::ns({nl[0]}, df = {k})")
        rhs = f"{rhs} + {term}" if rhs else term
    return rhs


def _main_effects_rhs(ctx: Ctx) -> str:
    return " + ".join(ctx.used("predictors", "nonlinear"))


def _slopes(ctx: Ctx, fit: str) -> list[str]:
    """Conditional (simple) slopes for each two-way interaction that has a continuous variable.
    With an explicit focal pair (discovery), only that pair."""
    focal = ctx.opts.get("focal")
    if focal:
        pairs = [tuple(focal)] if len(focal) == 2 else []
    else:
        preds = ctx.aliases("predictors")
        if ctx.opts.get("interactions", "none") == "none":
            return []
        pairs = [(a, b) for i, a in enumerate(preds) for b in preds[i + 1:]]
    L = []
    for a, b in pairs:
        x, m = (a, b) if not ctx.is_cat(a) else (b, a)
        if ctx.is_cat(x):
            continue
        if ctx.is_cat(m):
            at = ""
            note = "levels of the moderator"
        else:
            at = (f", at = list({m} = mean(sx_d${m}) + c(-1, 0, 1) * stats::sd(sx_d${m}))")
            note = "moderator at mean - 1 SD, mean, mean + 1 SD"
        L += [
            *([] if L else _EMM_NOTES_R),
            f"sx_et <- sx_emq(emmeans::emtrends({fit}, ~ {m}, var = \"{x}\"{at}))",
            "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(",
            f"  paste0(\"Conditional slopes of \", sx_names[[\"{x}\"]], \" by \", sx_names[[\"{m}\"]]),",
            f"  as.data.frame(summary(sx_et, infer = c(TRUE, TRUE), level = {ctx.num('conf')})),",
            f"  notes = sx_emnote(\"Slope of {x} at {note}; other predictors at their means / averaged over factor levels. "
            "Unadjusted p-values.\"))",
        ]
    return L


# C11: optional predictions at user-declared points: mean-response confidence interval and new-observation prediction
# interval (distinct quantities). "Stress = -1, 0, 1; Age = 40, 50, 60": one list per predictor, lists of equal length
# (or one value, repeated); unlisted predictors at their mean / reference (first) level.
PREDICT_AT = Option("predict_at", "Predictions at (optional)", "text", "",
                    help="e.g. Stress = -1, 0, 1; Age = 40, 50, 60. Gives the fitted mean with its confidence interval "
                         "and the prediction interval for one new observation at each point. Unlisted predictors are "
                         "held at their mean or reference category.")
_PREDICT_MAX = 50


def parse_predict_at(ds, vars_: dict[str, list[str]], text: str) -> list[tuple[str, list[Any]]]:
    """[(variable name, values)] of a predict_at text; AnalysisInputError on anything malformed (refused before R)."""
    from .eda import category_codes

    text = (text or "").strip()
    if not text:
        return []
    model = [n for s in ("predictors", "nonlinear") for n in vars_.get(s, [])]
    by_name = {n: n for n in model} | {ds.var(n).display_name: n for n in model}
    out: list[tuple[str, list[Any]]] = []
    for part in [p for p in text.split(";") if p.strip()]:
        if "=" not in part:
            raise AnalysisInputError(f"Predictions at: '{part.strip()}' must look like 'Variable = value, value'.")
        name, values = (x.strip() for x in part.split("=", 1))
        if name not in by_name:
            raise AnalysisInputError(f"Predictions at: '{name}' is not a predictor of this model.")
        n = by_name[name]
        if any(n == m for m, _ in out):
            raise AnalysisInputError(f"Predictions at: '{name}' is listed twice.")
        items = [v.strip() for v in values.split(",")]
        if not items or any(not v for v in items):
            raise AnalysisInputError(f"Predictions at: '{name}' needs a comma-separated list of values.")
        if ds.var(n).is_categorical:
            codes, labels = category_codes(ds, n)
            lab = {str(lb): lb for lb in labels} | {str(c): lb for c, lb in zip(codes, labels)}
            bad = [v for v in items if v not in lab]
            if bad:
                raise AnalysisInputError(f"Predictions at: {', '.join(bad)} is not a category of {name}.")
            out.append((n, [lab[v] for v in items]))
        else:
            try:
                nums = [float(v) for v in items]
            except ValueError:
                raise AnalysisInputError(f"Predictions at: '{name}' needs numbers.") from None
            if not all(math.isfinite(x) for x in nums):
                raise AnalysisInputError(f"Predictions at: '{name}' needs finite numbers.")
            out.append((n, nums))
    lengths = {len(v) for _, v in out} - {1}
    if len(lengths) > 1:
        raise AnalysisInputError("Predictions at: every list must have the same number of values (or one value).")
    if max([len(v) for _, v in out] + [1]) > _PREDICT_MAX:
        raise AnalysisInputError(f"Predictions at: at most {_PREDICT_MAX} points.")
    return out


def _check_linear(ds, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    parse_predict_at(ds, vars_, opts.get("predict_at", ""))


def _prediction_lines(ctx: Ctx, conf: str) -> list[str]:
    spec = parse_predict_at(ctx.ds, ctx.vars, ctx.opts.get("predict_at", ""))
    if not spec:
        return []
    k = max(len(v) for _, v in spec)
    listed = {ctx.a(n): v for n, v in spec}
    model = ctx.used("predictors", "nonlinear")
    cols = []
    for a in model:
        if a in listed:
            vals = listed[a] * (k if len(listed[a]) == 1 else 1)
            if ctx.is_cat(a):
                cols.append(f"{a} = factor({r_vec(vals)}, levels = levels(sx_d${a}))")
            else:
                cols.append(f"{a} = {r_vec(vals)}")
        else:
            cols.append(f"{a} = if (is.factor(sx_d${a})) factor(rep(levels(sx_d${a})[1], {k}), levels = levels(sx_d${a})) "
                        f"else rep(mean(sx_d${a}), {k})")
    return [
        "sx_nd <- data.frame(" + ", ".join(cols) + ")",
        "if (anyNA(sx_nd)) stop(\"Predictions at: a category is not observed in the analysed rows.\")",
        f"sx_pc <- stats::predict(sx_fit, sx_nd, interval = \"confidence\", level = {conf}, se.fit = TRUE)",
        f"sx_pp <- stats::predict(sx_fit, sx_nd, interval = \"prediction\", level = {conf})",
        "sx_ex <- Reduce(`|`, lapply(names(sx_nd), function(v) if (is.numeric(sx_nd[[v]])) sx_nd[[v]] < min(sx_d[[v]]) |",
        "  sx_nd[[v]] > max(sx_d[[v]]) else rep(FALSE, nrow(sx_nd))))",
        "sx_po <- cbind(sx_nd, data.frame(fit = sx_pc$fit[, \"fit\"], se_fit = sx_pc$se.fit, ci_low = sx_pc$fit[, \"lwr\"],",
        "  ci_high = sx_pc$fit[, \"upr\"], pi_low = sx_pp[, \"lwr\"], pi_high = sx_pp[, \"upr\"], extrapolation = sx_ex))",
        "for (sx_v in names(sx_nd)) if (is.factor(sx_po[[sx_v]])) sx_po[[sx_v]] <- as.character(sx_po[[sx_v]])",
        *_PI_STATUS_R,
        "names(sx_po)[seq_along(sx_nd)] <- unname(sx_names[names(sx_nd)])",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Predictions: mean (confidence) and new-observation (prediction) intervals\",",
        "  sx_po, notes = paste0(\"ci: confidence interval of the MEAN outcome at each point; pi: prediction interval for ONE \",",
        "  \"new observation (assumes independent, constant-variance Gaussian errors). Unlisted predictors at their mean / \",",
        "  \"reference category. extrapolation = TRUE: a value outside the observed range. Level \", " + conf + ", \". \",",
        "  sx_pi_note))",
    ]


# AUD10-07: the new-observation prediction interval carries the evidence about its own assumptions, computed on the
# SAME fit: the residual constant-variance (studentized Breusch-Pagan) and normality (Shapiro-Wilk) screens, the
# residual df, and per point the extrapolation flag. pi_status is "no_detected_concern" or "review_recommended" with
# the reasons; nothing is switched or adjusted automatically, and a screen that does not reject verifies nothing.
# Independence of the observations is design knowledge and is stated, never tested.
_PI_STATUS_R = [
    "sx_pi_bp <- tryCatch(lmtest::bptest(sx_fit), error = function(e) NULL)",
    "sx_pi_bpp <- if (is.null(sx_pi_bp)) NA_real_ else unname(sx_pi_bp$p.value)",
    "sx_pi_sw <- sx_shapiro(stats::residuals(sx_fit)); sx_pi_swp <- unname(sx_pi_sw[[\"p\"]])",
    "sx_pi_why <- c(if (isTRUE(sx_pi_bpp < 0.05)) sprintf(paste0(\"non-constant residual variance (Breusch-Pagan p = %.3g): \",",
    "    \"the interval's constant width may be wrong\"), sx_pi_bpp),",
    "  if (isTRUE(sx_pi_swp < 0.05)) sprintf(paste0(\"non-normal residuals (Shapiro-Wilk p = %.3g): the interval's \",",
    "    \"tail quantiles may be wrong\"), sx_pi_swp))",
    "sx_po$pi_status <- ifelse(sx_ex | length(sx_pi_why) > 0, \"review_recommended\", \"no_detected_concern\")",
    "sx_po$pi_review <- vapply(seq_len(nrow(sx_po)), function(i) paste(c(sx_pi_why,",
    "  if (sx_ex[i]) \"extrapolation beyond the observed predictor range\" else NULL), collapse = \"; \"), \"\")",
    "sx_pi_note <- paste0(\"pi_status: screens of the same fit, not proof of the assumptions: Breusch-Pagan (studentized) \",",
    "  \"p = \", if (is.na(sx_pi_bpp)) \"not available\" else format(signif(sx_pi_bpp, 3)), \", Shapiro-Wilk residual \",",
    "  \"normality p = \", if (is.na(sx_pi_swp)) \"not available (n < 3 or > 5000)\" else format(signif(sx_pi_swp, 3)),",
    "  \", residual df = \", stats::df.residual(sx_fit), \"; review_recommended when a screen rejects at 0.05 or the point \",",
    "  \"extrapolates. Independence of the observations is a design fact and is not checked.\")",
]


def _linear(ctx: Ctx) -> str:
    y = ctx.one("dependent")
    rhs = _rhs(ctx)
    conf = ctx.num("conf")
    n_main = len(ctx.used("predictors", "nonlinear"))
    L = _prologue(ctx, "dependent", "predictors", "nonlinear") + [
        f"sx_fit <- stats::lm({y} ~ {rhs}, data = sx_d)",
        "if (any(is.na(stats::coef(sx_fit)))) stop(\"The model is not identifiable (aliased coefficients): \",",
        "  paste(names(stats::coef(sx_fit))[is.na(stats::coef(sx_fit))], collapse = \", \"))",
        *_PERFECT_FIT_R, f"if (sx_perfect(sx_fit)) {_PERFECT_STOP}",
        "sx_s <- summary(sx_fit)",
        f"sx_ci <- stats::confint(sx_fit, level = {conf})",
        f"sx_std <- tryCatch(as.data.frame(effectsize::standardize_parameters(sx_fit, method = \"refit\", ci = {conf})),",
        "  error = function(e) NULL)",
        "sx_co <- as.data.frame(sx_s$coefficients)",
        "sx_beta <- if (is.null(sx_std)) rep(NA_real_, nrow(sx_co)) else sx_std$Std_Coefficient[match(rownames(sx_co), sx_std$Parameter)]",
        "sx_tabs <- list(sx_table(\"Coefficients\", data.frame(term = rownames(sx_co), estimate = sx_co[[1]], se = sx_co[[2]],",
        "  t = sx_co[[3]], p = sx_co[[4]], ci_low = sx_ci[, 1], ci_high = sx_ci[, 2], std_beta = sx_beta),",
        "  notes = paste0(\"Treatment (dummy) coding: each factor coefficient compares a level with the reference level. \",",
        "  \"std_beta: all variables standardized and the model refitted (effectsize).\")))",
        "sx_f <- sx_s$fstatistic",
        "sx_tabs[[2]] <- sx_table(\"Model fit\", data.frame(n = nrow(sx_d), R2 = sx_s$r.squared, adj_R2 = sx_s$adj.r.squared,",
        "  F = unname(sx_f[1]), df1 = unname(sx_f[2]), df2 = unname(sx_f[3]),",
        "  p = stats::pf(sx_f[1], sx_f[2], sx_f[3], lower.tail = FALSE), sigma = sx_s$sigma,",
        "  AIC = stats::AIC(sx_fit), BIC = stats::BIC(sx_fit)))",
        f"sx_tss <- sum((sx_d${y} - mean(sx_d${y}))^2)",
        "sx_dr <- stats::drop1(sx_fit, test = \"F\")[-1, , drop = FALSE]",
        "sx_tabs[[3]] <- sx_table(\"Term tests (nested model comparison)\", data.frame(term = rownames(sx_dr), df = sx_dr$Df,",
        "  F = sx_dr[[\"F value\"]], p = sx_dr[[\"Pr(>F)\"]], delta_R2 = sx_dr[[\"Sum of Sq\"]] / sx_tss),",
        "  notes = paste0(\"Each row compares the model with and without that term; terms contained in a higher-order \",",
        "  \"interaction are not tested on their own (marginality).\"))",
    ] + _slopes(ctx, "sx_fit") + _prediction_lines(ctx, conf) + _diagnostics(ctx, n_main) + [
        *ASSESS_R, *_LM_ASSESS,
        f"sx_ident <- sx_identity(sx_d, {y} ~ {rhs}, \"{y}\")",
        f"sx_result <- list(tables = sx_tabs, checks = sx_checks, identity = sx_ident, values = list(assessment = sx_assess), "
        f"{COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


# B-01 for OLS beyond the inherited Diagnostics table (whose inventory is kept: lm is a frozen backward-compatibility
# kind): Bonferroni outlier test on the externally studentized residuals, maximum leverage, model rank.
_LM_ASSESS = [
    "sx_rs <- stats::rstudent(sx_fit); sx_h <- stats::hatvalues(sx_fit); sx_rdf <- stats::df.residual(sx_fit) - 1",
    "sx_bp1 <- if (sx_rdf >= 1 && all(is.finite(sx_rs))) min(1, length(sx_rs) * 2 * stats::pt(-max(abs(sx_rs)), sx_rdf)) else NA_real_",
    "sx_assess <- rbind(",
    "  sx_arow(\"Outlying observation (largest |studentized residual|)\",",
    "    \"externally studentized residual, t on n - p - 1 df, Bonferroni over n (car::outlierTest convention)\",",
    "    sx_st_p(sx_bp1), \"Bonferroni p < .05: review recommended\",",
    "    \"t\", max(abs(sx_rs)), sx_rdf, sx_bp1, n = length(sx_rs)),",
    "  sx_arow(\"Leverage (largest hat value)\", \"stats::hatvalues\", if (max(sx_h) >= 1 - 1e-8) \"serious_concern\" else",
    "    \"no_detected_concern\", \"hat = 1: a point determines its own fitted value (serious); otherwise reported, no cutoff\",",
    "    value = max(sx_h), n = length(sx_h)),",
    "  sx_arow(\"Rank / aliasing\", \"QR rank of the model matrix\", \"no_detected_concern\",",
    "    \"full rank (aliased designs are refused before any result)\", value = sx_fit$rank, n = nrow(sx_d)))",
]


def _diagnostics(ctx: Ctx, n_main: int) -> list[str]:
    L = [
        "sx_res <- stats::residuals(sx_fit); sx_cook <- stats::cooks.distance(sx_fit)",
        "# B-01: Cook's distance is NaN at unit leverage (hat = 1); it is then not assessable for that row, never an error",
        "sx_cmax <- if (all(!is.finite(sx_cook))) NA_real_ else max(sx_cook[is.finite(sx_cook)])",
        "sx_bp <- lmtest::bptest(sx_fit)",
        "sx_sw <- sx_shapiro(sx_res)",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Diagnostics\", data.frame(",
        "  check = c(\"Breusch-Pagan (constant variance)\", \"Shapiro-Wilk (residual normality)\",",
        "    \"Cook's distance > 4/n (count)\", \"Max Cook's distance\"),",
        "  statistic = c(unname(sx_bp$statistic), sx_sw[[\"W\"]], sum(sx_cook > 4 / nrow(sx_d), na.rm = TRUE), sx_cmax),",
        "  p = c(sx_bp$p.value, sx_sw[[\"p\"]], NA, NA)),",
        "  notes = \"With large samples these tests flag trivial departures; read them with the residual plots.\")",
        "sx_checks <- character()",
        "if (isTRUE(sx_cmax > 1)) sx_checks <- c(sx_checks, \"At least one observation has Cook's distance > 1 (highly influential).\")",
        "if (any(stats::hatvalues(sx_fit) >= 1 - 1e-8)) sx_checks <- c(sx_checks, paste0(\"At least one observation has \",",
        "  \"leverage 1 (it alone determines a coefficient, e.g. the only row of a factor level); its Cook's distance and \",",
        "  \"standardized residual are undefined (left out of the Q-Q plot).\"))",
    ]
    if n_main >= 2:
        L += [
            f"sx_main <- stats::lm(stats::reformulate({r_vec(ctx.used('predictors', 'nonlinear'))}, response = sx_used[1]), data = sx_d)",
            "sx_v <- car::vif(sx_main)",
            "sx_vt <- if (is.matrix(sx_v)) data.frame(term = rownames(sx_v), GVIF = sx_v[, 1], df = sx_v[, 2],",
            "  GVIF_adj = sx_v[, 3]) else data.frame(term = names(sx_v), VIF = unname(sx_v))",
            "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Multicollinearity\", sx_vt,",
            "  notes = \"Computed on the main-effects model. GVIF_adj = GVIF^(1/(2 df)) is comparable to sqrt(VIF).\")",
            "if (any((if (is.matrix(sx_v)) sx_v[, 3]^2 else sx_v) > 10)) sx_checks <- c(sx_checks, \"VIF above 10: strong multicollinearity.\")",
        ]
    if ctx.plot_paths:
        L += [
            "sx_pd <- data.frame(fitted = stats::fitted(sx_fit), residual = sx_res, std_res = stats::rstandard(sx_fit))",
            "sx_p1 <- ggplot2::ggplot(sx_pd, ggplot2::aes(fitted, residual)) + ggplot2::geom_point(alpha = 0.35) +",
            "  ggplot2::geom_hline(yintercept = 0, linetype = 2) +",
            "  ggplot2::geom_smooth(method = \"loess\", formula = y ~ x, se = FALSE, colour = \"#b2182b\") +",
            "  ggplot2::labs(title = \"Residuals vs fitted\", x = \"Fitted values\", y = \"Residuals\") + ggplot2::theme_minimal()",
            f"ggplot2::ggsave({r_str(ctx.plot_paths[0])}, sx_p1, width = 6.5, height = 4.5, dpi = 120)",
            "sx_p2 <- ggplot2::ggplot(sx_pd[is.finite(sx_pd$std_res), , drop = FALSE], ggplot2::aes(sample = std_res)) +",
            "  ggplot2::stat_qq(alpha = 0.35) +",
            "  ggplot2::stat_qq_line(colour = \"#2166ac\") +",
            "  ggplot2::labs(title = \"Normal Q-Q plot of standardized residuals\", x = \"Theoretical quantiles\",",
            "    y = \"Standardized residuals\") + ggplot2::theme_minimal()",
            f"ggplot2::ggsave({r_str(ctx.plot_paths[1])}, sx_p2, width = 6.5, height = 4.5, dpi = 120)",
        ]
    return L


def _hierarchical(ctx: Ctx) -> str:
    y = ctx.one("dependent")
    blocks = [ctx.aliases(b) for b in ("block1", "block2", "block3") if ctx.aliases(b)]
    if len(blocks) < 2:
        raise AnalysisInputError("Hierarchical regression needs at least two blocks.")
    conf = ctx.num("conf")
    cumulative = []
    acc: list[str] = []
    for b in blocks:
        acc = acc + b
        cumulative.append(list(acc))
    L = _prologue(ctx, "dependent", "block1", "block2", "block3") + [
        "sx_fits <- list(" + ", ".join(f"stats::lm({y} ~ {' + '.join(c)}, data = sx_d)" for c in cumulative) + ")",
        "# C12: a step whose added columns are aliased has no F-change (0 df); a perfect final fit has no error term",
        "for (sx_k in seq_along(sx_fits)) if (any(is.na(stats::coef(sx_fits[[sx_k]])))) stop(\"Not estimable: step \", sx_k,",
        "  \" adds aliased (linearly dependent) columns: \", paste(names(stats::coef(sx_fits[[sx_k]]))[is.na(stats::coef(",
        "  sx_fits[[sx_k]]))], collapse = \", \"), \". Remove them or combine the blocks.\")",
        *_PERFECT_FIT_R, f"if (sx_perfect(sx_fits[[length(sx_fits)]])) {_PERFECT_STOP}",
        "sx_r2 <- vapply(sx_fits, function(m) summary(m)$r.squared, 0)",
        "# Each step vs the previous one (F-change uses that step's residual variance, as in SPSS)",
        "sx_cmp <- do.call(rbind, lapply(seq_along(sx_fits)[-1], function(k) {",
        "  a <- stats::anova(sx_fits[[k - 1]], sx_fits[[k]])",
        "  data.frame(F = a$F[2], Df = a$Df[2], Res.Df = a$Res.Df[2], p = a[[\"Pr(>F)\"]][2]) }))",
        "sx_f1 <- summary(sx_fits[[1]])$fstatistic",
        "sx_first <- c(F = unname(sx_f1[1]), df1 = unname(sx_f1[2]), df2 = unname(sx_f1[3]),",
        "  p = unname(stats::pf(sx_f1[1], sx_f1[2], sx_f1[3], lower.tail = FALSE)))",
        "sx_added <- c(" + ", ".join(_names_joined(b) for b in blocks) + ")",
        "sx_step <- data.frame(model = seq_along(sx_fits), added = sx_added, R2 = sx_r2,",
        "  adj_R2 = vapply(sx_fits, function(m) summary(m)$adj.r.squared, 0),",
        "  delta_R2 = c(sx_r2[1], diff(sx_r2)),",
        "  F_change = c(sx_first[[\"F\"]], sx_cmp$F), df1 = c(sx_first[[\"df1\"]], sx_cmp$Df),",
        "  df2 = c(sx_first[[\"df2\"]], sx_cmp$Res.Df), p_change = c(sx_first[[\"p\"]], sx_cmp$p))",
        "sx_step$f2 <- sx_step$delta_R2 / (1 - sx_step$R2)",
        "# C12: partial R2 of each step = (RSS_previous - RSS_step) / RSS_previous (step 1: previous = intercept only)",
        "sx_rss <- vapply(sx_fits, stats::deviance, 0)",
        f"sx_rss0 <- sum((sx_d${y} - mean(sx_d${y}))^2)",
        "sx_step$partial_R2 <- (c(sx_rss0, sx_rss[-length(sx_rss)]) - sx_rss) / c(sx_rss0, sx_rss[-length(sx_rss)])",
        "sx_step$log10_p_change <- stats::pf(sx_step$F_change, sx_step$df1, sx_step$df2, lower.tail = FALSE, log.p = TRUE) / log(10)",
        "sx_fit <- sx_fits[[length(sx_fits)]]",
        "sx_co <- as.data.frame(summary(sx_fit)$coefficients)",
        f"sx_ci <- stats::confint(sx_fit, level = {conf})",
        "sx_tabs <- list(",
        "  sx_table(\"Hierarchical steps\", sx_step, notes = paste0(\"Each step's F-change compares it with the previous model \",",
        "    \"(step 1 with the intercept-only model). All models use the same complete cases. f2 = delta R2 / (1 - R2 of that \",",
        "    \"step): INCREMENTAL f2 of the added block (for step 1 it equals the global f2 = R2 / (1 - R2)). partial_R2 = \",",
        "    \"(RSS before - RSS after) / RSS before, not the change in R2.\")),",
        "  sx_table(\"Coefficients (final model)\", data.frame(term = rownames(sx_co), estimate = sx_co[[1]], se = sx_co[[2]],",
        "    t = sx_co[[3]], p = sx_co[[4]], ci_low = sx_ci[, 1], ci_high = sx_ci[, 2])))",
        f"sx_result <- list(tables = sx_tabs, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _names_joined(aliases: list[str]) -> str:
    return "paste(sx_names[" + r_vec(aliases) + "], collapse = \", \")"


def _event_lines(ctx: Ctx, y: str) -> list[str]:
    """Binary outcome coding: the user's event category, else the second category (v1.0 default)."""
    ev = ctx.opts.get("event")
    if ev is None:
        return ["sx_d$sx_event <- as.integer(sx_y == sx_lv[2])  # event = second category (default)",
                "sx_event_label <- as.character(sx_lv[2])"]
    name = ctx.vars["dependent"][0]
    if ctx.ds.var(name).is_categorical:
        lab = factor_label(ctx.ds, name, ev)
        return [f"sx_event_label <- {r_str(lab)}  # event chosen by the user",
                "sx_d$sx_event <- as.integer(as.character(sx_y) == sx_event_label)"]
    return [f"sx_d$sx_event <- as.integer(sx_y == {r_num(ev)})  # event chosen by the user",
            f"sx_event_label <- {r_str(_fmt_code(ev))}"]


def _fmt_code(c: Any) -> str:
    return str(int(c)) if isinstance(c, float) and c.is_integer() else str(c)


def _category_probability_lines(ctx: Ctx, predict: str) -> list[str]:
    """C41 / C42: predicted category probabilities across the first predictor (5 points over its observed range, or
    every level), other predictors at their mean / reference level; `predict` is the R call giving the n x K matrix for
    `sx_nd`. Every row must sum to 1 (checked here and again by the typed record)."""
    preds = ctx.aliases("predictors")
    focal, others = preds[0], preds[1:]
    return [
        f"sx_gb <- lapply(sx_d[, {r_vec(others) if others else 'character(0)'}, drop = FALSE],",
        "  function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
        f"sx_fv <- sx_d${focal}",
        "sx_fx <- if (is.factor(sx_fv)) factor(levels(sx_fv), levels = levels(sx_fv)) else seq(min(sx_fv), max(sx_fv), length.out = 5)",
        f"sx_nd <- do.call(data.frame, c(list({focal} = sx_fx), sx_gb))",
        f"sx_P <- {predict}",
        "if (is.null(dim(sx_P))) sx_P <- matrix(sx_P, nrow = 1)",
        "if (any(abs(rowSums(sx_P) - 1) > 1e-9)) stop(\"Predicted category probabilities do not sum to 1.\")",
        "sx_pp <- data.frame(sx_nd[, 1, drop = FALSE], matrix(sx_P, nrow = nrow(sx_nd)), check.names = FALSE)",
        "names(sx_pp) <- c(sx_names[[names(sx_nd)[1]]], paste0(\"P_\", colnames(sx_P)))",
        "if (is.factor(sx_pp[[1]])) sx_pp[[1]] <- as.character(sx_pp[[1]])",
        "sx_held <- if (length(sx_gb)) paste(sprintf(\"%s = %s\", sx_names[names(sx_gb)], vapply(sx_gb, function(v)",
        "  if (is.factor(v)) as.character(v) else format(signif(v, 4)), \"\")), collapse = \"; \") else \"none\"",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Predicted category probabilities\", sx_pp, notes = paste0(\"Model \",",
        "  \"probabilities of each outcome category (they sum to 1 in every row) across \", sx_names[[names(sx_nd)[1]]],",
        "  \"; other predictors held at: \", sx_held, \".\"))",
    ]


def _ordinal_reg(ctx: Ctx) -> str:
    """Cumulative-logit (proportional odds) model, ordinal::clm. P(Y <= j) = logit^-1(theta_j - x'b),
    so a positive coefficient shifts responses towards HIGHER categories."""
    from .eda import category_codes

    y = ctx.one("dependent")
    rhs = _rhs(ctx)
    conf = ctx.num("conf")
    _codes, labels = category_codes(ctx.ds, ctx.vars["dependent"][0])
    direction = ctx.ds.var(ctx.vars["dependent"][0]).coding_direction
    L = _prologue(ctx, "dependent", "predictors") + [
        f"sx_d${y} <- droplevels(factor(as.character(sx_d${y}), levels = {r_vec(labels)}, ordered = TRUE))",
        "if (nlevels(sx_d$" + y + ") < 3) stop(\"An ordinal outcome needs at least three observed categories.\")",
        f"sx_form <- {y} ~ {rhs}",
        "sx_fit <- ordinal::clm(sx_form, data = sx_d, link = \"logit\")",
        "sx_null <- ordinal::clm(" + y + " ~ 1, data = sx_d, link = \"logit\")",
        "sx_checks <- character()",
        "if (!identical(as.integer(sx_fit$convergence$code), 0L)) sx_checks <- c(sx_checks, paste(\"Convergence problem:\",",
        "  paste(sx_fit$convergence$messages, collapse = \" \")))",
        "if (any(is.na(sx_fit$beta))) stop(\"The model is not identifiable (aliased coefficients).\")",
        "sx_co <- as.data.frame(coef(summary(sx_fit)))",
        "sx_isb <- rownames(sx_co) %in% names(sx_fit$beta)",
        f"sx_z <- stats::qnorm(1 - (1 - {conf}) / 2)",
        "sx_b <- sx_co[sx_isb, , drop = FALSE]; sx_th <- sx_co[!sx_isb, , drop = FALSE]",
        "sx_small <- min(table(sx_d$" + y + "))",
        "if (sx_small < 10) sx_checks <- c(sx_checks, sprintf(\"The smallest outcome category has only %d rows.\", sx_small))",
        "sx_po <- sx_po_check(sx_fit, sx_form, sx_d)",
        "sx_po_bad <- sx_po[sx_po$status == \"not tested\", , drop = FALSE]",
        "if (nrow(sx_po_bad)) sx_checks <- c(sx_checks, paste0(\"Proportional-odds check: not tested for \",",
        "  paste0(sx_po_bad$term, \" (\", sx_po_bad$reason, \")\", collapse = \"; \"),",
        "  \". For these terms the assumption was not checked, which does not mean it holds.\"))",
        "sx_po_apx <- sx_po[sx_po$status == \"approximate\", , drop = FALSE]",
        "if (nrow(sx_po_apx)) sx_checks <- c(sx_checks, paste0(\"Proportional-odds check: approximate only for \",",
        "  paste0(sx_po_apx$term, \" (\", sx_po_apx$reason, \")\", collapse = \"; \"), \". Treat these p-values with caution.\"))",
        "sx_dr <- stats::drop1(sx_fit, test = \"Chisq\")[-1, , drop = FALSE]",
        "sx_tabs <- list(",
        "  sx_table(\"Coefficients (cumulative logit)\", data.frame(term = rownames(sx_b), B = sx_b[[1]], se = sx_b[[2]],",
        "    z = sx_b[[3]], p = sx_b[[4]], odds_ratio = exp(sx_b[[1]]), or_ci_low = exp(sx_b[[1]] - sx_z * sx_b[[2]]),",
        "    or_ci_high = exp(sx_b[[1]] + sx_z * sx_b[[2]])),",
        "    notes = paste0(\"Category order: \", paste(levels(sx_d$" + y + "), collapse = \" < \"), \". A positive B (OR > 1) \",",
        "      \"means higher categories are more likely. Proportional-odds model: one OR for every cut-point. \",",
        "      \"OR CIs: Wald.\"" + (f", \" Coding direction: {direction}.\"" if direction else "") + ")),",
        "  sx_table(\"Thresholds (cut-points)\", data.frame(cut = rownames(sx_th), estimate = sx_th[[1]], se = sx_th[[2]])),",
        "  sx_table(\"Term tests (likelihood-ratio)\", data.frame(term = rownames(sx_dr), df = sx_dr$Df, LR_chi2 = sx_dr$LRT,",
        "    p = sx_dr[[\"Pr(>Chi)\"]]), notes = \"drop1(): nested model comparisons; marginality respected.\"),",
        "  sx_table(\"Model fit\", data.frame(n = nrow(sx_d), categories = nlevels(sx_d$" + y + "), logLik = as.numeric(stats::logLik(sx_fit)),",
        "    AIC = stats::AIC(sx_fit), BIC = stats::BIC(sx_fit),",
        "    LR_chi2 = 2 * (as.numeric(stats::logLik(sx_fit)) - as.numeric(stats::logLik(sx_null))),",
        "    df = attr(stats::logLik(sx_fit), \"df\") - attr(stats::logLik(sx_null), \"df\"),",
        "    McFadden_R2 = 1 - as.numeric(stats::logLik(sx_fit)) / as.numeric(stats::logLik(sx_null)),",
        "    max_gradient = sx_fit$maxGradient, condition_hessian = sx_fit$cond.H, converged = identical(as.integer(sx_fit$convergence$code), 0L))))",
        "sx_tabs[[5]] <- sx_table(\"Proportional-odds check (category-specific effects; ordinal::nominal_test)\", sx_po,",
        "  notes = paste0(\"Each row frees one term's effect to differ across the cut-points (ordinal::clm with \",",
        "    \"nominal = ~term, as ordinal::nominal_test does) and compares it with the fitted model by a likelihood-ratio \",",
        "    \"test. A small p suggests the effect departs from proportional odds, subject to the model and the \",",
        "    \"chi-square approximation (unreliable with sparse categories); a large p does not prove it holds. \",",
        "    \"For an interaction term the test frees all columns of that term's own design (cell coding), so its df \",",
        "    \"can exceed the term's df. The global row frees every term at once. 'approximate': the likelihood converged \",",
        "    \"but some parameters are not uniquely determined, so df is uncertain. 'not tested' rows give the specific reason.\"))",
        "if (any(sx_po$status == \"tested\" & sx_po$p < 0.05)) sx_checks <- c(sx_checks, paste0(\"The proportional-odds \",",
        "  \"assumption is doubtful for: \", paste(sx_po$term[sx_po$status == \"tested\" & sx_po$p < 0.05], collapse = \", \"),",
        "  \" (p < .05).\"))",
        *_category_probability_lines(ctx, "stats::predict(sx_fit, newdata = sx_nd, type = \"prob\")$fit"),
        f"sx_ident <- sx_identity(sx_d, sx_form, \"{y}\")",
        f"sx_result <- list(tables = sx_tabs, checks = sx_checks, identity = sx_ident, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _multinom_reg(ctx: Ctx) -> str:
    """Baseline-category logit model, nnet::multinom: one set of coefficients per non-reference category.
    B2-STAT-D03 (v1.4.0-beta.3): fitted by multinomial rule 2 (analysis.multinom_rule): nnet, then Newton-Raphson to
    the maximum likelihood with a stationarity check; covariance from the equilibrated Hessian; Type II term tests
    with every reduced model fitted by the same rule. Results of earlier versions keep their own stored script."""
    from .eda import category_codes
    from .multinom_rule import MULTINOM_R_HELPERS, MULTINOM_TYPE2_R

    name = ctx.vars["dependent"][0]
    y = ctx.one("dependent")
    rhs = _rhs(ctx)
    conf = ctx.num("conf")
    _codes, labels = category_codes(ctx.ds, name)
    ref = ctx.opts.get("reference")
    ref_lab = factor_label(ctx.ds, name, ref) if ref is not None else labels[0]
    L = _prologue(ctx, "dependent", "predictors") + [
        f"sx_d${y} <- droplevels(factor(as.character(sx_d${y}), levels = {r_vec(labels)}))",
        f"sx_ref <- {r_str(ref_lab)}",
        f"if (!(sx_ref %in% levels(sx_d${y}))) stop(\"The reference category is not observed in the analysed rows.\")",
        f"sx_d${y} <- stats::relevel(sx_d${y}, ref = sx_ref)",
        f"if (nlevels(sx_d${y}) < 3) stop(\"A multinomial outcome needs at least three observed categories.\")",
        f"sx_absent <- setdiff({r_vec(labels)}, levels(sx_d${y}))",
        f"sx_form <- {y} ~ {rhs}",
        MULTINOM_R_HELPERS + MULTINOM_TYPE2_R.rstrip("\n"),   # B2-STAT-D03: fitting rule 2 (analysis.multinom_rule)
        "sx_fit <- sx_multinom(sx_form, data = sx_d, Hess = TRUE, model = TRUE)",
        "sx_null <- sx_multinom(" + y + " ~ 1, data = sx_d)",
        "sx_checks <- character()",
        "if (length(sx_absent)) sx_checks <- c(sx_checks, paste0(\"Categories not observed in the analysed rows were \",",
        "  \"dropped (no parameters estimated for them): \", paste(sx_absent, collapse = \", \"), \". Observed: \",",
        f"  paste(levels(sx_d${y}), collapse = \", \"), \".\"))",
        "sx_mn_msg <- function(m, what) if (m$convergence == 0) character() else paste0(\"The \", what, \" did not \",",
        "  \"converge to the maximum likelihood [\", m$sx_mn$id, \"]: \", m$sx_mn$reason, \". Its estimates are not \",",
        "  \"maximum-likelihood estimates.\")",
        "sx_checks <- c(sx_checks, sx_mn_msg(sx_fit, \"model\"), sx_mn_msg(sx_null, \"intercept-only (null) model\"))",
        "sx_cf <- stats::coef(sx_fit); if (is.null(dim(sx_cf))) sx_cf <- matrix(sx_cf, nrow = 1, dimnames = list(levels(sx_d$" + y + ")[2], names(sx_cf)))",
        "sx_V <- tryCatch(sx_mn_vcov(sx_fit), error = function(e) NULL)",
        "if (is.null(sx_V)) stop(\"The information matrix is singular: some coefficients cannot be estimated (sparse categories or separation).\")",
        "sx_se <- matrix(sqrt(pmax(diag(sx_V), 0)), nrow = nrow(sx_cf), byrow = TRUE)",
        f"sx_z <- stats::qnorm(1 - (1 - {conf}) / 2)",
        "sx_rows <- expand.grid(term = colnames(sx_cf), category = rownames(sx_cf), stringsAsFactors = FALSE)",
        "sx_B <- as.vector(t(sx_cf)); sx_SE <- as.vector(t(sx_se))",
        "sx_tab <- data.frame(comparison_category = sx_rows$category, term = sx_rows$term, B = sx_B, se = sx_SE,",
        "  z = sx_B / sx_SE, p = 2 * stats::pnorm(-abs(sx_B / sx_SE)), RRR = exp(sx_B), ci_low = exp(sx_B - sx_z * sx_SE),",
        "  ci_high = exp(sx_B + sx_z * sx_SE), reference_category = sx_ref)",
        "sx_an <- tryCatch(sx_mn_type2(sx_fit), error = function(e) NULL)",
        "if (!is.null(sx_an) && any(nzchar(sx_an$flag))) sx_checks <- c(sx_checks, paste0(\"Term test(s) \",",
        "  paste(sx_an$term[nzchar(sx_an$flag)], collapse = \", \"), \": a reduced model \", sx_an$flag[nzchar(sx_an$flag)][1], \".\"))",
        "sx_small <- min(table(sx_d$" + y + "))",
        "if (sx_small < 10) sx_checks <- c(sx_checks, sprintf(\"The smallest outcome category has only %d rows.\", sx_small))",
        "if (any(!is.finite(sx_SE)) || any(sx_SE > 50)) sx_checks <- c(sx_checks, \"Very large standard errors: possible separation (a category never or always occurs for some predictor values).\")",
        "sx_tabs <- list(",
        "  sx_table(\"Coefficients (baseline-category logits)\", sx_tab, notes = paste0(\"Each block compares one category with \",",
        "    \"the reference category '\", sx_ref, \"'. RRR = relative risk ratio (odds of that category vs the reference). \",",
        "    \"Categories are unordered. Wald z tests and CIs (Hessian).\")),",
        "  sx_table(\"Model fit\", data.frame(n = nrow(sx_d), categories = nlevels(sx_d$" + y + "), deviance = sx_fit$deviance,",
        "    logLik = as.numeric(stats::logLik(sx_fit)), AIC = sx_fit$AIC, BIC = stats::BIC(sx_fit), LR_chi2 = sx_null$deviance - sx_fit$deviance, df = sx_fit$edf - sx_null$edf,",
        "    p = stats::pchisq(sx_null$deviance - sx_fit$deviance, sx_fit$edf - sx_null$edf, lower.tail = FALSE),",
        "    McFadden_R2 = 1 - sx_fit$deviance / sx_null$deviance, converged = sx_fit$convergence == 0)))",
        "if (!is.null(sx_an)) sx_tabs[[3]] <- sx_table(\"Term tests (likelihood-ratio, Type II)\", data.frame(term = sx_an$term,",
        "  LR_chi2 = sx_an$LR_chi2, df = sx_an$df, p = sx_an$p),",
        "  notes = paste0(\"Joint test of each term over all outcome contrasts: Type II as defined by car::Anova (the term \",",
        "    \"against the model without it and its higher-order relatives); every reduced model fitted and checked with \",",
        "    \"the same rule as the model (nnet::multinom, then Newton-Raphson to the maximum likelihood).\"))",
        *_category_probability_lines(ctx, "stats::predict(sx_fit, newdata = sx_nd, type = \"probs\")"),
        f"sx_ident <- sx_identity(sx_d, sx_form, \"{y}\")",
        "sx_result <- list(tables = sx_tabs, checks = sx_checks, identity = sx_ident, values = list(",
        "  multinom_fit = sx_fit$sx_mn, multinom_null_fit = sx_null$sx_mn),   # B2-STAT-D03: rule-2 stationarity check",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _check_likert(ds, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    from ..core.variables import Storage

    for n in vars_.get("dependent", []):
        if ds.var(n).storage is not Storage.NUMERIC:
            raise AnalysisInputError(f"{ds.var(n).display_name} has text categories: the Gaussian side of the "
                                     "comparison needs numeric codes.")
        if len(ds.levels(n)) < 3:
            raise AnalysisInputError(f"{ds.var(n).display_name} needs at least three ordered categories.")


def _likert_sensitivity(ctx: Ctx) -> str:
    """§17.3: the same numeric ordinal outcome as Gaussian (numeric codes) and as ordinal (clm).
    The two models answer on different scales; the comparison is about direction, significance,
    assumptions and predictions, never about equating coefficients."""
    from .eda import category_codes

    name = ctx.vars["dependent"][0]
    y = ctx.one("dependent")
    rhs = _rhs(ctx)
    codes, labels = category_codes(ctx.ds, name)
    first = ctx.aliases("predictors")[0]
    L = _prologue(ctx, "dependent", "predictors") + [
        f"sx_codes <- {r_vec(codes)}; sx_labels <- {r_vec(labels)}",
        f"sx_d$sx_num <- sx_codes[match(as.character(sx_d${y}), sx_labels)]  # explicit label -> code map (no factor indexes)",
        f"sx_d$sx_ord <- droplevels(factor(as.character(sx_d${y}), levels = sx_labels, ordered = TRUE))",
        f"sx_lm <- stats::lm(sx_num ~ {rhs}, data = sx_d)",
        f"sx_clm <- ordinal::clm(sx_ord ~ {rhs}, data = sx_d, link = \"logit\")",
        "sx_a <- as.data.frame(coef(summary(sx_lm)))[-1, , drop = FALSE]",
        "sx_b <- as.data.frame(coef(summary(sx_clm)))[names(sx_clm$beta), , drop = FALSE]",
        "sx_cmp <- data.frame(term = rownames(sx_a), gaussian_B = sx_a[[1]], gaussian_p = sx_a[[4]],",
        "  ordinal_log_odds = sx_b[rownames(sx_a), 1], ordinal_OR = exp(sx_b[rownames(sx_a), 1]), ordinal_p = sx_b[rownames(sx_a), 4])",
        "sx_cmp$same_direction <- sign(sx_cmp$gaussian_B) == sign(sx_cmp$ordinal_log_odds)",
        f"sx_cmp$same_significance <- (sx_cmp$gaussian_p < {1 - float(ctx.opts['conf']):.10g}) == (sx_cmp$ordinal_p < {1 - float(ctx.opts['conf']):.10g})",
        "# predictions across the first predictor (others at mean / first category): mean code vs expected code",
        f"sx_fv <- sx_d${first}",
        "sx_grid <- if (is.factor(sx_fv)) factor(levels(sx_fv), levels = levels(sx_fv)) else seq(min(sx_fv), max(sx_fv), length.out = 5)",
        f"sx_others <- setdiff(all.vars(stats::reformulate(\"{rhs}\")), \"{first}\")",
        "sx_held <- lapply(sx_d[, sx_others, drop = FALSE], function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
        f"sx_nd <- do.call(data.frame, c(list({first} = sx_grid), sx_held))",
        "sx_P <- stats::predict(sx_clm, newdata = sx_nd, type = \"prob\")$fit",
        "sx_obs_codes <- sx_codes[match(levels(sx_d$sx_ord), sx_labels)]",
        "sx_pred <- data.frame(x = sx_grid, gaussian_mean_code = stats::predict(sx_lm, sx_nd),",
        "  ordinal_expected_code = as.vector(sx_P %*% sx_obs_codes), ordinal_most_likely = levels(sx_d$sx_ord)[max.col(sx_P)])",
        "names(sx_pred)[1] <- sx_names[[\"" + first + "\"]]",
        "sx_res <- stats::residuals(sx_lm)",
        "sx_sw <- sx_shapiro(if (length(sx_res) > 5000) sx_res[seq(1, length(sx_res), length.out = 5000)] else sx_res)",
        f"sx_po <- sx_po_check(sx_clm, sx_ord ~ {rhs}, sx_d)",
        "sx_po_ok <- sx_po[sx_po$status == \"tested\" & sx_po$term != \"All terms (global test)\", , drop = FALSE]",
        "sx_po_min <- if (nrow(sx_po_ok)) min(sx_po_ok$p) else NA_real_",
        "sx_assume <- data.frame(model = c(\"Gaussian (numeric codes)\", \"Ordinal (cumulative logit)\"),",
        "  key_assumption = c(\"Equal spacing of categories; normal, constant-variance residuals; predictions can fall between or outside the categories\",",
        "    \"Proportional odds (one effect for every cut-point); categories only ordered, not spaced\"),",
        "  check = c(paste0(\"Shapiro-Wilk W = \", signif(sx_sw[[\"W\"]], 3), \", p = \", signif(sx_sw[[\"p\"]], 3)),",
        "    if (is.na(sx_po_min)) paste0(\"proportional-odds check not available: \", paste(unique(sx_po$reason), collapse = \"; \"))",
        "    else paste0(\"smallest term proportional-odds p = \", signif(sx_po_min, 3), \" (\", sum(sx_po$status == \"tested\"), \" of \",",
        "      nrow(sx_po), \" tests estimable)\")),",
        "  AIC_not_comparable = c(stats::AIC(sx_lm), stats::AIC(sx_clm)))",
        "sx_agree <- all(sx_cmp$same_direction, na.rm = TRUE) && all(sx_cmp$same_significance, na.rm = TRUE)",
        "sx_note <- if (sx_agree) \"The two treatments agree on the direction and significance of every term.\" else",
        "  \"The Gaussian and ordinal treatments DISAGREE on the direction or significance of at least one term: conclusions depend on how the outcome is treated.\"",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Gaussian vs ordinal: estimated relationships\", sx_cmp, notes = paste0(\"gaussian_B = change in the mean \",",
        "    \"numeric code per unit (or vs the reference category); ordinal = cumulative log-odds of a higher category. \",",
        "    \"The scales differ: compare direction and significance, not the size of the numbers.\")),",
        "  sx_table(\"Predictions\", sx_pred, notes = \"Mean code (Gaussian) vs expected code = sum of code x predicted probability (ordinal).\"),",
        "  sx_table(\"Model assumptions\", sx_assume, notes = \"AIC values come from different likelihoods (continuous vs categorical) and are NOT comparable.\")),",
        "  notes = sx_note, checks = if (sx_agree) character() else sx_note,",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _logistic(ctx: Ctx) -> str:
    y = ctx.one("dependent")
    rhs = _rhs(ctx)
    conf = ctx.num("conf")
    preds = ctx.aliases("predictors")
    focal = preds[0]
    others = preds[1:]
    L = _prologue(ctx, "dependent", "predictors") + [
        f"sx_y <- sx_d${y}",
        "sx_lv <- if (is.factor(sx_y)) levels(sx_y) else sort(unique(sx_y))",
        "if (length(sx_lv) != 2) stop(\"The outcome must have exactly two values in the analysed data.\")",
        *_event_lines(ctx, y),
        f"sx_form <- sx_event ~ {rhs}",
        "sx_fit <- stats::glm(sx_form, data = sx_d, family = stats::binomial())",
        "if (any(is.na(stats::coef(sx_fit)))) stop(\"The model is not identifiable (aliased coefficients): \",",
        "  paste(names(stats::coef(sx_fit))[is.na(stats::coef(sx_fit))], collapse = \", \"))",
        "sx_sep <- stats::glm(sx_form, data = sx_d, family = stats::binomial(), method = detectseparation::detect_separation)",
        "sx_checks <- character()",
        "if (isTRUE(sx_sep$outcome)) sx_checks <- c(sx_checks, paste0(\"Separation detected (infinite estimates for: \",",
        "  paste(names(sx_sep$coefficients)[is.infinite(sx_sep$coefficients)], collapse = \", \"),",
        "  \"). Coefficients, odds ratios and CIs for these terms are not trustworthy.\"))",
        "if (!sx_fit$converged) sx_checks <- c(sx_checks, \"The model did not converge.\")",
        "sx_ci_method <- \"profile likelihood\"",
        f"sx_ci <- tryCatch(suppressMessages(stats::confint(sx_fit, level = {conf})), error = function(e) {{",
        f"  sx_ci_method <<- \"Wald (profile likelihood failed)\"; stats::confint.default(sx_fit, level = {conf}) }})",
        "sx_ci <- matrix(sx_ci, ncol = 2)",
        "sx_co <- as.data.frame(summary(sx_fit)$coefficients)",
        "sx_events <- sum(sx_d$sx_event); sx_nonevents <- nrow(sx_d) - sx_events",
        "sx_epp <- min(sx_events, sx_nonevents) / max(1, length(stats::coef(sx_fit)) - 1)",
        "if (sx_epp < 10) sx_checks <- c(sx_checks, sprintf(\"Only %.1f events per estimated parameter; estimates may be unstable.\", sx_epp))",
        "sx_ph <- stats::fitted(sx_fit)",
        "sx_tabs <- list(",
        "  sx_table(\"Coefficients\", data.frame(term = rownames(sx_co), B = sx_co[[1]], se = sx_co[[2]], z = sx_co[[3]],",
        "    p = sx_co[[4]], odds_ratio = exp(sx_co[[1]]), or_ci_low = exp(sx_ci[, 1]), or_ci_high = exp(sx_ci[, 2])),",
        "    notes = paste0(\"Modelled event: \", sx_names[[sx_used[1]]], \" = \", sx_event_label, \". OR CIs: \", sx_ci_method, \".\")),",
        "  sx_table(\"Model fit\", data.frame(n = nrow(sx_d), events = sx_events, non_events = sx_nonevents,",
        "    null_deviance = sx_fit$null.deviance, residual_deviance = sx_fit$deviance,",
        "    LR_chi2 = sx_fit$null.deviance - sx_fit$deviance, df = sx_fit$df.null - sx_fit$df.residual,",
        "    p = stats::pchisq(sx_fit$null.deviance - sx_fit$deviance, sx_fit$df.null - sx_fit$df.residual, lower.tail = FALSE),",
        "    AIC = stats::AIC(sx_fit), BIC = stats::BIC(sx_fit),",
        "    Tjur_R2 = mean(sx_ph[sx_d$sx_event == 1]) - mean(sx_ph[sx_d$sx_event == 0]),",
        "    McFadden_R2 = 1 - sx_fit$deviance / sx_fit$null.deviance,",
        "    events_per_parameter = sx_epp, separation = isTRUE(sx_sep$outcome), converged = sx_fit$converged)))",
        "sx_dr <- stats::drop1(sx_fit, test = \"LRT\")[-1, , drop = FALSE]",
        "sx_tabs[[3]] <- sx_table(\"Term tests (likelihood-ratio)\", data.frame(term = rownames(sx_dr), df = sx_dr$Df,",
        "  LR_chi2 = sx_dr$LRT, p = sx_dr[[\"Pr(>Chi)\"]]), notes = \"Nested model comparisons; marginality respected.\")",
        "# Predicted probabilities across the first predictor; others held at mean / reference level",
        f"sx_grid_base <- lapply(sx_d[, {r_vec(others) if others else 'character(0)'}, drop = FALSE],",
        "  function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
        f"sx_fv <- sx_d${focal}",
        "sx_fx <- if (is.factor(sx_fv)) factor(levels(sx_fv), levels = levels(sx_fv)) else",
        "  seq(min(sx_fv), max(sx_fv), length.out = 100)",
        f"sx_nd <- do.call(data.frame, c(list({focal} = sx_fx), sx_grid_base))",
        "sx_pr <- stats::predict(sx_fit, newdata = sx_nd, type = \"link\", se.fit = TRUE)",
        f"sx_zc <- stats::qnorm(1 - (1 - {conf}) / 2)",
        "sx_nd$probability <- stats::plogis(sx_pr$fit)",
        "sx_nd$ci_low <- stats::plogis(sx_pr$fit - sx_zc * sx_pr$se.fit)",
        "sx_nd$ci_high <- stats::plogis(sx_pr$fit + sx_zc * sx_pr$se.fit)",
        "sx_show <- if (is.factor(sx_fv)) sx_nd else sx_nd[round(seq(1, 100, length.out = 6)), ]",
        "sx_held <- if (length(sx_grid_base)) paste(sprintf(\"%s = %s\", sx_names[names(sx_grid_base)],",
        "  vapply(sx_grid_base, function(v) if (is.factor(v)) as.character(v) else format(signif(v, 4)), \"\")), collapse = \"; \") else \"none\"",
        "sx_tabs[[4]] <- sx_table(\"Predicted probabilities\", sx_show,",
        f"  notes = paste0(\"Varying \", sx_names[[\"{focal}\"]], \"; other predictors held at: \", sx_held, \". CI on the logit scale, back-transformed.\"))",
    ]
    if ctx.plot_paths:
        L += [
            f"sx_p <- ggplot2::ggplot(sx_nd, ggplot2::aes(x = {focal}, y = probability)) +",
            "  (if (is.factor(sx_fv)) list(ggplot2::geom_point(size = 3), ggplot2::geom_errorbar(ggplot2::aes(ymin = ci_low, ymax = ci_high), width = 0.15))",
            "   else list(ggplot2::geom_ribbon(ggplot2::aes(ymin = ci_low, ymax = ci_high), alpha = 0.2), ggplot2::geom_line(linewidth = 1))) +",
            "  ggplot2::coord_cartesian(ylim = c(0, 1)) +",
            "  ggplot2::labs(title = \"Predicted probability\", subtitle = paste0(\"Others held at: \", sx_held),",
            f"    x = sx_names[[\"{focal}\"]], y = paste0(\"P(\", sx_names[[sx_used[1]]], \" = \", sx_event_label, \")\")) +",
            "  ggplot2::theme_minimal()",
            f"ggplot2::ggsave({r_str(ctx.plot_paths[0])}, sx_p, width = 6.5, height = 4.5, dpi = 120)",
        ]
    L += [   # C40: typed facts outside the (frozen, ATA-005) table inventory: separated terms, CI method, coding
        *ASSESS_R,
        "sx_ck <- stats::cooks.distance(sx_fit)",
        "sx_assess <- sx_arow(\"Influence (largest Cook's distance)\", \"stats::cooks.distance on the binomial GLM\",",
        "  if (any(!is.finite(sx_ck))) \"not_assessable\" else if (max(sx_ck) > 1) \"review_recommended\" else \"no_detected_concern\",",
        "  \"> 1: review recommended (inherited heuristic, not a universal cutoff)\", value = max(sx_ck), n = nrow(sx_d))",
        "sx_values <- list(separated = I(names(sx_sep$coefficients)[is.infinite(sx_sep$coefficients)]),",
        "  or_ci_method = sx_ci_method, event = sx_event_label,",
        "  reference = setdiff(as.character(sx_lv), as.character(sx_event_label))[1], assessment = sx_assess)",
        "sx_ident <- sx_identity(sx_d, sx_form, \"sx_event\")",
        f"sx_result <- list(tables = sx_tabs, checks = sx_checks, identity = sx_ident, values = sx_values, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


# ========================================================================= mediation

def _mediation(ctx: Ctx) -> str:
    x, m, y = ctx.one("x"), ctx.one("mediator"), ctx.one("dependent")
    covs = ctx.aliases("covariates")
    cv = "".join(f" + {c}" for c in covs)
    B, seed, conf = int(ctx.opts["boot"]), int(ctx.opts["seed"]), ctx.num("conf")
    L = _prologue(ctx, "dependent", "x", "mediator", "covariates") + [
        f"sx_fa <- function(d) stats::lm({m} ~ {x}{cv}, data = d)          # path a: X -> M",
        f"sx_fb <- function(d) stats::lm({y} ~ {x} + {m}{cv}, data = d)     # paths b and c': M -> Y, X -> Y given M",
        f"sx_fc <- function(d) stats::lm({y} ~ {x}{cv}, data = d)          # total effect c",
        "sx_row <- function(fit, term, label) { co <- stats::coef(summary(fit))",
        f"  ci <- stats::confint(fit, term, level = {conf})",
        "  data.frame(path = label, estimate = co[term, 1], se = co[term, 2], p = co[term, 4], ci_low = ci[1], ci_high = ci[2]) }",
        "sx_a <- sx_fa(sx_d); sx_b <- sx_fb(sx_d); sx_c <- sx_fc(sx_d)",
        f"sx_ab <- unname(stats::coef(sx_a)[\"{x}\"] * stats::coef(sx_b)[\"{m}\"])",
        f"set.seed({seed})",
        f"sx_boot <- replicate({B}, {{ i <- sample.int(nrow(sx_d), replace = TRUE); d <- sx_d[i, , drop = FALSE]",
        f"  unname(stats::coef(sx_fa(d))[\"{x}\"] * stats::coef(sx_fb(d))[\"{m}\"]) }})",
        # B2-STAT-D02: a resample whose a or b is not estimable (e.g. X constant in the resample: aliased, NA) is a
        # FAILED draw; it is counted and disclosed, and the percentile CI and bootstrap SD use the valid draws only
        "sx_ok <- is.finite(sx_boot); sx_nok <- sum(sx_ok); sx_nfail <- length(sx_boot) - sx_nok",
        f"sx_q <- if (sx_nok >= 2) stats::quantile(sx_boot[sx_ok], c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2), names = FALSE) else c(NA_real_, NA_real_)",
        "sx_bse <- if (sx_nok >= 2) stats::sd(sx_boot[sx_ok]) else NA_real_",
        "sx_checks <- if (sx_nfail > 0) paste0(sx_nfail, \" of \", length(sx_boot), \" bootstrap resamples failed (the indirect \",",
        "  \"effect was not estimable in the resample, e.g. X or M constant); the percentile CI and bootstrap SD use the \",",
        "  sx_nok, \" valid resamples.\") else character()",
        "sx_paths <- rbind(",
        f"  sx_row(sx_a, \"{x}\", \"a: X -> M\"), sx_row(sx_b, \"{m}\", \"b: M -> Y (given X)\"),",
        f"  sx_row(sx_b, \"{x}\", \"c': direct effect X -> Y\"), sx_row(sx_c, \"{x}\", \"c: total effect X -> Y\"),",
        "  data.frame(path = \"a*b: indirect effect\", estimate = sx_ab, se = sx_bse, p = NA_real_,",
        "    ci_low = sx_q[1], ci_high = sx_q[2]))",
        f"sx_cx <- unname(stats::coef(sx_c)[\"{x}\"])",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Mediation paths\", sx_paths, notes = paste0(\"Indirect effect CI: percentile bootstrap, \",",
        f"    sx_nok, \" valid of {B} resamples (seed {seed}\", if (sx_nfail > 0) paste0(\"; \", sx_nfail, \" failed\") else \"\", \"); \",",
        "    \"its 'se' is the bootstrap SD of the valid resamples. Other CIs are ordinary t-based.\")),",
        f"  sx_table(\"Summary\", data.frame(indirect = sx_ab, direct = unname(stats::coef(sx_b)[\"{x}\"]),",
        "    total = sx_cx, proportion_mediated = sx_ab / sx_cx, indirect_ci_excludes_zero = sx_q[1] > 0 || sx_q[2] < 0,",
        f"    boot_requested = {B}, boot_valid = sx_nok, boot_failed = sx_nfail),",
        "    notes = \"Proportion mediated is unstable when the total effect is near zero.\")),",
        "  notes = paste0(\"Mediation is a statistical decomposition, not proof of a causal pathway: it assumes the \",",
        "    \"causal order X -> M -> Y and no unmeasured confounding of any path, which observational data cannot show.\"),",
        f"  checks = sx_checks, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _alpha_check(ds, vars_: dict, opts: dict) -> None:
    """A5-D02: Cronbach's alpha sums item SCORES. Nominal items have no score and are refused; ordinal / binary items
    enter with their numeric category codes (mapped explicitly from the labels, never factor indexes)."""
    from ..core.variables import Storage

    for name in vars_.get("items", []):
        v = ds.var(name)
        if not v.is_categorical:
            continue
        if v.measure is Measure.NOMINAL:
            raise AnalysisInputError(f"{v.display_name} is nominal: Cronbach's alpha needs item scores. Declare it "
                                     "ordinal (if its codes are ordered scores) or leave it out.")
        if v.storage is not Storage.NUMERIC:
            raise AnalysisInputError(f"{v.display_name} has text categories: Cronbach's alpha needs numeric item "
                                     "scores (recode it to numbers first).")


def _alpha(ctx: Ctx) -> str:
    from .eda import category_codes

    recode = []
    for name in ctx.vars.get("items", []):
        if ctx.ds.var(name).is_categorical:
            a = ctx.a(name)
            codes, labels = category_codes(ctx.ds, name)
            recode.append(f"sx_d${a} <- {r_vec([float(c) for c in codes])}[match(as.character(sx_d${a}), "
                          f"{r_vec(labels)})]  # explicit label -> numeric score (A5-D02)")
    L = _prologue(ctx, "items") + recode + [
        "sx_al <- psych::alpha(sx_d, check.keys = FALSE, warnings = FALSE)",
        "sx_tot <- sx_al$total",
        "sx_drop <- sx_al$alpha.drop",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Reliability\", data.frame(items = ncol(sx_d), n = nrow(sx_d), raw_alpha = sx_tot$raw_alpha,",
        "    std_alpha = sx_tot$std.alpha, average_r = sx_tot$average_r, mean = sx_tot$mean, sd = sx_tot$sd),",
        "    notes = \"Cronbach's alpha (psych::alpha). Items are not reverse-keyed automatically: reverse negatively worded items first.\"),",
        "  sx_table(\"If an item is dropped\", data.frame(item = unname(sx_names[rownames(sx_drop)]), raw_alpha = sx_drop$raw_alpha,",
        "    std_alpha = sx_drop$std.alpha), notes = \"Alpha of the scale without each item.\")),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


# ============================================================ categorical association (v1.1 §9)

ASSOC_HELPERS = r"""# Wilson score interval for one proportion.
sx_wilson <- function(x, n, z) {
  if (n == 0) return(c(NA_real_, NA_real_))
  p <- x / n; den <- 1 + z^2 / n
  ctr <- (p + z^2 / (2 * n)) / den; half <- z * sqrt(p * (1 - p) / n + z^2 / (4 * n^2)) / den
  c(ctr - half, ctr + half)
}
# Measures for a 2x2 table [exposed, comparison] x [event, reference] (rows x columns).
sx_2x2 <- function(tab, conf, haldane) {
  a <- tab[1, 1]; b <- tab[1, 2]; c <- tab[2, 1]; d <- tab[2, 2]
  z <- stats::qnorm(1 - (1 - conf) / 2)
  n1 <- a + b; n0 <- c + d
  p1 <- if (n1 > 0) a / n1 else NA_real_; p0 <- if (n0 > 0) c / n0 else NA_real_
  zero <- any(c(a, b, c, d) == 0)
  adj <- if (haldane && zero) 0.5 else 0
  aa <- a + adj; bb <- b + adj; cc <- c + adj; dd <- d + adj
  or <- (aa * dd) / (bb * cc)
  or_se <- sqrt(1 / aa + 1 / bb + 1 / cc + 1 / dd)
  or_ci <- if (is.finite(or_se) && or > 0 && is.finite(or)) exp(log(or) + c(-1, 1) * z * or_se) else c(NA_real_, NA_real_)
  rr <- (aa / (aa + bb)) / (cc / (cc + dd))
  rr_se <- sqrt(1 / aa - 1 / (aa + bb) + 1 / cc - 1 / (cc + dd))
  rr_ci <- if (is.finite(rr_se) && rr > 0 && is.finite(rr)) exp(log(rr) + c(-1, 1) * z * rr_se) else c(NA_real_, NA_real_)
  w1 <- sx_wilson(a, n1, z); w0 <- sx_wilson(c, n0, z)
  rd <- p1 - p0
  rd_ci <- c(rd - sqrt((p1 - w1[1])^2 + (w0[2] - p0)^2), rd + sqrt((w1[2] - p1)^2 + (p0 - w0[1])^2))
  ft <- stats::fisher.test(tab, conf.level = conf)
  den <- sqrt(as.numeric(n1) * n0 * (a + c) * (b + d))
  phi <- if (den > 0) (as.numeric(a) * d - as.numeric(b) * c) / den else NA_real_
  list(p1 = p1, p0 = p0, or = or, or_ci = or_ci, rr = rr, rr_ci = rr_ci, rd = rd, rd_ci = rd_ci,
       or_cond = unname(ft$estimate), or_cond_ci = as.numeric(ft$conf.int), fisher_p = ft$p.value,
       phi = phi, zero = zero, adj = adj)
}
sx_cramers_v <- function(chi2, n, tab) { k <- min(dim(tab)); if (k < 2 || n == 0) NA_real_ else sqrt(chi2 / (n * (k - 1))) }
"""

# C23 (Beta.3, Rev4 Milestone A L77 "standardized residuals"): the ADJUSTED standardized Pearson residual of every cell,
# (O - E) / sqrt(E (1 - row_i / n) (1 - col_j / n)) = stats::chisq.test(correct = FALSE)$stdres (Haberman), on the same
# table as the test. Not the ordinary Pearson residual (O - E) / sqrt(E) ($residuals). The continuity correction never
# enters ($stdres is computed from the expected counts only). Every run checks R's value against the closed form; a
# non-finite cell (only possible with an empty margin, which the table never keeps) is NA with a stated reason.
ADJ_RESID_TABLE = "Adjusted standardized residuals (Pearson)"
ADJ_RESID_R = [
    "sx_sr <- unclass(suppressWarnings(stats::chisq.test(sx_tab, correct = FALSE))$stdres)",
    "sx_sr_n <- sum(sx_tab); sx_sr_rp <- rowSums(sx_tab) / sx_sr_n; sx_sr_cp <- colSums(sx_tab) / sx_sr_n",
    "sx_sr_e <- outer(rowSums(sx_tab), colSums(sx_tab)) / sx_sr_n",
    "sx_sr_f <- (unclass(sx_tab) - sx_sr_e) / sqrt(sx_sr_e * outer(1 - sx_sr_rp, 1 - sx_sr_cp))",
    "sx_sr_ok <- is.finite(sx_sr)",
    "if (!identical(sx_sr_ok, is.finite(sx_sr_f)) || any(abs(sx_sr[sx_sr_ok] - sx_sr_f[sx_sr_ok]) > "
    "1e-10 * pmax(1, abs(sx_sr_f[sx_sr_ok])))) stop(\"Adjusted standardized residuals: chisq.test()$stdres differs \",",
    "  \"from the closed form (O - E) / sqrt(E (1 - row / n) (1 - column / n)).\")",
    "sx_sr[!sx_sr_ok] <- NA_real_",
    "sx_adjres <- as.data.frame.matrix(sx_sr); dimnames(sx_adjres) <- dimnames(as.data.frame.matrix(sx_tab))",
    "sx_adjres_note <- paste0(\"Adjusted standardized Pearson residual of each cell: (O - E) / sqrt(E (1 - row total / n) \",",
    "  \"(1 - column total / n)) (R: chisq.test(correct = FALSE)$stdres). Under independence each is approximately \",",
    "  \"standard normal; cell-wise values are not adjusted for multiplicity. These are NOT the ordinary Pearson \",",
    "  \"residuals (O - E) / sqrt(E), which are not shown. The continuity correction does not change them. Rows and \",",
    "  \"columns as in the contingency table.\", if (any(!sx_sr_ok)) paste0(\" \", sum(!sx_sr_ok), \" cell(s) undefined \",",
    "  \"(zero expected count or a margin equal to n): shown as missing, not 0.\") else \"\")",
]


def _assoc_levels(ctx: Ctx, slot: str, *keys: str) -> list[str]:
    from .eda import category_codes

    name = ctx.vars[slot][0]
    codes, labels = category_codes(ctx.ds, name)
    return [labels[codes.index(ctx.opts[k])] for k in keys]


def _assoc_table(ctx: Ctx) -> str:
    """r x c test of independence: Pearson chi-square (optional Yates for 2x2) or Fisher's exact."""
    from .eda import _ordered_factor_line

    r, c = ctx.one("row"), ctx.one("col")
    test = ctx.opts["test"]
    L = _prologue(ctx, "row", "col") + [
        ASSOC_HELPERS,
        _ordered_factor_line(ctx.ds, ctx.vars["row"][0], f"sx_d${r}"),
        _ordered_factor_line(ctx.ds, ctx.vars["col"][0], f"sx_d${c}"),
        f"sx_tab <- table(sx_d${r}, sx_d${c})",
        "sx_tab <- sx_tab[rowSums(sx_tab) > 0, colSums(sx_tab) > 0, drop = FALSE]  # observed categories only",
        "if (min(dim(sx_tab)) < 2) stop(\"Each variable needs at least two observed categories.\")",
        "sx_obs <- as.data.frame.matrix(sx_tab); sx_obs$Total <- rowSums(sx_tab)",
        "sx_obs <- rbind(sx_obs, Total = c(colSums(sx_tab), sum(sx_tab)))",
        "sx_is2 <- all(dim(sx_tab) == 2)",
        f"sx_yates <- {'TRUE' if test == 'chisq_yates' else 'FALSE'} && sx_is2",
        "sx_chi <- suppressWarnings(stats::chisq.test(sx_tab, correct = sx_yates))",
        "sx_exp <- as.data.frame.matrix(sx_chi$expected)",
        "sx_v <- sx_cramers_v(unname(suppressWarnings(stats::chisq.test(sx_tab, correct = FALSE))$statistic), sum(sx_tab), sx_tab)",
        *ADJ_RESID_R,
        "sx_tests <- data.frame(test = if (sx_yates) \"Chi-square with Yates continuity correction (user-selected)\" else \"Pearson chi-square (no continuity correction)\",",
        "  statistic = unname(sx_chi$statistic), df = unname(sx_chi$parameter), p = sx_chi$p.value)",
    ]
    if test in ("fisher", "fisher_mc"):
        mc = test == "fisher_mc"
        L += [
            f"set.seed({int(ctx.opts['seed'])})" if mc else "",
            "sx_ft <- tryCatch(stats::fisher.test(sx_tab, workspace = 2e7"
            + (", simulate.p.value = TRUE, B = 1e5" if mc else "") + f", conf.level = {ctx.num('conf')}),",
            "  error = function(e) stop(\"Fisher's exact test could not be computed for this table (\", conditionMessage(e),",
            "    \"). Choose the Monte Carlo version.\"))",
            # B2-STAT-D01: stats::fisher.test never simulates a 2 x 2 table (simulate.p.value applies to larger tables
            # only): its p is then exact and must not be labelled Monte Carlo
            "sx_tests <- rbind(data.frame(test = " + (
                "if (sx_is2) \"Fisher's exact test (exact p: a 2 x 2 table is never simulated; the Monte Carlo option "
                "does not apply)\" else paste0(\"Fisher's exact test (Monte Carlo p, 100,000 tables, seed \", "
                + str(int(ctx.opts['seed'])) + ", \")\")"
                if mc else "\"Fisher's exact test\"") + ", statistic = NA_real_, df = NA_real_, p = sx_ft$p.value), sx_tests)",
        ]
    L += [
        "sx_measures <- data.frame(measure = \"Cramer's V\", estimate = sx_v,",
        "  note = \"sqrt(chi2 / (n (k - 1))), k = smaller table dimension; uncorrected chi-square\")",
        "if (sx_is2) { sx_m <- sx_2x2(sx_tab, 0.95, FALSE)",
        "  sx_measures <- rbind(sx_measures, data.frame(measure = \"Phi coefficient\", estimate = sx_m$phi,",
        "    note = \"(ad - bc) / sqrt(row and column totals); sign depends on category order\")) }",
        "sx_minexp <- min(as.matrix(sx_exp)); sx_small <- mean(as.matrix(sx_exp) < 5)",
        "sx_checks <- if (sx_minexp < 1 || sx_small > 0.2) paste0(\"Sparse table: \", round(100 * sx_small), "
        "\"% of expected counts are below 5 (minimum \", signif(sx_minexp, 3), \"). The chi-square approximation may be "
        "poor; Fisher's exact test is preferable.\") else character()",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Contingency table (observed counts)\", sx_obs, row_names = rownames(sx_obs),",
        f"    notes = paste0(\"Rows: \", sx_names[[{r_str(r)}]], \"; columns: \", sx_names[[{r_str(c)}]], \". Categories with no observations are omitted.\")),",
        "  sx_table(\"Expected counts (under independence)\", sx_exp, row_names = rownames(sx_exp)),",
        "  sx_table(\"Test of independence\", sx_tests, notes = if (sx_yates) \"The continuity correction was selected by the user.\" else \"No continuity correction applied.\"),",
        "  sx_table(\"Association measures\", sx_measures),",
        f"  sx_table({r_str(ADJ_RESID_TABLE)}, sx_adjres, row_names = rownames(sx_adjres), notes = sx_adjres_note)),",
        f"  checks = sx_checks, {COMMON_TAIL})",
    ]
    return "\n".join(x for x in L if x) + "\n"


def _assoc_2x2(ctx: Ctx) -> str:
    """Unadjusted 2x2 measures. Rows = exposed / comparison group, columns = event / reference."""
    y, g = ctx.one("outcome"), ctx.one("group")
    ev, ref = _assoc_levels(ctx, "outcome", "event", "outcome_ref")
    ex, cmp = _assoc_levels(ctx, "group", "exposed", "comparison")
    conf = ctx.num("conf")
    hald = "TRUE" if ctx.opts["zero_cells"] == "haldane" else "FALSE"
    test = ctx.opts["test"]
    L = _prologue(ctx, "outcome", "group") + [
        ASSOC_HELPERS,
        f"sx_y <- as.character(sx_d${y}); sx_g <- as.character(sx_d${g})",
        f"sx_ev <- {r_str(ev)}; sx_ref <- {r_str(ref)}; sx_ex <- {r_str(ex)}; sx_cmp <- {r_str(cmp)}",
        "sx_keep <- sx_y %in% c(sx_ev, sx_ref) & sx_g %in% c(sx_ex, sx_cmp)",
        "sx_other <- sum(!sx_keep)  # rows in other categories of either variable",
        "sx_tab <- table(factor(sx_g[sx_keep], levels = c(sx_ex, sx_cmp)), factor(sx_y[sx_keep], levels = c(sx_ev, sx_ref)))",
        "if (sum(sx_tab) == 0) stop(\"No rows fall in the selected categories.\")",
        f"sx_m <- sx_2x2(sx_tab, {conf}, {hald})",
        "sx_show <- data.frame(event = c(sx_tab[, 1], sum(sx_tab[, 1])), reference = c(sx_tab[, 2], sum(sx_tab[, 2])))",
        "sx_show$total <- sx_show$event + sx_show$reference",
        "sx_show$risk_of_event <- ifelse(sx_show$total > 0, sx_show$event / sx_show$total, NA_real_)",
        "names(sx_show)[1:2] <- c(paste0(\"Event: \", sx_ev), paste0(\"Reference: \", sx_ref))",
        "sx_rows <- c(paste0(\"Exposed: \", sx_ex), paste0(\"Comparison: \", sx_cmp), \"Total\")",
        "sx_note_or <- if (sx_m$zero && sx_m$adj == 0) \"A cell is zero: the sample odds ratio is 0 or infinite and its Woolf interval is undefined; use the conditional (exact) estimate.\" else if (sx_m$adj > 0) \"Haldane-Anscombe correction applied (0.5 added to every cell; user-selected).\" else \"\"",
        "sx_note_rr <- if (sx_m$zero && sx_m$adj == 0 && (sx_tab[1, 1] == 0 || sx_tab[2, 1] == 0)) \"No events in a group: the risk ratio is 0 or infinite and its interval is undefined.\" else if (sx_m$adj > 0) \"Haldane-Anscombe correction applied (user-selected).\" else \"\"",
        "sx_eff <- data.frame(",
        "  measure = c(\"Odds ratio (sample)\", \"Odds ratio (conditional MLE)\", \"Risk ratio\", \"Risk difference\", \"Phi coefficient\"),",
        "  estimate = c(sx_m$or, sx_m$or_cond, sx_m$rr, sx_m$rd, sx_m$phi),",
        "  ci_low = c(sx_m$or_ci[1], sx_m$or_cond_ci[1], sx_m$rr_ci[1], sx_m$rd_ci[1], NA),",
        "  ci_high = c(sx_m$or_ci[2], sx_m$or_cond_ci[2], sx_m$rr_ci[2], sx_m$rd_ci[2], NA),",
        "  ci_method = c(\"Woolf (log) Wald\", \"Exact (conditional, stats::fisher.test)\", \"Katz log Wald\",",
        "                \"Newcombe hybrid score (Wilson)\", \"\"),",
        "  note = c(sx_note_or, \"\", sx_note_rr, \"exposed risk minus comparison risk\", \"signed: positive = event more common in the exposed group\"))",
    ]
    if test == "fisher":
        L.append("sx_test <- data.frame(test = \"Fisher's exact test (two-sided)\", statistic = NA_real_, df = NA_real_, p = sx_m$fisher_p)")
    else:
        yates = "TRUE" if test == "chisq_yates" else "FALSE"
        L += [
            f"sx_chi <- suppressWarnings(stats::chisq.test(sx_tab, correct = {yates}))",
            "sx_test <- data.frame(test = " + ("\"Chi-square with Yates continuity correction (user-selected)\"" if test == "chisq_yates"
                                             else "\"Pearson chi-square (no continuity correction)\"")
            + ", statistic = unname(sx_chi$statistic), df = 1, p = sx_chi$p.value)",
        ]
    L += [
        "sx_exp <- outer(rowSums(sx_tab), colSums(sx_tab)) / sum(sx_tab)",
        "sx_checks <- character()",
        "if (any(sx_exp < 5)) sx_checks <- c(sx_checks, paste0(\"Small expected counts (minimum \", signif(min(sx_exp), 3), \"): prefer Fisher's exact test.\"))",
        "if (sx_m$zero) sx_checks <- c(sx_checks, \"The table has a zero cell; see the notes on each measure.\")",
        "sx_interp <- sprintf(\"Risk of %s: %.1f%% in %s vs %.1f%% in %s, a difference of %.1f percentage points (%g%% CI %.1f to %.1f).\",",
        f"  sx_ev, 100 * sx_m$p1, sx_ex, 100 * sx_m$p0, sx_cmp, 100 * sx_m$rd, 100 * {conf}, 100 * sx_m$rd_ci[1], 100 * sx_m$rd_ci[2])",
        "sx_result <- list(tables = list(",
        "  sx_table(\"2x2 table\", sx_show, row_names = sx_rows, notes = paste0(\"Rows: \", "
        + f"sx_names[[{r_str(g)}]], \" (exposed vs comparison); columns: \", sx_names[[{r_str(y)}]], "
        "\" (event vs reference). \", if (sx_other > 0) paste0(sx_other, \" complete rows in other categories are excluded.\") else \"\")),",
        "  sx_table(\"Effect measures (unadjusted)\", sx_eff, notes = paste0(\"Unadjusted estimates from the 2x2 table: no covariates. \",",
        "    \"For adjusted odds ratios use Binary logistic regression (a separate analysis). Confidence level \", 100 * " + conf + ", \"%.\")),",
        "  sx_table(\"Test\", sx_test)),",
        "  notes = sx_interp, checks = sx_checks, n_used = sum(sx_tab), n_excluded = nrow(dat) - sum(sx_tab))",
    ]
    return "\n".join(L) + "\n"


def preview_2x2(ds, vars_: dict[str, list[str]], opts: dict[str, Any]):
    """The 2x2 table (Python, before anything is computed in R) for the Analysis Builder form."""
    import pandas as pd

    y, g = (vars_.get("outcome") or [None])[0], (vars_.get("group") or [None])[0]
    keys = ("event", "outcome_ref", "exposed", "comparison")
    if not y or not g or any(opts.get(k) is None for k in keys):
        return None
    if opts["event"] == opts["outcome_ref"] or opts["exposed"] == opts["comparison"]:
        return None
    f = ds.analysis_frame([y, g]).dropna()
    rows = []
    for gv in (opts["exposed"], opts["comparison"]):
        part = f[f[g] == gv]
        ev = int((part[y] == opts["event"]).sum())
        rf = int((part[y] == opts["outcome_ref"]).sum())
        rows.append([ev, rf, ev + rf])
    rows.append([rows[0][0] + rows[1][0], rows[0][1] + rows[1][1], rows[0][2] + rows[1][2]])
    cols = [f"Event: {ds.level_label(y, opts['event'])}", f"Reference: {ds.level_label(y, opts['outcome_ref'])}", "Total"]
    idx = [f"Exposed: {ds.level_label(g, opts['exposed'])}", f"Comparison: {ds.level_label(g, opts['comparison'])}", "Total"]
    return pd.DataFrame(rows, columns=cols, index=idx)


def _check_2x2(ds, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    if opts.get("event") == opts.get("outcome_ref"):
        raise AnalysisInputError("The event and reference categories of the outcome must differ.")
    if opts.get("exposed") == opts.get("comparison"):
        raise AnalysisInputError("The exposed and comparison groups must differ.")


ASSOC_TEST = Option("test", "Inferential test", "choice", "fisher",
                    [("fisher", "Fisher's exact test"), ("chisq", "Pearson chi-square (no correction)"),
                     ("chisq_yates", "Chi-square with Yates continuity correction")])


# ============================================================================ specs

DV = Slot("dependent", "Dependent variable", "continuous")
# C08: weights of the adjusted (estimated marginal) means over the levels of another factor; equal = emmeans' and the
# inherited default
EMM_WEIGHTS = Option("emm_weights", "Adjusted-mean weights", "choice", "equal",
                     [("equal", "Equal (each level of the other factor counts equally)"),
                      ("proportional", "Proportional to the observed level frequencies")],
                     help="Only matters with two factors: how the adjusted means of one factor average over the levels "
                          "of the other.")
# C06 (owner decision A-01): pairwise Welch tests on the original groups, Holm by default; Tukey is not offered (it
# assumes a common variance)
WELCH_ADJUST = Option("adjust", "Pairwise p-value adjustment", "choice", "holm",
                      [("holm", "Holm"), ("bonferroni", "Bonferroni"), ("BH", "Benjamini-Hochberg (exploratory)"),
                       ("none", "None")])

SPECS: list[AnalysisSpec] = [
    AnalysisSpec("t_one_sample", "t-tests", "One-sample t-test", "Compare a mean with a fixed test value.",
                 [DV], [Option("mu", "Test value", "float", 0.0), ALTERNATIVE, CONF],
                 [], _one_sample),
    AnalysisSpec("t_independent", "t-tests", "Independent-samples t-test (Student)",
                 "Compare two group means assuming equal variances.",
                 [DV, Slot("group", "Grouping variable (2 groups)", "categorical")], [ALTERNATIVE, CONF],
                 ["car"], lambda c: _independent(c, welch=False)),
    AnalysisSpec("t_welch", "t-tests", "Welch t-test", "Compare two group means without assuming equal variances.",
                 [DV, Slot("group", "Grouping variable (2 groups)", "categorical")], [ALTERNATIVE, CONF],
                 ["car"], lambda c: _independent(c, welch=True)),
    AnalysisSpec("t_paired", "t-tests", "Paired-samples t-test",
                 "Compare two measurements on the same cases (two columns, wide format).",
                 [Slot("first", "First measurement", "continuous"), Slot("second", "Second measurement", "continuous")],
                 [ALTERNATIVE, CONF], [], _paired,
                 # a constant measurement (e.g. every baseline 0) is valid: the test uses the differences, which the
                 # builder checks itself (constant differences -> "data are essentially constant", nonestimable)
                 constant_ok=("first", "second")),
    AnalysisSpec("cor_pair", "Correlation", "Correlation (two variables)", "Pearson, Spearman or Kendall correlation with test.",
                 [Slot("x", "Variable X", "rankable"), Slot("y", "Variable Y", "rankable")], [METHOD_PAIR, CONF],
                 [], _cor_pair, check=_cor_check),
    AnalysisSpec("cor_partial", "Correlation", "Partial correlation",
                 "Correlation between X and Y controlling for other variables.",
                 [Slot("x", "Variable X", "rankable"), Slot("y", "Variable Y", "rankable"),
                  Slot("controls", "Control variables", "rankable", 1, 5)], [METHOD, CONF], ["ppcor"], _cor_partial,
                 check=_cor_check),
    AnalysisSpec("cor_matrix", "Correlation", "Correlation matrix (psych::corr.test)",
                 "All pairwise correlations with raw and multiplicity-adjusted p-values.",
                 [Slot("variables", "Variables", "rankable", 2, 15)],
                 [METHOD, Option("adjust", "p-value adjustment", "choice", "holm",
                                 [("holm", "Holm"), ("BH", "Benjamini-Hochberg (FDR)"), ("bonferroni", "Bonferroni"),
                                  ("none", "None")])],
                 ["psych"], _cor_matrix, missing_data="Pairwise deletion (each correlation uses all rows complete on that pair).",
                 check=_cor_check),
    AnalysisSpec("anova_oneway", "ANOVA", "One-way ANOVA", "Compare means across groups of one factor.",
                 [DV, Slot("factors", "Factor", "categorical")], [ADJUST, CONF], ["afex", "emmeans", "car"], _anova_between),
    AnalysisSpec("anova_welch", "ANOVA", "Welch one-way ANOVA", "One-way ANOVA without assuming equal variances.",
                 [DV, Slot("factor", "Factor", "categorical")], [WELCH_ADJUST, CONF], ["effectsize"], _anova_welch),
    AnalysisSpec("anova_factorial", "ANOVA", "Factorial ANOVA (2-5 factors)",
                 "Main effects and interactions of between-subject factors (3 by default; up to 5 after a cell check).",
                 [DV, Slot("factors", "Factors", "categorical", 2, 3)], [SS_TYPE, ADJUST, CONF], ["afex", "emmeans", "car"],
                 _anova_between),
    AnalysisSpec("anova_rm", "ANOVA", "Repeated-measures ANOVA",
                 "Within-subject factor(s), long-format data (one row per participant per level).",
                 [DV, Slot("id", "Participant ID", "any"), Slot("within", "Within-subject factor(s)", "categorical", 1, 2)],
                 [ADJUST, CONF], ["afex", "emmeans"], lambda c: _anova_rm(c, mixed=False),
                 missing_data="Participants missing any within-subject cell are excluded (afex)."),
    AnalysisSpec("anova_mixed", "ANOVA", "Mixed-design ANOVA",
                 "Within- and between-subject factors, long-format data.",
                 [DV, Slot("id", "Participant ID", "any"), Slot("within", "Within-subject factor(s)", "categorical", 1, 2),
                  Slot("between", "Between-subject factor(s)", "categorical", 1, 2)],
                 [ADJUST, CONF], ["afex", "emmeans"], lambda c: _anova_rm(c, mixed=True),
                 missing_data="Participants missing any within-subject cell are excluded (afex)."),
    AnalysisSpec("ancova", "ANOVA", "ANCOVA", "Group comparison adjusted for continuous covariates.",
                 [DV, Slot("factors", "Factor(s)", "categorical", 1, 2), Slot("covariates", "Covariate(s)", "continuous", 1, 3)],
                 [EMM_WEIGHTS, ADJUST, CONF], ["afex", "emmeans"], _ancova),
    AnalysisSpec("lm", "Regression", "Linear regression",
                 "Simple, multiple, interaction, polynomial or spline regression (OLS).",
                 [DV, Slot("predictors", "Predictors", "any", 1, 10),
                  Slot("nonlinear", "Nonlinear term (optional)", "continuous", 0, 1,
                       "Adds a polynomial or natural-spline term for this variable.")],
                 [INTERACTIONS, Option("nl_type", "Nonlinear type", "choice", "poly",
                                       [("poly", "Polynomial"), ("spline", "Natural spline")]),
                  Option("nl_degree", "Polynomial degree / spline df", "int", 2, min=2, max=5), PREDICT_AT, CONF],
                 ["effectsize", "emmeans", "lmtest", "car", "ggplot2"], _linear, n_plots=2, check=_check_linear),
    AnalysisSpec("lm_hierarchical", "Regression", "Hierarchical (blockwise) regression",
                 "Add predictor blocks in steps and test the R-squared change.",
                 [DV, Slot("block1", "Block 1", "any", 1, 10), Slot("block2", "Block 2", "any", 1, 10),
                  Slot("block3", "Block 3 (optional)", "any", 0, 10)], [CONF], [], _hierarchical),
    AnalysisSpec("logistic", "Regression", "Binary logistic regression",
                 "Odds ratios, predicted probabilities, separation checks.",
                 [Slot("dependent", "Outcome (two values)", "binary"), Slot("predictors", "Predictors", "any", 1, 10)],
                 [Option("event", "Event (modelled) category", "level", None, slot="dependent", required=False,
                         help="Leave unset to model the second category (v1.0 default)."), INTERACTIONS, CONF],
                 ["detectseparation", "ggplot2"], _logistic, n_plots=1),
    AnalysisSpec("ordinal_reg", "Regression", "Ordinal logistic regression (proportional odds)",
                 "Cumulative-logit model for an ordered categorical outcome (ordinal::clm), with a proportional-odds check.",
                 [Slot("dependent", "Outcome (ordinal, 3+ categories)", "ordinal"), Slot("predictors", "Predictors", "any", 1, 10)],
                 [INTERACTIONS, CONF], ["ordinal"], _ordinal_reg),
    AnalysisSpec("likert_sensitivity", "Regression", "Likert sensitivity: Gaussian vs ordinal",
                 "Fit a numeric ordinal (e.g. Likert) outcome both as Gaussian on its numeric codes and as an ordinal "
                 "(cumulative logit) model; compare relationships, assumptions, predictions and significance. "
                 "Coefficients from the two families are not interchangeable.",
                 [Slot("dependent", "Outcome (ordinal, numeric codes)", "ordinal"),
                  Slot("predictors", "Predictors", "any", 1, 10)],
                 [INTERACTIONS, CONF], ["ordinal", "stats"], _likert_sensitivity, check=_check_likert),
    AnalysisSpec("multinom_reg", "Regression", "Multinomial logistic regression",
                 "Baseline-category logit model for an unordered outcome with 3+ categories (nnet::multinom).",
                 [Slot("dependent", "Outcome (3+ categories)", "categorical"), Slot("predictors", "Predictors", "any", 1, 10)],
                 [Option("reference", "Reference (baseline) category", "level", None, slot="dependent", required=False,
                         help="Leave unset to use the first category."), INTERACTIONS, CONF],
                 # BETA3-RA-07: the versions recorded with a result are those of the packages rule 2 runs (nnet, and
                 # lpSolveAPI for the separation check); car is no longer called (Type II tests: sx_mn_type2)
                 ["nnet", "lpSolveAPI"], _multinom_reg),
]
SPECS.append(AnalysisSpec(
    "assoc_table", "Categorical Association", "Chi-square / Fisher's exact test (r × c)",
    "Test whether two categorical variables are independent; Cramér's V (and phi for 2 × 2 tables).",
    [Slot("row", "Row variable", "categorical"), Slot("col", "Column variable", "categorical")],
    [Option("test", "Test", "choice", "chisq",
            [("chisq", "Pearson chi-square (no correction)"), ("chisq_yates", "Chi-square with Yates correction (2 × 2 only)"),
             ("fisher", "Fisher's exact test (+ chi-square)"), ("fisher_mc", "Fisher's exact, Monte Carlo p (large tables)")]),
     Option("seed", "Random seed (Monte Carlo)", "int", 1, min=1, max=10**9), CONF],
    ["stats"], _assoc_table))
SPECS.append(AnalysisSpec(
    "assoc_2x2", "Categorical Association", "2 × 2 table: odds ratio, risk ratio, risk difference",
    "Unadjusted association between a binary outcome and a binary exposure/group. You choose the event and "
    "reference categories and the exposed and comparison groups; the 2 × 2 table is shown before any statistic. "
    "For covariate-adjusted odds ratios use Binary logistic regression.",
    [Slot("outcome", "Outcome", "categorical"), Slot("group", "Exposure / group", "categorical")],
    [Option("event", "Event (outcome) category", "level", None, slot="outcome"),
     Option("outcome_ref", "Outcome reference category", "level", None, slot="outcome"),
     Option("exposed", "Exposed / group category", "level", None, slot="group"),
     Option("comparison", "Comparison group", "level", None, slot="group"),
     ASSOC_TEST,
     Option("zero_cells", "Zero cells", "choice", "none",
            [("none", "No correction (report undefined estimates)"),
             ("haldane", "Add 0.5 to every cell when a cell is zero (Haldane-Anscombe)")]),
     CONF],
    ["stats"], _assoc_2x2, check=_check_2x2,
    missing_data="Complete cases on both variables; rows in other categories are excluded (reported)."))
SPECS.append(AnalysisSpec(
    "mediation", "Mediation (optional)", "Simple mediation (X -> M -> Y)",
    "Indirect effect of X on Y through one mediator M, with a bootstrap confidence interval. Separate from "
    "discovery; does not establish causation.",
    [Slot("x", "Predictor X", "continuous"), Slot("mediator", "Mediator M", "continuous"), DV,
     Slot("covariates", "Covariates (optional)", "any", 0, 5)],
    [Option("boot", "Bootstrap resamples", "int", 2000, min=200, max=20000),
     Option("seed", "Random seed", "int", 1, min=1, max=10**9), CONF],
    ["stats"], _mediation, missing_data="Complete cases on X, M, Y and covariates (bootstrap resamples these rows)."))
SPECS.append(AnalysisSpec(
    "alpha", "Psychometrics (optional)", "Scale reliability (Cronbach's alpha)",
    "Internal consistency of a set of items (psych::alpha). Runs only when you choose it.",
    [Slot("items", "Items", "any", 2, 40)], [], ["psych"], _alpha,
    missing_data="Complete cases on all items.", check=_alpha_check))

from .glm import specs as _glm_specs  # noqa: E402  (W1.05: C43-C46 ordinary GLMs)

SPECS.extend(_glm_specs())
from .robust import specs as _robust_specs  # noqa: E402  (W1.04: C13 robust SE, C14 bootstrap)

SPECS.extend(_robust_specs())
from .margin import specs as _margin_specs  # noqa: E402  (W1.03: C38-C39 equivalence / noninferiority)

SPECS.extend(_margin_specs())
from .categorical import specs as _categorical_specs  # noqa: E402  (W1.03: C19-C22, C25-C26 categorical tests)

SPECS.extend(_categorical_specs())
from .rank import specs as _rank_specs  # noqa: E402  (W1.03: C28-C37 rank and distribution tests)

SPECS.extend(_rank_specs())
# v1.6.0: analyses registered by the per-workstream registry modules (statexplore/extensions/ws_*.py, hook
# ANALYSIS_SPECS; docs/v1.6.0/EXTENDING.md). A key may not repeat an existing one.
from statexplore import extensions as _ext  # noqa: E402

SPECS[:] = _ext.extend_list("ANALYSIS_SPECS", SPECS, key=lambda s: s.key)
from .complexity import install as _install_limits  # noqa: E402  (M §10 configurable limits)

_install_limits(SPECS)
BY_KEY = {s.key: s for s in SPECS}
