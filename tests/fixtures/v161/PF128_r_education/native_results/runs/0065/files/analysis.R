# Your analysis in R: survey-weighted logistic regression
# StatExplore result 8e3d029416b5 (2026-12-17T01:26:44); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): survey 4.5
# Install once if needed (type it yourself in RStudio): install.packages(c("survey"))
for (pkg in c("survey")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(survey)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file survey.csv | filters: none
# All rows of the recorded view: the design uses every row with design information; the analysis is a domain (subset) of that design, never a filtered copy of the data.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("obese" = "character", "age" = "numeric", "sex" = "character", "wt" = "numeric", "psu" = "numeric", "stratum" = "character"))
stopifnot(all(c("obese", "age", "sex", "wt", "psu", "stratum") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$obese <- factor(your_data$obese, levels = c("no", "yes"))
your_data$sex <- factor(your_data$sex, levels = c("female", "male"))
your_data$stratum <- factor(your_data$stratum, levels = c("1", "2", "3", "4"))

# ---- Design ----
options(survey.lonely.psu = "fail")   # explicit single-PSU policy
des_rows <- complete.cases(your_data[, c("wt", "psu", "stratum"), drop = FALSE])
your_data <- your_data[des_rows, , drop = FALSE]   # rows with complete design information
your_data$obese <- droplevels(your_data$obese)
your_data$sex <- droplevels(your_data$sex)
stopifnot(all(your_data$wt >= 0))
des <- svydesign(ids = ~psu, strata = ~stratum, weights = ~wt,
  fpc = NULL, nest = TRUE, data = your_data)
keep <- complete.cases(your_data[, c("obese", "age", "sex"), drop = FALSE])
sub <- subset(des, keep)   # domain analysis: the full design is kept for the variance
stopifnot(sum(keep) == 240)

# ---- Fit ----
lv <- levels(droplevels(your_data$obese[keep]))
sub <- update(sub, event = as.integer(obese == lv[2]))   # event = second category
fit <- svyglm(event ~ age + sex, design = sub, family = quasibinomial())

# ---- Results ----
summary(fit)   # design-based SE, t tests on the design df
confint(fit, level = 0.95)
exp(cbind(odds_ratio = coef(fit), confint(fit, level = 0.95)))
regTermTest(fit, ~age)   # design-based Wald F test of the term
regTermTest(fit, ~sex)   # design-based Wald F test of the term
