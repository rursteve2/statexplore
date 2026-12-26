"""v1.7.0 workstream res (E): compact results table, publication-style narrative and teaching-level explanations of
a SEM result, read ONLY from the stored result contract (`result.values["sem"]`, sx-sem-result/1; SEM_API.md §6).

Nothing is refitted or recomputed. Blocks this module knows (`parameters`, `fit_basic`) get dedicated text; every other
block (added in parallel by groups B / C / D, see EXPECTED_BLOCKS) is rendered generically as tables
(`block_tables`), and a block that failed is reported with its error, never dropped. A dedicated renderer for a new
block is registered in BLOCK_RENDERERS (name -> callable(payload, contract) -> list[Table]).

Currentness: `status(result, project)` asks state.result_current (SEM_API §8); a stale result is labelled "PREVIOUS
RESULT" in the narrative, and `require_current` (used by every export of this module) refuses it with
`sem.state.stale` - a stale result is never exported as current.
"""
from __future__ import annotations

import math
from typing import Any, Callable

from ...core import numfmt
from ...core.schema import Table
from .preflight import coverage_lines
from .refusals import SemRefused

# Block names of the groups (v170/integ reconciliation: the names group E expected vs the blocks B / C / D register).
# Expected "nested" / "invariance" are separate result kinds (sem_nested, sem_invariance), "multigroup" is a table
# builder on every multigroup contract, "effects" is "defined_effects", "reliability" / "htmt" are one block
# "measurement_quality"; "implied" and "path_summary" were not expected.
EXPECTED_BLOCKS = {
    "fit_full": "B (robust / scaled fit variants)", "modindices": "B (exploratory modification indices)",
    "residuals": "B (residual correlations)", "rsquare": "B (R-squared)", "std_solution": "B (standardized SEs)",
    "admissibility": "B", "implied": "B (model-implied moments)",
    "bootstrap": "C (seeded bootstrap, attempted / failed / retained)", "defined_effects": "C (defined effects)",
    "path_summary": "C (route definition and caveats)", "measurement_quality": "D (omega / AVE / HTMT)",
}
RENAMED_BLOCKS = {"effects": "defined_effects", "reliability": "measurement_quality", "htmt": "measurement_quality",
                  "nested": "result kind sem_nested (analysis.sem.nested)",
                  "invariance": "result kind sem_invariance (analysis.sem.invariance)",
                  "multigroup": "table builder analysis.sem.multigroup.tables (no block)"}
KNOWN_BLOCKS = ("parameters", "fit_basic")
BLOCK_RENDERERS: dict[str, Callable[[Any, dict[str, Any]], list[Table]]] = {}

SECTION_ORDER = ("Loadings", "Regressions", "Factor covariances", "Covariances", "Disturbance covariances",
                 "Residual covariances",
                 "Factor variances", "Variances", "Residual variances", "Intercepts and means", "Thresholds",
                 "Scaling factors", "Defined effects", "Constraints")
NO_CAUSAL = ("Paths are associations implied by the model in observational data; neither the fit of the model nor "
             "the size of a path shows that one variable causes another.")
FIT_CAUTION = ("Fit indices summarise how closely the model reproduces the observed covariances; conventional cut-offs "
               "are heuristics derived for particular conditions, not pass / fail rules, and equivalent models fit "
               "equally well.")


# ---- formatting -------------------------------------------------------------------------------------------------------

