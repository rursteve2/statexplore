"""v171/pre (AUD170-002, review F1 to F3): scale-free numerics of the SEM fits (docs/v1.7.1/PRE_NUMERICS_PROTOCOL.md).

lavaan 0.7-4 uses absolute constants that assume variables of about unit scale: the optimizer's parameters, the step of
the numerically differentiated Hessian and the tolerances of the EM algorithm for the saturated model. The first has a
public option (estimators.py: optim.parscale). For the others, and for the reporting cutoffs in the variables' units
(small standard errors, residuals, modification indices), the recorded script defines its own functions and puts them
in place of lavaan's ONLY while `sx_numerics({ ... })` runs, so that every consumer inside lavaan (standard errors,
sandwich, scaled tests, information, modification indices) uses the same Hessian. The data are never rescaled.

`sx_solution(fit)` verifies one fit without reference to units: its distance to the maximum in standard errors.
"""
from __future__ import annotations

from typing import Any

LAVAAN_VERSION = "0.7.4"
MAX_DISTANCE = 1e-3         # standard errors (protocol: Verification of every fit)
MAX_ASYMMETRY = 1e-5
BASELINE_TOL = 1e-6         # relative error of the independence model's chi-square (behind CFI / TLI)

METHOD_TEXT = ("observed information as the Hessian of the log-likelihood, differentiated numerically from lavaan's "
               "analytic gradient with a step proportional to each parameter's own scale (StatExplore function in the "
               "recorded script, in place of lavaan's fixed step); optimizer on standardized parameters; saturated "
               "model of FIML by EM on standardized columns; the data keep their units and no model is fitted on "
               "rescaled data. Each solution is verified to lie at a maximum; that another, higher maximum exists elsewhere "
               "cannot be detected (different starting values are the only check)")

OPEN, CLOSE = "sx_numerics({", "})   # end of sx_numerics: lavaan's own functions are back in place"
HEAD = "# ---- StatExplore: scale-free numerics for lavaan (see the comments; nothing here changes the data) ----"

