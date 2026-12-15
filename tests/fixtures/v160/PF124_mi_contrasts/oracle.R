.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# PF124 oracle (independent of StatExplore code): per-imputation lm / glm in plain R on the FROZEN completions, then
# Rubin's rules, Barnard-Rubin df, one-sided tests, Holm / Bonferroni, TOST / noninferiority, D1 (Li, Raghunathan &
# Rubin 1991; Reiter 2007 df for finite complete-data df) and D2 (Li, Meng, Raghunathan & Rubin 1991) written out from
# the published formulas. Writes expected.csv (key, value with 17 significant digits).
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
long <- utils::read.csv(file.path(here, "PF124_completions.csv"))
m <- max(long$.imp)
prep <- function(d) {
  d$grp <- factor(d$grp, levels = 1:2, labels = c("A", "B"))
  d$arm3 <- factor(d$arm3, levels = 1:3, labels = c("Control", "Low", "High"))
  d$ybin <- factor(d$ybin, levels = 0:1, labels = c("No", "Yes"))
  d
}
fits <- function(kind) lapply(seq_len(m), function(i) {
  d <- prep(long[long$.imp == i, ])
  f <- switch(kind,
    K1 = stats::lm(y ~ x1 + x2 + grp + arm3, data = d),
    K2 = stats::glm(ybin ~ x1 + arm3, family = stats::binomial(), data = d),
    K3 = { d$x1c <- d$x1 - mean(d$x1); stats::lm(y ~ arm3 + x1c, data = d) })
  list(b = stats::coef(f), V = stats::vcov(f), dfc = if (kind == "K2") Inf else stats::df.residual(f))
})
rubin <- function(q, u, dfc, null = 0, alt = "two.sided", level = 0.95) {
  qbar <- mean(q); ubar <- mean(u); b <- stats::var(q); t <- ubar + (1 + 1 / m) * b
  lam <- (1 + 1 / m) * b / t; riv <- (1 + 1 / m) * b / ubar
  nu_old <- (m - 1) / lam^2
  df <- if (is.infinite(dfc)) nu_old else { nu_obs <- (dfc + 1) / (dfc + 3) * dfc * (1 - lam); 1 / (1 / nu_old + 1 / nu_obs) }
  fmi <- (riv + 2 / (df + 3)) / (riv + 1)
  se <- sqrt(t); st <- (qbar - null) / se
  logp <- switch(alt, two.sided = log(2) + stats::pt(abs(st), df, lower.tail = FALSE, log.p = TRUE),
                 greater = stats::pt(st, df, lower.tail = FALSE, log.p = TRUE),
                 less = stats::pt(st, df, log.p = TRUE))
  crit2 <- stats::qt(1 - (1 - level) / 2, df); crit1 <- stats::qt(level, df)
  lo <- switch(alt, two.sided = qbar - crit2 * se, greater = qbar - crit1 * se, less = -Inf)
  hi <- switch(alt, two.sided = qbar + crit2 * se, greater = Inf, less = qbar + crit1 * se)
  list(qbar = qbar, ubar = ubar, b = b, t = t, se = se, df = df, fmi = fmi, riv = riv, lambda = lam, stat = st,
       logp = logp, ci_low = lo, ci_high = hi)
}
reiter <- function(r, tt, dfc) {
  a <- r * tt / (tt - 2); vstar <- (dfc + 1) / (dfc + 3) * dfc
  c0 <- 1 / (tt - 4); c1 <- vstar - 2 * (1 + a); c2 <- vstar - 4 * (1 + a)
  z <- 1 / c2 + c0 * (a^2 * c1 / ((1 + a)^2 * c2) + 8 * a^2 * c1 / ((1 + a) * c2^2) + 4 * a^2 / ((1 + a) * c2) +
                      4 * a^2 / (c2 * c1) + 16 * a^2 * c1 / c2^3 + 8 * a^2 / c2^2)
  4 + 1 / z
}
D1 <- function(F, R, null, dfc) {
  k <- nrow(R)
  Q <- t(vapply(F, function(f) as.numeric(R %*% f$b), numeric(k)))
  if (k == 1) Q <- matrix(Q, ncol = 1)
  U <- lapply(F, function(f) R %*% f$V %*% t(R))
  qbar <- colMeans(Q); ubar <- Reduce(`+`, U) / m; B <- stats::cov(Q)
  r <- (1 + 1 / m) * sum(diag(B %*% solve(ubar))) / k
  d <- qbar - null
  Fs <- as.numeric(t(d) %*% solve(ubar) %*% d) / (k * (1 + r))
  tt <- k * (m - 1)
  df2 <- if (is.finite(dfc)) reiter(r, tt, dfc) else if (tt > 4) 4 + (tt - 4) * (1 + (1 - 2 / tt) / r)^2 else
    tt * (1 + 1 / k) * (1 + 1 / r)^2 / 2
  list(F = Fs, df1 = k, df2 = df2, riv = r, logp = stats::pf(Fs, k, df2, lower.tail = FALSE, log.p = TRUE))
}
D2 <- function(F, R, null) {
  k <- nrow(R)
  d <- vapply(F, function(f) { e <- as.numeric(R %*% f$b) - null; as.numeric(t(e) %*% solve(R %*% f$V %*% t(R)) %*% e) }, 0)
  r <- (1 + 1 / m) * stats::var(sqrt(d))
  D <- (mean(d) / k - (m + 1) / (m - 1) * r) / (1 + r)
  df2 <- k^(-3 / m) * (m - 1) * (1 + 1 / r)^2
  list(F = max(D, 0), df1 = k, df2 = df2, riv = r, logp = stats::pf(max(D, 0), k, df2, lower.tail = FALSE, log.p = TRUE))
}
out <- list()
put <- function(prefix, x) for (n in names(x)) out[[paste0(prefix, ".", n)]] <<- x[[n]]
row <- function(F, w) { nm <- names(F[[1]]$b); v <- setNames(numeric(length(nm)), nm); v[names(w)] <- unlist(w); v }
con <- function(F, w, null = 0, alt = "two.sided") {
  L <- row(F, w)
  rubin(vapply(F, function(f) sum(L * f$b), 0), vapply(F, function(f) as.numeric(t(L) %*% f$V %*% L), 0), F[[1]]$dfc,
        null, alt)
}
# ---- K1 lm
F1 <- fits("K1")
k1 <- list(C1 = con(F1, list(arm3High = 1, arm3Low = -1)),
           C2 = con(F1, list(arm3High = 1), 0.2, "greater"),
           C3 = con(F1, list(arm3Low = 0.5, arm3High = 0.5), 1.5, "less"),
           C4 = con(F1, list(x1 = 1)))
