# SX150-AUD-007 native oracle (v1.5.1): one-sided pooled t tests and their one-sided confidence bounds on the fixed
# V15-PF07 completions (m = 5, real mice 3.20.0 completions of synthetic data; see ../../v150/V15-PF07/README.md).
# Written WITHOUT any StatExplore code: plain stats::t.test per completed dataset, Rubin pooling by
# mice::pool.scalar (declared complete-data df), then the one-sided tail pt() / bound qt() by hand on the pooled
# Barnard-Rubin df. The complete-case comparator is plain t.test(alternative =, conf.level =) on the complete cases
# (the production analysis' own convention for one-sided p and interval).
# Usage: Rscript oracle_native.R <pf07_fixture_dir> <out_json> <app_library>
args <- commandArgs(TRUE); stopifnot(length(args) == 3); .libPaths(args[3])
options(digits = 17, warn = 1)
suppressPackageStartupMessages({ library(mice); library(jsonlite) })
stopifnot(as.character(packageVersion("mice")) == "3.20.0")
long <- read.csv(file.path(args[1], "PF07_completions.csv"))
obs <- read.csv(file.path(args[1], "PF07_data.csv"))
M <- 5
cd <- function(i) { d <- long[long$.imp == i, names(obs)]
  d$grp <- factor(d$grp, levels = 1:2, labels = c("A", "B")); d }
tail1 <- function(stat, df, alt) {     # natural log of the one-sided / two-sided p (t, or normal for df = Inf)
  lp <- function(x, lower) if (is.infinite(df)) pnorm(x, lower.tail = lower, log.p = TRUE) else
    pt(x, df, lower.tail = lower, log.p = TRUE)
  switch(alt, greater = lp(stat, FALSE), less = lp(stat, TRUE), two.sided = log(2) + lp(-abs(stat), TRUE)) }
crit <- function(prob, df) if (is.infinite(df)) qnorm(prob) else qt(prob, df)
pool1 <- function(Q, U, dfcom, null, alt, level) {
  p <- mice::pool.scalar(Q, U, dfcom = dfcom); se <- sqrt(p$t); st <- (p$qbar - null) / se
  lo <- if (alt == "less") -Inf else p$qbar - crit(if (alt == "two.sided") 1 - (1 - level) / 2 else level, p$df) * se
  hi <- if (alt == "greater") Inf else p$qbar + crit(if (alt == "two.sided") 1 - (1 - level) / 2 else level, p$df) * se
  list(qbar = p$qbar, se = se, df = p$df, stat = st, log_p = tail1(st, p$df, alt), p = exp(tail1(st, p$df, alt)),
       ci_low = if (is.finite(lo)) lo else "-Inf", ci_high = if (is.finite(hi)) hi else "Inf") }
cc_t <- function(tt) list(estimate = unname(if (length(tt$estimate) == 2) tt$estimate[1] - tt$estimate[2] else tt$estimate),
  p = tt$p.value, ci_low = if (is.finite(tt$conf.int[1])) tt$conf.int[1] else "-Inf",
  ci_high = if (is.finite(tt$conf.int[2])) tt$conf.int[2] else "Inf", df = unname(tt$parameter))
cfg <- list(
  A = list(key = "t_one_sample", mu = 4.0, alt = "greater", level = 0.95),
  B = list(key = "t_independent", alt = "less", level = 0.90),
  C = list(key = "t_welch", alt = "greater", level = 0.95),
  D = list(key = "t_paired", alt = "greater", level = 0.95),
  E = list(key = "prop_one", p0 = 0.45, alt = "greater", level = 0.95),
  F = list(key = "t_one_sample", mu = 4.0, alt = "two.sided", level = 0.95),
  G = list(key = "t_one_sample", mu = 4.0, alt = "less", level = 0.99))
out <- list()
for (id in names(cfg)) { c <- cfg[[id]]; Q <- U <- dfs <- numeric(M)
  for (i in 1:M) { d <- cd(i)
    if (c$key == "t_one_sample") tt <- t.test(d$y, mu = c$mu)
    if (c$key == "t_independent") tt <- t.test(y ~ grp, data = d, var.equal = TRUE)
    if (c$key == "t_welch") tt <- t.test(y ~ grp, data = d, var.equal = FALSE)
    if (c$key == "t_paired") tt <- t.test(d$post, d$pre, paired = TRUE)
    if (c$key == "prop_one") { k <- sum(d$ybin == 1); n <- nrow(d)
      Q[i] <- qlogis(k / n); U[i] <- n / (k * (n - k)); dfs[i] <- Inf; next }
    Q[i] <- unname(if (length(tt$estimate) == 2) tt$estimate[1] - tt$estimate[2] else tt$estimate)
    U[i] <- tt$stderr^2; dfs[i] <- unname(tt$parameter) }
  dfcom <- if (c$key == "t_welch") min(dfs) else dfs[1]
  null <- if (c$key == "t_one_sample") c$mu else if (c$key == "prop_one") qlogis(c$p0) else 0
  r <- pool1(Q, U, dfcom, null, c$alt, c$level)
  # complete-case comparator: the production test on the complete cases of the analysis variables
  if (c$key == "t_one_sample") cc <- cc_t(t.test(obs$y[!is.na(obs$y)], mu = c$mu, alternative = c$alt, conf.level = c$level))
  if (c$key %in% c("t_independent", "t_welch")) { o <- obs[!is.na(obs$y), ]; o$grp <- factor(o$grp, 1:2, c("A", "B"))
    cc <- cc_t(t.test(y ~ grp, data = o, var.equal = c$key == "t_independent", alternative = c$alt, conf.level = c$level)) }
  if (c$key == "t_paired") { o <- obs[!is.na(obs$post) & !is.na(obs$pre), ]
    cc <- cc_t(t.test(o$post, o$pre, paired = TRUE, alternative = c$alt, conf.level = c$level)) }
  if (c$key == "prop_one") { o <- obs$ybin[!is.na(obs$ybin)]; k <- sum(o == 1); n <- length(o)
    est <- qlogis(k / n); se <- sqrt(n / (k * (n - k))); z <- (est - qlogis(c$p0)) / se
    cc <- list(estimate = est, p = pnorm(z, lower.tail = FALSE), ci_low = est - qnorm(c$level) * se, ci_high = "Inf",
               df = "Inf") }
  out[[id]] <- c(c, list(dfcom = if (is.finite(dfcom)) dfcom else "Inf", Q = I(Q), U = I(U), pooled = r,
                         complete_case = cc)) }
writeLines(toJSON(out, auto_unbox = TRUE, digits = I(17), na = "null"), args[2], useBytes = TRUE)
