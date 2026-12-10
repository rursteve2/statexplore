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
from statexplore.core import typed_math as tm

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
    out["log10_p"] = tm.log10(pv) if pv else None
    return out


def _rows(result: AnalysisResult, name: str) -> list[dict[str, Any]]:
    t = next((t for t in result.tables if t.name == name), None)
    return [] if t is None else [dict(zip(t.columns, r)) for r in t.rows]


def _value_status(v: Any, limit: float, above: str = "review_recommended") -> str:
    v = _num(v)
    return "not_assessable" if v is None else above if v > limit else "no_detected_concern"


# AUD12-03: every declared rule of a builder row, recomputed from the row's own numbers (fail closed: a status that
# does not follow its rule, or an undeclared rule, is refused).
_RULES = {
    P_RULE: lambda r: p_status(r.get("p")),
    "Bonferroni p < .05: review recommended": lambda r: p_status(r.get("p")),
    "hat = 1: a point determines its own fitted value (serious); otherwise reported, no cutoff":
        lambda r: "not_assessable" if _num(r.get("value")) is None else
        "serious_concern" if _num(r.get("value")) >= 1 - 1e-8 else "no_detected_concern",
    "full rank (aliased designs are refused before any result)": lambda r: "no_detected_concern",
    "> 1: review recommended (inherited heuristic, not a universal cutoff)": lambda r: _value_status(r.get("value"), 1.0),
    "dispersion is a model parameter": lambda r: "not_applicable",
    "the dispersion is estimated and used for inference": lambda r: "not_applicable",
    "quasi-likelihood specifies no count distribution": lambda r: "not_assessable",
    "|z| > 1.96: review recommended (approximate)":
        lambda r: "not_assessable" if _num(r.get("statistic")) is None else
        "review_recommended" if abs(_num(r.get("statistic"))) > 1.959963984540054 else "no_detected_concern",
    "eligibility rule, enforced": lambda r: "no_detected_concern",
}
_ASSUMPTION_CHECKS = ("Residual normality", "Homogeneity of regression slopes")
_NOT_COMPUTED = {   # why a builder row could not be computed (AUD12-05: a real reason, not the rule)
    "Outlying observation (largest |studentized residual|)": "studentized residuals are undefined when a point has "
                                                             "leverage 1 (or no residual df is left)",
    "Residual normality": "Shapiro-Wilk needs 3-5000 non-constant residuals",
}


def _r_rows(result: AnalysisResult) -> list[dict[str, Any]]:
    """The builder's own assessment rows: the 'Assumption assessment' table, or the supplement where the table
    inventory is frozen. Every status is recomputed from its declared rule (fail closed)."""
    rows = _rows(result, "Assumption assessment")
    if not rows:
        sup = result.values.get("supplement") or {}
        a = sup.get("assessment") if isinstance(sup, dict) else None
        rows = [a] if isinstance(a, dict) else list(a or [])
    out = []
    for r in rows:
        st, rule = r.get("status"), str(r.get("rule") or "")
        fn = _RULES.get(rule)
        if fn is None:
            raise AssessmentError(f"{r.get('check')}: undeclared assessment rule {rule!r}")
        if st != fn(r):
            raise AssessmentError(f"{r.get('check')}: status {st!r} does not follow its rule"
                                  + (" (the p rule)" if rule == P_RULE else ""))
        check = str(r.get("check"))
        kind = "eligibility" if "eligibility" in rule else "assumption" if check in _ASSUMPTION_CHECKS else "diagnostic"
        if st in ("no_detected_concern", "review_recommended", "serious_concern"):
            reason = ""
        elif st == "not_assessable" and rule not in ("quasi-likelihood specifies no count distribution",):
            reason = _NOT_COMPUTED.get(check, "the statistic could not be computed for this fit (not finite)")
        else:
            reason = rule
        out.append(item(check, kind, st, algorithm=str(r.get("algorithm") or ""), rule=rule,
                        statistic=(r.get("statistic_name"), r.get("statistic")) if r.get("statistic_name") else None,
                        df=r.get("df"), p=r.get("p"), value=r.get("value"), n=r.get("n"), reason=reason,
                        limitations=(NOT_PROOF,) if r.get("p") is not None else ()))
        out[-1]["source"] = "builder"
    return out


