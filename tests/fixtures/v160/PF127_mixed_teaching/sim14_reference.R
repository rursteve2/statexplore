# PF127 (v1.6.0, workstream E): closed-form population values of SIM14 (random intercept / slope trajectories) for the
# predeclared settings below, written independently of teaching_library/sim_mixed.py from the model
#   y_ij = beta1 t_j + b0_i + b1_i t_j + e_ij,  Var(b0) = tau0^2, Var(b1) = tau1^2, Cov = rho tau0 tau1, Var(e) = sigma^2
# by building G and the design Z_t = (1, t) explicitly: Var(y_t) = Z_t G Z_t' + sigma^2, Cov(y_s, y_t) = Z_s G Z_t',
# t* = argmin of Z_t G Z_t' (closed form -G12 / G22). Output: sim14_reference.json (17 significant digits).
# Run (R 4.6.2): Rscript sim14_reference.R <this folder> <repo>/r/library   (jsonlite only)
args <- commandArgs(trailingOnly = TRUE); setwd(args[1]); .libPaths(c(args[2], .libPaths()))
S <- list(
  default = list(tau0 = 1, tau1 = 0.3, rho = 0, sigma = 0.5, occasions = 5, origin = "first"),
  fan_in_out = list(tau0 = 1, tau1 = 0.3, rho = -0.6, sigma = 0.5, occasions = 5, origin = "first"),
  fan_in = list(tau0 = 1.2, tau1 = 0.2, rho = -0.9, sigma = 0.7, occasions = 6, origin = "first"),
  corr_plus1 = list(tau0 = 1, tau1 = 0.3, rho = 1, sigma = 0.5, occasions = 5, origin = "first"),
  corr_minus1_centre = list(tau0 = 0.8, tau1 = 0.4, rho = -1, sigma = 1, occasions = 7, origin = "centre"),
  zero_slope = list(tau0 = 1, tau1 = 0, rho = 0.5, sigma = 0.5, occasions = 5, origin = "first"),
  zero_intercept = list(tau0 = 0, tau1 = 0.5, rho = 0.3, sigma = 0.4, occasions = 4, origin = "first"),
  centre_pos = list(tau0 = 1, tau1 = 0.3, rho = 0.5, sigma = 0.5, occasions = 5, origin = "centre"),
  one_occasion = list(tau0 = 1, tau1 = 0.3, rho = 0.2, sigma = 0.5, occasions = 1, origin = "first"))
out <- list()
for (nm in names(S)) { s <- S[[nm]]
  t <- 0:(s$occasions - 1); if (s$origin == "centre") t <- t - mean(t)
  G <- matrix(c(s$tau0^2, s$rho * s$tau0 * s$tau1, s$rho * s$tau0 * s$tau1, s$tau1^2), 2)
  Z <- cbind(1, t); B <- Z %*% G %*% t(Z)
  v <- diag(B) + s$sigma^2
  r <- list(params = s, t = I(t), var = I(v), vpc = I(diag(B) / v))
  if (length(t) > 1) r$cov_first_last <- B[1, length(t)]
  r$t_min <- if (G[2, 2] > 0) -G[1, 2] / G[2, 2] else NULL
  out[[nm]] <- r }
writeLines(jsonlite::toJSON(out, digits = I(17), auto_unbox = TRUE, pretty = TRUE, null = "null"), "sim14_reference.json")
