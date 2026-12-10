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
     the stable identifier NOT_AT_MLE, and the nnet estimate is kept;
  4. separation check (BETA3-AUD-02): under complete or quasi-complete separation no MLE exists, the log-likelihood
     rises to a supremum and lambda ALSO tends to 0 while coefficients diverge, so step 3 alone cannot see it. A
     linear program (Konis 2007, the program detectseparation solves for binary outcomes, here on the multinomial's
     augmented rows) decides whenever the fit is not stationary, the information has collapsed in some direction
     relative to the information at B = 0 (flatness <= 1e-8; a separated fit with lambda <= 1e-6 has
     flatness <= 2e-12 K) or the last Newton step dropped a direction. A separated fit is flagged with SEPARATION,
     never converged, and the nnet estimate is kept (what beta.2 showed, now flagged). BETA3-RA-01 / RA-02: the
     solver's answer is re-verified - "separated" only for a returned point on the box whose certificate holds when
     re-checked in double precision, "not separated" only for an optimum at the origin while no attempt returned a
     point on the box (BETA3-RB-01: a later origin after a box point is a contradiction, not an answer); anything else
     (solver noise, a failed solve, a contradiction) is re-solved with other solver settings. If it stays inconclusive, a stationary full-rank fit is
     still converged when the information bound (flatness > 2 K lambda^2, with margins; exact for every separated
     design) proves that the maximum exists; otherwise the fit is not presented as converged (NOT_AT_MLE, with the
     reason). Guard (BETA3-RB-01): a fit whose information has collapsed to the rounding level in some direction
     (flatness <= 1e-15: probabilities saturated, coefficients diverging) is never converged.
  Two observed categories (BETA3-AUD-01): nnet then fits one logistic output and stores only that row of weights;
  the rule handles it (the K = 2 multinomial MLE equals the binary logistic MLE).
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
SEPARATION = "multinom.fit.separation"   # stable identifier: no finite MLE (complete / quasi-complete separation)
MN_FLAT_TOL = 1e-8             # flatness screen for the separation check (see step 4)

