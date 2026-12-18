# Your analysis in R: 2 x 2 table: odds ratio, risk ratio, risk difference
# StatExplore result f9bc92f12ab0 (2026-12-17T02:10:01); generated from the recorded analysis, not from the current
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
  colClasses = c("event" = "character", "grp:a" = "character"))
stopifnot(all(c("event", "grp:a") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("event", "grp:a"), drop = FALSE]))

# ---- Fit ----
g <- your_data$`grp:a`; y <- your_data$event
keep <- g %in% c("therapy \u00e9", "control") & y %in% c("event", "none")
tab <- table(factor(g[keep], levels = c("therapy \u00e9", "control")),
             factor(y[keep], levels = c("event", "none")))   # rows: exposed, comparison; cols: event, non-event
a <- tab[1, 1]; b <- tab[1, 2]; c <- tab[2, 1]; d <- tab[2, 2]
or <- (a * d) / (b * c); se_or <- sqrt(1 / a + 1 / b + 1 / c + 1 / d)
rr <- (a / (a + b)) / (c / (c + d)); se_rr <- sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))
rd <- a / (a + b) - c / (c + d)

# ---- Results ----
tab
z <- qnorm(1 - (1 - 0.95) / 2)
rbind(odds_ratio = c(or, exp(log(or) + c(-1, 1) * z * se_or)),      # Woolf
      risk_ratio = c(rr, exp(log(rr) + c(-1, 1) * z * se_rr)))      # Katz
rd   # risk difference (exposed minus comparison)
fisher.test(tab)

# ---- Plot ----
mosaicplot(tab, main = "2 x 2 table")
