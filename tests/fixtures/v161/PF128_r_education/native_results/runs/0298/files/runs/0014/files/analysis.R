# Your analysis in R: hierarchical (blockwise) regression
# StatExplore result 705ad8dfa31b (2026-12-17T01:26:05); generated from the recorded analysis, not from the current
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
  colClasses = c("score (pre)" = "numeric", "log(x)" = "numeric", "grp:a" = "character", "back`tick" = "numeric"))
stopifnot(all(c("score (pre)", "log(x)", "grp:a", "back`tick") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "back`tick" -> back_tick_col
names(your_data)[match(c("back`tick"), names(your_data))] <- c("back_tick_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "log(x)", "grp:a", "back_tick_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 87)   # the sample size of the StatExplore result

# ---- Fit ----
m1 <- lm(`score (pre)` ~ `log(x)`, data = your_data)   # step 1
m2 <- lm(`score (pre)` ~ `log(x)` + `grp:a` + back_tick_col, data = your_data)   # step 2

# ---- Results ----
sapply(list(m1, m2), function(m) summary(m)$r.squared)   # R-squared of each step
anova(m1, m2)   # F-change of step 2
summary(m2); confint(m2, level = 0.95)

# ---- Diagnostics ----
par(mfrow = c(2, 2)); plot(m2); par(mfrow = c(1, 1))   # residuals, Q-Q, scale-location, leverage
if (nobs(m2) <= 5000) shapiro.test(residuals(m2))   # normality screen of the residuals
