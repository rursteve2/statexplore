"""Typed pooled-result records (v1.5.0 M13; OD24): schema, integrity digest, version-aware reader and display.

A pooled record (statexplore.mi.routes.run) is the immutable stored value of a pooled MI analysis: pooled estimates
(default view), per-imputation estimates / SEs / status / warnings, within / between / total variance, m, df and its
convention, FMI, status and reason, sample flow, metric refusals, the exact identities of the imputation set / plan and
of the route (route id, capability id, pooling and routes versions) and the exact R code of the per-imputation fits.
It follows the conventions of core.typed_result (a NEW schema id, canonical JSON, execution-status vocabulary
ok / warning / invalid / nonestimable / failed / refused, records never re-derived over), but is its own schema: pooled
results are not AnalysisResult tables, so the inherited typed kinds and their inventories are untouched.

Numbers are stored unrounded; every displayed number goes through statexplore.core.numfmt.
"""
from __future__ import annotations

import copy
import math
from typing import Any

from ..core import numfmt
from ..core.identity import canonical, digest
from .pooling import REASONS as _POOL_REASONS
from .routes import RESULT_SCHEMA, RESULT_SCHEMA_V11

READABLE = (RESULT_SCHEMA, RESULT_SCHEMA_V11)       # 1.1 = v1.6.0 records with custom contrasts (I07)
SENSITIVITY_READABLE = ("sx-mi-sensitivity/1.0",)
STATUSES = ("ok", "warning", "invalid", "nonestimable", "failed", "refused", "partial")


class RecordError(ValueError):
    pass


def _clean(x: Any) -> Any:
    """JSON-safe copy: NaN never stored (None), infinities spelled out."""
    if isinstance(x, float):
        if math.isnan(x):
            return None
        if math.isinf(x):
            return "Inf" if x > 0 else "-Inf"
        return x
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    return x


def seal(record: dict[str, Any]) -> dict[str, Any]:
    """Freeze a pooled record for storage: JSON-safe copy plus the SHA-256 of its canonical JSON (without the seal)."""
    if record.get("schema") not in READABLE:
        raise RecordError(f"not a pooled MI record (schema {record.get('schema')!r})")
    if record.get("status") not in STATUSES:
        raise RecordError(f"unknown status {record.get('status')!r}")
    body = _clean({k: v for k, v in record.items() if k != "record_digest"})
    canonical(body)          # raises on anything without a canonical encoding
    body["record_digest"] = digest({k: v for k, v in body.items() if k != "record_digest"})
    return body


def verify(record: Any) -> dict[str, Any]:
    """Version-aware reader: only known schemas, intact digest; returns a deep copy (stored values are never edited
    or re-derived; a correction is a read-time notice)."""
    if not isinstance(record, dict):
        raise RecordError("record is not a mapping")
    schema = record.get("schema")
    if schema not in READABLE:
        raise RecordError(f"unknown pooled-record schema {schema!r}: preserved, not interpreted")
    want = record.get("record_digest")
    if not want:
        raise RecordError("record has no digest (not sealed)")
    got = digest({k: v for k, v in record.items() if k != "record_digest"})
    if got != want:
        raise RecordError("record digest mismatch: the stored pooled result was altered")
    return copy.deepcopy(record)


def _num(x: Any) -> Any:
    if x == "Inf":
        return math.inf
    if x == "-Inf":
        return -math.inf
    return x


def _ci(est: Any, lo: Any, hi: Any) -> tuple[str, str]:
    iv = numfmt.fmt_interval(_num(est), _num(lo), _num(hi))
    return iv.estimate, numfmt.bracket(iv.lower, iv.upper, _num(lo), _num(hi))


def _p(x: dict[str, Any], p: str = "p", lp: str = "log_p", refs: tuple[float, ...] = ()) -> str:
    if x.get(p) is None:
        return numfmt.NONESTIMABLE
    return numfmt.fmt_p(x[p], log10_p=None if x.get(lp) is None else x[lp] / math.log(10), refs=refs)


