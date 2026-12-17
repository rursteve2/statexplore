# Your analysis in R: Wilcoxon signed-rank test (paired)
# StatExplore result 7b9a75b2305c (2026-12-17T02:10:03); generated from the recorded analysis, not from the current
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
# Recorded view: source file basic.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("score (pre)" = "numeric", "score_post" = "numeric"))
stopifnot(all(c("score (pre)", "score_post") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "score_post"), drop = FALSE]))
stopifnot(nrow(your_data) == 88)   # the sample size of the StatExplore result

# ---- Fit ----
d <- your_data$`score (pre)` - your_data$score_post
d <- d[d != 0]   # zero differences are dropped before ranking (as StatExplore)
test <- wilcox.test(d, mu = 0, alternative = "two.sided", exact = NULL, correct = FALSE)

# ---- Results ----
test   # V = sum of the ranks of the positive differences
V <- unname(test$statistic); n <- length(d); (2 * V - n * (n + 1) / 2) / (n * (n + 1) / 2)   # matched rank-biserial

# ---- Plot ----
hist(d, main = "Nonzero differences"); abline(v = 0, lty = 2)
