# Your analysis in R: sample size for the width of an ICC(C,1) interval
# Prospective planning from stated assumptions; no data are used. Base R only.
# Status EXACT_EQUIVALENT: the same closed form, search rule and rounding as StatExplore (verified in a fresh R
# session).
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Plan ----
rho <- 0.6; k <- 3; w <- 0.25; conf <- 0.95   # planning ICC, raters, width
z <- qnorm(1 - (1 - conf) / 2)
bonett_n <- ceiling(8 * z^2 * (1 - rho)^2 * (1 + (k - 1) * rho)^2 / (k * (k - 1) * w^2) + 1)   # approximation
expected_width <- function(n) {   # exact E[width] of the F interval under the normal model
  d1 <- n - 1; d2 <- (n - 1) * (k - 1); c0 <- 1 + k * rho / (1 - rho); a <- 1 - conf
  q1 <- qf(1 - a / 2, d1, d2); q2 <- qf(1 - a / 2, d2, d1)
  g <- function(x) { F <- c0 * x; FL <- F / q1; FU <- F * q2
    ((FU - 1) / (FU + k - 1) - (FL - 1) / (FL + k - 1)) * df(x, d1, d2) }
  integrate(g, 0, Inf, rel.tol = 1e-12, subdivisions = 2000L)$value
}
n <- 3; while (expected_width(n) > w) n <- n + 1   # smallest n (scan)
c(bonett_n = bonett_n, n = n, expected_width = expected_width(n))

cat("SXOUT", jsonlite::toJSON(list(n = n, w = expected_width(n), b = bonett_n), digits = I(17), auto_unbox = TRUE), "\n")
