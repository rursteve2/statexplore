# Your analysis in R: correlation matrix, KMO and Bartlett's test
# StatExplore result 40093c56bbcc (2026-12-17T01:28:35); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): psych 2.6.9
# Install once if needed (type it yourself in RStudio): install.packages(c("psych"))
for (pkg in c("psych")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(psych)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file ord8.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("i01" = "character", "i02" = "character", "i03" = "character", "i04" = "character", "i05" = "character", "i06" = "character", "i07" = "character", "i08" = "character"))
stopifnot(all(c("i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08"), drop = FALSE]))
stopifnot(nrow(your_data) == 600)   # the sample size of the StatExplore result
your_data$i01 <- match(your_data$i01, c("1", "2", "3", "4", "5"))   # ordered category -> position 1..k
your_data$i02 <- match(your_data$i02, c("1", "2", "3", "4", "5"))   # ordered category -> position 1..k
your_data$i03 <- match(your_data$i03, c("1", "2", "3", "4", "5"))   # ordered category -> position 1..k
your_data$i04 <- match(your_data$i04, c("1", "2", "3", "4", "5"))   # ordered category -> position 1..k
your_data$i05 <- match(your_data$i05, c("1", "2", "3", "4", "5"))   # ordered category -> position 1..k
your_data$i06 <- match(your_data$i06, c("1", "2", "3", "4", "5"))   # ordered category -> position 1..k
your_data$i07 <- match(your_data$i07, c("1", "2", "3", "4", "5"))   # ordered category -> position 1..k
your_data$i08 <- match(your_data$i08, c("1", "2", "3", "4", "5"))   # ordered category -> position 1..k
X <- as.matrix(your_data[, c("i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08")])   # items in the declared order; listwise complete cases

# ---- Matrix ----
R <- psych::polychoric(X, correct = 0, smooth = FALSE, global = TRUE)$rho   # two-step, no continuity correction
n <- nrow(X); p <- ncol(X)

# ---- Results ----
eigen(R, symmetric = TRUE)$values     # positive definite when all are > 0
kmo <- psych::KMO(R); kmo$MSA; kmo$MSAi          # overall and per-item sampling adequacy
