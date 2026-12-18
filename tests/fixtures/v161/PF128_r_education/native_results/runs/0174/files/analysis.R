# General template: Power: regression R-squared
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
k <- 3; f2 <- 0.15   # EXAMPLE predictors and f^2

# ---- Workflow ----
pw <- function(n) pf(qf(0.95, k, n - k - 1), k, n - k - 1, ncp = n * f2, lower.tail = FALSE)
n <- k + 3; while (pw(n) < 0.8) n <- n + 1; n
