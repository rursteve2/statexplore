## Shared helpers for PF121-PF123 MI calibration (native R, independent of the app source)
.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
suppressPackageStartupMessages({library(mice)})
CALIB_DIR <- "E:/sx_v160_work/mi/calib"
RAW_DIR <- file.path(CALIB_DIR, "raw")
dir.create(RAW_DIR, showWarnings = FALSE)

## Rubin pooling written out by hand. q, u: length-m estimates and within variances.
## dfc = Inf -> Rubin (1987) df = (m-1)/lambda^2; finite dfc -> Barnard-Rubin (1999).
rubin <- function(q, u, dfc = Inf, level = 0.95) {
  m <- length(q)
  qbar <- mean(q); ubar <- mean(u); b <- var(q)
  t <- ubar + (1 + 1/m) * b
  lambda <- (1 + 1/m) * b / t
  nu_old <- if (lambda > 0) (m - 1) / lambda^2 else Inf
  if (is.finite(dfc)) {
    nu_obs <- (dfc + 1) / (dfc + 3) * dfc * (1 - lambda)
    df <- 1 / (1 / nu_old + 1 / nu_obs)
  } else df <- nu_old
  crit <- if (is.finite(df)) qt(1 - (1 - level) / 2, df) else qnorm(1 - (1 - level) / 2)
  list(qbar = qbar, ubar = ubar, b = b, t = t, lambda = lambda, df = df,
       lo = qbar - crit * sqrt(t), hi = qbar + crit * sqrt(t))
}

## One CSV row per (replicate, method, estimand). Columns fixed; study-specific extras appended
## by each script in a fixed order.
mkrow <- function(study, cell, method, r, seed, estimand, truth, p = NULL, status = "ok",
                  est = NULL, lo = NULL, hi = NULL, err = "", secs = NA, extra = list()) {
  if (is.null(p)) p <- list(qbar = NA, ubar = NA, b = NA, t = NA, lambda = NA, df = NA, lo = NA, hi = NA)
  if (is.null(est)) est <- p$qbar
  if (is.null(lo)) lo <- p$lo
  if (is.null(hi)) hi <- p$hi
  cover <- if (is.na(lo) || is.na(hi)) NA_integer_ else as.integer(lo <= truth & truth <= hi)
  c(list(study = study, cell = cell, method = method, r = r, seed = seed, estimand = estimand,
         truth = truth, status = status, est = est, qbar = p$qbar, ubar = p$ubar, b = p$b,
         t = p$t, lambda = p$lambda, df = p$df, lo = lo, hi = hi, cover = cover,
         err = gsub("[\r\n,\"]", " ", substr(err, 1, 300)), secs = round(secs, 2)), extra)
}
append_rows <- function(path, rows) {
  d <- do.call(rbind, lapply(rows, function(x) as.data.frame(x, stringsAsFactors = FALSE)))
  newf <- !file.exists(path)
  write.table(d, path, sep = ",", append = !newf, col.names = newf, row.names = FALSE, qmethod = "double")
}
## replicates already written for (cell) in any CSV matching prefix
done_r <- function(prefix, cell) {
  fs <- list.files(RAW_DIR, pattern = paste0("^", prefix, ".*\\.csv$"), full.names = TRUE)
  rs <- integer(0)
  for (f in fs) {
    d <- tryCatch(read.csv(f, stringsAsFactors = FALSE), error = function(e) NULL)
    if (!is.null(d) && nrow(d)) rs <- c(rs, d$r[d$cell == cell])
  }
  unique(rs)
}
## capture warnings while evaluating expr; returns list(value, warnings)
with_warn <- function(expr) {
  w <- character(0)
  val <- withCallingHandlers(expr, warning = function(c) { w <<- c(w, conditionMessage(c)); invokeRestart("muffleWarning") })
  list(value = val, warnings = w)
}
args_cell_range <- function() {
  a <- commandArgs(trailingOnly = TRUE)
  list(cell = a[1], from = as.integer(a[2]), to = as.integer(a[3]), tag = if (length(a) >= 4) a[4] else "p1")
}
