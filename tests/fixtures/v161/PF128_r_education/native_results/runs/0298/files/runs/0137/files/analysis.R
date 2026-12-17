# General template: Multinomial logistic regression
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): nnet 7.3-21
# Install once if needed (type it yourself in RStudio): install.packages(c("nnet"))
for (pkg in c("nnet")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(nnet)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): three unordered categories
my_data <- data.frame(age = runif(300, 20, 80))
my_data$choice <- factor(sapply(my_data$age, function(a) sample(c("bus", "car", "bike"), 1, prob = c(1, a / 40, 1))))

# ---- Workflow ----
my_data$choice <- relevel(my_data$choice, ref = "bus")      # baseline category
fit <- nnet::multinom(choice ~ age, data = my_data, maxit = 1000, reltol = 1e-14, trace = FALSE)
stopifnot(fit$convergence == 0)
summary(fit); exp(coef(fit))
