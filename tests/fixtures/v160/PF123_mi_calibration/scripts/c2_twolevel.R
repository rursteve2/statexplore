## C2 - I03/I04 two-level imputation + pooled LMM/GLMM fixed effects (PF122). Base seed 122000.
source("E:/sx_v160_work/mi/calib/common.R")
suppressPackageStartupMessages(library(lme4))
BASE <- 122000; M <- 10; MAXIT <- 5
A <- args_cell_range()
cells <- list(A = list(J = 30, nj = 10, icc = 0.1, tau1 = 0,   glmm = FALSE),
              B = list(J = 60, nj = 5,  icc = 0.3, tau1 = 0,   glmm = FALSE),
              C = list(J = 40, nj = 8,  icc = 0.2, tau1 = 0.3, glmm = FALSE),
              D = list(J = 40, nj = 8,  icc = 0.2, tau1 = 0,   glmm = TRUE))
cf <- cells[[A$cell]]
out <- file.path(RAW_DIR, sprintf("c2_%s_%s.csv", A$cell, A$tag))
done <- done_r("c2_", A$cell)

gen <- function(cf) {
  J <- cf$J; nj <- cf$nj; N <- J * nj
  g <- rep(seq_len(J), each = nj)
  w <- rnorm(J)[g]; x <- rnorm(N); z <- rnorm(N)
  if (!cf$glmm) {
    tau0sq <- cf$icc / (1 - cf$icc)
    u0 <- rnorm(J, 0, sqrt(tau0sq))[g]; u1 <- rnorm(J, 0, cf$tau1)[g]
    y <- 1 + (0.5 + u1) * x + 0.4 * w + u0 + rnorm(N)
    ymis <- runif(N) < plogis(-1.4 + 0.8 * z)
    xmis <- runif(N) < 0.10
    y[ymis] <- NA; x[xmis] <- NA
    data.frame(y = y, x = x, w = w, z = z, g = g)
  } else {
    tau0sq <- (pi^2 / 3) * cf$icc / (1 - cf$icc)   # ICC on the logistic latent scale
    u0 <- rnorm(J, 0, sqrt(tau0sq))[g]
    b <- as.numeric(runif(N) < plogis(-0.3 + 0.7 * x + 0.4 * w + u0))
    bmis <- runif(N) < plogis(-1.6 + 0.6 * z)
    xmis <- runif(N) < 0.10
    b[bmis] <- NA; x[xmis] <- NA
    data.frame(b = b, x = x, w = w, z = z, g = g)
  }
}

imp_setup <- function(dat, cell, flat = FALSE) {
  meth <- make.method(dat); meth[] <- ""
  pred <- make.predictorMatrix(dat); pred[,] <- 0
  tgt <- if (cell == "D") "b" else "y"
  if (flat) {
    meth[c(tgt, "x")] <- "pmm"
    pred[tgt, c("x", "w", "z")] <- 1
    pred["x", c(tgt, "w", "z")] <- 1
  } else {
    meth[tgt] <- if (cell == "D") "2l.bin" else "2l.lmer"
    meth["x"] <- "2l.lmer"
    pred[tgt, c("x", "w", "z")] <- 1; pred[tgt, "g"] <- -2
    if (cell == "C") pred[tgt, "x"] <- 2
    pred["x", c(tgt, "w", "z")] <- 1; pred["x", "g"] <- -2
  }
  list(meth = meth, pred = pred)
}

analyse <- function(imp, cell) {
  q <- matrix(NA, M, 2); u <- matrix(NA, M, 2); nconv <- 0; nsing <- 0
  for (i in seq_len(M)) {
    d <- complete(imp, i)
    ww <- with_warn(
      if (cell == "D") glmer(b ~ x + w + (1 | g), data = d, family = binomial, nAGQ = 1)
      else if (cell == "C") lmer(y ~ x + w + (1 + x | g), data = d, REML = TRUE)
      else lmer(y ~ x + w + (1 | g), data = d, REML = TRUE))
    fit <- ww$value
    if (any(grepl("converge", ww$warnings, ignore.case = TRUE))) nconv <- nconv + 1
    if (isSingular(fit)) nsing <- nsing + 1
    q[i, ] <- fixef(fit)[c("x", "w")]
    u[i, ] <- diag(as.matrix(vcov(fit)))[2:3]
  }
  list(q = q, u = u, nconv = nconv, nsing = nsing)
}

truth <- c(x = if (A$cell == "D") 0.7 else 0.5, w = 0.4)
methods <- c("2l", if (A$cell == "B") "pmm_flat")
for (r in A$from:A$to) {
  if (r %in% done) next
  seed <- BASE + r
  set.seed(seed)
  dat <- gen(cf)
  rows <- list()
  for (mth in methods) {
    t0 <- proc.time()[["elapsed"]]
    res <- tryCatch({
      s <- imp_setup(dat, A$cell, flat = (mth == "pmm_flat"))
      iw <- with_warn(mice(dat, m = M, maxit = MAXIT, method = s$meth, predictorMatrix = s$pred,
                           seed = seed, printFlag = FALSE))
      imp <- iw$value
      if (anyNA(complete(imp, 1))) stop("missing values remain after imputation")
      an <- analyse(imp, A$cell)
      list(an = an, nlog = if (is.null(imp$loggedEvents)) 0 else nrow(imp$loggedEvents),
           nimpwarn = length(iw$warnings))
    }, error = function(e) e)
    secs <- proc.time()[["elapsed"]] - t0
    for (k in 1:2) {
      nm <- c("x", "w")[k]
      if (inherits(res, "error")) {
        rows[[length(rows) + 1]] <- mkrow("C2", A$cell, mth, r, seed, nm, truth[[nm]], status = "failed",
          err = conditionMessage(res), secs = secs, extra = list(n_conv_warn = NA, n_singular = NA, n_logged = NA, n_imp_warn = NA))
      } else {
        p <- rubin(res$an$q[, k], res$an$u[, k], dfc = Inf)
        st <- if (res$an$nconv > 0) "nonconv" else "ok"
        rows[[length(rows) + 1]] <- mkrow("C2", A$cell, mth, r, seed, nm, truth[[nm]], p = p, status = st,
          secs = secs, extra = list(n_conv_warn = res$an$nconv, n_singular = res$an$nsing,
                                    n_logged = res$nlog, n_imp_warn = res$nimpwarn))
      }
    }
  }
  append_rows(out, rows)
  cat(sprintf("%s C2 cell %s r=%d done (%.1fs)\n", format(Sys.time(), "%H:%M:%S"), A$cell, r, secs))
}
cat("FINISHED\n")
