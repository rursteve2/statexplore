## Post-hoc DIAGNOSTICS (characterisation only; do not alter any predeclared verdict).
## Complete-data (no missingness, no MI) behaviour of the C3 estimators, separate seeds 990000 + r.
source("E:/sx_v160_work/mi/calib/common.R"); suppressPackageStartupMessages(library(jsonlite))
K <- 5; Sig <- matrix(0.49, K, K); diag(Sig) <- 1
alpha_of <- function(S) { k <- ncol(S); k / (k - 1) * (1 - sum(diag(S)) / sum(S)) }
alpha_var <- function(S, n) { k <- ncol(S); jSj <- sum(S); S2 <- S %*% S
  2 * k^2 / ((k - 1)^2 * jSj^3) * (jSj * (sum(diag(S2)) + sum(diag(S))^2) - 2 * sum(diag(S)) * sum(S2)) / n }
out <- list()
for (n in c(200, 100)) {
  a <- cv <- numeric(1000)
  for (r in 1:1000) { set.seed(990000 + r); F <- rnorm(n); X <- 0.7 * F + matrix(rnorm(n * K, 0, sqrt(0.51)), n, K)
    S <- cov(X); al <- alpha_of(S); th <- log(1 - al); se <- sqrt(alpha_var(S, n)) / (1 - al)
    a[r] <- al; cv[r] <- (1 - exp(th + 1.96 * se) <= alpha_of(Sig)) & (alpha_of(Sig) <= 1 - exp(th - 1.96 * se)) }
  out[[paste0("alpha_complete_n", n)]] <- list(truth = alpha_of(Sig), mean = mean(a), bias = mean(a) - alpha_of(Sig), mcse = sd(a) / sqrt(1000), coverage = mean(cv))
}
J <- 40; KC <- 5; NC <- 200
for (icc in c(0.2, 0.4)) {
  ic <- lsb <- lsw <- numeric(1000); np <- 0
  for (r in 1:1000) { set.seed(990000 + r); g <- rep(1:J, each = KC); y <- rnorm(J, 0, sqrt(icc))[g] + rnorm(NC, 0, sqrt(1 - icc))
    gm <- tapply(y, g, mean); msb <- KC * sum((gm - mean(y))^2) / (J - 1); msw <- sum((y - gm[g])^2) / (NC - J)
    ic[r] <- (msb - msw) / (msb + (KC - 1) * msw); sb <- (msb - msw) / KC; if (sb <= 0) np <- np + 1
    lsb[r] <- if (sb > 0) log(sb) else NA; lsw[r] <- log(msw) }
  out[[paste0("icc_complete_", icc)]] <- list(icc_mean = mean(ic), icc_bias = mean(ic) - icc,
    log_sb2_bias_nonpos_excluded = mean(lsb, na.rm = TRUE) - log(icc), log_sw2_bias = mean(lsw) - log(1 - icc), sb2_nonpos_rate = np / 1000)
}
## C4 bootstrap-invalid breakdown and C2 status counts from raw files
c4 <- read.csv(file.path(RAW_DIR, "c4_F_main.csv"), stringsAsFactors = FALSE); c4 <- c4[c4$estimand == "L1F1", ]
br <- regmatches(c4$boot_invalid_breakdown, gregexpr("[0-9]+", c4$boot_invalid_breakdown))
brm <- do.call(rbind, lapply(br, as.numeric))
out$c4 <- list(replicates = nrow(c4), withheld = sum(c4$status == "withheld"),
  withheld_due_structure_mismatch = sum(c4$n_mismatch > 0), withheld_due_boot_only = sum(c4$status == "withheld" & c4$n_mismatch == 0),
  boot_invalid_total = sum(c4$n_boot_invalid), boot_err = sum(brm[, 1]), boot_heywood = sum(brm[, 2]), boot_lowcong = sum(brm[, 3]),
  boot_fits_attempted = 400 * 10 * 100, median_max_invalid_per_imputation = median(c4$max_boot_invalid))
fs <- list.files(RAW_DIR, "^c2_.*csv$", full.names = TRUE)
c2 <- do.call(rbind, lapply(fs, read.csv, stringsAsFactors = FALSE)); c2 <- c2[!duplicated(c2[, c("cell", "method", "r", "estimand")]) & c2$estimand == "x", ]
out$c2_status <- as.data.frame.matrix(table(paste(c2$cell, c2$method), c2$status))
out$c2_singular_fits_mean_per_rep <- tapply(c2$n_singular, paste(c2$cell, c2$method), mean, na.rm = TRUE)
c1 <- do.call(rbind, lapply(list.files(RAW_DIR, "^c1_.*main.csv$", full.names = TRUE), read.csv, stringsAsFactors = FALSE))
c1 <- c1[c1$method == "pmm", ]
out$c1_flag_components <- lapply(split(c1, c1$cell), function(d) list(n_mis_mean = mean(d$n_mis), beyond_mean = mean(d$beyond), outer_mean = mean(d$outer), flag_rate = mean(d$flag)))
writeLines(toJSON(out, auto_unbox = TRUE, pretty = TRUE, digits = 6), file.path(CALIB_DIR, "diagnostics.json"))
cat(toJSON(out, auto_unbox = TRUE, pretty = TRUE, digits = 5))
