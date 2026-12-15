# PF117 native reference (separate R session; written independently of the app's generated scripts).
# Run: Rscript reference.R <fixture dir>   -> reference_r.json
# Libraries: baseline app library (lme4, lmerTest, jsonlite) + R's nlme; lavaan from the oracle library (placed first)
# only for the 2-2-1 cross-check (two-level SEM, ML) against lme4 ML.
args <- commandArgs(trailingOnly = TRUE)
dir <- if (length(args)) args[1] else "."
.libPaths(c("E:/sx_v160_work/rlib_oracle", "E:/sx_v16_med/r/library", "E:/sx_v16_med/r/library_v160", .libPaths()))
suppressPackageStartupMessages({ library(lme4); library(lmerTest); library(nlme); library(jsonlite) })
rd <- function(f) read.csv(file.path(dir, f))
wb <- function(v, g) { cm <- ave(v, g); list(w = v - cm, b = cm - mean(tapply(v, g, mean))) }
co <- function(f) { s <- summary(f)$coefficients; list(names = I(rownames(s)), beta = I(unname(s[, 1])),
  se = I(unname(s[, 2])), df = I(unname(s[, "df"]))) }
R <- list()

d <- rd("med111_opp.csv"); g <- factor(d$cluster)
X <- wb(d$x, g); M <- wb(d$m, g)
d$xw <- X$w; d$xb <- X$b; d$mw <- M$w; d$mb <- M$b
fm <- lmerTest::lmer(m ~ xw + xb + (1 | cluster), data = d, REML = TRUE)
fy <- lmerTest::lmer(y ~ mw + mb + xw + xb + (1 | cluster), data = d, REML = TRUE)
R$med111_opp <- list(M = co(fm), Y = co(fy), ind_within = fixef(fm)[["xw"]] * fixef(fy)[["mw"]],
                     ind_between = fixef(fm)[["xb"]] * fixef(fy)[["mb"]])
n <- nrow(d)
st <- data.frame(z = c(d$m, d$y), dv = factor(rep(c("M", "Y"), each = n)), cl = factor(rep(d$cluster, 2)))
st$im <- rep(c(1, 0), each = n); st$iy <- 1 - st$im
st$a_w <- st$im * rep(d$xw, 2); st$a_b <- st$im * rep(d$xb, 2)
st$b_w <- st$iy * rep(d$mw, 2); st$b_b <- st$iy * rep(d$mb, 2)
st$c_w <- st$iy * rep(d$xw, 2); st$c_b <- st$iy * rep(d$xb, 2)
fs <- lme(z ~ 0 + im + a_w + a_b + iy + b_w + b_b + c_w + c_b, random = ~ 0 + im + iy | cl,
          weights = varIdent(form = ~ 1 | dv), data = st, method = "REML")
R$med111_opp$stacked <- list(names = I(names(fixef(fs))), beta = I(unname(fixef(fs))),
                             se = I(unname(sqrt(diag(vcov(fs))))), logLik = as.numeric(logLik(fs)),
                             G = I(as.vector(getVarCov(fs))))

d <- rd("med111_rs.csv"); g <- factor(d$cluster)
X <- wb(d$x, g); M <- wb(d$m, g)
n <- nrow(d)
st <- data.frame(z = c(d$m, d$y), dv = factor(rep(c("M", "Y"), each = n)), cl = factor(rep(d$cluster, 2)))
st$im <- rep(c(1, 0), each = n); st$iy <- 1 - st$im
st$a_w <- st$im * rep(X$w, 2); st$a_b <- st$im * rep(X$b, 2)
st$b_w <- st$iy * rep(M$w, 2); st$b_b <- st$iy * rep(M$b, 2)
st$c_w <- st$iy * rep(X$w, 2); st$c_b <- st$iy * rep(X$b, 2)
fr <- lme(z ~ 0 + im + a_w + a_b + iy + b_w + b_b + c_w + c_b, random = ~ 0 + im + iy + a_w + b_w | cl,
          weights = varIdent(form = ~ 1 | dv), data = st, method = "REML")
G <- getVarCov(fr)
R$med111_rs <- list(names = I(names(fixef(fr))), beta = I(unname(fixef(fr))), se = I(unname(sqrt(diag(vcov(fr))))),
                    G = I(as.vector(G)), logLik = as.numeric(logLik(fr)), sigma_ab = G[3, 4],
                    E_ab = fixef(fr)[["a_w"]] * fixef(fr)[["b_w"]] + G[3, 4],
                    apvar_pars = I(unname(attr(fr$apVar, "Pars"))), apvar = I(as.vector(fr$apVar)))

