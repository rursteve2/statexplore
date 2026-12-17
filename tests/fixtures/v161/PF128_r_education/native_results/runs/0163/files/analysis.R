# General template: Multilevel / survey data and MI (conditional)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): mice 3.20.0
# Install once if needed (type it yourself in RStudio): install.packages(c("mice"))
for (pkg in c("mice")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(mice)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment, some missing values
my_data <- data.frame(age = round(runif(150, 20, 70)), treatment = factor(sample(c("control", "drug"), 150, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(150, 0, 4)
my_data$y[sample(150, 25)] <- NA; my_data$age[sample(150, 15)] <- NA

# ---- Workflow ----
# Imputation must respect the design: include the cluster / design variables in the imputation model and analyse
# each completed set with the design (e.g. with(imp, survey::svyglm(...)) after building the design per set).
# StatExplore enables these routes only where a verified procedure exists.
imp <- mice::mice(my_data, m = 5, seed = 1501, printFlag = FALSE)
summary(mice::pool(with(imp, lm(y ~ age + treatment))))
