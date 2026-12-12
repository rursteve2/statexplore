"""W1.02 typed-record adapters for the inherited ordinary analyses (C05-C12, C15-C18, C40-C42).

Each adapter reads the numeric cells of the tables the R worker returned (never formatted text), the request options
and the supplementary values (`values["supplement"]`), and fills the typed record started by
core.typed_result.typed_record: sample, estimand, hypotheses (statistic, distribution / df, raw and adjusted p with
their log tails, multiplicity family), effects (through the W1.06 library, core.effects), descriptives, diagnostics,
fit and predictions. An unexpected table layout is refused (TypedResultError), never guessed; an older layout is read
by its own versioned reader (e.g. one-way ANOVA results computed before Alpha.3 carry no eta^2 / omega^2).

Nonestimable quantities are typed as such with a reason (separated logistic terms, |r| = 1 intervals, a df <= 0 Fisher
interval): never as zero, never with a fabricated p or interval.
"""
from __future__ import annotations

import math
import re
from typing import Any, Callable

from statexplore.core import effects as fx
from statexplore.core import registry as reg
from statexplore.core import typed_math as tm
from statexplore.core.schema import AnalysisResult
from statexplore.core.typed_result import (
    _DIAG_NOTE, TypedResultError, _close, _num, _table,
)

Adapter = Callable[[AnalysisResult, reg.Capability, dict, dict], None]


# --------------------------------------------------------------------------------------------------------- helpers

def _maybe(result: AnalysisResult, name: str) -> list[dict[str, Any]] | None:
    return _table(result, name) if any(t.name == name for t in result.tables) else None


def _prefixed(result: AnalysisResult, prefix: str) -> list[tuple[str, list[dict[str, Any]], str]]:
    out = []
    for t in result.tables:
        if t.name.startswith(prefix):
            if sum(1 for u in result.tables if u.name == t.name) != 1:
                raise TypedResultError(f"{result.kind}: duplicate table {t.name!r}")
            out.append((t.name[len(prefix):], _table(result, t.name), t.notes or ""))
    return out


def _log10(p: float | None, direct: Any = None) -> dict[str, Any]:
    """log10 of a p value: the directly computed log tail when the builder returned one, else log10(p); an
    underflowed p without a direct tail is unavailable (never log10 of a rounded zero)."""
    d = _num(direct, "log10_p") if direct is not None else None
    if d is not None:
        return {"value": d, "status": "ok", "reason": "", "source": "direct log tail"}
    if p is None:
        return {"value": None, "status": "unavailable", "reason": "p not returned", "source": ""}
    if p == 0.0:
        return {"value": None, "status": "unavailable", "reason": "p underflowed to 0; no direct log tail for this "
                "statistic", "source": ""}
    return {"value": tm.log10(p), "status": "ok", "reason": "", "source": "log10(p)"}


def _hyp(key: str, label: str, *, stat_name: str, stat: Any, dist: str, df: Any = None, df2: Any = None,
         rule: str = "", p: Any = None, log10_direct: Any = None, estimate: Any = None, p_adjusted: Any = None,
         family: dict | None = None, ci: dict | None = None, status: str = "ok", reason: str = "",
         p_raw_reported: bool = True) -> dict[str, Any]:
    pv = _num(p, f"{key} p")
    if not p_raw_reported:
        lg = {"value": None, "status": "unavailable", "reason": "the stored table reports the adjusted p only", "source": ""}
    elif status == "degenerate":   # AUD10-04: a degenerate test's p (0 or an artifact of rounding) is not an underflow
        lg = {"value": None, "status": "unavailable", "reason": "degenerate test: the p-value is not meaningful (not an "
              "underflow)", "source": ""}
    else:
        lg = _log10(pv, log10_direct)
    h: dict[str, Any] = {
        "key": key, "label": label, "estimate": _num(estimate, f"{key} estimate"),
        "statistic": {"name": stat_name, "value": _num(stat, f"{key} statistic")},
        "distribution": {"name": dist, "df": _num(df, f"{key} df"), "rule": rule},
        "p_raw": pv if p_raw_reported else None, "log10_p": lg,
        "p_adjusted": _num(p_adjusted, f"{key} p_adjusted"), "family": family, "ci": ci, "status": status,
    }
    if df2 is not None:
        h["distribution"]["df2"] = _num(df2, f"{key} df2")
    if not p_raw_reported:
        h["p_raw_status"] = "not reported: the stored table reports the adjusted p only"
    if status == "degenerate":
        h["p_raw"], h["p_raw_status"] = None, "degenerate test: the reported p is not a valid p-value"
        h["p_reported"] = pv            # the number the table shows (kept for the 0.5 reader and for audit)
    if reason:
        h["reason"] = reason
    return h


def _ci(low: Any, high: Any, conf: float, method: str, adjustment: str = "") -> dict[str, Any]:
    out = {"low": _num(low, "ci_low"), "high": _num(high, "ci_high"), "level": conf, "sides": "two.sided",
           "method": method}
    if adjustment:
        out["adjustment"] = adjustment
    return out


def _sample(result: AnalysisResult, cap: reg.Capability, unit: str = "rows") -> dict[str, Any]:
    return {"n_used": result.n_used, "n_excluded": result.values.get("n_excluded", 0), "policy": cap.sample_policy,
            "unit": unit}


def _estimand(cap: reg.Capability, conf: float, **extra: Any) -> dict[str, Any]:
    return {"quantity": cap.estimand, "orientation": cap.orientation, "null": cap.null_value,
            "alternative": "two.sided", "confidence_level": conf, "interval": cap.interval, **extra}


def _defs(cap: reg.Capability) -> dict[str, fx.EffectDef]:
    return {e.effect_id: e for e in cap.effects}


def _supplement(result: AnalysisResult) -> dict[str, Any]:
    s = result.values.get("supplement")
    return s if isinstance(s, dict) else {}


def _diag(check: str, algorithm: str, stat_name: str, stat: Any, p: Any, df: list | None = None) -> dict[str, Any]:
    return {"check": check, "algorithm": algorithm, "statistic": {"name": stat_name, "value": _num(stat, check)},
            "df": df, "p": _num(p, f"{check} p"), "interpretation": _DIAG_NOTE}


# ------------------------------------------------------------------------------------------- C05-C10 ANOVA family

_ANOVA_COLS = ["effect", "df1", "df2", "MSE", "F", "p", "partial_eta2", "generalized_eta2"]
_SS_LABEL = {"3": "Type III SS, sum-to-zero contrasts", "2": "Type II SS", "1": "Type I (sequential) SS"}


def _pairwise(result: AnalysisResult, cap: reg.Capability, conf: float, adjust: str
              ) -> tuple[list[dict], list[dict], list[dict]]:
    """C10: every 'Pairwise comparisons: <factor>' table -> hypotheses (adjusted p, family), raw-difference effects
    and the family record. The interval adjustment is the one emmeans applied, as stated in the table notes."""
    hyps, effs, fams = [], [], []
    d = _defs(cap)["diff.emm_pairwise"]
    for factor, rows, notes in _prefixed(result, "Pairwise comparisons: "):
        m = re.search(r"Confidence intervals: (.+?)\.?$", notes.strip())
        if m and f"p-values adjusted: {adjust} " in notes:
            ci_adj = m.group(1)
        elif notes.strip() == f"p-values and CIs adjusted: {adjust}.":
            # versions before Alpha.3 (AUD10-02): one combined note; which interval adjustment emmeans actually
            # applied was not recorded (for Holm it applies Bonferroni to intervals), so it is typed as not recorded
            ci_adj = (f"not recorded separately by the version that produced this result (its note: '{notes.strip()}')")
        else:
            raise TypedResultError(f"{result.kind}: pairwise table {factor!r} does not state its adjustments")
        fam = {"id": f"pairwise:{factor}", "method": adjust, "size": len(rows),
               "members": [r.get("contrast") for r in rows], "scope": "all pairs of this factor's levels"}
        for r in rows:
            key = f"pair:{factor}:{r.get('contrast')}"
            ci = _ci(r.get("lower.CL"), r.get("upper.CL"), conf, "emmeans t interval", ci_adj)
            raw = adjust == "none"
            hyps.append(_hyp(key, f"{factor}: {r.get('contrast')} (earlier minus later level)", stat_name="t",
                             stat=r.get("t.ratio"), dist="t", df=r.get("df"), estimate=r.get("estimate"),
                             p=r.get("p.value") if raw else None, p_adjusted=r.get("p.value"), family=dict(fam), ci=ci,
                             rule="emmeans contrast on the fitted model", p_raw_reported=raw))
            effs.append(fx.typed_effect(d, r.get("estimate"), r.get("lower.CL"), r.get("upper.CL"), level=conf,
                                        method_label=ci_adj, hypothesis=key))
        fams.append(fam)
    return hyps, effs, fams


def _emm_descriptives(result: AnalysisResult) -> dict[str, Any]:
    out = {}
    for label, rows, notes in _prefixed(result, "Estimated marginal means: "):
        out[label] = {"rows": [{k: (v if isinstance(v, str) else _num(v, k)) for k, v in r.items()} for r in rows],
                      "notes": notes}
    return out


def _anova_terms(result: AnalysisResult, cap: reg.Capability, rows: list[dict], label: str, conf: float,
                 corrections: dict[str, dict] | None = None,
                 within_terms: set[str] | None = None) -> tuple[list[dict], list[dict]]:
    d = _defs(cap)
    hyps, effs = [], []
    for r in rows:
        term = r.get("effect")
        if not isinstance(term, str) or not term:
            raise TypedResultError(f"{result.kind}: ANOVA term without a name")
        key = f"term:{term}"
        mse, F = _num(r.get("MSE"), "MSE"), _num(r.get("F"), "F")
        if mse is None or mse <= 0 or F is None:   # AUD10-01: never type an F / p without a positive error term
            raise TypedResultError(f"{result.kind}: term {term!r} has no positive error mean square / finite F: the test "
                                   "is not estimable")
        corr = (corrections or {}).get(term)
        h = _hyp(key, f"{term}: {label}", stat_name="F", stat=r.get("F"), dist="F", df=r.get("df1"),
                 df2=r.get("df2"), p=r.get("p"), rule=cap.inference)
        h["mse"] = _num(r.get("MSE"), "MSE")
        if corrections is not None:
            if corr == "not stored":
                h["correction"] = ("Greenhouse-Geisser (afex default, df and p corrected); the uncorrected and "
                                   "Huynh-Feldt values were not stored by the version that produced this result")
            elif corr:
                h["correction"] = "Greenhouse-Geisser (df and p corrected)"
            elif term in (within_terms or set()) and _within_df(result, term) > 1:
                # AUD13-01: never "two levels" for a term with more than one df: sphericity was not computable
                h["correction"] = ("none: sphericity could not be computed for this within-subject term; its df and p "
                                   "are UNCORRECTED")
                h["sphericity"] = "not computed"
            else:
                h["correction"] = ("none (between-subject term, or a within factor with two levels: sphericity holds "
                                   "trivially)")
            if term in (within_terms or set()):
                h["within_df"] = _within_df(result, term)
            if corr and corr != "not stored":
                h["corrections"] = corr
        hyps.append(h)
        effs.append(fx.typed_effect(d["var.partial_eta2"], r.get("partial_eta2"), level=conf, hypothesis=key))
        effs.append(fx.typed_effect(d["var.generalized_eta2"], r.get("generalized_eta2"), level=conf, hypothesis=key))
    return hyps, effs


