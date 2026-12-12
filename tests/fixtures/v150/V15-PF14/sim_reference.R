# V15-PF14 simulation references (Teaching Studio 2.0, SIM01-SIM11): independent analytic values from native R.
# Run: Rscript sim_reference.R > sim_reference.json   (R 4.6.2, base stats only)
r <- list()
# SIM03: two-sample pooled t power (strict two-sided), equal n per group
for (cfg in list(c(n = 20, d = 0.5), c(n = 64, d = 0.5), c(n = 30, d = 0.8), c(n = 10, d = 1))) {
  p <- power.t.test(n = cfg[["n"]], delta = cfg[["d"]], sd = 1, sig.level = 0.05, type = "two.sample",
                    alternative = "two.sided", strict = TRUE)$power
  r[[sprintf("sim03_power_two_n%d_d%g", cfg[["n"]], cfg[["d"]])]] <- p
}
r[["sim03_power_one_sided_n20_d0.5"]] <- power.t.test(n = 20, delta = 0.5, sd = 1, sig.level = 0.05,
  type = "two.sample", alternative = "one.sided")$power
# SIM01: theoretical moments of the populations offered
r[["sim01_lognormal_mean"]] <- exp(0.5); r[["sim01_lognormal_sd"]] <- sqrt((exp(1) - 1) * exp(1))
r[["sim01_uniform_sd"]] <- sqrt(1/12); r[["sim01_t3_sd"]] <- sqrt(3)
# SIM08: cluster-level t test with k clusters per arm -> exact alpha; naive normal approx type I error
deff <- function(m, icc) 1 + (m - 1) * icc
r[["sim08_deff_m20_icc0.05"]] <- deff(20, 0.05)
r[["sim08_naive_typeI_m20_icc0.05"]] <- 2 * pnorm(-qnorm(0.975) / sqrt(deff(20, 0.05)))
# SIM09: FWER unadjusted under independence, m0 = 10
r[["sim09_fwer_unadj_m0_10"]] <- 1 - 0.95^10
# SIM11: TOST power, pooled two-sample t, n = 30 per group, sd 1, margin 0.5, true diff 0, alpha .05
tost_power <- function(n, sd, margin, delta, alpha) {
  df <- 2 * n - 2; se1 <- sd * sqrt(2 / n); tc <- qt(1 - alpha, df)
  f <- function(s) {  # s = sample pooled SD; diff ~ N(delta, se); reject iff |diff -/+ margin| beyond tc*se_hat
    seh <- s * sqrt(2 / n); lo <- -margin + tc * seh; hi <- margin - tc * seh
    pr <- ifelse(hi > lo, pnorm((hi - delta) / se1) - pnorm((lo - delta) / se1), 0)
    dens <- dchisq(df * s^2 / sd^2, df) * 2 * df * s / sd^2
    pr * dens
  }
  integrate(f, 0, Inf, rel.tol = 1e-12)$value
}
r[["sim11_tost_power_n30_m0.5_d0"]] <- tost_power(30, 1, 0.5, 0, 0.05)
r[["sim11_tost_power_n100_m0.5_d0"]] <- tost_power(100, 1, 0.5, 0, 0.05)
r[["sim11_tost_size_n30_m0.5_dm"]] <- tost_power(30, 1, 0.5, 0.5, 0.05)
cat(jsonlite::toJSON(r, digits = I(17), auto_unbox = TRUE, pretty = TRUE))
