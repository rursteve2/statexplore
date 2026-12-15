# PF115 addendum (append-only, 2026-12-15): W7 binary within-between GLMM on every row with x and ybin. reference.R's
# W7 reused wb_data(), which also drops rows with missing y although y is not in that model (sample-definition error
# in the reference, found when the app analysed 362 rows vs the reference's 351; the original W7 entry stays as is).
args <- commandArgs(trailingOnly = TRUE)
dir <- if (length(args)) args[1] else "."
suppressPackageStartupMessages(library(lme4))
d <- read.csv(file.path(dir, "wb.csv"), stringsAsFactors = FALSE)
mu <- tapply(d$x, d$pid, mean)
d$xb <- mu[d$pid]; d$xw <- d$x - d$xb
g <- glmer(ybin ~ xw + xb + z + (1 | pid), data = d, family = binomial)
b <- fixef(g); V <- as.matrix(vcov(g)); cw <- c(0, -1, 1, 0)
out <- list(W7_wb_glmm_all_rows = list(n = nobs(g), logLik = as.numeric(logLik(g)), beta = as.list(b),
  se = as.list(sqrt(diag(V))), contextual = list(estimate = sum(cw * b), se = sqrt(as.numeric(t(cw) %*% V %*% cw)))),
  versions = list(R = R.version.string, lme4 = as.character(packageVersion("lme4"))))
jsonlite::write_json(out, file.path(dir, "reference_r_addendum.json"), auto_unbox = TRUE, digits = I(17), pretty = TRUE)
