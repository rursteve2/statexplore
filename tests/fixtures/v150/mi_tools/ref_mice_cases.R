# V15-PF03 / PF04 / PF05 / PF13 native mice references (mice 3.20.0 from the app's pinned library; base R otherwise).
# Hand-written, independent of the app's Python script builder. They pin the ENGINE CONTRACT the app must follow
# exactly (V15-PF03/README.md):
#   * one mice chain per imputation k = 1..m: m = 1, maxit = K, seed = NA, printFlag = FALSE, on its own RNG stream:
#     RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(seed); stream k = parallel::nextRNGStream applied k
#     times to that .Random.seed;
#   * data.frame columns in the plan's variable order; numeric -> double; every categorical (binary, nominal, ordinal)
#     -> unordered factor with levels "L1".."Lk" in the declared level order (ordinal order matters for polr);
#   * method vector, predictorMatrix (0/1, rows = imputed variable), where = is.na & eligible, visitSequence and
#     blots (pmm donors) exactly as stated per case; the visit sequence is passed as integer COLUMN INDICES (a single
#     character name would be read by mice as a keyword such as "roman").
# Output: imputed values per chain at the final iteration (numeric as C99 hex "%a"; factors as level index), the
# observed values' hex (to prove both readers parsed the same bits), loggedEvents and the method actually used.
# Usage: Rscript ref_mice_cases.R <fixtures/v150 folder>
args <- commandArgs(TRUE); stopifnot(length(args) == 1)
root <- args[1]
options(digits = 17)
suppressPackageStartupMessages(library(mice))
stream <- function(seed, k) {
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection")
  set.seed(seed)
  s <- .Random.seed
  for (i in seq_len(k)) s <- parallel::nextRNGStream(s)
  s
}
chain <- function(dat, k, seed, maxit, method, pred, where, visit, blots) {
  assign(".Random.seed", stream(seed, k), envir = globalenv())
  imp <- mice(dat, m = 1, maxit = maxit, method = method, predictorMatrix = pred, where = where,
              visitSequence = match(visit, names(dat)), blots = blots, seed = NA, printFlag = FALSE)
  res <- list()
  for (v in names(method)[method != ""]) {
    x <- imp$imp[[v]][[1]]
    res[[v]] <- if (is.factor(x)) as.integer(x) else sprintf("%a", x)
    res[[paste0(v, ".rows")]] <- as.integer(rownames(imp$imp[[v]]))
  }
  list(values = res, method = as.list(imp$method), logged = if (is.null(imp$loggedEvents)) NULL else imp$loggedEvents,
       chain_mean_last = as.list(imp$chainMean[, maxit, 1]))
}
fac <- function(x, k) factor(as.integer(x), levels = seq_len(k), labels = paste0("L", seq_len(k)))
hexes <- function(d) lapply(d, function(x) if (is.numeric(x)) sprintf("%a", x) else as.integer(x))
run_case <- function(dat, m, seed, maxit, method, pred, where, visit, blots) {
  list(chains = lapply(seq_len(m), function(k) chain(dat, k, seed, maxit, method, pred, where, visit, blots)),
       input_hex = hexes(dat))
}
pm <- function(vars, rows) {
  P <- matrix(0L, length(vars), length(vars), dimnames = list(vars, vars))
  for (r in names(rows)) P[r, rows[[r]]] <- 1L
  P
}
out <- list()

# ---- V15-PF03: PMM (PF044 data and model: y_mar ~ x + group; donors 5; reused with the stream protocol) ----------
a <- utils::read.csv(file.path(root, "V15-PF03", "SX009_Missingness.csv"))
d3 <- data.frame(x = a$x, group = a$group, y = a$y_mar)
v3 <- names(d3)
w3 <- is.na(d3)
out$pf03 <- run_case(d3, m = 3, seed = 44004, maxit = 3, method = c(x = "", group = "", y = "pmm"),
                     pred = pm(v3, list(y = c("x", "group"))), where = w3, visit = "y",
                     blots = list(y = list(donors = 5L)))

