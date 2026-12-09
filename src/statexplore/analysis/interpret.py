"""Brief statistical interpretations (v1.1 §17.2): two or three sentences built from the fitted
results — what was tested, whether it was significant, what the estimate means, and the main
limitation. Never an essay, never invented numbers."""
from __future__ import annotations

from typing import Any

from ..core.schema import AnalysisResult, Table

COEF_TABLES = ("Coefficients", "Fixed effects", "Survey-weighted coefficients", "Coefficients (population-average)")
EST_COLS = ("estimate", "B", "log_odds", "gaussian_B")


def _p(p: float) -> str:
    return "p < .001" if p < 0.001 else f"p = {p:.3f}".replace("0.", ".", 1)


def _num(x: Any) -> float | None:
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _table(result: AnalysisResult, prefixes: tuple[str, ...]) -> Table | None:
    return next((t for t in result.tables if t.name.startswith(prefixes)), None)


def _limitation(result: AnalysisResult) -> str:
    checks = [m.removeprefix("Check: ") for m in result.messages if m.startswith("Check:")]
    if checks:
        return "Caution: " + checks[0].rstrip(".") + "."
    if result.inputs.get("treatments"):
        return "The outcome or a predictor was treated as continuous for this analysis; results depend on that choice."
    return "This is an association in observed data, not evidence of cause and effect."


def brief(result: AnalysisResult, alpha: float = 0.05) -> str:
    if result.values.get("interpretation") or not result.tables:
        return result.values.get("interpretation", "")
    t = _table(result, ("Test of independence", "Chi-square test of independence"))
    if t is not None:
        row = dict(zip(t.columns, t.rows[0]))
        p = _num(row.get("p"))
        meas = _table(result, ("Association measures",))
        v = _num(meas.rows[0][1]) if meas and meas.rows else _num(row.get("cramers_v"))
        if p is None:
            return ""
        size = "" if v is None else (" Cramér's V = %.2f (%s association)." % (v, "negligible" if v < 0.1 else "small" if v < 0.3
                                                                              else "moderate" if v < 0.5 else "strong"))
        return (f"Tested whether the two categorical variables are associated: {'statistically significant' if p < alpha else 'not statistically significant'} "
                f"({_p(p)}).{size} {_limitation(result)}")
    t = _table(result, COEF_TABLES)
    if t is None:
        return ""
    if result.kind in LINEAR_KINDS:
        text = linear_summary(result, t)
        if text:
            return text
    cols = t.columns
    ti = cols.index("term") if "term" in cols else None
    ei = next((cols.index(c) for c in EST_COLS if c in cols), None)
    pi = next((cols.index(c) for c in ("p", "gaussian_p") if c in cols), None)
    if ti is None or ei is None or pi is None:
        return ""
    rows = [r for r in t.rows if str(r[ti]) != "(Intercept)" and _num(r[pi]) is not None]
    if not rows:
        return ""
    best = min(rows, key=lambda r: _num(r[pi]))
    term, est, p = best[ti], _num(best[ei]), _num(best[pi])
    sig = "statistically significant" if p < alpha else "not statistically significant"
    if "odds_ratio" in cols:
        orv = _num(best[cols.index("odds_ratio")])
        effect = f"odds ratio {orv:.2f}" + (" (conditional on the participant)" if "subject-specific" in t.notes else "")
    elif "RRR" in cols:
        cmp = best[cols.index("comparison_category")] if "comparison_category" in cols else None
        ref = best[cols.index("reference_category")] if "reference_category" in cols else None
        rrr = _num(best[cols.index("RRR")])          # B2-STAT-D03: exp(B) overflows for per-unit B of tiny-scale predictors
        effect = (("relative risk ratio " + (f"{rrr:.2f}" if rrr is not None else f"exp({est:.3g}) (not representable)"))
                  + " for outcome category "
                  + (f"'{cmp}' vs the reference category '{ref}'" if cmp is not None and ref is not None
                     else "one category vs the reference"))
    else:
        effect = f"estimate {est:.3g}"
    n_terms = len(rows)
    # P1-05: the smallest p-value is not "the strongest predictor"; with interactions, lower-order terms are
    # conditional effects at the reference level (or zero) of the interacting variables
    lead = "Term with the smallest p-value" if n_terms > 1 else "Tested term"
    cond = ""
    if any(":" in str(r[ti]) for r in rows):
        cond = (" The model contains interactions, so main-effect coefficients are conditional effects at the "
                "reference level (or zero) of the interacting variables, not overall effects.")
    return f"{lead}: {term} — {sig} ({_p(p)}; {effect}).{cond} {_limitation(result)}"


