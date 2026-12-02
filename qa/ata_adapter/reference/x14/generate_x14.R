# ATA-CONTRACT-1.4 (ATA-X14) reference, leg 1 of 2: direct native R on the pinned canonical CSVs (Permanent Fixtures
# v0.16.0 members, extracted and hash-checked by build_x14.py). Independent of StatExplore: no application builder,
# script or output is read; every estimand is written here from its definition (docs/w1/ATA_EXPANSION_PLAN.md).
# Base R (stats, utils) only. Leg 2 is verify_x14.py (NumPy / SciPy / statsmodels).
#
#   Rscript --vanilla generate_x14.R <data_dir> <out_values.csv> <out_rosters.csv> <out_draws.csv>
#
# values : case_id,key,value  (doubles with 17 significant digits; logicals TRUE / FALSE; text verbatim)
# rosters: case_id,csv_data_row_1based   (the analysed rows: complete cases of the assigned variables after the filter)
# draws  : case_id,draw,value            (ATA-109 bootstrap distribution under the declared resampling protocol)
args <- commandArgs(TRUE)
dd <- args[1]
rd <- function(f) utils::read.csv(file.path(dd, f), stringsAsFactors = FALSE, na.strings = "")
V <- list(); RO <- list()
put <- function(case, key, v) {
  stopifnot(length(v) == 1)
  V[[length(V) + 1]] <<- data.frame(case_id = case, key = key, value = if (is.logical(v)) as.character(v)
    else if (is.character(v)) v else formatC(as.numeric(v), digits = 17, format = "g"), stringsAsFactors = FALSE)
}
roster <- function(case, rows) RO[[length(RO) + 1]] <<- data.frame(case_id = case, csv_data_row_1based = as.integer(rows))
log10_p_t <- function(t, df) (stats::pt(-abs(t), df, log.p = TRUE) + log(2)) / log(10)        # two-sided t
log10_p_z <- function(z) (stats::pnorm(-abs(z), log.p = TRUE) + log(2)) / log(10)              # two-sided normal
log10_p_F <- function(f, d1, d2) stats::pf(f, d1, d2, lower.tail = FALSE, log.p = TRUE) / log(10)
log10_p_chi <- function(x, df) stats::pchisq(x, df, lower.tail = FALSE, log.p = TRUE) / log(10)
pairs3 <- function(lv) list(c(lv[1], lv[2]), c(lv[1], lv[3]), c(lv[2], lv[3]))

SX001 <- rd("datasets/SX001_Independent_Groups.csv"); SX001$row <- seq_len(nrow(SX001))

## ATA-101 Welch one-way ANOVA, Score by Group; pairwise Welch t, Holm --------------------------------------------------
c <- "ATA-101"; d <- SX001[stats::complete.cases(SX001[, c("Score", "Group")]), ]; roster(c, d$row)
lv <- sort(unique(d$Group)); ow <- stats::oneway.test(Score ~ Group, data = d, var.equal = FALSE)
Fw <- unname(ow$statistic); d1 <- unname(ow$parameter[1]); d2 <- unname(ow$parameter[2])
put(c, "welch.F", Fw); put(c, "welch.df1", d1); put(c, "welch.df2", d2); put(c, "welch.p", ow$p.value)
put(c, "effect.eta2.estimate", Fw * d1 / (Fw * d1 + d2))
for (g in lv) { x <- d$Score[d$Group == g]
  put(c, paste0("desc.", g, ".n"), length(x)); put(c, paste0("desc.", g, ".mean"), mean(x)); put(c, paste0("desc.", g, ".sd"), stats::sd(x)) }
