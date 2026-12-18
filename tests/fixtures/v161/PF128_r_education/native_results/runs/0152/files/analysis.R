# General template: Missingness overview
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
mice::md.pattern(my_data, plot = TRUE)        # missingness patterns with counts
colMeans(is.na(my_data))                      # proportion missing per variable
# Observed data cannot prove MCAR or distinguish MAR from MNAR.
