# Your analysis in R: model comparison
# StatExplore result 17f2e811dfbb (2026-12-17T01:28:17); generated from the recorded analysis, not from the current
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
  colClasses = c("event" = "character", "log(x)" = "numeric", "grp:a" = "character"))
stopifnot(all(c("event", "log(x)", "grp:a") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$event <- factor(your_data$event, levels = c("event", "none"))
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("event", "log(x)", "grp:a"), drop = FALSE]))
stopifnot(nrow(your_data) == 89)   # the sample size of the StatExplore result

# ---- Model 1: M1 ----
your_data$event <- as.integer(as.character(your_data[["event"]]) == "none")   # 1 = "none"
fit1 <- glm(event ~ `log(x)`, data = your_data, family = binomial())

# ---- Model 2: M2 ----
fit2 <- glm(event ~ `log(x)` + `grp:a`, data = your_data, family = binomial())

# ---- Comparison ----
fits <- list("M1" = fit1, "M2" = fit2)
fit_table <- data.frame(n = sapply(fits, nobs), parameters = sapply(fits, function(f) attr(logLik(f), "df")),
  logLik = sapply(fits, function(f) as.numeric(logLik(f))), AIC = sapply(fits, AIC), BIC = sapply(fits, BIC))
fit_table$delta_AIC <- fit_table$AIC - min(fit_table$AIC)   # only meaningful for fits to the same rows
fit_table

# ---- Nested model tests (same rows only) ----
LR <- 2 * (as.numeric(logLik(fit2)) - as.numeric(logLik(fit1)))   # M1 within M2
df <- attr(logLik(fit2), "df") - attr(logLik(fit1), "df")
c(LR = LR, df = df, p = pchisq(max(LR, 0), df, lower.tail = FALSE))
