"""Teaching Studio 2.0 rendering (T03, T04, T08, T09): lessons at four levels, the lesson that applies to a stored
result, reporting text in three styles, and self-contained Markdown export.

Rules held here:
- every number shown is a value (numeric_example values verified against native R, worked-example values pinned from
  the native-R reference, or the stored result's own table cells) formatted ONLY through ``core.numfmt``; full
  precision is available separately (``raw`` values);
- the shared facts (estimand, null, statistic, interval) open the lesson at EVERY level, so levels differ in depth,
  never in facts;
- a result-linked lesson is chosen from the result's own stored identity (kind, stored options / spec); nothing is
  refitted and the active project is never consulted; a generic lesson is labelled generic;
- reporting styles change conventions only; a failed / invalid / cancelled result gets no report;
- exports contain no row-level data.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

from ..core import numfmt
from . import Library, load
from . import schema as S

PLACEHOLDER = S.PLACEHOLDER_RE


# ---- number formatting --------------------------------------------------------------------------------------------

def fmt_value(v: Any, kind: str = "estimate") -> str:
    if isinstance(v, bool) or v is None:
        return numfmt.MISSING if v is None else str(v)
    if kind == "p":
        return numfmt.fmt_p(v)
    if kind == "count" or (kind == "df" and float(v).is_integer()):
        return numfmt.fmt_num(int(v) if float(v).is_integer() else v, kind="count")
    return numfmt.fmt_num(v, kind=kind if kind in numfmt.KINDS else "estimate")


def fill(text: str, values: dict[str, Any], kinds: dict[str, str] | None = None) -> str:
    kinds = kinds or {}

    def rep(m: re.Match) -> str:
        name = m.group(1)
        if name not in values:
            raise KeyError(f"unresolved placeholder {name!r}")
        return fmt_value(values[name], kinds.get(name, _guess_kind(name)))
    return PLACEHOLDER.sub(rep, text)


def _guess_kind(name: str) -> str:
    n = name.lower()
    if n == "p" or n.startswith("p_") or n.endswith("_p") or n.startswith("padj"):
        return "p"
    if n in ("df", "df1", "df2") or n.startswith("df_"):
        return "df"
    if n in ("n", "b", "c") or n.startswith("n_") or n.endswith("_n") or n in ("min_n", "previous_n", "recruited"):
        return "count"
    return "estimate"


def apa_p(p: Any) -> str:
    """APA 7: exact p to two or three decimals without a leading zero; p < .001 below that (never p = 0)."""
    if p is None or not isinstance(p, (int, float)) or math.isnan(float(p)):
        return "p not available"
    p = float(p)
    if p < 0.001:
        return "p < .001"
    s = f"{p:.3f}"
    # never round onto / across a conventional level (.05 shown for p = .0499996 reads as not significant): add
    # digits until the shown value is on the same side of every reference as p (same rule as core.numfmt.fmt_p)
    k = 3
    while k < 12 and any((float(s) > r) != (p > r) or (float(s) < r) != (p < r) for r in numfmt.P_REFS):
        k += 1
        s = f"{p:.{k}f}"
    return "p = " + (s[1:] if s.startswith("0") else s)


# ---- lessons ------------------------------------------------------------------------------------------------------

@dataclass
class Section:
    id: str
    heading: str
    text: str
    detail: str = ""


@dataclass
class RenderedLesson:
    lesson_id: str
    version: int
    level: str
    title: str
    status: str
    facts: list[tuple[str, str]]
    sections: list[Section]
    notices: list[str] = field(default_factory=list)
    numbers: dict[str, Any] = field(default_factory=dict)       # raw values behind the filled placeholders


FACT_LABELS = (("estimand", "What is estimated"), ("null", "Null hypothesis"), ("statistic", "Test statistic"),
               ("interval", "Interval"))


def render_lesson(lesson_id: str, level: str = S.DEFAULT_LEVEL, lib: Library | None = None) -> RenderedLesson:
    lib = lib or load()
    if level not in S.LEVELS:
        raise ValueError(f"unknown level {level!r}")
    les = lib.lesson(lesson_id)
    ne = les.get("numeric_example") or {}
    vals, kinds = ne.get("values", {}), ne.get("kinds", {})
    secs = [Section(s["id"], s["heading"], fill(s["text"], vals, kinds), fill(s.get("detail", ""), vals, kinds))
            for s in les["levels"][level]]
    notices: list[str] = []
    if les["status"] == "conditional" and les.get("kind") == "mi":
        notices.append("Conditional lesson: it teaches a route whose availability depends on the missing-data / "
                       "multiple-imputation workspace of this build. Nothing here is a result of your data.")
    elif les["status"] == "conditional":       # v1.6.0: conditional (VERIFY) analysis routes outside MI
        notices.append("Conditional lesson: the route it teaches is available only under the conditions the lesson "
                       "states (verification / calibration status of this build). Nothing here is a result of your "
                       "data.")
    if les["status"] == "unsupported":
        notices.append("Not implemented in this StatExplore release: this lesson explains the idea only; there is no "
                       "analysis and no result for it (any part added later is named in the lesson's update note).")
    if les["status"] == "generic":
        notices.append("Generic concept lesson (not tied to one analysis).")
    for o in lib.overlay_for(les.get("rev1_card")):
        notices.append(f"Correction to the rev1 card {o['card']} ({o['field']}, overlay {o['id']} v{o['version']}): "
                       f"{o['corrected']} Reason: {o['reason']}")
    facts = [(lab, les["facts"][k]) for k, lab in FACT_LABELS]
    return RenderedLesson(les["id"], les["version"], level, les["title"], les["status"], facts, secs, notices,
                          dict(vals))


def reporting_example(lesson_id: str, style: str, lib: Library | None = None) -> str:
    """The lesson's example paragraph in one style, numbers from its R-verified numeric example."""
    lib = lib or load()
    if style not in S.STYLES:
        raise ValueError(f"unknown style {style!r}")
    les = lib.lesson(lesson_id)
    ex = (les.get("reporting") or {}).get("examples") or {}
    if not ex:
        return ""
    ne = les.get("numeric_example") or {}
    text = ex[style]
    vals, kinds = ne.get("values", {}), ne.get("kinds", {})
    if style == "apa7":                       # APA p convention, applied to p placeholders only
        def rep(m: re.Match) -> str:
            name = m.group(1)
            if kinds.get(name, _guess_kind(name)) == "p":
                return apa_p(vals[name])[4:] if apa_p(vals[name]).startswith("p = ") else apa_p(vals[name])[2:]
            return fmt_value(vals[name], kinds.get(name, _guess_kind(name)))
        text = re.sub(r"p\s*=\s*\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}",
                      lambda m: apa_p(vals[m.group(1)]) if kinds.get(m.group(1), _guess_kind(m.group(1))) == "p"
                      else m.group(0), text)
        return PLACEHOLDER.sub(rep, text)
    return fill(text, vals, kinds)


