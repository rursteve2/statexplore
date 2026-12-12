"""General templates (ILLUSTRATIVE_TEMPLATE): generic names and clearly labelled, made-up example inputs.

Each template runs as is in ordinary R (the example data are simulated at the top) and shows the practical workflow:
setup, example data, fit, results, diagnostics where meaningful, plot. Replace `my_data` and the column names with your
own data. Keys are the method ids of the coverage matrix (06)."""
from __future__ import annotations

# (title, packages, example-data lines, workflow lines, explanations)
T: dict[str, tuple[str, tuple[str, ...], str, str, tuple[tuple[str, str], ...]]] = {}


def _t(mid, title, pk, data, body, *expl):
    T[mid] = (title, tuple(pk), data.strip("\n"), body.strip("\n"), tuple(expl))


EX2 = """set.seed(2026)   # EXAMPLE DATA (made up): replace my_data with your own data frame
my_data <- data.frame(score = c(rnorm(30, 50, 10), rnorm(30, 55, 10)), group = factor(rep(c("control", "treatment"), each = 30)))"""
EXP = """set.seed(2026)   # EXAMPLE DATA (made up): one row per participant, two measurements
my_data <- data.frame(before = rnorm(25, 60, 8)); my_data$after <- my_data$before - rnorm(25, 3, 5)"""
EXK = """set.seed(2026)   # EXAMPLE DATA (made up): an outcome and a factor with three groups
my_data <- data.frame(score = rnorm(60, rep(c(50, 53, 57), each = 20), 8), group = factor(rep(c("A", "B", "C"), each = 20)))"""
EXR = """set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment
my_data <- data.frame(age = round(runif(80, 20, 70)), treatment = factor(sample(c("control", "drug"), 80, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(80, 0, 4)"""
EXB = """set.seed(2026)   # EXAMPLE DATA (made up): binary outcome (0/1) with two predictors
my_data <- data.frame(age = round(runif(150, 20, 80)), smoker = factor(sample(c("no", "yes"), 150, TRUE)))
my_data$event <- rbinom(150, 1, plogis(-4 + 0.05 * my_data$age + 0.8 * (my_data$smoker == "yes")))"""
EXC = """set.seed(2026)   # EXAMPLE DATA (made up): counts with an exposure time
my_data <- data.frame(ward = factor(sample(c("A", "B"), 100, TRUE)), days = runif(100, 5, 30))
my_data$falls <- rpois(100, my_data$days * exp(-3 + 0.5 * (my_data$ward == "B")))"""
EXL = """set.seed(2026)   # EXAMPLE DATA (made up): long format, 30 patients x 4 time points
my_data <- expand.grid(time = 0:3, patient_id = factor(1:30))
my_data$treatment <- factor(ifelse(as.integer(my_data$patient_id) <= 15, "usual", "new"))
my_data$pain_score <- 6 - 0.3 * my_data$time - 0.4 * my_data$time * (my_data$treatment == "new") +
  rnorm(30)[my_data$patient_id] + rnorm(nrow(my_data), 0, 0.7)"""
EXS = """set.seed(2026)   # EXAMPLE DATA (made up): a stratified cluster sample with weights
my_data <- data.frame(stratum = rep(1:4, each = 50), psu = rep(1:20, each = 10))
my_data$weight <- runif(200, 50, 150); my_data$age <- round(runif(200, 18, 80))
my_data$sex <- factor(sample(c("female", "male"), 200, TRUE)); my_data$bmi <- 22 + 0.05 * my_data$age + rnorm(200, 0, 3)
my_data$obese <- as.integer(my_data$bmi > 27)"""
EXT = """set.seed(2026)   # EXAMPLE DATA (made up): two categorical variables
my_data <- data.frame(exposure = factor(sample(c("no", "yes"), 200, TRUE)))
my_data$outcome <- factor(ifelse(runif(200) < ifelse(my_data$exposure == "yes", 0.35, 0.2), "ill", "well"), levels = c("ill", "well"))"""

_t("C01", "One-sample t-test", (), EX2, """
test <- t.test(my_data$score, mu = 50, alternative = "two.sided", conf.level = 0.95)
test                                   # t, df, p-value, CI for the mean
(mean(my_data$score) - 50) / sd(my_data$score) # Cohen's d
qqnorm(my_data$score); qqline(my_data$score)   # normality check (plot)
hist(my_data$score); abline(v = 50, lty = 2)""",
   ("t.test(x, mu = 50)", "Tests whether the mean differs from the reference value 50."))
_t("C02", "Independent-samples t-test (Student, equal variances)", ("car",), EX2, """
test <- t.test(score ~ group, data = my_data, var.equal = TRUE)
test                                               # difference = control minus treatment
car::leveneTest(score ~ group, data = my_data, center = median)   # equal-variance screen
boxplot(score ~ group, data = my_data)""",
   ("var.equal = TRUE", "Student's test pools the two variances; use Welch (var.equal = FALSE) when unsure."))
