# PF124 (v1.6.0, workstream I, I07): synthetic data with MAR missingness and m = 8 FIXED completed datasets.
.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# Run: Rscript generate.R  (writes PF124_data.csv, PF124_completions.csv next to this file). Seed 124001.
# The completions are produced once by native mice 3.20.0 (bundled library) and then FROZEN: the oracle
# (oracle.R) and the app (tests/test_v160_mi_contrasts.py) both analyse these exact completed datasets.
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
suppressPackageStartupMessages(library(mice))
stopifnot(as.character(packageVersion("mice")) == "3.20.0")
set.seed(124001)
n <- 150
grp <- sample(1:2, n, replace = TRUE)
arm3 <- sample(1:3, n, replace = TRUE)
x2 <- rnorm(n, 5, 2)
x1 <- 0.4 * (grp - 1.5) + 0.3 * (x2 - 5) + rnorm(n)
y <- 1 + 0.5 * x1 + 0.2 * x2 + 0.4 * (arm3 == 2) + 0.9 * (arm3 == 3) + 0.3 * (grp == 2) + rnorm(n, 0, 1.2)
ybin <- rbinom(n, 1, plogis(-0.5 + 0.6 * x1 + 0.5 * (arm3 == 2) + 1.0 * (arm3 == 3)))
# MAR: missingness depends on fully observed x2 / grp only
p_y <- plogis(-1.6 + 0.35 * (x2 - 5))
p_x1 <- plogis(-2.0 + 0.8 * (grp == 2))
p_b <- plogis(-2.2 + 0.3 * (x2 - 5))
y[runif(n) < p_y] <- NA
x1[runif(n) < p_x1] <- NA
ybin[runif(n) < p_b] <- NA
dat <- data.frame(id = seq_len(n), grp = grp, arm3 = arm3, x1 = x1, x2 = x2, y = y, ybin = ybin)
utils::write.csv(dat, file.path(here, "PF124_data.csv"), row.names = FALSE, na = "")
imp_dat <- data.frame(grp = factor(grp), arm3 = factor(arm3), x1 = x1, x2 = x2, y = y, ybin = factor(ybin))
meth <- c(grp = "", arm3 = "", x1 = "pmm", x2 = "", y = "pmm", ybin = "logreg")
imp <- mice(imp_dat, m = 8, maxit = 10, method = meth, seed = 124001, printFlag = FALSE)
long <- complete(imp, "long")
out <- data.frame(.imp = long$.imp, .id = long$.id, id = long$.id, grp = as.integer(as.character(long$grp)),
                  arm3 = as.integer(as.character(long$arm3)), x1 = long$x1, x2 = long$x2, y = long$y,
                  ybin = as.integer(as.character(long$ybin)))
stopifnot(!anyNA(out))
utils::write.csv(out, file.path(here, "PF124_completions.csv"), row.names = FALSE)
cat("missing: y", sum(is.na(y)), "x1", sum(is.na(x1)), "ybin", sum(is.na(ybin)), "\n")
