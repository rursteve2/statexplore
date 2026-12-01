"""Rank and distribution tests C28-C37 (Milestone A section 4.1, owner decision A-02).

Common conventions: average ranks for ties; zeros (differences equal to the reference) are DROPPED before sign and
signed-rank tests and their count is reported; exact p values use the permutation distribution (inference_r: DP over
doubled ranks, two-sided = doubled smaller inclusive tail capped at 1); asymptotic p values use the normal / chi-square
approximation with tie-corrected variance and NO continuity correction; every result names its method. Method "auto" is
exact only when the data are untied and small (n < 50 per sample, as stats::wilcox.test), otherwise asymptotic; a forced
"exact" with ties uses the exact CONDITIONAL distribution given the tied ranks (signed rank <= 200 nonzero differences,
rank sum <= 100 observations) and is refused beyond that, never switched silently. Ordinal variables are ranked by
their category positions. Group / condition order is the category / selection order.

  C28 sign_one_sample   binom.test(#positive, #nonzero, 0.5) on x - reference; exact CI for P(positive | nonzero)
  C29 sign_paired       same on first - second over complete pairs
  C30 wilcoxon_one_sample  V = sum of positive ranks of x - reference; matched rank-biserial (W+ - W-) / (W+ + W-)
  C31 wilcoxon_paired   same on first - second; all-zero differences refused (no_nonzero_differences)
  C32 mann_whitney      U for the FIRST group (ties count 1/2), probability of superiority U / (n1 n2), rank-biserial =
                        Cliff's delta = 2 U / (n1 n2) - 1
  C33 kruskal_wallis    stats::kruskal.test H (global tie correction), df k - 1; epsilon^2 = (H - k + 1) / (n - k) untruncated
  C34 friedman          stats::friedman.test on complete blocks (tie-corrected), Kendall's W = Q / (n (k - 1))
  C35 ks_two_sample     stats::ks.test D = sup |F1 - F2|, two-sided only; exact (continuous null) only for untied data,
                        tied data -> exact refused, asymptotic flagged (Kolmogorov limit, conservative with ties)
  C36 dunn              pooled average ranks over ALL groups, tie-corrected variance N(N+1)/12 - sum(t^3 - t)/(12(N - 1)),
                        z = (Rbar_i - Rbar_j) / sqrt(var (1/n_i + 1/n_j)), two-sided normal; Holm default, BH / Bonferroni /
                        none options (log-scale adjustment)
  C37 pairwise_wilcoxon independent: each pair of groups RE-RANKED (rank-sum, U for the earlier group); paired: signed
                        rank of later minus earlier condition on the complete blocks of ALL conditions; Holm default
"""
from __future__ import annotations

from typing import Any

from ..core.variables import Measure
from ..rbridge.codegen import r_num, r_str, r_vec
from .categorical import _check_groups, group_labels
from .framework import ALTERNATIVE, CONF, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot
from .inference_r import ADJUST_HOLM, ADJUST_LABEL, INFERENCE_R, RANK_METHOD

MU = Option("mu", "Reference value (differences x - reference)", "float", 0.0, decimals=10)


def _ordmap(ctx: Ctx, slots: tuple[str, ...]) -> list[str]:
    """AUD3-05: ordinal variables are analysed as category positions 1..k; this table states the mapping, so medians,
    locations and ECDF values reported on that scale can be read back as categories."""
    from ..core.variables import Measure
    from .eda import category_codes

    rows = []
    for n in [n for sl in slots for n in ctx.vars.get(sl, [])]:
        if ctx.ds.var(n).measure is Measure.ORDINAL:
            codes, labels = category_codes(ctx.ds, n)
            rows += [(ctx.ds.var(n).display_name, lab, str(c), i + 1) for i, (c, lab) in enumerate(zip(codes, labels))]
    if not rows:
        return ["sx_ordmap <- NULL"]
    return [f"sx_ordmap <- data.frame(variable = {r_vec([r[0] for r in rows])}, category = {r_vec([r[1] for r in rows])}, "
            f"code = {r_vec([r[2] for r in rows])}, position = {r_vec([r[3] for r in rows])})"]


ORDMAP_TABLE = ("if (!is.null(sx_ordmap)) sx_result$tables[[length(sx_result$tables) + 1]] <- sx_table(\"Ordinal category "
                "positions\", sx_ordmap, notes = paste0(\"Ordinal variables are analysed as their category positions \",\n"
                "  \"1..k; medians, locations and ECDF values of those variables are on this position scale.\"))\n")