def _scalar_row(label: list[str], x: dict[str, Any]) -> list[str]:
    if x.get("status") != "ok":
        return label + [numfmt.NONESTIMABLE, "", "", "", "", str(x.get("status", "")) + (
            f" ({x.get('reason')})" if x.get("reason") else "")]
    est, ci = _ci(x["qbar"], x["ci_low"], x["ci_high"])
    return label + [est, numfmt.fmt_num(x["se"], kind="se"), ci, numfmt.fmt_num(_num(x["df"]), kind="df"), _p(x),
                    "ok"]


def _extra_tables(record: dict[str, Any]) -> dict[str, Any]:
    """v1.5.1 (SX150-AUD-013): the stored margin test, named contrasts, ANOVA marginal means / pairwise contrasts and
    MI-R17 predictions on the standard display path (screen tables, stored AnalysisResult tables, exports). Values are
    the stored ones, only formatted; records without these fields display exactly as before."""
    out: dict[str, Any] = {}
    lvl = numfmt.fmt_level(record.get("level", 0.95))
    mt = record.get("margin_test")
    if isinstance(mt, dict):
        if mt.get("status") != "ok":
            out["margin_test"] = {"columns": ["test", "status", "reason"],
                                  "rows": [[str(record.get("production_key")), str(mt.get("status", "")),
                                            str(mt.get("reason", ""))]]}
        elif mt.get("test") == "TOST":
            cl = numfmt.fmt_level(mt["ci_level"])
            a_ref = (float(mt["alpha"]),)     # SX151-FIX2-F2: a p is never shown at / across the user's alpha
            q = next((t.get("qbar") for t in record.get("terms") or [] if t.get("qbar") is not None), mt["ci_low"])
            _, ci = _ci(q, mt["ci_low"], mt["ci_high"])
            out["margin_test"] = {
                "columns": ["test", "lower margin", "upper margin", "alpha", "p (lower: diff > lower margin)",
                            "p (upper: diff < upper margin)", "p (TOST)", f"{cl} CI (1 - 2 alpha)", "decision"],
                "rows": [["TOST (pooled)", numfmt.fmt_num(mt["lower_margin"]), numfmt.fmt_num(mt["upper_margin"]),
                          numfmt.fmt_num(mt["alpha"], kind="probability"), _p(mt, "p_lower", "log_p_lower", a_ref),
                          _p(mt, "p_upper", "log_p_upper", a_ref),
                          numfmt.fmt_p(mt["p_tost"], log10_p=max(mt["log_p_lower"], mt["log_p_upper"]) / math.log(10),
                                       refs=a_ref),
                          ci, str(mt.get("decision", ""))]]}
        else:
            bl = numfmt.fmt_level(mt["bound_level"])
            hb = mt.get("direction") == "higher_better"
            out["margin_test"] = {
                "columns": ["test", "margin", "direction", "alpha", "p (one-sided)",
                            f"{bl} one-sided {'lower' if hb else 'upper'} bound", "decision"],
                "rows": [["noninferiority (pooled)", numfmt.fmt_num(mt["margin"]),
                          "higher is better (H1: diff > margin)" if hb else "lower is better (H1: diff < margin)",
                          numfmt.fmt_num(mt["alpha"], kind="probability"), _p(mt, refs=(float(mt["alpha"]),)),
                          numfmt.fmt_num(_num(mt["decision_bound"])), str(mt.get("decision", ""))]]}
    cons = record.get("contrasts") or []
    if cons:
        cols = ["contrast", "estimate", "SE", f"{lvl} CI", "df", "p", "status"]
        out["contrasts"] = {"columns": cols, "rows": [_scalar_row([str(c.get("name", ""))], c) for c in cons]}
    emm = record.get("marginal_means") or []
    if emm:
        out["marginal_means"] = {"columns": ["factor", "category", "estimate", "SE", f"{lvl} CI", "df", "p", "status"],
                                 "rows": [_scalar_row([str(f["factor"]), str(m.get("category", ""))], m)
                                          for f in emm for m in f.get("means", [])]}
        rows = []
        for f in emm:
            adj = f.get("adjust") or ("holm" if any("p_holm" in x for x in f.get("pairwise", [])) else "none")
            for x in f.get("pairwise", []):
                key = "p_adjusted" if "p_adjusted" in x else f"p_{adj}"
                pa = numfmt.fmt_p(x[key]) if x.get(key) is not None else (
                    "not adjusted" if adj == "none" else numfmt.NONESTIMABLE)
                rows.append(_scalar_row([str(f["factor"]), str(x.get("contrast", ""))], x)[:-1]
                            + [pa, str(f.get("adjustment", "")), str(x.get("status", ""))])
        out["pairwise"] = {"columns": ["factor", "contrast", "estimate", "SE", f"{lvl} CI", "df", "p (unadjusted)",
                                       "p (adjusted)", "adjustment", "status"], "rows": rows}
    out.update(_custom_tables(record))
    al = record.get("aligned_summary")           # v1.6.0 I06 (descriptive aligned summary of EFA after MI)
    if isinstance(al, dict) and al.get("loadings"):
        ref = (record.get("reference") or {}).get("loadings") or {}
        out["efa_loadings"] = {"columns": ["item:factor", "aligned mean loading (descriptive)", "between-imputation SD",
                                           "reference (average correlation matrix)"],
                               "rows": [[k, numfmt.fmt_num(v), numfmt.fmt_num(al["between_sd"].get(k)),
                                         numfmt.fmt_num(ref.get(k))] for k, v in al["loadings"].items()]}
    preds = record.get("predictions") or []
    if isinstance(preds, list) and preds:
        rows = []
        for x in preds:
            vals = ", ".join(f"{k} = {v if isinstance(v, str) else numfmt.fmt_param(v)}"
                             for k, v in (x.get("values") or {}).items())
            if x.get("status") != "ok":
                rows.append([vals, numfmt.NONESTIMABLE, "", "", "", str(x.get("status", ""))])
                continue
            le, lci = _ci(x.get("link_estimate"), _num(x["ci_low"]) + float(x.get("offset") or 0.0),
                          _num(x["ci_high"]) + float(x.get("offset") or 0.0))
            r = x.get("response") or {}
            re_, rci = _ci(r.get("estimate"), r.get("ci_low"), r.get("ci_high"))
            rows.append([vals, le, lci, re_, rci, "ok" + (" (overflow: see note)" if r.get("overflow") else "")])
        out["predictions"] = {"columns": ["grid row", "link estimate", f"link {lvl} CI", "response estimate",
                                          f"response {lvl} CI", "status"], "rows": rows}
    return out


