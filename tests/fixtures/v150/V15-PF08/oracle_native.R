# V15-PF08 native oracle (plain R, independent of StatExplore): per-completion fits of the conditional routes and
# native pooling (mice 3.20.0 pool.scalar / D2.chisq; mitml 0.4-5 .D1 / .D2; emmeans for marginal means;
# sandwich for HC covariances; MASS::polr as a second ordinal fit). Usage:
#   Rscript oracle_native.R <fixture_dir> <app_library> <reference_library>
args <- commandArgs(TRUE); stopifnot(length(args) == 3); fx <- args[1]; .libPaths(c(args[3], args[2]))
options(digits = 17, warn = 1)
suppressPackageStartupMessages({ library(mice) })
long <- read.csv(file.path(fx, "PF08_completions.csv")); obs <- read.csv(file.path(fx, "PF08_data.csv")); M <- 5
cd <- function(i) {
  d <- long[long$.imp == i, names(obs)]
  d$grp <- factor(d$grp, levels = 1:2, labels = c("A", "B")); d$arm3 <- factor(d$arm3, levels = 1:3, labels = c("Control", "Low", "High"))
  d$yord <- factor(d$yord, levels = 1:4, ordered = TRUE); d$ynom <- factor(d$ynom, levels = 1:3); rownames(d) <- d$id; d }
rows <- list(); add <- function(cfg, key, v, src) { stopifnot(length(v) == 1)
  rows[[length(rows) + 1L]] <<- data.frame(config = cfg, key = key, value = format(as.numeric(v), digits = 17), source = src) }
crit <- function(df, p = 0.975) if (is.infinite(df)) qnorm(p) else qt(p, df)
lp2 <- function(stat, df) if (is.infinite(df)) log(2) + pnorm(-abs(stat), log.p = TRUE) else pbeta(df / (df + stat^2), df / 2, 0.5, log.p = TRUE)
pooled <- function(cfg, term, Q, U, dfcom, back = NULL, null = 0) {
  p <- mice::pool.scalar(Q, U, dfcom = dfcom); se <- sqrt(p$t); m <- length(Q)
  z <- c(qbar = p$qbar, ubar = p$ubar, b = p$b, t = p$t, df = p$df, riv = p$r, lambda = (1 + 1 / m) * p$b / p$t, fmi = p$fmi,
         se = se, ci_low = p$qbar - crit(p$df) * se, ci_high = p$qbar + crit(p$df) * se, logp = lp2((p$qbar - null) / se, p$df))
  if (!is.null(back)) z <- c(z, back_est = back(p$qbar), back_low = back(p$qbar - crit(p$df) * se), back_high = back(p$qbar + crit(p$df) * se))
  for (k in names(z)) add(cfg, paste0("pooled.", term, ".", k), z[[k]], "mice::pool.scalar")
  invisible(p)
}
per_imp <- function(cfg, i, est, V, dfcom, n) {
  for (a in names(est)) { add(cfg, paste0("imp", i, ".", a, ".est"), est[[a]], "native fit")
    for (b in names(est)) add(cfg, paste0("imp", i, ".cov[", a, ",", b, "]"), V[a, b], "native fit") }
  add(cfg, paste0("imp", i, ".dfcom"), dfcom, "native fit"); add(cfg, paste0("imp", i, ".n"), n, "native fit") }
D1 <- function(cfg, lab, Qs, Us, idx, dfcom) {
  Qh <- t(do.call(rbind, lapply(Qs, function(q) q[idx])))
  Uh <- array(unlist(lapply(Us, function(u) u[idx, idx, drop = FALSE])), c(length(idx), length(idx), length(Qs)))
  r <- mitml:::.D1(Qhat = Qh, Uhat = Uh, df.com = if (is.finite(dfcom)) dfcom else NULL)
  for (k in c("F", "k", "v", "r")) add(cfg, paste0("D1[", lab, "].", c(F = "F", k = "df1", v = "df2", r = "riv")[[k]]), r[[k]], "mitml:::.D1")
  add(cfg, paste0("D1[", lab, "].logp"), pf(r$F, r$k, r$v, lower.tail = FALSE, log.p = TRUE), "pf") }