ps <- c()
for (pr in pairs3(lv)) { tt <- stats::t.test(d$Score[d$Group == pr[1]], d$Score[d$Group == pr[2]], var.equal = FALSE)
  k <- paste0("pair.", pr[1], "|", pr[2], ".")
  put(c, paste0(k, "difference"), unname(tt$estimate[1] - tt$estimate[2])); put(c, paste0(k, "t"), unname(tt$statistic))
  put(c, paste0(k, "df"), unname(tt$parameter)); put(c, paste0(k, "p"), tt$p.value)
  put(c, paste0(k, "log10_p"), log10_p_t(tt$statistic, tt$parameter))
  put(c, paste0(k, "ci_low"), tt$conf.int[1]); put(c, paste0(k, "ci_high"), tt$conf.int[2]); ps <- c(ps, tt$p.value) }
ph <- stats::p.adjust(ps, "holm"); i <- 0
for (pr in pairs3(lv)) { i <- i + 1; put(c, paste0("pair.", pr[1], "|", pr[2], ".p_adjusted"), ph[i]) }

## ATA-102 factorial Type II (SX022 unbalanced): y ~ A * B; B-01 residual normality --------------------------------------
c <- "ATA-102"; F22 <- rd("PF004_007/datasets/SX022_Factorial.csv"); F22$row <- seq_len(nrow(F22))
d <- F22[F22$scenario == "unbalanced", ]; d <- d[stats::complete.cases(d[, c("y", "A", "B")]), ]; roster(c, d$row)
d$A <- factor(d$A); d$B <- factor(d$B)
rss <- function(f) sum(stats::residuals(stats::lm(f, data = d))^2)
full <- stats::lm(y ~ A * B, data = d); sse <- sum(stats::residuals(full)^2); dfe <- stats::df.residual(full); mse <- sse / dfe
ss <- list(A = c(rss(y ~ B) - rss(y ~ A + B), nlevels(d$A) - 1), B = c(rss(y ~ A) - rss(y ~ A + B), nlevels(d$B) - 1),
           "A:B" = c(rss(y ~ A + B) - sse, (nlevels(d$A) - 1) * (nlevels(d$B) - 1)))
for (tm in names(ss)) { s <- ss[[tm]][1]; df1 <- ss[[tm]][2]; Fv <- (s / df1) / mse; k <- paste0("anova.", tm, ".")
  put(c, paste0(k, "df1"), df1); put(c, paste0(k, "df2"), dfe); put(c, paste0(k, "MSE"), mse); put(c, paste0(k, "F"), Fv)
  put(c, paste0(k, "p"), stats::pf(Fv, df1, dfe, lower.tail = FALSE))
  put(c, paste0(k, "partial_eta2"), s / (s + sse)); put(c, paste0(k, "generalized_eta2"), s / (s + sse)) }
sw <- stats::shapiro.test(stats::residuals(full))
put(c, "assess.normality.statistic", unname(sw$statistic)); put(c, "assess.normality.p", sw$p.value); put(c, "assess.normality.n", nrow(d))

## ATA-103 hierarchical regression: Score; block 1 Age; block 2 Stress ---------------------------------------------------
c <- "ATA-103"; d <- SX001[stats::complete.cases(SX001[, c("Score", "Age", "Stress")]), ]; roster(c, d$row)
m0 <- stats::lm(Score ~ 1, data = d); m1 <- stats::lm(Score ~ Age, data = d); m2 <- stats::lm(Score ~ Age + Stress, data = d)
r2 <- function(m) summary(m)$r.squared; prev <- 0; ms <- list(m0, m1, m2)
for (s in 1:2) { a <- ms[[s]]; b <- ms[[s + 1]]; cm <- stats::anova(a, b); k <- paste0("step.", s, ".")
  dR <- r2(b) - prev; put(c, paste0(k, "R2"), r2(b)); put(c, paste0(k, "adj_R2"), summary(b)$adj.r.squared)
  put(c, paste0(k, "delta_R2"), dR); put(c, paste0(k, "F_change"), cm$F[2]); put(c, paste0(k, "df1"), cm$Df[2])
  put(c, paste0(k, "df2"), cm$Res.Df[2]); put(c, paste0(k, "p_change"), cm[["Pr(>F)"]][2])
  put(c, paste0(k, "log10_p_change"), log10_p_F(cm$F[2], cm$Df[2], cm$Res.Df[2]))
  put(c, paste0(k, "f2"), dR / (1 - r2(b))); put(c, paste0(k, "partial_R2"), dR / (1 - prev)); prev <- r2(b) }
