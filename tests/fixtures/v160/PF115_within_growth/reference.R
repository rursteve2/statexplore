# PF115 native reference (written independently of the application's R builders): lme4 / lmerTest fits of every
# case, Satterthwaite df (lmerTest), explicit contrasts via lmerTest::contest1D with L built here from model.matrix on
# new data (derivatives: closed form for polynomial / hinge terms, central differences of the basis for splines).
# Usage: Rscript reference.R <fixture dir>   -> reference_r.json
args <- commandArgs(trailingOnly = TRUE)
dir <- if (length(args)) args[1] else "."
suppressPackageStartupMessages({ library(lme4); library(lmerTest) })

wb <- read.csv(file.path(dir, "wb.csv"), stringsAsFactors = FALSE)
gr <- read.csv(file.path(dir, "growth.csv"), stringsAsFactors = FALSE)

wb_data <- function(elig_max = NULL, between = "mean") {
  d <- wb
  elig <- !is.na(d$x) & (if (is.null(elig_max)) TRUE else d$visit <= elig_max)
  mu <- tapply(d$x[elig], d$pid[elig], mean)
  d$xb <- ifelse(elig, mu[d$pid], NA)
  d$xw <- ifelse(elig, d$x - d$xb, NA)
  if (between == "grand") d$xb <- d$xb - mean(mu)
  d[!is.na(d$y) & !is.na(d$xw), ]
}
out <- list()
con <- function(fit, L, ddf = "Satterthwaite") {
  r <- lmerTest::contest1D(fit, L, ddf = ddf)
  list(estimate = r$Estimate, se = r[["Std. Error"]], df = r$df)
}
summ <- function(fit, names) {
  ct <- summary(fit, ddf = "Satterthwaite")$coefficients
  vc <- as.data.frame(VarCorr(fit))
  list(n = nobs(fit), logLik = as.numeric(logLik(fit)), beta = as.list(setNames(ct[, 1], names)),
       se = as.list(setNames(ct[, 2], names)), df = as.list(setNames(ct[, 3], names)),
       sigma2 = sigma(fit)^2, vcov_re = vc$vcov)
}
wb_case <- function(reml = TRUE, param = "wb", elig_max = NULL, between = "mean", rs = FALSE) {
  d <- wb_data(elig_max, between)
  f <- if (param == "wb") y ~ xw + xb + z else y ~ x + xb + z
  f <- update(f, if (rs) . ~ . + (1 + xw | pid) else . ~ . + (1 | pid))
  fit <- lmerTest::lmer(f, data = d, REML = reml)
  e <- summ(fit, c("(Intercept)", if (param == "wb") "xw" else "x", "xb", "z"))
  w <- c(0, 1, 0, 0); b <- c(0, 0, 1, 0)
  L <- if (param == "wb") list(within = w, between = b, contextual = b - w) else
    list(within = w, between = w + b, contextual = b)
  e$contrasts <- lapply(setNames(L, paste0("wb1.", names(L))), function(l) con(fit, l))
  e
}
out$W1_wb_reml <- wb_case()
out$W2_wb_ml <- wb_case(reml = FALSE)
out$W3_mundlak_reml <- wb_case(param = "mundlak")
out$W4_wb_elig_reml <- wb_case(elig_max = 6)
out$W5_wb_grand_person_reml <- wb_case(between = "grand")
out$W6_wb_rs_reml <- wb_case(rs = TRUE)
# binary within-between GLMM (Laplace) - native only
d <- wb_data()
gfit <- lme4::glmer(ybin ~ xw + xb + z + (1 | pid), data = d, family = binomial)
gb <- fixef(gfit); gV <- as.matrix(vcov(gfit))
cw <- c(0, -1, 1, 0)
out$W7_wb_glmm <- list(n = nobs(gfit), logLik = as.numeric(logLik(gfit)), beta = as.list(gb),
  se = as.list(sqrt(diag(gV))), contextual = list(estimate = sum(cw * gb), se = sqrt(as.numeric(t(cw) %*% gV %*% cw))))

