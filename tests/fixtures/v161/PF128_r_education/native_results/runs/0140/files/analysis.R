# General template: Quasi-Poisson regression
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): counts with an exposure time
my_data <- data.frame(ward = factor(sample(c("A", "B"), 100, TRUE)), days = runif(100, 5, 30))
my_data$falls <- rpois(100, my_data$days * exp(-3 + 0.5 * (my_data$ward == "B")))

# ---- Workflow ----
fit <- glm(falls ~ ward + offset(log(days)), data = my_data, family = quasipoisson())
summary(fit)                    # SE scaled by the Pearson dispersion
