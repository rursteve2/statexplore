# Your analysis in R: linear mixed model (lme4 / lmerTest)
# StatExplore result 8236eb43e12e (2026-12-17T01:30:24); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0, lmerTest 3.2-1, pbkrtest 0.5.5
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4", "lmerTest", "pbkrtest"))
for (pkg in c("lme4", "lmerTest", "pbkrtest")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)
library(lmerTest)
library(pbkrtest)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file synthetic_pain_wards_long.csv | filters: none
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("pain" = "numeric", "week" = "numeric", "arm" = "character", "ward" = "character", "patient" = "character"))
stopifnot(all(c("pain", "week", "arm", "ward", "patient") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$arm <- factor(your_data$arm, levels = c("Control", "Protocol"))
your_data$ward <- factor(your_data$ward, levels = c("W01", "W02", "W03", "W04", "W05", "W06", "W07", "W08", "W09", "W10"))
your_data$patient <- factor(your_data$patient, levels = c("1", "2", "3", "4", "5", "6", "7", "8"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("pain", "week", "arm", "ward", "patient"), drop = FALSE]))
stopifnot(nrow(your_data) == 400)   # the sample size of the StatExplore result
your_data$ward_grp <- factor(as.character(your_data$ward))   # grouping factor ward
your_data$ward_patient_grp <- factor(paste(as.character(your_data$ward), as.character(your_data$patient), sep = " / "))   # ward : patient: patient within ward (nested; IDs may restart in each group)

# ---- Fit ----
fit <- lmerTest::lmer(pain ~ week + arm + week:arm + (1 | ward_grp) + (1 | ward_patient_grp),
  data = your_data, REML = TRUE)

# ---- Results ----
ct <- summary(fit, ddf = "Kenward-Roger")$coefficients   # t tests with Kenward-Roger df
crit <- qt(1 - (1 - 0.95) / 2, ct[, "df"])
cbind(ct, lower = ct[, "Estimate"] - crit * ct[, "Std. Error"],
  upper = ct[, "Estimate"] + crit * ct[, "Std. Error"])
lme4::VarCorr(fit)   # random-effect SDs / correlations and the residual SD
logLik(fit)