# AUD12-05: the builder rows each kind produces now; a result made before them lists them as unavailable
_EXPECTED_R_ROWS = {
    "anova_oneway": ("Residual normality",), "anova_factorial": ("Residual normality",),
    "ancova": ("Residual normality", "Homogeneity of regression slopes"),
    "lm": ("Outlying observation (largest |studentized residual|)", "Leverage (largest hat value)", "Rank / aliasing"),
    "logistic": ("Influence (largest Cook's distance)",),
}


def _missing_r_rows(result: AnalysisResult, got: list[dict[str, Any]]) -> list[dict[str, Any]]:
    have = {x["check"] for x in got}
    out = []
    for c in _EXPECTED_R_ROWS.get(result.kind, ()):
        if c in have:
            continue
        if c == "Homogeneity of regression slopes":     # older ANCOVA results kept this as their own table
            for r in _rows(result, "Homogeneity of regression slopes"):
                out.append(item(c, "assumption", p_status(r.get("p")), algorithm="stats::anova(common slopes vs all "
                                "factor x covariate interactions)", rule=P_RULE, statistic=("F", r.get("F")),
                                df=[_num(r.get("df1")), _num(r.get("df2"))], p=r.get("p"), n=result.n_used,
                                limitations=(NOT_PROOF,)))
            if out:
                continue
        out.append(_unavailable(c, "assumption" if c in _ASSUMPTION_CHECKS else "diagnostic",
                                "not computed by the version that produced this result"))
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
        rr = _r_rows(result)
        out += rr + _missing_r_rows(result, rr)
        out.append(_independence("observations"))
    elif k == "anova_welch":
        out.append(item("Equal variances", "assumption", "not_applicable", reason="Welch's ANOVA does not assume "
                        "equal variances"))
        out.append(_unavailable("Normality within groups", "assumption", "not computed by this analysis"))
        out.append(_independence("observations"))
    elif k in ("anova_rm", "anova_mixed"):
        tested = set()
        from statexplore.core.typed_adapters import MAUCHLY_ALGORITHM, _effect_factors, mauchly_method

        sph_t = next((t for t in result.tables if t.name == "Sphericity (Mauchly) and corrections"), None)
        mauchly_alg = MAUCHLY_ALGORITHM[mauchly_method(sph_t.notes if sph_t else "")]
        for r in _rows(result, "Sphericity (Mauchly) and corrections"):
            tested.add(r.get("effect"))
            out.append(item(f"Sphericity: {r.get('effect')}", "assumption", p_status(r.get("mauchly_p")),
                            algorithm=mauchly_alg, rule=P_RULE,
                            statistic=("W", r.get("mauchly_W")), p=r.get("mauchly_p"), value=r.get("GG_epsilon"),
                            limitations=(NOT_PROOF, "the Greenhouse-Geisser correction is applied by default "
                                         "whatever the Mauchly result (value = GG epsilon)")))
        within = [v["name"] for v in (result.inputs.get("variables") or {}).get("within", [])]
        for h in rec.get("hypotheses") or []:
            term = h["key"].removeprefix("term:")
            if h["key"].startswith("term:") and term not in tested and any(w in _effect_factors(result, term)
                                                                           for w in within):
                if h.get("within_df", 2) > 1:   # AUD13-01: more than one within contrast: never "trivially"
                    out.append(item(f"Sphericity: {term}", "assumption", "not_assessable",
                                    reason="sphericity could not be computed for this term; its df and p are uncorrected"))
                else:
                    out.append(item(f"Sphericity: {term}", "assumption", "not_applicable",
                                    reason="a within factor with two levels has a single contrast: sphericity holds "
                                           "trivially"))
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
            vals = [(tm.square(_num(r.get("GVIF_adj"))) if "GVIF_adj" in r else _num(r.get("VIF"))) for r in vif]
            m = max(v for v in vals if v is not None)
            out.append(item("Multicollinearity (largest VIF, GVIF^(1/df) for multi-df terms)", "diagnostic",
                            "review_recommended" if m > 10 else "no_detected_concern", algorithm="car::vif on the "
                            "main-effects model", rule="> 10: review recommended (inherited heuristic)", value=m,
                            limitations=("term-level: a factor's GVIF is adjusted for its df",)))
        else:
            out.append(item("Multicollinearity", "diagnostic", "not_applicable", reason="a single main-effect term"))
        rr = _r_rows(result)
        out += rr + _missing_r_rows(result, rr)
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
        if "separation" in fit:
            out.append(item("Separation", "diagnostic", "serious_concern" if fit.get("separation") else
                            "no_detected_concern", algorithm="detectseparation::detect_separation (linear programming)",
                            rule="any infinite maximum-likelihood estimate: serious (those terms are not estimable)"))
        else:
            out.append(_unavailable("Separation", "diagnostic", "not stored by this result"))
        if "converged" in fit:
            out.append(item("Convergence", "diagnostic", "no_detected_concern" if fit.get("converged") else
                            "serious_concern", algorithm="stats::glm IRLS convergence flag", rule="not converged: serious"))
        else:
            out.append(_unavailable("Convergence", "diagnostic", "not stored by this result"))
        if "events_per_parameter" in fit:
            epp = _num(fit.get("events_per_parameter"))
            out.append(item("Events per parameter", "diagnostic", "not_assessable" if epp is None else
                            "review_recommended" if epp < 10 else "no_detected_concern", algorithm="min(events, "
                            "non-events) / estimated slopes", rule="< 10: review recommended (inherited heuristic)",
                            value=epp, reason="" if epp is not None else "not finite for this fit"))
        else:
            out.append(_unavailable("Events per parameter", "diagnostic", "not stored by this result"))
        rr = _r_rows(result)
        out += rr + _missing_r_rows(result, rr)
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
        rr = _r_rows(result)
        out += rr or [_unavailable("Count / support diagnostics", "diagnostic",
                                   "not computed by the version that produced this result")]
        fit = (_rows(result, "Model fit") or [{}])[0]
        out.append(item("Convergence", "diagnostic", "no_detected_concern" if fit.get("converged") else "serious_concern",
                        algorithm="IRLS convergence flag (declared control)", rule="not converged: serious"))
        out.append(_independence("observations"))
    else:
        out.append(_independence("observations"))
    return out


