## C1 - I01 PMM guidance (PF121). Base seed 121000. Cells TAIL, MCAR x methods pmm, norm.
## Arg cell: TAIL or MCAR; both methods run on the same replicate dataset.
source("E:/sx_v160_work/mi/calib/common.R")
BASE <- 121000; M <- 20; MAXIT <- 10; N <- 200
A <- args_cell_range()
out <- file.path(RAW_DIR, sprintf("c1_%s_%s.csv", A$cell, A$tag))
done <- done_r("c1_", A$cell)
flag_metric <- function(dat) {
  obs <- !is.na(dat$y); nmis <- sum(!obs)
  if (nmis == 0) return(list(nmis = 0, beyond = 0, outer = 0, flag = 0L))
  f <- lm(y ~ x, data = dat[obs, ])
  fo <- fitted(f); fm <- predict(f, newdata = dat[!obs, , drop = FALSE])
  beyond <- mean(fm < min(fo) | fm > max(fo))
  qq <- quantile(fo, c(0.05, 0.95))
  outer <- mean(fm < qq[[1]] | fm > qq[[2]])
  list(nmis = nmis, beyond = beyond, outer = outer, flag = as.integer(nmis >= 5 && (beyond >= 0.05 || outer >= 0.30)))
}
for (r in A$from:A$to) {
  if (r %in% done) next
  seed <- BASE + r; set.seed(seed)
  x <- rnorm(N); y <- 1 + 0.8 * x + rnorm(N)
  mis <- if (A$cell == "TAIL") (x > quantile(x, 0.75)) & (runif(N) < 0.8) else runif(N) < 0.25
  dat <- data.frame(y = ifelse(mis, NA, y), x = x)
  fm <- flag_metric(dat)
  rows <- list()
  for (mth in c("pmm", "norm")) {
    t0 <- proc.time()[["elapsed"]]
    res <- tryCatch({
      meth <- c(y = mth, x = ""); pred <- make.predictorMatrix(dat); pred[,] <- 0; pred["y", "x"] <- 1
      imp <- mice(dat, m = M, maxit = MAXIT, method = meth, predictorMatrix = pred, seed = seed, printFlag = FALSE)
      s <- summary(pool(with(imp, lm(y ~ x)), dfcom = N - 2), conf.int = TRUE)
      pl <- pool(with(imp, lm(y ~ x)), dfcom = N - 2)$pooled
      list(s = s[s$term == "x", ], pl = pl[pl$term == "x", ])
    }, error = function(e) e)
    secs <- proc.time()[["elapsed"]] - t0
    ex <- list(n_mis = fm$nmis, beyond = fm$beyond, outer = fm$outer, flag = fm$flag)
    if (inherits(res, "error")) {
      rows[[mth]] <- mkrow("C1", A$cell, mth, r, seed, "slope", 0.8, status = "failed", err = conditionMessage(res), secs = secs, extra = ex)
    } else {
      p <- list(qbar = res$pl$estimate, ubar = res$pl$ubar, b = res$pl$b, t = res$pl$t, lambda = res$pl$lambda,
                df = res$pl$df, lo = res$s[["conf.low"]], hi = res$s[["conf.high"]])
      rows[[mth]] <- mkrow("C1", A$cell, mth, r, seed, "slope", 0.8, p = p, secs = secs, extra = ex)
    }
  }
  append_rows(out, rows)
  cat(sprintf("%s C1 cell %s r=%d done\n", format(Sys.time(), "%H:%M:%S"), A$cell, r))
}
cat("FINISHED\n")
