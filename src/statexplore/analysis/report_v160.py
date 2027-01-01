"""Full scientific report of the v1.6.0 result kinds (workstream J; 02 "Full scientific reporting", 07 integration).

One authority for the report text of a v1.6.0 result (reliability, agreement, PCA / EFA, structured mixed and
longitudinal models, multilevel mediation / moderation, a stored simulation power curve), used by the Word / PDF /
HTML exports (export.exporters, gui.result_view.build_html) and by the report dialog / teaching report
(analysis.reporting.render). Inherited result kinds are not touched (their bytes are pinned by golden tests).

Every statement is read from the STORED result: its verified typed record (core.typed_result; the stored record
verified against the result, or derived and labelled "migrated") and its own tables, never recomputed. Numbers are
formatted under the X01 report profile (core.numfmt.report_profile: the default Policy, independent of display
settings): a p is never shown as 0 or as a malformed bound, never rounded onto or across the recorded alpha or a
conventional level (numfmt.p_report); an interval's ends are expanded until they display distinctly
(numfmt.fmt_interval) and its level is the recorded one (numfmt.fmt_level).

Sections (``summary``): Method, Estimand, Sample, Missing data, Uncertainty, Estimation and variance convention,
Model (equation or formula, for model-based kinds), Results, Warnings and flags, Interpretation (statistical vs practical
significance; no causal claim from the design alone). ``publication_tables`` gives readable publication tables
(EFA / PCA: labelled PATTERN / STRUCTURE coefficients with communalities and uniqueness, factor correlations, matrix
type and N).
"""
from __future__ import annotations

import math
from typing import Any

from ..core import numfmt
from ..core.schema import AnalysisResult, Table

SECTIONS = ("Method", "Estimand", "Sample", "Missing data", "Uncertainty", "Estimation and variance convention",
            "Model", "Results", "Warnings and flags", "Interpretation")
HEADING = "Scientific report (v1.6.0)"
NO_CAUSAL = ("These are associations in the observed data; the analysis itself does not establish cause and effect "
             "(that needs the design, e.g. randomisation, or declared and defensible identification assumptions).")


def applies(result: Any) -> bool:
    from ..viz.typed_viz import family

    return family(str(getattr(result, "kind", ""))) is not None


# ---- formatting ------------------------------------------------------------------------------------------------------

def _num(v: Any) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def n_(v: Any, kind: str = "estimate") -> str:
    f = _num(v)
    if f is None:
        return numfmt.MISSING
    return numfmt.fmt_num(f, kind=kind, policy=numfmt.Policy())


def ci_(est: Any, lo: Any, hi: Any, level: Any, method: str = "", kind: str = "estimate") -> str:
    """'0.845 (95% CI 0.810 to 0.876, method)' or '0.845 (no interval)'; digits expanded until distinct."""
    e, a, b = _num(est), _num(lo), _num(hi)
    if e is None:
        return numfmt.MISSING
    if a is None or b is None:
        return f"{n_(e, kind)} (no interval)"
    t = numfmt.fmt_interval(e, a, b, policy=numfmt.Policy(), kind=kind)
    lev = numfmt.fmt_level(level) if _num(level) is not None else "level not recorded"
    out = f"{t.estimate} ({lev} CI {t.lower} to {t.upper}{', ' + method if method else ''})"
    return out + (f" [{t.warning}]" if t.warning else "")


def p_(p: Any, alpha: Any = None, log10_p: Any = None) -> str:
    return numfmt.p_report(p, alpha=_num(alpha), log10_p=log10_p)


def _alpha(result: Any, rec: dict | None) -> float | None:
    conf = _num(((rec or {}).get("estimand") or {}).get("confidence_level")) or \
        _num((result.inputs.get("options") or {}).get("conf"))
    return None if conf is None else 1.0 - conf


def _table(result: Any, name: str) -> list[dict[str, Any]]:
    t = next((t for t in result.tables if t.name == name), None)
    return [] if t is None else [dict(zip(t.columns, r)) for r in t.rows]


def _typed(result: Any, project: Any = None, typed: dict | None = None) -> tuple[dict | None, str]:
    if typed is not None:
        return typed, "given"
    from ..core import typed_result as T

    if result.kind == "sim_power_curve":
        return None, "not a typed kind (stored curve with a SHA-256 binding)"
    if project is not None and hasattr(project, "typed_record"):
        return project.typed_record(result)
    return T.resolve(result, None)


# ---- sections ----------------------------------------------------------------------------------------------------------

def _method(result, rec) -> str:
    from .builders import BY_KEY

    spec = BY_KEY.get(result.kind)
    est = (rec or {}).get("estimand") or {}
    routes = est.get("route") or ", ".join(est.get("routes") or [])
    opts = result.inputs.get("options") or {}
    shown = ", ".join(f"{k} = {v}" for k, v in opts.items() if v not in (None, "", [], False) and k != "note")
    pk = ", ".join(f"{k} {v}" for k, v in (result.engine.packages or {}).items())
    out = f"{spec.label if spec else result.title}" + (f" (route {routes})" if routes else "") + "."
    if shown:
        out += f" Options as run: {shown}."
    out += f" Software: {result.engine.version}" + (f"; packages {pk}" if pk else "") + "."
    return out


