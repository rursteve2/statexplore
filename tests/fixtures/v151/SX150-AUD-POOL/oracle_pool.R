# SX150-AUD-003 / -006 / -010 native oracle (v1.5.1, mcar workstream). Never the app.
# mice 3.20.0 pool.scalar / D2.chisq (app library, read only) and mitml 0.4-5 .D1 (reference library only: what
# mice::D1 delegates to). R's arithmetic gives Inf instead of an exception where a quantity overflows, and NaN where
# the mice / mitml expression divides 0 by 0; both are recorded as observed ("native_*" keys). p / CI references use
# stats::pt / qt (finite df) and pnorm / qnorm / pchisq (infinite df) at the df that R computes, or at the exact
# limit recorded by oracle_exact.py when R yields NaN (marked "limit_ref").
# Second part ("at_exact"): p / CI at the EXACT statistic and df of oracle_exact.py (run it first), so the reference
# p does not inherit a native NaN / wrong limit (mitml at v* = 2 and a^2 > 0 subnormal returns df2 = 4; true ~2).
# Usage: Rscript oracle_pool.R <this dir> <app r/library> <reference library>
args <- commandArgs(TRUE); stopifnot(length(args) == 3)
fx <- args[1]; .libPaths(c(args[3], args[2]))
options(digits = 17, warn = 1)
suppressPackageStartupMessages({ library(jsonlite); library(mice) })
cs <- fromJSON(file.path(fx, "cases.json"), simplifyVector = FALSE)
num <- function(x) if (is.null(x)) Inf else as.numeric(x)
out <- list(versions = list(R = R.version.string, mice = as.character(packageVersion("mice")),
                            mitml = as.character(packageVersion("mitml"))))
enc <- function(x) { x <- as.numeric(x); if (length(x) != 1) return(lapply(x, enc)); if (is.nan(x)) "NaN" else if (is.na(x)) "NA" else if (is.infinite(x)) (if (x > 0) "Inf" else "-Inf") else x }

# ---- scalar (mice::pool.scalar) ----
sc <- list()
for (c in cs$scalar) {
  Q <- unlist(c$Q); U <- unlist(c$U); dfc <- num(c$dfcom)
  r <- tryCatch(mice::pool.scalar(Q, U, dfcom = dfc), error = function(e) e)
  if (inherits(r, "error")) { sc[[c$id]] <- list(native_error = conditionMessage(r)); next }
  df <- r$df; se <- sqrt(r$t); stat <- r$qbar / se
  p <- if (is.finite(df)) 2 * pt(-abs(stat), df) else if (is.infinite(df)) 2 * pnorm(-abs(stat)) else NaN
  crit <- if (is.finite(df)) qt(0.975, df) else if (is.infinite(df)) qnorm(0.975) else NaN
  sc[[c$id]] <- list(qbar = enc(r$qbar), ubar = enc(r$ubar), b = enc(r$b), t = enc(r$t), df = enc(df), r = enc(r$r),
                     fmi = enc(r$fmi), lambda = enc((1 + 1 / length(Q)) * r$b / r$t), se = enc(se), stat = enc(stat),
                     p = enc(p), ci_low = enc(r$qbar - crit * se), ci_high = enc(r$qbar + crit * se),
                     normal_p = enc(2 * pnorm(-abs(stat))), normal_ci_half = enc(qnorm(0.975) * se))
}
out$scalar <- sc

# ---- D1 (mitml:::.D1), designs x dfcom x spread ----
mk <- function(k, m, spread, center, tiny = NULL) {
  Q <- matrix(0, k, m)
  for (i in 0:(m - 1)) for (j in 0:(k - 1)) {
    e <- (if (i %% 2 == 0) 1 else -1) * (j + 1)
    Q[j + 1, i + 1] <- if (is.null(tiny)) center[j + 1] + spread * e else tiny * (center[j + 1] + e)
  }
  U <- array(0, c(k, k, m)); for (i in 1:m) U[, , i] <- diag(k)
  list(Q = Q, U = U)
}
d1 <- list()
center <- unlist(cs$d1$center)
grid <- c(lapply(unlist(cs$d1$spread), function(s) list(s = s, tiny = NULL, lab = sprintf("spread=%g", s))),
          lapply(unlist(cs$d1$tiny_scale), function(s) list(s = 0, tiny = s, lab = sprintf("tiny=%g", s))))
