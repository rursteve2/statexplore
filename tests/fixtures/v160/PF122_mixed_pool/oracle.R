.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# PF122 part A oracle (independent of StatExplore code): lme4::lmer / glmer per FROZEN completed dataset, then Rubin's
# rules with complete-data df = Inf written out (Rubin 1987 df = (m - 1) / lambda^2), D1 of the arm term with the
# Li et al. (1991) df for infinite complete-data df. Writes expected.csv (17 significant digits).
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
suppressPackageStartupMessages(library(lme4))
long <- utils::read.csv(file.path(here, "PF122_completions.csv"))
m <- max(long$.imp)
fits <- function(kind) lapply(seq_len(m), function(i) {
  d <- long[long$.imp == i, ]
  d$arm <- factor(d$arm, levels = 1:3, labels = c("A", "B", "C")); d$g <- factor(d$clinic)
  f <- switch(kind,
    REML = lmer(y ~ x + arm + (1 + x | g), data = d, REML = TRUE),
    ML = lmer(y ~ x + arm + (1 | g), data = d, REML = FALSE),
    GLMM = glmer(b ~ x + arm + (1 | g), data = d, family = binomial, nAGQ = 1))
  list(b = fixef(f), V = as.matrix(vcov(f)), conv = f@optinfo$conv$lme4$messages, sing = isSingular(f))
})
out <- list()
put <- function(prefix, x) for (n in names(x)) out[[paste0(prefix, ".", n)]] <<- x[[n]]
for (kind in c("REML", "ML", "GLMM")) {
  F <- fits(kind)
  stopifnot(all(vapply(F, function(f) is.null(f$conv), TRUE)))
  out[[paste0(kind, ".singular_any")]] <- as.numeric(any(vapply(F, function(f) f$sing, TRUE)))
  nm <- names(F[[1]]$b)
  for (j in seq_along(nm)) {
    q <- vapply(F, function(f) f$b[j], 0); u <- vapply(F, function(f) f$V[j, j], 0)
    qbar <- mean(q); ubar <- mean(u); b <- var(q); t <- ubar + (1 + 1 / m) * b
    lam <- (1 + 1 / m) * b / t; df <- (m - 1) / lam^2; riv <- (1 + 1 / m) * b / ubar
    se <- sqrt(t); st <- qbar / se
    put(paste0(kind, ".", nm[j]), list(qbar = qbar, ubar = ubar, b = b, t = t, df = df, se = se,
        fmi = (riv + 2 / (df + 3)) / (riv + 1), logp = log(2) + pt(abs(st), df, lower.tail = FALSE, log.p = TRUE),
        ci_low = qbar - qt(0.975, df) * se, ci_high = qbar + qt(0.975, df) * se))
  }
  idx <- grep("^arm", nm); k <- length(idx)
  Q <- t(vapply(F, function(f) f$b[idx], numeric(k))); Ub <- Reduce(`+`, lapply(F, function(f) f$V[idx, idx])) / m
  B <- cov(Q); r <- (1 + 1 / m) * sum(diag(B %*% solve(Ub))) / k; d <- colMeans(Q)
  Fs <- as.numeric(t(d) %*% solve(Ub) %*% d) / (k * (1 + r)); tt <- k * (m - 1)
  df2 <- if (tt > 4) 4 + (tt - 4) * (1 + (1 - 2 / tt) / r)^2 else tt * (1 + 1 / k) * (1 + 1 / r)^2 / 2
  put(paste0(kind, ".D1arm"), list(F = Fs, df1 = k, df2 = df2, logp = pf(Fs, k, df2, lower.tail = FALSE, log.p = TRUE)))
}
vals <- vapply(out, function(x) formatC(x, digits = 17, format = "g"), "")
utils::write.csv(data.frame(key = names(out), expected = vals), file.path(here, "expected.csv"), row.names = FALSE)
cat(length(out), "values; lme4", as.character(packageVersion("lme4")), "\n")
