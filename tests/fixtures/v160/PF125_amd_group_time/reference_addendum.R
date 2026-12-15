# PF125 addendum (append-only, disclosed in README): the V01 count roster refitted natively with the PIRLS tolerance
# that the structured route declares (glmerControl(tolPwrss = 1e-12), mixed_struct.GLMER_CONTROL; lme4's default
# 1e-7 stops the Laplace optimisation short: the first comparison found the application's NB2 log-likelihood 7.5e-6
# ABOVE the default-tolerance native value). Same model formulas as reference.R; optimizer = package default.
args <- commandArgs(trailingOnly = TRUE)
here <- if (length(args)) args[1] else "."
suppressPackageStartupMessages({ library(lme4); library(jsonlite) })
cn <- read.csv(file.path(here, "long_count.csv")); cn$trt <- factor(cn$trt); cn$subj <- factor(cn$subj)
ctl <- glmerControl(tolPwrss = 1e-12)
ck <- list(
  poisson_ri = glmer(count ~ trt + time + (1 | subj), data = cn, family = poisson, control = ctl),
  poisson_rs = glmer(count ~ trt + time + (1 + time | subj), data = cn, family = poisson, control = ctl),
  nb2_ri = glmer.nb(count ~ trt + time + (1 | subj), data = cn, control = ctl),
  nb2_rs = glmer.nb(count ~ trt + time + (1 + time | subj), data = cn, control = ctl))
out <- list(count_ranking_tight = lapply(ck, function(m) list(logLik = as.numeric(logLik(m)),
                                                              df = attr(logLik(m), "df"), AIC = AIC(m), BIC = BIC(m))))
writeLines(toJSON(out, digits = I(17), auto_unbox = TRUE, pretty = TRUE), file.path(here, "reference_addendum_r.json"))
