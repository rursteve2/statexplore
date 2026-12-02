"""Categorical tests C19-C22, C25, C26 (Milestone A section 3.3, owner decision A-02). Row-level data only: a frequency
table must be expanded to one row per case (counts are never read from a weight column; sampling weights are never
treated as counts). The event category is always chosen explicitly; no test is substituted automatically.

  C19 prop_one   one-proportion score test, stats::prop.test(k, n, p0), continuity correction an explicit option
                 (default OFF); Wilson score interval (continuity-corrected Wilson when the correction is on).
  C20 prop_two   two independent proportions, stats::prop.test pooled-null score (chi-square) test; signed RD with two
                 SEPARATELY labelled intervals (Wald unpooled = the prop.test interval without correction; Newcombe hybrid
                 score, method 10); RR (Katz log) and OR (Woolf log) separately; zero cells give typed-unavailable ratios.
  C21 binom_exact exact binomial stats::binom.test (two-sided p sums the probabilities <= that of the observed count, R's
                 relative tolerance 1 + 1e-7), Clopper-Pearson interval; 0 and n successes are valid.
  C22 gof_chisq  Pearson chi-square goodness of fit against PRESPECIFIED probabilities (entered in category order, > 0,
                 summing to 1; empty = equal), df = k - 1, expected counts, Pearson residuals, Cohen's w = sqrt(X2 / n);
                 every category of the variable is counted (unobserved categories as 0). Sparse expected counts warn.
  C25 mcnemar    paired binary: exact binomial on the discordant pairs (default) or asymptotic chi-square with an explicit
                 continuity option; paired RD = (b - c) / n, matched OR = b / c (b = event in first only). No discordant
                 pair: descriptive only, status no_informative_pairs (never evidence of equivalence).
  C26 cochran_q  k >= 3 matched binary conditions, complete blocks, direct Q = (k - 1)(k sum C^2 - N^2) / (k sum R -
                 sum R^2), df k - 1; no varying block: status no_informative_blocks. Optional pairwise exact McNemar family
                 (Holm default, BH optional); pairs without discordance are untested and not counted in the family.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Any

from ..rbridge.codegen import factor_label, r_num, r_str, r_vec
from .framework import ALTERNATIVE, CONF, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot
from .inference_r import ADJUST_HOLM, ADJUST_LABEL, INFERENCE_R

P0 = Option("p0", "Null proportion p0", "float", 0.5, min=0.0001, max=0.9999)
CORRECT = Option("correct", "Continuity correction (Yates)", "bool", False,
                 help="Off by default (A-02). Turn on only if your analysis plan prescribes it.")


def _event(ctx: Ctx, slot: str) -> str:
    """Label of the event category, taken from a variable that has it (AUD3-04: it may occur only at a later
    measurement, e.g. incidence with no event at baseline)."""
    names = [n for s in ((slot, "second") if slot == "first" else (slot,)) for n in ctx.vars.get(s, [])]
    code = ctx.opts["event"]
    owner = next((n for n in names if code in ctx.ds.levels(n)), names[0])
    return factor_label(ctx.ds, owner, code)


def _sample(ctx: Ctx, *slots: str) -> list[str]:
    return [f"sx_used <- {r_vec(ctx.used(*slots))}", "sx_d <- sx_complete(dat, sx_used)",
            "if (nrow(sx_d) < 1) stop(\"Invalid input: no complete rows for these variables.\")"]


def _lp_chisq_or_z(stat: str, diff: str, alt: str) -> str:
    """Direct log p of a 1-df score chi-square, signed for one-sided alternatives exactly as prop.test does."""
    if alt == "two.sided":
        return f"stats::pchisq({stat}, 1, lower.tail = FALSE, log.p = TRUE)"
    return f"stats::pnorm(sign({diff}) * sqrt({stat}), lower.tail = {'TRUE' if alt == 'less' else 'FALSE'}, log.p = TRUE)"


# --------------------------------------------------------------------------------------------------------- C19 / C21

def _one_prop(ctx: Ctx, exact: bool) -> str:
    from .builders import COMMON_TAIL

    y = ctx.one("outcome")
    p0, conf, alt = r_num(ctx.opts["p0"]), r_num(ctx.opts["conf"]), ctx.opts["alternative"]
    L = _sample(ctx, "outcome") + [
        INFERENCE_R,
        f"sx_ev <- {r_str(_event(ctx, 'outcome'))}",
        f"sx_n <- nrow(sx_d); sx_k <- sum(as.character(sx_d${y}) == sx_ev); sx_p0 <- {p0}",
        "sx_cats <- length(unique(as.character(sx_d$" + y + ")))",
    ]
    note_cat = ("paste0(\"Event = \", sx_ev, \" of \", sx_names[[\"" + y + "\"]], \"; every other category counts as \","
                "\"non-event\", if (sx_cats > 2) paste0(\" (\", sx_cats - 1, \" other categories pooled)\") else \"\", \". \")")
    if exact:
        L += [
            f"sx_bt <- stats::binom.test(sx_k, sx_n, p = sx_p0, alternative = {r_str(alt)}, conf.level = {conf})",
            "sx_tab <- data.frame(n = sx_n, events = sx_k, proportion = sx_k / sx_n, p0 = sx_p0, p = sx_bt$p.value,",
            "  log10_p = sx_l10p(sx_bt$p.value), ci_low = sx_bt$conf.int[1], ci_high = sx_bt$conf.int[2],",
            f"  ci_method = \"Clopper-Pearson exact\", alternative = {r_str(alt)}, stringsAsFactors = FALSE)",
            "sx_result <- list(tables = list(sx_table(\"Exact binomial test\", sx_tab, notes = paste0(" + note_cat + ",",
            "  \"Exact binomial p (stats::binom.test). Two-sided p sums the probabilities of all counts no more likely than \",",
            "  \"the observed one (relative tolerance 1e-7). log10_p is log10 of the exact p (NA if it underflows). \",",
            f"  format(100 * {conf}), \"% Clopper-Pearson interval\", if ({r_str(alt)} != \"two.sided\") \" (one-sided)\" else \"\",",
            "  \".\"))),",
            f"  {COMMON_TAIL})",
        ]
    else:
        correct = "TRUE" if ctx.opts["correct"] else "FALSE"
        L += [
            f"sx_pt <- suppressWarnings(stats::prop.test(sx_k, sx_n, p = sx_p0, alternative = {r_str(alt)}, "
            f"conf.level = {conf}, correct = {correct}))",
            "sx_stat <- unname(sx_pt$statistic)",
            f"sx_lp <- {_lp_chisq_or_z('sx_stat', 'sx_k / sx_n - sx_p0', alt)}",
            "sx_tab <- data.frame(n = sx_n, events = sx_k, proportion = sx_k / sx_n, p0 = sx_p0, chi_square = sx_stat,",
            "  df = 1, p = exp(sx_lp), log10_p = sx_l10(sx_lp), ci_low = sx_pt$conf.int[1], ci_high = sx_pt$conf.int[2],",
            f"  ci_method = {r_str('Wilson score with continuity correction' if ctx.opts['correct'] else 'Wilson score')},",
            f"  test_method = {r_str('score test with Yates continuity correction (user-selected)' if ctx.opts['correct'] else 'score test, no continuity correction')},",
            f"  alternative = {r_str(alt)}, stringsAsFactors = FALSE)",
            "sx_checks <- if (sx_n * sx_p0 < 5 || sx_n * (1 - sx_p0) < 5) paste0(\"Small expected counts (n p0 = \",",
            "  signif(sx_n * sx_p0, 4), \", n (1 - p0) = \", signif(sx_n * (1 - sx_p0), 4), \"): the score approximation may \",",
            "  \"be poor. The exact binomial test is available as a separate analysis; it is not substituted automatically.\") else",
            "  character()",
            "sx_result <- list(tables = list(sx_table(\"One-proportion score test\", sx_tab, notes = paste0(" + note_cat + ",",
            "  \"Score (chi-square) test of p = p0, stats::prop.test; one-sided p uses the signed root. \",",
            f"  format(100 * {conf}), \"% \", sx_tab$ci_method, \" interval\", if ({r_str(alt)} != \"two.sided\") \" (one-sided)\" else \"\",",
            "  \".\"))),",
            f"  checks = sx_checks, {COMMON_TAIL})",
        ]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------------------- C20

def _check_groups(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any], slot: str = "group",
                  k1: str = "group1", k2: str = "group2") -> None:
    g = vars_.get(slot, [None])[0]
    a, b = opts.get(k1), opts.get(k2)
    if (a is None) != (b is None):
        raise AnalysisInputError("Choose both groups, or neither.")
    if a is not None and a == b:
        raise AnalysisInputError("The two groups must differ.")
    if g is not None and a is None and len(ds.levels(g)) != 2:
        raise AnalysisInputError(f"{ds.var(g).display_name} has {len(ds.levels(g))} categories: choose the two groups "
                                 "to compare explicitly.")


def group_labels(ctx: Ctx, slot: str = "group", k1: str = "group1", k2: str = "group2") -> tuple[str, str]:
    name = ctx.vars[slot][0]
    a, b = ctx.opts.get(k1), ctx.opts.get(k2)
    if a is None:
        a, b = ctx.ds.levels(name)
    return factor_label(ctx.ds, name, a), factor_label(ctx.ds, name, b)


def _two_prop(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    y, g = ctx.one("outcome"), ctx.one("group")
    l1, l2 = group_labels(ctx)
    conf, alt = r_num(ctx.opts["conf"]), ctx.opts["alternative"]
    correct = "TRUE" if ctx.opts["correct"] else "FALSE"
    L = _sample(ctx, "outcome", "group") + [
        INFERENCE_R,
        f"sx_ev <- {r_str(_event(ctx, 'outcome'))}; sx_l1 <- {r_str(l1)}; sx_l2 <- {r_str(l2)}",
        f"sx_gv <- as.character(sx_d${g}); sx_other <- sum(!(sx_gv %in% c(sx_l1, sx_l2)))",
        "sx_d <- sx_d[sx_gv %in% c(sx_l1, sx_l2), , drop = FALSE]; sx_gv <- sx_gv[sx_gv %in% c(sx_l1, sx_l2)]",
        f"sx_e <- c(sum(sx_gv == sx_l1 & as.character(sx_d${y}) == sx_ev), sum(sx_gv == sx_l2 & as.character(sx_d${y}) == sx_ev))",
        "sx_nn <- c(sum(sx_gv == sx_l1), sum(sx_gv == sx_l2)); sx_f <- sx_nn - sx_e",
        "if (any(sx_nn == 0)) stop(\"Invalid input: a chosen group has no complete rows (\", sx_l1, \": \", sx_nn[1], \", \",",
        "  sx_l2, \": \", sx_nn[2], \").\")",
        "if (sum(sx_e) == 0 || sum(sx_f) == 0) stop(\"Not estimable (no_outcome_variation): \", if (sum(sx_e) == 0) \"no\" else",
        "  \"every\", \" analysed row has the event category, so the two proportions cannot be compared.\")",
        "sx_p <- sx_e / sx_nn",
        f"sx_pt <- suppressWarnings(stats::prop.test(sx_e, sx_nn, alternative = {r_str(alt)}, conf.level = {conf}, correct = {correct}))",
        "sx_stat <- unname(sx_pt$statistic)",
        f"sx_lp <- {_lp_chisq_or_z('sx_stat', 'sx_p[1] - sx_p[2]', alt)}",
        f"sx_z <- stats::qnorm(1 - (1 - {conf}) / 2)",
        "sx_rd <- sx_p[1] - sx_p[2]; sx_rd_se <- sqrt(sum(sx_p * (1 - sx_p) / sx_nn))",
        "sx_w <- lapply(1:2, function(i) suppressWarnings(stats::prop.test(sx_e[i], sx_nn[i], correct = FALSE, conf.level = "
        f"{conf})$conf.int))",
        "sx_new <- c(sx_rd - sqrt((sx_p[1] - sx_w[[1]][1])^2 + (sx_w[[2]][2] - sx_p[2])^2),",
        "            sx_rd + sqrt((sx_w[[1]][2] - sx_p[1])^2 + (sx_p[2] - sx_w[[2]][1])^2))",
        "sx_rr <- if (all(sx_e > 0)) sx_p[1] / sx_p[2] else NA_real_",
        "sx_rr_se <- if (all(sx_e > 0)) sqrt(1 / sx_e[1] - 1 / sx_nn[1] + 1 / sx_e[2] - 1 / sx_nn[2]) else NA_real_",
        "sx_or <- if (all(c(sx_e, sx_f) > 0)) (sx_e[1] * sx_f[2]) / (sx_f[1] * sx_e[2]) else NA_real_",
        "sx_or_se <- if (all(c(sx_e, sx_f) > 0)) sqrt(sum(1 / c(sx_e, sx_f))) else NA_real_",
        "sx_wald_ok <- sx_rd_se > 0",
        "sx_eff <- data.frame(",
        "  measure = c(\"Risk difference\", \"Risk difference\", \"Risk ratio\", \"Odds ratio\"),",
        "  estimate = c(sx_rd, sx_rd, sx_rr, sx_or), se = c(sx_rd_se, NA, sx_rr_se, sx_or_se),",
        "  se_scale = c(\"risk\", \"\", \"log\", \"log\"),",
        "  ci_low = c(if (sx_wald_ok) sx_rd - sx_z * sx_rd_se else NA, sx_new[1], exp(log(sx_rr) - sx_z * sx_rr_se),",
        "             exp(log(sx_or) - sx_z * sx_or_se)),",
        "  ci_high = c(if (sx_wald_ok) sx_rd + sx_z * sx_rd_se else NA, sx_new[2], exp(log(sx_rr) + sx_z * sx_rr_se),",
        "              exp(log(sx_or) + sx_z * sx_or_se)),",
        "  ci_method = c(\"Wald, unpooled SE (equals the prop.test interval without continuity correction)\",",
        "    \"Newcombe hybrid score (Wilson limits, method 10)\", \"Katz log Wald\", \"Woolf log Wald\"),",
        "  status = c(if (sx_wald_ok) \"ok\" else \"unavailable: unpooled SE is 0 (both proportions are 0 or 1)\", \"ok\",",
        "    if (is.na(sx_rr)) \"unavailable: no events in a group (ratio 0 or infinite, log interval undefined)\" else \"ok\",",
        "    if (is.na(sx_or)) \"unavailable: a zero cell (odds ratio 0 or infinite, log interval undefined)\" else \"ok\"),",
        "  stringsAsFactors = FALSE)",
        "sx_grp <- data.frame(group = c(sx_l1, sx_l2), n = sx_nn, events = sx_e, proportion = sx_p, stringsAsFactors = FALSE)",
        "sx_test <- data.frame(chi_square = sx_stat, df = 1, p = exp(sx_lp), log10_p = sx_l10(sx_lp),",
        f"  test_method = {r_str('pooled score (chi-square) test with Yates continuity correction (user-selected)' if ctx.opts['correct'] else 'pooled score (chi-square) test, no continuity correction')},",
        f"  alternative = {r_str(alt)}, stringsAsFactors = FALSE)",
        "sx_exp <- outer(sx_nn, c(sum(sx_e), sum(sx_f))) / sum(sx_nn)",
        "sx_checks <- if (any(sx_exp < 5)) paste0(\"Small expected counts (minimum \", signif(min(sx_exp), 3), \"): the score \",",
        "  \"test approximation may be poor; Fisher's exact test is available in the 2 x 2 table analysis (not substituted \",",
        "  \"automatically).\") else character()",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Group proportions\", sx_grp, notes = paste0(\"Event = \", sx_ev, \" of \", sx_names[[\"" + y + "\"]],",
        "    \"; other categories count as non-event.\", if (sx_other > 0) paste0(\" \", sx_other, \" rows in other groups \",",
        "    \"excluded.\") else \"\")),",
        "  sx_table(\"Two-proportion test\", sx_test, notes = paste0(\"H0: p1 = p2 (pooled null). Difference = \", sx_l1,",
        "    \" minus \", sx_l2, \"; one-sided p uses the signed root of the chi-square.\")),",
        "  sx_table(\"Effect measures (unadjusted)\", sx_eff, notes = paste0(\"Signed risk difference = \", sx_l1, \" minus \",",
        f"    sx_l2, \"; ratios \", sx_l1, \" / \", sx_l2, \". Two-sided \", format(100 * {conf}), \"% intervals; the two RD \",",
        "    \"intervals are different estimators of the interval and are labelled separately.\"))),",
        f"  checks = sx_checks, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------------------- C22

def parse_probs(text: str, k: int) -> list[float] | None:
    """Prespecified probabilities: '' = equal; else k numbers (decimals or a/b fractions) separated by ',' or ';'."""
    text = (text or "").strip()
    if not text:
        return None
    parts = [p.strip() for p in text.replace(";", ",").split(",") if p.strip()]
    try:
        fr = [Fraction(p) for p in parts]
    except (ValueError, ZeroDivisionError):
        raise AnalysisInputError(f"Expected probabilities: could not read {text!r}; enter numbers or fractions such as "
                                 "0.25, 0.5, 0.25 or 1/3, 1/3, 1/3.") from None
    if len(fr) != k:
        raise AnalysisInputError(f"Expected probabilities: {len(fr)} values for {k} categories (one per category, in the "
                                 "category order).")
    if any(f <= 0 for f in fr):
        raise AnalysisInputError("Expected probabilities must all be > 0 (structural zeros are not in scope).")
    if abs(float(sum(fr)) - 1.0) > 1e-9:
        raise AnalysisInputError(f"Expected probabilities must sum to 1 (they sum to {float(sum(fr)):.10g}); they are "
                                 "never rescaled automatically.")
    return [float(f) for f in fr]


def _check_gof(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    from .eda import category_codes

    codes, _labels = category_codes(ds, vars_["variable"][0])
    if len(codes) < 2:
        raise AnalysisInputError("Goodness of fit needs at least two categories.")
    parse_probs(opts.get("probs", ""), len(codes))


def _gof(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL
    from .eda import category_codes

    y = ctx.one("variable")
    _codes, labels = category_codes(ctx.ds, ctx.vars["variable"][0])
    probs = parse_probs(ctx.opts.get("probs", ""), len(labels))
    pv = "rep(1 / " + str(len(labels)) + ", " + str(len(labels)) + ")" if probs is None else \
        "c(" + ", ".join(r_num(p) for p in probs) + ")"
    L = _sample(ctx, "variable") + [
        INFERENCE_R,
        f"sx_lab <- {r_vec(labels)}; sx_pr <- {pv}",
        f"sx_obs <- as.vector(table(factor(as.character(sx_d${y}), levels = sx_lab)))",
        "sx_n <- sum(sx_obs); sx_k <- length(sx_obs)",
        "sx_ct <- suppressWarnings(stats::chisq.test(sx_obs, p = sx_pr))",
        "sx_stat <- unname(sx_ct$statistic); sx_lp <- stats::pchisq(sx_stat, sx_k - 1, lower.tail = FALSE, log.p = TRUE)",
        "sx_cat <- data.frame(category = sx_lab, observed = sx_obs, probability = sx_pr, expected = sx_n * sx_pr,",
        "  pearson_residual = (sx_obs - sx_n * sx_pr) / sqrt(sx_n * sx_pr), stringsAsFactors = FALSE)",
        "sx_test <- data.frame(chi_square = sx_stat, df = sx_k - 1, p = exp(sx_lp), log10_p = sx_l10(sx_lp),",
        "  cohens_w = sqrt(sx_stat / sx_n), n = sx_n)",
        "sx_ex <- sx_n * sx_pr",
        "sx_checks <- if (any(sx_ex < 5)) paste0(\"Sparse expected counts: \", sum(sx_ex < 5), \" of \", sx_k, \" categories \",",
        "  \"expect fewer than 5 (minimum \", signif(min(sx_ex), 3), \"); the chi-square approximation may be poor.\") else character()",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Goodness-of-fit categories\", sx_cat, notes = paste0(\"Categories of \", sx_names[[\"" + y + "\"]],",
        f"    \" in category order (unobserved categories count 0). Probabilities: \", {r_str('equal (1 / k)' if probs is None else 'prespecified by the user')}, \".\")),",
        "  sx_table(\"Chi-square goodness-of-fit test\", sx_test, notes = paste0(\"Pearson X2 = sum (O - E)^2 / E, df = k - 1 \",",
        "    \"(no parameters estimated from the data), no continuity correction. Cohen's w = sqrt(X2 / n).\"))),",
        f"  checks = sx_checks, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------------------------------------- C25 / C26

def _binary_matrix(ctx: Ctx, slot: str) -> list[str]:
    """sx_Y: 0/1 matrix (1 = event) of the slot's variables over complete rows; refuses non-binary or mismatched codings."""
    vs = ctx.aliases(slot) if slot == "conditions" else [ctx.one("first"), ctx.one("second")]
    return [
        f"sx_ev <- {r_str(_event(ctx, 'conditions' if slot == 'conditions' else 'first'))}",
        f"sx_vs <- {r_vec(vs)}",
        "sx_all <- unique(unlist(lapply(sx_vs, function(v) as.character(sx_d[[v]]))))",
        "if (length(setdiff(sx_all, sx_ev)) > 1) stop(\"Invalid input: the variables must share the same two categories \",",
        "  \"(event = \", sx_ev, \"); found \", paste(sort(sx_all), collapse = \", \"), \".\")",
        "sx_non <- setdiff(sx_all, sx_ev); sx_non <- if (length(sx_non)) sx_non else \"(no non-event observed)\"",
        "sx_Y <- sapply(sx_vs, function(v) as.integer(as.character(sx_d[[v]]) == sx_ev))",
        "if (!is.matrix(sx_Y)) sx_Y <- matrix(sx_Y, nrow = 1, dimnames = list(NULL, sx_vs))",
    ]


