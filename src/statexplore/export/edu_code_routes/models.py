"""Model-based analyses: ANOVA family, linear / robust / hierarchical regression, GLMs, logistic, ordinal,
multinomial, mediation, reliability and contingency tables."""
from __future__ import annotations

import re

from .common import RecordError, RecordView, begin, boolr, data_block, need_opt, num, r_str, rvec_str
from .rsafe import Names

EX = "EXACT_EQUIVALENT"
DIFF = "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
_ALIAS = re.compile(r"\bv\d{3,}\b")


def rhs(rv: RecordView, nm: Names, slot: str = "predictors") -> tuple[str, list[str]]:
    """(right-hand side, variables) of the recorded model, every variable as a quoted symbol. A program-built formula
    (an AMD transfer) is rewritten alias by alias; it never contains user text."""
    internal = rv.options.get("rhs")
    if internal:
        used: list[str] = []

        def sub(m):
            n = rv.name_of_alias(m.group(0))
            if n not in used:
                used.append(n)
            return nm.s(n)
        if re.search(r"[`\"'\;\n]", internal):
            raise RecordError("the recorded model formula contains unexpected characters")
        return _ALIAS.sub(sub, internal), used
    preds = rv.names(slot)
    mode = rv.options.get("interactions", "none")
    sy = [nm.s(p) for p in preds]
    if mode == "none" or len(preds) == 1:
        out = " + ".join(sy)
    elif mode == "two_way":
        out = f"({' + '.join(sy)})^2"
    else:
        out = " * ".join(sy)
    nl = rv.names("nonlinear")
    if nl:
        k = int(rv.options.get("nl_degree", 2))
        term = (f"poly({nm.s(nl[0])}, {k}, raw = TRUE)" if rv.options.get("nl_type", "poly") == "poly"
                else f"splines::ns({nm.s(nl[0])}, df = {k})")
        out = f"{out} + {term}" if out else term
    return out, preds + nl


def _complete_on(rv: RecordView) -> list[str]:
    return [rv.name_of_alias(a) for a in rv.options.get("complete_on") or []]


def _model_data(s, nm, rv, y_names: list[str], used: list[str], **kw):
    extra = [n for n in _complete_on(rv) if n not in y_names + used]
    cols = list(dict.fromkeys(y_names + used + extra))
    data_block(s, nm, rv, cols, complete=cols, n_check=rv.n_used, **kw)
    if extra:
        s.add("Data", f"# The AMD search's shared sample: complete on {len(extra)} further candidate variable(s); "
                      "keep only the model columns now", f"your_data <- droplevels(your_data[, "
                      f"{rvec_str([nm.r[c] for c in y_names + used])}, drop = FALSE])")
    return cols


def _std_lm_diag(s, fit="fit"):
    s.add("Diagnostics", f"par(mfrow = c(2, 2)); plot({fit}); par(mfrow = c(1, 1))   # residuals, Q-Q, scale-location, "
          "leverage", f"if (nobs({fit}) <= 5000) shapiro.test(residuals({fit}))   # normality screen of the residuals")


# ------------------------------------------------------------------------------------------------- ANOVA

def anova_between(rv: RecordView):
    y = rv.one("dependent")
    fs = rv.names("factors")
    ss = str(rv.options.get("ss_type", "3")) if len(fs) > 1 else "3"
    adj, conf = need_opt(rv, "adjust"), num(need_opt(rv, "conf"))
    s, nm = begin(rv, f"edu.{rv.key}", EX, "one-way ANOVA" if len(fs) == 1 else f"factorial ANOVA (Type {ss} SS)")
    data_block(s, nm, rv, [y, *fs], complete=[y, *fs], n_check=rv.n_used)
    s.need("afex", "emmeans", "car")
    terms = " * ".join(nm.s(f) for f in fs)
    if ss == "1":
        s.add("Fit", f"fit <- lm({nm.s(y)} ~ {terms}, data = your_data)",
              "anova(fit)   # Type I (sequential) sums of squares: the order of the factors matters")
        s.explain("anova(lm(...))", "Sequential (Type I) ANOVA, as recorded.")
        emm_fit = "fit"
    else:
        s.add("Fit", "your_data$id <- factor(seq_len(nrow(your_data)))   # one row per participant",
              f"fit <- afex::aov_car({nm.s(y)} ~ {terms} + Error(id), data = your_data, type = {ss},",
              "  anova_table = list(es = c(\"pes\", \"ges\")))",
              "fit   # F tests with partial and generalized eta-squared")
        s.explain("afex::aov_car(y ~ A * B + Error(id), type = 3)", f"Between-subjects ANOVA with Type {ss} sums of "
                  "squares and sum-to-zero contrasts (as SPSS); Error(id) names the participant.")
        emm_fit = "fit"
    L = []
    for f in fs:
        L += [f"emm <- emmeans::emmeans({emm_fit}, ~ {nm.s(f)})",
              f"summary(emm, level = {conf})   # estimated marginal means",
              f"summary(pairs(emm, adjust = {r_str(adj)}), infer = c(TRUE, TRUE), level = {conf})   # pairwise ({adj})"]
    s.add("Results", *L)
    s.add("Diagnostics", f"car::leveneTest({nm.s(y)} ~ interaction({', '.join(nm.s(f) for f in fs)}), "
          "data = your_data, center = median)",
          f"res <- residuals(lm({nm.s(y)} ~ {terms}, data = your_data)); qqnorm(res); qqline(res)")
    s.add("Plot", f"boxplot({nm.s(y)} ~ {' + '.join(nm.s(f) for f in fs)}, data = your_data)")
    s.explain("emmeans(fit, ~ factor); pairs(..., adjust = ...)", f"Marginal means and all pairwise comparisons "
              f"with {adj} adjustment.")
    if len(fs) == 1:
        s.meta["omitted"] = "eta-squared / omega-squared with the noncentral-F interval (see Full reproducibility code)"
    return s


