# Your analysis in R: Poisson regression (log link)
# StatExplore result 24daab742c2f (2026-12-17T01:26:23); generated from the recorded analysis, not from the current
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
  colClasses = c("falls" = "numeric", "log(x)" = "numeric", "grp:a" = "character", "days" = "numeric"))
stopifnot(all(c("falls", "log(x)", "grp:a", "days") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("falls", "log(x)", "grp:a", "days"), drop = FALSE]))
stopifnot(nrow(your_data) == 89)   # the sample size of the StatExplore result

# ---- Fit ----
fit <- glm(falls ~ `log(x)` + `grp:a` + offset(log(days)), data = your_data, family = poisson(link = "log"),
  control = glm.control(epsilon = 1e-11, maxit = 200))

# ---- Results ----
summary(fit)   # z tests (dispersion 1)
ci <- confint.default(fit, level = 0.95)   # Wald intervals on the log scale
exp(cbind(ratio = coef(fit), ci))   # rate ratios
drop1(fit, test = "LRT")   # likelihood-ratio test of each term

# ---- Diagnostics ----
sum(residuals(fit, type = "pearson")^2) / df.residual(fit)   # dispersion (about 1 for Poisson)
plot(fitted(fit), residuals(fit, type = "deviance")); abline(h = 0, lty = 2)

# ---- Plot ----
plot(your_data$falls, fitted(fit), xlab = "observed", ylab = "fitted"); abline(0, 1, lty = 2)
