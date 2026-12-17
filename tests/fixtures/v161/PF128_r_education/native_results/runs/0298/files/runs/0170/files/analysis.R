# General template: Power: one proportion (normal approximation)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
p0 <- 0.5; p1 <- 0.65   # EXAMPLE proportions

# ---- Workflow ----
pw <- function(n) { s0 <- sqrt(p0 * (1 - p0) / n); s1 <- sqrt(p1 * (1 - p1) / n); z <- qnorm(0.975)
  pnorm((z * s0 - (p1 - p0)) / s1, lower.tail = FALSE) + pnorm((-z * s0 - (p1 - p0)) / s1) }
n <- 4; while (pw(n) < 0.8) n <- n + 1; n
