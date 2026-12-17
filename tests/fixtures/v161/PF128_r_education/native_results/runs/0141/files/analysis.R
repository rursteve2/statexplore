# General template: Gamma regression (log link)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment
my_data <- data.frame(age = round(runif(80, 20, 70)), treatment = factor(sample(c("control", "drug"), 80, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(80, 0, 4)

# ---- Workflow ----
my_data$cost <- rgamma(80, shape = 2, rate = 2 / exp(5 + 0.01 * my_data$age))   # EXAMPLE positive outcome
fit <- glm(cost ~ age + treatment, data = my_data, family = Gamma(link = "log"))
summary(fit); exp(coef(fit))
