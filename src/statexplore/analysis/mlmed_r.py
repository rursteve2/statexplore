"""R helpers of the multilevel mediation route (v1.6.0 workstream G, M01-M04). Written into every mediation script
before the call lines (analysis.mlmed.build); the PF117 calibration driver runs the SAME helpers on replicate datasets.

Conventions: docs/v1.6.0/WS_MED_NOTES.md section 1 (pinned before implementation).
"""
from __future__ import annotations

MLMED_R = r"""# ---- StatExplore v1.6.0 multilevel mediation helpers (workstream G) ----
# D04 twins on the analysed rows: within = v - cluster mean (center_within); between = cluster mean - mean of the
# cluster means (between_grand, weight "person": every cluster counts once)
sx_mm_decomp <- function(v, g) {
  gm <- stats::ave(v, g, FUN = mean)
  cm <- tapply(v, g, mean)
  list(w = v - gm, b = gm - mean(cm))
}
sx_mm_prep <- function(d, S) {
  d$g <- factor(as.character(d$g))
  if (S$design == "111") { k <- sx_mm_decomp(d$x, d$g); d$xw <- k$w; d$xb <- k$b }
  if (S$design %in% c("111", "211")) { k <- sx_mm_decomp(d$m, d$g); d$mw <- k$w; d$mb <- k$b }
  if (!is.null(d$w) && identical(S$wlevel, "L1")) { k <- sx_mm_decomp(d$w, d$g); d$ww <- k$w; d$wb <- k$b }
  if (!identical(S$stage, "none")) d$int <- d[[S$int_of]] * d[[S$wuse]]
  d
}
sx_mm_cluster_frame <- function(d, S) {
  sp <- split(seq_len(nrow(d)), d$g)
  cols <- unique(c("m", S$mterms[S$mterms != "int"], if (!identical(S$stage, "none")) c(S$int_of, S$wuse)))
  cf <- as.data.frame(lapply(stats::setNames(cols, cols), function(v) vapply(sp, function(i) d[[v]][i[1]], 0)))
  cf$n_j <- vapply(sp, length, 0L)
  if (!identical(S$stage, "none")) cf$int <- cf[[S$int_of]] * cf[[S$wuse]]
  cf
}
sx_mm_form <- function(lhs, terms, ri = TRUE) {
  stats::as.formula(paste(lhs, "~", paste(c(terms, if (ri) "(1 | g)"), collapse = " + ")))
}
# separate equations; lmer = lme4::lmer (replicates) or lmerTest::lmer (reported fit; same estimates)
sx_mm_fit_sep <- function(d, S, lmer) {
  if (S$m_cluster) {
    cf <- sx_mm_cluster_frame(d, S)
    fm <- if (identical(S$weight, "observation")) stats::lm(sx_mm_form("m", S$mterms, FALSE), data = cf, weights = n_j)
          else stats::lm(sx_mm_form("m", S$mterms, FALSE), data = cf)
  } else fm <- lmer(sx_mm_form("m", S$mterms), data = d, REML = TRUE)
  fy <- lmer(sx_mm_form("y", S$yterms), data = d, REML = TRUE)
  list(m = fm, y = fy)
}
sx_mm_coef <- function(f) if (inherits(f, "lm")) stats::coef(f) else lme4::fixef(f)
sx_mm_stack_data <- function(d, S) {
  n <- nrow(d)
  sm <- rep(c(1, 0), each = n); sy <- 1 - sm
  st <- data.frame(z = c(d$m, d$y), dv = factor(rep(c("M", "Y"), each = n), levels = c("M", "Y")),
                   g = factor(rep(as.character(d$g), 2)), M_1 = sm, Y_1 = sy)
  for (t in S$mterms) st[[paste0("M_", t)]] <- sm * rep(d[[t]], 2)
  for (t in S$yterms) st[[paste0("Y_", t)]] <- sy * rep(d[[t]], 2)
  st
}
sx_mm_fit_stack <- function(d, S) {
  st <- sx_mm_stack_data(d, S)
  fx <- stats::as.formula(paste("z ~ 0 +", paste(c("M_1", paste0("M_", S$mterms), "Y_1", paste0("Y_", S$yterms)),
                                                 collapse = " + ")))
  # random part (WS_MED_NOTES 1.2): dv-specific random intercepts independent of each other (a free covariance of the
  # M and Y intercepts is nearly collinear with the between b path, because M_b is the M intercept plus sampling error);
  # random paths: (a_j, b_j) unstructured, independent of the intercepts
  rn <- if (isTRUE(S$random)) list(g = nlme::pdBlocked(list(nlme::pdSymm(~ 0 + M_xw + Y_mw), nlme::pdDiag(~ 0 + M_1 + Y_1))))
        else list(g = nlme::pdDiag(~ 0 + M_1 + Y_1))
  environment(fx) <- environment()
  # nlminb (nlme's default optimiser) with a larger iteration budget: the default msMaxIter = 50 stopped most 30-cluster
  # random-path fits short of convergence (recorded deviation, WS_MED_NOTES 1.4); everything else is nlme's default
  nlme::lme(fx, random = rn, weights = nlme::varIdent(form = ~ 1 | dv), data = st, method = "REML",
            control = nlme::lmeControl(msMaxIter = 500L, msMaxEval = 2000L, maxIter = 500L))
}
sx_mm_split_stack <- function(b) {
  cm <- b[startsWith(names(b), "M_")]; names(cm) <- sub("^M_", "", names(cm)); names(cm)[names(cm) == "1"] <- "(Intercept)"
  cy <- b[startsWith(names(b), "Y_")]; names(cy) <- sub("^Y_", "", names(cy)); names(cy)[names(cy) == "1"] <- "(Intercept)"
  list(m = cm, y = cy)
}
# nlme natural parametrisation in apVar (pdBlocked: the pdSymm(a_j, b_j) block first): log SD(a_j), log SD(b_j),
# log((1 + r) / (1 - r)) of their correlation, then the intercept SDs, the variance ratio and log sigma
sx_mm_sab_of <- function(p) exp(p[1]) * exp(p[2]) * tanh(p[3] / 2)
sx_mm_G <- function(f) {
  G <- as.matrix(nlme::getVarCov(f))
  G
}
# all reported quantities from one set of coefficients (aligned: one call per replicate / draw)
sx_mm_quant <- function(cm, cy, S, sab = 0) {
  out <- c()
  for (p in S$paths) {
    a <- unname(cm[p$a]); b <- unname(cy[p$b])
    out[paste0("ind.", p$level)] <- a * b + (if (isTRUE(S$random) && p$level == "within") sab else 0)
  }
  if (!identical(S$stage, "none")) {
    p <- S$paths[[S$target_i]]; a <- unname(cm[p$a]); b <- unname(cy[p$b])
    if (S$stage == "first") { a3 <- unname(cm["int"]); cond <- (a + a3 * S$wvals) * b; idx <- a3 * b }
    else { b3 <- unname(cy["int"]); cond <- a * (b + b3 * S$wvals); idx <- a * b3 }
    out[paste0("cond.", seq_along(S$wvals))] <- cond
    out["index"] <- idx
    if (length(S$wvals) > 1) out[paste0("contrast.", seq_len(length(S$wvals) - 1L))] <- idx * diff(S$wvals)
  }
  out
}
sx_mm_pct <- function(M, conf) {
  pr <- c((1 - conf) / 2, 1 - (1 - conf) / 2)
  t(apply(M, 2, function(v) { v <- v[is.finite(v)]; if (length(v)) stats::quantile(v, pr, type = 7, names = FALSE)
                                                     else c(NA_real_, NA_real_) }))
}
sx_mm_idx_sha <- function(idx) {
  f <- tempfile(fileext = ".txt")
  on.exit(unlink(f))
  con <- file(f, "wb"); writeLines(apply(idx, 1, paste, collapse = ","), con, sep = "\n"); close(con)
  unname(tools::sha256sum(f))
}
# one replicate: refit both equations quietly; status "ok" / "singular" / "error" / "convergence"
sx_mm_rep <- function(d, S) {
  w <- character()
  r <- tryCatch(withCallingHandlers({
    d <- sx_mm_prep(d, S)
    f <- sx_mm_fit_sep(d, S, lme4::lmer)
    list(q = sx_mm_quant(sx_mm_coef(f$m), sx_mm_coef(f$y), S), f = f)
  }, warning = function(e) { w <<- c(w, conditionMessage(e)); invokeRestart("muffleWarning") }),
  error = function(e) list(err = conditionMessage(e)))
  if (!is.null(r$err)) return(list(status = "error", q = NULL, msg = r$err))
  conv <- unlist(lapply(Filter(function(f) inherits(f, "merMod"), r$f), function(f) f@optinfo$conv$lme4$messages))
  conv <- conv[!grepl("singular", conv, ignore.case = TRUE)]
  w <- w[!grepl("singular", w, ignore.case = TRUE)]
  if (length(conv) || length(w)) return(list(status = "convergence", q = NULL, msg = c(conv, w)[1]))
  sing <- any(vapply(Filter(function(f) inherits(f, "merMod"), r$f), lme4::isSingular, TRUE))
  list(status = if (sing) "singular" else "ok", q = r$q)
}
sx_mm_boot <- function(d, S, B, seed, q0) {
  old <- RNGkind()[1]; on.exit(RNGkind(old), add = TRUE)
  RNGkind("L'Ecuyer-CMRG"); set.seed(seed)
  lv <- levels(factor(as.character(d$g))); J <- length(lv)
  idx <- matrix(sample.int(J, J * B, replace = TRUE), nrow = B, byrow = TRUE)
  rows_of <- split(seq_len(nrow(d)), factor(as.character(d$g), levels = lv))
  Q <- matrix(NA_real_, B, length(q0), dimnames = list(NULL, q0))
  st <- character(B)
  for (b in seq_len(B)) {
    k <- idx[b, ]
    rr <- unlist(rows_of[k], use.names = FALSE)
    db <- d[rr, , drop = FALSE]
    db$g <- rep(seq_len(J), times = lengths(rows_of[k]))   # relabel: a cluster drawn twice is two clusters
    r <- sx_mm_rep(db, S)
    st[b] <- r$status
    if (!is.null(r$q)) Q[b, ] <- r$q[q0]
  }
  list(Q = Q, status = st, idx = idx, sha = sx_mm_idx_sha(idx), J = J)
}
sx_mm_mvn <- function(R, mu, V) {
  Z <- matrix(stats::rnorm(R * length(mu)), R, length(mu))
  sweep(Z %*% chol(V), 2, mu, "+")
}
# Monte Carlo intervals (same functions in the app and the PF117 calibration)
sx_mm_mc_indep <- function(f, S, R, seed, qn) {
  old <- RNGkind()[1]; on.exit(RNGkind(old), add = TRUE)
  RNGkind("L'Ecuyer-CMRG"); set.seed(seed)
  cm <- sx_mm_coef(f$m); cy <- sx_mm_coef(f$y)
  Dm <- sx_mm_mvn(R, cm, as.matrix(stats::vcov(f$m))); colnames(Dm) <- names(cm)
  Dy <- sx_mm_mvn(R, cy, as.matrix(stats::vcov(f$y))); colnames(Dy) <- names(cy)
  Q <- t(vapply(seq_len(R), function(i) sx_mm_quant(Dm[i, ], Dy[i, ], S)[qn], numeric(length(qn))))
  matrix(Q, nrow = R, dimnames = list(NULL, qn))
}
sx_mm_mc_joint <- function(f, S, R, seed, qn) {
  old <- RNGkind()[1]; on.exit(RNGkind(old), add = TRUE)
  RNGkind("L'Ecuyer-CMRG"); set.seed(seed)
  b <- nlme::fixef(f)
  Db <- sx_mm_mvn(R, b, as.matrix(stats::vcov(f))); colnames(Db) <- names(b)
  sab <- rep(0, R)
  if (isTRUE(S$random)) {
    ap <- f$apVar
    if (is.character(ap)) return(NULL)
    Dv <- sx_mm_mvn(R, attr(ap, "Pars"), ap)
    sab <- apply(Dv, 1, sx_mm_sab_of)
  }
  Q <- t(vapply(seq_len(R), function(i) { s <- sx_mm_split_stack(Db[i, ]); sx_mm_quant(s$m, s$y, S, sab[i])[qn] },
                numeric(length(qn))))
  matrix(Q, nrow = R, dimnames = list(NULL, qn))
}
# path table rows for one fitted equation
sx_mm_path_rows <- function(f, eq, S, conf) {
  if (inherits(f, "lm")) {
    s <- summary(f)$coefficients; df <- rep(stats::df.residual(f), nrow(s)); inf <- "t (cluster-level OLS / WLS, n_clusters - p df)"
  } else if (inherits(f, "lme")) {
    s <- cbind(nlme::fixef(f), sqrt(diag(stats::vcov(f)))); df <- rep(Inf, nrow(s)); inf <- "Wald z (stacked model)"
  } else {
    s <- summary(f)$coefficients; df <- s[, "df"]; inf <- "t, Satterthwaite df (lmerTest)"
  }
  est <- s[, 1]; se <- s[, 2]; tt <- est / se
  q <- ifelse(is.finite(df), stats::qt(1 - (1 - conf) / 2, df), stats::qnorm(1 - (1 - conf) / 2))
  lp <- ifelse(is.finite(df), stats::pt(abs(tt), df, lower.tail = FALSE, log.p = TRUE),
               stats::pnorm(abs(tt), lower.tail = FALSE, log.p = TRUE)) + log(2)
  data.frame(equation = eq, term = rownames(s), estimate = est, se = se, df = ifelse(is.finite(df), df, NA_real_),
             statistic = tt, p = exp(lp), log10_p = lp / log(10), ci_low = est - q * se, ci_high = est + q * se,
             inference = inf, stringsAsFactors = FALSE, row.names = NULL)
}
"""