# ---- lessons for a stored result (analysis-linked learning) ---------------------------------------------------------

@dataclass
class ResultLink:
    result_id: str
    result_kind: str
    title: str
    routes: list[str]
    lessons: list[str]
    specific: bool
    note: str


def routes_for_result(result: Any) -> list[str]:
    """Production routes of a STORED result, from its own recorded identity (kind, stored options / spec)."""
    kind = str(getattr(result, "kind", ""))
    inputs = getattr(result, "inputs", None) or {}
    from ..analysis.builders import BY_KEY

    if kind == "sem":                     # v1.7.0 (workstream res): CFA / SEM results (analysis.sem.report)
        from ..analysis.sem.report import teaching_routes

        sem = (getattr(result, "values", None) or {}).get("sem")
        return teaching_routes(sem) if isinstance(sem, dict) else ["sem:cfa"]
    if kind == "meta_analysis":           # v1.8.0 (analysis.meta.teaching)
        from ..analysis.meta.teaching import routes_of

        return routes_of((getattr(result, "values", None) or {}).get("meta") or {"synthesis": inputs.get("synthesis")})
    if kind in ("mixed_structured", "mixed_struct_compare"):     # v1.6.0 (E): structured mixed models (ifix)
        return _mixed_structured_routes(kind, inputs)
    if kind == "mixed_longitudinal" and isinstance(inputs.get("model"), dict):   # v1.6.0 (F) workspace result
        return _mixed_longitudinal_routes(inputs)
    if kind in ("amd_structured_search", "amd_structured_validation"):   # v1.6.0 (V): structured model discovery
        from ..discovery.amd16_cv import result_routes
        return result_routes(kind, inputs)
    if kind in BY_KEY:
        out = [f"registry:{kind}"]
        opts = inputs.get("options") or {}
        for o in BY_KEY[kind].options:
            if o.kind == "choice" and o.key in opts:
                out.insert(0, f"registry:{kind}?{o.key}={opts[o.key]}")
            elif o.kind == "bool" and o.key in opts:
                out.insert(0, f"registry:{kind}?{o.key}={'true' if opts[o.key] else 'false'}")
        return out
    if kind == "mixed_model":
        spec = inputs.get("spec") or {}
        from ..analysis.mixed import MixedSpec

        try:
            eng = MixedSpec(**{k: v for k, v in spec.items() if k in MixedSpec.__dataclass_fields__}).engine
        except TypeError:
            eng = ""
        out = [f"mixed:engine={eng}"] if eng else []
        for ax in ("family", "estimator", "random", "residual", "inference", "gee_corstr"):
            if spec.get(ax):
                out.append(f"mixed:{ax}={spec[ax]}")
        return out
    if kind == "survey":
        return [f"survey:{inputs.get('analysis')}"]
    if kind in ("describe", "frequencies", "crosstab"):
        return [f"eda:{kind}"]
    if kind == "eda_plot":
        return [f"eda:plot={inputs.get('plot')}"]
    if kind == "screening":
        return ["cross:X08"]
    if kind in ("model_comparison", "mixed_comparison", "approach_comparison"):
        return [f"comparison:{kind}"]
    if kind == "teaching_plot":
        return ["teaching:interaction_plot"]
    if kind == "amd_validation":
        return ["validation:amd"]
    if kind in ("cross_validation", "holdout_evaluation", "prediction_uncertainty", "discovery_stability",
                "procedure_cv"):
        sch = inputs.get("scheme")
        return [f"validation:{sch}"] if sch else ["validation:kfold"]
    if kind == "mi_pooled":             # v1.5 MI workspace (statexplore.mi.results): the stored route id first
        rid = str(inputs.get("route_id") or "")
        out = _mi_v160_routes(inputs) + ([f"mi:{rid}"] if rid.startswith("MI-R") else [])
        return out + (["mi:MI14"] if rid == "MI-R17" else ["mi:MI09"]) + ["mi:MI08"]
    if kind == "mi_sensitivity":
        return ["mi:MI-R21", "mi:MI11"] if inputs.get("kind") == "delta" else ["mi:MI10"]
    if kind.startswith("mi_") or kind.startswith("pooled"):
        return ["mi:MI09"]
    if kind == "sim_power_curve":       # v1.6.0 (J): a stored simulation power curve (analysis.power_store)
        sp = inputs.get("spec") or {}
        fam = str((sp.get("dgp") or {}).get("family") or (sp.get("analysis") or {}).get("family") or "")
        return ["simpower:curve", "simpower:adaptive"] + (["simpower:refit_glmm"] if fam not in ("", "gaussian")
                                                          else ["simpower:refit_lmm"])
    return []