def anova_welch(rv: RecordView):
    y, g = rv.one("dependent"), rv.one("factor")
    adj, conf = need_opt(rv, "adjust"), num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.anova_welch", EX, "Welch one-way ANOVA")
    data_block(s, nm, rv, [y, g], complete=[y, g], n_check=rv.n_used)
    f = f"{nm.s(y)} ~ {nm.s(g)}"
    s.add("Fit", f"test <- oneway.test({f}, data = your_data, var.equal = FALSE)")
    s.add("Results", "test   # Welch F with its (non-integer) denominator df",
          f"y <- your_data[[{nm.q(y)}]]; g <- your_data[[{nm.q(g)}]]; pairs <- combn(levels(g), 2)",
          "pw <- data.frame(t(apply(pairs, 2, function(p) { t <- t.test(y[g == p[1]], y[g == p[2]], var.equal = FALSE,",
          f"  conf.level = {conf}); c(difference = unname(t$estimate[1] - t$estimate[2]), t = unname(t$statistic),",
          "  df = unname(t$parameter), p = t$p.value, ci_low = t$conf.int[1], ci_high = t$conf.int[2]) })))",
          f"pw$comparison <- paste(pairs[1, ], \"-\", pairs[2, ]); pw$p_adjusted <- p.adjust(pw$p, {r_str(adj)}); pw")
    s.add("Plot", f"boxplot({f}, data = your_data)")
    s.explain("oneway.test(..., var.equal = FALSE)", "Welch ANOVA: group means compared without assuming equal "
              f"variances; pairwise Welch t-tests with {adj} adjustment.")
    s.meta["omitted"] = "the approximate eta-squared from effectsize (see Full reproducibility code)"
    return s


def anova_rm(rv: RecordView):
    mixed = rv.key == "anova_mixed"
    y, idv = rv.one("dependent"), rv.one("id")
    within, between = rv.names("within"), rv.names("between") if mixed else []
    adj, conf = need_opt(rv, "adjust"), num(need_opt(rv, "conf"))
    s, nm = begin(rv, f"edu.{rv.key}", EX, "mixed-design ANOVA" if mixed else "repeated-measures ANOVA")
    data_block(s, nm, rv, [y, idv, *within, *between], complete=[y, idv, *within, *between], n_check=None,
               rows_note="Long format: one row per participant and condition.")
    if rv.n_used is not None:
        s.add("Data", f"stopifnot(length(unique({nm.dollar('your_data', idv)})) == {int(rv.n_used)})   "
                      "# participants analysed by StatExplore")
    s.need("afex", "emmeans")
    from .rsafe import is_syntactic

    fac = {f: (f if is_syntactic(f) and f not in ("id", "y") else f"factor{i}")
           for i, f in enumerate(within + between, 1)}
    cols = [f"id = factor({nm.dollar('your_data', idv)})", f"y = {nm.dollar('your_data', y)}"]
    cols += [f"{fac[f]} = {nm.dollar('your_data', f)}" for f in within + between]
    renamed = [(f, a) for f, a in fac.items() if a != f]
    bt = f", between = {rvec_str([fac[b] for b in between])}" if between else ""
    s.add("Fit", "rm_data <- data.frame(" + ", ".join(cols) + ")   # afex needs plain column names"
          + ("" if not renamed else "; " + ", ".join(f"{a} = {comment_safe(f)}" for f, a in renamed)),
          "fit <- afex::aov_ez(id = \"id\", dv = \"y\", data = rm_data,",
          f"  within = {rvec_str([fac[w] for w in within])}{bt},",
          "  anova_table = list(es = c(\"pes\", \"ges\"), correction = \"GG\"))",
          "fit   # within-subject tests with the Greenhouse-Geisser correction")
    L = ["summary(fit)   # Mauchly's test of sphericity and the GG / HF epsilons"]
    for f in within + between:
        L += [f"emm <- emmeans::emmeans(fit, ~ {fac[f]})", f"summary(emm, level = {conf})",
              f"summary(pairs(emm, adjust = {r_str(adj)}), infer = c(TRUE, TRUE), level = {conf})"]
    s.add("Results", *L)
    s.add("Plot", f"interaction.plot(rm_data${fac[within[0]]}, rm_data$id, rm_data$y, legend = FALSE, "
          "xlab = \"condition\", ylab = \"outcome\")   # one line per participant")
    s.explain("afex::aov_ez(id, dv, within = ...)", "Repeated-measures ANOVA on long data: each participant's "
              "conditions are matched by the id column; Greenhouse-Geisser corrects the df for non-sphericity.")
    s.meta["omitted"] = ("StatExplore computes the same F tests from centred refits for numerical stability; the "
                         "within-factor pairwise contrasts come from that participant-centred fit")
    return s


