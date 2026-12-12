"""Multiple-imputation educational code from a confirmed imputation PLAN and a fixed analysis model (contract 03/05).

The plan is the immutable plan record of the MI workspace (handoff 03 §2): per-target `methods`, `predictorMatrix`
(target -> predictors), `where` (cells to impute; structural cells excluded), `blocks`, `visitSequence`, `donors`, `m`,
`maxit`, `seed`, `passive` (derived variable -> formula over other variables). The analysis is fitted in EVERY completed
data set with `with()` and pooled with `pool()` (Rubin's rules): never stacked as independent rows, never averaged SEs /
p-values / CI limits. Integration note: `plan_from_record` reads the plan from a stored MI result; the binding to the
`mi` / `pool` workstreams' record layout is completed at integration (see docs/v1.5.0/WS_RCODE_NOTES.md).
"""
from __future__ import annotations

import re
from typing import Any

from .rsafe import Names, comment_text, r_number, r_str, rvec_str
from .writer import DATA_FILE, Script

EX = "EXACT_EQUIVALENT"
MICE_METHODS = {"pmm", "norm", "norm.nob", "norm.boot", "norm.predict", "mean", "logreg", "logreg.boot", "polyreg",
                "polr", "lda", "cart", "rf", "sample", "midastouch", "2l.norm", "2l.pan", "2lonly.norm", "2lonly.pmm",
                "quadratic", "ri", ""}
_FORMULA_TOKEN = re.compile(r"^[A-Za-z0-9_.()^*+\-/ :~]*$")


class PlanError(ValueError):
    pass


def _model_call(analysis: dict[str, Any], nm: Names) -> str:
    """The analysis model fitted in every completed data set (same formula, coding, family everywhere)."""
    kind = analysis.get("model", "lm")
    y = analysis["outcome"]
    preds = list(analysis.get("predictors") or [])
    r = " + ".join(nm.s(p) for p in preds) or "1"
    if kind == "lm":
        return f"lm({nm.s(y)} ~ {r})"
    if kind == "logistic":
        return f"glm({nm.s(y)} ~ {r}, family = binomial())"
    if kind == "poisson":
        off = analysis.get("exposure")
        return f"glm({nm.s(y)} ~ {r}{f' + offset(log({nm.s(off)}))' if off else ''}, family = poisson())"
    raise PlanError(f"no concise MI analysis route for model {kind!r}")


