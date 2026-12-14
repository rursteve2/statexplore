# SX150-AUD-001 / -002 native references for Little's MCAR test under changes of origin / units (v1.5.1, mcar
# workstream). Never the app. Reference library only for norm 1.0-11.1 / naniar 1.1.0 (not in the app's r/library).
# Oracle 1 (native): norm::prelim.norm + em.norm(criterion = 1e-12, maxits = 100000) ML estimates, then Little's
#   d2 = sum_j n_j (ybar_j - mu_j)' Sigma_jj^-1 (ybar_j - mu_j), df = sum_j p_j - p, upper chi-square tail (the
#   V15-PF02 tight-oracle convention, tests/fixtures/v150/mi_tools/ref_pf02.R), on each TRANSFORMED data set.
# Oracle 2 (independent EM, base R only): ML EM for the multivariate normal with missing values written here from the
#   textbook E / M steps (conditional means and covariances per pattern), on the data centred at the observed means
#   (centring is part of the oracle; the statistic is translation invariant in exact arithmetic), convergence
#   max |change| / max(1, |value|) < 1e-13 on that scale.
# Oracle 3 (invariance law): every transform below is EXACT in binary64 (PF02 values are multiples of 2^-10 with
#   |x| < 16; shifts of 1e8 / -3e5 / 1e6 and power-of-two scales keep every value exact), so d2, df and p of the
#   transformed data equal those of the untransformed data mathematically: the expected values are the untransformed
#   native values (V15-PF02 expected.json "tight").
# Transforms (column-wise y = a + b x): see TRANSFORMS (also used verbatim by tests/test_v151_mcar_mcar.py).
# Adverse: x1 observed values set to 1 (constant column); native behaviour recorded.
# Positive control: near-singular data (n = 200, x3 = x1 + x2 + 0.01 e, 30 values per variable missing completely at
#   random, seed 151001) -- written to near_singular.csv.
# Usage: Rscript ref_aud001.R <this dir> <V15-PF02 dir> <reference library> <app r/library>
args <- commandArgs(TRUE); stopifnot(length(args) == 4)
fx <- args[1]; pf02 <- args[2]; .libPaths(c(args[3], args[4]))
options(digits = 17)
suppressPackageStartupMessages({ library(norm); library(naniar); library(jsonlite) })
TRANSFORMS <- list(
  identity      = list(a = c(0, 0, 0),        b = c(1, 1, 1)),
  shift_all_1e8 = list(a = c(1e8, 1e8, 1e8),  b = c(1, 1, 1)),
  shift_x2      = list(a = c(0, -3e5, 0),     b = c(1, 1, 1)),
  scale_x1_up   = list(a = c(0, 0, 0),        b = c(2^20, 1, 1)),
  scale_x3_down = list(a = c(0, 0, 0),        b = c(1, 1, 2^-20)),
  affine_mixed  = list(a = c(1e6, 0, 0.5),    b = c(2^-10, -4, 1)),
  scale_all_up  = list(a = c(0, 0, 0),        b = c(2^30, 2^30, 2^30))
)
little <- function(X, mu, S) {
  M <- is.na(X); key <- apply(M * 1, 1, paste, collapse = ""); keep <- rowSums(!M) > 0
  d2 <- 0; pj <- 0; np <- 0
  for (k in sort(unique(key[keep]))) {
    r <- which(key == k & keep); o <- !M[r[1], ]
    dv <- colMeans(X[r, o, drop = FALSE]) - mu[o]
    d2 <- d2 + length(r) * drop(t(dv) %*% solve(S[o, o, drop = FALSE], dv)); pj <- pj + sum(o); np <- np + 1
  }
  list(d2 = d2, df = pj - ncol(X), n_patterns = np)
}
em_norm <- function(X) { s <- prelim.norm(X); th <- em.norm(s, showits = FALSE, criterion = 1e-12, maxits = 100000)
  getparam.norm(s, th) }
