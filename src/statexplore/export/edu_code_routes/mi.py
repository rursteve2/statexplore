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
                "2l.lmer", "2l.bin",
                "quadratic", "ri", ""}
_FORMULA_TOKEN = re.compile(r"^[A-Za-z0-9_.()^*+\-/ :~]*$")


class PlanError(ValueError):
    pass


def _model_call(analysis: dict[str, Any], nm: Names) -> str:
    """The analysis model fitted in every completed data set (same formula, coding, family everywhere)."""
    kind = analysis.get("model", "lm")
    if kind == "alpha":                           # v1.6.0 I05: no model call (coefficient per completed set)
        return ""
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
    if kind == "alpha":                           # v1.6.0 I05: no model call (coefficient per completed set)
        return ""
    if kind in ("lmer", "glmer"):                 # v1.6.0 I04
        fixed = " + ".join(":".join(nm.s(v) for v in t.split(":")) for t in analysis.get("fixed") or []) or "1"
        re_ = " + ".join((["1"] if analysis.get("intercept", True) else ["0"]) + [nm.s(v) for v in analysis.get("slopes") or []])
        bar = "|" if analysis.get("correlated", True) else "||"
        f = f"{nm.s(y)} ~ {fixed} + ({re_} {bar} {nm.s(analysis['group'])})"
        if kind == "lmer":
            return f"lme4::lmer({f}, REML = {'TRUE' if analysis.get('reml') else 'FALSE'})"
        return f"lme4::glmer({f}, family = binomial())"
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


POOL_FIXEF = (
    "# Rubin's rules for the fixed effects of a mixed model (complete-data df = Inf: Rubin 1987 df, large-sample)",
    "pool_fixef <- function(fits) {",
    "  Q <- t(sapply(fits$analyses, lme4::fixef)); U <- t(sapply(fits$analyses, function(f) diag(as.matrix(vcov(f)))))",
    "  out <- t(sapply(seq_len(ncol(Q)), function(j) { p <- mice::pool.scalar(Q[, j], U[, j], dfcom = Inf)",
    "    c(estimate = p$qbar, se = sqrt(p$t), df = p$df, fmi = p$fmi) }))",
    "  rownames(out) <- colnames(Q); out",
    "}",
)
POOL_ALPHA = (
    "# Cronbach's alpha pooled on ln(1 - alpha) with the normal-theory variance (van Zyl, Neudecker & Nel 2000)",
    "pool_alpha <- function(imp, items, conf = 0.95) {",
    "  q <- u <- numeric(imp$m)",
    "  for (i in seq_len(imp$m)) {",
    "    X <- sapply(mice::complete(imp, i)[, items], function(x) as.numeric(as.character(x)))   # item codes as numbers",
    "    n <- nrow(X); k <- ncol(X); S <- cov(X); tot <- sum(S); tr <- sum(diag(S)); S2 <- S %*% S",
    "    a <- k / (k - 1) * (1 - tr / tot)",
    "    v <- 2 * k^2 / ((k - 1)^2 * tot^3) * (tot * (sum(diag(S2)) + tr^2) - 2 * tr * sum(S2)) / n",
    "    q[i] <- log(1 - a); u[i] <- v / (1 - a)^2",
    "  }",
    "  p <- mice::pool.scalar(q, u, dfcom = Inf); se <- sqrt(p$t); crit <- qt(1 - (1 - conf) / 2, p$df)",
    "  c(alpha = 1 - exp(p$qbar), lower = 1 - exp(p$qbar + crit * se), upper = 1 - exp(p$qbar - crit * se), df = p$df)",
    "}",
)


def _pool_call(analysis: dict[str, Any], fit: str) -> str:
    """mice::pool with the complete-data df of the app's route: Inf (normal reference) for the glm routes."""
    if analysis.get("model") in ("lmer", "glmer"):
        return f"pool_fixef({fit})"
    return f"mice::pool({fit}, dfcom = Inf)" if analysis.get("dfcom") == "Inf" else f"mice::pool({fit})"


