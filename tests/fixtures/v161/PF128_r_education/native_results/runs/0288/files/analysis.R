# Your analysis in R: Kendall's W
# StatExplore result 81668a703c3c (2026-12-17T02:17:39); generated from the recorded analysis, not from the current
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
# Recorded view: source file kendall_ties.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("j1" = "numeric", "j2" = "numeric", "j3" = "numeric", "j4" = "numeric"))
stopifnot(all(c("j1", "j2", "j3", "j4") %in% names(your_data)))   # every analysis column is present
X <- cbind(your_data$j1, your_data$j2, your_data$j3, your_data$j4)   # one column per rater / occasion (category labels -> codes)

# ---- Fit ----
X <- X[rowSums(!is.na(X)) > 0, , drop = FALSE]; stopifnot(!anyNA(X))   # complete rankings
R <- apply(X, 2, rank); n <- nrow(R); m <- ncol(R); S <- sum((rowSums(R) - mean(rowSums(R)))^2)
Tj <- sum(apply(R, 2, function(r) { t <- table(r); sum(t^3 - t) }))   # tie correction
W <- 12 * S / (m^2 * (n^3 - n) - m * Tj); chi2 <- m * (n - 1) * W
c(W = W, chi_square = chi2, df = n - 1, p = pchisq(chi2, n - 1, lower.tail = FALSE))
# equivalent: irr::kendall(X, correct = TRUE) (irr from CRAN)
