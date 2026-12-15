# PF120 P05 native reference (v1.6.0, workstream H): factor-recovery replicates re-implemented from the pinned text
# (WS_POWER_NOTES.md 1.7), independently of StatExplore code. Usage:
#   Rscript factor_reference.R designs.json <out_dir> <case>
args <- commandArgs(trailingOnly = TRUE)
D <- jsonlite::fromJSON(args[1], simplifyVector = FALSE)$factor[[args[3]]]
L <- do.call(rbind, lapply(D$loadings, function(r) as.numeric(unlist(r)))); p <- nrow(L); m <- ncol(L)
Phi <- if (length(D$phi)) do.call(rbind, lapply(D$phi, function(r) as.numeric(unlist(r)))) else diag(m)
h2 <- rowSums((L %*% Phi) * L); Sig <- L %*% Phi %*% t(L) + diag(1 - h2, p)
tau <- as.numeric(unlist(D$thresholds)); n <- D$n; B <- D$pa_sims
perm_list <- function(v) if (length(v) <= 1) list(v) else do.call(c, lapply(seq_along(v), function(i) lapply(perm_list(v[-i]), function(r) c(v[i], r))))
tucker <- function(a, b) sum(a * b) / sqrt(sum(a^2) * sum(b^2))
fn <- file.path(args[2], paste0("native_factor_", args[3], ".csv")); dir.create(args[2], showWarnings = FALSE)
cat("rep,h1,status,heywood,recovered,min_congruence,max_phi_error,retained\n", file = fn)
RNGkind("L'Ecuyer-CMRG"); set.seed(D$seed); s <- .Random.seed
for (i in seq_len(D$R)) {
  s <- parallel::nextRNGStream(s); .Random.seed <- s
  X <- matrix(rnorm(n * p), n, p) %*% chol(Sig)
  if (length(tau)) X <- apply(X, 2, function(z) 1L + vapply(z, function(v) sum(v > tau), 0L))
  h1 <- sum(X * seq_along(X)); ret <- NA
  if (!length(tau) && B > 0) {
    ev <- eigen(cor(X))$values
    nul <- matrix(NA_real_, B, p); for (b in seq_len(B)) nul[b, ] <- eigen(cor(matrix(rnorm(n * p), n, p)))$values
    thr <- apply(nul, 2, quantile, 0.95, type = 7); k <- 0; while (k < p && ev[k + 1] > thr[k + 1]) k <- k + 1; ret <- k
  }
  R <- if (length(tau)) psych::polychoric(X)$rho else cor(X)
  st <- "valid"; hey <- 0; rec <- 0; mc <- NA; pe <- NA; w <- NULL
  f <- withCallingHandlers(psych::fa(R, nfactors = m, n.obs = n, fm = D$fm, rotate = if (m > 1) D$rotate else "none"),
                           warning = function(x) { w <<- c(w, conditionMessage(x)); invokeRestart("muffleWarning") })
  if (any(f$uniquenesses <= 0.005 + 1e-6) || any(f$communality >= 1)) { st <- "failed:heywood"; hey <- 1 }
  else if (any(grepl("converge", w, ignore.case = TRUE))) st <- "failed:nonconvergence"
  else {
    Lh <- unclass(f$loadings)[, 1:m, drop = FALSE]; best <- NULL; bv <- -Inf
    for (pr in perm_list(1:m)) { v <- sum(abs(sapply(1:m, function(j) tucker(Lh[, pr[j]], L[, j])))); if (v > bv + 1e-12) { bv <- v; best <- pr } }
    cg <- sapply(1:m, function(j) tucker(Lh[, best[j]], L[, j])); sg <- ifelse(cg < 0, -1, 1); cg <- abs(cg)
    mc <- min(cg); rec <- as.integer(all(cg >= 0.95))
    if (m > 1) { Ph <- f$Phi[best, best] * outer(sg, sg); pe <- max(abs(Ph - Phi)) }
  }
  cat(sprintf("%d,%s,%s,%d,%d,%s,%s,%s\n", i, sprintf("%.17g", h1), st, hey, rec, sprintf("%.17g", mc), sprintf("%.17g", pe),
              if (is.na(ret)) "NA" else ret), file = fn, append = TRUE)
}
cat(args[3], "done\n")