for (des in cs$d1$designs) for (dfc in unlist(cs$d1$dfcom)) for (g in grid) {
  x <- mk(des$k, des$m, g$s, center, g$tiny)
  id <- sprintf("%s|dfcom=%g|%s", des$id, dfc, g$lab)
  D <- tryCatch(mitml:::.D1(Qhat = x$Q, Uhat = x$U, df.com = dfc), error = function(e) e)
  if (inherits(D, "error")) { d1[[id]] <- list(native_error = conditionMessage(D)); next }
  v <- as.numeric(D$v); Fv <- as.numeric(D$F)
  d1[[id]] <- list(F = enc(Fv), df1 = D$k, df2 = enc(v), riv = enc(D$r),
                   p = enc(if (is.na(v)) NaN else pf(Fv, D$k, v, lower.tail = FALSE)))
}
for (c in cs$d1_inf) {
  des <- Filter(function(d) d$id == c$design, cs$d1$designs)[[1]]
  x <- mk(des$k, des$m, 0, center, c$tiny_scale)
  D <- mitml:::.D1(Qhat = x$Q, Uhat = x$U, df.com = NULL)
  d1[[c$id]] <- list(F = enc(D$F), df1 = D$k, df2 = enc(D$v), riv = enc(D$r),
                     p = enc(pf(as.numeric(D$F), D$k, as.numeric(D$v), lower.tail = FALSE)),
                     p_chisq = enc(pchisq(D$k * as.numeric(D$F), D$k, lower.tail = FALSE)))
}
out$d1 <- d1

# ---- D2 (mice:::D2.chisq, mitml:::.D2) ----
d2 <- list()
for (c in cs$d2) {
  d <- unlist(c$d); k <- c$k
  r <- mice:::D2.chisq(d, k); ml <- mitml:::.D2(d, k)
  Fv <- r[1, "F.value"]; v <- r[1, "df2"]
  d2[[c$id]] <- list(F = enc(Fv), df1 = enc(r[1, "df1"]), df2 = enc(v), riv = enc(r[1, "RIV"]),
                     p = enc(r[1, "P(>F)"]), p_recomputed = enc(pf(max(Fv, 0), k, v, lower.tail = FALSE)),
                     p_chisq_limit = enc(pchisq(k * max(Fv, 0), k, lower.tail = FALSE)),
                     mitml_F = enc(ml$F), mitml_df2 = enc(ml$v))
}
out$d2 <- d2
# ---- at the exact df (oracle_exact.py) ----
ex <- fromJSON(file.path(fx, "expected_exact.json"), simplifyVector = FALSE)
dv <- function(x) if (is.list(x)) Inf else if (identical(x, "Inf")) Inf else as.numeric(x)
at <- list(scalar = list(), d1 = list(), d2 = list())
for (c in cs$scalar) {
  e <- ex$scalar[[c$id]]; df <- dv(e$df); se <- sqrt(as.numeric(e$t)); q <- as.numeric(e$qbar); st <- q / se
  crit <- if (is.finite(df)) qt(0.975, df) else qnorm(0.975)
  at$scalar[[c$id]] <- list(p = enc(if (is.finite(df)) 2 * pt(-abs(st), df) else 2 * pnorm(-abs(st))),
                            ci_low = enc(q - crit * se), ci_high = enc(q + crit * se), crit = enc(crit))
}
for (id in names(ex$d1)) {
  e <- ex$d1[[id]]; if (!isTRUE(e$df2_positive)) { at$d1[[id]] <- list(p = "undefined"); next }
  k <- if (grepl("^k1", id)) 1 else 2
  at$d1[[id]] <- list(p = enc(pf(as.numeric(e$F), k, dv(e$df2), lower.tail = FALSE)))
}
for (c in cs$d2) {
  e <- ex$d2[[c$id]]
  at$d2[[c$id]] <- list(p = enc(pf(as.numeric(e$F), c$k, dv(e$df2), lower.tail = FALSE)))
}
out$at_exact <- at
writeLines(toJSON(out, digits = I(17), auto_unbox = TRUE, pretty = TRUE), file.path(fx, "expected_native.json"))
cat("ok\n")
