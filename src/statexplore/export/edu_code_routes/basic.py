"""Tests without a regression model: t-tests, correlation, proportions, rank tests, bootstrap, equivalence."""
from __future__ import annotations

from .common import (RecordError, RecordView, alt_text, begin, boolr, data_block, need_opt, num, ordinal_positions,
                     r_str, rvec_str)

EX = "EXACT_EQUIVALENT"
DIFF = "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"


def _xvar(nm, n):
    return nm.dollar("your_data", n)


def _shapiro(x: str) -> str:
    return (f"if (length({x}) >= 3 && length({x}) <= 5000) print(shapiro.test({x}))   "
            "# normality screen (not proof)")


# ------------------------------------------------------------------------------------------------------- t-tests

def t_one_sample(rv: RecordView):
    y = rv.one("dependent")
    s, nm = begin(rv, "edu.t_one_sample", EX, "one-sample t-test")
    data_block(s, nm, rv, [y], complete=[y], n_check=rv.n_used)
    mu, alt, conf = num(need_opt(rv, "mu")), need_opt(rv, "alternative"), num(need_opt(rv, "conf"))
    x = _xvar(nm, y)
    s.add("Fit", f"x <- {x}",
          f"test <- t.test(x, mu = {mu}, alternative = {r_str(alt)}, conf.level = {conf})")
    s.add("Results", "test                      # t, df, p-value, confidence interval for the mean",
          "c(n = length(x), mean = mean(x), sd = sd(x))",
          f"cohens_d <- (mean(x) - {mu}) / sd(x); cohens_d   # standardized difference from the test value")
    s.add("Diagnostics", _shapiro("x"), "qqnorm(x); qqline(x)")
    s.add("Plot", "hist(x, main = \"Distribution\", xlab = " + r_str(y) + f"); abline(v = {mu}, lty = 2)")
    s.explain("t.test(x, mu = ...)", f"One-sample t-test of the mean against {mu}; {alt_text(alt)}, "
              f"{float(conf):.0%} interval for the mean.")
    s.explain("cohens_d", "Cohen's d = (mean - test value) / SD.")
    s.meta["omitted"] = "the noncentral-t confidence intervals of d and Hedges' g (see Full reproducibility code)"
    return s


def t_independent(rv: RecordView, welch: bool | None = None):
    y, g = rv.one("dependent"), rv.one("group")
    welch = rv.key == "t_welch" if welch is None else welch
    s, nm = begin(rv, f"edu.{rv.key}", EX, "Welch t-test" if welch else "independent-samples t-test (Student)")
    data_block(s, nm, rv, [y, g], complete=[y, g], n_check=rv.n_used)
    alt, conf = need_opt(rv, "alternative"), num(need_opt(rv, "conf"))
    s.need("car")
    f = f"{nm.s(y)} ~ {nm.s(g)}"
    s.add("Fit", f"test <- t.test({f}, data = your_data, var.equal = {boolr(not welch)},",
          f"  alternative = {r_str(alt)}, conf.level = {conf})")
    s.add("Results", "test   # difference = first level minus second level",
          f"aggregate({f}, data = your_data, FUN = function(v) c(n = length(v), mean = mean(v), sd = sd(v)))")
    s.add("Diagnostics", f"car::leveneTest({f}, data = your_data, center = median)   # equal-variance screen",
          f"by({_xvar(nm, y)}, {_xvar(nm, g)}, function(v) if (length(v) >= 3 && length(v) <= 5000) "
          "shapiro.test(v)$p.value)")
    s.add("Plot", f"boxplot({f}, data = your_data)")
    s.explain(f"t.test(y ~ group, var.equal = {boolr(not welch)})",
              ("Welch test: variances are not assumed equal (Welch-Satterthwaite df)." if welch else
               "Student test: equal variances assumed (pooled SD, df = n - 2).")
              + f" {alt_text(alt)}; difference = {rv.var(g).levels[0] if rv.var(g).levels else 'first'} minus the "
              "second group.")
    s.explain("car::leveneTest(..., center = median)", "Brown-Forsythe test of equal variances (a screen, not proof).")
    s.meta["omitted"] = "Cohen's d / Hedges' g with exact noncentral-t intervals (see Full reproducibility code)"
    return s


