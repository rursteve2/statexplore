# Your analysis in R: scree, parallel analysis and MAP
# StatExplore result a1b6efa29cfe (2026-12-17T01:28:40); generated from the recorded analysis, not from the current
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

# ---- Criteria ----
ev_pca <- eigen(R, symmetric = TRUE)$values                          # PCA criterion
Rr <- R; diag(Rr) <- 1 - 1 / diag(solve(R)); ev_fa <- eigen(Rr, symmetric = TRUE)$values   # SMC-reduced

# ---- MAP ----
ee <- eigen(R, symmetric = TRUE); map <- sapply(0:(p - 1), function(m) {
  C <- if (m == 0) R else R - ee$vectors[, 1:m, drop = FALSE] %*% diag(ee$values[1:m], m) %*% t(ee$vectors[, 1:m, drop = FALSE])
  Rs <- C / sqrt(outer(diag(C), diag(C))); off <- Rs[row(Rs) != col(Rs)]
  c(squared = mean(off^2), fourth = mean(off^4)) })
map   # Velicer MAP by m = 0..p-1 (columns)

# ---- Parallel analysis ----
set.seed(5, kind = "Mersenne-Twister", normal.kind = "Inversion", sample.kind = "Rejection")
null <- t(sapply(1:60, function(b) { Y <- X; for (j in 1:p) Y[, j] <- X[sample.int(n), j]   # permute each column
  Rb <- cor(Y); Rr <- Rb; diag(Rr) <- 1 - 1 / diag(solve(Rb))
  c(eigen(Rb, symmetric = TRUE)$values, eigen(Rr, symmetric = TRUE)$values) }))
thr <- apply(null, 2, function(x) quantile(x, 0.95, type = 7))
null_pca <- thr[1:p]; null_fa <- thr[(p + 1):(2 * p)]
lead <- function(o, z) { k <- 0; for (i in seq_along(o)) if (o[i] > z[i]) k <- k + 1 else break; k }
c(pca = lead(ev_pca, null_pca), common_factor = lead(ev_fa, null_fa))   # leading ranks above the null
