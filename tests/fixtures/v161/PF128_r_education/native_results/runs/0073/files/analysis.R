# Your analysis in R: simple mediation (X -> M -> Y)
# StatExplore result f6ddd94c9b97 (2026-12-17T02:10:45); generated from the recorded analysis, not from the current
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
  colClasses = c("log(x)" = "numeric", "back`tick" = "numeric", "score (pre)" = "numeric", "grp:a" = "character"))
stopifnot(all(c("log(x)", "back`tick", "score (pre)", "grp:a") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "back`tick" -> back_tick_col
names(your_data)[match(c("back`tick"), names(your_data))] <- c("back_tick_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("log(x)", "back_tick_col", "score (pre)", "grp:a"), drop = FALSE]))
stopifnot(nrow(your_data) == 87)   # the sample size of the StatExplore result

# ---- Fit ----
fit_a <- lm(back_tick_col ~ `log(x)` + `grp:a`, data = your_data)            # path a: X -> M
fit_b <- lm(`score (pre)` ~ `log(x)` + back_tick_col + `grp:a`, data = your_data)  # paths b and c'
fit_c <- lm(`score (pre)` ~ `log(x)` + `grp:a`, data = your_data)            # total effect c
indirect <- coef(fit_a)[[2]] * coef(fit_b)[[3]]   # a x b (coefficient 2 = X in fit_a, 3 = M in fit_b)

# ---- Results ----
indirect
set.seed(5)
boot <- replicate(1000, { d <- your_data[sample.int(nrow(your_data), replace = TRUE), , drop = FALSE]
  coef(update(fit_a, data = d))[[2]] * coef(update(fit_b, data = d))[[3]] })
quantile(boot[is.finite(boot)], c((1 - 0.95) / 2, 1 - (1 - 0.95) / 2))   # percentile bootstrap CI
summary(fit_b)$coefficients; summary(fit_c)$coefficients

# ---- Plot ----
hist(boot, main = "Bootstrap indirect effects"); abline(v = indirect, lty = 2)
