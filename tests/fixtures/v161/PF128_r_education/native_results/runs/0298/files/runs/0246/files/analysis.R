# Your analysis in R: generalized linear mixed model (lme4::glmer)
# StatExplore result 3918d56cff99 (2026-12-17T01:30:32); generated from the recorded analysis, not from the current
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
# Recorded view: source file bin_probit.csv | filters: none
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("y" = "numeric", "x" = "numeric", "g" = "character"))
stopifnot(all(c("y", "x", "g") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$g <- factor(your_data$g, levels = c("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39", "40", "41", "42", "43", "44", "45", "46", "47", "48", "49", "50"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("y", "x", "g"), drop = FALSE]))
stopifnot(nrow(your_data) == 500)   # the sample size of the StatExplore result
your_data$y_event <- as.integer(your_data$y == max(your_data$y))   # 1 = event, 0 = otherwise
your_data$g_grp <- factor(as.character(your_data$g))   # grouping factor g

# ---- Fit ----
fit <- lme4::glmer(y_event ~ x + (1 | g_grp),
  data = your_data, family = binomial(link = "probit"), nAGQ = 1L, control = lme4::glmerControl(tolPwrss = 1e-12))

# ---- Results ----
est <- lme4::fixef(fit); se <- sqrt(diag(as.matrix(vcov(fit))))
z <- est / se; crit <- qnorm(1 - (1 - 0.95) / 2)
tab <- cbind(estimate = est, se = se, z = z, p = 2 * pnorm(-abs(z)), lower = est - crit * se, upper = est + crit * se)
tab   # Wald z on the link scale, conditional on the random effects
lme4::VarCorr(fit)   # random-effect SDs / correlations
logLik(fit)
