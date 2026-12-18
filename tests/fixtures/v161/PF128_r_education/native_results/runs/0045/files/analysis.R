# Your analysis in R: noninferiority test
# StatExplore result 720a5ff089bf (2026-12-17T02:10:08); generated from the recorded analysis, not from the current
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
  colClasses = c("score_post" = "numeric", "score (pre)" = "numeric"))
stopifnot(all(c("score_post", "score (pre)") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score_post", "score (pre)"), drop = FALSE]))
stopifnot(nrow(your_data) == 88)   # the sample size of the StatExplore result

# ---- Fit ----
x <- your_data$score_post - your_data$`score (pre)`   # paired differences
tt <- function(m, alt, level = 0.95) t.test(x, mu = m, alternative = alt, conf.level = level)
margin <- -1; alpha <- 0.05   # prespecified noninferiority margin (raw units)
test <- tt(margin, "greater", level = 1 - alpha)   # H0: difference <= margin

# ---- Results ----
estimate <- mean(x); estimate
test$p.value   # noninferiority if p < alpha
tt(0, "two.sided", level = 1 - 2 * alpha)$conf.int   # two-sided (1 - 2 alpha) interval
