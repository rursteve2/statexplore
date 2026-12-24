"""v170/cfa (group B): explicit copy of a proposed EFA pattern (v1.6 workflow, analysis/factor.py `fa_efa`) into a new
CFA model, and the exploration / confirmation sample check.

* `efa_pattern(result)` reads the stored EFA pattern (items x factors, rotation, method) and offers a SUGGESTED
  assignment (largest absolute loading per item). The suggestion is only shown: nothing is copied from it implicitly.
* `copy_efa_to_cfa(result, ds, assignment, excluded=...)` builds the CFA from the user's explicit assignment
  {factor name: [items]}. Every EFA item must be either assigned or listed in `excluded` (never silently dropped); an
  item assigned to two factors is an explicit cross-loading; items keep their variable names and codes (no recoding,
  no reverse-scoring, no correlated errors added). The copy records the EFA's identity (result id, data content / view
  identity, items, pattern, its case rows when they can be established) and the CFA dataset's identity in the model
  meta (`efa_source`; meta is not part of the model hash).
* `exploration_check(model, contract)` (called by cfa.enrich after a fit) warns when the CFA analyses cases that were
  used for the EFA: then the CFA is not an independent confirmation.
"""
from __future__ import annotations

from typing import Any

from .binding import data_identity
from .model import Param, SemModel, SemOptions
from .preflight import rows_sha256
from .refusals import SemRefused, declare

declare("sem.cfa.efa_source_invalid", "the result is not a usable exploratory factor analysis (EFA) result",
        "run an EFA (Factor analysis > Exploratory factor analysis) with item data and copy from its result")
declare("sem.cfa.efa_copy_incomplete", "the EFA -> CFA copy must place or explicitly exclude every EFA item; "
        "items are never dropped silently", "assign every item to a factor, or list it under 'excluded items'")
declare("sem.cfa.efa_copy_invalid", "the factor assignment of the EFA -> CFA copy is not valid",
        "name each factor once, use only items of the EFA, and give every factor at least one item")


def efa_pattern(result: Any) -> dict[str, Any]:
    if getattr(result, "kind", None) != "fa_efa":
        raise SemRefused("sem.cfa.efa_source_invalid", f"kind {getattr(result, 'kind', None)!r}")
    sup = ((result.values or {}).get("supplement") or {}).get("factor")
    items = [v["name"] for v in ((result.inputs or {}).get("variables") or {}).get("items", [])]
    if not isinstance(sup, dict) or not items or not sup.get("pattern"):
        raise SemRefused("sem.cfa.efa_source_invalid", "no stored pattern loadings")
    pattern = [list(r) if isinstance(r, list) else [r] for r in sup["pattern"]]
    if len(pattern) != len(items):
        raise SemRefused("sem.cfa.efa_source_invalid", "pattern rows do not match the items")
    m = int(sup.get("m") or len(pattern[0]))
    suggested: dict[str, list[str]] = {f"F{k + 1}": [] for k in range(m)}
    for it, row in zip(items, pattern):
        k = max(range(m), key=lambda j: abs(row[j]))
        suggested[f"F{k + 1}"].append(it)
    return {"items": items, "m": m, "pattern": pattern, "rotation": sup.get("rotation"), "method": sup.get("method"),
            "oblique": sup.get("oblique"), "phi": sup.get("phi"),
            "suggested": {k: v for k, v in suggested.items() if v},
            "suggestion_note": "SUGGESTION ONLY (largest absolute pattern loading per item; no salience cutoff): the "
                               "copy uses the assignment you confirm, never this suggestion implicitly"}


def efa_case_rows(result: Any, ds: Any) -> tuple[list[int] | None, str]:
    """The EFA's analysed rows (1-based imported row numbers) and how they were established."""
    sup = ((result.values or {}).get("supplement") or {}).get("factor") or {}
    mat = sup.get("matrix") or {}
    if mat.get("input") == "matrix":
        return None, "the EFA analysed a correlation / covariance matrix (no individual cases)"
    sc = sup.get("scores") or {}
    if sc.get("rows"):
        rows = sc["rows"] if isinstance(sc["rows"], list) else [sc["rows"]]
        return sorted(int(r) for r in rows), "rows stored with the EFA result (factor scores)"
    prov = (result.values or {}).get("analysis_provenance") or {}
    ident = data_identity(ds)
    if prov.get("view_id") and prov.get("view_id") == ident["view_id"]:
        items = efa_pattern(result)["items"]
        frame = ds.analysis_frame(items, filtered=True)
        mtype = ((result.inputs or {}).get("options") or {}).get("matrix", "pearson")
        keep = frame.notna().any(axis=1) if mtype == "pearson_pairwise" else frame.notna().all(axis=1)
        rows = ds.raw.index.get_indexer(frame.index[keep.to_numpy()]) + 1
        return sorted(int(r) for r in rows), ("reconstructed: " + ("rows with any item" if mtype == "pearson_pairwise"
                                              else "complete cases on the EFA items") + " in the same data view")
    return None, "not established (the EFA's data view is not the current one and it stored no rows)"


