# General template: One-way ANOVA with post-hoc comparisons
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
set.seed(2026)   # EXAMPLE DATA (made up): an outcome and a factor with three groups
my_data <- data.frame(score = rnorm(60, rep(c(50, 53, 57), each = 20), 8), group = factor(rep(c("A", "B", "C"), each = 20)))

# ---- Workflow ----
my_data$id <- factor(seq_len(nrow(my_data)))
fit <- afex::aov_car(score ~ group + Error(id), data = my_data, anova_table = list(es = "pes"))
fit                                                  # F test, partial eta-squared
emm <- emmeans::emmeans(fit, ~ group); pairs(emm, adjust = "holm")
res <- residuals(lm(score ~ group, data = my_data)); qqnorm(res); qqline(res)
boxplot(score ~ group, data = my_data)
