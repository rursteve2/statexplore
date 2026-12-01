"""W1.04 robust and bootstrap inference (Milestone A section 5, owner decisions A-03 / A-04).

C13 `lm_robust` -- ordinary least squares with heteroskedasticity-consistent (HC) covariance. The OLS fit, coefficients,
residuals and sample are exactly those of stats::lm; only the covariance and the inference built on it differ, so the
result has its own inference identity (production key) while the inherited `lm` analysis is unchanged.
  V_HC = (X'X)^-1 X' diag(w) X (X'X)^-1 with, for residual e, leverage h and r = n h / rank:
  HC0 e^2; HC1 e^2 n / (n - rank); HC2 e^2 / (1 - h); HC3 e^2 / (1 - h)^2 (recommended, the default);
  HC4 e^2 / (1 - h)^min(4, r); HC4m e^2 / (1 - h)^(min(1, r) + min(1.5, r));
  HC5 e^2 / (1 - h)^(min(r, max(4, 0.7 max r)) / 2)
  (sandwich::vcovHC conventions, written out in base R: sandwich is not in the bundled library; reference PF010).
  Coefficient and contrast inference: t on the residual df n - rank (a finite-sample approximation, labelled); Wald CI
  est +- qt * SE; contrast a'b with SE sqrt(a'Va). Refused: aliased (rank-deficient) design; HC2-HC5 when any
  leverage is 1 (undefined). No robust F / joint test is reported (not verified), and the classical ANOVA F is never
  relabelled as robust. Classical SEs are shown alongside for comparison.

C14 bootstrap confidence intervals (`boot_mean`, `boot_paired`, `boot_two_group`) -- an inference option for three
estimands only: one-sample mean, paired mean difference (participants resampled with both measurements), difference of
two independent group means (resampling within each group, group sizes preserved). B = 5000 requested draws and seed 1
by default; R RNGkind Mersenne-Twister / Inversion / Rejection, draws by sample.int; percentile and basic intervals
with type-7 quantiles; BCa only for the one-sample and paired means (bias z0 = qnorm(mean(theta* < theta)), strict
less-than; acceleration from the leave-one-unit-out jackknife); BCa refused when z0 or the acceleration is undefined.
A mean cannot fail on a draw of finite values, so every requested draw is used (attempted = successful, recorded).
Constant data (no sampling variation) are refused, never reported as a zero-width interval.
"""
from __future__ import annotations

from typing import Any

from ..rbridge.codegen import r_str, r_vec
from .framework import CONF, INTERACTIONS, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot

HC_TYPES = ("HC3", "HC0", "HC1", "HC2", "HC4", "HC4m", "HC5")
HC_WEIGHTS = {
    "HC0": "sx_e^2",
    "HC1": "sx_e^2 * sx_n / sx_dfr",
    "HC2": "sx_e^2 / (1 - sx_h)",
    "HC3": "sx_e^2 / (1 - sx_h)^2",
    "HC4": "sx_e^2 / (1 - sx_h)^pmin(4, sx_r)",
    "HC4m": "sx_e^2 / (1 - sx_h)^(pmin(1, sx_r) + pmin(1.5, sx_r))",
    "HC5": "sx_e^2 / (1 - sx_h)^(pmin(sx_r, max(4, 0.7 * max(sx_r))) / 2)",
}


