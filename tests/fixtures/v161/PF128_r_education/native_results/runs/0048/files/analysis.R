# Your analysis in R: Likert sensitivity: Gaussian vs ordinal model
# StatExplore result 514986630206 (2026-12-17T01:26:22); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): ordinal 2026.7-26
# Install once if needed (type it yourself in RStudio): install.packages(c("ordinal"))
for (pkg in c("ordinal")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(ordinal)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("rating" = "character", "log(x)" = "numeric"))
stopifnot(all(c("rating", "log(x)") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("rating", "log(x)"), drop = FALSE]))
stopifnot(nrow(your_data) == 89)   # the sample size of the StatExplore result
your_data$score <- c(1, 2, 3, 4)[match(as.character(your_data$rating), c("1", "2", "3", "4"))]   # numeric codes
your_data$ordered_y <- droplevels(factor(as.character(your_data$rating), levels = c("1", "2", "3", "4"), ordered = TRUE))

# ---- Fit ----
gaussian <- lm(score ~ `log(x)`, data = your_data)
ordinal_fit <- ordinal::clm(ordered_y ~ `log(x)`, data = your_data, link = "logit")

# ---- Results ----
summary(gaussian)$coefficients
summary(ordinal_fit)$coefficients
# Compare directions and conclusions, not the numbers: the two models use different scales.
