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
DIFF = "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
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
    if kind == "t_one_sample":                    # the mean: lm(y ~ 1) has coefficient = mean, SE = sd / sqrt(n)
        return f"lm({nm.s(y)} ~ 1)"
    if kind == "t_paired":                        # the mean difference first - second of the pairs
        return f"lm(I({nm.s(y)} - {nm.s(analysis['second'])}) ~ 1)"
    if kind == "t_independent":                   # difference first group - second group (as t.test): the second
        g = analysis["group"]                     # group is the reference level of the regression
        return f"lm({nm.s(y)} ~ stats::relevel({nm.s(g)}, ref = {r_str(analysis['reference'])}))"
    if kind == "lm":
        return f"lm({nm.s(y)} ~ {r})"
    if kind == "logistic":
        return f"glm({nm.s(y)} ~ {r}, family = binomial())"
    if kind == "poisson":
        off = analysis.get("exposure")
        return f"glm({nm.s(y)} ~ {r}{f' + offset(log({nm.s(off)}))' if off else ''}, family = poisson())"
    if kind == "t_welch":
        raise PlanError("no concise MI code for the Welch t test: its pooled df convention (minimum per-imputation "
                        "Welch df) has no short mice::pool equivalent; a regression-based pooling would change the method")
    raise PlanError(f"no concise MI analysis route for model {kind!r}")


def _test_lines(analysis: dict[str, Any], pooled: str) -> list[str]:
    """v1.5.1 (SX150-AUD-007): the pooled t test of the SELECTED alternative / test value (summary(pool) tests 0 two-
    sided): t = (estimate - mu) / SE on the pooled Barnard-Rubin df, its one-sided tail and the matching one-sided
    bound (the convention of t.test(alternative =)). Empty for the default two-sided test of 0."""
    alt = analysis.get("alternative", "two.sided")
    mu = float(analysis.get("mu", 0.0) or 0.0)
    if alt == "two.sided" and mu == 0.0:
        return []
    row = 2 if analysis.get("model") in ("t_independent", "t_welch") else 1
    conf = r_number(analysis.get("conf", 0.95))
    out = [f"est <- summary({pooled}, conf.int = TRUE)[{row}, ]   # the pooled estimate of the test",
           f"t_stat <- (est$estimate - {r_number(mu)}) / est$std.error   # null value mu = {r_number(mu)}"]
    if alt == "greater":
        out += ["p_value <- pt(t_stat, df = est$df, lower.tail = FALSE)   # one-sided p (alternative 'greater')",
                f"lower_bound <- est$estimate - qt({conf}, df = est$df) * est$std.error   # one-sided bound [L, Inf)"]
    elif alt == "less":
        out += ["p_value <- pt(t_stat, df = est$df)   # one-sided p (alternative 'less')",
                f"upper_bound <- est$estimate + qt({conf}, df = est$df) * est$std.error   # one-sided bound (-Inf, U]"]
    else:
        out += ["p_value <- 2 * pt(-abs(t_stat), df = est$df)   # two-sided p against mu"]
    out.append("c(t = t_stat, df = est$df, p = p_value)")
    return out


def _pool_call(analysis: dict[str, Any], fit: str) -> str:
    """mice::pool with the complete-data df of the app's route: Inf (normal reference) for the glm routes."""
    return f"mice::pool({fit}, dfcom = Inf)" if analysis.get("dfcom") == "Inf" else f"mice::pool({fit})"


APP_LONG_FILE = "imputations_long.csv"
APP_DIFFERENCES = ("The imputation draws differ from StatExplore's: mice(m, seed) here makes ONE call with one random "
                   "stream, while StatExplore runs each imputation as its own chain on L'Ecuyer-CMRG stream k of the "
                   "seed, so the completed values, and therefore the pooled numbers, differ (same plan, same estimand). "
                   "The section 'Pool StatExplore's own imputations' fits the same model to the app's completed data "
                   "sets (exported with consent) and reproduces the app's pooled estimates, standard errors and df. "
                   "The exact replay of the imputations themselves is the full reproduction code (Code & Audit).")

