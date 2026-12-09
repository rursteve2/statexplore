"""Multinomial (nnet::multinom) fitting rule, versioned (v1.4.0-beta.3, B2-STAT-D03).

Rule 1 (StatExplore up to v1.4.0-beta.2): `nnet::multinom(maxit = 1000)` with nnet's default relative-improvement stop
(reltol 1e-8), reported as converged whenever nnet's code was 0. With predictors on very different scales that stop
lies far from the maximum likelihood (Beta.2 finding: up to 0.9 standard errors at a scale ratio of 10^4), and the
Type II term tests came from `car::Anova`, whose reduced models use nnet's defaults (maxit 100).

Rule 2 (this version): `sx_multinom()` below.
  1. nnet::multinom with the rule-1 control (its estimate is only the starting point);
  2. Newton-Raphson on the exact baseline-category-logit log-likelihood from there. The log-likelihood is concave and
     Newton's method is affine invariant, so predictor scales do not matter; every step is solved on the
     equilibrated (unit-diagonal) information matrix with an eigen-decomposition (aliased directions are left at
     their nnet values), with step halving so the log-likelihood never decreases;
  3. stationarity check at the final estimate: the Newton decrement lambda = sqrt(g' I^-1 g) (g = score, I = observed
     information). To first order, |c'(B - B_mle)| <= lambda * SE(c'B) for EVERY coefficient and linear combination
     (Cauchy-Schwarz in the I metric), and logLik_max - logLik = lambda^2 / 2. The fit counts as converged only when
     lambda <= MN_TOL (1e-6 standard errors); otherwise the estimate is flagged (never presented as converged) with
     the stable identifier NOT_AT_MLE, and the nnet estimate is kept (e.g. complete separation: no MLE exists).
  The fitted object is a genuine nnet::multinom fit of the original formula at the final coefficients
  (`Wts =` the polished weights, `maxit = 0`), so predictions, the Hessian, deviance, AIC and edf are nnet's own.
Threshold derivation and evidence: docs/v1.4.0-beta.3/WS_D03_NOTES.md.

Historical identity: ordinary results store the exact script they ran (rule 1 for older results); Discovery rows
record their fit rules (`discovery.engine.FIT_RULES`: 4 = multinomial rule 1, 5 = rule 2) and regenerated
Discovery scripts use the recorded rule (`setup_script(fit_rules=...)`); validation records store their scripts.
"""
from __future__ import annotations

MN_RULE = 2                    # current multinomial fitting rule (rule 1 = beta.2 and earlier)
MN_TOL = 1e-6                  # Newton decrement bound (standard-error units) for "converged to the MLE"
NOT_AT_MLE = "multinom.fit.not_at_mle"   # stable identifier of the flag

