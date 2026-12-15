## C5 - I08 survey-design MI feasibility (PF122/PF123). Base seed 124500; population seed 124499.
source("E:/sx_v160_work/mi/calib/common.R")
suppressPackageStartupMessages(library(survey))
BASE <- 124500; M <- 10; MAXIT <- 10
A <- args_cell_range(); A$cell <- "S"
popf <- file.path(CALIB_DIR, "c5_population.rds")
if (!file.exists(popf)) {
  set.seed(124499)
  Nh <- c(8000, 6000, 4000, 2000); h <- rep(0:3, Nh); N <- sum(Nh)
  psu <- rep(seq_len(N / 50), each = 50)                 # PSUs of 50 consecutive units within strata
  x <- rnorm(N, 0.3 * h, 1)
  v <- rnorm(N / 50, 0, 0.3)[psu]
  y <- 1 + 0.5 * x + 0.3 * h + v + rnorm(N)
  pop <- data.frame(stratum = h, psu = psu, x = x, y = y)
  saveRDS(pop, popf)
}
pop <- readRDS(popf)
truth <- c(slope = unname(coef(lm(y ~ x, data = pop))[2]), mean = mean(pop$y))
my <- mean(pop$y); sy <- sd(pop$y)
pop$pi_u <- 0.15 * plogis(-1 + 0.8 * (pop$y - my) / sy) * 2
psu_by_h <- split(unique(pop$psu), pop$stratum[!duplicated(pop$psu)])
out <- file.path(RAW_DIR, sprintf("c5_%s_%s.csv", A$cell, A$tag))
done <- done_r("c5_", A$cell)

for (r in A$from:A$to) {
  if (r %in% done) next
  seed <- BASE + r; set.seed(seed)
  t0 <- proc.time()[["elapsed"]]
  res <- tryCatch({
    sel <- unlist(lapply(psu_by_h, function(p) p[sample.int(length(p), 10)]))
    cand <- pop[pop$psu %in% sel, ]
    cand <- cand[order(cand$psu, seq_len(nrow(cand))), ]
    take <- runif(nrow(cand)) < cand$pi_u
    s <- cand[take, ]
    npsu_h <- sapply(psu_by_h, length)[as.character(s$stratum)]
    s$w <- 1 / ((10 / npsu_h) * s$pi_u)
    ymis <- runif(nrow(s)) < plogis(-1.5 + 0.5 * s$x)
    dat <- data.frame(y = ifelse(ymis, NA, s$y), x = s$x, stratum = factor(s$stratum),
                      psu = factor(s$psu), lw = log(s$w))
    meth <- make.method(dat); meth[] <- ""; meth["y"] <- "pmm"
    pred <- make.predictorMatrix(dat); pred[,] <- 0; pred["y", c("x", "stratum", "psu", "lw")] <- 1
    imp <- mice(dat, m = M, maxit = MAXIT, method = meth, predictorMatrix = pred, seed = seed, printFlag = FALSE)
    q <- u <- matrix(NA, M, 2); dfc <- NA
    for (i in seq_len(M)) {
      d <- complete(imp, i); d$w <- exp(d$lw); d$psu <- as.integer(as.character(d$psu))
      if (anyNA(d$y)) stop("missing values remain after imputation")
      des <- svydesign(ids = ~psu, strata = ~stratum, weights = ~w, nest = TRUE, data = d)
      f <- svyglm(y ~ x, design = des)
      mn <- svymean(~y, des)
      q[i, ] <- c(coef(f)[["x"]], coef(mn)[[1]])
      u[i, ] <- c(vcov(f)["x", "x"], as.numeric(vcov(mn)))
      dfc <- degf(des)
    }
    list(q = q, u = u, dfc = dfc, n = nrow(s), nmis = sum(ymis), nlog = if (is.null(imp$loggedEvents)) 0 else nrow(imp$loggedEvents))
  }, error = function(e) e)
  secs <- proc.time()[["elapsed"]] - t0
  rows <- list()
  for (k in 1:2) {
    nm <- names(truth)[k]
    if (inherits(res, "error")) {
      rows[[k]] <- mkrow("C5", A$cell, "pmm", r, seed, nm, truth[[nm]], status = "failed", err = conditionMessage(res),
                         secs = secs, extra = list(dfc = NA, n_sample = NA, n_mis = NA, n_logged = NA))
    } else {
      p <- rubin(res$q[, k], res$u[, k], dfc = res$dfc)
      rows[[k]] <- mkrow("C5", A$cell, "pmm", r, seed, nm, truth[[nm]], p = p, secs = secs,
                         extra = list(dfc = res$dfc, n_sample = res$n, n_mis = res$nmis, n_logged = res$nlog))
    }
  }
  append_rows(out, rows)
  cat(sprintf("%s C5 r=%d done (%.1fs)\n", format(Sys.time(), "%H:%M:%S"), r, secs))
}
cat("FINISHED\n")
