# PF112 native reference (independent of the application's generated scripts). Datasets are PF111's CSVs.
#   Rscript.exe E:/sx_v16_efa/tests/fixtures/v160/PF112_factor_rotation/reference.R
# Writes reference_r.json and the regenerated parallel-analysis draws of tiny5 (pa_draws_tiny5_*.csv).
.libPaths(c("E:/sx_v160_work/rlib_oracle", "E:/sx_v16_efa/r/library"))
suppressPackageStartupMessages({ library(psych); library(GPArotation); library(jsonlite) })
here <- "E:/sx_v16_efa/tests/fixtures/v160/PF112_factor_rotation"
src <- "E:/sx_v16_efa/tests/fixtures/v160/PF111_factor_matrices"
rd <- function(f) { d <- read.csv(file.path(src, paste0(f, ".csv")), colClasses = "numeric"); d[complete.cases(d), ] }
crit_f <- function(r) unname(r$Table[nrow(r$Table), "f"])
out <- list(versions = list(R = R.version.string, psych = as.character(packageVersion("psych")),
                            GPArotation = as.character(packageVersion("GPArotation"))))

# ---- rotations of the native ML loadings (GPArotation randomStarts = 50, Kaiser normalization) ----------------------
rot_case <- function(nm, m) {
  d <- rd(nm); R <- cor(d); n <- nrow(d); p <- ncol(d)
  L <- unclass(psych::fa(R, m, n.obs = n, fm = "ml", rotate = "none")$loadings)
  set.seed(5, kind = "Mersenne-Twister", normal.kind = "Inversion")
  one <- function(r) list(loadings = unname(unclass(r$loadings)),
                          Phi = if (is.null(r$Phi)) diag(m) else unname(r$Phi), f = crit_f(r),
                          converged = r$convergence)
  res <- list(L_unrotated = unname(L),
    varimax = one(GPFRSorth(L, normalize = TRUE, method = "varimax", randomStarts = 50)),
    quartimax = one(GPFRSorth(L, normalize = TRUE, method = "quartimax", randomStarts = 50)),
    equamax = one(GPFRSorth(L, normalize = TRUE, method = "cf", methodArgs = list(kappa = m / (2 * p)),
                            randomStarts = 50)),
    oblimin = one(GPFRSoblq(L, normalize = TRUE, method = "oblimin", methodArgs = list(gam = 0), randomStarts = 50)),
    geominQ = one(GPFRSoblq(L, normalize = TRUE, method = "geomin", methodArgs = list(delta = 0.01), randomStarts = 100)),
    geominT = one(GPFRSorth(L, normalize = TRUE, method = "geomin", methodArgs = list(delta = 0.01), randomStarts = 100)))
  pm <- stats::promax(L, m = 4)
  U <- unclass(pm$rotmat)
  res$promax <- list(loadings = unname(unclass(pm$loadings)), Phi = unname(solve(t(U) %*% U)))
  ob <- res$oblimin
  P <- ob$loadings; Phi <- ob$Phi
  w <- function(meth) unname(psych::factor.scores(R, f = P, Phi = Phi, method = meth)$weights)
  res$weights_oblimin <- list(regression = w("Thurstone"), bartlett = w("Bartlett"), tenberge = w("tenBerge"))
  v <- psych::VSS(R, n = p - 1, n.obs = n, plot = FALSE, rotate = "none")
  res$vss_map <- unname(v$map)
  res
}
out$cont12 <- rot_case("cont12", 3)
out$cont24 <- rot_case("cont24", 4)
out$null8 <- list(vss_map = unname(psych::VSS(cor(rd("null8")), n = 7, n.obs = 300, plot = FALSE, rotate = "none")$map))