PLAN_ONLY_DIFFERENCES = ("This record carries the imputation plan but no binding to StatExplore's own imputation set, so "
                         "nothing here can be compared with the app's numbers: mice(m, seed) makes ONE call with one "
                         "random stream, while StatExplore runs each imputation as its own chain on L'Ecuyer-CMRG stream "
                         "k of the seed, so the completed values and the pooled numbers differ (same plan, same "
                         "estimand). The exact replay is the full reproduction code (Code & Audit).")


def plan_only_status(s: Script) -> Script:
    """V150-REV-06: a stored record with a plan but no app binding (legacy key `mi_plan_edu`, or `mi_edu` without
    `app`) is never labelled EXACT_EQUIVALENT: the draws differ from the app's and no agreement can be shown."""
    s.status = DIFF
    s.differences = PLAN_ONLY_DIFFERENCES
    return s


def for_plan(plan: dict[str, Any], analysis: dict[str, Any], columns: dict[str, str], *, title: str = "",
             data_file: str = DATA_FILE, app: dict[str, Any] | None = None) -> Script:
    """`columns`: original column name -> 'numeric' | 'character' (factor levels in plan['levels'][name]).

    `app` (a stored pooled MI result, see statexplore.mi.edu_binding): the data are the app's consented long export
    (`.imp` = 0 original rows + the m completed data sets); the script imputes the incomplete rows with mice (draws
    differ from the app's) AND pools the app's own completed data sets (as.mids -> with -> pool). Status is then
    EQUIVALENT_ESTIMAND_DIFFERENT_METHOD with the stated difference; it never claims identical draws.

    Without `app` (V150-REV-06, v1.5.1): the same status with PLAN_ONLY_DIFFERENCES (the stored-record route's label),
    never EXACT_EQUIVALENT - mice's single-stream draws are not StatExplore's per-chain draws, so no agreement with the
    application can be shown."""
    names = list(columns)
    nm = Names(names, syntactic_only=True)      # mice builds formulas from column names: plain names only
    _model_call(analysis, nm)                   # an analysis without a concise route is refused before anything else
    methods = dict(plan.get("methods") or {})
    for v, m in methods.items():
        if v not in columns:
            raise PlanError(f"plan method for unknown variable {v!r}")
        if m not in MICE_METHODS and not str(m).startswith("~"):
            raise PlanError(f"unknown imputation method {m!r}")
    s = Script(title=title or "Your analysis in R: multiple imputation and pooled analysis",
               status=DIFF, route_id=f"edu.mi.{analysis.get('model', 'lm')}")
    if app is None:
        plan_only_status(s)                     # V150-REV-06: an unbound plan is never EXACT_EQUIVALENT
    else:
        s.differences = APP_DIFFERENCES
        data_file = APP_LONG_FILE
        from ...mi.store import export_metadata_names

        # SX150-AUD-021: the long export's metadata columns under their collision-free names (the set's variables are
        # exactly `columns`); `.imp` / `.id` unless a user column already has that name
        meta = export_metadata_names(names)
        imp, rid = meta["imputation"], meta["row_id"]
    s.head_notes.append("Generated from the confirmed imputation plan and the fixed analysis model (not current "
                        "settings).")
    s.need("mice")
    levels = plan.get("levels") or {}
    cls = ", ".join(f"{r_str(c)} = {r_str(t)}" for c, t in columns.items())
    frame = "your_data" if app is None else "long"
    if app is None:
        D = [f"data_file <- {r_str(data_file)}   # the INCOMPLETE analysis data (missing cells empty), exported with consent"]
    else:
        D = [f"data_file <- {r_str(data_file)}   # StatExplore's long export (with consent, original rows included: "
             f"'{imp}' = 0 original with its missing cells, 1..m completed; '{rid}' = original row id)"]
    D += ["if (!file.exists(data_file)) stop(\"Data file not found: \", data_file, call. = FALSE)",
          f"{frame} <- read.csv(data_file, check.names = FALSE, na.strings = \"\", fileEncoding = \"UTF-8\","]
    if app is None:
        D.append(f"  colClasses = c({cls}))")
    else:
        D.append(f"  colClasses = c({r_str(imp)} = \"integer\", {r_str(rid)} = \"character\", {cls}))")
    al = nm.aliased
    if al:
        D.append(f"names({frame})[match({rvec_str([o for o, _ in al])}, names({frame}))] <- {rvec_str([r for _, r in al])}")
    for c, lv in levels.items():
        ordered = c in (plan.get("ordered") or [])
        D.append(f"{nm.dollar(frame, c)} <- factor({nm.dollar(frame, c)}, levels = {rvec_str(lv)}"
                 + (", ordered = TRUE" if ordered else "") + ")")
    if app is not None:
        D += [f"stopifnot(all({rvec_str([nm.r[c] for c in names])} %in% names(long)), "
              f"0 %in% long${imp})   # the original rows ({imp} = 0) are needed",
              f"your_data <- long[long${imp} == 0, {rvec_str([nm.r[c] for c in names])}]",
              "rownames(your_data) <- NULL"]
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
          f"pooled <- {_pool_call(analysis, 'fit')}",
          f"summary(pooled, conf.int = TRUE, conf.level = {r_number(analysis.get('conf', 0.95))})"
          "   # Rubin's rules (Barnard-Rubin df)",
          "pooled$pooled[, c(\"term\", \"m\", \"riv\", \"lambda\", \"fmi\")]   # between-imputation share, FMI",
          *_test_lines(analysis, "pooled"))
    if app is not None:
        s.add("Pool StatExplore's own imputations",
              "# The m completed data sets made by StatExplore (same rows, same plan, the app's own draws):",
              f"imp_app <- mice::as.mids(long, .imp = {r_str(imp)}, .id = {r_str(rid)})",
              f"fit_app <- with(imp_app, {_model_call(analysis, nm)})",
              f"pooled_app <- {_pool_call(analysis, 'fit_app')}",
              f"summary(pooled_app, conf.int = TRUE, conf.level = {r_number(analysis.get('conf', 0.95))})"
              "   # equals the app's pooled estimates, SEs and df",
              *_test_lines(analysis, "pooled_app"))
        s.explain("mice::as.mids(long)", "Turns the exported long file (original rows .imp = 0 plus the m completed "
                  "data sets) back into a mids object, so the same pooled analysis is fitted to StatExplore's own "
                  "imputations.")
        s.meta["mi_app"] = {"set_id": app.get("set_id", ""), "m": app.get("m"), "route_id": app.get("route_id", ""),
                            "long_file": APP_LONG_FILE}
    s.explain("mice(..., method, predictorMatrix, seed)", "Chained-equation imputation following the confirmed plan; "
              "the seed reproduces the imputations in this mice version.")
    s.explain("with(imp, model)", "Fits the identical analysis model in each of the m completed data sets.")
    s.explain("pool(fit)", "Rubin's rules: never stack the completed sets as extra rows, never average SEs or p-values.")
    s.data_note = (f"Needs {data_file}: the incomplete analysis data (exported only with your consent), columns "
                   + ", ".join(comment_text(n, 40) for n in names) + ".") if app is None else (
        f"Needs {data_file}: the imputation set exported in long format WITH the original rows (.imp = 0), only with "
        f"your explicit consent (Missing Data & Imputation > Imputation Sets > Export), columns {imp}, {rid}, "
        + ", ".join(comment_text(n, 40) for n in names) + ".")
    s.meta["mi"] = {"m": int(plan["m"]), "maxit": int(plan["maxit"]), "seed": int(plan["seed"])}
    return s


def plan_from_record(record: Any) -> tuple[dict, dict, dict] | None:
    """(plan, analysis, columns) of a stored pooled-MI result, or None when the record carries no plan in the layout
    this module knows. Layout (statexplore.mi.edu_binding.edu_values): values["mi_edu"] = {"plan", "analysis",
    "columns", optional "app" (set id / m / route of the stored pooled record)}."""
    vals = getattr(record, "values", None) or {}
    mi = vals.get("mi_edu") or vals.get("mi_plan_edu")
    if not isinstance(mi, dict):
        return None
    try:
        return dict(mi["plan"]), dict(mi["analysis"]), dict(mi["columns"])
    except (KeyError, TypeError):
        return None


def app_from_record(record: Any) -> dict[str, Any] | None:
    vals = getattr(record, "values", None) or {}
    mi = vals.get("mi_edu")
    return dict(mi["app"]) if isinstance(mi, dict) and isinstance(mi.get("app"), dict) else None
