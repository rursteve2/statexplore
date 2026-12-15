"""Exploratory summaries (C51) and the results that have no concise educational route of their own."""
from __future__ import annotations

from .common import RecordError, RecordView, begin, data_block, rvec_str

EX = "EXACT_EQUIVALENT"
NA = "NOT_AVAILABLE"


def _more(name):
    def build(rv):
        from . import more_v160

        return getattr(more_v160, name)(rv)
    build.__name__ = name
    return build


def _needs_project(rv):
    raise RecordError("a Compare approaches result is written from its fits, which live in the project")


def ROUTES(Route):
    return [
        Route("eda.describe", ("C51",), EX, describe, "C51"),
        Route("eda.frequencies", ("C51",), EX, frequencies, "C51"),
        Route("eda.crosstab", ("C51", "C23"), EX, crosstab, "C23"),
        # v1.6.0 (OWN-160-10): eda_plot, model / approach comparison, teaching plot and count screening have routes
        Route("eda.eda_plot", ("X11",), EX, _more("eda_plot"), "C51",
              configurations="histogram, density, boxplot, violin, scatter, correlation heat map, missingness and the "
                             "categorical bar / percent / stacked / ordinal plots (pairs and mosaic: Full code)",
              packages=("ggplot2",)),
        Route("other.model_comparison", ("X02",), EX, _more("model_comparison"), "C11",
              configurations="linear, binary logistic and ordinal models; common or own complete-case samples "
                             "(multinomial: Full reproducibility code)"),
        Route("other.approach_comparison", ("X02",), EX, _needs_project, "C11",
              configurations="every fit of the roster written by its own route on one prepared data file; the status "
                             "is the weakest of the fits' statuses"),
        Route("other.screening", ("X08",), NA, None, "C11",
              reason="Statistical Screening fits many models by design; the selected analyses have their own code, and "
                     "the exact screen is in the Full reproducibility code (listed for owner review)"),
        Route("other.amd_validation", ("X09",), NA, None, "C11",
              reason="AMD validation reruns the whole search pipeline; the selected model's code is shown with that "
                     "model, the exact validation is in the Full reproducibility code (search / selection and "
                     "validation cannot be summarised as one short script)"),
        Route("other.teaching_plot", ("X05",), EX, _more("teaching_plot"), "C51",
              configurations="linear and binary logistic models: interaction test, coefficients and the plotted "
                             "predictions with CIs (conditional slopes / Johnson-Neyman: Full code)"),
        Route("other.r_console", ("X06",), NA, None, "C51",
              reason="R Console results are your own code"),
        Route("other.count", ("X08",), EX, _more("count_screening"), "C43",
              configurations="Statistical Screening of a declared count outcome on independent rows: Poisson / NB2 / "
                             "quasi-Poisson one-predictor tests and the family's p.adjust() (survey design: Full code)",
              packages=("MASS",)),
        Route("other.stable", ("X08",), NA, None, "C11", reason="an internal stability summary"),
    ]


def _names(rv: RecordView, key: str) -> list[str]:
    v = rv.inputs.get(key)
    if isinstance(v, list):
        return [x["name"] for x in v if isinstance(x, dict) and "name" in x]
    if isinstance(v, dict) and "name" in v:
        return [v["name"]]
    return []


def describe(rv: RecordView):
    vs, grp = _names(rv, "variables"), _names(rv, "group")
    s, nm = begin(rv, "edu.eda.describe", EX, "descriptive statistics")
    data_block(s, nm, rv, vs + grp, complete=None, n_check=None,
               rows_note="Available-case per variable (each statistic uses that variable's non-missing values).")
    s.need("psych")
    cols = rvec_str([nm.r[v] for v in vs])
    if grp:
        s.add("Results", f"psych::describeBy(your_data[, {cols}, drop = FALSE], group = your_data[[{nm.q(grp[0])}]], "
              "mat = TRUE, digits = 15)")
    else:
        s.add("Results", f"psych::describe(your_data[, {cols}, drop = FALSE])   # n, mean, sd, median, range, skew ...")
    s.add("Plot", *[f"hist({nm.dollar('your_data', v)}, main = {nm.q(v)})" for v in vs[:4]])
    s.explain("psych::describe()", "Descriptive statistics of each variable on its available values.")
    return s


def frequencies(rv: RecordView):
    vs = _names(rv, "variables")
    s, nm = begin(rv, "edu.eda.frequencies", EX, "frequency tables")
    data_block(s, nm, rv, vs, complete=None, n_check=None)
    L = []
    for v in vs:
        L += [f"tab <- table({nm.dollar('your_data', v)}, useNA = \"ifany\"); tab",
              f"100 * prop.table(table({nm.dollar('your_data', v)}))   # valid percent (missing excluded)"]
    s.add("Results", *L)
    s.add("Plot", *[f"barplot(table({nm.dollar('your_data', v)}), main = {nm.q(v)})" for v in vs[:4]])
    s.explain("table(); prop.table()", "Counts per category and valid percentages.")
    return s


def crosstab(rv: RecordView):
    r, c = _names(rv, "row"), _names(rv, "col")
    if not r or not c:
        raise RecordError("the cross-tabulated variables were not recorded")
    s, nm = begin(rv, "edu.eda.crosstab", EX, "cross-tabulation")
    data_block(s, nm, rv, r + c, complete=r + c, n_check=None)
    s.add("Results", f"tab <- table({nm.dollar('your_data', r[0])}, {nm.dollar('your_data', c[0])}); tab",
          "100 * prop.table(tab, 1)   # row percentages",
          "chisq.test(tab, correct = FALSE)   # Pearson chi-square, no continuity correction")
    s.add("Plot", "mosaicplot(tab, main = \"Cross-tabulation\")")
    s.explain("chisq.test(tab, correct = FALSE)", "Test of independence (descriptive context).")
    return s
