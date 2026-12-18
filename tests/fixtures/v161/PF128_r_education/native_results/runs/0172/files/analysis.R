# General template: Power: Pearson correlation
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
r <- 0.3   # EXAMPLE correlation

# ---- Workflow ----
pw <- function(n) { z <- qnorm(0.975); mu <- atanh(r) * sqrt(n - 3); pnorm(z - mu, lower.tail = FALSE) + pnorm(-z - mu) }
n <- 4; while (pw(n) < 0.8) n <- n + 1; n
