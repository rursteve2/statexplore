"""'Your analysis in R' for the v1.6.0 agreement routes A01-A09 (workstream C; registered through
extensions/ws_agreement, hook EDU_CODE_ROUTES). Concise, copy/export only (never executed by the app). Each route
recomputes the recorded estimand from the exported prepared data with transparent base-R formulas (lme4 for the
variance-component and LMM routes), the SAME options, category order and bootstrap rule (L'Ecuyer-CMRG stream from the
recorded seed), so the developer tests compare its numbers with the stored result in a fresh R process
(EXACT_EQUIVALENT). Comments name the equivalent CRAN package calls (irr, irrCAC, psych); those packages are not
bundled with StatExplore and are installed from CRAN by the user if wanted.
"""
from __future__ import annotations

from .common import RecordError, RecordView, begin, data_block, need_opt, num
from .rsafe import r_str, rvec_str

EX = "EXACT_EQUIVALENT"

BOOT = [
    "# Subject bootstrap exactly as StatExplore declares it: set.seed(seed, kind = \"L'Ecuyer-CMRG\"), replicate b draws",
    "# sample.int(n, n, replace = TRUE); invalid replicates are counted; more than 5 % invalid withholds the interval.",
    "boot_ci <- function(n, B, seed, stat, conf) {",
    "  set.seed(seed, kind = \"L'Ecuyer-CMRG\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
    "  reps <- vapply(seq_len(B), function(b) { v <- stat(sample.int(n, n, replace = TRUE)); if (is.finite(v)) v else NA_real_ },",
    "    numeric(1))",
    "  if (sum(is.na(reps)) > 0.05 * B) return(c(NA, NA))",
    "  quantile(reps, c((1 - conf) / 2, 1 - (1 - conf) / 2), type = 7, names = FALSE, na.rm = TRUE)",
    "}",
]


def _union(rv: RecordView, names: list[str]) -> tuple[list, list[str], dict[str, list[str | None]]]:
    """Union of the recorded category codes (first rater's order first) and each rater's label per union position."""
    codes: list = []
    for n in names:
        for c in rv.var(n).codes:
            if c not in codes:
                codes.append(c)
    per = {}
    disp: list[str] = [""] * len(codes)
    for n in names:
        v = rv.var(n)
        m = dict(zip(v.codes, v.labels))
        per[n] = [m.get(c) for c in codes]
        for i, c in enumerate(codes):
            if not disp[i] and c in m:
                disp[i] = m[c]
    return codes, disp, per


def _chr(xs: list[str | None]) -> str:
    return "c(" + ", ".join("NA" if x is None else r_str(x) for x in xs) + ")"


def _cat_matrix(s, nm, rv: RecordView, names: list[str], complete: bool) -> int:
    for n in names:
        if not rv.var(n).categorical:
            raise RecordError("a rater variable is not categorical")
    data_block(s, nm, rv, names, complete=names if complete else None, n_check=rv.n_used if complete else None,
               factors=[])
    codes, disp, per = _union(rv, names)
    s.add("Data", "# category index of every rating in the declared order (union of the raters' categories)",
          "X <- cbind(" + ", ".join(f"match({nm.dollar('your_data', n)}, {_chr(per[n])})" for n in names) + ")",
          f"K <- {len(codes)}; categories <- {rvec_str(disp)}")
    return len(codes)


def _num_matrix(s, nm, rv: RecordView, names: list[str]) -> None:
    data_block(s, nm, rv, names, complete=None, n_check=None, factors=[])
    cols = []
    for n in names:
        v = rv.var(n)
        if v.categorical:
            cols.append(f"c({', '.join(num(float(c)) for c in v.codes)})[match({nm.dollar('your_data', n)}, "
                        f"{rvec_str(v.labels)})]")
        else:
            cols.append(nm.dollar("your_data", n))
    s.add("Data", "X <- cbind(" + ", ".join(cols) + ")   # one column per rater / occasion (category labels -> codes)")


KAPPA_FN = [
    "kappa_w <- function(tab, w) {   # Cohen's kappa with agreement weights; Fleiss, Cohen & Everitt (1969) variances",
    "  n <- sum(tab); p <- tab / n; r <- rowSums(p); cc <- colSums(p)",
    "  po <- sum(w * p); pe <- sum(w * outer(r, cc)); k <- (po - pe) / (1 - pe)",
    "  wi <- as.vector(w %*% cc); wj <- as.vector(crossprod(w, r)); ws <- outer(wi, wj, \"+\")",
    "  v1 <- (sum(p * (w - ws * (1 - k))^2) - (k - pe * (1 - k))^2) / (n * (1 - pe)^2)",
    "  v0 <- (sum(outer(r, cc) * (w - ws)^2) - pe^2) / (n * (1 - pe)^2)",
    "  c(n = n, p_o = po, p_e = pe, kappa = k, se = sqrt(max(v1, 0)), se_null = sqrt(max(v0, 0)))",
    "}",
]


