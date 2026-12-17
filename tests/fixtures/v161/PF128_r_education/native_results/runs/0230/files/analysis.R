# Your analysis in R: nonlinear growth model with a random asymptote (nlme::nlme)
# StatExplore result c30e695f28f5 (2026-12-17T02:13:00); generated from the recorded analysis, not from the current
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
# Recorded view: source file logis.csv | filters: none
# Long format: one row per subject and time.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("size" = "numeric", "unit" = "character", "day" = "numeric"))
stopifnot(all(c("size", "unit", "day") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$unit <- factor(your_data$unit, levels = c("L01", "L02", "L03", "L04", "L05", "L06", "L07", "L08", "L09", "L10", "L11", "L12", "L13", "L14", "L15", "L16", "L17", "L18", "L19", "L20", "L21", "L22", "L23", "L24", "L25", "L26", "L27", "L28", "L29", "L30", "L31", "L32", "L33", "L34", "L35", "L36", "L37", "L38", "L39", "L40"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("size", "unit", "day"), drop = FALSE]))
stopifnot(nrow(your_data) == 600)   # the sample size of the StatExplore result
your_data$subject_f <- factor(as.character(your_data$unit))

# ---- Fit ----
nl_formula <- size ~ SSlogis(day, Asym, xmid, scal)
start <- getInitial(nl_formula, data = your_data)   # self-starting values on the analysed rows
ctl <- function(ptol) nlme::nlmeControl(tolerance = 1e-8, pnlsTol = ptol, msTol = 1e-10, maxIter = 500L,
  pnlsMaxIter = 100L, msMaxIter = 500L)
fit_at <- function(ptol) nlme::nlme(nl_formula, data = your_data, fixed = Asym + xmid + scal ~ 1,
  random = Asym ~ 1 | subject_f, start = start, method = "ML", control = ctl(ptol))
fit <- tryCatch(fit_at(1e-8), error = function(e) { if (!grepl("step halving", conditionMessage(e))) stop(e)
  fit_at(1e-4) })   # StatExplore's recorded fallback: looser PNLS tolerance, same model

# ---- Results ----
est <- nlme::fixef(fit); se <- sqrt(diag(vcov(fit)))
crit <- qnorm(1 - (1 - 0.95) / 2)
cbind(estimate = est, se = se, z = est / se, p = 2 * pnorm(-abs(est / se)), lower = est - crit * se, upper = est + crit * se)   # Wald z
nlme::VarCorr(fit)   # asymptote SD and residual SD
logLik(fit)
