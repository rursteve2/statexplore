# General template: Linear mixed model (longitudinal)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0, lmerTest 3.2-1
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4", "lmerTest"))
for (pkg in c("lme4", "lmerTest")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)
library(lmerTest)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): long format, 30 patients x 4 time points
my_data <- expand.grid(time = 0:3, patient_id = factor(1:30))
my_data$treatment <- factor(ifelse(as.integer(my_data$patient_id) <= 15, "usual", "new"))
my_data$pain_score <- 6 - 0.3 * my_data$time - 0.4 * my_data$time * (my_data$treatment == "new") +
  rnorm(30)[my_data$patient_id] + rnorm(nrow(my_data), 0, 0.7)

# ---- Workflow ----
fit <- lmerTest::lmer(pain_score ~ treatment * time + (1 + time | patient_id), data = my_data, REML = TRUE)
summary(fit)                                  # Satterthwaite df
confint(fit, parm = "beta_", method = "Wald")
plot(fit); qqnorm(residuals(fit)); qqline(residuals(fit))
