"""Equivalence (TOST, C38) and noninferiority (C39) tests on raw-unit margins (Milestone A section 4.2, owner decision
A-02). One production key per capability; the design is an explicit option:

  - one_sample: d = mean(Y) - reference value, SE = sd / sqrt(n), df = n - 1;
  - paired:     d = mean(first - second) over complete pairs, SE = sd(diff) / sqrt(n), df = n - 1;
  - welch:      d = mean(first group) - mean(second group), SE = sqrt(v1 / n1 + v2 / n2), Welch-Satterthwaite df.

TOST (lower margin L < upper margin U, asymmetric allowed): H0 d <= L or d >= U.
  p_lower = P(T_df >= (d - L) / SE), p_upper = P(T_df <= (d - U) / SE); equivalence iff BOTH < alpha; the reported TOST
  p is max(p_lower, p_upper); the (1 - 2 alpha) CI d +- qt(1 - alpha, df) SE lies strictly inside (L, U) exactly then.
Noninferiority (single margin M, direction stated by the user):
  higher_better: H0 d <= M, p = P(T >= (d - M) / SE), one-sided lower (1 - alpha) bound d - qt(1 - alpha) SE > M;
  lower_better:  H0 d >= M, p = P(T <= (d - M) / SE), one-sided upper (1 - alpha) bound d + qt(1 - alpha) SE < M.
Decisions are strict (p < alpha) and precision-aware: a p within a relative 1e-9 of alpha is reported as "at the
decision boundary" and is NOT a rejection (strict boundary is not equivalence / noninferiority). Component tails are
direct log tails; every p is cross-checked in R against the shifted native stats::t.test. Statuses (PF005 policy):
invalid_margin (L >= U, refused before R), insufficient_n (n < 2 in the sample or a group), zero_se (SE = 0). A
conventional test of d = 0 is shown for context only: nonsignificance is never evidence of equivalence.
"""
from __future__ import annotations

from typing import Any

from ..rbridge.codegen import factor_label, r_num, r_str, r_vec
from .framework import AnalysisInputError, AnalysisSpec, Ctx, Option, Slot

DESIGNS = [("one_sample", "One sample: mean vs reference value"), ("paired", "Paired: first minus second"),
           ("welch", "Two independent groups (Welch): first group minus second group")]
SLOTS = [Slot("dependent", "Outcome (one-sample and Welch designs)", "continuous", 0, 1),
         Slot("group", "Grouping variable (Welch design)", "categorical", 0, 1),
         Slot("first", "First measurement (paired design)", "continuous", 0, 1),
         Slot("second", "Second measurement (paired design)", "continuous", 0, 1)]
NEEDS = {"one_sample": ("dependent",), "paired": ("first", "second"), "welch": ("dependent", "group")}
DESIGN = Option("design", "Design", "choice", "one_sample", DESIGNS)
MU = Option("mu", "Reference value (one-sample design)", "float", 0.0, decimals=10)
G1 = Option("first_group", "First group (Welch: difference = first minus second)", "level", None, slot="group",
            required=False, help="Leave unset only when the grouping variable has exactly two categories (category order).")
G2 = Option("second_group", "Second group (Welch)", "level", None, slot="group", required=False)
ALPHA = Option("alpha", "Alpha (one-sided level of each test)", "float", 0.05, min=0.001, max=0.25,
               help="Each one-sided test at alpha; the matching two-sided interval is 1 - 2 alpha (90% for 0.05).")
RATIONALE = Option("rationale", "Margin rationale (recorded with the result)", "text", "",
                   help="Why these margins: the clinical / educational justification. The software does not verify it.")
REL_TOL = 1e-9          # precision-aware decision boundary (relative to alpha)