growth_case <- function(form, knots = numeric(0), by = FALSE, rand = "ri", reml = TRUE, times = numeric(0),
                        deriv = NULL, degree = 3) {
  d <- gr; lo <- min(d$week); hi <- max(d$week)
  origin <- if (form == "quadratic") signif(mean(d$week), 6) else 0
  bas <- function(t) {
    switch(form,
      linear = cbind(t1 = t - origin),
      quadratic = cbind(t1 = t - origin, t2 = (t - origin)^2),
      piecewise = { m <- cbind(t1 = t - origin); for (k in knots) m <- cbind(m, pmax(t - k, 0)); m },
      ns = splines::ns(t, knots = knots, Boundary.knots = c(lo, hi)),
      bs = splines::bs(t, knots = knots, degree = degree, Boundary.knots = c(lo, hi)))
  }
  Bm <- unclass(bas(d$week)); Bm <- matrix(as.numeric(Bm), nrow(d))
  colnames(Bm) <- paste0("b", seq_len(ncol(Bm)))
  dd <- cbind(d, Bm)
  bt <- paste(colnames(Bm), collapse = " + ")
  rhs <- if (by) paste0("(", bt, ") * arm") else bt
  re <- if (rand == "rs") paste0("(1 + I(week - ", origin, ") | sid)") else "(1 | sid)"
  fit <- lmerTest::lmer(as.formula(paste("score ~", rhs, "+", re)), data = dd, REML = reml)
  e <- list(n = nobs(fit), logLik = as.numeric(logLik(fit)), beta = as.list(fixef(fit)), sigma2 = sigma(fit)^2,
            df = as.list(summary(fit)$coefficients[, "df"]), se = as.list(summary(fit)$coefficients[, 2]))
  xrow <- function(t, arm, dB = NULL) {
    B <- if (is.null(dB)) matrix(as.numeric(unclass(bas(t))), 1) else dB
    nd <- data.frame(score = 0, sid = "x", arm = factor(arm, levels = c("A", "B")))
    for (j in seq_len(ncol(B))) nd[[paste0("b", j)]] <- B[1, j]
    X <- model.matrix(as.formula(paste("~", rhs)), nd)
    if (!is.null(dB)) X[, "(Intercept)"] <- 0
    if (!is.null(dB) && by) X[, "armB"] <- 0
    X[1, names(fixef(fit))]
  }
  dbas <- function(t, side = "right") {
    if (form == "piecewise") return(matrix(c(1, sapply(knots, function(k) if (side == "right") t >= k else t > k)), 1))
    if (form == "linear") return(matrix(1, 1, 1))
    if (form == "quadratic") return(matrix(c(1, 2 * (t - origin)), 1))
    h <- 1e-5; a <- max(lo, t - h); b <- min(hi, t + h)
    (matrix(as.numeric(unclass(bas(b))), 1) - matrix(as.numeric(unclass(bas(a))), 1)) / (b - a)
  }
  profiles <- if (by) c("A", "B") else "A"
  cc <- list()
  key <- function(x) { s <- format(x, nsmall = 1); s }
  for (pi in seq_along(profiles)) {
    arm <- profiles[pi]
    if (form %in% c("linear", "piecewise")) {
      cuts <- c(lo, knots, hi)
      for (s in seq_len(length(cuts) - 1)) {
        mid <- (cuts[s] + cuts[s + 1]) / 2
        cc[[sprintf("slope.p%d.s%d", pi, s)]] <- con(fit, xrow(mid, arm, dbas(mid)))
      }
      for (ki in seq_along(knots)) cc[[sprintf("knot.p%d.k%d", pi, ki)]] <-
        con(fit, xrow(knots[ki], arm, dbas(knots[ki], "right")) - xrow(knots[ki], arm, dbas(knots[ki], "left")))
    }
    dts <- if (!is.null(deriv)) deriv else c(if (!(form %in% c("linear", "piecewise")) && origin >= lo && origin <= hi) origin,
                                             if (!(form %in% c("linear", "piecewise"))) times)
    dts <- unique(as.numeric(dts))
    for (x in dts) {
      atk <- form == "piecewise" && x %in% knots
      for (side in if (atk) c("left", "right") else "right")
        cc[[paste0("deriv.p", pi, ".t", key(x), if (atk) paste0(".", side) else "")]] <- con(fit, xrow(x, arm, dbas(x, side)))
    }
    for (x in unique(as.numeric(times))) {
      cc[[paste0("curve.p", pi, ".t", key(x))]] <- con(fit, xrow(x, arm))
      if (pi > 1) cc[[paste0("diff.p", pi, ".t", key(x))]] <- con(fit, xrow(x, arm) - xrow(x, profiles[1]))
    }
  }
  e$contrasts <- cc
  e
}
out$G1_linear_rs_reml <- growth_case("linear", by = TRUE, rand = "rs", times = c(0, 2, 5, 10))
out$G2_quadratic_ri_ml <- growth_case("quadratic", reml = FALSE, times = c(1, 5, 9))
out$G3_piecewise1_rs_reml <- growth_case("piecewise", knots = 4, rand = "rs", times = c(0, 4, 8), deriv = c(4, 6))
out$G4_piecewise2_by_ri_reml <- growth_case("piecewise", knots = c(3, 6.5), by = TRUE, times = c(2, 8))
out$G5_ns_ri_reml <- growth_case("ns", knots = c(3, 6.5), times = c(1, 5, 9))
out$G6_bs_ri_ml <- growth_case("bs", knots = 5, reml = FALSE, times = c(2, 7))
out$G7_linear_by_ri_reml <- growth_case("linear", by = TRUE, times = c(0, 10))
out$versions <- list(R = R.version.string, lme4 = as.character(packageVersion("lme4")),
                     lmerTest = as.character(packageVersion("lmerTest")))
jsonlite::write_json(out, file.path(dir, "reference_r.json"), auto_unbox = TRUE, digits = I(17), pretty = TRUE)