co <- summary(m2)$coefficients; ci <- stats::confint(m2)
for (tn in rownames(co)) { k <- paste0("coef.", tn, ".")
  put(c, paste0(k, "estimate"), co[tn, 1]); put(c, paste0(k, "se"), co[tn, 2]); put(c, paste0(k, "t"), co[tn, 3])
  put(c, paste0(k, "p"), co[tn, 4]); put(c, paste0(k, "ci_low"), ci[tn, 1]); put(c, paste0(k, "ci_high"), ci[tn, 2]) }

## ATA-104 exact binomial: Event = 1, p0 = 0.5, two-sided ---------------------------------------------------------------
c <- "ATA-104"; d <- SX001[stats::complete.cases(SX001[, "Event", drop = FALSE]), ]; roster(c, d$row)
x <- sum(d$Event == 1); n <- nrow(d); bt <- stats::binom.test(x, n, p = 0.5)
put(c, "binom.n", n); put(c, "binom.events", x); put(c, "binom.proportion", x / n); put(c, "binom.p0", 0.5)
put(c, "binom.p", bt$p.value); put(c, "binom.log10_p", log10(bt$p.value))
put(c, "binom.ci_low", bt$conf.int[1]); put(c, "binom.ci_high", bt$conf.int[2])

## ATA-105 Mann-Whitney exact, Untied by Group (A vs B) -------------------------------------------------------------------
c <- "ATA-105"; S6 <- rd("SX006_PF002/datasets/SX006_Independent.csv"); S6$row <- seq_len(nrow(S6))
d <- S6[stats::complete.cases(S6[, c("Untied", "Group")]), ]; roster(c, d$row)
xa <- d$Untied[d$Group == "A"]; xb <- d$Untied[d$Group == "B"]; wt <- stats::wilcox.test(xa, xb, exact = TRUE)
U <- unname(wt$statistic); n1 <- length(xa); n2 <- length(xb)
put(c, "mw.n1", n1); put(c, "mw.n2", n2); put(c, "mw.U", U); put(c, "mw.p", wt$p.value); put(c, "mw.log10_p", log10(wt$p.value))
put(c, "effect.ps.estimate", U / (n1 * n2)); put(c, "effect.rb.estimate", 2 * U / (n1 * n2) - 1)

## ATA-106 Kruskal-Wallis, Score by Group; epsilon^2 = (H - k + 1) / (n - k) (C33 approved convention) ----------------------
c <- "ATA-106"; d <- SX001[stats::complete.cases(SX001[, c("Score", "Group")]), ]; roster(c, d$row)
kt <- stats::kruskal.test(Score ~ Group, data = d); H <- unname(kt$statistic); k <- length(unique(d$Group)); n <- nrow(d)
put(c, "kw.H", H); put(c, "kw.df", unname(kt$parameter)); put(c, "kw.p", kt$p.value); put(c, "kw.log10_p", log10_p_chi(H, k - 1))
put(c, "kw.n", n); put(c, "kw.epsilon_squared", (H - k + 1) / (n - k)); rk <- rank(d$Score)
for (g in sort(unique(d$Group))) { put(c, paste0("grp.", g, ".n"), sum(d$Group == g))
  put(c, paste0("grp.", g, ".mean_rank"), mean(rk[d$Group == g])); put(c, paste0("grp.", g, ".median"), stats::median(d$Score[d$Group == g])) }

