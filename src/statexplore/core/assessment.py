"""B-01 assumption assessment (W1.07; Milestone B annex B-01, capability X01) for typed results.

Every item belongs to the EXACT fit of the result (the typed record's test ID) and states its kind -- hard
eligibility, model assumption, empirical diagnostic, design knowledge or native warning --, the algorithm, statistic /
df / p, the sample size it used, the declared status rule and its limitations. Status vocabulary:

  no_detected_concern | review_recommended | serious_concern | not_assessable | not_applicable | unavailable | failed

A non-significant diagnostic is "no detected concern", never "the assumption holds"; independence is a design
property and is never inferred from the data. Nothing here changes the method, the sample or a variable; an
unavailable diagnostic (not computed by the analysis) is distinct from a not-applicable one (the method does not
assume it) and from a failed one (the computation was attempted and failed).
"""
from __future__ import annotations

import math
from typing import Any

from statexplore.core.schema import AnalysisResult

STATUSES = ("no_detected_concern", "review_recommended", "serious_concern", "not_assessable", "not_applicable",
            "unavailable", "failed")
KINDS = ("eligibility", "assumption", "diagnostic", "design_knowledge", "native_warning")
P_RULE = "p < .05 at this diagnostic's own test: review recommended (a larger p is no detected concern, not proof)"
NOT_PROOF = "a non-significant check does not show that the assumption holds"


class AssessmentError(ValueError):
    pass


def _num(v: Any) -> float | None:
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return float(v)


def p_status(p: Any) -> str:
    p = _num(p)
    return "not_assessable" if p is None else "review_recommended" if p < 0.05 else "no_detected_concern"


def item(check: str, kind: str, status: str, *, algorithm: str = "", rule: str = "", statistic: tuple | None = None,
         df: Any = None, p: Any = None, value: Any = None, n: Any = None, reason: str = "",
         limitations: tuple[str, ...] = ()) -> dict[str, Any]:
    if status not in STATUSES or kind not in KINDS:
        raise AssessmentError(f"{check}: invalid status / kind {status!r} / {kind!r}")
    if status in ("unavailable", "failed", "not_applicable", "not_assessable") and not (reason or rule):
        raise AssessmentError(f"{check}: status {status} needs a reason")
    out = {"check": check, "kind": kind, "status": status, "algorithm": algorithm, "rule": rule,
           "statistic": None if statistic is None else {"name": statistic[0], "value": _num(statistic[1])},
           "df": _num(df) if not isinstance(df, list) else df, "p": _num(p), "value": _num(value), "n": _num(n),
           "reason": reason, "limitations": list(limitations)}
    pv = out["p"]
    out["log10_p"] = math.log10(pv) if pv else None
    return out


def _rows(result: AnalysisResult, name: str) -> list[dict[str, Any]]:
    t = next((t for t in result.tables if t.name == name), None)
    return [] if t is None else [dict(zip(t.columns, r)) for r in t.rows]


def _r_rows(result: AnalysisResult) -> list[dict[str, Any]]:
    """The builder's own assessment rows: the 'Assumption assessment' table, or the supplement where the table
    inventory is frozen. Their status must follow the declared rule (recomputed here: fail closed)."""
    rows = _rows(result, "Assumption assessment")
    if not rows:
        sup = result.values.get("supplement") or {}
        a = sup.get("assessment") if isinstance(sup, dict) else None
        rows = [a] if isinstance(a, dict) else list(a or [])
    out = []
    for r in rows:
        st = r.get("status")
        if r.get("rule") == P_RULE and st != p_status(r.get("p")):
            raise AssessmentError(f"{r.get('check')}: status {st!r} does not follow the p rule")
        kind = "eligibility" if "eligibility" in str(r.get("rule")) else "diagnostic"
        out.append(item(str(r.get("check")), kind, st, algorithm=str(r.get("algorithm") or ""), rule=str(r.get("rule") or ""),
                        statistic=(r.get("statistic_name"), r.get("statistic")) if r.get("statistic_name") else None,
                        df=r.get("df"), p=r.get("p"), value=r.get("value"), n=r.get("n"),
                        reason="" if st in ("no_detected_concern", "review_recommended", "serious_concern")
                        else str(r.get("rule") or ""), limitations=(NOT_PROOF,) if r.get("p") is not None else ()))
    return out