def _estimand(result, rec) -> str:
    est = (rec or {}).get("estimand") or {}
    q = est.get("quantity")
    if result.kind == "sim_power_curve":
        return ("Unconditional power of the planned analysis (probability of rejecting the tested null over simulated "
                "trials of the declared design; failed fits count as non-rejections), per grid value of units per arm.")
    if not q:
        return "Not recorded in a typed record (see the table notes)."
    return str(q) + (f" — {est['label']}" if est.get("label") else "") + "."


def _sample(result, rec) -> str:
    smp = (rec or {}).get("sample") or {}
    parts = [f"n = {n_(result.n_used if result.n_used is not None else smp.get('n'), 'count')} analysed"]
    if _num(smp.get("n_excluded")):
        parts.append(f"{n_(smp['n_excluded'], 'count')} excluded")
    if smp.get("clusters") is not None:
        parts.append(f"{n_(smp['clusters'], 'count')} clusters")
    for g in _table(result, "Grouping levels"):
        parts.append(f"{g.get('group')}: {n_(g.get('levels'), 'count')} levels (size {n_(g.get('min_size'), 'count')} to "
                     f"{n_(g.get('max_size'), 'count')})")
    if smp.get("k_items") is not None:
        parts.append(f"{n_(smp['k_items'], 'count')} items")
    ag = ((rec or {}).get("descriptives") or {}).get("agreement") or {}
    raters = ag.get("raters")
    if isinstance(raters, list):
        parts.append(f"{len(raters)} raters / methods ({', '.join(map(str, raters))})")
    elif _num(raters) is not None or _num(ag.get("k")) is not None or _num(ag.get("m")) is not None:
        k = next(v for v in (raters, ag.get("k"), ag.get("m")) if _num(v) is not None)
        parts.append(f"{n_(k, 'count')} raters")
    if smp.get("matrix_label"):
        parts.append(f"matrix: {smp['matrix_label']}")
    if result.kind == "sim_power_curve":
        return "Simulated data only (no project data are used); see the grid in the power-curve table."
    rule = smp.get("rule")
    return "; ".join(parts) + "." + (f" Sample rule: {str(rule).rstrip('.')}." if rule else "")


def _missing(result) -> str:
    sf = (result.values or {}).get("sample_flow") or {}
    steps = [s for s in sf.get("steps") or [] if isinstance(s, dict)]
    first = steps[0].get("remaining") if steps else None
    excl = [f"{s.get('step')}: {n_(s.get('excluded'), 'count')}" for s in steps[1:] if _num(s.get("excluded"))]
    out = (result.missing_data or "not recorded").rstrip(".") + "."
    if first is not None:
        out += (f" Rows before the variable rule: {n_(first, 'count')}; analysed: "
                f"{n_(sf.get('analysed_rows', result.n_used), 'count')}.")
        out += " Excluded: " + "; ".join(excl) + "." if excl else " No row was excluded for missing values."
    out += " Nothing was imputed."
    return out


def _uncertainty(result, rec) -> str:
    fam = _family(result)
    est = (rec or {}).get("estimand") or {}
    conf = _num(est.get("confidence_level")) or _num((result.inputs.get("options") or {}).get("conf"))
    lev = numfmt.fmt_level(conf) if conf is not None else None
    d = (rec or {}).get("descriptives") or {}
    if lev is None and fam in ("reliability", "agreement"):
        return "No confidence interval is computed for this result (point estimates)."
    lev = lev or "not recorded"
    if fam == "reliability":
        ms = sorted({str(c.get("ci_method")) for c in d.get("coefficients") or [] if c.get("ci_low") is not None})
        return f"Confidence level {lev}; " + ("interval method(s): " + "; ".join(ms) if ms else
                                              "no interval was requested or available for these coefficients") + "."
    if fam == "agreement":
        ag = d.get("agreement") or {}
        m = ag.get("ci_method") or ag.get("loa_method") or ("bootstrap percentile" if ag.get("boot") else "")
        return f"Confidence level {lev}" + (f"; interval method: {m}" if m else "") + "."
    if fam == "factor":
        return ("Point estimates (no sampling interval is computed for loadings in this result); fit tests where valid "
                "are stated in the results.")
    if fam in ("mixed", "moderation"):
        inf = (result.inputs.get("options") or {}).get("inference") or "as recorded"
        return f"Confidence level {lev}; Wald intervals and tests with the {inf} df / reference distribution."
    if fam == "mediation":
        o = result.inputs.get("options") or {}
        return (f"Confidence level {lev}; interval: {o.get('interval', 'as recorded')} (B = {o.get('B', '—')}, "
                f"R = {o.get('R', '—')}, seed {o.get('seed', '—')}).")
    if fam == "power":
        return ("Monte Carlo interval of each power estimate (Wilson / Clopper-Pearson; descriptive under adaptive "
                "stopping): simulation uncertainty only, not uncertainty about the assumed design parameters.")
    if fam == "counts":                                       # v1.9.0
        return f"Confidence level {lev}; Wald limits from the joint observed information; delta method for predicted means."
    if fam == "accuracy":
        return f"Confidence level {lev}; " + ("Wilson limits for shares, limits on the log scale for ratios." if result.kind == "dx_table" else
                                              "DeLong limits, cut at 0 and 1.")
    if fam == "survival":                                     # v1.9.0
        return f"Confidence level {lev}; " + ({"surv_cox": "Wald limits on the log hazard scale.", "surv_cox_ss": "Wald limits on the log hazard scale.",
                                               "surv_fg": "Wald limits on the log scale, standard errors clustered by person.",
                                               "surv_aft": "Wald limits on the log time scale."}.get(result.kind, "pointwise limits on the log-log scale."))
    return f"Confidence level {lev}."


