# V15-PF10 generator: MNAR delta-adjustment scenarios (continuous additive delta, binary log-odds delta) and the MAR
# reference, by native mice 3.20.0 (mnar.norm / mnar.logreg with ums = constant delta; norm / logreg for the MAR
# reference), m = 5 per scenario, SAME seed in every scenario (common random numbers). y and yb are imputed from the
# complete covariates only (each is not a predictor of the other), so the random-number streams are identical across
# scenarios and the known-delta algebra holds exactly:
#   continuous: completed y(delta) = completed y(MAR norm) + delta on every missing cell, observed cells unchanged;
#   binary: an imputed yb is 1 iff u <= plogis(eta + delta) with the same u and eta, so the set of imputed 1s grows
#   monotonically with delta and delta = 0 equals the MAR logreg completion.
# Usage: Rscript gen_data.R <fixture_dir> <app_library>
args <- commandArgs(TRUE); stopifnot(length(args) == 2); fx <- args[1]; .libPaths(args[2])
suppressPackageStartupMessages(library(mice)); stopifnot(as.character(packageVersion("mice")) == "3.20.0")
RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(15010)
n <- 150
grp <- rep(1:2, length.out = n); x1 <- rnorm(n)
y <- 0.4 + 0.5 * x1 + 0.35 * (grp == 2) + rnorm(n)
yb <- rbinom(n, 1, plogis(-0.3 + 0.8 * x1))
full <- data.frame(id = seq_len(n), grp, x1, y, yb)
obs <- full
obs$y[runif(n) < plogis(-1.4 + 0.9 * (grp == 2))] <- NA        # more missing in group B
obs$yb[runif(n) < plogis(-1.6 + 0.6 * x1)] <- NA
write.csv(full, file.path(fx, "PF10_full_truth.csv"), row.names = FALSE)
write.csv(obs, file.path(fx, "PF10_data.csv"), row.names = FALSE, na = "")
d <- obs; d$grp <- factor(d$grp); d$yb <- factor(d$yb)
pred <- make.predictorMatrix(d); pred[, ] <- 0; pred["y", c("grp", "x1")] <- 1; pred["yb", c("grp", "x1")] <- 1
DELTA_Y <- c(-1, -0.5, 0, 0.5, 1); DELTA_B <- c(-1.5, 0, 1.5)
run <- function(my, mb, by, bb) {
  meth <- c(id = "", grp = "", x1 = "", y = my, yb = mb)
  blots <- list(); if (!is.null(by)) blots$y <- list(ums = by); if (!is.null(bb)) blots$yb <- list(ums = bb)
  imp <- mice(d, m = 5, maxit = 1, method = meth, predictorMatrix = pred, blots = blots, seed = 15010, printFlag = FALSE)
  l <- complete(imp, "long"); l$grp <- as.integer(as.character(l$grp)); l$yb <- as.integer(as.character(l$yb)); l }
out <- list()
ref <- run("norm", "logreg", NULL, NULL); ref$scenario <- "MAR"; out[[1]] <- ref
for (dy in DELTA_Y) { l <- run("mnar.norm", "logreg", format(dy), NULL); l$scenario <- paste0("y", format(dy)); out[[length(out) + 1]] <- l }
for (db in DELTA_B) { l <- run("norm", "mnar.logreg", NULL, format(db)); l$scenario <- paste0("b", format(db)); out[[length(out) + 1]] <- l }
long <- do.call(rbind, out); long <- long[, c("scenario", ".imp", ".id", names(obs))]
for (s in unique(long$scenario)) for (v in names(obs)) for (i in 1:5) {
  a <- obs[[v]]; b <- long[long$scenario == s & long$.imp == i, v]; stopifnot(identical(a[!is.na(a)], b[!is.na(a)])) }
stopifnot(!anyNA(long))
write.csv(long, file.path(fx, "PF10_scenarios.csv"), row.names = FALSE)
writeLines(c(paste("missing: y", sum(is.na(obs$y)), "yb", sum(is.na(obs$yb)), "of", n),
             paste("complete cases:", sum(complete.cases(obs))), paste("delta_y:", paste(DELTA_Y, collapse = " ")),
             paste("delta_b (log-odds):", paste(DELTA_B, collapse = " ")), capture.output(sessionInfo())),
           file.path(fx, "logs", "gen_data_session.txt"))
cat("ok\n")
