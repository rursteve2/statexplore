# Your analysis in R: comparison of time specifications
# StatExplore result 1d486f6ef009 (2026-12-17T01:28:12); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0, lmerTest 3.2-1
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4", "lmerTest"))
for (pkg in c("lme4", "lmerTest")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)
library(lmerTest)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file long.csv | filters: none
# Long format: one row per participant and occasion.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("pain" = "numeric", "patient id" = "character", "time" = "numeric", "arm" = "character"))
stopifnot(all(c("pain", "patient id", "time", "arm") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`patient id` <- factor(your_data$`patient id`, levels = c("P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08", "P09", "P10", "P11", "P12", "P13", "P14", "P15", "P16", "P17", "P18", "P19", "P20", "P21", "P22", "P23", "P24", "P25", "P26", "P27", "P28", "P29", "P30", "P31", "P32", "P33", "P34", "P35", "P36", "P37", "P38", "P39", "P40"))
your_data$arm <- factor(your_data$arm, levels = c("new", "usual"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("pain", "patient id", "time", "arm"), drop = FALSE]))
stopifnot(nrow(your_data) == 160)   # the sample size of the StatExplore result
your_data$id <- factor(your_data$`patient id`)   # participant
your_data$time_num <- your_data$time
your_data$time <- your_data$time_num
your_data$occasion <- as.integer(factor(your_data$time_num))   # observed-occasion index
your_data <- your_data[order(your_data$id, your_data$time_num), ]   # sorted by participant and time

# ---- Variant 1: Continuous (linear) ----
fit1 <- lmerTest::lmer(pain ~ time + arm + time:arm + (1 + time | id), data = your_data, REML = FALSE)

# ---- Variant 2: Continuous (quadratic) ----
fit2 <- lmerTest::lmer(pain ~ poly(time, 2, raw = TRUE) + arm + poly(time, 2, raw = TRUE):arm + (1 + time_num | id), data = your_data, REML = FALSE)

# ---- Variant 3: Categorical (one mean per occasion) ----
# this variant codes the data differently: read them again
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file long.csv | filters: none
# Long format: one row per participant and occasion.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("pain" = "numeric", "patient id" = "character", "time" = "numeric", "arm" = "character"))
stopifnot(all(c("pain", "patient id", "time", "arm") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`patient id` <- factor(your_data$`patient id`, levels = c("P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08", "P09", "P10", "P11", "P12", "P13", "P14", "P15", "P16", "P17", "P18", "P19", "P20", "P21", "P22", "P23", "P24", "P25", "P26", "P27", "P28", "P29", "P30", "P31", "P32", "P33", "P34", "P35", "P36", "P37", "P38", "P39", "P40"))
your_data$arm <- factor(your_data$arm, levels = c("new", "usual"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("pain", "patient id", "time", "arm"), drop = FALSE]))
stopifnot(nrow(your_data) == 160)   # the sample size of the StatExplore result
your_data$id <- factor(your_data$`patient id`)   # participant
your_data$time_num <- your_data$time
your_data$time <- droplevels(factor(your_data$time))   # one mean per occasion
your_data$occasion <- as.integer(factor(your_data$time_num))   # observed-occasion index
your_data <- your_data[order(your_data$id, your_data$time_num), ]   # sorted by participant and time
fit3 <- lmerTest::lmer(pain ~ time + arm + time:arm + (1 + time_num | id), data = your_data, REML = FALSE)

# ---- Comparison ----
fits <- list("Continuous (linear)" = fit1, "Continuous (quadratic)" = fit2, "Categorical (one mean per occasion)" = fit3)
data.frame(logLik = sapply(fits, function(f) as.numeric(logLik(f))),
  parameters = sapply(fits, function(f) attr(logLik(f), "df")),
  AIC = sapply(fits, AIC), BIC = sapply(fits, BIC))   # lower AIC / BIC = better (same rows)

# ---- Likelihood-ratio statistics ----
LR <- 2 * (as.numeric(logLik(fit2)) - as.numeric(logLik(fit1)))   # Continuous (linear) within Continuous (quadratic)
c(LR = LR, df = attr(logLik(fit2), "df") - attr(logLik(fit1), "df"))
LR <- 2 * (as.numeric(logLik(fit3)) - as.numeric(logLik(fit1)))   # Continuous (linear) within Categorical (one mean per occasion)
c(LR = LR, df = attr(logLik(fit3), "df") - attr(logLik(fit1), "df"))
LR <- 2 * (as.numeric(logLik(fit3)) - as.numeric(logLik(fit2)))   # Continuous (quadratic) within Categorical (one mean per occasion)
c(LR = LR, df = attr(logLik(fit3), "df") - attr(logLik(fit2), "df"))
