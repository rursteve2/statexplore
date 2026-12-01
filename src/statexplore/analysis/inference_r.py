"""Shared R helpers for the W1.03 categorical, rank and margin analyses (C19-C39, owner decision A-02).

Conventions:
  - p values are reported with a DIRECTLY computed natural-log tail (pnorm / pt / pchisq with log.p = TRUE) and shown as
    log10_p = log p / log(10). Discrete exact p values (binomial, permutation) have no closed-form log tail: their log10
    is log10(p) of the representable p and is NA (never -Inf) when p underflows to 0.
  - multiplicity adjustment works on the log scale (sx_ladj) and equals stats::p.adjust on the p scale: Holm
    cummax((m - i + 1) p_(i)), BH cummin(m / i p_(i)), Bonferroni m p, each capped at 1; untested (NA) members are not
    counted in m.
  - exact permutation distributions (signed-rank, rank-sum) are enumerated by dynamic programming over DOUBLED average
    ranks (integers), so tied ranks are handled exactly (conditional on the observed ties); two-sided p doubles the
    smaller inclusive tail, capped at 1 (the native wilcox.test convention for untied data, PF002).
"""
from __future__ import annotations

from .framework import Option

ADJUST_CHOICES = [("holm", "Holm (default, confirmatory family)"), ("BH", "Benjamini-Hochberg (exploratory, FDR)"),
                  ("bonferroni", "Bonferroni"), ("none", "None (raw p only)")]
ADJUST_HOLM = Option("adjust", "Multiplicity adjustment (pairwise family)", "choice", "holm", ADJUST_CHOICES,
                     help="Holm is the default for a confirmatory family of pairwise comparisons; Benjamini-Hochberg "
                          "controls the false discovery rate for an exploratory family.")
RANK_METHOD = Option("method", "p-value method", "choice", "auto",
                     [("auto", "Auto: exact when untied and small (n < 50), otherwise asymptotic"),
                      ("exact", "Exact (permutation distribution; with ties: conditional on the tied ranks)"),
                      ("asymptotic", "Asymptotic normal (tie-corrected variance, no continuity correction)")],
                     help="A forced exact request that cannot be computed is refused, never switched silently.")
ADJUST_LABEL = {"holm": "Holm", "BH": "Benjamini-Hochberg", "bonferroni": "Bonferroni", "none": "none"}

