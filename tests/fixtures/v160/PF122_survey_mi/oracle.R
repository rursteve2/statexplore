.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# PF122 survey-MI oracle (independent of StatExplore): svyglm / svymean per FROZEN completion, Barnard-Rubin pooling
# with complete-data df = degf(design) written out; cross-check mitools::MIcombine(df.complete = degf).
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
suppressPackageStartupMessages(library(survey))
l <- utils::read.csv(file.path(here, "survey_completions.csv")); m <- 5; out <- list(); fits <- list(); mns <- list()
for (i in 1:m) { d <- l[l$.imp == i, ]; d$stratum <- factor(d$stratum); d$psu <- factor(d$psu)
  des <- svydesign(ids = ~psu, strata = ~stratum, weights = ~w, nest = TRUE, data = d)
  fits[[i]] <- svyglm(y ~ x, design = des); mns[[i]] <- svymean(~y, des); dfc <- degf(des) }
pool <- function(q, u) { qb <- mean(q); ub <- mean(u); b <- var(q); t <- ub + (1 + 1 / m) * b; lam <- (1 + 1 / m) * b / t
  nu <- 1 / (1 / ((m - 1) / lam^2) + 1 / ((dfc + 1) / (dfc + 3) * dfc * (1 - lam))); c(qbar = qb, t = t, df = nu,
  lo = qb - qt(0.975, nu) * sqrt(t), hi = qb + qt(0.975, nu) * sqrt(t)) }
for (j in 1:2) { r <- pool(vapply(fits, function(f) coef(f)[j], 0), vapply(fits, function(f) vcov(f)[j, j], 0))
  for (k in names(r)) out[[paste0("b", j, ".", k)]] <- r[[k]] }
r <- pool(vapply(mns, coef, 0), vapply(mns, function(x) vcov(x)[1, 1], 0)); for (k in names(r)) out[[paste0("mean.", k)]] <- r[[k]]
mc <- mitools::MIcombine(lapply(fits, coef), lapply(fits, vcov), df.complete = dfc)
out[["b2.micombine"]] <- coef(mc)[2]; out[["degf"]] <- dfc
vals <- vapply(out, function(x) formatC(x, digits = 17, format = "g"), "")
utils::write.csv(data.frame(key = names(out), expected = vals), file.path(here, "expected.csv"), row.names = FALSE)
cat(length(out), "values\n")
