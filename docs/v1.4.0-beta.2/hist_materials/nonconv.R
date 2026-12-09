cnt <- 0
for (fam in c("poisson", "Gamma", "quasipoisson")) for (sd in c(3, 5, 10, 20, 40)) for (seed in 1:40) {
  set.seed(seed); n <- 30; x <- round(rnorm(n), 3)
  y <- if (fam == "Gamma") signif(exp(rnorm(n, 0, sd)), 6) else round(exp(rnorm(n, 0, sd / 3)))
  if (fam != "Gamma" && (all(y == 0) || any(!is.finite(y)) || max(y) > 1e15)) next
  if (fam == "Gamma" && any(!is.finite(y) | y <= 0)) next
  fm <- switch(fam, poisson = poisson(link = "log"), quasipoisson = quasipoisson(link = "log"), Gamma = Gamma(link = "log"))
  f <- tryCatch(suppressWarnings(glm(y ~ x, family = fm, control = glm.control(epsilon = 1e-11, maxit = 200))), error = function(e) NULL)
  if (is.null(f)) next
  k <- kappa(f$qr)
  if (!f$converged && k < 1e6) { cnt <- cnt + 1; cat(sprintf("%s sd=%g seed=%d kappa=%.3g iter=%d\n y=%s\n x=%s\n", fam, sd, seed, k, f$iter, paste(y, collapse=","), paste(x, collapse=","))) }
  if (cnt >= 4) quit()
}
cat("done", cnt, "\n")
