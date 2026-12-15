"""v1.6.0 (OWN-160-10): concise 'Your analysis in R' for results that had no educational route in v1.5.x: Model
comparison, Compare approaches, count-outcome screening, exploratory plots and Teaching Studio interaction plots. (The
multinomial mixed model and the mixed-model specification comparison are in mixed.py.)

Each generator reads only the stored record (inputs, recorded data view), never the current settings, and writes the
same data coding, sample, model calls and options as the production analysis; anything it does not reproduce is listed
in `meta["omitted"]` (the Full reproducibility code stays the exact route). AMD validation, Statistical Screening of
non-count outcomes, internal stability summaries and R Console results stay NOT_AVAILABLE (eda.py)."""
from __future__ import annotations

from typing import Any

from .common import RecordError, RecordView, begin, comment_text, data_block, num, r_str, rvec_str
from .rsafe import Names
from .writer import DATA_FILE, Script

EX = "EXACT_EQUIVALENT"


# ------------------------------------------------------------------------------------------------ shared helpers
def _model(d: Any):
    from ...analysis.models import ModelSpec

    if not isinstance(d, dict):
        raise RecordError("the model specification was not recorded")
    return ModelSpec(**{k: v for k, v in d.items() if k in ModelSpec.__dataclass_fields__})


def _rhs(nm: Names, m) -> str:
    return " + ".join(":".join(nm.s(v) for v in t) for t in m.terms) or "1"


def _label(rv: RecordView, var: str, code: Any) -> str:
    v = rv.var(var)
    lab = next((lb for c, lb in zip(v.codes, v.labels) if c == code or str(c) == str(code)
                or (isinstance(code, (int, float)) and not isinstance(code, bool) and c == float(code))), None)
    if lab is None:
        raise RecordError(f"category {code!r} of {var!r} is not in the recorded data view")
    return lab


def _event_line(rv: RecordView, nm: Names, frame: str, y: str, event: Any) -> str:
    """frame$event: 1 = the modelled event, coded as the production model codes it (None = second category)."""
    v = rv.var(y)
    col = f"{frame}[[{nm.q(y)}]]"
    if event is None:
        lv = f"levels(droplevels({col}))" if v.categorical else f"sort(unique({col}))"
        return f"{frame}$event <- as.integer({col} == {lv}[2])   # 1 = the second category (the modelled event)"
    if v.categorical:
        lab = _label(rv, y, event)
        return f"{frame}$event <- as.integer(as.character({col}) == {r_str(lab)})   # 1 = {r_str(lab)}"
    return f"{frame}$event <- as.integer({col} == {num(event)})   # 1 = the modelled event"


