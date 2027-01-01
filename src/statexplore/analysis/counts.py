"""Advanced count models (v1.9.0, group B): zero-inflated, hurdle and zero-truncated, each with Poisson or NB2 counts.

Conventions (docs/v1.9.0/PLAN_v1.9.0.md, approved handoff D4):
  - zero-inflated: logit of the probability p of an EXTRA zero; P(0) = p + (1 - p) f(0); mean = (1 - p) mu;
  - hurdle: logit of the probability q of ANY event; positive counts follow the zero-truncated distribution; mean = q mu / (1 - f(0));
  - zero-truncated alone: only if zero is impossible by design, and the user writes down why. Zero rows are never dropped;
  - NB2: variance mu + mu^2 / theta of the count distribution; the exposure enters once, as log(exposure / unit) in the count part;
  - predictors are centred and scaled inside the fit and the results transformed back. The engine's numerical second derivatives are
    wrong for predictors with large values (review finding), and every rule below is then independent of the units;
  - likelihoods are complete, standard errors come from the observed information of all parameters together;
  - an infinite estimate is found before the fit by exact linear programs; an estimate at the edge of its range (no extra zeros, no
    extra variation) is withheld with a reason. The program never changes the model by itself.
Engines: pscl 1.5.9 for the zero-inflated and hurdle models, the likelihood below for the truncated ones. In every case the log-likelihood
written here checks the solution (value and slope).
"""
from __future__ import annotations

from typing import Any

from ..rbridge.codegen import r_str, r_vec
from .framework import CONF, INTERACTIONS, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot
from .survival import _profiles, _refuse, _rows, design, interaction_note

FAMILY = "Counts with many or no zeros"
KEYS = ("cnt_zi", "cnt_hurdle", "cnt_trunc")
_MISSING = "Complete cases of outcome and predictors; a missing exposure on an otherwise complete row is refused."


# ---- checks before R ------------------------------------------------------------------------------------------------

def _check(key: str):
    def check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
        import numpy as np

        y, ex = vars_["dependent"][0], vars_.get("exposure") or []
        if y in (vars_.get("zero_predictors") or []) or set(ex) & {y, *vars_["predictors"]}:
            raise AnalysisInputError("The outcome cannot be a predictor, and the exposure cannot be a predictor of the count part.")
        used = list(dict.fromkeys(n for v in vars_.values() for n in v))
        f = ds.analysis_frame(used)
        v = f[y].astype(float)
        bad = f[y].notna() & ~(np.isfinite(v) & (v >= 0) & (v == np.floor(v)))
        if bad.any():
            _refuse("n01.count.invalid", f"{_rows(bad)}.")
        if ex:
            e = f[ex[0]].astype(float)
            bad = f.drop(columns=ex).notna().all(axis=1) & ~(np.isfinite(e) & (e > 0))
            if bad.any():
                _refuse("n01.exposure.invalid", f"{_rows(bad)}.")
        d = f.dropna()
        if vars_.get("id"):
            rep = d.duplicated(vars_["id"][0], keep=False)
            if rep.any():
                _refuse("n01.rows.repeated", f"{_rows(rep)}.")
        zero = d[y].astype(float) == 0
        if key == "cnt_trunc":
            if zero.any():
                _refuse("n03.trunc.zeros", f"{int(zero.sum())} zeros: {_rows(zero)}.")
            if len(str(opts.get("reason") or "").strip()) < 10:
                _refuse("n03.trunc.reason")
        elif zero.all():
            _refuse("n02.zeros.all")
        elif not zero.any():
            _refuse("n02.zeros.none")

    return check


def recession(fixed: Any, falling: Any) -> bool:
    """Is there a direction d with fixed @ d = 0 and falling @ d <= 0, below 0 for at least one row? Then the likelihood rises for ever in
    that direction and no finite estimate exists."""
    import numpy as np
    from scipy.optimize import linprog

    fixed, falling = (np.unique(np.round(a, 12), axis=0) for a in (fixed, falling))
    if not len(falling):
        return False
    r = linprog(falling.sum(axis=0), A_ub=falling, b_ub=np.zeros(len(falling)), A_eq=fixed if len(fixed) else None,
                b_eq=np.zeros(len(fixed)) if len(fixed) else None, bounds=[(-1, 1)] * falling.shape[1], method="highs")
    return bool(r.status == 0 and -r.fun > 1e-6)