def _anova_between(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    """anova_oneway (C05), anova_factorial (C07), ancova (C08) + their C10 contrasts."""
    conf, adjust = opts.get("conf", 0.95), opts.get("adjust", "holm")
    t = next(t for t in result.tables if t.name == "ANOVA table") if any(
        t.name == "ANOVA table" for t in result.tables) else None
    if t is None or t.columns[:len(_ANOVA_COLS)] != _ANOVA_COLS:
        raise TypedResultError(f"{result.kind}: unexpected ANOVA table layout")
    rows = _table(result, "ANOVA table")
    ss = str(opts.get("ss_type", "3")) if result.kind == "anova_factorial" else "3"
    label = cap.estimand if result.kind != "ancova" else "Type III SS, sum-to-zero contrasts (covariates mean-centred)"
    hyps, effs = _anova_terms(result, cap, rows, label, conf)
    if result.kind == "anova_oneway":
        if len(rows) != 1:
            raise TypedResultError("anova_oneway: expected one ANOVA term")
        r = rows[0]
        if "eta2" in t.columns:       # Alpha.3 layout (version 2): eta^2 / omega^2 from the sums of squares
            d = _defs(cap)
            sse, sst = _num(r.get("SS_effect"), "SS_effect"), _num(r.get("SS_total"), "SS_total")
            eta = _num(r.get("eta2"), "eta2")
            if eta is None or sse is None or not sst or not _close(eta, sse / sst):
                raise TypedResultError("anova_oneway: eta2 is not SS_effect / SS_total")
            sup = _supplement(result)
            lo, hi = sup.get("eta2_ci_low"), sup.get("eta2_ci_high")
            key = f"term:{r.get('effect')}"
            effs.insert(0, fx.typed_effect(d["var.eta2.oneway"], eta, lo, hi, level=conf, hypothesis=key,
                                           method_label=sup.get("eta2_ci_method"),
                                           ci_reason=str(sup.get("eta2_ci_method") or
                                                         "computed before the eta^2 interval was added")))
            effs.insert(1, fx.typed_effect(d["var.omega2.oneway"], r.get("omega2"), level=conf, hypothesis=key))
            rec["effect_version"] = 2
        else:   # results before Alpha.3: afex partial / generalized eta^2 only (effects.HISTORICAL, version 1)
            rec["effect_version"] = 1
            hist = {e: fx.historical_def(e, "anova_oneway", 1) for e in fx.HISTORICAL["anova_oneway", 1]}
            for x in effs:
                if x["effect_id"] in hist:
                    x["definition_version"] = hist[x["effect_id"]].version
    ph, pe, fams = _pairwise(result, cap, conf, adjust)
    diags = []
    for r in _maybe(result, "Levene's test (median-centred, across cells)") or []:
        diags.append(_diag("Levene's test (median-centred) across cells", "car::leveneTest(center = median)", "F",
                           r.get("F"), r.get("p"), [_num(r.get("df1"), "df1"), _num(r.get("df2"), "df2")]))
    for r in _maybe(result, "Homogeneity of regression slopes") or []:
        diags.append(_diag("Homogeneity of regression slopes (all factor x covariate interactions)",
                           "stats::anova(main-effects + covariates vs with factor x covariate terms)", "F",
                           r.get("F"), r.get("p"), [_num(r.get("df1"), "df1"), _num(r.get("df2"), "df2")]))
    extra = {"ss_type": _SS_LABEL[ss]} if result.kind != "ancova" else {
        "covariates": "mean-centred on the analysed rows; adjusted means at the covariate means",
        "emm_weights": opts.get("emm_weights", "equal")}
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf, **extra),
               contrast={"type": "pairwise contrasts of estimated marginal means", "orientation": cap.orientation},
               descriptives=_emm_descriptives(result), hypotheses=hyps + ph, effects=effs + pe, families=fams,
               diagnostics=diags)


# AUD16-02: which implementation produced a stored Mauchly p, read from the result's own table note (a fact of the
# result): from 686c4a6 the p is stats::mauchly.test on the term's orthonormal contrasts; earlier results carry car's
# summary.Anova.mlm p (which differs for terms with 3+ contrasts). W is car's in both.
MAUCHLY_ALGORITHM = {
    "stats_contrasts": "Mauchly W from car (summary.Anova.mlm); p as stats::mauchly.test on the term's orthonormal "
                       "contrasts (Anderson's approximation)",
    "car": "Mauchly W and p from car (summary.Anova.mlm), as computed before 1.4.0-alpha.3 (that p differs from "
           "R's contrast-based mauchly.test for terms with 3+ contrasts)",
}


def mauchly_method(note: str) -> str:
    return "stats_contrasts" if "stats::mauchly.test" in (note or "") else "car"


def _effect_factors(result: AnalysisResult, effect: Any) -> list[str]:
    """The factor names of an ANOVA effect label 'A:B' (B3-MAN-02 class: a display name may itself contain ':')."""
    from statexplore.analysis.model_terms import effect_parts

    v = result.inputs.get("variables") or {}
    return effect_parts(str(effect), [x["name"] for k in ("within", "between") for x in v.get(k, [])
                                      if isinstance(x, dict) and x.get("name")])


def _within_df(result: AnalysisResult, term: str) -> int:
    """Number of within-subject contrasts of a term (product of (levels - 1) over its within factors): sphericity is
    trivial only when it is 1, whatever between factors the term also contains."""
    win = {v["name"] for v in (result.inputs.get("variables") or {}).get("within", [])}
    out = 1
    for f in _effect_factors(result, term):
        if f in win:
            rows = _maybe(result, f"Estimated marginal means: {f}") or []
            out *= max(len(rows) - 1, 1) if rows else 2   # unknown level count: never assume trivial
    return out


def _anova_rm(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    """anova_rm / anova_mixed (C09): GG-corrected terms (primary), uncorrected and HF alongside; participants."""
    conf, adjust = opts.get("conf", 0.95), opts.get("adjust", "holm")
    t = next((t for t in result.tables if t.name == "ANOVA table"), None)
    if t is None or t.columns[:len(_ANOVA_COLS)] != _ANOVA_COLS:
        raise TypedResultError(f"{result.kind}: unexpected ANOVA table layout")
    corr: dict[str, dict] = {}
    within = _maybe(result, "Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt")
    for r in within or []:
        corr[r.get("effect")] = {
            "uncorrected": {"F": _num(r.get("F"), "F"), "df": [_num(r.get("df1"), "df1"), _num(r.get("df2"), "df2")],
                            "p": _num(r.get("p_uncorrected"), "p_uncorrected")},
            "greenhouse_geisser": {"epsilon": _num(r.get("GG_epsilon"), "GG_epsilon"),
                                   "df": [_num(r.get("df1_GG"), "df1_GG"), _num(r.get("df2_GG"), "df2_GG")],
                                   "p": _num(r.get("p_GG"), "p_GG")},
            "huynh_feldt": {"epsilon": _num(r.get("HF_epsilon"), "HF_epsilon"), "p": _num(r.get("p_HF"), "p_HF"),
                            "note": "car's epsilon (Lecoutre-corrected with between factors); can exceed 1, p uses "
                                    "min(epsilon, 1)"}}
    if within is None:   # versions before Alpha.3: only the Mauchly table names the GG-corrected terms
        corr = {r.get("effect"): "not stored" for r in _maybe(result, "Sphericity (Mauchly) and corrections") or []}
        rec["corrections_version"] = 1
    rows = _table(result, "ANOVA table")
    for r in rows:   # the ANOVA table's p of a corrected term must be the GG p of the within table (consistency)
        c = corr.get(r.get("effect"))
        pa, pg = _num(r.get("p"), "p"), c["greenhouse_geisser"]["p"] if c and c != "not stored" else None
        # relative comparison: p values can be tiny (an absolute tolerance passed any two of them: AUD10-05 M26)
        if c and c != "not stored" and (pa is None or pg is None or abs(pa - pg) > 1e-9 * max(abs(pa), abs(pg))):
            raise TypedResultError(f"{result.kind}: ANOVA p of {r.get('effect')} is not the Greenhouse-Geisser p")
    win = {v["name"] for v in (result.inputs.get("variables") or {}).get("within", [])}
    wterms = {r.get("effect") for r in rows if set(_effect_factors(result, r.get("effect"))) & win}
    hyps, effs = _anova_terms(result, cap, rows, "Type III, within-subject error stratum for within terms", conf, corr,
                              wterms)
    ph, pe, fams = _pairwise(result, cap, conf, adjust)
    diags = []
    sph_t = next((t for t in result.tables if t.name == "Sphericity (Mauchly) and corrections"), None)
    method = mauchly_method(sph_t.notes if sph_t else "")
    for r in _maybe(result, "Sphericity (Mauchly) and corrections") or []:
        diags.append(_diag(f"Mauchly sphericity: {r.get('effect')}", MAUCHLY_ALGORITHM[method], "W",
                           r.get("mauchly_W"), r.get("mauchly_p")))
    if sph_t is not None:
        rec["mauchly_method"] = method      # a fact of the result (schema 0.8)
    rec.update(sample=_sample(result, cap, unit="participants"), estimand=_estimand(
        cap, conf, correction="Greenhouse-Geisser primary for within-subject terms with > 2 levels"),
        contrast={"type": "pairwise contrasts of estimated marginal means", "orientation": cap.orientation},
        descriptives=_emm_descriptives(result), hypotheses=hyps + ph, effects=effs + pe, families=fams,
        diagnostics=diags)


def _anova_welch(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    """C06: Welch omnibus F (fractional df preserved), the inherited approximate eta^2 (effectsize), pairwise Welch t
    tests on the original groups with raw / adjusted p and direct log tails, unadjusted per-comparison CIs."""
    conf, adjust = opts.get("conf", 0.95), opts.get("adjust", "holm")
    (w,) = _table(result, "Welch one-way ANOVA")
    d = _defs(cap)
    hyps = [_hyp("omnibus", "all group means equal (Welch, variances not assumed equal)", stat_name="F",
                 stat=w.get("F"), dist="F", df=w.get("df1"), df2=w.get("df2"), p=w.get("p"), rule=cap.inference)]
    effs = []
    for e in _table(result, "Effect size"):
        if e.get("measure") != d["var.eta2.welch_approx"].measure:
            raise TypedResultError(f"anova_welch: undeclared effect {e.get('measure')!r}")
        x = fx.typed_effect(d["var.eta2.welch_approx"], e.get("estimate"), e.get("ci_low"), e.get("ci_high"),
                            level=conf, hypothesis="omnibus", method_label="effectsize::effectsize(oneway.test)")
        if x["ci"].get("high") == 1.0:     # effectsize's default: one-sided interval with the upper bound fixed at 1
            x["ci"]["sides"] = "one-sided (greater): upper bound fixed at 1 by effectsize's default"
        effs.append(x)
    pw = _maybe(result, "Pairwise Welch t-tests")
    if pw is None:   # versions before Alpha.3 (AUD10-02): no pairwise Welch family was computed
        rec["effect_version"] = 1
        fx.historical_def("var.eta2.welch_approx", "anova_welch", 1)
        pw = []
    fam = {"id": "pairwise:welch", "method": adjust, "size": len(pw),
           "members": [f"{r.get('first')} - {r.get('second')}" for r in pw], "scope": "all pairs of the groups"}
    for r in pw:
        key = f"pair:{r.get('first')} - {r.get('second')}"
        ci = _ci(r.get("ci_low"), r.get("ci_high"), conf, "Welch t interval", "unadjusted (per comparison)")
        hyps.append(_hyp(key, f"{r.get('first')} minus {r.get('second')} (Welch t)", stat_name="t", stat=r.get("t"),
                         dist="t", df=r.get("df"), p=r.get("p"), log10_direct=r.get("log10_p"),
                         estimate=r.get("difference"), p_adjusted=r.get("p_adjusted"), family=dict(fam), ci=ci,
                         rule="Welch t on the two original groups (Welch-Satterthwaite df)"))
        effs.append(fx.typed_effect(d["diff.welch_pairwise"], r.get("difference"), r.get("ci_low"), r.get("ci_high"),
                                    level=conf, hypothesis=key, method_label="unadjusted (per comparison)"))
    groups = [{"level": g.get("group"), "n": _num(g.get("n"), "n"), "mean": _num(g.get("mean"), "mean"),
               "sd": _num(g.get("sd"), "sd")} for g in _table(result, "Group descriptives")]
    if sum(g["n"] or 0 for g in groups) != result.n_used:
        raise TypedResultError("anova_welch: group sizes do not add up to n_used")
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf),
               contrast={"type": "pairwise Welch t tests", "orientation": cap.orientation},
               descriptives={"groups": groups}, hypotheses=hyps, effects=effs, families=[fam] if pw else [],
               diagnostics=[])


# ------------------------------------------------------------------------------------------- C11 / C12 regression

