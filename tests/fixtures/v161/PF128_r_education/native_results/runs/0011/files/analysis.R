# Your analysis in R: mixed-design ANOVA
# StatExplore result 4d2258c9cd57 (2026-12-17T02:09:49); generated from the recorded analysis, not from the current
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
# Recorded view: source file long.csv | filters: none
# Long format: one row per participant and condition.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("pain" = "numeric", "patient id" = "character", "cond" = "character", "arm" = "character"))
stopifnot(all(c("pain", "patient id", "cond", "arm") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`patient id` <- factor(your_data$`patient id`, levels = c("P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08", "P09", "P10", "P11", "P12", "P13", "P14", "P15", "P16", "P17", "P18", "P19", "P20", "P21", "P22", "P23", "P24", "P25", "P26", "P27", "P28", "P29", "P30", "P31", "P32", "P33", "P34", "P35", "P36", "P37", "P38", "P39", "P40"))
your_data$cond <- factor(your_data$cond, levels = c("A", "B", "C", "D"))
your_data$arm <- factor(your_data$arm, levels = c("new", "usual"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("pain", "patient id", "cond", "arm"), drop = FALSE]))
stopifnot(length(unique(your_data$`patient id`)) == 40)   # participants analysed by StatExplore

# ---- Fit ----
rm_data <- data.frame(id = factor(your_data$`patient id`), y = your_data$pain, cond = your_data$cond, arm = your_data$arm)   # afex needs plain column names
fit <- afex::aov_ez(id = "id", dv = "y", data = rm_data,
  within = c("cond"), between = c("arm"),
  anova_table = list(es = c("pes", "ges"), correction = "GG"))
fit   # within-subject tests with the Greenhouse-Geisser correction

# ---- Results ----
summary(fit)   # Mauchly's test of sphericity and the GG / HF epsilons
emm <- emmeans::emmeans(fit, ~ cond)
summary(emm, level = 0.95)
summary(pairs(emm, adjust = "holm"), infer = c(TRUE, TRUE), level = 0.95)
emm <- emmeans::emmeans(fit, ~ arm)
summary(emm, level = 0.95)
summary(pairs(emm, adjust = "holm"), infer = c(TRUE, TRUE), level = 0.95)

# ---- Plot ----
interaction.plot(rm_data$cond, rm_data$id, rm_data$y, legend = FALSE, xlab = "condition", ylab = "outcome")   # one line per participant
