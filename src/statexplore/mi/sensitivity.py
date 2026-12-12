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

    def plan_hash(self) -> str:
        body = {"target": self.target, "scale": self.scale, "deltas": [repr(float(d)) for d in self.deltas],
                "reference": repr(float(self.reference)), "level": repr(float(self.level)),
                "rationale": self.rationale, "created_at": self.created_at, "revision": self.revision,
                "post_hoc": self.post_hoc}
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return {"target": self.target, "scale": self.scale, "deltas": list(self.deltas), "reference": self.reference,
                "level": self.level, "rationale": self.rationale, "created_at": self.created_at,
                "revision": self.revision, "post_hoc": self.post_hoc, "plan_hash": self.plan_hash()}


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
    base.update(tipping(rows, float(plan.reference)))
    signs = {math.copysign(1.0, r["estimate"]) for r in rows if r["estimate"] != 0}
    base["sign_reversal"] = len(signs) > 1
    if base["sign_reversal"]:
        base.setdefault("notes", []).append("The pooled estimate changes sign across the prespecified scenarios.")
    base["status"] = "ok"
    return base


def _row(delta: float, rec: dict[str, Any], term: str) -> dict[str, Any]:
    out = {"delta": delta, "status": rec.get("status") if rec.get("status") in ("ok", "warning") else rec.get("status"),
           "reason": rec.get("reason", ""), "set_id": (rec.get("identity") or {}).get("set_id", ""),
           "result_status": rec.get("status")}
    if rec.get("status") in ("ok", "warning"):
        t = next((x for x in rec.get("terms", []) if term in (x["term"], x["term_r"])), None)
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
    if (a.get("spec") or {}).get("production_key") != (b.get("spec") or {}).get("production_key") or \
            (a.get("spec") or {}).get("variables") != (b.get("spec") or {}).get("variables") or \
            (a.get("spec") or {}).get("options") != (b.get("spec") or {}).get("options"):
        out.update(status="refused", reason="different_analysis", message="The two results are not the same analysis "
                   "(production key / variables / options differ): no plan comparison.")
        return out
    if a.get("status") not in ("ok", "warning") or b.get("status") not in ("ok", "warning"):
        out.update(status="refused", reason="not_pooled", message="Both results must be pooled results.")
        return out
    bt = {t["term_r"]: t for t in b.get("terms", [])}
    rows = []
    for t in a.get("terms", []):
        u = bt.get(t["term_r"])
        if u is None:
            continue
        sig = []
        for x in (t, u):
            lo = -math.inf if x["ci_low"] == "-Inf" else float(x["ci_low"])
            hi = math.inf if x["ci_high"] == "Inf" else float(x["ci_high"])
            sig.append(lo > x["null"] or hi < x["null"])
        rows.append({"term": t["term"], "estimate_a": t["qbar"], "estimate_b": u["qbar"],
                     "difference": u["qbar"] - t["qbar"], "ci_a": [t["ci_low"], t["ci_high"]],
                     "ci_b": [u["ci_low"], u["ci_high"]], "fmi_a": t["fmi"], "fmi_b": u["fmi"],
                     "conclusion_agrees": sig[0] == sig[1]})
    out.update(status="ok", terms=rows, note="Differences reflect the imputation models (and Monte Carlo error of each "
               "set); neither plan is chosen because of its result.")
    return out


def with_complete_case(pooled: dict[str, Any], cc: dict[str, Any]) -> dict[str, Any]:
    """Side-by-side pooled MI vs complete-case rows of the same terms, with both sample sizes stated."""
    ct = {t["term_r"]: t for t in cc.get("terms", [])}
    rows = []
    for t in pooled.get("terms", []):
        c = ct.get(t["term_r"])
        rows.append({"term": t["term"], "mi_estimate": t.get("qbar"), "mi_ci": [t.get("ci_low"), t.get("ci_high")],
                     "cc_estimate": None if c is None else c.get("estimate"),
                     "cc_ci": None if c is None else [c.get("ci_low"), c.get("ci_high")]})
    return {"schema": SENSITIVITY_SCHEMA, "kind": "complete_case_comparison", "rows": rows,
            "mi_rows": (pooled.get("sample_flow") or {}).get("rows_in_view"),
            "cc_rows": (cc.get("sample") or {}).get("analysed"), "label": cc.get("label", "")}
