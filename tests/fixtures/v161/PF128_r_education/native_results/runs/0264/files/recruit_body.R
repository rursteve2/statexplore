# Your analysis in R: recruitment per arm (analysable, recruited, clusters, capacity)
# Prospective planning from stated assumptions; no data are used. Base R only.
# Status EXACT_EQUIVALENT: the same closed form, search rule and rounding as StatExplore (verified in a fresh R
# session).
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Plan ----
analysable <- c(42, 64, 48)   # analysable participants needed per arm
att_num <- 3; att_den <- 10   # attrition 0.3 as an exact fraction
capacity <- 12   # places per cluster
recruit <- function(n) {   # smallest whole r with r (1 - attrition) >= n, exact integer arithmetic
  r <- ceiling(n * att_den / (att_den - att_num))
  while (r > 0 && (r - 1) * (att_den - att_num) >= n * att_den) r <- r - 1
  while (r * (att_den - att_num) < n * att_den) r <- r + 1
  r
}
recruited <- sapply(analysable, recruit)
clusters <- ceiling(recruited / capacity)
data.frame(arm = seq_along(analysable) - 1, analysable, recruited, clusters, planned_capacity = clusters * capacity,
           unused_places = clusters * capacity - recruited)

cat("SXOUT", jsonlite::toJSON(as.list(data.frame(recruited, clusters, capacity = clusters * capacity)), digits = I(17), auto_unbox = TRUE), "\n")