# ------------------------------------------------------------------ mixed models, GEE, survey (not typed kinds)

GEE_MIN_CLUSTERS = 40   # the inherited mixed.py check ("robust SEs can be too small with few clusters")
FEW_GROUPS = 5          # heuristic: a variance component estimated from fewer groups is poorly determined


def _mixed(result: AnalysisResult) -> list[dict[str, Any]]:
    v = result.values
    fit = (_rows(result, "Model fit") or [{}])[0]
    diag = v.get("diagnostics") if isinstance(v.get("diagnostics"), dict) else {}
    out = []
    conv_flags = [f for f in (diag.get("flags") or []) if "singular" not in str(f).lower()]   # AUD13-10: singularity
    #                                                                     is its own item, not a convergence failure
    conv = fit.get("converged")
    if conv is False or conv_flags or (diag and diag.get("status") not in (None, "clean", "singular")):
        st = "serious_concern" if conv is False else "review_recommended"
    elif diag or conv is True:
        st = "no_detected_concern"
    else:
        st = "not_assessable"
    out.append(item("Convergence", "diagnostic", st, algorithm=f"optimizer {diag.get('optimizer') or fit.get('optimizer') or ''}"
                    .strip() + " (fit check and convergence flags)", rule="not converged: serious; any optimizer flag: "
                    "review", reason="" if st != "not_assessable" else "no convergence information stored",
                    limitations=tuple(str(f) for f in conv_flags)))
    if any(t.name == "Working correlation" for t in result.tables):   # GEE (population-average)
        k = _num(fit.get("participants"))
        out.append(item("Number of clusters (robust standard errors)", "diagnostic",
                        "not_assessable" if k is None else "review_recommended" if k < GEE_MIN_CLUSTERS
                        else "no_detected_concern", algorithm="count of clusters (participants)",
                        rule=f"< {GEE_MIN_CLUSTERS} clusters: review (sandwich SEs can be too small; inherited rule)",
                        value=k, reason="" if k is not None else "cluster count not stored"))
        out.append(item("Cluster size", "diagnostic", "not_assessable", algorithm="largest cluster (records)",
                        value=fit.get("clusters_max_size"), reason="descriptive only (no rule)"))
        for r in _rows(result, "Working correlation"):
            est = _num(r.get("estimate"))
            if r.get("parameter") in (None, "") or est is None:
                out.append(item(f"Working correlation ({r.get('structure')})", "diagnostic", "not_applicable",
                                reason="this working correlation has no estimated parameter"))
            else:
                out.append(item(f"Working correlation ({r.get('structure')}, {r.get('parameter')})", "diagnostic",
                                "serious_concern" if abs(est) > 1 else "no_detected_concern",
                                algorithm="geepack moment estimate", rule="outside [-1, 1]: invalid (serious)",
                                value=est, limitations=("the working correlation affects efficiency, not the validity "
                                                        "of the robust SEs",)))
        out.append(_independence("clusters (participants)"))
        return out
    sing = fit.get("singular")
    out.append(item("Singular fit", "diagnostic", "serious_concern" if sing is True else "no_detected_concern"
                    if sing is False else "not_assessable", algorithm="lme4::isSingular",
                    rule="a variance at 0 or a correlation at +-1: serious (the random structure is not supported)",
                    reason="" if isinstance(sing, bool) else "no singularity flag for this engine (nlme)"))
    re_rows = next((_rows(result, t.name) for t in result.tables if t.name.startswith("Random effects")), [])
    variances = [_num(r.get("variance_or_cov")) for r in re_rows if not r.get("with")]
    top = max([x for x in variances if x is not None] or [0.0])
    # AUD13-10: the "smallest variance of a singular fit" clause applies only to random-effect variances (never the
    # residual) and only when no random-effect correlation is at +-1 (that would explain the singularity instead)
    re_var = [_num(r.get("variance_or_cov")) for r in re_rows if not r.get("with") and r.get("group") != "Residual"]
    corr_at_1 = any(r.get("with") and _num(r.get("sd_or_corr")) is not None and abs(_num(r.get("sd_or_corr"))) >= 0.999
                    for r in re_rows)
    for r in re_rows:
        val = _num(r.get("variance_or_cov")) if not r.get("with") else _num(r.get("sd_or_corr"))
        label = f"{r.get('group')}: {r.get('term')}" + (f" with {r.get('with')}" if r.get("with") else "")
        if not r.get("with"):
            # relative to the largest variance, or (a single component, e.g. glmer) the smallest one under a singular fit
            is_re = r.get("group") != "Residual"
            smallest = is_re and val is not None and val == min(x for x in re_var if x is not None)
            at = val is not None and is_re and (val <= 1e-6 * max(top, 1e-300) and len([x for x in variances if x]) > 1
                                                or sing is True and smallest and not corr_at_1)
            out.append(item(f"Random-effect variance at the boundary: {label}", "diagnostic",
                            "not_assessable" if val is None else "serious_concern" if at else "no_detected_concern",
                            algorithm="variance component of the fit", rule="<= 1e-6 x the largest variance, or the smallest variance of a singular fit: at the "
                            "boundary (serious)", value=val, reason="" if val is not None else "not stored"))
        else:
            out.append(item(f"Random-effect correlation at the boundary: {label}", "diagnostic",
                            "not_assessable" if val is None else "serious_concern" if abs(val) >= 0.999
                            else "no_detected_concern", algorithm="correlation of the random effects",
                            rule="|r| >= 0.999: at the boundary (serious)", value=val,
                            reason="" if val is not None else "not stored"))
    for r in _rows(result, "Grouping levels"):
        g = _num(r.get("groups"))
        out.append(item(f"Number of groups: {r.get('level')}", "diagnostic", "not_assessable" if g is None else
                        "review_recommended" if g < FEW_GROUPS else "no_detected_concern",
                        algorithm="count of grouping levels", rule=f"< {FEW_GROUPS}: review (heuristic: the variance "
                        "is poorly determined)", value=g, reason="" if g is not None else "not stored"))
    for r in _rows(result, "Residual autocorrelation by lag")[:1]:
        out.append(item("Residual autocorrelation (lag 1)", "diagnostic", "not_assessable",
                        algorithm="correlation of successive residuals within participants",
                        value=r.get("successive_rows_r"), n=r.get("successive_rows_pairs"),
                        reason="descriptive statistic without a test"))
    out.append(_independence("participants (groups)"))
    return out