def ancova(rv: RecordView):
    y = rv.one("dependent")
    fs, cs = rv.names("factors"), rv.names("covariates")
    adj, conf = need_opt(rv, "adjust"), num(need_opt(rv, "conf"))
    weights = rv.options.get("emm_weights", "equal")
    s, nm = begin(rv, "edu.ancova", EX, "ANCOVA")
    data_block(s, nm, rv, [y, *fs, *cs], complete=[y, *fs, *cs], n_check=rv.n_used)
    s.need("afex", "emmeans")
    ft, ct = " * ".join(nm.s(f) for f in fs), " + ".join(nm.s(c) for c in cs)
    s.add("Fit", f"for (v in {rvec_str([nm.r[c] for c in cs])}) your_data[[v]] <- your_data[[v]] - mean(your_data[[v]])"
          "   # mean-centre the covariates", "your_data$id <- factor(seq_len(nrow(your_data)))",
          f"fit <- afex::aov_car({nm.s(y)} ~ {ft} + {ct} + Error(id), data = your_data, type = 3, factorize = FALSE,",
          "  anova_table = list(es = c(\"pes\", \"ges\")))", "fit")
    w = ', weights = "proportional"' if weights == "proportional" else ""
    L = []
    for f in fs:
        L += [f"emm <- emmeans::emmeans(fit, ~ {nm.s(f)}{w})   # adjusted means at the covariate means",
              f"summary(emm, level = {conf})",
              f"summary(pairs(emm, adjust = {r_str(adj)}), infer = c(TRUE, TRUE), level = {conf})"]
    s.add("Results", *L)
    s.add("Diagnostics", f"anova(lm({nm.s(y)} ~ {ft} + {ct}, data = your_data),",
          f"      lm({nm.s(y)} ~ ({ft}) * ({ct}), data = your_data))   # homogeneity of regression slopes")
    s.add("Plot", f"plot({nm.dollar('your_data', cs[0])}, {nm.dollar('your_data', y)}, "
          f"col = as.integer({nm.dollar('your_data', fs[0])}), xlab = \"covariate (centred)\", ylab = {r_str(y)})")
    s.explain("factorize = FALSE", "Keeps the covariates numeric; Type III tests with sum-to-zero contrasts.")
    s.explain("anova(common slopes, separate slopes)", "Tests whether the covariate slopes differ between groups "
              "(an assumption of ANCOVA).")
    return s


# ------------------------------------------------------------------------------------------- regression

