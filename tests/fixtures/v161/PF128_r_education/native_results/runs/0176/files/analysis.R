# General template: Power: chi-square test
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
df <- 2; w <- 0.3   # EXAMPLE df and Cohen's w

# ---- Workflow ----
pw <- function(n) pchisq(qchisq(0.95, df), df, ncp = n * w^2, lower.tail = FALSE)
n <- 4; while (pw(n) < 0.8) n <- n + 1; n
