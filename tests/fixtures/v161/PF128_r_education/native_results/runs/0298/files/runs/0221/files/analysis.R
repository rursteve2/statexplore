# Your analysis in R: repeated-measures model with a residual covariance structure (mmrm)
# StatExplore result 793a41bb0d07 (2026-12-17T01:28:54); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): mmrm 0.3.19
# Install once if needed (type it yourself in RStudio): install.packages(c("mmrm"))
for (pkg in c("mmrm")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(mmrm)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file synthetic_bp_visits.csv | filters: none
# Long format: one row per subject and time.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("sbp" = "numeric", "month" = "numeric", "arm" = "character", "patient" = "character"))
stopifnot(all(c("sbp", "month", "arm", "patient") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$arm <- factor(your_data$arm, levels = c("Placebo", "Treatment"))
your_data$patient <- factor(your_data$patient, levels = c("B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B09", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18", "B19", "B20", "B21", "B22", "B23", "B24", "B25", "B26", "B27", "B28", "B29", "B30", "B31", "B32", "B33", "B34", "B35", "B36", "B37", "B38", "B39", "B40", "B41", "B42", "B43", "B44", "B45", "B46", "B47", "B48", "B49", "B50", "B51", "B52", "B53", "B54", "B55", "B56", "B57", "B58", "B59", "B60"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("sbp", "month", "arm", "patient"), drop = FALSE]))
stopifnot(nrow(your_data) == 346)   # the sample size of the StatExplore result
# Time basis exactly as StatExplore built it from the declared time month (months; origin 0, form linear):
month_lin <- function(t) t - (0.0)
your_data$subject_f <- factor(as.character(your_data$patient))
your_data$time_value <- as.numeric(your_data$month)
time_levels <- sort(unique(your_data$time_value))   # occasions = the distinct times, in time order
your_data$visit <- factor(paste0("occ", match(your_data$time_value, time_levels)),
  levels = paste0("occ", seq_along(time_levels)))

# ---- Fit ----
fit <- mmrm::mmrm(sbp ~ month_lin(month) + arm + month_lin(month):arm + ar1(visit | subject_f), data = your_data, reml = TRUE,
  control = mmrm::mmrm_control(method = "Satterthwaite", optimizer_control = list(factr = 1e5, pgtol = 0)))

# ---- Results ----
ct <- summary(fit)$coefficients   # t tests with Satterthwaite df
crit <- qt(1 - (1 - 0.95) / 2, ct[, "df"])
cbind(ct, lower = ct[, "Estimate"] - crit * ct[, "Std. Error"],
  upper = ct[, "Estimate"] + crit * ct[, "Std. Error"])
mmrm::VarCorr(fit)   # residual covariance between occasions
logLik(fit)
