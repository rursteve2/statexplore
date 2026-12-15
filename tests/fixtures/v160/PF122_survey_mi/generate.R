.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# PF122 survey-MI fixture (v1.6.0, workstream I, I08): one stratified two-stage sample (4 strata x 5 PSUs, informative
# within-PSU selection), y MAR on x, m = 5 FROZEN pmm completions whose imputation model includes stratum, PSU and
# log(weight) (the calibrated configuration of PREDECLARED.md C5). Seed 122301.
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
suppressPackageStartupMessages(library(mice))
set.seed(122301)
rows <- list()
for (h in 0:3) for (p in 1:5) {
  k <- 30; x <- rnorm(k, 0.3 * h); v <- rnorm(1, 0, 0.3); y <- 1 + 0.5 * x + 0.3 * h + v + rnorm(k)
  pi <- 0.3 * plogis(-1 + 0.8 * (y - 1.5)); keep <- runif(k) < pmax(pi, 0.05) * 3
  rows[[length(rows) + 1]] <- data.frame(stratum = h + 1, psu = h * 10 + p, x = x[keep], y = y[keep],
                                         w = (20 / 5) / pmin(pmax(pi[keep], 0.05) * 3, 1))
}
d <- do.call(rbind, rows); d$logw <- log(d$w); d$id <- seq_len(nrow(d))
d$y[runif(nrow(d)) < plogis(-1.5 + 0.5 * d$x)] <- NA
utils::write.csv(d[, c("id", "stratum", "psu", "w", "logw", "x", "y")], file.path(here, "survey_data.csv"), row.names = FALSE, na = "")
di <- data.frame(stratum = factor(d$stratum), psu = factor(d$psu), logw = d$logw, x = d$x, y = d$y)
pred <- make.predictorMatrix(di); pred[,] <- 0L; pred["y", c("stratum", "psu", "logw", "x")] <- 1L
imp <- mice(di, m = 5, maxit = 5, method = c("", "", "", "", "pmm"), predictorMatrix = pred, seed = 122301, printFlag = FALSE)
l <- complete(imp, "long")
out <- data.frame(.imp = l$.imp, .id = l$.id, id = l$.id, stratum = d$stratum[l$.id], psu = d$psu[l$.id], w = d$w[l$.id],
                  logw = d$logw[l$.id], x = l$x, y = l$y)
utils::write.csv(out, file.path(here, "survey_completions.csv"), row.names = FALSE)
cat(nrow(d), "rows,", sum(is.na(d$y)), "missing y\n")
