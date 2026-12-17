# Your analysis in R (longitudinal): linear mixed model (lme4 / lmerTest)
# StatExplore result a9107d381817 (2026-12-17T02:12:45); generated from the recorded analysis, not from the current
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
# Recorded view: source file synthetic_hip_mobility.csv | filters: none
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("mobility" = "numeric", "week" = "numeric", "patient" = "character"))
stopifnot(all(c("mobility", "week", "patient") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$patient <- factor(your_data$patient, levels = c("H01", "H02", "H03", "H04", "H05", "H06", "H07", "H08", "H09", "H10", "H11", "H12", "H13", "H14", "H15", "H16", "H17", "H18", "H19", "H20", "H21", "H22", "H23", "H24", "H25", "H26", "H27", "H28", "H29", "H30", "H31", "H32", "H33", "H34", "H35", "H36", "H37", "H38", "H39", "H40", "H41", "H42", "H43", "H44", "H45", "H46", "H47", "H48", "H49", "H50"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("mobility", "week", "patient"), drop = FALSE]))
stopifnot(nrow(your_data) == 269)   # the sample size of the StatExplore result
your_data$patient_grp <- factor(as.character(your_data$patient))   # grouping factor patient
# Time basis exactly as StatExplore built it from the declared time week (weeks; origin 0, form piecewise, knots 4):
week_lin <- function(t) t - (0.0)
week_after_4 <- function(t) pmax(t - (4.0), 0)

# ---- Fit ----
fit <- lmerTest::lmer(mobility ~ week_lin(week) + week_after_4(week) + (1 + week_lin(week) | patient_grp),
  data = your_data, REML = TRUE)

# ---- Results ----
ct <- summary(fit, ddf = "Satterthwaite")$coefficients   # t tests with Satterthwaite df
crit <- qt(1 - (1 - 0.95) / 2, ct[, "df"])
cbind(ct, lower = ct[, "Estimate"] - crit * ct[, "Std. Error"],
  upper = ct[, "Estimate"] + crit * ct[, "Std. Error"])
lme4::VarCorr(fit)   # random-effect SDs / correlations and the residual SD
logLik(fit)