def _describe_terms(result: AnalysisResult, rows: list[dict], effs: list[dict], key: Callable[[dict], str],
                    block: Callable[[dict], Any] = lambda r: None) -> None:
    """v1.5 (A07, F140-OD-01): the description texts of every coefficient effect from the VERIFIED role of its design
    column (analysis.model_terms.coefficient_columns; core.effects.term_wording). Rows of several blocks (a multinomial
    model: one block per comparison category) must list the same terms. Descriptions only: numbers, effect ids and
    the record layout are unchanged."""
    try:
        by_label = _term_infos(result, rows, block)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError) as e:   # never costs the record: no claim
        by_label = {str(r.get("term")): {"verified": False, "label": str(r.get("term")),
                                         "reason": f"the stored term structure could not be read ({type(e).__name__})"}
                    for r in rows}
    keymap = {key(r): by_label.get(str(r.get("term"))) for r in rows}
    for e in effs:
        info = keymap.get(e.get("hypothesis"))
        if info is not None and e.get("effect_id") in fx.TERM_EFFECTS:
            e.update(fx.term_wording(e["effect_id"], info))


def _term_infos(result: AnalysisResult, rows: list[dict], block: Callable[[dict], Any]) -> dict[str, dict[str, Any]]:
    from statexplore.analysis import model_terms as MT

    blocks: dict[Any, list[str]] = {}
    for r in rows:
        blocks.setdefault(block(r), []).append(str(r.get("term")))
    seqs = list(blocks.values())
    labels = seqs[0] if seqs else []
    cols, why = (None, "the coefficient blocks list different terms") if any(s != labels for s in seqs) else \
        MT.coefficient_columns(result, labels)
    by_label: dict[str, dict[str, Any]] = {}
    if cols is None:
        info0 = {"verified": False, "reason": why}
        by_label = {lab: {**info0, "label": lab} for lab in labels}
    else:
        disp: dict[str, str] = {}
        aliases = MT.result_aliases(result)
        aligned = [(lab, c, MT.display_parts(lab, c, aliases)) for lab, c in zip(labels, cols)]
        at: dict[str, str] = {}
        for lab, c, dp in aligned:
            for p, d in zip(c.parts, dp):
                disp.setdefault(p.expr, d)
                at.setdefault(p.expr, f"{d} is at its reference level {p.reference}" if p.reference is not None else
                              f"{d} is 0" if p.kind == "numeric" else f"every column of {d} is 0")
        for lab, c, dp in aligned:
            others = [disp.get(v, "") for v in c.conditional_on]
            ok = all(others)
            by_label[lab] = {
                "verified": True, "role": c.role, "label": lab, "source": why,
                "conditional_on": others if ok else (["the interacting variable(s)"] if others else []),
                "conditional_at": [at[v] for v in c.conditional_on] if ok else [],
                "parts": [{"role": p.role, "name": d, "level": p.level, "reference": p.reference, "column": p.column,
                           "columns": p.columns} for p, d in zip(c.parts, dp)]}
    return by_label


def _coefficients(result: AnalysisResult, cap: reg.Capability, table: str, conf: float, df: float | None,
                  std: bool) -> tuple[list[dict], list[dict], dict[str, float | None]]:
    d = _defs(cap)
    hyps, effs, coefs = [], [], {}
    for r in _table(result, table):
        term = r.get("term")
        key = f"coef:{term}"
        coefs[term] = _num(r.get("estimate"), "estimate")
        ci = _ci(r.get("ci_low"), r.get("ci_high"), conf, "t interval on the residual df")
        h = _hyp(key, f"{term}: B = 0", stat_name="t", stat=r.get("t"), dist="t", df=df, p=r.get("p"),
                 estimate=r.get("estimate"), ci=ci, rule="Wald t, residual df")
        h["se"] = _num(r.get("se"), "se")
        hyps.append(h)
        effs.append(fx.typed_effect(d["coef.ols"], r.get("estimate"), r.get("ci_low"), r.get("ci_high"), level=conf,
                                    hypothesis=key))
        if std and term != "(Intercept)":
            effs.append(fx.typed_effect(d["coef.std_beta"], r.get("std_beta"), level=conf, hypothesis=key,
                                        reason="the standardized refit was not available for this term"))
    _describe_terms(result, _table(result, table), effs, lambda r: f"coef:{r.get('term')}")
    return hyps, effs, coefs


def _lm(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    d = _defs(cap)
    (fit,) = _table(result, "Model fit")
    df2 = _num(fit.get("df2"), "df2")
    if _num(fit.get("n"), "n") != result.n_used:
        raise TypedResultError("lm: model n differs from n_used")
    hyps, effs, coefs = _coefficients(result, cap, "Coefficients", conf, df2, std=True)
    hyps.insert(0, _hyp("model", "all slopes = 0 (overall F)", stat_name="F", stat=fit.get("F"), dist="F",
                        df=fit.get("df1"), df2=df2, p=fit.get("p"), rule="overall F of the OLS fit"))
    for r in _table(result, "Term tests (nested model comparison)"):
        h = _hyp(f"term:{r.get('term')}", f"{r.get('term')}: nested F (model with vs without the term)",
                 stat_name="F", stat=r.get("F"), dist="F", df=r.get("df"), df2=df2, p=r.get("p"),
                 rule="drop1 nested F, marginality respected")
        h["delta_R2"] = _num(r.get("delta_R2"), "delta_R2")
        hyps.append(h)
    effs += [fx.typed_effect(d["var.r2"], fit.get("R2"), level=conf, hypothesis="model"),
             fx.typed_effect(d["var.adj_r2"], fit.get("adj_R2"), level=conf, hypothesis="model")]
    diags = [_diag(r.get("check"), "stats / lmtest / car on the fitted lm", "statistic", r.get("statistic"),
                   r.get("p")) for r in _maybe(result, "Diagnostics") or []]
    for r in _maybe(result, "Multicollinearity") or []:
        diags.append(_diag(f"VIF: {r.get('term')}", "car::vif on the main-effects model",
                           "GVIF" if "GVIF" in r else "VIF", r.get("GVIF", r.get("VIF")), None))
    sh, se_ = _conditional_slopes(result, conf)
    hyps += sh
    effs += se_
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf), contrast={
        "type": "regression coefficients", "orientation": cap.orientation, "coding": "treatment (dummy)"},
        descriptives=None, hypotheses=hyps, effects=effs, diagnostics=diags,
        fit={"coefficients": coefs, "residual_df": df2, "sigma": _num(fit.get("sigma"), "sigma"),
             "metrics": {"R2": _num(fit.get("R2"), "R2"), "adj_R2": _num(fit.get("adj_R2"), "adj_R2"),
                         "AIC": {"value": _num(fit.get("AIC"), "AIC"), "applicable": True},
                         "BIC": {"value": _num(fit.get("BIC"), "BIC"), "applicable": True}}},
        predictions=_lm_predictions(result, conf))


def _conditional_slopes(result: AnalysisResult, conf: float) -> tuple[list[dict], list[dict]]:
    """'Conditional slopes of X by M' (emmeans::emtrends): one unadjusted t test per moderator value / level."""
    d = fx.effect("coef.conditional_slope")
    hyps, effs = [], []
    for t in result.tables:
        m = re.fullmatch(r"Conditional slopes of (.+) by (.+)", t.name)
        if not m:
            continue
        rows = _table(result, t.name)
        trend = [c for c in t.columns if c.endswith(".trend")]
        if len(trend) != 1 or t.columns[0] == trend[0]:
            raise TypedResultError(f"lm: unexpected layout of {t.name!r}")
        mod = t.columns[0]
        for r in rows:
            at = r.get(mod)
            key = f"slope:{m.group(1)}|{m.group(2)}={at:.10g}" if isinstance(at, float) else f"slope:{m.group(1)}|{m.group(2)}={at}"
            ci = _ci(r.get("lower.CL"), r.get("upper.CL"), conf, "emmeans t interval", "unadjusted (per moderator value)")
            h = _hyp(key, f"slope of {m.group(1)} at {m.group(2)} = {at}", stat_name="t", stat=r.get("t.ratio"), dist="t",
                     df=r.get("df"), p=r.get("p.value"), estimate=r.get(trend[0]), ci=ci,
                     rule="emmeans::emtrends on the fitted model, unadjusted")
            h["se"] = _num(r.get("SE"), "SE")
            hyps.append(h)
            effs.append(fx.typed_effect(d, r.get(trend[0]), r.get("lower.CL"), r.get("upper.CL"), level=conf,
                                        hypothesis=key, method_label="unadjusted (per moderator value)"))
    return hyps, effs


def _lm_predictions(result: AnalysisResult, conf: float) -> dict[str, Any] | None:
    hit = [t for t in result.tables if t.name.startswith("Predictions: ")]
    if not hit:
        return None
    rows = _table(result, hit[0].name)
    out = []
    for r in rows:
        fit, lo, hi = (_num(r.get(k), k) for k in ("fit", "ci_low", "ci_high"))
        plo, phi = _num(r.get("pi_low"), "pi_low"), _num(r.get("pi_high"), "pi_high")
        if None in (fit, lo, hi, plo, phi) or not (plo <= lo <= fit <= hi <= phi):
            raise TypedResultError("lm: prediction row whose intervals are not nested around the fit")
        point = {k: v for k, v in r.items() if k not in ("fit", "se_fit", "ci_low", "ci_high", "pi_low", "pi_high",
                                                          "extrapolation", "pi_status", "pi_review")}
        pi = {"low": plo, "high": phi, "level": conf,
              "type": "prediction interval for one new observation (Gaussian, homoskedastic, independent errors)"}
        # AUD10-07: the screens of the same fit, per point. Schema 0.10 (EXT-A5-03): the keys are always present; None
        # for a result computed before the screens existed (no pi_status column), never an invented status
        pi["status"] = str(r.get("pi_status")) if "pi_status" in r else None
        pi["review"] = str(r.get("pi_review") or "") if "pi_status" in r else None
        out.append({"at": point, "fit": fit, "se_fit": _num(r.get("se_fit"), "se_fit"),
                    "mean_ci": {"low": lo, "high": hi, "level": conf, "type": "confidence interval of the mean response"},
                    "prediction_interval": pi, "extrapolation": bool(r.get("extrapolation"))})
    return {"grid": hit[0].name, "scale": "response (outcome units)", "rows": out}


def _lm_hierarchical(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    d = _defs(cap)
    steps = _table(result, "Hierarchical steps")
    hyps, effs = [], []
    prev = 0.0
    for r in steps:
        k = f"step:{int(_num(r.get('model'), 'model'))}"
        r2, dr2 = _num(r.get("R2"), "R2"), _num(r.get("delta_R2"), "delta_R2")
        if r2 is None or dr2 is None or not _close(dr2, r2 - prev) and abs(dr2 - (r2 - prev)) > 1e-12:
            raise TypedResultError("lm_hierarchical: delta_R2 is not R2 minus the previous step's R2")
        prev = r2
        h = _hyp(k, f"step {k[5:]} adds: {r.get('added')} (F-change vs the previous step)", stat_name="F",
                 stat=r.get("F_change"), dist="F", df=r.get("df1"), df2=r.get("df2"), p=r.get("p_change"),
                 log10_direct=r.get("log10_p_change"), rule=cap.inference)
        h["R2"], h["adj_R2"] = r2, _num(r.get("adj_R2"), "adj_R2")
        hyps.append(h)
        effs += [fx.typed_effect(d["var.delta_r2"], dr2, level=conf, hypothesis=k),
                 fx.typed_effect(d["var.partial_r2_step"], r.get("partial_R2"), level=conf, hypothesis=k,
                                 reason="computed before the partial R2 column was added"),
                 fx.typed_effect(d["f2.incremental"], r.get("f2"), level=conf, hypothesis=k)]
    ch, ce, coefs = _coefficients(result, cap, "Coefficients (final model)", conf, _num(steps[-1].get("df2"), "df2"),
                                  std=False)
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf), contrast={
        "type": "nested steps", "orientation": cap.orientation}, descriptives=None, hypotheses=hyps + ch,
        effects=effs + ce, diagnostics=[], fit={"coefficients": coefs, "residual_df": _num(steps[-1].get("df2"), "df2")})


# ------------------------------------------------------------------------------------------- C15-C18 correlations

_COR_TABLE = {"pearson": "Pearson correlation", "spearman": "Spearman correlation", "kendall": "Kendall tau-b correlation"}


