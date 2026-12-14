# PF107 / PF108 Monte Carlo calibration of the reliability intervals (R08), PREDECLARED before the run.
# Uses the application's own helper code (analysis/reliability_r.py REL_R, written to a file by the runner) on datasets
# drawn from known covariance matrices, and compares with the known population values.
#
# DGP: congeneric one-factor, lambda = (.8, .7, .6, .7, .5, .6), psi = 1 - lambda^2, k = 6, multivariate normal.
#   population alpha = k/(k-1) (1 - tr(Sigma) / 1'Sigma 1); population omega = (sum lambda)^2 / 1'Sigma 1.
# Parts (argument 2):
#   alpha    n in {100, 300}; R = 2000 datasets; BCa and percentile B = 2000; Feldt; point bias of alpha
#   omega    n in {100, 300}; R = 500 datasets, B = 1000 (REDUCED from the contract's R = 2000 / B = 2000 for run time:
#            ~4 s per dataset; declared in WS_REL_NOTES before the run); BCa of omega (observed denominator)
#   cluster  G = 30 clusters x 10 respondents, item-level cluster random effects (ICC 0.2 on every item, independent
#            across items), R = 1000, B = 1000; cluster bootstrap BCa of alpha; target = alpha of the marginal
#            covariance (Sigma_within + Sigma_between); the respondent bootstrap is run on the same data as a contrast
# Predeclared criteria (CONTRACTS 0.1, MC tier): coverage |c - 0.95| <= 3 sqrt(.95 * .05 / R); point bias of alpha
# |mean - theta| <= 3 MCSE and <= 0.01; one check between 3 and 4 MCSE = REVIEW_REQUIRED; beyond 4 MCSE or two failing
# checks in one route = FAIL. No rerun with another seed.
# Run: Rscript mc_calibration.R <helpers.R> <part> <out.json> [seed]
args <- commandArgs(trailingOnly = TRUE)
source(args[1]); part <- args[2]; out_file <- args[3]; seed0 <- if (length(args) > 3) as.integer(args[4]) else 160107L
lam <- c(.8, .7, .6, .7, .5, .6); k <- 6L
Sigma <- tcrossprod(lam) + diag(1 - lam^2)
alpha_pop <- k / (k - 1) * (1 - sum(diag(Sigma)) / sum(Sigma))
omega_pop <- sum(lam)^2 / sum(Sigma)
draw <- function(n) sweep(matrix(stats::rnorm(n * k), n), 2, sqrt(1 - lam^2), `*`) + outer(stats::rnorm(n), lam)
crit <- function(R) 3 * sqrt(.95 * .05 / R)
res <- list(part = part, seed = seed0, alpha_pop = alpha_pop, omega_pop = omega_pop)
cover <- function(lo, hi, th) mean(lo <= th & th <= hi, na.rm = TRUE)
if (part == "alpha") {
  for (n in c(100L, 300L)) {
    R <- 2000L; est <- bl <- bh <- pl <- ph <- fl <- fh <- numeric(R)
    for (r in seq_len(R)) {
      RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(seed0 + 10000L * n + r); X <- draw(n)
      a <- sx_rel_alpha(X); est[r] <- a
      b <- sx_rel_boot(X, function(Z) c(a = sx_rel_alpha(Z)), B = 2000L, seed = r, conf = .95, type = "bca")
      bl[r] <- b$intervals$a$ci_low; bh[r] <- b$intervals$a$ci_high
      v <- b$reps[1, ]; q <- stats::quantile(v, c(.025, .975), type = 7, names = FALSE); pl[r] <- q[1]; ph[r] <- q[2]
      fl[r] <- 1 - (1 - a) * stats::qf(.975, n - 1, (n - 1) * (k - 1)); fh[r] <- 1 - (1 - a) * stats::qf(.025, n - 1, (n - 1) * (k - 1))
    }
    res[[paste0("n", n)]] <- list(R = R, B = 2000L, mean_alpha = mean(est), mcse_mean = stats::sd(est) / sqrt(R),
      bias = mean(est) - alpha_pop, cover_bca = cover(bl, bh, alpha_pop), cover_percentile = cover(pl, ph, alpha_pop),
      cover_feldt = cover(fl, fh, alpha_pop), withheld_bca = sum(is.na(bl)), crit = crit(R))
  }
} else if (part == "omega") {
  for (n in c(100L, 300L)) {
    R <- 500L; est <- lo <- hi <- numeric(R); inv <- integer(R)
    for (r in seq_len(R)) {
      RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(seed0 + 20000L * n + r); X <- draw(n)
      R0 <- stats::cor(X); m <- sx_rel_fa1(R0, n, sx_rel_starts(R0)); sol <- sx_rel_fa1_solution(m$attempts[[m$best]]$fit)
      st <- function(Z) sx_rel_omega_of(Z, starts_extra = rbind(sol$psi))["omega_obs"]
      b <- sx_rel_boot(X, st, B = 1000L, seed = r, conf = .95, type = "bca")
      est[r] <- b$estimate[1]; lo[r] <- b$intervals[[1]]$ci_low; hi[r] <- b$intervals[[1]]$ci_high
      inv[r] <- b$intervals[[1]]$invalid
    }
    res[[paste0("n", n)]] <- list(R = R, B = 1000L, mean_omega = mean(est, na.rm = TRUE),
      mcse_mean = stats::sd(est, na.rm = TRUE) / sqrt(R), bias = mean(est, na.rm = TRUE) - omega_pop,
      cover_bca = cover(lo, hi, omega_pop), withheld = sum(is.na(lo)), invalid_replicates = sum(inv), crit = crit(R))
  }
} else if (part == "cluster") {
  G <- 30L; m <- 10L; icc <- .2; R <- 1000L
  Sb <- diag(k) * icc; Sw <- Sigma * (1 - icc)                     # marginal covariance = Sigma (diag 1)
  Sig_m <- Sb + Sw; alpha_m <- k / (k - 1) * (1 - sum(diag(Sig_m)) / sum(Sig_m))
  cl <- cb <- rl <- rb <- numeric(R)
  for (r in seq_len(R)) {
    RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(seed0 + 30000L + r)
    U <- matrix(stats::rnorm(G * k, 0, sqrt(icc)), G); id <- rep(seq_len(G), each = m)
    W <- sweep(matrix(stats::rnorm(G * m * k), G * m), 2, sqrt((1 - lam^2) * (1 - icc)), `*`) + outer(stats::rnorm(G * m, 0, sqrt(1 - icc)), lam)
    X <- W + U[id, ]
    b <- sx_rel_boot(X, function(Z) c(a = sx_rel_alpha(Z)), B = 1000L, seed = r, conf = .95, type = "bca", cluster = id)
    cl[r] <- b$intervals$a$ci_low; cb[r] <- b$intervals$a$ci_high
    b2 <- sx_rel_boot(X, function(Z) c(a = sx_rel_alpha(Z)), B = 1000L, seed = r, conf = .95, type = "bca")
    rl[r] <- b2$intervals$a$ci_low; rb[r] <- b2$intervals$a$ci_high
  }
  res$cluster <- list(R = R, B = 1000L, G = G, m = m, icc = icc, alpha_marginal = alpha_m,
    cover_cluster_bca = cover(cl, cb, alpha_m), cover_respondent_bca_contrast = cover(rl, rb, alpha_m),
    withheld = sum(is.na(cl)), crit = crit(R))
}
writeLines(jsonlite::toJSON(res, auto_unbox = TRUE, digits = I(17), pretty = TRUE), out_file)
