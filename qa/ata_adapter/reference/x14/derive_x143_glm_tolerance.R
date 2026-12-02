# ATA-CONTRACT-1.4.3: tolerance of the ATA-110 / ATA-111 GLM keys DERIVED from the declared convergence criterion
# (integrator decision on ATA-X14-F04: the approved method is native R glm() with glm.control(epsilon = 1e-11,
# maxit = 200), the PF009 control; the application's GLM numbers are not changed).
#
# For the exact datasets of the two cases this script measures, key by key, how far the declared stopping point can lie
# from the score root (the dual-leg 1.4 reference, epsilon 1e-14): every fit is run under the DECLARED control from a set
# of plausible starting values (glm's own default start, zero coefficients, the null / intercept-only rate, the score root
# perturbed by -10 %, -1 %, +1 %, +10 %), plus one extra IRLS iteration from the default stopping point; the reduced
# models of the nested term tests likewise. Spread(key) = max over runs |value(run) - value(score root)|.
# No application code or output is used. build_x143.py turns the spread into the 1.4.3 tolerance (safety factor 10).
#
#   Rscript --vanilla derive_x143_glm_tolerance.R <SX003_Count_Regression.csv> <out.csv>
args <- commandArgs(trailingOnly = TRUE)
S3 <- read.csv(args[1], na.strings = "")
DECLARED <- stats::glm.control(epsilon = 1e-11, maxit = 200)   # analysis/glm.py CONTROL (= PF009 calculate_R.R)
ROOT <- stats::glm.control(epsilon = 1e-14, maxit = 100)       # the 1.4 reference (generate_x14.R)
log10_p_t <- function(t, df) (stats::pt(-abs(t), df, log.p = TRUE) + log(2)) / log(10)
log10_p_z <- function(z) (stats::pnorm(-abs(z), log.p = TRUE) + log(2)) / log(10)
log10_p_F <- function(f, d1, d2) stats::pf(f, d1, d2, lower.tail = FALSE, log.p = TRUE) / log(10)
log10_p_chi <- function(x, df) stats::pchisq(x, df, lower.tail = FALSE, log.p = TRUE) / log(10)

keys <- function(case, fit, red, dist) {          # the 1.4 key definitions (generate_x14.R), as a named vector
  out <- c(); put <- function(k, v) out[[k]] <<- as.numeric(v)
  co <- summary(fit)$coefficients; V <- stats::vcov(fit); dfr <- fit$df.residual
  q <- if (dist == "z") stats::qnorm(0.975) else stats::qt(0.975, dfr)
  for (tn in rownames(co)) { k <- paste0("coef.", tn, "."); bb <- co[tn, 1]; se <- co[tn, 2]; st <- bb / se
    put(paste0(k, "B"), bb); put(paste0(k, "se"), se); put(paste0(k, dist), st)
    put(paste0(k, "p"), if (dist == "z") 2 * stats::pnorm(-abs(st)) else 2 * stats::pt(-abs(st), dfr))
    put(paste0(k, "log10_p"), if (dist == "z") log10_p_z(st) else log10_p_t(st, dfr))
    put(paste0(k, "ci_low"), bb - q * se); put(paste0(k, "ci_high"), bb + q * se)
    put(paste0(k, "ratio"), exp(bb)); put(paste0(k, "ratio_ci_low"), exp(bb - q * se)); put(paste0(k, "ratio_ci_high"), exp(bb + q * se))
    for (t2 in rownames(co)) put(paste0("vcov.", tn, ".", t2), V[tn, t2]) }
  X2 <- sum(stats::residuals(fit, type = "pearson")^2)
  put("fit.deviance", fit$deviance); put("fit.null_deviance", fit$null.deviance); put("fit.pearson_chisq", X2)
  put("fit.pearson_over_df", X2 / dfr); put("fit.sum_fitted", sum(stats::fitted(fit)))
  k <- "term.Intervention:Workload."
  if (dist == "z") {
    ll <- as.numeric(stats::logLik(fit)); put("fit.log_likelihood", ll); put("fit.AIC", stats::AIC(fit)); put("fit.BIC", stats::BIC(fit))
    put("fit.inference_dispersion", 1)
    lr <- 2 * (ll - as.numeric(stats::logLik(red))); put(paste0(k, "LR_chi2"), lr)
    put(paste0(k, "p"), stats::pchisq(lr, 1, lower.tail = FALSE)); put(paste0(k, "log10_p"), log10_p_chi(lr, 1))
    put(paste0(k, "reduced_log_likelihood"), as.numeric(stats::logLik(red)))
  } else {
    phi <- X2 / dfr; put("fit.inference_dispersion", phi); Fd <- (red$deviance - fit$deviance) / phi
    put(paste0(k, "F"), Fd); put(paste0(k, "p"), stats::pf(Fd, 1, dfr, lower.tail = FALSE))
    put(paste0(k, "log10_p"), log10_p_F(Fd, 1, dfr)); put(paste0(k, "reduced_deviance"), red$deviance)
  }
  out
}

