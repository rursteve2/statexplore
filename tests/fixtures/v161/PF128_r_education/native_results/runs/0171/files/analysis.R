# General template: Power: two proportions
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
p1 <- 0.30; p2 <- 0.45   # EXAMPLE proportions

# ---- Workflow ----
power.prop.test(p1 = p1, p2 = p2, power = 0.80)   # n per group (pooled normal approximation)