def _estimation(result, rec) -> str:
    fam = _family(result)
    d = (rec or {}).get("descriptives") or {}
    o = result.inputs.get("options") or {}
    if fam in ("mixed", "moderation"):
        mf = (_table(result, "Model fit") or [{}])[0]
        out = (f"{mf.get('engine', '')} {mf.get('family', '')} / {mf.get('link', '')} link; estimation "
               f"{mf.get('estimation') or o.get('method') or 'as recorded'}; variance components are model variances "
               "(REML or ML as stated), reported with their SDs; converged: "
               f"{'yes' if mf.get('converged') else 'no' if mf.get('converged') is False else 'not recorded'}"
               f"; singular: {'yes' if mf.get('singular') else 'no' if mf.get('singular') is False else 'not recorded'}.")
        return out
    if fam == "reliability":
        return ("Coefficients are ratios of variance components of the analysed items (sample covariance matrix of the "
                "listwise sample; the n vs n − 1 denominator cancels in the ratio); latent-response coefficients use "
                "the polychoric matrix and are labelled as such.")
    if fam == "agreement":
        ag = d.get("agreement") or {}
        r = str(ag.get("route", ""))
        if r.startswith("A07"):
            return (f"Limits of agreement = bias ± z·SD with z = {n_(ag.get('z'))} and SD the sample standard deviation "
                    "of the paired differences (denominator n − 1).")
        if r.startswith("A05"):
            return "Two-way / one-way ANOVA mean squares (McGraw & Wong 1996); negative estimates are kept as computed."
        if r.startswith("A06"):
            return "REML variance components (subjects, raters, residual) of the unbalanced design."
        return "As defined in the result table notes (chance correction and weights as recorded in the options)."
    if fam == "factor":
        return (f"Analysed matrix: {((rec or {}).get('sample') or {}).get('matrix_label') or 'as recorded'} (scale-free); "
                + (f"extraction {d.get('method')}, {d.get('m')} factor(s), rotation {d.get('rotation')} "
                   f"({'oblique' if d.get('oblique') else 'orthogonal'})." if d.get("method") else
                   f"basis {d.get('basis') or o.get('basis') or 'as recorded'}." if result.kind == "fa_pca" else
                   "matrix diagnostics only."))
    if fam == "mediation":
        return ("Separate mixed-model equations for the mediator and the outcome (lme4 / lmerTest, REML; Satterthwaite "
                "df); within and between paths from cluster-mean centring; level-specific products.")
    if fam == "power":
        return "Each replicate refits the planned analysis to data simulated from the declared design (common random numbers across grid values)."
    if fam == "counts":                                       # v1.9.0
        return (f"Complete maximum likelihood, {'NB2' if o.get('dist') == 'nb2' else 'Poisson'} counts; "
                + {"cnt_zi": "logit of the probability of an extra zero.", "cnt_hurdle": "logit of the probability of any event, zero-truncated counts.",
                   "cnt_trunc": f"zero-truncated counts. Reason why a zero cannot occur: {o.get('reason')}."}[result.kind])
    if fam == "accuracy":
        return ("Observed shares of the four cells, no correction of cells." if result.kind == "dx_table" else
                "Empirical curve, ties count one half; DeLong variance" + (" with the covariance of both scores." if (result.inputs.get("variables") or {}).get("score2")
                                                                           else "."))
    if fam == "survival":                                     # v1.9.0
        return {"surv_km": "Kaplan-Meier estimate with the Greenwood variance; log-rank test with weight 1 at every event time.",
                "surv_cif": "Aalen-Johansen estimate with the multi-state form of the Greenwood variance.",
                "surv_cox": f"Partial likelihood with the {str(o.get('ties', 'efron')).capitalize()} handling of ties; standard errors from "
                            "the observed information.",
                "surv_cox_ss": "Partial likelihood with rows (start, stop] and the " + str(o.get("ties", "efron")).capitalize() + " handling of ties.",
                "surv_fg": "Weighted partial likelihood (Fine-Gray) with Breslow ties; the weights are taken as known.",
                "surv_aft": f"Maximum likelihood, {o.get('dist', 'weibull')} distribution of the times."}[result.kind]
    return "As recorded."


