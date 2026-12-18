# Your analysis in R (longitudinal): linear mixed model (lme4 / lmerTest)
# StatExplore result a94012f2700e (2026-12-17T02:12:42); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0, lmerTest 3.2-1, pbkrtest 0.5.5, splines
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4", "lmerTest", "pbkrtest", "splines"))
for (pkg in c("lme4", "lmerTest", "pbkrtest", "splines")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)
library(lmerTest)
library(pbkrtest)
library(splines)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file growth.csv | filters: none
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("score" = "numeric", "week" = "numeric", "arm" = "character", "sid" = "character"))
stopifnot(all(c("score", "week", "arm", "sid") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$arm <- factor(your_data$arm, levels = c("A", "B"))
your_data$sid <- factor(your_data$sid, levels = c("S001", "S002", "S003", "S004", "S005", "S006", "S007", "S008", "S009", "S010", "S011", "S012", "S013", "S014", "S015", "S016", "S017", "S018", "S019", "S020", "S021", "S022", "S023", "S024", "S025", "S026", "S027", "S028", "S029", "S030", "S031", "S032", "S033", "S034", "S035", "S036", "S037", "S038", "S039", "S040", "S041", "S042", "S043", "S044", "S045", "S046", "S047", "S048", "S049", "S050", "S051", "S052", "S053", "S054", "S055", "S056", "S057", "S058", "S059", "S060"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score", "week", "arm", "sid"), drop = FALSE]))
stopifnot(nrow(your_data) == 358)   # the sample size of the StatExplore result
your_data$sid_grp <- factor(as.character(your_data$sid))   # grouping factor sid
# Time basis exactly as StatExplore built it from the declared time week (weeks; origin 0, form ns, knots 3, 6.5):
week_ns1 <- function(t) as.numeric(splines::ns(t, knots = c(3.0, 6.5), Boundary.knots = c(0.0, 10.0))[, 1L])
week_ns2 <- function(t) as.numeric(splines::ns(t, knots = c(3.0, 6.5), Boundary.knots = c(0.0, 10.0))[, 2L])
week_ns3 <- function(t) as.numeric(splines::ns(t, knots = c(3.0, 6.5), Boundary.knots = c(0.0, 10.0))[, 3L])

# ---- Fit ----
fit <- lmerTest::lmer(score ~ week_ns1(week) + week_ns2(week) + week_ns3(week) + arm + week_ns1(week):arm + week_ns2(week):arm + week_ns3(week):arm + (1 | sid_grp),
  data = your_data, REML = TRUE)

# ---- Results ----
ct <- summary(fit, ddf = "Kenward-Roger")$coefficients   # t tests with Kenward-Roger df
crit <- qt(1 - (1 - 0.95) / 2, ct[, "df"])
cbind(ct, lower = ct[, "Estimate"] - crit * ct[, "Std. Error"],
  upper = ct[, "Estimate"] + crit * ct[, "Std. Error"])
lme4::VarCorr(fit)   # random-effect SDs / correlations and the residual SD
logLik(fit)
