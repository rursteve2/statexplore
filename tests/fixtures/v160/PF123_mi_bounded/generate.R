.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# PF123 bounded-coefficient fixtures (v1.6.0, workstream I, I05): (a) 5 items + auxiliary v, MAR, m = 5 FROZEN pmm
# completions; (b) balanced 25 clusters x 4 rows, y MAR on v, m = 5 FROZEN 2l.lmer completions. Seed 123101.
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
suppressPackageStartupMessages(library(mice))
set.seed(123101)
n <- 180; f <- rnorm(n); v <- 0.5 * f + rnorm(n, 0, sqrt(0.75))
items <- sapply(1:5, function(j) 0.7 * f + rnorm(n, 0, sqrt(0.51)))
colnames(items) <- paste0("i", 1:5)
for (j in 1:3) items[runif(n) < plogis(-1.8 + 0.7 * v), j] <- NA
d1 <- data.frame(id = seq_len(n), items, v = v)
utils::write.csv(d1, file.path(here, "items_data.csv"), row.names = FALSE, na = "")
imp <- mice(d1[, -1], m = 5, maxit = 8, method = c(rep("pmm", 5), ""), seed = 123101, printFlag = FALSE)
l1 <- complete(imp, "long"); l1$id <- l1$.id
utils::write.csv(l1[, c(".imp", ".id", "id", paste0("i", 1:5), "v")], file.path(here, "items_completions.csv"), row.names = FALSE)
J <- 25; k <- 4; g <- rep(seq_len(J), each = k); a <- rnorm(J, 0, sqrt(0.3))[g]; e <- rnorm(J * k, 0, 1)
y <- 2 + a + e; vv <- 0.5 * (a + e) + rnorm(J * k, 0, sqrt(0.75))
y[runif(J * k) < plogis(-1.5 + 0.7 * vv)] <- NA
d2 <- data.frame(id = seq_len(J * k), g = g, y = y, v = vv)
utils::write.csv(d2, file.path(here, "cluster_data.csv"), row.names = FALSE, na = "")
pred <- make.predictorMatrix(d2[, -1]); pred[,] <- 0L; pred["y", c("g", "v")] <- c(-2L, 1L)
imp2 <- mice(d2[, -1], m = 5, maxit = 5, method = c("", "2l.lmer", ""), predictorMatrix = pred, seed = 123101, printFlag = FALSE)
l2 <- complete(imp2, "long"); l2$id <- l2$.id
utils::write.csv(l2[, c(".imp", ".id", "id", "g", "y", "v")], file.path(here, "cluster_completions.csv"), row.names = FALSE)
# (c) the same design with a larger between-cluster variance (ICC about 0.5): positive variance components in every
# completed dataset (cluster2_*); (b) above contains a completed dataset with MSB < MSW (boundary control).
set.seed(123102)
a <- rnorm(J, 0, 1)[g]; e <- rnorm(J * k, 0, 1); y <- 2 + a + e; vv <- 0.5 * (a + e) + rnorm(J * k, 0, sqrt(0.5))
y[runif(J * k) < plogis(-1.5 + 0.7 * vv)] <- NA
d3 <- data.frame(id = seq_len(J * k), g = g, y = y, v = vv)
utils::write.csv(d3, file.path(here, "cluster2_data.csv"), row.names = FALSE, na = "")
imp3 <- mice(d3[, -1], m = 5, maxit = 5, method = c("", "2l.lmer", ""), predictorMatrix = pred, seed = 123102, printFlag = FALSE)
l3 <- complete(imp3, "long"); l3$id <- l3$.id
utils::write.csv(l3[, c(".imp", ".id", "id", "g", "y", "v")], file.path(here, "cluster2_completions.csv"), row.names = FALSE)