# ---- V15-PF04: logreg / polyreg / polr / pmm ------------------------------------------------------------------
b <- utils::read.csv(file.path(root, "V15-PF04", "pf04_categorical.csv"))
d4 <- data.frame(x = b$x, grp = fac(b$grp, 3), b = fac(b$b + 1, 2), c = fac(b$c, 3), o = fac(b$o, 4), z = b$z)
v4 <- names(d4)
others <- function(v) setdiff(v4, v)
out$pf04 <- run_case(d4, m = 2, seed = 4404, maxit = 3,
                     method = c(x = "", grp = "", b = "logreg", c = "polyreg", o = "polr", z = "pmm"),
                     pred = pm(v4, list(b = others("b"), c = others("c"), o = others("o"), z = others("z"))),
                     where = is.na(d4), visit = c("b", "c", "o", "z"), blots = list(z = list(donors = 5L)))
# ---- V15-PF04 order variant: ordinal o with REVERSED declared level order (4,3,2,1) ----------------------------
d4r <- d4; d4r$o <- factor(as.integer(5 - b$o), levels = 1:4, labels = paste0("L", 1:4))
out$pf04_reversed <- run_case(d4r, m = 1, seed = 4404, maxit = 3,
                              method = c(x = "", grp = "", b = "logreg", c = "polyreg", o = "polr", z = "pmm"),
                              pred = pm(v4, list(b = others("b"), c = others("c"), o = others("o"), z = others("z"))),
                              where = is.na(d4r), visit = c("b", "c", "o", "z"), blots = list(z = list(donors = 5L)))

# ---- V15-PF05: passive bmi = w / h^2 and xz = x * z, structural preg (not applicable when sex == 1) --------------
p <- utils::read.csv(file.path(root, "V15-PF05", "pf05_passive.csv"))
d5 <- data.frame(sex = fac(p$sex + 1, 2), w = p$w, h = p$h, bmi = p$bmi, x = p$x, z = p$z, xz = p$xz, y = p$y,
                 preg = p$preg)
v5 <- names(d5)
w5 <- is.na(d5)
w5[p$sex == 1, "preg"] <- FALSE                       # structural: never imputed
P5 <- pm(v5, list(w = c("sex", "h", "x", "z", "xz", "y"), h = c("sex", "w", "x", "z", "xz", "y"),
                  z = c("sex", "w", "h", "bmi", "x", "y"), preg = c("w", "h", "bmi", "x", "z", "xz", "y")))  # passive rows stay 0 (unused by mice)
out$pf05 <- run_case(d5, m = 2, seed = 5505, maxit = 4,
                     method = c(sex = "", w = "pmm", h = "pmm", bmi = "~I(w/h^2)", x = "", z = "pmm",
                                xz = "~I(x*z)", y = "", preg = "pmm"),
                     pred = P5, where = w5, visit = c("w", "h", "bmi", "z", "xz", "preg"),
                     blots = list(w = list(donors = 5L), h = list(donors = 5L), z = list(donors = 5L),
                                  preg = list(donors = 5L)))

# ---- V15-PF13: m extension (streams 1..5, then 6..8 added) ---------------------------------------------------------
q <- utils::read.csv(file.path(root, "V15-PF13", "pf13_mc.csv"))
d13 <- data.frame(x = q$x, y = q$y)
out$pf13 <- run_case(d13, m = 8, seed = 1313, maxit = 5, method = c(x = "", y = "pmm"),
                     pred = pm(c("x", "y"), list(y = "x")), where = is.na(d13), visit = "y",
                     blots = list(y = list(donors = 5L)))
out$pf13_mice_seed_mode_differs <- {   # documents that a plain mice(seed=) call is a DIFFERENT stream design
  RNGkind("Mersenne-Twister", "Inversion", "Rejection")
  i2 <- mice(d13, m = 2, maxit = 5, method = c(x = "", y = "pmm"), predictorMatrix = pm(c("x", "y"), list(y = "x")),
             seed = 1313, printFlag = FALSE, donors = 5L)
  sprintf("%a", i2$imp$y[[1]])
}
out$session <- list(r = R.version.string, mice = as.character(packageVersion("mice")), rng = RNGkind())
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), null = "null", na = "null"),
           file.path(root, "mi_mice_reference.json"), useBytes = TRUE)
cat("ok\n")
