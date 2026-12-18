# PF121 native mice replay (I01 / I03 / I02), written by hand from the declared designs (README.md) - the same
# replay rule as the hand-written native scripts of tests/test_v160_mi_pmm.py, test_v160_mi_multilevel.py (REPLAY
# tier): imputation k = 1..m is ONE mice() call (m = 1, maxit iterations at once, seed = NA) on the k-th
# L'Ecuyer-CMRG stream after set.seed(seed) (parallel::nextRNGStream applied k times). No StatExplore code is used.
# Run: Rscript --vanilla replay_pf121.R <fixture dir>   (pinned library with mice 3.20.0 on .libPaths())
#   -> expected_native.json: the imputed values of every imputed cell (numeric as exact binary "%a" hex text,
#      categorical as 1-based level positions), per part and imputation; plus R / mice versions.
args <- commandArgs(trailingOnly = TRUE); dir <- if (length(args)) args[1] else "."
suppressPackageStartupMessages(library(mice))
rd <- function(part) list(raw = read.csv(file.path(dir, paste0("native_", part), "data.csv"), colClasses = "character",
                                         na.strings = ""),
                          wh = read.csv(file.path(dir, paste0("native_", part), "where.csv"), colClasses = "character"))
num <- function(v) as.numeric(v)
fac <- function(v, k) factor(as.integer(v), levels = seq_len(k), labels = paste0("L", seq_len(k)))
where_of <- function(dat, wh) {
  w <- matrix(FALSE, nrow(dat), ncol(dat), dimnames = list(NULL, names(dat)))
  for (v in names(wh)) w[, v] <- wh[[v]] == "1"
  w
}
chain <- function(dat, meth, pred, where, visit, seed, k, maxit) {
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(seed)
  s <- .Random.seed; for (i in seq_len(k)) s <- parallel::nextRNGStream(s)
  assign(".Random.seed", s, envir = globalenv())
  mice(dat, m = 1, maxit = maxit, method = meth, predictorMatrix = pred, where = where, visitSequence = visit,
       seed = NA, printFlag = FALSE)
}
hex <- function(v) sprintf("%a", v)
pos <- function(v) as.integer(v)
out <- list(r_version = R.version.string, mice = as.character(packageVersion("mice")))

# I01 (part A): norm alternative of the PMM plan for y; x, z complete; y ~ x + z; seed 121007, maxit 4, m = 3
p <- rd("i01"); raw <- p$raw
dat <- data.frame(x = num(raw[[1]]), z = fac(raw[[2]], 2L), y = num(raw[[3]]))
names(dat) <- names(raw)
meth <- setNames(c("", "", "norm"), names(dat))
pred <- matrix(0L, 3, 3, dimnames = list(names(dat), names(dat))); pred[3, 1:2] <- 1L
out$i01 <- list(seed = 121007L, maxit = 4L, m = 3L, method = unname(meth), imputations = lapply(1:3, function(k) {
  imp <- chain(dat, meth, pred, where_of(dat, p$wh), 3L, 121007L, k, 4L)
  list(y = hex(imp$imp[[3]][[1]]), rows = as.integer(rownames(imp$imp[[3]])))
}))

# I03 (part B): two-level; clinic = cluster (-2); y 2l.lmer with random slope of x (2); b 2l.bin; w 2lonly.norm;
# visit y, b, w; seed 121103, maxit 3, m = 2
p <- rd("i03"); raw <- p$raw
dat <- data.frame(clinic = as.integer(factor(num(raw[[1]]))), x = num(raw[[2]]), w = num(raw[[3]]), y = num(raw[[4]]),
                  b = fac(raw[[5]], 2L))
names(dat) <- names(raw)
meth <- setNames(c("", "", "2lonly.norm", "2l.lmer", "2l.bin"), names(dat))
pred <- matrix(0L, 5, 5, dimnames = list(names(dat), names(dat)))
pred[3, ] <- c(-2L, 1L, 0L, 1L, 1L)     # w: cluster, x, y, b
pred[4, ] <- c(-2L, 2L, 1L, 0L, 1L)     # y: cluster, random slope x, w, b
pred[5, ] <- c(-2L, 1L, 1L, 1L, 0L)     # b: cluster, x, w, y
out$i03 <- list(seed = 121103L, maxit = 3L, m = 2L, method = unname(meth), imputations = lapply(1:2, function(k) {
  imp <- chain(dat, meth, pred, where_of(dat, p$wh), c(4L, 5L, 3L), 121103L, k, 3L)
  list(w = hex(imp$imp[[3]][[1]]), w_rows = as.integer(rownames(imp$imp[[3]])),
       y = hex(imp$imp[[4]][[1]]), y_rows = as.integer(rownames(imp$imp[[4]])),
       b = pos(imp$imp[[5]][[1]]), b_rows = as.integer(rownames(imp$imp[[5]])))
}))

# I02 (part C): items i1, i2, i4 by polr from the other items and age (the scale score is neither imputed nor a
# predictor); i3 and age complete; visit i1, i2, i4; seed 121202, maxit 4, m = 3
p <- rd("i02"); raw <- p$raw
dat <- data.frame(i1 = fac(raw[[1]], 5L), i2 = fac(raw[[2]], 5L), i3 = fac(raw[[3]], 5L), i4 = fac(raw[[4]], 5L),
                  age = num(raw[[5]]))
names(dat) <- names(raw)
meth <- setNames(c("polr", "polr", "", "polr", ""), names(dat))
pred <- matrix(0L, 5, 5, dimnames = list(names(dat), names(dat)))
pred[1, c(2, 3, 4, 5)] <- 1L; pred[2, c(1, 3, 4, 5)] <- 1L; pred[4, c(1, 2, 3, 5)] <- 1L
out$i02 <- list(seed = 121202L, maxit = 4L, m = 3L, method = unname(meth), imputations = lapply(1:3, function(k) {
  imp <- chain(dat, meth, pred, where_of(dat, p$wh), c(1L, 2L, 4L), 121202L, k, 4L)
  list(i1 = pos(imp$imp[[1]][[1]]), i1_rows = as.integer(rownames(imp$imp[[1]])),
       i2 = pos(imp$imp[[2]][[1]]), i2_rows = as.integer(rownames(imp$imp[[2]])),
       i4 = pos(imp$imp[[4]][[1]]), i4_rows = as.integer(rownames(imp$imp[[4]])))
}))
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, pretty = TRUE), file.path(dir, "expected_native.json"))
