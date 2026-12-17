# Your analysis in R: correlation matrix, KMO and Bartlett's test
# StatExplore result c3057c78ba28 (2026-12-17T01:28:34); generated from the recorded analysis, not from the current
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
# Recorded view: source file cont12.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("i01" = "numeric", "i02" = "numeric", "i03" = "numeric", "i04" = "numeric", "i05" = "numeric", "i06" = "numeric", "i07" = "numeric", "i08" = "numeric", "i09" = "numeric", "i10" = "numeric", "i11" = "numeric", "i12" = "numeric"))
stopifnot(all(c("i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08", "i09", "i10", "i11", "i12") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08", "i09", "i10", "i11", "i12"), drop = FALSE]))
stopifnot(nrow(your_data) == 490)   # the sample size of the StatExplore result
X <- as.matrix(your_data[, c("i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08", "i09", "i10", "i11", "i12")])   # items in the declared order; listwise complete cases

# ---- Matrix ----
R <- cor(X)   # Pearson, listwise complete cases
n <- nrow(X); p <- ncol(X)

# ---- Results ----
eigen(R, symmetric = TRUE)$values     # positive definite when all are > 0
kmo <- psych::KMO(R); kmo$MSA; kmo$MSAi          # overall and per-item sampling adequacy
bart <- psych::cortest.bartlett(R, n = n); bart   # chi2 = -(n - 1 - (2p + 5)/6) ln|R|