_MI_V160_KEYS = {"mixed_lmm": "mi:I04.pooled_mixed", "mixed_glmm": "mi:I04.pooled_mixed", "mi_alpha": "mi:I05.bounded",
                 "mi_icc1": "mi:I05.bounded", "mi_vc_oneway": "mi:I05.bounded", "mi_efa": "mi:I06.efa",
                 "mi_survey_glm": "mi:I08.survey_feasibility"}


def _mi_v160_routes(inputs: dict) -> list[str]:
    """v1.6.0 (I; integration round 3): the v1.6.0 MI routes of a stored pooled record, from its recorded production key
    and spec, ahead of the v1.5 route id (a pooled mixed model is recorded as MI-R12 / MI-R13) and lesson mi.MI09."""
    spec = inputs.get("spec") if isinstance(inputs.get("spec"), dict) else {}
    out = ["mi:I07.custom_contrast"] if spec.get("custom") else []
    r = _MI_V160_KEYS.get(str(inputs.get("production_key") or ""))
    return out + ([r] if r else [])


def _mixed_structured_routes(kind: str, inputs: dict) -> list[str]:
    """v1.6.0: routes of a stored structured mixed model (workspace: inputs.model = sx-structured-model/1; Analysis
    Builder: inputs.options) -- the FAMILY first, so a Gaussian LMM reaches method.L02 and a GLMM method.L04; the
    approximation applies to non-Gaussian families only. A comparison adds its test route (mixedstruct:compare=...)."""
    if kind == "mixed_struct_compare":
        model = inputs.get("large") or {}
        opts: dict = {}
        test = str(inputs.get("test") or "")
        head = [f"mixedstruct:compare={test}"] if test else []
    else:
        model = inputs.get("model") or {}
        opts = inputs.get("options") or {}
        head = []
    get = lambda k: model.get(k) if model.get(k) not in (None, "") else opts.get(k)   # noqa: E731
    fam = str(get("family") or "gaussian")
    out = head + [f"mixedstruct:family={fam}", f"registry:mixed_structured?family={fam}"]
    axes = ["engine", "method", "inference"] + ([] if fam == "gaussian" else ["approximation"])
    for ax in axes:
        v = get(ax)
        if v not in (None, ""):
            out += [f"mixedstruct:{ax}={v}", f"registry:mixed_structured?{ax}={v}"]
    if get("link") not in (None, ""):
        out.append(f"registry:mixed_structured?link={get('link')}")
    rnd = model.get("random") or []
    if len(rnd) > 1:
        out.append("mixedstruct:structure=crossed" if model.get("crossed") else "mixedstruct:structure=nested")
    for b in rnd:
        if b.get("slopes"):
            out.append("mixedstruct:structure=" + ("random_slope" if b.get("correlated", True) else "independent_slopes"))
            break
    if get("offset"):
        out.append("mixedstruct:offset")
    out.append("registry:mixed_structured")
    return list(dict.fromkeys(out))


