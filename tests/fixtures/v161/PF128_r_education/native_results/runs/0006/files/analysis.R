# Your analysis in R: Welch one-way ANOVA
# StatExplore result 435d426e1e7f (2026-12-17T02:09:38); generated from the recorded analysis, not from the current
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
  colClasses = c("score (pre)" = "numeric", "Gr\u00f6\u00dfe" = "character"))
stopifnot(all(c("score (pre)", "Gr\u00f6\u00dfe") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "Gr\u00f6\u00dfe" -> groe_col
names(your_data)[match(c("Gr\u00f6\u00dfe"), names(your_data))] <- c("groe_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$groe_col <- factor(your_data$groe_col, levels = c("large", "medium", "small"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "groe_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 88)   # the sample size of the StatExplore result

# ---- Fit ----
test <- oneway.test(`score (pre)` ~ groe_col, data = your_data, var.equal = FALSE)

# ---- Results ----
test   # Welch F with its (non-integer) denominator df
y <- your_data[["score (pre)"]]; g <- your_data[["groe_col"]]; pairs <- combn(levels(g), 2)
pw <- data.frame(t(apply(pairs, 2, function(p) { t <- t.test(y[g == p[1]], y[g == p[2]], var.equal = FALSE,
  conf.level = 0.95); c(difference = unname(t$estimate[1] - t$estimate[2]), t = unname(t$statistic),
  df = unname(t$parameter), p = t$p.value, ci_low = t$conf.int[1], ci_high = t$conf.int[2]) })))
pw$comparison <- paste(pairs[1, ], "-", pairs[2, ]); pw$p_adjusted <- p.adjust(pw$p, "holm"); pw

# ---- Plot ----
boxplot(`score (pre)` ~ groe_col, data = your_data)
