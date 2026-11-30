# ATA-SUP-1 reference, leg 1 of 2: direct native R on the pinned canonical CSVs (Permanent Fixtures v0.16.0 members).
# Independent of StatExplore: no application builder, no application output is read. Same R packages as the accepted
# runtime lock (run with the accepted portable's Rscript and rlib), but an independent script with the estimand fixed
# by the W0.02 contract (see ../contracts/README.md). Leg 2 is verify_sup1.py (NumPy/SciPy math).
#
#   Rscript --vanilla generate_sup1.R <data_dir> <out_csv>
#
# Output: case_id,key,value (value as R double printed with 17 significant digits; logicals as TRUE/FALSE).
args <- commandArgs(TRUE)
dd <- args[1]; out <- args[2]
rd <- function(f) utils::read.csv(file.path(dd, f), stringsAsFactors = FALSE)
R <- list()
put <- function(case, key, v) {
  stopifnot(length(v) == 1)
  R[[length(R) + 1]] <<- data.frame(case_id = case, key = key,
    value = if (is.logical(v)) as.character(v) else formatC(as.numeric(v), digits = 17, format = "g"))
}
ci_ncp_t <- function(t, df, level = 0.95) {   # noncentral-t interval for the noncentrality parameter (exact inversion)
  a <- (1 - level) / 2
  f <- function(target) stats::uniroot(function(nc) stats::pt(t, df, ncp = nc) - target, c(t - 40, t + 40), tol = 1e-13)$root
  c(f(1 - a), f(a))
}

## ATA-001 Welch, Control - Simulation --------------------------------------------------------------------------------
a <- rd("SX001_Independent_Groups.csv")
d <- a[a$Group %in% c("Control", "Simulation"), ]; d$Group <- factor(d$Group, levels = c("Control", "Simulation"))
tt <- stats::t.test(Score ~ Group, data = d, var.equal = FALSE)
c1 <- "ATA-001"
put(c1, "welch.difference", unname(tt$estimate[1] - tt$estimate[2])); put(c1, "welch.t", unname(tt$statistic))
put(c1, "welch.df", unname(tt$parameter)); put(c1, "welch.p", tt$p.value)
put(c1, "welch.ci_low", tt$conf.int[1]); put(c1, "welch.ci_high", tt$conf.int[2])
for (g in levels(d$Group)) { x <- d$Score[d$Group == g]; sw <- stats::shapiro.test(x)
  put(c1, paste0("desc.", g, ".n"), length(x)); put(c1, paste0("desc.", g, ".mean"), mean(x)); put(c1, paste0("desc.", g, ".sd"), stats::sd(x))
  put(c1, paste0("desc.", g, ".shapiro_W"), unname(sw$statistic)); put(c1, paste0("desc.", g, ".shapiro_p"), sw$p.value) }
es <- effectsize::cohens_d(Score ~ Group, data = d, pooled_sd = FALSE, ci = 0.95)
gs <- effectsize::hedges_g(Score ~ Group, data = d, pooled_sd = FALSE, ci = 0.95)
put(c1, "effect.d.estimate", es$Cohens_d); put(c1, "effect.d.ci_low", es$CI_low); put(c1, "effect.d.ci_high", es$CI_high)
put(c1, "effect.g.estimate", gs$Hedges_g); put(c1, "effect.g.ci_low", gs$CI_low); put(c1, "effect.g.ci_high", gs$CI_high)
lv <- car::leveneTest(Score ~ Group, data = d, center = stats::median)
put(c1, "levene.F", lv[1, "F value"]); put(c1, "levene.df1", lv[1, "Df"]); put(c1, "levene.df2", lv[2, "Df"]); put(c1, "levene.p", lv[1, "Pr(>F)"])

