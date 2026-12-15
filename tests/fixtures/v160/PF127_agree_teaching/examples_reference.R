# PF127 (v1.6.0, integration workstream ifix): INDEPENDENT native-R references for the agreement worked examples
# ex.A01-ex.A09m. Written from the published formulas and CRAN reference implementations (irr 0.85 from the ORACLE
# library, lme4 for the REML variance components), not from StatExplore's generated scripts (analysis/agreement_r.py).
# Where both a direct formula and an irr value exist, the script stops unless they agree to 1e-10 (internal
# oracle-vs-oracle check). Reads the byte-pinned CSVs in data/ and prints JSON (examples_expected.json in this folder);
# the same keys are appended to the PACKAGE file teaching_library/data/examples_expected.json (existing keys unchanged).
# Run (R 4.6.2, fresh process):
#   Rscript examples_reference.R <this folder> <oracle library> <repo>/r/library <PF109_agreement folder> > examples_expected.json
a <- commandArgs(trailingOnly = TRUE)
setwd(a[1]); .libPaths(c(a[2], a[3]))
rd <- function(id) read.csv(file.path("data", paste0(id, ".csv")))
same <- function(x, y, what) if (abs(x - y) > 1e-10 * max(1, abs(y))) stop(what, ": ", x, " vs ", y)
z975 <- qnorm(0.975)
E <- list()

# ---- A01: quadratic-weighted Cohen kappa, nurse_a vs nurse_b (categories 1-4); Fleiss, Cohen & Everitt (1969)
u <- rd("ds.ulcer_staging"); K <- 4; n <- nrow(u)
P <- table(factor(u$nurse_a, 1:K), factor(u$nurse_b, 1:K)) / n; P <- matrix(P, K, K)
W <- outer(1:K, 1:K, function(i, j) 1 - (i - j)^2 / (K - 1)^2)
r <- rowSums(P); cc <- colSums(P)
po <- sum(W * P); pe <- sum(W * outer(r, cc)); kap <- (po - pe) / (1 - pe)
wi <- as.vector(W %*% cc); wj <- as.vector(t(W) %*% r)
v1 <- (sum(P * (W - outer(wi, wj, "+") * (1 - kap))^2) - (kap - pe * (1 - kap))^2) / (n * (1 - pe)^2)
v0 <- (sum(outer(r, cc) * (W - outer(wi, wj, "+"))^2) - pe^2) / (n * (1 - pe)^2)
z <- kap / sqrt(v0)
k2 <- irr::kappa2(u[, c("nurse_a", "nurse_b")], "squared")
same(kap, k2$value, "kappa vs irr"); same(z, k2$statistic, "z vs irr")
E$ex.A01 <- list(kappa = kap, se = sqrt(v1), z = z, p = 2 * pnorm(-abs(z)), p_o = po, p_e = pe,
                 ci_low = kap - z975 * sqrt(v1), ci_high = kap + z975 * sqrt(v1))

# ---- A02: Fleiss (1971) kappa over the four nurses (nominal categories), FNL (1979) null SE
m <- as.matrix(u[, c("nurse_a", "nurse_b", "nurse_c", "nurse_d")]); R <- ncol(m)
nij <- t(apply(m, 1, function(x) tabulate(x, K))); pj <- colSums(nij) / (n * R)
Pi <- (rowSums(nij^2) - R) / (R * (R - 1)); Pb <- mean(Pi); Pe <- sum(pj^2); kf <- (Pb - Pe) / (1 - Pe)
se0 <- sqrt(2) / (sum(pj * (1 - pj)) * sqrt(n * R * (R - 1))) *
  sqrt(sum(pj * (1 - pj))^2 - sum(pj * (1 - pj) * (1 - 2 * pj)))
fl <- irr::kappam.fleiss(m)
same(kf, fl$value, "fleiss vs irr"); same(kf / se0, fl$statistic, "fleiss z vs irr")
E$ex.A02 <- list(kappa = kf, z = kf / se0, p = 2 * pnorm(-abs(kf / se0)))