def _cor_pair(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf, method = opts.get("conf", 0.95), opts.get("method", "pearson")
    (r,) = _table(result, _COR_TABLE[method])
    if _num(r.get("n"), "n") != result.n_used:
        raise TypedResultError("cor_pair: n differs from n_used")
    (d,) = cap.effects
    pm = r.get("p_method")
    stat_name = {"pearson": "t", "spearman": "S"}.get(method) or ("T" if pm and "exact" in str(pm) else "z")
    rv = _num(r.get("r"), "r")
    perfect = rv is not None and abs(rv) >= 1 - 1e-12
    ci_reason = ("|r| = 1: the Fisher z transform is infinite, no interval" if perfect else
                 "no interval returned for this result")
    h = _hyp("association", f"H0: no association ({cap.estimand})", stat_name=stat_name, stat=r.get("statistic"),
             dist="t" if method == "pearson" else str(pm or "unknown"), df=r.get("df"), p=r.get("p"),
             estimate=rv, rule=cap.inference, ci=_ci(r.get("ci_low"), r.get("ci_high"), conf, cap.interval),
             status="degenerate" if perfect else "ok",
             reason="perfect correlation: the test is degenerate" if perfect else "")
    h["p_method"] = pm
    rec.update(sample=_sample(result, cap, unit="complete pairs"), estimand=_estimand(cap, conf),
               contrast={"type": "association", "orientation": cap.orientation}, descriptives=None, hypotheses=[h],
               effects=[fx.typed_effect(d, rv, r.get("ci_low"), r.get("ci_high"), level=conf, hypothesis="association",
                                        ci_reason=ci_reason)], diagnostics=[])


def _cor_partial(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    (r,) = _table(result, "Partial correlation")
    n, k = _num(r.get("n"), "n"), _num(r.get("controls"), "controls")
    if n != result.n_used:
        raise TypedResultError("cor_partial: n differs from n_used")
    (d,) = cap.effects
    rv = _num(r.get("r_partial"), "r_partial")
    df = _num(r.get("df"), "df") if "df" in r else None
    if df is not None and df != n - 2 - k:
        raise TypedResultError("cor_partial: df is not n - 2 - k")
    if abs(rv or 0) >= 1 - 1e-12:
        why = "|r| = 1: the Fisher z transform is infinite, no interval"
    elif n - 3 - k <= 0:
        why = "n - 3 - k <= 0: no Fisher z standard error"
    else:
        why = "no interval returned for this result"
    h = _hyp("association", "H0: partial correlation = 0 (controls held fixed)", stat_name="t",
             stat=r.get("statistic"), dist="t", df=df, p=r.get("p"), estimate=rv, rule=cap.inference,
             ci=_ci(r.get("ci_low"), r.get("ci_high"), conf, cap.interval))
    if df is None:
        h["distribution"]["df_status"] = "not stored by this version (results before W1.02); ppcor uses n - 2 - k"
    rec.update(sample=_sample(result, cap, unit="complete rows"), estimand=_estimand(cap, conf, controls=k),
               contrast={"type": "association", "orientation": cap.orientation}, descriptives=None, hypotheses=[h],
               effects=[fx.typed_effect(d, rv, r.get("ci_low"), r.get("ci_high"), level=conf, hypothesis="association",
                                        ci_reason=why)], diagnostics=[])


# ------------------------------------------------------------------------------------------- C40-C42 logit family

def _ratio_rows(result: AnalysisResult, d: fx.EffectDef, rows: list[dict], conf: float, *, est: str, lo: str,
                hi: str, key: Callable[[dict], str], label: Callable[[dict], str], method_label: str,
                nonestimable: set[str] = frozenset(), block: Callable[[dict], Any] = lambda r: None
                ) -> tuple[list[dict], list[dict]]:
    hyps, effs = [], []
    for r in rows:
        k = key(r)
        if r.get("term") in nonestimable:
            why = ("separation: the maximum-likelihood estimate of this coefficient is infinite (detectseparation); "
                   "its estimate, test and interval are not estimable")
            hyps.append(_hyp(k, label(r), stat_name="z", stat=None, dist="normal", status="nonestimable", reason=why))
            if r.get("term") != "(Intercept)":
                effs.append(fx.typed_effect(d, None, level=conf, hypothesis=k, reason=why))
            continue
        h = _hyp(k, label(r), stat_name="z", stat=r.get("z"), dist="normal", p=r.get("p"), estimate=r.get("B"),
                 rule="Wald z", ci=None)
        h["se"] = _num(r.get("se"), "se")
        hyps.append(h)
        if r.get("term") == "(Intercept)":
            continue                  # an intercept is a baseline log odds, not a ratio effect
        effs.append(fx.typed_effect(d, r.get(est), r.get(lo), r.get(hi), level=conf, hypothesis=k,
                                    method_label=method_label))
    _describe_terms(result, rows, effs, key, block)
    return hyps, effs


def _logistic(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    d = _defs(cap)
    sup = _supplement(result)
    notes = next(t.notes for t in result.tables if t.name == "Coefficients") or ""
    m = re.search(r"OR CIs: (.+?)\.$", notes.strip())
    method = sup.get("or_ci_method") or (m.group(1) if m else None)
    if not method:
        raise TypedResultError("logistic: the odds-ratio interval method is not stated")
    sep = sup.get("separated") or []
    sep = {sep} if isinstance(sep, str) else set(sep)
    rows = _table(result, "Coefficients")
    hyps, effs = _ratio_rows(result, d["ratio.or.logistic"], rows, conf, est="odds_ratio", lo="or_ci_low",
                             hi="or_ci_high", key=lambda r: f"coef:{r.get('term')}",
                             label=lambda r: f"{r.get('term')}: B = 0 (OR = 1)", method_label=method,
                             nonestimable=sep)
    (fit,) = _table(result, "Model fit")
    if _num(fit.get("n"), "n") != result.n_used:
        raise TypedResultError("logistic: model n differs from n_used")
    hyps.insert(0, _hyp("model", "all slopes = 0 (likelihood ratio vs intercept-only)", stat_name="LR chi2",
                        stat=fit.get("LR_chi2"), dist="chi-square", df=fit.get("df"), p=fit.get("p"),
                        rule="likelihood ratio, same rows"))
    for r in _table(result, "Term tests (likelihood-ratio)"):
        hyps.append(_hyp(f"term:{r.get('term')}", f"{r.get('term')}: likelihood-ratio test", stat_name="LR chi2",
                         stat=r.get("LR_chi2"), dist="chi-square", df=r.get("df"), p=r.get("p"),
                         rule="drop1 likelihood ratio, marginality respected"))
    effs += [fx.typed_effect(d["pseudo_r2.mcfadden"], fit.get("McFadden_R2"), level=conf, hypothesis="model"),
             fx.typed_effect(d["pseudo_r2.tjur"], fit.get("Tjur_R2"), level=conf, hypothesis="model")]
    preds = _maybe(result, "Predicted probabilities")
    pr = None
    if preds is not None:
        pr = {"grid": "Predicted probabilities", "scale": "probability of the modelled event",
              "interval": "Wald on the logit scale, endpoints back-transformed",
              "rows": [{"at": {k: v for k, v in r.items() if k not in ("probability", "ci_low", "ci_high")},
                        "probability": _num(r.get("probability"), "probability"),
                        "low": _num(r.get("ci_low"), "ci_low"), "high": _num(r.get("ci_high"), "ci_high")}
                       for r in preds]}
        for x in pr["rows"]:
            if None in (x["probability"], x["low"], x["high"]) or not (0 <= x["low"] <= x["probability"] <= x["high"] <= 1):
                raise TypedResultError("logistic: predicted probability outside its interval or [0, 1]")
    names = {k: [v["name"] for v in vs] for k, vs in (result.inputs.get("variables") or {}).items()}
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf), contrast={
        "type": "binary outcome", "outcome": names.get("dependent", [None])[0], "event": sup.get("event"),
        "reference": sup.get("reference"), "orientation": cap.orientation}, descriptives={
        "events": _num(fit.get("events"), "events"), "non_events": _num(fit.get("non_events"), "non_events")},
        hypotheses=hyps, effects=effs, diagnostics=[], predictions=pr,
        fit={"converged": bool(fit.get("converged")), "separation": bool(fit.get("separation")),
             "separated_terms": sorted(sep), "or_ci_method": method,
             "metrics": {"AIC": {"value": _num(fit.get("AIC"), "AIC"), "applicable": True},
                         "BIC": {"value": _num(fit.get("BIC"), "BIC"), "applicable": True},
                         "residual_deviance": _num(fit.get("residual_deviance"), "residual_deviance")}})


def _category_probabilities(result: AnalysisResult) -> dict[str, Any] | None:
    """C41 / C42: the predicted category probabilities must sum to 1 at every grid point (fail closed)."""
    t = next((t for t in result.tables if t.name == "Predicted category probabilities"), None)
    if t is None:
        return None
    rows = _table(result, t.name)
    cats = [c[2:] for c in t.columns if c.startswith("P_")]
    out = []
    for r in rows:
        ps = [_num(r.get(f"P_{c}"), f"P_{c}") for c in cats]
        if any(p is None or not 0 <= p <= 1 for p in ps) or abs(sum(ps) - 1) > 1e-9:
            raise TypedResultError(f"{result.kind}: predicted category probabilities do not sum to 1")
        out.append({"at": {k: v for k, v in r.items() if not k.startswith("P_")}, "probabilities": dict(zip(cats, ps))})
    return {"grid": t.name, "categories": cats, "scale": "probability", "rows": out, "notes": t.notes}


def _ordinal(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    d = _defs(cap)
    rows = _table(result, "Coefficients (cumulative logit)")
    hyps, effs = _ratio_rows(result, d["ratio.cumulative_or"], rows, conf, est="odds_ratio", lo="or_ci_low",
                             hi="or_ci_high", key=lambda r: f"coef:{r.get('term')}",
                             label=lambda r: f"{r.get('term')}: B = 0 (cumulative OR = 1)", method_label="Wald")
    th = [{"cut": r.get("cut"), "estimate": _num(r.get("estimate"), "threshold"), "se": _num(r.get("se"), "se")}
          for r in _table(result, "Thresholds (cut-points)")]
    ests = [x["estimate"] for x in th]
    if any(b is None or a is None or b <= a for a, b in zip(ests, ests[1:])):
        raise TypedResultError("ordinal_reg: thresholds are not strictly increasing")
    (fit,) = _table(result, "Model fit")
    hyps.insert(0, _hyp("model", "all slopes = 0 (likelihood ratio vs thresholds-only)", stat_name="LR chi2",
                        stat=fit.get("LR_chi2"), dist="chi-square", df=fit.get("df"), p=None if "p" not in fit else
                        fit.get("p"), rule="likelihood ratio, same rows"))
    for r in _table(result, "Term tests (likelihood-ratio)"):
        hyps.append(_hyp(f"term:{r.get('term')}", f"{r.get('term')}: likelihood-ratio test", stat_name="LR chi2",
                         stat=r.get("LR_chi2"), dist="chi-square", df=r.get("df"), p=r.get("p"),
                         rule="drop1 likelihood ratio"))
    effs.append(fx.typed_effect(d["pseudo_r2.mcfadden"], fit.get("McFadden_R2"), level=conf, hypothesis="model"))
    diags = []
    for r in _maybe(result, "Proportional-odds check (category-specific effects; ordinal::nominal_test)") or []:
        x = _diag(f"Proportional odds: {r.get('term')}", "ordinal::clm with nominal = ~term, likelihood ratio",
                  "LR chi2", r.get("LR_chi2") if "LR_chi2" in r else None, r.get("p"))
        x["status"], x["reason"] = r.get("status"), r.get("reason")
        diags.append(x)
    rec.update(sample=_sample(result, cap), estimand=_estimand(
        cap, conf, model="logit P(Y <= j) = theta_j - x'B"), contrast={
        "type": "ordered outcome", "orientation": cap.orientation, "thresholds": th}, descriptives=None,
        hypotheses=hyps, effects=effs, diagnostics=diags, predictions=_category_probabilities(result),
        fit={"converged": bool(fit.get("converged")), "categories": _num(fit.get("categories"), "categories"),
             "metrics": {"logLik": _num(fit.get("logLik"), "logLik"),
                         "AIC": {"value": _num(fit.get("AIC"), "AIC"), "applicable": True},
                         "BIC": {"value": _num(fit.get("BIC"), "BIC"), "applicable": True}}})


def _multinom(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    d = _defs(cap)
    rows = _table(result, "Coefficients (baseline-category logits)")
    refs = {r.get("reference_category") for r in rows}
    if len(refs) != 1:
        raise TypedResultError("multinom_reg: more than one reference category")
    (ref,) = refs
    hyps, effs = _ratio_rows(result, d["ratio.rrr.multinomial"], rows, conf, est="RRR", lo="ci_low", hi="ci_high",
                             key=lambda r: f"coef:{r.get('comparison_category')}:{r.get('term')}",
                             label=lambda r: f"{r.get('comparison_category')} vs {ref}, {r.get('term')}: B = 0",
                             method_label="Wald (Hessian)", block=lambda r: r.get("comparison_category"))
    (fit,) = _table(result, "Model fit")
    hyps.insert(0, _hyp("model", "all slopes = 0 (likelihood ratio vs intercept-only)", stat_name="LR chi2",
                        stat=fit.get("LR_chi2"), dist="chi-square", df=fit.get("df"), p=fit.get("p"),
                        rule="likelihood ratio, same rows"))
    for r in _maybe(result, "Term tests (likelihood-ratio, Type II)") or []:
        hyps.append(_hyp(f"term:{r.get('term')}", f"{r.get('term')}: Type II likelihood-ratio test (all categories)",
                         stat_name="LR chi2", stat=r.get("LR_chi2"), dist="chi-square", df=r.get("df"), p=r.get("p"),
                         rule="car::Anova type II"))
    effs.append(fx.typed_effect(d["pseudo_r2.mcfadden"], fit.get("McFadden_R2"), level=conf, hypothesis="model"))
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf), contrast={
        "type": "unordered outcome", "reference_category": ref, "orientation": cap.orientation}, descriptives=None,
        hypotheses=hyps, effects=effs, diagnostics=[], predictions=_category_probabilities(result),
        fit={"converged": bool(fit.get("converged")), "categories": _num(fit.get("categories"), "categories"),
             "metrics": {"logLik": _num(fit.get("logLik"), "logLik"),
                         "AIC": {"value": _num(fit.get("AIC"), "AIC"), "applicable": True},
                         "BIC": {"value": _num(fit.get("BIC"), "BIC"), "applicable": True}}})


# ------------------------------------------------------------------------------------------- cor_matrix, likert

def _cor_matrix(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    adjust, method = opts.get("adjust", "holm"), opts.get("method", "pearson")
    (d,) = cap.effects
    rows = _table(result, "Correlation matrix (pairs)")
    fam = {"id": "pairs", "method": adjust, "size": len(rows),
           "members": [f"{r.get('variable_1')} ~ {r.get('variable_2')}" for r in rows], "scope": "all pairs"}
    hyps, effs = [], []
    for r in rows:
        key = f"pair:{r.get('variable_1')} ~ {r.get('variable_2')}"
        rv, n = _num(r.get("r"), "r"), _num(r.get("n"), "n")
        perfect = rv is not None and abs(rv) >= 1 - 1e-12
        h = _hyp(key, f"H0: no association ({r.get('variable_1')}, {r.get('variable_2')})", stat_name="t", stat=None,
                 dist="t", df=None if n is None else n - 2, p=r.get("p_raw"), estimate=rv, p_adjusted=r.get("p_adjusted"),
                 family=dict(fam), rule="psych::corr.test t on n_pair - 2 df", status="degenerate" if perfect else "ok")
        h["n"] = n
        hyps.append(h)
        why = ("|r| = 1: the Fisher z transform is infinite, no interval" if perfect else
               "n_pair <= 3: no Fisher z standard error" if (n or 0) <= 3 else "no interval returned for this pair")
        lo, hi = (None, None) if perfect else (r.get("ci_low"), r.get("ci_high"))
        effs.append(fx.typed_effect(d, rv, lo, hi, level=0.95, hypothesis=key, ci_reason=why))
    rec.update(sample={**_sample(result, cap, unit="pairwise complete rows"), "per_pair_n": True},
               estimand=_estimand(cap, 0.95), contrast={"type": "association", "orientation": cap.orientation},
               descriptives=None, hypotheses=hyps, effects=effs, families=[fam], diagnostics=[])


def _likert(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    gauss, ordl = cap.effects
    rows = _table(result, "Gaussian vs ordinal: estimated relationships")
    hyps, effs = [], []
    why = "not reported by the comparison table (see the separate linear / ordinal analyses for intervals)"
    for r in rows:
        term = r.get("term")
        hyps.append(_hyp(f"gaussian:{term}", f"{term}: Gaussian B = 0 (mean code change)", stat_name="t", stat=None,
                         dist="t", p=r.get("gaussian_p"), estimate=r.get("gaussian_B"), rule="Wald t, stats::lm"))
        hyps.append(_hyp(f"ordinal:{term}", f"{term}: cumulative log odds = 0", stat_name="z", stat=None, dist="normal",
                         p=r.get("ordinal_p"), estimate=r.get("ordinal_log_odds"), rule="Wald z, ordinal::clm"))
        effs.append(fx.typed_effect(gauss, r.get("gaussian_B"), level=conf, hypothesis=f"gaussian:{term}", ci_reason=why))
        x = fx.typed_effect(ordl, r.get("ordinal_OR"), level=conf, hypothesis=f"ordinal:{term}", ci_reason=why)
        if not _close(x["estimate"], math.exp(_num(r.get("ordinal_log_odds"), "ordinal_log_odds"))):
            raise TypedResultError("likert_sensitivity: ordinal_OR is not exp(ordinal_log_odds)")
        effs.append(x)
    agree = [{"term": r.get("term"), "same_direction": r.get("same_direction"),
              "same_significance": r.get("same_significance")} for r in rows]
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf), contrast={
        "type": "two fits of one outcome", "orientation": cap.orientation}, descriptives={"agreement": agree},
        hypotheses=hyps, effects=effs, diagnostics=[])


# ------------------------------------------------------------------------------- W1.03 / W1.05 effect-bearing kinds

_RANK_TABLE = {"wilcoxon_one_sample": "Wilcoxon signed-rank test", "wilcoxon_paired": "Wilcoxon signed-rank test",
               "mann_whitney": "Mann-Whitney U test", "kruskal_wallis": "Kruskal-Wallis test", "friedman": "Friedman test",
               "gof_chisq": "Chi-square goodness-of-fit test", "prop_two": "Two-proportion test"}
_STAT = {"wilcoxon_one_sample": "V", "wilcoxon_paired": "V", "mann_whitney": "U", "kruskal_wallis": "H",
         "friedman": "Q", "gof_chisq": "chi_square", "prop_two": "chi_square"}
_INLINE_EFFECT = {"kruskal_wallis": ("epsilon_squared", "rank.epsilon2_kw"), "friedman": ("kendalls_W", "rank.kendall_w"),
                  "gof_chisq": ("cohens_w", "assoc.cohen_w")}
_PROP_EFFECT = {"Risk difference": "diff.risk_difference", "Risk ratio": "ratio.risk_ratio",
                "Odds ratio": "ratio.odds_ratio.woolf"}


def _w103(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    """W1.03 tests that carry an effect: the main test (statistic, distribution / exact method, p with its direct log
    tail) and the effect records of the library. Intervals not established stay unavailable with their reason."""
    k = result.kind
    conf = opts.get("conf", 0.95)
    (r,) = _table(result, _RANK_TABLE[k])
    stat = _STAT[k]
    exact = isinstance(r.get("method"), str) and "exact" in r["method"]
    name = stat if exact or k in ("kruskal_wallis", "friedman", "gof_chisq", "prop_two") else "z"
    h = _hyp("test", cap.estimand, stat_name=name, stat=r.get(stat) if name == stat else r.get("z"),
             dist=str(r.get("method") or ("chi-square" if "df" in r else "")), df=r.get("df"), p=r.get("p"),
             log10_direct=r.get("log10_p"), rule=cap.inference)
    h["alternative"] = r.get("alternative", "two.sided")
    defs = _defs(cap)
    effs = []
    if k in _INLINE_EFFECT:
        col, eid = _INLINE_EFFECT[k]
        effs.append(fx.typed_effect(defs[eid], r.get(col), level=conf, hypothesis="test"))
    elif k == "prop_two":
        for e in _table(result, "Effect measures (unadjusted)"):
            eid = _PROP_EFFECT.get(e.get("measure"))
            if eid is None:
                raise TypedResultError(f"prop_two: undeclared effect {e.get('measure')!r}")
            status = str(e.get("status") or "")
            effs.append(fx.typed_effect(defs[eid], e.get("estimate"), e.get("ci_low"), e.get("ci_high"), level=conf,
                                        hypothesis="test", method_label=e.get("ci_method"),
                                        reason=status.removeprefix("unavailable: "), ci_reason=status or "not returned"))
    else:
        by = {e.measure: e for e in cap.effects}
        for e in _table(result, "Effect size"):
            dd = by.get(e.get("measure"))
            if dd is None:
                raise TypedResultError(f"{k}: undeclared effect {e.get('measure')!r}")
            effs.append(fx.typed_effect(dd, e.get("estimate"), level=conf, hypothesis="test",
                                        reason="not estimable for this result"))
        if sorted(x["measure"] for x in effs) != sorted(by):
            raise TypedResultError(f"{k}: effect table does not match the declared effects")
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf), contrast={
        "type": "test", "orientation": cap.orientation}, descriptives=None, hypotheses=[h], effects=effs, diagnostics=[])


