# Your analysis in R: partial pearson correlation
# StatExplore result d8a52598a686 (2026-12-17T01:26:08); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): ppcor 1.1
# Install once if needed (type it yourself in RStudio): install.packages(c("ppcor"))
for (pkg in c("ppcor")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(ppcor)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("score (pre)" = "numeric", "log(x)" = "numeric", "back`tick" = "numeric"))
stopifnot(all(c("score (pre)", "log(x)", "back`tick") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "back`tick" -> back_tick_col
names(your_data)[match(c("back`tick"), names(your_data))] <- c("back_tick_col")
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "log(x)", "back_tick_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 87)   # the sample size of the StatExplore result

# ---- Fit ----
test <- ppcor::pcor.test(your_data$`score (pre)`, your_data$`log(x)`, your_data[, c("back_tick_col"), drop = FALSE], method = "pearson")

# ---- Results ----
test   # estimate = partial correlation, statistic, p-value (df = n - 2 - k)
k <- 1; n <- nrow(your_data); zc <- qnorm(1 - (1 - 0.95) / 2)
tanh(atanh(test$estimate) + c(-1, 1) * zc / sqrt(n - 3 - k))   # Fisher-z interval

# ---- Plot ----
plot(resid(lm(`score (pre)` ~ ., data = your_data[, c("score (pre)", "back_tick_col")])), resid(lm(`log(x)` ~ ., data = your_data[, c("log(x)", "back_tick_col")])), xlab = "x | controls", ylab = "y | controls")   # residual-residual plot