_t("C03", "Welch t-test (unequal variances)", (), EX2, """
test <- t.test(score ~ group, data = my_data, var.equal = FALSE)
test                                    # Welch-Satterthwaite df
boxplot(score ~ group, data = my_data)""",
   ("var.equal = FALSE", "Does not assume equal variances: the safer default for two groups."))
_t("C04", "Paired t-test", (), EXP, """
test <- t.test(my_data$before, my_data$after, paired = TRUE)
test                                    # mean of before - after
d <- my_data$before - my_data$after; mean(d) / sd(d)   # Cohen's d_z
qqnorm(d); qqline(d)""",
   ("paired = TRUE", "Analyses the within-person differences; the rows must be the same participants."))
_t("C05", "One-way ANOVA with post-hoc comparisons", ("afex", "emmeans"), EXK, """
my_data$id <- factor(seq_len(nrow(my_data)))
fit <- afex::aov_car(score ~ group + Error(id), data = my_data, anova_table = list(es = "pes"))
fit                                                  # F test, partial eta-squared
emm <- emmeans::emmeans(fit, ~ group); pairs(emm, adjust = "holm")
res <- residuals(lm(score ~ group, data = my_data)); qqnorm(res); qqline(res)
boxplot(score ~ group, data = my_data)""",
   ("Error(id)", "afex needs a participant id; here each row is one participant."),
   ("pairs(emm, adjust = \"holm\")", "All pairwise group comparisons with Holm adjustment."))
_t("C06", "Welch one-way ANOVA", (), EXK, """
oneway.test(score ~ group, data = my_data, var.equal = FALSE)
pairwise.t.test(my_data$score, my_data$group, pool.sd = FALSE, p.adjust.method = "holm")
boxplot(score ~ group, data = my_data)""", ("oneway.test(var.equal = FALSE)", "ANOVA without equal variances."))
_t("C07", "Factorial ANOVA (two factors)", ("afex", "emmeans"), """
set.seed(2026)   # EXAMPLE DATA (made up): 2 x 3 design
my_data <- expand.grid(dose = factor(c("low", "mid", "high")), sex = factor(c("f", "m")), rep = 1:10)
my_data$y <- 20 + 2 * as.integer(my_data$dose) + (my_data$sex == "m") + rnorm(nrow(my_data), 0, 2)""", """
my_data$id <- factor(seq_len(nrow(my_data)))
fit <- afex::aov_car(y ~ dose * sex + Error(id), data = my_data, type = 3)
fit                                       # main effects and interaction (Type III)
emmeans::emmeans(fit, ~ dose | sex)       # simple effects
interaction.plot(my_data$dose, my_data$sex, my_data$y)""", ("dose * sex", "Both main effects and their interaction."),
   ("type = 3", "Type III sums of squares with sum-to-zero contrasts."))
_t("C08", "ANCOVA", ("afex", "emmeans"), EXR, """
my_data$age_c <- my_data$age - mean(my_data$age); my_data$id <- factor(seq_len(nrow(my_data)))
fit <- afex::aov_car(y ~ treatment + age_c + Error(id), data = my_data, factorize = FALSE, type = 3)
fit
emmeans::emmeans(fit, ~ treatment)       # adjusted means at the mean age
anova(lm(y ~ treatment + age_c, my_data), lm(y ~ treatment * age_c, my_data))   # homogeneity of slopes""",
   ("factorize = FALSE", "Keeps the covariate numeric."))
_t("C09", "Repeated-measures ANOVA", ("afex",), EXL, """
my_data$time_f <- factor(my_data$time)
fit <- afex::aov_ez(id = "patient_id", dv = "pain_score", data = my_data, within = "time_f",
                    anova_table = list(correction = "GG"))
fit; summary(fit)                         # Greenhouse-Geisser corrected F, sphericity tests
emmeans::emmeans(fit, ~ time_f)""", ("within = \"time_f\"", "Each patient's measurements are matched by id."))
_t("C10", "ANOVA contrasts and post-hoc tests", ("emmeans",), EXK, """
fit <- lm(score ~ group, data = my_data)
emm <- emmeans::emmeans(fit, ~ group)
pairs(emm, adjust = "tukey")                       # all pairs, Tukey
emmeans::contrast(emm, list(C_vs_AB = c(-0.5, -0.5, 1)))   # a planned contrast""",
   ("contrast(emm, list(...))", "A planned contrast: weights sum to zero."))