def _model(result, rec) -> str:
    fam = _family(result)
    if fam not in ("mixed", "moderation", "mediation"):
        return ""
    v = result.values or {}
    eq = v.get("equation")
    if isinstance(eq, str) and eq.strip():
        return eq.strip()
    spec = v.get("model_spec") or (result.inputs.get("model") if isinstance(result.inputs.get("model"), dict) else None)
    if isinstance(spec, dict):
        try:
            from .model_builder import StructuredModel, equation

            return equation(StructuredModel.from_dict(spec))
        except Exception:      # noqa: BLE001 - the recorded options below are the fallback, stated
            pass
    o = result.inputs.get("options") or {}
    var = {k: ", ".join(x.get("name", "") for x in vs) for k, vs in (result.inputs.get("variables") or {}).items()}
    if fam == "mediation":
        from .mlmed import equations

        e = equations(str(o.get("design", "111")), str(o.get("stage", "none")), str(o.get("target", "within")))
        nm = {"xw": f"{var.get('predictor')} (within-cluster deviation)", "xb": f"{var.get('predictor')} (cluster mean)",
              "mw": f"{var.get('mediator')} (within-cluster deviation)", "mb": f"{var.get('mediator')} (cluster mean)",
              "x": var.get("predictor"), "m": var.get("mediator")}
        t = lambda xs: " + ".join(f"b·{nm.get(x, x)}" for x in xs)  # noqa: E731
        return (f"M: {var.get('mediator')}_ij = a0 + {t(e['mterms'])} + u_j + e_ij; "
                f"Y: {var.get('outcome')}_ij = c0 + {t(e['yterms'])} + v_j + r_ij (random intercepts per "
                f"{var.get('cluster')}); indirect = " + "; ".join(f"a({nm.get(p['a'], p['a'])})·b({nm.get(p['b'], p['b'])})"
                                                                 f" [{p['level']}]" for p in e["paths"]) + ".")
    f = v.get("formula") or o.get("formula")
    if f:
        return (f"{var.get('outcome', 'y')} ~ {f}" + (f"; family {o.get('family')}" if o.get("family") else "")
                + (f", link {o.get('link')}" if o.get("link") else "") + " (R formula as fitted; conditional model on "
                "the link scale with normal random effects).")
    if result.kind == "mixed_longitudinal":
        return (f"{var.get('outcome')} over {var.get('time')} ({o.get('units') or 'units as recorded'}) within "
                f"{var.get('subject')}: growth form {o.get('form')}" + (f" (knots {o.get('knots')})" if o.get("knots") else "")
                + f"; random {o.get('random')} trajectories per {var.get('subject')}; residual covariance "
                f"{o.get('residual')}; {o.get('method')} with {o.get('inference')} df. Linear mixed model "
                "y_ij = f(t_ij)·beta + z(t_ij)·u_i + e_ij, u_i ~ N(0, G).")
    return "Model formula not recorded with this result (see the fixed-effects table)."


def _family(result) -> str | None:
    from ..viz.typed_viz import family

    return family(str(result.kind))


# ---- results -----------------------------------------------------------------------------------------------------------

def _survival_results(result, conf, a) -> list[str]:
    """v1.9.0: time to an event (S01-S03), from the stored tables."""
    out: list[str] = []
    if result.kind == "surv_km":
        for r in _table(result, "Survival summary"):
            lo, hi = r.get("median_ci_low"), r.get("median_ci_high")
            lim = f" ({numfmt.fmt_level(conf)} CI {n_(lo) if _num(lo) is not None else 'not reached'} to " \
                  f"{n_(hi) if _num(hi) is not None else 'not reached'})"
            med = f"median {n_(r['median'])}{lim}" if _num(r.get("median")) is not None else "median not reached"
            out.append(f"{r['group']}: {n_(r['events'], 'count')} events in {n_(r['n'], 'count')} people, {med}")
        for r in _table(result, "Log-rank test"):
            out.append(f"log-rank chi-square({n_(r['df'], 'df')}) = {n_(r['chi2'], 'stat')}, {p_(r['p'], a, r.get('log10_p'))}")
    elif result.kind == "surv_cif":
        for r in _table(result, "Cumulative incidence summary"):
            out.append(f"{r['group']}, {r['outcome']}: cumulative incidence by time {n_(r['last_time'])} = "
                       + ci_(r["cumulative_incidence"], r["ci_low"], r["ci_high"], conf, kind="probability"))
    else:
        c, word, lo, hi = {"surv_fg": ("subdistribution_hr", "subdistribution hazard ratio", "shr_ci_low", "shr_ci_high"),
                           "surv_aft": ("time_ratio", "time ratio", "tr_ci_low", "tr_ci_high")}.get(
            result.kind, ("hazard_ratio", "hazard ratio", "hr_ci_low", "hr_ci_high"))
        for r in _table(result, "Coefficients"):
            if r["term"] == "(Intercept)":
                continue
            out.append(f"{r['term']}: {word} {ci_(r[c], r[lo], r[hi], conf, kind='ratio')}, "
                       f"z = {n_(r['z'], 'stat')}, {p_(r['p'], a, r.get('log10_p'))}")
        for r in _table(result, "Model fit"):
            out.append(f"{n_(r['events'], 'count')} events in {n_(r.get('persons', r['n']), 'count')} people" + (f" ({n_(r['n'], 'count')} rows)" if "persons" in r else ""))
        for r in _table(result, "Proportional hazards"):
            if r.get("term") == "GLOBAL":
                out.append(f"check of proportional hazards: chi-square({n_(r['df'], 'df')}) = {n_(r['chi2'], 'stat')}, {p_(r['p'], a)}")
    return out