def infinite_parts(key: str, ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> list[str]:
    """Names of the model parts without a finite estimate."""
    import numpy as np

    f = ds.analysis_frame(list(dict.fromkeys(n for v in vars_.values() for n in v))).dropna()
    y = f[vars_["dependent"][0]].to_numpy(float)
    one = np.ones((len(f), 1))
    X = np.hstack([one, design(ds, f, vars_["predictors"], opts)])
    zp = vars_.get("zero_predictors") or []
    Z = np.hstack([one, design(ds, f, zp, {})]) if zp else one
    out = []
    if key == "cnt_zi":
        if recession(X[y > 0], X[y == 0]):                       # mu -> 0 for a group with zeros only
            out.append("count part (a group has only zeros)")
        if recession(Z[y == 0], Z[y > 0]):                       # p -> 0 for a group without zeros
            out.append("extra-zero part (a group has no zero)")
        if recession(Z[y > 0], -Z[y == 0]):                      # p -> 1 for a group with zeros only
            out.append("extra-zero part (a group has only zeros)")
    else:
        pos = y > 0
        if np.linalg.matrix_rank(X[pos]) < np.linalg.matrix_rank(X):
            out.append("count part (a group has only zeros)")
        elif recession(X[y > 1], X[y == 1]):                       # truncated part: mu -> 0 when all positive counts of a group are 1
            out.append("count part (a group has no count above 1)")
        if key == "cnt_hurdle" and recession(np.zeros((0, Z.shape[1])), np.vstack([-Z[pos], Z[~pos]])):
            out.append("any-event part (a group has only zeros or no zero)")
    return out


def _preflight(key: str):
    def run(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
        bad = infinite_parts(key, ds, vars_, opts)
        if bad:
            _refuse("n04.part.infinite", "; ".join(bad) + ".")

    return run


# ---- R --------------------------------------------------------------------------------------------------------------

_R = r"""
sx_p0 <- function(mu, th) if (sx_nb) exp(-th * log1p(mu / th)) else exp(-mu)
sx_ld <- function(y, mu, th) if (sx_nb) stats::dnbinom(y, size = th, mu = mu, log = TRUE) else stats::dpois(y, mu, log = TRUE)
sx_split <- function(par, X = sx_X, Z = sx_Z, off = sx_off) { a <- ncol(X); b <- if (is.null(Z)) 0 else ncol(Z)
  list(mu = exp(drop(X %*% par[seq_len(a)]) + off), eta = if (b) drop(Z %*% par[a + seq_len(b)]), th = if (sx_nb) exp(par[a + b + 1])) }
sx_logp <- function(k, s) { k <- rep_len(k, length(s$mu)); l <- sx_ld(k, s$mu, s$th); f0 <- sx_p0(s$mu, s$th)   # log P(Y = k), one value per row
  if (sx_kind == "zi") { lp <- stats::plogis(s$eta, log.p = TRUE); lq <- stats::plogis(-s$eta, log.p = TRUE)
    ifelse(k == 0, { m <- pmax(lp, lq + l); m + log(exp(lp - m) + exp(lq + l - m)) }, lq + l)
  } else { lt <- l - log1p(-f0); if (sx_kind == "trunc") ifelse(k == 0, -Inf, lt) else
    ifelse(k == 0, stats::plogis(-s$eta, log.p = TRUE), stats::plogis(s$eta, log.p = TRUE) + lt) } }
sx_mom <- function(s) { v <- s$mu + if (sx_nb) s$mu^2 / s$th else 0; f0 <- sx_p0(s$mu, s$th)
  w <- switch(sx_kind, zi = stats::plogis(-s$eta), hurdle = stats::plogis(s$eta) / (1 - f0), trunc = 1 / (1 - f0))
  list(mean = w * s$mu, var = w * (v + s$mu^2) - (w * s$mu)^2, zero = exp(sx_logp(0, s))) }
sx_cdf <- function(k, s) { F <- if (sx_nb) stats::pnbinom(k, size = s$th, mu = s$mu) else stats::ppois(k, s$mu); f0 <- sx_p0(s$mu, s$th)   # P(Y <= k), k >= 0
  if (sx_kind == "zi") { p <- stats::plogis(s$eta); p + (1 - p) * F } else { u <- (F - f0) / (1 - f0); if (sx_kind == "trunc") u else { q <- stats::plogis(s$eta); 1 - q + q * u } } }
sx_std <- function(M) {   # centred, scaled and made independent of each other (QR); A: coefficients back to the original units
  m <- colMeans(M); s <- apply(M, 2, stats::sd); k <- s > 0; m[!k] <- 0; s[!k] <- 1; z <- function(N) sweep(sweep(N, 2, m), 2, s, "/"); S <- z(M)
  q <- qr(S, tol = 1e-9); if (q$rank < ncol(S)) stop("The model is not identifiable: some predictors are combinations of the others.")
  R <- qr.R(q) / sqrt(nrow(S)); R <- R * sign(diag(R)); B <- solve(R); A <- diag(1 / s, length(s)); A[1, ] <- A[1, ] - m / s * (seq_along(s) > 1)
  list(S = S %*% B, A = A %*% B, f = function(N) z(N) %*% B) }
sx_rowll <- function(par) sx_logp(sx_y, sx_split(par))
sx_jac <- function(f, par) { m <- vapply(seq_along(par), function(j) { h <- 1e-4 * max(1, abs(par[j])); g <- function(d) { q <- par; q[j] <- q[j] + d; f(q) }
  (8 * (g(h) - g(-h)) - (g(2 * h) - g(-2 * h))) / (12 * h) }, numeric(length(f(par)))); matrix(m, ncol = length(par)) }
sx_trunc_grad <- function(par) { s <- sx_split(par); mu <- s$mu; f0 <- sx_p0(mu, s$th); o <- f0 / (1 - f0)
  if (!sx_nb) return(drop(crossprod(sx_X, sx_y - mu - mu * o)))
  th <- s$th; r <- th / (th + mu)
  c(drop(crossprod(sx_X, (sx_y - mu) * r - o * mu * r)),
    sum(th * (digamma(sx_y + th) - digamma(th) + log(r) + 1 - (sx_y + th) / (th + mu)) + o * th * (log(r) + 1 - r))) }
"""


def _fit(ctx: Ctx, key: str) -> str:
    from .builders import _rhs

    conf, nb = ctx.num("conf"), ctx.opts["dist"] == "nb2"
    y, ex, zp = ctx.one("dependent"), ctx.aliases("exposure"), ctx.aliases("zero_predictors")
    kind = {"cnt_zi": "zi", "cnt_hurdle": "hurdle", "cnt_trunc": "trunc"}[key]
    used = list(dict.fromkeys(a for s in ctx.vars for a in ctx.aliases(s)))
    unit = ctx.num("unit")
    off = f"offset(log({ex[0]} / {unit}))" if ex else ""
    rhs, zrhs = _rhs(ctx), " + ".join(zp) or "1"
    form = "y ~ X + offset(o)"
    zform = "Z" if zp else "1"
    ratio = "rate_ratio" if ex else "count_ratio"
    zero_name = {"zi": "Extra-zero part", "hurdle": "Any-event part"}.get(kind, "")
    L = [f"sx_d <- sx_complete(dat, {r_vec(used)}); sx_checks <- character(); sx_tabs <- list(); sx_add <- function(...) sx_tabs[[length(sx_tabs) + 1]] <<- sx_table(...)",
         f"sx_kind <- {r_str(kind)}; sx_nb <- {'TRUE' if nb else 'FALSE'}; sx_y <- as.numeric(sx_d${y})",
         "if (any(!is.finite(sx_y)) || any(sx_y < 0) || any(sx_y != floor(sx_y))) stop(\"Counts must be whole numbers of 0 or more.\")",
         f"sx_off <- {'log(sx_d$' + ex[0] + ' / ' + unit + ')' if ex else 'rep(0, nrow(sx_d))'}; if (any(!is.finite(sx_off))) stop(\"The exposure must be above 0.\")",
         f"sx_X <- stats::model.matrix(~ {rhs}, sx_d); sx_Z <- {'NULL' if kind == 'trunc' else f'stats::model.matrix(~ {zrhs}, sx_d)'}; sx_cx <- colnames(sx_X); sx_cz <- colnames(sx_Z)",
         _R, "sx_tx <- sx_std(sx_X); sx_X <- sx_tx$S; if (!is.null(sx_Z)) { sx_tz <- sx_std(sx_Z); sx_Z <- sx_tz$S }   # centred and scaled columns",
         "sx_fd <- list(y = sx_y, X = sx_X[, -1, drop = FALSE], Z = if (!is.null(sx_Z)) sx_Z[, -1, drop = FALSE], o = sx_off)",
         "sx_warn <- character(); sx_quiet <- function(x) withCallingHandlers(x, warning = function(w) { sx_warn <<- c(sx_warn, conditionMessage(w)); invokeRestart(\"muffleWarning\") })",
         "sx_start <- stats::glm.fit(sx_X, sx_y, offset = sx_off, family = stats::poisson())$coefficients"]
    if kind == "zi":
        L += [f"sx_one <- function(start = NULL, tol = 1e-16, it = 10000) tryCatch(sx_quiet(pscl::zeroinfl({form} | {zform}, data = sx_fd, dist = {r_str('negbin' if nb else 'poisson')}, link = \"logit\",",
              "  control = pscl::zeroinfl.control(reltol = tol, maxit = it, start = start))), error = function(e) NULL)",
              "sx_good <- function(f) !is.null(f) && is.finite(f$loglik); sx_fit <- sx_one(); if (!sx_good(sx_fit)) sx_fit <- NULL",
              "sx_z0 <- list(c(-2, numeric(ncol(sx_Z) - 1)))   # other starting values: few extra zeros, and steep slopes in the zero part",
              "if (ncol(sx_Z) > 1 && length(sx_y) <= 5000) for (k in utils::head(seq_len(ncol(sx_Z) - 1), 5)) for (v in c(-6, 6)) { z <- numeric(ncol(sx_Z)); z[k + 1] <- v; sx_z0 <- c(sx_z0, list(z)) }",
              "sx_c0 <- if (is.null(sx_fit)) unname(sx_start) else unname(sx_fit$coefficients$count); sx_try <- Filter(sx_good, lapply(sx_z0, function(z) sx_one(list(count = sx_c0, zero = z, theta = if (sx_nb) 1), 1e-8, 60)))   # short runs",
              "if (length(sx_try)) { f <- sx_try[[which.max(vapply(sx_try, function(f) f$loglik, 0))]]",
              "  if (is.null(sx_fit) || f$loglik > sx_fit$loglik + 1e-4) { f <- sx_one(list(count = unname(f$coefficients$count), zero = unname(f$coefficients$zero), theta = if (sx_nb) f$theta))",
              "    if (sx_good(f) && (is.null(sx_fit) || f$loglik > sx_fit$loglik + 1e-4)) { if (!is.null(sx_fit)) sx_checks <- c(sx_checks, \"The usual starting values led to a worse solution than others; the best one found is used. The data may not support this model well.\"); sx_fit <- f } } }",
              "if (is.null(sx_fit)) stop(\"Withheld: the engine found no solution.\"); sx_warn <- character()",
              "sx_par <- c(sx_fit$coefficients$count, sx_fit$coefficients$zero, if (sx_nb) log(sx_fit$theta)); sx_H <- sx_fit$optim$hessian"]
    elif kind == "hurdle":
        L += [f"sx_fit <- sx_quiet(pscl::hurdle({form} | {zform}, data = sx_fd, dist = {r_str('negbin' if nb else 'poisson')}, zero.dist = \"binomial\", link = \"logit\",",
              "  control = pscl::hurdle.control(reltol = 1e-16, maxit = 10000, separate = TRUE)))",
              "sx_par <- c(sx_fit$coefficients$count, sx_fit$coefficients$zero, if (sx_nb) log(sx_fit$theta[[\"count\"]]))",
              "sx_a <- ncol(sx_X); sx_b <- ncol(sx_Z); sx_i <- c(seq_len(sx_a), if (sx_nb) sx_a + sx_b + 1); sx_H <- matrix(0, length(sx_par), length(sx_par))",
              "sx_H[sx_i, sx_i] <- sx_fit$optim$count$hessian; sx_H[sx_a + seq_len(sx_b), sx_a + seq_len(sx_b)] <- sx_fit$optim$zero$hessian"]
    else:
        L += ["sx_nll <- function(p) { v <- -sum(sx_rowll(p)); if (is.finite(v)) v else 1e300 }",
              "sx_opt <- stats::optim(c(sx_start, if (sx_nb) 0), sx_nll, function(p) -sx_trunc_grad(p), method = \"BFGS\", control = list(reltol = 1e-15, maxit = 5000))",
              "sx_par <- sx_opt$par",
              "for (i in 1:20) { sx_H <- sx_jac(sx_trunc_grad, sx_par); sx_st <- tryCatch(solve(sx_H, sx_trunc_grad(sx_par)), error = function(e) 0 * sx_par)   # Newton steps",
              "  if (!all(is.finite(sx_st)) || sx_nll(sx_par - sx_st) > sx_nll(sx_par) + 1e-9) break; sx_par <- sx_par - sx_st; if (max(abs(sx_st)) < 1e-11) break }",
              "sx_H <- sx_jac(sx_trunc_grad, sx_par); sx_H <- (sx_H + t(sx_H)) / 2"]
    L += ["sx_np <- length(sx_par); sx_a <- ncol(sx_X); sx_b <- if (is.null(sx_Z)) 0 else ncol(sx_Z); sx_zi <- sx_a + seq_len(sx_b); sx_s <- sx_split(sx_par)",
          "if (sx_nb && (sx_s$th > 1e5)) stop(\"Withheld: the counts vary no more than a Poisson distribution allows, so theta has no finite estimate. Choose the Poisson version of this model.\")",
          "if (sx_nb && (sx_s$th < 1e-4)) stop(\"Withheld: the counts vary far more than a negative binomial distribution allows (theta goes to 0). Look for a few very large counts or a missing predictor; the Poisson version fits such data even worse.\")",
          "if (sx_kind == \"zi\" && max(stats::plogis(sx_s$eta)) < 1e-4) stop(\"Withheld: the data show no extra zeros beyond the count distribution. Use the ordinary Poisson or negative binomial model.\")",
          "sx_V <- tryCatch(solve(-sx_H), error = function(e) NULL); sx_se <- if (is.null(sx_V)) NA else suppressWarnings(sqrt(diag(sx_V)))",
          "sx_J <- sx_jac(sx_rowll, sx_par); sx_LL <- sum(sx_rowll(sx_par))",
          "if (is.null(sx_V) || any(!is.finite(sx_se)) || any(eigen(-sx_H, symmetric = TRUE, only.values = TRUE)$values <= 0) || any(sx_se > 25))",
          "  stop(\"Withheld: the likelihood is flat in at least one direction, so no reliable standard errors exist. The model is too rich for these data: use fewer predictors, above all in the zero part, or a simpler model.\")",
          "if (max(abs(colSums(sx_J)) * sx_se) > 1e-3) stop(\"Withheld: the engine stopped before the maximum of the likelihood.\")",
          *(["if (abs(sx_LL - sx_fit$loglik) > 1e-6 * max(1, abs(sx_LL))) stop(\"Internal check: two calculations of the log-likelihood differ.\")"] if kind != "trunc" else []),
          f"sx_crit <- stats::qnorm(1 - (1 - {conf}) / 2)",
          "sx_A <- diag(sx_np); sx_A[seq_len(sx_a), seq_len(sx_a)] <- sx_tx$A; if (sx_b) sx_A[sx_zi, sx_zi] <- sx_tz$A; sx_rb <- drop(sx_A %*% sx_par); sx_rs <- sqrt(diag(sx_A %*% sx_V %*% t(sx_A)))   # original units",
          "sx_coef <- function(i, nm, ratio) { b <- sx_rb[i]; s <- sx_rs[i]; z <- b / s; lp <- log(2) + stats::pnorm(abs(z), lower.tail = FALSE, log.p = TRUE)",
          "  d <- data.frame(term = nm, B = unname(b), se = unname(s), z = unname(z), p = exp(unname(lp)), log10_p = unname(lp) / log(10), ci_low = unname(b - sx_crit * s), ci_high = unname(b + sx_crit * s))",
          "  k <- nm != \"(Intercept)\"; g <- function(x) ifelse(k, exp(unname(x)), NA_real_); d[[ratio]] <- g(b); d$ratio_ci_low <- g(b - sx_crit * s); d$ratio_ci_high <- g(b + sx_crit * s); d }",
          f"sx_add(\"Count part\", sx_coef(seq_len(sx_a), sx_cx, \"{ratio}\"), notes = " + r_str({
              "zi": "Ratio of the mean counts among those who do not have an extra zero. It is not the ratio of the overall means: see Predicted means.",
              "hurdle": "Ratio of the means of the count distribution before zeros are cut off. It is not the ratio of the overall means, and not exactly the ratio of the "
                        "mean positive counts: see Predicted means.",
              "trunc": "Ratio of the means of the count distribution before zeros are cut off. The ratio of the mean observed counts is a little different: see Predicted means."}[kind]
              + interaction_note(ctx, "ratio")) + ")"]
    if kind != "trunc":
        L.append(f"sx_add({r_str(zero_name)}, sx_coef(sx_zi, sx_cz, \"odds_ratio\"), notes = " + r_str(
            "Odds of an EXTRA zero, that is, a zero that does not come from the count distribution. Above 1: more zeros. The model cannot tell which single zero is an extra one."
            if kind == "zi" else "Odds of ANY event, that is, a count of 1 or more. Above 1: fewer zeros. This direction is opposite to that of a zero-inflated model.") + ")")
    if nb:
        L.append("sx_lt <- sx_par[sx_np]; sx_st <- sx_se[sx_np]; sx_add(\"Dispersion\", data.frame(theta = exp(unname(sx_lt)), log_theta = unname(sx_lt), se_log_theta = unname(sx_st),"
                 " theta_ci_low = exp(unname(sx_lt - sx_crit * sx_st)), theta_ci_high = exp(unname(sx_lt + sx_crit * sx_st))), notes = \"Variance of the count distribution = mean + mean^2 / theta. Small theta: much extra variation.\")")
    L += ["sx_m <- sx_mom(sx_s); sx_pr <- (sx_y - sx_m$mean) / sqrt(sx_m$var); sx_ok <- sum(sx_y > 0)",
          "sx_add(\"Model fit\", data.frame(n = length(sx_y), zeros = sum(sx_y == 0), positive = sx_ok, parameters = sx_np, log_likelihood = sx_LL, AIC = -2 * sx_LL + 2 * sx_np,",
          "  pearson_chi2 = sum(sx_pr^2), df_residual = length(sx_y) - sx_np, pearson_ratio = sum(sx_pr^2) / (length(sx_y) - sx_np)), notes = \"pearson_ratio clearly above 1: more variation than the model allows.\")"]
    what = ("Mean of the counts of 1 or more" if kind == "trunc" else "Overall mean count, zeros included,") + " for one named profile each"
    at = 'paste0(", for a person with an exposure of ", format(signif(sx_me, 6)), " (the median)"), ' if ex else ""
    change = " and can change with the exposure" if ex and kind != "zi" else ""
    note = (f"  notes = paste0({r_str(what)}, {at}" + r_str(f". overall_ratio compares with the first row{change}. Other predictors held at: ")
            + ', sx_held, ". Delta method."))')
    if kind == "trunc":
        L += ["sx_keep <- sx_nb; sx_alt <- function(nb) { sx_nb <<- nb; f <- function(p) { v <- -sum(sx_rowll(p)); if (is.finite(v)) v else 1e300 }",
              "  o <- tryCatch(stats::optim(c(sx_start, if (nb) 0), f, function(p) -sx_trunc_grad(p), method = \"BFGS\", control = list(reltol = 1e-14, maxit = 5000)), error = function(e) NULL)",
              "  sx_nb <<- sx_keep; if (is.null(o)) NA_real_ else -o$value }",
              "sx_cmp <- data.frame(model = c(\"zero-truncated Poisson\", \"zero-truncated NB2\"), chosen = c(!sx_keep, sx_keep), parameters = sx_a + 0:1, log_likelihood = c(sx_alt(FALSE), sx_alt(TRUE)))",
              "sx_cmp$log_likelihood[sx_cmp$chosen] <- sx_LL"]
    else:
        L += [f"sx_g1 <- stats::glm({form}, data = sx_fd, family = stats::poisson(), control = stats::glm.control(epsilon = 1e-11, maxit = 200))",
              f"sx_g2 <- tryCatch(suppressWarnings(MASS::glm.nb({form}, data = sx_fd, control = stats::glm.control(epsilon = 1e-11, maxit = 200))), error = function(e) NULL)",
              "sx_cmp <- data.frame(model = c(\"ordinary Poisson\", \"ordinary NB2\", \"this model\"), chosen = c(FALSE, FALSE, TRUE), parameters = c(sx_a, sx_a + 1, sx_np),",
              "  log_likelihood = c(as.numeric(stats::logLik(sx_g1)), if (is.null(sx_g2)) NA_real_ else as.numeric(stats::logLik(sx_g2)), sx_LL))"]
    L += ["sx_cmp$AIC <- -2 * sx_cmp$log_likelihood + 2 * sx_cmp$parameters",
          "sx_add(\"Models compared\", sx_cmp, notes = \"Same rows, same count predictors, complete likelihoods, so the AIC values can be compared. The program does not choose: think about how zeros arise. "
          "A quasi-Poisson model has no likelihood and no AIC.\")",
          "sx_q9 <- stats::quantile(sx_y, 0.9); sx_hi <- if (sx_q9 <= 30) 0:max(10, ceiling(sx_q9)) else unique(c(0, ceiling(stats::quantile(sx_y[sx_y > 0], seq(0.1, 0.9, 0.1)))))   # upper ends; classes for large counts",
          "sx_K <- max(sx_hi); sx_lo <- c(0, utils::head(sx_hi, -1) + 1); sx_kk <- ifelse(sx_lo == sx_hi, as.character(sx_hi), paste0(sx_lo, \" to \", sx_hi))",
          "sx_ft <- diff(c(0, vapply(sx_hi, function(k) mean(sx_cdf(k, sx_s)), 0))); sx_ob <- diff(c(0, vapply(sx_hi, function(k) mean(sx_y <= k), 0)))",
          "sx_add(\"Observed and fitted counts\", data.frame(count = c(sx_kk, paste0(\">\", sx_K)), observed = c(sx_ob, mean(sx_y > sx_K)), fitted = c(sx_ft, max(0, 1 - sum(sx_ft)))),",
          "  notes = \"Shares of all rows. Look at 0, at 1 and at the tail: a model can hit the zeros and still miss the large counts.\")"]
    L += [*_profiles(ctx, zp),
          f"if (is.factor(sx_d${ctx.aliases('predictors')[0]}) || length(sx_u) <= 5) {{",
          f"  sx_by <- as.character(sx_d${ctx.aliases('predictors')[0]}); sx_lv <- as.character(sx_fx); sx_ex <- exp(sx_off)",
          "  sx_add(\"Raw data by group\", do.call(rbind, lapply(sx_lv, function(l) { k <- sx_by == l; data.frame(group = l, n = sum(k), zeros = sum(sx_y[k] == 0), events = sum(sx_y[k]), exposure = sum(sx_ex[k]), "
          f"rate = sum(sx_y[k]) / sum(sx_ex[k])) }})), notes = {r_str('Before any model. ' + ('exposure and rate are per ' + format(float(ctx.opts['unit']), 'g') + ' units of the exposure variable.' if ex else 'Without an exposure variable, exposure is the number of rows and rate the mean count.'))}) }}",
          f"sx_me <- {'stats::median(sx_d$' + ex[0] + ')' if ex else 'NA_real_'}; {'if (!is.null(sx_nd$' + ex[0] + ')) { sx_nd$' + ex[0] + ' <- sx_me; sx_base$' + ex[0] + ' <- sx_me }   # the zero part may use the exposure' if ex else ''}",
          f"sx_po <- {'log(sx_me / ' + unit + ')' if ex else '0'}",
          f"sx_NX <- stats::model.matrix(~ {rhs}, sx_nd, xlev = lapply(Filter(is.factor, sx_d[all.vars(~ {rhs})]), levels)); sx_NZ <- {'NULL' if kind == 'trunc' else f'stats::model.matrix(~ {zrhs}, sx_nd, xlev = lapply(Filter(is.factor, sx_d[all.vars(~ {zrhs})]), levels))'}",
          "sx_NX <- sx_tx$f(sx_NX); if (!is.null(sx_NZ)) sx_NZ <- sx_tz$f(sx_NZ)",
          "sx_lm <- function(p) log(sx_mom(sx_split(p, sx_NX, sx_NZ, rep(sx_po, nrow(sx_NX))))$mean); sx_lz <- function(p) sx_mom(sx_split(p, sx_NX, sx_NZ, rep(sx_po, nrow(sx_NX))))$zero",
          "sx_e <- sx_lm(sx_par); sx_G <- sx_jac(sx_lm, sx_par); sx_es <- sqrt(rowSums((sx_G %*% sx_V) * sx_G)); sx_z0 <- sx_lz(sx_par); sx_Gz <- sx_jac(sx_lz, sx_par); sx_zs <- sqrt(rowSums((sx_Gz %*% sx_V) * sx_Gz))",
          "sx_D <- sweep(sx_G, 2, sx_G[1, ]); sx_ds <- sqrt(rowSums((sx_D %*% sx_V) * sx_D)); sx_first <- seq_along(sx_e) == 1",
          "sx_held <- if (length(sx_base)) paste(sprintf(\"%s = %s\", sx_names[names(sx_base)], vapply(sx_base, function(v) if (is.factor(v)) as.character(v) else format(signif(v, 6)), \"\")), collapse = \"; \") else \"none\"",
          f"sx_add(\"Predicted means\", data.frame(group = sx_names_p, {'exposure = sx_me, ' if ex else ''}mean = exp(sx_e), mean_ci_low = exp(sx_e - sx_crit * sx_es), mean_ci_high = exp(sx_e + sx_crit * sx_es), probability_of_zero = sx_z0, se_probability = sx_zs,",
          "  overall_ratio = ifelse(sx_first, NA_real_, exp(sx_e - sx_e[1])), overall_ratio_ci_low = ifelse(sx_first, NA_real_, exp(sx_e - sx_e[1] - sx_crit * sx_ds)), overall_ratio_ci_high = ifelse(sx_first, NA_real_, exp(sx_e - sx_e[1] + sx_crit * sx_ds))),",
          note,
          "sx_db <- abs(sx_J %*% sx_V %*% t(sx_A)) / rep(sx_rs, each = nrow(sx_J)); sx_mx <- apply(sx_db, 1, max); sx_o <- utils::head(order(-sx_mx), 10)",
          f"sx_nm <- c(paste(\"count:\", sx_cx), if (sx_b) paste({r_str('zero:' if kind == 'zi' else 'any event:')}, sx_cz), if (sx_nb) \"log(theta)\")",
          "sx_add(\"Influence\", data.frame(row = rownames(sx_d)[sx_o], count = sx_y[sx_o], fitted_mean = unname(sx_m$mean[sx_o]), pearson_residual = unname(sx_pr[sx_o]), term = sx_nm[max.col(sx_db[sx_o, , drop = FALSE], ties.method = \"first\")],",
          "  largest_change_in_se = sx_mx[sx_o]), notes = \"The ten rows that move an estimate most when left out, in standard errors (approximation). Check them; do not delete them for this reason.\")",
          f"if (sx_ok < 10 * {'(sx_a - 1)' if kind != 'trunc' else 'sx_a'}) sx_checks <- c(sx_checks, \"Fewer than 10 rows with a count above 0 per coefficient of the count part: estimates and limits are unstable.\")",
          "if (sum(sx_pr^2) / (length(sx_y) - sx_np) > 1.5) sx_checks <- c(sx_checks, \"The counts vary clearly more than this model allows (pearson_ratio above 1.5). The standard errors are then too small.\")",
          f"grDevices::png({r_str(ctx.plot_paths[0])}, width = 1500, height = 950, res = 170); graphics::par(mar = c(4.2, 4.4, 1, 1), las = 1)",
          "sx_h <- rbind(sx_ob, sx_ft); sx_xx <- graphics::barplot(c(sx_ob, mean(sx_y > sx_K)), names.arg = c(sx_kk, paste0(\">\", sx_K)), col = \"grey80\", border = \"grey60\", ylim = c(0, 1.08 * max(sx_h)), xlab = \"Count\", ylab = \"Share of rows\")",
          "graphics::points(sx_xx, c(sx_ft, max(0, 1 - sum(sx_ft))), pch = 19, col = \"#0072B2\"); graphics::lines(sx_xx, c(sx_ft, max(0, 1 - sum(sx_ft))), col = \"#0072B2\")",
          "graphics::legend(\"topright\", c(\"observed\", \"fitted\"), fill = c(\"grey80\", NA), border = c(\"grey60\", NA), pch = c(NA, 19), lty = c(NA, 1), col = c(NA, \"#0072B2\"), bty = \"n\"); invisible(grDevices::dev.off())",
          "sx_result <- list(tables = sx_tabs, checks = sx_checks, n_used = nrow(sx_d), n_excluded = nrow(dat) - nrow(sx_d))"]
    return "\n".join(L) + "\n"


# ---- registration ---------------------------------------------------------------------------------------------------

_Y = Slot("dependent", "Count (whole numbers of 0 or more)", "continuous")
_X = Slot("predictors", "Predictors of the count part", "any", 1, 10)
_E = Slot("exposure", "Exposure, for example hours (optional)", "continuous", 0, 1, help="Enters once, in the count part, with a fixed coefficient of 1 on the log scale.")
_ID = Slot("id", "Person (optional, checks for repeated rows)", "any", 0, 1, help="Rows without a number are left out, because the program cannot check them.")
_DIST = Option("dist", "Count distribution", "choice", "nb2", [("poisson", "Poisson"), ("nb2", "Negative binomial (NB2), allows extra variation (default)")])
_UNIT = Option("unit", "Rates per this many units of exposure", "float", 1.0, min=1e-9)


def specs() -> list[AnalysisSpec]:
    def spec(key: str, label: str, desc: str, slots: list[Slot], options: list[Option]) -> AnalysisSpec:
        return AnalysisSpec(key, FAMILY, label, desc, [_Y, _X, *slots, _E, _ID], [_DIST, *options, _UNIT, INTERACTIONS, CONF],
                            ["MASS"] if key == "cnt_trunc" else ["pscl", "MASS"], lambda c: _fit(c, key), n_plots=1, missing_data=_MISSING, track_data=True,
                            check=_check(key), preflight=_preflight(key), many_levels_ok=("id",), shared_ok=("zero_predictors", "exposure"), constant_ok=("exposure",))

    return [
        spec("cnt_zi", "Zero-inflated count model", "Counts from two sources of zeros: an extra-zero process and the count distribution itself.",
             [Slot("zero_predictors", "Predictors of an extra zero (optional)", "any", 0, 10)], []),
        spec("cnt_hurdle", "Hurdle count model", "First whether any event happens, then how many events there are.",
             [Slot("zero_predictors", "Predictors of any event (optional)", "any", 0, 10)], []),
        spec("cnt_trunc", "Zero-truncated count model", "Counts that start at 1 because a zero cannot occur in these data.", [],
             [Option("reason", "Why can a zero not occur? (required, kept with the result)", "text", "")]),
    ]


def capabilities() -> dict[str, Any]:
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    spec = {s.key: s for s in specs()}
    common = ("independent rows only: no repeated or clustered counts", "no survey weights and no imputed data", "no robust standard errors")

    def cap(cid: str, key: str, **kw: Any) -> Any:
        return Capability(cid, key, FeatureStatus.IMPLEMENTED_UNVERIFIED, FAMILY, design="independent persons, one row each",
                          roles={s.key: s.kind for s in spec[key].slots}, engine="R pscl" if key != "cnt_trunc" else "R (own likelihood)",
                          packages=tuple(spec[key].packages), alternatives=("two.sided",), operations=_ops(ordinary=True, code=True),
                          sample_policy=_MISSING, contract_id=f"CON-{cid}", inference="Wald z, joint observed information", interval="Wald on the log or logit scale",
                          null_value=1.0, limitations=common, **kw)

    return {"cnt_zi": cap("N01", "cnt_zi", estimator="maximum likelihood, zero-inflated Poisson or NB2",
                          estimand="ratio of mean counts without extra zeros; odds of an extra zero"),
            "cnt_hurdle": cap("N02", "cnt_hurdle", estimator="maximum likelihood, logit and zero-truncated Poisson or NB2",
                              estimand="odds of any event; ratio of the means before truncation"),
            "cnt_trunc": cap("N03", "cnt_trunc", estimator="maximum likelihood, zero-truncated Poisson or NB2", estimand="ratio of the means before truncation")}


TABLES = ("Count part", "Extra-zero part", "Any-event part", "Dispersion", "Model fit", "Models compared", "Observed and fitted counts", "Raw data by group",
          "Predicted means", "Influence")


def typed_body(result: Any, cap: Any, opts: dict[str, Any]) -> dict[str, Any]:
    from ..core.typed_result import TypedResultError, inference_metadata

    have = {t.name: {"columns": list(t.columns), "rows": [list(r) for r in t.rows]} for t in result.tables}
    if "Count part" not in have:
        raise TypedResultError(f"{result.kind}: no stored table 'Count part'")
    return {"inference": inference_metadata(opts.get("conf")), "sample": {"n": result.n_used, "n_excluded": result.values.get("n_excluded", 0), "rule": _MISSING},
            "estimand": {"quantity": cap.estimand, "confidence_level": opts.get("conf"), "distribution": opts.get("dist"), "exposure_unit": opts.get("unit"),
                         "reason_no_zero": opts.get("reason") or None},
            "descriptives": {"counts": {n: have[n] for n in TABLES if n in have}},
            "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]}


def typed_kinds() -> dict[str, Any]:
    from ..core.typed_result import TypedKind

    return {k: TypedKind(typed_body, {"estimand": ("quantity",)}) for k in KEYS}


# ---- texts (counts and diagnostic accuracy) -------------------------------------------------------------------------

def result_lines(result: Any, num: Any, pval: Any, level: str) -> list[str]:
    """The main numbers as short clauses, from the stored tables. num(value, kind) and pval(p, log10_p) format them."""
    def rows(name: str) -> list[dict[str, Any]]:
        t = next((t for t in result.tables if t.name == name), None)
        return [dict(zip(t.columns, r)) for r in t.rows] if t else []

    def iv(e: Any, lo: Any, hi: Any, kind: str) -> str:
        return f"{num(e, kind)} ({level} CI {num(lo, kind)} to {num(hi, kind)})" if lo is not None and hi is not None else f"{num(e, kind)} (no interval)"

    out = []
    if result.kind.startswith("cnt_"):
        for part, word in (("Count part", "count part"), ("Extra-zero part", "odds of an extra zero"), ("Any-event part", "odds of any event")):
            for r in rows(part):
                if r["term"] == "(Intercept)":
                    continue
                col = next(c for c in ("rate_ratio", "count_ratio", "odds_ratio") if c in r)
                out.append(f"{word}, {r['term']}: {col.replace('_', ' ')} {iv(r[col], r['ratio_ci_low'], r['ratio_ci_high'], 'ratio')}, {pval(r['p'], r['log10_p'])}")
        for r in rows("Predicted means"):
            out.append(f"predicted overall mean, {r['group']}: {iv(r['mean'], r['mean_ci_low'], r['mean_ci_high'], 'estimate')}")
        return out
    for r in rows("Test against reference"):
        if r["test"] == "total":
            out.append(f"{num(r['condition_present'], 'count')} people with and {num(r['condition_absent'], 'count')} without the condition")
    for r in rows("Accuracy"):
        out.append(f"{r['measure']}: " + (iv(r["estimate"], r["ci_low"], r["ci_high"], "probability") if r["estimate"] is not None else "undefined"))
    for r in rows("Likelihood ratios"):
        out.append(f"{r['measure']}: " + (iv(r["estimate"], r["ci_low"], r["ci_high"], "ratio") if r["estimate"] is not None else r["remark"]))
    for r in rows("Predictive values at an assumed prevalence"):
        out.append(f"scenario, prevalence {num(r['assumed_prevalence'], 'probability')}: positive predictive value {num(r['positive_predictive_value'], 'probability')}, "
                   f"negative predictive value {num(r['negative_predictive_value'], 'probability')}")
    for r in rows("Area under the curve"):
        out.append(f"{r['curve']}: AUC {iv(r['auc'], r['ci_low'], r['ci_high'], 'probability')}, {num(r['with_condition'], 'count')} people with and "
                   f"{num(r['without_condition'], 'count')} without the condition")
    for r in rows("Comparison"):
        out.append(f"{r['comparison']}: " + (f"difference {iv(r['difference'], r['ci_low'], r['ci_high'], 'estimate')}, z = {num(r['z'], 'stat')}, {pval(r['p'], r['log10_p'])}"
                                             if r["p"] is not None else r["remark"]))
    return out


def short_text(result: Any) -> str:
    """Plain sentences for the result view."""
    from .reporting import fmt_number, fmt_p_text

    lv = f"{float((result.inputs.get('options') or {}).get('conf') or 0.95) * 100:g}%"
    out = result_lines(result, lambda v, _k: fmt_number(v), lambda p, lp: fmt_p_text(p, lp), lv)
    more = f" {len(out) - 8} more lines are in the tables." if len(out) > 8 else ""
    end = (" The two parts answer different questions; the predicted means put them together." if result.kind in ("cnt_zi", "cnt_hurdle") else "")
    if result.kind.startswith("cnt_") and (result.inputs.get("options") or {}).get("interactions", "none") != "none":
        end += " The model contains interactions: the ratio of a single predictor holds only where the other predictors are 0 or at their reference level."
    end += " These are associations in the data, not proof of an effect." if result.kind.startswith("cnt_") else " Accuracy does not show that using the test helps patients."
    return "; ".join(out[:8]) + "." + more + end
