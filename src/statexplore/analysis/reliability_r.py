"""R helper library of the v1.6.0 reliability routes (R01-R08); see analysis/reliability.py for the pinned contract.

Every function here is plain base R / stats plus the bundled psych, GPArotation and mvtnorm. The helpers are written into
each generated script (exact reproduction), so a recorded script runs unchanged in a fresh R session.
"""
from __future__ import annotations

REL_R = r"""# ---- StatExplore reliability helpers (v1.6.0, R01-R08) ----
# A refusal: no coefficient is computed; the stable id, the reason and a supported alternative are returned.
sx_rel_refusal <- NULL
sx_rel_refuse <- function(id, detail = "") {
  sx_rel_refusal <<- list(id = id, detail = detail)
  stop(structure(class = c("sx_rel_refusal", "error", "condition"),
                 list(message = paste0("[", id, "] ", detail), call = NULL)))
}
sx_rel_const <- function(x) length(unique(x)) <= 1L
# R01 raw alpha from a numeric matrix (sample covariance; the ratio does not depend on n - 1 vs n)
sx_rel_alpha <- function(X) {
  k <- ncol(X); if (k < 2L || sx_rel_const(rowSums(X))) return(NA_real_)
  S <- stats::cov(X); k / (k - 1) * (1 - sum(diag(S)) / sum(S))
}
# R01 standardized alpha from the mean off-diagonal Pearson r (undefined with a constant item)
sx_rel_alpha_std <- function(X) {
  k <- ncol(X); if (k < 2L || any(apply(X, 2, sx_rel_const))) return(NA_real_)
  R <- stats::cor(X); rbar <- mean(R[upper.tri(R)]); k * rbar / (1 + (k - 1) * rbar)
}
# R05 split-half coefficients for the declared halves (column index vectors a, b)
sx_rel_split <- function(X, a, b) {
  h1 <- rowSums(X[, a, drop = FALSE]); h2 <- rowSums(X[, b, drop = FALSE]); tot <- h1 + h2
  r <- if (sx_rel_const(h1) || sx_rel_const(h2)) NA_real_ else stats::cor(h1, h2)
  sb <- if (is.na(r) || r == -1) NA_real_ else 2 * r / (1 + r)
  fr <- if (sx_rel_const(tot)) NA_real_ else 2 * (1 - (stats::var(h1) + stats::var(h2)) / stats::var(tot))
  c(r = r, spearman_brown = sb, flanagan_rulon = fr)
}
# ---- bootstrap (R08): one L'Ecuyer-CMRG stream from set.seed(seed); replicate b draws sample.int(units, units, TRUE)
sx_rel_index <- function(units, B, seed) {
  old <- RNGkind(); on.exit(RNGkind(old[1], old[2], old[3]), add = TRUE)
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(seed)
  idx <- matrix(0L, B, units)
  for (b in seq_len(B)) idx[b, ] <- sample.int(units, units, replace = TRUE)
  idx
}
# SHA-256 of the index matrix written as text: one replicate per line, comma-separated 1-based indices, "\n" endings
sx_rel_index_sha <- function(idx) {
  tf <- tempfile(fileext = ".txt"); con <- file(tf, "wb")
  writeLines(apply(idx, 1, paste, collapse = ","), con, sep = "\n"); close(con)
  on.exit(unlink(tf), add = TRUE); unname(as.character(tools::sha256sum(tf)))
}
# BCa / percentile interval from replicate values; NA replicates are invalid (counted, never redrawn, excluded)
sx_rel_interval <- function(est, reps, jack, conf, type, max_invalid = 0.05) {
  B <- length(reps); ok <- is.finite(reps); n_bad <- sum(!ok)
  out <- list(estimate = est, ci_low = NA_real_, ci_high = NA_real_, B = B, valid = sum(ok), invalid = n_bad,
              status = "ok", refusal_id = "", reason = "", z0 = NA_real_, acceleration = NA_real_)
  if (!is.finite(est)) { out$status <- "withheld"; out$reason <- "the point estimate is not defined"; return(out) }
  if (n_bad > max_invalid * B) {
    out$status <- "withheld"; out$refusal_id <- "r08.ci.unstable_bootstrap"
    out$reason <- paste0(n_bad, " of ", B, " bootstrap replicates are invalid (more than 5 %)"); return(out) }
  v <- reps[ok]; a2 <- (1 - conf) / 2
  if (type == "percentile") {
    q <- stats::quantile(v, c(a2, 1 - a2), type = 7, names = FALSE)
    out$ci_low <- q[1]; out$ci_high <- q[2]; return(out) }
  p0 <- mean(v < est)
  if (p0 <= 0 || p0 >= 1) { out$status <- "withheld"; out$refusal_id <- "r08.ci.unstable_bootstrap"
    out$reason <- "BCa bias correction undefined: every valid replicate lies on one side of the estimate"; return(out) }
  if (any(!is.finite(jack))) { out$status <- "withheld"; out$refusal_id <- "r08.ci.unstable_bootstrap"
    out$reason <- "BCa acceleration undefined: a jackknife (leave-one-out) estimate is invalid"; return(out) }
  z0 <- stats::qnorm(p0); m <- mean(jack); d <- m - jack
  den <- 6 * sum(d^2)^1.5; acc <- if (den > 0) sum(d^3) / den else 0
  z <- stats::qnorm(c(a2, 1 - a2)); adj <- stats::pnorm(z0 + (z0 + z) / (1 - acc * (z0 + z)))
  if (any(!is.finite(adj))) { out$status <- "withheld"; out$refusal_id <- "r08.ci.unstable_bootstrap"
    out$reason <- "BCa adjusted levels are not finite"; return(out) }
  q <- stats::quantile(v, adj, type = 7, names = FALSE)
  out$ci_low <- q[1]; out$ci_high <- q[2]; out$z0 <- z0; out$acceleration <- acc; out
}
# Respondent (or cluster) bootstrap of a vector-valued statistic `stat(X)`; jackknife on the same units for BCa.
sx_rel_boot <- function(X, stat, B, seed, conf, type, cluster = NULL, keep_index = FALSE) {
  n <- nrow(X); est <- stat(X)
  if (is.null(cluster)) {
    units <- split(seq_len(n), seq_len(n)); unit <- "respondent"
  } else {
    units <- split(seq_len(n), factor(cluster)); unit <- "cluster"
  }
  G <- length(units); idx <- sx_rel_index(G, B, seed)
  reps <- matrix(NA_real_, length(est), B)
  for (b in seq_len(B)) reps[, b] <- stat(X[unlist(units[idx[b, ]], use.names = FALSE), , drop = FALSE])
  jack <- matrix(NA_real_, length(est), G)
  if (type == "bca") for (g in seq_len(G)) jack[, g] <- stat(X[unlist(units[-g], use.names = FALSE), , drop = FALSE])
  ints <- lapply(seq_along(est), function(j) sx_rel_interval(est[j], reps[j, ], jack[j, ], conf, type))
  names(ints) <- names(est)
  list(estimate = est, intervals = ints, reps = reps, unit = unit, n_units = G, B = B, seed = seed,
       rng = "L'Ecuyer-CMRG / Inversion / Rejection; set.seed(seed); replicate b: sample.int(units, units, replace = TRUE)",
       index_sha256 = sx_rel_index_sha(idx), index = if (keep_index) idx else NULL)
}
# ---- R02 one-factor ML (stats::factanal on the correlation matrix), deterministic multistart ----
sx_rel_starts <- function(R, extra = NULL, n_perturb = 9L, seed = 1606L) {
  s1 <- 1 / diag(solve(R))                              # 1 - SMC
  s1 <- pmin(pmax(s1, 0.01), 0.99)
  st <- rbind(s1, extra)
  if (n_perturb > 0) {
    old <- RNGkind(); on.exit(RNGkind(old[1], old[2], old[3]), add = TRUE)
    RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(seed)
    for (s in seq_len(n_perturb)) st <- rbind(st, pmin(pmax(s1 * exp(stats::rnorm(length(s1), 0, 0.3)), 0.01), 0.99))
  }
  unname(st)
}
sx_rel_fa_control <- NULL   # NULL = factanal defaults (a test-only internal option may set opt$maxit)
sx_rel_fa1 <- function(R, n, starts) {
  att <- lapply(seq_len(nrow(starts)), function(s) {
    f <- tryCatch(stats::factanal(covmat = R, factors = 1, n.obs = n, rotation = "none",
                                  start = matrix(starts[s, ], ncol = 1), control = sx_rel_fa_control), error = function(e) e)
    if (inherits(f, "error")) return(list(start = s, converged = FALSE, objective = NA_real_, error = conditionMessage(f)))
    list(start = s, converged = isTRUE(f$converged), objective = unname(f$criteria["objective"]), fit = f, error = "")
  })
  obj <- vapply(att, function(a) if (a$converged) a$objective else Inf, numeric(1))
  best <- if (all(!is.finite(obj))) NA_integer_ else which.min(obj)
  list(attempts = att, best = best)
}
# loadings / uniquenesses in the correlation metric, oriented so that the loadings sum to >= 0
sx_rel_fa1_solution <- function(fit) {
  l <- as.numeric(fit$loadings[, 1]); u <- as.numeric(fit$uniquenesses)
  if (sum(l) < 0) l <- -l
  list(lambda = l, psi = u, heywood = any(u < 0.005 + 1e-4))
}
sx_rel_omega_stats <- function(lam_c, psi_c, S, w = NULL) {   # covariance-metric loadings / uniquenesses
  if (is.null(w)) w <- rep(1, length(lam_c))
  num <- sum(w * lam_c)^2
  c(omega_obs = num / drop(t(w) %*% S %*% w), omega_model = num / (num + sum(w^2 * psi_c)))
}
# omega total of X (observed-denominator and model-implied); NA when not converged or Heywood (bootstrap / deletion)
sx_rel_omega_of <- function(X, starts_extra = NULL, n_perturb = 0L) {
  na <- function(why) structure(c(omega_obs = NA_real_, omega_model = NA_real_), why = why)
  if (ncol(X) < 3L || any(apply(X, 2, sx_rel_const))) return(na("r02.omega.underidentified"))
  R <- stats::cor(X); s <- sqrt(diag(stats::cov(X)))
  ok <- tryCatch({ solve(R); TRUE }, error = function(e) FALSE)
  if (!ok) return(na("r02.omega.underidentified"))
  m <- sx_rel_fa1(R, nrow(X), sx_rel_starts(R, starts_extra, n_perturb))
  if (is.na(m$best)) return(na("r02.omega.nonconvergence"))
  sol <- sx_rel_fa1_solution(m$attempts[[m$best]]$fit)
  if (sol$heywood) return(na("r02.omega.heywood"))
  structure(sx_rel_omega_stats(sol$lambda * s, sol$psi * s^2, stats::cov(X)), why = "")
}
# ---- R06 Green & Yang (2009) categorical omega: bivariate normal orthant probabilities ----
sx_rel_phi2 <- function(a, b, r) {
  if (!is.finite(a) || !is.finite(b)) return(if (a == -Inf || b == -Inf) 0 else stats::pnorm(min(a, b)))
  if (r >= 1) return(stats::pnorm(min(a, b)))
  as.numeric(mvtnorm::pmvnorm(upper = c(a, b), corr = matrix(c(1, r, r, 1), 2),
                              algorithm = mvtnorm::TVPACK(abseps = 1e-14)))
}
# covariance of two category-scored items: x = s_1 + sum_c d_c 1(Z > tau_c); cov = sum_c sum_c' d_c d_c' [Phi2 - Phi Phi]
sx_rel_gy_cov <- function(ta, tb, da, db, r) {
  s <- 0
  for (c1 in seq_along(ta)) for (c2 in seq_along(tb))
    s <- s + da[c1] * db[c2] * (sx_rel_phi2(ta[c1], tb[c2], r) - stats::pnorm(ta[c1]) * stats::pnorm(tb[c2]))
  s
}
sx_rel_green_yang <- function(tau, incr, lambda, rho) {
  k <- length(tau); num <- 0; den <- 0
  for (i in seq_len(k)) for (j in seq_len(k)) {
    num <- num + sx_rel_gy_cov(tau[[i]], tau[[j]], incr[[i]], incr[[j]], lambda[i] * lambda[j])
    den <- den + sx_rel_gy_cov(tau[[i]], tau[[j]], incr[[i]], incr[[j]], if (i == j) 1 else rho[i, j])
  }
  c(green_yang = num / den, true_var = num, total_var = den)
}
"""