em_base <- function(X, tol = 1e-13, maxit = 100000) {
  cen <- colMeans(X, na.rm = TRUE); Z <- sweep(X, 2, cen); n <- nrow(Z); p <- ncol(Z)
  mu <- rep(0, p); S <- diag(apply(Z, 2, function(z) mean(z^2, na.rm = TRUE)))
  for (it in 1:maxit) {
    T1 <- rep(0, p); T2 <- matrix(0, p, p)
    for (i in 1:n) {
      o <- !is.na(Z[i, ]); m <- !o; z <- Z[i, ]; C <- matrix(0, p, p)
      if (any(m)) {
        Bm <- S[m, o, drop = FALSE] %*% solve(S[o, o, drop = FALSE])
        z[m] <- mu[m] + Bm %*% (Z[i, o] - mu[o])
        C[m, m] <- S[m, m, drop = FALSE] - Bm %*% S[o, m, drop = FALSE]
      }
      T1 <- T1 + z; T2 <- T2 + z %o% z + C
    }
    mu2 <- T1 / n; S2 <- T2 / n - mu2 %o% mu2; S2 <- (S2 + t(S2)) / 2
    ch <- max(abs(mu2 - mu) / pmax(1, abs(mu)), abs(S2 - S) / pmax(1, abs(S)))
    mu <- mu2; S <- S2
    if (ch < tol) return(list(mu = mu + cen, sigma = S, iterations = it))
  }
  stop("base EM did not converge")
}
res <- function(X, par) { L <- little(X, as.numeric(par$mu), par$sigma)
  list(statistic = L$d2, df = L$df, p_value = pchisq(L$d2, L$df, lower.tail = FALSE),
       log_p = pchisq(L$d2, L$df, lower.tail = FALSE, log.p = TRUE), n_patterns = L$n_patterns,
       mu = as.numeric(par$mu), sigma = unname(par$sigma)) }
out <- list(versions = list(R = R.version.string, norm = as.character(packageVersion("norm")),
                            naniar = as.character(packageVersion("naniar"))), transforms = TRANSFORMS, cases = list())
for (f in c("pf02_mar", "pf02_mcar")) {
  X0 <- as.matrix(utils::read.csv(file.path(pf02, paste0(f, ".csv"))))
  for (tn in names(TRANSFORMS)) {
    tr <- TRANSFORMS[[tn]]; X <- sweep(sweep(X0, 2, tr$b, "*"), 2, tr$a, "+")
    stopifnot(isTRUE(all.equal(sweep(sweep(X, 2, tr$a, "-"), 2, tr$b, "/"), X0, tolerance = 0)))   # exact transform
    nat <- tryCatch(res(X, em_norm(X)), error = function(e) list(error = conditionMessage(e)))
    bas <- tryCatch(res(X, em_base(X)), error = function(e) list(error = conditionMessage(e)))
    out$cases[[paste(f, tn, sep = "|")]] <- list(norm_tight = nat, base_em = bas)
  }
}
# adverse: constant observed x1 (AUD-002); native behaviour only
X0 <- as.matrix(utils::read.csv(file.path(pf02, "pf02_mar.csv"))); Xc <- X0; Xc[!is.na(Xc[, 1]), 1] <- 1
out$constant_x1 <- list(
  norm = tryCatch({ r <- res(Xc, em_norm(Xc)); list(ok = TRUE, statistic = r$statistic) }, error = function(e) list(ok = FALSE, error = conditionMessage(e))),
  naniar = tryCatch({ t <- naniar::mcar_test(as.data.frame(Xc)); list(ok = TRUE, statistic = t$statistic, p = t$p.value) },
                    error = function(e) list(ok = FALSE, error = conditionMessage(e))))
# near-singular positive control
set.seed(151001)
z1 <- rnorm(200); z2 <- rnorm(200); z3 <- z1 + z2 + 0.01 * rnorm(200)
Xn <- round(cbind(x1 = z1, x2 = z2, x3 = z3) * 1024) / 1024             # multiples of 2^-10 (exact CSV round trip)
for (j in 1:3) Xn[sample.int(200, 30), j] <- NA
Xn[rowSums(is.na(Xn)) == 3, 1] <- round(z1[rowSums(is.na(Xn)) == 3] * 1024) / 1024     # no all-missing row
utils::write.csv(as.data.frame(Xn), file.path(fx, "near_singular.csv"), row.names = FALSE, na = "")
Xr <- as.matrix(utils::read.csv(file.path(fx, "near_singular.csv")))
stopifnot(isTRUE(all.equal(Xr, Xn, tolerance = 0, check.attributes = FALSE)))
out$near_singular <- list(norm_tight = res(Xr, em_norm(Xr)), base_em = res(Xr, em_base(Xr)),
                          cor_eigen_ratio = { s <- em_norm(Xr)$sigma; ev <- eigen(cov2cor(s), TRUE)$values; min(ev) / max(ev) })
writeLines(toJSON(out, digits = I(17), auto_unbox = TRUE, pretty = TRUE), file.path(fx, "expected.json"))
cat("ok\n")
