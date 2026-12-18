# Your analysis in R: interaction plot from a fitted model
# StatExplore result 5fc560b8d8bc (2026-12-17T02:12:15); generated from the recorded analysis, not from the current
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
  colClasses = c("event" = "character", "log(x)" = "numeric", "back`tick" = "numeric"))
stopifnot(all(c("event", "log(x)", "back`tick") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "back`tick" -> back_tick_col
names(your_data)[match(c("back`tick"), names(your_data))] <- c("back_tick_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$event <- factor(your_data$event, levels = c("event", "none"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("event", "log(x)", "back_tick_col"), drop = FALSE]))
stopifnot(nrow(your_data) == 89)   # the sample size of the StatExplore result

# ---- Fit ----
your_data$event <- as.integer(as.character(your_data[["event"]]) == "event")   # 1 = "event"
fit <- glm(event ~ `log(x)` + back_tick_col + `log(x)`:back_tick_col, data = your_data, family = binomial())

# ---- Results ----
reduced <- update(fit, . ~ . - `log(x)`:back_tick_col)
anova(reduced, fit, test = "Chisq")   # test of the interaction
summary(fit)$coefficients
confint.default(fit, level = 0.95)   # Wald intervals (log-odds), as the Teaching Studio

# ---- Predictions ----
grid <- list()
grid[["log(x)"]] <- if (is.factor(your_data[["log(x)"]])) factor(levels(your_data[["log(x)"]]), levels = levels(your_data[["log(x)"]])) else seq(min(your_data[["log(x)"]]), max(your_data[["log(x)"]]), length.out = 80)
vals <- if (is.factor(your_data[["back_tick_col"]])) levels(your_data[["back_tick_col"]]) else quantile(your_data[["back_tick_col"]], c(0.1, 0.5, 0.9), names = FALSE)   # 10th / 50th / 90th percentile of a numeric moderator
grid[["back_tick_col"]] <- if (is.factor(your_data[["back_tick_col"]])) factor(vals, levels = levels(your_data[["back_tick_col"]])) else vals
held <- list()
nd <- expand.grid(c(grid, held), KEEP.OUT.ATTRS = FALSE, stringsAsFactors = FALSE)
pr <- predict(fit, newdata = nd, se.fit = TRUE)
crit <- qnorm(1 - (1 - 0.95) / 2)
nd$predicted <- plogis(pr$fit)   # probability of the event
nd$ci_low <- plogis(pr$fit - crit * pr$se.fit); nd$ci_high <- plogis(pr$fit + crit * pr$se.fit)
nd   # the plotted predictions

# ---- Plot ----
xx <- as.numeric(nd[["log(x)"]]); grp <- factor(nd[["back_tick_col"]])
plot(range(xx), range(c(nd$ci_low, nd$ci_high)), type = "n", xlab = "log(x)", ylab = "P(event)")
for (k in seq_along(levels(grp))) { i <- grp == levels(grp)[k]
  lines(xx[i], nd$predicted[i], col = k, lwd = 2)
  lines(xx[i], nd$ci_low[i], col = k, lty = 3); lines(xx[i], nd$ci_high[i], col = k, lty = 3) }
legend("topleft", legend = levels(grp), col = seq_along(levels(grp)), lwd = 2, bty = "n")