def _check(ni: bool):
    def check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
        design = opts["design"]
        need = NEEDS[design]
        for s in need:
            if not vars_.get(s):
                raise AnalysisInputError(f"The {design.replace('_', '-')} design needs the slot '{s}'.")
        for s in ("dependent", "group", "first", "second"):
            if s not in need and vars_.get(s):
                raise AnalysisInputError(f"The slot '{s}' is not used by the {design.replace('_', '-')} design; "
                                         "clear it (the design is never inferred from the variables).")
        if design == "welch":
            g = vars_["group"][0]
            g1, g2 = opts.get("first_group"), opts.get("second_group")
            if (g1 is None) != (g2 is None):
                raise AnalysisInputError("Choose both the first and the second group, or neither.")
            if g1 is not None and g1 == g2:
                raise AnalysisInputError("The first and second groups must differ.")
            if g1 is None and len(ds.levels(g)) != 2:
                raise AnalysisInputError(f"{ds.var(g).display_name} has {len(ds.levels(g))} categories: choose the "
                                         "first and second groups explicitly.")
        if ni:
            if opts.get("direction") == "unstated":
                raise AnalysisInputError("State which direction is better before running a noninferiority test "
                                         "(it is part of the prespecified hypothesis; there is no default).")
            if opts["margin"] == 0:
                raise AnalysisInputError("Invalid margin (invalid_margin): a noninferiority margin of 0 is a one-sided "
                                         "superiority test against 0. Enter the prespecified margin in outcome units.")
        elif not opts["lower"] < opts["upper"]:
            raise AnalysisInputError(f"Invalid margin (invalid_margin): the lower margin ({opts['lower']:g}) must be "
                                     f"below the upper margin ({opts['upper']:g}); equivalence bounds are never "
                                     "reordered or mirrored automatically.")
    return check


def _estimate(ctx: Ctx) -> list[str]:
    """Sets sx_d, sx_est, sx_se, sx_df, sx_desc, sx_orient and the native shifted t.test closure sx_native(mu, alt)."""
    design = ctx.opts["design"]
    used = ctx.used(*NEEDS[design])
    L = [f"sx_used <- {r_vec(used)}", "sx_d <- sx_complete(dat, sx_used)"]
    if design in ("one_sample", "paired"):
        if design == "one_sample":
            y = ctx.one("dependent")
            mu = r_num(ctx.opts["mu"])
            L += [f"sx_x <- sx_d${y}; sx_ref <- {mu}",
                  f"sx_orient <- paste0(\"mean of \", sx_names[[\"{y}\"]], \" minus the reference value \", "
                  f"format(sx_ref, digits = 15))"]
        else:
            a, b = ctx.one("first"), ctx.one("second")
            L += [f"sx_x <- sx_d${a} - sx_d${b}; sx_ref <- 0",
                  f"sx_orient <- paste0(\"mean of \", sx_names[[\"{a}\"]], \" minus \", sx_names[[\"{b}\"]], "
                  "\" (complete pairs)\")"]
        L += [
            "sx_n <- length(sx_x)",
            "if (sx_n < 2) stop(\"Not estimable (insufficient_n): \", sx_n, \" complete \", "
            + r_str("pair" if design == "paired" else "observation") + ", \"(s); at least 2 are needed for a standard error.\")",
            "sx_est <- mean(sx_x) - sx_ref; sx_se <- stats::sd(sx_x) / sqrt(sx_n); sx_df <- sx_n - 1",
            "sx_desc <- data.frame(n = sx_n, mean = mean(sx_x), sd = stats::sd(sx_x))",
            "sx_native <- function(mu, alt) stats::t.test(sx_x, mu = sx_ref + mu, alternative = alt)$p.value",
        ]
    else:
        y, g = ctx.one("dependent"), ctx.one("group")
        gname = ctx.vars["group"][0]
        g1, g2 = ctx.opts.get("first_group"), ctx.opts.get("second_group")
        if g1 is None:
            g1, g2 = ctx.ds.levels(gname)
        l1, l2 = factor_label(ctx.ds, gname, g1), factor_label(ctx.ds, gname, g2)
        L += [
            f"sx_l1 <- {r_str(l1)}; sx_l2 <- {r_str(l2)}",
            f"sx_gv <- as.character(sx_d${g})",
            f"sx_x <- sx_d${y}[sx_gv == sx_l1]; sx_z <- sx_d${y}[sx_gv == sx_l2]",
            "sx_other <- sum(!(sx_gv %in% c(sx_l1, sx_l2)))",
            "sx_d <- sx_d[sx_gv %in% c(sx_l1, sx_l2), , drop = FALSE]",
            "sx_n1 <- length(sx_x); sx_n2 <- length(sx_z)",
            "if (sx_n1 < 2 || sx_n2 < 2) stop(\"Not estimable (insufficient_n): the groups have \", sx_n1, \" and \", sx_n2,",
            "  \" complete observations; each needs at least 2 for a Welch standard error.\")",
            "sx_v1 <- stats::var(sx_x); sx_v2 <- stats::var(sx_z)",
            "sx_est <- mean(sx_x) - mean(sx_z); sx_se <- sqrt(sx_v1 / sx_n1 + sx_v2 / sx_n2)",
            "sx_df <- sx_se^4 / ((sx_v1 / sx_n1)^2 / (sx_n1 - 1) + (sx_v2 / sx_n2)^2 / (sx_n2 - 1))",
            "sx_desc <- data.frame(group = c(sx_l1, sx_l2), n = c(sx_n1, sx_n2), mean = c(mean(sx_x), mean(sx_z)),",
            "  sd = c(sqrt(sx_v1), sqrt(sx_v2)))",
            "sx_orient <- paste0(\"mean of \", sx_names[[\"" + y + "\"]], \" in \", sx_l1, \" minus in \", sx_l2,"
            " \" (Welch, unequal variances)\", if (sx_other > 0) paste0(\"; \", sx_other, \" rows in other groups excluded\") else \"\")",
            "sx_native <- function(mu, alt) stats::t.test(sx_x, sx_z, mu = mu, alternative = alt, var.equal = FALSE)$p.value",
        ]
    L += [
        "if (!is.finite(sx_se) || sx_se == 0) stop(\"Not estimable (zero_se): the standard error of the difference is 0 \",",
        "  \"(no variation), so the margin tests are undefined. Nothing is concluded about equivalence.\")",
    ]
    return L


