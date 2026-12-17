# Your analysis in R: sample size for the width of Cronbach's alpha interval (Feldt)
# Prospective planning from stated assumptions; no data are used. Base R only.
# Status EXACT_EQUIVALENT: the same closed form, search rule and rounding as StatExplore (verified in a fresh R
# session).
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Plan ----
alpha_c <- 0.8; k <- 10; w <- 0.1; conf <- 0.95
z <- qnorm(1 - (1 - conf) / 2)
bonett_n <- ceiling(8 * k / (k - 1) * (1 - alpha_c)^2 * z^2 / w^2 + 2)   # Bonett (2002) approximation
expected_width <- function(n) {   # exact E[width] of the Feldt interval (compound symmetry, normal)
  d1 <- n - 1; d2 <- (n - 1) * (k - 1); a <- 1 - conf
  (1 - alpha_c) * (n - 1) / (n - 3) * (qf(1 - a / 2, d1, d2) - qf(a / 2, d1, d2))
}
n <- 4; while (expected_width(n) > w) n <- n + 1
c(bonett_n = bonett_n, n = n, expected_width = expected_width(n))

cat("SXOUT", jsonlite::toJSON(list(n = n, w = expected_width(n), b = bonett_n, w50 = expected_width(50)), digits = I(17), auto_unbox = TRUE), "\n")
