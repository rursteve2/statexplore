# Your analysis in R: Mann-Whitney U test
# StatExplore result 71978548e5b5 (2026-12-17T01:26:15); generated from the recorded analysis, not from the current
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

# ---- Fit ----
x <- your_data$`score (pre)`[as.character(your_data$`grp:a`) == "control"]   # first group
z <- your_data$`score (pre)`[as.character(your_data$`grp:a`) == "therapy \u00e9"]   # second group
test <- wilcox.test(x, z, alternative = "two.sided", exact = NULL, correct = FALSE)

# ---- Results ----
test   # W = U of the first group (ties count 1/2)
U <- unname(test$statistic); c(prob_superiority = U / (length(x) * length(z)),
  rank_biserial = 2 * U / (length(x) * length(z)) - 1)

# ---- Plot ----
boxplot(list(x, z), names = c("control", "therapy \u00e9"))