def _context_lines() -> list[str]:
    return [
        "sx_t0 <- sx_est / sx_se; sx_lp0 <- log(2) + stats::pt(-abs(sx_t0), sx_df, log.p = TRUE)",
        "sx_ctx <- data.frame(estimate = sx_est, t = sx_t0, df = sx_df, p = exp(sx_lp0), log10_p = sx_lp0 / log(10))",
    ]


def _decide(var: str) -> str:
    """R expression: 'reject' / 'boundary' / 'not_rejected' for log p `var` against log(alpha)."""
    return (f"(if (abs(exp({var}) - sx_alpha) <= {REL_TOL!r} * sx_alpha) \"boundary\" else if (exp({var}) < sx_alpha) "
            "\"reject\" else \"not_rejected\")")


def _crosscheck(pairs: list[tuple[str, str, str]]) -> list[str]:
    out = ["sx_checks <- character()"]
    for lp, mu, alt in pairs:
        out += [f"sx_nat <- sx_native({mu}, {r_str(alt)})",
                f"if (abs(sx_nat - exp({lp})) > 1e-8 * max(sx_nat, 1e-300)) sx_checks <- c(sx_checks, paste0(",
                f"  \"Internal cross-check: the formula p (\", signif(exp({lp}), 10), \") differs from the shifted native \",",
                f"  \"t.test p (\", signif(sx_nat, 10), \").\"))"]
    return out


