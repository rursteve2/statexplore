# PF127 (workstream F) SIM16 reference: closed-form population values of the within / between DGP, written
# independently of the app (variance algebra of x_ij = mu_i + w_ij, y_ij = bw w_ij + bb mu_i + ...): the pooled slope is
# Cov(x, y) / Var(x) over all observations, the slope of the person means Cov(xbar, ybar) / Var(xbar).
# Usage: Rscript sim16_reference.R <dir>  -> sim16_reference.json
args <- commandArgs(trailingOnly = TRUE); dir <- if (length(args)) args[1] else "."
settings <- list(
  default = list(beta_w = 0.6, beta_b = -0.8, sd_b = 1.5, sd_w = 1.0, obs = 5),
  equal = list(beta_w = 0.5, beta_b = 0.5, sd_b = 1.0, sd_w = 2.0, obs = 3),
  no_between = list(beta_w = 0.6, beta_b = -0.8, sd_b = 0.0, sd_w = 1.0, obs = 5),
  few_obs = list(beta_w = 1.0, beta_b = -1.0, sd_b = 0.5, sd_w = 2.0, obs = 2),
  many_obs = list(beta_w = 1.0, beta_b = -1.0, sd_b = 0.5, sd_w = 2.0, obs = 50),
  cancel = list(beta_w = 1.0, beta_b = -0.25, sd_b = 2.0, sd_w = 1.0, obs = 4))
out <- lapply(settings, function(s) {
  vb <- s$sd_b^2; vw <- s$sd_w^2
  cov_xy <- s$beta_b * vb + s$beta_w * vw; var_x <- vb + vw
  cov_m <- s$beta_b * vb + s$beta_w * vw / s$obs; var_m <- vb + vw / s$obs
  list(params = s, pooled = cov_xy / var_x, between_means = cov_m / var_m, within = s$beta_w,
       contextual = if (vb > 0) s$beta_b - s$beta_w else NULL, reliability_means = vb / var_m)
})
jsonlite::write_json(out, file.path(dir, "sim16_reference.json"), auto_unbox = TRUE, digits = I(17), pretty = TRUE,
                     null = "null")
