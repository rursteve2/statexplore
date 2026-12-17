# General template: Friedman test
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): 20 participants x 3 conditions (wide format)
M <- cbind(A = rnorm(20, 5), B = rnorm(20, 5.5), C = rnorm(20, 6))

# ---- Workflow ----
friedman.test(M)
boxplot(M)
