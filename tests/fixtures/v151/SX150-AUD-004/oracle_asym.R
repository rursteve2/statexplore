# SX150-AUD-004 reference covariances (v1.5.1, mcar workstream). Synthetic data, fixed seed. Never the app.
# The covariance kinds the MI routes pool (mi/routes.py extraction): lm vcov, glm (binomial) vcov, ordinal::clm vcov,
# the HC0 / HC3 sandwich exactly as analysis/robust.py builds it (B %*% crossprod(X, w X) %*% B), and the multinom
# covariance exactly as analysis/multinom_rule.py sx_mn_vcov (solve of the scaled Hessian). Predictor units
# (scale 2^-20 .. 2^20, applied to every predictor) and collinearity (rho 0 .. 0.99999) vary. Each matrix is written
# with 17 significant digits (exact binary64 round trip) with its measured asymmetry:
#   rel_max   = max|A - A'| / max|A| / eps            (the v1.5.0 documented relative measure)
#   rel_corr  = max_ij |A_ij - A_ji| / sqrt(A_ii A_jj) / eps
#   kappa     = condition number of the correlation-scaled symmetric part (eigen, symmetric = TRUE)
# Usage: Rscript oracle_asym.R <this dir> <app r/library>
args <- commandArgs(TRUE); stopifnot(length(args) == 2)
.libPaths(args[2])
suppressPackageStartupMessages({ library(jsonlite); library(ordinal); library(nnet) })
eps <- .Machine$double.eps
sx_mn_vcov <- function(m) { H <- m$Hessian; s <- 1 / sqrt(diag(H)); solve(H * outer(s, s)) * outer(s, s) }
meas <- function(V) {
  V <- unname(as.matrix(V)); s <- 1 / sqrt(diag(V)); R <- V * outer(s, s)
  ev <- eigen((R + t(R)) / 2, symmetric = TRUE, only.values = TRUE)$values
  list(rel_max = max(abs(V - t(V))) / max(abs(V)) / eps, rel_corr = max(abs(R - t(R))) / eps,
       kappa = max(ev) / min(ev))
}
set.seed(20261213)
out <- list()
for (rep in 1:6) for (sc in 2^c(-20, -10, 0, 10, 20)) for (rho in c(0, 0.9, 0.999, 0.99999)) {
  n <- c(30, 200, 2000)[(rep - 1) %% 3 + 1]
  x1 <- rnorm(n); x2 <- rho * x1 + sqrt(1 - rho^2) * rnorm(n); x3 <- rnorm(n)
  d <- data.frame(y = 1 + x1 + 0.5 * x2 + 2 * rnorm(n), X1 = x1 * sc, X2 = x2 * sc, X3 = x3 * sc)
  f <- lm(y ~ X1 + X2 + X3, d)
  B <- summary(f)$cov.unscaled; Xm <- model.matrix(f); e <- unname(residuals(f)); h <- unname(hatvalues(f))
  hc0 <- B %*% crossprod(Xm, e^2 * Xm) %*% B
  hc3 <- B %*% crossprod(Xm, (e^2 / (1 - h)^2) * Xm) %*% B
  d$yb <- rbinom(n, 1, plogis(0.3 * x1 - 0.2 * x2))
  g <- suppressWarnings(glm(yb ~ X1 + X2 + X3, binomial, data = d))
  d$yo <- cut(d$y + rnorm(n), quantile(d$y, c(0, .33, .66, 1)), include.lowest = TRUE, ordered_result = TRUE)
  co <- tryCatch(vcov(clm(yo ~ X1 + X2 + X3, data = d)), error = function(e) NULL)
  d$ym <- factor(sample(c("a", "b", "c"), n, TRUE))
  mn <- tryCatch(sx_mn_vcov(multinom(ym ~ X1 + X2 + X3, data = d, Hess = TRUE, trace = FALSE)), error = function(e) NULL)
  for (nm in c("lm", "glm", "clm", "hc0", "hc3", "multinom")) {
    V <- switch(nm, lm = vcov(f), glm = vcov(g), clm = co, hc0 = hc0, hc3 = hc3, multinom = mn)
    if (is.null(V) || any(!is.finite(V)) || any(diag(V) <= 0)) next
    out[[length(out) + 1]] <- c(list(kind = nm, scale = sc, rho = rho, n = n,
                                     V = lapply(seq_len(nrow(V)), function(i) unname(as.numeric(V[i, ])))), meas(V))
  }
}
writeLines(toJSON(list(R = R.version.string, eps = eps, matrices = out), digits = I(17), auto_unbox = TRUE),
           file.path(args[1], "asym_matrices.json"))
cat("matrices:", length(out), "\n")
