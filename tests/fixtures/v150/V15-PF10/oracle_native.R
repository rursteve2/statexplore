# V15-PF10 native oracle: pooled results per prespecified delta scenario (mice 3.20.0 pool.scalar on plain-R fits),
# complete-case comparators (plain R on the complete cases: a DIFFERENT sample), the conclusion per scenario
# (two-sided 95% CI excludes the null) and the tipping interval(s) from the MAR / delta = 0 reference outwards, with the
# null crossing of the CI bound interpolated linearly between the bracketing scenarios (labelled interpolation).
# Usage: Rscript oracle_native.R <fixture_dir> <app_library>
args <- commandArgs(TRUE); stopifnot(length(args) == 2); fx <- args[1]; .libPaths(args[2])
options(digits = 17); suppressPackageStartupMessages(library(mice))
long <- read.csv(file.path(fx, "PF10_scenarios.csv")); obs <- read.csv(file.path(fx, "PF10_data.csv"))
rows <- list(); add <- function(cfg, key, v) { rows[[length(rows) + 1L]] <<- data.frame(config = cfg, key = key,
  value = if (is.character(v)) v else format(as.numeric(v), digits = 17)) }
lp2 <- function(stat, df) if (is.infinite(df)) log(2) + pnorm(-abs(stat), log.p = TRUE) else pbeta(df / (df + stat^2), df / 2, 0.5, log.p = TRUE)
crit <- function(df) if (is.infinite(df)) qnorm(0.975) else qt(0.975, df)
cd <- function(s, i) { d <- long[long$scenario == s & long$.imp == i, names(obs)]; d$grp <- factor(d$grp, 1:2, c("A", "B")); d }
pooled_term <- function(scen, fitfun, term, dfcom) {
  fits <- lapply(1:5, function(i) fitfun(cd(scen, i)))
  Q <- vapply(fits, function(f) coef(f)[[term]], 0); U <- vapply(fits, function(f) vcov(f)[term, term], 0)
  p <- mice::pool.scalar(Q, U, dfcom = dfcom); se <- sqrt(p$t)
  c(qbar = p$qbar, se = se, df = p$df, fmi = p$fmi, ci_low = p$qbar - crit(p$df) * se, ci_high = p$qbar + crit(p$df) * se,
    logp = lp2(p$qbar / se, p$df)) }
analyses <- list(
  S1 = list(fit = function(d) lm(y ~ x1 + grp, data = d), term = "grpB", dfcom = 150 - 3, scen = c("y-1", "y-0.5", "y0", "y0.5", "y1"),
            delta = c(-1, -0.5, 0, 0.5, 1), cc = function() { f <- lm(y ~ x1 + grp, data = transform(obs, grp = factor(grp, 1:2, c("A", "B"))))
              c(est = coef(f)[["grpB"]], se = sqrt(vcov(f)["grpB", "grpB"]), df = f$df.residual, n = nobs(f)) }),
  S2 = list(fit = function(d) lm(y ~ 1, data = d), term = "(Intercept)", dfcom = 149, scen = c("y-1", "y-0.5", "y0", "y0.5", "y1"),
            delta = c(-1, -0.5, 0, 0.5, 1), cc = function() { f <- lm(y ~ 1, data = obs[!is.na(obs$y), ])
              c(est = coef(f)[[1]], se = sqrt(vcov(f)[1, 1]), df = f$df.residual, n = nobs(f)) }),
  S3 = list(fit = function(d) glm(yb ~ x1 + grp, data = d, family = binomial()), term = "grpB", dfcom = Inf,
            scen = c("b-1.5", "b0", "b1.5"), delta = c(-1.5, 0, 1.5), cc = function() {
              f <- glm(yb ~ x1 + grp, data = transform(obs, grp = factor(grp, 1:2, c("A", "B"))), family = binomial())
              c(est = coef(f)[["grpB"]], se = sqrt(vcov(f)["grpB", "grpB"]), df = Inf, n = nobs(f)) }))
for (a in names(analyses)) {
  A <- analyses[[a]]
  res <- t(sapply(A$scen, function(s) pooled_term(s, A$fit, A$term, A$dfcom)))
  mar <- pooled_term("MAR", A$fit, A$term, A$dfcom)
  for (k in names(mar)) add(a, paste0("MAR.", k), mar[[k]])
  sig <- res[, "ci_low"] > 0 | res[, "ci_high"] < 0
  for (j in seq_along(A$scen)) { for (k in colnames(res)) add(a, paste0("delta=", A$delta[j], ".", k), res[j, k])
    add(a, paste0("delta=", A$delta[j], ".significant"), as.numeric(sig[j])) }
  r0 <- which(A$delta == 0)
  for (dirn in c(-1, 1)) {
    idx <- if (dirn < 0) rev(seq_len(r0 - 1)) else seq(r0 + 1, length(A$delta))
    prev <- r0; hit <- NA
    for (j in idx) { if (sig[j] != sig[r0]) { hit <- j; break }; prev <- j }
    lab <- if (dirn < 0) "tip_negative" else "tip_positive"
    if (is.na(hit)) { add(a, paste0(lab, ".status"), "none_in_grid"); next }
    add(a, paste0(lab, ".status"), "bracketed"); add(a, paste0(lab, ".from"), A$delta[prev]); add(a, paste0(lab, ".to"), A$delta[hit])
    # the bound that crosses 0: the lower bound when the reference is significantly positive (or the upper when
    # negative); linear interpolation of that bound between the bracketing scenarios
    bnd <- if (res[r0, "qbar"] > 0) "ci_low" else "ci_high"
    if (!sig[r0]) bnd <- if (res[hit, "qbar"] > 0) "ci_low" else "ci_high"
    b1 <- res[prev, bnd]; b2 <- res[hit, bnd]
    add(a, paste0(lab, ".interpolated"), A$delta[prev] + (0 - b1) * (A$delta[hit] - A$delta[prev]) / (b2 - b1))
  }
  sgn <- sign(res[, "qbar"]); add(a, "sign_reversal", as.numeric(length(unique(sgn[sgn != 0])) > 1))
  cc <- A$cc(); for (k in names(cc)) add(a, paste0("CC.", k), cc[[k]])
  add(a, "CC.ci_low", cc[["est"]] - crit(cc[["df"]]) * cc[["se"]]); add(a, "CC.ci_high", cc[["est"]] + crit(cc[["df"]]) * cc[["se"]])
  add(a, "CC.logp", lp2(cc[["est"]] / cc[["se"]], cc[["df"]]))
}
write.csv(do.call(rbind, rows), file.path(fx, "expected.csv"), row.names = FALSE)
writeLines(capture.output(sessionInfo()), file.path(fx, "logs", "oracle_native_session.txt"))
cat("ok\n")