def _survey(result: AnalysisResult) -> list[dict[str, Any]]:
    out = [item(line[:300], "design_knowledge", "not_assessable", rule="declared survey design",
                reason="the sampling design is declared, not testable from the data")
           for line in (result.values.get("design") or []) if isinstance(line, str)]
    for r in _rows(result, "Survey design"):
        ddf = _num(r.get("design_df"))
        out.append(item("Design degrees of freedom", "diagnostic", "not_assessable" if ddf is None else
                        "serious_concern" if ddf < 1 else "review_recommended" if ddf < 10 else "no_detected_concern",
                        algorithm="survey::degf (PSUs - strata)", rule="< 1: no design-based inference (serious); "
                        "< 10: review (heuristic: unstable variance estimates)", value=ddf,
                        reason="" if ddf is not None else "not stored"))
    if any(t.name.startswith("Survey-weighted coefficients") for t in result.tables):
        out.append(_unavailable("Model residual checks", "assumption", "no design-based residual diagnostic in this "
                                "release"))
    out.append(item("Independence between primary sampling units", "design_knowledge", "not_assessable",
                    rule="design knowledge", reason="a property of the sampling design, not tested"))
    return out


UNTYPED_ASSESSED = ("mixed_model", "survey")
ASSESSMENT_SCHEMA = "sx-assessment/0.1-provisional"


