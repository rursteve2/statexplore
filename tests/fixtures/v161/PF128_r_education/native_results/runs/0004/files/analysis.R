# Your analysis in R: paired-samples t-test
# StatExplore result 2becd1dcf4b3 (2026-12-17T02:09:32); generated from the recorded analysis, not from the current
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
test <- t.test(your_data$`score (pre)`, your_data$score_post, paired = TRUE, alternative = "two.sided", conf.level = 0.95)

# ---- Results ----
test   # mean of the differences first - second, with its interval
diffs <- your_data$`score (pre)` - your_data$score_post
c(pairs = length(diffs), mean_difference = mean(diffs), sd_difference = sd(diffs),
  cohens_dz = mean(diffs) / sd(diffs))

# ---- Diagnostics ----
if (length(diffs) >= 3 && length(diffs) <= 5000) print(shapiro.test(diffs))   # normality screen (not proof)
qqnorm(diffs); qqline(diffs)

# ---- Plot ----
hist(diffs, main = "Paired differences"); abline(v = 0, lty = 2)