# ------------------------------------------------------------------------------------------------ Model comparison
def model_comparison(rv: RecordView):
    from ...analysis.comparison import nested_pairs

    ms = [_model(d) for d in rv.inputs.get("models") or []]
    if len(ms) < 2:
        raise RecordError("fewer than two compared models were recorded")
    fam = ms[0].family
    if fam == "multinomial":
        raise RecordError("multinomial models are compared with StatExplore's verified-optimum rule (restarted nnet "
                          "fits checked by linear programming), which a short script cannot show")
    if fam not in ("gaussian", "binomial", "ordinal") or any(m.family != fam for m in ms):
        raise RecordError(f"model family {fam!r} has no concise comparison route")
    common = bool(rv.inputs.get("common_sample", True))
    y = ms[0].outcome
    allv = list(dict.fromkeys([y] + [v for m in ms for v in list(m.variables) + list(m.sample_vars)]))
    s, nm = begin(rv, "edu.other.model_comparison", EX, "model comparison")
    data_block(s, nm, rv, allv, complete=allv if common else None, n_check=rv.n_used if common else None,
               rows_note="Common sample: rows complete on every compared model's variables." if common else
               "Each model uses its own complete cases (n may differ).")
    yv = rv.var(y)
    if fam == "ordinal":
        s.need("ordinal")
    labels = [m.label or f"Model {k}" for k, m in enumerate(ms, start=1)]
    frames = []
    for k, m in enumerate(ms, start=1):
        d = "your_data" if common else f"d{k}"
        if not common:
            cols = list(dict.fromkeys([y] + list(m.variables) + list(m.sample_vars)))
            s.add(f"Model {k}: {comment_text(labels[k - 1], 60)}",
                  f"{d} <- droplevels(na.omit(your_data[, {rvec_str([nm.r[c] for c in cols])}, drop = FALSE]))   "
                  "# this model's complete cases")
        sec = f"Model {k}: {comment_text(labels[k - 1], 60)}"
        if fam == "binomial" and (k == 1 or not common):
            s.add(sec, _event_line(rv, nm, d, y, ms[0].event))
        if fam == "ordinal" and (k == 1 or not common):
            s.add(sec, f"{d}[[{nm.q(y)}]] <- droplevels(factor(as.character({d}[[{nm.q(y)}]]), "
                       f"levels = {rvec_str(yv.labels)}, ordered = TRUE))   # category order low -> high")
        rhs = _rhs(nm, m)
        call = {"gaussian": f"lm({nm.s(y)} ~ {rhs}, data = {d})",
                "binomial": f"glm(event ~ {rhs}, data = {d}, family = binomial())",
                "ordinal": f"ordinal::clm({nm.s(y)} ~ {rhs}, data = {d}, link = \"logit\")"}[fam]
        s.add(sec, f"fit{k} <- {call}")
        frames.append(d)
    lst = "list(" + ", ".join(f"{r_str(lb)} = fit{k}" for k, lb in enumerate(labels, start=1)) + ")"
    R = [f"fits <- {lst}",
         "fit_table <- data.frame(n = sapply(fits, nobs), parameters = sapply(fits, function(f) attr(logLik(f), \"df\")),",
         "  logLik = sapply(fits, function(f) as.numeric(logLik(f))), AIC = sapply(fits, AIC), BIC = sapply(fits, BIC))"]
    if fam == "gaussian":
        R.append("fit_table$R2 <- sapply(fits, function(f) summary(f)$r.squared)")
    R += ["fit_table$delta_AIC <- fit_table$AIC - min(fit_table$AIC)   # only meaningful for fits to the same rows",
          "fit_table"]
    s.add("Comparison", *R)
    pairs = nested_pairs(ms)
    if pairs:
        T = []
        for i, j in pairs:
            same = "" if common else f"if (identical(rownames({frames[i]}), rownames({frames[j]}))) "
            if fam == "gaussian":
                T.append(f"{same}anova(fit{i + 1}, fit{j + 1})   # F test: {comment_text(labels[i], 40)} within "
                         f"{comment_text(labels[j], 40)}")
            else:
                T += [f"LR <- 2 * (as.numeric(logLik(fit{j + 1})) - as.numeric(logLik(fit{i + 1})))   # "
                      f"{comment_text(labels[i], 40)} within {comment_text(labels[j], 40)}",
                      f"df <- attr(logLik(fit{j + 1}), \"df\") - attr(logLik(fit{i + 1}), \"df\")",
                      f"{same}c(LR = LR, df = df, p = pchisq(max(LR, 0), df, lower.tail = FALSE))"]
        s.add("Nested model tests (same rows only)", *T)
        s.explain("anova(fit1, fit2)" if fam == "gaussian" else "2 * (logLik(larger) - logLik(smaller))",
                  "Tests the terms the larger model adds; valid only for nested models fitted to the same rows.")
    s.explain("AIC / BIC", "Information criteria (lower is better); differences are comparable only between fits to "
              "the same observations. Non-nested models are compared by AIC / BIC only, never by a test.")
    s.meta["omitted"] = "the difference plot and the row-identity fingerprints (see Full reproducibility code)"
    return s