## ATA-002 paired, Post - Pre ----------------------------------------------------------------------------------------
p <- rd("SX002_Paired_Repeated.csv"); p <- p[stats::complete.cases(p[, c("Post", "Pre")]), ]
c2 <- "ATA-002"; z <- p$Post - p$Pre; tp <- stats::t.test(p$Post, p$Pre, paired = TRUE)
put(c2, "paired.n_pairs", length(z)); put(c2, "paired.mean_difference", mean(z)); put(c2, "paired.sd_difference", stats::sd(z))
put(c2, "paired.t", unname(tp$statistic)); put(c2, "paired.df", unname(tp$parameter)); put(c2, "paired.p", tp$p.value)
put(c2, "paired.ci_low", tp$conf.int[1]); put(c2, "paired.ci_high", tp$conf.int[2])
rm <- effectsize::repeated_measures_d(p$Post, p$Pre, method = "z", adjust = FALSE, ci = 0.95)
put(c2, "effect.dz.estimate", rm$d_z)
# two candidate interval conventions for the SAME estimand (W0-Q01): effectsize repeated_measures_d (normal
# approximation, the application's call) and the exact noncentral-t interval (accepted PF026/PF037 reference)
put(c2, "effect.dz.ci_low.rm_z", rm$CI_low); put(c2, "effect.dz.ci_high.rm_z", rm$CI_high)
nc <- ci_ncp_t(unname(tp$statistic), length(z) - 1) / sqrt(length(z))
put(c2, "effect.dz.ci_low.nct", nc[1]); put(c2, "effect.dz.ci_high.nct", nc[2])
sw <- stats::shapiro.test(z); put(c2, "shapiro.W", unname(sw$statistic)); put(c2, "shapiro.p", sw$p.value)

## ATA-003 one-way ANOVA (classical; one factor: Type I = II = III) ------------------------------------------------------
c3 <- "ATA-003"; a3 <- a; a3$Group <- factor(a3$Group, levels = c("Control", "Education", "Simulation"))
fit <- stats::lm(Score ~ Group, data = a3); at <- stats::anova(fit)
ssb <- at[1, "Sum Sq"]; sse <- at[2, "Sum Sq"]; df2 <- at[2, "Df"]; mse <- sse / df2
put(c3, "anova.df1", at[1, "Df"]); put(c3, "anova.df2", df2); put(c3, "anova.MSE", mse); put(c3, "anova.F", at[1, "F value"])
put(c3, "anova.p", at[1, "Pr(>F)"]); put(c3, "anova.partial_eta2", ssb / (ssb + sse)); put(c3, "anova.generalized_eta2", ssb / (ssb + sse))
mn <- tapply(a3$Score, a3$Group, mean); nn <- tapply(a3$Score, a3$Group, length); q <- stats::qt(0.975, df2)
for (g in levels(a3$Group)) { se <- sqrt(mse / nn[[g]])
  put(c3, paste0("emm.", g, ".emmean"), mn[[g]]); put(c3, paste0("emm.", g, ".SE"), se); put(c3, paste0("emm.", g, ".df"), df2)
  put(c3, paste0("emm.", g, ".lower.CL"), mn[[g]] - q * se); put(c3, paste0("emm.", g, ".upper.CL"), mn[[g]] + q * se) }
tk <- stats::TukeyHSD(stats::aov(Score ~ Group, data = a3), conf.level = 0.95)$Group   # rows: later - earlier level
lev <- levels(a3$Group); k <- length(lev)
for (i in 1:(k - 1)) for (j in (i + 1):k) {
  lab <- paste(lev[i], "-", lev[j]); row <- paste0(lev[j], "-", lev[i])            # emmeans orientation: earlier - later
  est <- mn[[lev[i]]] - mn[[lev[j]]]; se <- sqrt(mse * (1 / nn[[lev[i]]] + 1 / nn[[lev[j]]]))
  put(c3, paste0("pair.", lab, ".estimate"), est); put(c3, paste0("pair.", lab, ".SE"), se); put(c3, paste0("pair.", lab, ".df"), df2)
  put(c3, paste0("pair.", lab, ".lower.CL"), -tk[row, "upr"]); put(c3, paste0("pair.", lab, ".upper.CL"), -tk[row, "lwr"])
  put(c3, paste0("pair.", lab, ".t.ratio"), est / se); put(c3, paste0("pair.", lab, ".p.value"), tk[row, "p adj"]) }
lv <- car::leveneTest(Score ~ Group, data = a3, center = stats::median)
put(c3, "levene.F", lv[1, "F value"]); put(c3, "levene.df1", lv[1, "Df"]); put(c3, "levene.df2", lv[2, "Df"]); put(c3, "levene.p", lv[1, "Pr(>F)"])

## ATA-004 Pearson -----------------------------------------------------------------------------------------------------
c4 <- "ATA-004"; ct <- stats::cor.test(a$Stress, a$Score, method = "pearson")
put(c4, "pearson.n", nrow(a)); put(c4, "pearson.r", unname(ct$estimate)); put(c4, "pearson.statistic", unname(ct$statistic))
put(c4, "pearson.df", unname(ct$parameter)); put(c4, "pearson.p", ct$p.value); put(c4, "pearson.ci_low", ct$conf.int[1]); put(c4, "pearson.ci_high", ct$conf.int[2])

