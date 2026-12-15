"""R helpers of the PCA / EFA routes (workstream D, F01-F08). Prepended to every generated factor-analysis script.

Conventions are pinned in docs/v1.6.0/WS_EFA_NOTES.md section 1 (binding CONTRACTS.md section 4). Nothing here smooths,
ridges, clips or imputes silently: every refusal is a typed condition `sx_fa_refusal` (id + detail) caught by the
script's epilogue, and every package warning / message is captured and returned as a check.
"""
from __future__ import annotations

FA_R = r"""
sx_fa_refuse <- function(id, detail = "") {
  stop(structure(class = c("sx_fa_refusal", "error", "condition"),
                 list(message = paste0(id, ": ", detail), call = NULL, id = id, detail = paste(detail, collapse = " "))))
}
# Evaluate expr, capturing (never hiding) warnings and messages; they are returned with the value.
sx_fa_quiet <- function(expr) {
  w <- character(0); m <- character(0)
  v <- withCallingHandlers(expr,
    warning = function(x) { w <<- c(w, conditionMessage(x)); invokeRestart("muffleWarning") },
    message = function(x) { m <<- c(m, trimws(conditionMessage(x))); invokeRestart("muffleMessage") })
  list(value = v, warnings = unique(w), messages = unique(m[nzchar(m)]))
}
sx_fa_eig <- function(R) {
  e <- eigen(R, symmetric = TRUE)
  tol <- 1e-10 * max(abs(e$values))
  list(values = e$values, vectors = e$vectors, pd = min(e$values) > tol, rank = sum(e$values > tol), tol = tol)
}
# Sign rule (pinned): the largest-|element| of each column is positive (first on ties).
sx_fa_signs <- function(V) {
  s <- apply(V, 2, function(v) { i <- which.max(abs(v)); if (v[i] < 0) -1 else 1 })
  as.numeric(s)
}
# Correlation matrix of the declared type. X: numeric matrix (listwise, or with NA for pairwise).
sx_fa_matrix <- function(X, type, lab) {
  p <- ncol(X); out <- list(type = type, thresholds = NULL, pair_n = NULL, checks = character(0))
  if (type %in% c("pearson", "covariance")) {
    const <- apply(X, 2, function(x) stats::var(x) == 0)
    if (any(const)) out$constant <- lab[const]
    out$R <- if (any(const)) NULL else stats::cor(X)
    out$S <- stats::cov(X)
    out$n <- nrow(X)
  } else if (type == "pearson_pairwise") {
    ok <- !is.na(X)
    out$pair_n <- crossprod(ok * 1)
    out$R <- stats::cor(X, use = "pairwise.complete.obs")
    out$n <- min(out$pair_n[upper.tri(out$pair_n)])
  } else if (type %in% c("polychoric", "tetrachoric")) {
    out$n <- nrow(X)
    q <- if (type == "polychoric") sx_fa_quiet(psych::polychoric(X, correct = 0, smooth = FALSE, global = TRUE))
         else sx_fa_quiet(psych::tetrachoric(X, correct = 0, smooth = FALSE))
    out$checks <- c(out$checks, paste0("psych: ", c(q$warnings, q$messages)))
    out$R <- unname(q$value$rho); out$thresholds <- q$value$tau
  } else if (type == "mixed") {
    stop("mixed matrices are built by sx_fa_mixed")
  }
  if (!is.null(out$R)) { dimnames(out$R) <- list(lab, lab) }
  out
}
sx_fa_mixed <- function(X, cont, ord, lab) {
  q <- sx_fa_quiet(psych::mixedCor(as.data.frame(X), c = cont, p = ord, correct = 0, smooth = FALSE, global = TRUE))
  R <- unname(as.matrix(q$value$rho))
  nm <- colnames(q$value$rho); R <- R[match(colnames(X), nm), match(colnames(X), nm)]
  dimnames(R) <- list(lab, lab)
  list(type = "mixed", R = R, n = nrow(X), thresholds = q$value$tau, pair_n = NULL,
       checks = paste0("psych: ", c(q$warnings, q$messages)))
}
# Empty bivariate cells / unobserved declared categories (no continuity correction is ever applied).
sx_fa_sparse <- function(X, ncat, lab) {
  p <- ncol(X); bad <- character(0)
  for (j in seq_len(p)) {
    obs <- sort(unique(X[, j]))
    if (length(obs) < ncat[j]) bad <- c(bad, sprintf("%s: %d of %d declared categories observed", lab[j],
                                                     length(obs), ncat[j]))
  }
  if (p >= 2) for (j in 1:(p - 1)) for (k in (j + 1):p) {
    tb <- table(factor(X[, j], levels = sort(unique(X[, j]))), factor(X[, k], levels = sort(unique(X[, k]))))
    if (any(tb == 0)) bad <- c(bad, sprintf("%s x %s: %d empty cell(s)", lab[j], lab[k], sum(tb == 0)))
  }
  bad
}
sx_fa_smc <- function(R) 1 - 1 / diag(solve(R))
sx_fa_kmo <- function(R) {
  Q <- solve(R); P <- -Q / sqrt(outer(diag(Q), diag(Q)))
  r2 <- R^2; diag(r2) <- 0; q2 <- P^2; diag(q2) <- 0
  list(kmo = sum(r2) / (sum(r2) + sum(q2)), msa = colSums(r2) / (colSums(r2) + colSums(q2)), partial = P)
}
sx_fa_bartlett <- function(R, n) {
  p <- ncol(R); ld <- as.numeric(determinant(R, logarithm = TRUE)$modulus)
  chi <- -(n - 1 - (2 * p + 5) / 6) * ld; df <- p * (p - 1) / 2
  list(chi2 = chi, df = df, p = stats::pchisq(chi, df, lower.tail = FALSE),
       log10_p = stats::pchisq(chi, df, lower.tail = FALSE, log.p = TRUE) / log(10), logdet = ld)
}
# Velicer MAP (squared) and O'Connor's fourth-power variant, m = 0..p-1.
sx_fa_map <- function(R) {
  p <- ncol(R); e <- eigen(R, symmetric = TRUE)
  out <- data.frame(m = 0:(p - 1), map_squared = NA_real_, map_fourth = NA_real_, status = "ok",
                    stringsAsFactors = FALSE)
  for (m in 0:(p - 1)) {
    C <- if (m == 0) R else R - e$vectors[, 1:m, drop = FALSE] %*% diag(e$values[1:m], m) %*%
                                 t(e$vectors[, 1:m, drop = FALSE])
    d <- diag(C)
    if (any(d <= 1e-12)) { out$status[m + 1] <- "undefined: a partial variance is <= 1e-12"; next }
    Rs <- C / sqrt(outer(d, d)); off <- Rs[row(Rs) != col(Rs)]
    out$map_squared[m + 1] <- sum(off^2) / (p * (p - 1)); out$map_fourth[m + 1] <- sum(off^4) / (p * (p - 1))
  }
  out
}
# ---- extraction --------------------------------------------------------------------------------------------------
sx_fa_obj_ml <- function(psi, R, m) {
  sc <- 1 / sqrt(psi); Ss <- R * outer(sc, sc); e <- eigen(Ss, symmetric = TRUE, only.values = TRUE)$values
  ee <- e[-(1:m)]; sum(ee - log(ee) - 1)
}
sx_fa_lam_ml <- function(psi, R, m) {
  sc <- 1 / sqrt(psi); Ss <- R * outer(sc, sc); E <- eigen(Ss, symmetric = TRUE)
  sqrt(psi) * (E$vectors[, 1:m, drop = FALSE] %*% diag(sqrt(pmax(E$values[1:m] - 1, 0)), m))
}
sx_fa_obj_minres <- function(psi, R, m) {
  S <- R; diag(S) <- 1 - psi; E <- eigen(S, symmetric = TRUE)
  ev <- E$values; ev[ev < .Machine$double.eps] <- 100 * .Machine$double.eps
  L <- E$vectors[, 1:m, drop = FALSE] %*% diag(sqrt(ev[1:m]), m)
  res <- (S - L %*% t(L)); sum(res[lower.tri(res)]^2)
}
sx_fa_projgrad <- function(f, psi, R, m, h = 1e-6, lower = 0.005) {
  g <- vapply(seq_along(psi), function(i) {
    if (psi[i] <= lower + 1e-6) return(NA_real_)
    a <- psi; b <- psi; a[i] <- a[i] + h; b[i] <- b[i] - h
    (f(a, R, m) - f(b, R, m)) / (2 * h) }, numeric(1))
  if (all(is.na(g))) 0 else max(abs(g), na.rm = TRUE)
}
sx_fa_extract <- function(R, m, fm, n, max_iter = 1000) {
  p <- ncol(R)
  args <- list(r = R, nfactors = m, n.obs = if (is.na(n)) NA else n, fm = fm, rotate = "none", SMC = TRUE,
               warnings = TRUE, scores = "none")
  if (fm == "pa") { args$min.err <- 1e-6; args$max.iter <- max_iter }
  q <- sx_fa_quiet(do.call(psych::fa, args))
  f <- q$value
  L <- unclass(f$loadings); L <- matrix(as.numeric(L), p, m)
  h2 <- rowSums(L^2); psi <- 1 - h2
  conv <- TRUE; why <- ""; iters <- NA_integer_; grad <- NA_real_; obj <- NA_real_
  if (fm == "pa") {
    iters <- length(f$communality.iterations)
    if (any(grepl("maximum iteration exceeded", q$messages, fixed = TRUE))) {
      conv <- FALSE; why <- sprintf("principal-axis iterations reached the limit (%d) before the change of the sum of communalities fell below 1e-6", max_iter)
    }
    res <- R - L %*% t(L); obj <- sum(res[lower.tri(res)]^2)
  } else {
    psi_hat <- 1 - f$communalities
    of <- if (fm == "ml") sx_fa_obj_ml else sx_fa_obj_minres
    obj <- of(psi_hat, R, m)
    grad <- sx_fa_projgrad(of, psi_hat, R, m)
    if (!is.finite(grad) || grad > 1e-3) {
      conv <- FALSE; why <- sprintf("the projected gradient of the objective at the returned solution is %.3g (> 1e-3)", grad)
    }
    psi <- psi_hat
  }
  heywood <- which(psi <= 0.005 + 1e-6 | h2 >= 1)
  list(L = L, h2 = h2, psi = psi, objective = obj, converged = conv, why = why, iterations = iters,
       gradient = grad, heywood = heywood, warnings = q$warnings, messages = q$messages, fm = fm)
}
# ---- ML fit statistics (pinned formulas, notes 1.2) ---------------------------------------------------------------
sx_fa_fit_ml <- function(R, L, psi, n, conf = 0.90) {
  p <- ncol(R); m <- ncol(L)
  Sig <- L %*% t(L) + diag(psi, p)
  F <- as.numeric(determinant(Sig)$modulus) - as.numeric(determinant(R)$modulus) + sum(diag(solve(Sig, R))) - p
  df <- ((p - m)^2 - (p + m)) / 2
  k <- n - 1 - (2 * p + 5) / 6 - 2 * m / 3
  chi <- k * F
  pv <- if (df > 0) stats::pchisq(chi, df, lower.tail = FALSE) else NA_real_
  lp <- if (df > 0) stats::pchisq(chi, df, lower.tail = FALSE, log.p = TRUE) / log(10) else NA_real_
  rmsea <- if (df > 0) sqrt(max((chi - df) / (df * (n - 1)), 0)) else NA_real_
  ncp_at <- function(prob) {
    if (df <= 0) return(NA_real_)
    if (stats::pchisq(chi, df) < prob) return(0)
    hi <- max(chi, 1); while (stats::pchisq(chi, df, ncp = hi) > prob) hi <- hi * 2
    stats::uniroot(function(x) stats::pchisq(chi, df, ncp = x) - prob, c(0, hi), tol = 1e-12)$root
  }
  a <- (1 - conf) / 2
  lo <- ncp_at(1 - a); up <- ncp_at(a)
  F0 <- -as.numeric(determinant(R)$modulus)
  chi0 <- (n - 1 - (2 * p + 5) / 6) * F0; df0 <- p * (p - 1) / 2
  tli <- if (df > 0) (chi0 / df0 - chi / df) / (chi0 / df0 - 1) else NA_real_
  list(objective = F, chi2 = chi, df = df, p = pv, log10_p = lp, rmsea = rmsea,
       rmsea_low = if (is.na(lo)) NA_real_ else sqrt(lo / (df * (n - 1))),
       rmsea_high = if (is.na(up)) NA_real_ else sqrt(up / (df * (n - 1))), rmsea_conf = conf,
       null_chi2 = chi0, null_df = df0, tli = tli, bic = if (df > 0) chi - df * log(n) else NA_real_, n = n)
}
# ---- rotation ----------------------------------------------------------------------------------------------------
# The caller's RNG state (kind and stream) is restored afterwards: the starts never disturb another random process.
sx_fa_starts <- function(m, k, seed) {
  old_kind <- RNGkind(); had <- exists(".Random.seed", envir = globalenv())
  if (had) old_seed <- get(".Random.seed", envir = globalenv())
  on.exit({ RNGkind(old_kind[1], old_kind[2], old_kind[3])
    if (had) assign(".Random.seed", old_seed, envir = globalenv()) else rm(".Random.seed", envir = globalenv()) })
  set.seed(seed, kind = "Mersenne-Twister", normal.kind = "Inversion")
  c(list(diag(m)), lapply(seq_len(k), function(i) qr.Q(qr(matrix(stats::rnorm(m * m), m)))))
}
sx_fa_reorient <- function(P, Phi) {
  m <- ncol(P); s <- sx_fa_signs(P); P <- P %*% diag(s, m); Phi <- diag(s, m) %*% Phi %*% diag(s, m)
  o <- order(-colSums(P^2)); P <- P[, o, drop = FALSE]; Phi <- Phi[o, o, drop = FALSE]
  list(P = P, Phi = Phi, signs = s, order = o)
}
sx_fa_rotate <- function(L, method, seed = 1606, n_starts = 50, starts = NULL, maxit = 2000) {
  m <- ncol(L); p <- nrow(L)
  if (m < 2 || method == "none") {
    ro <- sx_fa_reorient(L, diag(m))
    return(list(P = ro$P, Phi = ro$Phi, oblique = FALSE, criterion = NA_real_, attempts = NULL, method = method,
                note = if (m < 2 && method != "none") "one factor: rotation is not applicable (unrotated solution)" else ""))
  }
  if (method == "promax") {
    q <- sx_fa_quiet(stats::promax(L, m = 4))
    U <- q$value$rotmat; P <- unclass(q$value$loadings); P <- matrix(as.numeric(P), p, m)
    Phi <- solve(t(U) %*% U)
    ro <- sx_fa_reorient(P, Phi)
    return(list(P = ro$P, Phi = ro$Phi, oblique = TRUE, criterion = NA_real_, attempts = NULL, method = method,
                note = "stats::promax(m = 4) from stats::varimax (Kaiser normalization); deterministic, no starts",
                warnings = q$warnings))
  }
  spec <- switch(method,
    varimax = list("varimax", NULL, FALSE), quartimax = list("quartimax", NULL, FALSE),
    equamax = list("cf", list(kappa = m / (2 * p)), FALSE), oblimin = list("oblimin", list(gam = 0), TRUE),
    geomin_oblique = list("geomin", list(delta = 0.01), TRUE), geomin_orthogonal = list("geomin", list(delta = 0.01), FALSE),
    stop("unknown rotation"))
  if (is.null(starts)) starts <- sx_fa_starts(m, n_starts, seed)
  att <- lapply(seq_along(starts), function(i) {
    q <- tryCatch(sx_fa_quiet(if (spec[[3]])
      GPArotation::GPFRSoblq(L, Tmat = starts[[i]], normalize = TRUE, method = spec[[1]], methodArgs = spec[[2]], maxit = maxit)
      else GPArotation::GPFRSorth(L, Tmat = starts[[i]], normalize = TRUE, method = spec[[1]], methodArgs = spec[[2]], maxit = maxit)),
      error = function(e) NULL)
    if (is.null(q)) return(list(start = i - 1, f = NA_real_, converged = FALSE, iterations = NA_integer_, fit = NULL,
                                note = "error"))
    r <- q$value; tab <- r$Table
    list(start = i - 1, f = tab[nrow(tab), 2], converged = isTRUE(r$convergence), iterations = nrow(tab) - 1L, fit = r,
         note = paste(c(q$warnings, q$messages), collapse = "; "))
  })
  ok <- which(vapply(att, function(a) a$converged && is.finite(a$f), logical(1)))
  tbl <- data.frame(start = vapply(att, `[[`, numeric(1), "start"), criterion = vapply(att, `[[`, numeric(1), "f"),
                    converged = vapply(att, `[[`, logical(1), "converged"),
                    iterations = vapply(att, function(a) as.numeric(a$iterations), numeric(1)),
                    note = vapply(att, `[[`, character(1), "note"), stringsAsFactors = FALSE)
  if (!length(ok)) return(list(failed = TRUE, attempts = tbl, method = method))
  fmin <- min(tbl$criterion[ok]); best <- ok[which(tbl$criterion[ok] <= fmin + 1e-12)[1]]
  r <- att[[best]]$fit
  P <- matrix(as.numeric(unclass(r$loadings)), p, m)
  Phi <- if (spec[[3]]) r$Phi else diag(m)
  ro <- sx_fa_reorient(P, Phi)
  tbl$selected <- seq_len(nrow(tbl)) == best
  list(P = ro$P, Phi = ro$Phi, oblique = spec[[3]], criterion = att[[best]]$f, attempts = tbl, method = method,
       best_start = best - 1, n_converged = length(ok), failed = FALSE,
       n_distinct_minima = length(unique(round(tbl$criterion[ok], 8))))
}
# ---- scores ------------------------------------------------------------------------------------------------------
sx_fa_msqrt <- function(A, inv = FALSE) {
  e <- eigen(A, symmetric = TRUE); v <- if (inv) 1 / sqrt(e$values) else sqrt(e$values)
  e$vectors %*% diag(v, length(v)) %*% t(e$vectors)
}
sx_fa_weights <- function(R, P, Phi, method) {
  S <- P %*% Phi; h2 <- rowSums((P %*% Phi) * P); psi <- 1 - h2
  switch(method,
    regression = solve(R, S),
    bartlett = { Pi <- P / psi; Pi %*% solve(t(P) %*% Pi) },
    tenberge = { L <- P %*% sx_fa_msqrt(Phi); Ri <- sx_fa_msqrt(R, inv = TRUE)
                 C <- Ri %*% L %*% sx_fa_msqrt(t(L) %*% solve(R, L), inv = TRUE); Ri %*% C %*% sx_fa_msqrt(Phi) })
}
# ---- alignment (F08 bootstrap) -------------------------------------------------------------------------------------
sx_fa_perms <- function(m) {
  if (m == 1) return(matrix(1L, 1, 1))
  sub <- sx_fa_perms(m - 1); out <- NULL
  for (i in seq_len(m)) out <- rbind(out, cbind(i, matrix(setdiff(seq_len(m), i)[sub], nrow(sub))))
  unname(out)
}
sx_fa_congruence <- function(A, B) {
  num <- t(A) %*% B; num / sqrt(outer(colSums(A^2), colSums(B^2)))
}
# Align B to the reference A: permutation maximising sum |congruence| (exhaustive), then signs.
sx_fa_align <- function(A, B, perms) {
  C <- sx_fa_congruence(A, B); m <- ncol(A)
  sc <- apply(perms, 1, function(pp) sum(abs(C[cbind(seq_len(m), pp)])))
  pp <- perms[which.max(sc), ]
  s <- sign(C[cbind(seq_len(m), pp)]); s[s == 0] <- 1
  Bn <- B[, pp, drop = FALSE] %*% diag(s, m)
  list(B = Bn, perm = pp, signs = s, congruence = abs(C[cbind(seq_len(m), pp)]))
}
sx_fa_procrustes <- function(A, B) {
  sv <- svd(t(B) %*% A); B %*% (sv$u %*% t(sv$v))
}
"""
