# Your analysis in R: ordinal (latent-response) reliability and Green-Yang omega
# StatExplore result 32d0306d0923 (2026-12-17T02:17:35); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): psych 2.6.9, mvtnorm 1.4-2
# Install once if needed (type it yourself in RStudio): install.packages(c("psych", "mvtnorm"))
for (pkg in c("psych", "mvtnorm")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(psych)
library(mvtnorm)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file ord4.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("p1" = "character", "p2" = "character", "p3" = "character", "p4" = "character", "p5" = "character"))
stopifnot(all(c("p1", "p2", "p3", "p4", "p5") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("p1", "p2", "p3", "p4", "p5"), drop = FALSE]))
stopifnot(nrow(your_data) == 3000)   # the sample size of the StatExplore result
your_data$p1 <- match(your_data$p1, c("1", "2", "3", "4"))   # ordered category -> position 1..k
your_data$p2 <- match(your_data$p2, c("1", "2", "3", "4"))   # ordered category -> position 1..k
your_data$p3 <- match(your_data$p3, c("1", "2", "3", "4"))   # ordered category -> position 1..k
your_data$p4 <- match(your_data$p4, c("1", "2", "3", "4"))   # ordered category -> position 1..k
your_data$p5 <- match(your_data$p5, c("1", "2", "3", "4"))   # ordered category -> position 1..k
X <- as.matrix(your_data[, c("p1", "p2", "p3", "p4", "p5")])   # items in the declared order; listwise complete cases

# ---- Fit ----
pc <- psych::polychoric(X, correct = 0, smooth = FALSE, global = TRUE, progress = FALSE)
rho <- pc$rho
ncat <- c(4, 4, 4, 4, 4)
tau <- lapply(seq_len(ncol(X)), function(j) { t <- pc$tau[j, ]; unname(t[is.finite(t)][seq_len(ncat[j] - 1)]) })
k <- ncol(X); ordinal_alpha <- k / (k - 1) * (1 - k / sum(rho))     # LATENT-response scale
f <- psych::fa(rho, nfactors = 1, fm = "minres", n.obs = nrow(X), rotate = "none")
lam <- f$loadings[, 1]; if (sum(lam) < 0) lam <- -lam
omega_latent <- sum(lam)^2 / (sum(lam)^2 + sum(1 - lam^2))                 # LATENT-response scale
# Green & Yang (2009): reliability of the OBSERVED sum of the item scores
scores <- list(c(1, 2, 3, 4), c(1, 2, 3, 4), c(1, 2, 3, 4), c(1, 2, 3, 4), c(1, 2, 3, 4))
phi2 <- function(a, b, r) if (r >= 1) pnorm(min(a, b)) else as.numeric(mvtnorm::pmvnorm(upper = c(a, b),
  corr = matrix(c(1, r, r, 1), 2), algorithm = mvtnorm::TVPACK(abseps = 1e-14)))
covx <- function(i, j, r) { s <- 0; di <- diff(scores[[i]]); dj <- diff(scores[[j]])
  for (a in seq_along(tau[[i]])) for (b in seq_along(tau[[j]]))
    s <- s + di[a] * dj[b] * (phi2(tau[[i]][a], tau[[j]][b], r) - pnorm(tau[[i]][a]) * pnorm(tau[[j]][b])); s }
num <- 0; den <- 0
for (i in 1:k) for (j in 1:k) { num <- num + covx(i, j, lam[i] * lam[j])
  den <- den + covx(i, j, if (i == j) 1 else rho[i, j]) }
green_yang <- num / den
c(ordinal_alpha = ordinal_alpha, omega_latent = omega_latent, green_yang = green_yang)