def _glm(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    (d,) = cap.effects
    (fit,) = _table(result, "Model fit")
    from statexplore.analysis.glm import FAMILIES, ratio_column

    _label, family, infer, _ll = FAMILIES[result.kind]
    # ATA-X14-F01: the exp(B) column depends on the request (exposure offset or not); named by the builder's own rule
    # and required to be the table's only ratio column -- never a missing column read as "no estimate"
    ratio = ratio_column(family, bool((result.inputs.get("variables") or {}).get("exposure")))
    cols = set(next((t.columns for t in result.tables if t.name == "Coefficients"), ()))
    present = {"rate_ratio", "count_ratio", "mean_ratio"} & cols
    if present != {ratio} or infer not in cols:
        raise TypedResultError(f"{result.kind}: unexpected Coefficients layout (ratio column(s) {sorted(present)}, "
                               f"statistic column {infer!r} {'present' if infer in cols else 'missing'}); this request "
                               f"needs {ratio!r}")
    t_dist = infer == "t"
    df = _num(fit.get("df_residual"), "df_residual") if t_dist else None
    hyps, effs, coefs = [], [], {}
    for r in _table(result, "Coefficients"):
        key = f"coef:{r.get('term')}"
        coefs[r.get("term")] = _num(r.get("B"), "B")
        h = _hyp(key, f"{r.get('term')}: B = 0 (ratio = 1)", stat_name=infer,
                 stat=r.get(infer), dist="t" if t_dist else "normal", df=df, p=r.get("p"),
                 log10_direct=r.get("log10_p"), estimate=r.get("B"),
                 ci=_ci(r.get("ci_low"), r.get("ci_high"), conf, "Wald, log scale"), rule=cap.inference)
        h["se"] = _num(r.get("se"), "se")
        hyps.append(h)
        if r.get("term") != "(Intercept)":
            x = fx.typed_effect(d, r.get(ratio), r.get("ratio_ci_low"), r.get("ratio_ci_high"), level=conf,
                                hypothesis=key, method_label="Wald, log scale")
            tci = (x.get("ci") or {}).get("transformed") or {}
            low, log_low = tci.get("low"), _num(r.get("ci_low"), "ci_low")
            if low is None or log_low is None or not _close(low, log_low):
                raise TypedResultError(f"{result.kind}: ratio interval is not exp of the log-scale interval")
            effs.append(x)
    _describe_terms(result, _table(result, "Coefficients"), effs, lambda r: f"coef:{r.get('term')}")
    for name in ("Term tests (likelihood-ratio)", "Term tests (deviance F)"):
        for r in _maybe(result, name) or []:
            lr = "LR_chi2" in r
            hyps.append(_hyp(f"term:{r.get('term')}", f"{r.get('term')}: nested {'LRT' if lr else 'deviance F'}",
                             stat_name="LR chi2" if lr else "F", stat=r.get("LR_chi2" if lr else "F"),
                             dist="chi-square" if lr else "F", df=r.get("df" if lr else "df1"),
                             df2=None if lr else r.get("df2"), p=r.get("p"), log10_direct=r.get("log10_p"),
                             rule=name, status="ok" if r.get("status") in (None, "ok") else "nonestimable",
                             reason="" if r.get("status") in (None, "ok") else str(r.get("status"))))
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf), contrast={
        "type": "regression coefficients (log link)", "orientation": cap.orientation}, descriptives=None,
        hypotheses=hyps, effects=effs, diagnostics=[],
        fit={"coefficients": coefs, "converged": bool(fit.get("converged")),
             "dispersion": _num(fit.get("inference_dispersion"), "inference_dispersion"),
             "pearson_over_df": _num(fit.get("pearson_over_df"), "pearson_over_df")})


