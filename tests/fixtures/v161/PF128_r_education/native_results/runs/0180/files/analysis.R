# General template: Linear regression
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): car 3.1-5, lmtest 0.9-40
# Install once if needed (type it yourself in RStudio): install.packages(c("car", "lmtest"))
for (pkg in c("car", "lmtest")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(car)
library(lmtest)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment
my_data <- data.frame(age = round(runif(80, 20, 70)), treatment = factor(sample(c("control", "drug"), 80, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(80, 0, 4)

# ---- Workflow ----
fit <- lm(y ~ age + treatment, data = my_data)
summary(fit)                     # coefficients, R-squared, F test
confint(fit)                     # 95% CIs
par(mfrow = c(2, 2)); plot(fit); par(mfrow = c(1, 1))   # residual diagnostics
lmtest::bptest(fit); car::vif(fit)