def kappa(rv: RecordView):
    names = rv.names("raters")
    w = need_opt(rv, "weights")
    s, nm = begin(rv, "edu.agree_kappa", EX, "percent agreement and Cohen's kappa")
    K = _cat_matrix(s, nm, rv, names, complete=True)
    conf = num(need_opt(rv, "conf"))
    if w == "custom":
        from ...analysis.agreement import parse_weights

        m = parse_weights(need_opt(rv, "custom_weights"), K)
        wl = f"w <- matrix(c({', '.join(num(x) for r in m for x in r)}), K, K, byrow = TRUE)   # custom agreement weights"
    else:
        wl = {"none": "w <- diag(K)   # unweighted", "linear": "w <- 1 - abs(outer(1:K, 1:K, \"-\")) / (K - 1)   # linear",
              "quadratic": "w <- 1 - outer(1:K, 1:K, \"-\")^2 / (K - 1)^2   # quadratic"}[w]
    s.add("Fit", "tab <- table(factor(X[, 1], levels = 1:K), factor(X[, 2], levels = 1:K))   # confusion matrix",
          "dimnames(tab) <- list(categories, categories); addmargins(tab)",
          "percent_agreement <- 100 * sum(diag(tab)) / sum(tab); percent_agreement",
          wl, *KAPPA_FN, "est <- kappa_w(unclass(tab), w); est",
          f"z <- qnorm(1 - (1 - {conf}) / 2); ci <- est[[\"kappa\"]] + c(-1, 1) * z * est[[\"se\"]]; ci",
          "z_test <- est[[\"kappa\"]] / est[[\"se_null\"]]; p <- 2 * pnorm(-abs(z_test)); c(z = z_test, p = p)")
    s.explain("kappa_w", "kappa = (p_o - p_e) / (1 - p_e); weights give partial credit to near-misses of ordered "
              "categories. Equivalent: irr::kappa2(X, \"unweighted\" / \"equal\" / \"squared\") (irr from CRAN).")
    if rv.opt("bootstrap"):
        s.add("Interval", *BOOT, f"boot <- boot_ci(nrow(X), {int(need_opt(rv, 'boot_b'))}, {int(need_opt(rv, 'seed'))},",
              "  function(i) kappa_w(unclass(table(factor(X[i, 1], levels = 1:K), factor(X[i, 2], levels = 1:K))), w)[[\"kappa\"]],",
              f"  {conf}); boot")
    s.explain("No universal benchmark", "Kappa depends on prevalence and marginal distributions; no fixed label "
              "(e.g. 'good') is implied.")
    return s


def multi(rv: RecordView):
    names = rv.names("raters")
    method = need_opt(rv, "method")
    s, nm = begin(rv, "edu.agree_multi", EX, "Fleiss' kappa" if method == "fleiss" else "Light's kappa")
    _cat_matrix(s, nm, rv, names, complete=False)
    conf = num(need_opt(rv, "conf"))
    s.add("Data", "X <- X[rowSums(!is.na(X)) > 0, , drop = FALSE]   # subjects without any rating are excluded")
    if method == "fleiss":
        s.add("Fit", "cnt <- t(apply(X, 1, function(x) tabulate(x[!is.na(x)], K)))   # ratings per category",
              "fleiss <- function(cnt) { n <- nrow(cnt); m <- sum(cnt[1, ]); pj <- colSums(cnt) / (n * m)",
              "  Pi <- (rowSums(cnt^2) - m) / (m * (m - 1)); (mean(Pi) - sum(pj^2)) / (1 - sum(pj^2)) }",
              "stopifnot(length(unique(rowSums(cnt))) == 1)   # the same number of ratings per subject",
              "kappa <- fleiss(cnt); kappa   # equivalent: irr::kappam.fleiss(X) (irr from CRAN)")
        stat = "function(i) fleiss(cnt[i, , drop = FALSE])"
        nexpr = "nrow(cnt)"
    else:
        s.add("Fit", "kappa2 <- function(a, b) { t <- table(factor(a, levels = 1:K), factor(b, levels = 1:K)) / length(a)",
              "  pe <- sum(rowSums(t) * colSums(t)); (sum(diag(t)) - pe) / (1 - pe) }",
              "light <- function(i) mean(combn(ncol(X), 2, function(pr) kappa2(X[i, pr[1]], X[i, pr[2]])))",
              "stopifnot(!anyNA(X))   # fully crossed raters",
              "kappa <- light(seq_len(nrow(X))); kappa   # equivalent: irr::kappam.light(X)")
        stat, nexpr = "light", "nrow(X)"
    if rv.opt("bootstrap"):
        s.add("Interval", *BOOT, f"boot <- boot_ci({nexpr}, {int(need_opt(rv, 'boot_b'))}, {int(need_opt(rv, 'seed'))}, "
              f"{stat}, {conf}); boot")
    s.explain("Fleiss vs Light", "Fleiss' kappa pools chance agreement over raters; Light's kappa averages pairwise "
              "Cohen kappas. They are different estimands, not interchangeable.")
    return s