def _prep(ctx: Ctx, *slots: str, min_rows: int = 1) -> list[str]:
    from .builders import _rank_ordinal

    return [f"sx_used <- {r_vec(ctx.used(*slots))}", "sx_d <- sx_complete(dat, sx_used)",
            # AUD4A-06: only the analysed (outcome) variables are ranked; a grouping variable keeps its labels
            *_rank_ordinal(ctx, "sx_d", tuple(s for s in slots if s != "group")),
            *_ordmap(ctx, tuple(s for s in slots if s != "group")), INFERENCE_R,
            f"if (nrow(sx_d) < {min_rows}) stop(\"Invalid input: \", nrow(sx_d), \" complete rows; at least {min_rows} needed.\")"]


def _ordinal_position(ctx: Ctx, var: str, ref: float) -> float:
    """The reference value of a one-sample test on an ordinal variable, on the same scale as the data (category
    positions 1..k, builders._rank_ordinal): a category's own code maps to its position; a value between two codes maps
    halfway between their positions (strictly between, so the sign of every observation is preserved)."""
    from .eda import category_codes

    codes, _labels = category_codes(ctx.ds, var)
    try:
        num = [float(c) for c in codes]
    except (TypeError, ValueError):   # AUD4A-04: text-coded categories have no numeric scale for a reference value
        raise AnalysisInputError("The ordinal categories are text, so a numeric reference value has no position among "
                                 "them; use a numerically coded ordinal variable.") from None
    if any(b <= a for a, b in zip(num, num[1:])):
        raise AnalysisInputError("The ordinal categories' codes are not increasing in category order, so a numeric "
                                 "reference value has no defined position; treat the variable as continuous instead.")
    if ref in num:
        return float(num.index(ref) + 1)
    below = sum(1 for c in num if c < ref)
    return below + 0.5


def _diffs(ctx: Ctx, paired: bool) -> tuple[list[str], str]:
    if paired:
        a, b = ctx.one("first"), ctx.one("second")
        return (_prep(ctx, "first", "second") + [f"sx_x <- sx_d${a} - sx_d${b}"],
                f"paste0(sx_names[[\"{a}\"]], \" minus \", sx_names[[\"{b}\"]], \" (complete pairs)\")")
    y = ctx.one("dependent")
    ref = r_num(ctx.opts["mu"])
    yname = ctx.vars["dependent"][0]
    if ctx.ds.var(yname).measure is Measure.ORDINAL:   # AUD3-01: the data are category positions; so is the reference
        ref = r_num(_ordinal_position(ctx, yname, float(ctx.opts["mu"])))
    return (_prep(ctx, "dependent") + [f"sx_x <- sx_d${y} - {ref}"],
            f"paste0(sx_names[[\"{y}\"]], \" minus the reference value \", format({r_num(ctx.opts['mu'])}, digits = 15))")


_ALL_ZERO = ("if (all(sx_x == 0)) stop(\"Not estimable (no_nonzero_differences): every difference is 0, so the test is \",\n"
             "  \"undefined. This is not evidence that the distributions are equal.\")")


