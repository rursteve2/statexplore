"""Complex-survey analyses (C53-C56): always the declared design object, domain analysis by subset()."""
from __future__ import annotations

from .common import RecordError, RecordView, begin, data_block, num, r_str, rvec_str

EX = "EXACT_EQUIVALENT"


def ROUTES(Route):
    conf = "Taylor (weights / PSU / strata / FPC, nest, lonely-PSU policy) or replicate weights (JK1, BRR, bootstrap)"
    return [Route(f"survey.{k}", (m,), EX, survey, m, configurations=conf)
            for k, m in (("mean", "C53"), ("proportion", "C53"), ("crosstab", "C55"), ("linear", "C54"),
                         ("logistic", "C54"), ("rank", "C56"))]


def survey(rv: RecordView):
    from ...analysis.survey import SurveyDesign

    kind = rv.inputs.get("analysis")
    d = SurveyDesign.from_dict(rv.inputs.get("design") or {})
    variables = list(rv.inputs.get("variables") or [])
    outcome = rv.inputs.get("outcome")
    used = list(dict.fromkeys(([outcome] if outcome else []) + variables))
    dv = d.variables()
    s, nm = begin(rv, f"edu.survey.{kind}", EX, {
        "mean": "survey-weighted means", "proportion": "survey-weighted proportions",
        "crosstab": "survey-adjusted cross-tabulation (Rao-Scott)", "linear": "survey-weighted linear regression",
        "logistic": "survey-weighted logistic regression", "rank": "design-based rank test"}[kind])
    numeric_codes = tuple(n for n in [d.weight, d.fpc, *d.replicate_weights] if n and rv.var(n).categorical)
    if numeric_codes:
        raise RecordError("a categorical-coded weight / FPC column needs StatExplore's code map")
    cols = list(dict.fromkeys(used + dv))
    data_block(s, nm, rv, cols, complete=None, n_check=None,
               rows_note="All rows of the recorded view: the design uses every row with design information; the "
                         "analysis is a domain (subset) of that design, never a filtered copy of the data.")
    s.need("survey")
    q = lambda n: f"~{nm.s(n)}"  # noqa: E731
    s.add("Design", f"options(survey.lonely.psu = {r_str(d.lonely_psu)})   # explicit single-PSU policy",
          f"des_rows <- complete.cases(your_data[, {rvec_str([nm.r[c] for c in dv])}, drop = FALSE])",
          "your_data <- your_data[des_rows, , drop = FALSE]   # rows with complete design information")
    for n in used:
        if rv.var(n).categorical:
            s.add("Design", f"{nm.dollar('your_data', n)} <- droplevels({nm.dollar('your_data', n)})")
    if d.weight:
        s.add("Design", f"stopifnot(all({nm.dollar('your_data', d.weight)} >= 0))")
    if d.replicate_weights:
        s.add("Design", f"des <- svrepdesign(data = your_data, repweights = your_data[, "
              f"{rvec_str([nm.r[r] for r in d.replicate_weights])}],",
              f"  weights = {q(d.weight) if d.weight else 'NULL'}, type = {r_str(d.replicate_type)}, "
              "combined.weights = TRUE)")
    else:
        s.add("Design", f"des <- svydesign(ids = {q(d.psu) if d.psu else '~1'}, strata = "
              f"{q(d.strata) if d.strata else 'NULL'}, weights = {q(d.weight) if d.weight else 'NULL'},",
              f"  fpc = {q(d.fpc) if d.fpc else 'NULL'}, nest = {'TRUE' if d.nest else 'FALSE'}, data = your_data)")
    s.add("Design", f"keep <- complete.cases(your_data[, {rvec_str([nm.r[c] for c in used])}, drop = FALSE])",
          "sub <- subset(des, keep)   # domain analysis: the full design is kept for the variance",
          f"stopifnot(sum(keep) == {int(rv.n_used)})" if rv.n_used is not None else "")
    s.explain("svydesign(ids, strata, weights, fpc, nest)" if not d.replicate_weights else "svrepdesign(...)",
              "Declares the sampling design; every standard error below comes from it, never from treating the "
              "weights as frequencies.")
    s.explain("subset(des, keep)", "Domain (subpopulation) analysis: subsetting the DESIGN keeps the correct "
              "variance; subsetting the data first would not.")
    import re as _re

    m = _re.search(r"qnorm\(1 - \(1 - ([0-9.eE+-]+)\) / 2\)|level = ([0-9.eE+-]+)\)", rv.result.script or "")
    conf = float((m.group(1) or m.group(2)) if m else 0.95)
    if kind == "mean":
        s.add("Fit", *[f"m <- svymean({q(v)}, sub, deff = \"replace\"); m; confint(m, level = " + num(conf) + ")" for v in variables])
        s.explain("svymean(..., deff = \"replace\")", "Weighted mean with its design-based SE; design effect "
                  "relative to simple random sampling with replacement.")
    elif kind == "proportion":
        s.add("Fit", *[f"svymean({q(v)}, sub); svytable({q(v)}, sub)" for v in variables])
    elif kind == "crosstab":
        a, b = variables
        s.add("Fit", f"svytable(~{nm.s(a)} + {nm.s(b)}, sub)   # weighted counts",
              f"svychisq(~{nm.s(a)} + {nm.s(b)}, sub, statistic = \"F\")   # Rao-Scott second-order F test")
        s.explain("svychisq(..., statistic = \"F\")", "Chi-square test of independence corrected for the design.")
    elif kind in ("linear", "logistic"):
        preds = [n for n in variables if n != outcome]
        r = " + ".join(nm.s(p) for p in preds)
        if kind == "logistic":
            v = rv.var(outcome)
            if not v.categorical:
                raise RecordError("numeric binary survey outcome")
            s.add("Fit", f"lv <- levels(droplevels({nm.dollar('your_data', outcome)}[keep]))",
                  f"sub <- update(sub, event = as.integer({nm.s(outcome)} == lv[2]))   # event = second category",
                  f"fit <- svyglm(event ~ {r}, design = sub, family = quasibinomial())")
        else:
            s.add("Fit", f"fit <- svyglm({nm.s(outcome)} ~ {r}, design = sub)")
        s.add("Results", "summary(fit)   # design-based SE, t tests on the design df",
              f"confint(fit, level = {num(conf)})",
              *(["exp(cbind(odds_ratio = coef(fit), confint(fit, level = " + num(conf) + ")))"] if kind == "logistic"
                else []),
              *[f"regTermTest(fit, ~{nm.s(p)})   # design-based Wald F test of the term" for p in preds])
        s.explain("svyglm(...)", "Survey-weighted " + ("logistic (quasibinomial)" if kind == "logistic" else "linear")
                  + " regression; not ordinary glm/lm, whose standard errors would ignore the design.")
    elif kind == "rank":
        g = next(n for n in variables if n != outcome)
        scores = rv.inputs.get("rank_scores", "wilcoxon")
        yv = rv.var(outcome)
        ry = f"as.integer({nm.s(outcome)})" if yv.categorical else nm.s(outcome)   # ordinal: category order
        s.add("Fit", f"sub <- update(sub, ry = {ry}, rg = droplevels(factor({nm.s(g)})))",
              f"test <- svyranktest(ry ~ rg, sub, test = {r_str(scores)}); test")
        s.explain("svyranktest()", "Lumley-Scott design-based rank test: ranks are estimated population ranks.")
    else:
        raise RecordError(f"survey analysis {kind!r}")
    return s
