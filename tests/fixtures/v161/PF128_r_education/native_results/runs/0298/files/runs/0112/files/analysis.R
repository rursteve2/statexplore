# General template: Partial correlation
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): ppcor 1.1
# Install once if needed (type it yourself in RStudio): install.packages(c("ppcor"))
for (pkg in c("ppcor")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(ppcor)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment
my_data <- data.frame(age = round(runif(80, 20, 70)), treatment = factor(sample(c("control", "drug"), 80, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(80, 0, 4)

# ---- Workflow ----
my_data$z <- my_data$age + rnorm(80)    # EXAMPLE control variable
ppcor::pcor.test(my_data$age, my_data$y, my_data[, "z", drop = FALSE])