def _sign(ctx: Ctx, paired: bool) -> str:
    from .builders import COMMON_TAIL

    L, orient = _diffs(ctx, paired)
    alt, conf = ctx.opts["alternative"], r_num(ctx.opts["conf"])
    L += [
        _ALL_ZERO,
        "sx_pos <- sum(sx_x > 0); sx_neg <- sum(sx_x < 0); sx_zero <- sum(sx_x == 0); sx_nz <- sx_pos + sx_neg",
        f"sx_bt <- stats::binom.test(sx_pos, sx_nz, 0.5, alternative = {r_str(alt)}, conf.level = {conf})",
        "sx_tab <- data.frame(n = length(sx_x), zeros = sx_zero, positive = sx_pos, negative = sx_neg, nonzero = sx_nz,",
        "  prop_positive = sx_pos / sx_nz, p = sx_bt$p.value, log10_p = sx_l10p(sx_bt$p.value), ci_low = sx_bt$conf.int[1],",
        f"  ci_high = sx_bt$conf.int[2], method = \"exact binomial on the signs of the nonzero differences\", alternative = {r_str(alt)},",
        "  stringsAsFactors = FALSE)",
        "sx_result <- list(tables = list(sx_table(\"Sign test\", sx_tab, notes = paste0(\"Differences: \", " + orient + ",",
        "  \". Zero differences (\", sx_zero, \") are excluded before testing. prop_positive estimates P(difference > 0 | \",",
        f"  \"difference != 0) with a \", format(100 * {conf}), \"% Clopper-Pearson interval. A statement about the median \",",
        "  \"needs the zero-free continuous-data assumption.\"))),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _signed_rank(ctx: Ctx, paired: bool) -> str:
    from .builders import COMMON_TAIL

    L, orient = _diffs(ctx, paired)
    alt, method = ctx.opts["alternative"], ctx.opts["method"]
    L += [
        _ALL_ZERO,
        "sx_zero <- sum(sx_x == 0); sx_nzx <- sx_x[sx_x != 0]",
        f"sx_sr <- sx_signed_rank(sx_nzx, {r_str(method)}, {r_str(alt)})",
        "sx_tab <- cbind(data.frame(n = length(sx_x), zeros = sx_zero), sx_sr[, c(\"n_nonzero\", \"V\", \"z\", \"p\", \"log10_p\",",
        f"  \"method\", \"ties\")], alternative = {r_str(alt)}, stringsAsFactors = FALSE)",
        "sx_eff <- data.frame(measure = \"Matched rank-biserial correlation\", estimate = sx_sr$rank_biserial,",
        "  definition = \"(W+ - W-) / (W+ + W-) over nonzero differences\",",
        "  ci = \"unavailable: no verified interval method in this release\", stringsAsFactors = FALSE)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Wilcoxon signed-rank test\", sx_tab, notes = paste0(\"Differences: \", " + orient + ", \". V = sum of the \",",
        "    \"ranks of the positive differences (average ranks of |difference|); zero differences (\", sx_zero, \") are \",",
        "    \"dropped before ranking. Method: \", sx_sr$method, \".\")),",
        "  sx_table(\"Effect size\", sx_eff, notes = paste0(\"Positive = differences tend to be positive. A location \",",
        "    \"(pseudomedian) interpretation needs symmetric differences; no Hodges-Lehmann interval is reported.\"))),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _two_groups(ctx: Ctx) -> list[str]:
    y, g = ctx.one("dependent"), ctx.one("group")
    l1, l2 = group_labels(ctx)
    return _prep(ctx, "dependent", "group") + [
        f"sx_l1 <- {r_str(l1)}; sx_l2 <- {r_str(l2)}; sx_gv <- as.character(sx_d${g})",
        "sx_other <- sum(!(sx_gv %in% c(sx_l1, sx_l2)))",
        "sx_d <- sx_d[sx_gv %in% c(sx_l1, sx_l2), , drop = FALSE]; sx_gv <- sx_gv[sx_gv %in% c(sx_l1, sx_l2)]",
        f"sx_x <- sx_d${y}[sx_gv == sx_l1]; sx_z <- sx_d${y}[sx_gv == sx_l2]",
        "if (length(sx_x) < 1 || length(sx_z) < 1) stop(\"Invalid input: each group needs at least one observation (\",",
        "  sx_l1, \": \", length(sx_x), \", \", sx_l2, \": \", length(sx_z), \").\")",
        f"sx_orient <- paste0(sx_names[[\"{y}\"]], \": \", sx_l1, \" vs \", sx_l2, if (sx_other > 0) paste0(\"; \", sx_other,",
        "  \" rows in other groups excluded\") else \"\")",
    ]


def _mann_whitney(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    alt, method = ctx.opts["alternative"], ctx.opts["method"]
    L = _two_groups(ctx) + [
        "if (length(unique(c(sx_x, sx_z))) == 1) stop(\"Not estimable (all_values_identical): every value is the same, so \",",
        "  \"the ranks carry no information.\")",
        f"sx_mw <- sx_rank_sum(sx_x, sx_z, {r_str(method)}, {r_str(alt)})",
        f"sx_tab <- cbind(sx_mw[, c(\"n1\", \"n2\", \"U\", \"z\", \"p\", \"log10_p\", \"method\", \"ties\")], alternative = {r_str(alt)},",
        "  stringsAsFactors = FALSE)",
        "sx_eff <- data.frame(measure = c(\"Probability of superiority\", \"Rank-biserial correlation (= Cliff's delta)\"),",
        "  estimate = c(sx_mw$prob_superiority, sx_mw$rank_biserial),",
        "  definition = c(\"P(first > second) + 0.5 P(first = second) = U / (n1 n2)\",",
        "    \"2 U / (n1 n2) - 1 = P(first > second) - P(first < second)\"),",
        "  ci = \"unavailable: no verified interval method in this release\", stringsAsFactors = FALSE)",
        "sx_desc <- data.frame(group = c(sx_l1, sx_l2), n = c(length(sx_x), length(sx_z)), median = c(stats::median(sx_x),",
        "  stats::median(sx_z)), mean_rank = c(mean(rank(c(sx_x, sx_z))[seq_along(sx_x)]),",
        "  mean(rank(c(sx_x, sx_z))[-seq_along(sx_x)])), stringsAsFactors = FALSE)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Mann-Whitney U test\", sx_tab, notes = paste0(sx_orient, \". U counts pairs where the first group \",",
        "    \"(\", sx_l1, \") is larger, ties 1/2 (pooled average ranks of the two groups). Method: \", sx_mw$method,",
        "    \". A test of stochastic ordering, not of medians unless the shapes are equal.\")),",
        "  sx_table(\"Group descriptives\", sx_desc),",
        "  sx_table(\"Effect size\", sx_eff, notes = paste0(\"Oriented \", sx_l1, \" relative to \", sx_l2, \"; ties count 1/2.\"))),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _groups_base(ctx: Ctx, at_least: int) -> list[str]:
    y, g = ctx.one("dependent"), ctx.one("group")
    return _prep(ctx, "dependent", "group") + [
        f"sx_y <- sx_d${y}; sx_g <- droplevels(factor(sx_d${g})); sx_lv <- levels(sx_g); sx_k <- length(sx_lv)",
        f"if (sx_k < {at_least}) stop(\"Invalid input: \", sx_names[[\"{g}\"]], \" has \", sx_k, \" group(s) with data; at least \",",
        f"  {at_least}, \" are needed.\")",
        "if (length(unique(sx_y)) == 1) stop(\"Not estimable (all_values_identical): every value is the same, so the ranks \",",
        "  \"carry no information.\")",
    ]


def _groups_lines(ctx: Ctx, at_least: int) -> list[str]:
    y, g = ctx.one("dependent"), ctx.one("group")
    return _groups_base(ctx, at_least) + [
        "sx_r <- rank(sx_y); sx_N <- length(sx_y)",
        "sx_kw <- stats::kruskal.test(sx_y, sx_g)",
        "sx_H <- unname(sx_kw$statistic); sx_lpkw <- stats::pchisq(sx_H, sx_k - 1, lower.tail = FALSE, log.p = TRUE)",
        "sx_grp <- data.frame(group = sx_lv, n = as.vector(table(sx_g)), mean_rank = as.vector(tapply(sx_r, sx_g, mean)),",
        "  median = as.vector(tapply(sx_y, sx_g, stats::median)), stringsAsFactors = FALSE)",
        "sx_kwt <- data.frame(H = sx_H, df = sx_k - 1, p = exp(sx_lpkw), log10_p = sx_l10(sx_lpkw), n = sx_N,",
        "  epsilon_squared = if (sx_N > sx_k) (sx_H - sx_k + 1) / (sx_N - sx_k) else NA_real_)",
        f"sx_orient <- paste0(sx_names[[\"{y}\"]], \" by \", sx_names[[\"{g}\"]], \" (group order: \", paste(sx_lv, collapse = \", \"), \")\")",
    ]


_KW_NOTE = ("paste0(sx_orient, \". H with the global tie correction, chi-square on k - 1 df (asymptotic). epsilon^2 = \",\n"
            "    \"(H - k + 1) / (n - k), not truncated at 0.\")")


def _kruskal(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    L = _groups_lines(ctx, 2) + [
        "sx_result <- list(tables = list(",
        f"  sx_table(\"Kruskal-Wallis test\", sx_kwt, notes = {_KW_NOTE}),",
        "  sx_table(\"Group rank summary\", sx_grp)),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _dunn(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    adjust = ctx.opts["adjust"]
    L = _groups_lines(ctx, 2) + [
        "sx_tt <- as.numeric(table(sx_y))",
        "sx_var <- sx_N * (sx_N + 1) / 12 - sum(sx_tt^3 - sx_tt) / (12 * (sx_N - 1))",
        "sx_mr <- tapply(sx_r, sx_g, mean); sx_nn <- as.vector(table(sx_g)); sx_pairs <- utils::combn(sx_k, 2)",
        "sx_dn <- do.call(rbind, lapply(seq_len(ncol(sx_pairs)), function(j) { i1 <- sx_pairs[1, j]; i2 <- sx_pairs[2, j]",
        "  z <- (sx_mr[[i1]] - sx_mr[[i2]]) / sqrt(sx_var * (1 / sx_nn[i1] + 1 / sx_nn[i2])); lp <- sx_norm_lp(z, \"two.sided\")",
        "  data.frame(group_1 = sx_lv[i1], group_2 = sx_lv[i2], n_1 = sx_nn[i1], n_2 = sx_nn[i2], mean_rank_1 = sx_mr[[i1]],",
        "    mean_rank_2 = sx_mr[[i2]], z = z, p = exp(lp), log10_p = lp / log(10), lp = lp, stringsAsFactors = FALSE) }))",
        f"sx_la <- sx_ladj(sx_dn$lp, {r_str(adjust)}); sx_dn$lp <- NULL",
        "sx_dn$p_adjusted <- exp(sx_la); sx_dn$log10_p_adjusted <- sx_la / log(10)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Dunn pairwise comparisons\", sx_dn, notes = paste0(\"Pooled average ranks over all \", sx_k, \" groups \",",
        "    \"(not re-ranked per pair); tie-corrected variance; z = mean rank of group_1 minus group_2 over its SE; \",",
        f"    \"two-sided normal p, no continuity correction. Adjustment: {ADJUST_LABEL[adjust]} over the \", nrow(sx_dn),",
        "    \" comparisons (family = all pairs of this analysis).\")),",
        f"  sx_table(\"Kruskal-Wallis test\", sx_kwt, notes = {_KW_NOTE}),",
        "  sx_table(\"Group rank summary\", sx_grp)),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _friedman(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    vs = ctx.aliases("conditions")
    L = _prep(ctx, "conditions") + [
        f"sx_M <- as.matrix(sx_d[, {r_vec(vs)}, drop = FALSE]); sx_n <- nrow(sx_M); sx_k <- ncol(sx_M)",
        "if (sx_n < 2) stop(\"Invalid input: \", sx_n, \" complete block(s); at least 2 are needed.\")",
        "if (all(apply(sx_M, 1, function(r) length(unique(r)) == 1))) stop(\"Not estimable (all_blocks_tied): every block \",",
        "  \"has the same value in all conditions, so the within-block ranks carry no information.\")",
        "sx_ft <- stats::friedman.test(sx_M)",
        "sx_Q <- unname(sx_ft$statistic); sx_lp <- stats::pchisq(sx_Q, sx_k - 1, lower.tail = FALSE, log.p = TRUE)",
        "sx_rk <- t(apply(sx_M, 1, rank))",
        "sx_tab <- data.frame(Q = sx_Q, df = sx_k - 1, p = exp(sx_lp), log10_p = sx_l10(sx_lp), blocks = sx_n,",
        "  kendalls_W = sx_Q / (sx_n * (sx_k - 1)), tied_blocks = sum(apply(sx_M, 1, anyDuplicated) > 0))",
        "sx_cond <- data.frame(condition = unname(sx_names[colnames(sx_M)]), mean_rank = colMeans(sx_rk),",
        "  median = apply(sx_M, 2, stats::median), stringsAsFactors = FALSE)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Friedman test\", sx_tab, notes = paste0(\"Within-block average ranks, tie-corrected Q, chi-square on \",",
        "    \"k - 1 df (asymptotic). Kendall's W = Q / (n (k - 1)). Complete blocks only: \", sx_n, \" used, \",",
        "    nrow(dat) - sx_n, \" rows missing a condition excluded.\")),",
        "  sx_table(\"Condition rank summary\", sx_cond)),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _ks(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    method = ctx.opts["method"]
    L = _two_groups(ctx) + [
        "sx_ties <- anyDuplicated(c(sx_x, sx_z)) > 0",
        f"sx_meth <- {r_str(method)}",
        "if (sx_meth == \"exact\" && sx_ties) stop(\"Exact p-value refused: the pooled data contain ties, and the exact \",",
        "  \"Kolmogorov-Smirnov distribution is calibrated for continuous (tie-free) data. Choose the asymptotic method \",",
        "  \"(flagged as approximate with ties).\")",
        "sx_exact <- switch(sx_meth, exact = TRUE, asymptotic = FALSE, auto = !sx_ties && length(sx_x) * length(sx_z) < 10000)",
        "sx_kt <- suppressWarnings(stats::ks.test(sx_x, sx_z, exact = sx_exact))",
        "sx_lab <- if (sx_exact) \"exact (continuous null, no ties)\" else \"asymptotic Kolmogorov limit\"",
        "sx_tab <- data.frame(n1 = length(sx_x), n2 = length(sx_z), D = unname(sx_kt$statistic), p = sx_kt$p.value,",
        "  log10_p = sx_l10p(sx_kt$p.value), method = sx_lab, ties = sx_ties, alternative = \"two.sided\", stringsAsFactors = FALSE)",
        "sx_u <- sort(unique(c(sx_x, sx_z))); sx_F1 <- stats::ecdf(sx_x)(sx_u); sx_F2 <- stats::ecdf(sx_z)(sx_u)",
        "sx_tab$location <- sx_u[which.max(abs(sx_F1 - sx_F2))]",
        "sx_checks <- if (sx_ties && !sx_exact) paste0(\"Ties in the pooled data: the asymptotic p-value assumes continuous \",",
        "  \"data and is conservative with ties.\") else character()",
        "sx_tabs <- list(sx_table(\"Two-sample Kolmogorov-Smirnov test\", sx_tab, notes = paste0(sx_orient, \". D = max |F1 - F2| \",",
        "  \"over the pooled values (location = smallest value attaining it). Two-sided only. A test of whole distributions, \",",
        "  \"not of means or medians.\")))",
        "if (length(sx_u) <= 1000) sx_tabs[[2]] <- sx_table(\"Empirical distribution functions\", data.frame(value = sx_u,",
        "  ecdf_first = sx_F1, ecdf_second = sx_F2, difference = sx_F1 - sx_F2))",
        f"sx_result <- list(tables = sx_tabs, checks = sx_checks, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _ordinal_policy(signed: bool, *slots: str):
    """Ordinal variables are ranked by category position. Across several variables (paired, conditions) the positions
    are comparable only on ONE category scale: the variables must have identical categories. Signed-rank tests rank the
    MAGNITUDES of differences, which needs interval values: ordinal variables are refused there (use the sign test, or
    treat the variable as continuous explicitly)."""
    from ..core.variables import Measure

    def check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
        names = [n for s in slots for n in vars_.get(s, [])]
        ordinal = [n for n in names if ds.var(n).measure is Measure.ORDINAL]
        if signed and ordinal:
            raise AnalysisInputError(
                f"{ds.var(ordinal[0]).display_name} is ordinal: a signed-rank test ranks the sizes of differences, which "
                "needs interval values. Use the sign test, or tick \"Treat as continuous for this analysis\".")
        if len(names) > 1 and ordinal:
            if len(ordinal) != len(names) or len({tuple(ds.levels(n)) for n in names}) != 1:
                raise AnalysisInputError(
                    "Ordinal variables compared within cases must share one category scale (identical categories); "
                    + ", ".join(f"{ds.var(n).display_name}: {ds.levels(n)}" for n in names) + ".")
    return check


def _both(a, b):
    def check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
        a(ds, vars_, opts)
        b(ds, vars_, opts)
    return check


def _check_pairwise(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    design = opts["design"]
    if design == "independent":
        if not vars_.get("dependent") or not vars_.get("group") or vars_.get("conditions"):
            raise AnalysisInputError("The independent design needs an outcome and a grouping variable (and no conditions).")
    else:
        if vars_.get("dependent") or vars_.get("group") or len(vars_.get("conditions", [])) < 3:
            raise AnalysisInputError("The paired design needs 3 or more condition variables (wide format) and no "
                                     "outcome / grouping variable.")


def _pairwise(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    adjust, method = ctx.opts["adjust"], ctx.opts["method"]
    if ctx.opts["design"] == "independent":
        L = _groups_base(ctx, 3) + [
            "sx_pairs <- utils::combn(sx_k, 2)",
            "sx_pw <- do.call(rbind, lapply(seq_len(ncol(sx_pairs)), function(j) { i1 <- sx_pairs[1, j]; i2 <- sx_pairs[2, j]",
            "  a <- sx_y[sx_g == sx_lv[i1]]; b <- sx_y[sx_g == sx_lv[i2]]",
            f"  r <- sx_rank_sum(a, b, {r_str(method)}, \"two.sided\")",
            "  data.frame(group_1 = sx_lv[i1], group_2 = sx_lv[i2], r[, c(\"n1\", \"n2\", \"U\", \"z\", \"p\", \"log10_p\", \"method\")],",
            "    rank_biserial = r$rank_biserial, stringsAsFactors = FALSE) }))",
            "sx_note <- paste0(\"Each pair re-ranked on its own two groups (not Dunn's pooled ranks); U for group_1; \",",
            "  \"rank-biserial = 2U / (n1 n2) - 1 oriented group_1 vs group_2.\")",
        ]
    else:
        vs = ctx.aliases("conditions")
        L = _prep(ctx, "conditions") + [
            f"sx_M <- as.matrix(sx_d[, {r_vec(vs)}, drop = FALSE]); sx_k <- ncol(sx_M)",
            "if (nrow(sx_M) < 1) stop(\"Invalid input: no complete blocks.\")",
            "sx_pairs <- utils::combn(sx_k, 2)",
            "sx_pw <- do.call(rbind, lapply(seq_len(ncol(sx_pairs)), function(j) { i1 <- sx_pairs[1, j]; i2 <- sx_pairs[2, j]",
            "  v <- sx_M[, i2] - sx_M[, i1]; z0 <- sum(v == 0); v <- v[v != 0]",
            "  base <- data.frame(earlier = unname(sx_names[colnames(sx_M)[i1]]), later = unname(sx_names[colnames(sx_M)[i2]]),",
            "    blocks = nrow(sx_M), zeros = z0, stringsAsFactors = FALSE)",
            "  if (!length(v)) return(cbind(base, data.frame(n_nonzero = 0, V = NA_real_, z = NA_real_, p = NA_real_,",
            "    log10_p = NA_real_, method = \"untested: every difference is 0 (not in the family)\", rank_biserial = NA_real_,",
            "    stringsAsFactors = FALSE)))",
            f"  r <- sx_signed_rank(v, {r_str(method)}, \"two.sided\")",
            "  cbind(base, r[, c(\"n_nonzero\", \"V\", \"z\", \"p\", \"log10_p\", \"method\", \"rank_biserial\")]) }))",
            "sx_note <- paste0(\"Signed-rank test of later minus earlier condition on the \", nrow(sx_M), \" blocks complete on \",",
            "  \"every condition (one sample for the whole family; \", nrow(dat) - nrow(sx_M), \" incomplete rows excluded); \",",
            "  \"zeros dropped per pair; matched rank-biserial oriented later minus earlier.\")",
        ]
    L += [
        "# natural-log p per pair: direct normal tail for asymptotic pairs, log of the exact p otherwise; NA = untested",
        "sx_lpp <- ifelse(is.na(sx_pw$z), log(sx_pw$p), sx_norm_lp(sx_pw$z, \"two.sided\"))",
        f"sx_la <- sx_ladj(sx_lpp, {r_str(adjust)})",
        "sx_pw$p_adjusted <- exp(sx_la); sx_pw$log10_p_adjusted <- sx_la / log(10)",
        "sx_result <- list(tables = list(sx_table(\"Pairwise Wilcoxon tests\", sx_pw, notes = paste0(sx_note, \" Two-sided. \",",
        f"  \"Adjustment: {ADJUST_LABEL[adjust]} over the \", sum(!is.na(sx_pw$p)), \" tested pairs.\"))),",
        f"  {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _with_ordmap(build):
    return lambda c: build(c) + ORDMAP_TABLE


def specs() -> list[AnalysisSpec]:
    out = _specs()
    for sp in out:
        sp.build = _with_ordmap(sp.build)
    return out


def _specs() -> list[AnalysisSpec]:
    fam = "Nonparametric"
    G1 = Option("group1", "First group", "level", None, slot="group", required=False,
                help="Leave unset only when the grouping variable has exactly two categories (category order).")
    G2 = Option("group2", "Second group", "level", None, slot="group", required=False)
    one = [Slot("dependent", "Variable (continuous or ordinal)", "rankable")]
    pair = [Slot("first", "First measurement", "rankable"), Slot("second", "Second measurement", "rankable")]
    two = [Slot("dependent", "Outcome (continuous or ordinal)", "rankable"), Slot("group", "Grouping variable", "categorical")]
    cpairs = "Complete pairs."
    return [
        AnalysisSpec("sign_one_sample", fam, "Sign test (one sample)", "Signs of x - reference, exact binomial.",
                     one, [MU, ALTERNATIVE, CONF], ["stats"], lambda c: _sign(c, False), constant_ok=("dependent",)),
        AnalysisSpec("sign_paired", fam, "Sign test (paired)", "Signs of first - second over complete pairs.",
                     pair, [ALTERNATIVE, CONF], ["stats"], lambda c: _sign(c, True), missing_data=cpairs,
                     constant_ok=("first", "second"), check=_ordinal_policy(False, "first", "second")),
        AnalysisSpec("wilcoxon_one_sample", fam, "Wilcoxon signed-rank test (one sample)",
                     "Signed ranks of x - reference; exact or asymptotic, labelled.", one,
                     [MU, RANK_METHOD, ALTERNATIVE], ["stats"], lambda c: _signed_rank(c, False), constant_ok=("dependent",),
                     check=_ordinal_policy(True, "dependent")),
        AnalysisSpec("wilcoxon_paired", fam, "Wilcoxon signed-rank test (paired)",
                     "Signed ranks of first - second over complete pairs; exact or asymptotic, labelled.", pair,
                     [RANK_METHOD, ALTERNATIVE], ["stats"], lambda c: _signed_rank(c, True), missing_data=cpairs,
                     constant_ok=("first", "second"), check=_ordinal_policy(True, "first", "second")),
        AnalysisSpec("mann_whitney", fam, "Mann-Whitney U test (two independent groups)",
                     "Rank-sum test; U for the first group, probability of superiority and rank-biserial (Cliff's delta).",
                     two, [G1, G2, RANK_METHOD, ALTERNATIVE], ["stats"], _mann_whitney, check=_check_groups,
                     constant_ok=("dependent",)),
        AnalysisSpec("kruskal_wallis", fam, "Kruskal-Wallis test", "Rank test across independent groups; epsilon squared.",
                     two, [], ["stats"], _kruskal, constant_ok=("dependent",)),
        AnalysisSpec("friedman", fam, "Friedman test (3+ related conditions)",
                     "Within-block ranks across conditions in wide format (complete blocks); Kendall's W.",
                     [Slot("conditions", "Conditions (one column each)", "rankable", 3, 10)], [], ["stats"], _friedman,
                     missing_data="Complete blocks (rows observed on every condition).", constant_ok=("conditions",),
                     check=_ordinal_policy(False, "conditions")),
        AnalysisSpec("ks_two_sample", fam, "Kolmogorov-Smirnov test (two samples)",
                     "Compares two whole distributions (D = max ECDF difference); exact only for untied data.",
                     [Slot("dependent", "Outcome (continuous or ordinal)", "rankable"),
                      Slot("group", "Grouping variable", "categorical")],
                     [G1, G2, Option("method", "p-value method", "choice", "auto",
                                     [("auto", "Auto: exact when untied and n1 n2 < 10000, otherwise asymptotic"),
                                      ("exact", "Exact (refused when the data contain ties)"),
                                      ("asymptotic", "Asymptotic (Kolmogorov limit)")])],
                     ["stats"], _ks, check=_check_groups),
        AnalysisSpec("dunn", fam, "Dunn post-hoc test (after Kruskal-Wallis)",
                     "All pairwise comparisons on the pooled Kruskal-Wallis ranks; Holm by default.",
                     two, [ADJUST_HOLM], ["stats"], _dunn, constant_ok=("dependent",)),
        AnalysisSpec("pairwise_wilcoxon", fam, "Pairwise Wilcoxon tests",
                     "Independent groups (re-ranked rank-sum per pair) or 3+ related conditions (signed rank per pair on "
                     "complete blocks); Holm by default.",
                     [Slot("dependent", "Outcome (independent design)", "rankable", 0, 1),
                      Slot("group", "Grouping variable (independent design)", "categorical", 0, 1),
                      Slot("conditions", "Conditions (paired design, one column each)", "rankable", 0, 10)],
                     [Option("design", "Design", "choice", "independent",
                             [("independent", "Independent groups"), ("paired", "Related conditions (paired)")]),
                      RANK_METHOD, ADJUST_HOLM],
                     ["stats"], _pairwise, check=_both(_check_pairwise, _ordinal_policy(True, "conditions")),
                     constant_ok=("conditions",),
                     missing_data="Independent: complete cases. Paired: blocks complete on every condition."),
    ]