def _custom_tables(record: dict[str, Any]) -> dict[str, Any]:
    """v1.6.0 I07: term identities, custom contrasts (with sidedness, null, adjusted p and ratio), custom joint tests
    and margin decisions of a schema-1.1 record (stored values, only formatted)."""
    cu = record.get("custom")
    if not isinstance(cu, dict):
        return {}
    out: dict[str, Any] = {}
    if cu.get("status") not in (None, "ok"):
        out["custom_contrasts"] = {"columns": ["contrast", "status", "reason"],
                                   "rows": [["(all custom contrasts)", str(cu.get("status")),
                                             f"{cu.get('reason', '')} [{cu.get('capability_id', '')}]"]]}
        return out
    lvl = numfmt.fmt_level(cu.get("level", record.get("level", 0.95)))
    ids = cu.get("term_identities") or []
    if ids:
        rows = []
        for e in ids:
            refs = "; ".join(f"{f['variable']}: reference {f['reference']}" if f.get("reference") is not None
                             else f"{f['variable']}: sum-to-zero" for f in e.get("factors") or [])
            rows.append([str(e.get("display", "")), str(e.get("id", "")), str(e.get("model_term", "")),
                         str(e.get("coding", "")), refs])
        out["term_identities"] = {"columns": ["coefficient", "stable id", "model term", "coding", "reference"],
                                  "rows": rows}
    cons = cu.get("contrasts") or []
    if cons:
        adj = cu.get("adjust", "holm")
        rows = []
        for c in cons:
            w = ", ".join(f"{numfmt.fmt_param(v)} x {k}" for k, v in (c.get("weights_display") or {}).items())
            alt = c.get("alternative", "two.sided")
            if c.get("status") != "ok":
                rows.append([str(c.get("label", c.get("id", ""))), w, numfmt.fmt_param(c.get("null", 0.0)), alt,
                             numfmt.NONESTIMABLE, "", "", "", "", "", "",
                             f"{c.get('status')} [{c.get('capability_id') or c.get('reason', '')}]"])
                continue
            est, ci = _ci(c["qbar"], c["ci_low"], c["ci_high"])
            pa = (numfmt.fmt_p(c["p_adjusted"], log10_p=c["log_p_adjusted"] / math.log(10))
                  if c.get("p_adjusted") is not None else numfmt.NONESTIMABLE)
            ratio = ""
            if isinstance(c.get("ratio"), dict):
                r = c["ratio"]
                ri = numfmt.fmt_interval(_num(r["estimate"]), _num(r["ci_low"]), _num(r["ci_high"]))
                ratio = f"{r['name']} {ri.estimate} " + numfmt.bracket(ri.lower, ri.upper, _num(r["ci_low"]),
                                                                       _num(r["ci_high"]))
            rows.append([str(c.get("label", c.get("id", ""))), w, numfmt.fmt_param(c.get("null", 0.0)), alt, est,
                         numfmt.fmt_num(c["se"], kind="se"), ci, numfmt.fmt_num(_num(c["df"]), kind="df"),
                         numfmt.fmt_num(c["fmi"], kind="probability"), _p(c), pa, "ok" + (f"; {ratio}" if ratio else "")])
        out["custom_contrasts"] = {
            "columns": ["contrast", "weights", "null", "alternative", "estimate", "SE",
                        f"{lvl} CI (two-sided) / one-sided bound", "df", "FMI", "p", f"p ({adj}-adjusted)", "status"],
            "rows": rows}
        dec = []
        for c in cons:
            md = c.get("margin_decision")
            if not isinstance(md, dict):
                continue
            label = str(c.get("label", c.get("id", "")))
            if md.get("status") != "ok":
                dec.append([label, "", "", "", "", "", f"{md.get('status')} ({md.get('reason', '')})"])
            elif md["type"] == "equivalence":
                a = (float(md["alpha"]),)
                _, ci = _ci(c["qbar"], md["ci_low"], md["ci_high"])
                dec.append([label, f"equivalence [{numfmt.fmt_param(md['lower'])}, {numfmt.fmt_param(md['upper'])}]",
                            numfmt.fmt_num(md["alpha"], kind="probability"),
                            numfmt.fmt_p(md["p_tost"], log10_p=md["log_p_tost"] / math.log(10), refs=a),
                            f"{numfmt.fmt_level(md['ci_level'])} CI {ci}", "not multiplicity-adjusted",
                            str(md["decision"])])
            else:
                a = (float(md["alpha"]),)
                hb = md["direction"] == "higher_better"
                dec.append([label, f"noninferiority, margin {numfmt.fmt_param(md['margin'])} ("
                            + ("higher is better" if hb else "lower is better") + ")",
                            numfmt.fmt_num(md["alpha"], kind="probability"), _p(md, refs=a),
                            f"{numfmt.fmt_level(md['bound_level'])} one-sided {'lower' if hb else 'upper'} bound "
                            + numfmt.fmt_num(_num(md["decision_bound"])), "not multiplicity-adjusted",
                            str(md["decision"])])
        if dec:
            out["margin_decisions"] = {"columns": ["contrast", "decision rule", "alpha", "p (decision)", "bound",
                                                   "multiplicity", "decision"], "rows": dec}
    js = cu.get("joint_tests") or []
    if js:
        rows = []
        for j in js:
            if j.get("status") != "ok":
                rows.append([str(j.get("label", j.get("id", ""))), str(j.get("method", "")),
                             ", ".join(j.get("rows") or []), numfmt.NONESTIMABLE, "", "", "",
                             f"{j.get('status')} [{j.get('capability_id') or j.get('reason', '')}]"])
                continue
            rows.append([str(j.get("label", j.get("id", ""))), str(j.get("method", "")),
                         ", ".join(j.get("rows") or []), numfmt.fmt_num(j.get("F"), kind="stat"),
                         numfmt.fmt_num(j.get("df1"), kind="df"), numfmt.fmt_num(_num(j.get("df2")), kind="df"),
                         numfmt.fmt_p(j.get("p"), log10_p=None if j.get("log_p") is None else j["log_p"] / math.log(10)),
                         "ok"])
        out["custom_joint_tests"] = {"columns": ["joint test", "method", "rows (coefficients / contrasts)", "F", "df1",
                                                 "df2", "p", "status"], "rows": rows}
    return out