_t("C11", "Linear regression", ("car", "lmtest"), EXR, """
fit <- lm(y ~ age + treatment, data = my_data)
summary(fit)                     # coefficients, R-squared, F test
confint(fit)                     # 95% CIs
par(mfrow = c(2, 2)); plot(fit); par(mfrow = c(1, 1))   # residual diagnostics
lmtest::bptest(fit); car::vif(fit)""", ("y ~ age + treatment", "treatment is a factor: dummy-coded against 'control'."))
_t("C12", "Hierarchical (blockwise) regression", (), EXR, """
m1 <- lm(y ~ age, data = my_data)
m2 <- lm(y ~ age + treatment, data = my_data)
anova(m1, m2)                                  # F-change for the added block
summary(m2)$r.squared - summary(m1)$r.squared  # R-squared change""", ("anova(m1, m2)", "Compares nested models on the same rows."))
_t("C13", "Regression with robust (HC) standard errors", ("sandwich", "lmtest"), EXR, """
fit <- lm(y ~ age + treatment, data = my_data)
V <- sandwich::vcovHC(fit, type = "HC3")
lmtest::coeftest(fit, vcov. = V, df = df.residual(fit))
lmtest::coefci(fit, vcov. = V, df = df.residual(fit))""", ("vcovHC(type = \"HC3\")", "Valid SEs under non-constant variance."))
_t("C14", "Bootstrap confidence interval of a mean", (), EX2, """
x <- my_data$score
set.seed(1)
draws <- replicate(5000, mean(sample(x, replace = TRUE)))
quantile(draws, c(0.025, 0.975))           # percentile interval
hist(draws); abline(v = mean(x), lty = 2)""", ("replicate(...)", "Resample the rows with replacement many times."))
for mid, meth in (("C15", "pearson"), ("C16", "spearman"), ("C18", "kendall")):
    _t(mid, f"{meth.capitalize()} correlation", (), EXR, f"""
test <- cor.test(my_data$age, my_data$y, method = "{meth}"{', exact = FALSE' if meth != 'pearson' else ''})
test
plot(my_data$age, my_data$y)""", ("cor.test()", f"{meth.capitalize()} correlation with its test."))
_t("C17", "Partial correlation", ("ppcor",), EXR, """
my_data$z <- my_data$age + rnorm(80)    # EXAMPLE control variable
ppcor::pcor.test(my_data$age, my_data$y, my_data[, "z", drop = FALSE])""", ("pcor.test(x, y, z)", "Correlation of x and y controlling for z."))
_t("C19", "One-proportion test", (), EXB, """
prop.test(sum(my_data$event), nrow(my_data), p = 0.3, correct = FALSE)   # score test, Wilson CI""",
   ("prop.test(k, n, p)", "Is the event proportion different from 0.3?"))
_t("C20", "Two independent proportions", (), EXB, """
tab <- table(my_data$smoker, my_data$event)[, c("1", "0")]   # events first
prop.test(tab, correct = FALSE)""", ("prop.test(tab)", "Compares the event proportions of the two groups."))
_t("C21", "Exact binomial test", (), EXB, """
binom.test(sum(my_data$event), nrow(my_data), p = 0.3)        # Clopper-Pearson interval""",
   ("binom.test()", "Exact test of one proportion."))
