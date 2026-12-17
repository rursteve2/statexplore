# General template: Power: one-way ANOVA
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
k <- 3; f <- 0.25   # EXAMPLE groups and Cohen's f

# ---- Workflow ----
power.anova.test(groups = k, between.var = f^2 * k / (k - 1), within.var = 1, power = 0.80)   # n per group