def for_plan(plan: dict[str, Any], analysis: dict[str, Any], columns: dict[str, str], *, title: str = "",
             data_file: str = DATA_FILE) -> Script:
    """`columns`: original column name -> 'numeric' | 'character' (factor levels in plan['levels'][name])."""
    names = list(columns)
    nm = Names(names, syntactic_only=True)      # mice builds formulas from column names: plain names only
    methods = dict(plan.get("methods") or {})
    for v, m in methods.items():
        if v not in columns:
            raise PlanError(f"plan method for unknown variable {v!r}")
        if m not in MICE_METHODS and not str(m).startswith("~"):
            raise PlanError(f"unknown imputation method {m!r}")
    s = Script(title=title or "Your analysis in R: multiple imputation and pooled analysis", status=EX,
               route_id=f"edu.mi.{analysis.get('model', 'lm')}")
    s.head_notes.append("Generated from the confirmed imputation plan and the fixed analysis model (not current "
                        "settings).")
    s.need("mice")
    levels = plan.get("levels") or {}
    cls = ", ".join(f"{r_str(c)} = {r_str(t)}" for c, t in columns.items())
    D = [f"data_file <- {r_str(data_file)}   # the INCOMPLETE analysis data (missing cells empty), exported with consent",
         "if (!file.exists(data_file)) stop(\"Data file not found: \", data_file, call. = FALSE)",
         "your_data <- read.csv(data_file, check.names = FALSE, na.strings = \"\", fileEncoding = \"UTF-8\",",
         f"  colClasses = c({cls}))"]
    al = nm.aliased
    if al:
        D.append(f"names(your_data)[match({rvec_str([o for o, _ in al])}, names(your_data))] <- {rvec_str([r for _, r in al])}")
    for c, lv in levels.items():
        ordered = c in (plan.get("ordered") or [])
        D.append(f"{nm.dollar('your_data', c)} <- factor({nm.dollar('your_data', c)}, levels = {rvec_str(lv)}"
                 + (", ordered = TRUE" if ordered else "") + ")")
    if plan.get("n_rows") is not None:
        D.append(f"stopifnot(nrow(your_data) == {int(plan['n_rows'])})")
    s.add("Data", *D)
    P = ["method <- mice::make.method(your_data)   # starting point; the confirmed plan below overrides it"]
    for v, m in methods.items():
        if str(m).startswith("~"):
            f = str(m)
            if not _FORMULA_TOKEN.match(f):
                raise PlanError("unsafe passive formula")
            for n in sorted(names, key=len, reverse=True):
                f = re.sub(rf"(?<![A-Za-z0-9_.]){re.escape(n)}(?![A-Za-z0-9_.])", nm.s(n), f)
            P.append(f"method[{nm.q(v)}] <- {r_str(f)}   # passive: recomputed from the imputed values")
        else:
            P.append(f"method[{nm.q(v)}] <- {r_str(m)}")
    pm = plan.get("predictorMatrix")
    if pm is not None:
        P.append("pred <- matrix(0, ncol(your_data), ncol(your_data), dimnames = list(names(your_data), names(your_data)))")
        for tgt, prs in pm.items():
            if prs:
                P.append(f"pred[{nm.q(tgt)}, {rvec_str([nm.r[p] for p in prs])}] <- 1")
    else:
        P.append("pred <- mice::make.predictorMatrix(your_data)")
    args = ["your_data", f"m = {int(plan['m'])}", f"maxit = {int(plan['maxit'])}", "method = method",
            "predictorMatrix = pred"]
    if plan.get("where_structural"):
        P.append("where <- is.na(your_data)")
        for col, rows in plan["where_structural"].items():
            P.append(f"where[c({', '.join(str(int(r)) for r in rows)}), {nm.q(col)}] <- FALSE   "
                     "# structurally missing: never imputed")
        args.append("where = where")
    if plan.get("visitSequence"):
        args.append(f"visitSequence = {rvec_str([nm.r[v] for v in plan['visitSequence']])}")
    if plan.get("donors"):
        args.append(f"donors = {int(plan['donors'])}L")
    args += [f"seed = {int(plan['seed'])}", "printFlag = FALSE"]
    P.append("imp <- mice::mice(" + ", ".join(args) + ")")
    P.append("imp$loggedEvents   # anything mice changed or dropped must be reviewed (NULL = nothing)")
    s.add("Imputation", *P)
    s.add("Diagnostics", "plot(imp)          # chains: means / SDs of imputed values across iterations",
          "mice::densityplot(imp)   # imputed vs observed distributions")
    s.add("Analysis", f"fit <- with(imp, {_model_call(analysis, nm)})   # the same model in each completed data set",
          "pooled <- mice::pool(fit)", f"summary(pooled, conf.int = TRUE, conf.level = {r_number(analysis.get('conf', 0.95))})"
          "   # Rubin's rules (Barnard-Rubin df)",
          "pooled$pooled[, c(\"term\", \"m\", \"riv\", \"lambda\", \"fmi\")]   # between-imputation share, FMI")
    s.explain("mice(..., method, predictorMatrix, seed)", "Chained-equation imputation following the confirmed plan; "
              "the seed reproduces the imputations in this mice version.")
    s.explain("with(imp, model)", "Fits the identical analysis model in each of the m completed data sets.")
    s.explain("pool(fit)", "Rubin's rules: never stack the completed sets as extra rows, never average SEs or p-values.")
    s.data_note = (f"Needs {data_file}: the incomplete analysis data (exported only with your consent), columns "
                   + ", ".join(comment_text(n, 40) for n in names) + ".")
    s.meta["mi"] = {"m": int(plan["m"]), "maxit": int(plan["maxit"]), "seed": int(plan["seed"])}
    return s


def plan_from_record(record: Any) -> tuple[dict, dict, dict] | None:
    """(plan, analysis, columns) of a stored pooled-MI result, or None when the record carries no plan in the layout
    this module knows (the mi / pool workstreams' record layout is bound at integration)."""
    vals = getattr(record, "values", None) or {}
    mi = vals.get("mi_edu") or vals.get("mi_plan_edu")
    if not isinstance(mi, dict):
        return None
    try:
        return dict(mi["plan"]), dict(mi["analysis"]), dict(mi["columns"])
    except (KeyError, TypeError):
        return None