def t_paired(rv: RecordView):
    a, b = rv.one("first"), rv.one("second")
    s, nm = begin(rv, "edu.t_paired", EX, "paired-samples t-test")
    data_block(s, nm, rv, [a, b], complete=[a, b], n_check=rv.n_used)
    alt, conf = need_opt(rv, "alternative"), num(need_opt(rv, "conf"))
    s.add("Fit", f"test <- t.test({_xvar(nm, a)}, {_xvar(nm, b)}, paired = TRUE, alternative = {r_str(alt)}, "
          f"conf.level = {conf})")
    s.add("Results", "test   # mean of the differences first - second, with its interval",
          f"diffs <- {_xvar(nm, a)} - {_xvar(nm, b)}",
          "c(pairs = length(diffs), mean_difference = mean(diffs), sd_difference = sd(diffs),",
          "  cohens_dz = mean(diffs) / sd(diffs))")
    s.add("Diagnostics", _shapiro("diffs"), "qqnorm(diffs); qqline(diffs)")
    s.add("Plot", "hist(diffs, main = \"Paired differences\"); abline(v = 0, lty = 2)")
    s.explain("t.test(first, second, paired = TRUE)", "Paired t-test = one-sample t-test of the within-pair "
              f"differences (first minus second); {alt_text(alt)}.")
    s.meta["omitted"] = "the noncentral-t intervals of d_z / g_z (see Full reproducibility code)"
    return s


# ------------------------------------------------------------------------------------------------- correlation

def cor_pair(rv: RecordView):
    x, y = rv.one("x"), rv.one("y")
    method, conf = need_opt(rv, "method"), num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.cor_pair", EX, f"{method.capitalize()} correlation")
    data_block(s, nm, rv, [x, y], complete=[x, y], n_check=rv.n_used)
    ordinal_positions(s, nm, rv, [x, y])
    L = [f"x <- {_xvar(nm, x)}; y <- {_xvar(nm, y)}"]
    if method == "pearson":
        L.append(f"test <- cor.test(x, y, method = \"pearson\", conf.level = {conf})")
    else:
        L.append("exact <- !anyDuplicated(x) && !anyDuplicated(y)   # exact p only without ties")
        if method == "kendall":
            L.append("if (exact && length(x) >= 50) exact <- FALSE   # R's exact limit for Kendall")
        L.append(f"test <- cor.test(x, y, method = {r_str(method)}, exact = exact, continuity = FALSE)")
    s.add("Fit", *L)
    s.add("Results", "test" + ("   # r, t on n - 2 df, p, Fisher-z interval" if method == "pearson" else
                               "   # coefficient, statistic and p (no interval for rank correlations)"))
    s.add("Plot", f"plot(x, y, xlab = {r_str(x)}, ylab = {r_str(y)})" +
          ("; abline(lm(y ~ x), lty = 2)" if method == "pearson" else ""))
    s.explain("cor.test(...)", f"{method.capitalize()} correlation with its test" +
              (" and Fisher-z confidence interval." if method == "pearson" else
               "; continuity = FALSE as StatExplore (no continuity correction)."))
    return s


def cor_partial(rv: RecordView):
    x, y, z = rv.one("x"), rv.one("y"), rv.names("controls")
    method, conf = need_opt(rv, "method"), num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.cor_partial", EX, f"partial {method} correlation")
    data_block(s, nm, rv, [x, y, *z], complete=[x, y, *z], n_check=rv.n_used)
    ordinal_positions(s, nm, rv, [x, y, *z])
    s.need("ppcor")
    zc = rvec_str([nm.r[c] for c in z])
    s.add("Fit", f"test <- ppcor::pcor.test({_xvar(nm, x)}, {_xvar(nm, y)}, your_data[, {zc}, drop = FALSE], "
          f"method = {r_str(method)})")
    L = ["test   # estimate = partial correlation, statistic, p-value (df = n - 2 - k)"]
    if method == "pearson":
        L += [f"k <- {len(z)}; n <- nrow(your_data); zc <- qnorm(1 - (1 - {conf}) / 2)",
              "tanh(atanh(test$estimate) + c(-1, 1) * zc / sqrt(n - 3 - k))   # Fisher-z interval"]
    s.add("Results", *L)
    s.add("Plot", f"plot(resid(lm({nm.s(x)} ~ ., data = your_data[, c({nm.q(x)}, {zc[2:-1]})])), "
          f"resid(lm({nm.s(y)} ~ ., data = your_data[, c({nm.q(y)}, {zc[2:-1]})])), xlab = \"x | controls\", "
          "ylab = \"y | controls\")   # residual-residual plot")
    s.explain("ppcor::pcor.test(x, y, controls)", "Correlation of x and y after removing the linear effect of the "
              "control variables from both.")
    return s


