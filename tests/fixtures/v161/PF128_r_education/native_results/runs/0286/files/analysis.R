# Your analysis in R: Krippendorff's alpha (ratio)
# StatExplore result e5be45474527 (2026-12-17T02:17:38); generated from the recorded analysis, not from the current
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
# Recorded view: source file kripp2011.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("A" = "numeric", "B" = "numeric", "C" = "numeric", "D" = "numeric"))
stopifnot(all(c("A", "B", "C", "D") %in% names(your_data)))   # every analysis column is present
X <- cbind(your_data$A, your_data$B, your_data$C, your_data$D)   # one column per rater / occasion (category labels -> codes)
vals <- sort(unique(X[!is.na(X)])); X <- matrix(match(X, vals), nrow(X)); K <- length(vals)
cnt <- t(apply(X, 1, function(x) tabulate(x[!is.na(x)], K)))   # units x categories

# ---- Fit ----
kripp <- function(cnt) {   # Krippendorff (2011): coincidence matrix of pairable values
  mu <- rowSums(cnt); cnt <- cnt[mu >= 2, , drop = FALSE]; mu <- mu[mu >= 2]
  o <- crossprod(cnt / (mu - 1), cnt); diag(o) <- diag(o) - colSums(cnt / (mu - 1))
  nc <- rowSums(o); N <- sum(nc); d2 <- ifelse(outer(vals, vals, "+") == 0, 0, (outer(vals, vals, "-") / outer(vals, vals, "+"))^2)
  1 - (sum(o * d2) / N) / (sum(outer(nc, nc) * d2) / (N * (N - 1))) }
alpha <- kripp(cnt); alpha   # equivalent: irr::kripp.alpha(t(X), "ratio") (irr from CRAN)
