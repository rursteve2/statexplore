# General template: Cluster design effect
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
n <- 128; m <- 20; icc <- 0.05   # EXAMPLE

# ---- Workflow ----
de <- 1 + (m - 1) * icc; ceiling(n * de / m)   # whole clusters
