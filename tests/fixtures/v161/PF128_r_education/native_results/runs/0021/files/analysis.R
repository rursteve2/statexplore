# Your analysis in R: Kendall correlation
# StatExplore result 510245cbc069 (2026-12-17T02:09:57); generated from the recorded analysis, not from the current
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
  colClasses = c("score (pre)" = "numeric", "log(x)" = "numeric"))
stopifnot(all(c("score (pre)", "log(x)") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "log(x)"), drop = FALSE]))
stopifnot(nrow(your_data) == 87)   # the sample size of the StatExplore result

# ---- Fit ----
x <- your_data$`score (pre)`; y <- your_data$`log(x)`
exact <- !anyDuplicated(x) && !anyDuplicated(y)   # exact p only without ties
if (exact && length(x) >= 50) exact <- FALSE   # R's exact limit for Kendall
test <- cor.test(x, y, method = "kendall", exact = exact, continuity = FALSE)

# ---- Results ----
test   # coefficient, statistic and p (no interval for rank correlations)

# ---- Plot ----
plot(x, y, xlab = "score (pre)", ylab = "log(x)")
