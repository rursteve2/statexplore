# Your analysis in R: multilevel mediation (level-specific indirect effects)
# StatExplore result 38f364b6c607 (2026-12-17T01:29:24); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0, lmerTest 3.2-1, nlme 3.1-171
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4", "lmerTest", "nlme"))
for (pkg in c("lme4", "lmerTest", "nlme")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)
library(lmerTest)
library(nlme)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file med111_rs.csv | filters: none
# Long format: one row per observation; the cluster column identifies the level-2 unit.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("y" = "numeric", "x" = "numeric", "m" = "numeric", "cluster" = "character"))
stopifnot(all(c("y", "x", "m", "cluster") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("y", "x", "m", "cluster"), drop = FALSE]))
stopifnot(nrow(your_data) == 793)   # the sample size of the StatExplore result
d <- data.frame(y = as.numeric(your_data$y), x = as.numeric(your_data$x), m = as.numeric(your_data$m), g = as.character(your_data$cluster), stringsAsFactors = FALSE)
decompose <- function(v, g) {   # within = v - cluster mean; between = cluster mean - mean of cluster means
  gm <- stats::ave(v, g, FUN = mean); cm <- tapply(v, g, mean)
  list(w = v - gm, b = gm - mean(cm))
}
prepare <- function(d) {
  d$g <- factor(as.character(d$g))
  k <- decompose(d$x, d$g); d$xw <- k$w; d$xb <- k$b
  k <- decompose(d$m, d$g); d$mw <- k$w; d$mb <- k$b
  d
}
dp <- prepare(d)

# ---- Fit ----
quantities <- function(cm, cy, sab = 0) {   # level-specific products (never across levels)
  out <- c()
  out["ind.within"] <- unname(cm["xw"]) * unname(cy["mw"]) + sab   # within indirect
  out["ind.between"] <- unname(cm["xb"]) * unname(cy["mb"]) + 0   # between indirect
  out
}
n <- nrow(dp); sm <- rep(c(1, 0), each = n); sy <- 1 - sm   # stacked data: M rows, then Y rows
st <- data.frame(z = c(dp$m, dp$y), dv = factor(rep(c("M", "Y"), each = n), levels = c("M", "Y")),
                 g = factor(rep(as.character(dp$g), 2)), M_1 = sm, Y_1 = sy)
for (t in c("xw", "xb")) st[[paste0("M_", t)]] <- sm * rep(dp[[t]], 2)
for (t in c("mw", "mb", "xw", "xb")) st[[paste0("Y_", t)]] <- sy * rep(dp[[t]], 2)
fit <- nlme::lme(z ~ 0 + M_1 + M_xw + M_xb + Y_1 + Y_mw + Y_mb + Y_xw + Y_xb,
  random = list(g = nlme::pdBlocked(list(nlme::pdSymm(~ 0 + M_xw + Y_mw), nlme::pdDiag(~ 0 + M_1 + Y_1)))),
  weights = nlme::varIdent(form = ~ 1 | dv), data = st, method = "REML",
  control = nlme::lmeControl(msMaxIter = 500L, msMaxEval = 2000L, maxIter = 500L))
b <- nlme::fixef(fit)
split_b <- function(b) { cm <- b[startsWith(names(b), "M_")]; names(cm) <- sub("^M_", "", names(cm))
  cy <- b[startsWith(names(b), "Y_")]; names(cy) <- sub("^Y_", "", names(cy)); list(m = cm, y = cy) }
G <- as.matrix(nlme::getVarCov(fit)); sab <- G["M_xw", "Y_mw"]   # Cov(a_j, b_j)
est <- quantities(split_b(b)$m, split_b(b)$y, sab); est

# ---- Results ----
cbind(estimate = b, se = sqrt(diag(vcov(fit))))   # Wald z (stacked model)
G

# ---- Interval ----
pr <- c((1 - 0.95) / 2, 1 - (1 - 0.95) / 2)
draw <- function(R, mu, V) { Z <- matrix(stats::rnorm(R * length(mu)), R, length(mu)); sweep(Z %*% chol(V), 2, mu, "+") }
R <- 5000L; RNGkind("L'Ecuyer-CMRG"); set.seed(14L)
Db <- draw(R, b, as.matrix(vcov(fit))); colnames(Db) <- names(b)   # all fixed effects jointly
pars <- attr(fit$apVar, "Pars")   # log SD(a_j), log SD(b_j), log((1+r)/(1-r)), ...
Dv <- draw(R, pars, fit$apVar); sabs <- exp(Dv[, 1]) * exp(Dv[, 2]) * tanh(Dv[, 3] / 2)
Q <- matrix(t(vapply(seq_len(R), function(i) { s <- split_b(Db[i, ]); quantities(s$m, s$y, sabs[i])[names(est)] },
  numeric(length(est)))), nrow = R, dimnames = list(NULL, names(est)))
ci <- t(apply(Q, 2, stats::quantile, probs = pr, type = 7, names = FALSE)); ci   # percentile interval
