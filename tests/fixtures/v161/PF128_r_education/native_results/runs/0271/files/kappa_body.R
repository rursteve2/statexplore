# Your analysis in R: expected width of Cohen's kappa interval (two raters, binary)
# Prospective planning from stated assumptions; no data are used. Base R only.
# Status EQUIVALENT_ESTIMAND_DIFFERENT_METHOD: this code computes the EXACT expected width by enumerating every 2 x
# 2 table; StatExplore estimates the same quantity by simulation (with a Monte Carlo SE). Tables with an undefined
# kappa are excluded and their probability shown.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Plan ----
prev <- 0.3; kap <- 0.6; n <- 30; conf <- 0.95; z <- qnorm(1 - (1 - conf) / 2)
q <- prev * (1 - prev)
pr <- c(prev^2 + kap * q, q * (1 - kap), q * (1 - kap), (1 - prev)^2 + kap * q)   # cells 11, 10, 01, 00
g <- expand.grid(a = 0:n, b = 0:n, c = 0:n); g <- g[g$a + g$b + g$c <= n, ]; g$d <- n - g$a - g$b - g$c
P <- exp(lfactorial(n) - lfactorial(g$a) - lfactorial(g$b) - lfactorial(g$c) - lfactorial(g$d) +
  g$a * log(pr[1]) + g$b * log(pr[2]) + g$c * log(pr[3]) + g$d * log(pr[4]))
fce_width <- function(a, b, cc, d) {   # FCE (1969) non-null Wald interval width
  t <- matrix(c(a, cc, b, d), 2, 2) / n; r <- rowSums(t); cm <- colSums(t)
  po <- sum(diag(t)); pe <- sum(r * cm); if (1 - pe <= 1e-12) return(NA_real_)
  kk <- (po - pe) / (1 - pe); ws <- outer(cm, r, "+")
  v <- (sum(t * (diag(2) - ws * (1 - kk))^2) - (kk - pe * (1 - kk))^2) / (n * (1 - pe)^2)
  2 * z * sqrt(max(v, 0))
}
w <- mapply(fce_width, g$a, g$b, g$c, g$d); ok <- !is.na(w)
c(expected_width = sum(P[ok] * w[ok]) / sum(P[ok]), p_undefined = sum(P[!ok]))

cat("SXOUT", jsonlite::toJSON(list(w = sum(P[ok] * w[ok]) / sum(P[ok]), pu = sum(P[!ok])), digits = I(17), auto_unbox = TRUE), "\n")