## ATA-005 binary logistic, Event = 1, age10 = (Age - 50) / 10 ---------------------------------------------------------
c5 <- "ATA-005"; b <- a; b$age10 <- (b$Age - 50) / 10; b$ev <- as.integer(b$Event == 1)
lf <- stats::glm(ev ~ Stress + age10, data = b, family = stats::binomial(), control = stats::glm.control(epsilon = 1e-14, maxit = 500))
stopifnot(lf$converged)
co <- summary(lf)$coefficients; V <- stats::vcov(lf); ci <- suppressMessages(stats::confint(lf, level = 0.95))  # profile likelihood
terms <- c("(Intercept)", "Stress", "age10")
for (t in terms) { put(c5, paste0("coef.", t, ".B"), co[t, 1]); put(c5, paste0("coef.", t, ".se"), co[t, 2]); put(c5, paste0("coef.", t, ".z"), co[t, 3])
  put(c5, paste0("coef.", t, ".p"), co[t, 4]); put(c5, paste0("coef.", t, ".odds_ratio"), exp(co[t, 1]))
  put(c5, paste0("coef.", t, ".or_ci_low"), exp(ci[t, 1])); put(c5, paste0("coef.", t, ".or_ci_high"), exp(ci[t, 2])) }
for (i in terms) for (j in terms) put(c5, paste0("vcov.", i, ".", j), V[i, j])
ph <- stats::fitted(lf); ne <- sum(b$ev); nn5 <- nrow(b)
put(c5, "fit.n", nn5); put(c5, "fit.events", ne); put(c5, "fit.non_events", nn5 - ne); put(c5, "fit.null_deviance", lf$null.deviance)
put(c5, "fit.residual_deviance", lf$deviance); put(c5, "fit.LR_chi2", lf$null.deviance - lf$deviance); put(c5, "fit.df", 2)
put(c5, "fit.p", stats::pchisq(lf$null.deviance - lf$deviance, 2, lower.tail = FALSE)); put(c5, "fit.AIC", stats::AIC(lf)); put(c5, "fit.BIC", stats::BIC(lf))
put(c5, "fit.Tjur_R2", mean(ph[b$ev == 1]) - mean(ph[b$ev == 0])); put(c5, "fit.McFadden_R2", 1 - lf$deviance / lf$null.deviance)
put(c5, "fit.events_per_parameter", min(ne, nn5 - ne) / 2); put(c5, "fit.separation", FALSE); put(c5, "fit.converged", TRUE)
for (t in c("Stress", "age10")) { red <- stats::glm(stats::reformulate(setdiff(c("Stress", "age10"), t), "ev"), data = b, family = stats::binomial(),
    control = stats::glm.control(epsilon = 1e-14, maxit = 500)); lr <- red$deviance - lf$deviance
  put(c5, paste0("lr.", t, ".df"), 1); put(c5, paste0("lr.", t, ".LR_chi2"), lr); put(c5, paste0("lr.", t, ".p"), stats::pchisq(lr, 1, lower.tail = FALSE)) }
gx <- seq(min(b$Stress), max(b$Stress), length.out = 100); show <- round(seq(1, 100, length.out = 6))
nd <- data.frame(Stress = gx, age10 = mean(b$age10)); pr <- stats::predict(lf, newdata = nd, type = "link", se.fit = TRUE); zc <- stats::qnorm(0.975)
for (r in seq_along(show)) { i <- show[r]
  put(c5, paste0("pred.", r, ".Stress"), gx[i]); put(c5, paste0("pred.", r, ".age10"), mean(b$age10)); put(c5, paste0("pred.", r, ".probability"), stats::plogis(pr$fit[i]))
  put(c5, paste0("pred.", r, ".ci_low"), stats::plogis(pr$fit[i] - zc * pr$se.fit[i])); put(c5, paste0("pred.", r, ".ci_high"), stats::plogis(pr$fit[i] + zc * pr$se.fit[i])) }

## ATA-006 Gaussian random-intercept ML (nlme) --------------------------------------------------------------------------
c6 <- "ATA-006"; l <- rd("SX004_Clustered_Longitudinal.csv"); l <- l[order(l$ParticipantID, l$Time), ]
mf <- nlme::lme(Outcome ~ Time + Stress, random = ~ 1 | ParticipantID, data = l, method = "ML",
  control = nlme::lmeControl(msMaxIter = 1000, tolerance = 1e-10, msTol = 1e-12, niterEM = 100))
