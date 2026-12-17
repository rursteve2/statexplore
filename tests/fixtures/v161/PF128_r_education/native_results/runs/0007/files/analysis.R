# Your analysis in R: factorial ANOVA (Type 3 SS)
# StatExplore result 0191a2b78fa7 (2026-12-17T02:09:38); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): afex 1.5-1, emmeans 2.0.4, car 3.1-5
# Install once if needed (type it yourself in RStudio): install.packages(c("afex", "emmeans", "car"))
for (pkg in c("afex", "emmeans", "car")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(afex)
library(emmeans)
library(car)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("score (pre)" = "numeric", "grp:a" = "character", "Gr\u00f6\u00dfe" = "character"))
stopifnot(all(c("score (pre)", "grp:a", "Gr\u00f6\u00dfe") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "Gr\u00f6\u00dfe" -> groe_col
names(your_data)[match(c("Gr\u00f6\u00dfe"), names(your_data))] <- c("groe_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
your_data$groe_col <- factor(your_data$groe_col, levels = c("large", "medium", "small"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "grp:a", "groe_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 88)   # the sample size of the StatExplore result

# ---- Fit ----
your_data$id <- factor(seq_len(nrow(your_data)))   # one row per participant
fit <- afex::aov_car(`score (pre)` ~ `grp:a` * groe_col + Error(id), data = your_data, type = 3,
  anova_table = list(es = c("pes", "ges")))
fit   # F tests with partial and generalized eta-squared

# ---- Results ----
emm <- emmeans::emmeans(fit, ~ `grp:a`)
summary(emm, level = 0.95)   # estimated marginal means
summary(pairs(emm, adjust = "holm"), infer = c(TRUE, TRUE), level = 0.95)   # pairwise (holm)
emm <- emmeans::emmeans(fit, ~ groe_col)
summary(emm, level = 0.95)   # estimated marginal means
summary(pairs(emm, adjust = "holm"), infer = c(TRUE, TRUE), level = 0.95)   # pairwise (holm)

# ---- Diagnostics ----
car::leveneTest(`score (pre)` ~ interaction(`grp:a`, groe_col), data = your_data, center = median)
res <- residuals(lm(`score (pre)` ~ `grp:a` * groe_col, data = your_data)); qqnorm(res); qqline(res)

# ---- Plot ----
boxplot(`score (pre)` ~ `grp:a` + groe_col, data = your_data)