def _mixed_longitudinal_routes(inputs: dict) -> list[str]:
    """v1.6.0 (F): a Longitudinal Growth & Covariance workspace result (inputs.model = structured model with the
    growth / residual / wb / level2 / nonlinear blocks): the specific component routes first (method.L06 within-between,
    L07 growth, L08 residual covariance / nonlinear), then the structured-model family routes."""
    m = inputs.get("model") or {}
    out: list[str] = []
    for d in m.get("wb") or []:
        out.append("long:wb.mundlak" if d.get("param") == "mundlak" else "long:wb")
    if m.get("level2"):
        out.append("long:level2")
    g = m.get("growth") or {}
    if g.get("form"):
        out.append(f"long:growth.form={g['form']}")
    r = m.get("residual") or {}
    if r.get("structure"):
        out.append(f"long:resid={r['structure']}")
    nl = m.get("nonlinear") or {}
    if nl.get("model"):
        out.append(f"long:nonlinear={nl['model']}")
    out += [x.replace("registry:mixed_structured", "registry:mixed_longitudinal") if x.startswith("registry:") else x
            for x in _mixed_structured_routes("mixed_structured", inputs)]
    return list(dict.fromkeys(out))


GENERIC_FALLBACK = "concept.estimands"


def lessons_for_result(result: Any, lib: Library | None = None) -> ResultLink:
    """The lessons that teach the stored result's actual route (most specific first). ``specific`` is False when only a
    generic lesson applies (labelled so in the Studio)."""
    lib = lib or load()
    routes = routes_for_result(result)
    found: list[str] = []
    for r in routes:
        for les in lib.lessons_for_route(r):
            if les["id"] not in found:
                found.append(les["id"])
    rid, kind = str(getattr(result, "id", "")), str(getattr(result, "kind", ""))
    title = str(getattr(result, "title", ""))
    if found:
        return ResultLink(rid, kind, title, routes, found, True,
                          f"Lessons for the stored result '{title}' (route {routes[0]}).")
    fallback = [GENERIC_FALLBACK] if GENERIC_FALLBACK in lib.lessons else []
    return ResultLink(rid, kind, title, routes, fallback, False,
                      f"No analysis-specific lesson applies to the stored result '{title}' (kind {kind}); the lesson "
                      "shown is GENERIC, not about this result.")


# ---- your result: reporting from the stored result's own cells ----------------------------------------------------

REPORTABLE = ("ok", "warning")