def cor_matrix(rv: RecordView):
    vs = rv.names("variables")
    method, adjust = need_opt(rv, "method"), need_opt(rv, "adjust")
    s, nm = begin(rv, "edu.cor_matrix", EX, f"{method} correlation matrix")
    data_block(s, nm, rv, vs, complete=None, n_check=None,
               rows_note="Pairwise deletion: each pair uses its own complete rows (no listwise step).")
    ordinal_positions(s, nm, rv, vs)
    s.need("psych")
    s.add("Fit", f"ct <- psych::corr.test(your_data[, {rvec_str([nm.r[v] for v in vs])}], use = \"pairwise\", "
          f"method = {r_str(method)}, adjust = {r_str(adjust)})")
    s.add("Results", "ct$r   # correlations", "ct$n   # pairwise sample sizes",
          "ct$p   # lower triangle: unadjusted p; upper triangle: adjusted p (" + adjust + ")")
    s.add("Plot", "pairs(your_data)")
    s.explain("psych::corr.test(..., use = \"pairwise\")", "All pairwise correlations with tests; the upper "
              f"triangle of p is adjusted for multiple testing ({adjust}).")
    return s


# ------------------------------------------------------------------------------------------------- proportions

def _event_label(rv: RecordView, slots: tuple[str, ...]) -> str:
    code = need_opt(rv, "event")
    for sl in slots:
        for n in rv.roles.get(sl) or []:
            v = rv.var(n)
            for c, lab in zip(v.codes, v.labels):
                if c == code or (isinstance(c, float) and isinstance(code, (int, float)) and c == float(code)) \
                        or str(c) == str(code):
                    return lab
    raise RecordError("the recorded event category is not a category of the analysed variable")


def _group_pair(rv: RecordView, slot="group", k1="group1", k2="group2") -> tuple[str, str]:
    v = rv.var(rv.one(slot))
    a, b = rv.options.get(k1), rv.options.get(k2)
    if a is None:
        if len(v.labels) != 2:
            raise RecordError("two groups were not recorded")
        return v.labels[0], v.labels[1]

    def lab(code):
        for c, lb in zip(v.codes, v.labels):
            if c == code or str(c) == str(code) or (isinstance(code, (int, float)) and c == float(code)):
                return lb
        raise RecordError("a recorded group is not a category of the grouping variable")
    return lab(a), lab(b)


def prop_one(rv: RecordView, exact: bool | None = None):
    y = rv.one("outcome")
    exact = rv.key == "binom_exact" if exact is None else exact
    s, nm = begin(rv, f"edu.{rv.key}", EX, "exact binomial test" if exact else "one-proportion score test")
    data_block(s, nm, rv, [y], complete=[y], n_check=rv.n_used)
    ev = _event_label(rv, ("outcome",))
    p0, alt, conf = num(need_opt(rv, "p0")), need_opt(rv, "alternative"), num(need_opt(rv, "conf"))
    s.add("Fit", f"event <- {r_str(ev)}   # the event category; every other category counts as non-event",
          f"k <- sum(as.character({_xvar(nm, y)}) == event); n <- nrow(your_data)",
          (f"test <- binom.test(k, n, p = {p0}, alternative = {r_str(alt)}, conf.level = {conf})" if exact else
           f"test <- prop.test(k, n, p = {p0}, alternative = {r_str(alt)}, conf.level = {conf}, "
           f"correct = {boolr(need_opt(rv, 'correct'))})"))
    s.add("Results", "test   # observed proportion k / n, p-value and " +
          ("Clopper-Pearson interval" if exact else "Wilson score interval"))
    s.add("Plot", f"barplot(table({_xvar(nm, y)}), main = " + r_str(y) + ")")
    s.explain("binom.test(k, n, p)" if exact else "prop.test(k, n, p, correct = ...)",
              "Exact binomial test with the Clopper-Pearson interval." if exact else
              "Score (chi-square) test of p = p0 with the Wilson interval; the continuity correction is set as "
              "recorded.")
    return s


def prop_two(rv: RecordView):
    y, g = rv.one("outcome"), rv.one("group")
    s, nm = begin(rv, "edu.prop_two", EX, "two independent proportions")
    data_block(s, nm, rv, [y, g], complete=[y, g], n_check=None)
    ev = _event_label(rv, ("outcome",))
    l1, l2 = _group_pair(rv)
    alt, conf = need_opt(rv, "alternative"), num(need_opt(rv, "conf"))
    s.add("Fit", f"event <- {r_str(ev)}; groups <- c({r_str(l1)}, {r_str(l2)})",
          f"your_data <- your_data[as.character({_xvar(nm, g)}) %in% groups, , drop = FALSE]   # the two compared groups",
          f"stopifnot(nrow(your_data) == {int(rv.n_used)})" if rv.n_used is not None else "",
          f"events <- sapply(groups, function(l) sum(as.character({_xvar(nm, g)}) == l & "
          f"as.character({_xvar(nm, y)}) == event))",
          f"n <- sapply(groups, function(l) sum(as.character({_xvar(nm, g)}) == l))",
          f"test <- prop.test(events, n, alternative = {r_str(alt)}, conf.level = {conf}, "
          f"correct = {boolr(need_opt(rv, 'correct'))})")
    s.add("Results", "test   # pooled score test; the interval is the Wald interval of p1 - p2",
          "p <- events / n; c(risk_difference = p[[1]] - p[[2]], risk_ratio = p[[1]] / p[[2]],",
          "  odds_ratio = (p[[1]] / (1 - p[[1]])) / (p[[2]] / (1 - p[[2]])))")
    s.add("Plot", "barplot(p, ylim = c(0, 1), ylab = \"proportion with the event\")")
    s.explain("prop.test(events, n)", f"Compares the event proportions of {l1} and {l2} (difference = first "
              "minus second).")
    s.meta["omitted"] = "the Newcombe interval and the log-scale ratio intervals (see Full reproducibility code)"
    return s


