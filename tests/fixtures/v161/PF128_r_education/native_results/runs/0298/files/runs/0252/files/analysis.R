# Your analysis in R: ordinal mixed model (ordinal::clmm)
# StatExplore result cd40e05464f4 (2026-12-17T01:32:28); generated from the recorded analysis, not from the current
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
# Recorded view: source file ordinal.csv | filters: none
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("y" = "character", "x" = "numeric", "g" = "character"))
stopifnot(all(c("y", "x", "g") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$y <- factor(your_data$y, levels = c("1", "2", "3", "4"))
your_data$g <- factor(your_data$g, levels = c("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39", "40", "41", "42", "43", "44", "45", "46", "47", "48", "49", "50"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("y", "x", "g"), drop = FALSE]))
stopifnot(nrow(your_data) == 400)   # the sample size of the StatExplore result
your_data$y_ord <- factor(as.character(your_data$y), levels = intersect(c("1", "2", "3", "4"), as.character(your_data$y)), ordered = TRUE)
your_data$g_grp <- factor(as.character(your_data$g))   # grouping factor g

# ---- Fit ----
fit <- ordinal::clmm(y_ord ~ x + (1 + x | g_grp),
  data = your_data, link = "logit", nAGQ = 1L)

# ---- Results ----
summary(fit)   # cumulative-link coefficients (conditional), thresholds, random-effect SD
logLik(fit)