def kripp(rv: RecordView):
    names = rv.names("raters")
    coef, metric = need_opt(rv, "coefficient"), need_opt(rv, "metric")
    conf = num(need_opt(rv, "conf"))
    if coef == "kripp" and metric in ("interval", "ratio"):
        s, nm = begin(rv, "edu.agree_kripp", EX, f"Krippendorff's alpha ({metric})")
        _num_matrix(s, nm, rv, names)
        s.add("Data", "vals <- sort(unique(X[!is.na(X)])); X <- matrix(match(X, vals), nrow(X)); K <- length(vals)")
    else:
        what = f"Krippendorff's alpha ({metric})" if coef == "kripp" else ("Gwet's AC1" if coef == "ac1" else "Gwet's AC2")
        s, nm = begin(rv, "edu.agree_kripp", EX, what)
        _cat_matrix(s, nm, rv, names, complete=False)
        s.add("Data", "vals <- seq_len(K)")
    s.add("Data", "cnt <- t(apply(X, 1, function(x) tabulate(x[!is.na(x)], K)))   # units x categories")
    if coef == "kripp":
        d2 = {"nominal": "1 - diag(K)",
              "ordinal": "outer(1:K, 1:K, Vectorize(function(c, k) (sum(nc[min(c, k):max(c, k)]) - (nc[c] + nc[k]) / 2)^2))",
              "interval": "outer(vals, vals, \"-\")^2",
              "ratio": "ifelse(outer(vals, vals, \"+\") == 0, 0, (outer(vals, vals, \"-\") / outer(vals, vals, \"+\"))^2)"}[metric]
        s.add("Fit", "kripp <- function(cnt) {   # Krippendorff (2011): coincidence matrix of pairable values",
              "  mu <- rowSums(cnt); cnt <- cnt[mu >= 2, , drop = FALSE]; mu <- mu[mu >= 2]",
              "  o <- crossprod(cnt / (mu - 1), cnt); diag(o) <- diag(o) - colSums(cnt / (mu - 1))",
              f"  nc <- rowSums(o); N <- sum(nc); d2 <- {d2}",
              "  1 - (sum(o * d2) / N) / (sum(outer(nc, nc) * d2) / (N * (N - 1))) }",
              f"alpha <- kripp(cnt); alpha   # equivalent: irr::kripp.alpha(t(X), {r_str(metric)}) (irr from CRAN)")
        if rv.opt("bootstrap"):
            s.add("Interval", *BOOT, "cntp <- cnt[rowSums(cnt) >= 2, , drop = FALSE]",
                  f"boot <- boot_ci(nrow(cntp), {int(need_opt(rv, 'boot_b'))}, {int(need_opt(rv, 'seed'))}, "
                  f"function(i) kripp(cntp[i, , drop = FALSE]), {conf}); boot")
        s.explain("cnt / (mu - 1)", "Each unit's pairs are weighted 1 / (m_u - 1), so units with more raters do not "
                  "count more than their pairable values; units with one rating drop out.")
    else:
        wt = "none" if coef == "ac1" else need_opt(rv, "ac2_weights")
        wl = {"none": "w <- diag(K)", "linear": "w <- 1 - abs(outer(1:K, 1:K, \"-\")) / (K - 1)",
              "quadratic": "w <- 1 - outer(1:K, 1:K, \"-\")^2 / (K - 1)^2",
              "ordinal": "m <- outer(1:K, 1:K, function(a, b) (abs(a - b) + 1) * abs(a - b) / 2); w <- 1 - m / max(m)"}[wt]
        s.add("Fit", wl, "cnt <- cnt[rowSums(cnt) > 0, , drop = FALSE]; n <- nrow(cnt); ri <- rowSums(cnt)",
              "sumq <- rowSums(cnt * (cnt %*% t(w) - 1)); two <- ri >= 2",
              "pa <- sum(sumq[two] / (ri[two] * (ri[two] - 1))) / sum(two)",
              "pik <- colMeans(cnt / ri); pe <- sum(w) * sum(pik * (1 - pik)) / (K * (K - 1))",
              "ac <- (pa - pe) / (1 - pe); ac   # equivalent: irrCAC::gwet.ac1.raw(X, weights = ...) (irrCAC from CRAN)",
              "pai <- ifelse(two, sumq / ifelse(two, ri * (ri - 1), 1), 0); aci <- (n / sum(two)) * (pai - pe * two) / (1 - pe)",
              "pei <- (sum(w) / (K * (K - 1))) * as.vector(cnt %*% (1 - pik)) / ri; acx <- aci - 2 * (1 - ac) * (pei - pe) / (1 - pe)",
              "se <- sqrt(sum((acx - ac)^2) / (n * (n - 1)))   # Gwet (2008), conditional on the raters",
              f"ci <- c(ac - qt(1 - (1 - {conf}) / 2, n - 1) * se, min(1, ac + qt(1 - (1 - {conf}) / 2, n - 1) * se)); ci")
    return s