## ATA-107 TOST Welch, treatment - control, margins (-2, 2), alpha 0.05 (PF005 welch_equiv) ------------------------------
c <- "ATA-107"; E <- rd("PF004_007/datasets/SX021_Equivalence.csv"); E$row <- seq_len(nrow(E))
d <- E[E$group %in% c("treatment", "control"), ]; d <- d[stats::complete.cases(d[, c("y", "group")]), ]; roster(c, d$row)
x <- d$y[d$group == "treatment"]; y <- d$y[d$group == "control"]; tt <- stats::t.test(x, y, var.equal = FALSE)
est <- mean(x) - mean(y); se <- sqrt(stats::var(x) / length(x) + stats::var(y) / length(y)); df <- unname(tt$parameter)
tl <- (est + 2) / se; tu <- (est - 2) / se; pl <- stats::pt(tl, df, lower.tail = FALSE); pu <- stats::pt(tu, df); cr <- stats::qt(0.95, df)
put(c, "tost.estimate", est); put(c, "tost.se", se); put(c, "tost.df", df); put(c, "tost.t_lower", tl); put(c, "tost.t_upper", tu)
put(c, "tost.p_lower", pl); put(c, "tost.p_upper", pu); put(c, "tost.p_tost", max(pl, pu))
put(c, "tost.log10_p_lower", stats::pt(tl, df, lower.tail = FALSE, log.p = TRUE) / log(10))
put(c, "tost.log10_p_upper", stats::pt(tu, df, log.p = TRUE) / log(10))
put(c, "tost.ci_low", est - cr * se); put(c, "tost.ci_high", est + cr * se); put(c, "tost.equivalent", max(pl, pu) < 0.05)
put(c, "desc.treatment.n", length(x)); put(c, "desc.control.n", length(y))
put(c, "desc.treatment.mean", mean(x)); put(c, "desc.control.mean", mean(y)); put(c, "desc.treatment.sd", stats::sd(x)); put(c, "desc.control.sd", stats::sd(y))

## ATA-108 OLS with HC3 covariance (Score ~ Stress) and the fitted-line band -------------------------------------------------
c <- "ATA-108"; d <- SX001[stats::complete.cases(SX001[, c("Score", "Stress")]), ]; roster(c, d$row)
X <- cbind(1, d$Stress); y <- d$Score; n <- nrow(X); p <- ncol(X); XtXi <- solve(crossprod(X)); b <- drop(XtXi %*% crossprod(X, y))
e <- drop(y - X %*% b); h <- rowSums((X %*% XtXi) * X); meat <- crossprod(X * (e / (1 - h))); Vh <- XtXi %*% meat %*% XtXi
dfr <- n - p; s2 <- sum(e^2) / dfr; q <- stats::qt(0.975, dfr); tn <- c("(Intercept)", "Stress")
for (j in 1:2) { k <- paste0("coef.", tn[j], "."); se <- sqrt(Vh[j, j]); tv <- b[j] / se
  put(c, paste0(k, "estimate"), b[j]); put(c, paste0(k, "robust_se"), se); put(c, paste0(k, "t"), tv); put(c, paste0(k, "df"), dfr)
  put(c, paste0(k, "p"), 2 * stats::pt(-abs(tv), dfr)); put(c, paste0(k, "log10_p"), log10_p_t(tv, dfr))
  put(c, paste0(k, "ci_low"), b[j] - q * se); put(c, paste0(k, "ci_high"), b[j] + q * se); put(c, paste0(k, "classical_se"), sqrt(s2 * XtXi[j, j]))
  for (l in 1:2) put(c, paste0("vcov.", tn[j], ".", tn[l]), Vh[j, l]) }
tss <- sum((y - mean(y))^2); put(c, "fit.n", n); put(c, "fit.rank", p); put(c, "fit.df_residual", dfr)
put(c, "fit.R2", 1 - sum(e^2) / tss); put(c, "fit.adj_R2", 1 - (sum(e^2) / dfr) / (tss / (n - 1))); put(c, "fit.sigma", sqrt(s2))
put(c, "fit.rss", sum(e^2)); put(c, "fit.max_leverage", max(h))
gx <- seq(min(d$Stress), max(d$Stress), length.out = 60); put(c, "band.quantile", q)
for (i in c(1, 30, 60)) { xr <- c(1, gx[i]); f <- sum(xr * b); s <- sqrt(drop(xr %*% Vh %*% xr)); k <- paste0("band.", i, ".")
  put(c, paste0(k, "x"), gx[i]); put(c, paste0(k, "fit"), f); put(c, paste0(k, "lo"), f - q * s); put(c, paste0(k, "hi"), f + q * s) }

