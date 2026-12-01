"""Ordinary generalized linear models C43-C46 (Milestone A section 6, owner decision A-05): Poisson, NB2,
quasi-Poisson and Gamma, log link only, fixed effects, independent observations, unweighted.

Conventions (exactly those of the reference campaign PF009, calculate_R.R):
  - fit: stats::glm(family = poisson / quasipoisson / Gamma, link = "log") or MASS::glm.nb(link = log), with the
    DECLARED control epsilon = 1e-11, maxit = 200 (PF009's reference control; NB2: MASS default);
  - count families take an optional exposure: offset(log(exposure)) enters the linear predictor once, coefficient fixed
    at 1; the raw exposure is kept; Gamma never takes one;
  - coefficient inference: Poisson / NB2 z with dispersion 1 (NB2 covariance conditional on the estimated theta, as
    MASS reports it); quasi-Poisson / Gamma t on the residual df with the Pearson scale phi = X2 / df_resid;
    Wald CIs est +- crit * SE with crit = qnorm / qt(df_resid); ratios exp(beta) with exponentiated bounds;
  - p values are direct tails, with log10 p computed on the log scale (no 1 - p cancellation);
  - nested term tests respect marginality (drop.scope) and refit the reduced model on the SAME rows: Poisson / NB2
    likelihood ratio (NB2 refits theta for the reduced model; never a deviance difference at fixed theta);
    quasi-Poisson / Gamma deviance F = ((D_R - D_F) / q) / phi_F on (q, df_resid);
  - likelihood criteria (logLik, AIC, BIC) only for Poisson and NB2; quasi-Poisson has no likelihood and Gamma
    likelihood comparison is not in the approved scope: both are reported as unavailable with the reason, never 0;
  - mean predictions: link-scale normal interval exponentiated (pointwise, for all four families, PF009);
  - invalid input is refused before fitting: counts must be finite non-negative whole numbers, Gamma outcomes finite
    and > 0, exposure finite and > 0; a missing exposure on an otherwise complete row is refused (filter explicitly);
    all-zero counts are not estimable. No automatic family switching, transformation, rounding or constant added.
"""
from __future__ import annotations

from typing import Any

from ..rbridge.codegen import r_str, r_vec
from .framework import CONF, INTERACTIONS, AnalysisSpec, Ctx, Option, Slot

FAMILIES = {   # key -> (label, family, inference, likelihood)
    "glm_poisson": ("Poisson regression (log link)", "poisson", "z", True),
    "glm_nb2": ("Negative binomial (NB2) regression (log link)", "nb2", "z", True),
    "glm_quasipoisson": ("Quasi-Poisson regression (log link)", "quasipoisson", "t", False),
    "glm_gamma": ("Gamma regression (log link)", "gamma", "t", False),
}
# Declared IRLS control = PF009's reference control (calculate_R.R: epsilon 1e-11, maxit 200). R's stopping rule is a
# relative deviance change; a tighter value (1e-14 in a first version) is below its floating-point floor: correct fits
# were reported as non-converged, glm.fit's rank tolerance min(1e-7, epsilon / 1000) stopped detecting exact aliasing,
# and glm.nb's alternation failed (ALPHA3-AUD2 AUD2-01). At 1e-11 R's own rank tolerance (1e-14) detects exact aliasing;
# an extra QR check at 1e-7 refused full-rank uncentred covariates (ALPHA3-AUD4A AUD4A-09) and was removed.
CONTROL = "epsilon = 1e-11, maxit = 200"
# NB2: MASS's own default control (theta / beta alternation). The Poisson boundary (no overdispersion: theta -> Inf) is
# detected by the likelihood comparison with the Poisson fit of the same data (or no finite SE of theta), never by a
# theta threshold: whether a theta is 'large' depends on the mean (AUD4A-02).
CONTROL_NB = "maxit = 25"


def _fit_call(family: str, form: str) -> str:
    if family == "nb2":
        return (f"tryCatch(MASS::glm.nb({form}, data = sx_d, link = log, control = stats::glm.control({CONTROL_NB})), "
                "error = function(e) stop(\"NB2 fit failed (theta did not converge): \", conditionMessage(e), call. = FALSE))")
    fam = {"poisson": "stats::poisson(link = \"log\")", "quasipoisson": "stats::quasipoisson(link = \"log\")",
           "gamma": "stats::Gamma(link = \"log\")"}[family]
    return f"stats::glm({form}, data = sx_d, family = {fam}, control = stats::glm.control({CONTROL}))"