def kendall(rv: RecordView):
    names = rv.names("raters")
    s, nm = begin(rv, "edu.agree_kendall", EX, "Kendall's W")
    _num_matrix(s, nm, rv, names)
    s.add("Fit", "X <- X[rowSums(!is.na(X)) > 0, , drop = FALSE]; stopifnot(!anyNA(X))   # complete rankings",
          "R <- apply(X, 2, rank); n <- nrow(R); m <- ncol(R); S <- sum((rowSums(R) - mean(rowSums(R)))^2)",
          "Tj <- sum(apply(R, 2, function(r) { t <- table(r); sum(t^3 - t) }))   # tie correction",
          "W <- 12 * S / (m^2 * (n^3 - n) - m * Tj); chi2 <- m * (n - 1) * W",
          "c(W = W, chi_square = chi2, df = n - 1, p = pchisq(chi2, n - 1, lower.tail = FALSE))",
          "# equivalent: irr::kendall(X, correct = TRUE) (irr from CRAN)")
    return s


def icc(rv: RecordView):
    names = rv.names("raters")
    model, typ, unit = need_opt(rv, "model"), need_opt(rv, "type"), need_opt(rv, "unit")
    if model == "oneway":
        typ = "agreement"
    conf = num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.agree_icc", EX, "intraclass correlation (McGraw & Wong)")
    _num_matrix(s, nm, rv, names)
    s.add("Fit", "X <- X[rowSums(!is.na(X)) > 0, , drop = FALSE]; stopifnot(!anyNA(X))   # balanced, complete",
          "n <- nrow(X); k <- ncol(X); gm <- mean(X)",
          "MSR <- k * sum((rowMeans(X) - gm)^2) / (n - 1); MSC <- n * sum((colMeans(X) - gm)^2) / (k - 1)",
          "MSE <- sum((X - outer(rowMeans(X), rep(1, k)) - outer(rep(1, n), colMeans(X)) + gm)^2) / ((n - 1) * (k - 1))",
          "MSW <- sum((X - rowMeans(X))^2) / (n * (k - 1)); a2 <- (1 - " + conf + ") / 2")
    if model == "oneway" or typ == "consistency":
        E = "MSW" if model == "oneway" else "MSE"
        df2 = "n * (k - 1)" if model == "oneway" else "(n - 1) * (k - 1)"
        est = f"(MSR - {E}) / (MSR + (k - 1) * {E})" if unit == "single" else f"(MSR - {E}) / MSR"
        ci = ("c((FL - 1) / (FL + k - 1), (FU - 1) / (FU + k - 1))" if unit == "single" else "c(1 - 1 / FL, 1 - 1 / FU)")
        s.add("Fit", f"icc <- {est}; icc", f"F0 <- MSR / {E}; FL <- F0 / qf(1 - a2, n - 1, {df2}); FU <- F0 * qf(1 - a2, {df2}, n - 1)",
              f"ci <- {ci}; ci   # exact F interval", f"p <- pf(F0, n - 1, {df2}, lower.tail = FALSE)")
    else:
        est = ("r1" if unit == "single" else "(MSR - MSE) / (MSR + (MSC - MSE) / n)")
        ci = "c(L, U)" if unit == "single" else "k * c(L, U) / (1 + (k - 1) * c(L, U))"
        s.add("Fit", "r1 <- (MSR - MSE) / (MSR + (k - 1) * MSE + k * (MSC - MSE) / n)", f"icc <- {est}; icc",
              "aa <- k * r1 / (n * (1 - r1)); bb <- 1 + k * r1 * (n - 1) / (n * (1 - r1))",
              "v <- (aa * MSC + bb * MSE)^2 / ((aa * MSC)^2 / (k - 1) + (bb * MSE)^2 / ((n - 1) * (k - 1)))",
              "Fs <- qf(1 - a2, n - 1, v); Fs2 <- qf(1 - a2, v, n - 1)",
              "L <- n * (MSR - Fs * MSE) / (Fs * (k * MSC + (k * n - k - n) * MSE) + n * MSR)",
              "U <- n * (Fs2 * MSR - MSE) / (k * MSC + (k * n - k - n) * MSE + n * Fs2 * MSR)",
              f"ci <- {ci}; ci   # approximate (McGraw & Wong 1996)", "p <- pf(MSR / MSE, n - 1, (n - 1) * (k - 1), lower.tail = FALSE)")
    s.explain("McGraw & Wong", "Model, type, unit and rater universe are declared; equivalent: psych::ICC(X) rows "
              "ICC1 / ICC2 / ICC3 (bundled psych) or irr::icc(X, model, type, unit).")
    return s


