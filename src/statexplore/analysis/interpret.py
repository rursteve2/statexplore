"""Brief statistical interpretations (v1.1 §17.2): two or three sentences built from the fitted
results — what was tested, whether it was significant, what the estimate means, and the main
limitation. Never an essay, never invented numbers."""
from __future__ import annotations

from typing import Any, Iterable

from ..core.schema import AnalysisResult, Table
from . import model_terms

COEF_TABLES = ("Coefficients", "Fixed effects", "Survey-weighted coefficients", "Coefficients (population-average)")
EST_COLS = ("estimate", "B", "log_odds", "gaussian_B")


def _p(p: float, alpha: float | None = None) -> str:
    """v1.6.0 X01 (INT-151-08): the report-profile APA phrase (core.numfmt.p_apa). It equals the inherited
    'p = .xxx' / 'p < .001' text whenever that text is honest, and adds digits only when the 3-decimal text would sit
    on or across the user's alpha or a conventional level (p = .0499996 was 'p = .050'). Stored interpretations of
    earlier results are never rewritten (analysis.read_time_notices)."""
    from ..core import numfmt

    return numfmt.p_apa(p, alpha=alpha)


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


UNVERIFIED_STRUCTURE_NOTE = ("The model's term structure was not recorded with this result: if it contains "
                             "interactions, main-effect coefficients are conditional effects, not overall effects.")
INTERACTION_NOTE = ("The model contains interactions, so main-effect coefficients are conditional effects at the "
                    "reference level (or zero) of the interacting variables, not overall effects.")


def _ratio(v: float) -> str:
    """A ratio (exp of a coefficient) as the result tables show it (scientific notation for extreme values, never a
    long fixed-point number: v1.4.0 final, directive section 3)."""
    from .reporting import fmt_number

    return fmt_number(v)


def _residual_line(result: AnalysisResult) -> str:
    """C23: the same 'Cell residuals: ...' line as the report's Results section (reporting.adjusted_residual_lines),
    read from the stored residual table (full precision: the values the typed record is built from); "" for a result
    without that table."""
    from .builders import ADJ_RESID_TABLE
    from .reporting import adjusted_residual_lines

    t = next((t for t in result.tables if t.name == ADJ_RESID_TABLE), None)
    if t is None or not t.rows or len(t.row_names) != len(t.rows):
        return ""
    vals = [[_num(v) for v in r] for r in t.rows]
    rec = {"status": "recorded", "rows": list(t.row_names), "columns": list(t.columns), "values": vals,
           "unavailable": [None for r in vals for v in r if v is None]}
    return " ".join(adjusted_residual_lines({"descriptives": {"adjusted_residuals": rec}}))


def brief(result: AnalysisResult, alpha: float = 0.05, terms: Iterable[str] | None = None) -> str:
    """`terms`: the R term labels of the fitted object when the caller holds them (alias space); otherwise the term
    structure stored with the result is used (analysis.model_terms; B3-MAN-02).

    A11: the interpretation is STORED with the result, so its numbers use the v1.4 text profile, never the user's
    display preference or exact view (storage must not depend on presentation settings)."""
    from ..core import numfmt

    with numfmt.v14_profile():
        return _brief(result, alpha, terms)


def _brief(result: AnalysisResult, alpha: float = 0.05, terms: Iterable[str] | None = None) -> str:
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
        # final v1.4.0 (directive section 3): no universal small / medium / large label (Milestone A rev1 effect
        # contract, A-06; core.effects): the magnitude is stated, not graded by fixed thresholds
        size = "" if v is None else (" Cramér's V = %.2f (no universal small / medium / large label; judge its size in "
                                     "context)." % v)
        cells = _residual_line(result)
        return (f"Tested whether the two categorical variables are associated: {'statistically significant' if p < alpha else 'not statistically significant'} "
                f"({_p(p, alpha)}).{size}{' ' + cells if cells else ''} {_limitation(result)}")
    if result.kind.startswith("surv_"):                      # v1.9.0
        from .survival import short_text

        return short_text(result)
    if result.kind.startswith(("cnt_", "dx_")):
        from .counts import short_text as counts_text

        return counts_text(result)
    t = _table(result, COEF_TABLES)
    if t is None:
        return ""
    structure = model_terms.of_result(result, terms, [str(r[t.columns.index("term")]) for r in t.rows]
                                      if "term" in t.columns else ())
    if result.kind in LINEAR_KINDS:
        text = linear_summary(result, t, structure)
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
        effect = f"odds ratio {_ratio(orv)}" + (" (conditional on the participant)" if "subject-specific" in t.notes else "")
    elif "RRR" in cols:
        cmp = best[cols.index("comparison_category")] if "comparison_category" in cols else None
        ref = best[cols.index("reference_category")] if "reference_category" in cols else None
        rrr = _num(best[cols.index("RRR")])          # B2-STAT-D03: exp(B) overflows for per-unit B of tiny-scale predictors
        effect = (("relative risk ratio " + (_ratio(rrr) if rrr is not None else f"exp({est:.3g}) (not representable)"))
                  + " for outcome category "
                  + (f"'{cmp}' vs the reference category '{ref}'" if cmp is not None and ref is not None
                     else "one category vs the reference"))
    else:
        effect = f"estimate {est:.3g}"
    n_terms = len(rows)
    # P1-05: the smallest p-value is not "the strongest predictor"; with interactions, lower-order terms are
    # conditional effects at the reference level (or zero) of the interacting variables
    lead = "Term with the smallest p-value" if n_terms > 1 else "Tested term"
    # B3-MAN-02: from the model's term structure, never from a ':' in a label (splines::ns, level '09:00'); v1.5 (A07):
    # without a verified structure no interaction claim is made either way
    cond = (" " + INTERACTION_NOTE if structure.has_interaction else "") if structure.verified else \
        " " + UNVERIFIED_STRUCTURE_NOTE
    return f"{lead}: {term} — {sig} ({_p(p, alpha)}; {effect}).{cond} {_limitation(result)}"


