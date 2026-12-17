# Your analysis in R: ANCOVA
# StatExplore result 124480fe9049 (2026-12-17T02:09:44); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): afex 1.5-1, emmeans 2.0.4
# Install once if needed (type it yourself in RStudio): install.packages(c("afex", "emmeans"))
for (pkg in c("afex", "emmeans")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(afex)
library(emmeans)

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
for (v in c("log(x)")) your_data[[v]] <- your_data[[v]] - mean(your_data[[v]])   # mean-centre the covariates
your_data$id <- factor(seq_len(nrow(your_data)))
fit <- afex::aov_car(`score (pre)` ~ `grp:a` + `log(x)` + Error(id), data = your_data, type = 3, factorize = FALSE,
  anova_table = list(es = c("pes", "ges")))
fit

# ---- Results ----
emm <- emmeans::emmeans(fit, ~ `grp:a`)   # adjusted means at the covariate means
summary(emm, level = 0.95)
summary(pairs(emm, adjust = "holm"), infer = c(TRUE, TRUE), level = 0.95)

# ---- Diagnostics ----
anova(lm(`score (pre)` ~ `grp:a` + `log(x)`, data = your_data),
      lm(`score (pre)` ~ (`grp:a`) * (`log(x)`), data = your_data))   # homogeneity of regression slopes

# ---- Plot ----
plot(your_data$`log(x)`, your_data$`score (pre)`, col = as.integer(your_data$`grp:a`), xlab = "covariate (centred)", ylab = "score (pre)")
