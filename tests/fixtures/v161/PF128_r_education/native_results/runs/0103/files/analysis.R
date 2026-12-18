# General template: ANCOVA
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): afex 1.5-1, emmeans 2.0.4
# Install once if needed (type it yourself in RStudio): install.packages(c("afex", "emmeans"))
for (pkg in c("afex", "emmeans")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(afex)
library(emmeans)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment
my_data <- data.frame(age = round(runif(80, 20, 70)), treatment = factor(sample(c("control", "drug"), 80, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(80, 0, 4)

# ---- Workflow ----
my_data$age_c <- my_data$age - mean(my_data$age); my_data$id <- factor(seq_len(nrow(my_data)))
fit <- afex::aov_car(y ~ treatment + age_c + Error(id), data = my_data, factorize = FALSE, type = 3)
fit
emmeans::emmeans(fit, ~ treatment)       # adjusted means at the mean age
anova(lm(y ~ treatment + age_c, my_data), lm(y ~ treatment * age_c, my_data))   # homogeneity of slopes
