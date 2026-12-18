# General template: Sample size: two.sample t-test
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
effect <- 0.5   # EXAMPLE standardized effect (Cohen's d)

# ---- Workflow ----
power.t.test(power = 0.80, delta = effect, sd = 1, sig.level = 0.05, type = "two.sample", strict = TRUE)
n <- 4; while (power.t.test(n = n, delta = effect, sd = 1, type = "two.sample", strict = TRUE)$power < 0.80) n <- n + 1
n   # round UP to whole participants (per group)
