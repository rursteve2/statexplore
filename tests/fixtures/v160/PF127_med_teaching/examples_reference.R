# PF127_med_teaching (v1.6.0, workstream G): INDEPENDENT native-R references for the multilevel mediation / moderation
# worked examples ex.M01 (1-1-1 mediation, fixed paths, independent Monte Carlo interval) and ex.M05 (cross-level
# moderation with a random slope, Satterthwaite simple slopes).
# Written from the model definitions with plain base R / lme4 / lmerTest calls on the byte-pinned CSVs in data/ (not
# from StatExplore's generated scripts): the within / between decomposition by ave() (within = v - ward mean; between =
# ward mean - mean of the ward means), separate REML equations, and simple slopes as lmerTest::contest1D contrasts.
# The optimum is driven tighter than the package defaults (bobyqa, rhoend 1e-12), so the app (package-default
# optimizer) must agree to the PAR tier (relative 1e-4, declared in teaching_library/examples_med.py before any run).
# The Monte Carlo interval of ex.M01 is regenerated here from the declared seed and the documented draw order
# (L'Ecuyer-CMRG, set.seed(seed); R x p standard normals per equation, M equation first, then Y; draw = mu + z' U with
# U = chol(V), V the REML fixed-effect covariance of each equation; percentile quantiles type 7), using THIS script's
# own fits.
# Output: examples_expected.json in this folder (17 significant digits); the same keys are appended to the PACKAGE
# file teaching_library/data/examples_expected.json (existing keys unchanged).
# Run (R 4.6.2): Rscript examples_reference.R <this folder> <repo>/r/library
args <- commandArgs(trailingOnly = TRUE)
setwd(args[1]); .libPaths(c(args[2], .libPaths()))
rd <- function(id) read.csv(file.path("data", paste0(id, ".csv")), stringsAsFactors = FALSE)
ctl <- lme4::lmerControl(optimizer = "bobyqa", optCtrl = list(rhoend = 1e-12, maxfun = 1e5))
E <- list()
# ---- ex.M01: nurses in wards, workload -> stress -> exhaustion (1-1-1)
d <- rd("ds.ward_strain")
wm <- function(v) ave(v, d$ward, FUN = mean)
d$xw <- d$workload - wm(d$workload); d$xb <- wm(d$workload) - mean(tapply(d$workload, d$ward, mean))
d$mw <- d$stress - wm(d$stress); d$mb <- wm(d$stress) - mean(tapply(d$stress, d$ward, mean))
fm <- lmerTest::lmer(stress ~ xw + xb + (1 | ward), data = d, REML = TRUE, control = ctl)
fy <- lmerTest::lmer(exhaustion ~ mw + mb + xw + xb + (1 | ward), data = d, REML = TRUE, control = ctl)
cm <- summary(fm, ddf = "Satterthwaite")$coefficients
cy <- summary(fy, ddf = "Satterthwaite")$coefficients
R <- 20000L; seed <- 160603L
RNGkind("L'Ecuyer-CMRG"); set.seed(seed)
draw <- function(f) {
  mu <- lme4::fixef(f); V <- as.matrix(vcov(f))
  Z <- matrix(rnorm(R * length(mu)), R, length(mu))
  D <- Z %*% chol(V) + matrix(mu, R, length(mu), byrow = TRUE)
  colnames(D) <- names(mu); D
}
Dm <- draw(fm); Dy <- draw(fy)
qw <- quantile(Dm[, "xw"] * Dy[, "mw"], c(0.025, 0.975), type = 7, names = FALSE)
qb <- quantile(Dm[, "xb"] * Dy[, "mb"], c(0.025, 0.975), type = 7, names = FALSE)
E$ex.M01 <- list(a_w = cm["xw", "Estimate"], se_a_w = cm["xw", "Std. Error"], df_a_w = cm["xw", "df"],
                 a_b = cm["xb", "Estimate"], se_a_b = cm["xb", "Std. Error"], df_a_b = cm["xb", "df"],
                 b_w = cy["mw", "Estimate"], se_b_w = cy["mw", "Std. Error"], df_b_w = cy["mw", "df"],
                 b_b = cy["mb", "Estimate"], se_b_b = cy["mb", "Std. Error"], df_b_b = cy["mb", "df"],
                 cprime_w = cy["xw", "Estimate"], cprime_b = cy["xb", "Estimate"],
                 ind_within = cm["xw", "Estimate"] * cy["mw", "Estimate"],
                 ind_between = cm["xb", "Estimate"] * cy["mb", "Estimate"],
                 ind_within_lo = qw[1], ind_within_hi = qw[2], ind_between_lo = qb[1], ind_between_hi = qb[2])
# ---- ex.M05: cross-level moderation, overtime_w (level 1, centred within ward) x support (level 2)
d <- rd("ds.overtime_support")
f <- lmerTest::lmer(exhaustion ~ overtime_w * support + (1 + overtime_w | ward), data = d, REML = TRUE, control = ctl)
b <- lme4::fixef(f)
sl <- function(L) lmerTest::contest1D(f, L, ddf = "Satterthwaite")
L <- function(w) { v <- setNames(numeric(length(b)), names(b)); v["overtime_w"] <- 1; v["overtime_w:support"] <- w; v }
s <- lapply(c(-1, 0, 1), function(w) sl(L(w)))
Ld <- setNames(numeric(length(b)), names(b)); Ld["overtime_w:support"] <- 2
sd <- sl(Ld)
E$ex.M05 <- list(slope_lo = s[[1]]$Estimate, se_slope_lo = s[[1]][["Std. Error"]], df_slope_lo = s[[1]]$df,
                 slope_mid = s[[2]]$Estimate, se_slope_mid = s[[2]][["Std. Error"]], df_slope_mid = s[[2]]$df,
                 slope_hi = s[[3]]$Estimate, se_slope_hi = s[[3]][["Std. Error"]], df_slope_hi = s[[3]]$df,
                 slope_diff = sd$Estimate, se_slope_diff = sd[["Std. Error"]], df_slope_diff = sd$df,
                 b_cross = unname(b["overtime_w:support"]), loglik_reml = as.numeric(logLik(f)))
writeLines(jsonlite::toJSON(E, digits = I(17), auto_unbox = TRUE, pretty = TRUE), "examples_expected.json")