# R helper text, defined once; injected by the ordinary builder, Model Comparison and Discovery setup scripts.
MULTINOM_R_HELPERS = r"""# ---- StatExplore: multinomial fitting rule 2 (v1.4.0-beta.3, B2-STAT-D03) ----
# nnet::multinom (start), then Newton-Raphson on the exact log-likelihood (affine invariant, so predictor scales do not
# matter), then a stationarity check: Newton decrement lambda = sqrt(g' I^-1 g) <= 1e-6 (standard-error units; bounds
# the distance of every coefficient and linear combination from the maximum). Otherwise flagged, never "converged".
sx_mn_tol <- 1e-6
sx_mn_id <- "multinom.fit.not_at_mle"
sx_mn_state <- function(X, Y, B) {
  eta <- cbind(0, X %*% t(B)); mx <- apply(eta, 1, max)
  lse <- mx + log(rowSums(exp(eta - mx))); P <- exp(eta - lse)
  list(ll = sum(Y * eta) - sum(lse), P = P)
}
sx_mn_step <- function(X, Y, B, st) {
  K1 <- nrow(B); p <- ncol(X); q <- K1 * p
  g <- as.vector(t(crossprod(Y[, -1, drop = FALSE] - st$P[, -1, drop = FALSE], X)))   # category-major, like coef()
  I <- matrix(0, q, q)
  for (k in seq_len(K1)) for (l in seq_len(K1)) {
    w <- st$P[, k + 1] * ((k == l) - st$P[, l + 1])
    I[(k - 1) * p + seq_len(p), (l - 1) * p + seq_len(p)] <- crossprod(X, X * w)
  }
  d <- sqrt(pmax(diag(I), 0)); ok <- d > 0 & is.finite(d)
  s <- numeric(q); se <- rep(NA_real_, q)
  if (any(ok)) {
    A <- I[ok, ok, drop = FALSE] / outer(d[ok], d[ok]); e <- eigen((A + t(A)) / 2, symmetric = TRUE)
    keep <- e$values > max(e$values) * 1e-12                      # aliased directions: left where nnet put them
    V <- e$vectors[, keep, drop = FALSE]; inv <- V %*% (t(V) / e$values[keep])
    s[ok] <- (inv %*% (g[ok] / d[ok])) / d[ok]
    se[ok] <- sqrt(pmax(diag(inv), 0)) / d[ok]
  }
  list(step = s, dec = sqrt(max(sum(g * s), 0)), se = se)
}
sx_mn_polish <- function(m, formula, data, maxit = 50L) {
  out <- list(rule = 2L, nnet_code = as.integer(m$convergence), newton_iter = 0L, decrement = NA_real_,
              max_step_se = NA_real_, converged = FALSE, wts = NULL, reason = "")
  mf <- tryCatch(stats::model.frame(formula, data = data), error = function(e) NULL)
  X <- if (is.null(mf)) NULL else tryCatch(stats::model.matrix(attr(mf, "terms"), mf), error = function(e) NULL)
  K <- length(m$lev)
  if (is.null(X) || nrow(X) != nrow(m$fitted.values) || !identical(colnames(X), m$coefnames) || K < 2 ||
      length(m$wts) != K * (ncol(X) + 1L)) {
    out$reason <- "the design could not be rebuilt for the stationarity check"; return(out)
  }
  y <- factor(as.character(stats::model.response(mf)), levels = m$lev)
  Y <- outer(as.integer(y), seq_len(K), "==") * 1
  W <- matrix(m$wts, nrow = K, byrow = TRUE)
  B <- W[-1, -1, drop = FALSE]
  st <- sx_mn_state(X, Y, B); nt <- sx_mn_step(X, Y, B, st)
  it <- 0L
  while (it < maxit && is.finite(nt$dec) && nt$dec > 1e-3 * sx_mn_tol) {
    t <- 1; moved <- FALSE
    while (t >= 2^-30) {
      B1 <- B + t * matrix(nt$step, nrow = nrow(B), byrow = TRUE); s1 <- sx_mn_state(X, Y, B1)
      # never downhill beyond the rounding of logLik itself (near the maximum the gain lambda^2 / 2 is below it)
      if (is.finite(s1$ll) && s1$ll >= st$ll - 64 * .Machine$double.eps * (1 + abs(st$ll))) {
        B <- B1; st <- s1; moved <- TRUE; break
      }
      t <- t / 2
    }
    it <- it + 1L
    if (!moved) break
    nt <- sx_mn_step(X, Y, B, st)
  }
  out$newton_iter <- it; out$decrement <- nt$dec
  out$max_step_se <- suppressWarnings(max(abs(nt$step) / nt$se, na.rm = TRUE))
  out$converged <- is.finite(nt$dec) && nt$dec <= sx_mn_tol
  if (out$converged && it > 0L) { W[-1, -1] <- B; out$wts <- as.vector(t(W)) }
  if (!out$converged) out$reason <- if (!is.finite(nt$dec)) "the score or information is not finite" else
    sprintf("Newton decrement %.3g > %.0e after %d Newton step(s) (no maximum reached; e.g. separation)", nt$dec,
            sx_mn_tol, it)
  out
}
sx_multinom <- function(formula, data, Hess = FALSE, model = FALSE) {
  formula <- stats::as.formula(formula)
  m <- nnet::multinom(formula, data = data, trace = FALSE, maxit = 1000, Hess = FALSE, model = model)
  st <- sx_mn_polish(m, formula, data)
  if (!is.null(st$wts) || Hess)
    m <- nnet::multinom(formula, data = data, trace = FALSE, maxit = 0L, Wts = if (is.null(st$wts)) m$wts else st$wts,
                        Hess = Hess, model = model)
  m$convergence <- if (st$converged) 0L else 1L           # rule 2: converged = stationary at the maximum
  m$sx_mn <- st[c("rule", "nnet_code", "newton_iter", "decrement", "max_step_se", "converged", "reason")]
  m$call <- match.call()
  m
}
# Covariance = inverse Hessian, inverted on the equilibrated (unit-diagonal) matrix: a raw solve() calls a Hessian
# with predictors 10^8 apart in scale "computationally singular" although it is not; a genuinely singular one still is.
sx_mn_vcov <- function(m) {
  H <- m$Hessian; s <- 1 / sqrt(diag(H))
  if (!all(is.finite(s))) stop("non-positive Hessian diagonal")
  V <- solve(H * outer(s, s)) * outer(s, s); dimnames(V) <- dimnames(H); V
}
sx_mn_flag <- function(m) {
  if (is.null(m$sx_mn) || isTRUE(m$sx_mn$converged)) return("")
  paste0("not converged to the maximum likelihood [", sx_mn_id, "]: ", m$sx_mn$reason)
}
"""

# Type II likelihood-ratio term tests of the ordinary builder (rule 2). car::Anova's definition (each term against the
# model without it and its higher-order relatives, on the fitted design columns), but every reduced model is fitted
# by sx_multinom: car's own reduced refits call nnet::multinom with nnet's defaults (maxit 100, reltol 1e-8) and no
# convergence check.
MULTINOM_TYPE2_R = r"""sx_mn_type2 <- function(fit) {
  tt <- stats::terms(fit); labs <- attr(tt, "term.labels"); fac <- attr(tt, "factors")
  if (!length(labs) || attr(tt, "intercept") != 1L) return(NULL)
  X <- stats::model.matrix(fit); asgn <- attr(X, "assign"); y <- stats::model.response(stats::model.frame(fit))
  K1 <- length(fit$lev) - 1L
  rel <- function(j) setdiff(which(vapply(seq_along(labs), function(k) all(!(fac[, j] & !fac[, k])), TRUE)), j)
  sub <- function(drop) {
    keep <- which(asgn > 0 & !(asgn %in% drop))
    dd <- data.frame(sx_y = y, X[, keep, drop = FALSE], check.names = FALSE)
    names(dd) <- c("sx_y", paste0("sx_c", seq_along(keep)))
    sx_multinom(stats::reformulate(if (length(keep)) names(dd)[-1] else "1", response = "sx_y"), dd)
  }
  out <- lapply(seq_along(labs), function(j) {
    r <- rel(j); m1 <- sub(c(j, r)); m2 <- if (length(r)) sub(r) else fit
    lr <- m1$deviance - m2$deviance; df <- sum(asgn == j) * K1
    data.frame(term = labs[j], LR_chi2 = lr, df = df, p = stats::pchisq(lr, df, lower.tail = FALSE),
               flag = paste(setdiff(c(sx_mn_flag(m1), sx_mn_flag(m2)), ""), collapse = "; "))
  })
  do.call(rbind, out)
}
"""
