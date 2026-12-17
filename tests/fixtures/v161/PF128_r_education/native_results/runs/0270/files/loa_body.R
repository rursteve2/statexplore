# Your analysis in R: sample size for the precision of a Bland-Altman limit of agreement
# Prospective planning from stated assumptions; no data are used. Base R only.
# Status EXACT_EQUIVALENT: the same closed form, search rule and rounding as StatExplore (verified in a fresh R
# session).
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Plan ----
w <- 1; sigma <- 1.5; conf <- 0.95; zp <- qnorm(0.975)   # limit mean +/- 1.96 SD
expected_width <- function(n) {   # exact CI of one limit (noncentral t; Carkeet 2015)
  a <- 1 - conf; c4 <- sqrt(2 / (n - 1)) * exp(lgamma(n / 2) - lgamma((n - 1) / 2))
  sigma * c4 * (qt(1 - a / 2, n - 1, zp * sqrt(n)) - qt(a / 2, n - 1, zp * sqrt(n))) / sqrt(n)
}
n <- 3; while (expected_width(n) > w) n <- n + 1
c(n = n, expected_width = expected_width(n))
expected_width(40)   # at the planned n

cat("SXOUT", jsonlite::toJSON(list(n = n, w = expected_width(n), w40 = expected_width(40)), digits = I(17), auto_unbox = TRUE), "\n")
