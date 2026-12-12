# V15-PF06 native oracle: mice 3.20.0 (pool.scalar, pool, barnard.rubin, D1, D2.chisq), mitml 0.4-5 (.D1 / .D2:
# the functions mice::D1 / D2 delegate to), mitools (MIcombine: full pooled covariance), stats (lm, pt, pbeta, qt).
# Usage: Rscript oracle_mice.R <fixture_dir> <app_library> <reference_library>
# The reference library holds mitml (+ pan, jomo, haven, hms) for this oracle ONLY; the app never loads it.
args <- commandArgs(TRUE); stopifnot(length(args) == 3)
fx <- args[1]; .libPaths(c(args[3], args[2]))
options(digits = 17, warn = 1)
suppressPackageStartupMessages({ library(jsonlite); library(mice) })
stopifnot(as.character(packageVersion("mice")) == "3.20.0")
cases <- fromJSON(file.path(fx, "cases.json"), simplifyVector = FALSE)
num <- function(x) { if (is.character(x)) return(switch(x, "Inf" = Inf, "NaN" = NaN, "-Inf" = -Inf, as.numeric(x))); as.numeric(x) }
nums <- function(v) vapply(v, num, numeric(1))
rows <- list(); add <- function(case, key, value, source) {
  stopifnot(length(value) == 1)
  rows[[length(rows) + 1L]] <<- data.frame(case = case, key = key, value = format(as.numeric(value), digits = 17),
                                           source = source, stringsAsFactors = FALSE) }
# exact-scale t log tail: P(T > |t|) * 2 = I_{df/(df+t^2)}(df/2, 1/2) (TOMS 708 bratio on the log scale); R's pt()
# switches to a normal approximation for df > 4e5, so it is recorded separately as 'r_pt' and not used as reference
logp_two <- function(stat, df) if (is.infinite(df)) log(2) + pnorm(-abs(stat), log.p = TRUE) else
  pbeta(df / (df + stat^2), df / 2, 0.5, log.p = TRUE)
logp_one <- function(stat, df, upper) {   # P(T > stat) when upper, else P(T < stat)
  s <- if (upper) stat else -stat
  if (is.infinite(df)) return(pnorm(s, lower.tail = FALSE, log.p = TRUE))
  if (s >= 0) log(0.5) + pbeta(df / (df + s^2), df / 2, 0.5, log.p = TRUE) else
    log1p(-0.5 * pbeta(df / (df + s^2), df / 2, 0.5))
}
crit <- function(df, level = 0.95) if (is.infinite(df)) qnorm(1 - (1 - level) / 2) else qt(1 - (1 - level) / 2, df)

scalar_keys <- function(id, Q, U, dfcom, null = 0, alternative = "two.sided", src = "mice::pool.scalar") {
  p <- mice::pool.scalar(Q, U, dfcom = dfcom)
  m <- length(Q); lam <- (1 + 1 / m) * p$b / p$t
  add(id, "m", m, src); add(id, "qbar", p$qbar, src); add(id, "ubar", p$ubar, src); add(id, "b", p$b, src)
  add(id, "t", p$t, src); add(id, "riv", p$r, src); add(id, "lambda", lam, "formula (1+1/m)b/t on mice values")
  add(id, "df", p$df, src); add(id, "fmi", p$fmi, src)
  se <- sqrt(p$t); stat <- (p$qbar - null) / se; cr <- crit(p$df)
  add(id, "se", se, "sqrt(t)"); add(id, "stat", stat, "(qbar - null)/se")
  add(id, "ci_low", p$qbar - cr * se, "qt/qnorm"); add(id, "ci_high", p$qbar + cr * se, "qt/qnorm")
  lp <- switch(alternative, two.sided = logp_two(stat, p$df), greater = logp_one(stat, p$df, TRUE),
               less = logp_one(stat, p$df, FALSE))
  add(id, "logp", lp, "pbeta/pnorm log.p"); add(id, "p", exp(lp), "exp(logp)")
  if (is.finite(p$df) && alternative == "two.sided")
    add(id, "logp_r_pt", log(2) + pt(-abs(stat), p$df, log.p = TRUE), "r_pt (disclosure only)")
  invisible(p)
}

