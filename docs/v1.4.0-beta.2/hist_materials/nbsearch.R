suppressMessages(library(MASS))
res <- list(); found <- c(weak=0, limit_big=0, limit_small=0, clean=0)
out <- file("E:/sx_b2_work/hist/probe/nbsearch_out.txt", "w")
for (seed in 1:4000) {
  set.seed(seed)
  n <- sample(c(20, 30, 40, 60), 1)
  x <- round(rnorm(n), 3)
  th <- sample(c(0.3, 1, 3, 10, 50, 300, 3000), 1)
  mu <- exp(sample(c(0, 1, 2, 4), 1) + 0.3 * x)
  y <- rnbinom(n, size = th, mu = mu)
  if (all(y == 0)) next
  lim <- FALSE
  f <- tryCatch(withCallingHandlers(glm.nb(y ~ x, link = log, control = glm.control(maxit = 25)),
         warning = function(w) { if (grepl("limit reached", conditionMessage(w))) lim <<- TRUE; invokeRestart("muffleWarning") }),
         error = function(e) NULL)
  if (is.null(f)) next
  p <- glm(y ~ x, family = poisson(), control = glm.control(epsilon = 1e-11, maxit = 200))
  gain <- as.numeric(logLik(f)) - as.numeric(logLik(p))
  if (!is.finite(f$SE.theta) || !(gain > 1e-6) || !isTRUE(f$converged) || !isTRUE(p$converged)) next
  weak <- f$SE.theta > f$theta
  cls <- if (lim && f$theta > 100) "limit_big" else if (lim && f$theta <= 100) "limit_small" else if (weak) "weak" else "clean"
  if (found[cls] >= 3) next
  found[cls] <- found[cls] + 1
  writeLines(sprintf("%s seed=%d n=%d theta=%.6g se=%.6g gain=%.3g lim=%s weak=%s y=%s x=%s", cls, seed, n, f$theta, f$SE.theta, gain, lim, weak,
     paste(y, collapse=","), paste(x, collapse=",")), out)
  if (all(found >= 3)) break
}
close(out)
print(found)
