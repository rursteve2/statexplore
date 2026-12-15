## C4 - I06 factor inference after MI (PF123). Base seed 123500.
source("E:/sx_v160_work/mi/calib/common.R")
BASE <- 123500; M <- 10; MAXIT <- 10; NB <- 100; N <- 300
A <- args_cell_range(); A$cell <- "F"
out <- file.path(RAW_DIR, sprintf("c4_%s_%s.csv", A$cell, A$tag))
done <- done_r("c4_", A$cell)
L <- matrix(0, 6, 2); L[1:3, 1] <- c(0.75, 0.65, 0.55); L[4:6, 2] <- c(0.75, 0.65, 0.55)
PSI <- 1 - rowSums(L^2)
tucker <- function(a, b) sum(a * b) / sqrt(sum(a^2) * sum(b^2))
## permutation x sign pattern of loading matrix Lam maximising summed Tucker congruence with Ref
align <- function(Lam, Ref) {
  best <- NULL; bs <- -Inf
  for (perm in list(1:2, 2:1)) for (s1 in c(1, -1)) for (s2 in c(1, -1)) {
    X <- Lam[, perm, drop = FALSE] %*% diag(c(s1, s2))
    cg <- c(tucker(X[, 1], Ref[, 1]), tucker(X[, 2], Ref[, 2]))
    if (sum(cg) > bs) { bs <- sum(cg); best <- list(L = X, cong = cg) }
  }
  best
}
## returns list(L, heywood) ; heywood = any uniqueness <= 0.005 (factanal lower bound)
fa_fit <- function(d) { f <- factanal(x = d, factors = 2, rotation = "varimax")
  list(L = unclass(loadings(f))[, 1:2], heywood = any(f$uniquenesses <= 0.005)) }
gen <- function() {
  F <- matrix(rnorm(N * 2), N, 2)
  X <- F %*% t(L) + matrix(rnorm(N * 6), N, 6) %*% diag(sqrt(PSI))
  d <- as.data.frame(X); names(d) <- paste0("i", 1:6)
  m1 <- runif(N) < plogis(-1.5 + 0.8 * d$i5)
  m4 <- runif(N) < plogis(-1.5 + 0.8 * d$i2)
  d$i1[m1] <- NA; d$i4[m4] <- NA
  d
}
ent <- paste0("L", rep(1:6, 2), "F", rep(1:2, each = 6))   # column-major order of the 6x2 matrix
for (r in A$from:A$to) {
  if (r %in% done) next
  seed <- BASE + r; set.seed(seed)
  t0 <- proc.time()[["elapsed"]]
  res <- tryCatch({
    dat <- gen()
    meth <- make.method(dat); meth[] <- ""; meth[c("i1", "i4")] <- "pmm"
    pred <- make.predictorMatrix(dat); pred[,] <- 0
    pred["i1", setdiff(names(dat), "i1")] <- 1; pred["i4", setdiff(names(dat), "i4")] <- 1
    imp <- mice(dat, m = M, maxit = MAXIT, method = meth, predictorMatrix = pred, seed = seed, printFlag = FALSE)
    cds <- lapply(seq_len(M), function(i) complete(imp, i))
    if (any(sapply(cds, anyNA))) stop("missing values remain after imputation")
    Rbar <- Reduce(`+`, lapply(cds, cor)) / M
    ref0 <- unclass(loadings(factanal(covmat = Rbar, n.obs = N, factors = 2, rotation = "varimax")))[, 1:2]
    refa <- align(ref0, L); Ref <- refa$L         # orient the reference to the estimand's column order/signs
    ## Invalid fit (clarification from the orchestrating agent, CONTRACTS.md invalid-replicate rule):
    ## factanal error OR any uniqueness <= 0.005 OR min Tucker congruence with the reference < 0.90.
    ## Same three conditions on an imputation's own fit = structure mismatch -> replicate withheld.
    q <- u <- matrix(NA, M, 12); mism <- 0; ninv <- integer(M); withheld <- FALSE; bc <- c(err = 0, hey = 0, cong = 0)
    for (i in seq_len(M)) {
      fi <- tryCatch(fa_fit(cds[[i]]), error = function(e) NULL)
      if (is.null(fi)) { mism <- mism + 1; next }
      a <- align(fi$L, Ref)
      if (fi$heywood || min(a$cong) < 0.90) { mism <- mism + 1; next }
      q[i, ] <- as.vector(a$L)
      bl <- matrix(NA, NB, 12)
      for (bb in seq_len(NB)) {
        db <- cds[[i]][sample.int(N, N, replace = TRUE), ]
        fb <- tryCatch(fa_fit(db), error = function(e) NULL)
        if (is.null(fb)) { ninv[i] <- ninv[i] + 1; bc["err"] <- bc["err"] + 1; next }
        ab <- align(fb$L, Ref)
        if (fb$heywood) bc["hey"] <- bc["hey"] + 1
        if (min(ab$cong) < 0.90) bc["cong"] <- bc["cong"] + 1
        if (fb$heywood || min(ab$cong) < 0.90) { ninv[i] <- ninv[i] + 1; next }
        bl[bb, ] <- as.vector(ab$L)
      }
      if (ninv[i] / NB > 0.05) withheld <- TRUE
      u[i, ] <- apply(bl, 2, var, na.rm = TRUE)
    }
    if (mism > 0) withheld <- TRUE
    bmism <- paste0("err=", bc["err"], " heywood=", bc["hey"], " lowcong=", bc["cong"])
    list(q = q, u = u, mism = mism, ninv = sum(ninv), maxinv = max(ninv), bmism = bmism, withheld = withheld,
         refcong = min(refa$cong))
  }, error = function(e) e)
  secs <- proc.time()[["elapsed"]] - t0
  rows <- list()
  for (k in 1:12) {
    if (inherits(res, "error")) {
      rows[[k]] <- mkrow("C4", A$cell, "pmm", r, seed, ent[k], as.vector(L)[k], status = "failed", err = conditionMessage(res),
                         secs = secs, extra = list(n_mismatch = NA, n_boot_invalid = NA, max_boot_invalid = NA,
                                                   boot_invalid_breakdown = NA, ref_min_cong_true = NA))
    } else {
      p <- if (res$withheld) NULL else rubin(res$q[, k], res$u[, k])   # nothing computed for withheld replicates
      rows[[k]] <- mkrow("C4", A$cell, "pmm", r, seed, ent[k], as.vector(L)[k], p = p,
                         status = if (res$withheld) "withheld" else "ok", secs = secs,
                         extra = list(n_mismatch = res$mism, n_boot_invalid = res$ninv, max_boot_invalid = res$maxinv,
                                      boot_invalid_breakdown = res$bmism, ref_min_cong_true = res$refcong))
    }
  }
  append_rows(out, rows)
  cat(sprintf("%s C4 r=%d done (%.1fs)\n", format(Sys.time(), "%H:%M:%S"), r, secs))
}
cat("FINISHED\n")
