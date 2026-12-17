# Your analysis in R: equivalence test (TOST)
# StatExplore result 662b0ee9d2ca (2026-12-17T02:10:07); generated from the recorded analysis, not from the current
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
  colClasses = c("score (pre)" = "numeric", "grp:a" = "character"))
stopifnot(all(c("score (pre)", "grp:a") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "grp:a"), drop = FALSE]))

# ---- Fit ----
a <- your_data$`score (pre)`[as.character(your_data$`grp:a`) == "control"]   # first group
b <- your_data$`score (pre)`[as.character(your_data$`grp:a`) == "therapy \u00e9"]   # second group
tt <- function(m, alt, level = 0.95) t.test(a, b, mu = m, alternative = alt, var.equal = FALSE,
  conf.level = level)   # Welch
lower <- -6; upper <- 6; alpha <- 0.05   # prespecified margins (raw units)
p_lower <- tt(lower, "greater")$p.value   # H0: difference <= lower
p_upper <- tt(upper, "less")$p.value      # H0: difference >= upper

# ---- Results ----
estimate <- mean(a) - mean(b); estimate
c(p_lower = p_lower, p_upper = p_upper, p_tost = max(p_lower, p_upper))   # equivalence: both < alpha
tt(0, "two.sided", level = 1 - 2 * alpha)$conf.int   # inside (lower, upper) <=> equivalence

# ---- Plot ----
ci <- tt(0, "two.sided", level = 1 - 2 * alpha)$conf.int
plot(estimate, 1, xlim = range(c(ci, lower, upper)), yaxt = "n", ylab = "", xlab = "difference")
segments(ci[1], 1, ci[2], 1); abline(v = c(lower, upper), lty = 2)