def linear(rv: RecordView):
    y = rv.one("dependent")
    conf = num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.lm", EX, "linear regression")
    r, used = rhs(rv, nm)
    _model_data(s, nm, rv, [y], used)
    s.need("car", "lmtest")
    s.add("Fit", f"fit <- lm({nm.s(y)} ~ {r}, data = your_data)")
    s.add("Results", "summary(fit)                     # coefficients, R-squared, overall F test",
          f"confint(fit, level = {conf})      # confidence intervals of the coefficients",
          "drop1(fit, test = \"F\")          # each term tested by removing it (nested model comparison)")
    _std_lm_diag(s)
    s.add("Diagnostics", "lmtest::bptest(fit)   # Breusch-Pagan test of constant variance")
    if len(used) > 1 and rv.options.get("interactions", "none") == "none" and not rv.options.get("rhs"):
        s.add("Diagnostics", "car::vif(fit)          # multicollinearity")
    s.add("Plot", "plot(fitted(fit), residuals(fit), xlab = \"fitted\", ylab = \"residual\"); abline(h = 0, lty = 2)")
    s.explain(f"lm({y} ~ ...)", "Ordinary least squares; factors use treatment (dummy) coding against their first "
              "level" + ("; ':' / '*' are interactions" if "*" in r or "^2" in r or ":" in r else "")
              + ("; poly(x, k, raw = TRUE) adds polynomial terms" if "poly(" in r else "")
              + ("; ns() is a natural spline" if "ns(" in r else "") + ".")
    s.explain("drop1(fit, test = \"F\")", "F test of each term against the model without it.")
    if rv.options.get("predict_at"):
        s.meta["omitted"] = "the requested predictions at user points (see Full reproducibility code)"
    s.meta.setdefault("omitted", "standardized coefficients (effectsize refit) and conditional slopes")
    return s


def lm_robust(rv: RecordView):
    y = rv.one("dependent")
    hc, conf = need_opt(rv, "hc_type"), num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.lm_robust", EX, f"linear regression with {hc} robust standard errors")
    r, used = rhs(rv, nm)
    _model_data(s, nm, rv, [y], used)
    s.need("sandwich", "lmtest")
    s.add("Fit", f"fit <- lm({nm.s(y)} ~ {r}, data = your_data)",
          f"V <- sandwich::vcovHC(fit, type = {r_str(hc)})   # heteroskedasticity-consistent covariance")
    s.add("Results", "lmtest::coeftest(fit, vcov. = V, df = df.residual(fit))   # robust SE, t on the residual df",
          f"lmtest::coefci(fit, vcov. = V, df = df.residual(fit), level = {conf})")
    _std_lm_diag(s)
    s.add("Plot", "plot(fitted(fit), residuals(fit)); abline(h = 0, lty = 2)")
    s.explain("sandwich::vcovHC(fit, type = ...)", f"{hc} sandwich covariance: valid standard errors when the residual "
              "variance is not constant. The coefficients are the ordinary least-squares ones; only the inference "
              "changes.")
    s.explain("coeftest(..., df = df.residual(fit))", "t tests and intervals on the residual df, as StatExplore.")
    return s


def hierarchical(rv: RecordView):
    y = rv.one("dependent")
    blocks = [rv.names(b) for b in ("block1", "block2", "block3") if rv.names(b)]
    conf = num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.lm_hierarchical", EX, "hierarchical (blockwise) regression")
    allv = [v for b in blocks for v in b]
    data_block(s, nm, rv, [y, *allv], complete=[y, *allv], n_check=rv.n_used)
    acc: list[str] = []
    L = []
    for i, b in enumerate(blocks, 1):
        acc += b
        L.append(f"m{i} <- lm({nm.s(y)} ~ {' + '.join(nm.s(v) for v in acc)}, data = your_data)   # step {i}")
    s.add("Fit", *L)
    R = [f"sapply(list({', '.join(f'm{i}' for i in range(1, len(blocks) + 1))}), function(m) summary(m)$r.squared)"
         "   # R-squared of each step"]
    R += [f"anova(m{i - 1}, m{i})   # F-change of step {i}" for i in range(2, len(blocks) + 1)]
    R += [f"summary(m{len(blocks)}); confint(m{len(blocks)}, level = {conf})"]
    s.add("Results", *R)
    _std_lm_diag(s, f"m{len(blocks)}")
    s.explain("anova(m1, m2)", "Compares consecutive steps on the same rows: the F-change tests the added block.")
    return s