def _sw(check: str, w: Any, p: Any, n: Any = None, what: str = "") -> dict[str, Any]:
    st = p_status(p)
    return item(check, "assumption", st, algorithm="stats::shapiro.test " + what + "(reported for 3 <= n <= 5000)",
                rule=P_RULE, statistic=("W", w), p=p, n=n,
                reason="" if st != "not_assessable" else "n outside 3-5000 or constant values: Shapiro-Wilk not computed",
                limitations=(NOT_PROOF, "with large n trivial departures are 'significant'"))


def _levene(rows: list[dict], applies: bool, what: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        df = [_num(r.get("df1")), _num(r.get("df2"))]
        if applies:
            out.append(item(f"Equal variances ({what})", "assumption", p_status(r.get("p")),
                            algorithm="car::leveneTest(center = median) (Brown-Forsythe)", rule=P_RULE,
                            statistic=("F", r.get("F")), df=df, p=r.get("p"), limitations=(NOT_PROOF,)))
        else:
            out.append(item(f"Equal variances ({what})", "assumption", "not_applicable",
                            algorithm="car::leveneTest(center = median), reported descriptively",
                            statistic=("F", r.get("F")), df=df, p=r.get("p"),
                            reason="this method does not assume equal variances (Welch)"))
    return out


def _independence(unit: str) -> dict[str, Any]:
    return item(f"Independence of the {unit}", "design_knowledge", "not_assessable",
                rule="design knowledge: independence is a property of how the data were collected",
                reason="not tested from the data (no test can establish independence)")


def _unavailable(check: str, kind: str, why: str) -> dict[str, Any]:
    return item(check, kind, "unavailable", reason=why)


def _native(result: AnalysisResult) -> list[dict[str, Any]]:
    out = []
    for m in result.messages:
        if m.startswith("Check: ") or m.lower().startswith(("r warning", "warning")):
            out.append(item(m.removeprefix("Check: ")[:300], "native_warning", "review_recommended",
                            algorithm="message / warning raised while fitting", rule="every native warning is shown"))
    return out


def _by_kind(result: AnalysisResult, rec: dict[str, Any]) -> list[dict[str, Any]]:
    k = result.kind
    out: list[dict[str, Any]] = []
    if k == "t_one_sample":
        for r in _rows(result, "Assumption check"):
            out.append(_sw("Normality of the analysed values", r.get("W"), r.get("p"), result.n_used))
        out.append(_independence("observations"))
    elif k == "t_paired":
        for r in _rows(result, "Assumption check"):
            out.append(_sw("Normality of the paired differences", r.get("W"), r.get("p"), result.n_used,
                           "on first - second "))
        out.append(item("Pairing", "design_knowledge", "not_assessable",
                        rule="design knowledge: rows are the pairs (wide format, complete pairs only)",
                        reason="the pairing is declared by the data layout, not tested"))
        out.append(_independence("pairs"))
    elif k in ("t_independent", "t_welch"):
        for g in _rows(result, "Group descriptives"):
            out.append(_sw(f"Normality within group {g.get('group')}", g.get("shapiro_W"), g.get("shapiro_p"), g.get("n")))
        out += _levene(_rows(result, "Levene's test (median-centred)"), k == "t_independent", "two groups")
        out.append(_independence("observations"))
    elif k in ("anova_oneway", "anova_factorial", "ancova"):
        out += _levene(_rows(result, "Levene's test (median-centred, across cells)"), True, "across cells")
        out += _r_rows(result)
        if not any(x["check"] == "Residual normality" for x in out):
            out.append(_unavailable("Residual normality", "assumption", "not computed by the version that produced "
                                    "this result"))
        out.append(_independence("observations"))
    elif k == "anova_welch":
        out.append(item("Equal variances", "assumption", "not_applicable", reason="Welch's ANOVA does not assume "
                        "equal variances"))
        out.append(_unavailable("Normality within groups", "assumption", "not computed by this analysis"))
        out.append(_independence("observations"))
    elif k in ("anova_rm", "anova_mixed"):
        tested = set()
        for r in _rows(result, "Sphericity (Mauchly) and corrections"):
            tested.add(r.get("effect"))
            out.append(item(f"Sphericity: {r.get('effect')}", "assumption", p_status(r.get("mauchly_p")),
                            algorithm="Mauchly's test (car, via afex)", rule=P_RULE,
                            statistic=("W", r.get("mauchly_W")), p=r.get("mauchly_p"), value=r.get("GG_epsilon"),
                            limitations=(NOT_PROOF, "the Greenhouse-Geisser correction is applied by default "
                                         "whatever the Mauchly result (value = GG epsilon)")))
        within = [v["name"] for v in (result.inputs.get("variables") or {}).get("within", [])]
        for h in rec.get("hypotheses") or []:
            term = h["key"].removeprefix("term:")
            if h["key"].startswith("term:") and term not in tested and any(w in term.split(":") for w in within):
                out.append(item(f"Sphericity: {term}", "assumption", "not_applicable",
                                reason="a within factor with two levels has a single contrast: sphericity holds trivially"))
        if k == "anova_mixed":
            out.append(_unavailable("Equal covariance matrices across between groups", "assumption",
                                    "not computed by this analysis (no Box's M)"))
        out.append(_independence("participants"))
    elif k == "lm":
        for r in _rows(result, "Diagnostics"):
            c = str(r.get("check"))
            if c.startswith("Breusch-Pagan"):
                out.append(item("Constant residual variance", "assumption", p_status(r.get("p")),
                                algorithm="lmtest::bptest, studentized (Koenker) n R^2 of the squared residuals on the "
                                          "regressors, chi-square", rule=P_RULE, statistic=("BP", r.get("statistic")),
                                p=r.get("p"), limitations=(NOT_PROOF,)))
            elif c.startswith("Shapiro-Wilk"):
                out.append(_sw("Residual normality", r.get("statistic"), r.get("p"), result.n_used, "on the residuals "))
            elif c.startswith("Max Cook"):
                v = _num(r.get("statistic"))
                out.append(item("Influence (largest Cook's distance)", "diagnostic",
                                "not_assessable" if v is None else "review_recommended" if v > 1 else "no_detected_concern",
                                algorithm="stats::cooks.distance", rule="> 1: review recommended (inherited heuristic, "
                                "not a universal cutoff)", value=v, reason="" if v is not None else "not computed"))
        vif = _rows(result, "Multicollinearity")
        if vif:
            vals = [(_num(r.get("GVIF_adj")) ** 2 if "GVIF_adj" in r else _num(r.get("VIF"))) for r in vif]
            m = max(v for v in vals if v is not None)
            out.append(item("Multicollinearity (largest VIF, GVIF^(1/df) for multi-df terms)", "diagnostic",
                            "review_recommended" if m > 10 else "no_detected_concern", algorithm="car::vif on the "
                            "main-effects model", rule="> 10: review recommended (inherited heuristic)", value=m,
                            limitations=("term-level: a factor's GVIF is adjusted for its df",)))
        else:
            out.append(item("Multicollinearity", "diagnostic", "not_applicable", reason="a single main-effect term"))
        out += _r_rows(result)
        out.append(_independence("observations"))
    elif k == "lm_hierarchical":
        for c in ("Residual normality", "Constant residual variance", "Influence"):
            out.append(_unavailable(c, "assumption" if c != "Influence" else "diagnostic",
                                    "not computed by this analysis (the inherited output has no diagnostics)"))
        out.append(_independence("observations"))
    elif k in ("cor_pair", "cor_partial", "cor_matrix"):
        method = (result.inputs.get("options") or {}).get("method", "pearson")
        if method == "pearson":
            out.append(_unavailable("Linearity and bivariate normality", "assumption", "not computed by this analysis "
                                    "(inspect a scatter plot)"))
        else:
            out.append(item("Linearity and bivariate normality", "assumption", "not_applicable",
                            reason="a rank correlation assumes only a monotone association"))
        out.append(_independence("pairs of observations"))
    elif k == "logistic":
        fit = (_rows(result, "Model fit") or [{}])[0]
        out.append(item("Separation", "diagnostic", "serious_concern" if fit.get("separation") else "no_detected_concern",
                        algorithm="detectseparation::detect_separation (linear programming)",
                        rule="any infinite maximum-likelihood estimate: serious (those terms are not estimable)"))
        out.append(item("Convergence", "diagnostic", "no_detected_concern" if fit.get("converged") else "serious_concern",
                        algorithm="stats::glm IRLS convergence flag", rule="not converged: serious"))
        epp = _num(fit.get("events_per_parameter"))
        out.append(item("Events per parameter", "diagnostic", "not_assessable" if epp is None else
                        "review_recommended" if epp < 10 else "no_detected_concern", algorithm="min(events, non-events) "
                        "/ estimated slopes", rule="< 10: review recommended (inherited heuristic)", value=epp,
                        reason="" if epp is not None else "not computed"))
        out += _r_rows(result)
        out.append(_unavailable("Linearity on the logit scale", "assumption", "no verified link-linearity check in this "
                                "release"))
        out.append(_independence("observations"))
    elif k == "ordinal_reg":
        for r in _rows(result, "Proportional-odds check (category-specific effects; ordinal::nominal_test)"):
            st = r.get("status")
            status = "not_assessable" if st == "not tested" else p_status(r.get("p"))
            out.append(item(f"Proportional odds: {r.get('term')}", "assumption", status,
                            algorithm="ordinal::clm with nominal = ~term, likelihood ratio", rule=P_RULE,
                            statistic=("LR chi2", r.get("LR_chi2")), df=r.get("df"), p=r.get("p"),
                            reason=str(r.get("reason") or "") if status == "not_assessable" else "",
                            limitations=(NOT_PROOF,) + (("approximate: df uncertain",) if st == "approximate" else ())))
        fit = (_rows(result, "Model fit") or [{}])[0]
        out.append(item("Convergence", "diagnostic", "no_detected_concern" if fit.get("converged") else "serious_concern",
                        algorithm="ordinal::clm convergence code", rule="not converged: serious",
                        value=fit.get("max_gradient")))
        out.append(_independence("observations"))
    elif k == "multinom_reg":
        fit = (_rows(result, "Model fit") or [{}])[0]
        out.append(item("Convergence", "diagnostic", "no_detected_concern" if fit.get("converged") else "serious_concern",
                        algorithm="nnet::multinom convergence (maxit 1000)", rule="iteration limit reached: serious"))
        out.append(item("Information matrix", "diagnostic", "no_detected_concern", algorithm="solve(Hessian)",
                        rule="a singular Hessian is refused before any result (not estimable)"))
        out.append(_independence("observations"))
    elif k.startswith("glm_"):
        out += _r_rows(result)
        fit = (_rows(result, "Model fit") or [{}])[0]
        out.append(item("Convergence", "diagnostic", "no_detected_concern" if fit.get("converged") else "serious_concern",
                        algorithm="IRLS convergence flag (declared control)", rule="not converged: serious"))
        out.append(_independence("observations"))
    else:
        out.append(_independence("observations"))
    return out


def assess(result: AnalysisResult, rec: dict[str, Any]) -> list[dict[str, Any]]:
    """The assessment items of a typed (OK / WARNING) result; each carries the record's test ID."""
    items = _by_kind(result, rec) + _native(result)
    for x in items:
        x["fit"] = rec.get("test_id")
    return items