def _lm_robust(ctx: Ctx) -> str:
    from .builders import COMMON_TAIL, _prologue, _rhs

    y = ctx.one("dependent")
    rhs = _rhs(ctx)
    conf = ctx.num("conf")
    hc = ctx.opts.get("hc_type", "HC3")
    if hc not in HC_WEIGHTS:
        raise AnalysisInputError(f"Unknown robust covariance type {hc!r}.")
    L = _prologue(ctx, "dependent", "predictors") + [
        f"sx_fit <- stats::lm({y} ~ {rhs}, data = sx_d)",
        "if (any(is.na(stats::coef(sx_fit)))) stop(\"Robust covariance refused: the design is rank-deficient (aliased \",",
        "  \"coefficients: \", paste(names(stats::coef(sx_fit))[is.na(stats::coef(sx_fit))], collapse = \", \"), \").\")",
        "sx_X <- stats::model.matrix(sx_fit); sx_e <- unname(stats::residuals(sx_fit)); sx_h <- unname(stats::hatvalues(sx_fit))",
        "sx_n <- nrow(sx_X); sx_k <- sx_fit$rank; sx_dfr <- stats::df.residual(sx_fit); sx_r <- sx_n * sx_h / sx_k",
    ]
    if hc not in ("HC0", "HC1"):
        L += [
            "if (any(sx_h > 1 - 1e-8)) stop(\"Robust covariance refused: \", sum(sx_h > 1 - 1e-8), \" observation(s) have \",",
            f"  \"leverage 1, where {hc} is undefined (division by 1 - h = 0). HC0 / HC1 remain defined.\")",
        ]
    L += [
        "sx_B <- summary(sx_fit)$cov.unscaled                       # (X'X)^-1 from the QR decomposition",
        f"sx_w <- {HC_WEIGHTS[hc]}",
        "sx_V <- sx_B %*% crossprod(sx_X, sx_w * sx_X) %*% sx_B",
        "dimnames(sx_V) <- list(colnames(sx_X), colnames(sx_X))",
        "sx_b <- stats::coef(sx_fit); sx_se <- sqrt(diag(sx_V)); sx_t <- sx_b / sx_se",
        f"sx_crit <- stats::qt(1 - (1 - {conf}) / 2, sx_dfr)",
        "sx_lp <- log(2) + stats::pt(abs(sx_t), sx_dfr, lower.tail = FALSE, log.p = TRUE)",
        "sx_tabs <- list(sx_table(" + r_str(f"Coefficients ({hc} robust)") + ", data.frame(term = names(sx_b), estimate = unname(sx_b),",
        "  robust_se = unname(sx_se), t = unname(sx_t), df = sx_dfr, p = exp(unname(sx_lp)), log10_p = unname(sx_lp) / log(10),",
        "  ci_low = unname(sx_b - sx_crit * sx_se), ci_high = unname(sx_b + sx_crit * sx_se),",
        "  classical_se = unname(sqrt(diag(stats::vcov(sx_fit))))),",
        f"  notes = paste0(\"OLS coefficients (identical to ordinary linear regression) with {hc} heteroskedasticity-consistent \",",
        "  \"standard errors; t tests and Wald CIs on the residual df (finite-sample approximation). classical_se: the usual \",",
        "  \"OLS standard error, for comparison. Treatment (dummy) coding.\")))",
        "sx_cov <- expand.grid(row = names(sx_b), col = names(sx_b), stringsAsFactors = FALSE)",
        "sx_cov$covariance <- as.vector(sx_V)",
        "sx_tabs[[2]] <- sx_table(" + r_str(f"Robust covariance ({hc})") + ", sx_cov, notes = \"(X'X)^-1 X' diag(w) X (X'X)^-1, "
        + HC_WEIGHTS[hc].replace("sx_", "").replace('"', "'") + ".\")",
        "sx_s <- summary(sx_fit)",
        "sx_tabs[[3]] <- sx_table(\"Model fit\", data.frame(n = sx_n, rank = sx_k, df_residual = sx_dfr, R2 = sx_s$r.squared,",
        "  adj_R2 = sx_s$adj.r.squared, sigma = sx_s$sigma, rss = sum(sx_e^2), max_leverage = max(sx_h),",
        f"  covariance = {r_str(hc)}),",
        "  notes = \"No robust overall F test is reported (not verified); the classical F of ordinary regression is not robust.\")",
        f"sx_ident <- sx_identity(sx_d, {y} ~ {rhs}, \"{y}\")",
        f"sx_result <- list(tables = sx_tabs, identity = sx_ident, {COMMON_TAIL})",
    ]
    if ctx.opts.get("interactions", "none") == "none" and not ctx.opts.get("rhs"):   # level contrasts: main effects only
        L[-2:-2] = _CONTRASTS
    else:   # AUD2-11: stated, never silently dropped
        L[-1] = L[-1].replace("sx_result <- list(", "sx_result <- list(notes = \"Robust pairwise level contrasts are not "
                              "reported for models with interactions (a level difference then depends on the other "
                              "predictors).\", ", 1)
    return "\n".join(L) + "\n"


