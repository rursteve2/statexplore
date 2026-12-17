# Your analysis in R: two independent proportions
# StatExplore result 754092ccfcf9 (2026-12-17T02:09:59); generated from the recorded analysis, not from the current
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
  colClasses = c("event" = "character", "grp:a" = "character"))
stopifnot(all(c("event", "grp:a") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$event <- factor(your_data$event, levels = c("event", "none"))
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("event", "grp:a"), drop = FALSE]))

# ---- Fit ----
event <- "event"; groups <- c("control", "therapy \u00e9")
your_data <- your_data[as.character(your_data$`grp:a`) %in% groups, , drop = FALSE]   # the two compared groups
stopifnot(nrow(your_data) == 90)
events <- sapply(groups, function(l) sum(as.character(your_data$`grp:a`) == l & as.character(your_data$event) == event))
n <- sapply(groups, function(l) sum(as.character(your_data$`grp:a`) == l))
test <- prop.test(events, n, alternative = "two.sided", conf.level = 0.95, correct = FALSE)

# ---- Results ----
test   # pooled score test; the interval is the Wald interval of p1 - p2
p <- events / n; c(risk_difference = p[[1]] - p[[2]], risk_ratio = p[[1]] / p[[2]],
  odds_ratio = (p[[1]] / (1 - p[[1]])) / (p[[2]] / (1 - p[[2]])))

# ---- Plot ----
barplot(p, ylim = c(0, 1), ylab = "proportion with the event")