def gof_chisq(rv: RecordView):
    from ...analysis.categorical import parse_probs

    y = rv.one("variable")
    v = rv.var(y)
    s, nm = begin(rv, "edu.gof_chisq", EX, "chi-square goodness of fit")
    data_block(s, nm, rv, [y], complete=[y], n_check=rv.n_used, factors=[])
    probs = parse_probs(rv.options.get("probs", ""), len(v.labels))
    pv = f"rep(1 / {len(v.labels)}, {len(v.labels)})" if probs is None else "c(" + ", ".join(num(p) for p in probs) + ")"
    s.add("Fit", f"counts <- table(factor({_xvar(nm, y)}, levels = {rvec_str(v.labels)}))   # unobserved categories = 0",
          f"test <- chisq.test(counts, p = {pv})")
    s.add("Results", "test; test$expected; test$residuals   # Pearson residuals",
          "sqrt(unname(test$statistic) / sum(counts))   # Cohen's w")
    s.add("Plot", "barplot(rbind(observed = counts, expected = test$expected), beside = TRUE, legend.text = TRUE)")
    s.explain("chisq.test(counts, p = ...)", "Pearson chi-square test of the observed counts against the "
              + ("equal" if probs is None else "prespecified") + " probabilities, df = k - 1.")
    return s


def mcnemar(rv: RecordView):
    a, b = rv.one("first"), rv.one("second")
    s, nm = begin(rv, "edu.mcnemar", EX, "McNemar test (paired binary)")
    data_block(s, nm, rv, [a, b], complete=[a, b], n_check=rv.n_used, factors=[])
    ev = _event_label(rv, ("first", "second"))
    exact = need_opt(rv, "method") == "exact"
    L = [f"event <- {r_str(ev)}",
         f"first <- as.character({_xvar(nm, a)}) == event; second <- as.character({_xvar(nm, b)}) == event",
         "tab <- table(first = factor(first, c(TRUE, FALSE)), second = factor(second, c(TRUE, FALSE)))",
         "b <- tab[\"TRUE\", \"FALSE\"]; c <- tab[\"FALSE\", \"TRUE\"]   # discordant pairs"]
    if exact:
        L.append("test <- binom.test(b, b + c, 0.5)   # exact McNemar test")
    else:
        L.append(f"test <- mcnemar.test(tab, correct = {boolr(need_opt(rv, 'correct'))})")
    s.add("Fit", *L)
    s.add("Results", "tab; test", "c(paired_risk_difference = (b - c) / sum(tab), matched_odds_ratio = b / c)")
    s.add("Plot", "mosaicplot(tab, main = \"Paired outcomes\")")
    s.explain("binom.test(b, b + c, 0.5)" if exact else "mcnemar.test(tab)",
              "Only the discordant pairs (event in one measurement only) carry information about a change.")
    return s


def cochran_q(rv: RecordView):
    cs = rv.names("conditions")
    s, nm = begin(rv, "edu.cochran_q", EX, "Cochran's Q test")
    data_block(s, nm, rv, cs, complete=cs, n_check=rv.n_used, factors=[])
    ev = _event_label(rv, ("conditions",))
    s.add("Fit", f"event <- {r_str(ev)}",
          f"Y <- sapply(your_data[, {rvec_str([nm.r[c] for c in cs])}], function(v) as.integer(as.character(v) == event))",
          "k <- ncol(Y); C <- colSums(Y); R <- rowSums(Y); N <- sum(Y)",
          "Q <- (k - 1) * (k * sum(C^2) - N^2) / (k * sum(R) - sum(R^2))   # Cochran's Q (no base-R function)",
          "p <- pchisq(Q, df = k - 1, lower.tail = FALSE)")
    s.add("Results", "c(Q = Q, df = k - 1, p = p)", "colMeans(Y)   # proportion with the event per condition")
    s.add("Plot", "barplot(colMeans(Y), ylim = c(0, 1), ylab = \"proportion with the event\")")
    s.explain("Q <- ...", "Cochran's Q compares k matched binary conditions; written out because base R has no "
              "function for it (chi-square, df = k - 1).")
    s.meta["omitted"] = "the optional pairwise McNemar family (see Full reproducibility code)"
    return s


