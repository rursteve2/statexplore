# Your analysis in R: model comparison
# StatExplore result 4fec1f1e2821 (2026-12-17T01:28:16); generated from the recorded analysis, not from the current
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
# Each model uses its own complete cases (n may differ).
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("score (pre)" = "numeric", "grp:a" = "character", "log(x)" = "numeric", "back`tick" = "numeric"))
stopifnot(all(c("score (pre)", "grp:a", "log(x)", "back`tick") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "back`tick" -> back_tick_col
names(your_data)[match(c("back`tick"), names(your_data))] <- c("back_tick_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))

# ---- Model 1: M1 ----
d1 <- droplevels(na.omit(your_data[, c("score (pre)", "grp:a"), drop = FALSE]))   # this model's complete cases
fit1 <- lm(`score (pre)` ~ `grp:a`, data = d1)

# ---- Model 2: M2 ----
d2 <- droplevels(na.omit(your_data[, c("score (pre)", "grp:a", "log(x)"), drop = FALSE]))   # this model's complete cases
fit2 <- lm(`score (pre)` ~ `grp:a` + `log(x)`, data = d2)

# ---- Model 3: M3 ----
d3 <- droplevels(na.omit(your_data[, c("score (pre)", "grp:a", "back_tick_col"), drop = FALSE]))   # this model's complete cases
fit3 <- lm(`score (pre)` ~ `grp:a` + back_tick_col, data = d3)

# ---- Comparison ----
fits <- list("M1" = fit1, "M2" = fit2, "M3" = fit3)
fit_table <- data.frame(n = sapply(fits, nobs), parameters = sapply(fits, function(f) attr(logLik(f), "df")),
  logLik = sapply(fits, function(f) as.numeric(logLik(f))), AIC = sapply(fits, AIC), BIC = sapply(fits, BIC))
fit_table$R2 <- sapply(fits, function(f) summary(f)$r.squared)
fit_table$delta_AIC <- fit_table$AIC - min(fit_table$AIC)   # only meaningful for fits to the same rows
fit_table

# ---- Nested model tests (same rows only) ----
if (identical(rownames(d1), rownames(d2))) anova(fit1, fit2)   # F test: M1 within M2
if (identical(rownames(d1), rownames(d3))) anova(fit1, fit3)   # F test: M1 within M3
