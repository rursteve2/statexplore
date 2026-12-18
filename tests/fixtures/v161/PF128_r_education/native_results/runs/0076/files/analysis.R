# Your analysis in R: sample size for Two independent groups (t test, pooled)
# Prospective planning from your stated assumptions; no data are used (never post hoc power).
# Status EXACT_EQUIVALENT: the same power model and rounding rule as StatExplore's calculation.
# Reproduces the minimal n, its power, and the per-arm recruitment and cluster plan (and the power and plan at a
# planned n). The minimum detectable effect and the displayed curve values are in the Full reproducibility code.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Calculation ----
alpha <- 0.05; target <- 0.8; effect <- 0.5   # Cohen's d
power_at <- function(n) power.t.test(n = n, delta = abs(effect), sd = 1, sig.level = alpha,
  type = "two.sample", alternative = "two.sided", strict = TRUE)$power
power.t.test(power = target, delta = abs(effect), sd = 1, sig.level = alpha, type = "two.sample",
  alternative = "two.sided", strict = TRUE)   # continuous solution for n (per group)
# Rounding rule: the smallest whole n (analysable) whose power reaches the target
n <- 4; while (power_at(n) < target) n <- n + 1
c(n = n, power = power_at(n))
# ---- Recruitment plan, per arm (rounded up separately in every arm) ----
arms_at <- function(n) c(group1 = n, group2 = n)   # analysable per arm
plan_at <- function(n) { a <- arms_at(n); r <- a
  p <- rbind(analysable = a); cbind(p, total = rowSums(p)) }
plan_at(n)   # per arm and in total
power_at(60)   # power at the planned n
plan_at(60)   # plan at the planned n

# ---- Plot ----
ns <- unique(round(seq(4, 2 * n, length.out = 200)))   # up to 200 sizes from the smallest valid n to 2 n
plot(ns, sapply(ns, power_at), type = "l", xlab = "n", ylab = "power"); abline(h = target, lty = 2)