# ------------------------------------------------------------------------------------------------ rank tests

def _rank_exact_arg(method: str) -> str:
    return {"auto": "NULL", "exact": "TRUE", "asymptotic": "FALSE"}.get(method, "NULL")


def sign_test(rv: RecordView):
    paired = rv.key == "sign_paired"
    s, nm = begin(rv, f"edu.{rv.key}", EX, "sign test" + (" (paired)" if paired else ""))
    alt, conf = need_opt(rv, "alternative"), num(need_opt(rv, "conf"))
    if paired:
        a, b = rv.one("first"), rv.one("second")
        data_block(s, nm, rv, [a, b], complete=[a, b], n_check=rv.n_used)
        ordinal_positions(s, nm, rv, [a, b])
        s.add("Fit", f"d <- {_xvar(nm, a)} - {_xvar(nm, b)}   # differences first - second")
    else:
        y = rv.one("dependent")
        data_block(s, nm, rv, [y], complete=[y], n_check=rv.n_used)
        if ordinal_positions(s, nm, rv, [y]):
            raise RecordError("one-sample rank tests of ordinal variables use a category-position reference value; "
                              "use the Full reproducibility code")
        s.add("Fit", f"d <- {_xvar(nm, y)} - {num(need_opt(rv, 'mu'))}   # differences from the reference value")
    s.add("Fit", "pos <- sum(d > 0); nonzero <- sum(d != 0)   # zero differences are dropped",
          f"test <- binom.test(pos, nonzero, 0.5, alternative = {r_str(alt)}, conf.level = {conf})")
    s.add("Results", "c(n = length(d), zeros = sum(d == 0), positive = pos, negative = nonzero - pos)",
          "test   # exact binomial p; the interval is for P(difference > 0 | difference != 0)")
    s.add("Plot", "hist(d, main = \"Differences\"); abline(v = 0, lty = 2)")
    s.explain("binom.test(pos, nonzero, 0.5)", "Sign test: the number of positive differences among the nonzero "
              "ones is binomial(nonzero, 0.5) under the null.")
    return s


def signed_rank(rv: RecordView):
    paired = rv.key == "wilcoxon_paired"
    s, nm = begin(rv, f"edu.{rv.key}", EX, "Wilcoxon signed-rank test" + (" (paired)" if paired else ""))
    alt, method = need_opt(rv, "alternative"), need_opt(rv, "method")
    if paired:
        a, b = rv.one("first"), rv.one("second")
        data_block(s, nm, rv, [a, b], complete=[a, b], n_check=rv.n_used)
        ordinal_positions(s, nm, rv, [a, b])
        s.add("Fit", f"d <- {_xvar(nm, a)} - {_xvar(nm, b)}")
    else:
        y = rv.one("dependent")
        data_block(s, nm, rv, [y], complete=[y], n_check=rv.n_used)
        if ordinal_positions(s, nm, rv, [y]):
            raise RecordError("one-sample rank tests of ordinal variables use a category-position reference value; "
                              "use the Full reproducibility code")
        s.add("Fit", f"d <- {_xvar(nm, y)} - {num(need_opt(rv, 'mu'))}")
    ex = _rank_exact_arg(method)
    if method == "exact":
        s.status = DIFF
        s.differences = ("With tied differences StatExplore uses the exact conditional distribution of the tied ranks; "
                         "wilcox.test() then falls back to the normal approximation. Without ties both are exact and "
                         "agree.")
    s.add("Fit", "d <- d[d != 0]   # zero differences are dropped before ranking (as StatExplore)",
          f"test <- wilcox.test(d, mu = 0, alternative = {r_str(alt)}, exact = {ex}, correct = FALSE)")
    s.add("Results", "test   # V = sum of the ranks of the positive differences",
          "V <- unname(test$statistic); n <- length(d); (2 * V - n * (n + 1) / 2) / (n * (n + 1) / 2)   "
          "# matched rank-biserial")
    s.add("Plot", "hist(d, main = \"Nonzero differences\"); abline(v = 0, lty = 2)")
    s.explain("wilcox.test(d, exact = ..., correct = FALSE)", "Signed-rank test; exact p for small untied data "
              "('auto'), otherwise the tie-corrected normal approximation without continuity correction.")
    return s