## ATA-109 bootstrap of the paired mean difference Post - Pre: B = 2000, seed 20261202 -----------------------------------
## Declared protocol (registry C14): set.seed(seed, Mersenne-Twister / Inversion / Rejection); each draw resamples the
## n pairs with sample.int(n, n, replace = TRUE) in draw order; percentile / basic type-7 quantiles; BCa with
## z0 = qnorm(mean(draws < estimate)) (strict) and jackknife acceleration.
c <- "ATA-109"; P <- rd("datasets/SX002_Paired_Repeated.csv"); P$row <- seq_len(nrow(P))
d <- P[stats::complete.cases(P[, c("Post", "Pre")]), ]; roster(c, d$row)
v <- d$Post - d$Pre; n <- length(v); B <- 2000; est <- mean(v)
set.seed(20261202, kind = "Mersenne-Twister", normal.kind = "Inversion", sample.kind = "Rejection")
star <- numeric(B); for (b_ in seq_len(B)) star[b_] <- mean(v[sample.int(n, n, replace = TRUE)])
DR <- data.frame(case_id = c, draw = seq_len(B), value = formatC(star, digits = 17, format = "g"))
a <- 0.05; qq <- stats::quantile(star, c(a / 2, 1 - a / 2), type = 7, names = FALSE)
put(c, "boot.estimate", est); put(c, "sample.n", n); put(c, "sample.mean", est); put(c, "sample.sd", stats::sd(v))
put(c, "ci.percentile.ci_low", qq[1]); put(c, "ci.percentile.ci_high", qq[2])
put(c, "ci.basic.ci_low", 2 * est - qq[2]); put(c, "ci.basic.ci_high", 2 * est - qq[1])
z0 <- stats::qnorm(mean(star < est)); jk <- vapply(seq_len(n), function(i) mean(v[-i]), numeric(1)); dj <- mean(jk) - jk
acc <- sum(dj^3) / (6 * sum(dj^2)^1.5); za <- stats::qnorm(c(a / 2, 1 - a / 2)); lev <- stats::pnorm(z0 + (z0 + za) / (1 - acc * (z0 + za)))
qb <- stats::quantile(star, lev, type = 7, names = FALSE)
put(c, "ci.BCa.ci_low", qb[1]); put(c, "ci.BCa.ci_high", qb[2]); put(c, "bca.z0", z0); put(c, "bca.acceleration", acc)
put(c, "bca.adjusted_level_low", lev[1]); put(c, "bca.adjusted_level_high", lev[2])
put(c, "settings.draws_requested", B); put(c, "settings.draws_successful", B); put(c, "settings.draws_failed", 0)
put(c, "settings.seed", 20261202); put(c, "settings.bootstrap_mean", mean(star)); put(c, "settings.bootstrap_se", stats::sd(star))
put(c, "settings.bias", mean(star) - est)

