# Your analysis in R: independent-samples t-test (Student)
# StatExplore result 78551d10ad1d (2026-12-17T02:09:31); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): car 3.1-5
# Install once if needed (type it yourself in RStudio): install.packages(c("car"))
for (pkg in c("car")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(car)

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
stopifnot(nrow(your_data) == 88)   # the sample size of the StatExplore result

# ---- Fit ----
test <- t.test(`score (pre)` ~ `grp:a`, data = your_data, var.equal = TRUE,
  alternative = "two.sided", conf.level = 0.95)

# ---- Results ----
test   # difference = first level minus second level
aggregate(`score (pre)` ~ `grp:a`, data = your_data, FUN = function(v) c(n = length(v), mean = mean(v), sd = sd(v)))

# ---- Diagnostics ----
car::leveneTest(`score (pre)` ~ `grp:a`, data = your_data, center = median)   # equal-variance screen
by(your_data$`score (pre)`, your_data$`grp:a`, function(v) if (length(v) >= 3 && length(v) <= 5000) shapiro.test(v)$p.value)

# ---- Plot ----
boxplot(`score (pre)` ~ `grp:a`, data = your_data)