def assess_untyped(result: AnalysisResult) -> dict[str, Any]:
    """B-01 for analyses outside the typed registry (mixed models / GEE, survey): an assessment record of the stored
    result, identified by the result and its recorded fit identity (no test ID: these kinds are not typed yet)."""
    from statexplore.core.identity import digest

    if result.kind not in UNTYPED_ASSESSED:
        raise AssessmentError(f"{result.kind}: no assessment adapter")
    ident = result.values.get("identity")
    fit = digest(ident) if ident else None
    if result.status.value not in ("ok", "warning"):
        return {"schema": ASSESSMENT_SCHEMA, "result_id": result.id, "kind": result.kind, "fit": fit, "items": [],
                "unavailable_reason": f"execution status {result.status.value}: no fit to assess"}
    items = _enrich(result, (_mixed(result) if result.kind == "mixed_model" else _survey(result)) + _native(result))
    for x in items:
        x["fit"] = fit
    return {"schema": ASSESSMENT_SCHEMA, "result_id": result.id, "kind": result.kind, "fit": fit, "items": items}


def assess(result: AnalysisResult, rec: dict[str, Any]) -> list[dict[str, Any]]:
    """The assessment items of a typed (OK / WARNING) result; each carries the record's test ID."""
    items = _enrich(result, _by_kind(result, rec) + _native(result))
    for x in items:
        x["fit"] = rec.get("test_id")
    return items


def _enrich(result: AnalysisResult, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """AUD12-05: every item records the sample size it used (the fit's n unless the check has its own, e.g. a group)
    and the package (with version) its algorithm names."""
    import re

    pk = dict(result.engine.packages or {})
    for x in items:
        if x["n"] is None and x["kind"] in ("assumption", "diagnostic") and x["status"] not in ("unavailable",
                                                                                               "not_applicable"):
            x["n"], x["n_source"] = _num(result.n_used), "fit"
        m = re.match(r"\s*([A-Za-z][A-Za-z0-9.]*)::", x.get("algorithm") or "")
        name = m.group(1) if m else ""
        x["package"] = {"name": name, "version": pk.get(name) or (result.engine.version if name in ("stats", "base")
                                                                   else None)} if name else None
    return items
