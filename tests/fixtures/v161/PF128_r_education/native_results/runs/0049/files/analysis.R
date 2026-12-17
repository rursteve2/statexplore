# Your analysis in R: multinomial logistic regression
# StatExplore result 6aa9c380b3d9 (2026-12-17T01:26:23); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): nnet 7.3-21
# Install once if needed (type it yourself in RStudio): install.packages(c("nnet"))
for (pkg in c("nnet")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(nnet)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("travel" = "character", "log(x)" = "numeric"))
stopifnot(all(c("travel", "log(x)") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$travel <- factor(your_data$travel, levels = c("bike", "bus", "car"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("travel", "log(x)"), drop = FALSE]))
stopifnot(nrow(your_data) == 89)   # the sample size of the StatExplore result
your_data$travel <- relevel(droplevels(factor(as.character(your_data$travel), levels = c("bike", "bus", "car"))), ref = "bike")   # baseline category

# ---- Fit ----
fit <- nnet::multinom(travel ~ `log(x)`, data = your_data, Hess = TRUE, maxit = 1000,
  reltol = 1e-14, trace = FALSE)
stopifnot(fit$convergence == 0)   # converged; StatExplore also verifies the maximum-likelihood optimum

# ---- Results ----
b <- coef(fit); se <- summary(fit)$standard.errors
z <- b / se; p <- 2 * pnorm(-abs(z))   # Wald z tests, one row per non-reference category
b; se; p
exp(b)   # relative-risk ratios against bike

# ---- Plot ----
barplot(table(your_data[["travel"]]), main = "Outcome categories")
