# PF113 addendum (append-only): MC Type I calibration of the boundary LRT rule used by L11 (`chibar`):
# p = 0.5 * P(chi2_1 > T), T = 2 (logLik_large - logLik_small), REML, one scalar variance component on the boundary.
# Null DGP: y = 1 + 0.5 x + u_g + e, 30 groups x 6 obs, u ~ N(0, 0.6^2), e ~ N(0, 1); the tested component is a
# second crossed factor h (10 levels) whose true variance is 0. R = 2000, alpha = 0.05, seed 113003 (L'Ecuyer-CMRG).
# Also records the ordinary chi-square(1) rule on the same replicates (expected conservative: the refused rule).
# Rscript calibration_chibar.R <out json>
out <- commandArgs(TRUE)[1]
RNGkind("L'Ecuyer-CMRG"); set.seed(113003)
R <- 2000L; p_cb <- p_naive <- rep(NA_real_, R); fail <- 0L
for (r in seq_len(R)) {
  g <- factor(rep(1:30, each = 6)); h <- factor(sample(1:10, 180, TRUE)); x <- stats::rnorm(180)
  y <- 1 + 0.5 * x + stats::rnorm(30, 0, 0.6)[g] + stats::rnorm(180)
  d <- data.frame(y, x, g, h)
  f0 <- tryCatch(lme4::lmer(y ~ x + (1 | g), data = d, REML = TRUE), error = function(e) NULL)
  f1 <- tryCatch(lme4::lmer(y ~ x + (1 | g) + (1 | h), data = d, REML = TRUE), error = function(e) NULL)
  if (is.null(f0) || is.null(f1)) { fail <- fail + 1L; next }
  T <- max(0, 2 * (as.numeric(stats::logLik(f1)) - as.numeric(stats::logLik(f0))))
  p_cb[r] <- if (T > 0) 0.5 * stats::pchisq(T, 1, lower.tail = FALSE) else 1
  p_naive[r] <- stats::pchisq(T, 1, lower.tail = FALSE)
}
ok <- is.finite(p_cb)
res <- list(R = R, valid = sum(ok), failed = fail, alpha = 0.05,
            rejection_chibar = mean(p_cb[ok] < 0.05), rejection_naive = mean(p_naive[ok] < 0.05),
            mcse = sqrt(0.05 * 0.95 / sum(ok)), seed = 113003L, lme4 = as.character(packageVersion("lme4")))
writeLines(jsonlite::toJSON(res, auto_unbox = TRUE, digits = I(17)), out)