def _results(result, rec) -> list[str]:
    fam = _family(result)
    a = _alpha(result, rec)
    d = (rec or {}).get("descriptives") or {}
    conf = None if a is None else 1.0 - a
    out: list[str] = []
    if fam == "reliability":
        for c in d.get("coefficients") or []:
            line = f"{c.get('coefficient')} = {ci_(c.get('estimate'), c.get('ci_low'), c.get('ci_high'), c.get('conf') or conf, str(c.get('ci_method') or ''))}"
            if c.get("ci_low") is None and c.get("ci_status"):
                line += f" — interval: {c['ci_status']}"
            fl = c.get("flag") or c.get("refusal_id") or c.get("ci_refusal_id")
            if fl:
                line += f" [{fl}]"
            out.append(line)
    elif fam == "agreement":
        ag = d.get("agreement") or {}
        r = str(ag.get("route", ""))
        ci = ag.get("ci") if isinstance(ag.get("ci"), list) and len(ag.get("ci")) == 2 else [None, None]
        if r.startswith("A07"):
            out.append(f"Bias ({ag.get('direction')}) = {ci_(ag.get('bias'), *(ag.get('bias_ci') or [None, None]), conf, 't interval')}")
            out.append(f"Lower limit of agreement = {ci_(ag.get('lower'), *(ag.get('lower_ci') or [None, None]), conf, str(ag.get('loa_method') or ''))}")
            out.append(f"Upper limit of agreement = {ci_(ag.get('upper'), *(ag.get('upper_ci') or [None, None]), conf, str(ag.get('loa_method') or ''))}")
            out.append(f"SD of the differences = {n_(ag.get('sd'))}")
        elif r.startswith("A09.sem"):
            out.append(f"SEM = {n_(ag.get('sem'))}; {ag.get('label') or 'MDC'} = {n_(ag.get('mdc'))} (measurement units)")
        else:
            est_ = (rec or {}).get("estimand") or {}
            lab = est_.get("label") or est_.get("quantity") or r
            if ag.get("estimate") is not None:
                out.append(f"{lab}: {ci_(ag.get('estimate'), ci[0], ci[1], conf, str(ag.get('ci_method') or ''))}")
            if _num(ag.get("F")) is not None:
                out.append(f"F({n_(ag.get('df1'), 'df')}, {n_(ag.get('df2'), 'df')}) = {n_(ag.get('F'), 'stat')}, "
                           f"{p_(ag.get('p'), a)} (test of ICC = 0)")
            elif _num(ag.get("z")) is not None and _num(ag.get("p")) is not None:
                out.append(f"z = {n_(ag.get('z'), 'stat')}, {p_(ag.get('p'), a)} (test of no agreement beyond chance)")
            elif _num(ag.get("chi_square")) is not None:
                out.append(f"chi-square({n_(ag.get('df'), 'df')}) = {n_(ag.get('chi_square'), 'stat')}, {p_(ag.get('p'), a)}")
            if _num(ag.get("p_o")) is not None:
                out.append(f"observed agreement {n_(ag.get('p_o'), 'probability')}, chance agreement "
                           f"{n_(ag.get('p_e'), 'probability')}")
        if not out:
            out.append("See the result tables (no typed agreement summary is available for this result)")
    elif fam == "factor":
        smp = (rec or {}).get("sample") or {}
        if result.kind == "fa_efa":
            h2 = [x for x in (_num(v) for v in d.get("communality") or []) if x is not None]
            out.append(f"{d.get('m')} factor(s) by {str(d.get('method')).upper()}, rotation {d.get('rotation')} "
                       f"({'oblique' if d.get('oblique') else 'orthogonal'}); n = {n_(smp.get('n'), 'count')}; "
                       f"communalities {n_(min(h2)) if h2 else '—'} to {n_(max(h2)) if h2 else '—'}; RMSR {n_(d.get('rmsr'))}")
            fit = d.get("fit") or {}
            if _num(fit.get("chi2")) is not None:
                out.append(f"ML fit: chi-square({n_(fit.get('df'), 'df')}) = {n_(fit.get('chi2'), 'stat')}, "
                           f"{p_(fit.get('p'), 0.05, fit.get('log10_p'))}; RMSEA {n_(fit.get('rmsea'))} "
                           "(a non-significant test does not prove fit)")
            phi = _table(result, "Factor correlations (Phi)")
            off = [abs(_num(v)) for i, r in enumerate(phi) for j, v in enumerate(r.values()) if i != j and _num(v) is not None]
            if off:
                out.append(f"factor correlations |phi| {n_(min(off), 'correlation')} to {n_(max(off), 'correlation')}")
        elif result.kind == "fa_pca":
            ev = _table(result, "Eigenvalues and explained variance")
            k = int(_num(d.get("n_comp")) or 0)
            for r in ev[:k]:
                out.append(f"component {r.get('component')}: eigenvalue {n_(r.get('eigenvalue'))}, "
                           f"{n_(r.get('percent'), 'percent')} of the total variance (cumulative "
                           f"{n_(r.get('cumulative_percent'), 'percent')})")
        elif result.kind == "fa_matrix":
            k = d.get("kmo") or {}
            if _num(k.get("overall")) is not None:
                out.append(f"KMO overall {n_(k.get('overall'))} (item MSA {n_(min(k.get('msa') or [0]))} to "
                           f"{n_(max(k.get('msa') or [0]))})")
            b = d.get("bartlett") or {}
            if _num(b.get("chi2")) is not None:
                out.append(f"Bartlett chi-square({n_(b.get('df'), 'df')}) = {n_(b.get('chi2'), 'stat')}, {p_(b.get('p'), 0.05, b.get('log10_p'))}")
            out.append(f"matrix positive definite: {'yes' if d.get('positive_definite') else 'no'}; rank {d.get('rank')}")
        else:
            pa = _table(result, "Parallel analysis")
            nf = sum(1 for _ in (r for r in pa if r.get("exceeds_fa") is True))
            npc = sum(1 for _ in (r for r in pa if r.get("exceeds_pca") is True))
            if pa:
                out.append(f"parallel analysis ({(d.get('parallel') or {}).get('null')} null, "
                           f"B = {(d.get('parallel') or {}).get('B_valid')}): {npc} component(s) and {nf} factor(s) "
                           "exceed the null reference (descriptive evidence, not a rule)")
            mp = _table(result, "Velicer MAP")
            ok = [r for r in mp if _num(r.get("map_squared")) is not None]
            if ok:
                best = min(ok, key=lambda r: r["map_squared"])
                out.append(f"Velicer MAP (squared) is smallest at m = {best.get('m')}")
    elif fam in ("mixed", "moderation"):
        if fam == "moderation":
            for e in (rec or {}).get("effects") or []:
                if e.get("quantity"):
                    w = f" at W = {n_(e['w'])}" if _num(e.get("w")) is not None else ""
                    out.append(f"{e['quantity']}{w}: {n_(e.get('estimate'))} (SE {n_(e.get('se'), 'se')}), "
                               f"t({n_(e.get('df'), 'df')}) = {n_(e.get('statistic'), 'stat')}, {p_(e.get('p'), a)}")
        for r in _table(result, "Fixed effects"):
            out.append(f"{r.get('term')}: {ci_(r.get('estimate'), r.get('ci_low'), r.get('ci_high'), conf)}; "
                       f"statistic {n_(r.get('statistic'), 'stat')}" + (f" (df {n_(r.get('df'), 'df')})" if _num(r.get('df')) is not None else "")
                       + f", {p_(r.get('p'), a, r.get('log10_p'))}")
        for r in _table(result, "Random effects (variance components)"):
            if not r.get("with"):
                who = "residual variance" if r.get("effect") == "(residual)" else \
                    f"variance of {r.get('effect')} ({r.get('group')})"
                out.append(f"{who} = {n_(r.get('variance_or_cov'))} (SD {n_(r.get('sd_or_corr'))})")
        for r in _table(result, "Growth: slopes and derivatives")[:12]:
            out.append(f"{r.get('label')}: {ci_(r.get('estimate'), r.get('ci_low'), r.get('ci_high'), conf)}, "
                       f"{p_(r.get('p'), a, r.get('log10_p'))}")
    elif fam == "mediation":
        for e in (rec or {}).get("effects") or []:
            out.append(f"{e.get('quantity')}: {ci_(e.get('estimate'), e.get('ci_low'), e.get('ci_high'), conf)}")
    elif fam in ("counts", "accuracy"):                       # v1.9.0
        from .counts import result_lines

        out += result_lines(result, n_, lambda p, lp: p_(p, a, lp), numfmt.fmt_level(conf) if conf is not None else "")
    elif fam == "survival":                                   # v1.9.0
        out += _survival_results(result, conf, a)
    elif fam == "power":
        for r in _table(result, "Power curve"):
            out.append(f"{r.get('units_per_arm')} units per arm: power {ci_(r.get('power'), r.get('mc_low'), r.get('mc_high'), 0.95, 'Monte Carlo', 'probability')}; "
                       f"valid fits {n_(r.get('valid'), 'count')} of {n_(r.get('attempts'), 'count')}"
                       + ("" if r.get("final") else " (PARTIAL: not final)"))
        dec = (_table(result, "Decision") or [{}])[0]
        out.append(f"decision ({dec.get('rule')}; target {n_(dec.get('target'), 'probability')}): "
                   + (f"{dec.get('units_per_arm')} units per arm" if dec.get("units_per_arm") is not None else
                      "no grid value qualifies"))
    return out or ["See the result tables."]