_R = r'''
sx_num_group_weight <- function(ss) !isTRUE(ss@missing.flag)
sx_num_grad <- function(lavmodel, lavsamplestats, lavdata, lavcache, group_weight, x)
  tryCatch(as.numeric(lavaan:::lav_model_grad(lavmodel = lavmodel,
    glist = lavaan:::lav_model_x2glist(lavmodel = lavmodel, type = "free", x = x), lavsamplestats = lavsamplestats,
    lavdata = lavdata, lavcache = lavcache, type = "free", group_weight = group_weight, ceq_simple = FALSE)),
    error = function(e) rep(NA_real_, length(x)))
# Each parameter's rough unit from the model-implied standard deviations (start of the two passes below)
sx_num_unit <- function(lavmodel, lavsamplestats) {
  s <- rep(1, lavmodel@nx.free)
  sdv <- function(v) { v <- sqrt(abs(as.numeric(v))); v[!is.finite(v) | v == 0] <- 1; v }
  for (b in seq_len(lavmodel@nblocks)) {
    mm <- seq_len(lavmodel@nmat[b]) + cumsum(c(0, lavmodel@nmat))[b]
    M <- lavmodel@GLIST[mm]
    psi <- as.matrix(M$psi); I <- diag(nrow(psi))
    A <- if (is.null(M$beta)) I else tryCatch(solve(I - M$beta), error = function(e) I)
    lv <- A %*% psi %*% t(A)
    sx <- if (is.null(M$gamma)) 1 else sdv(diag(as.matrix(lavsamplestats@cov.x[[b]])))
    ov <- if (is.null(M$lambda)) lv else M$lambda %*% lv %*% t(M$lambda) + (if (is.null(M$theta)) 0 else M$theta)
    sl <- sdv(diag(lv)); so <- sdv(diag(ov))
    unit <- list(lambda = outer(so, 1 / sl), theta = outer(so, so), psi = outer(sl, sl), beta = outer(sl, 1 / sl),
                 nu = matrix(so), alpha = matrix(sl), gamma = outer(sl, 1 / sx))
    for (k in seq_along(mm)) {
      u <- unit[[names(M)[k]]]
      i <- lavmodel@m.free.idx[[mm[k]]]
      if (!is.null(u) && length(i) && max(i) <= length(u)) s[lavmodel@x.free.idx[[mm[k]]]] <- u[i]
    }
  }
  s
}
sx_num_intercepts <- function(lavmodel) unlist(lavmodel@x.free.idx[names(lavmodel@GLIST) %in% c("nu", "alpha")])
# Derivatives of the implied means with every parameter in its unit u; NULL when there is no mean structure to keep
sx_num_dmean <- function(lavmodel, u) {
  at <- sx_num_intercepts(lavmodel)
  if (!lavmodel@meanstructure || lavmodel@categorical || !length(at)) return(NULL)
  D <- tryCatch(lavaan:::lav_model_delta(lavmodel = lavmodel), error = function(e) NULL)
  if (is.null(D)) return(NULL)
  M <- do.call(rbind, lapply(seq_along(D), function(b) D[[b]][seq_len(lavmodel@nvar[b]), , drop = FALSE]))
  M <- M / pmax(apply(abs(sweep(M[, at, drop = FALSE], 2, u[at], "*")), 1, max), 1e-300)
  M <- sweep(M, 2, u, "*")
  if (all(is.finite(M))) M else NULL
}
# Coordinates in which a fit is judged: x = x0 + W z covers exactly the points that satisfy the equalities (J: their
# Jacobian in units u), and every column moves the free intercepts along so that the implied means stay, WITHIN those
# equalities (v1.8.0, PRE-R4-1: item intercepts that are equal across groups cannot move in one group only). V: z of a given
# x - x0. An invertible change of coordinates cannot hide a singularity; when the intercepts themselves are not determined,
# nothing is moved.
sx_num_basis <- function(lavmodel, J, u) {
  Z <- if (nrow(J)) sx_num_null(J) else diag(length(u))
  N <- matrix(0, ncol(Z), ncol(Z)); M <- sx_num_dmean(lavmodel, u)
  if (!is.null(M)) {
    at <- which(colSums(abs(Z[-sx_num_intercepts(lavmodel), , drop = FALSE])) == 0)
    M <- M %*% Z; q <- qr(M[, at, drop = FALSE])
    if (length(at) && length(at) < ncol(Z) && q$rank == length(at)) N[at, -at] <- -qr.coef(q, M[, -at, drop = FALSE])
  }
  E <- diag(ncol(Z))
  list(W = u * (Z %*% (E + N)), V = (E - N) %*% sweep(t(Z), 2, u, "/"))
}
# Directions for the derivatives: column j moves parameter j and, with it, the free intercepts so that the implied means stay
# (else a predictor far from 0 costs its squared mean in digits). Only the intercept rows differ from the identity matrix;
# their entries have 20 bits, so a step along a column is exact in floating point.
sx_num_directions <- function(lavmodel, u) {
  p <- length(u); N <- matrix(0, p, p); at <- sx_num_intercepts(lavmodel); M <- sx_num_dmean(lavmodel, u)
  if (is.null(M)) return(N)
  move <- setdiff(seq_len(p), at); if (!length(move)) return(N)
  # (an intercept that the others make redundant, like a factor's mean beside free item intercepts, stays as it is)
  q <- qr(M[, at, drop = FALSE]); at <- at[q$pivot[seq_len(q$rank)]]; q <- qr(M[, at, drop = FALSE])
  B <- -qr.coef(q, M[, move, drop = FALSE]) * outer(u[at], 1 / u[move])
  k <- 2^(floor(log2(abs(B) + 1e-300)) - 20); B <- round(B / k) * k
  B[abs(B) < 1e-6 * outer(u[at], 1 / u[move])] <- 0
  N[at, move] <- B
  N
}
# Hessian of the discrepancy function: lavaan's five-point formula on its analytic gradient, along the directions above.
# Step = 1e-3 x the parameter's own unit 1 / sqrt(|H_jj|), rounded to a power of two (x + h is then exact in floating point).
sx_num_hessian <- function(lavmodel = NULL, lavsamplestats = NULL, lavdata = NULL, lavoptions = NULL, lavcache = NULL,
                           group_weight = TRUE, ceq_simple = FALSE, h = 1e-06, method = "richardson",
                           asym_action = "warn") {
  if (lavdata@nlevels > 1L || isTRUE(lavmodel@ceq.simple.only)) stop("not a model of this application")
  x <- as.numeric(lavaan:::lav_model_get_parameters(lavmodel = lavmodel))
  p <- length(x)
  u <- sx_num_unit(lavmodel, lavsamplestats)
  N <- sx_num_directions(lavmodel, u)
  g <- function(j, d) { y <- x + d * N[, j]; y[j] <- y[j] + d
    v <- sx_num_grad(lavmodel, lavsamplestats, lavdata, lavcache, group_weight, y); v + as.numeric(crossprod(N, v)) }
  pow2 <- function(z) 2^round(log2(z))
  u <- vapply(seq_len(p), function(j) { d <- max(pow2(1e-4 * u[j]), 8 * pow2(.Machine$double.eps * abs(x[j]) + 1e-300))
    v <- 1 / sqrt(abs((g(j, d)[j] - g(j, -d)[j]) / (2 * d))); if (is.finite(v) && v > 0) v else u[j] }, 0)
  H <- matrix(0, p, p)
  for (j in seq_len(p)) {
    d <- max(pow2(1e-3 * u[j]), 8 * pow2(.Machine$double.eps * abs(x[j]) + 1e-300))
    H[, j] <- (g(j, -2 * d) - 8 * g(j, -d) + 8 * g(j, d) - g(j, 2 * d)) / (12 * d)
  }
  if (!all(is.finite(H))) return(matrix(NA_real_, p, p))
  s <- 1 / sqrt(abs(diag(H))); s[!is.finite(s)] <- 1
  asym <- max(abs(H - t(H)) * outer(s, s))
  H <- (H + t(H)) / 2
  back <- diag(p) - N                                        # inverse of the directions diag(p) + N
  H <- crossprod(back, H %*% back)
  H <- (H + t(H)) / 2
  attr(H, "sx_asymmetry") <- asym
  H
}
# ML moments of the saturated model with missing values: lavaan's EM on standardized columns, mapped back exactly
sx_num_em <- function(y = NULL, mp = NULL, yp = NULL, wt = NULL, ...) {
  y <- as.matrix(y)
  if (!is.null(wt)) return(sx_num_old$lav_mvn_mi_h1_est_moments(y = y, mp = mp, yp = yp, wt = wt, ...))
  m <- colMeans(y, na.rm = TRUE)
  s <- sqrt(colMeans(sweep(y, 2, m)^2, na.rm = TRUE))
  m[!is.finite(m)] <- 0; s[!is.finite(s) | s == 0] <- 1
  z <- sweep(sweep(y, 2, m), 2, s, "/")
  if (is.null(mp)) mp <- lavaan:::lav_data_mi_patterns(y)
  out <- sx_num_old$lav_mvn_mi_h1_est_moments(y = z, mp = mp, yp = NULL, wt = NULL, ...)
  n <- nrow(y) - length(mp$empty.idx)
  list(Sigma = out$Sigma * outer(s, s), Mu = m + s * as.numeric(out$Mu),
       fx = out$fx + 2 * sum(colSums(!is.na(y)) * log(s)) / n)
}
# Variances per group; an item without observed values in a group takes its unit from the groups that observed it
sx_num_var <- function(ss) {
  v <- ss@var
  if (length(unique(lengths(v))) != 1L) return(v)
  m <- do.call(rbind, v); m[!is.finite(m) | m <= 0] <- NA
  fill <- colMeans(m, na.rm = TRUE); fill[!is.finite(fill)] <- 1
  lapply(v, function(x) ifelse(is.finite(x) & x > 0, x, fill))
}
sx_num_parscale <- function(lavmodel = NULL, lavpartable = NULL, lavsamplestats = NULL, ...) {
  if (!is.null(lavsamplestats) && length(unlist(lavsamplestats@var))) lavsamplestats@var <- sx_num_var(lavsamplestats)
  sx_num_old$lav_model_est_parscale(lavmodel = lavmodel, lavpartable = lavpartable, lavsamplestats = lavsamplestats, ...)
}
# Predictors far from 0 make an intercept and the slopes (or the loadings of a factor that is regressed on them) a valley as
# long as the predictor's mean in standard deviations. sx_num_centre() gives the exact map x = f(m) from coordinates in which
# every free intercept is replaced by the variable's mean at the centre of its predictors; all other parameters are the
# model's own. The centre of an observed variable is its mean (one value for all groups), that of a factor follows from its
# own regressions. Only the optimizer uses it: data, model, likelihood and reported parameters are the same.
# `own`: each group's own mean instead of the one value (group means of a predictor far apart; see sx_num_map).
sx_num_centre <- function(p, ss, own = FALSE) {
  ng <- max(p$group); lv <- unique(p$lhs[p$op == "=~"])
  mu <- sx_num_xmean(p, ss)
  if (!own) mu[] <- rep(colSums(mu * unlist(ss@nobs)) / ss@ntotal, each = ng)
  mu[!is.finite(mu)] <- 0
  reg <- which(p$op %in% c("=~", "~") & p$group > 0L)
  to <- ifelse(p$op == "=~", p$rhs, p$lhs); from <- ifelse(p$op == "=~", p$lhs, p$rhs)
  int <- which(p$op == "~1" & p$free > 0L)
  # groups in which a factor has no free intercept come first: the others take its centre from there
  loose <- lapply(seq_len(ng), function(g) intersect(lv, p$lhs[int][p$group[int] == g]))
  function(m) {
    v <- ifelse(is.na(p$ustart), 0, p$ustart); v[p$free > 0L] <- m[p$free[p$free > 0L]]
    first <- list(); x <- m
    for (g in order(lengths(loose))) {
      e <- reg[p$group[reg] == g]; ce <- c(setNames(mu[g, ], colnames(mu)), setNames(rep(0, length(lv)), lv))
      sums <- function(n) vapply(n, function(k) { i <- e[to[e] == k & from[e] %in% names(ce)]; sum(v[i] * ce[from[i]]) }, 0)
      tied <- setdiff(lv, loose[[g]])
      for (k in seq_along(lv)) ce[tied] <- sums(tied)
      for (f in tied) if (is.null(first[[f]])) first[[f]] <- ce[[f]]
      for (f in loose[[g]]) if (!is.null(first[[f]])) ce[[f]] <- first[[f]]
      for (i in int[p$group[int] == g]) { k <- p$lhs[i]
        x[p$free[i]] <- m[p$free[i]] - sums(k) + (if (k %in% loose[[g]]) ce[[k]] else 0) }
    }
    x
  }
}
# Means of the observed predictors (groups x predictors); 0 columns when they are not available
sx_num_xmean <- function(p, ss) {
  ng <- max(p$group); v <- setdiff(unique(p$rhs[p$op == "~"]), unique(p$lhs[p$op == "=~"]))
  nm <- lapply(seq_len(ng), function(g) unlist(lavaan:::lav_pt_vnames(p, "ov", group = g)))
  if (!all(lengths(ss@mean) == lengths(nm))) v <- character(0)
  matrix(vapply(v, function(k) vapply(seq_len(ng), function(g) c(ss@mean[[g]][match(k, nm[[g]])], NA)[1], 0), numeric(ng)),
         ng, dimnames = list(NULL, v))
}
# Does every linear equality keep its form in the coordinates m? (x = f(m) must satisfy it when m does)
sx_num_keeps <- function(m, f, m0, unit) {
  if (!nrow(m@ceq.JAC)) return(TRUE)
  Z <- sx_num_null(sweep(m@ceq.JAC, 2, unit, "*"))
  off <- m@ceq.JAC %*% (f(m0 + unit * as.numeric(Z %*% sin(seq_len(ncol(Z))))) - f(m0))
  all(abs(off) <= 1e-8 * (abs(m@ceq.JAC) %*% unit))
}
# The map for a model: with one centre for all groups a slope and the intercepts still form a valley as long as the distance
# between a predictor's group means. From 10 standard deviations on each group therefore gets its own centre, provided
# that the equality constraints keep their form.
sx_num_map <- function(m, p, ss, x0, unit) {
  mu <- sx_num_xmean(p, ss); nm <- lapply(seq_len(nrow(mu)), function(g) unlist(lavaan:::lav_pt_vnames(p, "ov", group = g)))
  apart <- function(v) { s <- vapply(seq_len(nrow(mu)), function(g) { j <- match(v, nm[[g]]); ss@cov[[g]][j, j] }, 0)
    isTRUE(diff(range(mu[, v])) > 10 * sqrt(min(s))) }
  if (nrow(mu) > 1L && any(vapply(colnames(mu), apart, NA))) {
    f <- sx_num_centre(p, ss, own = TRUE)
    if (m@eq.constraints) {                                  # judged at a point that satisfies the constraints
      Z <- sx_num_null(sweep(m@ceq.JAC, 2, unit, "*")); k0 <- m@eq.constraints.k0
      x0 <- unit * as.numeric(Z %*% crossprod(Z, (x0 - k0) / unit)) + k0
    }
    if (sx_num_keeps(m, f, x0, unit)) return(f)
  }
  sx_num_centre(p, ss)
}
# Affine coordinates for lavaan's optimizer at x0: x = x0 + K z, K = T D Z. T: derivative of the map above (exact, since each
# parameter enters it linearly). D: the parameters' units. Z: orthonormal basis of the linear equality constraints.
sx_num_coordinates <- function(m, f, m0, unit) {
  K <- sx_num_tangent(f, m0, unit)
  if (nrow(m@ceq.JAC)) K <- K %*% sx_num_null(m@ceq.JAC %*% K)
  K
}
# For each parameter the first one that a constraint "a == b" ties it to: tied values are made identical to the last bit
# (their rounding would otherwise enter where lavaan adds them to much smaller parameters).
sx_num_tied <- function(J) {
  id <- seq_len(ncol(J))
  for (i in seq_len(nrow(J))) { k <- which(J[i, ] != 0)
    if (length(k) == 2L && sum(J[i, k]) == 0) { a <- range(id[k]); id[id == a[2]] <- a[1] } }
  id
}
sx_num_tangent <- function(f, m0, unit) {
  n <- length(unit)
  K <- vapply(seq_len(n), function(j) { d <- replace(numeric(n), j, 2^round(log2(unit[j])))
    (f(m0 + d) - f(m0 - d)) / (2 * d[j]) * unit[j] }, numeric(n))
  matrix(K, n)
}
# Orthonormal basis of {z: J z = 0}, block by block: parameters that no constraint connects never share a column (rounding
# would carry digits of a variance of 1e14 into a loading). J must be in the parameters' units (columns multiplied by them):
# entries below 1e-12 of a row count as rounding, which is only true there.
sx_num_null <- function(J) {
  n <- ncol(J); r <- sqrt(rowSums(J^2)); J <- J[r > 0, , drop = FALSE] / r[r > 0]
  J[abs(J) < 1e-12] <- 0
  id <- seq_len(n)
  for (i in seq_len(nrow(J))) { k <- unique(id[J[i, ] != 0]); id[id %in% k] <- min(k) }
  do.call(cbind, lapply(unique(id), function(k) {
    v <- which(id == k); w <- which(rowSums(J[, v, drop = FALSE] != 0) > 0)
    Z <- matrix(0, n, length(v))
    if (!length(w)) { Z[cbind(v, seq_along(v))] <- 1; return(Z) }
    q <- qr(t(J[w, v, drop = FALSE]))
    Z[v, ] <- qr.Q(q, complete = TRUE)
    Z[, setdiff(seq_along(v), seq_len(q$rank)), drop = FALSE]
  }))
}
# Start for a factor regressed on a predictor far from 0, where that map is not linear: the likelihood of the same data and
# model is maximized in the centred coordinates; lavaan's own optimizer then starts there. NULL when it is not needed or when
# the equality constraints do not keep their form in these coordinates.
sx_num_far <- function(m, p, ss, unit, f, m0, objective, gradient) {
  Z <- if (nrow(m@ceq.JAC)) sx_num_null(sweep(m@ceq.JAC, 2, unit, "*")) else diag(length(unit))
  at <- function(z) f(m0 + unit * as.numeric(Z %*% z))
  if (!sx_num_keeps(m, f, m0, unit)) return(NULL)
  jac <- function(z) { y <- m0 + unit * as.numeric(Z %*% z)
    vapply(seq_along(unit), function(j) { d <- replace(numeric(length(unit)), j, 2^round(log2(unit[j])))
      (f(y + d) - f(y - d)) / (2 * d[j]) * unit[j] }, numeric(length(unit))) %*% Z }
  fn <- function(z) { v <- tryCatch(as.numeric(objective(at(z))), error = function(e) Inf); if (is.finite(v)) v else Inf }
  gr <- function(z) as.numeric(crossprod(jac(z), gradient(at(z))))
  o <- try(optim(numeric(ncol(Z)), fn, gr, method = "BFGS", control = list(reltol = 1e-14, abstol = -Inf, maxit = 10000L)),
           silent = TRUE)
  if (inherits(o, "try-error") || !is.finite(o$value)) NULL else m0 + unit * as.numeric(Z %*% o$par)
}
# The independence model behind CFI / TLI is always fitted with nlminb scaled by its starting values, which can stop at a
# wrong point (large means, FIML): with likelihood estimation it uses the optimizer of the model itself. Its only
# constraints are lower bounds of variances, which a likelihood never reaches.
# Is a factor regressed (free slope) on an observed variable whose mean is more than 10 standard deviations from 0?
sx_num_curved <- function(p, ss) {
  lv <- unique(p$lhs[p$op == "=~"])
  i <- which(p$op == "~" & p$free > 0L & p$lhs %in% lv & !p$rhs %in% lv)
  any(vapply(i, function(k) { g <- p$group[k]; j <- match(p$rhs[k], unlist(lavaan:::lav_pt_vnames(p, "ov", group = g)))
    isTRUE(abs(ss@mean[[g]][j]) > 10 * sqrt(ss@cov[[g]][j, j])) }, NA))
}
sx_num_pack <- function(parscale = NULL, lavmodel = NULL)      # those coordinates carry the units: no second scaling
  if (isTRUE(attr(lavmodel@eq.constraints.K, "sx"))) rep(1, ncol(lavmodel@eq.constraints.K)) else
    sx_num_old$lav_model_est_parscale_pack(parscale = parscale, lavmodel = lavmodel)
sx_num_est <- function(lavmodel = NULL, lavpartable = NULL, lavh1 = NULL, lavsamplestats = NULL, lavdata = NULL,
                       lavoptions = NULL, ..., start = "model") {
  if (lavmodel@estimator == "ML" && !lavmodel@categorical && identical(tolower(lavoptions$optim.method), "nlminb") &&
      !any(lavpartable$op %in% c("=~", "~")) && !length(lavmodel@ceq.nonlinear.idx) &&
      (lavmodel@cin.simple.only || !length(c(lavmodel@cin.linear.idx, lavmodel@cin.nonlinear.idx)))) {
    lavoptions$optim.method <- "BFGS"
    lavoptions$control <- list(reltol = 1e-14, abstol = -Inf, maxit = 10000L)
  }
  curved <- FALSE
  if (identical(tolower(lavoptions$optim.method), "bfgs") && identical(lavoptions$optim.parscale, "standardized") &&
      !lavmodel@ceq.simple.only && lavmodel@nx.free > 0L) {
    unit <- 1 / sx_num_parscale(lavmodel = lavmodel, lavpartable = lavpartable, lavsamplestats = lavsamplestats,
                                lavdata = lavdata, lavh1 = lavh1, lavoptions = lavoptions)
    fr <- which(lavpartable$free > 0L)
    var <- lavpartable$op[fr] == "~~" & lavpartable$lhs[fr] == lavpartable$rhs[fr]
    x0 <- as.numeric(lavaan:::lav_model_get_parameters(lavmodel = lavmodel))
    if (!identical(start, "model"))                          # lavaan's second attempt: its simple start, in units
      x0 <- ifelse(lavpartable$op[fr] == "=~", 0.7, ifelse(var, 1, 0)) * unit
    x0 <- ifelse(var & abs(x0 / unit) < 0.01, 0.05 * unit, x0)                             # as lavaan does
    f <- sx_num_map(lavmodel, lavpartable, lavsamplestats, x0, unit)
    if (lavmodel@eq.constraints) {                           # nearest start that satisfies the constraints: first in the
      m0 <- x0 + (x0 - f(x0))                                # centred coordinates (a slope takes its intercept along), then
      A <- lavmodel@ceq.JAC %*% sx_num_tangent(f, m0, unit)  # exactly
      w <- sqrt(rowSums(A^2)); w[w == 0] <- 1; q <- svd(A / w); ok <- q$d > 1e-8 * max(q$d)
      gap <- (lavmodel@ceq.JAC %*% (x0 - lavmodel@eq.constraints.k0)) / w
      x0 <- f(m0 - unit * as.numeric(q$v[, ok, drop = FALSE] %*% (crossprod(q$u[, ok, drop = FALSE], gap) / q$d[ok])))
      Z <- sx_num_null(sweep(lavmodel@ceq.JAC, 2, unit, "*")); k0 <- lavmodel@eq.constraints.k0
      x0 <- unit * as.numeric(Z %*% crossprod(Z, (x0 - k0) / unit)) + k0
    }
    m0 <- x0 + (x0 - f(x0))                                  # f shifts intercepts by an amount that does not depend on them
    if (curved <- sx_num_curved(lavpartable, lavsamplestats)) {
      args <- list(...); state <- function(x) lavaan:::lav_model_set_parameters(lavmodel, x = x)
      far <- sx_num_far(lavmodel, lavpartable, lavsamplestats, unit, f, m0,
        function(x) lavaan:::lav_model_objective(lavmodel = lavmodel, glist = state(x)@GLIST, lavsamplestats = lavsamplestats,
                                                 lavdata = lavdata, lavcache = args$lavcache),
        function(x) sx_num_grad(lavmodel, lavsamplestats, lavdata, args$lavcache, sx_num_group_weight(lavsamplestats), x))
      if (!is.null(far)) { m0 <- far; x0 <- f(m0) }
    }
    tied <- sx_num_tied(lavmodel@ceq.JAC); x0 <- x0[tied]
    lavmodel@eq.constraints.K <- structure(sx_num_coordinates(lavmodel, f, m0, unit)[tied, , drop = FALSE], sx = TRUE)
    lavmodel@eq.constraints.k0 <- x0
    lavmodel@eq.constraints <- TRUE
    lavmodel <- lavaan:::lav_model_set_parameters(lavmodel, x = x0)
    start <- "model"
    lavoptions$optim.parscale <- "none"                      # the coordinates carry the units already
    lavoptions$control$parscale <- rep(1, ncol(lavmodel@eq.constraints.K))
  }
  # A model that is only evaluated at given values (the one behind the robust indices): lavaan passes the values through the
  # constraint basis and back, which mixes units. With the values themselves as origin they come back unchanged.
  if (lavmodel@eq.constraints && identical(tolower(lavoptions$optim.method), "none") && identical(start, "model"))
    lavmodel@eq.constraints.k0 <- as.numeric(lavaan:::lav_model_get_parameters(lavmodel = lavmodel))
  x <- sx_num_old$lav_model_est(lavmodel = lavmodel, lavpartable = lavpartable, lavh1 = lavh1, lavsamplestats = lavsamplestats,
                                lavdata = lavdata, lavoptions = lavoptions, ..., start = start)
  if (curved && isTRUE(attr(x, "converged")))
    x <- sx_num_polish(x, lavmodel, lavsamplestats, lavdata, lavoptions, list(...)$lavcache)
  # after sx_num_constr: the same steps along the equalities, kept only when every limit still holds. v1.8.1 (NUM-7): the search
  # may end a little beside a limit that holds the solution back, and lavaan then lists it as inactive. A limit within 1e-4 of
  # the solution is put on exactly and the steps go along it; one that does not hold the solution back (negative multiplier) is
  # released again
  k <- attr(x, "con.jac")
  if (isTRUE(attr(k, "sx")) && isTRUE(attr(x, "converged"))) {
    u <- sx_num_unit(lavmodel, lavsamplestats); n <- nrow(lavmodel@ceq.JAC)
    B <- sweep(rbind(lavmodel@ceq.JAC, k[attr(k, "cin.idx"), , drop = FALSE]), 2, u, "*"); w <- sqrt(rowSums(B^2)); w[w == 0] <- 1
    B <- B / w; v <- w[-seq_len(n)]; cin <- function(z) as.numeric(lavmodel@cin.function(as.numeric(z))) / v
    on <- which(cin(x) < 1e-4)
    for (i in 0:length(on)) {
      S <- B[c(seq_len(n), n + on), , drop = FALSE]; N <- u * sx_num_null(S); y <- x
      if (!ncol(N)) break                                    # nothing is free to move: the solution stays as it is
      if (length(on)) {
        q <- svd(S); ok <- q$d > 1e-8 * max(q$d)
        y[] <- as.numeric(x) + u * as.numeric(q$v[, ok, drop = FALSE] %*% (crossprod(q$u[, ok, drop = FALSE],
          c(numeric(n), -cin(x)[on])) / q$d[ok]))
      }
      y <- sx_num_polish(y, lavmodel, lavsamplestats, lavdata, lavoptions, list(...)$lavcache, N)
      l <- if (length(on)) qr.coef(qr(t(S)), u * sx_num_grad(lavmodel, lavsamplestats, lavdata, list(...)$lavcache,
        sx_num_group_weight(lavsamplestats), as.numeric(y)))[n + seq_along(on)]
      if (!any(l < 0, na.rm = TRUE)) {
        now <- cin(y); held <- seq_along(now) %in% on
        if (all(is.finite(now)) && all(now[!held] >= 0) && all(abs(now[held]) <= 1e-10)) x <- y
        break
      }
      on <- on[is.na(l) | l >= 0]
    }
  }
  x
}
# Inequalities together with linear equalities (v1.8.0, PRE-R4-3): lavaan holds both by a penalty with an absolute tolerance
# in the units of the constraint as it is written, so coefficients of very different size leave the equality broken. Here
# the search runs on the points that satisfy the equalities exactly (basis Z), and only the inequalities, each divided by the
# length of its gradient, go to lavaan's function. Models without such a linear equality are passed on unchanged.
# (lavaan passes a bound such as `l2 > 0.5` twice, as a limit of the search and in the list of inequalities: the list is enough)
sx_num_listed <- function(x, lower, upper, cin, cin_jac) {
  G <- cin_jac(x); r <- sqrt(rowSums(G^2)); s <- cin(x) / r
  has <- function(j, side, slack) any(abs(side * G[, j] / r - 1) < 1e-6 & abs(s - slack) < 1e-6 * (1 + abs(x[j]) + abs(slack)))
  lo <- which(is.finite(lower)); up <- which(is.finite(upper))
  all(vapply(lo, function(j) has(j, 1, x[j] - lower[j]), NA), vapply(up, function(j) has(j, -1, upper[j] - x[j]), NA))
}
sx_num_constr <- function(start, objective, gradient = NULL, ..., scale = 1, control = list(), lower = -Inf, upper = Inf,
                          ceq = NULL, ceq_jac = NULL, cin = NULL, cin_jac = NULL, control_outer = list()) {
  as_it_is <- function() sx_num_old$nlminb_constr(start = start, objective = objective, gradient = gradient, ..., scale = scale,
    control = control, lower = lower, upper = upper, ceq = ceq, ceq_jac = ceq_jac, cin = cin, cin_jac = cin_jac,
    control_outer = control_outer)
  if (is.null(ceq) || is.null(cin)) return(as_it_is())
  p <- length(start); d <- sin(seq_len(p))                       # (central differences: exact for a linear function)
  J <- matrix(vapply(seq_len(p), function(j) { e <- replace(numeric(p), j, 1)
    (ceq(start + e) - ceq(start - e)) / 2 }, ceq(start)), ncol = p)
  G <- if (is.null(cin_jac)) function(x) numDeriv::jacobian(func = cin, x = x) else cin_jac              # as lavaan does
  if (!nrow(J) || !sx_num_listed(start, rep_len(lower, p), rep_len(upper, p), cin, G) ||
      any(abs(ceq(start + d) - ceq(start) - J %*% d) > 1e-9 * (abs(J) %*% (abs(start) + abs(d))))) return(as_it_is())
  Z <- sx_num_null(J); r <- sqrt(rowSums(J^2)); q <- svd(J / r); ok <- q$d > 1e-8 * max(q$d)
  x0 <- start - as.numeric(q$v[, ok, drop = FALSE] %*% (crossprod(q$u[, ok, drop = FALSE], ceq(start) / r) / q$d[ok]))
  at <- function(z) x0 + as.numeric(Z %*% z)
  k <- sqrt(rowSums((G(x0) %*% Z)^2)); k[k == 0] <- 1
  o <- sx_num_old$nlminb_constr(start = numeric(ncol(Z)), objective = function(z, ...) objective(at(z), ...),
    gradient = function(z, ...) as.numeric(crossprod(Z, gradient(at(z), ...))), ..., control = control,
    cin = function(z, ...) cin(at(z)) / k, cin_jac = function(z, ...) (G(at(z)) %*% Z) / k, control_outer = control_outer)
  o$par <- at(o$par); A <- G(o$par); l <- as.numeric(o$lambda) / k
  jac <- rbind(J, A); n <- nrow(J)
  attr(jac, "inactive.idx") <- n + attr(o$con.jac, "inactive.idx")
  attr(jac, "cin.idx") <- n + seq_len(nrow(A)); attr(jac, "ceq.idx") <- seq_len(n)
  attr(jac, "sx") <- TRUE
  e <- qr.coef(qr(t(J)), gradient(o$par) - as.numeric(crossprod(A, l))); e[is.na(e)] <- 0
  o$con.jac <- jac; o$lambda <- c(e, l)
  o
}
# With a curved map the information matrix at a point that is d standard errors from the maximum is wrong by about d times
# the predictor's mean in standard deviations: one or two Newton steps (kept only while they shorten the distance).
sx_num_polish <- function(x, m, ss, data, opt, cache, K = m@eq.constraints.K) {
  far <- Inf; y <- as.numeric(x)
  gw <- sx_num_group_weight(ss)      # v1.8.0 (FIX180-1): under FIML the groups carry their sizes already; weighting them again
                                     # moved the solution of groups of unequal size that share parameters
  for (i in 1:3) {
    g <- crossprod(K, sx_num_grad(m, ss, data, cache, gw, y))
    H <- crossprod(K, sx_num_hessian(lavaan:::lav_model_set_parameters(m, x = y), ss, data, opt, cache, group_weight = gw) %*% K)
    d <- tryCatch(solve(H, g), error = function(e) NA)
    now <- sum(g * d)
    if (!is.finite(now) || now < 0 || now >= far) break
    x[] <- y; far <- now
    y <- y - as.numeric(K %*% d)
  }
  # v1.8.0 (CR-1): lavaan takes the chi-square from this attribute; it must be the value at the point that is returned
  attr(x, "fx") <- lavaan:::lav_model_objective(lavmodel = m, glist = lavaan:::lav_model_x2glist(m, x = as.numeric(x)),
    lavsamplestats = ss, lavdata = data, lavcache = cache)
  x
}
# Unit of each factor from its marker (fixed first loading), also through higher-order factors; 1 without a marker
sx_num_lv <- function(p, g, sdg) {
  lv <- setdiff(unlist(lavaan:::lav_pt_vnames(p, "lv", group = g)), names(sdg))
  u <- setNames(rep(1, length(lv)), lv)
  for (k in seq_along(lv)) for (f in lv) {
    i <- which(p$op == "=~" & p$lhs == f & p$group == g & p$free == 0L & !is.na(p$ustart) & p$ustart != 0)[1]
    if (!is.na(i)) { m <- p$rhs[i]; u[[f]] <- (if (m %in% names(sdg)) sdg[[m]] else if (m %in% lv) u[[m]] else 1) /
      abs(p$ustart[i]) } }
  u
}
# Starting values. lavaan's own, except that its constants for a latent variance (0.05) and a higher-order loading (1) are
# taken in the variables' units.
# When an item has no observed value in a group (its variance does not exist, and lavaan's code stops): lavaan's "simple"
# ones in the units of the observed items. Predictors keep their sample moments (fixed.x).
sx_num_start <- function(start_method = "default", lavpartable = NULL, lavsamplestats = NULL, ...) {
  v <- if (is.null(lavsamplestats)) NULL else lavsamplestats@var          # NULL: lavaan's own model tables
  if (!length(unlist(v)) || all(is.finite(unlist(v)) & unlist(v) > 0)) {
    s <- sx_num_old$lav_start(start_method = start_method, lavpartable = lavpartable, lavsamplestats = lavsamplestats, ...)
    p <- lavpartable
    if (length(v) && identical(start_method, "default") && !any(p$op == "|") && !is.null(p$group)) for (g in seq_along(v)) {
      nm <- unlist(lavaan:::lav_pt_vnames(p, "ov", group = g))
      if (length(nm) != length(v[[g]])) next
      u <- sx_num_lv(p, g, setNames(sqrt(v[[g]]), nm))
      i <- which(p$group == g & p$op == "~~" & p$lhs == p$rhs & p$lhs %in% names(u) & is.na(p$ustart) & s == 0.05)
      s[i] <- 0.05 * u[p$lhs[i]]^2
      i <- which(p$group == g & p$op == "=~" & p$free > 0L & p$rhs %in% names(u) & is.na(p$ustart) & s == 1)
      s[i] <- u[p$rhs[i]] / u[p$lhs[i]]                      # higher-order loadings: lavaan's 1, in units
    }
    return(s)
  }
  v <- sx_num_var(lavsamplestats)
  p <- lavpartable
  s <- sx_num_old$lav_start(start_method = "simple", lavpartable = p, lavsamplestats = lavsamplestats, ...)
  for (g in seq_along(v)) {
    nm <- unlist(lavaan:::lav_pt_vnames(p, "ov", group = g)); x <- unlist(lavaan:::lav_pt_vnames(p, "ov.x", group = g))
    sdg <- sqrt(v[[g]]); sdg[!is.finite(sdg) | sdg == 0] <- 1; names(sdg) <- nm
    mean_g <- lavsamplestats@mean[[g]]; mean_g[!is.finite(mean_g)] <- 0; names(mean_g) <- nm
    unit <- c(sdg, sx_num_lv(p, g, sdg))
    r <- which(p$group == g & is.na(p$ustart) & p$op %in% c("=~", "~~", "~1"))
    for (i in r) { a <- unit[[p$lhs[i]]]; b <- if (nzchar(p$rhs[i])) unit[[p$rhs[i]]] else 1
      s[i] <- switch(p$op[i], "=~" = s[i] * b / a, "~~" = s[i] * a * b / 2, if (p$lhs[i] %in% nm) mean_g[[p$lhs[i]]] else 0) }
    for (i in which(p$group == g & p$exo == 1L & p$op %in% c("~~", "~1")))
      s[i] <- if (p$op[i] == "~1") lavsamplestats@mean.x[[g]][match(p$lhs[i], x)] else
        as.matrix(lavsamplestats@cov.x[[g]])[match(p$lhs[i], x), match(p$rhs[i], x)]
  }
  s
}
# lavaan's reporting functions blank or distort small and large values with cutoffs in the variables' units. The same
# comparisons, relative to each value's own scale; everything else in these functions is lavaan's. Every expression must
# occur exactly as often as stated, otherwise the script stops.
sx_num_replace <- function(f, ...) {
  for (e in list(...)) {
    n <- 0L
    walk <- function(x) {
      if (identical(x, e[[1]])) { n <<- n + 1L; return(e[[2]]) }
      if (is.call(x)) for (i in seq_along(x)) if (is.call(x[[i]])) x[[i]] <- walk(x[[i]])
      x }
    body(f) <- walk(body(f))
    if (n != e[[3]]) stop("lavaan's source differs from the version this script was written for", call. = FALSE)
  }
  f
}
sx_num_scale <- function(object, type, b, a) {       # unit of a raw residual (covariance or mean) of block b
  if (!type %in% c("raw", "normalized", "standardized", "standardized.mplus")) return(1 + 0 * a)
  s <- sqrt(as.numeric(object@SampleStats@var[[b]]))
  if (is.matrix(a) && all(dim(a) == length(s))) outer(s, s) else if (length(a) == length(s)) s else 1 + 0 * a
}
# lavaan makes a covariance matrix positive definite by a ridge that it judges and sizes in raw units: with different units
# it changed the predictors' variances in the independence model (wrong CFI / TLI). Same rule on the correlation matrix.
sx_num_force_pd <- function(s, ...) {
  d <- sqrt(abs(diag(as.matrix(s)))); d[!is.finite(d) | d == 0] <- 1
  sx_num_old$lav_mat_sym_force_pd(s / outer(d, d), ...) * outer(d, d)
}
# Lower limit of a standard error that is not numerical noise: lavaan's 1.5e-8, in the parameter's own unit
sx_num_floor <- function(object, tab) {
  u <- sx_num_unit(object@Model, object@SampleStats)
  out <- rep(1e-300, length(tab$se)); i <- which(tab$free > 0L)
  out[i] <- sqrt(.Machine$double.eps) * u[tab$free[i]]
  out
}
# Derivatives of the standardized solution (delta method): five-point differences in each parameter's own unit
sx_num_jacobian <- function(func, x, h = .Machine$double.eps, ..., fallback_simple = TRUE) {
  o <- list(...)$lavobject
  if (is.null(o)) return(sx_num_old$lav_func_jacobian_complex(func = func, x = x, h = h, ...,
                                                              fallback_simple = fallback_simple))
  u <- sx_num_unit(o@Model, o@SampleStats)
  vapply(seq_along(x), function(j) {
    d <- 2^round(log2(1e-3 * u[j])); g <- function(k) { y <- x; y[j] <- y[j] + k * d; as.numeric(func(y, ...)) }
    (g(-2) - 8 * g(-1) + 8 * g(1) - g(2)) / (12 * d) }, numeric(length(func(x, ...))))
}
sx_num_old <- mget(c("lav_model_hessian", "lav_mvn_mi_h1_est_moments", "lav_func_jacobian_complex", "lav_mat_sym_force_pd",
  "lav_mat_sym_inverse", "lav_start", "lav_model_est",
  "lav_model_est_parscale", "lav_model_est_parscale_pack",
  "lavParameterEstimates",
  "lav_test_net_implied", "lav_test_net_refit", "nlminb_constr",
  "lav_model_info_augment_invert", "lav_model_h1_acov", "lav_residuals", "lav_residuals_rescale", "modindices"), envir = asNamespace("lavaan"))
sx_num_new <- local({
  u <- bquote(.(sx_num_scale)(object, type, b, a_1))
  se <- list(quote(tmp_list$se < sqrt(.Machine$double.eps)), bquote(tmp_list$se < .(sx_num_floor)(object, tmp_list)), 2L)
  zero <- function(k) eval(substitute(list(quote(abs(x[[K]]) < 1e-05), quote(x[[K]] == 0), 1L), list(K = k)))
  list(lav_model_hessian = sx_num_hessian, lav_mvn_mi_h1_est_moments = sx_num_em, lav_start = sx_num_start,
    lav_mat_sym_force_pd = sx_num_force_pd,
    lav_mat_sym_inverse = sx_num_replace(sx_num_old$lav_mat_sym_inverse,       # inverse of a covariance matrix: always
      list(quote((max(d_pre)/min(d_pre)) > 1e+06), quote(TRUE), 1L),           # in standard-deviation units, not only
      list(quote(d_pre < .Machine$double.eps), quote(d_pre == 0), 1L)),        # when they differ by 1e6
    lav_model_est = sx_num_est,
    lav_model_est_parscale = sx_num_parscale, lav_model_est_parscale_pack = sx_num_pack, lav_func_jacobian_complex = sx_num_jacobian,
    lavParameterEstimates = sx_num_replace(sx_num_old$lavParameterEstimates, se),
    nlminb_constr = sx_num_constr,
    # nesting check (v1.8.0, PRE-R4-2): lavaan judges the implied covariance matrix in raw units (too different units look
    # singular) and refits with its default optimizer; here the correlation matrix, and the settings of the model itself
    lav_test_net_implied = sx_num_replace(sx_num_old$lav_test_net_implied, list(quote(implied$cov[[g]]),
      quote({ s <- as.matrix(implied$cov[[g]]); d <- sqrt(abs(diag(s))); s / outer(d, d) }), 1L)),
    lav_test_net_refit = sx_num_replace(sx_num_old$lav_test_net_refit, list(quote(do.call(lavaan, args)),
      quote(do.call(lavaan, c(args, if (!categorical) m1@Options[c("optim.method", "optim.parscale", "control",
        "rescale.data", "check.vcov")]))), 1L)),
    lav_model_info_augment_invert = sx_num_replace(sx_num_old$lav_model_info_augment_invert,     # always in units u_j
      list(quote(precondition <- (max(d_pre)/min(d_pre)) > 1e+06), quote(precondition <- TRUE), 1L),
      list(quote(d_pre < .Machine$double.eps), quote(d_pre == 0), 1L)),
    lav_model_h1_acov = sx_num_replace(sx_num_old$lav_model_h1_acov,
      list(quote(abs(diag_i1) > sqrt(.Machine$double.eps) * max(abs(diag_i1))), quote(abs(diag_i1) > 0), 1L)),
    lav_residuals = sx_num_replace(sx_num_old$lav_residuals,
      list(quote(abs(a_1) < 1e-05), bquote(abs(a_1) < 1e-05 * .(u)), 1L),
      list(quote(abs(a_1) < 1e-04), bquote(abs(a_1) < 1e-04 * .(u)), 1L),
      list(quote(b_1[near_zero_idx] <- 1), bquote(b_1[near_zero_idx] <- .(u)[near_zero_idx]), 2L)),
    lav_residuals_rescale = sx_num_replace(sx_num_old$lav_residuals_rescale, zero("cov"), zero("res.cov"),
      zero("res.int"), zero("mean")),
    modindices = sx_num_replace(sx_num_old$modindices,
      list(quote(v_diag < .Machine$double.eps^(1/3)), quote(v_diag < .Machine$double.eps^(1/3) * diag(i11)), 1L),
      list(quote(denom < .Machine$double.eps^(1/3)),
           quote(denom < .Machine$double.eps^(1/3) * diag(b_meat)[extra_idx]), 1L),
      list(quote(abs(d) < 1e-15), quote(d == 0), 1L),
      list(quote(abs(epc) < sqrt(.Machine$double.eps)), quote(epc == 0), 1L)))
})
# Evaluates `expr` with these functions in place of lavaan's and restores lavaan's functions on exit
sx_numerics <- function(expr) {
  if (utils::packageVersion("lavaan") != "@VERSION@")
    stop("this script was recorded with lavaan @VERSION@ and uses functions of that version", call. = FALSE)
  ns <- asNamespace("lavaan")
  put <- function(f) for (n in names(f)) {
    unlockBinding(n, ns); assign(n, f[[n]], envir = ns); lockBinding(n, ns) }
  before <- mget(names(sx_num_old), envir = ns)
  on.exit(put(before))
  put(sx_num_new)
  force(expr)
}
# Constraints at x with every parameter in unit u: Jacobian of the equalities, Jacobian and slack of the inequalities
# (rows of length 1, slack >= 0 = satisfied). lavaan's own list of inactive inequalities is not used: with an equality in
# the same model it calls an inequality on its bound inactive.
sx_num_constraints <- function(m, x, u) {
  jac <- function(f) { k <- length(f(x)); if (!k) return(matrix(0, 0L, length(x)))
    matrix(vapply(seq_along(x), function(j) { d <- 2^round(log2(1e-4 * u[j])); y <- z <- x; y[j] <- x[j] + d; z[j] <- x[j] - d
      (f(y) - f(z)) / (2 * d) * u[j] }, numeric(k)), k) }
  has <- function(f) is.function(f) && !is.null(body(f))
  unitrow <- function(J) { r <- sqrt(rowSums(J^2)); r[r == 0] <- 1; list(J = J / r, r = r) }
  eq <- if (length(m@ceq.nonlinear.idx)) jac(function(y) as.numeric(m@ceq.function(y))) else sweep(m@ceq.JAC, 2, u, "*")
  if (!has(m@cin.function)) return(list(eq = unitrow(eq)$J, ineq = matrix(0, 0L, length(x)), slack = numeric(0)))
  f <- function(y) as.numeric(m@cin.function(y))
  q <- unitrow(jac(f))
  list(eq = unitrow(eq)$J, ineq = q$J, slack = f(x) / q$r)
}
# Distance of a fit from the maximum of its likelihood, in standard errors: sqrt(n g' H^-1 g) on the tangent space of
# the constraints, in each parameter's own unit. `H`: another fit's Hessian (bootstrap draws). On an active inequality the
# gradient points into the bound by definition: it is left out when its sign says that the bound holds the solution back,
# and counts when it points away from the bound (then the bound is not the reason why the optimizer stopped).
# A distance of 0 means A maximum: that another, higher maximum exists elsewhere is not detected.
sx_solution <- function(fit, H = NULL) {
  m <- fit@Model; ss <- fit@SampleStats
  gw <- sx_num_group_weight(ss)
  x <- as.numeric(lavaan:::lav_model_get_parameters(lavmodel = m))
  if (length(x) == 0L) return(list(distance = 0, min_eigen = 1, asymmetry = 0, n = ss@ntotal,
                                  unit = numeric(0)))
  g <- sx_num_grad(m, ss, fit@Data, fit@Cache, gw, x)
  if (is.null(H)) H <- sx_num_hessian(m, ss, fit@Data, fit@Options, fit@Cache, group_weight = gw)
  n <- if (m@estimator == "ML") ss@ntotal else ss@ntotal - ss@ngroups
  un <- sx_num_unit(m, ss); B <- sx_num_basis(m, sx_num_constraints(m, x, un)$eq, un)
  bad <- list(distance = NA_real_, min_eigen = NA_real_, asymmetry = NA_real_, n = n, unit = rep(1, ncol(B$W)), basis = B)
  if (!all(is.finite(g)) || !all(is.finite(H))) return(bad)
  u <- 1 / sqrt(abs(diag(H))); u[!is.finite(u)] <- 1
  r <- g * u
  k <- sx_num_constraints(m, x, u)
  s <- k$slack * sqrt(n)                                     # distance to each bound in standard errors
  on <- which(s <= @LIMIT@)
  repeat {
    J <- rbind(k$eq, k$ineq[on, , drop = FALSE])
    if (!length(on)) break
    push <- qr.coef(qr(t(J)), r)[nrow(k$eq) + seq_along(on)] * sqrt(n); push[is.na(push)] <- 0
    if (min(push) >= -@LIMIT@) break
    on <- on[-which.min(push)]
  }
  off <- max(0, abs(s[on]), -s)                              # not on, or beyond, a bound
  if (nrow(m@ceq.JAC) && !length(m@ceq.nonlinear.idx) && length(m@ceq.rhs) == nrow(m@ceq.JAC)) {        # linear equalities that do not hold
    v <- abs(as.numeric(m@ceq.JAC %*% x) - m@ceq.rhs) / pmax(sqrt(rowSums(sweep(m@ceq.JAC, 2, u, "*")^2)), 1e-300)
    off <- max(off, v * sqrt(n))
  }
  # the rest in coordinates that keep the implied means: a predictor far from 0 would look like missing curvature
  A <- crossprod(B$W, H %*% B$W); um <- 1 / sqrt(abs(diag(A))); um[!is.finite(um)] <- 1
  A <- A * outer(um, um); r <- as.numeric(crossprod(B$W, g)) * um
  J <- sweep(k$ineq[on, , drop = FALSE], 2, u, "/") %*% sweep(B$W, 2, um, "*")
  if (!length(r)) return(list(distance = off, min_eigen = 1, asymmetry = 0, n = n, unit = um, basis = B))
  if (nrow(J) > 0L) {
    q <- qr(t(J / sqrt(rowSums(J^2))))
    Z <- qr.Q(q, complete = TRUE)[, setdiff(seq_along(r), seq_len(q$rank)), drop = FALSE]
    A <- crossprod(Z, A %*% Z); r <- crossprod(Z, r)
  }
  ev <- eigen((A + t(A)) / 2, symmetric = TRUE)
  top <- max(abs(ev$values)); k <- min(ev$values) / top
  w <- as.numeric(crossprod(ev$vectors, r)); flat <- ev$values <= 1e-8 * top
  # directions without curvature (a parameter combination the data do not determine) enter with their gradient only
  list(distance = max(off, sqrt(n * sum(w^2 / ifelse(flat, top, ev$values)))), min_eigen = k,
       asymmetry = if (is.null(attr(H, "sx_asymmetry"))) NA_real_ else attr(H, "sx_asymmetry"), n = n,
       unit = um / sqrt(n), basis = B)
}
'''


