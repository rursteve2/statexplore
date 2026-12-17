# Your analysis in R: binary logistic regression
# StatExplore result 1565677532e7 (2026-12-17T02:10:09); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): detectseparation 0.4.0
# Install once if needed (type it yourself in RStudio): install.packages(c("detectseparation"))
for (pkg in c("detectseparation")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(detectseparation)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("event" = "character", "log(x)" = "numeric", "grp:a" = "character"))
stopifnot(all(c("event", "log(x)", "grp:a") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$event <- factor(your_data$event, levels = c("event", "none"))
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("event", "log(x)", "grp:a"), drop = FALSE]))
stopifnot(nrow(your_data) == 89)   # the sample size of the StatExplore result

# ---- Fit ----
your_data$event <- as.integer(as.character(your_data$event) == "event")   # 1 = "event" (the modelled event)
fit <- glm(event ~ `log(x)` + `grp:a`, data = your_data, family = binomial())

# ---- Results ----
summary(fit)                         # log-odds coefficients, Wald z tests
ci <- confint(fit, level = 0.95)   # profile-likelihood intervals
exp(cbind(odds_ratio = coef(fit), ci))  # odds ratios
drop1(fit, test = "LRT")             # likelihood-ratio test of each term

# ---- Diagnostics ----
glm(event ~ `log(x)` + `grp:a`, data = your_data, family = binomial(),
    method = detectseparation::detect_separation)   # separation check (infinite estimates?)
c(events = sum(your_data$event), non_events = sum(1 - your_data$event))

# ---- Plot ----
boxplot(fitted(fit) ~ your_data$event, xlab = "observed event", ylab = "predicted probability")
