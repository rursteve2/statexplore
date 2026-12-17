# General template: Repeated-measures ANOVA
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): afex 1.5-1
# Install once if needed (type it yourself in RStudio): install.packages(c("afex"))
for (pkg in c("afex")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(afex)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): long format, 30 patients x 4 time points
my_data <- expand.grid(time = 0:3, patient_id = factor(1:30))
my_data$treatment <- factor(ifelse(as.integer(my_data$patient_id) <= 15, "usual", "new"))
my_data$pain_score <- 6 - 0.3 * my_data$time - 0.4 * my_data$time * (my_data$treatment == "new") +
  rnorm(30)[my_data$patient_id] + rnorm(nrow(my_data), 0, 0.7)

# ---- Workflow ----
my_data$time_f <- factor(my_data$time)
fit <- afex::aov_ez(id = "patient_id", dv = "pain_score", data = my_data, within = "time_f",
                    anova_table = list(correction = "GG"))
fit; summary(fit)                         # Greenhouse-Geisser corrected F, sphericity tests
emmeans::emmeans(fit, ~ time_f)