_CONTRASTS = [
    "# pairwise contrasts between the levels of each factor, a'b with SE sqrt(a'Va) (unadjusted)",
    "sx_ct <- list()",
    "for (sx_f in names(sx_d)[vapply(sx_d, is.factor, logical(1))]) {",
    "  if (sx_f == sx_used[1]) next",
    "  sx_lv <- levels(sx_d[[sx_f]]); if (length(sx_lv) < 3) next",
    "  sx_col <- c(NA, paste0(sx_f, sx_lv[-1]))",
    "  if (!all(sx_col[-1] %in% names(sx_b))) next",
    "  for (i in seq_along(sx_lv)[-length(sx_lv)]) for (j in (i + 1):length(sx_lv)) {",
    "    a <- setNames(numeric(length(sx_b)), names(sx_b))",
    "    if (!is.na(sx_col[j])) a[sx_col[j]] <- 1",
    "    if (!is.na(sx_col[i])) a[sx_col[i]] <- a[sx_col[i]] - 1",
    "    est <- sum(a * sx_b); se <- sqrt(drop(t(a) %*% sx_V %*% a)); tt <- est / se",
    "    lp <- log(2) + stats::pt(abs(tt), sx_dfr, lower.tail = FALSE, log.p = TRUE)",
    "    sx_ct[[length(sx_ct) + 1]] <- data.frame(factor = sx_f, contrast = paste(sx_lv[j], \"-\", sx_lv[i]), estimate = est,",
    "      robust_se = se, t = tt, df = sx_dfr, p = exp(lp), log10_p = lp / log(10), ci_low = est - sx_crit * se,",
    "      ci_high = est + sx_crit * se) } }",
    "if (length(sx_ct)) { sx_ctab <- do.call(rbind, sx_ct); rownames(sx_ctab) <- NULL }",
    "if (length(sx_ct)) sx_tabs[[4]] <- sx_table(\"Robust pairwise level contrasts\", sx_ctab,",
    "  notes = paste0(\"Differences between factor levels at the same values of the other predictors (main-effects \",",
    "  \"models), with the robust covariance; p and CIs unadjusted for multiplicity.\"))",
]


# ============================================================================ bootstrap

def _boot_common(conf: str, bca: bool) -> list[str]:
    """From sx_theta (observed), sx_star (B draws) and, for BCa, sx_jack (leave-one-unit-out estimates)."""
    L = [
        f"sx_alpha <- 1 - {conf}; sx_bca <- NULL",
        "sx_q <- stats::quantile(sx_star, c(sx_alpha / 2, 1 - sx_alpha / 2), type = 7, names = FALSE)",
        "sx_rows <- data.frame(interval = c(\"percentile\", \"basic\"), ci_low = c(sx_q[1], 2 * sx_theta - sx_q[2]),",
        "  ci_high = c(sx_q[2], 2 * sx_theta - sx_q[1]), status = \"ok\", reason = \"\")",
    ]
    if bca:
        L += [
            "sx_z0 <- stats::qnorm(mean(sx_star < sx_theta))            # strict less-than (declared convention)",
            "sx_jd <- mean(sx_jack) - sx_jack",
            "sx_den <- 6 * sum(sx_jd^2)^1.5",
            "if (!is.finite(sx_z0)) {",
            "  sx_rows <- rbind(sx_rows, data.frame(interval = \"BCa\", ci_low = NA_real_, ci_high = NA_real_, status = \"unavailable\",",
            "    reason = \"bias correction undefined: every draw is on one side of the estimate\"))",
            "} else if (!(sx_den > 0)) {",
            "  sx_rows <- rbind(sx_rows, data.frame(interval = \"BCa\", ci_low = NA_real_, ci_high = NA_real_, status = \"unavailable\",",
            "    reason = \"acceleration undefined: the jackknife estimates do not vary\"))",
            "} else {",
            "  sx_acc <- sum(sx_jd^3) / sx_den",
            "  sx_zz <- stats::qnorm(c(sx_alpha / 2, 1 - sx_alpha / 2))",
            "  sx_a12 <- stats::pnorm(sx_z0 + (sx_z0 + sx_zz) / (1 - sx_acc * (sx_z0 + sx_zz)))",
            "  sx_qb <- stats::quantile(sx_star, sx_a12, type = 7, names = FALSE)",
            "  sx_rows <- rbind(sx_rows, data.frame(interval = \"BCa\", ci_low = sx_qb[1], ci_high = sx_qb[2], status = \"ok\",",
            "    reason = \"\"))",
            "  sx_bca <- data.frame(z0 = sx_z0, acceleration = sx_acc, adjusted_level_low = sx_a12[1], adjusted_level_high = sx_a12[2])",
            "}",
        ]
    else:
        L += [
            "sx_rows <- rbind(sx_rows, data.frame(interval = \"BCa\", ci_low = NA_real_, ci_high = NA_real_, status = \"unavailable\",",
            "  reason = \"BCa is not offered for a two-group difference (stratified jackknife acceleration not verified)\"))",
        ]
    return L