# ---- A03: Krippendorff's alpha, ordinal distance, four nurses. Direct implementation of Krippendorff (2011):
# coincidence matrix of pairable values (each ordered pair within a unit weighted 1 / (m_u - 1)), ordinal
# delta^2(c, k) = (sum_{g=c..k} n_g - (n_c + n_k) / 2)^2, alpha = 1 - (N - 1) sum o_ck delta^2 / sum n_c n_k delta^2.
# Validated on Krippendorff's (2011) published reliability-data example (PF109 kripp2011.csv: nominal .743, ordinal
# .815). NOT irr::kripp.alpha: irr 0.85 weights the pairs of COMPLETE data by 1 instead of 1 / (m_u - 1) (it uses
# m_u - 1 only when some value is missing), so its N - 1 correction is wrong for complete data with > 2 raters
# (here irr gives 0.829248 instead of 0.829485; it agrees on data with missing values, as in PF109).
kr <- function(m, metric) {
  K <- max(m, na.rm = TRUE); O <- matrix(0, K, K)
  for (i in seq_len(nrow(m))) { x <- m[i, !is.na(m[i, ])]; mu <- length(x); if (mu < 2) next
    for (p in seq_len(mu)) for (q in seq_len(mu)) if (p != q) O[x[p], x[q]] <- O[x[p], x[q]] + 1 / (mu - 1) }
  nc <- rowSums(O); N <- sum(nc)
  D <- outer(1:K, 1:K, Vectorize(function(c, k) if (metric == "nominal") as.numeric(c != k) else
    (sum(nc[min(c, k):max(c, k)]) - (nc[c] + nc[k]) / 2)^2))
  1 - (N - 1) * sum(O * D) / sum(outer(nc, nc) * D) }
k11 <- as.matrix(read.csv(file.path(a[4], "kripp2011.csv"))[, -1])
if (abs(kr(k11, "nominal") - 0.743) > 5e-4 || abs(kr(k11, "ordinal") - 0.815) > 5e-4) stop("Krippendorff 2011 example")
E$ex.A03 <- list(alpha = kr(m, "ordinal"))

# ---- A04: Kendall's W with tie correction, three nurses' traced wound areas (subjects ranked within each nurse)
w <- rd("ds.wound_area"); X <- as.matrix(w[, c("nurse1", "nurse2", "nurse3")]); nw <- nrow(X); mw <- ncol(X)
Rk <- apply(X, 2, rank); S <- sum((rowSums(Rk) - mw * (nw + 1) / 2)^2)
Tj <- sum(apply(X, 2, function(x) { t <- table(x); sum(t^3 - t) }))
W4 <- 12 * S / (mw^2 * (nw^3 - nw) - mw * Tj); ke <- irr::kendall(X, correct = TRUE)
same(W4, ke$value, "W vs irr")
E$ex.A04 <- list(w = W4, chi2 = mw * (nw - 1) * W4, p = pchisq(mw * (nw - 1) * W4, nw - 1, lower.tail = FALSE))

# ---- A05: ICC(A,1), two-way random raters, absolute agreement, single rating (McGraw & Wong 1996, case 2A)
ic <- irr::icc(X, "twoway", "agreement", "single")
gm <- mean(X); msr <- mw * sum((rowMeans(X) - gm)^2) / (nw - 1); msc <- nw * sum((colMeans(X) - gm)^2) / (mw - 1)
mse <- sum((X - outer(rowMeans(X), colMeans(X), "+") + gm)^2) / ((nw - 1) * (mw - 1))
iA <- (msr - mse) / (msr + (mw - 1) * mse + mw / nw * (msc - mse)); same(iA, ic$value, "ICC(A,1) vs irr")
E$ex.A05 <- list(icc = iA, f = msr / mse, ci_low = ic$lbound, ci_high = ic$ubound)

# ---- A06: ICC_vc(A,1) from REML variance components, crossed patients x physiotherapists (lme4, default control)
ml <- rd("ds.mobility_raters_long"); ml$patient <- factor(ml$patient); ml$physio <- factor(ml$physio)
f6 <- lme4::lmer(score ~ 1 + (1 | patient) + (1 | physio), data = ml, REML = TRUE)
vc <- as.data.frame(lme4::VarCorr(f6)); vs <- vc$vcov[vc$grp == "patient"]; vr <- vc$vcov[vc$grp == "physio"]
ve <- vc$vcov[vc$grp == "Residual"]
E$ex.A06 <- list(icc = vs / (vs + vr + ve), var_subject = vs, var_rater = vr, var_error = ve)

