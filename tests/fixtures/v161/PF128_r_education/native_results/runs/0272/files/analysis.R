# Your analysis in R: Cronbach's alpha with item analysis
# StatExplore result 52c05c83e8ae (2026-12-17T01:33:25); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): psych 2.6.9
# Install once if needed (type it yourself in RStudio): install.packages(c("psych"))
for (pkg in c("psych")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(psych)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file tau300.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("t1" = "numeric", "t2" = "numeric", "t3" = "numeric", "t4" = "numeric", "t5" = "numeric", "t6" = "numeric"))
stopifnot(all(c("t1", "t2", "t3", "t4", "t5", "t6") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("t1", "t2", "t3", "t4", "t5", "t6"), drop = FALSE]))
stopifnot(nrow(your_data) == 294)   # the sample size of the StatExplore result
X <- as.matrix(your_data[, c("t1", "t2", "t3", "t4", "t5", "t6")])   # items in the declared order; listwise complete cases

# ---- Fit ----
rel <- psych::alpha(as.data.frame(X), check.keys = FALSE, warnings = FALSE)
rel$total[, c("raw_alpha", "std.alpha")]   # raw and standardized alpha
rel$item.stats$r.drop    # corrected item-total (item-rest) correlations
rel$alpha.drop$raw_alpha # alpha if the item is deleted (same respondents)

# ---- Interval ----
a <- rel$total$raw_alpha; n <- nrow(X); k <- ncol(X); a2 <- (1 - 0.95) / 2
feldt <- 1 - (1 - a) * qf(c(1 - a2, a2), n - 1, (n - 1) * (k - 1))   # Feldt (1965) F interval
feldt
alpha_raw <- function(X) { S <- cov(X); k <- ncol(X); k / (k - 1) * (1 - sum(diag(S)) / sum(S)) }