# ------------------------------------------------------------------------------------------------ Teaching plot
def teaching_plot(rv: RecordView):
    m = _model(rv.inputs.get("model"))
    p = rv.inputs.get("plot")
    if not isinstance(p, dict) or not p.get("x"):
        raise RecordError("the plot specification was not recorded")
    if m.family not in ("gaussian", "binomial"):
        raise RecordError(f"the Teaching Studio draws linear and logistic models only ({m.family})")
    gauss = m.family == "gaussian"
    y = m.outcome
    used = list(dict.fromkeys([y] + list(m.variables)))
    extra = [v for v in m.sample_vars if v not in used]
    x, g, pn = p["x"], p.get("group"), p.get("panel")
    conf = num(p.get("conf", 0.95))
    s, nm = begin(rv, "edu.other.teaching_plot", EX, "interaction plot from a fitted model")
    data_block(s, nm, rv, used + extra, complete=used + extra, n_check=rv.n_used)
    if extra:
        s.add("Data", f"your_data <- droplevels(your_data[, {rvec_str([nm.r[c] for c in used])}, drop = FALSE])   "
                      "# shared sample of the source search: model columns only")
    rhs = _rhs(nm, m)
    if gauss:
        s.add("Fit", f"fit <- lm({nm.s(y)} ~ {rhs}, data = your_data)")
    else:
        s.add("Fit", _event_line(rv, nm, "your_data", y, m.event),
              f"fit <- glm(event ~ {rhs}, data = your_data, family = binomial())")
    if m.focal:
        foc = ":".join(nm.s(v) for v in m.focal)
        test = '"F"' if gauss else '"Chisq"'
        s.add("Results", f"reduced <- update(fit, . ~ . - {foc})",
              f"anova(reduced, fit, test = {test})   # test of the interaction",
              "summary(fit)$coefficients",
              f"{'confint' if gauss else 'confint.default'}(fit, level = {conf})"
              + ("" if gauss else "   # Wald intervals (log-odds), as the Teaching Studio"))
        s.explain("anova(reduced, fit)", ("F" if gauss else "Likelihood-ratio chi-square") + " test comparing the model "
                  "with and without the interaction.")
    how = p.get("moderator_values", "sd")
    if how not in ("sd", "quantiles"):
        raise RecordError(f"moderator values {how!r} are not recorded in a known form")
    D = lambda v: f"your_data[[{nm.q(v)}]]"  # noqa: E731

    def values(v: str) -> str:
        cont = (f"quantile({D(v)}, c(0.1, 0.5, 0.9), names = FALSE)" if how == "quantiles"
                else f"mean({D(v)}) + c(-1, 0, 1) * sd({D(v)})")
        return f"if (is.factor({D(v)})) levels({D(v)}) else {cont}"
    G = ["grid <- list()",
         f"grid[[{nm.q(x)}]] <- if (is.factor({D(x)})) factor(levels({D(x)}), levels = levels({D(x)})) else "
         f"seq(min({D(x)}), max({D(x)}), length.out = 80)"]
    for v in (g, pn):
        if v:
            G += [f"vals <- {values(v)}   # " + ("mean and +/- 1 SD" if how == "sd" else "10th / 50th / 90th percentile")
                  + " of a numeric moderator",
                  f"grid[[{nm.q(v)}]] <- if (is.factor({D(v)})) factor(vals, levels = levels({D(v)})) else vals"]
    others = [v for v in m.variables if v not in (x, g, pn)]
    G += [f"held <- lapply(your_data[, {rvec_str([nm.r[o] for o in others])}, drop = FALSE], function(v)" if others
          else "held <- list()"]
    if others:
        G.append("  if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))   # other predictors: "
                 "mean / reference")
    for n, val in (p.get("held") or {}).items():
        if rv.var(n).categorical:
            G.append(f"held[[{nm.q(n)}]] <- factor({r_str(_label(rv, n, val))}, levels = levels({D(n)}))   # chosen")
        else:
            G.append(f"held[[{nm.q(n)}]] <- {num(float(val))}   # chosen value")
    G += ["nd <- expand.grid(c(grid, held), KEEP.OUT.ATTRS = FALSE, stringsAsFactors = FALSE)",
          "pr <- predict(fit, newdata = nd, se.fit = TRUE)"]
    if gauss:
        G += [f"crit <- qt(1 - (1 - {conf}) / 2, fit$df.residual)",
              "nd$predicted <- pr$fit",
              "nd$ci_low <- pr$fit - crit * pr$se.fit; nd$ci_high <- pr$fit + crit * pr$se.fit"]
    else:
        G += [f"crit <- qnorm(1 - (1 - {conf}) / 2)",
              "nd$predicted <- plogis(pr$fit)   # probability of the event",
              "nd$ci_low <- plogis(pr$fit - crit * pr$se.fit); nd$ci_high <- plogis(pr$fit + crit * pr$se.fit)"]
    G.append("nd   # the plotted predictions")
    s.add("Predictions", *G)
    gl = f"nd[[{nm.q(g)}]]" if g else "rep(\"all\", nrow(nd))"
    s.add("Plot",
          f"xx <- as.numeric(nd[[{nm.q(x)}]]); grp <- factor({gl})",
          f"plot(range(xx), range(c(nd$ci_low, nd$ci_high)), type = \"n\", xlab = {nm.q(x)}, "
          f"ylab = {r_str('predicted ' + y if gauss else 'P(event)')})",
          "for (k in seq_along(levels(grp))) { i <- grp == levels(grp)[k]",
          "  lines(xx[i], nd$predicted[i], col = k, lwd = 2)",
          "  lines(xx[i], nd$ci_low[i], col = k, lty = 3); lines(xx[i], nd$ci_high[i], col = k, lty = 3) }",
          "legend(\"topleft\", legend = levels(grp), col = seq_along(levels(grp)), lwd = 2, bty = \"n\")")
    s.explain("expand.grid(...); predict(fit, newdata = nd, se.fit = TRUE)", "Predictions over the x range for each "
              "displayed moderator value, other predictors held at their mean (numeric) or reference category (factor), "
              f"with {conf} confidence intervals" + ("" if gauss else " computed on the logit scale") + ".")
    s.meta["omitted"] = ("conditional slopes / simple effects (emmeans), Johnson-Neyman bounds and the ggplot2 styling "
                         "(see Full reproducibility code)")
    return s