def _boot(ctx: Ctx, design: str) -> str:
    from .builders import COMMON_TAIL, _prologue, _require_levels

    conf = ctx.num("conf")
    B = int(ctx.opts.get("boot_draws", 5000))
    seed = int(ctx.opts.get("seed", 1))
    idx = ctx.opts.get("index_file")      # internal verification only: a frozen draw manifest replaces the RNG
    if design == "one":
        x = ctx.one("dependent")
        L = _prologue(ctx, "dependent") + [f"sx_v <- sx_d${x}", "sx_unit <- \"rows\""]
        what = "mean"
    elif design == "paired":
        a, b = ctx.one("first"), ctx.one("second")
        L = _prologue(ctx, "first", "second") + [f"sx_v <- sx_d${a} - sx_d${b}", "sx_unit <- \"participants (pairs)\""]
        what = "mean of the paired differences (first minus second)"
    else:
        y, g = ctx.one("dependent"), ctx.one("group")
        L = _prologue(ctx, "dependent", "group") + [
            _require_levels(g, 2),
            f"sx_lv <- levels(sx_d${g}); sx_ga <- sx_d${y}[sx_d${g} == sx_lv[1]]; sx_gb <- sx_d${y}[sx_d${g} == sx_lv[2]]",
            "if (length(sx_ga) < 2 || length(sx_gb) < 2) stop(\"Each group needs at least 2 values for a bootstrap.\")",
            "sx_unit <- \"rows within each group (group sizes preserved)\"",
        ]
        what = "difference of group means (first level minus second level)"
    if design in ("one", "paired"):
        L += [
            "sx_n <- length(sx_v)",
            "if (stats::var(sx_v) == 0) stop(\"Not estimable: every value is identical, so the bootstrap distribution has no \",",
            "  \"variation (no interval is reported).\")",
            "sx_theta <- mean(sx_v)",
        ]
        if idx:
            L += [f"sx_ix <- as.matrix(utils::read.csv({r_str(idx)}, header = FALSE))",
                  "if (ncol(sx_ix) != sx_n) stop(\"Frozen draw manifest does not match the sample size.\")",
                  "sx_star <- apply(sx_ix, 1, function(i) mean(sx_v[i]))", "sx_rng <- \"frozen index manifest (verification only)\""]
        else:
            L += [f"set.seed({seed}, kind = \"Mersenne-Twister\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
                  f"sx_star <- vapply(seq_len({B}), function(b) mean(sx_v[sample.int(sx_n, sx_n, replace = TRUE)]), numeric(1))",
                  "sx_rng <- paste(RNGkind(), collapse = \" / \")"]
        L += ["sx_jack <- (sum(sx_v) - sx_v) / (sx_n - 1)   # leave-one-out means in O(n) (AUD4A-03)"]
        L += _boot_common(conf, bca=True)
        desc = "data.frame(n = sx_n, mean = sx_theta, sd = stats::sd(sx_v))"
    else:
        L += [
            "sx_n <- length(sx_ga) + length(sx_gb)",
            "if (stats::var(c(sx_ga - mean(sx_ga), sx_gb - mean(sx_gb))) == 0) stop(\"Not estimable: both groups are \",",
            "  \"constant, so the bootstrap distribution has no variation (no interval is reported).\")",
            "sx_theta <- mean(sx_ga) - mean(sx_gb)",
            f"set.seed({seed}, kind = \"Mersenne-Twister\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
            f"sx_star <- vapply(seq_len({B}), function(b) mean(sx_ga[sample.int(length(sx_ga), length(sx_ga), replace = TRUE)]) -",
            "  mean(sx_gb[sample.int(length(sx_gb), length(sx_gb), replace = TRUE)]), numeric(1))",
            "sx_rng <- paste(RNGkind(), collapse = \" / \")",
        ]
        L += _boot_common(conf, bca=False)
        desc = ("data.frame(group = sx_lv, n = c(length(sx_ga), length(sx_gb)), mean = c(mean(sx_ga), mean(sx_gb)), "
                "sd = c(stats::sd(sx_ga), stats::sd(sx_gb)))")
    L += [
        "if (any(!is.finite(sx_star))) stop(\"Bootstrap failed: \", sum(!is.finite(sx_star)), \" draw(s) gave no finite \",",
        "  \"estimate; no interval is reported.\")",
        "sx_tabs <- list(sx_table(\"Bootstrap confidence intervals\", data.frame(estimate = sx_theta, sx_rows),",
        f"  notes = paste0({r_str('Estimand: ' + what + '. ')}, format(100 * {conf}), \"% two-sided intervals from \",",
        "  length(sx_star), \" bootstrap draws (resampling unit: \", sx_unit, \"). Percentile: type-7 quantiles of the draws; \",",
        "  \"basic: reflected around the estimate.\")),",
        f"  sx_table(\"Sample\", {desc}),",
        "  sx_table(\"Bootstrap settings\", data.frame(draws_requested = " + (f"{B}" if not idx else "nrow(sx_ix)")
        + ", draws_successful = sum(is.finite(sx_star)), draws_failed = sum(!is.finite(sx_star)),",
        f"    seed = {seed if not idx else 'NA_integer_'}, rng = sx_rng, unit = sx_unit, bootstrap_mean = mean(sx_star),",
        "    bootstrap_se = stats::sd(sx_star), bias = mean(sx_star) - sx_theta),",
        "    notes = paste0(\"Draw indices are not stored: they are exactly reproducible from the seed and RNG settings \",",
        "    \"shown and the algorithm (per draw, in order: sample.int(n, n, replace = TRUE); two groups: first group, then \",",
        "    \"second group). Every draw's statistic is kept with the result.\")))",
        "if (!is.null(sx_bca)) sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"BCa parameters\", sx_bca, notes = paste0(",
        "  \"z0 = qnorm(share of draws strictly below the estimate); acceleration from the leave-one-unit-out jackknife; \",",
        "  \"the BCa limits are the type-7 quantiles of the draws at the adjusted levels.\"))",
        f"sx_result <- list(tables = sx_tabs, draws = sx_star, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


BOOT_WORK_LIMIT = 200_000_000   # resampled values per run (B x n); ~15 s here; well inside the worker's time limit


def _boot_budget(ds, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    """AUD2-12: bounded work. B x n above the limit is refused before R (choose fewer draws), never truncated."""
    n = ds.n_rows_filtered
    B = int(opts.get("boot_draws", 5000))
    if B * n > BOOT_WORK_LIMIT:
        raise AnalysisInputError(f"{B:,} draws x {n:,} rows exceeds the bootstrap work limit ({BOOT_WORK_LIMIT:,} "
                                 f"resampled values); choose at most {BOOT_WORK_LIMIT // max(n, 1):,} draws.")


BOOT_OPTIONS = [Option("boot_draws", "Bootstrap draws (B)", "int", 5000, min=1000, max=100000),
                Option("seed", "Random seed", "int", 1, min=1, max=10**9), CONF]


def specs() -> list[AnalysisSpec]:
    cont = "continuous"
    return [
        AnalysisSpec("lm_robust", "Regression", "Linear regression with robust (HC) standard errors",
                     "OLS with heteroskedasticity-consistent covariance (HC3 recommended; HC0-HC5); same coefficients as "
                     "ordinary regression, robust t tests and intervals.",
                     [Slot("dependent", "Dependent variable", cont), Slot("predictors", "Predictors", "any", 1, 10)],
                     [Option("hc_type", "Robust covariance", "choice", "HC3", [(t, t + (" (recommended)" if t == "HC3" else ""))
                                                                                  for t in HC_TYPES]),
                      INTERACTIONS, CONF], [], _lm_robust),
        AnalysisSpec("boot_mean", "Bootstrap", "Bootstrap CI: one-sample mean",
                     "Percentile, basic and BCa bootstrap intervals for a mean (rows resampled).",
                     [Slot("dependent", "Variable", cont)], BOOT_OPTIONS, [], lambda c: _boot(c, "one"),
                     constant_ok=("dependent",), check=_boot_budget),
        AnalysisSpec("boot_paired", "Bootstrap", "Bootstrap CI: paired mean difference",
                     "Percentile, basic and BCa bootstrap intervals for the mean of paired differences (participants "
                     "resampled with both measurements).",
                     [Slot("first", "First measurement", cont), Slot("second", "Second measurement", cont)],
                     BOOT_OPTIONS, [], lambda c: _boot(c, "paired"), constant_ok=("first", "second"),
                     check=_boot_budget),
        AnalysisSpec("boot_two_group", "Bootstrap", "Bootstrap CI: difference of two independent means",
                     "Percentile and basic bootstrap intervals for a difference of group means (resampling within each "
                     "group).",
                     [Slot("dependent", "Outcome", cont), Slot("group", "Grouping variable (2 groups)", "categorical")],
                     BOOT_OPTIONS, [], lambda c: _boot(c, "two"), constant_ok=("dependent",), check=_boot_budget),
    ]