_t("C22", "Chi-square goodness of fit", (), EXK, """
counts <- table(my_data$group)
chisq.test(counts, p = c(1/3, 1/3, 1/3))""", ("p = c(...)", "The prespecified probabilities (must sum to 1)."))
_t("C23", "Chi-square test of independence", (), EXT, """
tab <- table(my_data$exposure, my_data$outcome); tab
test <- chisq.test(tab, correct = FALSE); test; test$expected
mosaicplot(tab)""", ("chisq.test(tab)", "Pearson chi-square; check that expected counts are not too small."))
_t("C24", "Fisher's exact test", (), EXT, """
fisher.test(table(my_data$exposure, my_data$outcome))""", ("fisher.test()", "Exact test, for small expected counts."))
_t("C25", "McNemar test (paired binary)", (), """
set.seed(2026)   # EXAMPLE DATA (made up): the same patients before and after
my_data <- data.frame(before = rbinom(60, 1, 0.4)); my_data$after <- ifelse(runif(60) < 0.8, my_data$before, 1 - my_data$before)""", """
tab <- table(before = my_data$before, after = my_data$after); tab
mcnemar.test(tab, correct = FALSE)""", ("mcnemar.test()", "Uses only the discordant pairs."))
_t("C26", "Cochran's Q (k matched binary conditions)", (), """
set.seed(2026)   # EXAMPLE DATA (made up): 40 participants x 3 binary conditions
Y <- matrix(rbinom(120, 1, rep(c(0.3, 0.4, 0.6), each = 40)), ncol = 3)""", """
k <- ncol(Y); C <- colSums(Y); R <- rowSums(Y); N <- sum(Y)
Q <- (k - 1) * (k * sum(C^2) - N^2) / (k * sum(R) - sum(R^2))
c(Q = Q, p = pchisq(Q, k - 1, lower.tail = FALSE))""", ("Q", "Base R has no function; this is the textbook formula."))
_t("C27", "2 x 2 effect measures (odds ratio, risk ratio)", (), EXT, """
tab <- table(my_data$exposure, my_data$outcome)[c("yes", "no"), ]   # rows: exposed first; cols: event first
a <- tab[1, 1]; b <- tab[1, 2]; c <- tab[2, 1]; d <- tab[2, 2]
or <- a * d / (b * c); exp(log(or) + c(-1, 1) * 1.96 * sqrt(1/a + 1/b + 1/c + 1/d))
(a / (a + b)) / (c / (c + d))   # risk ratio""", ("log scale", "Ratio intervals are computed on the log scale."))
_t("C28", "Sign test", (), EXP, """
d <- my_data$before - my_data$after; d <- d[d != 0]
binom.test(sum(d > 0), length(d), 0.5)""", ("binom.test()", "Counts positive differences among nonzero ones."))
_t("C30", "Wilcoxon signed-rank test", (), EXP, """
wilcox.test(my_data$before, my_data$after, paired = TRUE, correct = FALSE)""", ("paired = TRUE", "Ranks the within-pair differences."))
_t("C32", "Mann-Whitney U test", (), EX2, """
wilcox.test(score ~ group, data = my_data, correct = FALSE)
boxplot(score ~ group, data = my_data)""", ("wilcox.test(y ~ g)", "Rank-sum test of two independent groups."))
_t("C33", "Kruskal-Wallis test", (), EXK, """
kruskal.test(score ~ group, data = my_data)
boxplot(score ~ group, data = my_data)""", ("kruskal.test()", "Rank-based comparison of k groups."))
_t("C34", "Friedman test", (), """
set.seed(2026)   # EXAMPLE DATA (made up): 20 participants x 3 conditions (wide format)
M <- cbind(A = rnorm(20, 5), B = rnorm(20, 5.5), C = rnorm(20, 6))""", """
friedman.test(M)
boxplot(M)""", ("friedman.test(M)", "One row per participant, one column per condition."))
_t("C35", "Two-sample Kolmogorov-Smirnov test", (), EX2, """
ks.test(my_data$score[my_data$group == "control"], my_data$score[my_data$group == "treatment"])""",
   ("ks.test(x, z)", "Compares the whole distributions."))
_t("C36", "Dunn post-hoc test", (), EXK, """
r <- rank(my_data$score); g <- my_data$group; N <- length(r); tt <- table(r)
v <- N * (N + 1) / 12 - sum(tt^3 - tt) / (12 * (N - 1))
pr <- combn(levels(g), 2)
z <- apply(pr, 2, function(p) (mean(r[g == p[1]]) - mean(r[g == p[2]])) / sqrt(v * (1 / sum(g == p[1]) + 1 / sum(g == p[2]))))
p.adjust(2 * pnorm(-abs(z)), "holm")""", ("pooled ranks", "Dunn compares mean ranks from the ranking of ALL groups."))
_t("C37", "Pairwise Wilcoxon tests", (), EXK, """
pairwise.wilcox.test(my_data$score, my_data$group, p.adjust.method = "holm", correct = FALSE)""",
   ("pairwise.wilcox.test()", "Each pair re-ranked, Holm-adjusted."))
_t("C38", "Equivalence test (TOST)", (), EX2, """
a <- my_data$score[my_data$group == "control"]; b <- my_data$score[my_data$group == "treatment"]
lower <- -5; upper <- 5      # EXAMPLE margins: prespecify yours
p1 <- t.test(a, b, mu = lower, alternative = "greater")$p.value
p2 <- t.test(a, b, mu = upper, alternative = "less")$p.value
max(p1, p2)                   # equivalence if < alpha
t.test(a, b, conf.level = 0.90)$conf.int""", ("TOST", "Two one-sided tests against the margins."))
_t("C39", "Noninferiority test", (), EX2, """
a <- my_data$score[my_data$group == "treatment"]; b <- my_data$score[my_data$group == "control"]
margin <- -4                  # EXAMPLE: treatment may be at most 4 points worse (higher = better)
t.test(a, b, mu = margin, alternative = "greater")""", ("mu = margin", "Tests against the margin, one-sided."))
_t("C40", "Binary logistic regression", (), EXB, """
fit <- glm(event ~ age + smoker, data = my_data, family = binomial())
summary(fit)
exp(cbind(OR = coef(fit), confint(fit)))   # odds ratios with profile CIs
drop1(fit, test = "LRT")""", ("family = binomial()", "Models the log odds of event = 1."))
_t("C41", "Ordinal logistic regression", ("ordinal",), """
set.seed(2026)   # EXAMPLE DATA (made up): satisfaction 1-4 (ordered)
my_data <- data.frame(age = runif(200, 20, 80))
my_data$satisfaction <- cut(0.03 * my_data$age + rlogis(200), c(-Inf, 1, 2, 3, Inf), labels = c("low", "mid", "high", "very high"), ordered_result = TRUE)""", """
fit <- ordinal::clm(satisfaction ~ age, data = my_data, link = "logit")
summary(fit)
ordinal::nominal_test(fit)     # proportional-odds check""", ("clm()", "Cumulative logit; positive = higher categories."))
_t("C42", "Multinomial logistic regression", ("nnet",), """
set.seed(2026)   # EXAMPLE DATA (made up): three unordered categories
my_data <- data.frame(age = runif(300, 20, 80))
my_data$choice <- factor(sapply(my_data$age, function(a) sample(c("bus", "car", "bike"), 1, prob = c(1, a / 40, 1))))""", """
my_data$choice <- relevel(my_data$choice, ref = "bus")      # baseline category
fit <- nnet::multinom(choice ~ age, data = my_data, maxit = 1000, reltol = 1e-14, trace = FALSE)
stopifnot(fit$convergence == 0)
summary(fit); exp(coef(fit))""", ("relevel(ref = ...)", "Every category is compared with the baseline."))
_t("C43", "Poisson regression with an exposure offset", (), EXC, """
fit <- glm(falls ~ ward + offset(log(days)), data = my_data, family = poisson())
summary(fit); exp(cbind(RR = coef(fit), confint.default(fit)))
sum(residuals(fit, "pearson")^2) / df.residual(fit)     # overdispersion check""",
   ("offset(log(days))", "Models rates per day; the offset enters once with coefficient 1."))