## ATA-110 Poisson log link with offset log(ExposureDays): Count_Poisson ~ Intervention * Workload; B-01 checks ------------
S3 <- rd("PF009/datasets/SX003_Count_Regression.csv"); S3$row <- seq_len(nrow(S3)); ctl <- stats::glm.control(epsilon = 1e-14, maxit = 100)
glm_keys <- function(c, fit, dist) {
  co <- summary(fit)$coefficients; V <- stats::vcov(fit); dfr <- fit$df.residual
  q <- if (dist == "z") stats::qnorm(0.975) else stats::qt(0.975, dfr)
  for (tn in rownames(co)) { k <- paste0("coef.", tn, "."); bb <- co[tn, 1]; se <- co[tn, 2]; st <- bb / se
    put(c, paste0(k, "B"), bb); put(c, paste0(k, "se"), se); put(c, paste0(k, dist), st)
    put(c, paste0(k, "p"), if (dist == "z") 2 * stats::pnorm(-abs(st)) else 2 * stats::pt(-abs(st), dfr))
    put(c, paste0(k, "log10_p"), if (dist == "z") log10_p_z(st) else log10_p_t(st, dfr))
    put(c, paste0(k, "ci_low"), bb - q * se); put(c, paste0(k, "ci_high"), bb + q * se)
    put(c, paste0(k, "ratio"), exp(bb)); put(c, paste0(k, "ratio_ci_low"), exp(bb - q * se)); put(c, paste0(k, "ratio_ci_high"), exp(bb + q * se))
    for (t2 in rownames(co)) put(c, paste0("vcov.", tn, ".", t2), V[tn, t2]) }
  X2 <- sum(stats::residuals(fit, type = "pearson")^2)
  put(c, "fit.n", stats::nobs(fit)); put(c, "fit.rank", fit$rank); put(c, "fit.df_residual", dfr); put(c, "fit.deviance", fit$deviance)
  put(c, "fit.null_deviance", fit$null.deviance); put(c, "fit.pearson_chisq", X2); put(c, "fit.pearson_over_df", X2 / dfr)
  put(c, "fit.sum_fitted", sum(stats::fitted(fit))); put(c, "fit.converged", fit$converged); X2 }
c <- "ATA-110"; d <- S3[stats::complete.cases(S3[, c("Count_Poisson", "Intervention", "Workload", "ExposureDays")]), ]; roster(c, d$row)
fp <- stats::glm(Count_Poisson ~ Intervention * Workload + offset(log(ExposureDays)), family = stats::poisson(), data = d, control = ctl)
X2 <- glm_keys(c, fp, "z"); put(c, "fit.inference_dispersion", 1)
ll <- as.numeric(stats::logLik(fp)); put(c, "fit.log_likelihood", ll); put(c, "fit.likelihood_df", attr(stats::logLik(fp), "df"))
put(c, "fit.AIC", stats::AIC(fp)); put(c, "fit.BIC", stats::BIC(fp))
fr <- stats::glm(Count_Poisson ~ Intervention + Workload + offset(log(ExposureDays)), family = stats::poisson(), data = d, control = ctl)
lr <- 2 * (ll - as.numeric(stats::logLik(fr))); k <- "term.Intervention:Workload."
put(c, paste0(k, "df"), 1); put(c, paste0(k, "LR_chi2"), lr); put(c, paste0(k, "p"), stats::pchisq(lr, 1, lower.tail = FALSE))
put(c, paste0(k, "log10_p"), log10_p_chi(lr, 1)); put(c, paste0(k, "reduced_log_likelihood"), as.numeric(stats::logLik(fr)))
dfr <- fp$df.residual; put(c, "assess.overdispersion.statistic", X2); put(c, "assess.overdispersion.df", dfr)
put(c, "assess.overdispersion.p", stats::pchisq(X2, dfr, lower.tail = FALSE)); put(c, "assess.overdispersion.value", X2 / dfr)
mu <- stats::fitted(fp); p0 <- exp(-mu); O <- sum(d$Count_Poisson == 0); Ez <- sum(p0); z <- (O - Ez) / sqrt(sum(p0 * (1 - p0)))
put(c, "assess.zeros.statistic", z); put(c, "assess.zeros.p", 2 * stats::pnorm(-abs(z))); put(c, "assess.zeros.value", O / Ez)

