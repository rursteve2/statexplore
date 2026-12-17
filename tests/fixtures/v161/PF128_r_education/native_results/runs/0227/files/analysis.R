# Your analysis in R: linear mixed model with serially correlated residuals (nlme::lme)
# StatExplore result dc34e5321ba7 (2026-12-17T01:29:01); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): nlme 3.1-171
# Install once if needed (type it yourself in RStudio): install.packages(c("nlme"))
for (pkg in c("nlme")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(nlme)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file balanced.csv | filters: none
# Long format: one row per subject and time.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("y" = "numeric", "week" = "numeric", "arm" = "character", "subj" = "character"))
stopifnot(all(c("y", "week", "arm", "subj") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$arm <- factor(your_data$arm, levels = c("A", "B"))
your_data$subj <- factor(your_data$subj, levels = c("C001", "C002", "C003", "C004", "C005", "C006", "C007", "C008", "C009", "C010", "C011", "C012", "C013", "C014", "C015", "C016", "C017", "C018", "C019", "C020", "C021", "C022", "C023", "C024", "C025", "C026", "C027", "C028", "C029", "C030", "C031", "C032", "C033", "C034", "C035", "C036", "C037", "C038", "C039", "C040", "C041", "C042", "C043", "C044", "C045", "C046", "C047", "C048", "C049", "C050", "C051", "C052", "C053", "C054", "C055", "C056", "C057", "C058", "C059", "C060", "C061", "C062", "C063", "C064", "C065", "C066", "C067", "C068", "C069", "C070", "C071", "C072", "C073", "C074", "C075", "C076", "C077", "C078", "C079", "C080"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("y", "week", "arm", "subj"), drop = FALSE]))
stopifnot(nrow(your_data) == 357)   # the sample size of the StatExplore result
# Time basis exactly as StatExplore built it from the declared time week (weeks; origin 0, form linear):
week_lin <- function(t) t - (0.0)
your_data$subject_f <- factor(as.character(your_data$subj))
your_data$time_value <- as.numeric(your_data$week)
time_levels <- sort(unique(your_data$time_value))   # occasions = the distinct times, in time order
your_data$visit <- factor(paste0("occ", match(your_data$time_value, time_levels)),
  levels = paste0("occ", seq_along(time_levels)))
step <- diff(time_levels)[1]   # equally spaced occasions (checked by StatExplore)
your_data$occ <- as.integer(round((your_data$time_value - time_levels[1]) / step))

# ---- Fit ----
fit <- nlme::lme(y ~ week_lin(week) + arm + week_lin(week):arm, data = your_data, random = ~ 1 | subject_f,
  correlation = nlme::corAR1(form = ~ occ | subject_f), method = "REML")

# ---- Results ----
est <- nlme::fixef(fit); se <- sqrt(diag(vcov(fit)))
crit <- qnorm(1 - (1 - 0.95) / 2)
cbind(estimate = est, se = se, z = est / se, p = 2 * pnorm(-abs(est / se)), lower = est - crit * se, upper = est + crit * se)   # Wald z (no df are invented for nlme)
nlme::getVarCov(fit)   # random-effect covariance (separate from the residual correlation)
fit$modelStruct$corStruct   # residual correlation parameter
logLik(fit)
