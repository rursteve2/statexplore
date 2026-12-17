# General template: Pairwise Wilcoxon tests
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): an outcome and a factor with three groups
my_data <- data.frame(score = rnorm(60, rep(c(50, 53, 57), each = 20), 8), group = factor(rep(c("A", "B", "C"), each = 20)))

# ---- Workflow ----
pairwise.wilcox.test(my_data$score, my_data$group, p.adjust.method = "holm", correct = FALSE)
