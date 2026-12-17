# Your analysis in R: split-half reliability (declared split)
# StatExplore result 6364345bd4fe (2026-12-17T02:17:34); generated from the recorded analysis, not from the current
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
# Recorded view: source file tau300.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("t1" = "numeric", "t2" = "numeric", "t3" = "numeric", "t4" = "numeric", "t5" = "numeric", "t6" = "numeric"))
stopifnot(all(c("t1", "t2", "t3", "t4", "t5", "t6") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("t1", "t2", "t3", "t4", "t5", "t6"), drop = FALSE]))
stopifnot(nrow(your_data) == 294)   # the sample size of the StatExplore result
X <- as.matrix(your_data[, c("t1", "t2", "t3", "t4", "t5", "t6")])   # items in the declared order; listwise complete cases

# ---- Split ----
RNGkind("Mersenne-Twister", "Inversion", "Rejection")
set.seed(99); first <- sort(sample.int(6, 3))

# ---- Fit ----
h1 <- rowSums(X[, first, drop = FALSE]); h2 <- rowSums(X[, -first, drop = FALSE])
r <- cor(h1, h2)
spearman_brown <- 2 * r / (1 + r)                                  # equal-length halves only
flanagan_rulon <- 2 * (1 - (var(h1) + var(h2)) / var(h1 + h2))     # any split
c(r = r, spearman_brown = spearman_brown, flanagan_rulon = flanagan_rulon)

# ---- Interval ----
sb <- function(X) { a <- rowSums(X[, first, drop = FALSE]); b <- rowSums(X[, -first, drop = FALSE])
  r <- cor(a, b); 2 * r / (1 + r) }
