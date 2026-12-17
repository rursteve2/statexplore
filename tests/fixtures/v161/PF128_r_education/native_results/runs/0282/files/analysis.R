# Your analysis in R: percent agreement and Cohen's kappa
# StatExplore result c40e08c5d89f (2026-12-17T01:33:31); generated from the recorded analysis, not from the current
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
# Recorded view: source file k2_ordinal.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("r1" = "character", "r2" = "character"))
stopifnot(all(c("r1", "r2") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("r1", "r2"), drop = FALSE]))
stopifnot(nrow(your_data) == 70)   # the sample size of the StatExplore result
# category index of every rating in the declared order (union of the raters' categories)
X <- cbind(match(your_data$r1, c("1", "2", "3", "4", "5")), match(your_data$r2, c("1", "2", "3", "4", NA)))
K <- 5; categories <- c("1", "2", "3", "4", "5")

# ---- Fit ----
tab <- table(factor(X[, 1], levels = 1:K), factor(X[, 2], levels = 1:K))   # confusion matrix
dimnames(tab) <- list(categories, categories); addmargins(tab)
percent_agreement <- 100 * sum(diag(tab)) / sum(tab); percent_agreement
w <- 1 - outer(1:K, 1:K, "-")^2 / (K - 1)^2   # quadratic
kappa_w <- function(tab, w) {   # Cohen's kappa with agreement weights; Fleiss, Cohen & Everitt (1969) variances
  n <- sum(tab); p <- tab / n; r <- rowSums(p); cc <- colSums(p)
  po <- sum(w * p); pe <- sum(w * outer(r, cc)); k <- (po - pe) / (1 - pe)
  wi <- as.vector(w %*% cc); wj <- as.vector(crossprod(w, r)); ws <- outer(wi, wj, "+")
  v1 <- (sum(p * (w - ws * (1 - k))^2) - (k - pe * (1 - k))^2) / (n * (1 - pe)^2)
  v0 <- (sum(outer(r, cc) * (w - ws)^2) - pe^2) / (n * (1 - pe)^2)
  c(n = n, p_o = po, p_e = pe, kappa = k, se = sqrt(max(v1, 0)), se_null = sqrt(max(v0, 0)))
}
est <- kappa_w(unclass(tab), w); est
z <- qnorm(1 - (1 - 0.95) / 2); ci <- est[["kappa"]] + c(-1, 1) * z * est[["se"]]; ci
z_test <- est[["kappa"]] / est[["se_null"]]; p <- 2 * pnorm(-abs(z_test)); c(z = z_test, p = p)

# ---- Interval ----
# Subject bootstrap exactly as StatExplore declares it: set.seed(seed, kind = "L'Ecuyer-CMRG"), replicate b draws
# sample.int(n, n, replace = TRUE); invalid replicates are counted; more than 5 % invalid withholds the interval.
boot_ci <- function(n, B, seed, stat, conf) {
  set.seed(seed, kind = "L'Ecuyer-CMRG", normal.kind = "Inversion", sample.kind = "Rejection")
  reps <- vapply(seq_len(B), function(b) { v <- stat(sample.int(n, n, replace = TRUE)); if (is.finite(v)) v else NA_real_ },
    numeric(1))
  if (sum(is.na(reps)) > 0.05 * B) return(c(NA, NA))
  quantile(reps, c((1 - conf) / 2, 1 - (1 - conf) / 2), type = 7, names = FALSE, na.rm = TRUE)
}
boot <- boot_ci(nrow(X), 300, 5,
  function(i) kappa_w(unclass(table(factor(X[i, 1], levels = 1:K), factor(X[i, 2], levels = 1:K))), w)[["kappa"]],
  0.95); boot