def _check_mcnemar(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    if opts.get("method") == "exact" and opts.get("correct"):
        raise AnalysisInputError("The continuity correction applies only to the asymptotic McNemar test; the exact "
                                 "binomial test has none. Untick it or choose the asymptotic method.")


def _mcnemar(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    a, b = ctx.one("first"), ctx.one("second")
    exact = ctx.opts["method"] == "exact"
    corr = bool(ctx.opts["correct"])
    L = _sample(ctx, "first", "second") + [INFERENCE_R, *_binary_matrix(ctx, "pair")] + [
        "sx_n <- nrow(sx_Y)",
        "sx_a <- sum(sx_Y[, 1] == 1 & sx_Y[, 2] == 1); sx_b <- sum(sx_Y[, 1] == 1 & sx_Y[, 2] == 0)",
        "sx_c <- sum(sx_Y[, 1] == 0 & sx_Y[, 2] == 1); sx_dd <- sum(sx_Y[, 1] == 0 & sx_Y[, 2] == 0)",
        "sx_tab2 <- data.frame(second_event = c(sx_a, sx_c), second_non_event = c(sx_b, sx_dd))",
        "sx_checks <- character()",
        "if (sx_b + sx_c == 0) {",
        "  sx_test <- data.frame(b = sx_b, c = sx_c, discordant = 0, statistic = NA_real_, df = NA_real_, p = NA_real_,",
        "    log10_p = NA_real_, method = " + r_str("exact binomial on discordant pairs" if exact else "asymptotic chi-square")
        + ", status = \"no_informative_pairs\", stringsAsFactors = FALSE)",
        "  sx_checks <- \"No discordant pairs (no_informative_pairs): the test is undefined and the table is descriptive only. \"",
        "  sx_checks <- paste0(sx_checks, \"This is not evidence that the two measurements agree or are equivalent.\")",
        "} else {",
    ]
    if exact:
        L += [
            "  sx_bt <- stats::binom.test(sx_b, sx_b + sx_c, 0.5)",
            "  sx_test <- data.frame(b = sx_b, c = sx_c, discordant = sx_b + sx_c, statistic = sx_b, df = NA_real_,",
            "    p = sx_bt$p.value, log10_p = sx_l10p(sx_bt$p.value), method = \"exact binomial on discordant pairs (b of b + c, p = 0.5)\",",
            "    status = \"ok\", stringsAsFactors = FALSE)",
        ]
    else:
        L += [
            f"  sx_stat <- (abs(sx_b - sx_c) - {'1' if corr else '0'} * (sx_b != sx_c))^2 / (sx_b + sx_c)",
            "  sx_lp <- stats::pchisq(sx_stat, 1, lower.tail = FALSE, log.p = TRUE)",
            "  sx_test <- data.frame(b = sx_b, c = sx_c, discordant = sx_b + sx_c, statistic = sx_stat, df = 1, p = exp(sx_lp),",
            f"    log10_p = sx_l10(sx_lp), method = {r_str('asymptotic chi-square with continuity correction (user-selected)' if corr else 'asymptotic chi-square, no continuity correction')},",
            "    status = \"ok\", stringsAsFactors = FALSE)",
            "  if (sx_b + sx_c < 10) sx_checks <- c(sx_checks, paste0(\"Only \", sx_b + sx_c, \" discordant pairs: the chi-square \",",
            "    \"approximation may be poor; the exact test is the default.\"))",
        ]
    L += [
        "}",
        "sx_eff <- data.frame(measure = c(\"Paired risk difference\", \"Matched odds ratio\"),",
        "  estimate = c((sx_b - sx_c) / sx_n, if (sx_c > 0 && sx_b > 0) sx_b / sx_c else NA_real_),",
        "  definition = c(\"(b - c) / n = P(event, first) - P(event, second)\", \"b / c (conditional, discordant pairs)\"),",
        "  # AUD13-04 / AUD15-04: b = 0 puts the matched OR on its boundary 0 (log -infinite): not estimable, as c = 0",
        "  status = c(\"ok\", if (sx_c > 0 && sx_b > 0) \"ok\" else if (sx_b > 0) \"unavailable: c = 0 (infinite)\" else if (sx_c > 0)",
        "    \"unavailable: b = 0 (the matched odds ratio is 0, on its boundary)\" else \"unavailable: no discordant pairs\"),",
        "  ci = \"unavailable: no verified interval method for paired effects in this release\", stringsAsFactors = FALSE)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Paired 2 x 2 table\", sx_tab2, row_names = c(\"first: event\", \"first: non-event\"),",
        f"    notes = paste0(\"Complete pairs: \", sx_n, \". Event = \", sx_ev, \"; first = \", sx_names[[\"{a}\"]], \", second = \",",
        f"    sx_names[[\"{b}\"]], \". b = event in first only, c = event in second only.\")),",
        "  sx_table(\"McNemar test\", sx_test),",
        "  sx_table(\"Paired effect measures\", sx_eff)),",
        f"  checks = sx_checks, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _cochran(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    adjust = ctx.opts["adjust"]
    L = _sample(ctx, "conditions") + [INFERENCE_R, *_binary_matrix(ctx, "conditions")] + [
        "sx_k <- ncol(sx_Y); sx_nb <- nrow(sx_Y); sx_C <- colSums(sx_Y); sx_R <- rowSums(sx_Y); sx_N <- sum(sx_Y)",
        "sx_den <- sx_k * sum(sx_R) - sum(sx_R^2)",
        "sx_prop <- data.frame(condition = unname(sx_names[sx_vs]), events = sx_C, proportion = sx_C / sx_nb,",
        "  stringsAsFactors = FALSE)",
        "sx_checks <- character()",
        "if (sx_den == 0) {",
        "  sx_test <- data.frame(Q = NA_real_, df = sx_k - 1, p = NA_real_, log10_p = NA_real_, blocks = sx_nb,",
        "    informative_blocks = 0, status = \"no_informative_blocks\", stringsAsFactors = FALSE)",
        "  sx_checks <- paste0(\"No block varies across conditions (no_informative_blocks): Q is undefined; the proportions \",",
        "    \"are descriptive only and are not evidence that the conditions are equivalent.\")",
        "} else {",
        "  sx_Q <- (sx_k - 1) * (sx_k * sum(sx_C^2) - sx_N^2) / sx_den",
        "  sx_lp <- stats::pchisq(sx_Q, sx_k - 1, lower.tail = FALSE, log.p = TRUE)",
        "  sx_test <- data.frame(Q = sx_Q, df = sx_k - 1, p = exp(sx_lp), log10_p = sx_l10(sx_lp), blocks = sx_nb,",
        "    informative_blocks = sum(sx_R > 0 & sx_R < sx_k), status = \"ok\", stringsAsFactors = FALSE)",
        "}",
        "sx_tabs <- list(",
        "  sx_table(\"Condition proportions\", sx_prop, notes = paste0(\"Event = \", sx_ev, \". Complete blocks only: \", sx_nb,",
        "    \" rows; \", nrow(dat) - sx_nb, \" rows missing any condition excluded.\")),",
        "  sx_table(\"Cochran's Q test\", sx_test, notes = paste0(\"Q = (k - 1)(k sum C_j^2 - N^2) / (k sum R_i - sum R_i^2), \",",
        "    \"chi-square with k - 1 df (asymptotic). Blocks with all or no events add nothing to Q.\")))",
    ]
    if ctx.opts["pairwise"] == "mcnemar_exact":
        L += [
            "sx_pairs <- utils::combn(sx_k, 2)",
            "sx_pw <- do.call(rbind, lapply(seq_len(ncol(sx_pairs)), function(j) { i1 <- sx_pairs[1, j]; i2 <- sx_pairs[2, j]",
            "  b <- sum(sx_Y[, i1] == 1 & sx_Y[, i2] == 0); c <- sum(sx_Y[, i1] == 0 & sx_Y[, i2] == 1)",
            "  p <- if (b + c > 0) stats::binom.test(b, b + c, 0.5)$p.value else NA_real_",
            "  data.frame(first = unname(sx_names[sx_vs[i1]]), second = unname(sx_names[sx_vs[i2]]), b = b, c = c,",
            "    difference = (b - c) / sx_nb, p = p, log10_p = sx_l10p(p),",
            "    status = if (b + c > 0) \"tested\" else \"untested: no discordant pairs (not in the family)\",",
            "    stringsAsFactors = FALSE) }))",
            f"sx_la <- sx_ladj(log(sx_pw$p), {r_str(adjust)})",
            "sx_pw$p_adjusted <- exp(sx_la); sx_pw$log10_p_adjusted <- sx_la / log(10)",
            "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Pairwise McNemar tests (exact)\", sx_pw, notes = paste0(",
            "  \"Exact binomial McNemar test per pair of conditions on the same complete blocks; difference = P(first) - \",",
            f"  \"P(second). Adjustment: {ADJUST_LABEL[adjust]} over the \", sum(!is.na(sx_pw$p)), \" tested pairs.\"))",
        ]
    L += [f"sx_result <- list(tables = sx_tabs, checks = sx_checks, {COMMON_TAIL})"]
    return "\n".join(L) + "\n"


def specs() -> list[AnalysisSpec]:
    fam = "Categorical and proportions"
    row_level = "Complete cases (row-level data: one row per case; frequency tables must be expanded)."
    ev = Option("event", "Event category", "level", None, slot="outcome")
    return [
        AnalysisSpec("prop_one", fam, "One-proportion test (score)",
                     "Test a proportion against p0 with the score (prop.test) test and a Wilson interval.",
                     [Slot("outcome", "Outcome (categorical)", "categorical")], [ev, P0, ALTERNATIVE, CONF, CORRECT],
                     ["stats"], lambda c: _one_prop(c, exact=False), missing_data=row_level, constant_ok=("outcome",)),
        AnalysisSpec("binom_exact", fam, "Exact binomial test",
                     "Exact test of a proportion against p0 with a Clopper-Pearson interval.",
                     [Slot("outcome", "Outcome (categorical)", "categorical")], [ev, P0, ALTERNATIVE, CONF],
                     ["stats"], lambda c: _one_prop(c, exact=True), missing_data=row_level, constant_ok=("outcome",)),
        AnalysisSpec("prop_two", fam, "Two independent proportions",
                     "Pooled score test of two proportions; risk difference (Wald and Newcombe), risk and odds ratios.",
                     [Slot("outcome", "Outcome (categorical)", "categorical"),
                      Slot("group", "Group (two categories compared)", "categorical")],
                     [ev, Option("group1", "First group", "level", None, slot="group", required=False),
                      Option("group2", "Second group", "level", None, slot="group", required=False),
                      ALTERNATIVE, CONF, CORRECT],
                     ["stats"], _two_prop, check=_check_groups, missing_data=row_level, constant_ok=("outcome",)),
        AnalysisSpec("gof_chisq", fam, "Chi-square goodness of fit",
                     "Compare category counts with prespecified probabilities (Pearson chi-square, Cohen's w).",
                     [Slot("variable", "Categorical variable", "categorical")],
                     [Option("probs", "Expected probabilities (category order; empty = equal)", "text", "",
                             help="One value per category, e.g. 0.25, 0.5, 0.25 or 1/3, 1/3, 1/3; must sum to 1.")],
                     ["stats"], _gof, check=_check_gof, missing_data=row_level, constant_ok=("variable",)),
        AnalysisSpec("mcnemar", fam, "McNemar test (paired binary)",
                     "Two binary measurements on the same cases: exact (default) or asymptotic McNemar test.",
                     [Slot("first", "First measurement (binary)", "categorical"),
                      Slot("second", "Second measurement (same categories)", "categorical")],
                     [Option("event", "Event category", "level", None, slot="first", extra_slots=("second",)),
                      Option("method", "Test", "choice", "exact", [("exact", "Exact binomial on discordant pairs"),
                                                                   ("asymptotic", "Asymptotic chi-square")]),
                      CORRECT],
                     ["stats"], _mcnemar, check=_check_mcnemar, missing_data="Complete pairs.",
                     constant_ok=("first", "second")),
        AnalysisSpec("cochran_q", fam, "Cochran's Q (3+ matched binary conditions)",
                     "Matched binary outcomes in wide format (one column per condition), complete blocks.",
                     [Slot("conditions", "Conditions (binary, same categories)", "categorical", 3, 10)],
                     [Option("event", "Event category", "level", None, slot="conditions", extra_slots=("conditions",)),
                      Option("pairwise", "Pairwise comparisons", "choice", "none",
                             [("none", "None"), ("mcnemar_exact", "Exact McNemar for every pair")]), ADJUST_HOLM],
                     ["stats"], _cochran, missing_data="Complete blocks (rows observed on every condition).",
                     constant_ok=("conditions",)),
    ]
