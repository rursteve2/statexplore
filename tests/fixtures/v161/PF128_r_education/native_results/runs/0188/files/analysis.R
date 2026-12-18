# Your analysis in R: model comparison
# StatExplore result b31c73b3c008 (2026-12-17T02:12:11); generated from the recorded analysis, not from the current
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
# Common sample: rows complete on every compared model's variables.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("score (pre)" = "numeric", "log(x)" = "numeric", "grp:a" = "character", "Gr\u00f6\u00dfe" = "character", "back`tick" = "numeric"))
stopifnot(all(c("score (pre)", "log(x)", "grp:a", "Gr\u00f6\u00dfe", "back`tick") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "Gr\u00f6\u00dfe" -> groe_col
#   "back`tick" -> back_tick_col
names(your_data)[match(c("Gr\u00f6\u00dfe", "back`tick"), names(your_data))] <- c("groe_col", "back_tick_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
your_data$groe_col <- factor(your_data$groe_col, levels = c("large", "medium", "small"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "log(x)", "grp:a", "groe_col", "back_tick_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 87)   # the sample size of the StatExplore result

# ---- Model 1: M1 ----
fit1 <- lm(`score (pre)` ~ `log(x)`, data = your_data)

# ---- Model 2: M2 ----
fit2 <- lm(`score (pre)` ~ `log(x)` + `grp:a` + groe_col, data = your_data)

# ---- Model 3: M3 ----
fit3 <- lm(`score (pre)` ~ `log(x)` + back_tick_col, data = your_data)

# ---- Comparison ----
fits <- list("M1" = fit1, "M2" = fit2, "M3" = fit3)
fit_table <- data.frame(n = sapply(fits, nobs), parameters = sapply(fits, function(f) attr(logLik(f), "df")),
  logLik = sapply(fits, function(f) as.numeric(logLik(f))), AIC = sapply(fits, AIC), BIC = sapply(fits, BIC))
fit_table$R2 <- sapply(fits, function(f) summary(f)$r.squared)
fit_table$delta_AIC <- fit_table$AIC - min(fit_table$AIC)   # only meaningful for fits to the same rows
fit_table

# ---- Nested model tests (same rows only) ----
anova(fit1, fit2)   # F test: M1 within M2
anova(fit1, fit3)   # F test: M1 within M3