def icc_vc(rv: RecordView):
    y, sj, r = rv.one("score"), rv.one("id"), rv.one("rater")
    design, typ, unit = need_opt(rv, "design"), need_opt(rv, "type"), need_opt(rv, "unit")
    s, nm = begin(rv, "edu.agree_icc_vc", EX, "ICC from REML variance components")
    data_block(s, nm, rv, [y, sj, r], complete=[y, sj, r], n_check=None, factors=[])
    s.need("lme4")
    form = {"oneway": "y ~ 1 + (1 | s)", "crossed": "y ~ 1 + (1 | s) + (1 | r)", "fixed_raters": "y ~ r + (1 | s)"}[design]
    num_ = ("v[[\"s\"]]")
    den = ("(v[[\"s\"]] + (v[[\"r\"]] + v[[\"e\"]]) / kk)" if (design == "crossed" and typ == "agreement")
           else "(v[[\"s\"]] + v[[\"e\"]] / kk)")
    s.add("Fit", f"d <- data.frame(y = as.numeric({nm.dollar('your_data', y)}), s = factor(as.character({nm.dollar('your_data', sj)})),",
          f"  r = factor(as.character({nm.dollar('your_data', r)})))",
          "kk <- " + ("as.numeric(table(d$s))[1]   # ratings per subject (equal)" if unit == "average" else "1"),
          f"fit <- lme4::lmer({form}, data = d, REML = TRUE)",
          "vcf <- function(m) { vc <- as.data.frame(lme4::VarCorr(m)); c(s = vc$vcov[vc$grp == \"s\"],",
          "  r = if (any(vc$grp == \"r\")) vc$vcov[vc$grp == \"r\"] else 0, e = vc$vcov[vc$grp == \"Residual\"]) }",
          f"icc_of <- function(m) {{ v <- vcf(m); unname({num_} / {den}) }}", "icc <- icc_of(fit); icc",
          "lme4::isSingular(fit)   # TRUE: a variance component is on its boundary (0)")
    conf = num(need_opt(rv, "conf"))
    s.add("Interval", f"set.seed({int(need_opt(rv, 'seed'))}, kind = \"L'Ecuyer-CMRG\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
          "conv_ok <- function(m) { x <- m@optinfo$conv$lme4$messages; !length(x[!grepl(\"singular\", x, fixed = TRUE)]) }",
          f"bm <- suppressWarnings(lme4::bootMer(fit, function(m) if (conv_ok(m)) icc_of(m) else NA_real_, nsim = {int(need_opt(rv, 'boot_b'))},",
          "  type = \"parametric\", use.u = FALSE))",
          f"ci <- quantile(bm$t, c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2), type = 7, names = FALSE, na.rm = TRUE); ci")
    s.explain("ICC_vc", "Variance-component ICC (REML) for unbalanced / incomplete designs; a separate estimand from "
              "the balanced ANOVA ICC.")
    return s