## ATA-111 Gamma log link: Positive_Gamma ~ Intervention * Workload (Pearson dispersion, t inference) --------------------
c <- "ATA-111"; d <- S3[stats::complete.cases(S3[, c("Positive_Gamma", "Intervention", "Workload")]), ]; roster(c, d$row)
fg <- stats::glm(Positive_Gamma ~ Intervention * Workload, family = stats::Gamma(link = "log"), data = d, control = ctl)
X2 <- glm_keys(c, fg, "t"); phi <- X2 / fg$df.residual; put(c, "fit.inference_dispersion", phi)
fr <- stats::glm(Positive_Gamma ~ Intervention + Workload, family = stats::Gamma(link = "log"), data = d, control = ctl)
Fd <- (fr$deviance - fg$deviance) / phi; k <- "term.Intervention:Workload."
put(c, paste0(k, "df1"), 1); put(c, paste0(k, "df2"), fg$df.residual); put(c, paste0(k, "F"), Fd)
put(c, paste0(k, "p"), stats::pf(Fd, 1, fg$df.residual, lower.tail = FALSE)); put(c, paste0(k, "log10_p"), log10_p_F(Fd, 1, fg$df.residual))
put(c, paste0(k, "reduced_deviance"), fr$deviance)

## ATA-112 Student t, Control - Education; pooled d / g with exact noncentral-t intervals; Levene (median) ---------------
c <- "ATA-112"; d <- SX001[SX001$Group %in% c("Control", "Education"), ]; d <- d[stats::complete.cases(d[, c("Score", "Group")]), ]; roster(c, d$row)
x <- d$Score[d$Group == "Control"]; y <- d$Score[d$Group == "Education"]; n1 <- length(x); n2 <- length(y)
tt <- stats::t.test(x, y, var.equal = TRUE); tv <- unname(tt$statistic); df <- unname(tt$parameter)
put(c, "t.difference", mean(x) - mean(y)); put(c, "t.t", tv); put(c, "t.df", df); put(c, "t.p", tt$p.value)
put(c, "t.ci_low", tt$conf.int[1]); put(c, "t.ci_high", tt$conf.int[2])
for (g in c("Control", "Education")) { z_ <- d$Score[d$Group == g]; sw <- stats::shapiro.test(z_); k <- paste0("desc.", g, ".")
  put(c, paste0(k, "n"), length(z_)); put(c, paste0(k, "mean"), mean(z_)); put(c, paste0(k, "sd"), stats::sd(z_))
  put(c, paste0(k, "shapiro_W"), unname(sw$statistic)); put(c, paste0(k, "shapiro_p"), sw$p.value) }
ncp_ci <- function(t, df, level = 0.95) { a <- (1 - level) / 2
  f <- function(target) stats::uniroot(function(nc) stats::pt(t, df, ncp = nc) - target, c(t - 40, t + 40), tol = 1e-13)$root
  c(f(1 - a), f(a)) }
hs <- sqrt(1 / n1 + 1 / n2); dd_ <- tv * hs; J <- exp(lgamma(df / 2) - 0.5 * log(df / 2) - lgamma((df - 1) / 2)); nc <- ncp_ci(tv, df)
put(c, "effect.d.estimate", dd_); put(c, "effect.d.ci_low", nc[1] * hs); put(c, "effect.d.ci_high", nc[2] * hs)
put(c, "effect.g.estimate", dd_ * J); put(c, "effect.g.ci_low", nc[1] * hs * J); put(c, "effect.g.ci_high", nc[2] * hs * J)
dv <- abs(d$Score - stats::ave(d$Score, d$Group, FUN = stats::median)); la <- stats::anova(stats::lm(dv ~ factor(d$Group)))
put(c, "levene.F", la$`F value`[1]); put(c, "levene.df1", la$Df[1]); put(c, "levene.df2", la$Df[2]); put(c, "levene.p", la$`Pr(>F)`[1])

