# Your analysis in R: repeated-measures model with a residual covariance structure (mmrm)
# StatExplore result 81f7b6590e0f (2026-12-17T01:28:59); generated from the recorded analysis, not from the current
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
# Recorded view: source file irregular.csv | filters: none
# Long format: one row per subject and time.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("y" = "numeric", "time" = "numeric", "arm" = "character", "subj" = "character"))
stopifnot(all(c("y", "time", "arm", "subj") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$arm <- factor(your_data$arm, levels = c("A", "B"))
your_data$subj <- factor(your_data$subj, levels = c("R001", "R002", "R003", "R004", "R005", "R006", "R007", "R008", "R009", "R010", "R011", "R012", "R013", "R014", "R015", "R016", "R017", "R018", "R019", "R020", "R021", "R022", "R023", "R024", "R025", "R026", "R027", "R028", "R029", "R030", "R031", "R032", "R033", "R034", "R035", "R036", "R037", "R038", "R039", "R040", "R041", "R042", "R043", "R044", "R045", "R046", "R047", "R048", "R049", "R050", "R051", "R052", "R053", "R054", "R055", "R056", "R057", "R058", "R059", "R060"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("y", "time", "arm", "subj"), drop = FALSE]))
stopifnot(nrow(your_data) == 318)   # the sample size of the StatExplore result
# Time basis exactly as StatExplore built it from the declared time time (months; origin 0, form linear):
time_lin <- function(t) t - (0.0)
your_data$subject_f <- factor(as.character(your_data$subj))
your_data$time_value <- as.numeric(your_data$time)
time_levels <- sort(unique(your_data$time_value))   # occasions = the distinct times, in time order
your_data$visit <- factor(paste0("occ", match(your_data$time_value, time_levels)),
  levels = paste0("occ", seq_along(time_levels)))

# ---- Fit ----
fit <- mmrm::mmrm(y ~ time_lin(time) + arm + time_lin(time):arm + sp_exp(time_value | subject_f), data = your_data, reml = TRUE,
  control = mmrm::mmrm_control(method = "Satterthwaite", optimizer_control = list(factr = 1e5, pgtol = 0)))

# ---- Results ----
ct <- summary(fit)$coefficients   # t tests with Satterthwaite df
crit <- qt(1 - (1 - 0.95) / 2, ct[, "df"])
cbind(ct, lower = ct[, "Estimate"] - crit * ct[, "Std. Error"],
  upper = ct[, "Estimate"] + crit * ct[, "Std. Error"])
mmrm::VarCorr(fit)   # residual covariance between occasions (sp_exp: the 2 x 2 template at distance 0 and 1 time unit)
logLik(fit)
