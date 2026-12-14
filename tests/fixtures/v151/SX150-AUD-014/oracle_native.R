# SX150-AUD-014 native oracle (v1.5.1): pooled pairwise differences of the arm3 marginal means of the one-way ANOVA
# y ~ arm3 on the fixed V15-PF07 completions (m = 5; 3 groups: Control / Low / High), and their Holm / Bonferroni
# adjustment by R's p.adjust. Written WITHOUT any StatExplore code: plain lm(y ~ arm3) (treatment coding) per
# completed dataset; the pairwise difference of two group means as L'b with variance L'VL; Rubin pooling by
# mice::pool.scalar (dfcom = residual df n - 3); two-sided pooled p by pt(); p.adjust over the 3 pooled p values.
# Usage: Rscript oracle_native.R <pf07_fixture_dir> <out_json> <app_library>
args <- commandArgs(TRUE); stopifnot(length(args) == 3); .libPaths(args[3])
options(digits = 17, warn = 1)
suppressPackageStartupMessages({ library(mice); library(jsonlite) })
stopifnot(as.character(packageVersion("mice")) == "3.20.0")
long <- read.csv(file.path(args[1], "PF07_completions.csv"))
obs <- read.csv(file.path(args[1], "PF07_data.csv"))
M <- 5
lev <- c("Control", "Low", "High")
# group means in the treatment parametrisation (b0, b1 = Low - Control, b2 = High - Control)
means <- list(Control = c(1, 0, 0), Low = c(1, 1, 0), High = c(1, 0, 1))
pairs <- list(c("Control", "Low"), c("Control", "High"), c("Low", "High"))
Q <- U <- matrix(NA_real_, M, length(pairs)); dfc <- numeric(M)
for (i in 1:M) { d <- long[long$.imp == i, names(obs)]; d$arm3 <- factor(d$arm3, levels = 1:3, labels = lev)
  f <- lm(y ~ arm3, data = d); b <- coef(f); V <- vcov(f); dfc[i] <- df.residual(f)
  for (j in seq_along(pairs)) { L <- means[[pairs[[j]][1]]] - means[[pairs[[j]][2]]]
    Q[i, j] <- sum(L * b); U[i, j] <- as.numeric(t(L) %*% V %*% L) } }
stopifnot(length(unique(dfc)) == 1)
res <- lapply(seq_along(pairs), function(j) { p <- mice::pool.scalar(Q[, j], U[, j], dfcom = dfc[1]); se <- sqrt(p$t)
  list(contrast = paste(pairs[[j]][1], "-", pairs[[j]][2]), qbar = p$qbar, se = se, df = p$df,
       p = 2 * pt(-abs(p$qbar / se), p$df)) })
ps <- vapply(res, function(r) r$p, 0)
for (j in seq_along(res)) { res[[j]]$p_holm <- p.adjust(ps, "holm")[j]; res[[j]]$p_bonferroni <- p.adjust(ps, "bonferroni")[j] }
writeLines(toJSON(list(dfcom = dfc[1], pairwise = res), auto_unbox = TRUE, digits = I(17)), args[2], useBytes = TRUE)
