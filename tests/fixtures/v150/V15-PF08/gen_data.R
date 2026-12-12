# V15-PF08 generator: synthetic incomplete data for the conditional MI routes (MI-R06 - R11) and m = 5 fixed
# completions by native mice 3.20.0. Usage: Rscript gen_data.R <fixture_dir> <app_library>
args <- commandArgs(TRUE); stopifnot(length(args) == 2); fx <- args[1]; .libPaths(args[2])
suppressPackageStartupMessages(library(mice)); stopifnot(as.character(packageVersion("mice")) == "3.20.0")
RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(15008)
n <- 200
grp <- rep(1:2, each = n / 2); arm3 <- rep(1:3, length.out = n)
x1 <- rnorm(n); x2 <- rnorm(n, 5, 2); time <- round(runif(n, 0.5, 3), 3)
mu <- time * exp(0.3 + 0.4 * x1 + 0.3 * (grp == 2))
ynb <- MASS::rnegbin(n, mu, theta = 2)                                     # overdispersed counts
ygam <- rgamma(n, shape = 3, rate = 3 / exp(1 + 0.3 * x1 - 0.2 * (grp == 2)))  # positive, log-linear mean
y <- 1 + 0.6 * x1 + 0.5 * (grp == 2) + c(0, 0.3, 0.8)[arm3] + rnorm(n, 0, 0.6 + 0.4 * abs(x1))  # heteroscedastic
lat <- 0.8 * x1 + 0.6 * (grp == 2) + rlogis(n)
yord <- as.integer(cut(lat, c(-Inf, -1, 0.3, 1.5, Inf)))                    # 4 ordered categories
eta2 <- 0.3 + 0.7 * x1; eta3 <- -0.2 + 0.8 * (grp == 2)
pr <- cbind(1, exp(eta2), exp(eta3)); pr <- pr / rowSums(pr)
ynom <- apply(pr, 1, function(p) sample.int(3, 1, prob = p))               # 3 nominal categories
full <- data.frame(id = seq_len(n), grp, arm3, x1, x2, time, ynb, ygam, y, yord, ynom)
u <- matrix(runif(n * 6), n)
miss <- list(x1 = plogis(-2.2 + 0.4 * (grp == 2)), ynb = plogis(-2 + 0.3 * (time - 1.75)),
             ygam = plogis(-2 + 0.3 * (arm3 - 2)), y = plogis(-1.8 + 0.5 * (grp == 2)),
             yord = plogis(-2 + 0.2 * (x2 - 5)), ynom = plogis(-2.1 + 0.3 * (arm3 - 2)))
obs <- full
for (j in seq_along(miss)) obs[[names(miss)[j]]][u[, j] < miss[[j]]] <- NA
write.csv(full, file.path(fx, "PF08_full_truth.csv"), row.names = FALSE)
write.csv(obs, file.path(fx, "PF08_data.csv"), row.names = FALSE, na = "")
d <- obs; d$grp <- factor(d$grp); d$arm3 <- factor(d$arm3); d$yord <- factor(d$yord, ordered = TRUE); d$ynom <- factor(d$ynom)
meth <- make.method(d); meth[c("id", "grp", "arm3", "x2", "time")] <- ""
meth[c("x1", "ynb", "ygam", "y")] <- "pmm"; meth["yord"] <- "polr"; meth["ynom"] <- "polyreg"
pred <- make.predictorMatrix(d); pred[, "id"] <- 0
imp <- mice(d, m = 5, maxit = 10, method = meth, predictorMatrix = pred, seed = 15008, printFlag = FALSE)
long <- complete(imp, "long", include = FALSE)
for (v in c("grp", "arm3", "yord", "ynom")) long[[v]] <- as.integer(as.character(long[[v]]))
long <- long[, c(".imp", ".id", names(obs))]
for (v in names(obs)) for (i in 1:5) { a <- obs[[v]]; b <- long[long$.imp == i, v]; stopifnot(identical(a[!is.na(a)], b[!is.na(a)])) }
stopifnot(!anyNA(long))
write.csv(long, file.path(fx, "PF08_completions.csv"), row.names = FALSE)
writeLines(c(paste("missing per variable:", paste(names(obs), colSums(is.na(obs)), sep = "=", collapse = " ")),
             paste("complete cases:", sum(complete.cases(obs))), paste("loggedEvents:", NROW(imp$loggedEvents)),
             paste("category counts per completion (yord, ynom):", paste(vapply(1:5, function(i)
               paste(c(table(long$yord[long$.imp == i]), table(long$ynom[long$.imp == i])), collapse = "/"), ""), collapse = " ")),
             capture.output(sessionInfo())), file.path(fx, "logs", "gen_data_session.txt"))
cat("ok\n")
