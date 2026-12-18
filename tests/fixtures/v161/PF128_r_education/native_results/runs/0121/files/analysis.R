# General template: Cochran's Q (k matched binary conditions)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): 40 participants x 3 binary conditions
Y <- matrix(rbinom(120, 1, rep(c(0.3, 0.4, 0.6), each = 40)), ncol = 3)

# ---- Workflow ----
k <- ncol(Y); C <- colSums(Y); R <- rowSums(Y); N <- sum(Y)
Q <- (k - 1) * (k * sum(C^2) - N^2) / (k * sum(R) - sum(R^2))
c(Q = Q, p = pchisq(Q, k - 1, lower.tail = FALSE))
