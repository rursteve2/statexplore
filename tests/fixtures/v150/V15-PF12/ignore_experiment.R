# V15-PF12 feasibility evidence for MI-R19: does mice 3.20.0 `ignore =` isolate the training imputations from the
# held-out rows' values, per imputation method? Adversarial check: perturb every held-out (ignored) row's outcome and
# predictors; the training rows' imputations must be bitwise unchanged (same seed). Usage: Rscript ignore_experiment.R <dir> <app lib>
args <- commandArgs(TRUE); fx <- args[1]; .libPaths(args[2]); suppressPackageStartupMessages(library(mice))
set.seed(15012); n <- 120
d <- data.frame(x = rnorm(n), z = rnorm(n)); d$y <- 1 + d$x + rnorm(n); d$b <- factor(rbinom(n, 1, plogis(d$x)))
d$o <- factor(cut(d$x + rnorm(n), c(-Inf, -0.5, 0.5, Inf), labels = c("lo", "mid", "hi")), ordered = TRUE)
d$c <- factor(sample(c("p", "q", "r"), n, TRUE))
hold <- seq(91, 120); ign <- seq_len(n) %in% hold
for (v in c("y", "b", "o", "c")) d[[v]][sample(90, 12)] <- NA     # missing only in training rows
pert <- d; pert$x[hold] <- pert$x[hold] + 5; pert$y[hold] <- pert$y[hold] * -3
pert$b[hold] <- factor(1 - as.integer(as.character(pert$b[hold])), levels = levels(d$b))
pert$o[hold] <- rev(levels(d$o))[as.integer(pert$o[hold])]; pert$c[hold] <- "r"
res <- c()
for (m in c("pmm", "norm", "norm.nob", "midastouch", "cart", "rf", "sample", "mean")) {
  # y is the only incomplete variable here (predictors x, z complete), so each method is tested on its own
  r <- tryCatch({ f <- function(dd) complete(mice(dd[, c("x", "z", "y")], m = 2, maxit = 3, method = c(x = "", z = "", y = m),
                                           ignore = ign, seed = 7, printFlag = FALSE), "long")
    a <- f(d); b <- f(pert); tr <- !a$.id %in% hold
    if (identical(a$y[tr], b$y[tr])) "isolated" else "LEAKS" }, error = function(e) paste("error:", conditionMessage(e)))
  res[paste0("y:", m)] <- r }
for (v in c("b", "o", "c")) {
  r <- tryCatch({ meth <- c(x = "", z = "", y = "pmm", b = "logreg", o = "polr", c = "polyreg")
    f <- function(dd) complete(mice(dd, m = 2, maxit = 3, method = meth, ignore = ign, seed = 7, printFlag = FALSE), "long")
    a <- f(d); b <- f(pert); tr <- !a$.id %in% hold
    if (identical(a[[v]][tr], b[[v]][tr])) "isolated" else "LEAKS" }, error = function(e) paste("error:", conditionMessage(e)))
  res[paste0(v, ":", c(b = "logreg", o = "polr", c = "polyreg")[[v]])] <- r }
out <- data.frame(target_method = names(res), outcome = unname(res))
write.csv(out, file.path(fx, "ignore_experiment.csv"), row.names = FALSE)
writeLines(capture.output(sessionInfo()), file.path(fx, "logs", "ignore_session.txt")); print(out)
