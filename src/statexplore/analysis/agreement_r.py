"""R helper library for the rater agreement / ICC / measurement-error routes (v1.6.0 workstream C, family A).

Every function is base R + stats (lme4 only in the variance-component and repeated Bland-Altman routes). The library is
prepended to each agreement script, so a "View Code" listing is self-contained. Conventions are pinned in
docs/v1.6.0/binding/CONTRACTS.md section 3 and docs/v1.6.0/WS_AGREE_NOTES.md.

Refusals: `sx_ag_refuse(id, text)` stops with "[<refusal id>] <reason> Alternative: <alternative>"; the Python side
(agreement.finalize) turns that into a typed refusal (status INVALID, values["refusal"]).
"""
from __future__ import annotations

AGREE_R = r"""# ---- StatExplore: rater agreement helpers (v1.6.0, family A) ----
sx_ag_refuse <- function(id, text) stop(paste0("[", id, "] ", text), call. = FALSE)
sx_ag_zq <- function(conf) stats::qnorm(1 - (1 - conf) / 2)
# Category index of every rating in the declared union order (typed category ids; labels mapped explicitly).
sx_ag_cat <- function(x, labels) match(as.character(x), labels, incomparables = NA)
sx_ag_tab2 <- function(a, b, K) unclass(table(factor(a, levels = seq_len(K)), factor(b, levels = seq_len(K))))
# Agreement weights by category position 1..K (declared order): identity, linear, quadratic.
sx_ag_weights <- function(K, type) {
  i <- matrix(seq_len(K), K, K); j <- t(i)
  if (type == "none") return(diag(K))
  if (type == "linear") return(1 - abs(i - j) / (K - 1))
  if (type == "quadratic") return(1 - (i - j)^2 / (K - 1)^2)
  if (type == "ordinal") { m <- (abs(i - j) + 1) * abs(i - j) / 2; return(1 - m / max(m)) }   # Gwet (2014) ordinal
  stop("unknown weight type ", type)
}
# Cohen's (weighted) kappa from a K x K count table with agreement weights w (identity = unweighted).
# Variance: Fleiss, Cohen & Everitt (1969): non-null (Wald CI) and null (z test).
sx_ag_kappa <- function(tab, w) {
  n <- sum(tab); p <- tab / n; r <- rowSums(p); cc <- colSums(p)
  po <- sum(w * p); pe <- sum(w * outer(r, cc))
  if (1 - pe <= 1e-12) return(list(n = n, po = po, pe = pe, kappa = NA_real_, se = NA_real_, se0 = NA_real_,
                                   degenerate = TRUE))
  k <- (po - pe) / (1 - pe)
  wi <- as.vector(w %*% cc); wj <- as.vector(crossprod(w, r)); ws <- outer(wi, wj, "+")
  v1 <- (sum(p * (w - ws * (1 - k))^2) - (k - pe * (1 - k))^2) / (n * (1 - pe)^2)
  v0 <- (sum(outer(r, cc) * (w - ws)^2) - pe^2) / (n * (1 - pe)^2)
  list(n = n, po = po, pe = pe, kappa = k, se = sqrt(max(v1, 0)), se0 = sqrt(max(v0, 0)), degenerate = FALSE)
}
# Subject (unit) bootstrap: B resamples of the n units with replacement; seed + L'Ecuyer-CMRG stream recorded so the
# identical index matrix can be regenerated. Invalid replicates (non-finite statistic) are counted, never redrawn; the
# percentile interval (quantile type 7) is withheld when more than 5 % are invalid.
sx_ag_boot <- function(n, B, seed, fn, conf, k = 1L) {
  set.seed(seed, kind = "L'Ecuyer-CMRG", normal.kind = "Inversion", sample.kind = "Rejection")
  d <- matrix(NA_real_, B, k)
  for (b in seq_len(B)) {
    i <- sample.int(n, n, replace = TRUE)
    v <- tryCatch(fn(i), error = function(e) rep(NA_real_, k))
    if (length(v) == k) d[b, ] <- v
  }
  ok <- apply(d, 1, function(r) all(is.finite(r))); bad <- sum(!ok)
  withheld <- bad > 0.05 * B
  ci <- if (withheld || !any(ok)) matrix(NA_real_, 2, k) else
    apply(d[ok, , drop = FALSE], 2, stats::quantile, probs = c((1 - conf) / 2, 1 - (1 - conf) / 2), type = 7, names = FALSE)
  list(draws = d, invalid = bad, B = B, ci = matrix(ci, 2, k), withheld = withheld, seed = seed,
       rng = paste(RNGkind(), collapse = " / "))
}
sx_ag_boot_note <- function(bt, conf) paste0("Subject (unit) bootstrap, percentile interval (quantile type 7), B = ", bt$B,
  ", seed ", bt$seed, ", RNG ", bt$rng, "; ", bt$invalid, " invalid replicate(s) (degenerate statistic) counted, not redrawn",
  if (bt$withheld) "; interval WITHHELD: more than 5 % of replicates were invalid" else "", ".")
# Fleiss (1971) kappa from an n x K count matrix (every row sums to m). z test: Fleiss, Nee & Landis (1979) null SE.
sx_ag_fleiss <- function(cnt) {
  n <- nrow(cnt); m <- sum(cnt[1, ]); pj <- colSums(cnt) / (n * m); qj <- 1 - pj
  Pi <- (rowSums(cnt^2) - m) / (m * (m - 1)); Pbar <- mean(Pi); Pe <- sum(pj^2)
  if (1 - Pe <= 1e-12) return(list(kappa = NA_real_, degenerate = TRUE, Pbar = Pbar, Pe = Pe, pj = pj, n = n, m = m))
  k <- (Pbar - Pe) / (1 - Pe); spq <- sum(pj * qj)
  se0 <- sqrt(2) / (spq * sqrt(n * m * (m - 1))) * sqrt(spq^2 - sum(pj * qj * (qj - pj)))
  kj <- ifelse(pj > 0 & qj > 0, 1 - colSums(cnt * (m - cnt)) / (n * m * (m - 1) * pj * qj), NA_real_)
  list(kappa = k, se0 = se0, Pbar = Pbar, Pe = Pe, pj = pj, kj = kj, sej = sqrt(2 / (n * m * (m - 1))), n = n, m = m,
       degenerate = FALSE)
}
sx_ag_counts <- function(x, K) {   # units x K category counts from a units x raters matrix of category indices
  cnt <- matrix(0, nrow(x), K)
  for (j in seq_len(ncol(x))) { v <- x[, j]; ok <- which(!is.na(v)); idx <- cbind(ok, v[ok]); cnt[idx] <- cnt[idx] + 1 }
  cnt
}
# Krippendorff's alpha from unit x category counts (pairable values: units with >= 2 values); coincidence matrix
# o_ck = sum_u (n_uc n_uk - [c = k] n_uc) / (m_u - 1); alpha = 1 - D_o / D_e (Krippendorff 2011).
sx_ag_kripp_d2 <- function(metric, nc, vals) {
  K <- length(nc)
  if (metric == "nominal") return(1 - diag(K))
  if (metric == "ordinal") {
    d <- matrix(0, K, K)
    for (c in seq_len(K)) for (k in seq_len(K)) { lo <- min(c, k); hi <- max(c, k)
      d[c, k] <- (sum(nc[lo:hi]) - (nc[c] + nc[k]) / 2)^2 }
    return(d)
  }
  if (metric == "interval") return(outer(vals, vals, "-")^2)
  if (metric == "ratio") { s <- outer(vals, vals, "+"); d <- (outer(vals, vals, "-") / s)^2; d[s == 0] <- 0; return(d) }
  stop("unverified distance ", metric)
}
sx_ag_kripp <- function(cnt, metric, vals) {
  mu <- rowSums(cnt); keep <- mu >= 2; cnt <- cnt[keep, , drop = FALSE]; mu <- mu[keep]
  if (!length(mu)) return(list(alpha = NA_real_, De = 0, Do = NA_real_, units = 0, N = 0))
  wc <- cnt / (mu - 1)
  o <- crossprod(wc, cnt); diag(o) <- diag(o) - colSums(wc)
  nc <- rowSums(o); N <- sum(nc)
  d2 <- sx_ag_kripp_d2(metric, nc, vals)
  Do <- sum(o * d2) / N; De <- sum(outer(nc, nc) * d2) / (N * (N - 1))
  list(alpha = if (De > 0) 1 - Do / De else NA_real_, Do = Do, De = De, o = o, nc = nc, N = N, units = length(mu))
}
# Gwet (2014) AC1 / AC2 for several raters with missing ratings (units with >= 1 rating), agreement weights w;
# variance conditional on the raters (Gwet 2008), t(n - 1) interval, as irrCAC::gwet.ac1.raw.
sx_ag_gwet <- function(cnt, w, conf) {
  n <- nrow(cnt); q <- ncol(cnt); ri <- rowSums(cnt)
  cw <- cnt %*% t(w); sumq <- rowSums(cnt * (cw - 1)); two <- ri >= 2; n2 <- sum(two)
  pa <- sum(sumq[two] / (ri[two] * (ri[two] - 1))) / n2
  piv <- colMeans(cnt / ri); Tw <- sum(w)
  pe <- Tw * sum(piv * (1 - piv)) / (q * (q - 1))
  ac <- (pa - pe) / (1 - pe)
  pai <- ifelse(two, sumq / ifelse(two, ri * (ri - 1), 1), 0)
  aci <- (n / n2) * (pai - pe * two) / (1 - pe)
  pei <- (Tw / (q * (q - 1))) * as.vector(cnt %*% (1 - piv)) / ri
  acx <- aci - 2 * (1 - ac) * (pei - pe) / (1 - pe)
  se <- if (n >= 2) sqrt(sum((acx - ac)^2) / (n * (n - 1))) else NA_real_
  tq <- if (n >= 2) stats::qt(1 - (1 - conf) / 2, n - 1) else NA_real_
  list(ac = ac, pa = pa, pe = pe, se = se, lo = ac - tq * se, hi = min(1, ac + tq * se), hi_raw = ac + tq * se,
       t = ac / se, df = n - 1, p = 2 * stats::pt(-abs(ac / se), n - 1), n = n, n2 = n2, pi = piv)
}
# Kendall's W with the tie correction sum(t^3 - t) (average ranks within each rater).
sx_ag_kendall <- function(x) {
  R <- apply(x, 2, rank); n <- nrow(R); m <- ncol(R)
  Ri <- rowSums(R); S <- sum((Ri - mean(Ri))^2)
  Tj <- sum(apply(R, 2, function(r) { t <- as.numeric(table(r)); sum(t^3 - t) }))
  den <- m^2 * (n^3 - n) - m * Tj
  list(W = if (den > 0) 12 * S / den else NA_real_, W_uncorrected = 12 * S / (m^2 * (n^3 - n)), S = S, T = Tj,
       den = den, n = n, m = m, all_tied_raters = sum(apply(R, 2, function(r) length(unique(r)) == 1)))
}
# Two-way / one-way ANOVA mean squares of a complete n x k matrix (residuals computed directly, not by subtraction).
sx_ag_ms <- function(x) {
  n <- nrow(x); k <- ncol(x); gm <- mean(x); rm <- rowMeans(x); cm <- colMeans(x)
  ssr <- k * sum((rm - gm)^2); ssc <- n * sum((cm - gm)^2)
  sse <- sum((x - outer(rm, rep(1, k)) - outer(rep(1, n), cm) + gm)^2); ssw <- sum((x - rm)^2)
  list(n = n, k = k, SSR = ssr, SSC = ssc, SSE = sse, SSW = ssw, MSR = ssr / (n - 1), MSC = ssc / (k - 1),
       MSE = sse / ((n - 1) * (k - 1)), MSW = ssw / (n * (k - 1)), means = cm)
}
# One ICC form (McGraw & Wong 1996): point estimate, CI (exact F for one-way / consistency; approximate
# Satterthwaite-type for absolute agreement, average-measure bounds by Spearman-Brown of the single-measure bounds)
# and the F test of ICC = 0.
sx_ag_icc_form <- function(ms, model, type, unit, conf) {
  n <- ms$n; k <- ms$k; MSR <- ms$MSR; MSC <- ms$MSC; MSE <- ms$MSE; MSW <- ms$MSW; a2 <- (1 - conf) / 2
  if (model == "oneway") { Fv <- MSR / MSW; df1 <- n - 1; df2 <- n * (k - 1); E <- MSW
  } else { Fv <- MSR / MSE; df1 <- n - 1; df2 <- (n - 1) * (k - 1); E <- MSE }
  p <- stats::pf(Fv, df1, df2, lower.tail = FALSE)
  if (model == "oneway" || type == "consistency") {
    est <- if (unit == "single") (MSR - E) / (MSR + (k - 1) * E) else (MSR - E) / MSR
    FL <- Fv / stats::qf(1 - a2, df1, df2); FU <- Fv * stats::qf(1 - a2, df2, df1)
    ci <- if (!is.finite(Fv)) c(NA_real_, NA_real_) else if (unit == "single") c((FL - 1) / (FL + k - 1), (FU - 1) / (FU + k - 1)) else
      c(1 - 1 / FL, 1 - 1 / FU)
    method <- "exact F interval (McGraw & Wong 1996)"; v <- NA_real_
  } else {
    r1 <- (MSR - MSE) / (MSR + (k - 1) * MSE + k * (MSC - MSE) / n)
    est <- if (unit == "single") r1 else (MSR - MSE) / (MSR + (MSC - MSE) / n)
    if (is.finite(r1) && r1 < 1) {
      aa <- k * r1 / (n * (1 - r1)); bb <- 1 + k * r1 * (n - 1) / (n * (1 - r1))
      v <- (aa * MSC + bb * MSE)^2 / ((aa * MSC)^2 / (k - 1) + (bb * MSE)^2 / ((n - 1) * (k - 1)))
      Fs <- stats::qf(1 - a2, n - 1, v); Fs2 <- stats::qf(1 - a2, v, n - 1)
      L <- n * (MSR - Fs * MSE) / (Fs * (k * MSC + (k * n - k - n) * MSE) + n * MSR)
      U <- n * (Fs2 * MSR - MSE) / (k * MSC + (k * n - k - n) * MSE + n * Fs2 * MSR)
      ci <- if (unit == "single") c(L, U) else k * c(L, U) / (1 + (k - 1) * c(L, U))
    } else { v <- NA_real_; ci <- c(NA_real_, NA_real_) }
    method <- paste0("approximate interval (McGraw & Wong 1996, Satterthwaite-type df",
                     if (unit == "average") "; average-measure bounds = Spearman-Brown of the single-measure bounds" else "", ")")
  }
  list(estimate = est, lo = ci[1], hi = ci[2], F = Fv, df1 = df1, df2 = df2, p = p, ci_method = method, v = v)
}
# Noncentral t: P(T <= t) by integration over the chi-square mixing density (break points across the normal transition
# and the chi-square body), and its quantile by root finding. Accurate where R's pt(ncp =) is approximate (ncp > 37.62).
sx_ag_pnct <- function(t, df, ncp) {
  f <- function(v) stats::pnorm(t * sqrt(v / df) - ncp) * stats::dchisq(v, df)
  q <- stats::qchisq(c(1e-15, 1e-4, 0.01, 0.1, 0.5, 0.9, 0.99, 0.9999), df)
  q <- c(q, stats::qchisq(1e-15, df, lower.tail = FALSE))
  tr <- numeric(0)
  if (t != 0) { s <- (ncp + c(-40, -8, -2, 0, 2, 8, 40)) / t; s <- s[s > 0]; tr <- df * s^2 }
  pts <- sort(unique(c(q, tr[tr > q[1] & tr < q[length(q)]])))
  sum(vapply(seq_len(length(pts) - 1), function(i) stats::integrate(f, pts[i], pts[i + 1], rel.tol = 1e-12,
    abs.tol = 1e-17, subdivisions = 2000L)$value, numeric(1)))
}
sx_ag_qnct <- function(p, df, ncp) {
  w <- 8 * sqrt(1 + ncp^2 / (2 * df)) + 1
  stats::uniroot(function(t) sx_ag_pnct(t, df, ncp) - p, c(ncp - w, ncp + w), extendInt = "yes", tol = 1e-12)$root
}
# Bland-Altman summary of differences d (pair means m): bias, SD, limits, CI for the bias (t) and for each limit
# (exact: Carkeet 2015 noncentral t; approximate: Bland & Altman 1999 SE, t multiplier).
sx_ag_ba <- function(d, level, conf, loa_ci) {
  n <- length(d); b <- mean(d); s <- stats::sd(d); z <- sx_ag_zq(level); a2 <- (1 - conf) / 2
  tq <- stats::qt(1 - a2, n - 1)
  lo <- b - z * s; hi <- b + z * s
  if (loa_ci == "exact") {
    ql <- sx_ag_qnct(a2, n - 1, z * sqrt(n)); qh <- sx_ag_qnct(1 - a2, n - 1, z * sqrt(n))
    up_ci <- b + s * c(ql, qh) / sqrt(n); lo_ci <- b - s * c(qh, ql) / sqrt(n)
    meth <- "exact (Carkeet 2015; noncentral t, df n - 1, ncp z sqrt(n))"
  } else {
    se <- s * sqrt(1 / n + z^2 / (2 * (n - 1)))
    up_ci <- hi + c(-1, 1) * tq * se; lo_ci <- lo + c(-1, 1) * tq * se
    meth <- "approximate (Bland & Altman 1999: SE = SD sqrt(1/n + z^2 / (2 (n - 1))), t multiplier, df n - 1)"
  }
  list(n = n, bias = b, sd = s, z = z, lower = lo, upper = hi, bias_ci = b + c(-1, 1) * tq * s / sqrt(n),
       lower_ci = lo_ci, upper_ci = up_ci, loa_method = meth)
}
# lme4 convergence messages other than the singular-boundary note (a boundary fit is a valid estimate, flagged).
sx_ag_conv <- function(m) { x <- m@optinfo$conv$lme4$messages; x[!grepl("singular", x, fixed = TRUE)] }
sx_ag_slope <- function(y, x, conf) {   # OLS slope of y on x with t interval (diagnostic regressions)
  f <- stats::lm(y ~ x); cf <- summary(f)$coefficients
  if (nrow(cf) < 2) return(c(intercept = NA_real_, slope = NA_real_, se = NA_real_, lo = NA_real_, hi = NA_real_, p = NA_real_))
  ci <- stats::confint(f, level = conf)[2, ]
  c(intercept = cf[1, 1], slope = cf[2, 1], se = cf[2, 2], lo = ci[[1]], hi = ci[[2]],
    p = 2 * stats::pt(-abs(cf[2, 3]), f$df.residual))
}
# Lin (1989) concordance correlation with n denominators; Fisher-z interval with Lin's asymptotic variance.
sx_ag_ccc <- function(x, y, conf) {
  n <- length(x); mx <- mean(x); my <- mean(y)
  sx2 <- mean((x - mx)^2); sy2 <- mean((y - my)^2); sxy <- mean((x - mx) * (y - my))
  ccc <- 2 * sxy / (sx2 + sy2 + (mx - my)^2)
  r <- if (sx2 > 0 && sy2 > 0) sxy / sqrt(sx2 * sy2) else NA_real_
  u <- if (sx2 > 0 && sy2 > 0) (mx - my) / (sx2 * sy2)^0.25 else NA_real_
  vz <- if (is.finite(r) && r != 0 && abs(ccc) < 1 && n > 2) (1 / (n - 2)) * ((1 - r^2) * ccc^2 / ((1 - ccc^2) * r^2) +
    2 * ccc^3 * (1 - ccc) * u^2 / (r * (1 - ccc^2)^2) - ccc^4 * u^4 / (2 * r^2 * (1 - ccc^2)^2)) else NA_real_
  ci <- if (is.finite(vz) && vz > 0) tanh(atanh(ccc) + c(-1, 1) * sx_ag_zq(conf) * sqrt(vz)) else c(NA_real_, NA_real_)
  list(n = n, ccc = ccc, r = r, cb = if (is.finite(r) && r != 0) ccc / r else NA_real_, u = u, var_z = vz,
       lo = ci[1], hi = ci[2], mx = mx, my = my, sx2 = sx2, sy2 = sy2, sxy = sxy)
}
# MOVER interval (Zou 2013, Stat Methods Med Res 22:630-642; Zou & Donner 2008) for the bias and the limits of
# agreement of the Bland & Altman (2007) 'true value varies' estimates (est: bias, sd, msb, msw, lambda, s2_between, n,
# N); sm2 = sum of squared replicate numbers. Returns a 2 x 3 matrix (rows lower / upper bound; columns bias, lower
# limit, upper limit) or NULL when undefined (N - n < 1 or lambda < 1). Pinned in PF110 mc/PROTOCOL.md amendment 2.
sx_ag_mover_tv <- function(est, sm2, conf, z) {
  n <- est[["n"]]; N <- est[["N"]]; lam <- est[["lambda"]]; msb <- est[["msb"]]; msw <- est[["msw"]]
  if (!is.finite(lam) || N - n < 1 || n < 2 || lam < 1) return(NULL)
  a <- 1 - conf; bias <- est[["bias"]]; sb <- max(est[["s2_between"]], 0)
  se <- sqrt(sb * sm2 / N^2 + msw / N); tq <- stats::qt(1 - a / 2, n - 1)
  lb <- bias - tq * se; ub <- bias + tq * se
  c1lo <- stats::qchisq(1 - a / 2, n - 1); c1hi <- stats::qchisq(a / 2, n - 1)
  c2lo <- stats::qchisq(1 - a / 2, N - n); c2hi <- stats::qchisq(a / 2, N - n)
  if (est[["s2_between"]] >= 0) {
    t1 <- msb / lam; t2 <- (1 - 1 / lam) * msw; v <- t1 + t2
    lv <- v - sqrt((t1 * (1 - (n - 1) / c1lo))^2 + (t2 * (1 - (N - n) / c2lo))^2)
    uv <- v + sqrt((t1 * ((n - 1) / c1hi - 1))^2 + (t2 * ((N - n) / c2hi - 1))^2)
  } else {
    v <- msw; lv <- (N - n) * msw / c2lo; uv <- (N - n) * msw / c2hi
  }
  s <- sqrt(v); ls <- sqrt(max(lv, 0)); us <- sqrt(uv)
  up <- bias + z * s; lo <- bias - z * s
  rbind(c(lb, lo - sqrt((bias - lb)^2 + z^2 * (us - s)^2), up - sqrt((bias - lb)^2 + z^2 * (s - ls)^2)),
        c(ub, lo + sqrt((ub - bias)^2 + z^2 * (s - ls)^2), up + sqrt((ub - bias)^2 + z^2 * (us - s)^2)))
}
"""
