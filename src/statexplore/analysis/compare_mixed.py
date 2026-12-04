"""Compare approaches for repeated-measures models (B-03): mixed (subject-specific) vs GEE (population-average).

From a fitted Mixed & Longitudinal result, the registered compatible approaches are fitted again EXPLICITLY, each as a
result of its own (the original is never changed):

- a Gaussian REML mixed model gets an explicit ML refit of the SAME model: REML log-likelihoods depend on the
  fixed-effect parameterization, so REML fits are never compared by likelihood (AIC / BIC / LRT) with anything that
  has other fixed effects or another estimator. Only ML fits carry a comparable likelihood;
- GEE with exchangeable and independence working correlation (same mean model, same participants);
- for a GEE source, the mixed model (random intercept; ML for Gaussian) of the same mean model.

Every member uses exactly the same variables, so the complete-case rows are the same; this is VERIFIED from each fit's
row identity, not assumed. The comparison never picks an approach and never ranks by p. Mixed and GEE coefficients
answer different questions (conditional vs marginal) and are shown side by side with that caution, never as one
quantity; there is no likelihood test between them.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import replace
from typing import Any

from ..core.schema import AnalysisResult, EngineInfo, Status, Table
from .mixed import MixedSpec, normalize_gee

CAUTION = ("Mixed-model coefficients are CONDITIONAL (subject-specific: the effect for a given participant, holding the "
           "random effects fixed); GEE coefficients are MARGINAL (population-average). With an identity link and random "
           "intercepts both describe the same mean contrast but with different weighting and standard errors; with a "
           "logit link the conditional effects are larger in magnitude than the marginal ones. They are not "
           "interchangeable, there is no likelihood test between a mixed model and a GEE, and neither is 'better'.")
REML_REFUSAL = ("REML likelihood: it depends on the fixed-effect parameterization, so it is never compared (AIC / BIC / "
                "likelihood ratio) across fixed effects or estimators; the explicit ML refit of this model is the "
                "comparable fit")


class CompareMixedError(ValueError):
    pass


def refusal(s: MixedSpec) -> str:
    if s.family not in ("gaussian", "binomial"):
        return (f"no compatible approaches are registered for {s.family} repeated-measures models (no verified GEE / "
                "mixed pair)")
    if s.residual == "unstructured" or s.engine == "mmrm":
        return "the unstructured marginal model (mmrm) has no registered compatible approach"
    if s.cluster:
        return "a three-level model (participants within clusters) has no registered GEE counterpart"
    if s.residual in ("ar1", "car1"):
        return ("a residual-correlation (AR(1) / CAR(1)) mixed model has no registered GEE counterpart with the same "
                "covariance assumptions; compare residual structures on the Mixed page instead")
    return ""


def approaches(base: MixedSpec) -> list[tuple[str, MixedSpec, str]]:
    """(label, specification, kind) with kind mixed_reml | mixed_ml | gee. The source configuration is first."""
    why = refusal(base)
    if why:
        raise CompareMixedError(why)
    gauss = base.family == "gaussian"
    common = dict(source="", descriptor=None, origin=None)
    out: list[tuple[str, MixedSpec, str]] = []
    if base.estimator == "gee":
        g = normalize_gee(replace(base, **common))
        out.append((f"GEE ({g.gee_corstr} working correlation)", g, "gee"))
        mx = replace(g, estimator="mixed", random="intercept", residual="independent",
                     method="ML" if gauss else g.method)
    else:
        mx = replace(base, **common)
        if gauss and mx.method == "REML":
            out.append(("Mixed model (REML, as fitted)", mx, "mixed_reml"))
            # AUD11-02: Kenward-Roger df exist only for REML; the ML refit declares Satterthwaite df instead
            kr = mx.inference == "kenward_roger"
            mx = replace(mx, method="ML", inference="satterthwaite" if kr else mx.inference)
            out.append(("Mixed model (ML, explicit refit" + ("; Satterthwaite df" if kr else "") + ")", mx, "mixed_ml"))
        else:
            out.append(("Mixed model (ML)", mx, "mixed_ml"))
        mx = None
    if mx is not None:
        out.append(("Mixed model, random intercept (ML" + (", explicit fit)" if gauss else ", Laplace)"), mx, "mixed_ml"))
    have = {s.gee_corstr for _l, s, k in out if k == "gee"}
    for c in ("exchangeable", "independence"):
        if c not in have:
            g = normalize_gee(replace(base, estimator="gee", gee_corstr=c, random="none", residual="independent",
                                      method="REML", inference="satterthwaite", **common))
            out.append((f"GEE ({c} working correlation)", g, "gee"))
    return out


def check_plan(ds, base: MixedSpec) -> list[tuple[str, MixedSpec, str]]:
    """Every planned specification passes the Mixed page's own validation BEFORE R (AUD11-02); otherwise the
    comparison is refused with the reason."""
    from . import mixed

    plan = approaches(base)
    for label, spec, _k in plan:
        try:
            mixed.validate(mixed.view(ds, spec), spec)
        except mixed.MixedInputError as e:
            raise CompareMixedError(f"{label} cannot be fitted: {e}") from None
    return plan


def run(session, ds, source: AnalysisResult, base: MixedSpec) -> list[tuple[AnalysisResult, dict[str, bytes]]]:
    from . import mixed

    cid = uuid.uuid4().hex[:12]
    fits = []
    for label, spec, kind in check_plan(ds, base):
        res, art = mixed.run(session, ds, spec)
        res.title = f"{label} — compare approaches"
        res.values["comparison_member"] = {"comparison_id": cid, "source_result": source.id, "approach": label,
                                           "kind": kind}
        fits.append((label, kind, spec, res, art))
    cmp = summarize(cid, source, fits)
    return [(r, a) for _l, _k, _s, r, a in fits] + [(cmp, {})]


def _rows(res: AnalysisResult) -> str | None:
    ident = res.values.get("identity") or {}
    return ident.get("rows") if isinstance(ident, dict) else None


def _ident(res: AnalysisResult) -> tuple | None:
    i = res.values.get("identity") if isinstance(res.values, dict) else None
    if not isinstance(i, dict) or not i.get("rows"):
        return None
    return (i.get("rows"), i.get("response"), i.get("design"), i.get("groups"))   # AUD14-01: + participant grouping


def _data_key(res: AnalysisResult) -> tuple | None:
    """Rows + outcome values + participant grouping: what every member must share (they differ in estimator only)."""
    i = _ident(res)
    return None if i is None else (i[0], i[1], i[3])


def _ident_diff(a: tuple | None, b: tuple | None) -> str:
    if a is None:
        return "the original result records no identity"
    if b is None:
        return "the refit records no identity"
    names = ("analysed rows", "outcome values", "design: terms, coding or predictor values",
             "participant grouping (which rows belong to which participant)")
    return ", ".join(n for n, x, y in zip(names, a, b) if x != y) or "identity"


def _diag(res: AnalysisResult) -> str:
    d = res.values.get("diagnostics") if isinstance(res.values, dict) else None
    if not isinstance(d, dict):
        return ""
    return "; ".join(x for x in [d.get("status") or ""] + list(d.get("flags") or []) if x)


def _fit_table(res: AnalysisResult) -> dict[str, Any]:
    t = next((t for t in res.tables if t.name == "Model fit" and t.rows), None)
    return dict(zip(t.columns, t.rows[0])) if t else {}


def summarize(cid: str, source: AnalysisResult, fits: list[tuple[str, str, MixedSpec, AnalysisResult, Any]]
              ) -> AnalysisResult:
    from .reporting import is_diagnostic, table_facts

    msgs: list[str] = []
    src_rows = _rows(source)
    # AUD11-03: identity is rows AND response AND design (terms, coding, values), never row positions alone
    src_id = _ident(source)
    first = fits[0] if fits else None
    as_fitted = first is not None and first[3].status in (Status.OK, Status.WARNING) and \
        src_id is not None and _ident(first[3]) == src_id
    if first is not None and not as_fitted:
        diff = _ident_diff(src_id, _ident(first[3]))
        msgs.append("Check: the original result's model or data differ from the current refit (" + diff + "): every "
                    "approach is refitted on the CURRENT data and coding, not as the original was fitted")
        fits = [((first[0].replace("as fitted", "refitted on the current data / coding")),) + tuple(first[1:])] + fits[1:]
        fits[0][3].title = f"{fits[0][0]} — compare approaches"
    roster_rows = [[f"{source.title} (original result, as recorded)", "source", source.id, source.status.value,
                    source.n_used, src_rows or "", _diag(source), ""]]
    roster = []
    for label, kind, _s, res, _a in fits:
        note = ""
        if res.status not in (Status.OK, Status.WARNING):
            note = "fit did not complete: " + "; ".join(res.messages)[:300]
            msgs.append(f"Check: {label} did not complete")
        roster_rows.append([label, kind, res.id, res.status.value, res.n_used, _rows(res) or "", _diag(res), note])
        roster.append({"result_id": res.id, "label": label, "kind": kind, "n_used": res.n_used,
                       "rows_sha256": _rows(res), "sample": "same variables"})
    ok = [(lb, k, s, r) for lb, k, s, r, _a in fits if r.status in (Status.OK, Status.WARNING)]
    keys = {_data_key(r) for _lb, _k, _s, r in ok}
    rows = {_rows(r) for _lb, _k, _s, r in ok}
    # EXT-A3-06: every part (rows, outcome values, grouping) must be RECORDED as well as equal
    same = len(keys) == 1 and None not in keys and all(next(iter(keys)))
    if not same:
        msgs.append("Check: the fits used different rows, outcome values or participant grouping; no criterion is "
                    "compared")
    tables = [Table("Approaches compared (exact roster)", ["approach", "kind", "result_id", "status", "n",
                                                          "rows_sha256", "diagnostics", "note"], roster_rows,
                    notes="Every approach is its own result (the original is unchanged). rows_sha256: the SHA-256 of "
                    "the analysed rows read back from each fit; the fits are also compared on their outcome values "
                    "and design. No approach is selected, nothing is ranked by p.")]
    tables.append(Table("Sample overlap", ["sample", "n", "same_rows_as_fits"], [
        ["original result (as recorded)", source.n_used,
         (same and as_fitted) if src_rows else None],      # full identity: rows, outcome AND design
        ["compared fits", next(iter({r.n_used for *_x, r in ok}), None) if ok else None, same]],
        notes="Same rows means the same observations AND the same outcome values (row identity and response "
              "fingerprint). An original result whose data or coding differ is reported, not merged."))
    side = []
    for lb, k, _s, r in ok:
        for t in r.tables:
            if not (t.name.startswith("Fixed effects") or t.name.startswith("Coefficients")) or is_diagnostic(t.name):
                continue
            logit = _s.family == "binomial"
            for f in table_facts(t):
                if f.has_inference():
                    side.append([lb, "conditional (subject-specific)" if k.startswith("mixed") else "marginal "
                                 "(population-average)", f.label, "log-odds" if logit else "outcome units",
                                 f.estimate[1] if f.estimate else None,
                                 f.ci[0] if f.ci else None, f.ci[1] if f.ci else None,
                                 f.ratio[1] if f.ratio else None,
                                 f.ratio_ci[0] if f.ratio_ci else None, f.ratio_ci[1] if f.ratio_ci else None,
                                 f.statistic[0] if f.statistic else None, f.statistic[1] if f.statistic else None,
                                 f.p, f.log10_p])
    tables.append(Table("Fixed effects side by side", ["approach", "estimand", "term", "estimate_scale", "estimate",
                                                       "ci_low", "ci_high", "ratio", "ratio_ci_low", "ratio_ci_high",
                                                       "statistic_name", "statistic", "p", "log10_p"], side,
                        notes=CAUTION))
    crit = []
    ml = [(lb, r) for lb, k, _s, r in ok if k == "mixed_ml"]
    gee = [(lb, r) for lb, k, _s, r in ok if k == "gee"]
    for lb, k, _s, r in ok:
        fr = _fit_table(r)
        if k == "mixed_reml":
            crit.append([lb, "REML", None, None, None, None, None, None,
                         f"REML criterion {fr.get('logLik')} / AIC {fr.get('AIC')} not comparable", REML_REFUSAL])
        elif k == "mixed_ml":
            crit.append([lb, "ML", fr.get("logLik"), fr.get("AIC"), fr.get("BIC"), None, None, None, None,
                         "" if len(ml) >= 2 and same else
                         "the only ML likelihood among the approaches: nothing to compare it with (a GEE has no "
                         "likelihood)"])
        else:
            crit.append([lb, "GEE (estimating equations)", None, None, None, fr.get("QIC"), None, None, None,
                         "no likelihood: no AIC / BIC / likelihood-ratio test; QIC compares working correlations of "
                         "the same mean model only"])
    if same and len(ml) >= 2:
        a0 = min(r[3] for r in crit if r[1] == "ML" and r[3] is not None)
        for r in crit:
            if r[1] == "ML" and r[3] is not None:
                r[6] = r[3] - a0
    qics = [r for r in crit if r[1].startswith("GEE") and r[5] is not None]
    if same and len(qics) >= 2:
        q0 = min(r[5] for r in qics)
        for r in qics:
            r[7] = r[5] - q0
    tables.append(Table("Fit criteria (commensurate only)", ["approach", "estimation", "logLik", "AIC", "BIC", "QIC",
                                                             "delta_AIC", "delta_QIC", "REML_values_not_comparable",
                                                             "not_compared_reason"], crit,
                        notes="AIC / BIC only between ML fits on identical rows; QIC only between GEE working "
                        "correlations of the same mean model on identical rows. REML, ML and GEE values are never "
                        "compared with each other. A difference describes fit; it is not a test and selects nothing."))
    eng = ok[0][3].engine if ok else EngineInfo("R", "")
    cmp = AnalysisResult(
        kind="approach_comparison", title="Compare approaches — repeated measures (mixed vs GEE)", engine=eng,
        script="# This comparison runs no R code of its own: each approach is a separate fit whose exact script is its "
               "own result\n# (View Code > Sensitivity shows them in roster order).\n",
        inputs={"source_result": source.id, "group": "repeated_measures", "mode": "same variables",
                "options": {"conf": (source.inputs.get("spec") or {}).get("conf", 0.95)},   # AUD17-05: the level
                "approaches": [f[0] for f in fits]},
        status=Status.WARNING if msgs else Status.OK, n_used=ok[0][3].n_used if ok else None, tables=tables,
        messages=msgs, missing_data="Every approach on the complete cases of the same model variables (verified)")
    cmp.id = cid
    cmp.values["comparison"] = {"source_result": source.id, "group": "repeated_measures", "mode": "same variables",
                                "roster": roster, "rows_sha256": next(iter(rows)) if same else None,
                                "selection": "none: no approach is chosen", "caution": CAUTION}
    cmp.values["notes"] = [CAUTION, "No approach is selected and nothing is ranked by p-value."]
    return cmp


def spec_of(result: AnalysisResult) -> MixedSpec:
    d = result.inputs.get("spec") if isinstance(result.inputs, dict) else None
    if not isinstance(d, dict):
        raise CompareMixedError("this result does not record its model specification")
    known = {k: v for k, v in d.items() if k in MixedSpec.__dataclass_fields__}
    try:
        return MixedSpec(**json.loads(json.dumps(known)))
    except TypeError as e:
        raise CompareMixedError(f"the recorded specification cannot be read: {e}") from None