# ---------------------------------------------------- remaining W1.03 kinds (C19, C21, C25, C26, C28-C29, C35-C39)

_NO_EFFECT = {
    "binom_exact": "the A annex defines no effect for C21: the estimand is the proportion itself (hypothesis estimate, "
                   "Clopper-Pearson interval)",
    "prop_one": "the A annex defines no effect for C19: the estimand is the proportion itself (hypothesis estimate, "
                "Wilson interval)",
    "cochran_q": "the A annex defines no effect for C26 (Q, df, p and the condition proportions only)",
    "ks_two_sample": "the A annex defines no effect for C35: D is the test statistic, not a location effect",
    "dunn": "the A annex defines no effect for C36 (mean-rank contrasts with raw and adjusted p)",
    "equivalence_tost": "the A annex defines no standardized effect for C38: the raw-unit difference and its "
                        "(1 - 2 alpha) interval are the hypothesis estimate",
    "noninferiority": "the A annex defines no standardized effect for C39: the raw-unit difference and its one-sided "
                      "bound are the hypothesis estimate",
}


def _family(rows: list[dict], adjust: str, label: Callable[[dict], str], scope: str) -> dict[str, Any]:
    return {"id": "pairs", "method": adjust, "size": len(rows), "members": [label(r) for r in rows], "scope": scope}


def _w103_rest(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    k = result.kind
    conf = opts.get("conf", 0.95)
    alt = opts.get("alternative", "two.sided")
    if k == "noninferiority":   # AUD13-05: the one-sided side follows the stated beneficial direction
        alt = {"higher_better": "greater", "lower_better": "less"}[opts.get("direction")]
    defs = _defs(cap)
    hyps, effs, fams = [], [], []
    if k in ("sign_one_sample", "sign_paired"):
        (r,) = _table(result, "Sign test")
        ci = {**_ci(r.get("ci_low"), r.get("ci_high"), conf, "Clopper-Pearson exact"), "sides": alt}
        h = _hyp("test", "P(difference > 0 | difference != 0) = 0.5", stat_name="positive signs", stat=r.get("positive"),
                 dist=str(r.get("method")), p=r.get("p"), log10_direct=r.get("log10_p"), estimate=r.get("prop_positive"),
                 ci=ci, rule=cap.inference)
        h["counts"] = {c: _num(r.get(c), c) for c in ("n", "zeros", "positive", "negative", "nonzero")}
        hyps.append(h)
        effs.append(fx.typed_effect(defs["prob.positive_sign"], r.get("prop_positive"), r.get("ci_low"), r.get("ci_high"),
                                    level=conf, sides=alt, hypothesis="test",
                                    reason="no nonzero difference: the sign probability is undefined"))
    elif k in ("binom_exact", "prop_one"):
        (r,) = _table(result, "Exact binomial test" if k == "binom_exact" else "One-proportion score test")
        ci = {**_ci(r.get("ci_low"), r.get("ci_high"), conf, str(r.get("ci_method"))), "sides": alt}
        hyps.append(_hyp("test", f"P(event) = {r.get('p0')}", stat_name="events" if k == "binom_exact" else "chi-square",
                         stat=r.get("events") if k == "binom_exact" else r.get("chi_square"),
                         dist="exact binomial" if k == "binom_exact" else str(r.get("test_method")), df=r.get("df"),
                         p=r.get("p"), log10_direct=r.get("log10_p"), estimate=r.get("proportion"), ci=ci,
                         rule=cap.inference))
    elif k == "mcnemar":
        (r,) = _table(result, "McNemar test")
        st = str(r.get("status") or "ok")
        hyps.append(_hyp("test", "P(event, first) = P(event, second)", stat_name="statistic", stat=r.get("statistic"),
                         dist=str(r.get("method")), df=r.get("df"), p=r.get("p"), log10_direct=r.get("log10_p"),
                         rule=cap.inference, status="ok" if st == "ok" else "nonestimable",
                         reason="" if st == "ok" else st))
        by = {"Paired risk difference": "diff.paired_risk_difference", "Matched odds ratio": "ratio.matched_or"}
        for e in _table(result, "Paired effect measures"):
            eid = by.get(e.get("measure"))
            if eid is None:
                raise TypedResultError(f"mcnemar: undeclared effect {e.get('measure')!r}")
            est = e.get("estimate")
            stt = str(e.get("status") or "ok")
            if eid == "ratio.matched_or" and stt == "ok" and est == 0:
                # AUD13-04: b = 0 puts the matched odds ratio at its boundary 0 (log scale -infinity): typed not
                # estimable with the reason, mirroring c = 0 (infinite)
                est, stt = None, "b = 0: the matched odds ratio is 0, on the boundary (its log is -infinite)"
            effs.append(fx.typed_effect(defs[eid], est if stt == "ok" else None, level=conf, hypothesis="test",
                                        reason=stt))
    elif k == "cochran_q":
        (r,) = _table(result, "Cochran's Q test")
        st = str(r.get("status") or "ok")
        hyps.append(_hyp("test", "equal event proportions across the conditions", stat_name="Q", stat=r.get("Q"),
                         dist="chi-square", df=r.get("df"), p=r.get("p"), log10_direct=r.get("log10_p"),
                         rule=cap.inference, status="ok" if st == "ok" else "nonestimable",
                         reason="" if st == "ok" else st))
        pw = next((t.name for t in result.tables if t.name.startswith("Pairwise McNemar")), None)
        if pw:
            rows = _table(result, pw)
            # AUD13-09: the family is the TESTED pairs (the adjustment ran over them only)
            fam = _family([x for x in rows if x.get("status") == "tested"], opts.get("adjust", "holm"),
                          lambda x: f"{x.get('first')} - {x.get('second')}", "tested pairs of conditions (exact McNemar)")
            fams.append(fam)
            for x in rows:
                tested = x.get("status") == "tested"
                hyps.append(_hyp(f"pair:{x.get('first')} - {x.get('second')}", f"{x.get('first')} vs {x.get('second')}",
                                 stat_name="b", stat=x.get("b"), dist="exact binomial on discordant pairs",
                                 p=x.get("p"), log10_direct=x.get("log10_p"), estimate=x.get("difference"),
                                 p_adjusted=x.get("p_adjusted"), family=dict(fam) if tested else None,
                                 rule="exact McNemar",
                                 status="ok" if tested else "nonestimable", reason="" if tested else str(x.get("status"))))
    elif k == "ks_two_sample":
        (r,) = _table(result, "Two-sample Kolmogorov-Smirnov test")
        h = _hyp("test", cap.estimand, stat_name="D", stat=r.get("D"), dist=str(r.get("method")), p=r.get("p"),
                 log10_direct=r.get("log10_p"), rule=cap.inference)
        h["ties"] = r.get("ties")
        hyps.append(h)
    elif k == "dunn":
        rows = _table(result, "Dunn pairwise comparisons")
        fam = _family(rows, opts.get("adjust", "holm"), lambda x: f"{x.get('group_1')} - {x.get('group_2')}",
                      "all pairs of groups (pooled ranks)")
        fams.append(fam)
        for x in rows:
            h = _hyp(f"pair:{x.get('group_1')} - {x.get('group_2')}", "mean-rank difference = 0", stat_name="z",
                     stat=x.get("z"), dist="normal", p=x.get("p"), log10_direct=x.get("log10_p"),
                     p_adjusted=x.get("p_adjusted"), family=dict(fam), rule=cap.inference,
                     estimate=(_num(x.get("mean_rank_1"), "mean_rank_1") or 0) - (_num(x.get("mean_rank_2"), "m") or 0))
            h["log10_p_adjusted"] = _num(x.get("log10_p_adjusted"), "log10_p_adjusted")
            hyps.append(h)
        for r in _maybe(result, "Kruskal-Wallis test") or []:
            hyps.insert(0, _hyp("omnibus", "identical distributions (Kruskal-Wallis)", stat_name="H", stat=r.get("H"),
                                dist="chi-square", df=r.get("df"), p=r.get("p"), log10_direct=r.get("log10_p")))
    elif k == "pairwise_wilcoxon":
        rows = _table(result, "Pairwise Wilcoxon tests")
        paired = "earlier" in (rows[0] if rows else {})
        a, b = ("earlier", "later") if paired else ("group_1", "group_2")
        tested_rows = [x for x in rows if not (x.get("p") is None and "untested" in str(x.get("method")))]
        fam = _family(tested_rows, opts.get("adjust", "holm"), lambda x: f"{x.get(a)} - {x.get(b)}",
                      "tested complete-block pairs of conditions" if paired else "all pairs of groups (re-ranked per pair)")
        fams.append(fam)
        d = defs["rank.matched_rank_biserial" if paired else "rank.rank_biserial"]
        for x in rows:
            key = f"pair:{x.get(a)} - {x.get(b)}"
            exact = "exact" in str(x.get("method"))
            stat = ("V" if paired else "U") if exact else "z"
            untested = x.get("p") is None and "untested" in str(x.get("method"))
            h = _hyp(key, f"{x.get(a)} vs {x.get(b)}", stat_name=stat, stat=x.get(stat if exact else "z"),
                     dist=str(x.get("method")), p=x.get("p"), log10_direct=x.get("log10_p"),
                     p_adjusted=x.get("p_adjusted"), family=None if untested else dict(fam), rule=cap.inference,
                     status="nonestimable" if untested else "ok", reason=str(x.get("method")) if untested else "")
            h["log10_p_adjusted"] = _num(x.get("log10_p_adjusted"), "log10_p_adjusted")
            hyps.append(h)
            effs.append(fx.typed_effect(d, x.get("rank_biserial"), level=conf, hypothesis=key,
                                        reason="every difference is 0: no rank-biserial"))
    elif k == "equivalence_tost":
        (r,) = _table(result, "Equivalence test (TOST, raw-unit margins)")
        ci = {**_ci(r.get("ci_low"), r.get("ci_high"), _num(r.get("ci_level"), "ci_level"),
                    "t interval at 1 - 2 alpha (TOST convention)")}
        for side in ("lower", "upper"):
            hyps.append(_hyp(f"tost:{side}", f"one-sided test against the {side} margin", stat_name="t",
                             stat=r.get(f"t_{side}"), dist="t", df=r.get("df"), p=r.get(f"p_{side}"),
                             log10_direct=r.get(f"log10_p_{side}"), estimate=r.get("estimate"), ci=ci,
                             rule=cap.inference))
        h = _hyp("tost", "equivalence: both one-sided tests reject (p_TOST = max)", stat_name="max p", stat=r.get("p_tost"),
                 dist="t", df=r.get("df"), p=r.get("p_tost"), log10_direct=r.get("log10_p_tost"),
                 estimate=r.get("estimate"), ci=ci, rule=cap.inference)
        h["margins"] = [_num(r.get("lower_margin"), "lower"), _num(r.get("upper_margin"), "upper")]
        h["decision"] = {"equivalent": r.get("equivalent"), "text": r.get("decision"), "alpha": _num(r.get("alpha"), "a")}
        hyps.append(h)
    elif k == "noninferiority":
        (r,) = _table(result, "Noninferiority test (raw-unit margin)")
        h = _hyp("ni", str(r.get("null_hypothesis")), stat_name="t", stat=r.get("t"), dist="t", df=r.get("df"),
                 p=r.get("p"), log10_direct=r.get("log10_p"), estimate=r.get("estimate"), rule=cap.inference,
                 ci={"low": _num(r.get("ci_low"), "ci_low"), "high": _num(r.get("ci_high"), "ci_high"),
                     "level": _num(r.get("ci_level"), "ci_level"), "sides": "two.sided (descriptive only)",
                     "method": "t interval at 1 - 2 alpha"})
        h["margin"] = _num(r.get("margin"), "margin")
        h["decision"] = {"noninferior": r.get("noninferior"), "text": r.get("decision"),
                         "bound": _num(r.get("decision_bound"), "decision_bound"), "side": r.get("bound_side")}
        hyps.append(h)
    else:
        raise TypedResultError(f"{k}: no adapter")
    if not cap.effects:
        rec["effects_defined"] = _NO_EFFECT[k]
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf if "conf" in opts else 0.95, alternative=alt),
               contrast={"type": "test", "orientation": cap.orientation}, descriptives=None, hypotheses=hyps,
               effects=effs, families=fams, diagnostics=[])