CUSTOM_FUNS = (
    "coef_of <- function(f) if (inherits(f, \"merMod\")) lme4::fixef(f) else stats::coef(f)   # fixed effects",
    "# Pooled linear contrast L'beta from the SAME per-imputation estimates and covariances (Rubin's rules)",
    "pool_contrast <- function(fits, L, null = 0, alternative = \"two.sided\", dfcom, conf = 0.95) {",
    "  q <- sapply(fits$analyses, function(f) sum(L * coef_of(f)[names(L)]))",
    "  u <- sapply(fits$analyses, function(f) drop(t(L) %*% as.matrix(vcov(f))[names(L), names(L)] %*% L))",
    "  p <- mice::pool.scalar(q, u, dfcom = dfcom)          # qbar, t = ubar + (1 + 1/m) b, Barnard-Rubin df, fmi",
    "  se <- sqrt(p$t); stat <- (p$qbar - null) / se",
    "  pval <- switch(alternative, two.sided = 2 * pt(-abs(stat), p$df), greater = pt(stat, p$df, lower.tail = FALSE),",
    "                 less = pt(stat, p$df))",
    "  crit <- qt(if (alternative == \"two.sided\") 1 - (1 - conf) / 2 else conf, p$df)",
    "  c(estimate = p$qbar, se = se, df = p$df, fmi = p$fmi, t = stat, p = pval,",
    "    lower = if (alternative == \"less\") -Inf else p$qbar - crit * se,",
    "    upper = if (alternative == \"greater\") Inf else p$qbar + crit * se)",
    "}",
    "# Pooled Wald test of R beta = r0 (D1: Li, Raghunathan & Rubin 1991; Reiter 2007 df when dfcom is finite)",
    "pool_D1 <- function(fits, R, r0 = rep(0, nrow(R)), dfcom) {",
    "  m <- length(fits$analyses); k <- nrow(R)",
    "  Q <- t(sapply(fits$analyses, function(f) R %*% coef_of(f)[colnames(R)])); if (k == 1) Q <- t(Q)",
    "  U <- Reduce(`+`, lapply(fits$analyses, function(f) R %*% as.matrix(vcov(f))[colnames(R), colnames(R)] %*% t(R))) / m",
    "  B <- cov(Q); r <- (1 + 1 / m) * sum(diag(B %*% solve(U))) / k; d <- colMeans(Q) - r0",
    "  F <- drop(t(d) %*% solve(U) %*% d) / (k * (1 + r)); tt <- k * (m - 1)",
    "  df2 <- if (is.finite(dfcom)) { a <- r * tt / (tt - 2); v <- (dfcom + 1) / (dfcom + 3) * dfcom",
    "    c1 <- v - 2 * (1 + a); c2 <- v - 4 * (1 + a)",
    "    stopifnot(c2 > 0)   # outside the Reiter (2007) derivation domain: no reference distribution",
    "    4 + 1 / (1 / c2 + (a^2 * c1 / ((1 + a)^2 * c2) + 8 * a^2 * c1 / ((1 + a) * c2^2) + 4 * a^2 / ((1 + a) * c2) +",
    "             4 * a^2 / (c2 * c1) + 16 * a^2 * c1 / c2^3 + 8 * a^2 / c2^2) / (tt - 4))",
    "  } else if (tt > 4) 4 + (tt - 4) * (1 + (1 - 2 / tt) / r)^2 else tt * (1 + 1 / k) * (1 + 1 / r)^2 / 2",
    "  c(F = F, df1 = k, df2 = df2, p = pf(F, k, df2, lower.tail = FALSE))",
    "}",
    "# Pooled chi-square test (D2: Li, Meng, Raghunathan & Rubin 1991) of per-imputation Wald statistics",
    "pool_D2 <- function(fits, R, r0 = rep(0, nrow(R))) {",
    "  m <- length(fits$analyses); k <- nrow(R)",
    "  d <- sapply(fits$analyses, function(f) { e <- R %*% coef_of(f)[colnames(R)] - r0",
    "    drop(t(e) %*% solve(R %*% as.matrix(vcov(f))[colnames(R), colnames(R)] %*% t(R)) %*% e) })",
    "  r <- (1 + 1 / m) * var(sqrt(d)); D <- max(0, (mean(d) / k - (m + 1) / (m - 1) * r) / (1 + r))",
    "  df2 <- k^(-3 / m) * (m - 1) * (1 + 1 / r)^2",
    "  c(F = D, df1 = k, df2 = df2, p = pf(D, k, df2, lower.tail = FALSE))",
    "}",
)


