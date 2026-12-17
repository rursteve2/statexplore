# General template: Survey-weighted means and proportions
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): survey 4.5
# Install once if needed (type it yourself in RStudio): install.packages(c("survey"))
for (pkg in c("survey")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(survey)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): a stratified cluster sample with weights
my_data <- data.frame(stratum = rep(1:4, each = 50), psu = rep(1:20, each = 10))
my_data$weight <- runif(200, 50, 150); my_data$age <- round(runif(200, 18, 80))
my_data$sex <- factor(sample(c("female", "male"), 200, TRUE)); my_data$bmi <- 22 + 0.05 * my_data$age + rnorm(200, 0, 3)
my_data$obese <- as.integer(my_data$bmi > 27)

# ---- Workflow ----
des <- survey::svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, nest = TRUE, data = my_data)
survey::svymean(~bmi, des); survey::svymean(~sex, des)
survey::svymean(~bmi, subset(des, sex == "female"))    # domain: subset the DESIGN
