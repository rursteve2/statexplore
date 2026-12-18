# Your analysis in R: power of the F test of an ICC (Walter, Eliasziw & Donner 1998)
# Prospective planning from stated assumptions; no data are used. Base R only.
# Status EXACT_EQUIVALENT: the same closed form, search rule and rounding as StatExplore (verified in a fresh R
# session).
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Plan ----
rho0 <- 0.4; rho1 <- 0.7; k <- 2; alpha <- 0.05; target <- 0.8
power_at <- function(n) {   # one-sided F test of H0: rho = rho0 against rho1 > rho0 (exact, normal model)
  d1 <- n - 1; d2 <- (n - 1) * (k - 1)
  t0 <- rho0 / (1 - rho0); t1 <- rho1 / (1 - rho1)
  pf((1 + k * t0) / (1 + k * t1) * qf(1 - alpha, d1, d2), d1, d2, lower.tail = FALSE)
}
n <- 3; while (power_at(n) < target) n <- n + 1   # smallest n (scan)
c(n = n, power = power_at(n))
power_at(25)   # power at the planned n

cat("SXOUT", jsonlite::toJSON(list(n = n, pw = power_at(n), at = power_at(25)), digits = I(17), auto_unbox = TRUE), "\n")