def _coef_name(k: dict[str, Any], nm: Names) -> str:
    if k["var"] == "(Intercept)":
        return "(Intercept)"
    return nm.r[k["var"]] + (str(k["level"]) if "level" in k else "")


def custom_lines(analysis: dict[str, Any], fits: str, nm: Names) -> list[str]:
    """v1.6.0 I07: the stored custom contrasts / joint tests / margin decisions applied to `fits` (a mira object)."""
    cu = analysis.get("custom") or {}
    if not cu.get("available"):
        return [f"# Custom contrasts: no concise code ({comment_text(cu.get('reason', 'not available'), 120)})"]
    conf = r_number(analysis.get("conf", 0.95))
    dfcom = "Inf" if analysis.get("dfcom") == "Inf" else f"df.residual({fits}$analyses[[1]])"
    out = [f"dfcom <- {dfcom}   # complete-data df of the route", "contrasts <- list("]
    rows = []
    for c in cu["contrasts"]:
        w = ", ".join(f"{r_str(_coef_name(x, nm))} = {r_number(x['weight'])}" for x in c["weights"])
        rows.append(f"  # {comment_text(c['label'], 60)}\n  {r_str(c['id'])} = pool_contrast({fits}, c({w}), "
                    f"null = {r_number(c['null'])}, alternative = {r_str(c['alternative'])}, dfcom = dfcom, conf = {conf})")
    out += [",\n".join(rows), ")", "contrast_table <- t(sapply(contrasts, function(x) x))   # one row per contrast",
            f"contrast_table <- cbind(contrast_table, p_adjusted = p.adjust(contrast_table[, 'p'], "
            f"method = {r_str(cu.get('adjust', 'holm'))}))   # multiplicity over the contrast family", "contrast_table"]
    for c in cu["contrasts"]:
        mg = c.get("margin")
        if not mg:
            continue
        a = r_number(mg["alpha"])
        cid = r_str(c["id"])
        if mg["type"] == "noninferiority":
            tail = "lower.tail = FALSE" if mg["direction"] == "higher_better" else "lower.tail = TRUE"
            out.append(f"with(as.list(contrasts[[{cid}]]), c(p_noninferiority = pt((estimate - {r_number(mg['margin'])})"
                       f" / se, df, {tail}), alpha = {a}))   # decision: p < alpha")
        else:
            out.append(f"with(as.list(contrasts[[{cid}]]), c(p_lower = pt((estimate - {r_number(mg['lower'])}) / se, df, "
                       f"lower.tail = FALSE), p_upper = pt((estimate - {r_number(mg['upper'])}) / se, df), alpha = {a}))"
                       "   # TOST: equivalent when both p < alpha")
    for j in cu.get("joint_tests") or []:
        rows_ = []
        for r in j["rows"]:
            if "contrast" in r:
                c = next(x for x in cu["contrasts"] if x["id"] == r["contrast"])
                rows_.append("c(" + ", ".join(f"{r_str(_coef_name(x, nm))} = {r_number(x['weight'])}"
                                              for x in c["weights"]) + ")")
            else:
                rows_.append(f"c({r_str(_coef_name(r, nm))} = 1)")
        null = j.get("null") or [0.0] * len(rows_)
        out.append(f"R <- make_rows(list({', '.join(rows_)}))   # {comment_text(j['label'], 60)}")
        if j["method"] == "D1":
            out.append(f"pool_D1({fits}, R, c({', '.join(r_number(x) for x in null)}), dfcom = dfcom)")
        else:
            out.append(f"pool_D2({fits}, R, c({', '.join(r_number(x) for x in null)}))")
    return out