def _glm(ctx: Ctx, key: str) -> str:
    label, family, infer, likelihood = FAMILIES[key]
    from .builders import COMMON_TAIL, _rhs

    y = ctx.one("dependent")
    preds = ctx.aliases("predictors")
    expo = ctx.aliases("exposure") if "exposure" in ctx.vars else []
    e = expo[0] if expo else None
    rhs = _rhs(ctx)
    conf = ctx.num("conf")
    count = family != "gamma"
    used = [y, *preds] + ([e] if e else [])
    form = f"{y} ~ {rhs}" + (f" + offset(log({e}))" if e else "")
    L = [
        f"sx_used <- {r_vec(used)}",
    ]
    if e:
        L += [
            f"sx_miss_e <- sum(is.na(dat${e}[stats::complete.cases(dat[, {r_vec([y, *preds])}, drop = FALSE])]))",
            "if (sx_miss_e > 0) stop(\"Invalid exposure: \", sx_miss_e, \" otherwise complete row(s) have no exposure value. \",",
            "  \"Exposure is never imputed or dropped silently: filter those rows explicitly, or analyse without exposure.\")",
        ]
    L += [
        "sx_d <- sx_complete(dat, sx_used)",
        "if (nrow(sx_d) < 3) stop(\"Fewer than 3 complete cases for these variables.\")",
        f"sx_y <- sx_d${y}",
        "if (!is.numeric(sx_y)) stop(\"Invalid outcome: the outcome must be numeric.\")",
    ]
    if count:
        L += [
            "if (any(!is.finite(sx_y)) || any(sx_y < 0) || any(sx_y != round(sx_y))) stop(\"Invalid outcome: counts must be \",",
            "  \"finite whole numbers >= 0 (\", sum(!is.finite(sx_y) | sx_y < 0 | sx_y != round(sx_y)), \" row(s) are not); \",",
            "  \"values are never rounded or shifted.\")",
            "if (all(sx_y == 0)) stop(\"Not estimable: every count is 0, so the log-scale coefficients are not estimable.\")",
        ]
    else:
        L += [
            "if (any(!is.finite(sx_y)) || any(sx_y <= 0)) stop(\"Invalid outcome: a Gamma outcome must be finite and > 0 (\",",
            "  sum(!is.finite(sx_y) | sx_y <= 0), \" row(s) are not); values are never shifted or transformed.\")",
        ]
    if e:
        L += [
            f"if (!is.numeric(sx_d${e}) || any(!is.finite(sx_d${e})) || any(sx_d${e} <= 0)) stop(\"Invalid exposure: \",",
            "  \"exposure must be finite and > 0 on every analysed row.\")",
        ]
    L += [
        f"sx_form <- {form}",
        *(["# a factor term (main effect or factor-only interaction) with an all-zero cell has an infinite coefficient;",
           "# only the terms actually in the model are checked (an empty cell of A x B is fine without A:B)",
           "sx_fac <- names(sx_d)[vapply(sx_d, is.factor, logical(1))]",
           "for (sx_tl in attr(stats::terms(sx_form), \"term.labels\")) { sx_cell <- strsplit(sx_tl, \":\", fixed = TRUE)[[1]]",
           "  if (!all(sx_cell %in% sx_fac)) next",
           "  sx_sums <- tapply(sx_y, interaction(sx_d[sx_cell], drop = TRUE), sum)",
           "  if (any(sx_sums == 0)) stop(\"Not estimable: \", paste(sx_names[sx_cell], collapse = \" x \"), \" = \",",
           "    paste(names(sx_sums)[sx_sums == 0], collapse = \", \"), \" has only zero counts, so its log-scale coefficient \",",
           "    \"is infinite (separation-like). Merge or remove that category, or analyse without it.\") }"]
          if count else []),
        f"sx_fit <- {_fit_call(family, 'sx_form')}",
        *([f"sx_pois <- stats::glm(sx_form, data = sx_d, family = stats::poisson(link = \"log\"), control = stats::glm.control({CONTROL}))",
           "sx_gain <- as.numeric(stats::logLik(sx_fit)) - as.numeric(stats::logLik(sx_pois))",
           "if (!is.finite(sx_fit$SE.theta) || !(sx_gain > 1e-6)) stop(\"Not estimable as NB2: theta diverges (alpha = 1 / \",",
           "  \"theta is ~0: the NB2 log-likelihood does not exceed the Poisson one by more than 1e-6), so the NB2 likelihood \",",
           "  \"is at its boundary and its inference is not valid. Use Poisson regression; a boundary test of Poisson \",",
           "  \"against NB2 is not offered.\")",
           "if (sx_fit$SE.theta > sx_fit$theta) sx_weak_theta <- TRUE else sx_weak_theta <- FALSE"]
          if family == "nb2" else []),
        "if (any(is.na(stats::coef(sx_fit)))) stop(\"The model is not identifiable (aliased coefficients): \",",
        "  paste(names(stats::coef(sx_fit))[is.na(stats::coef(sx_fit))], collapse = \", \"))",
        "sx_checks <- character()",
        "if (!isTRUE(sx_fit$converged)) sx_checks <- c(sx_checks, \"The model did not converge.\")",
        *(["if (sx_weak_theta) sx_checks <- c(sx_checks, paste0(\"theta is weakly identified (SE \",",
           "  format(sx_fit$SE.theta, digits = 3), \" > theta \", format(sx_fit$theta, digits = 3), \"): the data are close \",",
           "  \"to the Poisson limit; coefficient SEs condition on the estimated theta.\"))"] if family == "nb2" else []),
        "sx_df <- stats::df.residual(sx_fit)",
        "sx_pearson <- sum(stats::residuals(sx_fit, type = \"pearson\")^2)",
        *(["if (sx_df < 1) stop(\"Not estimable: no residual degrees of freedom, so the dispersion (and every test) is \",",
           "  \"undefined.\")",
           "if (!(sx_pearson > 1e-10 * sum(sx_y))) stop(\"Not estimable: the model fits the data exactly (Pearson dispersion \",",
           "  \"0), so standard errors and tests are undefined.\")"] if not likelihood else []),
        # quasi / Gamma: phi = Pearson X2 / df_resid on the final fit (spec C45 / C46), passed to summary(); R's own
        # default estimates phi from the last IRLS iteration's working weights, which depends on where IRLS stopped
        "sx_s <- " + ("summary(sx_fit)" if likelihood else "summary(sx_fit, dispersion = sx_pearson / sx_df)"),
        "sx_scale <- sx_s$dispersion",
        "sx_V <- sx_s$cov.scaled",
        "sx_b <- stats::coef(sx_fit); sx_se <- sqrt(diag(sx_V)); sx_stat <- sx_b / sx_se",
    ]
    if infer == "z":
        L += [f"sx_crit <- stats::qnorm(1 - (1 - {conf}) / 2)",
              "sx_lp <- log(2) + stats::pnorm(abs(sx_stat), lower.tail = FALSE, log.p = TRUE)"]
    else:
        L += [f"sx_crit <- stats::qt(1 - (1 - {conf}) / 2, sx_df)",
              "sx_lp <- log(2) + stats::pt(abs(sx_stat), sx_df, lower.tail = FALSE, log.p = TRUE)"]
    ratio = "rate_ratio" if count and e else ("mean_ratio" if not count else "count_ratio")
    ratio_note = {"rate_ratio": "exp(B) = ratio of expected rates (counts per unit of exposure)",
                  "count_ratio": "exp(B) = ratio of expected counts for the same exposure basis (no exposure given: "
                                 "not an incidence rate)",
                  "mean_ratio": "exp(B) = ratio of conditional expected means (not an incidence rate ratio)"}[ratio]
    L += [
        "sx_lo <- sx_b - sx_crit * sx_se; sx_hi <- sx_b + sx_crit * sx_se",
        "sx_tabs <- list(sx_table(\"Coefficients\", data.frame(term = names(sx_b), B = unname(sx_b), se = unname(sx_se),",
        f"  {infer} = unname(sx_stat), p = exp(unname(sx_lp)), log10_p = unname(sx_lp) / log(10), ci_low = unname(sx_lo),",
        f"  ci_high = unname(sx_hi), {ratio} = exp(unname(sx_b)), ratio_ci_low = exp(unname(sx_lo)),",
        "  ratio_ci_high = exp(unname(sx_hi))),",
        f"  notes = paste0({r_str(ratio_note + '. Log link. ')}, "
        + r_str({"z": "Wald z tests and CIs (dispersion fixed at 1"
                 + ("; covariance conditional on the estimated theta" if family == "nb2" else "") + "). ",
                 "t": "Wald t tests and CIs on the residual df, scaled by the Pearson dispersion. "}[infer])
        + ", \"Treatment (dummy) coding: factor coefficients compare a level with the reference level.\")))",
        "sx_cov <- expand.grid(row = names(sx_b), col = names(sx_b), stringsAsFactors = FALSE)",
        "sx_cov$covariance <- as.vector(sx_V)",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Coefficient covariance\", sx_cov,",
        "  notes = \"Covariance of the coefficient estimates (log scale), the same matrix used for every test and interval.\")",
    ]
    fit_cols = ["n = nrow(sx_d)", f"family = {r_str(family)}", "link = \"log\"", "rank = sx_fit$rank",
                "df_residual = sx_df", "deviance = stats::deviance(sx_fit)", "null_deviance = sx_fit$null.deviance",
                "pearson_chisq = sx_pearson", "pearson_over_df = sx_pearson / sx_df",
                "inference_dispersion = sx_scale", "sum_fitted = sum(stats::fitted(sx_fit))",
                "converged = isTRUE(sx_fit$converged)", "iterations = sx_fit$iter"]
    if likelihood:
        fit_cols += ["log_likelihood = as.numeric(stats::logLik(sx_fit))",
                     "likelihood_df = attr(stats::logLik(sx_fit), \"df\")",
                     "AIC = stats::AIC(sx_fit)", "BIC = stats::BIC(sx_fit)"]
    if family == "nb2":
        fit_cols += ["theta = sx_fit$theta", "theta_se = sx_fit$SE.theta", "alpha = 1 / sx_fit$theta"]
    fit_note = {"poisson": "Var(Y | X) = mu; inference dispersion fixed at 1. pearson_over_df is a descriptive "
                           "overdispersion diagnostic, never an automatic correction.",
                "nb2": "NB2: Var(Y | X) = mu + mu^2 / theta, theta estimated (alpha = 1 / theta); likelihood includes theta.",
                "quasipoisson": "Var(Y | X) = phi * mu, phi = Pearson X2 / df_resid. Quasi-likelihood: no log-likelihood, "
                                "AIC, BIC or likelihood-ratio test exists (reported as unavailable, not 0).",
                "gamma": "Var(Y | X) = phi * mu^2, phi = Pearson X2 / df_resid. Likelihood-based comparison (logLik, AIC, "
                         "BIC, LRT) is not in the approved scope for Gamma and is not reported."}[family]
    L += [
        f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Model fit\", data.frame({', '.join(fit_cols)}),",
        f"  notes = {r_str(fit_note)})",
    ]
    if not likelihood:
        reason = ("quasi-likelihood: no likelihood exists" if family == "quasipoisson"
                  else "Gamma likelihood comparison is not in the approved scope (A-05)")
        L += [
            "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Unavailable fit criteria\", data.frame(",
            "  criterion = c(\"log_likelihood\", \"AIC\", \"BIC\", \"likelihood_ratio_test\"),",
            f"  status = \"unavailable\", reason = {r_str(reason)}))",
        ]
    # nested term tests (marginality respected, same rows, reduced model refitted)
    L += [
        "sx_drop <- stats::drop.scope(sx_form)",
        "sx_nt <- do.call(rbind, lapply(sx_drop, function(tm) {",
        "  sx_rf <- stats::update(sx_form, stats::as.formula(paste(\". ~ . -\", tm)))",
        f"  sx_r <- tryCatch({_fit_call(family, 'sx_rf')}, error = function(e) e)",
        "  if (inherits(sx_r, \"error\")) return(" + ("data.frame(term = tm, df = NA_real_, LR_chi2 = NA_real_, p = NA_real_, "
        "log10_p = NA_real_, reduced_log_likelihood = NA_real_" + (", reduced_theta = NA_real_" if family == "nb2" else "")
        if likelihood else "data.frame(term = tm, df1 = NA_real_, df2 = NA_real_, F = NA_real_, p = NA_real_, "
        "log10_p = NA_real_, reduced_deviance = NA_real_") + ", status = paste(\"not computable: the reduced model did not \","
        " \"fit (\", conditionMessage(sx_r), \")\")))",
        *(["  if (!is.finite(sx_r$SE.theta)) return(data.frame(term = tm, df = NA_real_, LR_chi2 = NA_real_, p = NA_real_,",
           "    log10_p = NA_real_, reduced_log_likelihood = NA_real_, reduced_theta = sx_r$theta, status = \"not computable: \",",
           "    \"the reduced NB2 model's theta is at its boundary\"))"] if family == "nb2" else []),
        "  q <- stats::df.residual(sx_r) - sx_df",
    ]
    if likelihood:
        L += [
            "  stat <- 2 * (as.numeric(stats::logLik(sx_fit)) - as.numeric(stats::logLik(sx_r)))",
            "  lp <- stats::pchisq(stat, q, lower.tail = FALSE, log.p = TRUE)",
            "  data.frame(term = tm, df = q, LR_chi2 = stat, p = exp(lp), log10_p = lp / log(10),",
            "    reduced_log_likelihood = as.numeric(stats::logLik(sx_r))"
            + (", reduced_theta = sx_r$theta" if family == "nb2" else "") + ", status = \"ok\") }))",
        ]
        test_note = ("Likelihood-ratio test of each term against the model without it, refitted on the same rows"
                     + (" with its own theta" if family == "nb2" else "") + "; marginality respected.")
        title = "Term tests (likelihood-ratio)"
    else:
        L += [
            "  stat <- (stats::deviance(sx_r) - stats::deviance(sx_fit)) / q / sx_scale",
            "  lp <- stats::pf(stat, q, sx_df, lower.tail = FALSE, log.p = TRUE)",
            "  data.frame(term = tm, df1 = q, df2 = sx_df, F = stat, p = exp(lp), log10_p = lp / log(10),",
            "    reduced_deviance = stats::deviance(sx_r), status = \"ok\") }))",
        ]
        test_note = ("Deviance F test of each term: ((D_reduced - D_full) / q) / phi_full, phi = Pearson dispersion of the "
                     "full model; reduced model refitted on the same rows; marginality respected (approximate).")
        title = "Term tests (deviance F)"
    L += [
        "if (!is.null(sx_nt)) sx_tabs[[length(sx_tabs) + 1]] <- sx_table(" + r_str(title) + ", sx_nt, notes = "
        + r_str(test_note) + ")",
    ]
    # predictions across the first predictor; other predictors at mean / reference level; exposure 1 unit
    focal, others = preds[0], preds[1:]
    unit = ("expected count per 1 unit of exposure (rate)" if e else
            "expected count" if count else "expected mean")
    L += [
        f"sx_grid_base <- lapply(sx_d[, {r_vec(others) if others else 'character(0)'}, drop = FALSE],",
        "  function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
        f"sx_fv <- sx_d${focal}",
        "sx_fx <- if (is.factor(sx_fv)) factor(levels(sx_fv), levels = levels(sx_fv)) else",
        "  stats::quantile(sx_fv, c(0, 0.25, 0.5, 0.75, 1), names = FALSE, type = 7)",
        f"sx_nd <- do.call(data.frame, c(list({focal} = sx_fx), sx_grid_base))",
    ]
    if e:
        L += [f"sx_nd${e} <- 1"]
    L += [
        "# link and its SE from THIS fit's coefficients and covariance: eta = x'b (+ offset), SE = sqrt(x'Vx); predict()'s",
        "# own se.fit calls solve() and failed on ill-conditioned (e.g. uncentred) designs (ALPHA3-AUD4A AUD4A-09)",
        "sx_pr <- tryCatch({ sx_eta <- stats::predict(sx_fit, newdata = sx_nd, type = \"link\")",
        "  sx_Xn <- stats::model.matrix(stats::delete.response(stats::terms(sx_fit)), sx_nd, xlev = sx_fit$xlevels)",
        "  sx_qr <- sx_fit$qr; sx_p1 <- seq_len(sx_qr$rank)",
        "  sx_Ri <- backsolve(qr.R(sx_qr)[sx_p1, sx_p1, drop = FALSE], diag(length(sx_p1)))   # V = scale * Ri Ri'",
        "  list(fit = unname(sx_eta), se.fit = sqrt(sx_scale * rowSums((sx_Xn[, sx_qr$pivot[sx_p1], drop = FALSE] %*% sx_Ri)^2)))",
        "}, error = function(e) e)",
        f"sx_zc <- stats::qnorm(1 - (1 - {conf}) / 2)",
        "if (inherits(sx_pr, \"error\")) sx_pr <- list(fit = rep(NA_real_, nrow(sx_nd)), se.fit = rep(NA_real_, nrow(sx_nd)),",
        "  why = conditionMessage(sx_pr))",
        "sx_nd$link <- unname(sx_pr$fit); sx_nd$link_se <- unname(sx_pr$se.fit)",
        "sx_nd$expected <- exp(sx_nd$link)",
        "sx_nd$ci_low <- exp(sx_nd$link - sx_zc * sx_nd$link_se); sx_nd$ci_high <- exp(sx_nd$link + sx_zc * sx_nd$link_se)",
        "sx_held <- if (length(sx_grid_base)) paste(sprintf(\"%s = %s\", sx_names[names(sx_grid_base)],",
        "  vapply(sx_grid_base, function(v) if (is.factor(v)) as.character(v) else format(signif(v, 6)), \"\")),",
        "  collapse = \"; \") else \"none\"",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Predicted means\", sx_nd,",
        f"  notes = paste0({r_str(unit.capitalize())}, \" across \", sx_names[[\"{focal}\"]], "
        "\" (quantiles or levels); other predictors held at: \", sx_held, \". Pointwise \", "
        f"format(100 * {conf}), \"% CI: normal interval on the log scale, exponentiated. Not a prediction interval for \",",
        "  \"a new observation.\"))",
        f"sx_ident <- sx_identity(sx_d, sx_form, \"{y}\")",
        f"sx_result <- list(tables = sx_tabs, checks = sx_checks, identity = sx_ident, {COMMON_TAIL})",
    ]
    return "\n".join(L) + "\n"


