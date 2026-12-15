"""R helpers of the longitudinal routes (workstream F, L06-L08): explicit linear contrasts with the model's df method,
residual covariance read-back per structure, convergence records of nlme / mmrm fits. Base R plus engine packages
called with `pkg::`; generated scripts are parsed in R by the tests. Nothing here evaluates user text."""

LONG_R = r"""# ---- StatExplore v1.6.0 longitudinal routes (L06-L08): helpers ----
# One explicit contrast L b: weights w over R column names; SE sqrt(L V L'); df by the model's df method
# (sx_dfm: "satterthwaite" / "kenward_roger" via lmerTest::contest1D, "mmrm" via mmrm::df_1d, "z" = Inf).
sx_lc <- function(w, conf, sx_beta, sx_V, sx_fit, sx_dfm) {
  w <- w[w != 0]
  na <- data.frame(estimate = NA_real_, se = NA_real_, df = NA_real_, statistic = NA_real_, p = NA_real_,
                   log10_p = NA_real_, ci_low = NA_real_, ci_high = NA_real_, estimable = FALSE)
  if (!all(names(w) %in% names(sx_beta)) || anyNA(sx_beta[names(w)])) return(na)
  ok <- names(sx_beta)[!is.na(sx_beta)]
  L <- stats::setNames(rep(0, length(ok)), ok); L[names(w)] <- w
  est <- sum(L * sx_beta[ok]); se <- sqrt(as.numeric(t(L) %*% sx_V[ok, ok, drop = FALSE] %*% L))
  df <- switch(sx_dfm,
    satterthwaite = lmerTest::contest1D(sx_fit, L, ddf = "Satterthwaite")$df,
    kenward_roger = lmerTest::contest1D(sx_fit, L, ddf = "Kenward-Roger")$df,
    mmrm = mmrm::df_1d(sx_fit, L)$df,
    Inf)
  st <- est / se
  crit <- if (is.finite(df)) stats::qt(1 - (1 - conf) / 2, df) else stats::qnorm(1 - (1 - conf) / 2)
  data.frame(estimate = est, se = se, df = if (is.finite(df)) df else NA_real_, statistic = st,
             p = sx_p_t(st, df), log10_p = sx_log10p_t(st, df), ci_low = est - crit * se, ci_high = est + crit * se,
             estimable = TRUE)
}
sx_lc_table <- function(spec, conf, beta, V, fit, dfm) {
  rows <- lapply(seq_along(spec$w), function(i) cbind(data.frame(contrast_id = spec$id[i], label = spec$label[i],
    stringsAsFactors = FALSE), sx_lc(spec$w[[i]], conf, beta, V, fit, dfm)))
  do.call(rbind, rows)
}
# Named parameters of a fitted discrete-occasion residual covariance matrix S (occasions in time order)
sx_rpar_discrete <- function(S, structure) {
  T <- nrow(S); sd <- sqrt(diag(S)); R <- S / outer(sd, sd); occ <- paste0("occ", seq_len(T))
  r12 <- if (T > 1) R[1, 2] else NA_real_
  out <- switch(structure,
    cs = data.frame(parameter = c("sigma2", "rho"), estimate = c(S[1, 1], r12)),
    ar1 = data.frame(parameter = c("sigma2", "rho (adjacent occasions)"), estimate = c(S[1, 1], r12)),
    csh = data.frame(parameter = c(paste0("SD ", occ), "rho"), estimate = c(sd, r12)),
    ar1h = data.frame(parameter = c(paste0("SD ", occ), "rho (adjacent occasions)"), estimate = c(sd, r12)),
    toep = data.frame(parameter = c("sigma2", paste0("rho lag ", seq_len(T - 1))), estimate = c(S[1, 1], R[1, -1])),
    us = { ij <- which(upper.tri(S, diag = TRUE), arr.ind = TRUE)
      data.frame(parameter = paste0("cov(", occ[ij[, 1]], ", ", occ[ij[, 2]], ")"), estimate = S[ij]) },
    stop("unknown residual structure ", structure))
  out$parameter <- as.character(out$parameter)
  out
}
# Residual covariance over the occasion levels (discrete structures) or the template (continuous time)
sx_pd_min_eig <- function(S) min(eigen(S, symmetric = TRUE, only.values = TRUE)$values)
sx_conv_nlme <- function(fit) {
  list(converged = TRUE, messages = character(), max_abs_gradient = NA_real_,
       optimizer = "nlme default (lmeControl / glsControl / nlmeControl: nlminb)", hessian = "")
}
sx_conv_mmrm <- function(fit) {
  od <- fit$opt_details
  list(converged = isTRUE(mmrm::component(fit, "convergence") == 0),
       messages = as.character(mmrm::component(fit, "conv_message")), max_abs_gradient = NA_real_,
       optimizer = paste("mmrm", as.character(mmrm::component(fit, "optimizer"))), hessian = "")
}
"""
