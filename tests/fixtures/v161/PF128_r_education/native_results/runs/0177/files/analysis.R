# General template: Attrition and allocation
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
n <- 64; attrition <- 0.15   # EXAMPLE analysable n per arm

# ---- Workflow ----
ceiling(n / (1 - attrition))   # to recruit per arm