d <- rd("med211.csv"); g <- factor(d$cluster)
M <- wb(d$m, g); d$mw <- M$w; d$mb <- M$b
fm <- lmerTest::lmer(m ~ x + (1 | cluster), data = d, REML = TRUE)
fy <- lmerTest::lmer(y ~ mw + mb + x + (1 | cluster), data = d, REML = TRUE)
R$med211 <- list(M = co(fm), Y = co(fy), ind_between = fixef(fm)[["x"]] * fixef(fy)[["mb"]])

for (nm in c("med221", "med221_ics")) {
  d <- rd(paste0(nm, ".csv"))
  cl <- do.call(rbind, lapply(split(d, d$cluster), function(s) data.frame(x = s$x[1], m = s$m[1], n = nrow(s))))
  ac <- lm(m ~ x, data = cl); ao <- lm(m ~ x, data = cl, weights = n)
  fy <- lmerTest::lmer(y ~ m + x + (1 | cluster), data = d, REML = TRUE)
  R[[nm]] <- list(a_cluster = I(unname(coef(ac))), a_cluster_se = I(unname(sqrt(diag(vcov(ac))))),
                  a_observation = I(unname(coef(ao))), a_observation_se = I(unname(sqrt(diag(vcov(ao))))), Y = co(fy))
  if (nm == "med221" && requireNamespace("lavaan", quietly = TRUE)) {
    # oracle-vs-oracle: two-level SEM (ML) vs lme4 ML + cluster-level OLS (ML variance) - same estimand
    mod <- "level: 1\n y ~~ y\nlevel: 2\n m ~ a*x\n y ~ b*m + x\n"
    fl <- lavaan::sem(mod, data = d, cluster = "cluster")
    pe <- lavaan::parameterEstimates(fl)
    fyml <- lme4::lmer(y ~ m + x + (1 | cluster), data = d, REML = FALSE)
    R$med221$lavaan <- list(a = pe$est[pe$label == "a"][1], b = pe$est[pe$label == "b"][1],
                            lmer_ml_b = fixef(fyml)[["m"]], ols_a = coef(ac)[["x"]],
                            version = as.character(packageVersion("lavaan")))
  }
}

d <- rd("modmed_first.csv"); g <- factor(d$cluster)
X <- wb(d$x, g); M <- wb(d$m, g); d$xw <- X$w; d$xb <- X$b; d$mw <- M$w; d$mb <- M$b; d$int <- d$xw * d$w
fm <- lmerTest::lmer(m ~ xw + xb + w + int + (1 | cluster), data = d, REML = TRUE)
fy <- lmerTest::lmer(y ~ mw + mb + xw + xb + (1 | cluster), data = d, REML = TRUE)
R$modmed_first <- list(M = co(fm), Y = co(fy), index = fixef(fm)[["int"]] * fixef(fy)[["mw"]])

d <- rd("modmed_second.csv"); g <- factor(d$cluster)
X <- wb(d$x, g); M <- wb(d$m, g); W <- wb(d$w, g)
d$xw <- X$w; d$xb <- X$b; d$mw <- M$w; d$mb <- M$b; d$ww <- W$w; d$wb <- W$b; d$int <- d$mw * d$ww
fm <- lmerTest::lmer(m ~ xw + xb + (1 | cluster), data = d, REML = TRUE)
fy <- lmerTest::lmer(y ~ mw + mb + xw + xb + ww + wb + int + (1 | cluster), data = d, REML = TRUE)
R$modmed_second <- list(M = co(fm), Y = co(fy), index = fixef(fm)[["xw"]] * fixef(fy)[["int"]])

d <- rd("mod_cross.csv")
f <- lmerTest::lmer(y ~ x * w + (1 + x | cluster), data = d, REML = TRUE)
Ls <- list(c(0, 1, 0, -1), c(0, 1, 0, 0), c(0, 1, 0, 1), c(0, 0, 0, 2))
ct <- lapply(Ls, function(L) lmerTest::contest1D(f, L, ddf = "Satterthwaite"))
R$mod_cross <- list(beta = I(unname(fixef(f))), cond = I(sapply(ct, function(x) x$Estimate)),
                    cond_se = I(sapply(ct, function(x) x$`Std. Error`)), cond_df = I(sapply(ct, function(x) x$df)))
d <- rd("mod_glmm.csv")
f <- lme4::glmer(y ~ x * w + (1 | cluster), data = d, family = binomial, control = glmerControl(tolPwrss = 1e-12))
b <- fixef(f); V <- as.matrix(vcov(f))
R$mod_glmm <- list(beta = I(unname(b)), names = I(names(b)), cond = I(sapply(c(-1, 0, 1), function(w) b[["x"]] + w * b[["x:w"]])),
                   cond_se = I(sapply(c(-1, 0, 1), function(w) { L <- c(0, 1, 0, w); sqrt(drop(t(L) %*% V %*% L)) })))
writeLines(toJSON(R, digits = I(17), auto_unbox = TRUE), file.path(dir, "reference_r.json"))
