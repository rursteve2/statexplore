# General template: Ordinal logistic regression
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): ordinal 2026.7-26
# Install once if needed (type it yourself in RStudio): install.packages(c("ordinal"))
for (pkg in c("ordinal")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(ordinal)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): satisfaction 1-4 (ordered)
my_data <- data.frame(age = runif(200, 20, 80))
my_data$satisfaction <- cut(0.03 * my_data$age + rlogis(200), c(-Inf, 1, 2, 3, Inf), labels = c("low", "mid", "high", "very high"), ordered_result = TRUE)

# ---- Workflow ----
fit <- ordinal::clm(satisfaction ~ age, data = my_data, link = "logit")
summary(fit)
ordinal::nominal_test(fit)     # proportional-odds check
