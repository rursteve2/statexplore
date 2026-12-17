# Your analysis in R: exploratory factor analysis
# StatExplore result 43f7788112c2 (2026-12-17T01:28:40); generated from the recorded analysis, not from the current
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
# Recorded view: source file cont24.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("i01" = "numeric", "i02" = "numeric", "i03" = "numeric", "i04" = "numeric", "i05" = "numeric", "i06" = "numeric", "i07" = "numeric", "i08" = "numeric", "i09" = "numeric", "i10" = "numeric", "i11" = "numeric", "i12" = "numeric", "i13" = "numeric", "i14" = "numeric", "i15" = "numeric", "i16" = "numeric", "i17" = "numeric", "i18" = "numeric", "i19" = "numeric", "i20" = "numeric", "i21" = "numeric", "i22" = "numeric", "i23" = "numeric", "i24" = "numeric"))
stopifnot(all(c("i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08", "i09", "i10", "i11", "i12", "i13", "i14", "i15", "i16", "i17", "i18", "i19", "i20", "i21", "i22", "i23", "i24") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08", "i09", "i10", "i11", "i12", "i13", "i14", "i15", "i16", "i17", "i18", "i19", "i20", "i21", "i22", "i23", "i24"), drop = FALSE]))
stopifnot(nrow(your_data) == 800)   # the sample size of the StatExplore result
X <- as.matrix(your_data[, c("i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08", "i09", "i10", "i11", "i12", "i13", "i14", "i15", "i16", "i17", "i18", "i19", "i20", "i21", "i22", "i23", "i24")])   # items in the declared order; listwise complete cases

# ---- Matrix ----
R <- cor(X)   # Pearson, listwise complete cases
n <- nrow(X); p <- ncol(X)

# ---- Fit ----
fa_fit <- psych::fa(R, nfactors = 4, n.obs = n, fm = "ml", rotate = "none")
L0 <- matrix(unclass(fa_fit$loadings), ncol = 4)   # unrotated loadings

# ---- Rotate ----
L0 <- L0; m <- ncol(L0)
set.seed(1606, kind = "Mersenne-Twister", normal.kind = "Inversion")   # identity + 50 random starts
starts <- c(list(diag(m)), lapply(1:50, function(i) qr.Q(qr(matrix(rnorm(m * m), m)))))
fits <- lapply(starts, function(T0) tryCatch(GPArotation::GPFRSorth(L0, Tmat = T0, normalize = TRUE, method = "cf",
  methodArgs = list(kappa = ncol(L0) / (2 * nrow(L0)))), error = function(e) NULL))
crit <- sapply(fits, function(f) if (is.null(f) || !isTRUE(f$convergence)) Inf else f$Table[nrow(f$Table), 2])
fit <- fits[[which(crit <= min(crit) + 1e-12)[1]]]          # minimum criterion (first on ties)
P <- matrix(unclass(fit$loadings), ncol = m); Phi <- diag(m)
s <- apply(P, 2, function(v) sign(v[which.max(abs(v))])); P <- P %*% diag(s, m); Phi <- diag(s, m) %*% Phi %*% diag(s, m)
o <- order(-colSums(P^2)); best <- list(P = P[, o, drop = FALSE], Phi = Phi[o, o, drop = FALSE])
P <- best$P; Phi <- best$Phi

# ---- Results ----
structure <- P %*% Phi                           # structure = pattern x Phi
communality <- rowSums(structure * P); uniqueness <- 1 - communality
residual <- R - P %*% Phi %*% t(P)                 # off-diagonal residual correlations

# ---- Scores ----
W <- solve(R, structure)                          # regression (Thurstone)
scores <- scale(X) %*% W                         # complete respondents only