def _check(key: str):
    def check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
        from .framework import AnalysisInputError

        if key == "glm_gamma" and vars_.get("exposure"):
            raise AnalysisInputError("Gamma regression takes no exposure (offset); exposure applies to count models.")
        out = vars_.get("dependent", [])
        if out and out[0] in vars_.get("predictors", []) or vars_.get("exposure") and vars_["exposure"][0] in (
                vars_.get("predictors", []) + vars_.get("dependent", [])):
            raise AnalysisInputError("The outcome, predictors and exposure must be different variables.")
    return check


def specs() -> list[AnalysisSpec]:
    out = []
    for key, (label, family, _infer, _ll) in FAMILIES.items():
        slots = [Slot("dependent", "Outcome (counts)" if family != "gamma" else "Outcome (positive continuous)",
                      "continuous"),
                 Slot("predictors", "Predictors", "any", 1, 10)]
        if family != "gamma":
            slots.append(Slot("exposure", "Exposure (optional, > 0; enters as log offset)", "continuous", 0, 1,
                              "Time at risk or size: the model then describes rates per unit of exposure."))
        desc = {"poisson": "Counts with Var = mean; rate ratios with an optional exposure offset.",
                "nb2": "Overdispersed counts (Var = mu + mu^2/theta), MASS::glm.nb; rate ratios, theta.",
                "quasipoisson": "Counts with Var = phi * mean; Pearson-scaled t inference, no likelihood criteria.",
                "gamma": "Positive continuous outcome, Var = phi * mean^2; mean ratios."}[family]
        out.append(AnalysisSpec(key, "Regression", label, desc, slots, [INTERACTIONS, CONF],
                                ["MASS"] if family == "nb2" else [], (lambda k: lambda c: _glm(c, k))(key),
                                check=_check(key),
                                missing_data="Complete cases of outcome and predictors; a missing exposure on an otherwise "
                                             "complete row is refused (filter explicitly)."))
    return out