_t("C44", "Negative binomial (NB2) regression", ("MASS",), EXC, """
fit <- MASS::glm.nb(falls ~ ward + offset(log(days)), data = my_data)
summary(fit)""", ("glm.nb()", "For overdispersed counts."))
_t("C45", "Quasi-Poisson regression", (), EXC, """
fit <- glm(falls ~ ward + offset(log(days)), data = my_data, family = quasipoisson())
summary(fit)                    # SE scaled by the Pearson dispersion""", ("quasipoisson()", "Same estimates, inflated SEs."))
_t("C46", "Gamma regression (log link)", (), EXR, """
my_data$cost <- rgamma(80, shape = 2, rate = 2 / exp(5 + 0.01 * my_data$age))   # EXAMPLE positive outcome
fit <- glm(cost ~ age + treatment, data = my_data, family = Gamma(link = "log"))
summary(fit); exp(coef(fit))""", ("Gamma(link = \"log\")", "Positive skewed outcomes; exp() = mean ratios."))
_t("C47", "Simple mediation", (), EXR, """
my_data$m <- 0.5 * my_data$age + rnorm(80)          # EXAMPLE mediator
a <- coef(lm(m ~ age, my_data))["age"]; b <- coef(lm(y ~ age + m, my_data))["m"]; a * b
set.seed(1)
boot <- replicate(2000, { d <- my_data[sample(nrow(my_data), replace = TRUE), ]
  coef(lm(m ~ age, d))["age"] * coef(lm(y ~ age + m, d))["m"] })
quantile(boot, c(0.025, 0.975))""", ("a * b", "Indirect effect with a percentile bootstrap CI."))
_t("C48", "Linear mixed model (longitudinal)", ("lme4", "lmerTest"), EXL, """
fit <- lmerTest::lmer(pain_score ~ treatment * time + (1 + time | patient_id), data = my_data, REML = TRUE)
summary(fit)                                  # Satterthwaite df
confint(fit, parm = "beta_", method = "Wald")
plot(fit); qqnorm(residuals(fit)); qqline(residuals(fit))""",
   ("(1 + time | patient_id)", "Correlated random intercept and slope per patient."),
   ("REML = TRUE", "Restricted ML for variance components."))
_t("C49", "Binary logistic mixed model", ("lme4",), EXL, """
my_data$high_pain <- as.integer(my_data$pain_score > 5)
fit <- lme4::glmer(high_pain ~ treatment * time + (1 | patient_id), data = my_data, family = binomial())
summary(fit)                                  # conditional (subject-specific) log odds""",
   ("glmer()", "Effects are conditional on the patient's random intercept."))
_t("C50", "GEE (population-average)", ("geepack",), EXL, """
my_data <- my_data[order(my_data$patient_id, my_data$time), ]
fit <- geepack::geeglm(pain_score ~ treatment * time, id = patient_id, data = my_data, corstr = "exchangeable")
summary(fit)                                  # robust (sandwich) SE""", ("corstr", "Working correlation; SEs are robust."))
_t("C51", "Descriptive statistics and frequencies", ("psych",), EXR, """
psych::describe(my_data[, c("age", "y")])
table(my_data$treatment); prop.table(table(my_data$treatment))
hist(my_data$y)""", ("describe()", "Summary statistics per variable."))
_t("C52", "Scale reliability (Cronbach's alpha)", ("psych",), """
set.seed(2026)   # EXAMPLE DATA (made up): five items of one scale
f <- rnorm(100); items <- as.data.frame(sapply(1:5, function(i) round(3 + f + rnorm(100, 0, 0.8))))""", """
psych::alpha(items, check.keys = FALSE)""", ("check.keys = FALSE", "Reverse-keyed items must be recoded first."))
_t("C53", "Survey-weighted means and proportions", ("survey",), EXS, """
des <- survey::svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, nest = TRUE, data = my_data)
survey::svymean(~bmi, des); survey::svymean(~sex, des)
survey::svymean(~bmi, subset(des, sex == "female"))    # domain: subset the DESIGN""",
   ("svydesign()", "Declare the design once; every SE uses it."))