# ---- A07: Bland-Altman, B = ruler, A = planimetry; bias t CI; exact limit CIs (noncentral t, Carkeet 2015)
d <- w$ruler - w$planimetry; nb <- length(d); mb <- mean(d); sb <- sd(d); tq <- qt(0.975, nb - 1)
qn <- qt(c(0.025, 0.975), nb - 1, ncp = z975 * sqrt(nb)) / sqrt(nb)
E$ex.A07 <- list(bias = mb, sd = sb, lower = mb - z975 * sb, upper = mb + z975 * sb,
                 bias_ci_low = mb - tq * sb / sqrt(nb), bias_ci_high = mb + tq * sb / sqrt(nb),
                 lower_ci_low = mb - sb * qn[2], lower_ci_high = mb - sb * qn[1],
                 upper_ci_low = mb + sb * qn[1], upper_ci_high = mb + sb * qn[2])

# ---- A08: repeated-measures limits, true value varies, paired replicates (Bland & Altman 2007, unequal m_i)
bp <- rd("ds.bp_devices_long"); bp$d <- bp$wrist - bp$cuff
av <- anova(lm(d ~ factor(patient), data = bp)); msb <- av[1, "Mean Sq"]; msw <- av[2, "Mean Sq"]
mi <- as.vector(table(bp$patient)); N <- sum(mi); np <- length(mi); lam <- (N^2 - sum(mi^2)) / ((np - 1) * N)
s2b <- (msb - msw) / lam; if (s2b < 0) stop("negative between component: example data not as designed")
sd8 <- sqrt(s2b + msw); b8 <- mean(bp$d)
E$ex.A08 <- list(bias = b8, sd = sd8, lower = b8 - z975 * sd8, upper = b8 + z975 * sd8, msb = msb, msw = msw)

# ---- A09: Lin's CCC (n denominators), Fisher-z interval with Lin's (1989) variance; Pearson r separately
x <- w$nurse1; y <- w$nurse2; nc <- length(x)
sx2 <- mean((x - mean(x))^2); sy2 <- mean((y - mean(y))^2); sxy <- mean((x - mean(x)) * (y - mean(y)))
rc <- 2 * sxy / (sx2 + sy2 + (mean(x) - mean(y))^2); rr <- sxy / sqrt(sx2 * sy2); uu <- (mean(x) - mean(y)) / (sx2 * sy2)^0.25
vz <- ((1 - rr^2) * rc^2 / ((1 - rc^2) * rr^2) + 2 * rc^3 * (1 - rc) * uu^2 / (rr * (1 - rc^2)^2) -
       rc^4 * uu^4 / (2 * rr^2 * (1 - rc^2)^2)) / (nc - 2)
same(rr, cor(x, y), "r")
E$ex.A09 <- list(ccc = rc, ci_low = tanh(atanh(rc) - z975 * sqrt(vz)), ci_high = tanh(atanh(rc) + z975 * sqrt(vz)),
                 r = cor(x, y))

# ---- A09 (SEM / MDC): residual SEM = sqrt(MSE) of the wounds x nurses two-way ANOVA; MDC95 = z sqrt(2) SEM
lg <- data.frame(y = as.vector(X), s = factor(rep(seq_len(nw), mw)), o = factor(rep(seq_len(mw), each = nw)))
a9 <- anova(lm(y ~ s + o, data = lg)); sem <- sqrt(a9["Residuals", "Mean Sq"]); same(sem^2, mse, "MSE")
E$ex.A09m <- list(sem = sem, mdc = z975 * sqrt(2) * sem)

E$`_versions` <- list(R = R.version.string, irr = as.character(packageVersion("irr")),
                      lme4 = as.character(packageVersion("lme4")))
cat(jsonlite::toJSON(E, digits = I(17), auto_unbox = TRUE, pretty = TRUE))