# ---- parallel analysis draws (notes 1.5 rule) -------------------------------------------------------------------------
pa_seed <- function(s) set.seed(s, kind = "Mersenne-Twister", normal.kind = "Inversion", sample.kind = "Rejection")
reduced <- function(R) { diag(R) <- 1 - 1 / diag(solve(R)); eigen(R, symmetric = TRUE, only.values = TRUE)$values }
pa_nulls <- function(X, B, seed, null) {
  n <- nrow(X); p <- ncol(X); pa_seed(seed)
  ep <- matrix(NA_real_, B, p); er <- ep; draws <- list()
  for (b in seq_len(B)) {
    if (null == "permutation") {
      idx <- matrix(0L, n, p); Xb <- X
      for (j in seq_len(p)) { idx[, j] <- sample.int(n); Xb[, j] <- X[idx[, j], j] }
      draws[[b]] <- idx
    } else {
      Xb <- matrix(rnorm(n * p), n, p); draws[[b]] <- Xb
    }
    Rb <- cor(Xb)
    ep[b, ] <- eigen(Rb, symmetric = TRUE, only.values = TRUE)$values
    er[b, ] <- reduced(Rb)
  }
  list(pca = ep, fa = er, draws = draws)
}
summ <- function(obs_pca, obs_fa, nl) {
  q <- function(M) apply(M, 2, stats::quantile, probs = 0.95, type = 7, names = FALSE)
  lead <- function(o, r) { k <- 0; while (k < length(o) && o[k + 1] > r[k + 1]) k <- k + 1; k }
  list(q95_pca = q(nl$pca), q95_fa = q(nl$fa), mean_pca = colMeans(nl$pca), mean_fa = colMeans(nl$fa),
       suggested_pca_q95 = lead(obs_pca, q(nl$pca)), suggested_fa_q95 = lead(obs_fa, q(nl$fa)),
       suggested_pca_mean = lead(obs_pca, colMeans(nl$pca)), suggested_fa_mean = lead(obs_fa, colMeans(nl$fa)))
}
for (nm in c("tiny5", "cont12")) {
  X <- as.matrix(rd(nm)); R <- cor(X)
  ob_p <- eigen(R, symmetric = TRUE, only.values = TRUE)$values; ob_f <- reduced(R)
  B <- if (nm == "tiny5") 30 else 200
  res <- list(B = B, seed = 7, n = nrow(X), obs_pca = ob_p, obs_fa = ob_f)
  for (null in c("permutation", "normal")) {
    nl <- pa_nulls(X, B, 7, null)
    res[[null]] <- c(list(null_pca = nl$pca, null_fa = nl$fa), summ(ob_p, ob_f, nl))
    if (nm == "tiny5") {
      if (null == "permutation") {
        rows <- do.call(rbind, lapply(seq_len(B), function(b) cbind(b = b, j = seq_len(ncol(X)), t(nl$draws[[b]]))))
        colnames(rows) <- c("b", "j", paste0("r", seq_len(nrow(X))))
        write.csv(rows, file.path(here, "pa_draws_tiny5_permutation.csv"), row.names = FALSE)
      } else {
        rows <- do.call(rbind, lapply(seq_len(B), function(b) cbind(b = b, i = seq_len(nrow(X)), nl$draws[[b]])))
        colnames(rows) <- c("b", "i", paste0("z", seq_len(ncol(X))))
        writeLines(c(paste(colnames(rows), collapse = ","), apply(rows, 1, function(r)
          paste(c(r[1:2], sprintf("%.17g", r[-(1:2)])), collapse = ","))), file.path(here, "pa_draws_tiny5_normal.csv"))
      }
    }
  }
  out[[paste0("pa_", nm)]] <- res
}

