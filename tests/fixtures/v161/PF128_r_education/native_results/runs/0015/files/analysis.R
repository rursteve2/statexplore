# Your analysis in R: linear regression with HC3 robust standard errors
# StatExplore result 5ef60ffdd5da (2026-12-17T02:09:54); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): sandwich 3.1-3, lmtest 0.9-40
# Install once if needed (type it yourself in RStudio): install.packages(c("sandwich", "lmtest"))
for (pkg in c("sandwich", "lmtest")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(sandwich)
library(lmtest)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("score (pre)" = "numeric", "grp:a" = "character", "log(x)" = "numeric"))
stopifnot(all(c("score (pre)", "grp:a", "log(x)") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "grp:a", "log(x)"), drop = FALSE]))
stopifnot(nrow(your_data) == 87)   # the sample size of the StatExplore result

# ---- Fit ----
fit <- lm(`score (pre)` ~ `grp:a` + `log(x)`, data = your_data)
V <- sandwich::vcovHC(fit, type = "HC3")   # heteroskedasticity-consistent covariance

# ---- Results ----
lmtest::coeftest(fit, vcov. = V, df = df.residual(fit))   # robust SE, t on the residual df
lmtest::coefci(fit, vcov. = V, df = df.residual(fit), level = 0.95)

# ---- Diagnostics ----
par(mfrow = c(2, 2)); plot(fit); par(mfrow = c(1, 1))   # residuals, Q-Q, scale-location, leverage
if (nobs(fit) <= 5000) shapiro.test(residuals(fit))   # normality screen of the residuals

# ---- Plot ----
plot(fitted(fit), residuals(fit)); abline(h = 0, lty = 2)
