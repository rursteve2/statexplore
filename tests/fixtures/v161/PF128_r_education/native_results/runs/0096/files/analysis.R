# General template: One-sample t-test
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): replace my_data with your own data frame
my_data <- data.frame(score = c(rnorm(30, 50, 10), rnorm(30, 55, 10)), group = factor(rep(c("control", "treatment"), each = 30)))

# ---- Workflow ----
test <- t.test(my_data$score, mu = 50, alternative = "two.sided", conf.level = 0.95)
test                                   # t, df, p-value, CI for the mean
(mean(my_data$score) - 50) / sd(my_data$score) # Cohen's d
qqnorm(my_data$score); qqline(my_data$score)   # normality check (plot)
hist(my_data$score); abline(v = 50, lty = 2)
