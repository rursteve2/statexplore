# Your analysis in R: Bland-Altman limits of agreement
# StatExplore result 930653ca673b (2026-12-17T02:17:43); generated from the recorded analysis, not from the current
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
# Recorded view: source file ba_positive.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("A" = "numeric", "B" = "numeric"))
stopifnot(all(c("A", "B") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("A", "B"), drop = FALSE]))
stopifnot(nrow(your_data) == 45)   # the sample size of the StatExplore result

# ---- Fit ----
d <- log(your_data$B) - log(your_data$A)   # log ratio
m <- (your_data$A + your_data$B) / 2; n <- length(d); bias <- mean(d); s <- sd(d)
z <- qnorm(1 - (1 - 0.95) / 2); loa <- bias + c(-1, 1) * z * s; c(bias = bias, sd = s, lower = loa[1], upper = loa[2])
a2 <- (1 - 0.95) / 2; bias_ci <- bias + c(-1, 1) * qt(1 - a2, n - 1) * s / sqrt(n); bias_ci
# exact limit intervals (Carkeet 2015): noncentral t with df n - 1, ncp z sqrt(n)
q <- qt(c(a2, 1 - a2), n - 1, ncp = z * sqrt(n))   # R's noncentral t is accurate for ncp <= 37.62
upper_ci <- bias + s * q / sqrt(n); lower_ci <- bias - s * rev(q) / sqrt(n); rbind(lower_ci, upper_ci)

# ---- Diagnostics ----
summary(lm(d ~ m))$coefficients   # proportional bias (diagnostic only)
summary(lm(abs(d) ~ m))$coefficients   # heteroscedasticity (diagnostic only)
shapiro.test(d)

# ---- Plot ----
plot(m, d, xlab = "pair mean", ylab = "difference (B - A)"); abline(h = c(bias, loa), lty = c(1, 2, 2))
