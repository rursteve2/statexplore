# PF114 native references (separate R session; written independently of the StatExplore R generators).
# Rscript reference.R <fixture dir> <out json> <oracle library>
# lme4 / GLMMadaptive / ordinal from the bundled libraries; glmmTMB (an independent Laplace implementation with the
# exact Hessian) from the ORACLE library only, placed first.
args <- commandArgs(TRUE); dir <- args[1]; out <- args[2]
.libPaths(c(args[3], .libPaths()))
rd <- function(f) { d <- utils::read.csv(file.path(dir, paste0(f, ".csv"))); d$g <- factor(d$g); d }
ll <- function(m) as.numeric(stats::logLik(m))
sf <- function(e) tryCatch(e, error = function(err) err)  # a failed native fit is recorded, not dropped
res <- list()
d <- rd("pois_ri")
res$pois_ri_laplace <- sf(lme4::glmer(y ~ x + (1 | g) + offset(log(e)), data = d, family = poisson))
res$pois_ri_aghq <- sf(lme4::glmer(y ~ x + (1 | g) + offset(log(e)), data = d, family = poisson, nAGQ = 15))
res$pois_ri_tmb <- sf(glmmTMB::glmmTMB(y ~ x + (1 | g) + offset(log(e)), data = d, family = poisson))
d <- rd("nb2_ri")
res$nb2_ri_laplace <- sf(lme4::glmer.nb(y ~ x + (1 | g) + offset(log(e)), data = d))
res$nb2_ri_aghq <- sf(GLMMadaptive::mixed_model(y ~ x + offset(log(e)), random = ~ 1 | g, data = d,
                      family = GLMMadaptive::negative.binomial(), nAGQ = 15))
res$nb2_ri_tmb <- sf(glmmTMB::glmmTMB(y ~ x + (1 | g) + offset(log(e)), data = d, family = glmmTMB::nbinom2))
d <- rd("gamma_ri")
res$gamma_ri_laplace <- sf(lme4::glmer(y ~ x + (1 | g), data = d, family = Gamma(link = "log")))
res$gamma_ri_aghq <- sf(GLMMadaptive::mixed_model(y ~ x, random = ~ 1 | g, data = d, family = GLMMadaptive::Gamma.fam(),
                        nAGQ = 15))
res$gamma_ri_tmb <- sf(glmmTMB::glmmTMB(y ~ x + (1 | g), data = d, family = Gamma(link = "log")))
d <- rd("pois_rs")
res$pois_rs_laplace <- sf(lme4::glmer(y ~ x + (1 + x | g), data = d, family = poisson))
res$pois_rs_aghq <- sf(GLMMadaptive::mixed_model(y ~ x, random = ~ x | g, data = d, family = poisson(), nAGQ = 15))
d <- rd("nb2_rs")
res$nb2_rs_aghq <- sf(GLMMadaptive::mixed_model(y ~ x, random = ~ x | g, data = d,
                      family = GLMMadaptive::negative.binomial(), nAGQ = 15))
d <- rd("bin_probit")
res$bin_probit_laplace <- sf(lme4::glmer(y ~ x + (1 | g), data = d, family = binomial("probit")))
res$bin_probit_tmb <- sf(glmmTMB::glmmTMB(y ~ x + (1 | g), data = d, family = binomial("probit")))
d <- rd("bin_cloglog")
res$bin_cloglog_laplace <- sf(lme4::glmer(y ~ x + (1 | g), data = d, family = binomial("cloglog")))
res$bin_cloglog_tmb <- sf(glmmTMB::glmmTMB(y ~ x + (1 | g), data = d, family = binomial("cloglog")))
d <- rd("bin_trials")
res$bin_trials_laplace <- sf(lme4::glmer(cbind(k, n - k) ~ x + (1 | g), data = d, family = binomial))
res$bin_trials_aghq <- sf(lme4::glmer(cbind(k, n - k) ~ x + (1 | g), data = d, family = binomial, nAGQ = 15))
d <- rd("bin_rs")
res$bin_rs_laplace <- sf(lme4::glmer(y ~ x + (1 + x | g), data = d, family = binomial))
d <- rd("ordinal"); d$y <- factor(d$y, ordered = TRUE)
res$ord_logit_rs_laplace <- sf(ordinal::clmm(y ~ x + (1 + x | g), data = d, link = "logit"))
res$ord_probit_aghq <- sf(ordinal::clmm(y ~ x + (1 | g), data = d, link = "probit", nAGQ = 15))
out_l <- lapply(res, function(m) {
  if (inherits(m, "error")) return(list(error = conditionMessage(m)))
  b <- if (inherits(m, "glmmTMB")) glmmTMB::fixef(m)$cond else if (inherits(m, "MixMod")) GLMMadaptive::fixef(m) else
    if (inherits(m, "clmm")) m$beta else lme4::fixef(m)
  list(logLik = ll(m), beta = as.list(b), class = class(m)[1])
})
out_l$versions <- list(R = R.version.string, lme4 = as.character(packageVersion("lme4")),
  GLMMadaptive = as.character(packageVersion("GLMMadaptive")), ordinal = as.character(packageVersion("ordinal")),
  glmmTMB = as.character(packageVersion("glmmTMB")))
writeLines(jsonlite::toJSON(out_l, auto_unbox = TRUE, digits = I(17), na = "null"), out)