def mann_whitney(rv: RecordView):
    y, g = rv.one("dependent"), rv.one("group")
    s, nm = begin(rv, "edu.mann_whitney", EX, "Mann-Whitney U test")
    data_block(s, nm, rv, [y, g], complete=[y, g], n_check=None)
    ordinal_positions(s, nm, rv, [y])
    l1, l2 = _group_pair(rv)
    alt, method = need_opt(rv, "alternative"), need_opt(rv, "method")
    if method == "exact":
        s.status = DIFF
        s.differences = ("With ties StatExplore uses the exact conditional rank distribution; wilcox.test() then uses "
                         "the normal approximation.")
    s.add("Fit", f"x <- {_xvar(nm, y)}[as.character({_xvar(nm, g)}) == {r_str(l1)}]   # first group",
          f"z <- {_xvar(nm, y)}[as.character({_xvar(nm, g)}) == {r_str(l2)}]   # second group",
          f"test <- wilcox.test(x, z, alternative = {r_str(alt)}, exact = {_rank_exact_arg(method)}, correct = FALSE)")
    s.add("Results", "test   # W = U of the first group (ties count 1/2)",
          "U <- unname(test$statistic); c(prob_superiority = U / (length(x) * length(z)),",
          "  rank_biserial = 2 * U / (length(x) * length(z)) - 1)")
    s.add("Plot", "boxplot(list(x, z), names = c(" + r_str(l1) + ", " + r_str(l2) + "))")
    s.explain("wilcox.test(x, z)", f"Rank-sum test of {l1} versus {l2}; a test of stochastic ordering.")
    return s


def kruskal_wallis(rv: RecordView):
    y, g = rv.one("dependent"), rv.one("group")
    s, nm = begin(rv, f"edu.{rv.key}", EX, "Kruskal-Wallis test" if rv.key == "kruskal_wallis" else "Dunn post-hoc test")
    data_block(s, nm, rv, [y, g], complete=[y, g], n_check=rv.n_used)
    ordinal_positions(s, nm, rv, [y])
    f = f"{nm.s(y)} ~ {nm.s(g)}"
    s.add("Fit", f"test <- kruskal.test({f}, data = your_data)")
    s.add("Results", "test   # H (tie-corrected), df = k - 1",
          "H <- unname(test$statistic); k <- nlevels(your_data[[" + nm.q(g) + "]]); n <- nrow(your_data)",
          "(H - k + 1) / (n - k)   # epsilon-squared")
    if rv.key == "dunn":
        adj = need_opt(rv, "adjust")
        s.add("Results", "# Dunn's z tests on the pooled ranks of all groups (tie-corrected variance):",
              f"r <- rank({_xvar(nm, y)}); grp <- your_data[[{nm.q(g)}]]; N <- length(r)",
              "ties <- table(r); v <- N * (N + 1) / 12 - sum(ties^3 - ties) / (12 * (N - 1))",
              "pairs <- combn(levels(grp), 2)",
              "dunn <- data.frame(t(apply(pairs, 2, function(p) { a <- grp == p[1]; b <- grp == p[2]",
              "  z <- (mean(r[a]) - mean(r[b])) / sqrt(v * (1 / sum(a) + 1 / sum(b)))",
              "  c(z = z, p = 2 * pnorm(-abs(z))) })))",
              "dunn$comparison <- paste(pairs[1, ], \"-\", pairs[2, ])",
              f"dunn$p_adjusted <- p.adjust(dunn$p, method = {r_str(adj)}); dunn")
        s.explain("Dunn's test", "Pairwise z tests on the ranks of ALL groups, adjusted with " + adj + ".")
    s.add("Plot", f"boxplot({f}, data = your_data)")
    s.explain("kruskal.test(y ~ group)", "Rank-based comparison of k independent groups (chi-square, df = k - 1).")
    return s


def friedman(rv: RecordView):
    cs = rv.names("conditions")
    s, nm = begin(rv, "edu.friedman", EX, "Friedman test")
    data_block(s, nm, rv, cs, complete=cs, n_check=rv.n_used)
    ordinal_positions(s, nm, rv, cs)
    s.add("Fit", f"M <- as.matrix(your_data[, {rvec_str([nm.r[c] for c in cs])}])   # one row per block (participant)",
          "test <- friedman.test(M)")
    s.add("Results", "test", "unname(test$statistic) / (nrow(M) * (ncol(M) - 1))   # Kendall's W")
    s.add("Plot", "boxplot(M)")
    s.explain("friedman.test(M)", "Rank test of k related conditions within each complete block (tie-corrected).")
    return s


def ks_two_sample(rv: RecordView):
    y, g = rv.one("dependent"), rv.one("group")
    s, nm = begin(rv, "edu.ks_two_sample", EX, "two-sample Kolmogorov-Smirnov test")
    data_block(s, nm, rv, [y, g], complete=[y, g], n_check=None)
    ordinal_positions(s, nm, rv, [y])
    l1, l2 = _group_pair(rv)
    method = need_opt(rv, "method")
    s.add("Fit", f"x <- {_xvar(nm, y)}[as.character({_xvar(nm, g)}) == {r_str(l1)}]",
          f"z <- {_xvar(nm, y)}[as.character({_xvar(nm, g)}) == {r_str(l2)}]",
          "exact <- " + ({"auto": "if (anyDuplicated(c(x, z))) FALSE else NULL", "exact": "TRUE",
                          "asymptotic": "FALSE"}[method]) + "   # exact only for untied data",
          "test <- ks.test(x, z, exact = exact)")
    s.add("Results", "test   # D = largest distance between the two empirical CDFs (two-sided)")
    s.add("Plot", "plot(ecdf(x), main = \"Empirical CDFs\"); lines(ecdf(z), col = 2)")
    s.explain("ks.test(x, z)", "Compares the whole distributions of the two groups.")
    return s