_t("C54", "Survey-weighted regression", ("survey",), EXS, """
des <- survey::svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, nest = TRUE, data = my_data)
fit <- survey::svyglm(obese ~ age + sex, design = des, family = quasibinomial())
summary(fit); survey::regTermTest(fit, ~sex)""", ("svyglm()", "Never plain glm() for survey data."))
_t("C55", "Design-adjusted chi-square test", ("survey",), EXS, """
des <- survey::svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, nest = TRUE, data = my_data)
survey::svychisq(~sex + obese, des, statistic = "F")""", ("svychisq()", "Rao-Scott corrected test."))
_t("C56", "Design-based rank test", ("survey",), EXS, """
des <- survey::svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, nest = TRUE, data = my_data)
survey::svyranktest(bmi ~ sex, des)""", ("svyranktest()", "Lumley-Scott design-based ranks."))
for mid, typ, d in (("P01", "one.sample", 0.5), ("P02", "paired", 0.4), ("P03", "two.sample", 0.5)):
    _t(mid, f"Sample size: {typ} t-test", (), f"effect <- {d}   # EXAMPLE standardized effect (Cohen's d)", f"""
power.t.test(power = 0.80, delta = effect, sd = 1, sig.level = 0.05, type = "{typ}", strict = TRUE)
n <- 4; while (power.t.test(n = n, delta = effect, sd = 1, type = "{typ}", strict = TRUE)$power < 0.80) n <- n + 1
n   # round UP to whole participants{' (per group)' if typ == 'two.sample' else ''}""",
       ("strict = TRUE", "Counts both tails of the two-sided test."))
_t("P04", "Power: one proportion (normal approximation)", (), "p0 <- 0.5; p1 <- 0.65   # EXAMPLE proportions", """
pw <- function(n) { s0 <- sqrt(p0 * (1 - p0) / n); s1 <- sqrt(p1 * (1 - p1) / n); z <- qnorm(0.975)
  pnorm((z * s0 - (p1 - p0)) / s1, lower.tail = FALSE) + pnorm((-z * s0 - (p1 - p0)) / s1) }
n <- 4; while (pw(n) < 0.8) n <- n + 1; n""", ("pw(n)", "Power of the score test at n."))
_t("P05", "Power: two proportions", (), "p1 <- 0.30; p2 <- 0.45   # EXAMPLE proportions", """
power.prop.test(p1 = p1, p2 = p2, power = 0.80)   # n per group (pooled normal approximation)""",
   ("power.prop.test()", "Base-R normal approximation; round n up."))
_t("P06", "Power: Pearson correlation", (), "r <- 0.3   # EXAMPLE correlation", """
pw <- function(n) { z <- qnorm(0.975); mu <- atanh(r) * sqrt(n - 3); pnorm(z - mu, lower.tail = FALSE) + pnorm(-z - mu) }
n <- 4; while (pw(n) < 0.8) n <- n + 1; n""", ("atanh(r)", "Fisher-z approximation."))
_t("P07", "Power: one-way ANOVA", (), "k <- 3; f <- 0.25   # EXAMPLE groups and Cohen's f", """
power.anova.test(groups = k, between.var = f^2 * k / (k - 1), within.var = 1, power = 0.80)   # n per group""",
   ("between.var = f^2 k / (k - 1)", "Converts Cohen's f to R's variance parametrisation."))
