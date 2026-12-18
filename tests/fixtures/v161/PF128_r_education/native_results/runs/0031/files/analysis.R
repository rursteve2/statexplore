# Your analysis in R: McNemar test (paired binary)
# StatExplore result a309d3efea64 (2026-12-17T02:10:01); generated from the recorded analysis, not from the current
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
  colClasses = c("b1" = "character", "b2" = "character"))
stopifnot(all(c("b1", "b2") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("b1", "b2"), drop = FALSE]))
stopifnot(nrow(your_data) == 90)   # the sample size of the StatExplore result

# ---- Fit ----
event <- "yes"
first <- as.character(your_data$b1) == event; second <- as.character(your_data$b2) == event
tab <- table(first = factor(first, c(TRUE, FALSE)), second = factor(second, c(TRUE, FALSE)))
b <- tab["TRUE", "FALSE"]; c <- tab["FALSE", "TRUE"]   # discordant pairs
test <- binom.test(b, b + c, 0.5)   # exact McNemar test

# ---- Results ----
tab; test
c(paired_risk_difference = (b - c) / sum(tab), matched_odds_ratio = b / c)

# ---- Plot ----
mosaicplot(tab, main = "Paired outcomes")