# ---- bootstrap stability (notes 1.8): cont12, ML m = 3, oblimin, B = 30, boot_seed 11 ---------------------------------
post <- function(P, Phi) {
  s <- vapply(seq_len(ncol(P)), function(k) if (P[which.max(abs(P[, k])), k] < 0) -1 else 1, 1)
  P <- sweep(P, 2, s, `*`); Phi <- Phi * outer(s, s)
  o <- order(-colSums(P^2)); list(P = P[, o, drop = FALSE], Phi = Phi[o, o, drop = FALSE])
}
fit_rot <- function(R, n, m, starts) {
  f <- psych::fa(R, m, n.obs = n, fm = "ml", rotate = "none", warnings = FALSE)
  u <- 1 - f$communality
  if (any(u <= 0.005 + 1e-6)) return(list(status = "heywood"))
  L <- unclass(f$loadings); best <- NULL
  for (T0 in starts) {
    r <- tryCatch(GPFRSoblq(L, Tmat = T0, normalize = TRUE, method = "oblimin", methodArgs = list(gam = 0)),
                  error = function(e) NULL)
    if (is.null(r) || !isTRUE(r$convergence)) next
    if (is.null(best) || crit_f(r) < crit_f(best) - 1e-12) best <- r
  }
  if (is.null(best)) return(list(status = "rotation_nonconvergence"))
  pp <- post(unclass(best$loadings), best$Phi)
  list(status = "ok", P = pp$P, Phi = pp$Phi, f = crit_f(best))
}
perms <- function(k) if (k == 1) matrix(1L) else do.call(rbind, lapply(seq_len(k), function(i)
  cbind(i, matrix(seq_len(k)[-i][perms(k - 1)], ncol = k - 1))))
X <- as.matrix(rd("cont12")); n <- nrow(X); m <- 3; B <- 30
set.seed(1606, kind = "Mersenne-Twister", normal.kind = "Inversion")
full_starts <- c(list(diag(m)), lapply(1:50, function(s) qr.Q(qr(matrix(rnorm(m * m), m)))))
full <- fit_rot(cor(X), n, m, full_starts)
RNGkind("L'Ecuyer-CMRG", normal.kind = "Inversion", sample.kind = "Rejection"); set.seed(11)
idx <- t(vapply(seq_len(B), function(b) sample.int(n, n, replace = TRUE), integer(n)))
rep_starts <- lapply(seq_len(B), function(b) c(list(diag(m)), lapply(1:10, function(s) qr.Q(qr(matrix(rnorm(m * m), m))))))
PM <- perms(m); cong <- matrix(NA_real_, B, m); status <- character(B); aligned <- list()
for (b in seq_len(B)) {
  r <- fit_rot(cor(X[idx[b, ], ]), n, m, rep_starts[[b]])
  status[b] <- r$status
  if (r$status != "ok") next
  C <- crossprod(r$P, full$P) / sqrt(outer(colSums(r$P^2), colSums(full$P^2)))
  sc <- apply(PM, 1, function(pm) sum(abs(C[cbind(pm, seq_len(m))])))
  pm <- PM[which.max(sc), ]
  cc <- C[cbind(pm, seq_len(m))]
  La <- sweep(r$P[, pm, drop = FALSE], 2, sign(cc), `*`)
  cong[b, ] <- abs(cc)
  if (any(abs(cc) < 0.85)) { status[b] <- "unmatched"; next }
  s <- svd(crossprod(La, full$P)); aligned[[length(aligned) + 1]] <- La %*% (s$u %*% t(s$v))
}
A <- simplify2array(aligned)
q <- function(pr) apply(A, c(1, 2), stats::quantile, probs = pr, type = 7, names = FALSE)
out$bootstrap_cont12 <- list(B = B, boot_seed = 11, n = n, full_pattern = full$P, full_Phi = full$Phi, full_f = full$f,
  idx_first_row = idx[1, ], idx_sum = sum(as.numeric(idx)), status = status, congruence = cong,
  counts = as.list(table(factor(status, levels = c("ok", "heywood", "rotation_nonconvergence", "unmatched")))),
  cong_median = apply(cong[status == "ok", , drop = FALSE], 2, median),
  ci_low = q(0.025), ci_high = q(0.975))
writeLines(jsonlite::toJSON(out, digits = I(17), auto_unbox = TRUE, pretty = TRUE), file.path(here, "reference_r.json"),
           useBytes = TRUE)
cat("ok\n")
