# General template: Binary logistic regression
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): binary outcome (0/1) with two predictors
my_data <- data.frame(age = round(runif(150, 20, 80)), smoker = factor(sample(c("no", "yes"), 150, TRUE)))
my_data$event <- rbinom(150, 1, plogis(-4 + 0.05 * my_data$age + 0.8 * (my_data$smoker == "yes")))

# ---- Workflow ----
fit <- glm(event ~ age + smoker, data = my_data, family = binomial())
summary(fit)
exp(cbind(OR = coef(fit), confint(fit)))   # odds ratios with profile CIs
drop1(fit, test = "LRT")