def copy_efa_to_cfa(result: Any, ds: Any, assignment: dict[str, list[str]], *, excluded: tuple[str, ...] = (),
                    options: SemOptions | None = None, title: str | None = None) -> SemModel:
    pat = efa_pattern(result)
    items = pat["items"]
    if not assignment or any(not isinstance(f, str) or not f.strip() for f in assignment):
        raise SemRefused("sem.cfa.efa_copy_invalid", "every factor needs a name")
    placed: list[str] = []
    for f, its in assignment.items():
        if not its:
            raise SemRefused("sem.cfa.efa_copy_invalid", f"factor {f!r} has no items")
        for it in its:
            if it not in items:
                raise SemRefused("sem.cfa.efa_copy_invalid", f"{it!r} is not an item of the EFA")
            if its.count(it) > 1:
                raise SemRefused("sem.cfa.efa_copy_invalid", f"{it!r} listed twice for {f!r}")
            placed.append(it)
    bad_ex = [x for x in excluded if x not in items]
    if bad_ex:
        raise SemRefused("sem.cfa.efa_copy_invalid", f"excluded items not in the EFA: {bad_ex}")
    both = sorted(set(excluded) & set(placed))
    if both:
        raise SemRefused("sem.cfa.efa_copy_invalid", f"items both assigned and excluded: {both}")
    missing = [x for x in items if x not in placed and x not in excluded]
    if missing:
        raise SemRefused("sem.cfa.efa_copy_incomplete", ", ".join(missing))
    params = tuple(Param("=~", f, it) for f, its in assignment.items() for it in its)
    cross = sorted({it for it in placed if placed.count(it) > 1})
    rows, basis = efa_case_rows(result, ds)
    prov = (result.values or {}).get("analysis_provenance") or {}
    src = {"result_id": result.id, "kind": result.kind, "title": result.title, "created_at": result.created_at,
           "method": pat["method"], "rotation": pat["rotation"], "m": pat["m"], "items": items,
           "pattern": pat["pattern"], "assignment": {k: list(v) for k, v in assignment.items()},
           "excluded": list(excluded), "cross_loadings": cross,
           "efa_data_identity": {"content_id": prov.get("content_id"), "view_id": prov.get("view_id")},
           "cfa_data_identity_at_copy": data_identity(ds), "case_rows": rows,
           "case_rows_sha256": rows_sha256(rows) if rows is not None else None, "case_rows_basis": basis,
           "n_cases": len(rows) if rows is not None else result.n_used, "imported_rows": int(len(ds.raw)),
           "note": "explicit copy of the confirmed assignment; items keep their names and codes (no recoding, no "
                   "reverse-scoring, no residual covariances added); excluded items are listed"}
    model = SemModel(params, options=options or SemOptions(),
                     meta={"title": title or f"CFA from EFA {result.title}", "efa_source": src})
    from .syntax import emit

    return model.with_meta(source_syntax=emit(model)).validate()


def exploration_check(model: SemModel, contract: dict[str, Any]) -> dict[str, Any] | None:
    src = (model.meta or {}).get("efa_source")
    if not src:
        return None
    cfa_rows = set((contract.get("sample") or {}).get("case_rows") or [])
    di = contract.get("data_identity") or {}
    same_content = bool(src.get("efa_data_identity", {}).get("content_id")) and \
        src["efa_data_identity"]["content_id"] == di.get("content_id")
    out: dict[str, Any] = {"efa_result_id": src.get("result_id"), "same_data_content": same_content,
                           "efa_rows_basis": src.get("case_rows_basis"), "cfa_n": len(cfa_rows)}
    rows = src.get("case_rows")
    imported = (contract.get("preflight") or {}).get("imported_n")
    # case identity = the row of the imported data (the privacy-safe case key, see preflight.case_rows); values may have
    # been edited since the EFA (content identity differs) while the cases stay the same rows (review B P4)
    same_cases = same_content or (src.get("imported_rows") is not None and src.get("imported_rows") == imported
                                  and bool(src.get("efa_data_identity", {}).get("content_id")))
    out["case_key"] = "row number of the imported data"
    if rows is not None and same_cases:
        ov = cfa_rows & set(rows)
        out.update(overlap_n=len(ov), efa_n=len(rows))
        if not same_content:
            out["note"] = ("values were edited after the EFA (data content differs); cases are matched by their row "
                           "in the imported data")
        if ov:
            out["warning"] = (f"Check: the same cases were used for exploration and confirmation: {len(ov):,} of the "
                              f"{len(cfa_rows):,} CFA cases were analysed in the EFA this model was copied from. The "
                              f"CFA is then not an independent confirmation (its fit is optimistic); confirm the "
                              f"structure in new or held-out cases.")
    elif same_content:
        out["overlap_n"] = None
        out["warning"] = ("Check: the CFA uses the same dataset as the EFA it was copied from; the EFA's individual "
                          "cases could not be established, so the same cases were probably used for exploration and "
                          "confirmation (not an independent confirmation).")
    else:
        out["overlap_n"] = None
        out["note"] = ("the CFA data content differs from the EFA's; individual case overlap cannot be checked "
                       "across datasets")
    return out
