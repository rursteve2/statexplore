# V15-PF07 native oracle: plain R fits (stats::t.test / lm / glm) of each fixed completion, written WITHOUT any
# StatExplore code, and native pooling by mice 3.20.0 (pool / pool.scalar with the DECLARED complete-data df) and
# mitml 0.4-5 .D1 (joint tests; reference library only).
# Usage: Rscript oracle_native.R <fixture_dir> <app_library> <reference_library>
args <- commandArgs(TRUE); stopifnot(length(args) == 3); fx <- args[1]; .libPaths(c(args[3], args[2]))
options(digits = 17, warn = 1)
suppressPackageStartupMessages({ library(mice); library(jsonlite) })
stopifnot(as.character(packageVersion("mice")) == "3.20.0")
long <- read.csv(file.path(fx, "PF07_completions.csv"))
obs <- read.csv(file.path(fx, "PF07_data.csv"))
M <- 5
cd <- function(i) {
  d <- long[long$.imp == i, names(obs)]
  d$grp <- factor(d$grp, levels = 1:2, labels = c("A", "B"))
  d$arm3 <- factor(d$arm3, levels = 1:3, labels = c("Control", "Low", "High"))
  d$ybin <- factor(d$ybin, levels = 0:1, labels = c("No", "Yes"))
  rownames(d) <- d$id; d }
rows <- list(); add <- function(cfg, key, v, src) {
  stopifnot(length(v) == 1)
  rows[[length(rows) + 1L]] <<- data.frame(config = cfg, key = key, value = format(as.numeric(v), digits = 17), source = src) }
ci <- function(df) if (is.infinite(df)) qnorm(0.975) else qt(0.975, df)
lp2 <- function(stat, df) if (is.infinite(df)) log(2) + pnorm(-abs(stat), log.p = TRUE) else
  pbeta(df / (df + stat^2), df / 2, 0.5, log.p = TRUE)
pooled <- function(cfg, term, Q, U, dfcom, ratio = FALSE) {
  p <- mice::pool.scalar(Q, U, dfcom = dfcom); se <- sqrt(p$t); m <- length(Q)
  z <- c(qbar = p$qbar, ubar = p$ubar, b = p$b, t = p$t, df = p$df, riv = p$r, lambda = (1 + 1 / m) * p$b / p$t,
         fmi = p$fmi, se = se, ci_low = p$qbar - ci(p$df) * se, ci_high = p$qbar + ci(p$df) * se,
         logp = lp2(p$qbar / se, p$df))
  if (ratio) z <- c(z, ratio = exp(p$qbar), ratio_low = exp(p$qbar - ci(p$df) * se), ratio_high = exp(p$qbar + ci(p$df) * se))
  for (k in names(z)) add(cfg, paste0("pooled.", term, ".", k), z[[k]], "mice::pool.scalar")
}
per_imp <- function(cfg, i, est, V, dfcom, n) {
  for (a in names(est)) { add(cfg, paste0("imp", i, ".", a, ".est"), est[[a]], "native fit")
    for (b in names(est)) add(cfg, paste0("imp", i, ".cov[", a, ",", b, "]"), V[a, b], "native fit") }
  add(cfg, paste0("imp", i, ".dfcom"), dfcom, "native fit"); add(cfg, paste0("imp", i, ".n"), n, "native fit")
}
D1 <- function(cfg, lab, Qs, Us, idx, dfcom) {
  Qh <- t(do.call(rbind, lapply(Qs, function(q) q[idx]))); Uh <- simplify2array(lapply(Us, function(u) u[idx, idx, drop = FALSE]))
  if (is.null(dim(Uh)) || length(dim(Uh)) == 2) Uh <- array(Uh, c(length(idx), length(idx), length(Qs)))
  r <- mitml:::.D1(Qhat = Qh, Uhat = Uh, df.com = if (is.finite(dfcom)) dfcom else NULL)
  add(cfg, paste0("D1[", lab, "].F"), r$F, "mitml:::.D1"); add(cfg, paste0("D1[", lab, "].df1"), r$k, "mitml:::.D1")
  add(cfg, paste0("D1[", lab, "].df2"), r$v, "mitml:::.D1"); add(cfg, paste0("D1[", lab, "].riv"), r$r, "mitml:::.D1")
  add(cfg, paste0("D1[", lab, "].logp"), pf(r$F, r$k, r$v, lower.tail = FALSE, log.p = TRUE), "pf")
}

# ---- C01 one-sample mean of y (t_one_sample, mu = 0)
Q <- U <- dfs <- numeric(M)
for (i in 1:M) { d <- cd(i); tt <- t.test(d$y); Q[i] <- unname(tt$estimate); U[i] <- tt$stderr^2; dfs[i] <- tt$parameter
  per_imp("C01", i, c(mean = Q[i]), matrix(U[i], 1, 1, dimnames = list("mean", "mean")), dfs[i], nrow(d)) }
