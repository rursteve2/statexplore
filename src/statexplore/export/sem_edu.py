"""v1.7.0 workstream res (E): 'Your analysis in R' (educational R code view) for a SEM result, route edu.sem.

Registered through extensions/ws_sem_res.py (hook EDU_CODE_ROUTES). Concise lavaan code on the exported prepared data
(analysis_data.csv, written only with consent) with the SAME model and the same lavaan options as the recorded fit:
the model text is the canonical emit() of the stored model with readable R names, the arguments are produced by the
same estimator registry and lavaan_args() as the engine. The developer tests run it in a fresh Rscript and compare
its estimates, SEs and fit measures with the stored result (EXACT_EQUIVALENT). Generated R contains no user text
except through r_str / comment_text, and only syntactic R names (aliases otherwise).
"""
from __future__ import annotations

import re
from typing import Any

from .edu_code_routes.common import RecordError, RecordView, begin, data_block, num
from .edu_code_routes.rsafe import comment_text, r_str, rvec_str

EX = "EXACT_EQUIVALENT"
ROUTE_KEY = "sem"
METHOD_IDS = ("SEM01",)
# v171/pre: a plain lavaan call differentiates with a fixed step; standard errors agree within 1e-4 in these units
PLAIN_SD, PLAIN_MEAN = (1e-2, 1e3), 1e4
_SYM = re.compile(r"^[A-Za-z][A-Za-z0-9_.]*$")


class _Names:
    """`lavaan_args` view: R names for model names (observed -> data column, latent / labels -> safe symbol)."""

    def __init__(self, mapping: dict[str, str]):
        self.mapping = mapping

    def r(self, n: str) -> str:
        return self.mapping[n]


class _B:
    def __init__(self, model, names, group_labels):
        self.model, self.names, self.group_labels = model, names, group_labels


