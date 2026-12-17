# Your analysis in R: omega hierarchical (exploratory)
# StatExplore result 8bc9cb131eff (2026-12-17T01:33:28); generated from the recorded analysis, not from the current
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
# Recorded view: source file bif3.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("b1" = "numeric", "b2" = "numeric", "b3" = "numeric", "b4" = "numeric", "b5" = "numeric", "b6" = "numeric", "b7" = "numeric", "b8" = "numeric", "b9" = "numeric", "b10" = "numeric", "b11" = "numeric", "b12" = "numeric"))
stopifnot(all(c("b1", "b2", "b3", "b4", "b5", "b6", "b7", "b8", "b9", "b10", "b11", "b12") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("b1", "b2", "b3", "b4", "b5", "b6", "b7", "b8", "b9", "b10", "b11", "b12"), drop = FALSE]))
stopifnot(nrow(your_data) == 1000)   # the sample size of the StatExplore result
X <- as.matrix(your_data[, c("b1", "b2", "b3", "b4", "b5", "b6", "b7", "b8", "b9", "b10", "b11", "b12")])   # items in the declared order; listwise complete cases

# ---- Fit ----
R <- cor(X)
f0 <- psych::fa(R, nfactors = 4, fm = "ml", rotate = "none", n.obs = nrow(X))
L0 <- unclass(f0$loadings); m <- ncol(L0); starts <- list(diag(m))
RNGkind("Mersenne-Twister", "Inversion", "Rejection")
for (s in 1:9) { set.seed(1606 + s); starts[[s + 1]] <- GPArotation::Random.Start(m) }
rots <- lapply(starts, function(T0) GPArotation::bifactorT(L0, Tmat = T0))
crit <- sapply(rots, function(r) if (r$convergence) tail(r$Table[, "f"], 1) else Inf)
L <- unclass(rots[[which.min(crit)]]$loadings); L <- sweep(L, 2, ifelse(colSums(L) < 0, -1, 1), `*`)
omega_h <- sum(L[, 1])^2 / sum(R)     # general factor = column 1 of the bifactor rotation
omega_h
