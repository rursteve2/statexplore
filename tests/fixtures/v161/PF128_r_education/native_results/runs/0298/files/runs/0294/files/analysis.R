# Your analysis in R: Lin's concordance correlation
# StatExplore result e6d278faecf7 (2026-12-17T01:33:38); generated from the recorded analysis, not from the current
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
# Recorded view: source file ccc_pairs.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("X" = "numeric", "Y" = "numeric"))
stopifnot(all(c("X", "Y") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("X", "Y"), drop = FALSE]))
stopifnot(nrow(your_data) == 35)   # the sample size of the StatExplore result

# ---- Fit ----
x <- your_data$X; y <- your_data$Y; n <- length(x)
sx2 <- mean((x - mean(x))^2); sy2 <- mean((y - mean(y))^2); sxy <- mean((x - mean(x)) * (y - mean(y)))   # n denominators
ccc <- 2 * sxy / (sx2 + sy2 + (mean(x) - mean(y))^2); r <- sxy / sqrt(sx2 * sy2); u <- (mean(x) - mean(y)) / (sx2 * sy2)^0.25
vz <- ((1 - r^2) * ccc^2 / ((1 - ccc^2) * r^2) + 2 * ccc^3 * (1 - ccc) * u^2 / (r * (1 - ccc^2)^2) -
  ccc^4 * u^4 / (2 * r^2 * (1 - ccc^2)^2)) / (n - 2)   # Lin (1989)
ci <- tanh(atanh(ccc) + c(-1, 1) * qnorm(1 - (1 - 0.95) / 2) * sqrt(vz)); c(ccc = ccc, lower = ci[1], upper = ci[2])
cor.test(x, y, conf.level = 0.95)   # Pearson r: association, not agreement