_t("P08", "Power: regression R-squared", (), "k <- 3; f2 <- 0.15   # EXAMPLE predictors and f^2", """
pw <- function(n) pf(qf(0.95, k, n - k - 1), k, n - k - 1, ncp = n * f2, lower.tail = FALSE)
n <- k + 3; while (pw(n) < 0.8) n <- n + 1; n""", ("ncp = n f2", "Noncentral F."))
_t("P09", "Power: R-squared change", (), "k <- 5; u <- 2; f2 <- 0.05   # EXAMPLE", """
pw <- function(n) pf(qf(0.95, u, n - k - 1), u, n - k - 1, ncp = n * f2, lower.tail = FALSE)
n <- k + 3; while (pw(n) < 0.8) n <- n + 1; n""", ("u", "Number of tested predictors."))
_t("P10", "Power: chi-square test", (), "df <- 2; w <- 0.3   # EXAMPLE df and Cohen's w", """
pw <- function(n) pchisq(qchisq(0.95, df), df, ncp = n * w^2, lower.tail = FALSE)
n <- 4; while (pw(n) < 0.8) n <- n + 1; n""", ("ncp = n w^2", "Noncentral chi-square."))
_t("P11", "Attrition and allocation", (), "n <- 64; attrition <- 0.15   # EXAMPLE analysable n per arm", """
ceiling(n / (1 - attrition))   # to recruit per arm""", ("ceiling()", "Always round recruitment up."))
_t("P12", "Cluster design effect", (), "n <- 128; m <- 20; icc <- 0.05   # EXAMPLE", """
de <- 1 + (m - 1) * icc; ceiling(n * de / m)   # whole clusters""", ("design effect", "Inflates n for clustering."))
_t("X04", "Missing-data overview", (), EXR + "\nmy_data$y[sample(80, 10)] <- NA; my_data$age[sample(80, 6)] <- NA", """
colSums(is.na(my_data))                       # missing per variable
table(complete.cases(my_data))                # complete rows
md <- unique(is.na(my_data)); md              # missingness patterns
image(t(is.na(my_data)), axes = FALSE, main = "Missing cells")""",
   ("is.na()", "Describe missingness; tests cannot prove why data are missing."))

# --- MI general templates (mice): imputation plan, fit per imputation, Rubin pooling ------------------------------
EXM = """set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment, some missing values
my_data <- data.frame(age = round(runif(150, 20, 70)), treatment = factor(sample(c("control", "drug"), 150, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(150, 0, 4)
my_data$y[sample(150, 25)] <- NA; my_data$age[sample(150, 15)] <- NA"""
MI_BODY = """method <- mice::make.method(my_data)            # review: pmm for numeric, logreg for binary factors ...
pred <- mice::make.predictorMatrix(my_data)       # review: which variables predict which
method; pred
imp <- mice::mice(my_data, m = 20, maxit = 10, method = method, predictorMatrix = pred, seed = 1501, printFlag = FALSE)
plot(imp)                                     # convergence: chains should mix
mice::densityplot(imp)                        # imputed vs observed distributions
fit <- with(imp, {FIT})                       # the SAME model in every completed data set
pooled <- mice::pool(fit)
summary(pooled, conf.int = TRUE)              # Rubin's rules: never average SEs or p-values"""
for mid, title, fit_ in (("MI01", "Missingness overview", None), ("MI02", "Little's MCAR test", None),
                         ("MI03", "Multiple imputation with predictive mean matching (PMM)", "lm(y ~ age + treatment)"),
                         ("MI04", "Imputing a binary variable (logistic)", "lm(y ~ age + treatment)"),
                         ("MI05", "Imputing an unordered categorical variable (polyreg)", "lm(y ~ age + treatment)"),
                         ("MI06", "Imputing an ordered categorical variable (polr)", "lm(y ~ age + treatment)"),
                         ("MI07", "Passive imputation of a derived variable", "lm(y ~ age + treatment)"),
                         ("MI08", "Pooling scalars and joint (multi-parameter) tests", "lm(y ~ age + treatment)"),
                         ("MI09", "Pooled analysis (Rubin's rules)", "lm(y ~ age + treatment)"),
                         ("MI10", "Imputation diagnostics and sensitivity", "lm(y ~ age + treatment)"),
                         ("MI11", "MNAR sensitivity (delta adjustment)", "lm(y ~ age + treatment)"),
                         ("MI14", "Pooled predictions", "lm(y ~ age + treatment)"),
                         ("MI15", "Imputed data sets (long format)", "lm(y ~ age + treatment)")):
    if mid == "MI01":
        _t(mid, title, ("mice",), EXM, """
mice::md.pattern(my_data, plot = TRUE)        # missingness patterns with counts
colMeans(is.na(my_data))                      # proportion missing per variable
# Observed data cannot prove MCAR or distinguish MAR from MNAR.""", ("md.pattern()", "Rows = patterns, 1 = observed."))
        continue
    if mid == "MI02":
        _t(mid, title, (), EXM, """
# Little's MCAR test (continuous variables, multivariate normal model). Base R and mice have no function for it;
# StatExplore's MI workspace computes it with the EM estimates. A non-significant result does NOT prove MCAR.
colMeans(is.na(my_data[, c("age", "y")]))""", ("MCAR", "Missing completely at random; untestable in general."))
        continue
    body = MI_BODY.replace("{FIT}", fit_)
    extra = ""
    if mid == "MI04":
        extra = 'my_data$smoker <- factor(sample(c("no", "yes"), 150, TRUE)); my_data$smoker[sample(150, 20)] <- NA\n'
        body = body.replace("method; pred", 'method["smoker"] <- "logreg"   # binary factor: logistic imputation\nmethod; pred')
    elif mid == "MI05":
        extra = 'my_data$region <- factor(sample(c("north", "south", "west"), 150, TRUE)); my_data$region[sample(150, 20)] <- NA\n'
        body = body.replace("method; pred", 'method["region"] <- "polyreg"   # unordered factor: multinomial\nmethod; pred')
    elif mid == "MI06":
        extra = 'my_data$stage <- factor(sample(c("I", "II", "III"), 150, TRUE), levels = c("I", "II", "III"), ordered = TRUE)\nmy_data$stage[sample(150, 20)] <- NA\n'
        body = body.replace("method; pred", 'method["stage"] <- "polr"   # ordered factor: proportional odds\nmethod; pred')
    elif mid == "MI07":
        extra = "my_data$age2 <- my_data$age^2\n"
        body = body.replace("method; pred", 'method["age2"] <- "~ I(age^2)"   # passive: recomputed from imputed age\npred[c("age", "y"), "age2"] <- 0   # avoid feedback\nmethod; pred')
    elif mid == "MI08":
        body += ("\n# Joint (multi-parameter) Wald test D1 of the treatment coefficient(s), written out in base R:\n"
                 "k <- grep(\"^treatment\", names(coef(fit$analyses[[1]])), value = TRUE); m <- length(fit$analyses)\n"
                 "Q <- sapply(fit$analyses, function(a) coef(a)[k]); Q <- matrix(Q, nrow = length(k))\n"
                 "qbar <- rowMeans(Q); U <- Reduce(`+`, lapply(fit$analyses, function(a) vcov(a)[k, k, drop = FALSE])) / m\n"
                 "B <- tcrossprod(Q - qbar) / (m - 1); r <- (1 + 1 / m) * sum(diag(B %*% solve(U))) / length(k)\n"
                 "D1 <- drop(t(qbar) %*% solve(U) %*% qbar) / (length(k) * (1 + r)); D1   # compare with F(k, df)")
    elif mid == "MI10":
        body += "\nimp$loggedEvents   # problems mice handled (must be reviewed)\nmice::stripplot(imp, y ~ .imp)"
    elif mid == "MI11":
        body = body.replace("imp <- mice::mice(my_data, m = 20, maxit = 10, method = method, predictorMatrix = pred, seed = 1501, printFlag = FALSE)",
                            "post <- mice::make.post(my_data)\npost[\"y\"] <- \"imp[[j]][, i] <- imp[[j]][, i] - 2\"   # MNAR: imputed y shifted by delta = -2\nimp <- mice::mice(my_data, m = 20, maxit = 10, method = method, predictorMatrix = pred, post = post, seed = 1501, printFlag = FALSE)")
    elif mid == "MI14":
        body += ("\nnd <- data.frame(age = 50, treatment = factor(\"drug\", levels = levels(my_data$treatment)))\n"
                 "preds <- sapply(fit$analyses, function(m) predict(m, nd, se.fit = TRUE)[c(\"fit\", \"se.fit\")])\n"
                 "mice::pool.scalar(unlist(preds[\"fit\", ]), unlist(preds[\"se.fit\", ])^2, n = nrow(my_data))[c(\"qbar\", \"t\")]")
    elif mid == "MI15":
        body += "\nlong <- mice::complete(imp, action = \"long\", include = FALSE)   # .imp = imputation, .id = row\nhead(long)"
    _t(mid, title, ("mice",), EXM + ("\n" + extra.rstrip("\n") if extra else ""), body,
       ("mice(..., m, maxit, seed)", "m completed data sets from chained equations; maxit iterations per chain; the "
        "seed makes them reproducible."),
       ("with(imp, ...)", "Fits the same analysis model in each completed data set."),
       ("pool()", "Rubin's rules: pooled estimate = mean of the m estimates; variance = within + (1 + 1/m) between."))