def logistic(rv: RecordView):
    y = rv.one("dependent")
    conf = num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.logistic", EX, "binary logistic regression")
    r, used = rhs(rv, nm)
    _model_data(s, nm, rv, [y], used)
    v = rv.var(y)
    ev = rv.options.get("event")
    if v.categorical:
        if ev is None:
            lab = v.levels[1] if len(v.levels) == 2 else None
        else:
            lab = next((lb for c, lb in zip(v.codes, v.labels) if c == ev or str(c) == str(ev)
                        or (isinstance(ev, (int, float)) and c == float(ev))), None)
        if lab is None:
            raise RecordError("the event category of the outcome is not recorded")
        s.add("Fit", f"your_data$event <- as.integer(as.character({nm.dollar('your_data', y)}) == {r_str(lab)})   "
              f"# 1 = {r_str(lab)} (the modelled event)")
    else:
        if ev is None:
            raise RecordError("numeric binary outcome without a recorded event")
        s.add("Fit", f"your_data$event <- as.integer({nm.dollar('your_data', y)} == {num(ev)})   # 1 = the event")
    s.need("detectseparation")
    s.add("Fit", f"fit <- glm(event ~ {r}, data = your_data, family = binomial())")
    s.add("Results", "summary(fit)                         # log-odds coefficients, Wald z tests",
          "ci <- confint(fit, level = " + conf + ")   # profile-likelihood intervals",
          "exp(cbind(odds_ratio = coef(fit), ci))  # odds ratios",
          "drop1(fit, test = \"LRT\")             # likelihood-ratio test of each term")
    s.add("Diagnostics", "glm(event ~ " + r + ", data = your_data, family = binomial(),",
          "    method = detectseparation::detect_separation)   # separation check (infinite estimates?)",
          "c(events = sum(your_data$event), non_events = sum(1 - your_data$event))")
    s.add("Plot", "boxplot(fitted(fit) ~ your_data$event, xlab = \"observed event\", ylab = \"predicted probability\")")
    s.explain("glm(..., family = binomial())", "Logistic regression of the event probability; coefficients are "
              "log odds ratios, exp() gives odds ratios.")
    s.explain("confint(fit)", "Profile-likelihood intervals (StatExplore uses these, falling back to Wald only when "
              "profiling fails).")
    return s


def ordinal_reg(rv: RecordView):
    y = rv.one("dependent")
    conf = num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.ordinal_reg", EX, "ordinal logistic regression (proportional odds)")
    r, used = rhs(rv, nm)
    v = rv.var(y)
    _model_data(s, nm, rv, [y], used, ordered=(y,))
    s.add("Data", f"{nm.dollar('your_data', y)} <- droplevels(factor(as.character({nm.dollar('your_data', y)}), "
          f"levels = {rvec_str(v.labels)}, ordered = TRUE))   # category order low -> high")
    s.need("ordinal")
    s.add("Fit", f"fit <- ordinal::clm({nm.s(y)} ~ {r}, data = your_data, link = \"logit\")",
          "stopifnot(fit$convergence$code == 0)   # the maximum-likelihood fit converged")
    s.add("Results", "summary(fit)   # location coefficients (log odds of a HIGHER category) and thresholds",
          f"exp(cbind(odds_ratio = coef(fit)[names(fit$beta)], confint(fit, type = \"Wald\", level = {conf})))",
          "drop1(fit, test = \"Chisq\")   # likelihood-ratio test of each term")
    s.add("Diagnostics", "ordinal::nominal_test(fit)   # proportional-odds check, term by term")
    s.add("Plot", "barplot(table(your_data[[" + nm.q(y) + "]]), main = \"Outcome categories\")")
    s.explain("ordinal::clm(y ~ ..., link = \"logit\")", "Cumulative-logit model: P(Y <= j) = logistic(theta_j - "
              "x'b), so a positive coefficient shifts responses towards higher categories.")
    s.explain("nominal_test(fit)", "Tests whether each predictor's effect differs across the cut-points "
              "(proportional-odds assumption).")
    return s


def multinom_reg(rv: RecordView):
    y = rv.one("dependent")
    conf = num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.multinom_reg", EX, "multinomial logistic regression")
    r, used = rhs(rv, nm)
    v = rv.var(y)
    ref = rv.options.get("reference")
    ref_lab = v.labels[0] if ref is None else next((lb for c, lb in zip(v.codes, v.labels)
                                                    if c == ref or str(c) == str(ref)), None)
    if ref_lab is None:
        raise RecordError("the recorded reference category is not a category of the outcome")
    _model_data(s, nm, rv, [y], used)
    s.add("Data", f"{nm.dollar('your_data', y)} <- relevel(droplevels(factor(as.character("
          f"{nm.dollar('your_data', y)}), levels = {rvec_str(v.labels)})), ref = {r_str(ref_lab)})   # baseline category")
    s.need("nnet")
    s.add("Fit", f"fit <- nnet::multinom({nm.s(y)} ~ {r}, data = your_data, Hess = TRUE, maxit = 1000,",
          "  reltol = 1e-14, trace = FALSE)",
          "stopifnot(fit$convergence == 0)   # converged; StatExplore also verifies the maximum-likelihood optimum")
    s.add("Results", "b <- coef(fit); se <- summary(fit)$standard.errors",
          "z <- b / se; p <- 2 * pnorm(-abs(z))   # Wald z tests, one row per non-reference category",
          "b; se; p", f"exp(b)   # relative-risk ratios against {comment_safe(ref_lab)}")
    s.add("Plot", "barplot(table(your_data[[" + nm.q(y) + "]]), main = \"Outcome categories\")")
    s.explain("nnet::multinom(...)", "Baseline-category logit model: one set of coefficients per category, each "
              f"compared with the reference category '{ref_lab}'. The tight reltol makes nnet's optimizer reach the "
              "maximum-likelihood solution.")
    s.meta["omitted"] = "the Type II likelihood-ratio term tests (see Full reproducibility code)"
    return s


