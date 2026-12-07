"""Result binding checks for the Studio (EXT-A4-07, Studio side).

The shared verifier `core.binding.verify_result` (data identity at fit time, script, analysed rows, plot-data
binding) must return "verified"; on top of it the Studio applies its own exact rule: the stored plot data must name THIS
result and exactly its analysed rows and n, with no exemption for missing or partial bindings (a historical result
without a binding is not drawn; it is never refitted).

Alpha.6 (EXT-A4-07 reopened): the Studio does not rely on the shared verifier alone. `sample_problems` requires, for
every result the Studio draws, predicts from, compares or turns into a table plot:

* the data identity recorded at fit time (content and view id, CURRENT identity schema);
* the PRESENT script fingerprint (`script_sha256`) equal to the SHA-256 of the result's own script: a missing
  fingerprint is unverifiable (refused), a different one is a mismatch;
* complete sample metadata: n used (a positive integer), the analysed-row fingerprint, the sample-flow count equal to n
  when a sample flow is recorded, the fit identity (rows / response / design fingerprints and n = n used) for the
  analysis kinds whose producer records one, and the sample / partition identity of survey and validation tables
  (`table_sample_problems`).

Historical results without these records still load and display their tables; the Studio does not draw them.
"""
from __future__ import annotations

import hashlib
from typing import Any

# analysis kinds whose producer records the fit identity (sx_identity: rows, response, design, groups, n)
FIT_IDENTITY_KINDS = ("lm", "lm_robust", "logistic", "glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma",
                      "mixed_model")
_FIT_PARTS = ("rows", "response", "design")
SAMPLE_SCHEMA = 1           # values["sample_identity"] of survey / validation results (written since Alpha.6)
HISTORICAL = "historical result: it loads, but the Studio does not draw it (run the analysis again)"


def _values(result) -> dict[str, Any]:
    v = getattr(result, "values", None)
    return v if isinstance(v, dict) else {}


def rows_identity(result) -> Any:
    v = _values(result)
    flow = v.get("sample_flow") if isinstance(v.get("sample_flow"), dict) else {}
    ident = v.get("identity") if isinstance(v.get("identity"), dict) else {}
    return flow.get("row_positions_sha256") or ident.get("rows")


def _int(v: Any) -> int | None:
    if isinstance(v, bool) or v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f.is_integer() else None


def provenance_problems(result) -> list[str]:
    """The data identity at fit time and the PRESENT, matching script fingerprint ([] = verified)."""
    from ..core.identity import IDENTITY_SCHEMA

    v = _values(result)
    prov = v.get("analysis_provenance")
    if not isinstance(prov, dict) or not prov.get("content_id") or not prov.get("view_id"):
        return ["no data identity was recorded at fit time (" + HISTORICAL + ")"]
    if prov.get("identity_schema") != IDENTITY_SCHEMA:
        return [f"the data identity uses identity schema {prov.get('identity_schema')!r}, not {IDENTITY_SCHEMA} ("
                + HISTORICAL + ")"]
    sha = prov.get("script_sha256")
    if not isinstance(sha, str) or not sha:
        return ["no script fingerprint is recorded with the data identity: the result's code cannot be verified ("
                + HISTORICAL + ")"]
    if sha != hashlib.sha256((getattr(result, "script", "") or "").encode("utf-8")).hexdigest():
        return ["the result's script differs from the script fingerprint recorded with its data identity"]
    return []


def sample_problems(result) -> list[str]:
    """EXT-A4-07: provenance + complete sample metadata of a fitted result ([] = complete and consistent)."""
    bad = provenance_problems(result)
    v = _values(result)
    n = _int(getattr(result, "n_used", None))
    if n is None or n <= 0:
        bad.append(f"the result records no valid analysed n ({getattr(result, 'n_used', None)!r})")
    if not rows_identity(result):
        bad.append("no analysed-row fingerprint is recorded")
    flow = v.get("sample_flow")
    if isinstance(flow, dict) and flow.get("row_positions_sha256"):
        if _int(flow.get("analysed_rows")) != n:
            bad.append(f"the sample flow records {flow.get('analysed_rows')!r} analysed rows, the result used {n}")
    if getattr(result, "kind", None) in FIT_IDENTITY_KINDS:
        ident = v.get("identity")
        if not isinstance(ident, dict) or any(not ident.get(k) for k in _FIT_PARTS):
            bad.append("the fit identity (rows, response and design fingerprints) is not recorded")
        elif _int(ident.get("n")) != n:
            bad.append(f"the fit identity records n {ident.get('n')!r}, the result used {n}")
    return bad


