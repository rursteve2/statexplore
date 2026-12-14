"""Educational MI code binding (v1.5.0 migui item 3; open item of the rcode workstream, WS_RCODE_NOTES section 5).

`edu_values(plan, s, spec, ds)` builds the `values["mi_edu"]` record of a stored pooled MI result, the layout that
`export.edu_code_routes.mi.plan_from_record` reads: {"plan", "analysis", "columns", "app"}.

* plan: the CONFIRMED imputation plan of the set (per-target mice methods as actually requested, passive formulas,
  predictor matrix, structural cells excluded from `where`, visit sequence, donors, m, maxit, seed, category levels in
  the text the long export writes, ordinal flags, number of rows).
* analysis: the fixed analysis as a concise model call (t tests through their regression form, lm, logistic, Poisson
  with offset); its category levels are ordered so the concise model estimates the same parameters as the app's
  route (reference level first; logistic event last; t test difference first - second group).
* app: identity of the stored pooled record (set id, m, route). With it the educational script is labelled
  EQUIVALENT_ESTIMAND_DIFFERENT_METHOD: its own `mice(m, seed)` call draws different imputations than the app's
  per-chain L'Ecuyer streams (WS_MI_NOTES section 9), while its "Pool StatExplore's own imputations" section reproduces
  the pooled numbers from the consented long export (verified by V15-PF15 MI cases for MI-R01..R05). Exact replay of
  the draws is the full reproduction code (Code & Audit).

Nothing here computes statistics; it only transcribes stored identities.
"""
from __future__ import annotations

from typing import Any

from .missingness import CellState

# production key -> concise model of export.edu_code_routes.mi (anything else: no concise route, NOT_AVAILABLE there)
CONCISE = {"t_one_sample": "t_one_sample", "t_independent": "t_independent", "t_welch": "t_welch",
           "t_paired": "t_paired", "lm": "lm", "logistic": "logistic", "glm_poisson": "poisson"}
INFINITE_DF = {"logistic", "glm_poisson"}


def _cell(code: Any) -> str:
    """A category code as the long export writes it (export.safe_text.cell_text: str / repr of the stored value)."""
    from ..export.safe_text import cell_text

    return cell_text(code)


def _levels(ds: Any, name: str, var: dict[str, Any]) -> list[Any]:
    """Codes in the app's coding order: declared order with the reference level first (codegen.load relevel)."""
    lv = list(var["levels"])
    try:
        ref = ds.var(name).reference_level if ds is not None else None
    except KeyError:
        ref = None
    if ref is not None and ref in lv:
        lv.remove(ref)
        lv.insert(0, ref)
    return lv


def analysis_of(spec: Any, ds: Any, levels: dict[str, list[Any]]) -> dict[str, Any]:
    """The concise analysis description for `spec` (routes.MIAnalysisSpec); `levels` (codes, app order) is updated
    for the outcome / group where the concise model needs another order."""
    key = spec.production_key
    v = spec.variables
    opts = spec.options or {}
    model = CONCISE.get(key, key)
    out: dict[str, Any] = {"model": model, "conf": float(spec.level), "production_key": key}
    if key in ("t_one_sample", "t_independent", "t_welch", "lm", "logistic", "glm_poisson"):
        out["outcome"] = v["dependent"][0]
    if key == "t_paired":
        out["outcome"], out["second"] = v["first"][0], v["second"][0]
    if key in ("t_independent", "t_welch"):
        g = v["group"][0]
        out["group"] = g
        out["reference"] = _cell(levels[g][1]) if len(levels.get(g, [])) == 2 else ""
    if key in ("lm", "logistic", "glm_poisson"):
        out["predictors"] = list(v.get("predictors", []))
        if key == "lm" and (v.get("nonlinear") or opts.get("interactions", "none") != "none"):
            out["model"] = "lm_terms"            # interactions / polynomial terms: no concise MI call here
        if key == "logistic" and opts.get("interactions", "none") != "none":
            out["model"] = "logistic_terms"
        if key == "glm_poisson" and opts.get("interactions", "none") != "none":
            out["model"] = "poisson_terms"
    if key == "glm_poisson" and v.get("exposure"):
        out["exposure"] = v["exposure"][0]
    if key == "logistic":
        y = out["outcome"]
        ev = opts.get("event")
        lv = levels.get(y, [])
        if ev is not None and ev in lv:          # the modelled event is the LAST level (glm models P(second level))
            lv.remove(ev)
            lv.append(ev)
    if key in INFINITE_DF:
        out["dfcom"] = "Inf"
    if key in ("t_one_sample", "t_independent", "t_welch", "t_paired"):
        # v1.5.1 (SX150-AUD-007): the selected alternative and the test value, so the concise code tests what the
        # app's pooled route tests (keys only present when they differ from the two-sided test of 0)
        alt = str(opts.get("alternative", "two.sided") or "two.sided")
        if alt != "two.sided":
            out["alternative"] = alt
        mu = float(opts.get("mu", 0.0) or 0.0) if key == "t_one_sample" else 0.0
        if mu != 0.0:
            out["mu"] = mu
    return out


def edu_values(plan: Any, s: Any, spec: Any, ds: Any, record: dict[str, Any] | None = None) -> dict[str, Any]:
    """values["mi_edu"] for a stored pooled result of set `s` (store.ImputationSet) under `plan`."""
    variables = {v["name"]: v for v in s.variables}
    names = list(plan.variables)
    levels = {n: _levels(ds, n, variables[n]) for n in names if variables[n]["levels"] is not None}
    analysis = analysis_of(spec, ds, levels)
    methods: dict[str, str] = {}
    from .plan import _r      # the plan's own expression writer (plain names)

    passives = {p.name: p for p in plan.passives}
    for n in names:
        if n in passives:
            methods[n] = "~I(" + _r(passives[n].expression, {}, plain=True) + ")"
        elif n in s.where and len(s.where[n]) == 0:
            methods[n] = ""               # a target without eligible missing cells is not imputed (as the engine)
        else:
            methods[n] = plan.method_of(n)
    donors = sorted({t.donors for t in plan.targets if t.method == "pmm" and t.donors})
    where_structural: dict[str, list[int]] = {}
    for j, n in enumerate(names):
        if n in {t.name for t in plan.targets}:
            rows = [int(i) + 1 for i in (s.states[:, j] == int(CellState.STRUCTURAL)).nonzero()[0]]
            if rows:
                where_structural[n] = rows
    p = {"methods": methods, "m": int(plan.m), "maxit": int(plan.maxit), "seed": int(plan.seed),
         "predictorMatrix": {t.name: list(t.predictors) for t in plan.targets},
         "levels": {n: [_cell(c) for c in lv] for n, lv in levels.items()},
         "ordered": [n for n in names if variables[n]["measure"] == "ordinal"],
         "visitSequence": plan.visit_sequence(), "n_rows": int(s.manifest["n_rows"]),
         "plan_id": plan.plan_id}
    if len(donors) == 1:
        p["donors"] = donors[0]
    elif len(donors) > 1:          # mice's donors argument is global: per-target donors have no concise form
        analysis["model"] = "per_target_donors"
    if where_structural:
        p["where_structural"] = where_structural
    columns = {n: ("character" if variables[n]["levels"] is not None else "numeric") for n in names}
    app = {"set_id": s.set_id, "manifest_sha256": s.manifest_sha256, "m": int(s.m),
           "route_id": (record or {}).get("route_id", ""), "production_key": spec.production_key}
    return {"plan": p, "analysis": analysis, "columns": columns, "app": app}