def comment_safe(x: str) -> str:
    from .rsafe import comment_text

    return comment_text(x, 40)


def likert(rv: RecordView):
    y = rv.one("dependent")
    s, nm = begin(rv, "edu.likert_sensitivity", EX, "Likert sensitivity: Gaussian vs ordinal model")
    r, used = rhs(rv, nm)
    v = rv.var(y)
    _model_data(s, nm, rv, [y], used, factors=[c for c in used if rv.var(c).categorical])
    try:
        codes = [float(c) for c in v.codes]
    except (TypeError, ValueError):
        raise RecordError("the Likert outcome has no numeric codes") from None
    s.need("ordinal")
    s.add("Data", f"your_data$score <- {rvec_str([]) if False else 'c(' + ', '.join(num(c) for c in codes) + ')'}"
          f"[match(as.character({nm.dollar('your_data', y)}), {rvec_str(v.labels)})]   # numeric codes",
          f"your_data$ordered_y <- droplevels(factor(as.character({nm.dollar('your_data', y)}), "
          f"levels = {rvec_str(v.labels)}, ordered = TRUE))")
    s.add("Fit", f"gaussian <- lm(score ~ {r}, data = your_data)",
          f"ordinal_fit <- ordinal::clm(ordered_y ~ {r}, data = your_data, link = \"logit\")")
    s.add("Results", "summary(gaussian)$coefficients", "summary(ordinal_fit)$coefficients",
          "# Compare directions and conclusions, not the numbers: the two models use different scales.")
    s.explain("lm vs clm", "The same outcome as equally spaced scores (lm) and as ordered categories (clm).")
    return s


# --------------------------------------------------------------------------------------------- GLMs

def glm_family(rv: RecordView):
    from ...analysis.glm import CONTROL, CONTROL_NB

    key = rv.key
    fam = {"glm_poisson": "poisson", "glm_nb2": "nb2", "glm_quasipoisson": "quasipoisson", "glm_gamma": "gamma"}[key]
    y = rv.one("dependent")
    conf = num(need_opt(rv, "conf"))
    s, nm = begin(rv, f"edu.{key}", EX, {"poisson": "Poisson regression", "nb2": "negative binomial (NB2) regression",
                                          "quasipoisson": "quasi-Poisson regression", "gamma": "Gamma regression"}[fam]
                  + " (log link)")
    r, used = rhs(rv, nm)
    ex = rv.names("exposure")
    _model_data(s, nm, rv, [y], used + ex)
    off = f" + offset(log({nm.s(ex[0])}))" if ex else ""
    if fam == "nb2":
        s.need("MASS")
        s.add("Fit", f"fit <- MASS::glm.nb({nm.s(y)} ~ {r}{off}, data = your_data, link = log,",
              f"  control = glm.control({CONTROL_NB}))")
    else:
        famr = {"poisson": "poisson(link = \"log\")", "quasipoisson": "quasipoisson(link = \"log\")",
                "gamma": "Gamma(link = \"log\")"}[fam]
        s.add("Fit", f"fit <- glm({nm.s(y)} ~ {r}{off}, data = your_data, family = {famr},",
              f"  control = glm.control({CONTROL}))")
    z = fam in ("poisson", "nb2")
    if z:
        s.add("Results", "summary(fit)   # z tests (dispersion 1)",
              f"ci <- confint.default(fit, level = {conf})   # Wald intervals on the log scale",
              "exp(cbind(ratio = coef(fit), ci))   # " + ("rate ratios" if ex else "ratios"),
              "drop1(fit, test = \"LRT\")   # likelihood-ratio test of each term")
    else:
        s.add("Results", "phi <- sum(residuals(fit, type = \"pearson\")^2) / df.residual(fit)   # Pearson dispersion",
              "se <- sqrt(diag(vcov(fit))) * sqrt(phi / summary(fit)$dispersion)   # SE with that dispersion",
              "t <- coef(fit) / se; p <- 2 * pt(-abs(t), df.residual(fit))   # t tests on the residual df",
              f"ci <- coef(fit) + outer(se, qt(c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2), df.residual(fit)))",
              "cbind(estimate = coef(fit), se, t, p); exp(cbind(ratio = coef(fit), ci))   # "
              + ("mean ratios" if fam == "gamma" else "ratios"),
              "drop1(fit, test = \"F\")   # deviance F test of each term")
        s.explain("phi", "The Pearson dispersion X2 / df scales the standard errors (as StatExplore); R's summary() "
                  "uses the working-residual version, which differs in the last digits.")
    s.add("Diagnostics", "sum(residuals(fit, type = \"pearson\")^2) / df.residual(fit)   # dispersion (about 1 for "
          "Poisson)", "plot(fitted(fit), residuals(fit, type = \"deviance\")); abline(h = 0, lty = 2)")
    s.add("Plot", f"plot({nm.dollar('your_data', y)}, fitted(fit), xlab = \"observed\", ylab = \"fitted\"); "
          "abline(0, 1, lty = 2)")
    s.explain("log link", "Coefficients are log ratios of the expected outcome; exp() gives ratios.")
    if ex:
        s.explain(f"offset(log({ex[0]}))", "The exposure enters the linear predictor ONCE with its coefficient fixed "
                  "at 1, so the model describes rates per unit of exposure.")
    if fam == "nb2":
        s.explain("MASS::glm.nb", "Negative binomial (NB2): variance mu + mu^2 / theta for overdispersed counts.")
    s.explain("glm.control(...)", "The same convergence settings as StatExplore.")
    return s