LINEAR_KINDS = ("lm", "lm_robust")
MAX_TERMS = 6


def linear_summary(result: AnalysisResult, coef: Table, structure: model_terms.Terms | None = None) -> str:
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
    if structure is None:
        structure = model_terms.of_result(result, None, [str(r["term"]) for r in rows])
    # v1.5 (A07, F140-OD-01): which rows are basis / transformed columns comes from the fit's verified design columns
    # (model_terms.coefficient_columns), never from the label's text; without them no per-unit reading is stated
    roles = coefficient_roles(result, [str(r[c.index("term")]) for r in coef.rows])
    basis: list[str] = []
    for lab, (col, names) in (roles or {}).items():
        for p, nm in zip(col.parts, names):
            if p.role in (model_terms.ROLE_BASIS, model_terms.ROLE_TRANSFORMED) and nm not in basis:
                basis.append(nm)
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
        col = (roles or {}).get(str(r["term"]), (None, []))[0]
        if col is not None and any(p.role in (model_terms.ROLE_BASIS, model_terms.ROLE_TRANSFORMED) for p in col.parts):
            way = "a basis / transformed-column coefficient, not an effect per unit of the predictor"   # B3-MAN-02
        parts.append(f"{r['term']}: {fmt_number(b)} ({lvl} CI {fmt_number(lo)} to {fmt_number(hi)}; {way})")
    if parts:
        s.append("Predictors, each adjusted for the others (in model order, not ranked by p-value): "
                 + "; ".join(parts) + ".")
    if len(rows) > MAX_TERMS:
        s.append(f"{len(rows) - MAX_TERMS} further term(s) are in the '{coef.name}' table.")
    if roles is not None and any(col.role == model_terms.ROLE_INTERACTION for col, _n in roles.values()):
        s.append(INTERACTION_NOTE)
    elif roles is None and not structure.verified:
        s.append(UNVERIFIED_STRUCTURE_NOTE)
    elif roles is None and structure.has_interaction:
        s.append(INTERACTION_NOTE)
    if roles is None:
        s.append("How each coefficient is read (per unit of a predictor, a level against its reference level, a basis or "
                 "transformed column) could not be verified from the design stored with this result; see the table. "
                 "Limitations: associations in the analysed data, not causal effects; an interval that includes 0 is "
                 "not evidence of no effect; check the diagnostics.")
    else:
        s.append("Coefficients are in the outcome's units per unit of the predictor (a factor level: the difference "
                 "from the reference level)" + (
                     "; the exceptions are the coefficients of " + ", ".join(basis) + ": they belong to transformed or "
                     "basis columns of a predictor (e.g. spline or polynomial terms) and are not effects per unit of "
                     "that predictor, whose relationship with the outcome is described by predictions and slopes"
                     if basis else "") + ". Limitations: associations in the analysed data, not causal effects; an "
                 "interval that includes 0 is not evidence of no effect; check the diagnostics.")
    lim = _limitation(result)
    if not lim.startswith("This is an association"):
        s.append(lim)
    return " ".join(s)


def coefficient_roles(result: AnalysisResult, labels: list[str]) -> dict[str, tuple[Any, list[str]]] | None:
    """v1.5 (A07): {row label: (verified design column, displayed component names)} of one coefficient block, or None
    when the fit's design metadata is missing or does not reproduce R's design columns (model_terms)."""
    cols, _why = model_terms.coefficient_columns(result, labels)
    if cols is None:
        return None
    aliases = model_terms.result_aliases(result)
    return {lab: (col, model_terms.display_parts(lab, col, aliases)) for lab, col in zip(labels, cols)
            if col.term is not None}