def _tost(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    lo, hi, alpha = r_num(ctx.opts["lower"]), r_num(ctx.opts["upper"]), r_num(ctx.opts["alpha"])
    L = _estimate(ctx) + [
        f"sx_L <- {lo}; sx_U <- {hi}; sx_alpha <- {alpha}",
        "sx_tl <- (sx_est - sx_L) / sx_se; sx_tu <- (sx_est - sx_U) / sx_se",
        "sx_lpl <- stats::pt(sx_tl, sx_df, lower.tail = FALSE, log.p = TRUE)",
        "sx_lpu <- stats::pt(sx_tu, sx_df, log.p = TRUE)",
        "sx_lpt <- max(sx_lpl, sx_lpu)",
        "sx_crit <- stats::qt(1 - sx_alpha, sx_df)",
        "sx_ci <- sx_est + c(-1, 1) * sx_crit * sx_se",
        f"sx_dl <- {_decide('sx_lpl')}; sx_du <- {_decide('sx_lpu')}",
        "sx_eq <- sx_dl == \"reject\" && sx_du == \"reject\"",
        "sx_decision <- if (sx_eq) \"equivalence demonstrated (both one-sided tests reject)\" else if (\"boundary\" %in% "
        "c(sx_dl, sx_du)) paste0(\"equivalence not demonstrated: a component p equals alpha to numerical precision \",",
        "  \"(a strict boundary is not equivalence)\") else \"equivalence not demonstrated\"",
        *_context_lines(),
        *_crosscheck([("sx_lpl", "sx_L", "greater"), ("sx_lpu", "sx_U", "less")]),
        "sx_tab <- data.frame(estimate = sx_est, se = sx_se, df = sx_df, lower_margin = sx_L, upper_margin = sx_U,",
        "  t_lower = sx_tl, t_upper = sx_tu, p_lower = exp(sx_lpl), p_upper = exp(sx_lpu), log10_p_lower = sx_lpl / log(10),",
        "  log10_p_upper = sx_lpu / log(10), p_tost = exp(sx_lpt), log10_p_tost = sx_lpt / log(10), alpha = sx_alpha,",
        "  ci_level = 1 - 2 * sx_alpha, ci_low = sx_ci[1], ci_high = sx_ci[2],",
        "  ci_inside_margins = sx_ci[1] > sx_L && sx_ci[2] < sx_U, lower_test = sx_dl, upper_test = sx_du,",
        "  equivalent = sx_eq, decision = sx_decision, stringsAsFactors = FALSE)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Equivalence test (TOST, raw-unit margins)\", sx_tab, notes = paste0(\"Difference = \", sx_orient,",
        "    \". H0: difference <= \", format(sx_L, digits = 15), \" or >= \", format(sx_U, digits = 15), \" (outcome units). \",",
        "    \"p_lower = P(T >= (d - L) / SE), p_upper = P(T <= (d - U) / SE) on \", signif(sx_df, 6), \" df; equivalence \",",
        "    \"requires both p < alpha (strict; a p within 1e-9 relative of alpha is not a rejection); p_tost = max. The \",",
        "    format(100 * (1 - 2 * sx_alpha)), \"% CI is the matching two-sided interval (each limit = a one-sided \",",
        "    format(100 * (1 - sx_alpha)), \"% bound).\"" + _rationale(ctx) + ")),",
        "  sx_table(\"Descriptives\", sx_desc),",
        "  sx_table(\"Conventional test of no difference (context only)\", sx_ctx, notes = paste0(\"Two-sided t test of d = 0. \",",
        "    \"Not an equivalence test: a nonsignificant difference is never evidence of equivalence.\"))),",
        f"  checks = sx_checks, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _rationale(ctx: Ctx) -> str:
    text = str(ctx.opts.get("rationale") or "").strip()
    return (", \" Margin rationale (user): \", " + r_str(text) + ", \" (not verified by the software).\"") if text else \
        ", \" No margin rationale was recorded.\""


def _noninf(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL

    m, alpha = r_num(ctx.opts["margin"]), r_num(ctx.opts["alpha"])
    higher = ctx.opts["direction"] == "higher_better"
    alt = "greater" if higher else "less"
    L = _estimate(ctx) + [
        f"sx_M <- {m}; sx_alpha <- {alpha}",
        "sx_t <- (sx_est - sx_M) / sx_se",
        f"sx_lp <- stats::pt(sx_t, sx_df, lower.tail = {'FALSE' if higher else 'TRUE'}, log.p = TRUE)",
        "sx_crit <- stats::qt(1 - sx_alpha, sx_df)",
        f"sx_bound <- sx_est {'-' if higher else '+'} sx_crit * sx_se",
        "sx_ci <- sx_est + c(-1, 1) * sx_crit * sx_se",
        f"sx_dec <- {_decide('sx_lp')}",
        "sx_decision <- switch(sx_dec, reject = \"noninferiority demonstrated\", boundary = paste0(\"noninferiority not \",",
        "  \"demonstrated: p equals alpha to numerical precision (a strict boundary is not noninferiority)\"),",
        "  not_rejected = \"noninferiority not demonstrated (this is not evidence of inferiority)\")",
        *_context_lines(),
        *_crosscheck([("sx_lp", "sx_M", alt)]),
        "sx_tab <- data.frame(estimate = sx_est, se = sx_se, df = sx_df, margin = sx_M,",
        f"  null_hypothesis = {r_str('difference <= margin (higher is better)' if higher else 'difference >= margin (lower is better)')},",
        "  t = sx_t, p = exp(sx_lp), log10_p = sx_lp / log(10), alpha = sx_alpha,",
        f"  bound_side = {r_str('lower' if higher else 'upper')}, bound_level = 1 - sx_alpha, decision_bound = sx_bound,",
        f"  bound_beyond_margin = {'sx_bound > sx_M' if higher else 'sx_bound < sx_M'},",
        "  ci_level = 1 - 2 * sx_alpha, ci_low = sx_ci[1], ci_high = sx_ci[2], test = sx_dec,",
        "  noninferior = sx_dec == \"reject\", decision = sx_decision, stringsAsFactors = FALSE)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Noninferiority test (raw-unit margin)\", sx_tab, notes = paste0(\"Difference = \", sx_orient, \". \",",
        f"    {r_str(('H0: d <= margin; p = P(T >= (d - margin) / SE); noninferior iff the one-sided lower ' if higher else 'H0: d >= margin; p = P(T <= (d - margin) / SE); noninferior iff the one-sided upper '))}, "
        "format(100 * (1 - sx_alpha)), \"% bound lies beyond the margin (strict; p within 1e-9 relative of alpha is not \",",
        "    \"a rejection). The two-sided \", format(100 * (1 - 2 * sx_alpha)), \"% CI is descriptive only. Failing to \",",
        "    \"demonstrate noninferiority is not evidence of inferiority.\"" + _rationale(ctx) + ")),",
        "  sx_table(\"Descriptives\", sx_desc),",
        "  sx_table(\"Conventional test of no difference (context only)\", sx_ctx, notes = paste0(\"Two-sided t test of d = 0. \",",
        "    \"Noninferiority is never inferred from a nonsignificant superiority test.\"))),",
        f"  checks = sx_checks, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def specs() -> list[AnalysisSpec]:
    common = dict(packages=[], constant_ok=("dependent", "first", "second"),
                  missing_data="Complete cases of the design's variables (complete pairs for the paired design; "
                               "available outcomes per group for Welch). Rows in other groups are excluded (reported).")
    return [
        AnalysisSpec(
            "equivalence_tost", "Equivalence / noninferiority", "Equivalence test (TOST, raw-unit margins)",
            "Two one-sided t tests against a lower and an upper margin in outcome units (one-sample, paired or Welch "
            "design). Equivalence requires both tests to reject; nonsignificance is never equivalence.",
            SLOTS, [DESIGN, MU, G1, G2,
                    Option("lower", "Lower equivalence margin L (outcome units)", "float", 0.0, decimals=10),
                    Option("upper", "Upper equivalence margin U (outcome units)", "float", 0.0, decimals=10), ALPHA, RATIONALE],
            build=_tost, check=_check(False), **common),
        AnalysisSpec(
            "noninferiority", "Equivalence / noninferiority", "Noninferiority test (raw-unit margin)",
            "One one-sided t test of the difference against a prespecified margin, in the direction you state "
            "(one-sample, paired or Welch design).",
            SLOTS, [DESIGN, MU, G1, G2,
                    Option("margin", "Noninferiority margin M (outcome units, on the difference scale)", "float", 0.0,
                           decimals=10),
                    # AUD3-06: no default -- the user states the direction before running (spec section 4.2)
                    Option("direction", "Which direction is better", "choice", "unstated",
                           [("unstated", "— state the direction —"),
                            ("higher_better", "Higher difference is better: H0 d <= M"),
                            ("lower_better", "Lower difference is better: H0 d >= M")]), ALPHA, RATIONALE],
            build=_noninf, check=_check(True), **common),
    ]