# ------------------------------------------------------------------------------------------------ exploratory plot
_SIMPLE = ("histogram", "density", "boxplot", "violin", "scatter")
_CAT = ("bar", "bar_percent", "bar_horizontal", "bar_clustered", "bar_stacked", "bar_stacked100", "ordinal_dist")


def _nm1(x: Any) -> str | None:
    if isinstance(x, dict):
        return x.get("name")
    return x if isinstance(x, str) else None


def eda_plot(rv: RecordView):
    kind = rv.inputs.get("plot")
    kind = kind.get("name") if isinstance(kind, dict) else kind
    vs = [_nm1(v) for v in rv.inputs.get("variables") or []]
    g = _nm1(rv.inputs.get("group"))
    if kind not in _SIMPLE + _CAT + ("correlation", "missing"):
        raise RecordError(f"the {kind!r} plot needs its own package-specific drawing (see Full reproducibility code)")
    if not vs or None in vs:
        raise RecordError("the plotted variables were not recorded")
    used = list(dict.fromkeys(vs + ([g] if g else [])))
    title = getattr(rv.result, "title", "") or ""
    s, nm = begin(rv, "edu.eda.eda_plot", EX, f"exploratory plot ({kind})")
    pairwise = kind in ("correlation", "missing")
    data_block(s, nm, rv, used, complete=None if pairwise else used, n_check=None,
               rows_note=("All rows (pairwise / per-variable missingness)." if pairwise
                          else "Complete cases on the plotted variables."))
    s.need("ggplot2")
    D = lambda v: nm.s(v)  # noqa: E731
    gg = []
    if kind == "missing":
        s.add("Plot data", f"mis <- data.frame(variable = {rvec_str(vs)}, percent = 100 * colMeans(is.na(your_data[, "
                           f"{rvec_str([nm.r[v] for v in vs])}, drop = FALSE])))",
              "mis$variable <- factor(mis$variable, levels = mis$variable[order(mis$percent)])", "mis")
        gg = ["p <- ggplot(mis, aes(x = variable, y = percent)) + geom_col(fill = \"#b2182b\") + coord_flip() +",
              "  geom_text(aes(label = sprintf(\"%.1f%%\", percent)), hjust = -0.1, size = 3) +",
              "  scale_y_continuous(limits = c(0, 105)) + labs(x = NULL, y = \"% missing\")"]
        sub = "paste0(nrow(your_data), \" rows; missing = empty cells\")"
    elif kind == "correlation":
        s.add("Plot data", f"r <- cor(your_data[, {rvec_str([nm.r[v] for v in vs])}], use = \"pairwise.complete.obs\", "
                           "method = \"pearson\")   # each r on the rows complete on that pair", "r",
              "long <- as.data.frame(as.table(r), stringsAsFactors = FALSE); names(long) <- c(\"row\", \"col\", \"r\")",
              f"long$row <- factor(long$row, levels = rev({rvec_str([nm.r[v] for v in vs])}))",
              f"long$col <- factor(long$col, levels = {rvec_str([nm.r[v] for v in vs])})")
        gg = ["p <- ggplot(long, aes(x = col, y = row, fill = r)) + geom_tile(colour = \"white\") +",
              "  geom_text(aes(label = sprintf(\"%.2f\", r)), size = 3.2) +",
              "  scale_fill_gradient2(limits = c(-1, 1), low = \"#2166ac\", mid = \"white\", high = \"#b2182b\") +",
              "  labs(x = NULL, y = NULL, fill = \"Pearson r\")"]
        sub = "paste0(sum(complete.cases(your_data)), \" rows are complete on every variable\")"
    elif kind in _CAT:
        x = vs[0]
        L = [f"your_data[[{nm.q(x)}]] <- factor(as.character(your_data[[{nm.q(x)}]]), levels = "
             f"{rvec_str(rv.var(x).labels)})   # category order"]
        if g:
            L += [f"your_data[[{nm.q(g)}]] <- factor(as.character(your_data[[{nm.q(g)}]]), levels = "
                  f"{rvec_str(rv.var(g).labels)})",
                  f"cnt <- as.data.frame(table(x = your_data[[{nm.q(x)}]], g = your_data[[{nm.q(g)}]]), "
                  "responseName = \"n\")",
                  "tot <- ave(cnt$n, cnt$g, FUN = sum)",
                  "cnt$percent <- ifelse(tot > 0, 100 * cnt$n / tot, 0)   # percent within each group"]
        else:
            L += [f"cnt <- as.data.frame(table(x = your_data[[{nm.q(x)}]]), responseName = \"n\")",
                  "cnt$percent <- if (sum(cnt$n) > 0) 100 * cnt$n / sum(cnt$n) else 0"]
        L.append("cnt   # the plotted counts")
        s.add("Plot data", *L)
        fg = ", fill = g" if g else ""
        xl, gl = nm.q(x), (nm.q(g) if g else "NULL")
        gg = {"bar": [f"p <- ggplot(cnt, aes(x = x, y = n{fg})) + geom_col(position = position_dodge()) +",
                      f"  labs(x = {xl}, y = \"Count\", fill = {gl})"],
              "bar_percent": [f"p <- ggplot(cnt, aes(x = x, y = percent{fg})) + geom_col(position = position_dodge()) +",
                              f"  labs(x = {xl}, y = \"% of valid responses\", fill = {gl})"],
              "bar_horizontal": [f"p <- ggplot(cnt, aes(x = x, y = n{fg})) + geom_col(position = position_dodge()) +",
                                 "  scale_x_discrete(limits = rev(levels(cnt$x))) + coord_flip() +",
                                 f"  labs(x = {xl}, y = \"Count\", fill = {gl})"],
              "bar_clustered": ["p <- ggplot(cnt, aes(x = x, y = n, fill = g)) + geom_col(position = position_dodge()) +",
                                f"  labs(x = {xl}, y = \"Count\", fill = {gl})"],
              "bar_stacked": ["p <- ggplot(cnt, aes(x = g, y = n, fill = x)) + geom_col(position = "
                              "position_stack(reverse = TRUE)) +", f"  labs(x = {gl}, y = \"Count\", fill = {xl})"],
              "bar_stacked100": ["p <- ggplot(cnt, aes(x = g, y = percent, fill = x)) + geom_col(position = "
                                 "position_stack(reverse = TRUE)) +", f"  labs(x = {gl}, y = \"% within group\", "
                                 f"fill = {xl})"],
              "ordinal_dist": ([] if g else ["cnt$g <- factor(\"All\")"]) + [
                  "p <- ggplot(cnt, aes(x = g, y = percent, fill = x)) +",
                  "  geom_col(position = position_stack(reverse = TRUE), colour = \"white\") +",
                  "  geom_text(aes(label = ifelse(percent >= 5, sprintf(\"%.0f%%\", percent), \"\")),",
                  "    position = position_stack(vjust = 0.5, reverse = TRUE), size = 3) +",
                  "  scale_fill_brewer(palette = \"RdYlBu\", direction = 1) + coord_flip() +",
                  f"  labs(x = {gl if g else 'NULL'}, y = \"% of valid responses\", fill = {xl})"]}[kind]
        sub = "paste0(\"n = \", nrow(your_data), \" complete cases\")"
    else:
        a = vs[0]
        if kind == "histogram":
            gg = [f"p <- ggplot(your_data, aes(x = {D(a)}" + (f", fill = {D(g)}" if g else "") + ")) +",
                  f"  geom_histogram(bins = 30, colour = \"white\", alpha = {0.6 if g else 0.9}, position = \"identity\") +",
                  f"  labs(x = {nm.q(a)}, y = \"Count\")"]
        elif kind == "density":
            gg = [f"p <- ggplot(your_data, aes(x = {D(a)}" + (f", fill = {D(g)}, colour = {D(g)}" if g else "") + ")) +",
                  f"  geom_density(alpha = 0.35) + labs(x = {nm.q(a)}, y = \"Density\")"]
        elif kind in ("boxplot", "violin"):
            xg = D(g) if g else 'factor("")'
            gg = [f"p <- ggplot(your_data, aes(x = {xg}, y = {D(a)}"
                  + (f", fill = {D(g)}" if g else "") + ")) +"]
            gg += (["  geom_boxplot(outlier.alpha = 0.5, show.legend = FALSE) +"] if kind == "boxplot" else
                   ["  geom_violin(trim = FALSE, show.legend = FALSE) +",
                    "  geom_boxplot(width = 0.12, fill = \"white\", outlier.shape = NA) +"])
            gg.append(f"  labs(x = {nm.q(g) if g else 'NULL'}, y = {nm.q(a)})")
        else:
            b = vs[1]
            gg = [f"p <- ggplot(your_data, aes(x = {D(a)}, y = {D(b)}" + (f", colour = {D(g)}" if g else "") + ")) +",
                  f"  geom_point(alpha = 0.4) + labs(x = {nm.q(a)}, y = {nm.q(b)})"]
        sub = "paste0(\"n = \", nrow(your_data), \" complete cases\")"
    gg.append(f"p <- p + labs(title = {r_str(comment_text(title, 100))}, subtitle = {sub}) + theme_minimal()")
    gg.append("print(p)   # ggsave(\"plot.png\", p, width = 7, height = 4.8) saves it")
    s.add("Plot", *gg)
    s.explain("ggplot(...)", "The same plot as StatExplore's: the same rows (complete cases on the plotted variables, "
              "or all rows for correlations / missingness), category order and plot geometry.")
    if kind in _CAT:
        s.explain("table(...)", "The plotted counts; the percentages are within each group when grouped.")
    return s


