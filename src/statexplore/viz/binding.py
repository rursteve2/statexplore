"""Result binding checks for the Studio (EXT-A4-07, Studio side).

The shared verifier `core.binding.verify_result` (data identity at fit time, script, analysed rows, plot-data
binding) must return "verified"; on top of it the Studio applies its own exact rule: the stored plot data must name THIS result and exactly its analysed rows and n, with no
exemption for missing or partial bindings (a historical result without a binding is not drawn; it is never refitted).
"""
from __future__ import annotations

from typing import Any


def rows_identity(result) -> Any:
    v = result.values if isinstance(result.values, dict) else {}
    return (v.get("sample_flow") or {}).get("row_positions_sha256") or (v.get("identity") or {}).get("rows")


def verify_binding(result) -> list[str]:
    """[] when the stored plot data is bound to exactly this result: result id, analysed-row fingerprint, n."""
    v = result.values if isinstance(result.values, dict) else {}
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
    if b.get("rows") != rows:
        bad.append("the stored plot data was computed from other analysed rows than this result's")
    if pd_.get("n") != result.n_used:
        bad.append(f"the stored plot data has n {pd_.get('n')}, the result used {result.n_used}")
    if set(b) - {"result_id", "rows"}:
        bad.append("the binding record has unknown fields")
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
    return bad + [b for b in rep_bad if b not in bad], ["bound to this result, its analysed rows and n"] + done
