# Your analysis in R: linear regression
# StatExplore result 4c9687cf6df7 (2026-12-17T02:10:51); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): car 3.1-5, lmtest 0.9-40
# Install once if needed (type it yourself in RStudio): install.packages(c("car", "lmtest"))
for (pkg in c("car", "lmtest")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(car)
library(lmtest)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file evil.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("x\"); system(\"calc\"); #" = "numeric", "log(x)" = "numeric", "g`r\\p" = "character"))
stopifnot(all(c("x\"); system(\"calc\"); #", "log(x)", "g`r\\p") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "g`r\\p" -> g_r_p_col
names(your_data)[match(c("g`r\\p"), names(your_data))] <- c("g_r_p_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$g_r_p_col <- factor(your_data$g_r_p_col, levels = c("a b", "q\"t"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("x\"); system(\"calc\"); #", "log(x)", "g_r_p_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 60)   # the sample size of the StatExplore result

# ---- Fit ----
fit <- lm(`x"); system("calc"); #` ~ `log(x)` + g_r_p_col, data = your_data)

# ---- Results ----
summary(fit)                     # coefficients, R-squared, overall F test
confint(fit, level = 0.95)      # confidence intervals of the coefficients
drop1(fit, test = "F")          # each term tested by removing it (nested model comparison)

# ---- Diagnostics ----
par(mfrow = c(2, 2)); plot(fit); par(mfrow = c(1, 1))   # residuals, Q-Q, scale-location, leverage
if (nobs(fit) <= 5000) shapiro.test(residuals(fit))   # normality screen of the residuals
lmtest::bptest(fit)   # Breusch-Pagan test of constant variance
car::vif(fit)          # multicollinearity

# ---- Plot ----
plot(fitted(fit), residuals(fit), xlab = "fitted", ylab = "residual"); abline(h = 0, lty = 2)
