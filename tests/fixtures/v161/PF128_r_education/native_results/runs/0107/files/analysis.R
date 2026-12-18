# General template: Hierarchical (blockwise) regression
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment
my_data <- data.frame(age = round(runif(80, 20, 70)), treatment = factor(sample(c("control", "drug"), 80, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(80, 0, 4)

# ---- Workflow ----
m1 <- lm(y ~ age, data = my_data)
m2 <- lm(y ~ age + treatment, data = my_data)
anova(m1, m2)                                  # F-change for the added block
summary(m2)$r.squared - summary(m1)$r.squared  # R-squared change
