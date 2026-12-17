# Your analysis in R: Gwet's AC2
# StatExplore result 6acddc4a5757 (2026-12-17T01:33:33); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file m_missing.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("r1" = "character", "r2" = "character", "r3" = "character", "r4" = "character"))
stopifnot(all(c("r1", "r2", "r3", "r4") %in% names(your_data)))   # every analysis column is present
# category index of every rating in the declared order (union of the raters' categories)
X <- cbind(match(your_data$r1, c("1", "2", "3", "4")), match(your_data$r2, c("1", "2", "3", "4")), match(your_data$r3, c("1", "2", "3", "4")), match(your_data$r4, c("1", "2", "3", "4")))
K <- 4; categories <- c("1", "2", "3", "4")
vals <- seq_len(K)
cnt <- t(apply(X, 1, function(x) tabulate(x[!is.na(x)], K)))   # units x categories

# ---- Fit ----
m <- outer(1:K, 1:K, function(a, b) (abs(a - b) + 1) * abs(a - b) / 2); w <- 1 - m / max(m)
cnt <- cnt[rowSums(cnt) > 0, , drop = FALSE]; n <- nrow(cnt); ri <- rowSums(cnt)
sumq <- rowSums(cnt * (cnt %*% t(w) - 1)); two <- ri >= 2
pa <- sum(sumq[two] / (ri[two] * (ri[two] - 1))) / sum(two)
pik <- colMeans(cnt / ri); pe <- sum(w) * sum(pik * (1 - pik)) / (K * (K - 1))
ac <- (pa - pe) / (1 - pe); ac   # equivalent: irrCAC::gwet.ac1.raw(X, weights = ...) (irrCAC from CRAN)
pai <- ifelse(two, sumq / ifelse(two, ri * (ri - 1), 1), 0); aci <- (n / sum(two)) * (pai - pe * two) / (1 - pe)
pei <- (sum(w) / (K * (K - 1))) * as.vector(cnt %*% (1 - pik)) / ri; acx <- aci - 2 * (1 - ac) * (pei - pe) / (1 - pe)
se <- sqrt(sum((acx - ac)^2) / (n * (n - 1)))   # Gwet (2008), conditional on the raters
ci <- c(ac - qt(1 - (1 - 0.95) / 2, n - 1) * se, min(1, ac + qt(1 - (1 - 0.95) / 2, n - 1) * se)); ci
