"""Missing-data sensitivity analysis, comparison side (v1.5.0 M11; MI-R21; contract 03 section 4).

- MNAR delta grid / tipping display: the SAME fixed analysis (statexplore.mi.routes) pooled in each PRESPECIFIED delta
  scenario (continuous: an additive shift of the imputed values in outcome units; binary: a shift of the imputation
  model's log-odds), compared with the MAR / delta = 0 reference. The delta-adjusted imputation sets come from the mi
  workstream (NARFCS / mice mnar.norm / mnar.logreg); this module consumes their completed datasets and identities.
- Complete-case comparator (same target and specification on the complete cases: a documented DIFFERENT sample).
- Alternative imputation plan comparison (two pooled results of the same analysis from different sets / plans).

Rules: the scenario grid is prespecified (a SensitivityPlan with its hash, recorded before any scenario result); a
result set whose deltas differ from the plan is refused (adding scenarios after viewing results is a new, labelled plan
revision, never silent tuning); conclusions are reported per scenario with the tipping interval bracketed by analysed
scenarios; a value between them is labelled a linear interpolation, values outside the grid are never extrapolated.
Sensitivity results describe how conclusions depend on untestable assumptions; they are not evidence identifying the
missingness mechanism and never a new 'optimal' p value.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Any, Sequence

import pandas as pd

from . import routes as R

SENSITIVITY_SCHEMA = "sx-mi-sensitivity/1.0"
SCALES = {"outcome_units": "additive shift of every imputed value of the target, in the target's units",
          "log_odds": "additive shift of the log-odds of the target's imputation model (binary target)"}
DISCLAIMER = ("Sensitivity analysis under explicit, untestable MNAR assumptions (delta-adjustment pattern mixture). It "
              "shows how the conclusion depends on the assumed shift; observed data cannot identify which scenario is "
              "true, and no scenario is preferred because of its p value.")


@dataclass(frozen=True)
class SensitivityPlan:
    """Prespecified before any scenario is analysed: target variable, delta scale, the delta grid, the reference
    delta (0 = the MAR model), the decision level, and who / why (free text)."""
    target: str
    scale: str
    deltas: tuple[float, ...]
    reference: float = 0.0
    level: float = 0.95
    rationale: str = ""
    created_at: str = field(default_factory=lambda: _dt.datetime.now(_dt.timezone.utc).isoformat())
    revision: int = 1
    post_hoc: bool = False
    # v1.5.1: the base the grid was locked for (the pooled result it was locked on, its imputation set, the fixed
    # analysis and the compared term). Part of the hash when set; a plan without a binding (v1.5.0) hashes as before.
    binding: tuple[tuple[str, str], ...] = ()

    def plan_hash(self) -> str:
        body = {"target": self.target, "scale": self.scale, "deltas": [repr(float(d)) for d in self.deltas],
                "reference": repr(float(self.reference)), "level": repr(float(self.level)),
                "rationale": self.rationale, "created_at": self.created_at, "revision": self.revision,
                "post_hoc": self.post_hoc}
        if self.binding:
            body["binding"] = dict(self.binding)
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        d = {"target": self.target, "scale": self.scale, "deltas": list(self.deltas), "reference": self.reference,
             "level": self.level, "rationale": self.rationale, "created_at": self.created_at,
             "revision": self.revision, "post_hoc": self.post_hoc, "plan_hash": self.plan_hash()}
        if self.binding:
            d["binding"] = dict(self.binding)
        return d


def spec_hash(spec: Any) -> str:
    """SHA-256 of the canonical fixed-analysis specification (routes.MIAnalysisSpec or its dict)."""
    d = spec.to_dict() if hasattr(spec, "to_dict") else dict(spec)
    return hashlib.sha256(json.dumps(d, sort_keys=True, default=repr).encode()).hexdigest()


def plan_binding(base_record: dict[str, Any], spec: Any, term: str) -> tuple[tuple[str, str], ...]:
    """The binding of a scenario grid to the pooled result it is locked on (record digest, imputation set, fixed
    analysis, compared term)."""
    return (("base_record_digest", str(base_record.get("record_digest") or "")),
            ("set_id", str((base_record.get("identity") or {}).get("set_id") or "")),
            ("spec_sha256", spec_hash(spec)), ("term", str(term)))


def binding_mismatch(plan: SensitivityPlan, base_record: dict[str, Any], spec: Any, term: str) -> str:
    """'' when `plan` was locked for this base result / set / analysis / term; else a human reason. A plan without a
    binding is refused: the grid must be locked for the result it is applied to."""
    if not plan.binding:
        return "the scenario set has no recorded base result (lock it for the shown pooled result)"
    want = dict(plan.binding)
    got = dict(plan_binding(base_record, spec, term))
    names = {"base_record_digest": "pooled result", "set_id": "imputation set", "spec_sha256": "fixed analysis",
             "term": "compared term"}
    diff = [names[k] for k in names if want.get(k) != got.get(k)]
    return "" if not diff else ("the scenario set was locked for another " + ", ".join(diff) + "; lock a new "
                                "scenario set for the current selection (a new, separately recorded plan)")


@dataclass
class Scenario:
    delta: float
    completed: Sequence[pd.DataFrame]
    identity: R.SetIdentity = field(default_factory=R.SetIdentity)


class SensitivityRefusal(Exception):
    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason, self.message = reason, message


def validate_plan(ds: Any, plan: SensitivityPlan) -> None:
    if plan.scale not in SCALES:
        raise SensitivityRefusal("delta_scale", f"Unknown delta scale {plan.scale!r}.")
    if not plan.deltas:
        raise SensitivityRefusal("empty_grid", "The delta grid is empty.")
    if any(not isinstance(d, (int, float)) or not math.isfinite(float(d)) for d in plan.deltas) or not math.isfinite(
            float(plan.reference)):
        raise SensitivityRefusal("invalid_delta", "Every delta must be a finite number.")
    if len(set(float(d) for d in plan.deltas)) != len(plan.deltas):
        raise SensitivityRefusal("duplicate_delta", "The delta grid contains a value twice.")
    v = ds.var(plan.target)
    levels = ds.levels(plan.target) if v.is_categorical else []
    if plan.scale == "log_odds" and not (v.is_categorical and len(levels) == 2):
        raise SensitivityRefusal("delta_scale", f"A log-odds delta needs a binary target; {v.display_name} is not "
                                 "binary. (Ordinal / nominal / multilevel MNAR routes have no verified method here.)")
    if plan.scale == "outcome_units" and v.is_categorical:
        raise SensitivityRefusal("delta_scale", f"An additive delta in outcome units needs a continuous target; "
                                 f"{v.display_name} is categorical.")
    if int(ds.analysis_frame([plan.target])[plan.target].isna().sum()) == 0:
        raise SensitivityRefusal("not_applicable", f"{v.display_name} has no missing values in the analysis view: a "
                                 "delta adjustment changes nothing.")


def delta_sensitivity(worker: Any, ds: Any, spec: R.MIAnalysisSpec, plan: SensitivityPlan,
                      scenarios: Sequence[Scenario], *, term: str, mar: Scenario | None = None,
                      workdir: Any = None) -> dict[str, Any]:
    """Pool the fixed analysis in every prespecified scenario and build the comparison / tipping record for the
    estimand `term` (a pooled term name in display or R form, e.g. 'grp=B', or 'difference' / 'mean')."""
    base = {"schema": SENSITIVITY_SCHEMA, "kind": "delta", "plan": plan.to_dict(), "spec": spec.to_dict(),
            "term": term, "disclaimer": DISCLAIMER, "scale_description": SCALES.get(plan.scale, "")}
    try:
        validate_plan(ds, plan)
        if plan.binding:
            want = dict(plan.binding)
            if want.get("spec_sha256") != spec_hash(spec) or want.get("term") != str(term):
                raise SensitivityRefusal("plan_binding", "The scenario set was locked for another fixed analysis or "
                                         "term: lock a new scenario set (a new, separately recorded plan).")
        got = sorted(float(s.delta) for s in scenarios)
        if got != sorted(float(d) for d in plan.deltas):
            raise SensitivityRefusal("grid_mismatch", f"The scenarios ({got}) do not match the prespecified grid "
                                     f"({sorted(plan.deltas)}): scenarios cannot be added or dropped after results "
                                     "are seen; record a new plan revision (labelled post hoc) instead.")
    except SensitivityRefusal as r:
        base.update(status="refused", reason=r.reason, message=r.message)
        return base
    from pathlib import Path

    rows = []
    for k, sc in enumerate(sorted(scenarios, key=lambda s: float(s.delta))):
        sub = None if workdir is None else Path(workdir) / f"scenario_{k}"
        rec = R.run(worker, ds, spec, sc.completed, sc.identity, workdir=sub)
        rows.append(_row(float(sc.delta), rec, term))
    base["scenarios"] = rows
    if mar is not None:
        rec = R.run(worker, ds, spec, mar.completed, mar.identity,
                    workdir=None if workdir is None else Path(workdir) / "mar")
        base["mar_reference"] = _row(float("nan"), rec, term)
        zero = next((r for r in rows if r["delta"] == float(plan.reference)), None)
        if zero and zero["status"] == "ok" and base["mar_reference"]["status"] == "ok":
            base["mar_reference"]["equals_reference_delta"] = (zero["estimate"] == base["mar_reference"]["estimate"]
                                                               and zero["t"] == base["mar_reference"]["t"])
    bad = [r for r in rows if r["status"] != "ok"]
    if bad:
        base.update(status="partial" if len(bad) < len(rows) else "failed", reason="scenario_failed",
                    message="Scenario(s) " + ", ".join(f"delta = {r['delta']!r} ({r['reason']})" for r in bad)
                            + " have no pooled result; tipping intervals are not reported.")
        return base
    if spec.production_key in ("equivalence_tost", "noninferiority"):
        base.setdefault("notes", []).append(
            "The tipping table uses the ordinary interval of the difference against 0 ('CI excludes null'), not the "
            "equivalence / noninferiority decision; each scenario's margin decision is recorded with it "
            "(margin_decision) and shown in the 'margin decision' column.")
    base.update(tipping(rows, float(plan.reference)))
    signs = {math.copysign(1.0, r["estimate"]) for r in rows if r["estimate"] != 0}
    base["sign_reversal"] = len(signs) > 1
    if base["sign_reversal"]:
        base.setdefault("notes", []).append("The pooled estimate changes sign across the prespecified scenarios.")
    base["status"] = "ok"
    return base


CONTRAST_PREFIX = "contrast:"      # v1.6.0 I07: a custom pooled contrast as the compared estimand ("contrast:<id>")


def _terms_with_custom(rec: dict[str, Any]) -> list[dict[str, Any]]:
    """The record's pooled terms followed by its custom contrasts (v1.6.0 I07) as pseudo-terms with stable ids
    'contrast:<id>' (records without custom contrasts give exactly their terms)."""
    out = list(rec.get("terms") or [])
    cu = rec.get("custom")
    if isinstance(cu, dict):
        for c in cu.get("contrasts") or []:
            out.append({**c, "term": f"contrast: {c.get('label', c.get('id'))}",
                        "term_r": CONTRAST_PREFIX + str(c.get("id"))})
    for c in rec.get("custom_contrasts") or []:          # complete-case record
        if "id" in c:
            out.append({**c, "term": f"contrast: {c.get('label', c.get('id'))}",
                        "term_r": CONTRAST_PREFIX + str(c.get("id"))})
    return out


def _row(delta: float, rec: dict[str, Any], term: str) -> dict[str, Any]:
    out = {"delta": delta, "status": rec.get("status") if rec.get("status") in ("ok", "warning") else rec.get("status"),
           "reason": rec.get("reason", ""), "set_id": (rec.get("identity") or {}).get("set_id", ""),
           "result_status": rec.get("status")}
    if rec.get("status") in ("ok", "warning"):
        t = next((x for x in _terms_with_custom(rec) if term in (x["term"], x["term_r"])), None)
        if t is None or t.get("status") != "ok":
            out.update(status="nonestimable", reason="term")
            return out
        out.update(status="ok", estimate=t["qbar"], se=t["se"], t=t["t"], df=t["df"], fmi=t["fmi"],
                   ci_low=t["ci_low"], ci_high=t["ci_high"], log_p=t["log_p"], p=t["p"], null=t["null"],
                   level=t["level"])
        lo = -math.inf if t["ci_low"] == "-Inf" else float(t["ci_low"])
        hi = math.inf if t["ci_high"] == "Inf" else float(t["ci_high"])
        out["significant"] = bool(lo > t["null"] or hi < t["null"])
        if "ratio" in t:
            out["ratio"] = t["ratio"]
        mt = rec.get("margin_test")
        if isinstance(mt, dict):             # v1.5.1: the scenario's own equivalence / noninferiority decision
            out["margin_decision"] = mt.get("decision") if mt.get("status") == "ok" else mt.get("status")
    return out


def tipping(rows: Sequence[dict[str, Any]], reference: float) -> dict[str, Any]:
    """Tipping intervals outward from the reference scenario: the first analysed scenario in each direction whose
    conclusion (CI excludes the null) differs from the reference's, bracketed by the last scenario that agrees; the null
    crossing of the relevant CI bound is linearly interpolated between the two (labelled; never outside the grid)."""
    rs = sorted(rows, key=lambda r: r["delta"])
    ref_i = next((i for i, r in enumerate(rs) if r["delta"] == reference), None)
    if ref_i is None:
        return {"tipping": {"status": "no_reference", "message": "The grid does not contain the reference delta, so "
                            "no tipping interval relative to the reference is defined."}}
    ref = rs[ref_i]
    out = {}
    for name, idx in (("negative", range(ref_i - 1, -1, -1)), ("positive", range(ref_i + 1, len(rs)))):
        prev = ref_i
        hit = None
        for j in idx:
            if rs[j]["significant"] != ref["significant"]:
                hit = j
                break
            prev = j
        if hit is None:
            out[name] = {"status": "none_in_grid", "message": "The conclusion does not change within the analysed "
                         "scenarios in this direction (nothing is extrapolated beyond the grid)."}
            continue
        positive = (rs[ref_i]["estimate"] > rs[ref_i]["null"]) if ref["significant"] else (
            rs[hit]["estimate"] > rs[hit]["null"])
        bnd = "ci_low" if positive else "ci_high"
        b1, b2 = float(rs[prev][bnd]), float(rs[hit][bnd])
        nullv = rs[hit]["null"]
        interp = rs[prev]["delta"] + (nullv - b1) * (rs[hit]["delta"] - rs[prev]["delta"]) / (b2 - b1)
        out[name] = {"status": "bracketed", "from": rs[prev]["delta"], "to": rs[hit]["delta"], "bound": bnd,
                     "interpolated": interp,
                     "interpolation_label": "linear interpolation of the CI bound between two analysed scenarios: "
                                            "not itself an analysed scenario"}
    return {"tipping": out}


def compare_plans(a: dict[str, Any], b: dict[str, Any], *, labels: tuple[str, str] = ("plan A", "plan B")
                  ) -> dict[str, Any]:
    """Alternative imputation plan comparison: two pooled results of the SAME analysis (same production key, variables,
    options) from different imputation sets / plans, term by term (estimates, CIs, FMI and whether the conclusion
    agrees). Refused when the analyses differ."""
    out: dict[str, Any] = {"schema": SENSITIVITY_SCHEMA, "kind": "alternative_plan", "labels": list(labels),
                           "identities": [a.get("identity"), b.get("identity")]}
    diff = specification_differences(a, b)
    if diff:
        out.update(status="refused", reason="different_analysis", differences=diff,
                   message="The two results are not the same complete analysis specification (" + "; ".join(diff)
                           + "): differences between them would not be attributable to the imputation plans, so no "
                           "plan comparison is made. Rerun the analysis with the identical specification on the "
                           "other set.")
        return out
    if a.get("status") not in ("ok", "warning") or b.get("status") not in ("ok", "warning"):
        out.update(status="refused", reason="not_pooled", message="Both results must be pooled results.")
        return out
    bt = {t["term_r"]: t for t in _terms_with_custom(b)}
    rows = []
    for t in _terms_with_custom(a):
        u = bt.get(t["term_r"])
        if u is None:
            continue
        if t.get("status") != "ok" or u.get("status") != "ok":
            rows.append({"term": t["term"], "status": "nonestimable", "estimate_a": t.get("qbar"),
                         "estimate_b": u.get("qbar"), "difference": None, "ci_a": [t.get("ci_low"), t.get("ci_high")],
                         "ci_b": [u.get("ci_low"), u.get("ci_high")], "fmi_a": t.get("fmi"), "fmi_b": u.get("fmi"),
                         "conclusion_agrees": None,
                         "reason": "not estimable in " + " and ".join(lab for lab, x in zip(labels, (t, u))
                                                                     if x.get("status") != "ok")})
            continue
        sig = []
        for x in (t, u):
            lo = -math.inf if x["ci_low"] == "-Inf" else float(x["ci_low"])
            hi = math.inf if x["ci_high"] == "Inf" else float(x["ci_high"])
            sig.append(lo > x["null"] or hi < x["null"])
        rows.append({"term": t["term"], "status": "ok", "estimate_a": t["qbar"], "estimate_b": u["qbar"],
                     "difference": u["qbar"] - t["qbar"], "ci_a": [t["ci_low"], t["ci_high"]],
                     "ci_b": [u["ci_low"], u["ci_high"]], "fmi_a": t["fmi"], "fmi_b": u["fmi"],
                     "conclusion_agrees": sig[0] == sig[1]})
    out.update(status="ok", terms=rows, level=a.get("level"), alternative=a.get("alternative", "two.sided"),
               note="Both results use the identical complete analysis specification (production key, variables, "
                    "options including the alternative, confidence level, contrasts, joint tests, prediction grid) on "
                    "the same analysis view (checked), so differences reflect the imputation plans / sets and the "
                    "Monte Carlo error of each set; neither plan is chosen because of its result.")
    if isinstance(a.get("margin_test"), dict) or isinstance(b.get("margin_test"), dict):
        ma, mb = a.get("margin_test") or {}, b.get("margin_test") or {}
        dec = [m.get("equivalent", m.get("noninferior")) if m.get("status") == "ok" else None for m in (ma, mb)]
        out["margin_decisions"] = {"decision_a": ma.get("decision"), "decision_b": mb.get("decision"),
                                   "agree": None if None in dec else dec[0] == dec[1]}
        out["note"] += (" 'conclusion agrees' compares the ordinary tests against 0; the equivalence / noninferiority "
                        "decisions of both results are compared in margin_decisions.")
    return out


_SPEC_FIELDS = (("production_key", "analysis"), ("variables", "variables"), ("options", "options (incl. alternative, "
                "margins, adjustment)"), ("contrasts", "contrasts"), ("joint_tests", "joint tests"),
                ("prediction_grid", "prediction grid"), ("level", "confidence level"),
                ("custom", "custom contrasts / joint tests / multiplicity adjustment (v1.6.0)"))


def specification_differences(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    """What differs between the complete analysis specifications of two pooled records (SX150-AUD-011): every field
    of the fixed specification, the record's confidence level, the analysed view (rows in view, complete cases and
    missing cells of the analysis variables) and, per common term, the null value and alternative."""
    sa, sb = a.get("spec") or {}, b.get("spec") or {}
    out = [label for k, label in _SPEC_FIELDS if sa.get(k, {} if k != "level" else 0.95) !=
           sb.get(k, {} if k != "level" else 0.95)]
    if a.get("level") != b.get("level") and "confidence level" not in out:
        out.append("confidence level")
    if (a.get("alternative") or "two.sided") != (b.get("alternative") or "two.sided"):
        out.append("alternative hypothesis")
    fa, fb = a.get("sample_flow") or {}, b.get("sample_flow") or {}
    if fa and fb and any(fa.get(k) != fb.get(k) for k in ("rows_in_view", "complete_cases_original", "missing_cells")):
        out.append("analysis view (rows / missing cells of the analysis variables differ)")
    bt = {t.get("term_r"): t for t in b.get("terms") or []}
    for t in a.get("terms") or []:
        u = bt.get(t.get("term_r"))
        if u is not None and t.get("status") == u.get("status") == "ok" and (
                t.get("null") != u.get("null") or t.get("alternative") != u.get("alternative")):
            out.append(f"null value / alternative of {t.get('term')}")
    return out


def with_complete_case(pooled: dict[str, Any], cc: dict[str, Any]) -> dict[str, Any]:
    """Side-by-side pooled MI vs complete-case rows of the same terms, with both sample sizes stated."""
    ct = {t["term_r"]: t for t in _terms_with_custom(cc)}
    rows = []
    for t in _terms_with_custom(pooled):
        c = ct.get(t["term_r"])
        rows.append({"term": t["term"], "mi_estimate": t.get("qbar"), "mi_ci": [t.get("ci_low"), t.get("ci_high")],
                     "cc_estimate": None if c is None else c.get("estimate"),
                     "cc_ci": None if c is None else [c.get("ci_low"), c.get("ci_high")]})
    out = {"schema": SENSITIVITY_SCHEMA, "kind": "complete_case_comparison", "rows": rows,
           "mi_rows": (pooled.get("sample_flow") or {}).get("rows_in_view"),
           "cc_rows": (cc.get("sample") or {}).get("analysed"), "label": cc.get("label", "")}
    alt = pooled.get("alternative")
    if alt in ("greater", "less"):          # v1.5.1 (SX150-AUD-007): both intervals follow the selected alternative
        out["alternative"] = alt
        out["note"] = (f"Alternative '{alt}': both intervals are one-sided "
                       + ("lower bounds [L, Inf)" if alt == "greater" else "upper bounds (-Inf, U]")
                       + " at the analysis' confidence level, as the production test.")
    return out
