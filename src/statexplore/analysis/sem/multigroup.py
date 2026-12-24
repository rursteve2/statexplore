"""Multigroup CFA / SEM presentation (workstream meas, v1.7.0 group D): reference group, per-group samples, the
equality constraints actually imposed (from lavaan's parameter labels, not from the request alone), partial
releases, and per-group estimates side by side. Reads only the result contract (sx-sem-result/1).

Reference group = the first group in the model's group order (SemOptions.group_levels or the dataset level order).
When latent means are estimated (intercepts equal across groups), lavaan fixes the latent means of the reference
group at 0, so the other groups' latent means are differences from the reference group.
"""
from __future__ import annotations

from typing import Any

from ...core.schema import Table
from . import engine as E

MULTIGROUP_SCHEMA = "sx-sem-multigroup/1"


def summary(c: dict[str, Any]) -> dict[str, Any] | None:
    """Structured multigroup facts of a fitted contract (None for a single-group result)."""
    opts = c.get("options") or {}
    if not opts.get("group"):
        return None
    labels = (c.get("binding") or {}).get("group_labels") or []
    params = c.get("parameters") or []
    by_key: dict[tuple, dict[str, dict[str, Any]]] = {}
    for p in params:
        if p["op"] in (":=", "==", "<", ">") or not p.get("group"):
            continue
        by_key.setdefault((p["lhs"], p["op"], p["rhs"]), {})[p["group_label"]] = p
    equal, differ, fixed = [], [], []
    for key, per in by_key.items():
        labs = {g: (q.get("label") or "") for g, q in per.items()}
        free = {g: q.get("free") for g, q in per.items()}
        txt = f"{key[0]} {key[1]} {key[2]}".strip() if key[1] != "~1" else f"{key[0]} ~ 1"
        if len(per) == len(labels) and all(labs.values()) and len(set(labs.values())) == 1 and \
                all(free.values()):
            equal.append({"parameter": txt, "label": next(iter(labs.values()))})
        elif all(not v for v in free.values()):
            fixed.append(txt)
        else:
            differ.append(txt)
    per_group = [{"group": g.get("group"), "rows": g.get("rows"), "analysis_n": g.get("analysis_n")}
                 for g in (c.get("preflight") or {}).get("per_group", [])]
    means_free = [p for p in params if p["op"] == "~1" and p["lhs"] in _latents(c) and p.get("free")]
    return {"schema": MULTIGROUP_SCHEMA, "group": opts["group"], "groups": labels,
            "reference_group": labels[0] if labels else None,
            "reference_rule": "first group in the model's group order",
            "group_equal": list(opts.get("group_equal") or []), "group_partial": list(opts.get("group_partial") or []),
            "equal_across_groups": equal, "free_per_group": differ, "fixed_in_all_groups": fixed,
            "latent_means_estimated_in": sorted({p["group_label"] for p in means_free}),
            "per_group_sample": per_group}


def _latents(c: dict[str, Any]) -> set[str]:
    return {p["lhs"] for p in c.get("parameters") or [] if p["op"] == "=~"}


def tables(c: dict[str, Any]) -> list[Table]:
    s = summary(c)
    if s is None:
        return []
    ref = s["reference_group"]
    rows = [["grouping variable", s["group"]], ["groups (in order)", ", ".join(s["groups"])],
            ["reference group", f"{ref} ({s['reference_rule']})"],
            ["equality constraints requested", ", ".join(s["group_equal"]) or "none (configural)"],
            ["partial releases", ", ".join(s["group_partial"]) or "none"],
            ["parameters equal across groups", str(len(s["equal_across_groups"]))],
            ["latent means estimated in", ", ".join(s["latent_means_estimated_in"]) or
             "none (latent means fixed at 0 in every group)"]]
    rows += [[f"sample: {g['group']}", f"{g['analysis_n']} analysed of {g['rows']} rows"]
             for g in s["per_group_sample"]]
    out = [Table("Multigroup overview", ["item", "value"], rows,
                 notes="Equality is read from the fitted parameter table (shared labels), not from the request "
                       "alone. Latent means of non-reference groups, when estimated, are differences from the "
                       "reference group; compare them only under at least partial scalar invariance "
                       "(see the invariance sequence).")]
    groups = s["groups"]
    by_key: dict[tuple, dict[str, dict[str, Any]]] = {}
    order: list[tuple] = []
    for p in c.get("parameters") or []:
        if p["op"] in (":=", "==", "<", ">") or not p.get("group"):
            continue
        k = (p["lhs"], p["op"], p["rhs"])
        if k not in by_key:
            order.append(k)
        by_key.setdefault(k, {})[p["group_label"]] = p
    eq = {e["parameter"] for e in s["equal_across_groups"]}
    cols = ["parameter"] + [f"{g} {x}" for g in groups for x in ("est", "se")] + ["across groups"]
    prow = []
    for k in order:
        txt = f"{k[0]} {k[1]} {k[2]}".strip() if k[1] != "~1" else f"{k[0]} ~ 1"
        r: list[Any] = [txt]
        for g in groups:
            q = by_key[k].get(g) or {}
            r += [q.get("est"), q.get("se")]
        r.append("equal (constrained)" if txt in eq else
                 "fixed" if txt in s["fixed_in_all_groups"] else "free per group")
        prow.append(r)
    out.append(Table("Per-group estimates", cols, prow, notes="se is empty for fixed parameters"))
    return out


E.TABLE_BUILDERS.append(tables)