# ------------------------------------------------------------------------- W1.04 robust (C13) and bootstrap (C14)

_NO_EFFECT_W104 = {
    "lm_robust": "the A annex defines no standardized effect for C13: the OLS coefficients and level contrasts (raw units, "
                 "robust covariance) are the hypothesis estimates",
    "boot": "the A annex defines no standardized effect for C14: the bootstrapped mean / mean difference and its intervals "
            "are the estimate",
}


def _lm_robust(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    """C13: OLS coefficients with the requested HC covariance (t on the residual df), the robust covariance matrix and
    the unadjusted robust level contrasts. The covariance type is read from the request and must be the one the tables
    were computed with (table names and the Model fit column), never assumed."""
    conf = opts.get("conf", 0.95)
    hc = opts.get("hc_type", "HC3")
    (fit,) = _table(result, "Model fit")
    if fit.get("covariance") != hc:
        raise TypedResultError(f"lm_robust: tables computed with {fit.get('covariance')!r}, request says {hc!r}")
    if _num(fit.get("n"), "n") != result.n_used:
        raise TypedResultError("lm_robust: model n differs from n_used")
    dfr = _num(fit.get("df_residual"), "df_residual")
    method = f"Wald t interval, {hc} covariance, residual df"
    hyps, coefs = [], {}
    for r in _table(result, f"Coefficients ({hc} robust)"):
        term = r.get("term")
        if _num(r.get("df"), "df") != dfr:
            raise TypedResultError(f"lm_robust: df of {term!r} is not the residual df")
        coefs[term] = _num(r.get("estimate"), "estimate")
        h = _hyp(f"coef:{term}", f"{term}: B = 0", stat_name="t", stat=r.get("t"), dist="t", df=dfr, p=r.get("p"),
                 log10_direct=r.get("log10_p"), estimate=r.get("estimate"),
                 ci=_ci(r.get("ci_low"), r.get("ci_high"), conf, method), rule=cap.inference)
        h["se"] = _num(r.get("robust_se"), "robust_se")
        h["classical_se"] = _num(r.get("classical_se"), "classical_se")
        hyps.append(h)
    cov: dict[str, dict[str, float | None]] = {}
    for r in _table(result, f"Robust covariance ({hc})"):
        cov.setdefault(str(r.get("row")), {})[str(r.get("col"))] = _num(r.get("covariance"), "covariance")
    if sorted(cov) != sorted(coefs) or any(sorted(v) != sorted(coefs) for v in cov.values()):
        raise TypedResultError("lm_robust: the covariance matrix does not cover exactly the coefficients")
    for term, h in zip(coefs, (x for x in hyps if x["key"].startswith("coef:"))):
        v = cov[term][term]
        if v is None or h["se"] is None or not _close(math.sqrt(v), h["se"]):
            raise TypedResultError(f"lm_robust: robust SE of {term!r} is not the root of its covariance diagonal")
    contrasts = _maybe(result, "Robust pairwise level contrasts") or []
    for r in contrasts:
        if _num(r.get("df"), "df") != dfr:
            raise TypedResultError("lm_robust: contrast df is not the residual df")
        h = _hyp(f"contrast:{r.get('factor')}:{r.get('contrast')}", f"{r.get('factor')}: {r.get('contrast')} = 0",
                 stat_name="t", stat=r.get("t"), dist="t", df=dfr, p=r.get("p"), log10_direct=r.get("log10_p"),
                 estimate=r.get("estimate"), ci=_ci(r.get("ci_low"), r.get("ci_high"), conf, method, "unadjusted"),
                 rule=cap.inference + "; contrast a'b with SE sqrt(a'Va), unadjusted for multiplicity")
        h["se"] = _num(r.get("robust_se"), "robust_se")
        hyps.append(h)
    rec["effects_defined"] = _NO_EFFECT_W104["lm_robust"]
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf, covariance=hc), contrast={
        "type": "regression coefficients and level contrasts", "orientation": cap.orientation,
        "coding": "treatment (dummy)"}, descriptives=None, hypotheses=hyps, effects=[], diagnostics=[],
        fit={"coefficients": coefs, "residual_df": dfr, "rank": _num(fit.get("rank"), "rank"),
             "sigma": _num(fit.get("sigma"), "sigma"), "rss": _num(fit.get("rss"), "rss"),
             "max_leverage": _num(fit.get("max_leverage"), "max_leverage"),
             "metrics": {"R2": _num(fit.get("R2"), "R2"), "adj_R2": _num(fit.get("adj_R2"), "adj_R2")},
             "covariance": {"type": hc, "matrix": cov}})


_BOOT_ESTIMATE = {"boot_mean": "mean", "boot_paired": "mean", "boot_two_group": "difference"}