ROWS_FUN = ("make_rows <- function(rows) { nm <- unique(unlist(lapply(rows, names)))",
            "  t(sapply(rows, function(r) { v <- setNames(numeric(length(nm)), nm); v[names(r)] <- r; v })) }")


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
    if analysis.get("model") in ("lmer", "glmer"):
        s.need("lme4")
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
        for tgt, ml in (plan.get("multilevel") or {}).items():     # v1.6.0 I03: two-level codes
            P.append(f"pred[{nm.q(tgt)}, {nm.q(ml['cluster'])}] <- -2   # cluster variable of the two-level model")
            if ml.get("random"):
                P.append(f"pred[{nm.q(tgt)}, {rvec_str([nm.r[x] for x in ml['random']])}] <- 2   # random slopes")
        for c in dict.fromkeys(ml["cluster"] for ml in (plan.get("multilevel") or {}).values()):
            P.insert(0, f"{nm.dollar('your_data', c)} <- as.integer(factor({nm.dollar('your_data', c)}))   "
                        "# integer cluster codes for the 2l methods")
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
    numeric_targets = [v for v, m in methods.items() if m and not str(m).startswith("~")
                       and m not in ("logreg", "logreg.boot", "polyreg", "polr", "lda", "2l.bin")]
    s.add("Diagnostics", "plot(imp)          # chains: means / SDs of imputed values across iterations",
          *(("mice::densityplot(imp)   # imputed vs observed distributions",) if numeric_targets else
            ("# (no densityplot: every imputed variable is categorical; compare category frequencies instead)",)))
    if analysis.get("model") == "alpha":                # v1.6.0 I05: no model; the coefficient per completed set
        items = rvec_str([nm.r[i] for i in analysis["items"]])
        s.add("Analysis", *POOL_ALPHA, f"pool_alpha(imp, {items}, conf = {r_number(analysis.get('conf', 0.95))})")
        if app is not None:
            s.add("Pool StatExplore's own imputations",
                  f"imp_app <- mice::as.mids(long, .imp = {r_str(imp)}, .id = {r_str(rid)})",
                  f"alpha_app <- pool_alpha(imp_app, {items}, conf = {r_number(analysis.get('conf', 0.95))})",
                  "alpha_app   # equals the app's pooled alpha and interval")
            s.meta["mi_app"] = {"set_id": app.get("set_id", ""), "m": app.get("m"), "route_id": app.get("route_id", ""),
                                "long_file": APP_LONG_FILE}
        s.meta["mi"] = {"m": int(plan["m"]), "maxit": int(plan["maxit"]), "seed": int(plan["seed"])}
        s.data_note = f"Needs {data_file} (see the Data section)."
        return s
    mixed = analysis.get("model") in ("lmer", "glmer")
    s.add("Analysis", *(POOL_FIXEF if mixed else ()),
          f"fit <- with(imp, {_model_call(analysis, nm)})   # the same model in each completed data set",
          f"pooled <- {_pool_call(analysis, 'fit')}",
          *(("pooled   # estimate, SE, Rubin df, FMI per fixed effect",) if mixed else (
            f"summary(pooled, conf.int = TRUE, conf.level = {r_number(analysis.get('conf', 0.95))})"
            "   # Rubin's rules (Barnard-Rubin df)",
            "pooled$pooled[, c(\"term\", \"m\", \"riv\", \"lambda\", \"fmi\")]   # between-imputation share, FMI")),
          *_test_lines(analysis, "pooled"))
    if app is not None:
        s.add("Pool StatExplore's own imputations",
              "# The m completed data sets made by StatExplore (same rows, same plan, the app's own draws):",
              f"imp_app <- mice::as.mids(long, .imp = {r_str(imp)}, .id = {r_str(rid)})",
              f"fit_app <- with(imp_app, {_model_call(analysis, nm)})",
              f"pooled_app <- {_pool_call(analysis, 'fit_app')}",
              "pooled_app   # equals the app's pooled fixed effects, SEs and df" if mixed else
              f"summary(pooled_app, conf.int = TRUE, conf.level = {r_number(analysis.get('conf', 0.95))})"
              "   # equals the app's pooled estimates, SEs and df",
              *_test_lines(analysis, "pooled_app"))
        if analysis.get("custom"):
            s.add("Custom contrasts and joint tests (StatExplore's imputations)", *CUSTOM_FUNS, *ROWS_FUN,
                  *custom_lines(analysis, "fit_app", nm))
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