# ---------------------------------------------------------------- scalar cases
for (cs in cases$scalar) {
  Q <- nums(cs$Q); U <- nums(cs$U); dfcom <- num(cs$dfcom)
  null <- if (is.null(cs$null)) 0 else num(cs$null); alt <- if (is.null(cs$alternative)) "two.sided" else cs$alternative
  if (cs$status == "ok") {
    scalar_keys(cs$id, Q, U, dfcom, null, alt)
  } else {   # disclosure: what the native function does with the adverse input (not an expected value)
    r <- tryCatch({ p <- mice::pool.scalar(Q, U, dfcom = dfcom); paste0("no error; qbar=", format(p$qbar), " t=",
      format(p$t), " df=", format(p$df), " fmi=", format(p$fmi)) }, error = function(e) paste("error:", conditionMessage(e)),
      warning = function(w) paste("warning:", conditionMessage(w)))
    rows[[length(rows) + 1L]] <- data.frame(case = cs$id, key = "native_behavior", value = r, source = "mice::pool.scalar",
                                            stringsAsFactors = FALSE)
  }
}

# ---------------------------------------------------------------- PF043 fits (inherited fixed completions)
cpl <- read.csv(file.path(fx, "inputs", "PF043_Fixed_Completions.csv"))
fits <- lapply(1:5, function(i) lm(y ~ x + group, data = cpl[cpl$imputation == i, ]))
fits0 <- lapply(1:5, function(i) lm(y ~ 1, data = cpl[cpl$imputation == i, ]))
pf043 <- list(terms = names(coef(fits[[1]])), Q = lapply(fits, function(f) unname(coef(f))),
              U = lapply(fits, function(f) unname(vcov(f))), df_residual = fits[[1]]$df.residual)
writeLines(toJSON(pf043, digits = I(17), auto_unbox = TRUE), file.path(fx, "pf043_fits.json"))

vec_case <- function(cs) {
  if (!is.null(cs$source) && cs$source == "PF043") {
    terms <- pf043$terms; Q <- do.call(rbind, pf043$Q); U <- simplify2array(pf043$U)
  } else {
    terms <- unlist(cs$terms); Q <- do.call(rbind, lapply(cs$Q, nums))
    U <- simplify2array(lapply(cs$U, function(u) do.call(rbind, lapply(u, nums))))
  }
  if (is.null(dim(U))) U <- array(U, c(1, 1, length(U)))
  list(terms = terms, Q = Q, U = U)
}
for (cs in cases$vector) {
  if (cs$status != "ok") next
  v <- vec_case(cs); id <- cs$id; dfcom <- num(cs$dfcom); m <- nrow(v$Q); k <- ncol(v$Q)
  mc <- mitools::MIcombine(results = lapply(seq_len(m), function(i) v$Q[i, ]),
                           variances = lapply(seq_len(m), function(i) v$U[, , i]))
  if (!isTRUE(cs$d1_only)) {
    for (a in seq_len(k)) {
      scalar_keys(paste0(id, ".", v$terms[a]), v$Q[, a], v$U[a, a, ], dfcom)
      for (b in seq_len(k)) add(id, paste0("T[", v$terms[a], ",", v$terms[b], "]"), mc$variance[a, b], "mitools::MIcombine")
    }
    for (ct in cs$contrasts) {
      L <- nums(ct$L)
      scalar_keys(paste0(id, ".", ct$id), as.vector(v$Q %*% L),
                  vapply(seq_len(m), function(i) drop(t(L) %*% v$U[, , i] %*% L), numeric(1)), dfcom,
                  src = "mice::pool.scalar on L'Q_i, L'U_iL")
      add(paste0(id, ".", ct$id), "t_from_vector", drop(t(L) %*% mc$variance %*% L), "L' T L (mitools)")
    }
  }
  subsets <- c(list(v$terms), cs$d1_subsets)
  for (s in subsets) {
    s <- unlist(s); idx <- match(s, v$terms); lab <- paste0(id, ".D1[", paste(s, collapse = ","), "]")
    D <- tryCatch(mitml:::.D1(Qhat = t(v$Q[, idx, drop = FALSE]), Uhat = v$U[idx, idx, , drop = FALSE],
                              df.com = if (is.finite(dfcom)) dfcom else NULL), error = function(e) e)
    if (inherits(D, "error")) { add(lab, "native_error", NA, paste("mitml .D1 error:", conditionMessage(D))); next }
    add(lab, "F", D$F, "mitml:::.D1"); add(lab, "df1", D$k, "mitml:::.D1"); add(lab, "df2", D$v, "mitml:::.D1")
    add(lab, "riv", D$r, "mitml:::.D1")
    add(lab, "logp", pf(D$F, D$k, D$v, lower.tail = FALSE, log.p = TRUE), "pf log.p")
    add(lab, "p", pf(D$F, D$k, D$v, lower.tail = FALSE), "pf")
  }
}
# mice::D1 itself on the PF043 fits (fit0 = y ~ 1), the route a native user takes
for (dc in list(c("V04", 237), c("V05", NA))) {
  lab <- paste0(dc[1], ".D1[x,group]")
  r <- if (is.na(dc[2])) mice::D1(as.mira(fits), as.mira(fits0), dfcom = Inf) else
    mice::D1(as.mira(fits), as.mira(fits0), dfcom = as.numeric(dc[2]))
  add(lab, "F_mice_D1", r$result[1], "mice::D1 (mitml testModels)"); add(lab, "df2_mice_D1", r$result[3], "mice::D1")
}
# mice::pool on the PF043 lm fits (dfcom taken from the fits: 237) = the per-term scalar values of V04
pp <- mice::pool(as.mira(fits))$pooled
for (j in seq_len(nrow(pp))) for (kk in c("estimate", "ubar", "b", "t", "dfcom", "df", "riv", "lambda", "fmi"))
  add(paste0("V04.", pp$term[j]), paste0("mice_pool.", kk), pp[[kk]][j], "mice::pool(as.mira(lm fits))")