def mi_disclosure(result: Any) -> str:
    """V150-REV-09: a pooled multiple-imputation result restates how it was obtained -- the number of completed data
    sets m (and the planned number), the imputation method(s) of the confirmed plan and the pooling rule -- read from the
    SEALED stored record only (never from current settings). Empty for any other result."""
    if str(getattr(result, "kind", "")) != "mi_pooled":
        return ""
    rec = (getattr(result, "values", None) or {}).get("mi_pooled") or {}
    if not isinstance(rec, dict) or rec.get("m") is None:
        return ""
    ident = rec.get("identity") or {}
    planned = ident.get("m_planned")
    m = rec.get("m")
    parts = [f"Multiple imputation: m = {m} completed data sets"
             + (f" (of {planned} planned)" if planned not in (None, m) else "")]
    meth = str(ident.get("method_summary") or "").strip()
    parts.append(f"imputation method(s): {meth}" if meth else "imputation methods: see the stored imputation plan")
    rule = ("the analysis fitted in each completed data set and pooled by Rubin's rules"
            + (f" (complete-data df: {rec['df_convention']})" if rec.get("df_convention") else "")
            + (f"; {rec['pooling_version']}" if rec.get("pooling_version") else ""))
    parts.append(rule)
    return "; ".join(parts) + "."


def result_report(result: Any, style: str, typed: dict[str, Any] | None = None, dataset: Any = None) -> str:
    """Reporting text for a STORED result in one style. Numbers are the result's own numeric table cells (via
    analysis.reporting.gather: column vocabularies, never free text), formatted through core.numfmt. A failed,
    invalid or cancelled result is not reported; its reason is."""
    if style not in S.STYLES:
        raise ValueError(f"unknown style {style!r}")
    from ..analysis import reporting as rep

    status = getattr(getattr(result, "status", None), "value", str(getattr(result, "status", "")))
    if status not in REPORTABLE:
        why = "; ".join(getattr(result, "messages", []) or []) or "no reason was recorded"
        return (f"This analysis did not complete (status {status}): no estimate, interval or test is reported. "
                f"Reason: {why}")
    fx = rep.gather(result, typed, dataset)
    lines: list[str] = []
    n = getattr(result, "n_used", None)
    head = {"apa7": f"Analysis: {result.title}" + (f" (N = {n})" if n else "") + ".",
            "clinical": f"{result.title}" + (f"; {n} participants / observations analysed" if n else "") + ".",
            "general": f"{result.title}" + (f"; n = {n}" if n else "") + "."}[style]
    lines.append(head)
    mi = mi_disclosure(result)
    if mi:
        lines.append(mi)
        from ..analysis.read_time_notices import notices as read_time_notices   # v1.6.0 X01

        lines += read_time_notices(result)    # SX151-MI-D7: read-time notice; the stored record is unchanged
    from ..analysis.sem.stored_notices import result_text

    lines += [n for n in [result_text(result)] if n and n not in lines]              # v1.7.1
    shown = 0
    for f in fx.rows + fx.effects:
        if not f.has_inference() and f.estimate is None and f.ratio is None:
            continue
        line = fact_line(f, style, fx.conf)
        if line:
            lines.append(line)
            shown += 1
        if shown >= 12:
            lines.append("(further rows: see the result tables)")
            break
    if fx.warnings:
        lines.append("Warnings recorded with the result: " + "; ".join(fx.warnings[:4]))
    if fx.unavailable:
        lines.append("Not available for this result: " + "; ".join(fx.unavailable[:4]))
    return "\n".join(lines)


def _ci_txt(lo: Any, hi: Any, est: Any, style: str, conf: float | None, open_side: str | None = None) -> str:
    """Interval text; a one-sided interval keeps its open end (never shown as missing)."""
    if open_side == "high" and hi is None:
        hi = math.inf
    if open_side == "low" and lo is None:
        lo = -math.inf
    if lo is None and hi is None:
        return ""
    lvl = f"{conf * 100:g}%" if conf else "95%"
    side = " one-sided" if open_side else ""
    it = numfmt.fmt_interval(est if est is not None else (lo if lo is not None else hi), lo, hi)
    if style == "clinical":
        return f" ({lvl}{side} CI {it.lower} to {it.upper})"
    return f", {lvl}{side} CI [{it.lower}, {it.upper}]"


