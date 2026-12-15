# PF127 (workstream D teaching): independent native-R reference for the PCA / EFA worked examples ex.F01-ex.F08.
# Written from docs/v1.6.0/WS_EFA_NOTES.md section 1 (pinned conventions), NOT from the application's generated R.
# Run: Rscript examples_reference.R <fixture dir>   ->  writes examples_expected.json (jsonlite, 17 digits).
# Packages: base R, psych, GPArotation, jsonlite (the app's bundled library; versions recorded in the output).
args <- commandArgs(trailingOnly = TRUE)
dir <- if (length(args)) args[1] else "."
rd <- function(id) read.csv(file.path(dir, "data", paste0(id, ".csv")), check.names = FALSE)
signfix <- function(M) M %*% diag(apply(M, 2, function(v) sign(v[which.max(abs(v))])), ncol(M))
reorient <- function(P, Phi) {          # largest |pattern| positive, factors ordered by sum of squared pattern
  m <- ncol(P); s <- apply(P, 2, function(v) sign(v[which.max(abs(v))]))
  P <- P %*% diag(s, m); Phi <- diag(s, m) %*% Phi %*% diag(s, m)
  o <- order(-colSums(P^2)); list(P = P[, o, drop = FALSE], Phi = Phi[o, o, drop = FALSE])
}
gpa_multistart <- function(L, method, oblique, args = NULL, seed = 1606, k = 50) {
  m <- ncol(L)
  set.seed(seed, kind = "Mersenne-Twister", normal.kind = "Inversion")
  starts <- c(list(diag(m)), lapply(seq_len(k), function(i) qr.Q(qr(matrix(rnorm(m * m), m)))))
  fits <- lapply(starts, function(T0) tryCatch(
    if (oblique) GPArotation::GPFRSoblq(L, Tmat = T0, normalize = TRUE, method = method, methodArgs = args)
    else GPArotation::GPFRSorth(L, Tmat = T0, normalize = TRUE, method = method, methodArgs = args),
    error = function(e) NULL))
  crit <- sapply(fits, function(f) if (is.null(f) || !isTRUE(f$convergence)) Inf else f$Table[nrow(f$Table), 2])
  f <- fits[[which(crit <= min(crit) + 1e-12)[1]]]
  reorient(matrix(unclass(f$loadings), ncol = m), if (oblique) f$Phi else diag(m))
}
out <- list()

# ex.F01: PCA of the correlation matrix of the six ability tests (first two components)
X <- as.matrix(rd("ds.efa_ability6")[, -1]); R <- cor(X)
e <- eigen(R, symmetric = TRUE); V <- signfix(e$vectors)
Lc <- V %*% diag(sqrt(e$values))
out[["ex.F01"]] <- list(ev1 = e$values[1], ev2 = e$values[2], pct1 = 100 * e$values[1] / ncol(R),
                        load11 = Lc[1, 1], load42 = Lc[4, 2])

# ex.F03: polychoric matrix of the eight ward-climate items, thresholds, KMO
X <- as.matrix(rd("ds.efa_climate8")[, -1])
pc <- psych::polychoric(X, correct = 0, smooth = FALSE, global = TRUE)
Rp <- pc$rho; Q <- solve(Rp); P <- -Q / sqrt(outer(diag(Q), diag(Q)))
r2 <- Rp^2; diag(r2) <- 0; q2 <- P^2; diag(q2) <- 0
out[["ex.F03"]] <- list(r12 = Rp[1, 2], tau11 = unname(pc$tau[1, 1]), tau13 = unname(pc$tau[1, 3]),
                        kmo = sum(r2) / (sum(r2) + sum(q2)))

# ex.F05: scree (PCA and SMC-reduced), Velicer MAP, permutation parallel analysis (B = 200, seed 7)
X <- as.matrix(rd("ds.efa_symptoms9")[, -1]); R <- cor(X); p <- ncol(X); n <- nrow(X)
ev <- eigen(R, symmetric = TRUE)$values
Rr <- R; diag(Rr) <- 1 - 1 / diag(solve(R)); evr <- eigen(Rr, symmetric = TRUE)$values
E <- eigen(R, symmetric = TRUE)
map <- sapply(0:(p - 1), function(m) {
  C <- if (m == 0) R else R - E$vectors[, 1:m, drop = FALSE] %*% diag(E$values[1:m], m) %*% t(E$vectors[, 1:m, drop = FALSE])
  Rs <- C / sqrt(outer(diag(C), diag(C))); off <- Rs[row(Rs) != col(Rs)]; mean(off^2) })
