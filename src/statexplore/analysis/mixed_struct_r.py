"""R helper functions of the structured mixed-model route (workstream E). Base R plus the engine packages called with
`pkg::`; generated scripts are parsed in R by the tests. Nothing here evaluates user text."""

STRUCT_R = r"""# ---- StatExplore v1.6.0 structured mixed models: helpers ----
sx_num1 <- function(x) if (length(x)) as.numeric(x)[1] else NA_real_
# p values from the full-precision statistic (upper tails with lower.tail = FALSE; never 1 - p)
sx_p_t <- function(t, df) ifelse(is.finite(df), 2 * stats::pt(abs(t), df, lower.tail = FALSE),
                                 2 * stats::pnorm(abs(t), lower.tail = FALSE))
sx_log10p_t <- function(t, df) (log(2) + ifelse(is.finite(df), stats::pt(abs(t), df, lower.tail = FALSE, log.p = TRUE),
                                                stats::pnorm(abs(t), lower.tail = FALSE, log.p = TRUE))) / log(10)
# Gauss-Hermite nodes / weights (physicists'), Golub-Welsch: sum w f(x) ~ int exp(-x^2) f(x) dx
sx_gh <- function(Q) {
  if (Q == 1) return(list(x = 0, w = sqrt(pi)))
  i <- seq_len(Q - 1); J <- matrix(0, Q, Q); J[cbind(i, i + 1)] <- sqrt(i / 2); J[cbind(i + 1, i)] <- sqrt(i / 2)
  e <- eigen(J, symmetric = TRUE); o <- order(e$values)
  list(x = e$values[o], w = sqrt(pi) * e$vectors[1, o]^2)
}
# E[ginv(eta + z'u)], u ~ N(0, G) (dimension 1 or 2) by Gauss-Hermite product rule with Q nodes per dimension
sx_marg <- function(eta, Zr, G, ginv, Q) {
  d <- ncol(G); if (d == 0) return(ginv(eta))
  gh <- sx_gh(Q); e <- eigen(G, symmetric = TRUE); L <- e$vectors %*% diag(sqrt(pmax(e$values, 0)), d)  # G = L L' (PSD)
  if (d == 1) { u <- sqrt(2) * L[1, 1] * gh$x; return(sum(gh$w * ginv(eta + Zr[1] * u)) / sqrt(pi)) }
  if (d == 2) {
    g <- expand.grid(i = seq_len(Q), j = seq_len(Q)); X <- cbind(gh$x[g$i], gh$x[g$j]); W <- gh$w[g$i] * gh$w[g$j]
    U <- sqrt(2) * X %*% t(L)
    return(sum(W * ginv(eta + as.vector(U %*% Zr))) / pi)
  }
  NA_real_
}
# lme4 variance components per block j (grouping columns sx_g<j>; '||' blocks are split by lme4 into sx_g<j>, sx_g<j>.1, ...)
sx_G_lme4 <- function(fit, nblocks) {
  vc <- lme4::VarCorr(fit); out <- vector("list", nblocks)
  for (j in seq_len(nblocks)) {
    nm <- names(vc)[grepl(paste0("^sx_g", j, "(\\.[0-9]+)?$"), names(vc))]
    mats <- lapply(nm, function(k) { m <- as.matrix(vc[[k]]); attr(m, "stddev") <- NULL; attr(m, "correlation") <- NULL; m })
    effs <- unlist(lapply(mats, colnames)); G <- matrix(0, length(effs), length(effs), dimnames = list(effs, effs))
    for (m in mats) G[colnames(m), colnames(m)] <- m
    out[[j]] <- G
  }
  out
}
sx_G_clmm <- function(fit, nblocks) {
  vc <- ordinal::VarCorr(fit); out <- vector("list", nblocks)
  for (j in seq_len(nblocks)) { m <- as.matrix(vc[[paste0("sx_g", j)]]); attr(m, "stddev") <- NULL
    attr(m, "correlation") <- NULL; out[[j]] <- m }
  out
}
sx_vc_rows <- function(G, blocks, sigma2) {
  rows <- list()
  for (j in seq_along(G)) { g <- G[[j]]; e <- colnames(g)
    for (a in seq_along(e)) for (b in a:length(e)) {
      if (a != b && !blocks$correlated[j]) next
      v <- g[a, b]; sdc <- if (a == b) sqrt(v) else v / sqrt(g[a, a] * g[b, b])
      rows[[length(rows) + 1]] <- data.frame(block_id = blocks$id[j], group = blocks$label[j], effect = e[a],
        with = if (a == b) "" else e[b], variance_or_cov = v, sd_or_corr = sdc, stringsAsFactors = FALSE) } }
  if (!is.na(sigma2)) rows[[length(rows) + 1]] <- data.frame(block_id = "residual", group = "(residual)",
    effect = "(residual)", with = "", variance_or_cov = sigma2, sd_or_corr = sqrt(sigma2), stringsAsFactors = FALSE)
  do.call(rbind, rows)
}
# Random-effect modes and conditional variances per block (caterpillar data)
sx_re_lme4 <- function(fit, nblocks) {
  re <- lme4::ranef(fit, condVar = TRUE); out <- list()
  for (j in seq_len(nblocks)) {
    nm <- names(re)[grepl(paste0("^sx_g", j, "(\\.[0-9]+)?$"), names(re))]
    for (k in nm) { r <- re[[k]]; pv <- attr(r, "postVar")
      for (e in seq_len(ncol(r))) out[[length(out) + 1]] <- data.frame(block = j, level = rownames(r),
        effect = colnames(r)[e], mode = r[[e]], cond_sd = sqrt(pv[e, e, ]), stringsAsFactors = FALSE) } }
  do.call(rbind, out)
}
sx_re_modes <- function(fit, engine, nblocks) {
  if (engine %in% c("lmer", "glmer", "glmer.nb")) return(sx_re_lme4(fit, nblocks))
  if (engine == "GLMMadaptive") { r <- GLMMadaptive::ranef(fit); pv <- fit$post_vars; out <- list()
    for (e in seq_len(ncol(r))) out[[e]] <- data.frame(block = 1L, level = rownames(r), effect = colnames(r)[e],
      mode = r[, e], cond_sd = sqrt(vapply(pv, function(m) m[e, e], 0)), stringsAsFactors = FALSE)
    return(do.call(rbind, out)) }
  if (engine == "clmm") { re <- ordinal::ranef(fit, condVar = TRUE); cv <- ordinal::condVar(fit); out <- list()
    for (j in seq_len(nblocks)) { k <- paste0("sx_g", j); r <- re[[k]]; v <- cv[[k]]
      for (e in seq_len(ncol(r))) out[[length(out) + 1]] <- data.frame(block = j, level = rownames(r),
        effect = colnames(r)[e], mode = r[[e]], cond_sd = sqrt(if (is.null(dim(v)) || length(dim(v)) < 3) v[, e]
          else v[e, e, ]), stringsAsFactors = FALSE) }
    return(do.call(rbind, out)) }
  NULL
}
sx_conv <- function(fit, engine) {
  out <- list(converged = TRUE, messages = character(), max_abs_gradient = NA_real_, optimizer = "", hessian = "")
  if (engine %in% c("lmer", "glmer", "glmer.nb")) {
    oi <- fit@optinfo; out$optimizer <- paste(oi$optimizer, collapse = " ")
    out$messages <- c(as.character(unlist(oi$conv$lme4$messages)), as.character(unlist(oi$warnings)))
    msg <- as.character(unlist(oi$conv$lme4$messages))
    out$converged <- isTRUE(oi$conv$opt == 0) && !any(!grepl("singular", msg))   # a boundary note is not non-convergence
    g <- tryCatch(oi$derivs$gradient, error = function(e) NULL); if (!is.null(g)) out$max_abs_gradient <- max(abs(g))
    H <- tryCatch(oi$derivs$Hessian, error = function(e) NULL)
    if (!is.null(H)) out$hessian <- if (all(is.finite(H)) && min(eigen(H, symmetric = TRUE, only.values = TRUE)$values) > 0)
      "positive definite" else "not positive definite"
  } else if (engine == "GLMMadaptive") {
    out$converged <- isTRUE(fit$converged); out$optimizer <- paste("EM + quasi-Newton (", fit$control$optimizer, ")")
    sc <- fit[["score_vect_contributions"]]; sc <- sc[!vapply(sc, is.null, TRUE)]
    if (length(sc)) out$max_abs_gradient <- max(abs(unlist(lapply(sc, function(z) if (is.null(dim(z))) sum(z) else colSums(z)))))
    H <- fit$Hessian; out$hessian <- if (!is.null(H) && all(is.finite(H)) &&
      min(eigen(H, symmetric = TRUE, only.values = TRUE)$values) > 0) "positive definite" else "not positive definite"
  } else if (engine == "clmm") {
    out$converged <- isTRUE(fit$optRes$convergence == 0); out$optimizer <- "nlminb (ordinal default)"
    out$max_abs_gradient <- max(abs(fit$gradient)); H <- fit$Hessian
    out$hessian <- if (!is.null(H) && all(is.finite(H)) && min(eigen(H, symmetric = TRUE, only.values = TRUE)$values) > 0)
      "positive definite" else "not positive definite"
    out$messages <- as.character(fit$optRes$message)
  }
  out
}
sx_singular <- function(G, tol = 1e-4) {
  any(vapply(G, function(g) { if (!length(g)) return(FALSE); ev <- eigen(g, symmetric = TRUE, only.values = TRUE)$values
    sd <- sqrt(pmax(diag(g), 0)); any(sd < tol) || (length(ev) > 1 && min(ev) / max(ev) < tol^2) }, FALSE))
}
"""