# lavaan's advice about variances of very different size: without effect on this method (it stays in the record's warnings)
_UNIT_WARNINGS = ("some observed variances are (at least) a factor", "some observed variances are larger than")


def drop_unit_warnings(result: Any) -> None:
    """Right after the R run: lavaan's unit warnings are not shown, and alone they do not make a result a WARNING."""
    from ...core.schema import Status

    flat = lambda m: " ".join(m.split())  # noqa: E731
    kept = [m for m in result.messages if not any(u in flat(m) for u in _UNIT_WARNINGS)]
    if len(kept) != len(result.messages) and not kept and result.status is Status.WARNING:
        result.status = Status.OK
    result.messages = kept


def helpers_r() -> str:
    """The R functions (one text; defining it twice in a script changes nothing)."""
    return HEAD + _R.replace("@VERSION@", LAVAAN_VERSION).replace("@LIMIT@", f"{MAX_DISTANCE:g}").rstrip("\n") + "\n# ---- end of numerics ----\n"


def verdict(s: Any) -> dict[str, Any] | None:
    """Judgment of one sx_solution() payload; None when the payload is absent (results before v1.7.1)."""
    if not isinstance(s, dict):
        return None
    num = lambda k: float(s[k]) if isinstance(s.get(k), (int, float)) else None  # noqa: E731
    d, k, a = num("distance"), num("min_eigen"), num("asymmetry")
    ok = d is not None and d <= MAX_DISTANCE
    why = "" if ok else ("the gradient or the Hessian could not be computed at the reported point" if d is None else
                         f"the reported point is {d:.3g} standard errors away from a maximum (limit {MAX_DISTANCE:g})")
    base = num("baseline_distance")
    chi = num("baseline_chisq")            # the chi-square of a point `base` standard errors away is base^2 too large
    return {"baseline_ok": s.get("baseline") is not True or (base is not None and chi is not None and
                                                             base ** 2 <= BASELINE_TOL * max(1.0, chi)),
            "stationary": ok, "distance_se": d, "min_eigenvalue_ratio": k, "asymmetry": a,
            "accurate_hessian": a is not None and a <= MAX_ASYMMETRY, "reason": why, "limit_se": MAX_DISTANCE}