INFERENCE_R = r"""# ---- StatExplore: W1.03 inference helpers ----
sx_l10 <- function(lp) lp / log(10)
sx_l10p <- function(p) ifelse(is.na(p) | p <= 0, NA_real_, log10(p))   # discrete exact p: log10 of a representable p
sx_ladj <- function(lp, method) {      # natural-log adjusted p; equals log(p.adjust(exp(lp), method))
  out <- rep(NA_real_, length(lp)); ok <- !is.na(lp); k <- sum(ok)
  if (k == 0) return(out)
  l <- lp[ok]
  adj <- switch(method,
    none = l,
    bonferroni = pmin(0, log(k) + l),
    holm = { o <- order(l); r <- pmin(0, cummax(log(k - seq_len(k) + 1) + l[o])); r[order(o)] },
    BH = { o <- order(l, decreasing = TRUE); i <- k:1; r <- pmin(0, cummin(log(k / i) + l[o])); r[order(o)] },
    stop("unknown adjustment method"))
  out[ok] <- adj
  out }
# exact signed-rank null: distribution of the positive doubled-rank sum, every sign pattern equally likely
sx_dp_signed <- function(w2) {
  tot <- sum(w2); f <- c(1, numeric(tot))
  for (x in w2) f <- f + c(numeric(x), f[seq_len(tot + 1 - x)])
  f / sum(f) }
# exact rank-sum null: distribution of the doubled-rank sum of a random subset of size k
sx_dp_subset <- function(w2, k) {
  tot <- sum(w2); f <- matrix(0, k + 1, tot + 1); f[1, 1] <- 1
  for (x in w2) for (j in k:1) f[j + 1, ] <- f[j + 1, ] + c(numeric(x), f[j, seq_len(tot + 1 - x)])
  f[k + 1, ] / sum(f[k + 1, ]) }
# exact p from a null distribution over doubled sums 0..tot; s2 = observed doubled statistic
sx_exact_p <- function(dist, s2, alternative) {
  lo <- sum(dist[seq_len(s2 + 1)]); hi <- sum(dist[(s2 + 1):length(dist)])
  switch(alternative, two.sided = min(1, 2 * min(lo, hi)), less = min(1, lo), greater = min(1, hi)) }
# normal tail with a direct log
sx_norm_lp <- function(z, alternative) switch(alternative,
  two.sided = log(2) + stats::pnorm(-abs(z), log.p = TRUE),
  less = stats::pnorm(z, log.p = TRUE),
  greater = stats::pnorm(z, lower.tail = FALSE, log.p = TRUE))
# Wilcoxon signed-rank on nonzero differences d (zeros already removed): V = sum of positive ranks
sx_signed_rank <- function(d, method, alternative, max_exact = 200) {
  n <- length(d); r <- rank(abs(d)); V <- sum(r[d > 0]); S <- sum(r)
  ties <- anyDuplicated(abs(d)) > 0
  use_exact <- switch(method, auto = !ties && n < 50, exact = TRUE, asymptotic = FALSE)
  if (use_exact && n > max_exact) stop("Exact p-value refused: ", n, " nonzero differences exceed the exact ",
    "enumeration limit (", max_exact, "). Choose the asymptotic method.")
  rb <- (V - (S - V)) / S
  if (use_exact) {
    p <- sx_exact_p(sx_dp_signed(as.integer(round(2 * r))), as.integer(round(2 * V)), alternative)
    lab <- if (ties) "exact conditional permutation (tied average ranks)" else "exact permutation"
    data.frame(n_nonzero = n, V = V, z = NA_real_, p = p, log10_p = sx_l10p(p), method = lab, ties = ties,
      rank_biserial = rb, stringsAsFactors = FALSE)
  } else {
    z <- (V - S / 2) / sqrt(sum(r^2) / 4)
    lp <- sx_norm_lp(z, alternative)
    data.frame(n_nonzero = n, V = V, z = z, p = exp(lp), log10_p = sx_l10(lp),
      method = "asymptotic normal, tie-corrected variance, no continuity correction", ties = ties,
      rank_biserial = rb, stringsAsFactors = FALSE)
  } }
# Mann-Whitney / Wilcoxon rank-sum: U for the FIRST sample x, pooled average ranks of x and y only
sx_rank_sum <- function(x, y, method, alternative, max_exact = 100) {
  n1 <- length(x); n2 <- length(y); N <- n1 + n2; r <- rank(c(x, y))
  U <- sum(r[seq_len(n1)]) - n1 * (n1 + 1) / 2
  if (length(unique(c(x, y))) == 1) return(data.frame(n1 = n1, n2 = n2, U = U, z = NA_real_, p = NA_real_,
    log10_p = NA_real_, method = "untested: all values identical (ranks carry no information)", ties = TRUE,
    prob_superiority = 0.5, rank_biserial = 0, stringsAsFactors = FALSE))
  tt <- as.numeric(table(r)); ties <- any(tt > 1)
  use_exact <- switch(method, auto = !ties && n1 < 50 && n2 < 50, exact = TRUE, asymptotic = FALSE)
  if (use_exact && N > max_exact) stop("Exact p-value refused: ", N, " observations exceed the exact enumeration ",
    "limit (", max_exact, "). Choose the asymptotic method.")
  ps <- U / (n1 * n2)
  if (use_exact) {
    W2 <- as.integer(round(2 * (U + n1 * (n1 + 1) / 2)))
    p <- sx_exact_p(sx_dp_subset(as.integer(round(2 * r)), n1), W2, alternative)
    lab <- if (ties) "exact conditional permutation (tied average ranks)" else "exact permutation"
    data.frame(n1 = n1, n2 = n2, U = U, z = NA_real_, p = p, log10_p = sx_l10p(p), method = lab, ties = ties,
      prob_superiority = ps, rank_biserial = 2 * ps - 1, stringsAsFactors = FALSE)
  } else {
    v <- n1 * n2 / 12 * (N + 1 - sum(tt^3 - tt) / (N * (N - 1)))
    z <- (U - n1 * n2 / 2) / sqrt(v)
    lp <- sx_norm_lp(z, alternative)
    data.frame(n1 = n1, n2 = n2, U = U, z = z, p = exp(lp), log10_p = sx_l10(lp),
      method = "asymptotic normal, tie-corrected variance, no continuity correction", ties = ties,
      prob_superiority = ps, rank_biserial = 2 * ps - 1, stringsAsFactors = FALSE)
  } }
"""
