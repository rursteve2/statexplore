# General template: Noninferiority test
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): replace my_data with your own data frame
my_data <- data.frame(score = c(rnorm(30, 50, 10), rnorm(30, 55, 10)), group = factor(rep(c("control", "treatment"), each = 30)))

# ---- Workflow ----
a <- my_data$score[my_data$group == "treatment"]; b <- my_data$score[my_data$group == "control"]
margin <- -4                  # EXAMPLE: treatment may be at most 4 points worse (higher = better)
t.test(a, b, mu = margin, alternative = "greater")