def fact_line(f: Any, style: str, conf: float | None) -> str:
    """One result row in a reporting style (same numbers in every style)."""
    parts = [f"{f.label}:"] if f.label else []
    if f.ratio is not None:
        name, v = f.ratio
        parts.append(f"{name} = {fmt_value(v)}" + (_ci_txt(f.ratio_ci[0], f.ratio_ci[1], v, style, conf, f.open_side)
                                                   if f.ratio_ci else ""))
    if f.estimate is not None:
        name, v = f.estimate
        parts.append(f"{name} = {fmt_value(v)}" + (_ci_txt(f.ci[0], f.ci[1], v, style, conf, f.open_side) if f.ci else ""))
    if f.statistic is not None:
        name, v = f.statistic
        dfs = [d for _n, d in f.df if d is not None]
        dtxt = ", ".join(fmt_value(d, "df") for d in dfs)
        parts.append(f"{name}({dtxt}) = {fmt_value(v, 'stat')}" if dtxt else f"{name} = {fmt_value(v, 'stat')}")
    if f.p is not None:     # SX150-AUD-018: a bound is written 'p < 1e-300 (log10 p = ...)', never 'p = < ...'
        parts.append(apa_p(f.p) if style == "apa7" else numfmt.p_phrase(f.p, log10_p=f.log10_p))
    if f.p_adj is not None and f.p_adj[1] is not None:   # G5-N5: the adjusted p follows the same style as p
        pa = apa_p(f.p_adj[1]) if style == "apa7" else numfmt.p_phrase(f.p_adj[1])
        parts.append(f"adjusted {pa}".replace("adjusted p ", f"adjusted p ({f.p_adj[0]}) ", 1))
    return " ".join(parts[:1]) + " " + ", ".join(parts[1:]) if len(parts) > 1 else ""


# ---- Markdown export (self-contained, cited, no row-level data) -----------------------------------------------------

def lesson_markdown(lesson_id: str, level: str = S.DEFAULT_LEVEL, style: str = "apa7",
                    lib: Library | None = None, include_example: bool = True) -> str:
    lib = lib or load()
    les = lib.lesson(lesson_id)
    r = render_lesson(lesson_id, level, lib)
    out = [f"# {r.title}", "",
           f"*StatExplore Teaching Studio 2.0 — lesson `{les['id']}` v{les['version']}, level "
           f"{S.LEVEL_LABELS[level]}, library {lib.version}, reviewed {les['reviewed']}.*", ""]
    for n in r.notices:
        out += [f"> {n}", ""]
    out += ["## Key facts", ""] + [f"- **{k}:** {v}" for k, v in r.facts] + [""]
    for s in r.sections:
        out += [f"## {s.heading}", "", s.text, ""]
        if s.detail:
            out += [s.detail, ""]
    if les.get("assumptions"):
        out += ["## Assumptions", ""] + [f"- {a}" for a in les["assumptions"]] + [""]
    if les.get("mistakes"):
        out += ["## What not to write", ""]
        for m in les["mistakes"]:
            out += [f"- Wrong: {m['wrong']}", f"  - Better: {m['right']}"] + ([f"  - Why: {m['why']}"] if m.get("why")
                                                                                  else [])
        out.append("")
    ex = reporting_example(lesson_id, style, lib)
    if ex:
        out += [f"## Example report ({S.STYLE_LABELS[style]}; synthetic numbers)", "", ex, ""]
    if include_example:
        from . import examples as X

        for eid in les.get("examples", []):
            if eid in X.EXAMPLES:
                out += worked_example_markdown(eid)
    if les.get("references"):
        out += ["## References", ""] + [f"- {lib.references[k]['citation']}" for k in les["references"]
                                        if k in lib.references] + [""]
    out += ["---", "Educational text generated offline by StatExplore from its versioned teaching library; it "
            "contains no data from your project. Synthetic examples are not real patients or findings."]
    return "\n".join(out) + "\n"


def worked_example_markdown(eid: str) -> list[str]:
    from . import datasets as D
    from . import examples as X

    e = X.EXAMPLES[eid]
    exp = X.expected().get(eid, {})
    out = [f"## Worked example: {e.title}", ""]
    if e.dataset:
        ds = D.DATASETS[e.dataset]
        out += [f"Dataset: {ds.title} (`{e.dataset}`, synthetic, seed {ds.seed}). Design: {ds.design}", ""]
    out += ["Steps:", ""] + [f"{i}. {s}" for i, s in enumerate(e.steps, 1)] + ["",
                                                                                "Expected results (pinned engine, "
                                                                                "verified against native R):", ""]
    for c in X.checks(eid):
        if c.name in exp:
            out.append(f"- {c.table} / {c.column}: {fmt_value(exp[c.name], c.kind)}")
    out += ["", e.narrative, ""]
    return out
