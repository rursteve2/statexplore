# Your analysis in R (longitudinal): linear mixed model (lme4 / lmerTest)
# StatExplore result 2359fcc14c24 (2026-12-17T01:28:50); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0, lmerTest 3.2-1
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4", "lmerTest"))
for (pkg in c("lme4", "lmerTest")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)
library(lmerTest)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file synthetic_typing_wb.csv | filters: none | derived: speed_within_typist = center_within(speed); speed_mean_typist = group_mean(speed)
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("errors" = "numeric", "speed_within_typist" = "numeric", "speed_mean_typist" = "numeric", "experience" = "numeric", "typist" = "character"))
stopifnot(all(c("errors", "speed_within_typist", "speed_mean_typist", "experience", "typist") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$typist <- factor(your_data$typist, levels = c("T01", "T02", "T03", "T04", "T05", "T06", "T07", "T08", "T09", "T10", "T11", "T12", "T13", "T14", "T15", "T16", "T17", "T18", "T19", "T20", "T21", "T22", "T23", "T24", "T25", "T26", "T27", "T28", "T29", "T30", "T31", "T32", "T33", "T34", "T35", "T36", "T37", "T38", "T39", "T40"))
# Within / between components recomputed exactly as StatExplore derived them (D04): the group means use
# every eligible row of the data view, before the complete-case selection of the model.
d04_eligible <- function(e) { e[is.na(e)] <- FALSE; e }
d04_derive <- function(op, x, g, e, weight) {
  x <- as.numeric(x); n <- length(x); ok <- e & !is.na(x)
  if (op == "center_grand" && weight == "observation") { out <- x - mean(x[ok]); out[!e] <- NA_real_; return(out) }
  ge <- e & !is.na(g)
  u <- unique(g[ok & !is.na(g)])
  gi <- match(g, u)
  gm_by <- vapply(seq_along(u), function(i) mean(x[ok & !is.na(gi) & gi == i]), 0)
  gm <- rep(NA_real_, n); sel <- ge & !is.na(gi); gm[sel] <- gm_by[gi[sel]]
  out <- rep(NA_real_, n)
  if (op == "group_mean") { out[ge] <- gm[ge]; return(out) }
  if (op == "center_within") { out[ge] <- x[ge] - gm[ge]; return(out) }
  grand <- if (weight == "observation") mean(x[ok]) else mean(gm_by)
  if (op == "center_grand") { out <- x - grand; out[!e] <- NA_real_; return(out) }
  out[ge] <- gm[ge] - grand
  out
}
your_data$speed_within_typist <- d04_derive("center_within", your_data$speed, g = your_data$typist, e = rep(TRUE, nrow(your_data)), weight = "observation")
your_data$speed_mean_typist <- d04_derive("group_mean", your_data$speed, g = your_data$typist, e = rep(TRUE, nrow(your_data)), weight = "observation")
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("errors", "speed_within_typist", "speed_mean_typist", "experience", "typist"), drop = FALSE]))
stopifnot(nrow(your_data) == 293)   # the sample size of the StatExplore result
your_data$typist_grp <- factor(as.character(your_data$typist))   # grouping factor typist

# ---- Fit ----
fit <- lmerTest::lmer(errors ~ speed_within_typist + speed_mean_typist + experience + (1 | typist_grp),
  data = your_data, REML = TRUE)

# ---- Results ----
ct <- summary(fit, ddf = "Satterthwaite")$coefficients   # t tests with Satterthwaite df
crit <- qt(1 - (1 - 0.95) / 2, ct[, "df"])
cbind(ct, lower = ct[, "Estimate"] - crit * ct[, "Std. Error"],
  upper = ct[, "Estimate"] + crit * ct[, "Std. Error"])
lme4::VarCorr(fit)   # random-effect SDs / correlations and the residual SD
logLik(fit)
# within / between / contextual effects of speed (speed_within_typist, speed_mean_typist): explicit contrasts L b
est <- lme4::fixef(fit)
L_within <- setNames(as.numeric(names(est) == "speed_within_typist"), names(est))
L_between <- setNames(as.numeric(names(est) == "speed_mean_typist"), names(est))
L_contextual <- L_between - L_within
wb <- t(sapply(list(within = L_within, between = L_between, contextual = L_contextual),
  function(L) unlist(lmerTest::contest1D(fit, L, ddf = "Satterthwaite", confint = TRUE, level = 0.95))))
wb   # estimate, SE, df, t, CI and p of each contrast
