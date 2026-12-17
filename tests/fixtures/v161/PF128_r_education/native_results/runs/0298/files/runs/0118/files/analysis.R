# General template: Chi-square test of independence
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): two categorical variables
my_data <- data.frame(exposure = factor(sample(c("no", "yes"), 200, TRUE)))
my_data$outcome <- factor(ifelse(runif(200) < ifelse(my_data$exposure == "yes", 0.35, 0.2), "ill", "well"), levels = c("ill", "well"))

# ---- Workflow ----
tab <- table(my_data$exposure, my_data$outcome); tab
test <- chisq.test(tab, correct = FALSE); test; test$expected
mosaicplot(tab)