tt6 <- summary(mf)$tTable; V6 <- stats::vcov(mf); t6 <- c("(Intercept)", "Time", "Stress")
for (t in t6) { q <- stats::qt(0.975, tt6[t, "DF"])
  put(c6, paste0("fx.", t, ".estimate"), tt6[t, "Value"]); put(c6, paste0("fx.", t, ".se"), tt6[t, "Std.Error"]); put(c6, paste0("fx.", t, ".df"), tt6[t, "DF"])
  put(c6, paste0("fx.", t, ".t"), tt6[t, "t-value"]); put(c6, paste0("fx.", t, ".log10_p"), (log(2) + stats::pt(-abs(tt6[t, "t-value"]), tt6[t, "DF"], log.p = TRUE)) / log(10))
  put(c6, paste0("fx.", t, ".ci_low"), tt6[t, "Value"] - q * tt6[t, "Std.Error"]); put(c6, paste0("fx.", t, ".ci_high"), tt6[t, "Value"] + q * tt6[t, "Std.Error"]) }
for (i in t6) for (j in t6) put(c6, paste0("vcov.", i, ".", j), V6[i, j])
an <- stats::anova(mf, type = "marginal")
for (t in t6) { Fv <- an[t, "F-value"]; put(c6, paste0("term.", t, ".F"), Fv); put(c6, paste0("term.", t, ".df1"), an[t, "numDF"]); put(c6, paste0("term.", t, ".df2"), an[t, "denDF"])
  put(c6, paste0("term.", t, ".log10_p"), stats::pf(Fv, an[t, "numDF"], an[t, "denDF"], lower.tail = FALSE, log.p = TRUE) / log(10)) }
s2 <- mf$sigma^2; su2 <- as.numeric(nlme::getVarCov(mf, type = "random.effects"))
put(c6, "re.ParticipantID.variance", su2); put(c6, "re.ParticipantID.sd", sqrt(su2)); put(c6, "re.Residual.variance", s2); put(c6, "re.Residual.sd", sqrt(s2))
ll <- stats::logLik(mf); fv <- stats::var(as.numeric(stats::predict(mf, level = 0))); tot <- fv + su2 + s2
put(c6, "fit.observations", nrow(l)); put(c6, "fit.participants", length(unique(l$ParticipantID)))
sz <- table(l$ParticipantID); put(c6, "fit.obs_per_participant_min", min(sz)); put(c6, "fit.obs_per_participant_max", max(sz))
put(c6, "fit.logLik", as.numeric(ll)); put(c6, "fit.parameters", attr(ll, "df")); put(c6, "fit.AIC", stats::AIC(mf)); put(c6, "fit.BIC", stats::BIC(mf)); put(c6, "fit.BIC_n", nrow(l))
put(c6, "fit.R2_marginal", fv / tot); put(c6, "fit.R2_conditional", (fv + su2) / tot)
put(c6, "groups.groups", length(sz)); put(c6, "groups.min_size", min(sz)); put(c6, "groups.max_size", max(sz))
for (tm in sort(unique(l$Time))) { w <- l$Time == tm; put(c6, paste0("avail.", tm, ".records"), sum(w)); put(c6, paste0("avail.", tm, ".observed"), sum(w & !is.na(l$Outcome)))
  put(c6, paste0("avail.", tm, ".missing"), sum(w & is.na(l$Outcome))); put(c6, paste0("avail.", tm, ".percent_missing"), 100 * mean(is.na(l$Outcome[w]))) }
tg <- seq(min(l$Time), max(l$Time), length.out = 50); X <- cbind(1, tg, mean(l$Stress)); b6 <- nlme::fixef(mf)[t6]
pr6 <- drop(X %*% b6); se6 <- sqrt(rowSums((X %*% V6[t6, t6]) * X)); zc <- stats::qnorm(0.975)
for (i in seq_along(tg)) { put(c6, paste0("traj.", i, ".Time"), tg[i]); put(c6, paste0("traj.", i, ".Stress"), mean(l$Stress)); put(c6, paste0("traj.", i, ".predicted"), pr6[i])
  put(c6, paste0("traj.", i, ".ci_low"), pr6[i] - zc * se6[i]); put(c6, paste0("traj.", i, ".ci_high"), pr6[i] + zc * se6[i]) }