def ba(rv: RecordView):
    a, b = rv.one("method_a"), rv.one("method_b")
    s, nm = begin(rv, "edu.agree_ba", EX, "Bland-Altman limits of agreement")
    data_block(s, nm, rv, [a, b], complete=[a, b], n_check=rv.n_used, factors=[])
    level, conf = num(need_opt(rv, "loa_level")), num(need_opt(rv, "conf"))
    A, B = nm.dollar("your_data", a), nm.dollar("your_data", b)
    dl = f"d <- log({B}) - log({A})   # log ratio" if rv.opt("scale") == "log_ratio" else f"d <- {B} - {A}   # B - A"
    s.add("Fit", dl, f"m <- ({A} + {B}) / 2; n <- length(d); bias <- mean(d); s <- sd(d)",
          f"z <- qnorm(1 - (1 - {level}) / 2); loa <- bias + c(-1, 1) * z * s; c(bias = bias, sd = s, lower = loa[1], upper = loa[2])",
          f"a2 <- (1 - {conf}) / 2; bias_ci <- bias + c(-1, 1) * qt(1 - a2, n - 1) * s / sqrt(n); bias_ci")
    if rv.opt("loa_ci") == "exact":
        s.add("Fit", "# exact limit intervals (Carkeet 2015): noncentral t with df n - 1, ncp z sqrt(n)",
              "q <- qt(c(a2, 1 - a2), n - 1, ncp = z * sqrt(n))   # R's noncentral t is accurate for ncp <= 37.62",
              "upper_ci <- bias + s * q / sqrt(n); lower_ci <- bias - s * rev(q) / sqrt(n); rbind(lower_ci, upper_ci)")
        from statistics import NormalDist

        zz = NormalDist().inv_cdf(1 - (1 - float(need_opt(rv, "loa_level"))) / 2)
        if rv.n_used is None or zz * float(rv.n_used) ** 0.5 > 37.62:
            s.status = "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
            s.head_notes[-1] = ("Status EQUIVALENT_ESTIMAND_DIFFERENT_METHOD: the exact limit intervals use R's qt(ncp =), "
                                "which is approximate for z sqrt(n) > 37.62; StatExplore integrates the noncentral t.")
            s.differences = ("Limit intervals: R's qt(ncp =) is approximate here (ncp > 37.62); StatExplore integrates "
                             "the noncentral t exactly. Bias, SD and limits are identical.")
    else:
        s.add("Fit", "se <- s * sqrt(1 / n + z^2 / (2 * (n - 1)))   # Bland & Altman (1999)",
              "lower_ci <- loa[1] + c(-1, 1) * qt(1 - a2, n - 1) * se; upper_ci <- loa[2] + c(-1, 1) * qt(1 - a2, n - 1) * se",
              "rbind(lower_ci, upper_ci)")
    s.add("Diagnostics", "summary(lm(d ~ m))$coefficients   # proportional bias (diagnostic only)",
          "summary(lm(abs(d) ~ m))$coefficients   # heteroscedasticity (diagnostic only)",
          "shapiro.test(d)")
    s.add("Plot", "plot(m, d, xlab = \"pair mean\", ylab = \"difference (B - A)\"); abline(h = c(bias, loa), lty = c(1, 2, 2))")
    return s


