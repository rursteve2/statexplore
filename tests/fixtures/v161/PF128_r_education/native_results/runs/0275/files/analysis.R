# Your analysis in R: omega hierarchical (exploratory)
# StatExplore result 139e65bab217 (2026-12-17T01:33:27); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): psych 2.6.9, GPArotation 2026.8-2
# Install once if needed (type it yourself in RStudio): install.packages(c("psych", "GPArotation"))
for (pkg in c("psych", "GPArotation")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(psych)
library(GPArotation)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file hier3.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("h1" = "numeric", "h2" = "numeric", "h3" = "numeric", "h4" = "numeric", "h5" = "numeric", "h6" = "numeric", "h7" = "numeric", "h8" = "numeric", "h9" = "numeric", "h10" = "numeric", "h11" = "numeric", "h12" = "numeric"))
stopifnot(all(c("h1", "h2", "h3", "h4", "h5", "h6", "h7", "h8", "h9", "h10", "h11", "h12") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("h1", "h2", "h3", "h4", "h5", "h6", "h7", "h8", "h9", "h10", "h11", "h12"), drop = FALSE]))
stopifnot(nrow(your_data) == 1000)   # the sample size of the StatExplore result
X <- as.matrix(your_data[, c("h1", "h2", "h3", "h4", "h5", "h6", "h7", "h8", "h9", "h10", "h11", "h12")])   # items in the declared order; listwise complete cases

# ---- Fit ----
R <- cor(X)
om <- psych::omega(R, nfactors = 3, fm = "ml", n.obs = nrow(X), rotate = "oblimin", flip = FALSE,
  plot = FALSE, option = "equal")
g <- om$schmid$sl[, "g"]; if (sum(g) < 0) g <- -g
omega_h <- sum(g)^2 / sum(R)          # general-factor saturation (exploratory Schmid-Leiman)
omega_h; om$omega.tot