def _warnings(result, rec) -> str:
    items: list[str] = []
    for f in (result.values or {}).get("flags") or []:
        if isinstance(f, dict):
            items.append(f"[{f.get('id')}] {f.get('reason', '')}".strip())
    for w in (rec or {}).get("warnings") or []:
        items.append(str(w))
    for m in result.messages:
        items.append(str(m))
    lim = [str(x) for x in (rec or {}).get("limitations") or []]
    out = "; ".join(dict.fromkeys(x.rstrip(".") for x in items if x)) or "none recorded"
    return out + "." + (" Method limitations: " + "; ".join(lim) + "." if lim else "")


_PRACTICAL = {
    "counts": ("The parts of the model answer different questions; the predicted overall means put them together. A person without an event in this "
               "period is not someone who never has one. " + NO_CAUSAL),                                                         # v1.9.0
    "accuracy": ("Accuracy depends on the reference, on who was included and on the cutoff. Predictive values hold only where the condition is as common "
                 "as stated. Accuracy does not show that using the test helps patients, and a score alone is no reason for a measure such as restraint."),
    "survival": ("A hazard ratio compares rates among the people still at risk; it is not a ratio of probabilities. A time ratio above 1 "
                 "means a later event. A large p value "
                 "does not show that groups are equal. All results assume that leaving observation is not related to the remaining "
                 "risk. " + NO_CAUSAL),                       # v1.9.0
    "reliability": ("Reliability describes how consistently this item set orders respondents in this sample; it is not "
                    "evidence of validity or of unidimensionality. No universal cut-off decides adequacy: whether the "
                    "precision suffices depends on the intended use (e.g. the standard error of measurement for decisions "
                    "about individuals)."),
    "agreement": ("Agreement coefficients describe these raters / methods in this sample. A test against zero agreement "
                  "is rarely informative; whether the agreement is acceptable is a substantive judgement against a "
                  "tolerance fixed in advance (no universal cut-off)."),
    "factor": ("Exploratory results: the rotation is not unique and factor order and signs are arbitrary; loadings and "
               "eigenvalues are descriptive (no salience or retention cut-off is applied) and do not test a structure."),
    "mixed": ("An interval that excludes 0 is statistical evidence at the stated level that the coefficient differs from "
              "0; whether its size matters is a substantive (practical / clinical) judgement this report does not make, "
              "and an interval that includes 0 is not evidence of no effect. " + NO_CAUSAL),
    "moderation": ("Conditional effects are evaluated at the declared moderator values; a difference between them is an "
                   "association, not by itself a causal effect modification. Statistical significance is not practical "
                   "importance. " + NO_CAUSAL),
    "mediation": ("Indirect effects are level-specific products of path coefficients. Without declared identification "
                  "assumptions (no unmeasured confounding of the X-M, M-Y and X-Y relations) they are indirect "
                  "associations, not causal mediation effects; an interval excluding 0 is statistical, not practical, "
                  "evidence."),
    "power": ("Power is a property of the planned design and analysis under the ASSUMED parameters; it says nothing about "
              "an observed result (no post hoc power). The Monte Carlo interval covers simulation noise only."),
}


