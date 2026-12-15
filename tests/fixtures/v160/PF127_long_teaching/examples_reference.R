# PF127 (workstream F) worked-example references, written independently of the app's R builders (native lme4 /
# lmerTest / mmrm in a separate session, tighter optimiser settings than the app's defaults).
#   ex.L06 typing: errors ~ within + between speed + experience + (1 | typist), REML, Satterthwaite contrasts
#   ex.L07 hip mobility: piecewise linear growth, knot at week 4, (1 + week | patient), REML, Satterthwaite
#   ex.L08 blood pressure: month * arm with AR(1) residuals over the monthly visits (mmrm, REML, Satterthwaite)
# Usage: Rscript examples_reference.R <dir>  -> examples_expected.json
args <- commandArgs(trailingOnly = TRUE); dir <- if (length(args)) args[1] else "."
suppressPackageStartupMessages({ library(lme4); library(lmerTest); library(mmrm) })
rd <- function(f) read.csv(file.path(dir, "data", f), stringsAsFactors = FALSE)
ctl <- lmerControl(optimizer = "bobyqa", optCtrl = list(rhoend = 1e-12, maxfun = 1e6))
con <- function(fit, L) lmerTest::contest1D(fit, L, ddf = "Satterthwaite")
out <- list()
# ---- ex.L06
d <- rd("ds.typing_wb.csv")
d$xb <- ave(d$speed, d$typist); d$xw <- d$speed - d$xb
f6 <- lmerTest::lmer(errors ~ xw + xb + experience + (1 | typist), data = d, REML = TRUE, control = ctl)
w <- c(0, 1, 0, 0); b <- c(0, 0, 1, 0)
cw <- con(f6, w); cb <- con(f6, b); cc <- con(f6, b - w)
vc <- as.data.frame(VarCorr(f6))
out[["ex.L06"]] <- list(within = cw$Estimate, between = cb$Estimate, contextual = cc$Estimate,
  se_contextual = cc[["Std. Error"]], df_contextual = cc$df, b_experience = unname(fixef(f6)["experience"]),
  var_typist = vc$vcov[1], sigma2 = vc$vcov[2], loglik_reml = as.numeric(logLik(f6)))
# ---- ex.L07
d <- rd("ds.hip_mobility.csv")
d$h4 <- pmax(d$week - 4, 0)
f7 <- lmerTest::lmer(mobility ~ week + h4 + (1 + week | patient), data = d, REML = TRUE, control = ctl)
s1 <- con(f7, c(0, 1, 0)); s2 <- con(f7, c(0, 1, 1)); k1 <- con(f7, c(0, 0, 1)); c12 <- con(f7, c(1, 12, 8))
out[["ex.L07"]] <- list(slope_before = s1$Estimate, slope_after = s2$Estimate, change_at_knot = k1$Estimate,
  se_change = k1[["Std. Error"]], df_change = k1$df, mean_week12 = c12$Estimate, se_week12 = c12[["Std. Error"]],
  loglik_reml = as.numeric(logLik(f7)))
# ---- ex.L08
d <- rd("ds.bp_visits.csv")
d$visit <- factor(d$month, levels = sort(unique(d$month))); d$patient <- factor(d$patient)
d$arm <- factor(d$arm, levels = c("Placebo", "Treatment"))
f8 <- mmrm(sbp ~ month * arm + ar1(visit | patient), data = d, reml = TRUE,
           control = mmrm_control(method = "Satterthwaite", optimizer_control = list(factr = 1e3, pgtol = 0)))
ct <- summary(f8)$coefficients
S <- as.matrix(VarCorr(f8))
out[["ex.L08"]] <- list(b_month = ct["month", 1], b_month_treatment = ct["month:armTreatment", 1],
  se_month_treatment = ct["month:armTreatment", 2], df_month_treatment = ct["month:armTreatment", 3],
  sigma2 = S[1, 1], rho = S[1, 2] / S[1, 1], loglik_reml = as.numeric(logLik(f8)))
jsonlite::write_json(out, file.path(dir, "examples_expected.json"), auto_unbox = TRUE, digits = I(17), pretty = TRUE)