reg <- function(cfg, fitfun, vfun, dffun, back = NULL, contrasts = list(), joints = list(), qfun = coef) {
  fits <- lapply(1:M, function(i) fitfun(cd(i))); Qs <- lapply(fits, qfun); Us <- lapply(fits, vfun)
  Us <- lapply(seq_along(Us), function(i) Us[[i]][names(Qs[[i]]), names(Qs[[i]])])
  dfc <- unique(vapply(fits, dffun, 0)); stopifnot(length(dfc) == 1); add(cfg, "dfcom_declared", dfc, "convention")
  for (i in 1:M) per_imp(cfg, i, Qs[[i]], Us[[i]], dfc, nrow(cd(i)))
  terms <- names(Qs[[1]])
  for (a in seq_along(terms)) pooled(cfg, terms[a], vapply(Qs, `[`, 0, a), vapply(Us, function(u) u[a, a], 0), dfc, back)
  for (nm in names(contrasts)) { L <- contrasts[[nm]][terms]; L[is.na(L)] <- 0
    pooled(cfg, nm, vapply(Qs, function(q) sum(L * q), 0), vapply(Us, function(u) drop(t(L) %*% u %*% L), 0), dfc, back) }
  for (nm in names(joints)) D1(cfg, nm, Qs, Us, match(joints[[nm]], terms), dfc)
  invisible(list(fits = fits, Qs = Qs, Us = Us, dfc = dfc))
}
pearson_disp <- function(f) sum(residuals(f, type = "pearson")^2) / df.residual(f)
ctl <- glm.control(epsilon = 1e-11, maxit = 200)
# G1 NB2 with exposure (covariance conditional on theta, dispersion 1)
g1 <- reg("G1", function(d) MASS::glm.nb(ynb ~ x1 + grp + offset(log(time)), data = d, link = log, control = glm.control(maxit = 25)),
          function(f) summary(f)$cov.scaled, function(f) Inf, back = exp)
for (i in 1:M) add("G1", paste0("imp", i, ".theta"), g1$fits[[i]]$theta, "MASS::glm.nb")
# G2 quasi-Poisson with exposure; G3 Gamma (Pearson dispersion of the final fit, t on residual df)
reg("G2", function(d) glm(ynb ~ x1 + grp + offset(log(time)), data = d, family = quasipoisson(link = "log"), control = ctl),
    function(f) summary(f, dispersion = pearson_disp(f))$cov.scaled, function(f) f$df.residual, back = exp,
    joints = list(all = c("x1", "grpB")))
reg("G3", function(d) glm(ygam ~ x1 + grp, data = d, family = Gamma(link = "log"), control = ctl),
    function(f) summary(f, dispersion = pearson_disp(f))$cov.scaled, function(f) f$df.residual, back = exp)
# H1 / H2 OLS with HC3 / HC1 (sandwich)
for (hc in c("HC3", "HC1")) reg(c(HC3 = "H1", HC1 = "H2")[[hc]], function(d) lm(y ~ x1 + grp + arm3, data = d),
    function(f) sandwich::vcovHC(f, type = hc), function(f) f$df.residual,
    contrasts = list("arm3High-arm3Low" = c(arm3High = 1, arm3Low = -1)), joints = list(arm3 = c("arm3Low", "arm3High")))
# O1 ordinal (clm); second fit polr recorded for agreement
o1 <- reg("O1", function(d) ordinal::clm(yord ~ x1 + grp, data = d, link = "logit"), function(f) vcov(f), function(f) Inf)
for (i in 1:M) { pf_ <- MASS::polr(yord ~ x1 + grp, data = cd(i), Hess = TRUE, control = list(reltol = 1e-15, maxit = 10000))
  for (nm in names(pf_$zeta)) add("O1", paste0("polr.imp", i, ".", nm, ".est"), pf_$zeta[[nm]], "MASS::polr")
  for (nm in names(coef(pf_))) add("O1", paste0("polr.imp", i, ".", nm, ".est"), coef(pf_)[[nm]], "MASS::polr") }
# N1 multinomial (reference category 1), tight convergence
n1 <- reg("N1", function(d) nnet::multinom(ynom ~ x1 + grp, data = d, Hess = TRUE, reltol = 1e-15, maxit = 2000, trace = FALSE),
          function(f) vcov(f), function(f) Inf, back = exp,
          qfun = function(f) { cf <- coef(f); stats::setNames(as.vector(t(cf)), as.vector(t(outer(rownames(cf), colnames(cf), paste, sep = ":")))) })
# A1 factorial ANOVA (sum-to-zero coding) / A2 one-way: D1 per term (Type III Wald), emmeans marginal means + pairs
anova_cfg <- function(cfg, form, factors) {
  fit <- function(d) lm(form, data = d, contrasts = setNames(rep(list("contr.sum"), length(factors)), factors))
  r <- reg(cfg, fit, function(f) vcov(f), function(f) f$df.residual)
  terms <- names(r$Qs[[1]]); mm <- model.matrix(r$fits[[1]]); asg <- attr(mm, "assign"); lab <- attr(terms(r$fits[[1]]), "term.labels")
  for (j in seq_along(lab)) D1(cfg, lab[j], r$Qs, r$Us, which(asg == j), r$dfc)
  em <- lapply(r$fits, function(f) emmeans::emmeans(f, as.formula(paste("~", factors[length(factors)]))))
  lv <- as.character(summary(em[[1]])[[1]])
  mq <- sapply(em, function(e) summary(e)$emmean); mu <- sapply(em, function(e) summary(e)$SE^2)
  for (k in seq_along(lv)) pooled(cfg, paste0("emm.", lv[k]), mq[k, ], mu[k, ], r$dfc)
  pr <- lapply(em, function(e) summary(graphics::pairs(e, adjust = "none")))
  ps <- c()
  for (k in seq_len(nrow(pr[[1]]))) { nm <- gsub(" ", "", as.character(pr[[1]]$contrast[k]))
    p <- pooled(cfg, paste0("pair.", nm), vapply(pr, function(x) x$estimate[k], 0), vapply(pr, function(x) x$SE[k]^2, 0), r$dfc)
    ps[nm] <- exp(lp2(p$qbar / sqrt(p$t), p$df)) }
  ad <- p.adjust(ps, "holm"); for (nm in names(ad)) add(cfg, paste0("pair.", nm, ".p_holm"), ad[[nm]], "p.adjust holm")
}
anova_cfg("A1", y ~ grp * arm3, c("grp", "arm3"))
anova_cfg("A2", y ~ arm3, c("arm3"))
# R1 Pearson correlation x1, y on the Fisher z scale
Q <- U <- numeric(M)
for (i in 1:M) { d <- cd(i); r <- cor(d$x1, d$y); Q[i] <- atanh(r); U[i] <- 1 / (nrow(d) - 3)
  per_imp("R1", i, c(r = Q[i]), matrix(U[i], 1, 1, dimnames = list("r", "r")), Inf, nrow(d)) }