def display(record: dict[str, Any]) -> dict[str, Any]:
    """Display tables (formatted only through core.numfmt; raw values stay in the record): the pooled table (default
    view), the variance components, the per-imputation estimates, joint tests, and every refusal / note."""
    out: dict[str, Any] = {"title": f"Pooled analysis ({record.get('production_key')}, m = {record.get('m')})",
                           "status": record.get("status"), "message": record.get("message", "")}
    terms = record.get("terms") or []
    if terms:
        rows = []
        for t in terms:
            if t.get("status") != "ok":
                rows.append([t["term"], numfmt.NONESTIMABLE, "", "", "", "", "", t.get("reason", "")])
                continue
            iv = numfmt.fmt_interval(_num(t["qbar"]), _num(t["ci_low"]), _num(t["ci_high"]))
            lp10 = t["log_p"] / math.log(10) if t.get("log_p") is not None else None
            row = [t["term"], iv.estimate, numfmt.fmt_num(t["se"], kind="se"),
                   numfmt.bracket(iv.lower, iv.upper, _num(t["ci_low"]), _num(t["ci_high"])),
                   numfmt.fmt_num(_num(t["df"]), kind="df"), numfmt.fmt_num(t["fmi"], kind="probability"),
                   numfmt.fmt_p(t["p"], log10_p=lp10), iv.warning or ""]
            if t.get("ratio"):
                r = t["ratio"]
                ri = numfmt.fmt_interval(_num(r["estimate"]), _num(r["ci_low"]), _num(r["ci_high"]))
                row.append(f"{r['name']} {ri.estimate} "
                           + numfmt.bracket(ri.lower, ri.upper, _num(r["ci_low"]), _num(r["ci_high"])))
            rows.append(row)
        lvl = numfmt.fmt_level(record.get("level", 0.95))
        alt = record.get("alternative") or "two.sided"
        ci_col, p_col = (f"{lvl} CI", "p") if alt == "two.sided" else (
            f"{lvl} one-sided CI ({alt})", f"p (one-sided, {alt})")
        out["pooled"] = {"columns": ["term", "estimate", "SE", ci_col, "df", "FMI", p_col, "display note"]
                         + (["ratio"] if record.get("ratio_name") else []), "rows": rows}
        out["variance"] = {"columns": ["term", "within (ubar)", "between (b)", "total (t)", "riv", "lambda", "FMI"],
                           "rows": [[t["term"], *numfmt.fmt_many([t["ubar"], t["b"], t["t"]], kind="se"),
                                     numfmt.fmt_num(t["riv"], kind="ratio"),
                                     numfmt.fmt_num(t["lambda"], kind="probability"),
                                     numfmt.fmt_num(t["fmi"], kind="probability")]
                                    for t in terms if t.get("status") == "ok"]}
    per = record.get("per_imputation") or []
    if per:
        names = [t["term"] for t in terms]
        out["per_imputation"] = {"columns": ["imputation", "status"] + names, "rows": [
            [str(p["imputation"]), p["status"]] + [numfmt.fmt_num(p.get("estimates", {}).get(n)) if p.get("estimates")
                                                   else numfmt.MISSING for n in names]
            for p in per]}
    tests = (record.get("joint_tests") or []) + (record.get("term_tests") or [])
    if tests:
        out["joint_tests"] = {"columns": ["test", "method", "F", "df1", "df2", "p", "status"], "rows": [
            [x.get("name") or x.get("term"), x.get("method", ""),
             numfmt.fmt_num(x.get("F"), kind="stat") if x.get("F") is not None else numfmt.NONESTIMABLE,
             numfmt.fmt_num(x.get("df1"), kind="df"), numfmt.fmt_num(_num(x.get("df2")), kind="df"),
             numfmt.fmt_p(x.get("p"), log10_p=None if x.get("log_p") is None else x["log_p"] / math.log(10)),
             x.get("status", "")] for x in tests]}
    out.update(_extra_tables(record))
    out["refusals"] = [f"{m['capability_id']}: {m['reason']}" for m in record.get("metric_refusals") or []]
    out["notes"] = list(record.get("notes") or [])
    # v1.5.1 (G5-N1): a withheld joint / term test states its reason in words (the table shows only the status)
    for x in tests:
        if x.get("status", "ok") != "ok" and x.get("reason"):
            out["notes"].append(f"{x.get('name') or x.get('term')}: {x['status']} ({x['reason']}): "
                                f"{x.get('message') or _POOL_REASONS.get(x['reason'], x['reason'])}")
    if isinstance(record.get("margin_test"), dict) and terms:
        out["notes"].append("The p value and CI in the pooled-estimates table are the ordinary test of a difference of "
                            "0; the equivalence / noninferiority conclusion is the margin test table (component tests "
                            "against the predeclared margins). Nonsignificance of the ordinary test is never "
                            "equivalence.")
    over = [t["term"] for t in terms if isinstance(t.get("ratio"), dict) and t["ratio"].get("overflow")]
    if over:
        out["notes"].append(f"Back-transformed value(s) of {', '.join(over)} exceed the double-precision range and are "
                            "shown as Inf; the link-scale values are exact (pooled table estimate / CI).")
    cu = record.get("custom")
    if isinstance(cu, dict):
        out["notes"].extend(str(n) for n in cu.get("notes") or [])
    out["notes"].extend(historical_notices(record))
    ident = record.get("identity") or {}
    out["provenance"] = (f"route {record.get('route_id')} ({record.get('capability_id')}); imputation set "
                         f"{ident.get('set_id') or '?'} / plan {ident.get('plan_id') or '?'}; "
                         f"{record.get('pooling_version')}; routes {record.get('routes_version') or '?'}; "
                         f"complete-data df: {record.get('df_convention', '')}")
    return out


