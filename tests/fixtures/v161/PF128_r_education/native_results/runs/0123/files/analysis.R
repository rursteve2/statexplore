# General template: Sign test
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): one row per participant, two measurements
my_data <- data.frame(before = rnorm(25, 60, 8)); my_data$after <- my_data$before - rnorm(25, 3, 5)

# ---- Workflow ----
d <- my_data$before - my_data$after; d <- d[d != 0]
binom.test(sum(d > 0), length(d), 0.5)