## ATA-007 complex-survey mean ------------------------------------------------------------------------------------------
c7 <- "ATA-007"; s <- rd("SX010_Survey.csv")
op <- options(survey.lonely.psu = "fail")
de <- survey::svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, nest = TRUE, fpc = NULL, data = s)
# W0-Q03: design effect relative to SRS WITH replacement (deff = "replace"); the without-replacement convention
# (deff = TRUE, sum of weights as N) is kept as a separate, reference-only key
m <- survey::svymean(~y, de, deff = "replace"); est <- unname(stats::coef(m)); se <- unname(survey::SE(m)); zc <- stats::qnorm(0.975)
m_wor <- survey::svymean(~y, de, deff = TRUE)
put(c7, "mean.n", nrow(s)); put(c7, "mean.mean", est); put(c7, "mean.se", se); put(c7, "mean.ci_low", est - zc * se); put(c7, "mean.ci_high", est + zc * se)
put(c7, "mean.design_effect", unname(survey::deff(m))); put(c7, "mean.design_effect.wor", unname(survey::deff(m_wor)))
put(c7, "design.rows_in_design", nrow(s)); put(c7, "design.rows_analysed", nrow(s)); put(c7, "design.sum_of_weights", sum(s$weight))
put(c7, "design.PSUs", nrow(unique(s[, c("stratum", "psu")]))); put(c7, "design.strata", length(unique(s$stratum))); put(c7, "design.design_df", survey::degf(de))
options(op)

## ATA-008 Gaussian GEE, independence, DEFAULT estimated scale (PF034C-R1 + displayed fields) ----------------------------
c8 <- "ATA-008"; g8 <- l; g8$wave <- g8$Time + 1
ge <- geepack::geeglm(Outcome ~ Time + Stress, id = ParticipantID, waves = wave, data = g8, family = stats::gaussian(), corstr = "independence")
stopifnot(ge$geese$error == 0, !ge$geese$model$scale.fix)
bg <- stats::coef(ge); Vg <- as.matrix(ge$geese$vbeta); Vn <- as.matrix(ge$geese$vbeta.naiv); q8 <- geepack::QIC(ge)
for (i in 1:3) { put(c8, paste0("r1.coef.", t6[i]), bg[i]); for (j in 1:3) { put(c8, paste0("r1.robust.", t6[i], ".", t6[j]), Vg[i, j]); put(c8, paste0("r1.naive.", t6[i], ".", t6[j]), Vn[i, j]) } }
put(c8, "r1.scale", as.numeric(ge$geese$gamma)); for (k in c("QIC", "QICu", "Quasi Lik", "CIC")) put(c8, paste0("r1.", k), unname(q8[k]))
zc <- stats::qnorm(0.975)
for (i in 1:3) { se <- sqrt(Vg[i, i]); W <- (bg[i] / se)^2
  put(c8, paste0("coef.", t6[i], ".estimate"), bg[i]); put(c8, paste0("coef.", t6[i], ".robust_se"), se); put(c8, paste0("coef.", t6[i], ".Wald_chi2"), W)
  put(c8, paste0("coef.", t6[i], ".log10_p"), stats::pchisq(W, 1, lower.tail = FALSE, log.p = TRUE) / log(10))
  put(c8, paste0("coef.", t6[i], ".ci_low"), bg[i] - zc * se); put(c8, paste0("coef.", t6[i], ".ci_high"), bg[i] + zc * se) }
for (i in 2:3) { W <- bg[i]^2 / Vg[i, i]; put(c8, paste0("term.", t6[i], ".df"), 1); put(c8, paste0("term.", t6[i], ".Wald_chi2"), W)
  put(c8, paste0("term.", t6[i], ".log10_p"), stats::pchisq(W, 1, lower.tail = FALSE, log.p = TRUE) / log(10)) }
put(c8, "fit.observations", nrow(g8)); put(c8, "fit.participants", length(unique(g8$ParticipantID))); put(c8, "fit.clusters_max_size", max(table(g8$ParticipantID)))
put(c8, "fit.QIC", unname(q8["QIC"])); put(c8, "fit.scale", as.numeric(ge$geese$gamma))

res <- do.call(rbind, R)
stopifnot(!anyDuplicated(res[, c("case_id", "key")]))
utils::write.csv(res, out, row.names = FALSE)
pk <- c("effectsize", "car", "nlme", "survey", "geepack", "stats")
cat("R", R.version.string, "\n"); for (x in pk) cat(x, as.character(utils::packageVersion(x)), "\n")
cat("rows", nrow(res), "\n")
