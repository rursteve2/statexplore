# PF127 power teaching: independent native-R expected values of the worked examples ex.SP01 / ex.SP04 (closed forms,
# no StatExplore code). Usage: Rscript examples_reference.R <fixture_dir>  -> <fixture_dir>/examples_expected.json
args <- commandArgs(trailingOnly = TRUE); dir <- args[1]
w <- read.csv(file.path(dir, "data", "ds.pilot_wards.csv"))
m <- 8; J <- length(unique(w$ward)); cm <- tapply(w$mobility, w$ward, mean)
msb <- m * sum((cm - mean(cm))^2) / (J - 1); msw <- sum((w$mobility - cm[w$ward])^2) / (J * (m - 1))
stopifnot(msb > msw)   # interior: the REML estimates of the balanced one-way model are the ANOVA estimators
s <- read.csv(file.path(dir, "data", "ds.pilot_scale.csv")); X <- as.matrix(s[, paste0("item", 1:6)]); k <- ncol(X)
out <- list("ex.SP01" = list(intercept = mean(w$mobility), var_ward = (msb - msw) / m, sigma2 = msw),
            "ex.SP04" = list(alpha = k / (k - 1) * (1 - sum(apply(X, 2, var)) / var(rowSums(X)))))
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), pretty = TRUE), file.path(dir, "examples_expected.json"))
print(out)
