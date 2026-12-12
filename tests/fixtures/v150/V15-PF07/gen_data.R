# V15-PF07 generator: synthetic incomplete data with a known MAR mechanism and m = 5 completions by native mice 3.20.0
# (stored as FIXED inputs: the route tests below are deterministic replays of fixed completions, not a stochastic
# validity claim). Usage: Rscript gen_data.R <fixture_dir> <app_library>
args <- commandArgs(TRUE); stopifnot(length(args) == 2); fx <- args[1]; .libPaths(args[2])
suppressPackageStartupMessages(library(mice)); stopifnot(as.character(packageVersion("mice")) == "3.20.0")
RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(15007)
n <- 160
grp <- rep(1:2, each = n / 2)                      # codes 1 = A, 2 = B
arm3 <- rep(1:3, length.out = n)                   # codes 1 = Control, 2 = Low, 3 = High
x1 <- rnorm(n); x2 <- rnorm(n, 5, 2)
y <- 2 + 0.8 * x1 + 0.3 * x2 + 0.6 * (grp == 2) + c(0, 0.4, 0.9)[arm3] + rnorm(n)
pre <- rnorm(n, 10, 2); post <- pre + 1 + 0.5 * x1 + rnorm(n)
ybin <- rbinom(n, 1, plogis(-0.5 + 0.9 * x1 + 0.7 * (grp == 2)))   # codes 0 = No, 1 = Yes
time <- round(runif(n, 0.5, 3), 3)
count <- rpois(n, time * exp(0.2 + 0.4 * x1 + 0.3 * (grp == 2)))
full <- data.frame(id = seq_len(n), grp, arm3, x1, x2, y, pre, post, ybin, time, count)
# MAR missingness (depends on always-observed variables only: grp, arm3, x2 (partly), pre, time)
u <- matrix(runif(n * 6), n)
miss <- list(y = plogis(-1.6 + 0.6 * (grp == 2) + 0.15 * (arm3 - 2)), x1 = plogis(-2.2 + 0.5 * (grp == 2)),
             post = plogis(-2 + 0.25 * (pre - 10)), ybin = plogis(-2 + 0.3 * (arm3 - 2)),
             count = plogis(-2 + 0.5 * (time - 1.75)), x2 = rep(0.08, n))
obs <- full
for (j in seq_along(miss)) obs[[names(miss)[j]]][u[, j] < miss[[j]]] <- NA
write.csv(full, file.path(fx, "PF07_full_truth.csv"), row.names = FALSE)   # withheld truth (never given to the app)
write.csv(obs, file.path(fx, "PF07_data.csv"), row.names = FALSE, na = "")
# imputation (pool-side fixture only; the production imputation engine is the mi workstream's)
d <- obs; d$grp <- factor(d$grp); d$arm3 <- factor(d$arm3); d$ybin <- factor(d$ybin)
meth <- make.method(d); meth[c("id", "grp", "arm3", "pre", "time")] <- ""
meth[c("x1", "x2", "y", "post", "count")] <- "pmm"; meth["ybin"] <- "logreg"
pred <- make.predictorMatrix(d); pred[, "id"] <- 0
imp <- mice(d, m = 5, maxit = 10, method = meth, predictorMatrix = pred, seed = 15007, printFlag = FALSE)
long <- complete(imp, "long", include = FALSE)
long$grp <- as.integer(as.character(long$grp)); long$arm3 <- as.integer(as.character(long$arm3))
long$ybin <- as.integer(as.character(long$ybin))
long <- long[, c(".imp", ".id", names(obs))]
stopifnot(all(long$id == rep(obs$id, 5)))
for (v in names(obs)) for (i in 1:5) { a <- obs[[v]]; b <- long[long$.imp == i, v]; stopifnot(identical(a[!is.na(a)], b[!is.na(a)])) }
stopifnot(!anyNA(long))
write.csv(long, file.path(fx, "PF07_completions.csv"), row.names = FALSE)
writeLines(c(paste("missing per variable:", paste(names(obs), colSums(is.na(obs)), sep = "=", collapse = " ")),
             paste("complete cases:", sum(complete.cases(obs))), paste("loggedEvents:", NROW(imp$loggedEvents)),
             capture.output(sessionInfo())), file.path(fx, "logs", "gen_data_session.txt"))
cat("ok\n")