_t("MI12", "Multilevel / survey data and MI (conditional)", ("mice",), EXM, """
# Imputation must respect the design: include the cluster / design variables in the imputation model and analyse
# each completed set with the design (e.g. with(imp, survey::svyglm(...)) after building the design per set).
# StatExplore enables these routes only where a verified procedure exists.
imp <- mice::mice(my_data, m = 5, seed = 1501, printFlag = FALSE)
summary(mice::pool(with(imp, lm(y ~ age + treatment))))""", ("design", "Ignoring clustering in imputation biases SEs."))
_t("MI13", "Model selection with MI (concept)", ("mice",), EXM, """
# Selecting a model on imputed data must be done consistently across imputations (e.g. majority vote or pooled
# Wald tests) and validated without leakage; this template only shows a pooled comparison of two models.
imp <- mice::mice(my_data, m = 10, seed = 1501, printFlag = FALSE)
full <- summary(mice::pool(with(imp, lm(y ~ age + treatment))))   # pooled coefficients of the candidate model
full""", ("pool()", "Compare candidate models on pooled estimates; a joint test (D1) needs the package mitml."))

# matrix ids that share another method's template (same R workflow)
for _alias, _base in (("C29", "C28"), ("C31", "C30"), ("X03", "C11"), ("X01", "C11"), ("X11", "C11")):
    T[_alias] = T[_base]