def tables_tsv(result: AnalysisResult) -> str:
    """All result tables as tab-separated text (pastes into Word or Excel as tables). Every cell goes through the
    shared spreadsheet-safe writer (EXT-A3-02 / OWNER-DQ-01): one line per row, one column per cell, exact numbers,
    formula-looking text protected (AUD11-05 / AUD14-03)."""
    from ..export.safe_text import tsv_text

    from .effect_table import group_tables

    from .sem.stored_notices import result_text

    out = [tsv_text([[result_text(result)]]), ""] if result_text(result) else []        # v1.7.1
    for t in list(result.tables) + group_tables(result):   # EXT-A5-04: the observed group descriptives too
        rows = [[t.name], ([""] if t.row_names else []) + [str(c) for c in t.columns]]
        for i, r in enumerate(t.rows):
            rows.append(([t.row_names[i] if i < len(t.row_names) else ""] if t.row_names else []) + list(r))
        if t.notes:
            rows.append([t.notes])
        out.append(tsv_text(rows))
        out.append("")
    return "\n".join(out)


# ---- F140-OD-02: display-time correction notice for STORED interpretations ------------------------------------------
HISTORICAL_PER_UNIT = "per unit of the predictor"
_EXCEPTIONS = "the exceptions are the coefficients of"


def _stored_structure(result: AnalysisResult, labels: list[str]) -> model_terms.Terms:
    """The term structure the CURRENT interpretation would use for this stored result: a mixed model's fitted term
    labels (recorded as values.effective_spec.fixed), else the structure stored with the result, else the displayed
    coefficient labels (the same order as brief / mixed.run)."""
    eff = result.values.get("effective_spec")
    fixed = [x for x in (eff.get("fixed") or []) if isinstance(x, str)] if isinstance(eff, dict) and \
        isinstance(eff.get("fixed"), list) else []
    return model_terms.of_result(result, fixed or None, labels)


def historical_interpretation_notice(result: AnalysisResult) -> str:
    """F140-OD-02 (owner decision 2026-12-11; defect B3-MAN-02): a display-time correction notice for a STORED
    interpretation whose wording its own model contradicts. Through 1.4.0-beta.3 the interpretation (brief /
    linear_summary) said "The model contains interactions" when any coefficient label contained ':' (the namespace
    operator in splines::ns, a factor level such as 10:00) and called every linear-model coefficient an effect "per
    unit of the predictor", spline / polynomial basis columns included. Text written by the corrected code never has
    either inconsistency, so only historical records are flagged. The stored record is never modified; '' when the
    stored text is consistent (or the structure cannot tell: a ':' level label read from labels counts as an
    interaction, so it is never flagged)."""
    try:
        return _historical_interpretation_notice(result)
    except Exception:   # noqa: BLE001 - display only: a damaged stored record gets no notice (as before), never a crash
        return ""


def _historical_interpretation_notice(result: AnalysisResult) -> str:
    text = str(result.values.get("interpretation") or "")
    if not text:
        return ""
    t = _table(result, COEF_TABLES)
    labels = [str(r[t.columns.index("term")]) for r in t.rows] if t is not None and "term" in t.columns else []
    labels = [x for x in labels if x != "(Intercept)"]
    found: list[str] = []
    structure = _stored_structure(result, labels)
    if "The model contains interactions" in text:
        if structure.terms and structure.verified and not structure.has_interaction:
            found.append("It says the model contains interactions and calls the main-effect coefficients conditional "
                         "effects, but this model has no interaction term (term structure: " + structure.source
                         + "): each coefficient is adjusted for the other terms, not conditional on an interaction.")
    # FAUD-01: exactly as the writer (linear_summary): basis rows exist only when the model's own term structure has a
    # transformed term - a predictor whose display NAME looks like a call ('height(cm)') is an ordinary column
    # v1.5 (A07): the basis / transformed columns from the verified design columns (never from the label's text)
    all_labels = [str(r[t.columns.index("term")]) for r in t.rows] if t is not None and "term" in t.columns else []
    roles = coefficient_roles(result, all_labels) if all_labels else None
    basis: list[str] = []
    for col, names in (roles or {}).values():
        for p, nm in zip(col.parts, names):
            if p.role in (model_terms.ROLE_BASIS, model_terms.ROLE_TRANSFORMED) and nm not in basis:
                basis.append(nm)
    if basis and HISTORICAL_PER_UNIT in text and _EXCEPTIONS not in text:
        found.append("It describes the coefficients as effects per unit of the predictor, but the coefficients of "
                     + ", ".join(basis) + " belong to basis / transformed columns (e.g. spline or polynomial terms) "
                     "and are not effects per unit of that predictor; its relationship with the outcome is described "
                     "by predictions and slopes.")
    if not found:
        return ""
    return ("Correction notice for this stored result (v1.4.0, B3-MAN-02): its interpretation was written by "
            "StatExplore 1.4.0-beta.3 or earlier and contains wording that this result's own model contradicts. "
            + " ".join(found) + " The tables, numbers and graphs are not affected. The stored record is kept "
            "unchanged; running the analysis again gives the corrected wording.")


def stored_interpretation_notes(result: AnalysisResult) -> list[str]:
    """Every read-time note to show next to a stored interpretation (screen, PDF, Excel, Word): the B3-MAN-01
    Johnson-Neyman disclosure and the F140-OD-02 correction notice. Records are never modified."""
    from .teaching import stale_jn_disclosure

    return [n for n in (stale_jn_disclosure(result), historical_interpretation_notice(result)) if n]