def ba_repeated(rv: RecordView):
    sj, a, b = rv.one("id"), rv.one("method_a"), rv.one("method_b")
    method = need_opt(rv, "method")
    s, nm = begin(rv, "edu.agree_ba_repeated", EX, "repeated-measures limits of agreement")
    data_block(s, nm, rv, [sj, a, b], complete=None, n_check=None, factors=[])
    level, conf = num(need_opt(rv, "loa_level")), num(need_opt(rv, "conf"))
    s.add("Fit", f"d0 <- data.frame(s = as.character({nm.dollar('your_data', sj)}), A = {nm.dollar('your_data', a)}, "
                 f"B = {nm.dollar('your_data', b)})", "d0 <- d0[!is.na(d0$s), ]", f"z <- qnorm(1 - (1 - {level}) / 2)")
    if method == "true_constant":
        s.add("Fit", "d0 <- d0[!(is.na(d0$A) & is.na(d0$B)), ]",
              "subj <- intersect(sort(unique(d0$s[!is.na(d0$A)])), unique(d0$s[!is.na(d0$B)]))",
              "stat <- function(ids) { d <- Reduce(rbind, lapply(seq_along(ids), function(j) cbind(d0[d0$s == ids[j], ], u = j)))",
              "  xa <- d[!is.na(d$A), ]; xb <- d[!is.na(d$B), ]; n <- length(ids)",
              "  ma <- tapply(xa$A, xa$u, mean); mb <- tapply(xb$B, xb$u, mean); dbar <- mb - ma",
              "  swa <- sum((xa$A - ma[as.character(xa$u)])^2) / (nrow(xa) - n); swb <- sum((xb$B - mb[as.character(xb$u)])^2) / (nrow(xb) - n)",
              "  if (!is.finite(swa)) swa <- 0; if (!is.finite(swb)) swb <- 0",
              "  v <- var(dbar) + (1 - mean(1 / tapply(xa$A, xa$u, length))) * swa + (1 - mean(1 / tapply(xb$B, xb$u, length))) * swb",
              "  bias <- mean(dbar); c(bias = bias, lower = bias - z * sqrt(v), upper = bias + z * sqrt(v)) }")
    elif method == "true_varies":
        s.add("Fit", "d0 <- d0[!is.na(d0$A) & !is.na(d0$B), ]; d0$d <- d0$B - d0$A; subj <- sort(unique(d0$s))",
              "stat <- function(ids) { d <- Reduce(rbind, lapply(seq_along(ids), function(j) cbind(d0[d0$s == ids[j], ], u = j)))",
              "  n <- length(ids); N <- nrow(d); mi <- as.numeric(table(factor(d$u, levels = seq_len(n)))); gm <- mean(d$d)",
              "  sm <- tapply(d$d, d$u, mean); msb <- sum(mi * (sm - gm)^2) / (n - 1)",
              "  msw <- sum((d$d - sm[as.character(d$u)])^2) / (N - n); lam <- (N^2 - sum(mi^2)) / ((n - 1) * N)",
              "  sdv <- sqrt(max((msb - msw) / lam, 0) + msw)   # Bland & Altman (2007), unequal replicates",
              "  c(bias = gm, lower = gm - z * sdv, upper = gm + z * sdv) }")
    else:
        s.need("lme4")
        s.add("Fit", "d0 <- d0[!is.na(d0$A) & !is.na(d0$B), ]; d0$d <- d0$B - d0$A; subj <- sort(unique(d0$s))",
              "stat <- function(ids) { d <- Reduce(rbind, lapply(seq_along(ids), function(j) cbind(d0[d0$s == ids[j], ], u = j)))",
              "  d$u <- factor(d$u); f <- lme4::lmer(d ~ 1 + (1 | u), data = d, REML = TRUE)",
              "  x <- f@optinfo$conv$lme4$messages; if (length(x[!grepl(\"singular\", x, fixed = TRUE)])) return(rep(NA_real_, 3))",
              "  vc <- as.data.frame(lme4::VarCorr(f)); sdv <- sqrt(sum(vc$vcov)); b0 <- unname(lme4::fixef(f)[1])",
              "  c(bias = b0, lower = b0 - z * sdv, upper = b0 + z * sdv) }")
    s.add("Fit", "est <- stat(subj); est")
    # results stored before v1.6.0 OWN-160-16 have no 'interval' option: they used the cluster bootstrap
    interval = rv.options.get("interval", "cluster_bootstrap")
    if interval == "cluster_bootstrap":
        s.add("Interval", "# NOT calibrated: this percentile interval under-covered (0.890 for 0.95) in MC-A08-FULL",
              f"set.seed({int(need_opt(rv, 'seed'))}, kind = \"L'Ecuyer-CMRG\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
              f"B <- {int(need_opt(rv, 'boot_b'))}; bd <- t(vapply(seq_len(B), function(b) tryCatch(suppressWarnings(",
              "  stat(subj[sample.int(length(subj), length(subj), replace = TRUE)])), error = function(e) rep(NA_real_, 3)), numeric(3)))",
              "ok <- rowSums(!is.finite(bd)) == 0",
              f"ci <- apply(bd[ok, , drop = FALSE], 2, quantile, probs = c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2), type = 7, names = FALSE); ci")
        s.explain("subject bootstrap", "Whole subjects are resampled: their replicates are never treated as independent.")
    elif method == "true_varies":
        s.add("Interval", "# MOVER (Zou 2013, Stat Methods Med Res 22:630-642) on the Bland & Altman (2007) estimates",
              f"a <- 1 - {conf}; n <- length(subj); mi <- as.numeric(table(d0$s)); N <- sum(mi); gm <- mean(d0$d)",
              "sm <- tapply(d0$d, d0$s, mean); msb <- sum(mi * (sm - gm)^2) / (n - 1)",
              "msw <- sum((d0$d - sm[d0$s])^2) / (N - n); lam <- (N^2 - sum(mi^2)) / ((n - 1) * N); sb <- (msb - msw) / lam",
              "se <- sqrt(max(sb, 0) * sum(mi^2) / N^2 + msw / N); b_ci <- gm + c(-1, 1) * qt(1 - a / 2, n - 1) * se",
              "if (sb >= 0) { t1 <- msb / lam; t2 <- (1 - 1 / lam) * msw; v <- t1 + t2",
              "  v_ci <- v + c(-1, 1) * sqrt(c((t1 * (1 - (n - 1) / qchisq(1 - a / 2, n - 1)))^2 + (t2 * (1 - (N - n) / qchisq(1 - a / 2, N - n)))^2,",
              "                               (t1 * ((n - 1) / qchisq(a / 2, n - 1) - 1))^2 + (t2 * ((N - n) / qchisq(a / 2, N - n) - 1))^2))",
              "} else { v <- msw; v_ci <- (N - n) * msw / qchisq(c(1 - a / 2, a / 2), N - n) }   # boundary: s2_between set to 0",
              "s <- sqrt(v); ls <- sqrt(max(v_ci[1], 0)); us <- sqrt(v_ci[2]); lo <- gm - z * s; up <- gm + z * s",
              "ci <- rbind(c(b_ci[1], lo - sqrt((gm - b_ci[1])^2 + z^2 * (us - s)^2), up - sqrt((gm - b_ci[1])^2 + z^2 * (s - ls)^2)),",
              "            c(b_ci[2], lo + sqrt((b_ci[2] - gm)^2 + z^2 * (s - ls)^2), up + sqrt((b_ci[2] - gm)^2 + z^2 * (us - s)^2))); ci")
        s.explain("MOVER", "Each limit's interval recovers the variance of the bias and of z x SD from their own "
                           "confidence limits (method of variance estimates recovery).")
    else:
        s.add("Interval", "# no interval: the MOVER is calibrated only for 'true value varies' (StatExplore withholds it)")
    return s