def _boot(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    """C14: the observed estimate with its percentile / basic / BCa intervals (an unavailable interval keeps its stated
    reason), the declared resampling protocol (draws, seed, RNG, unit) and the BCa parameters. Consistency with the
    stored draws and the sample table is required; there is no hypothesis test (hypotheses empty by design)."""
    k = result.kind
    conf = opts.get("conf", 0.95)
    rows = _table(result, "Bootstrap confidence intervals")
    (st,) = _table(result, "Bootstrap settings")
    sample = _table(result, "Sample")
    draws = result.values.get("bootstrap_draws")
    if [r.get("interval") for r in rows] != ["percentile", "basic", "BCa"]:
        raise TypedResultError(f"{k}: unexpected interval rows {[r.get('interval') for r in rows]}")
    est = _num(rows[0].get("estimate"), "estimate")
    if any(_num(r.get("estimate"), "estimate") != est for r in rows):
        raise TypedResultError(f"{k}: the interval rows disagree on the estimate")
    if k == "boot_two_group":
        if len(sample) != 2 or not _close(est, _num(sample[0].get("mean"), "mean") - _num(sample[1].get("mean"), "mean")):
            raise TypedResultError(f"{k}: the estimate is not the difference of the two group means")
        n = sum(_num(r.get("n"), "n") for r in sample)
    else:
        if len(sample) != 1 or not _close(est, _num(sample[0].get("mean"), "mean")):
            raise TypedResultError(f"{k}: the estimate is not the sample mean")
        n = _num(sample[0].get("n"), "n")
    if n != result.n_used:
        raise TypedResultError(f"{k}: sample n differs from n_used")
    requested, ok, failed = (_num(st.get(c), c) for c in ("draws_requested", "draws_successful", "draws_failed"))
    if not isinstance(draws, list) or len(draws) != ok or failed != 0 or ok != requested \
            or requested != opts.get("boot_draws", 5000) or _num(st.get("seed"), "seed") != opts.get("seed", 1):
        raise TypedResultError(f"{k}: the stored draws / settings do not match the request")
    intervals = []
    for r in rows:
        status = str(r.get("status") or "")
        # AUD22-03: an "ok" interval needs BOTH limits, an unavailable one neither
        limits = (r.get("ci_low") is not None, r.get("ci_high") is not None)
        if status not in ("ok", "unavailable") or limits != ((True, True) if status == "ok" else (False, False)):
            raise TypedResultError(f"{k}: interval {r.get('interval')!r} has status {status!r}")
        intervals.append({"method": r.get("interval"), "low": _num(r.get("ci_low"), "ci_low"),
                          "high": _num(r.get("ci_high"), "ci_high"), "level": conf, "sides": "two.sided",
                          "status": status, "reason": str(r.get("reason") or "")})
    bca = _maybe(result, "BCa parameters")
    if (bca is not None) != (intervals[2]["status"] == "ok"):
        raise TypedResultError(f"{k}: BCa parameters and the BCa interval disagree")
    rec["effects_defined"] = _NO_EFFECT_W104["boot"]
    rec.update(sample=_sample(result, cap, unit=str(st.get("unit"))), estimand=_estimand(cap, conf),
               contrast={"type": "estimate", "orientation": cap.orientation}, descriptives=None, hypotheses=[],
               effects=[], diagnostics=[],
               estimate={"key": _BOOT_ESTIMATE[k], "value": est, "intervals": intervals},
               bootstrap={"draws_requested": requested, "draws_successful": ok, "draws_failed": failed,
                          "draws_stored": len(draws), "seed": _num(st.get("seed"), "seed"), "rng": st.get("rng"),
                          "unit": st.get("unit"), "bootstrap_mean": _num(st.get("bootstrap_mean"), "bootstrap_mean"),
                          "bootstrap_se": _num(st.get("bootstrap_se"), "bootstrap_se"),
                          "bias": _num(st.get("bias"), "bias"),
                          "bca": None if bca is None else {c: _num(bca[0].get(c), c) for c in (
                              "z0", "acceleration", "adjusted_level_low", "adjusted_level_high")}})


# ------------------------------------------------------------------- A-02: C23 / C24 / C27 (retained legacy, typed)
# Beta.2: read-only adapters over the UNCHANGED inherited association tables (Rev4 Milestone A section 2.2). The feature
# status stays retained_legacy; nothing is recomputed.

# The exact Fisher test-row labels of assoc_table (analysis/builders.py). BETA2-AUD-03: identified by the whole label,
# never by a substring - the beta.2 2 x 2 label itself contains "Monte Carlo" ("... the Monte Carlo option does not
# apply"), so a substring test gave every fresh record a false "earlier version" note.
# The seed is pasted by R as a double (builders: paste0(..., <seed>, ...)): R prints it fixed or in scientific notation,
# whichever is shorter (ties fixed), e.g. 7, 10000, 1e+05, 1234567, 1.5e+07, 1e+09. BETA2-RA-01: exactly that rendering.
_FISHER_MC_LABEL = re.compile(r"Fisher's exact test \(Monte Carlo p, 100,000 tables, seed "
                              r"([0-9]+|[1-9](?:\.[0-9]*[1-9])?e\+[0-9]{2,})\)")                     # v1.1 to beta.2


def _r_seed_text(n: int) -> str:
    """R's paste0() of the double n (an integer seed 1..1e9; default scipen = 0, 15 significant digits)."""
    fixed = str(n)
    mant, exp = f"{n:.14e}".split("e")
    mant = mant.rstrip("0").rstrip(".")
    sci = f"{mant}e{exp[0]}{int(exp[1:]):02d}"
    return fixed if len(fixed) <= len(sci) else sci


def _fisher_mc_label(label: str) -> bool:
    """The historical / r x c Monte Carlo label, with the seed exactly as R renders an integer seed."""
    m = _FISHER_MC_LABEL.fullmatch(label)
    if not m:
        return False
    v = float(m.group(1))
    return v == int(v) and 1 <= v <= 1e9 and _r_seed_text(int(v)) == m.group(1)
_FISHER_MC_2X2_EXACT = ("Fisher's exact test (exact p: a 2 x 2 table is never simulated; the Monte Carlo option "
                        "does not apply)")          # beta.2 (B2-STAT-D01): fisher_mc on a 2 x 2 table
_FISHER_EXACT = "Fisher's exact test"


def _observed(result: AnalysisResult) -> tuple[list[str], list[str], list[list[float]]]:
    t = next((t for t in result.tables if t.name == "Contingency table (observed counts)"), None)
    if t is None or not t.row_names or t.row_names[-1] != "Total" or t.columns[-1] != "Total":
        raise TypedResultError(f"{result.kind}: unexpected contingency table layout")
    cells = [[_num(v, "count") for v in r[:-1]] for r in t.rows[:-1]]
    return list(t.row_names[:-1]), list(t.columns[:-1]), cells


# C23 (Beta.3, Rev4 Milestone A L77): the adjusted standardized Pearson residuals of assoc_table (analysis/builders.py
# ADJ_RESID_TABLE), typed from the stored table (schema 0.11). A result computed before they existed has no such table:
# its record says so explicitly and nothing is recomputed into it.
ADJ_RESID_TABLE = "Adjusted standardized residuals (Pearson)"
ADJ_RESID_NOT_RECORDED = ("not recorded in this historical result (computed before StatExplore 1.4.0-beta.3); not "
                          "recomputed")
ADJ_RESID_UNDEFINED = "undefined: zero expected count or a margin equal to n (shown as missing, never 0)"


def _adjusted_residuals(result: AnalysisResult, rows: list[str], cols: list[str],
                        cells: list[list[float]]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "quantity": "adjusted standardized Pearson residual",
        "formula": "(O - E) / sqrt(E (1 - row_i / n) (1 - col_j / n))",
        "native_call": "stats::chisq.test(correct = FALSE)$stdres",
        "distinct_from": "ordinary Pearson residual (O - E) / sqrt(E): not reported",
        "continuity_correction": "not applicable (the residuals do not depend on it)",
        "rows": rows, "columns": cols}
    hits = [t for t in result.tables if t.name == ADJ_RESID_TABLE]
    if not hits:
        return {**out, "status": "not_recorded", "values": None, "unavailable": [], "reason": ADJ_RESID_NOT_RECORDED}
    if len(hits) != 1:
        raise TypedResultError(f"assoc_table: expected one table {ADJ_RESID_TABLE!r}, found {len(hits)}")
    t = hits[0]
    if list(t.row_names) != rows or list(t.columns) != cols or len(t.rows) != len(rows) \
            or any(len(r) != len(cols) for r in t.rows):
        raise TypedResultError("assoc_table: the residual table's rows / columns are not those of the contingency table")
    vals = [[_num(v, "adjusted standardized residual") for v in r] for r in t.rows]
    n = sum(sum(r) for r in cells)
    rs, cs = [sum(r) for r in cells], [sum(c) for c in zip(*cells)]
    unavailable = []
    for i, ri in enumerate(rs):
        for j, cj in enumerate(cs):
            e = ri * cj / n if n else 0.0
            v = e * (1 - ri / n) * (1 - cj / n) if n else 0.0
            if not v > 0:
                if vals[i][j] is not None:
                    raise TypedResultError("assoc_table: a residual is stored for a cell where it is undefined")
                unavailable.append({"row": rows[i], "column": cols[j], "reason": ADJ_RESID_UNDEFINED})
                continue
            f = (cells[i][j] - e) / math.sqrt(v)
            if vals[i][j] is None or abs(vals[i][j] - f) > 1e-9 * max(1.0, abs(f)):
                raise TypedResultError("assoc_table: a stored adjusted standardized residual does not match its "
                                       "contingency table")
    return {**out, "status": "recorded", "values": vals, "unavailable": unavailable, "reason": None}


def _assoc_table(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    test = opts.get("test", "chisq")
    rows, cols, cells = _observed(result)
    n = sum(sum(r) for r in cells)
    if n != result.n_used:
        raise TypedResultError("assoc_table: table total differs from n_used")
    residuals = _adjusted_residuals(result, rows, cols, cells)
    is2 = len(rows) == 2 and len(cols) == 2
    hyps = []
    tests = _table(result, "Test of independence")
    want = 2 if test in ("fisher", "fisher_mc") else 1
    if len(tests) != want:
        raise TypedResultError(f"assoc_table: expected {want} test row(s) for test = {test!r}, found {len(tests)}")
    for r in tests:
        label = str(r.get("test") or "")
        if label.startswith("Fisher"):
            simulated = test == "fisher_mc" and not is2
            mc2 = test == "fisher_mc" and is2
            note = ""
            if _fisher_mc_label(label):
                ok = simulated or mc2
                if mc2:         # beta.1 and earlier (B2-STAT-D01): the exact 2 x 2 p labelled Monte Carlo
                    note = ("computed by an earlier version that labelled this exact 2 x 2 p 'Monte Carlo': R does not "
                            "simulate 2 x 2 tables, so the p is exact")
            else:
                ok = not simulated and (label == _FISHER_EXACT or (mc2 and label == _FISHER_MC_2X2_EXACT))
            if not ok:
                raise TypedResultError(f"assoc_table: Fisher label {label!r} contradicts the request")
            h = _hyp("fisher", "H0: independence (Fisher, conditional on the margins)", stat_name="none", stat=None,
                     dist=("Monte Carlo (100,000 simulated tables, seed %d)" % int(opts.get("seed", 1))) if simulated
                     else "Fisher exact (hypergeometric, probability ordering)", p=r.get("p"), rule=cap.inference)
            h.update(method="monte_carlo" if simulated else "exact", table_label=label,
                     replicates=100000 if simulated else None, seed=int(opts.get("seed", 1)) if simulated else None)
            if note:
                h["notes"] = [note]
        else:
            yates = "Yates" in label
            if yates != (test == "chisq_yates" and is2):
                raise TypedResultError(f"assoc_table: chi-square label {label!r} contradicts the request")
            df = _num(r.get("df"), "df")
            if df != (len(rows) - 1) * (len(cols) - 1):
                raise TypedResultError("assoc_table: chi-square df is not (r - 1)(c - 1)")
            h = _hyp("chisq", "H0: independence (" + ("Yates-corrected" if yates else "Pearson") + " chi-square)",
                     stat_name="X2", stat=r.get("statistic"), dist="chi-square", df=df, p=r.get("p"),
                     rule="Yates continuity correction (user-selected)" if yates else "Pearson, no correction")
            h.update(method="yates" if yates else "pearson", table_label=label)
        h["alternative"] = "two.sided"
        hyps.append(h)
    by = {"Cramer's V": "assoc.cramer_v", "Phi coefficient": "assoc.phi"}
    defs = _defs(cap)
    effs = []
    for e in _table(result, "Association measures"):
        eid = by.get(e.get("measure"))
        if eid is None:
            raise TypedResultError(f"assoc_table: undeclared measure {e.get('measure')!r}")
        effs.append(fx.typed_effect(defs[eid], e.get("estimate"), level=conf, hypothesis="independence",
                                    reason="not estimable for this table"))
    if sorted(x["effect_id"] for x in effs) != sorted(["assoc.cramer_v"] + (["assoc.phi"] if is2 else [])):
        raise TypedResultError("assoc_table: association measures do not match the table dimensions")
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf), contrast={
        "type": "association", "orientation": cap.orientation, "rows": rows, "columns": cols},
        descriptives={"observed": cells, "n": n, "adjusted_residuals": residuals}, hypotheses=hyps, effects=effs,
        diagnostics=[])


_ASSOC_2X2 = {"Odds ratio (sample)": "ratio.odds_ratio.woolf", "Odds ratio (conditional MLE)":
              "ratio.odds_ratio.conditional", "Risk ratio": "ratio.risk_ratio", "Risk difference":
              "diff.risk_difference", "Phi coefficient": "assoc.phi"}


def _assoc_2x2(result: AnalysisResult, cap: reg.Capability, rec: dict, opts: dict) -> None:
    conf = opts.get("conf", 0.95)
    t = next((t for t in result.tables if t.name == "2x2 table"), None)
    if t is None or len(t.rows) != 3 or len(t.row_names) != 3 or not t.row_names[0].startswith("Exposed: ") \
            or not t.row_names[1].startswith("Comparison: ") or not t.columns[0].startswith("Event: ") \
            or not t.columns[1].startswith("Reference: "):
        raise TypedResultError("assoc_2x2: unexpected 2x2 table layout")
    (a, b), (c, d) = [[_num(v, "count") for v in r[:2]] for r in t.rows[:2]]
    if a + b + c + d != result.n_used:
        raise TypedResultError("assoc_2x2: table total differs from n_used")
    defs = _defs(cap)
    effs = []
    for e in _table(result, "Effect measures (unadjusted)"):
        eid = _ASSOC_2X2.get(e.get("measure"))
        if eid is None:
            raise TypedResultError(f"assoc_2x2: undeclared measure {e.get('measure')!r}")
        est, lo, hi = e.get("estimate"), e.get("ci_low"), e.get("ci_high")
        note = str(e.get("note") or "")
        reason = ci_reason = ""
        if defs[eid].scale == "ratio" and (est is None or est <= 0):
            # a zero cell: 0 or infinite (JSON null) on the boundary -- typed nonestimable, the table keeps its values
            reason = note or "zero cell: the estimate is 0 or infinite (boundary)"
            if lo is not None or hi is not None:
                reason += f" (table interval [{lo}, {hi}] kept in the result table)"
            est = lo = hi = None
        elif lo is None or hi is None:
            ci_reason = note or "interval undefined for this table"
            lo = hi = None
        effs.append(fx.typed_effect(defs[eid], est, lo, hi, level=conf, hypothesis="association",
                                    method_label=e.get("ci_method") or None, reason=reason, ci_reason=ci_reason))
    if sorted(x["effect_id"] for x in effs) != sorted(defs):
        raise TypedResultError("assoc_2x2: effect table does not match the declared effects")
    (r,) = _table(result, "Test")
    label = str(r.get("test") or "")
    test = opts.get("test", "fisher")
    if label.startswith("Fisher"):
        if test != "fisher":
            raise TypedResultError("assoc_2x2: Fisher row for a chi-square request")
        h = _hyp("test", "H0: no association (Fisher exact, conditional on the margins)", stat_name="none", stat=None,
                 dist="Fisher exact (hypergeometric, probability ordering)", p=r.get("p"), rule=cap.inference)
        h["method"] = "exact"
    else:
        yates = "Yates" in label
        if test == "fisher" or yates != (test == "chisq_yates"):
            raise TypedResultError(f"assoc_2x2: test label {label!r} contradicts the request")
        h = _hyp("test", "H0: no association (" + ("Yates-corrected" if yates else "Pearson") + " chi-square)",
                 stat_name="X2", stat=r.get("statistic"), dist="chi-square", df=r.get("df"), p=r.get("p"),
                 rule="Yates continuity correction (user-selected)" if yates else "Pearson, no correction")
        h["method"] = "yates" if yates else "pearson"
    h.update(alternative="two.sided", table_label=label)
    rec.update(sample=_sample(result, cap), estimand=_estimand(cap, conf), contrast={
        "type": "2x2", "orientation": cap.orientation, "exposed": t.row_names[0].removeprefix("Exposed: "),
        "comparison": t.row_names[1].removeprefix("Comparison: "), "event": t.columns[0].removeprefix("Event: "),
        "reference": t.columns[1].removeprefix("Reference: "),
        "zero_cell_correction": "haldane" if opts.get("zero_cells") == "haldane" else "none"},
        descriptives={"cells": {"a": a, "b": b, "c": c, "d": d}}, hypotheses=[h], effects=effs, diagnostics=[])


ADAPTERS: dict[str, Adapter] = {
    **{k: _w103_rest for k in ("sign_one_sample", "sign_paired", "binom_exact", "prop_one", "mcnemar", "cochran_q",
                               "ks_two_sample", "dunn", "pairwise_wilcoxon", "equivalence_tost", "noninferiority")},
    "cor_matrix": _cor_matrix, "likert_sensitivity": _likert,
    **{k: _w103 for k in _RANK_TABLE}, **{k: _glm for k in ("glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma")},
    "anova_oneway": _anova_between, "anova_factorial": _anova_between, "ancova": _anova_between,
    "anova_rm": _anova_rm, "anova_mixed": _anova_rm, "anova_welch": _anova_welch,
    "lm": _lm, "lm_hierarchical": _lm_hierarchical, "cor_pair": _cor_pair, "cor_partial": _cor_partial,
    "logistic": _logistic, "ordinal_reg": _ordinal, "multinom_reg": _multinom,
    "lm_robust": _lm_robust, **{k: _boot for k in _BOOT_ESTIMATE},
    "assoc_table": _assoc_table, "assoc_2x2": _assoc_2x2,
}
