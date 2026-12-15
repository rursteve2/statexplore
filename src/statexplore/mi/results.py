"""Stored MI results of the Missing Data & Imputation workspace (v1.5.0 migui; M13 storage side, OD24).

A pooled analysis (statexplore.mi.routes.run) or a sensitivity record (statexplore.mi.sensitivity) is sealed
(statexplore.mi.records.seal: canonical JSON + SHA-256) and kept in the project as an ordinary `AnalysisResult` (it
is saved, autosaved, backed up and reopened with the project like every other result; the typed-result inventories
are untouched because the kinds below are not typeable):

  kind "mi_pooled"       values["mi_pooled"]      = the sealed pooled record (schema sx-mi-pooled-result/1.0)
  kind "mi_sensitivity"  values["mi_sensitivity"] = the sealed sensitivity record (schema sx-mi-sensitivity/1.0)
  both                   values["imputation_set"] = {"set_id", "manifest_sha256"} (store.dependents convention)
  pooled                 values["mi_edu"]         = statexplore.mi.edu_binding.edu_values (educational code)

Stored table text is produced under the v1.4 display profile (`core.numfmt.v14_profile()`), never with the user's
display preference (PRECISION_POLICY / WS_PREC_NOTES); screens re-render from the unrounded record. Nothing here
computes statistics.
"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

from ..core import numfmt
from ..core.schema import AnalysisResult, EngineInfo, Status, Table
from . import records
from .routes import SetIdentity

POOLED_KIND = "mi_pooled"
SENSITIVITY_KIND = "mi_sensitivity"
KINDS = (POOLED_KIND, SENSITIVITY_KIND)
_STATUS = {"ok": Status.OK, "warning": Status.WARNING, "invalid": Status.INVALID, "refused": Status.INVALID,
           "nonestimable": Status.FAILED, "failed": Status.FAILED, "partial": Status.WARNING}


def set_identity(s: Any) -> SetIdentity:
    """The pooled-route identity of an ImputationSet (manifest fields)."""
    mf = s.manifest
    plan = mf["plan"]
    methods = ", ".join(f"{v['name']}: {v['method']}" for v in mf["variables"] if v.get("method"))
    return SetIdentity(set_id=s.set_id, plan_id=plan["plan_id"], plan_hash=plan["plan_id"], method_summary=methods,
                       seed=plan["seed"], m_planned=mf["m_planned"], is_complete=s.is_complete,
                       completed_hashes=[r["completed_sha256"] for r in mf["imputations"]],
                       extra={"manifest_sha256": s.manifest_sha256, "scenario_hash": mf.get("scenario_hash", ""),
                              "mice": plan.get("mice_version"), "streams": list(mf["streams"])})


# display key -> stored / exported table name (v1.5.1 SX150-AUD-013: margin test, contrasts, marginal means, pairwise
# contrasts and predictions added after the v1.5.0 tables; a record without them gives exactly the v1.5.0 tables)
DISPLAY_TABLES = (("pooled", "Pooled estimates (Rubin's rules)"), ("variance", "Variance components"),
                  ("per_imputation", "Per-imputation estimates"), ("joint_tests", "Joint tests"),
                  ("margin_test", "Equivalence / noninferiority test (pooled)"), ("contrasts", "Pooled contrasts"),
                  ("marginal_means", "Pooled marginal means"), ("pairwise", "Pooled pairwise contrasts"),
                  ("predictions", "Pooled predictions (MI-R17)"),
                  # v1.6.0 I07 (schema 1.1 records only; older records give exactly the tables above)
                  ("term_identities", "Coefficient identities and coding"),
                  ("custom_contrasts", "Custom pooled contrasts"), ("margin_decisions", "Margin decisions (contrasts)"),
                  ("custom_joint_tests", "Custom joint tests"),
                  ("efa_loadings", "Aligned factor loadings after MI (descriptive)"))


def _tables(disp: dict[str, Any]) -> list[Table]:
    out = []
    for key, name in DISPLAY_TABLES:
        t = disp.get(key)
        if t:
            out.append(Table(name, list(t["columns"]), [list(r) for r in t["rows"]]))
    return out


def _engine(record: dict[str, Any]) -> EngineInfo:
    eng = record.get("engine") or {}
    vers = eng.get("versions") or {}
    r_version = vers.get("r_version", "") if isinstance(vers, dict) else ""
    return EngineInfo("R", str(r_version or "R"), {"mice": str(eng.get("mice") or "")})


def _names(ds: Any, spec_vars: dict[str, list[str]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for slot, names in spec_vars.items():
        out[slot] = [{"name": n, "alias": ds.var(n).alias, "display_name": ds.var(n).display_name} for n in names]
    return out


def pooled_result(record: dict[str, Any], s: Any, spec: Any, ds: Any, edu: dict[str, Any] | None = None
                  ) -> AnalysisResult:
    """An AnalysisResult holding the SEALED pooled record (immutable values; stored tables in the v1.4 profile)."""
    sealed = records.seal(record)
    with numfmt.v14_profile():
        disp = records.display(sealed)
    status = _STATUS.get(sealed.get("status"), Status.FAILED)
    msgs = [m for m in [sealed.get("message", "")] if m] + list(disp.get("refusals") or []) + list(disp.get("notes") or [])
    # v1.6.0 I01: the PMM guidance recorded with the set's plan (rationale entries), reported with the pooled result
    msgs += [str(t) for k, t in (s.manifest.get("plan_rationale") or []) if str(k).startswith("pmm_guidance:")]
    if sealed.get("capability_id") and status in (Status.INVALID, Status.FAILED) and sealed.get("message"):
        msgs[0] = f"{sealed['message']} [{sealed['capability_id']}]"
    route = sealed.get("route_id") or "refused"
    flow = sealed.get("sample_flow") or {}
    values: dict[str, Any] = {"mi_pooled": sealed,
                              "imputation_set": {"set_id": s.set_id, "manifest_sha256": s.manifest_sha256}}
    if edu is not None:
        values["mi_edu"] = copy.deepcopy(edu)
    return AnalysisResult(
        kind=POOLED_KIND, title=f"Pooled MI: {spec.production_key} ({route}, m = {sealed.get('m')})",
        engine=_engine(sealed), script=str(sealed.get("script") or ""),
        inputs={"production_key": spec.production_key, "route_id": sealed.get("route_id", ""),
                "variables": _names(ds, spec.variables), "options": dict(spec.options), "spec": spec.to_dict(),
                "imputation_set": s.set_id, "plan_id": s.manifest["plan"]["plan_id"]},
        status=status, n_used=(flow.get("rows_in_view") if isinstance(flow, dict) else None),
        missing_data=(f"Multiple imputation: set {s.set_id[:12]} (m = {s.m}, plan {s.manifest['plan']['plan_id'][:12]}); "
                      "pooled with Rubin's rules"),
        tables=_tables(disp), values=values, messages=msgs, seed=s.manifest["plan"]["seed"])


def read_time_notices(result: Any) -> list[str]:
    """Read-time notices for a STORED pooled MI result, for every surface that shows its stored tables (result view /
    PDF, Excel and Word exports, the teaching report text): records.historical_notices of the sealed record
    (SX151-MI-D7). The stored result, its tables, messages and digests are never modified."""
    if str(getattr(result, "kind", "")) != POOLED_KIND:
        return []
    rec = (getattr(result, "values", None) or {}).get("mi_pooled")
    if not isinstance(rec, dict):
        return []
    return [n for n in records.historical_notices(rec) if n not in (getattr(result, "messages", None) or [])]


def sensitivity_result(record: dict[str, Any], s: Any, spec: Any, ds: Any, title: str) -> AnalysisResult:
    """An AnalysisResult holding a SEALED sensitivity record (delta grid / complete case / alternative plan)."""
    body = records._clean(copy.deepcopy(record))
    body["record_digest"] = hashlib.sha256(json.dumps({k: v for k, v in body.items() if k != "record_digest"},
                                                      sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    status = _STATUS.get(body.get("status", "ok"), Status.FAILED)
    with numfmt.v14_profile():
        tables = sensitivity_tables(body)
        margin = margin_summary(body)
    msgs = [m for m in [body.get("message", ""), body.get("disclaimer", ""), body.get("label", ""), margin] if m]
    return AnalysisResult(
        kind=SENSITIVITY_KIND, title=title, engine=EngineInfo("R", "R", {"mice": ""}), script="",
        inputs={"production_key": spec.production_key, "spec": spec.to_dict(), "kind": body.get("kind", ""),
                "imputation_set": s.set_id},
        status=status, tables=tables, messages=msgs,
        values={"mi_sensitivity": body, "imputation_set": {"set_id": s.set_id, "manifest_sha256": s.manifest_sha256}})


def verify_sensitivity(body: dict[str, Any]) -> dict[str, Any]:
    want = body.get("record_digest")
    got = hashlib.sha256(json.dumps({k: v for k, v in body.items() if k != "record_digest"}, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()
    if not want or want != got:
        raise records.RecordError("sensitivity record digest mismatch: the stored record was altered")
    return copy.deepcopy(body)


def _f(x: Any, kind: str = "estimate") -> str:
    if x is None:
        return numfmt.MISSING
    return numfmt.fmt_num(records._num(x), kind=kind)


def _margin_reference(rec: dict[str, Any]) -> tuple[bool, Any]:
    """(reference scenario analysed ok?, its stored margin decision)."""
    ref = (rec.get("plan") or {}).get("reference", 0.0)
    row = next((r for r in rec.get("scenarios") or [] if r.get("status") == "ok" and r.get("delta") == ref), None)
    return (row is not None, None if row is None else row.get("margin_decision"))


def _has_margin(rec: dict[str, Any]) -> bool:
    return any("margin_decision" in r for r in rec.get("scenarios") or [])


def margin_summary(rec: dict[str, Any]) -> str:
    """v1.5.1 (G5-N2): one line stating each scenario's stored equivalence / noninferiority decision and whether it
    changes across the prespecified deltas; empty for records without margin decisions (older records, other routes)."""
    if rec.get("kind") != "delta" or not _has_margin(rec):
        return ""
    parts, seen = [], set()
    for r in rec["scenarios"]:
        d = r.get("margin_decision") if r.get("status") == "ok" else r.get("status")
        parts.append(f"delta = {_f(r['delta'])}: {d or numfmt.NONESTIMABLE}")
        if r.get("status") == "ok":
            seen.add(str(d))
    change = ("the decision CHANGES across the prespecified scenarios" if len(seen) > 1 else
              "the decision is the same in every analysed scenario")
    return f"Equivalence / noninferiority decision per scenario: {'; '.join(parts)} ({change})."


def sensitivity_tables(rec: dict[str, Any]) -> list[Table]:
    """Display tables of a sensitivity record (numbers through core.numfmt under the active policy). Delta grids of the
    equivalence / noninferiority routes (rows with a stored margin_decision, v1.5.1) get two additive columns: the
    scenario's margin decision and whether it differs from the reference scenario's (G5-N2); records without margin
    decisions display exactly as before."""
    kind = rec.get("kind")
    out: list[Table] = []
    if kind == "delta" and rec.get("scenarios"):
        margin = _has_margin(rec)
        ref_ok, ref_dec = _margin_reference(rec)
        rows = []
        for r in rec["scenarios"]:
            if r.get("status") != "ok":
                rows.append([_f(r["delta"]), r.get("status", ""), "", "", "", "", r.get("reason", "")]
                            + (["", ""] if margin else []))
                continue
            iv = numfmt.fmt_interval(records._num(r["estimate"]), records._num(r["ci_low"]), records._num(r["ci_high"]))
            row = [_f(r["delta"]), "ok", iv.estimate, f"[{iv.lower}, {iv.upper}]", _f(r["fmi"], "probability"),
                   numfmt.fmt_p(r["p"]), "yes" if r.get("significant") else "no"]
            if margin:
                dec = r.get("margin_decision")
                row += [str(dec) if dec else numfmt.NONESTIMABLE,
                        numfmt.NONESTIMABLE if not ref_ok else "yes" if dec != ref_dec else "no"]
            rows.append(row)
        cols = ["delta", "status", "estimate", "CI", "FMI", "p", "CI excludes null"]
        if margin:
            cols += ["margin decision", "margin decision differs from reference delta"]
        out.append(Table("Delta-adjusted scenarios (prespecified grid)", cols, rows))
        tip = rec.get("tipping") or {}
        trows = []
        for side in ("negative", "positive"):
            t = tip.get(side)
            if not isinstance(t, dict):
                continue
            if t.get("status") == "bracketed":
                trows.append([side, "bracketed", f"{_f(t['from'])} .. {_f(t['to'])}", _f(t["interpolated"]),
                              t.get("interpolation_label", "")])
            else:
                trows.append([side, t.get("status", ""), "", "", t.get("message", "")])
        if tip.get("status") == "no_reference":
            trows.append(["", "no_reference", "", "", tip.get("message", "")])
        if trows:
            out.append(Table("Tipping point (relative to the reference delta)",
                             ["direction", "status", "between analysed deltas", "interpolated delta", "note"], trows))
    if kind == "complete_case_comparison":
        rows = []
        for r in rec.get("rows", []):
            mi = numfmt.fmt_interval(records._num(r["mi_estimate"]), *[records._num(x) for x in r["mi_ci"]]) \
                if r.get("mi_estimate") is not None else None
            cc = numfmt.fmt_interval(records._num(r["cc_estimate"]), *[records._num(x) for x in r["cc_ci"]]) \
                if r.get("cc_estimate") is not None else None
            rows.append([r["term"], mi.estimate if mi else numfmt.NONESTIMABLE, f"[{mi.lower}, {mi.upper}]" if mi else "",
                         cc.estimate if cc else numfmt.NONESTIMABLE, f"[{cc.lower}, {cc.upper}]" if cc else ""])
        out.append(Table(f"Pooled MI (n = {rec.get('mi_rows')}) vs complete cases (n = {rec.get('cc_rows')}): "
                         "different samples", ["term", "MI estimate", "MI CI", "complete-case estimate",
                                               "complete-case CI"], rows))
    if kind == "alternative_plan" and rec.get("terms"):
        rows = [[t["term"], _f(t["estimate_a"]), _f(t["estimate_b"]), _f(t["difference"]), _f(t["fmi_a"], "probability"),
                 _f(t["fmi_b"], "probability"), numfmt.NONESTIMABLE if t["conclusion_agrees"] is None else
                 "yes" if t["conclusion_agrees"] else "no"] for t in rec["terms"]]
        la, lb = (rec.get("labels") or ["plan A", "plan B"])[:2]
        out.append(Table("Alternative imputation plan", ["term", f"estimate ({la})", f"estimate ({lb})", "difference",
                                                         f"FMI ({la})", f"FMI ({lb})", "conclusion agrees"], rows))
        md = rec.get("margin_decisions")
        if isinstance(md, dict):
            out.append(Table("Alternative imputation plan: equivalence / noninferiority decisions",
                             [f"decision ({la})", f"decision ({lb})", "decisions agree"],
                             [[str(md.get("decision_a") or numfmt.NONESTIMABLE),
                               str(md.get("decision_b") or numfmt.NONESTIMABLE),
                               numfmt.NONESTIMABLE if md.get("agree") is None else "yes" if md["agree"] else "no"]]))
    return out
