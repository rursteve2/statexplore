.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# PF123 EFA-after-MI fixture (v1.6.0, workstream I, I06): 6 items, 2 orthogonal factors, n = 240, MAR missingness in
# items 1 and 4; m = 4 FROZEN pmm completions. Seed 123201.
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
suppressPackageStartupMessages(library(mice))
set.seed(123201)
n <- 240; F1 <- rnorm(n); F2 <- rnorm(n); lam <- c(0.75, 0.65, 0.55)
X <- cbind(sapply(lam, function(l) l * F1 + rnorm(n, 0, sqrt(1 - l^2))), sapply(lam, function(l) l * F2 + rnorm(n, 0, sqrt(1 - l^2))))
colnames(X) <- paste0("q", 1:6)
X[runif(n) < plogis(-1.5 + 0.8 * X[, 5]), 1] <- NA
X[runif(n) < plogis(-1.5 + 0.8 * X[, 2]), 4] <- NA
d <- data.frame(id = seq_len(n), X)
utils::write.csv(d, file.path(here, "efa_data.csv"), row.names = FALSE, na = "")
imp <- mice(d[, -1], m = 4, maxit = 8, method = "pmm", seed = 123201, printFlag = FALSE)
l <- complete(imp, "long"); l$id <- l$.id
utils::write.csv(l[, c(".imp", ".id", "id", paste0("q", 1:6))], file.path(here, "efa_completions.csv"), row.names = FALSE)
# efa2: stronger loadings (0.85, 0.80, 0.75) and n = 400 (positive control for the bootstrap inference path)
set.seed(123202)
n <- 400; F1 <- rnorm(n); F2 <- rnorm(n); lam <- c(0.85, 0.80, 0.75)
X <- cbind(sapply(lam, function(l) l * F1 + rnorm(n, 0, sqrt(1 - l^2))), sapply(lam, function(l) l * F2 + rnorm(n, 0, sqrt(1 - l^2))))
colnames(X) <- paste0("q", 1:6)
X[runif(n) < plogis(-1.5 + 0.8 * X[, 5]), 1] <- NA
X[runif(n) < plogis(-1.5 + 0.8 * X[, 2]), 4] <- NA
d <- data.frame(id = seq_len(n), X)
utils::write.csv(d, file.path(here, "efa2_data.csv"), row.names = FALSE, na = "")
imp <- mice(d[, -1], m = 4, maxit = 8, method = "pmm", seed = 123202, printFlag = FALSE)
l <- complete(imp, "long"); l$id <- l$.id
utils::write.csv(l[, c(".imp", ".id", "id", paste0("q", 1:6))], file.path(here, "efa2_completions.csv"), row.names = FALSE)