def table_sample_problems(result) -> list[str]:
    """EXT-A4-07 / REQ-11: survey and validation tables (no plot data): provenance + `values["sample_identity"]`
    (schema 1: n = n used, the analysed-row fingerprint, and the partition fingerprint of a validation split)."""
    bad = provenance_problems(result)
    n = _int(getattr(result, "n_used", None))
    if n is None or n <= 0:
        bad.append(f"the result records no valid analysed n ({getattr(result, 'n_used', None)!r})")
    si = _values(result).get("sample_identity")
    if not isinstance(si, dict) or si.get("schema") != SAMPLE_SCHEMA:
        return bad + ["no sample identity (analysed rows, n, partition) is recorded with this result (" + HISTORICAL
                      + ")"]
    if not isinstance(si.get("rows"), str) or len(si["rows"]) != 64:
        bad.append("the sample identity has no analysed-row fingerprint")
    if _int(si.get("n")) != n:
        bad.append(f"the sample identity records n {si.get('n')!r}, the result used {n}")
    if getattr(result, "kind", None) in ("cross_validation", "holdout_evaluation"):
        part = si.get("partition")
        if not isinstance(part, str) or len(part) != 64:
            bad.append("the sample identity has no partition (fold / holdout) fingerprint")
    v = _values(result)
    if getattr(result, "kind", None) in ("cross_validation", "holdout_evaluation") or "partition" in v:
        # EXT-A4-21: the fold / holdout roster R actually used must have passed discovery.partition's checks; the
        # verified roster is the single source of the partition identity (analysis/validation.py)
        part, pid = v.get("partition"), v.get("partition_identity")
        if not isinstance(part, dict) or part.get("verified") is not True:
            bad.append("the validation split (fold / holdout roster) is not verified, so the result is not drawn")
        elif not isinstance(pid, str) or len(pid) != 64 or pid != part.get("identity"):
            bad.append("the verified partition identity is missing or differs from the recorded roster")
    return bad


def verify_binding(result) -> list[str]:
    """[] when the stored plot data is bound to exactly this result: result id, analysed-row fingerprint, n, and the
    result's own provenance and sample metadata are complete (EXT-A4-07)."""
    v = _values(result)
    pd_ = v.get("plot_data")
    if not isinstance(pd_, dict) or pd_.get("status") != "ok":
        return ["the result has no usable stored plot data"]
    b = pd_.get("binding")
    if not isinstance(b, dict):
        return ["the stored plot data is not bound to its result (no binding record): it is not drawn; run the "
                "analysis again for a bound result"]
    bad = []
    if b.get("result_id") != result.id:
        bad.append(f"the stored plot data belongs to result {b.get('result_id')!r}, not {result.id!r}")
    rows = rows_identity(result)
    if not rows or b.get("rows") != rows:
        bad.append("the stored plot data was computed from other analysed rows than this result's")
    if _int(pd_.get("n")) is None or pd_.get("n") != result.n_used:
        bad.append(f"the stored plot data has n {pd_.get('n')}, the result used {result.n_used}")
    if set(b) - {"result_id", "rows"}:
        bad.append("the binding record has unknown fields")
    bad += [q for q in sample_problems(result) if q not in bad]
    from ..core.binding import verify_result as shared

    verdict = shared(result)
    if not verdict.ok:
        bad += [q for q in verdict.problems if q not in bad]
    return bad


def verify_result(result) -> tuple[list[str], list[str]]:
    """(problems, checks performed): the binding, then the result-level plot-data verification."""
    from ..analysis import plots as std

    bad = verify_binding(result)
    rep_bad, done = std.verify_report(result)
    return bad + [b for b in rep_bad if b not in bad], ["bound to this result, its analysed rows and n; data identity "
                                                        "and script fingerprint recorded at fit time"] + done
