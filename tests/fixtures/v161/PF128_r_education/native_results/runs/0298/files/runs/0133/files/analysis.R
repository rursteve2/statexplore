# General template: Equivalence test (TOST)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): replace my_data with your own data frame
my_data <- data.frame(score = c(rnorm(30, 50, 10), rnorm(30, 55, 10)), group = factor(rep(c("control", "treatment"), each = 30)))

# ---- Workflow ----
a <- my_data$score[my_data$group == "control"]; b <- my_data$score[my_data$group == "treatment"]
lower <- -5; upper <- 5      # EXAMPLE margins: prespecify yours
p1 <- t.test(a, b, mu = lower, alternative = "greater")$p.value
p2 <- t.test(a, b, mu = upper, alternative = "less")$p.value
max(p1, p2)                   # equivalence if < alpha
t.test(a, b, conf.level = 0.90)$conf.int