for (n in names(k1)) put(paste0("K1.", n), k1[[n]])
lp <- vapply(k1, function(x) x$logp, 0)
ph <- stats::p.adjust(exp(lp), "holm"); pb <- stats::p.adjust(exp(lp), "bonferroni")
for (i in seq_along(lp)) { out[[paste0("K1.", names(k1)[i], ".p_holm")]] <- ph[i]; out[[paste0("K1.", names(k1)[i], ".p_bonferroni")]] <- pb[i] }
# C3 margin: noninferiority, margin -0.2, higher is better, alpha 0.025 (pooled t on the BR df)
c3 <- k1$C3
out[["K1.C3.ni.logp"]] <- stats::pt((c3$qbar - (-0.2)) / c3$se, c3$df, lower.tail = FALSE, log.p = TRUE)
out[["K1.C3.ni.bound"]] <- c3$qbar - stats::qt(1 - 0.025, c3$df) * c3$se
# C4 margin: equivalence [0.2, 0.9], alpha 0.05
c4 <- k1$C4
out[["K1.C4.eq.logp_lower"]] <- stats::pt((c4$qbar - 0.2) / c4$se, c4$df, lower.tail = FALSE, log.p = TRUE)
out[["K1.C4.eq.logp_upper"]] <- stats::pt((c4$qbar - 0.9) / c4$se, c4$df, log.p = TRUE)
out[["K1.C4.eq.ci_low"]] <- c4$qbar - stats::qt(0.95, c4$df) * c4$se
out[["K1.C4.eq.ci_high"]] <- c4$qbar + stats::qt(0.95, c4$df) * c4$se
nm1 <- names(F1[[1]]$b)
R_J1 <- rbind(row(F1, list(arm3High = 1, arm3Low = -1)), row(F1, list(x1 = 1)))
R_lh <- rbind(row(F1, list(arm3Low = 1)), row(F1, list(arm3High = 1)))
put("K1.J1", D1(F1, R_J1, c(0, 0), F1[[1]]$dfc))
put("K1.J2", D2(F1, R_lh, c(0, 0)))
put("K1.J3", D1(F1, R_lh, c(0.3, 0.8), F1[[1]]$dfc))
# ---- K2 logistic (dfcom Inf)
F2 <- fits("K2")
put("K2.C1", con(F2, list(arm3High = 1, arm3Low = -1)))
R2 <- rbind(row(F2, list(arm3Low = 1)), row(F2, list(arm3High = 1)))
put("K2.J1", D1(F2, R2, c(0, 0), Inf))
put("K2.J2", D2(F2, R2, c(0, 0)))
# ---- K3 ANCOVA (covariate centred per completed dataset)
F3 <- fits("K3")
put("K3.C1", con(F3, list(arm3High = 1, arm3Low = -1)))
vals <- vapply(out, function(x) if (is.infinite(x)) ifelse(x > 0, "Inf", "-Inf") else formatC(x, digits = 17, format = "g"), "")
utils::write.csv(data.frame(key = names(out), expected = vals), file.path(here, "expected.csv"), row.names = FALSE,
                 quote = TRUE)
cat(length(out), "expected values; R", R.version.string, "\n")
