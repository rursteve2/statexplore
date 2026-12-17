# General template: Missing-data overview
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment
my_data <- data.frame(age = round(runif(80, 20, 70)), treatment = factor(sample(c("control", "drug"), 80, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(80, 0, 4)
my_data$y[sample(80, 10)] <- NA; my_data$age[sample(80, 6)] <- NA

# ---- Workflow ----
colSums(is.na(my_data))                       # missing per variable
table(complete.cases(my_data))                # complete rows
md <- unique(is.na(my_data)); md              # missingness patterns
image(t(is.na(my_data)), axes = FALSE, main = "Missing cells")
