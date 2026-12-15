"""Factor-analysis visualizations (v1.6.0 workstream D): scree / parallel-analysis plot, PCA biplot with explicit
scaling, and the loading heat map (pattern vs structure labelled), as typed `viz.payload.Payload`s / heat-map cells
built ONLY from the numbers a stored result holds (result.values["supplement"]["factor"]): nothing is recomputed or
refitted. Panel types are registered for the Visualization Studio adapters (hook VIZ_ADAPTERS)."""
from __future__ import annotations

from typing import Any

from .payload import Layer, Payload, _nums


def _fit_scree(p: Payload, pn: dict[str, Any]) -> None:
    r = [float(i + 1) for i in range(len(pn["pca"]))]
    p.layers.append(Layer("pca", "line", "summary", "PCA criterion: eigenvalues of R", {"x": r, "y": _nums(pn["pca"])}))
    p.layers.append(Layer("fa", "line", "summary", "common-factor criterion: eigenvalues of the SMC-reduced R",
                          {"x": r, "y": _nums(pn["fa"])}))
    if pn.get("null_pca") is not None:
        p.layers.append(Layer("null_pca", "line", "reference", f"null ({pn['null_label']}), PCA criterion",
                              {"x": r, "y": _nums(pn["null_pca"])}))
        p.layers.append(Layer("null_fa", "line", "reference", f"null ({pn['null_label']}), common-factor criterion",
                              {"x": r, "y": _nums(pn["null_fa"])}))
    p.xlab, p.ylab = "rank", "eigenvalue"


def _fit_biplot(p: Payload, pn: dict[str, Any]) -> None:
    g1, g2 = _nums(pn["rows"][0]), _nums(pn["rows"][1])
    p.layers.append(Layer("rows", "point", "raw", "respondents (row markers)", {"x": g1, "xd": g1, "y": g2},
                          len(g1), len(g1)))
    h1, h2 = _nums(pn["columns"][0]), _nums(pn["columns"][1])
    p.layers.append(Layer("columns", "point", "model", "items (column markers; arrows from the origin)",
                          {"x": h1, "xd": h1, "y": h2, "series": list(pn["items"])}))
    p.xlab, p.ylab = "component 1", "component 2"


ADAPTERS = {"factor_scree": _fit_scree, "factor_biplot": _fit_biplot}


def _sup(result) -> dict[str, Any] | None:
    sup = ((getattr(result, "values", {}) or {}).get("supplement") or {}).get("factor")
    if not isinstance(sup, dict) or result.status.value not in ("ok", "warning"):
        return None
    return sup


def panels(result) -> list[dict[str, Any]]:
    sup = _sup(result)
    if sup is None:
        return []
    out: list[dict[str, Any]] = []
    if result.kind == "fa_retention":
        pa = sup.get("pa") or {}
        lab = ""
        if pa:
            lab = (f"{pa['null']} null, " + ("mean" if pa["statistic"] == "mean" else f"{float(pa['quantile']) * 100:g}th "
                                             "percentile") + f", B = {pa['B_valid']} valid, seed {pa['seed']}")
        out.append({"id": "scree", "type": "factor_scree", "title": "Scree and parallel analysis (descriptive)",
                    "pca": sup["eig_pca"], "fa": sup["eig_fa"], "null_pca": pa.get("null_pca"),
                    "null_fa": pa.get("null_fa"), "null_label": lab, "scale": "eigenvalue",
                    "interval": "none (null percentile drawn as a reference line)" if pa else "none"})
    if result.kind == "fa_pca" and sup.get("biplot"):
        b = sup["biplot"]
        out.append({"id": "biplot", "type": "factor_biplot", "title": "PCA biplot", "rows": b["rows"],
                    "columns": b["columns"], "items": (sup.get("matrix") or {}).get("items") or [],
                    "scale": b["label"], "interval": "none"})
    return out


def payloads(result) -> list[Payload]:
    out = []
    for pn in panels(result):
        p = Payload(plot_type=f"fitted_{pn['type']}", mode="fitted", title=pn["title"],
                    source={"kind": "result", "result_id": result.id, "result_kind": result.kind, "panel": pn["id"]},
                    spec={"panel": pn["id"], "result_id": result.id}, layers=[], scale=pn.get("scale", ""),
                    interval=pn.get("interval", "none"), teaching_key=f"fitted_{pn['type']}")
        ADAPTERS[pn["type"]](p, pn)
        p.notes.append(f"Drawn from the stored values of result {result.id} ({result.title}); nothing is recomputed.")
        if pn["type"] == "factor_biplot":
            p.notes.append("Biplot scaling: " + pn["scale"] + ". Axes are on the stated scale; arrows may be stretched "
                           "for display only.")
        out.append(p)
    return out


def heat_cells(result, which: str = "pattern") -> dict[str, Any]:
    """Loading heat-map cells of a stored PCA / EFA result. `which` = pattern | structure; the label always says which
    coefficients are shown (an orthogonal solution's structure equals its pattern, stated)."""
    from ..analysis.factor_compare import solution

    if which not in ("pattern", "structure"):
        raise ValueError("which must be 'pattern' or 'structure'")
    sol = solution(result)
    if which == "structure" and sol.oblique:
        M, label = sol.structure, "STRUCTURE coefficients (P Phi)"
    elif which == "structure":
        M, label = sol.pattern, "structure = pattern (orthogonal solution)"
    else:
        M, label = sol.pattern, "PATTERN coefficients" if sol.oblique else "loadings (orthogonal: pattern = structure)"
    if sol.kind == "fa_pca":
        label = "component loadings (variable-component correlations)"
    pre = "PC" if sol.kind == "fa_pca" else "F"
    return {"items": list(sol.items), "factors": [f"{pre}{j + 1}" for j in range(sol.m)], "values": M.tolist(),
            "shade": [[max(-1.0, min(1.0, float(v))) for v in row] for row in M.tolist()], "label": label,
            "which": which, "oblique": sol.oblique}