# ------------------------------------------------------------------------------------------------ count screening
def count_screening(rv: RecordView):
    rec = (getattr(rv.result, "values", None) or {}).get("screening") or {}
    sp = rec.get("spec") or rv.inputs.get("screening") or {}
    if sp.get("outcome_kind") != "count" or sp.get("design", "independent") != "independent":
        raise RecordError("only independent-rows screening of a declared count outcome has a concise route")
    adj = sp.get("adjust", "BH")
    if adj not in ("BH", "BY", "holm", "bonferroni", "none"):
        raise RecordError(f"adjustment {adj!r} is not a p.adjust() method")
    hyp = rec.get("hypotheses") or []
    valid = [h for h in hyp if h.get("status") == "valid"]
    if not valid:
        raise RecordError("no screening test has a valid result")
    m = (rec.get("family") or {}).get("m")
    if not isinstance(m, int) or m < len(valid):
        raise RecordError("the family size m was not recorded")
    y = sp.get("outcome") or rec.get("outcome")
    common = sp.get("sample_policy") == "common"
    preds = [h["predictor"] for h in hyp if h.get("status") != "refused"]
    s, nm = begin(rv, "edu.other.count", EX, "count-outcome screening (one-predictor count models)")
    cols = list(dict.fromkeys([y] + preds))
    data_block(s, nm, rv, cols, complete=cols if common else None, n_check=None,
               rows_note="Common sample: rows complete on the outcome and every tested predictor." if common else
               "Each test uses the rows complete on the outcome and its predictor.")
    s.need("MASS")
    conf = num(sp.get("conf", 0.95))
    s.add("Function", f"count_test <- function(x, method, ref = NA, comp = NA, alternative = \"two.sided\") {{",
          f"  d <- droplevels(na.omit(your_data[, c({nm.q(y)}, x), drop = FALSE]))",
          f"  y <- d[[{nm.q(y)}]]; xv <- d[[x]]",
          "  if (is.factor(xv)) xv <- if (nlevels(xv) == 2) factor(xv, levels = c(ref, comp)) else relevel(xv, ref = ref)",
          "  fit_with <- function(f) switch(method,",
          "    poisson = glm(f, family = poisson(link = \"log\"), control = glm.control(epsilon = 1e-11, maxit = 200)),",
          "    quasipoisson = glm(f, family = quasipoisson(link = \"log\"), control = glm.control(epsilon = 1e-11, maxit = 200)),",
          "    nb2 = MASS::glm.nb(f, link = log, control = glm.control(maxit = 25)))",
          "  fit <- fit_with(y ~ xv)",
          "  phi <- sum(residuals(fit, type = \"pearson\")^2) / df.residual(fit)   # Pearson dispersion (quasi-Poisson)",
          "  if (is.factor(xv) && nlevels(xv) > 2) {   # 3+ groups: omnibus test against the intercept-only model",
          "    fit0 <- fit_with(y ~ 1); q <- df.residual(fit0) - df.residual(fit)",
          "    stat <- if (method == \"quasipoisson\") (deviance(fit0) - deviance(fit)) / q / phi else",
          "      2 * (as.numeric(logLik(fit)) - as.numeric(logLik(fit0)))",
          "    p <- if (method == \"quasipoisson\") pf(stat, q, df.residual(fit), lower.tail = FALSE) else",
          "      pchisq(stat, q, lower.tail = FALSE)",
          "    return(data.frame(predictor = x, method = method, n = nrow(d), count_ratio = NA, ci_low = NA, ci_high = NA,",
          "      statistic = stat, p = p))",
          "  }",
          "  cf <- (if (method == \"quasipoisson\") summary(fit, dispersion = phi) else summary(fit))$coefficients",
          "  b <- cf[2, 1]; se <- cf[2, 2]; stat <- b / se",
          "  tdf <- if (method == \"quasipoisson\") df.residual(fit) else Inf   # t on the residual df, else z",
          "  p <- switch(alternative, two.sided = min(1, 2 * pt(-abs(stat), tdf)), greater = pt(stat, tdf, lower.tail = FALSE),",
          "    less = pt(stat, tdf))",
          f"  crit <- if (alternative == \"two.sided\") qt(1 - (1 - {conf}) / 2, tdf) else qt({conf}, tdf)",
          "  data.frame(predictor = x, method = method, n = nrow(d), count_ratio = exp(b),",
          "    ci_low = if (alternative == \"less\") 0 else exp(b - crit * se),",
          "    ci_high = if (alternative == \"greater\") Inf else exp(b + crit * se), statistic = stat, p = p)",
          "}")
    T = []
    for h in valid:
        x = h["predictor"]
        args = [nm.q(x), r_str(h["method"])]
        if rv.var(x).categorical:
            args += [f"ref = {r_str(_label(rv, x, h.get('reference')))}"]
            if h.get("comparison") is not None:
                args += [f"comp = {r_str(_label(rv, x, h.get('comparison')))}"]
        if h.get("alternative", "two.sided") != "two.sided":
            args.append(f"alternative = {r_str(h['alternative'])}")
        T.append(f"  count_test({', '.join(args)}),")
    T[-1] = T[-1].rstrip(",")
    excl = [h for h in hyp if h.get("status") != "valid"]
    s.add("Tests", "res <- rbind(", *T, ")")
    if excl:
        s.add("Tests", *[f"# not in this code ({h.get('status')}): {comment_text(h.get('predictor_label') or h['predictor'], 40)}"
                         f" - {comment_text(h.get('failure') or '', 80)}" for h in excl])
    s.add("Tests", f"res$p_adj <- p.adjust(res$p, method = {r_str(adj)}, n = {m})   # family of m = {m} hypotheses", "res")
    s.explain("count_test(...)", "One-predictor count regression with a log link (Poisson, negative binomial NB2 or "
              "quasi-Poisson with the Pearson dispersion); exp(B) is the ratio of expected counts. A predictor with "
              "3+ groups gets an omnibus likelihood-ratio (or F) test.")
    s.explain(f"p.adjust(..., method = {r_str(adj)}, n = {m})", "Multiplicity adjustment within this screening family "
              "(m as recorded, failed / refused tests included when the denominator is 'planned').")
    s.meta["omitted"] = ("the estimability refusals (separation, NB2 boundary), the log-scale p-values below the double "
                         "range and the hypothesis identities (see Full reproducibility code)")
    return s