set.seed(7, kind = "Mersenne-Twister", normal.kind = "Inversion", sample.kind = "Rejection")
NP <- NF <- matrix(NA_real_, 200, p)
for (b in 1:200) {
  Y <- X; for (j in 1:p) Y[, j] <- X[sample.int(n), j]
  Rb <- cor(Y); NP[b, ] <- eigen(Rb, symmetric = TRUE)$values
  Rb2 <- Rb; diag(Rb2) <- 1 - 1 / diag(solve(Rb)); NF[b, ] <- eigen(Rb2, symmetric = TRUE)$values
}
qp <- apply(NP, 2, quantile, 0.95, type = 7); qf <- apply(NF, 2, quantile, 0.95, type = 7)
out[["ex.F05"]] <- list(ev1 = ev[1], evr1 = evr[1], map0 = map[1], map3 = map[4], null_pca1 = unname(qp[1]),
                        null_fa3 = unname(qf[3]))

# ex.F02: ML three-factor oblimin solution of the nine symptoms (psych::fa ML, then the pinned rotation rule)
f <- psych::fa(R, nfactors = 3, n.obs = n, fm = "ml", rotate = "none")
L0 <- matrix(unclass(f$loadings), ncol = 3)
ro <- gpa_multistart(L0, "oblimin", TRUE, list(gam = 0))
h2 <- rowSums((ro$P %*% ro$Phi) * ro$P)
psi <- 1 - f$communalities; Sig <- L0 %*% t(L0) + diag(psi)
F <- as.numeric(determinant(Sig)$modulus) - as.numeric(determinant(R)$modulus) + sum(diag(solve(Sig, R))) - p
dfm <- ((p - 3)^2 - (p + 3)) / 2; chi <- (n - 1 - (2 * p + 5) / 6 - 2 * 3 / 3) * F
out[["ex.F02"]] <- list(h2_1 = h2[1], p11 = ro$P[1, 1], phi12 = ro$Phi[1, 2], chi2 = chi, df = dfm,
                        rmsea = sqrt(max((chi - dfm) / (dfm * (n - 1)), 0)))

# ex.F07: polychoric PAF two-factor promax solution of the ward-climate items
X <- as.matrix(rd("ds.efa_climate8")[, -1])
Rp <- psych::polychoric(X, correct = 0, smooth = FALSE, global = TRUE)$rho
f <- psych::fa(Rp, nfactors = 2, n.obs = nrow(X), fm = "pa", rotate = "none", min.err = 1e-6, max.iter = 1000)
L0 <- matrix(unclass(f$loadings), ncol = 2)
pm <- promax(L0, m = 4)
ro <- reorient(matrix(unclass(pm$loadings), ncol = 2), solve(t(pm$rotmat) %*% pm$rotmat))
S <- ro$P %*% ro$Phi
out[["ex.F07"]] <- list(p11 = ro$P[1, 1], s12 = S[1, 2], phi12 = ro$Phi[1, 2], h2_1 = sum(S[1, ] * ro$P[1, ]))

# ex.F08: ML two-factor varimax solution of the ability tests with regression (Thurstone) scores
X <- as.matrix(rd("ds.efa_ability6")[, -1]); R <- cor(X)
f <- psych::fa(R, nfactors = 2, n.obs = nrow(X), fm = "ml", rotate = "none")
L0 <- matrix(unclass(f$loadings), ncol = 2)
ro <- gpa_multistart(L0, "varimax", FALSE)
W <- solve(R, ro$P %*% ro$Phi)
sc <- scale(X) %*% W
out[["ex.F08"]] <- list(l11 = ro$P[1, 1], w11 = W[1, 1], score11 = sc[1, 1], score12 = sc[1, 2])

out[["_versions"]] <- list(R = R.version.string, psych = as.character(packageVersion("psych")),
                           GPArotation = as.character(packageVersion("GPArotation")))
writeLines(jsonlite::toJSON(out, digits = I(17), auto_unbox = TRUE, pretty = TRUE), file.path(dir, "examples_expected.json"))
