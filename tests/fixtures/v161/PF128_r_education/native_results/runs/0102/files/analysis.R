# General template: Factorial ANOVA (two factors)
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
set.seed(2026)   # EXAMPLE DATA (made up): 2 x 3 design
my_data <- expand.grid(dose = factor(c("low", "mid", "high")), sex = factor(c("f", "m")), rep = 1:10)
my_data$y <- 20 + 2 * as.integer(my_data$dose) + (my_data$sex == "m") + rnorm(nrow(my_data), 0, 2)

# ---- Workflow ----
my_data$id <- factor(seq_len(nrow(my_data)))
fit <- afex::aov_car(y ~ dose * sex + Error(id), data = my_data, type = 3)
fit                                       # main effects and interaction (Type III)
emmeans::emmeans(fit, ~ dose | sex)       # simple effects
interaction.plot(my_data$dose, my_data$sex, my_data$y)