def pairwise_wilcoxon(rv: RecordView):
    design, method, adj = need_opt(rv, "design"), need_opt(rv, "method"), need_opt(rv, "adjust")
    s, nm = begin(rv, "edu.pairwise_wilcoxon", EX, "pairwise Wilcoxon tests")
    if method == "exact":
        raise RecordError("forced exact pairwise tests use StatExplore's exact conditional distribution")
    ex = _rank_exact_arg(method)
    if design == "independent":
        y, g = rv.one("dependent"), rv.one("group")
        data_block(s, nm, rv, [y, g], complete=[y, g], n_check=rv.n_used)
        ordinal_positions(s, nm, rv, [y])
        s.add("Fit", f"grp <- your_data[[{nm.q(g)}]]; y <- {_xvar(nm, y)}; pairs <- combn(levels(grp), 2)",
              "res <- data.frame(t(apply(pairs, 2, function(p) { t <- wilcox.test(y[grp == p[1]], y[grp == p[2]],",
              f"  exact = {ex}, correct = FALSE); c(W = unname(t$statistic), p = t$p.value) }})))")
    else:
        cs = rv.names("conditions")
        data_block(s, nm, rv, cs, complete=cs, n_check=rv.n_used)
        ordinal_positions(s, nm, rv, cs)
        s.add("Fit", f"M <- as.matrix(your_data[, {rvec_str([nm.r[c] for c in cs])}]); pairs <- combn(colnames(M), 2)",
              "res <- data.frame(t(apply(pairs, 2, function(p) { d <- M[, p[2]] - M[, p[1]]; d <- d[d != 0]",
              f"  t <- wilcox.test(d, exact = {ex}, correct = FALSE); c(V = unname(t$statistic), p = t$p.value) }})))")
    s.add("Fit", "res$comparison <- paste(pairs[1, ], \"vs\", pairs[2, ])",
          f"res$p_adjusted <- p.adjust(res$p, method = {r_str(adj)})")
    s.add("Results", "res")
    s.explain("p.adjust(p, method = ...)", f"Multiplicity adjustment of the pairwise family ({adj}).")
    return s


# ---------------------------------------------------------------------------------------------- bootstrap

def bootstrap(rv: RecordView):
    key = rv.key
    s, nm = begin(rv, f"edu.{key}", EX, {"boot_mean": "bootstrap CI of a mean", "boot_paired":
                  "bootstrap CI of a paired mean difference", "boot_two_group":
                  "bootstrap CI of a difference of two means"}[key])
    B, seed, conf = int(need_opt(rv, "boot_draws")), int(need_opt(rv, "seed")), num(need_opt(rv, "conf"))
    if key == "boot_two_group":
        y, g = rv.one("dependent"), rv.one("group")
        data_block(s, nm, rv, [y, g], complete=[y, g], n_check=rv.n_used)
        s.add("Fit", f"lv <- levels(your_data[[{nm.q(g)}]])",
              f"a <- {_xvar(nm, y)}[your_data[[{nm.q(g)}]] == lv[1]]; b <- {_xvar(nm, y)}[your_data[[{nm.q(g)}]] == lv[2]]",
              f"set.seed({seed}, kind = \"Mersenne-Twister\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
              f"draws <- replicate({B}, mean(sample(a, replace = TRUE)) - mean(sample(b, replace = TRUE)))",
              "estimate <- mean(a) - mean(b)")
    else:
        if key == "boot_paired":
            a, b = rv.one("first"), rv.one("second")
            data_block(s, nm, rv, [a, b], complete=[a, b], n_check=rv.n_used)
            s.add("Fit", f"x <- {_xvar(nm, a)} - {_xvar(nm, b)}   # paired differences")
        else:
            y = rv.one("dependent")
            data_block(s, nm, rv, [y], complete=[y], n_check=rv.n_used)
            s.add("Fit", f"x <- {_xvar(nm, y)}")
        s.add("Fit", f"set.seed({seed}, kind = \"Mersenne-Twister\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")", f"draws <- replicate({B}, mean(sample(x, replace = TRUE)))",
              "estimate <- mean(x)")
    s.add("Results", "estimate",
          f"quantile(draws, c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2), type = 7)   # percentile interval")
    s.add("Plot", "hist(draws, main = \"Bootstrap distribution\"); abline(v = estimate, lty = 2)")
    s.meta["omitted"] = "the BCa interval and the draw diagnostics (see Full reproducibility code)"
    s.explain("replicate(B, mean(sample(x, replace = TRUE)))", f"Nonparametric bootstrap: {B} resamples of the "
              "rows with replacement; set.seed() with the recorded seed reproduces StatExplore's draws exactly.")
    return s


