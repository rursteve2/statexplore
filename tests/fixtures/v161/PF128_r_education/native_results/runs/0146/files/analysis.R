# General template: Descriptive statistics and frequencies
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): psych 2.6.9
# Install once if needed (type it yourself in RStudio): install.packages(c("psych"))
for (pkg in c("psych")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(psych)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment
my_data <- data.frame(age = round(runif(80, 20, 70)), treatment = factor(sample(c("control", "drug"), 80, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(80, 0, 4)

# ---- Workflow ----
psych::describe(my_data[, c("age", "y")])
table(my_data$treatment); prop.table(table(my_data$treatment))
hist(my_data$y)