# ------------------------------------------------------------------------------------------------ Compare approaches
_RANK = {EX: 0, "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD": 1}


def approach_comparison(record: Any, project: Any) -> Script:
    """Compare approaches: every fit of the roster, each written by its own route, on one prepared data file (all fits
    share the comparison's data view). Needs the project that holds the fits (the comparison runs no R code itself)."""
    from . import route_key, routes
    from .record import read

    roster = ((getattr(record, "values", None) or {}).get("comparison") or {}).get("roster") or []
    if not roster:
        raise RecordError("the comparison has no recorded roster of fits")
    by_id = {r.id: r for r in getattr(project, "results", None) or []}
    missing = [str(row.get("result_id")) for row in roster if row.get("result_id") not in by_id]
    if missing:
        raise RecordError("the fits of this comparison are not all in the open project (" + ", ".join(missing) + ")")
    subs = []
    for row in roster:
        res = by_id[row["result_id"]]
        route = routes().get(route_key(res))
        label = str(row.get("label") or res.title)
        if route is None or route.build is None:
            raise RecordError(f"{label}: {route.reason if route else 'no educational route'}")
        if getattr(getattr(res, "status", None), "value", "ok") not in ("ok", "warning"):
            raise RecordError(f"{label}: the fit did not complete")
        rv = read(res)
        sub = route.build(rv)
        if sub.status not in _RANK:
            raise RecordError(f"{label}: its route is {sub.status}")
        subs.append((label, res, rv, sub))
    first = subs[0][2]
    for label, _r, rv, _s in subs[1:]:
        if (rv.filters, rv.derived, [t.get("description") for t in rv.treatments]) != (
                first.filters, first.derived, [t.get("description") for t in first.treatments]):
            raise RecordError(f"{label}: analysed a different data view than the first fit")
    status = max((sub.status for *_x, sub in subs), key=lambda st: _RANK[st])
    from .common import STATUS_TEXT

    s = Script(title="Your analysis in R: compare approaches", status=status, route_id="edu.other.approach_comparison")
    s.head_notes.append(f"StatExplore comparison {getattr(record, 'id', '')} ({getattr(record, 'created_at', '')}): "
                        f"{len(subs)} fits, each written as its own result's code; nothing is ranked or selected.")
    s.head_notes.append(f"Status {status}: {STATUS_TEXT.get(status, '')}.")
    cols: list[str] = []
    for k, (label, res, rv, sub) in enumerate(subs, start=1):
        s.need(*sub.packages)
        for c in sub.meta.get("data_columns") or []:
            if c not in cols:
                cols.append(c)
        sec = f"Approach {k}: {comment_text(label, 70)}"
        s.add(sec, f"# result {getattr(res, 'id', '')}, status {sub.status}")
        for name, body in sub.sections:
            if name in ("Diagnostics", "Plot"):
                continue
            s.add(sec, *body)
        if sub.differences:
            s.differences = (s.differences + " " if s.differences else "") + f"{label}: {sub.differences}"
    s.meta.update({"data_columns": cols, "data_file": DATA_FILE, "numeric_codes": [], "data_record": subs[0][1]})
    s.data_note = (f"Needs {DATA_FILE} (the prepared data of the compared fits, exported only with your consent) with "
                   f"the columns: {', '.join(cols)}. Each approach keeps its own complete cases.")
    s.explain("one block per approach", "Each block is the concise code of that fit's own result (same data view, "
              "coding and options); compare the printed estimates side by side. No approach is chosen.")
    s.meta["omitted"] = "each fit's diagnostics and plots (shown with each result's own code)"
    return s
