# Your analysis in R: nonlinear growth model with a random asymptote (nlme::nlme)
# StatExplore result 72590761d55b (2026-12-17T01:29:02); generated from the recorded analysis, not from the current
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
# Recorded view: source file asymp.csv | filters: none
# Long format: one row per subject and time.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("height" = "numeric", "plant" = "character", "day" = "numeric"))
stopifnot(all(c("height", "plant", "day") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$plant <- factor(your_data$plant, levels = c("A01", "A02", "A03", "A04", "A05", "A06", "A07", "A08", "A09", "A10", "A11", "A12", "A13", "A14", "A15", "A16", "A17", "A18", "A19", "A20", "A21", "A22", "A23", "A24", "A25", "A26", "A27", "A28", "A29", "A30", "A31", "A32", "A33", "A34", "A35", "A36", "A37", "A38", "A39", "A40"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("height", "plant", "day"), drop = FALSE]))
stopifnot(nrow(your_data) == 360)   # the sample size of the StatExplore result
your_data$subject_f <- factor(as.character(your_data$plant))

# ---- Fit ----
nl_formula <- height ~ SSasymp(day, Asym, R0, lrc)
start <- getInitial(nl_formula, data = your_data)   # self-starting values on the analysed rows
ctl <- function(ptol) nlme::nlmeControl(tolerance = 1e-8, pnlsTol = ptol, msTol = 1e-10, maxIter = 500L,
  pnlsMaxIter = 100L, msMaxIter = 500L)
fit_at <- function(ptol) nlme::nlme(nl_formula, data = your_data, fixed = Asym + R0 + lrc ~ 1,
  random = Asym ~ 1 | subject_f, start = start, method = "ML", control = ctl(ptol))
fit <- tryCatch(fit_at(1e-8), error = function(e) { if (!grepl("step halving", conditionMessage(e))) stop(e)
  fit_at(1e-4) })   # StatExplore's recorded fallback: looser PNLS tolerance, same model

# ---- Results ----
est <- nlme::fixef(fit); se <- sqrt(diag(vcov(fit)))
crit <- qnorm(1 - (1 - 0.95) / 2)
cbind(estimate = est, se = se, z = est / se, p = 2 * pnorm(-abs(est / se)), lower = est - crit * se, upper = est + crit * se)   # Wald z
nlme::VarCorr(fit)   # asymptote SD and residual SD
logLik(fit)
