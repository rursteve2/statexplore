# PF116 native references (written independently of the application's R builders). Two engines where possible:
#   mmrm (cs, ar1, ar1h, csh, toep, us, sp_exp) and nlme (gls corCompSymm, corAR1, corAR1 + varIdent,
#   corCompSymm + varIdent, corARMA(p = T - 1) = Toeplitz, corSymm + varIdent = US, varIdent, corCAR1; lme RI + corAR1 /
#   corCAR1), nlme::nlme SSasymp / SSlogis with a random asymptote.
# Usage: Rscript reference.R <fixture dir>   -> reference_r.json
args <- commandArgs(trailingOnly = TRUE)
dir <- if (length(args)) args[1] else "."
suppressPackageStartupMessages({ library(nlme); library(mmrm) })
bal <- read.csv(file.path(dir, "balanced.csv"), stringsAsFactors = FALSE)
irr <- read.csv(file.path(dir, "irregular.csv"), stringsAsFactors = FALSE)
prep <- function(d, tcol) {
  d$t <- d[[tcol]]; lev <- sort(unique(d$t))
  d$visit <- factor(match(d$t, lev), levels = seq_along(lev)); d$occ <- match(d$t, lev)
  d$subj <- factor(d$subj); d$arm <- factor(d$arm, levels = c("A", "B")); d
}
bal <- prep(bal, "week"); irr <- prep(irr, "time")
nm <- c("(Intercept)", "t", "armB", "armB:t")
mm_out <- function(fit, times) {
  ct <- summary(fit)$coefficients
  L1 <- list(c(0, 1, 0, 0), c(0, 1, 0, 1))
  cc <- list()
  for (p in 1:2) {
    r <- df_1d(fit, L1[[p]]); cc[[sprintf("slope.p%d.s1", p)]] <- list(estimate = r$est, se = r$se, df = r$df)
    for (x in times) {
      L <- c(1, x, p == 2, (p == 2) * x); r <- df_1d(fit, L)
      cc[[paste0("curve.p", p, ".t", format(x, nsmall = 1))]] <- list(estimate = r$est, se = r$se, df = r$df)
      if (p == 2) { r <- df_1d(fit, c(0, 0, 1, x))
        cc[[paste0("diff.p2.t", format(x, nsmall = 1))]] <- list(estimate = r$est, se = r$se, df = r$df) }
    }
  }
  list(engine = "mmrm", logLik = as.numeric(logLik(fit)), beta = as.list(setNames(ct[, 1], nm)),
       se = as.list(setNames(ct[, 2], nm)), df = as.list(setNames(ct[, 3], nm)), S = unname(as.matrix(VarCorr(fit))),
       AIC = AIC(fit), BIC = BIC(fit), contrasts = cc)
}
nl_out <- function(fit) {
  list(engine = "nlme", logLik = as.numeric(logLik(fit)), beta = as.list(setNames(as.numeric(coef(fit)), nm)),
       se = as.list(setNames(sqrt(diag(vcov(fit))), nm)), sigma2 = fit$sigma^2,
       AIC = AIC(fit), BIC = BIC(fit))
}
lme_out <- function(fit) {
  list(engine = "nlme-lme", logLik = as.numeric(logLik(fit)), beta = as.list(setNames(as.numeric(fixef(fit)), nm)),
       se = as.list(setNames(sqrt(diag(vcov(fit))), nm)), sigma2 = fit$sigma^2,
       G = as.numeric(getVarCov(fit)), phi = as.numeric(coef(fit$modelStruct$corStruct, unconstrained = FALSE)),
       AIC = AIC(fit), BIC = BIC(fit))
}
out <- list()
f0 <- y ~ t * arm
mmfit <- function(d, cov, reml, method = "Satterthwaite")
  mmrm(as.formula(paste("y ~ t * arm +", cov)), data = d, reml = reml, method = method)
for (cs in list(list("C1_cs_reml", "cs(visit | subj)", TRUE), list("C2_cs_ml", "cs(visit | subj)", FALSE),
                list("C3_ar1_reml", "ar1(visit | subj)", TRUE), list("C4_ar1h_reml", "ar1h(visit | subj)", TRUE),
                list("C5_csh_reml", "csh(visit | subj)", TRUE), list("C6_toep_reml", "toep(visit | subj)", TRUE),
                list("C7_us_reml", "us(visit | subj)", TRUE), list("C8_us_ml", "us(visit | subj)", FALSE))) {
  out[[cs[[1]]]] <- list(mmrm = mm_out(mmfit(bal, cs[[2]], cs[[3]]), c(0, 8)))
}
out$C12_us_reml_kr <- list(mmrm = mm_out(mmfit(bal, "us(visit | subj)", TRUE, "Kenward-Roger"), c(0, 8)))
kr <- mmfit(bal, "us(visit | subj)", TRUE, "Kenward-Roger")
out$C12_us_reml_kr$mmrm$se_adj <- as.list(setNames(sqrt(diag(kr$beta_vcov_adj)), nm))
# second engine (nlme gls / lme), independent of mmrm
T <- nlevels(bal$visit)
out$C1_cs_reml$nlme <- nl_out(gls(f0, bal, correlation = corCompSymm(form = ~ 1 | subj), method = "REML"))
out$C2_cs_ml$nlme <- nl_out(gls(f0, bal, correlation = corCompSymm(form = ~ 1 | subj), method = "ML"))
out$C3_ar1_reml$nlme <- nl_out(gls(f0, bal, correlation = corAR1(form = ~ occ | subj), method = "REML"))
out$C4_ar1h_reml$nlme <- nl_out(gls(f0, bal, correlation = corAR1(form = ~ occ | subj),
                                    weights = varIdent(form = ~ 1 | visit), method = "REML"))
