.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# PF122 part A (v1.6.0, workstream I, I04): two-level synthetic data (24 clinics x 12 patients), MAR missingness in
# the outcome y, the binary outcome b and a level-1 covariate x; m = 6 FROZEN completed datasets made once by native
# mice 3.20.0 2l.lmer / 2l.bin with the clinic as cluster (-2) and a random slope of x for y. Seed 122001.
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
suppressPackageStartupMessages(library(mice))
set.seed(122001)
J <- 24; nj <- 12; n <- J * nj
clinic <- rep(seq_len(J), each = nj)
u0 <- rnorm(J, 0, 0.8)[clinic]; u1 <- rnorm(J, 0, 0.3)[clinic]
arm <- sample(1:3, n, replace = TRUE)
x <- rnorm(n)
y <- 1 + (0.5 + u1) * x + 0.3 * (arm == 2) + 0.7 * (arm == 3) + u0 + rnorm(n)
b <- rbinom(n, 1, plogis(-0.3 + 0.7 * x + 0.5 * (arm == 3) + u0))
z <- rnorm(n)                                   # fully observed auxiliary
y[runif(n) < plogis(-1.4 + 0.8 * z)] <- NA
b[runif(n) < plogis(-2.0 + 0.6 * z)] <- NA
x[runif(n) < 0.10] <- NA
dat <- data.frame(id = seq_len(n), clinic = clinic, arm = arm, x = x, z = z, y = y, b = b)
utils::write.csv(dat, file.path(here, "PF122_data.csv"), row.names = FALSE, na = "")
d <- data.frame(clinic = clinic, arm = factor(arm), x = x, z = z, y = y, b = factor(b))
meth <- c(clinic = "", arm = "", x = "2l.lmer", z = "", y = "2l.lmer", b = "2l.bin")
pred <- make.predictorMatrix(d); pred[,] <- 0L
pred["x", c("clinic", "arm", "z", "y", "b")] <- c(-2L, 1L, 1L, 1L, 1L)
pred["y", c("clinic", "arm", "x", "z", "b")] <- c(-2L, 1L, 2L, 1L, 1L)
pred["b", c("clinic", "arm", "x", "z", "y")] <- c(-2L, 1L, 1L, 1L, 1L)
imp <- mice(d, m = 6, maxit = 8, method = meth, predictorMatrix = pred, seed = 122001, printFlag = FALSE)
long <- complete(imp, "long")
out <- data.frame(.imp = long$.imp, .id = long$.id, id = long$.id, clinic = long$clinic,
                  arm = as.integer(as.character(long$arm)), x = long$x, z = long$z, y = long$y,
                  b = as.integer(as.character(long$b)))
stopifnot(!anyNA(out))
utils::write.csv(out, file.path(here, "PF122_completions.csv"), row.names = FALSE)
cat("missing y", sum(is.na(y)), "b", sum(is.na(b)), "x", sum(is.na(x)), "\n")
