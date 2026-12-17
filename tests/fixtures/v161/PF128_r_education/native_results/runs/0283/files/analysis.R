# Your analysis in R: Fleiss' kappa
# StatExplore result 3ac02464d137 (2026-12-17T01:33:32); generated from the recorded analysis, not from the current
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
# Recorded view: source file m_nominal.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("r1" = "character", "r2" = "character", "r3" = "character", "r4" = "character", "r5" = "character"))
stopifnot(all(c("r1", "r2", "r3", "r4", "r5") %in% names(your_data)))   # every analysis column is present
# category index of every rating in the declared order (union of the raters' categories)
X <- cbind(match(your_data$r1, c("1", "2", "3")), match(your_data$r2, c("1", "2", "3")), match(your_data$r3, c("1", "2", "3")), match(your_data$r4, c("1", "2", "3")), match(your_data$r5, c("1", "2", "3")))
K <- 3; categories <- c("1", "2", "3")
X <- X[rowSums(!is.na(X)) > 0, , drop = FALSE]   # subjects without any rating are excluded

# ---- Fit ----
cnt <- t(apply(X, 1, function(x) tabulate(x[!is.na(x)], K)))   # ratings per category
fleiss <- function(cnt) { n <- nrow(cnt); m <- sum(cnt[1, ]); pj <- colSums(cnt) / (n * m)
  Pi <- (rowSums(cnt^2) - m) / (m * (m - 1)); (mean(Pi) - sum(pj^2)) / (1 - sum(pj^2)) }
stopifnot(length(unique(rowSums(cnt))) == 1)   # the same number of ratings per subject
kappa <- fleiss(cnt); kappa   # equivalent: irr::kappam.fleiss(X) (irr from CRAN)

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
boot <- boot_ci(nrow(cnt), 300, 2, function(i) fleiss(cnt[i, , drop = FALSE]), 0.95); boot