out$C5_csh_reml$nlme <- nl_out(gls(f0, bal, correlation = corCompSymm(form = ~ 1 | subj),
                                   weights = varIdent(form = ~ 1 | visit), method = "REML"))
out$C6_toep_reml$nlme <- nl_out(gls(f0, bal, correlation = corARMA(form = ~ occ | subj, p = T - 1), method = "REML"))
out$C7_us_reml$nlme <- nl_out(gls(f0, bal, correlation = corSymm(form = ~ occ | subj),
                                  weights = varIdent(form = ~ 1 | visit), method = "REML"))
out$C8_us_ml$nlme <- nl_out(gls(f0, bal, correlation = corSymm(form = ~ occ | subj),
                                weights = varIdent(form = ~ 1 | visit), method = "ML"))
h <- gls(f0, bal, weights = varIdent(form = ~ 1 | visit), method = "REML")
out$C9_hetero_reml <- list(nlme = c(nl_out(h), list(ratios = as.list(coef(h$modelStruct$varStruct, unconstrained = FALSE, allCoef = TRUE)))))
out$C10_ri_ar1_reml <- list(nlme = lme_out(lme(f0, bal, random = ~ 1 | subj, correlation = corAR1(form = ~ occ | subj), method = "REML")))
out$C11_ri_ar1_ml <- list(nlme = lme_out(lme(f0, bal, random = ~ 1 | subj, correlation = corAR1(form = ~ occ | subj), method = "ML")))
out$C13_car1_reml <- list(mmrm = mm_out(mmfit(irr, "sp_exp(t | subj)", TRUE), c(0, 12)),
                          nlme = nl_out(gls(f0, irr, correlation = corCAR1(form = ~ t | subj), method = "REML")))
out$C15_car1_ml <- list(mmrm = mm_out(mmfit(irr, "sp_exp(t | subj)", FALSE), c(0, 12)),
                        nlme = nl_out(gls(f0, irr, correlation = corCAR1(form = ~ t | subj), method = "ML")))
out$C14_ri_car1_reml <- list(nlme = lme_out(lme(f0, irr, random = ~ 1 | subj, correlation = corCAR1(form = ~ t | subj), method = "REML")))
# nonlinear growth (nlme, random asymptote)
as <- read.csv(file.path(dir, "asymp.csv")); lg <- read.csv(file.path(dir, "logis.csv"))
as$plant <- factor(as$plant); lg$unit <- factor(lg$unit)
nlout <- function(fit) list(logLik = as.numeric(logLik(fit)), beta = as.list(fixef(fit)), se = as.list(sqrt(diag(vcov(fit)))),
  sigma2 = fit$sigma^2, sigma2_asym = as.numeric(pdMatrix(fit$modelStruct$reStruct[[1]])) * fit$sigma^2)
s1 <- getInitial(height ~ SSasymp(day, Asym, R0, lrc), data = as)
out$N1_asymp_ml <- list(nlme = nlout(nlme(height ~ SSasymp(day, Asym, R0, lrc), data = as, fixed = Asym + R0 + lrc ~ 1,
                                          random = Asym ~ 1 | plant, start = s1, method = "ML")))
out$N3_asymp_reml <- list(nlme = nlout(nlme(height ~ SSasymp(day, Asym, R0, lrc), data = as, fixed = Asym + R0 + lrc ~ 1,
                                            random = Asym ~ 1 | plant, start = s1, method = "REML")))
s2 <- getInitial(size ~ SSlogis(day, Asym, xmid, scal), data = lg)
out$N2_logis_ml <- list(nlme = nlout(nlme(size ~ SSlogis(day, Asym, xmid, scal), data = lg, fixed = Asym + xmid + scal ~ 1,
                                          random = Asym ~ 1 | unit, start = s2, method = "ML")))
# the application's convergence control (tight, with the recorded PNLS fallback)
ctl <- function(p) nlmeControl(tolerance = 1e-8, pnlsTol = p, msTol = 1e-10, maxIter = 500, pnlsMaxIter = 100, msMaxIter = 500)
tight <- function(expr_fun) tryCatch(expr_fun(1e-8), error = function(e) expr_fun(1e-4))
out$N1_asymp_ml$nlme_tight <- nlout(tight(function(p) nlme(height ~ SSasymp(day, Asym, R0, lrc), data = as,
  fixed = Asym + R0 + lrc ~ 1, random = Asym ~ 1 | plant, start = s1, method = "ML", control = ctl(p))))
out$N2_logis_ml$nlme_tight <- nlout(tight(function(p) nlme(size ~ SSlogis(day, Asym, xmid, scal), data = lg,
  fixed = Asym + xmid + scal ~ 1, random = Asym ~ 1 | unit, start = s2, method = "ML", control = ctl(p))))
out$versions <- list(R = R.version.string, nlme = as.character(packageVersion("nlme")),
                     mmrm = as.character(packageVersion("mmrm")))
jsonlite::write_json(out, file.path(dir, "reference_r.json"), auto_unbox = TRUE, digits = I(17), pretty = TRUE)
