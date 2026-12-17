# Your analysis in R: bootstrap CI of a difference of two means
# StatExplore result 2b9d1e66cabc (2026-12-17T01:26:07); generated from the recorded analysis, not from the current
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
  colClasses = c("score (pre)" = "numeric", "grp:a" = "character"))
stopifnot(all(c("score (pre)", "grp:a") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "grp:a"), drop = FALSE]))
stopifnot(nrow(your_data) == 88)   # the sample size of the StatExplore result

# ---- Fit ----
lv <- levels(your_data[["grp:a"]])
a <- your_data$`score (pre)`[your_data[["grp:a"]] == lv[1]]; b <- your_data$`score (pre)`[your_data[["grp:a"]] == lv[2]]
set.seed(7, kind = "Mersenne-Twister", normal.kind = "Inversion", sample.kind = "Rejection")
draws <- replicate(1000, mean(sample(a, replace = TRUE)) - mean(sample(b, replace = TRUE)))
estimate <- mean(a) - mean(b)

# ---- Results ----
estimate
quantile(draws, c((1 - 0.95) / 2, 1 - (1 - 0.95) / 2), type = 7)   # percentile interval

# ---- Plot ----
hist(draws, main = "Bootstrap distribution"); abline(v = estimate, lty = 2)
