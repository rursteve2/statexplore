# General template: Welch t-test (unequal variances)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): replace my_data with your own data frame
my_data <- data.frame(score = c(rnorm(30, 50, 10), rnorm(30, 55, 10)), group = factor(rep(c("control", "treatment"), each = 30)))

# ---- Workflow ----
test <- t.test(score ~ group, data = my_data, var.equal = FALSE)
test                                    # Welch-Satterthwaite df
boxplot(score ~ group, data = my_data)
