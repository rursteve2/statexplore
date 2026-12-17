# Your analysis in R: one-proportion score test
# StatExplore result 67d489686cd2 (2026-12-17T01:26:09); generated from the recorded analysis, not from the current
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
  colClasses = c("event" = "character"))
stopifnot(all(c("event") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$event <- factor(your_data$event, levels = c("event", "none"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("event"), drop = FALSE]))
stopifnot(nrow(your_data) == 90)   # the sample size of the StatExplore result

# ---- Fit ----
event <- "event"   # the event category; every other category counts as non-event
k <- sum(as.character(your_data$event) == event); n <- nrow(your_data)
test <- prop.test(k, n, p = 0.4, alternative = "two.sided", conf.level = 0.95, correct = FALSE)

# ---- Results ----
test   # observed proportion k / n, p-value and Wilson score interval

# ---- Plot ----
barplot(table(your_data$event), main = "event")
