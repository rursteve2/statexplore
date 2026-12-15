# PF112 MC recovery (PROTOCOL.md). Args: <fa_helpers.R exported from the app> <truth.json> <out.json> [R]
a <- commandArgs(trailingOnly = TRUE)
.libPaths(c("E:/sx_v16_efa/r/library"))
source(a[1])
tr <- jsonlite::fromJSON(a[2])
Sigma <- tr$Sigma; Pst <- tr$P_star; Phst <- tr$Phi_star
R_rep <- if (length(a) >= 4) as.integer(a[4]) else 500L
n <- if (length(a) >= 5) as.integer(a[5]) else 500L; p <- 12L; m <- 3L
set.seed(112001, kind = "Mersenne-Twister", normal.kind = "Inversion")
C <- chol(Sigma)
perms <- sx_fa_perms(m)
mincong <- rep(NA_real_, R_rep); phis <- matrix(NA_real_, R_rep, 3); why <- character(R_rep)
PA <- array(NA_real_, c(R_rep, p, m))
for (r in seq_len(R_rep)) {
  X <- matrix(stats::rnorm(n * p), n, p) %*% C
  res <- tryCatch({
    M <- sx_fa_matrix(X, "pearson", paste0("i", 1:p))
    ex <- suppressWarnings(sx_fa_extract(M$R, m, "ml", n))
    if (!ex$converged) stop("nonconvergence")
    if (length(ex$heywood)) stop("heywood")
    rr <- sx_fa_rotate(ex$L, "oblimin", seed = 1606, n_starts = 50)
    if (isTRUE(rr$failed)) stop("rotation")
    rr }, error = function(e) e)
  if (inherits(res, "error")) { why[r] <- conditionMessage(res); next }
  al <- sx_fa_align(Pst, res$P, perms)
  Phi <- res$Phi[al$perm, al$perm] * outer(al$signs, al$signs)
  mincong[r] <- min(al$congruence); phis[r, ] <- Phi[upper.tri(Phi)]; PA[r, , ] <- al$B
}
ok <- !nzchar(why)
rec <- ok & mincong >= 0.95
ph_true <- Phst[upper.tri(Phst)]
ph_mean <- colMeans(phis[ok, , drop = FALSE]); ph_mcse <- apply(phis[ok, , drop = FALSE], 2, stats::sd) / sqrt(sum(ok))
pat_bias <- apply(PA[ok, , , drop = FALSE], c(2, 3), mean) - Pst
z <- abs(ph_mean - ph_true) / ph_mcse
c2 <- ifelse(z <= 3 & abs(ph_mean - ph_true) <= 0.02, "PASS", ifelse(z <= 4 & abs(ph_mean - ph_true) <= 0.02, "REVIEW_REQUIRED", "FAIL"))
out <- list(R = R_rep, n = n, seed = 112001, valid = sum(ok), invalid_reasons = as.list(table(why[!ok])),
  recovery_share = mean(rec), recovery_mcse = sqrt(mean(rec) * (1 - mean(rec)) / R_rep),
  C1 = if (mean(rec) >= 0.95) "PASS" else "FAIL",
  phi_true = ph_true, phi_mean = ph_mean, phi_mcse = ph_mcse, phi_z = z, C2 = c2,
  C2_overall = if (sum(c2 == "FAIL") > 0 || sum(c2 != "PASS") >= 2) "FAIL" else if (any(c2 == "REVIEW_REQUIRED")) "REVIEW_REQUIRED" else "PASS",
  pattern_max_abs_bias = max(abs(pat_bias)), C3 = if (max(abs(pat_bias)) <= 0.02) "PASS" else "FAIL",
  min_congruence = mincong, phi_hat = lapply(seq_len(R_rep), function(i) phis[i, ]), why = why,
  versions = list(R = R.version.string, psych = as.character(packageVersion("psych")),
                  GPArotation = as.character(packageVersion("GPArotation"))))
writeLines(jsonlite::toJSON(out, digits = I(17), auto_unbox = TRUE, na = "null"), a[3])
cat(sprintf("valid %d/%d recovery %.4f (MCSE %.4f) C1 %s | phi mean %s true %s z %s C2 %s | pattern bias %.4f C3 %s\n",
  sum(ok), R_rep, mean(rec), out$recovery_mcse, out$C1, paste(round(ph_mean, 4), collapse = "/"),
  paste(round(ph_true, 4), collapse = "/"), paste(round(z, 2), collapse = "/"), out$C2_overall, max(abs(pat_bias)), out$C3))
