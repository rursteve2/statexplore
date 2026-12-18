# General template: Simple mediation
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment
my_data <- data.frame(age = round(runif(80, 20, 70)), treatment = factor(sample(c("control", "drug"), 80, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(80, 0, 4)

# ---- Workflow ----
my_data$m <- 0.5 * my_data$age + rnorm(80)          # EXAMPLE mediator
a <- coef(lm(m ~ age, my_data))["age"]; b <- coef(lm(y ~ age + m, my_data))["m"]; a * b
set.seed(1)
boot <- replicate(2000, { d <- my_data[sample(nrow(my_data), replace = TRUE), ]
  coef(lm(m ~ age, d))["age"] * coef(lm(y ~ age + m, d))["m"] })
quantile(boot, c(0.025, 0.975))
