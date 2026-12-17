# Your analysis in R: compare approaches
# StatExplore comparison 89b7cb61da36 (2026-12-17T01:28:34): 4 fits, each written as its own result's code; nothing
# is ranked or selected.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): car 3.1-5
# Install once if needed (type it yourself in RStudio): install.packages(c("car"))
for (pkg in c("car")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(car)

# ---- Approach 1: Student t (pooled variance) ----
# result 410eaf4a1bc0, status EXACT_EQUIVALENT
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: score (pre) is not missing; grp:a is not missing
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
stopifnot(nrow(your_data) == 88)   # the sample size of the StatExplore result
test <- t.test(`score (pre)` ~ `grp:a`, data = your_data, var.equal = TRUE,
  alternative = "two.sided", conf.level = 0.95)
test   # difference = first level minus second level
aggregate(`score (pre)` ~ `grp:a`, data = your_data, FUN = function(v) c(n = length(v), mean = mean(v), sd = sd(v)))

sx_tap_1 <- tryCatch(unname(test$statistic), error = function(e) NA_real_)
# ---- Approach 2: Welch t (unequal variances) ----
# result 70a5776b467f, status EXACT_EQUIVALENT
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: score (pre) is not missing; grp:a is not missing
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
stopifnot(nrow(your_data) == 88)   # the sample size of the StatExplore result
test <- t.test(`score (pre)` ~ `grp:a`, data = your_data, var.equal = FALSE,
  alternative = "two.sided", conf.level = 0.95)
test   # difference = first level minus second level
aggregate(`score (pre)` ~ `grp:a`, data = your_data, FUN = function(v) c(n = length(v), mean = mean(v), sd = sd(v)))

sx_tap_2 <- tryCatch(unname(test$statistic), error = function(e) NA_real_)
# ---- Approach 3: Mann-Whitney U (rank based) ----
# result 6b84f982b0a3, status EXACT_EQUIVALENT
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: score (pre) is not missing; grp:a is not missing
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
x <- your_data$`score (pre)`[as.character(your_data$`grp:a`) == "control"]   # first group
z <- your_data$`score (pre)`[as.character(your_data$`grp:a`) == "therapy \u00e9"]   # second group
test <- wilcox.test(x, z, alternative = "two.sided", exact = NULL, correct = FALSE)
test   # W = U of the first group (ties count 1/2)
U <- unname(test$statistic); c(prob_superiority = U / (length(x) * length(z)),
  rank_biserial = 2 * U / (length(x) * length(z)) - 1)

sx_tap_3 <- tryCatch(unname(test$statistic), error = function(e) NA_real_)
# ---- Approach 4: Bootstrap difference in means ----
# result 84d470ba8d66, status EXACT_EQUIVALENT
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: score (pre) is not missing; grp:a is not missing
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
stopifnot(nrow(your_data) == 88)   # the sample size of the StatExplore result
lv <- levels(your_data[["grp:a"]])
a <- your_data$`score (pre)`[your_data[["grp:a"]] == lv[1]]; b <- your_data$`score (pre)`[your_data[["grp:a"]] == lv[2]]
set.seed(1, kind = "Mersenne-Twister", normal.kind = "Inversion", sample.kind = "Rejection")
draws <- replicate(5000, mean(sample(a, replace = TRUE)) - mean(sample(b, replace = TRUE)))
estimate <- mean(a) - mean(b)
estimate
quantile(draws, c((1 - 0.95) / 2, 1 - (1 - 0.95) / 2), type = 7)   # percentile interval