pooled("R1", "r", Q, U, Inf, back = tanh)
# P1 one proportion (ynom == 3) on the logit scale, null logit(0.3)
for (i in 1:M) { d <- cd(i); k <- sum(d$ynom == "3"); nn <- nrow(d); Q[i] <- qlogis(k / nn); U[i] <- nn / (k * (nn - k))
  per_imp("P1", i, c(proportion = Q[i]), matrix(U[i], 1, 1, dimnames = list("proportion", "proportion")), Inf, nn) }
pooled("P1", "proportion", Q, U, Inf, back = plogis, null = qlogis(0.3))
# X1 r x c independence ynom x arm3: D2 of per-imputation Pearson chi-square statistics (df 4)
x2 <- vapply(1:M, function(i) { d <- cd(i); unname(suppressWarnings(chisq.test(table(d$ynom, d$arm3), correct = FALSE))$statistic) }, 0)
for (i in 1:M) add("X1", paste0("imp", i, ".chisq"), x2[i], "chisq.test")
r <- mice:::D2.chisq(x2, 4); ml <- mitml:::.D2(x2, 4)
add("X1", "D2.F", r[1, "F.value"], "mice:::D2.chisq"); add("X1", "D2.df1", r[1, "df1"], "mice:::D2.chisq")
add("X1", "D2.df2", r[1, "df2"], "mice:::D2.chisq"); add("X1", "D2.riv", r[1, "RIV"], "mice:::D2.chisq")
add("X1", "D2.logp", pf(r[1, "F.value"], 4, r[1, "df2"], lower.tail = FALSE, log.p = TRUE), "pf"); add("X1", "D2.F_untruncated", ml$F, "mitml:::.D2")
# E1 TOST (Welch design, A minus B, margins -1 / 1, alpha 0.05); E2 noninferiority (Welch, margin -1, higher better)
dfs <- numeric(M)
for (i in 1:M) { d <- cd(i); a <- d$y[d$grp == "A"]; b <- d$y[d$grp == "B"]; v1 <- var(a) / length(a); v2 <- var(b) / length(b)
  Q[i] <- mean(a) - mean(b); U[i] <- v1 + v2; dfs[i] <- (v1 + v2)^2 / (v1^2 / (length(a) - 1) + v2^2 / (length(b) - 1))
  for (cfg in c("E1", "E2")) per_imp(cfg, i, c(difference = Q[i]), matrix(U[i], 1, 1, dimnames = list("difference", "difference")), dfs[i], nrow(d)) }
for (cfg in c("E1", "E2")) {
  p <- pooled(cfg, "difference", Q, U, min(dfs)); se <- sqrt(p$t); add(cfg, "dfcom_declared", min(dfs), "convention")
  if (cfg == "E1") {
    add(cfg, "tost.logp_lower", pt((p$qbar - (-1)) / se, p$df, lower.tail = FALSE, log.p = TRUE), "pt")
    add(cfg, "tost.logp_upper", pt((p$qbar - 1) / se, p$df, log.p = TRUE), "pt")
    add(cfg, "tost.ci_low", p$qbar - qt(0.95, p$df) * se, "qt"); add(cfg, "tost.ci_high", p$qbar + qt(0.95, p$df) * se, "qt")
  } else {
    add(cfg, "ni.logp", pt((p$qbar - (-1)) / se, p$df, lower.tail = FALSE, log.p = TRUE), "pt")
    add(cfg, "ni.bound", p$qbar - qt(0.95, p$df) * se, "qt")
  }
}
out <- do.call(rbind, rows)
write.csv(out, file.path(fx, "expected_native.csv"), row.names = FALSE)
writeLines(c(capture.output(sessionInfo()), paste("mitml", packageVersion("mitml")), paste("emmeans", packageVersion("emmeans")),
             paste("sandwich", packageVersion("sandwich"))), file.path(fx, "logs", "oracle_native_session.txt"))
cat("rows:", nrow(out), "\n")
