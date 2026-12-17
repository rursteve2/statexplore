# Your analysis in R: count-outcome screening (one-predictor count models)
# StatExplore result 9a09e6c93465 (2026-12-17T01:28:32); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): MASS 7.3-66
# Install once if needed (type it yourself in RStudio): install.packages(c("MASS"))
for (pkg in c("MASS")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(MASS)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: none
# Common sample: rows complete on the outcome and every tested predictor.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("falls" = "numeric", "log(x)" = "numeric", "grp:a" = "character", "Gr\u00f6\u00dfe" = "character", "back`tick" = "numeric"))
stopifnot(all(c("falls", "log(x)", "grp:a", "Gr\u00f6\u00dfe", "back`tick") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "Gr\u00f6\u00dfe" -> groe_col
#   "back`tick" -> back_tick_col
names(your_data)[match(c("Gr\u00f6\u00dfe", "back`tick"), names(your_data))] <- c("groe_col", "back_tick_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
your_data$groe_col <- factor(your_data$groe_col, levels = c("large", "medium", "small"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("falls", "log(x)", "grp:a", "groe_col", "back_tick_col"), drop = FALSE]))

# ---- Function ----
count_test <- function(x, method, ref = NA, comp = NA, alternative = "two.sided") {
  d <- droplevels(na.omit(your_data[, c("falls", x), drop = FALSE]))
  y <- d[["falls"]]; xv <- d[[x]]
  if (is.factor(xv)) xv <- if (nlevels(xv) == 2) factor(xv, levels = c(ref, comp)) else relevel(xv, ref = ref)
  fit_with <- function(f) switch(method,
    poisson = glm(f, family = poisson(link = "log"), control = glm.control(epsilon = 1e-11, maxit = 200)),
    quasipoisson = glm(f, family = quasipoisson(link = "log"), control = glm.control(epsilon = 1e-11, maxit = 200)),
    nb2 = MASS::glm.nb(f, link = log, control = glm.control(maxit = 25)))
  fit <- fit_with(y ~ xv)
  phi <- sum(residuals(fit, type = "pearson")^2) / df.residual(fit)   # Pearson dispersion (quasi-Poisson)
  if (is.factor(xv) && nlevels(xv) > 2) {   # 3+ groups: omnibus test against the intercept-only model
    fit0 <- fit_with(y ~ 1); q <- df.residual(fit0) - df.residual(fit)
    stat <- if (method == "quasipoisson") (deviance(fit0) - deviance(fit)) / q / phi else
      2 * (as.numeric(logLik(fit)) - as.numeric(logLik(fit0)))
    p <- if (method == "quasipoisson") pf(stat, q, df.residual(fit), lower.tail = FALSE) else
      pchisq(stat, q, lower.tail = FALSE)
    return(data.frame(predictor = x, method = method, n = nrow(d), count_ratio = NA, ci_low = NA, ci_high = NA,
      statistic = stat, p = p))
  }
  cf <- (if (method == "quasipoisson") summary(fit, dispersion = phi) else summary(fit))$coefficients
  b <- cf[2, 1]; se <- cf[2, 2]; stat <- b / se
  tdf <- if (method == "quasipoisson") df.residual(fit) else Inf   # t on the residual df, else z
  p <- switch(alternative, two.sided = min(1, 2 * pt(-abs(stat), tdf)), greater = pt(stat, tdf, lower.tail = FALSE),
    less = pt(stat, tdf))
  crit <- if (alternative == "two.sided") qt(1 - (1 - 0.95) / 2, tdf) else qt(0.95, tdf)
  data.frame(predictor = x, method = method, n = nrow(d), count_ratio = exp(b),
    ci_low = if (alternative == "less") 0 else exp(b - crit * se),
    ci_high = if (alternative == "greater") Inf else exp(b + crit * se), statistic = stat, p = p)
}

# ---- Tests ----
res <- rbind(
  count_test("log(x)", "poisson"),
  count_test("grp:a", "poisson", ref = "control", comp = "therapy \u00e9"),
  count_test("groe_col", "poisson", ref = "large"),
  count_test("back_tick_col", "poisson")
)
res$p_adj <- p.adjust(res$p, method = "holm", n = 4)   # family of m = 4 hypotheses
res