cases <- list(
  "ATA-110" = list(full = Count_Poisson ~ Intervention * Workload + offset(log(ExposureDays)),
                   red = Count_Poisson ~ Intervention + Workload + offset(log(ExposureDays)),
                   vars = c("Count_Poisson", "Intervention", "Workload", "ExposureDays"), family = stats::poisson(), dist = "z",
                   null = function(d) log(sum(d$Count_Poisson) / sum(d$ExposureDays))),
  "ATA-111" = list(full = Positive_Gamma ~ Intervention * Workload, red = Positive_Gamma ~ Intervention + Workload,
                   vars = c("Positive_Gamma", "Intervention", "Workload"), family = stats::Gamma(link = "log"), dist = "t",
                   null = function(d) log(mean(d$Positive_Gamma))))
rows <- list()
for (case in names(cases)) {
  cs <- cases[[case]]; d <- S3[stats::complete.cases(S3[, cs$vars]), ]
  fit <- function(f, ctl, start = NULL) suppressWarnings(stats::glm(f, family = cs$family, data = d, control = ctl, start = start))
  rf <- fit(cs$full, ROOT); rr <- fit(cs$red, ROOT); root <- keys(case, rf, rr, cs$dist)
  starts <- function(rootfit, f) {             # plausible starting values for a model with coefficients like rootfit's
    b <- stats::coef(rootfit); p <- length(b)
    list(default = NULL, zero = rep(0, p), null_rate = c(cs$null(d), rep(0, p - 1)),
         root_m10 = b * 0.9, root_m1 = b * 0.99, root_p1 = b * 1.01, root_p10 = b * 1.1)
  }
  sf <- starts(rf, cs$full); sr <- starts(rr, cs$red); runs <- list()
  for (nm in names(sf)) {
    ff <- fit(cs$full, DECLARED, sf[[nm]]); fr <- fit(cs$red, DECLARED, sr[[nm]])
    runs[[nm]] <- list(k = keys(case, ff, fr, cs$dist), it = ff$iter, conv = ff$converged)
  }
  f1 <- fit(cs$full, DECLARED); r1 <- fit(cs$red, DECLARED)       # one extra IRLS iteration from the default stop
  ff <- fit(cs$full, DECLARED, stats::coef(f1)); fr <- fit(cs$red, DECLARED, stats::coef(r1))
  runs[["default_plus_one"]] <- list(k = keys(case, ff, fr, cs$dist), it = ff$iter, conv = ff$converged)
  for (key in names(root)) {
    dev <- vapply(runs, function(r) abs(r$k[[key]] - root[[key]]), 0)
    rows[[length(rows) + 1]] <- data.frame(case_id = case, key = key, score_root = sprintf("%.17g", root[[key]]),
      declared_default = sprintf("%.17g", runs$default$k[[key]]), max_abs_dev = sprintf("%.17g", max(dev)),
      max_rel_dev = sprintf("%.17g", if (root[[key]] != 0) max(dev) / abs(root[[key]]) else max(dev)),
      worst_run = names(runs)[which.max(dev)], runs = length(runs),
      all_converged = all(vapply(runs, function(r) isTRUE(r$conv), TRUE)), stringsAsFactors = FALSE)
  }
  cat(case, ": iterations per run:", paste(names(runs), vapply(runs, function(r) r$it, 0), sep = "=", collapse = " "), "\n")
}
out <- do.call(rbind, rows)
utils::write.csv(out, args[2], row.names = FALSE)
cat(R.version.string, "\n", nrow(out), "keys written to", args[2], "\n")
