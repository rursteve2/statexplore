# V15-PF10a (engine side of M11): native mice 3.20.0 references for delta-adjusted MNAR imputation, written by hand
# (mice called directly with the stream protocol of ref_mice_cases.R). Methods: mice.impute.mnar.norm (normal model +
# delta shift in outcome units) and mice.impute.mnar.logreg (logistic model + delta on the log-odds of the second
# category); the unidentifiable part is passed as blots ums = "<delta>" (positional decimal text).
# Independent algebra checked by the tests (with common random numbers, i.e. the same stream for every scenario):
#   continuous, one target with complete predictors: imputed(delta) - imputed(0) = delta for every imputed cell, at every
#   iteration (the parameter draws only use observed rows and consume the same random numbers);
#   mnar.norm(delta = 0) is bit-identical to norm, and mnar.logreg(delta = 0) to logreg (the code adds an exact zero);
#   binary: the cells imputed as the second category under delta = 0 are a subset of those under delta > 0.
# Usage: Rscript ref_mnar.R <fixtures/v150 folder>
args <- commandArgs(TRUE); stopifnot(length(args) == 1)
root <- args[1]
suppressPackageStartupMessages(library(mice))
stream <- function(seed, k) {
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(seed); s <- .Random.seed
  for (i in seq_len(k)) s <- parallel::nextRNGStream(s)
  s
}
one <- function(dat, v, meth, ums, k, seed, maxit, pred) {
  assign(".Random.seed", stream(seed, k), envir = globalenv())
  method <- stats::setNames(rep("", ncol(dat)), names(dat)); method[v] <- meth
  blots <- if (is.null(ums)) list() else stats::setNames(list(list(ums = ums)), v)
  imp <- mice(dat, m = 1, maxit = maxit, method = method, predictorMatrix = pred, blots = blots,
              visitSequence = match(v, names(dat)), seed = NA, printFlag = FALSE)
  x <- imp$imp[[v]][[1]]
  list(values = if (is.factor(x)) as.integer(x) else sprintf("%a", x), rows = as.integer(rownames(imp$imp[[v]])),
       method = imp$method[[v]], logged = imp$loggedEvents)
}
out <- list()
q <- utils::read.csv(file.path(root, "V15-PF13", "pf13_mc.csv"))
dc <- data.frame(x = q$x, y = q$y)
pc <- matrix(c(0L, 0L, 1L, 0L), 2, 2, byrow = TRUE, dimnames = list(names(dc), names(dc)))
for (k in 1:2) {
  out$continuous[[k]] <- list(
    norm = one(dc, "y", "norm", NULL, k, 1010, 3, pc),
    d0 = one(dc, "y", "mnar.norm", "0", k, 1010, 3, pc),
    dm05 = one(dc, "y", "mnar.norm", "-0.5", k, 1010, 3, pc),
    dp125 = one(dc, "y", "mnar.norm", "1.25", k, 1010, 3, pc))
}
b <- utils::read.csv(file.path(root, "V15-PF04", "pf04_categorical.csv"))
db <- data.frame(x = b$x, b = factor(as.integer(b$b + 1), levels = 1:2, labels = c("L1", "L2")))
pb <- matrix(c(0L, 0L, 1L, 0L), 2, 2, byrow = TRUE, dimnames = list(names(db), names(db)))
for (k in 1:2) {
  out$binary[[k]] <- list(
    logreg = one(db, "b", "logreg", NULL, k, 2020, 3, pb),
    d0 = one(db, "b", "mnar.logreg", "0", k, 2020, 3, pb),
    dp1 = one(db, "b", "mnar.logreg", "1", k, 2020, 3, pb),
    dm2 = one(db, "b", "mnar.logreg", "-2", k, 2020, 3, pb))
}
out$session <- list(r = R.version.string, mice = as.character(packageVersion("mice")))
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), null = "null", na = "null"),
           file.path(root, "V15-PF10a", "mnar_reference.json"), useBytes = TRUE)
cat("ok\n")
