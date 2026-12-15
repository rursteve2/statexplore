# PF117 addendum (append-only, 2026-12-15): native nlme fits of the RESTRICTED stacked random part (README addendum),
# written independently of the app's scripts. Run: Rscript reference_addendum.R <fixture dir> -> reference_addendum_r.json
args <- commandArgs(trailingOnly = TRUE)
dir <- if (length(args)) args[1] else "."
.libPaths(c("E:/sx_v16_med/r/library", .libPaths()))
suppressPackageStartupMessages({ library(nlme); library(jsonlite) })
rd <- function(f) read.csv(file.path(dir, f))
wb <- function(v, g) { cm <- ave(v, g); list(w = v - cm, b = cm - mean(tapply(v, g, mean))) }
ctl <- lmeControl(msMaxIter = 500L, msMaxEval = 2000L, maxIter = 500L)
R <- list()
d <- rd("med111_rs.csv"); g <- factor(d$cluster); n <- nrow(d)
X <- wb(d$x, g); M <- wb(d$m, g)
st <- data.frame(z = c(d$m, d$y), dv = factor(rep(c("M", "Y"), each = n)), cl = factor(rep(d$cluster, 2)))
st$im <- rep(c(1, 0), each = n); st$iy <- 1 - st$im
st$a_w <- st$im * rep(X$w, 2); st$a_b <- st$im * rep(X$b, 2)
st$b_w <- st$iy * rep(M$w, 2); st$b_b <- st$iy * rep(M$b, 2); st$c_w <- st$iy * rep(X$w, 2); st$c_b <- st$iy * rep(X$b, 2)
f <- lme(z ~ 0 + im + a_w + a_b + iy + b_w + b_b + c_w + c_b,
         random = list(cl = pdBlocked(list(pdSymm(~ 0 + a_w + b_w), pdDiag(~ 0 + im + iy)))),
         weights = varIdent(form = ~ 1 | dv), data = st, method = "REML", control = ctl)
G <- as.matrix(getVarCov(f))
R$med111_rs <- list(names = I(names(fixef(f))), beta = I(unname(fixef(f))), se = I(unname(sqrt(diag(vcov(f))))),
                    G = I(as.vector(G)), Gnames = I(rownames(G)), logLik = as.numeric(logLik(f)),
                    sigma_ab = G["a_w", "b_w"], E_ab = fixef(f)[["a_w"]] * fixef(f)[["b_w"]] + G["a_w", "b_w"],
                    apvar_pars = I(unname(attr(f$apVar, "Pars"))), apvar = I(as.vector(f$apVar)))
for (nm in c("med111_opp", "med211")) {
  d <- rd(paste0(nm, ".csv")); g <- factor(d$cluster); n <- nrow(d)
  M <- wb(d$m, g)
  st <- data.frame(z = c(d$m, d$y), dv = factor(rep(c("M", "Y"), each = n)), cl = factor(rep(d$cluster, 2)))
  st$im <- rep(c(1, 0), each = n); st$iy <- 1 - st$im
  if (nm == "med111_opp") {
    X <- wb(d$x, g)
    st$a_w <- st$im * rep(X$w, 2); st$a_b <- st$im * rep(X$b, 2)
    st$b_w <- st$iy * rep(M$w, 2); st$b_b <- st$iy * rep(M$b, 2); st$c_w <- st$iy * rep(X$w, 2); st$c_b <- st$iy * rep(X$b, 2)
    fx <- z ~ 0 + im + a_w + a_b + iy + b_w + b_b + c_w + c_b
  } else {
    st$a <- st$im * rep(d$x, 2); st$b_w <- st$iy * rep(M$w, 2); st$b_b <- st$iy * rep(M$b, 2); st$c <- st$iy * rep(d$x, 2)
    fx <- z ~ 0 + im + a + iy + b_w + b_b + c
  }
  f <- lme(fx, random = list(cl = pdDiag(~ 0 + im + iy)), weights = varIdent(form = ~ 1 | dv), data = st,
           method = "REML", control = ctl)
  R[[nm]] <- list(names = I(names(fixef(f))), beta = I(unname(fixef(f))), se = I(unname(sqrt(diag(vcov(f))))),
                  logLik = as.numeric(logLik(f)))
}
writeLines(toJSON(R, digits = I(17), auto_unbox = TRUE), file.path(dir, "reference_addendum_r.json"))