LINEAR_KINDS = ("lm", "lm_robust")
MAX_TERMS = 6


def linear_summary(result: AnalysisResult, coef: Table) -> str:
    """Linear regression (alpha.6 reporting refinement): the overall model (R^2, adjusted R^2, the overall F test and
    n), then EVERY predictor term in model order (no ranking by p) with its direction and interval, then the
    limitations. Numbers are the stored table values in the display format. "" when the tables lack the fields (older
    or other layouts keep the previous sentence)."""
    from .reporting import fmt_number, fmt_p_text

    fit = _table(result, ("Model fit",))
    c = coef.columns
    if fit is None or not fit.rows or not all(k in c for k in ("term", "ci_low", "ci_high")):
        return ""
    est = next((k for k in EST_COLS if k in c), None)
    if est is None:
        return ""
    m = dict(zip(fit.columns, fit.rows[0]))
    if _num(m.get("R2")) is None:
        return ""
    opts = result.inputs.get("options") or {}
    conf = _num(opts.get("conf")) if isinstance(opts, dict) else None
    lvl = f"{(conf or 0.95) * 100:g}%"
    overall = f"Overall model: R² = {fmt_number(m.get('R2'))}"
    if _num(m.get("adj_R2")) is not None:
        overall += f" (adjusted R² = {fmt_number(m.get('adj_R2'))})"
    if all(_num(m.get(k)) is not None for k in ("F", "df1", "df2", "p")):
        overall += (f"; overall F({fmt_number(m['df1'])}, {fmt_number(m['df2'])}) = {fmt_number(m['F'])}, "
                    f"{fmt_p_text(m['p'])}")
    if _num(m.get("n")) is not None:
        overall += f"; n = {fmt_number(m['n'])}"
    s = [overall + "."]
    rows = [dict(zip(c, r)) for r in coef.rows if str(r[c.index("term")]) != "(Intercept)"]
    parts = []
    for r in rows[:MAX_TERMS]:
        b, lo, hi = _num(r.get(est)), _num(r.get("ci_low")), _num(r.get("ci_high"))
        if b is None:
            parts.append(f"{r['term']}: not estimated")
            continue
        if lo is None or hi is None:
            parts.append(f"{r['term']}: {fmt_number(b)} (interval not available)")
            continue
        way = ("positive, the interval excludes 0" if lo > 0 else "negative, the interval excludes 0" if hi < 0
               else "direction not established, the interval includes 0")
        parts.append(f"{r['term']}: {fmt_number(b)} ({lvl} CI {fmt_number(lo)} to {fmt_number(hi)}; {way})")
    if parts:
        s.append("Predictors, each adjusted for the others (in model order, not ranked by p-value): "
                 + "; ".join(parts) + ".")
    if len(rows) > MAX_TERMS:
        s.append(f"{len(rows) - MAX_TERMS} further term(s) are in the '{coef.name}' table.")
    if any(":" in str(r["term"]) for r in rows):
        s.append("The model contains interactions, so main-effect coefficients are conditional effects at the "
                 "reference level (or zero) of the interacting variables, not overall effects.")
    s.append("Coefficients are in the outcome's units per unit of the predictor (a factor level: the difference from "
             "the reference level). Limitations: associations in the analysed data, not causal effects; an interval "
             "that includes 0 is not evidence of no effect; check the diagnostics.")
    lim = _limitation(result)
    if not lim.startswith("This is an association"):
        s.append(lim)
    return " ".join(s)


def tables_tsv(result: AnalysisResult) -> str:
    """All result tables as tab-separated text (pastes into Word or Excel as tables). Every cell goes through the
    shared spreadsheet-safe writer (EXT-A3-02 / OWNER-DQ-01): one line per row, one column per cell, exact numbers,
    formula-looking text protected (AUD11-05 / AUD14-03)."""
    from ..export.safe_text import tsv_text

    from .effect_table import group_tables

    out = []
    for t in list(result.tables) + group_tables(result):   # EXT-A5-04: the observed group descriptives too
        rows = [[t.name], ([""] if t.row_names else []) + [str(c) for c in t.columns]]
        for i, r in enumerate(t.rows):
            rows.append(([t.row_names[i] if i < len(t.row_names) else ""] if t.row_names else []) + list(r))
        if t.notes:
            rows.append([t.notes])
        out.append(tsv_text(rows))
        out.append("")
    return "\n".join(out)
