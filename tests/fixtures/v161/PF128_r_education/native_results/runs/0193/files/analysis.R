# Your analysis in R: interaction plot from a fitted model
# StatExplore result 9c0341646a24 (2026-12-17T02:12:15); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("score (pre)" = "numeric", "log(x)" = "numeric", "grp:a" = "character", "back`tick" = "numeric"))
stopifnot(all(c("score (pre)", "log(x)", "grp:a", "back`tick") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "back`tick" -> back_tick_col
names(your_data)[match(c("back`tick"), names(your_data))] <- c("back_tick_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("score (pre)", "log(x)", "grp:a", "back_tick_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 87)   # the sample size of the StatExplore result

# ---- Fit ----
fit <- lm(`score (pre)` ~ `log(x)` + `grp:a` + back_tick_col + `log(x)`:`grp:a`, data = your_data)

# ---- Results ----
reduced <- update(fit, . ~ . - `log(x)`:`grp:a`)
anova(reduced, fit, test = "F")   # test of the interaction
summary(fit)$coefficients
confint(fit, level = 0.9)

# ---- Predictions ----
grid <- list()
grid[["log(x)"]] <- if (is.factor(your_data[["log(x)"]])) factor(levels(your_data[["log(x)"]]), levels = levels(your_data[["log(x)"]])) else seq(min(your_data[["log(x)"]]), max(your_data[["log(x)"]]), length.out = 80)
vals <- if (is.factor(your_data[["grp:a"]])) levels(your_data[["grp:a"]]) else mean(your_data[["grp:a"]]) + c(-1, 0, 1) * sd(your_data[["grp:a"]])   # mean and +/- 1 SD of a numeric moderator
grid[["grp:a"]] <- if (is.factor(your_data[["grp:a"]])) factor(vals, levels = levels(your_data[["grp:a"]])) else vals
held <- lapply(your_data[, c("back_tick_col"), drop = FALSE], function(v)
  if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))   # other predictors: mean / reference
nd <- expand.grid(c(grid, held), KEEP.OUT.ATTRS = FALSE, stringsAsFactors = FALSE)
pr <- predict(fit, newdata = nd, se.fit = TRUE)
crit <- qt(1 - (1 - 0.9) / 2, fit$df.residual)
nd$predicted <- pr$fit
nd$ci_low <- pr$fit - crit * pr$se.fit; nd$ci_high <- pr$fit + crit * pr$se.fit
nd   # the plotted predictions

# ---- Plot ----
xx <- as.numeric(nd[["log(x)"]]); grp <- factor(nd[["grp:a"]])
plot(range(xx), range(c(nd$ci_low, nd$ci_high)), type = "n", xlab = "log(x)", ylab = "predicted score (pre)")
for (k in seq_along(levels(grp))) { i <- grp == levels(grp)[k]
  lines(xx[i], nd$predicted[i], col = k, lwd = 2)
  lines(xx[i], nd$ci_low[i], col = k, lty = 3); lines(xx[i], nd$ci_high[i], col = k, lty = 3) }
legend("topleft", legend = levels(grp), col = seq_along(levels(grp)), lwd = 2, bty = "n")
