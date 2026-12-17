# Your analysis in R: quasi-Poisson regression (log link)
# StatExplore result d33a9b2e283d (2026-12-17T01:26:24); generated from the recorded analysis, not from the current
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
  colClasses = c("falls" = "numeric", "log(x)" = "numeric"))
stopifnot(all(c("falls", "log(x)") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("falls", "log(x)"), drop = FALSE]))
stopifnot(nrow(your_data) == 89)   # the sample size of the StatExplore result

# ---- Fit ----
fit <- glm(falls ~ `log(x)`, data = your_data, family = quasipoisson(link = "log"),
  control = glm.control(epsilon = 1e-11, maxit = 200))

# ---- Results ----
phi <- sum(residuals(fit, type = "pearson")^2) / df.residual(fit)   # Pearson dispersion
se <- sqrt(diag(vcov(fit))) * sqrt(phi / summary(fit)$dispersion)   # SE with that dispersion
t <- coef(fit) / se; p <- 2 * pt(-abs(t), df.residual(fit))   # t tests on the residual df
ci <- coef(fit) + outer(se, qt(c((1 - 0.95) / 2, 1 - (1 - 0.95) / 2), df.residual(fit)))
cbind(estimate = coef(fit), se, t, p); exp(cbind(ratio = coef(fit), ci))   # ratios
drop1(fit, test = "F")   # deviance F test of each term

# ---- Diagnostics ----
sum(residuals(fit, type = "pearson")^2) / df.residual(fit)   # dispersion (about 1 for Poisson)
plot(fitted(fit), residuals(fit, type = "deviance")); abline(h = 0, lty = 2)

# ---- Plot ----
plot(your_data$falls, fitted(fit), xlab = "observed", ylab = "fitted"); abline(0, 1, lty = 2)
