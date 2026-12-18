# Your analysis in R: KR-20 and KR-21
# StatExplore result 7fc1c40d23d0 (2026-12-17T02:17:34); generated from the recorded analysis, not from the current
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
# Recorded view: source file rasch300.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("q1" = "character", "q2" = "character", "q3" = "character", "q4" = "character", "q5" = "character", "q6" = "character", "q7" = "character", "q8" = "character"))
stopifnot(all(c("q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8"), drop = FALSE]))
stopifnot(nrow(your_data) == 300)   # the sample size of the StatExplore result
your_data$q1 <- c(0, 1)[match(your_data$q1, c("0", "1"))]   # category label -> numeric score
your_data$q2 <- c(0, 1)[match(your_data$q2, c("0", "1"))]   # category label -> numeric score
your_data$q3 <- c(0, 1)[match(your_data$q3, c("0", "1"))]   # category label -> numeric score
your_data$q4 <- c(0, 1)[match(your_data$q4, c("0", "1"))]   # category label -> numeric score
your_data$q5 <- c(0, 1)[match(your_data$q5, c("0", "1"))]   # category label -> numeric score
your_data$q6 <- c(0, 1)[match(your_data$q6, c("0", "1"))]   # category label -> numeric score
your_data$q7 <- c(0, 1)[match(your_data$q7, c("0", "1"))]   # category label -> numeric score
your_data$q8 <- c(0, 1)[match(your_data$q8, c("0", "1"))]   # category label -> numeric score
X <- as.matrix(your_data[, c("q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8")])   # items in the declared order; listwise complete cases

# ---- Fit ----
stopifnot(all(X %in% c(0, 1)))   # explicit 0/1 scoring
k <- ncol(X); tot <- rowSums(X); p <- colMeans(X)
kr20 <- k / (k - 1) * (1 - sum(apply(X, 2, var)) / var(tot))            # = raw alpha
M <- mean(tot); s2 <- mean((tot - M)^2)                                     # population moments
kr21 <- k / (k - 1) * (1 - M * (k - M) / (k * s2))                         # assumes equal difficulty
c(kr20 = kr20, kr21 = kr21); range(p)

# ---- Interval ----
a2 <- (1 - 0.95) / 2; n <- nrow(X)
1 - (1 - kr20) * qf(c(1 - a2, a2), n - 1, (n - 1) * (k - 1))   # Feldt interval
