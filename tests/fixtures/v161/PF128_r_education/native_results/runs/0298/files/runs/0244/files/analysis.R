# Your analysis in R: generalized linear mixed model (lme4::glmer)
# StatExplore result f24b10a20e65 (2026-12-17T01:30:29); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4"))
for (pkg in c("lme4")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file synthetic_falls_wards.csv | filters: none
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("falls" = "numeric", "patient_days" = "numeric", "programme" = "character", "staffing" = "numeric", "ward" = "character"))
stopifnot(all(c("falls", "patient_days", "programme", "staffing", "ward") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$programme <- factor(your_data$programme, levels = c("No", "Yes"))
your_data$ward <- factor(your_data$ward, levels = c("W01", "W02", "W03", "W04", "W05", "W06", "W07", "W08", "W09", "W10", "W11", "W12", "W13", "W14", "W15", "W16", "W17", "W18", "W19", "W20"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("falls", "patient_days", "programme", "staffing", "ward"), drop = FALSE]))
stopifnot(nrow(your_data) == 240)   # the sample size of the StatExplore result
your_data$ward_grp <- factor(as.character(your_data$ward))   # grouping factor ward

# ---- Fit ----
fit <- lme4::glmer(falls ~ programme + staffing + offset(log(patient_days)) + (1 | ward_grp),
  data = your_data, family = poisson(link = "log"), nAGQ = 1L, control = lme4::glmerControl(tolPwrss = 1e-12))

# ---- Results ----
est <- lme4::fixef(fit); se <- sqrt(diag(as.matrix(vcov(fit))))
z <- est / se; crit <- qnorm(1 - (1 - 0.95) / 2)
tab <- cbind(estimate = est, se = se, z = z, p = 2 * pnorm(-abs(z)), lower = est - crit * se, upper = est + crit * se)
tab   # Wald z on the link scale, conditional on the random effects
exp(tab[, c("estimate", "lower", "upper")])   # rate ratios (conditional)
lme4::VarCorr(fit)   # random-effect SDs / correlations
logLik(fit)
