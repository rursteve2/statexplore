# Your analysis in R: multilevel mediation (level-specific indirect effects)
# StatExplore result b0fdcf740eb3 (2026-12-17T02:13:45); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0, lmerTest 3.2-1
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4", "lmerTest"))
for (pkg in c("lme4", "lmerTest")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)
library(lmerTest)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file med221.csv | filters: none
# Long format: one row per observation; the cluster column identifies the level-2 unit.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("y" = "numeric", "x" = "numeric", "m" = "numeric", "cluster" = "character"))
stopifnot(all(c("y", "x", "m", "cluster") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("y", "x", "m", "cluster"), drop = FALSE]))
stopifnot(nrow(your_data) == 769)   # the sample size of the StatExplore result
d <- data.frame(y = as.numeric(your_data$y), x = as.numeric(your_data$x), m = as.numeric(your_data$m), g = as.character(your_data$cluster), stringsAsFactors = FALSE)
decompose <- function(v, g) {   # within = v - cluster mean; between = cluster mean - mean of cluster means
  gm <- stats::ave(v, g, FUN = mean); cm <- tapply(v, g, mean)
  list(w = v - gm, b = gm - mean(cm))
}
prepare <- function(d) {
  d$g <- factor(as.character(d$g))
  d
}
dp <- prepare(d)

# ---- Fit ----
quantities <- function(cm, cy, sab = 0) {   # level-specific products (never across levels)
  out <- c()
  out["ind.between"] <- unname(cm["x"]) * unname(cy["m"]) + 0   # between indirect
  out
}
fit_paths <- function(dp, lmer) {
  sp <- split(seq_len(nrow(dp)), dp$g)   # one row per cluster (2-2-1 a path)
  cl <- as.data.frame(lapply(stats::setNames(c("m", "x"), c("m", "x")), function(v) vapply(sp, function(i) dp[[v]][i[1]], 0)))
  cl$n_j <- vapply(sp, length, 0L)
  list(m = stats::lm(m ~ x, data = cl, weights = n_j),
       y = lmer(y ~ m + x + (1 | g), data = dp, REML = TRUE))
}
coef_of <- function(f) if (inherits(f, "lm")) stats::coef(f) else lme4::fixef(f)
fit <- fit_paths(dp, lmerTest::lmer)
cm <- coef_of(fit$m); cy <- coef_of(fit$y)
est <- quantities(cm, cy); est   # level-specific indirect associations

# ---- Results ----
summary(fit$m)$coefficients   # M equation (Satterthwaite df for lmer)
summary(fit$y)$coefficients   # Y equation

# ---- Interval ----
pr <- c((1 - 0.95) / 2, 1 - (1 - 0.95) / 2)
draw <- function(R, mu, V) { Z <- matrix(stats::rnorm(R * length(mu)), R, length(mu)); sweep(Z %*% chol(V), 2, mu, "+") }
B <- 200L; RNGkind("L'Ecuyer-CMRG"); set.seed(16L)
lv <- levels(factor(as.character(d$g))); J <- length(lv)
idx <- matrix(sample.int(J, J * B, replace = TRUE), nrow = B, byrow = TRUE)   # clusters per replicate
rows_of <- split(seq_len(nrow(d)), factor(as.character(d$g), levels = lv))
one_rep <- function(b) {   # refit both equations on the resampled, relabelled clusters
  k <- idx[b, ]; db <- d[unlist(rows_of[k], use.names = FALSE), , drop = FALSE]
  db$g <- rep(seq_len(J), times = lengths(rows_of[k]))   # a cluster drawn twice counts as two clusters
  w <- character()
  r <- tryCatch(withCallingHandlers({ f <- fit_paths(prepare(db), lme4::lmer)
      list(q = quantities(coef_of(f$m), coef_of(f$y)), f = f) },
    warning = function(e) { w <<- c(w, conditionMessage(e)); invokeRestart("muffleWarning") }),
    error = function(e) NULL)
  if (is.null(r)) return(rep(NA_real_, length(est)))   # failed replicate: counted, not redrawn
  conv <- unlist(lapply(Filter(function(f) inherits(f, "merMod"), r$f), function(f) f@optinfo$conv$lme4$messages))
  bad <- c(conv[!grepl("singular", conv, ignore.case = TRUE)], w[!grepl("singular", w, ignore.case = TRUE)])
  if (length(bad)) return(rep(NA_real_, length(est)))   # non-converged replicate: counted, excluded
  r$q[names(est)]
}
reps <- matrix(t(vapply(seq_len(B), one_rep, numeric(length(est)))), nrow = B, dimnames = list(NULL, names(est)))
ok <- stats::complete.cases(reps); c(attempted = B, valid = sum(ok))
ci <- if (mean(!ok) > 0.05) NULL else t(apply(reps[ok, , drop = FALSE], 2, stats::quantile, probs = pr, type = 7, names = FALSE))
if (is.null(ci)) message("more than 5 % invalid replicates: interval withheld") else ci
