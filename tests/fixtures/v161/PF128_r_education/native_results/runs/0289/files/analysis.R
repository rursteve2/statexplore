# Your analysis in R: intraclass correlation (McGraw & Wong)
# StatExplore result ebdc5b5fa079 (2026-12-17T01:33:34); generated from the recorded analysis, not from the current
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
# Recorded view: source file icc_scale.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("r1" = "numeric", "r2" = "numeric", "r3" = "numeric", "r4" = "numeric"))
stopifnot(all(c("r1", "r2", "r3", "r4") %in% names(your_data)))   # every analysis column is present
X <- cbind(your_data$r1, your_data$r2, your_data$r3, your_data$r4)   # one column per rater / occasion (category labels -> codes)

# ---- Fit ----
X <- X[rowSums(!is.na(X)) > 0, , drop = FALSE]; stopifnot(!anyNA(X))   # balanced, complete
n <- nrow(X); k <- ncol(X); gm <- mean(X)
MSR <- k * sum((rowMeans(X) - gm)^2) / (n - 1); MSC <- n * sum((colMeans(X) - gm)^2) / (k - 1)
MSE <- sum((X - outer(rowMeans(X), rep(1, k)) - outer(rep(1, n), colMeans(X)) + gm)^2) / ((n - 1) * (k - 1))
MSW <- sum((X - rowMeans(X))^2) / (n * (k - 1)); a2 <- (1 - 0.95) / 2
r1 <- (MSR - MSE) / (MSR + (k - 1) * MSE + k * (MSC - MSE) / n)
icc <- r1; icc
aa <- k * r1 / (n * (1 - r1)); bb <- 1 + k * r1 * (n - 1) / (n * (1 - r1))
v <- (aa * MSC + bb * MSE)^2 / ((aa * MSC)^2 / (k - 1) + (bb * MSE)^2 / ((n - 1) * (k - 1)))
Fs <- qf(1 - a2, n - 1, v); Fs2 <- qf(1 - a2, v, n - 1)
L <- n * (MSR - Fs * MSE) / (Fs * (k * MSC + (k * n - k - n) * MSE) + n * MSR)
U <- n * (Fs2 * MSR - MSE) / (k * MSC + (k * n - k - n) * MSE + n * Fs2 * MSR)
ci <- c(L, U); ci   # approximate (McGraw & Wong 1996)
p <- pf(MSR / MSE, n - 1, (n - 1) * (k - 1), lower.tail = FALSE)
