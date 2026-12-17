# Your analysis in R: binary logistic mixed model (lme4::glmer)
# StatExplore result 4ac3c04aa971 (2026-12-17T02:10:24); generated from the recorded analysis, not from the current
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
# Recorded view: source file long.csv | filters: none
# Long format: one row per participant and occasion.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("high_pain" = "character", "patient id" = "character", "time" = "numeric", "arm" = "character"))
stopifnot(all(c("high_pain", "patient id", "time", "arm") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$high_pain <- factor(your_data$high_pain, levels = c("high", "low"))
your_data$`patient id` <- factor(your_data$`patient id`, levels = c("P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08", "P09", "P10", "P11", "P12", "P13", "P14", "P15", "P16", "P17", "P18", "P19", "P20", "P21", "P22", "P23", "P24", "P25", "P26", "P27", "P28", "P29", "P30", "P31", "P32", "P33", "P34", "P35", "P36", "P37", "P38", "P39", "P40"))
your_data$arm <- factor(your_data$arm, levels = c("new", "usual"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("high_pain", "patient id", "time", "arm"), drop = FALSE]))
stopifnot(nrow(your_data) == 160)   # the sample size of the StatExplore result
your_data$id <- factor(your_data$`patient id`)   # participant
your_data$time_num <- your_data$time
your_data$time <- your_data$time_num
your_data$occasion <- as.integer(factor(your_data$time_num))   # observed-occasion index
your_data <- your_data[order(your_data$id, your_data$time_num), ]   # sorted by participant and time
your_data$y <- as.integer(as.character(your_data$high_pain) == "high")   # 1 = "high"

# ---- Fit ----
fit <- lme4::glmer(y ~ time + arm + time:arm + (1 | id), data = your_data, family = binomial(), nAGQ = 1)

# ---- Results ----
summary(fit)   # log-odds (conditional on the random effects), Wald z tests
exp(cbind(odds_ratio = lme4::fixef(fit), confint(fit, parm = "beta_", method = "Wald", level = 0.95)))

# ---- Diagnostics ----
lme4::VarCorr(fit)

# ---- Plot ----
interaction.plot(your_data$time_num, your_data$id, as.numeric(your_data$y), legend = FALSE, xlab = "time", ylab = "outcome")   # individual trajectories
