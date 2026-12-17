# Your analysis in R: chi-square goodness of fit
# StatExplore result fba746fdae76 (2026-12-17T01:26:10); generated from the recorded analysis, not from the current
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
  colClasses = c("Gr\u00f6\u00dfe" = "character"))
stopifnot(all(c("Gr\u00f6\u00dfe") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "Gr\u00f6\u00dfe" -> groe_col
names(your_data)[match(c("Gr\u00f6\u00dfe"), names(your_data))] <- c("groe_col")
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("groe_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 90)   # the sample size of the StatExplore result

# ---- Fit ----
counts <- table(factor(your_data$groe_col, levels = c("large", "medium", "small")))   # unobserved categories = 0
test <- chisq.test(counts, p = rep(1 / 3, 3))

# ---- Results ----
test; test$expected; test$residuals   # Pearson residuals
sqrt(unname(test$statistic) / sum(counts))   # Cohen's w

# ---- Plot ----
barplot(rbind(observed = counts, expected = test$expected), beside = TRUE, legend.text = TRUE)