# ------------------------------------------------------------------------------------------- equivalence

def equivalence(rv: RecordView):
    key = rv.key
    design = need_opt(rv, "design")
    alpha = float(need_opt(rv, "alpha"))
    s, nm = begin(rv, f"edu.{key}", EX, "equivalence test (TOST)" if key == "equivalence_tost" else
                  "noninferiority test")
    if design == "one_sample":
        y = rv.one("dependent")
        data_block(s, nm, rv, [y], complete=[y], n_check=rv.n_used)
        s.add("Fit", f"x <- {_xvar(nm, y)}; ref <- {num(need_opt(rv, 'mu'))}   # reference value",
              "tt <- function(m, alt, level = 0.95) t.test(x, mu = ref + m, alternative = alt, conf.level = level)")
        est = "mean(x) - ref"
    elif design == "paired":
        a, b = rv.one("first"), rv.one("second")
        data_block(s, nm, rv, [a, b], complete=[a, b], n_check=rv.n_used)
        s.add("Fit", f"x <- {_xvar(nm, a)} - {_xvar(nm, b)}   # paired differences",
              "tt <- function(m, alt, level = 0.95) t.test(x, mu = m, alternative = alt, conf.level = level)")
        est = "mean(x)"
    else:
        y, g = rv.one("dependent"), rv.one("group")
        data_block(s, nm, rv, [y, g], complete=[y, g], n_check=None)
        l1, l2 = _group_pair(rv, k1="first_group", k2="second_group")
        s.add("Fit", f"a <- {_xvar(nm, y)}[as.character({_xvar(nm, g)}) == {r_str(l1)}]   # first group",
              f"b <- {_xvar(nm, y)}[as.character({_xvar(nm, g)}) == {r_str(l2)}]   # second group",
              "tt <- function(m, alt, level = 0.95) t.test(a, b, mu = m, alternative = alt, var.equal = FALSE,",
              "  conf.level = level)   # Welch")
        est = "mean(a) - mean(b)"
    if key == "equivalence_tost":
        lo, hi = num(need_opt(rv, "lower")), num(need_opt(rv, "upper"))
        s.add("Fit", f"lower <- {lo}; upper <- {hi}; alpha <- {num(alpha)}   # prespecified margins (raw units)",
              "p_lower <- tt(lower, \"greater\")$p.value   # H0: difference <= lower",
              "p_upper <- tt(upper, \"less\")$p.value      # H0: difference >= upper")
        s.add("Results", f"estimate <- {est}; estimate",
              "c(p_lower = p_lower, p_upper = p_upper, p_tost = max(p_lower, p_upper))   # equivalence: both < alpha",
              "tt(0, \"two.sided\", level = 1 - 2 * alpha)$conf.int   # inside (lower, upper) <=> equivalence")
        s.add("Plot", "ci <- tt(0, \"two.sided\", level = 1 - 2 * alpha)$conf.int",
              "plot(estimate, 1, xlim = range(c(ci, lower, upper)), yaxt = \"n\", ylab = \"\", xlab = \"difference\")",
              "segments(ci[1], 1, ci[2], 1); abline(v = c(lower, upper), lty = 2)")
        s.explain("two one-sided t-tests", "TOST: equivalence is concluded when both one-sided tests against the "
                  f"margins reject at alpha = {alpha:g}; the matching interval has level 1 - 2 alpha.")
    else:
        m = float(need_opt(rv, "margin"))
        direction = need_opt(rv, "direction")
        if direction not in ("higher_better", "lower_better"):
            raise RecordError("the noninferiority direction was not stated in this record")
        hb = direction == "higher_better"
        s.add("Fit", f"margin <- {num(m)}; alpha <- {num(alpha)}   # prespecified noninferiority margin (raw units)",
              f"test <- tt(margin, {r_str('greater' if hb else 'less')}, level = 1 - alpha)   # "
              + ("H0: difference <= margin" if hb else "H0: difference >= margin"))
        s.add("Results", f"estimate <- {est}; estimate", "test$p.value   # noninferiority if p < alpha",
              "tt(0, \"two.sided\", level = 1 - 2 * alpha)$conf.int   # two-sided (1 - 2 alpha) interval")
        s.explain("one-sided t-test against the margin", "Noninferiority: rejects 'worse by at least the margin' "
                  f"({'higher' if hb else 'lower'} values are better).")
    return s
