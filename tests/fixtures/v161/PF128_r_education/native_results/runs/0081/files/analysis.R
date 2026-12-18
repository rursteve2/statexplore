# Your analysis in R: sample size for One-way ANOVA (balanced)
# Prospective planning from your stated assumptions; no data are used (never post hoc power).
# Status EXACT_EQUIVALENT: the same power model and rounding rule as StatExplore's calculation.
# Reproduces the minimal n, its power, and the per-arm recruitment and cluster plan (and the power and plan at a
# planned n). The minimum detectable effect and the displayed curve values are in the Full reproducibility code.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Calculation ----
alpha <- 0.05; target <- 0.8; effect <- 0.25   # Cohen's f
k <- 3   # groups (balanced)
power_at <- function(n) power.anova.test(groups = k, n = n / k, between.var = effect^2 * k / (k - 1),
  within.var = 1, sig.level = alpha)$power   # Cohen's f: between.var / within.var = f^2 k / (k - 1)
power.anova.test(groups = k, between.var = effect^2 * k / (k - 1), within.var = 1, sig.level = alpha,
  power = target)   # continuous n per group
# Rounding rule: the smallest whole n (analysable) whose power reaches the target
n <- 6; while (power_at(n) < target) n <- n + 3
c(n = n, power = power_at(n))
# ---- Recruitment plan, per arm (rounded up separately in every arm) ----
arms_at <- function(n) setNames(rep(n / k, k), paste0("group", 1:k))   # analysable per arm
m <- 10; icc <- 0.05; de <- 1 + (m - 1) * icc   # design effect (equal clusters)
clusters <- function(x) ceiling(x * 29 / 200)   # = ceiling(x * de / m) in whole numbers (de = 29/20) -- of the recruited arm
plan_at <- function(n) { a <- arms_at(n); r <- a; cl <- clusters(r)
  p <- rbind(analysable = a, clusters = cl, participants = cl * m); cbind(p, total = rowSums(p)) }
plan_at(n)   # per arm and in total
power_at(60)   # power at the planned n
plan_at(60)   # plan at the planned n

# ---- Plot ----
ns <- unique(round(seq(6, 2 * n, length.out = 200) / 3) * 3)   # up to 200 sizes from the smallest valid n to 2 n
plot(ns, sapply(ns, power_at), type = "l", xlab = "n", ylab = "power"); abline(h = target, lty = 2)