def summary(result: AnalysisResult, project: Any = None, typed: dict | None = None) -> list[tuple[str, str]]:
    """(section, text) pairs of the scientific report of a v1.6.0 result (report profile numbers)."""
    if not applies(result):
        return []
    with numfmt.report_profile():
        rec, how = _typed(result, project, typed)
        st = result.status.value
        if st not in ("ok", "warning"):
            why = "; ".join(result.messages) or "no reason was recorded"
            return [("Method", _method(result, rec)), ("Results", f"Not reported: status {st.upper()} ({why}).")]
        out = [("Method", _method(result, rec)), ("Estimand", _estimand(result, rec)), ("Sample", _sample(result, rec)),
               ("Missing data", _missing(result) if result.kind != "sim_power_curve" else
                "Not applicable: simulated data only."),
               ("Uncertainty", _uncertainty(result, rec)),
               ("Estimation and variance convention", _estimation(result, rec))]
        mdl = _model(result, rec)
        if mdl:
            out.append(("Model", mdl))
        out.append(("Results", "; ".join(x.rstrip(".") for x in _results(result, rec)) + "."))
        out.append(("Warnings and flags", _warnings(result, rec)))
        out.append(("Interpretation", _PRACTICAL.get(_family(result) or "", NO_CAUSAL)))
        if rec is None and result.kind != "sim_power_curve":
            out.append(("Typed record", f"unavailable ({how}); the statements above come from the stored tables."))
        elif rec is not None and how == "migrated":
            out.append(("Typed record", "derived now from the stored result (migrated), not stored at fit time."))
    return out


# ---- publication tables --------------------------------------------------------------------------------------------------