def build(rv: RecordView):
    from ..analysis.sem.engine import lavaan_args
    from ..analysis.sem.model import SemModel
    from ..analysis.sem.report import model_family
    from ..analysis.sem.syntax import emit

    c = (getattr(rv.result, "values", None) or {}).get("sem")
    if not isinstance(c, dict) or c.get("state") != "fitted":
        raise RecordError("no fitted SEM contract in this result")
    if c.get("fit_unavailable"):             # v171/pre: the plain call stops for these data
        raise RecordError("an item or item pair has no observed values; lavaan's plain call cannot fit this model")
    scales = [x for x in (c.get("preflight") or {}).get("scales") or [] if x.get("sd")]
    if any(not PLAIN_SD[0] <= x["sd"] <= PLAIN_SD[1] or (x.get("mean_in_sd") or 0) > PLAIN_MEAN for x in scales):
        raise RecordError("the units of a variable are outside the range in which lavaan's plain call gives the same "
                          "standard errors")
    m = SemModel.from_dict(c["model"])
    o = m.options
    obs = list(m.observed())
    cols = obs + ([o.group] if o.group else [])
    fam = {"cfa": "confirmatory factor analysis (lavaan)", "latent": "structural equation model (lavaan)",
           "path": "path model (lavaan)"}[model_family(c)]
    s, nm = begin(rv, "edu.sem", EX, fam, names=cols)
    from .edu_code_routes.rsafe import Names

    nm = Names(cols, syntactic_only=True)          # lavaan model syntax takes plain names only
    listwise = o.missing == "listwise"
    data_block(s, nm, rv, cols, complete=cols if listwise else None,
               n_check=c["sample"]["analysis_n"] if listwise and not o.group else None,
               factors=[o.group] if o.group else [])
    taken = set(nm.r.values())
    mapping = {n: nm.r[n] for n in obs}
    if o.group:
        mapping[o.group] = nm.r[o.group]

    def safe(n: str, prefix: str) -> str:
        cand = n if _SYM.match(n) and n not in taken and not n.startswith("sx_") else None
        i = 1
        while cand is None or cand in taken:
            cand = f"{prefix}{i}"
            i += 1
        taken.add(cand)
        return cand

    for n in m.latents():
        mapping[n] = safe(n, "F")
    labels = [p.label for p in m.params if p.label] + [d.name for d in m.defined]
    for lab in labels:
        for x in (lab if isinstance(lab, tuple) else (lab,)):
            if x and x not in mapping:
                mapping[x] = safe(x, "L")
    for n in obs:
        v = rv.var(n)
        col = nm.dollar("your_data", n)
        if n in o.ordered:
            if v.categorical:
                s.add("Data", f"{col} <- ordered(as.character({col}), levels = {rvec_str(v.labels)})   # ordered item")
            else:
                raise RecordError(f"ordered item {n} has no recorded categories")
        elif v.categorical:
            if n not in o.treat_continuous:
                raise RecordError(f"{n} is categorical and not listed as continuous")
            try:
                codes = [float(x) for x in v.codes]
            except (TypeError, ValueError):
                raise RecordError(f"{n} has no numeric category codes") from None
            s.add("Data", f"{col} <- c({', '.join(num(x) for x in codes)})[match({col}, {rvec_str(v.labels)})]"
                          "   # analysed as continuous (your recorded choice): category -> its numeric code")
    if o.group:
        s.add("Data", f"your_data <- your_data[!is.na({nm.dollar('your_data', o.group)}), , drop = FALSE]   # rows "
                      "with a group")
    renamed = [(n, r) for n, r in mapping.items() if n in m.latents() and r != n]
    if renamed:
        s.add("Model", "# Factor names written as R-safe names: " + "; ".join(
            f"{comment_text(n, 40)} -> {r}" for n, r in renamed))
    text = emit(m, name=lambda n: mapping[n], label=lambda n: mapping[n])
    s.add("Model", "model <- '", *text.rstrip("\n").split("\n"), "'")   # only syntactic R names inside
    s.need("lavaan")
    args = [(k, v) for k, v in lavaan_args(_B(m, _Names(mapping), list((c.get("binding") or {}).get("group_labels")
                                                                     or [])))
            if k not in ("model", "data")]
    s.add("Fit", "fit <- lavaan::sem(model, data = your_data" + "".join(f",\n  {k} = {v}" for k, v in args) + ")")
    from ..analysis.sem import robust_wls as RW

    held = RW.applies(o.to_dict())                       # v1.7.1 R2-3: lavaan would print the withheld indices
    s.add("Results",
          *([f"# Fit measures are listed below, not in summary(): the robust CFI, TLI, NNFI and RNI are {RW.REASON}.",
             "summary(fit, standardized = TRUE, ci = TRUE)"] if held else
            ["summary(fit, fit.measures = TRUE, standardized = TRUE, ci = TRUE)"]),
          f"pe <- lavaan::parameterEstimates(fit, ci = TRUE, level = {num(o.conf)}, standardized = TRUE)",
          "pe[, c(\"lhs\", \"op\", \"rhs\", \"est\", \"se\", \"ci.lower\", \"ci.upper\", \"std.all\")]",
          "lavaan::fitMeasures(fit, c(\"chisq\", \"df\", \"pvalue\", \"cfi\", \"tli\", \"rmsea\", \"srmr\"))",
          *(["lavaan::fitMeasures(fit, c(\"chisq.scaled\", \"pvalue.scaled\", \"cfi.scaled\", \"tli.scaled\", "
             "\"rmsea.scaled\", \"rmsea.robust\"))"] if held else []))
    s.add("Checks", "lavaan::lavInspect(fit, \"converged\")   # TRUE: the estimation converged",
          "lavaan::lavInspect(fit, \"post.check\")  # TRUE: no negative variances / non-PD latent covariance matrix")
    s.explain("lavaan::sem(...)", "Fits the model with the same estimator, missing-data rule and scaling as the "
              "StatExplore result.")
    s.explain("standardized = TRUE", "Adds std.all (completely standardized) estimates; their standard errors are "
              "not shown here.")
    s.explain("fitMeasures", "Fit indices describe how closely the model reproduces the covariances; cut-offs are "
              "heuristics, not proof that the model is right.")
    s.meta["mapping"] = mapping
    return s


def ROUTES(Route) -> list[Any]:
    return [Route(ROUTE_KEY, METHOD_IDS, EX, build, "", configurations="CFA, latent SEM and path models; ML / MLR / "
                  "WLSMV, listwise / FIML, groups and equality constraints as recorded", packages=("lavaan",))]