def ccc(rv: RecordView):
    x, y = rv.one("x"), rv.one("y")
    s, nm = begin(rv, "edu.agree_ccc", EX, "Lin's concordance correlation")
    data_block(s, nm, rv, [x, y], complete=[x, y], n_check=rv.n_used, factors=[])
    conf = num(need_opt(rv, "conf"))
    s.add("Fit", f"x <- {nm.dollar('your_data', x)}; y <- {nm.dollar('your_data', y)}; n <- length(x)",
          "sx2 <- mean((x - mean(x))^2); sy2 <- mean((y - mean(y))^2); sxy <- mean((x - mean(x)) * (y - mean(y)))   # n denominators",
          "ccc <- 2 * sxy / (sx2 + sy2 + (mean(x) - mean(y))^2); r <- sxy / sqrt(sx2 * sy2); u <- (mean(x) - mean(y)) / (sx2 * sy2)^0.25",
          "vz <- ((1 - r^2) * ccc^2 / ((1 - ccc^2) * r^2) + 2 * ccc^3 * (1 - ccc) * u^2 / (r * (1 - ccc^2)^2) -",
          "  ccc^4 * u^4 / (2 * r^2 * (1 - ccc^2)^2)) / (n - 2)   # Lin (1989)",
          f"ci <- tanh(atanh(ccc) + c(-1, 1) * qnorm(1 - (1 - {conf}) / 2) * sqrt(vz)); c(ccc = ccc, lower = ci[1], upper = ci[2])",
          f"cor.test(x, y, conf.level = {conf})   # Pearson r: association, not agreement")
    return s


def sem(rv: RecordView):
    src = need_opt(rv, "source")
    names = rv.names("scores")
    s, nm = begin(rv, "edu.agree_sem", EX, "standard error of measurement and MDC")
    zc = num(need_opt(rv, "mdc_conf"))
    if src == "reliability":
        data_block(s, nm, rv, names, complete=names, n_check=rv.n_used, factors=[])
        s.add("Fit", f"rel <- {num(need_opt(rv, 'reliability'))}   # declared: {need_opt(rv, 'reliability_source')}".replace("\n", " "),
              f"sem <- sd({nm.dollar('your_data', names[0])}) * sqrt(1 - rel); sem")
    else:
        _num_matrix(s, nm, rv, names)
        s.add("Fit", "X <- X[complete.cases(X), , drop = FALSE]; n <- nrow(X); k <- ncol(X); gm <- mean(X)",
              "MSE <- sum((X - outer(rowMeans(X), rep(1, k)) - outer(rep(1, n), colMeans(X)) + gm)^2) / ((n - 1) * (k - 1))",
              "sem <- sqrt(MSE); sem   # residual of the subjects x occasions ANOVA")
    s.add("Fit", f"mdc <- qnorm(1 - (1 - {zc}) / 2) * sqrt(2) * sem; mdc   # minimal detectable change, not an MCID")
    return s


def routes(Route):
    return [
        Route("agree_kappa", ("A01",), EX, kappa, "", configurations="unweighted, linear, quadratic, custom weights; FCE "
              "Wald CI; optional subject bootstrap"),
        Route("agree_multi", ("A02", "A04"), EX, multi, "", configurations="Fleiss or Light; subject bootstrap"),
        Route("agree_kripp", ("A03",), EX, kripp, "", configurations="Krippendorff nominal / ordinal / interval / ratio; "
              "Gwet AC1 / AC2 (linear, quadratic, ordinal)"),
        Route("agree_kendall", ("A04",), EX, kendall, ""),
        Route("agree_icc", ("A05", "A06"), EX, icc, "", configurations="one-way / two-way, agreement / consistency, "
              "single / average"),
        Route("agree_icc_vc", ("A06",), EX, icc_vc, "", configurations="one-way, crossed, fixed raters; seeded bootMer",
              packages=("lme4",)),
        Route("agree_ba", ("A07",), EX, ba, "", configurations="difference / log ratio; exact (n <= 370 at 95 %) or "
              "approximate limit CIs"),
        Route("agree_ba_repeated", ("A08",), EX, ba_repeated, "", configurations="true value constant / varies, LMM; "
              "MOVER (true value varies) or seeded subject bootstrap", packages=("lme4",)),
        Route("agree_ccc", ("A09",), EX, ccc, ""),
        Route("agree_sem", ("A09",), EX, sem, ""),
    ]