V150_ROUTES_VERSION = "v1.5.0-pool-1"   # the routes version every StatExplore 1.5.0 pooled record carries
# production analyses with a selectable alternative (= routes._ALT_KEYS; asserted equal by tests/test_v151_fix2.py)
V150_ALT_KEYS = ("t_one_sample", "t_independent", "t_welch", "t_paired", "prop_one")


def historical_notices(record: dict[str, Any]) -> list[str]:
    """Read-time notices for a pooled record stored by StatExplore 1.5.0 (routes version v1.5.0-pool-1; v1.5.1
    SX151-FIX2-F7). The stored values are never edited or re-derived; the notice says how to read them. v1.5.0 did not
    apply a selected one-sided alternative (SX150-AUD-007): its record has no record-level `alternative`, while the
    spec it stores names one, and its p value and interval are the two-sided ones."""
    if not isinstance(record, dict) or record.get("routes_version") != V150_ROUTES_VERSION \
            or record.get("alternative"):
        return []
    if record.get("production_key") not in V150_ALT_KEYS or record.get("status") not in ("ok", "warning"):
        return []      # no p value / interval is shown, or the analysis has no alternative option
    if not any(isinstance(t, dict) and t.get("status") == "ok" for t in record.get("terms") or []):
        return []
    spec = record.get("spec")
    opts = spec.get("options") if isinstance(spec, dict) else None
    alt = str((opts.get("alternative") if isinstance(opts, dict) else None) or "two.sided")
    if alt not in ("greater", "less"):
        return []
    return [f"Read-time notice (StatExplore 1.5.1, SX150-AUD-007): this pooled result was stored by StatExplore 1.5.0, "
            f"which did not apply the selected one-sided alternative ('{alt}'). The p value and interval shown are the "
            "stored TWO-SIDED ones, not the one-sided test that was selected; the stored values are unchanged. Run the "
            "analysis again on the same imputation set in StatExplore 1.5.1 for the one-sided result."]
