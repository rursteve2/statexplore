# Your analysis in R: Welch t-test
# StatExplore result 8ab8d00e8a9d (2026-12-17T02:10:50); generated from the recorded analysis, not from the current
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
# Recorded view: source file evil.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("x\"); system(\"calc\"); #" = "numeric", "g`r\\p" = "character"))
stopifnot(all(c("x\"); system(\"calc\"); #", "g`r\\p") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "g`r\\p" -> g_r_p_col
names(your_data)[match(c("g`r\\p"), names(your_data))] <- c("g_r_p_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$g_r_p_col <- factor(your_data$g_r_p_col, levels = c("a b", "q\"t"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("x\"); system(\"calc\"); #", "g_r_p_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 60)   # the sample size of the StatExplore result

# ---- Fit ----
test <- t.test(`x"); system("calc"); #` ~ g_r_p_col, data = your_data, var.equal = FALSE,
  alternative = "two.sided", conf.level = 0.95)

# ---- Results ----
test   # difference = first level minus second level
aggregate(`x"); system("calc"); #` ~ g_r_p_col, data = your_data, FUN = function(v) c(n = length(v), mean = mean(v), sd = sd(v)))

# ---- Diagnostics ----
car::leveneTest(`x"); system("calc"); #` ~ g_r_p_col, data = your_data, center = median)   # equal-variance screen
by(your_data$`x"); system("calc"); #`, your_data$g_r_p_col, function(v) if (length(v) >= 3 && length(v) <= 5000) shapiro.test(v)$p.value)

# ---- Plot ----
boxplot(`x"); system("calc"); #` ~ g_r_p_col, data = your_data)
