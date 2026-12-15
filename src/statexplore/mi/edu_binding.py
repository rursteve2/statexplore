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
    if key in ("mixed_lmm", "mixed_glmm"):           # v1.6.0 I04: lme4 model per completed dataset
        res = {**out, **_mixed_analysis(spec, levels)}
        if res["model"] in ("lmer", "glmer") and spec.has_custom():
            res["custom"] = custom_of(spec, ds)
        return res
    if key == "mi_alpha":                            # v1.6.0 I05: alpha pooled on ln(1 - alpha)
        return {**out, "model": "alpha", "items": list(v.get("items", [])), "dfcom": "Inf"}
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
    if getattr(spec, "has_custom", None) and spec.has_custom() and out["model"] in ("lm", "logistic", "poisson"):
        out["custom"] = custom_of(spec, ds)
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


def _coef_key(ds: Any, term: str) -> dict[str, str] | None:
    """A pooled coefficient in display form ('x1', 'arm3=High', '(Intercept)') -> {"var", "level" (category code as
    the long export writes it)} for the concise model's coefficient name; None when it has no concise name
    (interactions, polynomial or other generated columns)."""
    if term == "(Intercept)":
        return {"var": "(Intercept)"}
    if ":" in term:
        return None
    if "=" in term:
        var, lab = term.split("=", 1)
        try:
            codes = ds.levels(var)
        except KeyError:
            return None
        hit = [c for c in codes if str(ds.level_label(var, c)) == lab]
        return {"var": var, "level": _cell(hit[0])} if len(hit) == 1 else None
    try:
        ds.var(term)
    except KeyError:
        return None
    return {"var": term}


def custom_of(spec: Any, ds: Any) -> dict[str, Any]:
    """v1.6.0 I07: the custom contrasts / joint tests of `spec` with weights keyed by concise coefficient names (see
    _coef_key); {"available": False, "reason"} when a weight has no concise coefficient name."""
    from . import contrasts as C

    cs, js, adj = C.normalize(spec.contrast_specs, spec.joint_specs, spec.contrast_adjust, spec.level)
    out_c = []
    for c in cs:
        ws = []
        for t, w in c["weights"].items():
            k = _coef_key(ds, t if ds is None else _display_name(ds, t))
            if k is None:
                return {"available": False, "reason": f"coefficient {t!r} has no name in the concise model"}
            ws.append({**k, "weight": w})
        e = {"id": c["id"], "label": c["label"], "weights": ws, "null": c["null"], "alternative": c["alternative"]}
        if c.get("margin"):
            e["margin"] = dict(c["margin"])
        out_c.append(e)
    out_j = []
    for j in js:
        rows = []
        for r in j["rows"]:
            if any(c["id"] == r for c in cs):
                rows.append({"contrast": r})
                continue
            k = _coef_key(ds, _display_name(ds, r))
            if k is None:
                return {"available": False, "reason": f"joint-test row {r!r} has no name in the concise model"}
            rows.append(k)
        out_j.append({"id": j["id"], "label": j["label"], "method": j["method"], "rows": rows,
                      "null": j["null"]})
    return {"available": True, "adjust": adj, "contrasts": out_c, "joint_tests": out_j}


def _display_name(ds: Any, t: str) -> str:
    """A coefficient id in R alias form -> display form (identity for a display name)."""
    if ds is None:
        return t
    from .routes import _display

    return _display(ds, t)


def _mixed_analysis(spec: Any, levels: dict[str, list[Any]]) -> dict[str, Any]:
    m = spec.model
    plain = all(k.tf == "" for t in m.fixed for k in t) and all(k.tf == "" for b in m.random for k in b.slopes)
    if not plain or m.offset or len(m.random) != 1 or m.family not in ("gaussian", "binomial"):
        return {"model": "mixed_terms"}             # transforms / offsets / several blocks: no concise call here
    b = m.random[0]
    out = {"model": "lmer" if m.family == "gaussian" else "glmer", "outcome": m.outcome,
           "fixed": [":".join(k.var for k in t) for t in m.r_terms()], "group": b.group[0],
           "slopes": [k.var for k in b.slopes], "intercept": b.intercept, "correlated": b.correlated,
           "reml": m.method == "REML", "family": m.family, "dfcom": "Inf"}
    if m.family == "binomial":
        lv = levels.get(m.outcome, [])
        ev = m.event if m.event is not None else (lv[1] if len(lv) > 1 else None)
        if ev is not None and ev in lv:              # glmer models P(last level): the event goes last
            lv.remove(ev)
            lv.append(ev)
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
    ml = {t.name: {"cluster": t.cluster, "random": list(t.random)} for t in plan.targets if t.cluster is not None}
    if ml:                                  # v1.6.0 I03: two-level predictor codes (cluster -2, random slopes 2)
        p["multilevel"] = ml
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