# R helper text, defined once; injected by the ordinary builder, Model Comparison and Discovery setup scripts.
MULTINOM_R_HELPERS = r"""# ---- StatExplore: multinomial fitting rule 2 (v1.4.0-beta.3, B2-STAT-D03) ----
# nnet::multinom (start), then Newton-Raphson on the exact log-likelihood (affine invariant, so predictor scales do not
# matter), then a stationarity check: Newton decrement lambda = sqrt(g' I^-1 g) <= 1e-6 (standard-error units; bounds
# the distance of every coefficient and linear combination from the maximum). Otherwise flagged, never "converged".
# Separation (no finite maximum; the decrement tends to 0 there too) is decided by a linear program whose answer is
# re-verified (BETA3-RA-01 / RA-02), and flagged.
sx_mn_tol <- 1e-6
sx_mn_id <- "multinom.fit.not_at_mle"
sx_mn_sep_id <- "multinom.fit.separation"
sx_mn_flat_tol <- 1e-8
sx_mn_state <- function(X, Y, B) {
  eta <- cbind(0, X %*% t(B)); mx <- apply(eta, 1, max)
  lse <- mx + log(rowSums(exp(eta - mx))); P <- exp(eta - lse)
  list(ll = sum(Y * eta) - sum(lse), P = P)
}
sx_mn_info <- function(X, P) {     # observed information of the baseline-category logit, category-major blocks
  K1 <- ncol(P) - 1L; p <- ncol(X); I <- matrix(0, K1 * p, K1 * p)
  for (k in seq_len(K1)) for (l in seq_len(K1)) {
    w <- P[, k + 1] * ((k == l) - P[, l + 1])
    I[(k - 1) * p + seq_len(p), (l - 1) * p + seq_len(p)] <- crossprod(X, X * w)
  }
  I
}
sx_mn_step <- function(X, Y, B, st) {
  q <- nrow(B) * ncol(X)
  g <- as.vector(t(crossprod(Y[, -1, drop = FALSE] - st$P[, -1, drop = FALSE], X)))   # category-major, like coef()
  I <- sx_mn_info(X, st$P)
  d <- sqrt(pmax(diag(I), 0)); ok <- d > 0 & is.finite(d)
  s <- numeric(q); se <- rep(NA_real_, q); keep <- logical()
  if (any(ok)) {
    A <- I[ok, ok, drop = FALSE] / outer(d[ok], d[ok]); e <- eigen((A + t(A)) / 2, symmetric = TRUE)
    keep <- e$values > max(e$values) * 1e-12                      # aliased directions: left where nnet put them
    V <- e$vectors[, keep, drop = FALSE]; inv <- V %*% (t(V) / e$values[keep])
    s[ok] <- (inv %*% (g[ok] / d[ok])) / d[ok]
    se[ok] <- sqrt(pmax(diag(inv), 0)) / d[ok]
  }
  list(step = s, dec = sqrt(max(sum(g * s), 0)), se = se, rank = sum(keep))
}
# ---- BETA3-AUD-02: separation (no finite maximum) ----
# Orthonormal basis (times sqrt(n)) of the column space of X, from the SVD of the CENTRED (when X has an intercept)
# and scaled columns: offsets and scales cancel, so a direction the equilibrated Newton step cannot resolve (a
# predictor 1e6 SD away from zero) is still seen here; exactly aliased columns are dropped. A multinomial direction
# D with x_i'D_k = U[i, ] c_k for every category is then the coefficient vector c (category-major, (K - 1) r).
sx_mn_basis <- function(X) {
  n <- nrow(X); const <- apply(X, 2, function(v) all(v == v[1])); Xs <- X
  if (any(const & X[1, ] != 0) && any(!const)) Xs[, !const] <- sweep(X[, !const, drop = FALSE], 2, colMeans(X[, !const, drop = FALSE]))
  sc <- sqrt(colSums(Xs^2)); Xs <- Xs[, sc > 0, drop = FALSE] / rep(sc[sc > 0], each = n)
  if (!ncol(Xs)) return(matrix(0, n, 0L))
  sv <- svd(Xs); r <- sum(sv$d > sv$d[1] * 1e-9)
  sv$u[, seq_len(r), drop = FALSE] * sqrt(n)
}
# Flatness: smallest eigenvalue of the information at the estimate relative to the information at B = 0 (equal
# category probabilities; in the basis U it is n C (x) I_r with C = (I - J / K) / K). Affine invariant. Along a
# separating direction v the log-likelihood is increasing with v'I v <= max(delta) * (v'g) and
# v'I0 v >= max(delta)^2 / (2K), so a decrement lambda bounds the flatness by 2 K lambda^2: at lambda <= 1e-6 a
# separated fit has flatness <= 2e-12 K, far below the screen 1e-8, unless the Newton step itself dropped a direction
# (then the decrement does not cover it, and the rank comparison triggers the check instead).
sx_mn_flatness <- function(U, P) {
  K1 <- ncol(P) - 1L; r <- ncol(U)
  if (!r) return(NA_real_)
  e <- eigen((diag(K1) - 1 / (K1 + 1)) / (K1 + 1), symmetric = TRUE)
  L <- kronecker(e$vectors %*% (t(e$vectors) / sqrt(e$values)), diag(r))
  G <- L %*% (sx_mn_info(U, P) / nrow(U)) %*% L
  min(eigen((G + t(G)) / 2, symmetric = TRUE, only.values = TRUE)$values)
}
# Existence of the MLE (Albert & Anderson 1984): no finite maximum iff a direction D (reference block 0) has
# x_i'(D_{y_i} - D_k) >= 0 for every row i and category k != y_i, strictly for one (complete or quasi-complete
# separation). Decided by the separation linear program of Konis (2007) - the program detectseparation solves for
# binary outcomes - on the augmented rows z_ik = (e_{y_i} - e_k) (x) U[i, ] in the orthonormal basis: maximise
# sum(Z c) subject to Z c >= 0, -1 <= c <= 1. c = 0 is optimal iff the MLE exists; otherwise every optimum is a
# non-zero point ON THE BOX (max|c| = 1: scaling a feasible c up raises the objective). Solved with lpSolveAPI directly
# (detectseparation's ROI route builds the same program but is ~50x slower on n (K - 1) rows).
# BETA3-RA-01 / RA-02: the solver's answer is never taken at face value.
#  - "separated" only with a VERIFIED certificate: the returned c lies on the box (max|c| >= 1 - 1e-6) and, re-checked
#    here in double precision at c / max|c|, every row has z_ik.c >= -1e-9 * sum|z_ik| (rounding allowance: 1e-9 of
#    the largest value the row can take) and some row z_ik.c >= 0.5 / K. A genuine certificate always passes the last
#    test: U'U = n I and, for every category a, sum_k (e_a - e_k)(e_a - e_k)' with the reference coordinate removed
#    has smallest eigenvalue >= lambda_K (1, 0.382, 0.268, 0.209, 0.172 for K = 2..6; about 1/K), so
#    Z'Z >= n lambda_K I and, for max|c| = 1, max_i |z_i.c| >= ||Z c|| / sqrt(n (K - 1)) >= sqrt(lambda_K / (K - 1)),
#    which is >= 1 / K (computed for K = 2..100); with every z_i.c >= -1e-9 sum|z_i| that maximum is a positive row.
#    Solver noise (lpSolve returned max|c| ~ 5e-8, max(Zc) ~ 2e-7 on a fit with a finite MLE) is not on the box.
#  - "not separated" when the solver reports an optimum at the origin (max|c| <= 1e-3: never a separated optimum),
#    but only while no earlier attempt returned a point on the box (BETA3-RB-01): a box point is a candidate direction,
#    and an origin returned after it is inconclusive (contradicting answers), never "not separated".
#  - anything else (status != 0, e.g. "infeasible" although c = 0 is feasible; a point between the origin and the box;
#    a vertex that fails the re-check) is inconclusive: the program is re-solved without scaling by primal simplex,
#    then with steepest-edge pricing, then by primal simplex (each fixed a status-2 / status-3 failure on audit data
#    that the others did not). If every attempt is inconclusive the reason is returned (the caller decides; see
#    sx_mn_polish).
# Returns TRUE / FALSE, or the reason the check could not be completed.
sx_mn_separated <- function(U, yi, K) {
  r <- ncol(U)
  if (!r) return(FALSE)
  if (!requireNamespace("lpSolveAPI", quietly = TRUE)) return("the separation check failed: lpSolveAPI is not available")
  Z <- NULL
  for (a in seq_len(K)) for (k in seq_len(K)[-a]) {
    i <- which(yi == a); if (!length(i)) next
    z <- matrix(0, length(i), (K - 1L) * r)
    if (a > 1L) z[, (a - 2L) * r + seq_len(r)] <- U[i, , drop = FALSE]
    if (k > 1L) z[, (k - 2L) * r + seq_len(r)] <- -U[i, , drop = FALSE]
    Z <- rbind(Z, z)
  }
  tol <- 1e-9 * rowSums(abs(Z))
  why <- character(); box <- FALSE   # BETA3-RB-01: some attempt returned a point on the box (a candidate direction)
  for (ctl in list(list(), list(scaling = "none", simplextype = c("primal", "primal")), list(pivoting = "steepestedge"),
                   list(simplextype = c("primal", "primal")))) {
    v <- tryCatch({
      lp <- lpSolveAPI::make.lp(nrow(Z), ncol(Z))
      for (j in seq_len(ncol(Z))) lpSolveAPI::set.column(lp, j, Z[, j])
      lpSolveAPI::set.objfn(lp, colSums(Z)); lpSolveAPI::set.constr.type(lp, rep(">=", nrow(Z)))
      lpSolveAPI::set.rhs(lp, numeric(nrow(Z)))
      lpSolveAPI::set.bounds(lp, lower = rep(-1, ncol(Z)), upper = rep(1, ncol(Z)))
      do.call(lpSolveAPI::lp.control, c(list(lp, sense = "max"), ctl))
      code <- solve(lp)
      if (code != 0L) stop("linear program status ", code)
      cc <- lpSolveAPI::get.variables(lp); m <- max(abs(cc))
      if (!is.finite(m)) stop("non-finite solution")
      if (m <= 1e-3) {
        if (box) stop("the origin was returned after another attempt returned a point on the box") else FALSE
      } else if (m < 1 - 1e-6) stop(sprintf("optimum neither at the origin nor on the box (max|c| = %.3g)", m)) else {
        box <- TRUE
        zc <- as.vector(Z %*% (cc / m))
        if (all(zc >= -tol) && max(zc) >= 0.5 / K) TRUE else stop("the returned vertex is not a separating direction")
      }
    }, error = function(e) conditionMessage(e))
    if (is.logical(v)) return(v)
    why <- c(why, v)
  }
  paste("the separation check failed:", paste(unique(why), collapse = "; "))
}
# BETA3-RA-01 / RA-02: when the linear program stays inconclusive, separation can still be EXCLUDED analytically at a
# stationary fit. Along any separating direction v (delta_ik = z_ik.v >= 0): v'g = sum_i E_p[delta] >= 0,
# v'I v = sum_i Var_p(delta) <= max(delta) v'g, and Cauchy-Schwarz in the I metric gives v'g <= lambda sqrt(v'I v),
# so v'I v <= max(delta)^2 lambda^2; v'I0 v >= max(delta)^2 / (2K). Hence a separated design has
# flatness <= 2 K lambda^2 at EVERY estimate with full-rank information (exact, not first-order). A flatness above
# that bound (with a factor 100, lambda at least 1e-8 for the rounding of the score, and at least 1e-12 for the
# rounding of the eigenvalue) proves that the MLE exists, so a stationary fit is at it.
# BETA3-RB-01 guard: information that has collapsed to the rounding level in some direction of the orthonormal basis
# (flatness <= sx_mn_flat_zero, a few machine epsilons of the information at B = 0) means the fitted probabilities are
# saturated along that direction - coefficients exploding there. At a finite maximum the information is positive
# definite, the decrement certifies nothing along such a direction and the bound above cannot clear it, so the fit is
# never presented as converged (a verified separation certificate still names it SEPARATION).
sx_mn_flat_zero <- 1e-15
sx_mn_sep_excluded <- function(flat, dec, K) is.finite(flat) && is.finite(dec) && flat > max(1e-12, 200 * K * max(dec, 1e-8)^2)
sx_mn_polish <- function(m, formula, data, maxit = 50L) {
  out <- list(rule = 2L, nnet_code = as.integer(m$convergence), newton_iter = 0L, decrement = NA_real_,
              max_step_se = NA_real_, flatness = NA_real_, separation = NA, converged = FALSE, wts = NULL,
              id = sx_mn_id, reason = "")
  mf <- tryCatch(stats::model.frame(formula, data = data), error = function(e) NULL)
  X <- if (is.null(mf)) NULL else tryCatch(stats::model.matrix(attr(mf, "terms"), mf), error = function(e) NULL)
  K <- length(m$lev)
  # nnet's weights: one row per category (bias, coefficients), the reference row 0; with two categories nnet fits a
  # single logistic output, so only the second category's row is stored (BETA3-AUD-01)
  if (is.null(X) || nrow(X) != nrow(m$fitted.values) || !identical(colnames(X), m$coefnames) || K < 2 ||
      length(m$wts) != (if (K == 2L) 1L else K) * (ncol(X) + 1L)) {
    out$reason <- "the design could not be rebuilt for the stationarity check"; return(out)
  }
  y <- factor(as.character(stats::model.response(mf)), levels = m$lev)
  Y <- outer(as.integer(y), seq_len(K), "==") * 1
  W <- if (K == 2L) rbind(0, m$wts) else matrix(m$wts, nrow = K, byrow = TRUE)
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
  # BETA3-AUD-02: along a separating direction the likelihood rises to a supremum, so the decrement also tends to 0
  # while coefficients diverge. The linear-programming check (sx_mn_separated: re-verified answer) decides whenever the
  # fit is not stationary, the information has collapsed in some direction (flatness <= 1e-8) or the last Newton step
  # dropped a direction.
  U <- tryCatch(sx_mn_basis(X), error = function(e) NULL)
  out$flatness <- if (is.null(U)) NA_real_ else tryCatch(sx_mn_flatness(U, st$P), error = function(e) NA_real_)
  if (is.null(U) || !out$converged || !is.finite(out$flatness) || out$flatness <= sx_mn_flat_tol ||
      nt$rank < (K - 1L) * ncol(U)) {
    out$separation <- if (is.null(U)) "the separation check failed: no basis of the design" else
      sx_mn_separated(U, as.integer(y), K)
    # BETA3-RA-02: an inconclusive program does not undo a stationary fit when the information bound excludes
    # separation (full rank only: the decrement must cover every direction)
    if (!is.logical(out$separation) && out$converged && nt$rank == (K - 1L) * ncol(U) &&
        sx_mn_sep_excluded(out$flatness, nt$dec, K)) out$separation <- FALSE
    if (isTRUE(out$separation)) {
      out$converged <- FALSE; out$id <- sx_mn_sep_id
      out$reason <- paste0("no finite maximum likelihood estimate exists: the predictors completely or ",
                           "quasi-completely separate the outcome categories (verified linear-programming certificate), so the ",
                           "likelihood keeps rising as coefficients grow without bound")
    } else if (!isFALSE(out$separation)) {         # the check itself failed: never presented as converged
      if (out$converged) out$reason <- "a separation check was required (the information collapsed or a direction was dropped)"
      out$converged <- FALSE; sep_err <- out$separation; out$separation <- NA
    }
  }
  if (out$converged && isTRUE(out$flatness <= sx_mn_flat_zero)) {   # BETA3-RB-01 guard (see sx_mn_flat_zero)
    out$converged <- FALSE
    out$reason <- sprintf(paste0("the information has collapsed to the rounding level in some direction (flatness %.3g): ",
                                 "coefficients diverge along it and neither the separation check nor the information ",
                                 "bound proves that a maximum exists"), out$flatness)
  }
  if (out$converged && it > 0L) { W[-1, -1] <- B; out$wts <- if (K == 2L) as.vector(W[2, ]) else as.vector(t(W)) }
  if (!out$converged && !nzchar(out$reason)) out$reason <- if (!is.finite(nt$dec))
    "the score or information is not finite" else
    sprintf("Newton decrement %.3g > %.0e after %d Newton step(s) (no maximum reached)", nt$dec, sx_mn_tol, it)
  if (exists("sep_err", inherits = FALSE)) out$reason <- paste0(out$reason, "; ", sep_err)
  if (out$converged) out$id <- ""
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
  m$sx_mn <- st[c("rule", "nnet_code", "newton_iter", "decrement", "max_step_se", "flatness", "separation", "converged",
                  "id", "reason")]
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
  paste0("not converged to the maximum likelihood [", if (is.null(m$sx_mn$id)) sx_mn_id else m$sx_mn$id, "]: ",
         m$sx_mn$reason)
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
