# Your analysis in R: split-half reliability (declared split)
# StatExplore result 60b1946c231d (2026-12-17T02:17:33); generated from the recorded analysis, not from the current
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
# Recorded view: source file cong50.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("c1" = "numeric", "c2" = "numeric", "c3" = "numeric", "c4" = "numeric", "c5" = "numeric", "c6" = "numeric"))
stopifnot(all(c("c1", "c2", "c3", "c4", "c5", "c6") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("c1", "c2", "c3", "c4", "c5", "c6"), drop = FALSE]))
stopifnot(nrow(your_data) == 50)   # the sample size of the StatExplore result
X <- as.matrix(your_data[, c("c1", "c2", "c3", "c4", "c5", "c6")])   # items in the declared order; listwise complete cases

# ---- Split ----
first <- c(1, 4, 5)   # declared first half (item positions)

# ---- Fit ----
h1 <- rowSums(X[, first, drop = FALSE]); h2 <- rowSums(X[, -first, drop = FALSE])
r <- cor(h1, h2)
spearman_brown <- 2 * r / (1 + r)                                  # equal-length halves only
flanagan_rulon <- 2 * (1 - (var(h1) + var(h2)) / var(h1 + h2))     # any split
c(r = r, spearman_brown = spearman_brown, flanagan_rulon = flanagan_rulon)

# ---- Interval ----
sb <- function(X) { a <- rowSums(X[, first, drop = FALSE]); b <- rowSums(X[, -first, drop = FALSE])
  r <- cor(a, b); 2 * r / (1 + r) }
# Respondent bootstrap exactly as StatExplore declares it: one L'Ecuyer-CMRG stream from the recorded seed,
# replicate b draws sample.int(n, n, replace = TRUE); BCa uses the jackknife on the same respondents.
boot_ci <- function(X, stat, B, seed, conf, type = "bca") {
  n <- nrow(X); est <- stat(X)
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(seed)
  reps <- vapply(seq_len(B), function(b) stat(X[sample.int(n, n, replace = TRUE), , drop = FALSE]), numeric(1))
  RNGkind("Mersenne-Twister", "Inversion", "Rejection")
  ok <- is.finite(reps); a2 <- (1 - conf) / 2
  if (sum(!ok) > 0.05 * B) return(c(NA, NA))   # more than 5 % invalid replicates: interval withheld
  v <- reps[ok]
  if (type == "percentile") return(quantile(v, c(a2, 1 - a2), type = 7, names = FALSE))
  jack <- vapply(seq_len(n), function(i) stat(X[-i, , drop = FALSE]), numeric(1))
  z0 <- qnorm(mean(v < est)); d <- mean(jack) - jack; acc <- sum(d^3) / (6 * sum(d^2)^1.5)
  z <- qnorm(c(a2, 1 - a2)); quantile(v, pnorm(z0 + (z0 + z) / (1 - acc * (z0 + z))), type = 7, names = FALSE)
}
ci_sb <- boot_ci(X, sb, B = 400, seed = 9, conf = 0.95, type = "bca")
ci_sb
