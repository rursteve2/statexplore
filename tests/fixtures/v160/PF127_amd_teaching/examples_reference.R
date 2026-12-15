# PF127_amd_teaching (v1.6.0, integration round 3): INDEPENDENT native-R reference for the structured model discovery
# worked example ex.V01 (lesson method.V01): a growth roster on ds.hip_mobility (byte-pinned CSV of
# PF127_long_teaching), four candidates in the declared axis order form x random part (residuals independent):
#   1 linear growth,    random intercept            mobility ~ week + (1 | patient)
#   2 linear growth,    random intercept + slope    mobility ~ week + (1 + week | patient)
#   3 piecewise (knot 4 weeks), random intercept    mobility ~ week + (week - 4)_+ + (1 | patient)
#   4 piecewise (knot 4 weeks), intercept + slope   mobility ~ week + (week - 4)_+ + (1 + week | patient)
# (time origin 0; piecewise basis (t - 0), (t - 4)_+ ; random slope on the linear time column, correlated with the
# intercept), every candidate by maximum likelihood (ML) on the same rows; rule: smallest AIC, exact ties -> lower index.
# Written from these definitions with plain lme4 calls (not from StatExplore's generated scripts); the optimum is driven
# tighter than the package default (bobyqa, rhoend 1e-12), so the app (package-default optimizer) must agree to the
# objective tier declared in teaching_library/examples_amd.py before any app run (relative 1e-6).
# Output (stdout): JSON with 17 significant digits -> examples_expected.json in this folder.
# Run (R 4.6.2): Rscript --vanilla examples_reference.R <ds.hip_mobility.csv> <repo>/r/library > examples_expected.json
args <- commandArgs(trailingOnly = TRUE)
.libPaths(c(args[2], .libPaths()))
d <- read.csv(args[1], stringsAsFactors = FALSE)
stopifnot(nrow(d) > 0, !anyNA(d$mobility), !anyNA(d$week))
d$hinge4 <- pmax(d$week - 4, 0)
ctl <- lme4::lmerControl(optimizer = "bobyqa", optCtrl = list(rhoend = 1e-12, maxfun = 1e5))
forms <- list(mobility ~ week + (1 | patient),
              mobility ~ week + (1 + week | patient),
              mobility ~ week + hinge4 + (1 | patient),
              mobility ~ week + hinge4 + (1 + week | patient))
fits <- lapply(forms, function(f) lme4::lmer(f, data = d, REML = FALSE, control = ctl))
ll <- vapply(fits, function(m) as.numeric(logLik(m)), 0)
k <- vapply(fits, function(m) attr(logLik(m), "df"), 0)
n <- vapply(fits, function(m) nobs(m), 0)
stopifnot(all(n == nrow(d)))
aic <- -2 * ll + 2 * k
bic <- -2 * ll + log(n) * k
stopifnot(isTRUE(all.equal(aic, vapply(fits, AIC, 0), tolerance = 1e-12)),
          isTRUE(all.equal(bic, vapply(fits, BIC, 0), tolerance = 1e-12)))
sel <- order(aic, seq_along(aic))[1]
v <- c()
for (i in seq_along(fits)) {
  v[sprintf("loglik_%d", i)] <- ll[i]; v[sprintf("k_%d", i)] <- k[i]
  v[sprintf("aic_%d", i)] <- aic[i]; v[sprintf("bic_%d", i)] <- bic[i]
}
v["n"] <- n[1]; v["selected"] <- sel
v["delta_aic_second"] <- sort(aic)[2] - min(aic)
num <- function(x) if (x == round(x) && abs(x) < 1e15) sprintf("%d", as.integer(x)) else sprintf("%.17g", x)
body <- paste0('    "', names(v), '": ', vapply(v, num, ""), collapse = ",\n")
cat('{\n  "ex.V01": {\n', body, '\n  }\n}\n', sep = "")