# ------------------------------------------------------------------------------------ other models

def mediation(rv: RecordView):
    x, m, y = rv.one("x"), rv.one("mediator"), rv.one("dependent")
    cv = rv.names("covariates")
    B, seed, conf = int(need_opt(rv, "boot")), int(need_opt(rv, "seed")), num(need_opt(rv, "conf"))
    s, nm = begin(rv, "edu.mediation", EX, "simple mediation (X -> M -> Y)")
    data_block(s, nm, rv, [x, m, y, *cv], complete=[x, m, y, *cv], n_check=rv.n_used)
    c = "".join(f" + {nm.s(v)}" for v in cv)
    s.add("Fit", f"fit_a <- lm({nm.s(m)} ~ {nm.s(x)}{c}, data = your_data)            # path a: X -> M",
          f"fit_b <- lm({nm.s(y)} ~ {nm.s(x)} + {nm.s(m)}{c}, data = your_data)  # paths b and c'",
          f"fit_c <- lm({nm.s(y)} ~ {nm.s(x)}{c}, data = your_data)            # total effect c",
          "indirect <- coef(fit_a)[[2]] * coef(fit_b)[[3]]   # a x b (coefficient 2 = X in fit_a, 3 = M in fit_b)")
    s.add("Results", "indirect", f"set.seed({seed})",
          f"boot <- replicate({B}, {{ d <- your_data[sample.int(nrow(your_data), replace = TRUE), , drop = FALSE]",
          "  coef(update(fit_a, data = d))[[2]] * coef(update(fit_b, data = d))[[3]] })",
          f"quantile(boot[is.finite(boot)], c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2))   # percentile bootstrap CI",
          "summary(fit_b)$coefficients; summary(fit_c)$coefficients")
    s.add("Plot", "hist(boot, main = \"Bootstrap indirect effects\"); abline(v = indirect, lty = 2)")
    s.explain("a x b", "The indirect effect; its interval is a percentile bootstrap (resampling rows).")
    return s


def alpha(rv: RecordView):
    items = rv.names("items")
    s, nm = begin(rv, "edu.alpha", EX, "scale reliability (Cronbach's alpha)")
    data_block(s, nm, rv, items, complete=items, n_check=rv.n_used, factors=[])
    s.need("psych")
    for it in items:
        v = rv.var(it)
        if v.categorical:
            try:
                codes = [float(c) for c in v.codes]
            except (TypeError, ValueError):
                raise RecordError("a categorical item has no numeric scores") from None
            s.add("Data", f"{nm.dollar('your_data', it)} <- c({', '.join(num(c) for c in codes)})[match("
                  f"{nm.dollar('your_data', it)}, {rvec_str(v.labels)})]   # category label -> numeric score")
    s.add("Fit", "rel <- psych::alpha(your_data, check.keys = FALSE, warnings = FALSE)")
    s.add("Results", "rel$total        # raw and standardized alpha", "rel$alpha.drop   # alpha if an item is dropped",
          "rel$item.stats")
    s.explain("psych::alpha(..., check.keys = FALSE)", "Cronbach's alpha of the items as scored (no automatic "
              "reversal of items).")
    return s


