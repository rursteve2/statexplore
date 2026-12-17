# Your analysis in R: survey-weighted linear regression
# StatExplore result d3d2ffbf6981 (2026-12-17T02:10:36); generated from the recorded analysis, not from the current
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
  colClasses = c("bmi" = "numeric", "age" = "numeric", "wt" = "numeric", "rw1" = "numeric", "rw2" = "numeric", "rw3" = "numeric", "rw4" = "numeric", "rw5" = "numeric", "rw6" = "numeric", "rw7" = "numeric", "rw8" = "numeric"))
stopifnot(all(c("bmi", "age", "wt", "rw1", "rw2", "rw3", "rw4", "rw5", "rw6", "rw7", "rw8") %in% names(your_data)))   # every analysis column is present

# ---- Design ----
options(survey.lonely.psu = "fail")   # explicit single-PSU policy
des_rows <- complete.cases(your_data[, c("wt", "rw1", "rw2", "rw3", "rw4", "rw5", "rw6", "rw7", "rw8"), drop = FALSE])
your_data <- your_data[des_rows, , drop = FALSE]   # rows with complete design information
stopifnot(all(your_data$wt >= 0))
des <- svrepdesign(data = your_data, repweights = your_data[, c("rw1", "rw2", "rw3", "rw4", "rw5", "rw6", "rw7", "rw8")],
  weights = ~wt, type = "JK1", combined.weights = TRUE)
keep <- complete.cases(your_data[, c("bmi", "age"), drop = FALSE])
sub <- subset(des, keep)   # domain analysis: the full design is kept for the variance
stopifnot(sum(keep) == 240)

# ---- Fit ----
fit <- svyglm(bmi ~ age, design = sub)

# ---- Results ----
summary(fit)   # design-based SE, t tests on the design df
confint(fit, level = 0.95)
regTermTest(fit, ~age)   # design-based Wald F test of the term