## ATA-113 one-way ANOVA effects (Score by Group), Holm pairwise EMM contrasts with Bonferroni-simultaneous CIs ---------
c <- "ATA-113"; d <- SX001[stats::complete.cases(SX001[, c("Score", "Group")]), ]; roster(c, d$row)
lv <- sort(unique(d$Group)); fit <- stats::lm(Score ~ factor(Group), data = d); sse <- sum(stats::residuals(fit)^2)
sst <- sum((d$Score - mean(d$Score))^2); sse_ff <- sst - sse; df1 <- length(lv) - 1; df2 <- nrow(d) - length(lv); mse <- sse / df2
Fv <- (sse_ff / df1) / mse; k <- "anova.Group."
put(c, paste0(k, "df1"), df1); put(c, paste0(k, "df2"), df2); put(c, paste0(k, "MSE"), mse); put(c, paste0(k, "F"), Fv)
put(c, paste0(k, "p"), stats::pf(Fv, df1, df2, lower.tail = FALSE)); put(c, paste0(k, "SS_effect"), sse_ff); put(c, paste0(k, "SS_total"), sst)
put(c, paste0(k, "eta2"), sse_ff / sst); put(c, paste0(k, "partial_eta2"), sse_ff / (sse_ff + sse)); put(c, paste0(k, "generalized_eta2"), sse_ff / (sse_ff + sse))
put(c, paste0(k, "omega2"), (sse_ff - df1 * mse) / (sst + mse))
ps <- c(); est <- c(); ses <- c(); i <- 0
for (pr in pairs3(lv)) { na <- sum(d$Group == pr[1]); nb <- sum(d$Group == pr[2])
  es_ <- mean(d$Score[d$Group == pr[1]]) - mean(d$Score[d$Group == pr[2]]); se <- sqrt(mse * (1 / na + 1 / nb))
  est <- c(est, es_); ses <- c(ses, se); ps <- c(ps, 2 * stats::pt(-abs(es_ / se), df2)) }
ph <- stats::p.adjust(ps, "holm"); qb <- stats::qt(1 - 0.05 / (2 * 3), df2)
for (pr in pairs3(lv)) { i <- i + 1; k <- paste0("pair.", pr[1], " - ", pr[2], ".")
  put(c, paste0(k, "estimate"), est[i]); put(c, paste0(k, "SE"), ses[i]); put(c, paste0(k, "df"), df2); put(c, paste0(k, "t.ratio"), est[i] / ses[i])
  put(c, paste0(k, "p.value"), ph[i]); put(c, paste0(k, "lower.CL"), est[i] - qb * ses[i]); put(c, paste0(k, "upper.CL"), est[i] + qb * ses[i]) }

## ATA-114 power, two-group t (PF007 row two_t): d 0.5, ratio 1, two-sided, alpha 0.05, target 0.8, attrition 0.15, n 60 --
c <- "ATA-114"; PC <- rd("PF004_007/datasets/PF007_Power_Cases.csv"); r <- PC[PC$case == "two_t", ]; stopifnot(nrow(r) == 1)
pw <- function(n, delta = r$effect) stats::power.t.test(n = n, delta = delta, sd = 1, sig.level = r$alpha, type = "two.sample",
                                                         alternative = "two.sided", strict = TRUE)$power
put(c, "design.power_at_n", pw(r$n)); nn <- 2; while (pw(nn) < r$target) nn <- nn + 1
put(c, "design.min_n", nn); put(c, "design.power_at_min", pw(nn)); put(c, "design.power_previous", pw(nn - 1))
put(c, "design.min_n2", nn); put(c, "design.total_analyzable", 2 * nn); put(c, "design.recruited", 2 * ceiling(nn / (1 - r$attrition)))
md <- stats::uniroot(function(e) pw(r$n, e) - r$target, c(1e-6, 10), tol = 1e-14)$root
put(c, "design.mde", md); put(c, "design.power_at_mde", pw(r$n, md))

out <- do.call(rbind, V); utils::write.csv(out, args[2], row.names = FALSE)
utils::write.csv(do.call(rbind, RO), args[3], row.names = FALSE); utils::write.csv(DR, args[4], row.names = FALSE)
cat("values:", nrow(out), " roster rows:", nrow(do.call(rbind, RO)), " draws:", nrow(DR), "\n")