def assoc_table(rv: RecordView):
    rr, cc = rv.one("row"), rv.one("col")
    test = need_opt(rv, "test")
    s, nm = begin(rv, "edu.assoc_table", EX, "chi-square / Fisher test of independence")
    data_block(s, nm, rv, [rr, cc], complete=[rr, cc], n_check=rv.n_used)
    L = [f"tab <- table({nm.dollar('your_data', rr)}, {nm.dollar('your_data', cc)})",
         "tab <- tab[rowSums(tab) > 0, colSums(tab) > 0, drop = FALSE]   # observed categories only",
         f"test <- chisq.test(tab, correct = {boolr(test == 'chisq_yates')} && all(dim(tab) == 2))"]
    if test in ("fisher", "fisher_mc"):
        mc = test == "fisher_mc"
        if mc:
            L.append(f"set.seed({int(need_opt(rv, 'seed'))})")
        L.append("fisher <- fisher.test(tab, workspace = 2e7" + (", simulate.p.value = TRUE, B = 1e5" if mc else "")
                 + f", conf.level = {num(need_opt(rv, 'conf'))})")
    s.add("Fit", *L)
    R = ["tab; test; test$expected   # observed, test, expected counts",
         "sqrt(unname(chisq.test(tab, correct = FALSE)$statistic) / (sum(tab) * (min(dim(tab)) - 1)))   # Cramer's V",
         "test$stdres   # adjusted standardized residuals"]
    if test in ("fisher", "fisher_mc"):
        R.insert(1, "fisher")
    s.add("Results", *R)
    s.add("Plot", "mosaicplot(tab, shade = TRUE, main = \"Association\")")
    s.explain("chisq.test(tab)", "Pearson chi-square test of independence" + (" with Yates correction" if
              test == "chisq_yates" else ", no continuity correction") + ".")
    if test.startswith("fisher"):
        s.explain("fisher.test(tab)", "Fisher's exact test" + (" (Monte Carlo p for tables larger than 2 x 2)"
                  if test == "fisher_mc" else "") + ".")
    return s


def assoc_2x2(rv: RecordView):
    from .basic import _event_label, _group_pair

    yo, g = rv.one("outcome"), rv.one("group")
    s, nm = begin(rv, "edu.assoc_2x2", EX, "2 x 2 table: odds ratio, risk ratio, risk difference")
    data_block(s, nm, rv, [yo, g], complete=[yo, g], n_check=None, factors=[])
    ev = _event_label(rv, ("outcome",))
    vo, vg = rv.var(yo), rv.var(g)

    def lab(v, code):
        for c, lb in zip(v.codes, v.labels):
            if c == code or str(c) == str(code) or (isinstance(code, (int, float)) and c == float(code)):
                return lb
        raise RecordError("a recorded category is not a category of the variable")
    ref = lab(vo, need_opt(rv, "outcome_ref"))
    exp_, cmp_ = lab(vg, need_opt(rv, "exposed")), lab(vg, need_opt(rv, "comparison"))
    test = need_opt(rv, "test")
    if rv.options.get("zero_cells") == "haldane":
        s.status = DIFF
        s.differences = "The Haldane-Anscombe 0.5 correction of zero cells is not applied in this short code."
    s.add("Fit", f"g <- {nm.dollar('your_data', g)}; y <- {nm.dollar('your_data', yo)}",
          f"keep <- g %in% c({r_str(exp_)}, {r_str(cmp_)}) & y %in% c({r_str(ev)}, {r_str(ref)})",
          f"tab <- table(factor(g[keep], levels = c({r_str(exp_)}, {r_str(cmp_)})),",
          f"             factor(y[keep], levels = c({r_str(ev)}, {r_str(ref)})))   # rows: exposed, comparison; "
          "cols: event, non-event",
          "a <- tab[1, 1]; b <- tab[1, 2]; c <- tab[2, 1]; d <- tab[2, 2]",
          "or <- (a * d) / (b * c); se_or <- sqrt(1 / a + 1 / b + 1 / c + 1 / d)",
          "rr <- (a / (a + b)) / (c / (c + d)); se_rr <- sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))",
          "rd <- a / (a + b) - c / (c + d)")
    conf = num(need_opt(rv, "conf"))
    s.add("Results", "tab", f"z <- qnorm(1 - (1 - {conf}) / 2)",
          "rbind(odds_ratio = c(or, exp(log(or) + c(-1, 1) * z * se_or)),      # Woolf",
          "      risk_ratio = c(rr, exp(log(rr) + c(-1, 1) * z * se_rr)))      # Katz",
          "rd   # risk difference (exposed minus comparison)",
          "fisher.test(tab)" if test == "fisher" else
          f"chisq.test(tab, correct = {boolr(test == 'chisq_yates')})")
    s.add("Plot", "mosaicplot(tab, main = \"2 x 2 table\")")
    s.explain("log-scale intervals", "Woolf (odds ratio) and Katz (risk ratio) Wald intervals on the log scale.")
    return s