# ---------------------------------------------------------------- D2
for (cs in cases$d2) {
  d <- nums(cs$d); k <- num(cs$k)
  if (cs$status != "ok") {
    r <- tryCatch(paste(format(mice:::D2.chisq(d, k)), collapse = " "), error = function(e) paste("error:", conditionMessage(e)))
    rows[[length(rows) + 1L]] <- data.frame(case = cs$id, key = "native_behavior", value = r, source = "mice:::D2.chisq",
                                            stringsAsFactors = FALSE); next
  }
  r <- mice:::D2.chisq(d, k); ml <- mitml:::.D2(d, k)
  add(cs$id, "F", r[1, "F.value"], "mice:::D2.chisq"); add(cs$id, "df1", r[1, "df1"], "mice:::D2.chisq")
  add(cs$id, "df2", r[1, "df2"], "mice:::D2.chisq"); add(cs$id, "riv", r[1, "RIV"], "mice:::D2.chisq")
  add(cs$id, "p", r[1, "P(>F)"], "mice:::D2.chisq")
  add(cs$id, "logp", pf(r[1, "F.value"], k, r[1, "df2"], lower.tail = FALSE, log.p = TRUE), "pf log.p")
  add(cs$id, "F_untruncated", ml$F, "mitml:::.D2 (no truncation)")
}
out <- do.call(rbind, rows)
write.csv(out, file.path(fx, "expected_native.csv"), row.names = FALSE)
writeLines(c(capture.output(sessionInfo()), paste("mitml", packageVersion("mitml")),
             paste("mitools", packageVersion("mitools"))), file.path(fx, "logs", "oracle_mice_session.txt"))
cat("rows:", nrow(out), "\n")
# disclosure: the pinned df / pooling source (no small-lambda floor in barnard.rubin 3.20.0)
writeLines(c(deparse(mice:::barnard.rubin), "", deparse(mice::pool.scalar), "", deparse(mice:::D2.chisq)),
           file.path(fx, "logs", "mice_3.20.0_pooling_source.txt"))
