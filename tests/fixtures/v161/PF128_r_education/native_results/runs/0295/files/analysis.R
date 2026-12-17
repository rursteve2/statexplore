# Your analysis in R: standard error of measurement and MDC
# StatExplore result 3302ef8a4265 (2026-12-17T01:33:39); generated from the recorded analysis, not from the current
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
# Recorded view: source file icc_balanced.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("r1" = "numeric", "r2" = "numeric", "r3" = "numeric", "r4" = "numeric"))
stopifnot(all(c("r1", "r2", "r3", "r4") %in% names(your_data)))   # every analysis column is present
X <- cbind(your_data$r1, your_data$r2, your_data$r3, your_data$r4)   # one column per rater / occasion (category labels -> codes)

# ---- Fit ----
X <- X[complete.cases(X), , drop = FALSE]; n <- nrow(X); k <- ncol(X); gm <- mean(X)
MSE <- sum((X - outer(rowMeans(X), rep(1, k)) - outer(rep(1, n), colMeans(X)) + gm)^2) / ((n - 1) * (k - 1))
sem <- sqrt(MSE); sem   # residual of the subjects x occasions ANOVA
mdc <- qnorm(1 - (1 - 0.95) / 2) * sqrt(2) * sem; mdc   # minimal detectable change, not an MCID
