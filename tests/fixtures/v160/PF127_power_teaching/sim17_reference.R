# PF127 power teaching (v1.6.0, workstream H, T02 SIM17): native R references written independently of StatExplore.
# 1. Closed forms per setting: exact power of the pooled t test on the cluster means (stats::power.t.test, strict),
#    known-variance z power (design-effect normal approximation), P(REML boundary) = P(F(2J-2, 2J(T-1)) <= 1/(1 + T theta)),
#    design effect.
# 2. Equivalence datasets (R's own RNG, nothing from StatExplore): balanced cluster-randomized designs analysed by
#    lmerTest::lmer(y ~ trt + (1 | cluster), REML) with Satterthwaite and Kenward-Roger df, by t.test(var.equal = TRUE)
#    on the cluster means, with lme4::isSingular and the mean squares MSB / MSW.
# Usage: Rscript sim17_reference.R <out_dir>
args <- commandArgs(trailingOnly = TRUE); out <- args[1]
suppressPackageStartupMessages({ library(lmerTest) })
f17 <- function(x) sprintf("%.17g", x)
settings <- list(
  list(name = "default", clusters = 8, visits = 4, icc = 0.05, effect = 0.5, alpha = 0.05),
  list(name = "few_clusters", clusters = 3, visits = 10, icc = 0.1, effect = 1.0, alpha = 0.05),
  list(name = "icc0", clusters = 6, visits = 5, icc = 0, effect = 0.4, alpha = 0.05),
  list(name = "high_icc", clusters = 20, visits = 2, icc = 0.6, effect = 0.8, alpha = 0.01),
  list(name = "null", clusters = 10, visits = 6, icc = 0.2, effect = 0, alpha = 0.05),
  list(name = "negative", clusters = 15, visits = 3, icc = 0.02, effect = -0.3, alpha = 0.1))
ref <- list()
for (s in settings) {
  sdm <- sqrt(s$icc + (1 - s$icc) / s$visits)                    # SD of a cluster mean
  pt_ <- if (s$effect == 0) s$alpha else
    power.t.test(n = s$clusters, delta = abs(s$effect), sd = sdm, sig.level = s$alpha, type = "two.sample",
                 alternative = "two.sided", strict = TRUE)$power
  ncp <- abs(s$effect) / (sdm * sqrt(2 / s$clusters)); z <- qnorm(1 - s$alpha / 2)
  th <- s$icc / (1 - s$icc)
  ref[[s$name]] <- list(params = s[setdiff(names(s), "name")], power_t = pt_,
                        power_z = pnorm(ncp - z) + pnorm(-ncp - z),
                        p_boundary = pf(1 / (1 + s$visits * th), 2 * s$clusters - 2, 2 * s$clusters * (s$visits - 1)),
                        design_effect = 1 + (s$visits - 1) * s$icc)
}
writeLines(jsonlite::toJSON(ref, auto_unbox = TRUE, digits = I(17), pretty = TRUE), file.path(out, "sim17_reference.json"))

# ---- 2. equivalence datasets
set.seed(20261215, kind = "Mersenne-Twister", normal.kind = "Inversion")
des <- list(c(3, 2, 0.05), c(3, 5, 0.3), c(4, 3, 0), c(4, 3, 0.1), c(6, 2, 0.02), c(6, 5, 0.2), c(8, 4, 0.05))
rows <- list(); dat <- list(); k <- 0
for (d in des) for (r in 1:6) {
  k <- k + 1; J <- d[1]; Tv <- d[2]; icc <- d[3]
  cl <- rep(seq_len(2 * J), each = Tv); trt <- as.integer(cl > J)
  u <- rnorm(2 * J); e <- rnorm(2 * J * Tv)
  y <- 0.5 * trt + sqrt(icc) * u[cl] + sqrt(1 - icc) * e
  D <- data.frame(dataset = k, cluster = cl, trt = trt, visit = rep(seq_len(Tv), 2 * J), y = y)
  dat[[k]] <- D
  cm <- tapply(y, cl, mean)
  tt <- t.test(cm[(J + 1):(2 * J)], cm[1:J], var.equal = TRUE)
  msb <- Tv * (sum((cm[1:J] - mean(cm[1:J]))^2) + sum((cm[(J + 1):(2 * J)] - mean(cm[(J + 1):(2 * J)]))^2)) / (2 * J - 2)
  msw <- sum((y - cm[cl])^2) / (2 * J * (Tv - 1))
  D$cluster <- factor(D$cluster)
  m <- suppressMessages(lmerTest::lmer(y ~ trt + (1 | cluster), data = D, REML = TRUE))
  cs <- summary(m, ddf = "Satterthwaite")$coefficients; ck <- summary(m, ddf = "Kenward-Roger")$coefficients
  rows[[k]] <- data.frame(dataset = k, clusters = J, visits = Tv, icc = icc, estimate_t = f17(unname(tt$estimate[1] - tt$estimate[2])),
    t_t = f17(unname(tt$statistic)), p_t = f17(tt$p.value), msb = f17(msb), msw = f17(msw),
    singular = as.integer(lme4::isSingular(m)), tau2_lmer = f17(as.numeric(lme4::VarCorr(m)$cluster)),
    estimate_lmer = f17(cs["trt", "Estimate"]), se_lmer = f17(cs["trt", "Std. Error"]), df_satt = f17(cs["trt", "df"]),
    p_satt = f17(cs["trt", "Pr(>|t|)"]), df_kr = f17(ck["trt", "df"]), p_kr = f17(ck["trt", "Pr(>|t|)"]))
}
all <- do.call(rbind, dat); all$y <- f17(all$y)
utils::write.csv(all, file.path(out, "sim17_equivalence_data.csv"), row.names = FALSE, quote = FALSE)
utils::write.csv(do.call(rbind, rows), file.path(out, "sim17_equivalence_native.csv"), row.names = FALSE, quote = FALSE)
cat("sim17 reference written\n")