def _ok(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def f(v: Any, d: int = 2) -> str:
    """Publication number: fixed decimals (a 1 reads 1.000 for an index, 1.00 for an estimate); no "-0.00"."""
    if not _ok(v):
        return numfmt.MISSING
    t = f"{float(v):.{d}f}"
    return t[1:] if t.startswith("-") and float(t) == 0 else t


def p_text(p: Any) -> str:
    from ...teaching_library.render import apa_p

    return apa_p(p if _ok(p) else None)


def ci_text(lo: Any, hi: Any, d: int = 2) -> str:
    return f"[{f(lo, d)}, {f(hi, d)}]" if _ok(lo) and _ok(hi) else numfmt.MISSING


# ---- contract access --------------------------------------------------------------------------------------------------

def contract_of(result: Any) -> dict[str, Any]:
    c = (getattr(result, "values", None) or {}).get("sem")
    if not isinstance(c, dict):
        raise SemRefused("sem.state.binding_mismatch", "not a SEM result")
    return c


# ---- v170/integ: admissibility verdict (group B) on every presentation surface (review B P1-1) -----------------------

NOT_INTERPRETABLE = "NOT INTERPRETABLE"


def not_interpretable(c: dict[str, Any]) -> tuple[str, ...]:
    """Reasons why a fitted solution must not be interpreted; () when it may be. Group B's verdict
    (`admissibility.interpretable` + its reasons / explanations) decides; a contract without that verdict (older
    results) falls back to convergence, lavaan's post-check and a negative df (fail closed on what is known)."""
    if c.get("state") != "fitted":
        return ()
    from .stored_notices import reasons

    if reasons(c):                           # v1.7.1: whatever verdict the earlier version stored
        return reasons(c)
    ad = c.get("admissibility")
    if isinstance(ad, dict) and ad.get("interpretable") is not None:
        if ad.get("interpretable") is True:
            return ()
        why = [str(x) for x in (ad.get("reasons") or ad.get("explanations") or []) if x]
        if not why:
            why = [f"{k['check']}: {k.get('detail', '')}" for k in ad.get("checks") or [] if k.get("ok") is False]
        return tuple(why or ["the solution failed the admissibility checks"])
    conv = c.get("convergence") or {}
    why = []
    if conv and not conv.get("converged"):
        why.append("the estimation did not converge")
    elif conv and not conv.get("post_check"):
        why.append("lavaan's post-estimation check failed (e.g. a negative variance or a non-positive-definite latent "
                   "covariance matrix)")
    df = (c.get("fit") or {}).get("df")
    if _ok(df) and float(df) < 0:
        why.append(f"df = {f(df, 0)} is negative: the model is not identified")
    return tuple(why)


def interpretability_banner(c: dict[str, Any], prefix: str = "") -> list[str]:
    """Banner lines (Markdown) for a NOT INTERPRETABLE solution; [] otherwise."""
    why = not_interpretable(c)
    if not why:
        return []
    return [f"{prefix}**{NOT_INTERPRETABLE}:** " + " ".join(why) + " The estimates, fit statistics and diagrams are "
            "shown for diagnosis only: do not interpret or report them.", ""]


def read_time_banner(c: dict[str, Any]) -> list[str]:
    """v1.7.1: notice (Markdown) for a stored result an earlier version computed wrongly (stored_notices)."""
    from .stored_notices import text

    return [f"> **{text(c)}**", ""] if text(c) else []


def kinds(c: dict[str, Any]) -> dict[str, str]:
    return dict(((c.get("binding") or {}).get("names") or {}).get("kind") or {})


def latent_names(c: dict[str, Any]) -> list[str]:
    return [n for n, k in kinds(c).items() if k == "latent"]


def model_family(c: dict[str, Any]) -> str:
    """cfa | latent (latent SEM) | path (observed-variable path model)."""
    ps = c.get("parameters") or [p for p in (c.get("model") or {}).get("params", [])]
    has_reg = any(p.get("op") == "~" for p in ps)
    has_lat = any(p.get("op") == "=~" for p in ps)
    return "latent" if has_reg and has_lat else ("path" if has_reg else "cfa")


def section(p: dict[str, Any], c: dict[str, Any]) -> str:
    op, lat = p["op"], set(latent_names(c))
    endo = {q["lhs"] for q in c.get("parameters") or [] if q["op"] == "~"} | \
        {q["rhs"] for q in c.get("parameters") or [] if q["op"] == "=~"}
    if op == "=~":
        return "Loadings"
    if op == "~":
        return "Regressions"
    if op == "~~":
        if p["lhs"] == p["rhs"]:
            if p["lhs"] in lat:
                return "Residual variances" if p["lhs"] in endo else "Factor variances"
            return "Residual variances" if p["lhs"] in endo else "Variances"
        if p["lhs"] in endo and p["rhs"] in endo:        # both endogenous: their residuals / disturbances covary
            return "Disturbance covariances" if p["lhs"] in lat and p["rhs"] in lat else "Residual covariances"
        if p["lhs"] in lat and p["rhs"] in lat:
            return "Factor covariances"
        return "Covariances"
    if op == "~1":
        return "Intercepts and means"
    if op == "|":
        return "Thresholds"
    if op == "~*~":
        return "Scaling factors"
    if op == ":=":
        return "Defined effects"
    return "Constraints"


def param_text(p: dict[str, Any]) -> str:
    op = p["op"]
    if op == "=~":
        return f"{p['lhs']} → {p['rhs']}"
    if op == "~":
        return f"{p['rhs']} → {p['lhs']}"
    if op == "~~":
        return p["lhs"] if p["lhs"] == p["rhs"] else f"{p['lhs']} ↔ {p['rhs']}"
    if op == "~1":
        return p["lhs"]
    if op == "|":
        return f"{p['lhs']} | {p['rhs']}"
    if op == ":=":
        return f"{p['lhs']} := {p['rhs']}"
    return f"{p['lhs']} {op} {p['rhs']}"


COMPACT_COLUMNS = ["group", "section", "parameter", "label", "estimate", "se", "ci_lower", "ci_upper", "p", "std_all",
                   "fixed"]


def compact_rows(c: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per reported parameter, sections in SECTION_ORDER, model order within a section (raw numbers)."""
    rows = []
    for i, p in enumerate(c.get("parameters") or []):
        sec = section(p, c)
        fixed = p.get("free") == 0 and p["op"] not in (":=", "==", "<", ">")
        rows.append({"group": p.get("group_label") or "", "section": sec, "parameter": param_text(p),
                     "label": p.get("label") or "", "estimate": p.get("est"),
                     "se": None if fixed else p.get("se"), "ci_lower": None if fixed else p.get("ci_lower"),
                     "ci_upper": None if fixed else p.get("ci_upper"), "p": None if fixed else p.get("pvalue"),
                     "std_all": p.get("std_all"), "fixed": fixed, "_order": (int(p.get("group") or 0),
                                                                             SECTION_ORDER.index(sec), i)})
    rows.sort(key=lambda r: r["_order"])
    for r in rows:
        r.pop("_order")
    return rows


def compact_table(c: dict[str, Any]) -> Table:
    conf = (c.get("options") or {}).get("conf", 0.95)
    rows = [[r[k] for k in COMPACT_COLUMNS] for r in compact_rows(c)]
    ni = not_interpretable(c)
    return Table("SEM results (compact)" + (f" - {NOT_INTERPRETABLE}" if ni else ""), list(COMPACT_COLUMNS), rows,
                 notes=(f"{NOT_INTERPRETABLE}: {' '.join(ni)} Values for diagnosis only. " if ni else "") +
                       f"estimate: unstandardized; se, {numfmt.fmt_level(conf)} CI (Wald) and p for free parameters "
                       "only (fixed = set by the model); std_all: completely standardized.")


def formatted_rows(c: dict[str, Any]) -> list[list[str]]:
    """Publication text of the compact table (2 decimals, APA p)."""
    out = []
    for r in compact_rows(c):
        out.append([r["group"], r["section"], r["parameter"], r["label"],
                    f(r["estimate"]) + (" (fixed)" if r["fixed"] else ""), f(r["se"]),
                    ci_text(r["ci_lower"], r["ci_upper"]), p_text(r["p"]).replace("p = ", "").replace("p ", "") if _ok(r["p"]) else
                    numfmt.MISSING, f(r["std_all"])])
    return out


FORMATTED_COLUMNS = ["Group", "Section", "Parameter", "Label", "Estimate", "SE", "CI", "p", "Std. (all)"]


# ---- fit ---------------------------------------------------------------------------------------------------------------

def _measures(c: dict[str, Any]) -> dict[str, Any]:
    """lavaan fitMeasures values: group B's fit_full block (every measure, incl. scaled / robust variants) when
    present, else the basic block (standard measures + the scaled test)."""
    full = (c.get("blocks") or {}).get("fit_full")
    if isinstance(full, dict) and isinstance(full.get("measures"), dict) and full["measures"]:
        return {**(c.get("fit") or {}), **full["measures"]}
    return dict(c.get("fit") or {})


def _index(m: dict[str, Any], key: str, scaled: bool) -> tuple[Any, str, str]:
    """(value, lavaan measure name, variant label) of one index: robust, else scaled, else standard."""
    if scaled:
        for suf, lab in ((".robust", "robust"), (".scaled", "scaled")):
            if _ok(m.get(key + suf)):
                return m[key + suf], key + suf, lab
        return m.get(key), key, "standard, not robust"
    return m.get(key), key, "standard"


def fit_sentence(c: dict[str, Any]) -> str:
    """Model test and fit indices, each with its variant (standard / scaled / robust) named explicitly. With a robust
    estimator (MLR, WLSMV) the scaled test is reported and each index uses lavaan's robust version when the result
    holds it (fit_full), else its scaled version, else the standard index labelled 'standard, not robust'."""
    fb = c.get("fit") or {}
    if c.get("fit_unavailable"):                      # v171/pre (AUD170-001)
        return c["fit_unavailable"] + "."
    if not fb:
        err = ((c.get("blocks") or {}).get("fit_basic") or {}).get("error") if isinstance(
            (c.get("blocks") or {}).get("fit_basic"), dict) else None
        return "Fit measures are not available" + (f" (the fit block failed: {err})" if err else "") + "."
    m = _measures(c)
    from . import robust_wls as RW            # v1.7.1 NUM-1: withheld (new) or never quoted (stored v1.7.0 value)

    from .stored_notices import text as stored_text

    held = stored_text(c) or ("Robust CFI, TLI, NNFI and RNI are " + RW.REASON + "." if RW.applies(
        c.get("options") or {}) and ((c.get("blocks") or {}).get("fit_full") or {}).get("withheld") else "")
    if RW.applies(c.get("options") or {}):
        m = {k: v for k, v in m.items() if k not in RW.KEYS}
    df = m.get("df")
    scaled = _ok(m.get("chisq.scaled"))
    if _ok(df) and float(df) < 0:            # v170/integ (review B P1-1): no index of an unidentified model
        return (f"The model is not identified (df = {f(df, 0)}): no fit statistic is computed or interpreted.")
    if not_interpretable(c):
        return (f"Fit statistics are not reported for interpretation: the solution is {NOT_INTERPRETABLE} (see the "
                "admissibility check).")
    if _ok(df) and float(df) == 0:
        return ("The model is just-identified (df = 0): its fit cannot be tested, and no fit index is interpreted "
                "(they are 'perfect' by construction).")
    test = (c.get("lavaan_options") or {}).get("test")
    test = [t for t in (test if isinstance(test, list) else [test]) if t and t != "standard"]
    chi = m.get("chisq.scaled") if scaled else m.get("chisq")
    pv = m.get("pvalue.scaled") if scaled else m.get("pvalue")
    dfx = m.get("df.scaled") if scaled and _ok(m.get("df.scaled")) else df
    dtxt = f(dfx, 0) if _ok(dfx) and float(dfx) == int(dfx) else f(dfx)
    parts = [(f"scaled χ²({dtxt}) = {f(chi)}, {p_text(pv)} (test {test[0]})" if scaled and test else
              f"scaled χ²({dtxt}) = {f(chi)}, {p_text(pv)}" if scaled else
              f"χ²({dtxt}) = {f(chi)}, {p_text(pv)} (standard test)")]
    if scaled:
        parts.append(f"standard χ²({f(df, 0) if _ok(df) else numfmt.MISSING}) = {f(m.get('chisq'))}")
    labels = []
    for k, lab in (("cfi", "CFI"), ("tli", "TLI")):
        v, _n, var = _index(m, k, scaled)
        if _ok(v):
            parts.append(f"{lab} = {f(v, 3)}" + (f" ({var})" if scaled else ""))
            labels.append(var)
    v, n, var = _index(m, "rmsea", scaled)
    if _ok(v):
        sfx = n[len("rmsea"):]
        lo, hi = m.get(f"rmsea.ci.lower{sfx}"), m.get(f"rmsea.ci.upper{sfx}")
        parts.append(f"RMSEA = {f(v, 3)}" + (f", 90% CI [{f(lo, 3)}, {f(hi, 3)}]" if _ok(lo) and _ok(hi) else "")
                     + (f" ({var})" if scaled else ""))
        labels.append(var)
    if _ok(m.get("srmr")):
        parts.append("SRMR = " + f(m["srmr"], 3))
    if not scaled:
        note = "standard (normal-theory) test and indices"
    elif "standard, not robust" in labels:
        note = ("robust estimator: the test is scaled; indices marked 'standard, not robust' are the normal-theory "
                "versions (this result holds no robust version of them)")
    else:
        note = "robust estimator: scaled test; each index names its lavaan variant"
    return "; ".join(parts) + f" ({note}; all values computed by lavaan from the same fit)." + (" " + held if held else "")


# ---- generic blocks ---------------------------------------------------------------------------------------------------

def _generic(name: str, payload: Any) -> list[Table]:
    if isinstance(payload, dict) and set(payload) == {"error"}:
        return [Table(f"Block {name}: failed", ["error"], [[payload["error"]]])]
    if isinstance(payload, list) and payload and all(isinstance(r, dict) for r in payload):
        cols = list(dict.fromkeys(k for r in payload for k in r))
        return [Table(f"Block {name}", cols, [[r.get(k) for k in cols] for r in payload])]
    if isinstance(payload, dict):
        if payload and all(isinstance(v, list) for v in payload.values()):          # column lists
            n = max(len(v) for v in payload.values())
            cols = list(payload)
            return [Table(f"Block {name}", cols, [[payload[k][i] if i < len(payload[k]) else None for k in cols]
                                                   for i in range(n)])]
        flat, nested = [], []
        for k, v in payload.items():
            if isinstance(v, (dict, list)) and v and not all(not isinstance(x, (dict, list)) for x in
                                                              (v.values() if isinstance(v, dict) else v)):
                nested += _generic(f"{name}.{k}", v)
            else:
                flat.append([k, v if not isinstance(v, (dict, list)) else repr(v)])
        return ([Table(f"Block {name}", ["key", "value"], flat)] if flat else []) + nested
    if isinstance(payload, list):
        return [Table(f"Block {name}", ["value"], [[x] for x in payload])]
    return [Table(f"Block {name}", ["value"], [[payload]])]


def block_tables(c: dict[str, Any]) -> list[Table]:
    """Every block other than the known ones: its registered renderer, else the generic tables."""
    out: list[Table] = []
    for name, payload in (c.get("blocks") or {}).items():
        if name in KNOWN_BLOCKS and not (isinstance(payload, dict) and set(payload) == {"error"}):
            continue
        r = BLOCK_RENDERERS.get(name)
        if r is not None:
            out += r(payload, c)
            continue
        g = group_renderers().get(name)          # v170/integ: the group's own tables; generic when they show nothing
        try:
            tb = g(payload, c) if g and not (isinstance(payload, dict) and set(payload) == {"error"}) else None
        except Exception:  # noqa: BLE001 - an unexpected payload shape is shown generically, never hidden
            tb = None
        out += tb if tb else _generic(name, payload)
    return out


def group_renderers() -> dict[str, Callable[[Any, dict[str, Any]], list[Table]]]:
    """The dedicated tables of groups B / C / D for their blocks (their own table builders, read from the contract)."""
    from . import bootstrap as BS, cfa as CF, mediation as MED, modindex as MI, paths as PA, quality as Q

    return {"admissibility": lambda _p, c: CF._adm_table(c), "fit_full": lambda _p, c: CF._fit_report_table(c),
            "rsquare": lambda _p, c: CF._r2_table(c), "modindices": lambda _p, c: MI._mi_table(c),
            "defined_effects": lambda _p, c: MED._effects_table(c), "bootstrap": lambda _p, c: BS._boot_table(c),
            "path_summary": lambda _p, c: PA._summary_table(c), "measurement_quality": lambda _p, c: Q.tables(c)}


# ---- currentness ------------------------------------------------------------------------------------------------------

def status(result: Any, project: Any = None) -> tuple[bool, tuple[str, ...]]:
    """(current, reasons). Without a project nothing can confirm currentness: (False, reason)."""
    from .state import result_current

    c = contract_of(result)
    if c.get("state") != "fitted":
        return False, (f"the result is {c.get('state')} (no fitted estimates)",)
    if project is None:
        return False, ("no project: the result cannot be confirmed as the current fit of its model",)
    st = result_current(result, project.sem, project.dataset)
    return st.current, tuple(st.reasons)


def require_current(project: Any, result: Any) -> None:
    """Refuse (sem.state.stale) unless the result is the current fit of an unchanged model on unchanged data."""
    c = contract_of(result)
    if c.get("state") != "fitted" or getattr(getattr(result, "status", None), "value", "") not in ("ok", "warning"):
        raise SemRefused("sem.state.stale", f"result {result.id} is not a successful fit (state {c.get('state')})")
    cur, why = status(result, project)
    if not cur:
        raise SemRefused("sem.state.stale", f"{result.id} ({result.title}): {'; '.join(why)}")


# ---- narrative --------------------------------------------------------------------------------------------------------

def _est(c: dict[str, Any]) -> str:
    lo = c.get("lavaan_options") or {}
    o = c.get("options") or {}
    return str(lo.get("estimator") or o.get("estimator") or "")


def assumptions(c: dict[str, Any]) -> list[str]:
    o = c.get("options") or {}
    est = o.get("estimator", "ML")
    out = ["The model is correctly specified: the listed loadings, paths and covariances are the only non-zero "
           "relations; everything not drawn is fixed at zero.",
           "Observations are independent (no clustering, weights or survey design are modelled)."]
    if c.get("design_notice"):                       # v170/fix2 (review F-4): a declared cluster variable
        out.append(str(c["design_notice"]))
    if est == "ML":
        out.append("Maximum likelihood with normal-theory standard errors and test: the indicators are assumed "
                   "approximately multivariate normal.")
    elif est == "MLR":
        out.append("Robust maximum likelihood: point estimates as ML; standard errors and the scaled test are robust "
                   "to non-normality, not to misspecification.")
    elif est == "WLSMV":
        out.append("Ordered items are treated as coarse versions of normally distributed latent responses "
                   "(thresholds); estimates use the polychoric correlations (DWLS with a mean- and variance-adjusted "
                   "test).")
    if o.get("missing") == "fiml":
        out.append("Missing values are handled by full-information ML, which assumes they are missing at random "
                   "given the modelled variables.")
    else:
        out.append("Complete cases only (listwise): unbiased if values are missing completely at random; otherwise "
                   "the estimates describe the complete cases.")
    if o.get("treat_continuous"):
        out.append("Analysed as continuous by explicit choice (recorded with the model): "
                   + ", ".join(o["treat_continuous"]) + ". Their category codes are treated as equally spaced scores.")
    if o.get("group"):
        out.append(f"Groups ({o['group']}) are independent samples; equality constraints: "
                   + (", ".join(o.get("group_equal") or []) or "none (configural)") + ".")
    return out


def limitations(c: dict[str, Any], *, example: bool = False) -> list[str]:
    out = [FIT_CAUTION]
    if model_family(c) in ("path", "latent"):
        out.append(NO_CAUSAL)
    out.append("Standardized estimates are shown without standard errors (the reported SEs, intervals and p belong to "
               "the unstandardized estimates).")
    conv = c.get("convergence") or {}
    ni = not_interpretable(c)
    if ni:
        out.append(f"The solution is {NOT_INTERPRETABLE}: " + " ".join(ni))
    if conv and not conv.get("converged"):
        out.append("The estimation did not converge: no estimate should be interpreted.")
    elif conv and not conv.get("post_check"):
        out.append("lavaan's admissibility check failed (e.g. a negative variance or a non-positive-definite latent "
                   "covariance matrix): the solution is improper and must be explained before interpretation.")
    if example:
        from ...teaching_library.datasets_sem import NOT_VALIDATED

        out.append(NOT_VALIDATED)
    return out


COVERAGE_TEXT = {
    "sem.data.item_not_observed_constrained": "Identified by constraints only (assumed, not observed, in this group)",
    "sem.data.pair_not_observed_identified": "Implied by the model only (never observed together)",
    "sem.data.low_item_coverage": "Few observed values",
    "sem.data.low_pair_coverage": "Rarely observed together",
    "sem.data.few_rows_for_items": "Few rows",
    "sem.data.possible_linear_dependence": "Possible linear combination",
}


def cases_text(c: dict[str, Any]) -> list[str]:
    s, pre = c.get("sample") or {}, c.get("preflight") or {}
    out = [f"Analysis N = {s.get('analysis_n')} ({pre.get('rule', '')})."]
    if pre.get("reasons"):
        out.append("Sample flow: " + " ".join(str(x).strip() for x in pre["reasons"]) + ".")
    for g in pre.get("per_group") or []:
        if g.get("group"):
            out.append(f"Group {g['group']}: {g.get('analysis_n')} of {g.get('rows')} rows analysed.")
    out += coverage_lines(pre)                        # v171/pre (AUD170-001): items, not only rows
    out += [f"{COVERAGE_TEXT[i['rid']]}: {i['detail']}." for i in pre.get("issues") or [] if i["rid"] in COVERAGE_TEXT]
    out.append(f"Cases are identified by {s.get('case_id_kind', 'row number')}; digest of the analysed rows (SHA-256): "
               f"{s.get('case_rows_sha256', '')}" + (" (equals lavaan's analysed rows)" if s.get("engine_rows_sha256")
                                                     == s.get("case_rows_sha256") else " (engine rows differ!)") + ".")
    return out


def reproducibility(c: dict[str, Any], result: Any = None) -> list[str]:
    e = c.get("engine") or {}
    di = c.get("data_identity") or {}
    pk = e.get("packages") or {}
    out = [f"Software: {e.get('r_version') or e.get('R', 'R')}; lavaan {e.get('lavaan') or pk.get('lavaan', '')}"
           + "".join(f"; {k} {v}" for k, v in sorted(pk.items()) if k not in ("lavaan",)) + " (offline pinned library).",
           f"Model identity (SHA-256 of the canonical model): {c.get('model_hash', '')}.",
           f"Data identity: content {di.get('content_id', '')}, view {di.get('view_id', '')}.",
           f"Seed: {c.get('seed') if c.get('seed') is not None else 'none (the fit uses no random numbers)'}.",
           "lavaan options: " + ", ".join(f"{k} = {v}" for k, v in (c.get("lavaan_options") or {}).items()) + "."]
    if c.get("numerical_method"):                     # v171/pre (OWN-171-14)
        out.append(f"Numerical method: {c['numerical_method']}.")
    out += [c["optimizer_note"]] if c.get("optimizer_note") else []           # v1.7.1 R2-4
    w = c.get("warnings") or []
    out.append("Warnings: " + ("; ".join(w) if w else "none") + ".")
    if result is not None and getattr(result, "script", ""):
        import hashlib

        sha_in = ((getattr(result, "values", None) or {}).get("analysis_provenance") or {}).get("input_sha256")
        out.append("Replay: the recorded R script (SHA-256 "
                   f"{hashlib.sha256(result.script.encode('utf-8')).hexdigest()}) reproduces the fit in a fresh R "
                   "session with the pinned library ONLY on the analysed data file"
                   + (f" (SHA-256 {sha_in}); exported and displayed copies stop when the data file's SHA-256 differs"
                      if sha_in else "; no data checksum was recorded, so a replay cannot be verified") + ".")
    return out


def _results_text(c: dict[str, Any]) -> list[str]:
    ps = c.get("parameters") or []
    out = []
    by_group: dict[int, list[dict[str, Any]]] = {}
    for p in ps:
        by_group.setdefault(int(p.get("group") or 0), []).append(p)
    conf = numfmt.fmt_level((c.get("options") or {}).get("conf", 0.95))
    for g, gp in sorted(by_group.items()):
        lab = next((p.get("group_label") for p in gp if p.get("group_label")), "")
        pre = f"In group {lab}, " if lab else ""
        lo = [p for p in gp if p["op"] == "=~" and _ok(p.get("std_all"))]
        if lo:
            for fac in dict.fromkeys(p["lhs"] for p in lo):
                v = [p["std_all"] for p in lo if p["lhs"] == fac]
                out.append(f"{pre}standardized loadings on {fac} ranged from {f(min(v))} to {f(max(v))} "
                           f"({len(v)} indicators).")
        for p in gp:
            if p["op"] == "~~" and p["lhs"] != p["rhs"] and section(p, c) == "Factor covariances":
                out.append(f"{pre}{p['lhs']} and {p['rhs']} correlated r = {f(p.get('std_all'))} (covariance "
                           f"{f(p.get('est'))}, {conf} CI {ci_text(p.get('ci_lower'), p.get('ci_upper'))}).")
            if p["op"] == "~~" and p["lhs"] != p["rhs"] and section(p, c) == "Disturbance covariances":
                out.append(f"{pre}the disturbances (residuals) of {p['lhs']} and {p['rhs']} correlated r = "
                           f"{f(p.get('std_all'))} (residual covariance {f(p.get('est'))}, {conf} CI "
                           f"{ci_text(p.get('ci_lower'), p.get('ci_upper'))}): the association left after their "
                           "predictors, not a correlation of the factors themselves.")
            if p["op"] == "~":
                out.append(f"{pre}the path {p['rhs']} → {p['lhs']} was {f(p.get('est'))} (SE {f(p.get('se'))}, "
                           f"{conf} CI {ci_text(p.get('ci_lower'), p.get('ci_upper'))}, {p_text(p.get('pvalue'))}; "
                           f"standardized {f(p.get('std_all'))}).")
            if p["op"] == ":=":
                out.append(f"The defined effect {p['lhs']} = {p['rhs']} was {f(p.get('est'))} (delta-method SE "
                           f"{f(p.get('se'))}, {conf} CI {ci_text(p.get('ci_lower'), p.get('ci_upper'))}).")
            if p["op"] == "~~" and p["lhs"] == p["rhs"] and _ok(p.get("est")) and float(p["est"]) < 0:
                out.append(f"{pre}the variance of {p['lhs']} is negative ({f(p['est'])}): an improper solution.")
    return [x[:1].upper() + x[1:] for x in out]


def stale_banner(result: Any, project: Any, prefix: str = "") -> list[str]:
    """Label lines for a result that is not confirmed current: PREVIOUS RESULT (stale, with reasons) or, without a
    project, 'currentness not checked'. Empty for a confirmed current fit."""
    c = contract_of(result)
    if c.get("state") != "fitted":
        return []
    if project is None:
        return [f"{prefix}**Currentness not checked** (no project given): confirm this is the current fit of its model "
                "before reporting.", ""]
    cur, why = status(result, project)
    if cur:
        return []
    return [f"{prefix}**PREVIOUS RESULT - not the current fit of its model:** {'; '.join(why)}. Refit before "
            "reporting.", ""]


def narrative(result: Any, project: Any = None, *, title: str = "") -> str:
    """Publication-style narrative (Markdown) of a SEM result: model and estimation, cases used, fit, estimates with
    uncertainty, assumptions, limitations, warnings and reproducibility. A stale result is labelled as such."""
    from ...teaching_library.examples_sem import is_example_result

    c = contract_of(result)
    L = [f"# {title or getattr(result, 'title', 'SEM result')}", ""]
    if c.get("state") != "fitted":
        ref = c.get("refusal") or {}
        return "\n".join(L + [f"**Not fitted ({c.get('state')}).** {ref.get('reason', '')} {ref.get('detail', '')}",
                              ""])
    L += stale_banner(result, project, "> ")
    L += interpretability_banner(c, "> ")
    L += read_time_banner(c)
    ni = not_interpretable(c)
    o = c.get("options") or {}
    fam = {"cfa": "confirmatory factor analysis", "latent": "structural equation model with latent variables",
           "path": "observed-variable path model"}[model_family(c)]
    scale = "unit factor variances (std.lv)" if o.get("scaling") == "unit_variance" else \
        "the first indicator of each factor (marker loading fixed to 1)"
    L += ["## Method", "",
          f"A {fam} was estimated with lavaan (estimator {o.get('estimator')} - lavaan {_est(c)}; missing data "
          f"{o.get('missing')}). Factors are scaled by {scale}." if latent_names(c) else
          f"A {fam} was estimated with lavaan (estimator {o.get('estimator')}; missing data {o.get('missing')}).",
          "", "Model syntax:", "", "```", (c.get("syntax") or "").rstrip("\n"), "```", "",
          "## Cases used", ""] + [f"- {x}" for x in cases_text(c)]
    L += ["", "## Results", "", fit_sentence(c), ""]
    L += ([f"- The estimates are not described here: the solution is {NOT_INTERPRETABLE} (the tables keep the values "
           "for diagnosis)."] if ni else [f"- {x}" for x in _results_text(c)])
    conv = c.get("convergence") or {}
    L += ["", f"Estimation {'converged' if conv.get('converged') else 'did NOT converge'} after "
              f"{conv.get('iterations')} iterations; lavaan post-check "
              f"{'passed' if conv.get('post_check') else 'FAILED'}; admissibility: "
              + (f"{NOT_INTERPRETABLE} ({' '.join(ni)})" if ni else "interpretable") + ".", ""]
    other = [t for t in block_tables(c)]
    if other:
        L += ["Further result blocks (see the exported tables): " + ", ".join(t.name for t in other) + ".", ""]
    L += ["## Assumptions", ""] + [f"- {x}" for x in assumptions(c)]
    L += ["", "## Limitations", ""] + [f"- {x}" for x in limitations(c, example=is_example_result(c))]
    L += ["", "## Reproducibility", ""] + [f"- {x}" for x in reproducibility(c, result)]
    return "\n".join(L).rstrip("\n") + "\n"


# ---- teaching levels --------------------------------------------------------------------------------------------------

TEACHING_ROUTES = ("sem:cfa", "sem:latent", "sem:path", "sem:multigroup", "sem:ordered", "sem:defined")
LEVELS = ("beginner", "intermediate", "advanced")
DEFAULT_LEVEL = "intermediate"


def teaching_routes(c: dict[str, Any]) -> list[str]:
    o = c.get("options") or (c.get("model") or {}).get("options") or {}
    ps = c.get("parameters") or (c.get("model") or {}).get("params") or []
    out = [f"sem:{model_family(c)}"]
    if any(p.get("op") == ":=" for p in ps) or (c.get("model") or {}).get("defined"):
        out.insert(0, "sem:defined")
    if o.get("group"):
        out.insert(0, "sem:multigroup")
    if o.get("ordered"):
        out.insert(0, "sem:ordered")
    return out


def _your_result(c: dict[str, Any], level: str) -> list[str]:
    fb = c.get("fit") or {}
    n = (c.get("sample") or {}).get("analysis_n")
    if level == "beginner":
        out = [f"Your model was fitted to {n} cases. " + (c["fit_unavailable"] + "." if c.get("fit_unavailable") else
                                                         "Its fit cannot be judged (it has no degrees of freedom)."
                                                         if _ok(fb.get("df")) and float(fb["df"]) == 0 else
                                                         "Read the fit numbers as a description of how closely the "
                                                         "model reproduces the data, not as proof that it is right.")]
        lo = [p for p in c.get("parameters") or [] if p["op"] == "=~" and _ok(p.get("std_all"))]
        if lo:
            out.append(f"Standardized loadings run from {f(min(p['std_all'] for p in lo))} to "
                       f"{f(max(p['std_all'] for p in lo))}: larger values mean an item reflects its factor more "
                       "strongly.")
        return out
    if level == "intermediate":
        return [fit_sentence(c)] + _results_text(c)[:6]
    return ([fit_sentence(c), "lavaan options: " + ", ".join(f"{k} = {v}" for k, v in
                                                            (c.get("lavaan_options") or {}).items())]
            + assumptions(c) + [f"Cases: {x}" for x in cases_text(c)[-1:]])


def explanation(result: Any, level: str = DEFAULT_LEVEL, project: Any = None) -> str:
    """Markdown explanation of a SEM result at Beginner, Intermediate (default) or Advanced level: the teaching
    library's lesson for the result's route at that level, followed by this result's own numbers."""
    from ...teaching_library import load
    from ...teaching_library.render import render_lesson

    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r} (Beginner, Intermediate, Advanced)")
    c = contract_of(result)
    lib = load()
    lids: list[str] = []
    for r in teaching_routes(c):
        for les in lib.lessons_for_route(r):
            if les["id"] not in lids:
                lids.append(les["id"])
    L = [f"# Explanation ({level.capitalize()}{' - default' if level == DEFAULT_LEVEL else ''})", ""]
    L += stale_banner(result, project, "> ")
    L += interpretability_banner(c, "> ")
    L += read_time_banner(c)
    for lid in lids[:2]:
        rl = render_lesson(lid, level, lib)
        L += [f"## {rl.title}", ""] + [f"> {n}" for n in rl.notices] + ([""] if rl.notices else [])
        for s in rl.sections:
            L += [f"### {s.heading}", "", s.text, ""] + ([s.detail, ""] if s.detail else [])
    if c.get("state") == "fitted" and not_interpretable(c):
        L += ["## Your result", "", f"- Your solution is {NOT_INTERPRETABLE}: " + " ".join(not_interpretable(c))
              + " Read the lesson above for what such a result means; its numbers are not explained here."]
    elif c.get("state") == "fitted":
        L += ["## Your result", ""] + [f"- {x}" for x in _your_result(c, level)]
    from ...teaching_library.examples_sem import is_example_result

    if is_example_result(c):
        from ...teaching_library.datasets_sem import NOT_VALIDATED

        L += ["", f"*{NOT_VALIDATED}*"]
    return "\n".join(L).rstrip("\n") + "\n"
