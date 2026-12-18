# General template: ANOVA contrasts and post-hoc tests
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): emmeans 2.0.4
# Install once if needed (type it yourself in RStudio): install.packages(c("emmeans"))
for (pkg in c("emmeans")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(emmeans)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): an outcome and a factor with three groups
my_data <- data.frame(score = rnorm(60, rep(c(50, 53, 57), each = 20), 8), group = factor(rep(c("A", "B", "C"), each = 20)))

# ---- Workflow ----
fit <- lm(score ~ group, data = my_data)
emm <- emmeans::emmeans(fit, ~ group)
pairs(emm, adjust = "tukey")                       # all pairs, Tukey
emmeans::contrast(emm, list(C_vs_AB = c(-0.5, -0.5, 1)))   # a planned contrast
