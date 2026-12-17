# General template: Dunn post-hoc test
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): an outcome and a factor with three groups
my_data <- data.frame(score = rnorm(60, rep(c(50, 53, 57), each = 20), 8), group = factor(rep(c("A", "B", "C"), each = 20)))

# ---- Workflow ----
r <- rank(my_data$score); g <- my_data$group; N <- length(r); tt <- table(r)
v <- N * (N + 1) / 12 - sum(tt^3 - tt) / (12 * (N - 1))
pr <- combn(levels(g), 2)
z <- apply(pr, 2, function(p) (mean(r[g == p[1]]) - mean(r[g == p[2]])) / sqrt(v * (1 / sum(g == p[1]) + 1 / sum(g == p[2]))))
p.adjust(2 * pnorm(-abs(z)), "holm")