pooled("C01", "mean", Q, U, unique(dfs))
# ---- C02 Student / C03 Welch: difference A - B (t.test level order)
for (cfg in c("C02", "C03")) {
  welch <- cfg == "C03"
  for (i in 1:M) { d <- cd(i); tt <- t.test(y ~ grp, data = d, var.equal = !welch)
    Q[i] <- unname(tt$estimate[1] - tt$estimate[2]); U[i] <- tt$stderr^2; dfs[i] <- unname(tt$parameter)
    per_imp(cfg, i, c(difference = Q[i]), matrix(U[i], 1, 1, dimnames = list("difference", "difference")), dfs[i], nrow(d)) }
  dfc <- if (welch) min(dfs) else unique(dfs)      # declared: Welch complete-data df = min over imputations
  add(cfg, "dfcom_declared", dfc, "convention")
  pooled(cfg, "difference", Q, U, dfc)
}
# ---- C04 paired post - pre
for (i in 1:M) { d <- cd(i); tt <- t.test(d$post, d$pre, paired = TRUE); Q[i] <- unname(tt$estimate); U[i] <- tt$stderr^2
  dfs[i] <- tt$parameter; per_imp("C04", i, c(mean_difference = Q[i]), matrix(U[i], 1, 1, dimnames = list("mean_difference", "mean_difference")), dfs[i], nrow(d)) }
pooled("C04", "mean_difference", Q, U, unique(dfs))
# ---- regression configurations
reg <- function(cfg, fitfun, dfcom_fun, ratio = FALSE, contrasts = list(), joints = list()) {
  fits <- lapply(1:M, function(i) fitfun(cd(i)))
  Qs <- lapply(fits, coef); Us <- lapply(fits, vcov)
  dfc <- unique(vapply(fits, dfcom_fun, numeric(1))); stopifnot(length(dfc) == 1)
  for (i in 1:M) per_imp(cfg, i, Qs[[i]], Us[[i]], dfc, nobs(fits[[i]]))
  terms <- names(Qs[[1]])
  for (a in seq_along(terms)) pooled(cfg, terms[a], vapply(Qs, `[`, 0, a), vapply(Us, function(u) u[a, a], 0), dfc, ratio)
  pp <- mice::pool(as.mira(fits), dfcom = dfc)$pooled           # native mice::pool route (same dfcom)
  for (j in seq_len(nrow(pp))) for (k in c("estimate", "t", "df", "fmi"))
    add(cfg, paste0("mice_pool.", pp$term[j], ".", k), pp[[k]][j], "mice::pool")
  for (nm in names(contrasts)) { L <- contrasts[[nm]][terms]; L[is.na(L)] <- 0
    pooled(cfg, nm, vapply(Qs, function(q) sum(L * q), 0), vapply(Us, function(u) drop(t(L) %*% u %*% L), 0), dfc, ratio) }
  for (nm in names(joints)) D1(cfg, nm, Qs, Us, match(joints[[nm]], terms), dfc)
  add(cfg, "dfcom_declared", dfc, "convention")
  invisible(fits)
}
reg("C05", function(d) lm(y ~ x1 + x2 + grp + arm3, data = d), function(f) f$df.residual,
    contrasts = list("arm3High-arm3Low" = c(arm3High = 1, arm3Low = -1)),
    joints = list(arm3 = c("arm3Low", "arm3High"), all = c("x1", "x2", "grpB", "arm3Low", "arm3High")))
reg("C06", function(d) { d$x1 <- d$x1 - mean(d$x1); lm(y ~ arm3 + x1, data = d) }, function(f) f$df.residual,
    contrasts = list("arm3High-arm3Low" = c(arm3High = 1, arm3Low = -1)), joints = list(arm3 = c("arm3Low", "arm3High")))
reg("C07", function(d) { d$ev <- as.integer(d$ybin == "Yes"); glm(ev ~ x1 + grp, data = d, family = binomial()) },
    function(f) Inf, ratio = TRUE, joints = list(all = c("x1", "grpB")))
reg("C08", function(d) glm(count ~ x1 + grp + offset(log(time)), data = d, family = poisson(link = "log"),
                           control = glm.control(epsilon = 1e-11, maxit = 200)), function(f) Inf, ratio = TRUE)
reg("C09", function(d) glm(count ~ x1 + grp, data = d, family = poisson(link = "log"),
                           control = glm.control(epsilon = 1e-11, maxit = 200)), function(f) Inf, ratio = TRUE)
out <- do.call(rbind, rows)
write.csv(out, file.path(fx, "expected_native.csv"), row.names = FALSE)
writeLines(c(capture.output(sessionInfo()), paste("mitml", packageVersion("mitml"))), file.path(fx, "logs", "oracle_native_session.txt"))
cat("rows:", nrow(out), "\n")
