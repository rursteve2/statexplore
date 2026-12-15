## C3 - I05 pooled reliability / ICC / variance components (PF123). Base seed 123000.
## Cells: A1 (alpha, n=200), A2 (alpha, n=100), I1 (ICC 0.2), I2 (ICC 0.4).
source("E:/sx_v160_work/mi/calib/common.R")
suppressPackageStartupMessages(library(lme4))
BASE <- 123000; M <- 20
A <- args_cell_range()
out <- file.path(RAW_DIR, sprintf("c3_%s_%s.csv", A$cell, A$tag))
done <- done_r("c3_", A$cell)
is_alpha <- A$cell %in% c("A1", "A2")

## ---- alpha ----
K <- 5
Sig <- matrix(0.49, K, K); diag(Sig) <- 1          # loadings 0.7, uniquenesses 0.51
alpha_of <- function(S) { k <- ncol(S); k / (k - 1) * (1 - sum(diag(S)) / sum(S)) }
ALPHA_TRUE <- alpha_of(Sig)
alpha_var <- function(S, n) {   # van Zyl, Neudecker & Nel (2000) asymptotic variance / n
  k <- ncol(S); j <- rep(1, k); jSj <- sum(S); S2 <- S %*% S
  2 * k^2 / ((k - 1)^2 * jSj^3) * (jSj * (sum(diag(S2)) + sum(diag(S))^2) - 2 * sum(diag(S)) * sum(S2)) / n
}
gen_alpha <- function(n) {
  F <- rnorm(n)
  X <- 0.7 * F + matrix(rnorm(n * K, 0, sqrt(0.51)), n, K)
  v <- 0.5 * F + rnorm(n, 0, sqrt(0.75))
  pm <- plogis(-1.8 + 0.7 * v)
  for (i in 1:3) X[runif(n) < pm, i] <- NA
  d <- as.data.frame(X); names(d) <- paste0("i", 1:K); d$v <- v; d
}

## ---- ICC ----
J <- 40; KC <- 5; NC <- J * KC
gen_icc <- function(icc) {
  g <- rep(seq_len(J), each = KC)
  a <- rnorm(J, 0, sqrt(icc))[g]; e <- rnorm(NC, 0, sqrt(1 - icc))   # total variance 1, mu = 0
  y <- a + e
  v <- 0.5 * (a + e) + rnorm(NC, 0, sqrt(0.75))
  y[runif(NC) < plogis(-1.5 + 0.7 * v)] <- NA
  data.frame(y = y, v = v, g = g)
}
anova1 <- function(y, g) {
  gm <- tapply(y, g, mean); mu <- mean(y)
  msb <- KC * sum((gm - mu)^2) / (J - 1)
  msw <- sum((y - gm[as.character(g)])^2) / (NC - J)
  c(msb = msb, msw = msw)
}

