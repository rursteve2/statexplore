# General template: McNemar test (paired binary)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): the same patients before and after
my_data <- data.frame(before = rbinom(60, 1, 0.4)); my_data$after <- ifelse(runif(60) < 0.8, my_data$before, 1 - my_data$before)

# ---- Workflow ----
tab <- table(before = my_data$before, after = my_data$after); tab
mcnemar.test(tab, correct = FALSE)
