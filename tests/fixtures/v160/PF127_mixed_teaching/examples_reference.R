# PF127 (v1.6.0, workstream E): INDEPENDENT native-R references for the structured mixed-model worked examples
# ex.L02 (Gaussian LMM, REML, Satterthwaite) and ex.L04 (Poisson GLMM with exposure offset, Laplace).
# Written from the model definitions with plain lme4 / lmerTest calls on the byte-pinned CSVs in data/ (not from
# StatExplore's generated scripts): explicit factor coding (reference = first level), explicit nesting
# (1 | ward) + (1 + week | ward:patient), offset(log(patient_days)) once. The optimum is driven tighter than the
# package defaults (bobyqa, rhoend 1e-12; PIRLS tolPwrss 1e-12), so the app (package-default optimizer) must agree to
# its optimizer precision (tolerance 1e-5 relative, declared in teaching_library/examples_mixed.py before any run).
# Output: examples_expected.json in this folder (17 significant digits); the same keys are appended to the PACKAGE
# file teaching_library/data/examples_expected.json (existing keys unchanged).
# Run (R 4.6.2): Rscript examples_reference.R <this folder> <repo>/r/library
args <- commandArgs(trailingOnly = TRUE)
setwd(args[1]); .libPaths(c(args[2], .libPaths()))
rd <- function(id) read.csv(file.path("data", paste0(id, ".csv")), stringsAsFactors = FALSE)
E <- list()
# ---- ex.L02
d <- rd("ds.pain_wards_long")
d$arm <- factor(d$arm, levels = c("Control", "Protocol"))
d$ward <- factor(d$ward); d$wp <- factor(paste(d$ward, d$patient, sep = "/"))   # patients numbered within ward
f <- lmerTest::lmer(pain ~ week * arm + (1 | ward) + (1 + week | wp), data = d, REML = TRUE,
                    control = lme4::lmerControl(optimizer = "bobyqa", optCtrl = list(rhoend = 1e-12, maxfun = 1e5)))
ct <- summary(f, ddf = "Satterthwaite")$coefficients
vc <- as.data.frame(lme4::VarCorr(f))
G <- lme4::VarCorr(f)
E$ex.L02 <- list(b_week = ct["week", "Estimate"], b_protocol = ct["armProtocol", "Estimate"],
                 b_week_protocol = ct["week:armProtocol", "Estimate"],
                 se_week_protocol = ct["week:armProtocol", "Std. Error"],
                 df_week_protocol = ct["week:armProtocol", "df"],
                 var_ward = G$ward[1, 1], var_patient = G$wp[1, 1], cov_patient_week = G$wp[1, 2],
                 var_week = G$wp[2, 2], sigma2 = sigma(f)^2, loglik_reml = as.numeric(logLik(f)))
# ---- ex.L04
d <- rd("ds.falls_wards")
d$programme <- factor(d$programme, levels = c("No", "Yes")); d$ward <- factor(d$ward)
g <- lme4::glmer(falls ~ programme + staffing + offset(log(patient_days)) + (1 | ward), data = d, family = poisson,
                 nAGQ = 1L, control = lme4::glmerControl(optimizer = "bobyqa", tolPwrss = 1e-12,
                                                         optCtrl = list(rhoend = 1e-12, maxfun = 1e5)))
b <- lme4::fixef(g); se <- sqrt(diag(as.matrix(vcov(g))))
E$ex.L04 <- list(b_programme = unname(b["programmeYes"]), se_programme = unname(se["programmeYes"]),
                 rr_programme = unname(exp(b["programmeYes"])), b_staffing = unname(b["staffing"]),
                 var_ward = lme4::VarCorr(g)$ward[1, 1], loglik = as.numeric(logLik(g)))
writeLines(jsonlite::toJSON(E, digits = I(17), auto_unbox = TRUE, pretty = TRUE), "examples_expected.json")