for (r in A$from:A$to) {
  if (r %in% done) next
  seed <- BASE + r; set.seed(seed)
  t0 <- proc.time()[["elapsed"]]
  if (is_alpha) {
    n <- if (A$cell == "A1") 200 else 100
    res <- tryCatch({
      dat <- gen_alpha(n)
      meth <- make.method(dat); meth[] <- ""; meth[paste0("i", 1:3)] <- "pmm"
      pred <- make.predictorMatrix(dat); pred[,] <- 0
      for (i in 1:3) pred[paste0("i", i), setdiff(names(dat), paste0("i", i))] <- 1
      imp <- mice(dat, m = M, maxit = 10, method = meth, predictorMatrix = pred, seed = seed, printFlag = FALSE)
      th <- U <- al <- numeric(M)
      for (i in seq_len(M)) {
        S <- cov(as.matrix(complete(imp, i)[, 1:K]))
        if (anyNA(S)) stop("missing values remain after imputation")
        al[i] <- alpha_of(S); th[i] <- log(1 - al[i]); U[i] <- alpha_var(S, n) / (1 - al[i])^2
      }
      list(p = rubin(th, U), nlog = if (is.null(imp$loggedEvents)) 0 else nrow(imp$loggedEvents))
    }, error = function(e) e)
    secs <- proc.time()[["elapsed"]] - t0
    row <- if (inherits(res, "error"))
      mkrow("C3", A$cell, "pmm", r, seed, "alpha", ALPHA_TRUE, status = "failed", err = conditionMessage(res),
            secs = secs, extra = list(n_logged = NA, n_sb_nonpos = NA))
    else mkrow("C3", A$cell, "pmm", r, seed, "alpha", ALPHA_TRUE, p = res$p,
               est = 1 - exp(res$p$qbar), lo = 1 - exp(res$p$hi), hi = 1 - exp(res$p$lo), secs = secs,
               extra = list(n_logged = res$nlog, n_sb_nonpos = NA))
    append_rows(out, list(row))
  } else {
    icc <- if (A$cell == "I1") 0.2 else 0.4
    tr <- c(icc = icc, log_sb2 = log(icc), log_sw2 = log(1 - icc))
    res <- tryCatch({
      dat <- gen_icc(icc)
      meth <- make.method(dat); meth[] <- ""; meth["y"] <- "2l.lmer"
      pred <- make.predictorMatrix(dat); pred[,] <- 0; pred["y", "g"] <- -2; pred["y", "v"] <- 1
      imp <- mice(dat, m = M, maxit = 5, method = meth, predictorMatrix = pred, seed = seed, printFlag = FALSE)
      q <- u <- matrix(NA, M, 3); nonpos <- 0
      for (i in seq_len(M)) {
        d <- complete(imp, i); if (anyNA(d$y)) stop("missing values remain after imputation")
        ms <- anova1(d$y, d$g); msb <- ms[["msb"]]; msw <- ms[["msw"]]
        ic <- (msb - msw) / (msb + (KC - 1) * msw)
        q[i, 1] <- 0.5 * log((1 + (KC - 1) * ic) / (1 - ic)); u[i, 1] <- KC / (2 * (KC - 1) * (J - 2))
        q[i, 3] <- log(msw); u[i, 3] <- 2 / (NC - J)
        sb2 <- (msb - msw) / KC
        if (sb2 <= 0) { nonpos <- nonpos + 1 } else {
          q[i, 2] <- log(sb2); u[i, 2] <- (2 * msb^2 / (J - 1) + 2 * msw^2 / (NC - J)) / (KC^2 * sb2^2)
        }
      }
      list(q = q, u = u, nonpos = nonpos, nlog = if (is.null(imp$loggedEvents)) 0 else nrow(imp$loggedEvents))
    }, error = function(e) e)
    secs <- proc.time()[["elapsed"]] - t0
    rows <- list()
    for (k in 1:3) {
      nm <- names(tr)[k]
      if (inherits(res, "error")) {
        rows[[k]] <- mkrow("C3", A$cell, "2l.lmer", r, seed, nm, tr[[nm]], status = "failed", err = conditionMessage(res),
                           secs = secs, extra = list(n_logged = NA, n_sb_nonpos = NA))
      } else {
        st <- if (res$nonpos > 0) "withheld" else "ok"
        ex <- list(n_logged = res$nlog, n_sb_nonpos = res$nonpos)
        if (k == 2 && res$nonpos > 0) {
          rows[[k]] <- mkrow("C3", A$cell, "2l.lmer", r, seed, nm, tr[[nm]], status = st, secs = secs, extra = ex)
        } else {
          p <- rubin(res$q[, k], res$u[, k])
          if (k == 1) {
            bt <- function(z) (exp(2 * z) - 1) / (exp(2 * z) + KC - 1)
            rows[[k]] <- mkrow("C3", A$cell, "2l.lmer", r, seed, nm, tr[[nm]], p = p, status = st,
                               est = bt(p$qbar), lo = bt(p$lo), hi = bt(p$hi), secs = secs, extra = ex)
          } else rows[[k]] <- mkrow("C3", A$cell, "2l.lmer", r, seed, nm, tr[[nm]], p = p, status = st, secs = secs, extra = ex)
        }
      }
    }
    append_rows(out, rows)
  }
  cat(sprintf("%s C3 cell %s r=%d done (%.1fs)\n", format(Sys.time(), "%H:%M:%S"), A$cell, r, secs))
}
cat("FINISHED\n")