def publication_tables(result: AnalysisResult) -> list[Table]:
    """Readable publication tables (raw values; formatting happens where they are rendered)."""
    if result.kind not in ("fa_efa", "fa_pca") or result.status.value not in ("ok", "warning"):
        return []
    from .factor_compare import solution

    sol = solution(result)
    pre = "PC" if sol.kind == "fa_pca" else "F"
    facs = [f"{pre}{j + 1}" for j in range(sol.m)]
    head = f"matrix: {sol.matrix_label}; n = {sol.n}; {sol.label}"
    out = []
    if sol.kind == "fa_pca":
        out.append(Table("Publication table: component loadings", ["item", *facs, "h2"],
                         [[it, *[float(v) for v in sol.pattern[i]], float(sol.communality[i])] for i, it in enumerate(sol.items)],
                         notes=f"Component loadings (variable-component correlations); h2 = sum of squared loadings of "
                               f"the retained components. {head}."))
        return out
    lab = "Pattern coefficients" if sol.oblique else "Loadings (orthogonal: pattern = structure)"
    out.append(Table(f"Publication table: {lab.lower()}", ["item", *facs, "communality", "uniqueness"],
                     [[it, *[float(v) for v in sol.pattern[i]], float(sol.communality[i]), 1.0 - float(sol.communality[i])]
                      for i, it in enumerate(sol.items)],
                     notes=f"{lab.upper().split(' (')[0]}; communality h2 = diag(P Phi P'), uniqueness = 1 - h2. Factor "
                           f"signs and order are arbitrary; no salience cut-off. {head}."))
    if sol.oblique:
        out.append(Table("Publication table: structure coefficients", ["item", *facs],
                         [[it, *[float(v) for v in sol.structure[i]]] for i, it in enumerate(sol.items)],
                         notes=f"STRUCTURE coefficients S = P Phi (item-factor correlations). {head}."))
        out.append(Table("Publication table: factor correlations", ["factor", *facs],
                         [[f, *[float(v) for v in sol.phi[j]]] for j, f in enumerate(facs)],
                         notes=f"Factor correlation matrix Phi of the oblique rotation. {head}."))
    return out


def fmt_cell(v: Any) -> str:
    if isinstance(v, str):
        return v
    with numfmt.report_profile():
        return n_(v)


# ---- renderers --------------------------------------------------------------------------------------------------------

def html_block(result: AnalysisResult, project: Any = None) -> str:
    import html as H

    secs = summary(result, project)
    if not secs:
        return ""
    parts = [f"<h3>{H.escape(HEADING)}</h3>"]
    for k, v in secs:
        body = H.escape(v).replace("\n", "<br>")
        parts.append(f"<p><b>{H.escape(k)}.</b> {body}</p>")
    for t in publication_tables(result):
        parts.append(f"<h3>{H.escape(t.name)}</h3><table border='1' cellspacing='0' cellpadding='3'><tr>"
                     + "".join(f"<th>{H.escape(c)}</th>" for c in t.columns) + "</tr>"
                     + "".join("<tr>" + "".join(f"<td>{H.escape(fmt_cell(c))}</td>" for c in row) + "</tr>"
                               for row in t.rows) + "</table>"
                     + (f"<p class='note'>{H.escape(t.notes)}</p>" if t.notes else ""))
    return "".join(parts)


def docx_block(doc: Any, result: AnalysisResult, project: Any = None) -> None:
    secs = summary(result, project)
    if not secs:
        return
    doc.add_heading(HEADING, 2)
    for k, v in secs:
        p = doc.add_paragraph()
        p.add_run(f"{k}. ").bold = True
        p.add_run(v)
    for t in publication_tables(result):
        doc.add_heading(t.name, 2)
        table = doc.add_table(rows=1, cols=len(t.columns))
        table.style = "Light Grid Accent 1"
        for i, c in enumerate(t.columns):
            table.rows[0].cells[i].text = str(c)
        for row in t.rows:
            cells = table.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = fmt_cell(v)
        if t.notes:
            doc.add_paragraph(t.notes).italic = True


def text_block(result: AnalysisResult, project: Any = None) -> str:
    return "\n".join(f"{k}: {v}" for k, v in summary(result, project))


def report_sections(result: AnalysisResult, fx: Any, base_limitations: str) -> dict[str, str]:
    """The four teaching-report sections (analysis.reporting.render) of a v1.6.0 result: Methods, Results,
    Interpretation, Limitations from ``summary`` (replacing the generic table-fact sentences, which cannot read these
    tables); ``base_limitations`` is the generic limitations text WITHOUT the result messages (kept: method status and
    the design-facts caution)."""
    secs = dict(summary(result, None, getattr(fx, "typed", None)))
    if not secs or "Estimand" not in secs:
        return {}
    meth = " ".join(f"{k}: {secs[k]}" for k in ("Method", "Estimand", "Sample", "Missing data", "Uncertainty",
                                                 "Estimation and variance convention", "Model") if secs.get(k))
    with numfmt.report_profile():
        rec, _how = _typed(result, None, getattr(fx, "typed", None))
        facts = [x.rstrip(".") for x in _results(result, rec)][:6]
    return {"Key facts (from this result)": "\n".join(f"- {x}" for x in facts),
            "Methods": meth, "Results": secs["Results"], "Interpretation": secs["Interpretation"],
            "Limitations": f"Warnings and flags: {secs['Warnings and flags']} {base_limitations}".strip()}
