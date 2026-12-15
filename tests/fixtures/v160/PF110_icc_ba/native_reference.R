# PF110 native R reference (independent of StatExplore's generated scripts):
#   Rscript native_reference.R <fixture dir> <oracle lib> <bundled lib>
# psych::ICC (McGraw & Wong forms and intervals), irr::icc, lme4::lmer REML (A06, A08 LMM), stats::shapiro.test, stats::lm,
# stats::qt(ncp) for the exact Bland-Altman limit intervals (n <= 100, where R's noncentral t is AS 243 accurate),
# a direct R transcription of Lin (1989). Writes expected_native.csv (case, metric, value, source).
args <- commandArgs(TRUE); dir <- args[1]; .libPaths(c(args[2], args[3]))
suppressPackageStartupMessages({ library(irr); library(psych); library(lme4) })
out <- list(); add <- function(case, metric, value, src) out[[length(out) + 1]] <<- data.frame(case = case, metric = metric,
  value = sprintf("%.17g", as.numeric(value)), source = src)
rd <- function(f) read.csv(file.path(dir, f))
key <- c(ICC1 = "oneway.agreement.single", ICC2 = "twoway.agreement.single", ICC3 = "twoway.consistency.single",
         ICC1k = "oneway.agreement.average", ICC2k = "twoway.agreement.average", ICC3k = "twoway.consistency.average")
for (cs in c("icc_balanced", "icc_scale", "icc_negative")) {
  x <- as.matrix(rd(paste0(cs, ".csv"))[, -1])
  r <- suppressMessages(psych::ICC(x, alpha = 0.05, lmer = FALSE))$results
  for (i in seq_len(nrow(r))) { k <- key[[r$type[i]]]
    add(cs, paste0("icc.", k, ".estimate"), r$ICC[i], "psych::ICC"); add(cs, paste0("icc.", k, ".F"), r$F[i], "psych::ICC")
    add(cs, paste0("icc.", k, ".p"), r$p[i], "psych::ICC")
    add(cs, paste0("icc.", k, ".lo"), r$`lower bound`[i], "psych::ICC"); add(cs, paste0("icc.", k, ".hi"), r$`upper bound`[i], "psych::ICC") }
  ia <- irr::icc(x, "twoway", "agreement", "single"); add(cs, "icc.twoway.agreement.single.estimate_irr", ia$value, "irr::icc")
  add(cs, "icc.twoway.agreement.single.lo_irr", ia$lbound, "irr::icc"); add(cs, "icc.twoway.agreement.single.hi_irr", ia$ubound, "irr::icc")
  ic <- irr::icc(x, "twoway", "consistency", "average"); add(cs, "icc.twoway.consistency.average.lo_irr", ic$lbound, "irr::icc")
  io <- irr::icc(x, "oneway", "agreement", "average"); add(cs, "icc.oneway.agreement.average.hi_irr", io$ubound, "irr::icc")
}
vc <- function(f, d) { m <- lme4::lmer(f, data = d, REML = TRUE); v <- as.data.frame(lme4::VarCorr(m)); list(v = v, crit = lme4::REMLcrit(m)) }
d <- rd("vc_crossed.csv"); d$subject <- factor(d$subject); d$rater <- factor(d$rater)
r <- vc(score ~ 1 + (1 | subject) + (1 | rater), d); g <- function(n) r$v$vcov[r$v$grp == n]
add("vc_crossed", "vc.crossed.s2_subject", g("subject"), "lme4"); add("vc_crossed", "vc.crossed.s2_rater", g("rater"), "lme4")
add("vc_crossed", "vc.crossed.s2_resid", g("Residual"), "lme4"); add("vc_crossed", "vc.crossed.reml", r$crit, "lme4")
add("vc_crossed", "vc.crossed.icc_A1", g("subject") / sum(r$v$vcov), "lme4"); add("vc_crossed", "vc.crossed.icc_C1", g("subject") / (g("subject") + g("Residual")), "lme4")
r <- vc(score ~ rater + (1 | subject), d); add("vc_crossed", "vc.fixed.icc_C1", g("subject") / (g("subject") + g("Residual")), "lme4")
add("vc_crossed", "vc.fixed.reml", r$crit, "lme4")
d <- rd("vc_oneway.csv"); d$subject <- factor(d$subject)
r <- vc(score ~ 1 + (1 | subject), d); add("vc_oneway", "vc.oneway.icc1", g("subject") / sum(r$v$vcov), "lme4"); add("vc_oneway", "vc.oneway.reml", r$crit, "lme4")
d <- rd("vc_balanced.csv"); d$subject <- factor(d$subject); d$rater <- factor(d$rater)
r <- vc(score ~ 1 + (1 | subject) + (1 | rater), d); add("vc_balanced", "vc.crossed.icc_A1", g("subject") / sum(r$v$vcov), "lme4")
for (cs in c("ba_paired", "ba_proportional", "ba_positive")) {
  x <- rd(paste0(cs, ".csv")); dd <- if (cs == "ba_positive") log(x$B) - log(x$A) else x$B - x$A; m <- (x$A + x$B) / 2; n <- length(dd)
  b <- mean(dd); s <- sd(dd); z <- qnorm(.975)
  add(cs, "ba.bias", b, "base R"); add(cs, "ba.sd", s, "base R")
  ql <- qt(.025, n - 1, ncp = z * sqrt(n)); qh <- qt(.975, n - 1, ncp = z * sqrt(n))
  add(cs, "ba.up_lo", b + s * ql / sqrt(n), "stats::qt(ncp)"); add(cs, "ba.up_hi", b + s * qh / sqrt(n), "stats::qt(ncp)")
  add(cs, "ba.lo_lo", b - s * qh / sqrt(n), "stats::qt(ncp)"); add(cs, "ba.lo_hi", b - s * ql / sqrt(n), "stats::qt(ncp)")
  f <- summary(lm(dd ~ m))$coefficients; add(cs, "ba.prop_slope", f[2, 1], "stats::lm"); add(cs, "ba.prop_p", f[2, 4], "stats::lm")
  f <- summary(lm(abs(dd) ~ m))$coefficients; add(cs, "ba.het_slope", f[2, 1], "stats::lm")
  sw <- shapiro.test(dd); add(cs, "ba.shapiro_W", sw$statistic, "stats::shapiro.test"); add(cs, "ba.shapiro_p", sw$p.value, "stats::shapiro.test")
}
x <- rd("ba_replicates.csv"); x$d <- x$B - x$A; x$subject <- factor(x$subject)
m <- lme4::lmer(d ~ 1 + (1 | subject), data = x, REML = TRUE); v <- as.data.frame(lme4::VarCorr(m))
add("ba_replicates", "barep.lmm.bias", fixef(m)[1], "lme4"); add("ba_replicates", "barep.lmm.sd", sqrt(sum(v$vcov)), "lme4")
x <- rd("ccc_pairs.csv"); n <- nrow(x); mx <- mean(x$X); my <- mean(x$Y)
sx2 <- sum((x$X - mx)^2) / n; sy2 <- sum((x$Y - my)^2) / n; sxy <- sum((x$X - mx) * (x$Y - my)) / n
add("ccc_pairs", "ccc.ccc", 2 * sxy / (sx2 + sy2 + (mx - my)^2), "direct R (Lin 1989)"); add("ccc_pairs", "ccc.r", cor(x$X, x$Y), "stats::cor")
res <- do.call(rbind, out); write.csv(res, file.path(dir, "expected_native.csv"), row.names = FALSE, quote = FALSE)
cat(nrow(res), "native values\n")
