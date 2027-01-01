"""Visualization Studio source for the v1.6.0 result kinds (workstream J, 02 "User experience and integration").

Every v1.6.0 result (reliability, agreement, PCA / EFA, structured mixed / longitudinal models, multilevel mediation /
moderation) and a stored power curve can be drawn in the Studio's result picker. Each drawing consumes the result's
VERIFIED typed record (``Project.typed_record``: the stored ``sx-typed-result/0.12`` record verified against the result,
or derived and labelled "migrated"): without a usable record nothing is drawn and the stated reason is shown. Every
payload carries the exact identities it was drawn from (result id, kind, typed schema, configuration id, test id).

Nothing is refitted or recomputed: estimates and interval bounds are the record's own numbers; the workspace panels
(Bland-Altman, ICC forms, pairwise kappa, scree / parallel analysis, biplot, longitudinal traces and curves) are the
owning workstream's own payloads (viz.agreement_viz / factor_viz / long_viz), drawn only after the same verification.
A picture is never an inference: every payload says what its interval is (or that there is none), and the panels that
show conditional modes or residuals say what they are not.

Loading heat maps (pattern vs structure) are drawn in the Factor Analysis workspace (heat-map table); the Studio
draws the same stored coefficients as faceted loading bar charts, one payload for the PATTERN and one for the
STRUCTURE coefficients (a stated orthogonal solution has one, pattern = structure).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from .payload import Layer, Payload, PayloadError, _dodge, _nums

FAMILIES = {"rel_": "reliability", "agree_": "agreement", "fa_": "factor", "mixed_structured": "mixed",
            "mixed_longitudinal": "mixed", "mlmed_mediation": "mediation", "mlmed_moderation": "moderation",
            "surv_": "survival", "cnt_": "counts", "dx_": "accuracy"}                                     # v1.9.0
POWER_KIND = "sim_power_curve"
SOURCE_SCHEMA = "sx-studio-typed-source/1"
Z95 = 1.959963984540054          # qnorm(0.975), for the conditional-mode bars (stated on the payload)


def family(kind: str) -> str | None:
    if kind == POWER_KIND:
        return "power"
    for pre, fam in FAMILIES.items():
        if kind == pre or (pre.endswith("_") and kind.startswith(pre)):
            return fam
    return None


def has_panels(result) -> bool:
    """Cheap check (no record is derived): a v1.6.0 kind with a reportable status."""
    st = getattr(getattr(result, "status", None), "value", "")
    return family(str(getattr(result, "kind", ""))) is not None and st in ("ok", "warning")


# ---- verification --------------------------------------------------------------------------------------------------

def curve_digest(curve: dict[str, Any]) -> str:
    """SHA-256 of the canonical JSON of a stored power curve (its binding)."""
    return hashlib.sha256(json.dumps(curve, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def _typed(result, project=None) -> tuple[dict[str, Any], str]:
    from ..core import typed_result as T

    if project is not None and hasattr(project, "typed_record"):
        rec, how = project.typed_record(result)
    else:
        rec, how = T.resolve(result, None)
    if rec is None:
        raise PayloadError(f"result {result.id} ({result.title}) is not drawn: its typed record is unavailable ({how})")
    return rec, how


def _source(result, rec: dict[str, Any] | None, how: str, panel: str) -> dict[str, Any]:
    out = {"kind": "result", "result_id": result.id, "result_kind": result.kind, "panel": panel,
           "source_schema": SOURCE_SCHEMA}
    if rec is not None:
        out["typed"] = {"schema": rec.get("schema"), "config_id": rec.get("config_id"), "test_id": rec.get("test_id"),
                        "how": how}
    return out


def _payload(result, rec, how, pid: str, ptype: str, title: str, scale: str, interval: str) -> Payload:
    return Payload(plot_type=f"fitted_{ptype}", mode="fitted", title=title, source=_source(result, rec, how, pid),
                   spec={"panel": pid, "result_id": result.id}, layers=[], scale=scale, interval=interval,
                   teaching_key=f"fitted_{ptype}")


def _f(v: Any) -> float | None:
    return _nums([v])[0]


# ---- generic layers -------------------------------------------------------------------------------------------------

def _estimates(p: Payload, labels: list[str], est: list[Any], lo: list[Any], hi: list[Any], label: str,
               null: float | None = None) -> None:
    xs = [float(i + 1) for i in range(len(labels))]
    p.x_categories = [str(x) for x in labels]
    y, a, b = _nums(est), _nums(lo), _nums(hi)
    # an interval bound without its partner, or without its estimate, is not drawn (stated in the notes)
    for i in range(len(xs)):
        if a[i] is None or b[i] is None or y[i] is None:
            a[i] = b[i] = None
    if any(v is not None for v in a):
        p.layers.append(Layer("estimates", "pointrange", "model", label, {"x": xs, "xd": xs, "y": y, "lo": a, "hi": b}))
    else:                          # no interval at all: drawn as points (an empty interval layer is not a drawing)
        keep = [i for i in range(len(xs)) if y[i] is not None]
        p.layers.append(Layer("estimates", "point", "summary", label.replace(" with its interval", "").replace(
            " with its stored interval", "") + " (no interval)", {"x": [xs[i] for i in keep], "xd": [xs[i] for i in keep],
                                                                 "y": [y[i] for i in keep]}))
    if null is not None:
        p.layers.append(Layer("null", "hline", "reference", f"reference value {null:g} (not a decision line)",
                              {"y": [float(null)]}))


# ---- reliability -------------------------------------------------------------------------------------------------------

def _reliability(result, rec, how) -> list[Payload]:
    co = ((rec.get("descriptives") or {}).get("coefficients")) or []
    co = [c for c in co if isinstance(c, dict) and c.get("coefficient")]
    if not co:
        return []
    conf = (rec.get("estimand") or {}).get("confidence_level")
    meth = sorted({str(c.get("ci_method")) for c in co if c.get("ci_low") is not None and c.get("ci_method")})
    p = _payload(result, rec, how, "reliability_coefficients", "reliability_intervals",
                 "Reliability coefficients with their intervals", "reliability coefficient (unitless; each coefficient "
                 "on its own stated scale)", ("; ".join(meth) + (f" ({conf * 100:g}%)" if conf else "")) if meth else
                 "none (no interval requested or available)")
    _estimates(p, [str(c["coefficient"]) for c in co], [c.get("estimate") for c in co], [c.get("ci_low") for c in co],
               [c.get("ci_high") for c in co], "estimate with its interval (where one was computed)")
    p.ylab = "coefficient"
    for c in co:
        st = c.get("ci_status") or ("" if c.get("ci_low") is not None else "no interval")
        if st and st != "ok":
            p.notes.append(f"{c['coefficient']}: interval {st}.")
        if c.get("flag") or c.get("refusal_id"):
            p.notes.append(f"{c['coefficient']}: flag [{c.get('flag') or c.get('refusal_id')}].")
    p.notes.append("No universal cut-off is drawn: reliability depends on the sample, the construct and the use; "
                   "reliability is not validity.")
    return [p]


# ---- agreement -------------------------------------------------------------------------------------------------------

def _agreement(result, rec, how) -> list[Payload]:
    ag = ((rec.get("descriptives") or {}).get("agreement")) or {}
    out: list[Payload] = []
    route = str(ag.get("route", ""))
    est = (rec.get("estimand") or {})
    if route.startswith("A09.sem"):
        p = _payload(result, rec, how, "sem_mdc", "agreement_estimates", "Standard error of measurement and minimal "
                     "detectable change", "measurement units", "none (point estimates)")
        _estimates(p, ["SEM", str(ag.get("label") or "MDC")], [ag.get("sem"), ag.get("mdc")], [None, None],
                   [None, None], "point estimate (no interval)")
        p.ylab = "measurement units"
        out.append(p)
    elif route.startswith("A08") and ag.get("bias") is not None:      # integration round 3: repeated-measures BA
        ci = ag.get("ci")
        ok = (not ag.get("withheld") and isinstance(ci, list) and len(ci) == 2
              and all(isinstance(r, list) and len(r) == 3 for r in ci))
        lo, hi = (ci[0], ci[1]) if ok else ([None] * 3, [None] * 3)
        conf = est.get("confidence_level")
        p = _payload(result, rec, how, "loa_repeated", "agreement_estimates",
                     "Repeated-measures limits of agreement (bias and limits)", "measurement units",
                     (f"{ag.get('interval_method')} ({conf * 100:g}%)" if ok and conf
                      else "none (interval withheld or not requested)"))
        _estimates(p, ["bias", "lower limit", "upper limit"], [ag.get("bias"), ag.get("lower"), ag.get("upper")],
                   lo, hi, "bias and limits of agreement with their stored intervals")
        p.ylab = "difference (B - A)"
        out.append(p)
    elif ag.get("estimate") is not None and not route.startswith(("A07", "A05")):
        ci = ag.get("ci") if isinstance(ag.get("ci"), list) and len(ag.get("ci")) == 2 else [None, None]
        conf = est.get("confidence_level")
        lab = str(est.get("label") or est.get("quantity") or route)
        p = _payload(result, rec, how, "estimate", "agreement_estimates", f"Agreement estimate: {lab}",
                     "agreement coefficient (unitless)",
                     (f"{ag.get('ci_method') or 'stored interval'} ({conf * 100:g}%)" if ci[0] is not None and conf
                      else "none (no interval for this coefficient)"))
        _estimates(p, [route or result.kind], [ag["estimate"]], [ci[0]], [ci[1]], "estimate with its stored interval")
        p.ylab = "coefficient"
        out.append(p)
    cats = ag.get("categories")
    if isinstance(ag.get("category_kappa"), list) and isinstance(cats, list) and len(cats) == len(ag["category_kappa"]):
        p = _payload(result, rec, how, "category_kappa", "agreement_estimates", "Category-wise kappa (Fleiss)",
                     "kappa (unitless)", "none (point estimates)")
        xs = [float(i + 1) for i in range(len(cats))]
        p.x_categories = [str(c) for c in cats]
        p.layers.append(Layer("kappa", "bar", "summary", "kappa of each category against the rest",
                              {"x": xs, "xd": xs, "y": _nums(ag["category_kappa"])}))
        p.ylab = "kappa"
        out.append(p)
    sup = ((result.values.get("supplement") or {}).get("agreement")) or result.values.get("agreement") or {}
    tab, raters = sup.get("table"), sup.get("raters") or ag.get("raters") or ["rater A", "rater B"]
    if isinstance(tab, list) and tab and isinstance(cats, list) and len(tab) == len(cats) \
            and all(isinstance(r, list) and len(r) == len(cats) for r in tab):
        p = _payload(result, rec, how, "agreement_matrix", "agreement_matrix",
                     f"Agreement matrix: {raters[0]} (x) by {raters[-1]} (bars)", "count of subjects",
                     "none (observed counts)")
        k = len(cats)
        rows = {"x": [], "xd": [], "y": [], "series": []}
        for i in range(k):
            for j in range(k):
                rows["x"].append(float(i + 1))
                rows["xd"].append(float(i + 1) + _dodge(k, j, 0.6))
                rows["y"].append(_f(tab[i][j]))
                rows["series"].append(str(cats[j]))
        p.x_categories = [str(c) for c in cats]
        p.series_order = [str(c) for c in cats]
        p.series_title = f"{raters[-1]} category"
        p.layers.append(Layer("cells", "bar", "summary", "subjects per (row, column) category pair; the diagonal "
                              "(same category) is agreement", rows))
        p.xlab, p.ylab = f"{raters[0]} category", "subjects"
        out.append(p)
    from . import agreement_viz as AV

    for q in AV.payloads(result):
        q.source.update({k: v for k, v in _source(result, rec, how, q.source.get("panel", "")).items() if k != "panel"})
        out.append(q)
    return out


# ---- factor ---------------------------------------------------------------------------------------------------------

def _factor(result, rec, how) -> list[Payload]:
    d = rec.get("descriptives") or {}
    smp = rec.get("sample") or {}
    out: list[Payload] = []
    from . import factor_viz as FV

    workspace = FV.payloads(result)
    eig = d.get("component_eigenvalues") or d.get("eigenvalues")
    if isinstance(eig, list) and eig and not any(q.plot_type == "fitted_factor_scree" for q in workspace):
        p = _payload(result, rec, how, "eigenvalues", "factor_eigenvalues",
                     f"Eigenvalues of the analysed matrix ({smp.get('matrix_label') or smp.get('matrix_type') or 'matrix'})",
                     "eigenvalue", "none (descriptive)")
        xs = [float(i + 1) for i in range(len(eig))]
        p.layers.append(Layer("eigen", "line", "summary", "eigenvalue by position", {"x": xs, "xd": xs, "y": _nums(eig)}))
        p.layers.append(Layer("eigen_pts", "point", "summary", "eigenvalue", {"x": xs, "xd": xs, "y": _nums(eig)}))
        p.xlab, p.ylab = "position", "eigenvalue"
        p.notes.append("Descriptive scree only: no retention rule (e.g. eigenvalue > 1) is applied or drawn; use the "
                       "retention analysis (parallel analysis, MAP) for evidence on the number of factors.")
        out.append(p)
    if result.kind in ("fa_efa", "fa_pca"):
        from ..analysis.factor_compare import solution

        sol = solution(result)
        pre = "PC" if sol.kind == "fa_pca" else "F"
        facs = [f"{pre}{j + 1}" for j in range(sol.m)]
        which = [("pattern", sol.pattern, "PATTERN coefficients" if sol.oblique else
                  "loadings (orthogonal solution: pattern = structure)")]
        if sol.oblique:
            which.append(("structure", sol.structure, "STRUCTURE coefficients (P Phi)"))
        if sol.kind == "fa_pca":
            which = [("pattern", sol.pattern, "component loadings (variable-component correlations)")]
        for key, M, lab in which:
            p = _payload(result, rec, how, f"loadings_{key}", "factor_loadings", f"{lab}: {sol.label}",
                         f"{lab}; matrix: {sol.matrix_label}; n = {sol.n}", "none (point estimates)")
            items = list(sol.items)
            rows = {"x": [], "xd": [], "y": [], "panel": []}
            for j, fac in enumerate(facs):
                for i in range(len(items)):
                    rows["x"].append(float(i + 1))
                    rows["xd"].append(float(i + 1))
                    rows["y"].append(_f(M[i, j]))
                    rows["panel"].append(fac)
            p.x_categories = items
            p.panels = facs
            p.layers.append(Layer("loadings", "bar", "summary", lab, rows))
            p.xlab, p.ylab = "item", "coefficient"
            p.notes.append("Factor order and sign are arbitrary (each factor's largest |loading| is positive) and the "
                           "rotation is not unique; no salience cut-off is drawn. The heat map is in the Factor Analysis "
                           "workspace.")
            out.append(p)
    for q in workspace:
        q.source.update({k: v for k, v in _source(result, rec, how, q.source.get("panel", "")).items() if k != "panel"})
        out.append(q)
    return out


# ---- mixed / longitudinal ---------------------------------------------------------------------------------------------

def _fit_values(result) -> dict[str, Any]:
    v = result.values or {}
    return v.get("fit") or v.get("supplement") or {}


def _term_labels(result) -> dict[str, str]:
    fx = next((t for t in result.tables if t.name == "Fixed effects"), None)
    if fx is None or "column_id" not in fx.columns or "term" not in fx.columns:
        return {}
    ci, ti = fx.columns.index("column_id"), fx.columns.index("term")
    return {str(r[ci]): str(r[ti]) for r in fx.rows}


def _mixed(result, rec, how) -> list[Payload]:
    out: list[Payload] = []
    eff = [e for e in rec.get("effects") or [] if isinstance(e, dict) and e.get("column_id")]
    est = rec.get("estimand") or {}
    conf = (result.inputs.get("options") or {}).get("conf") or 0.95
    if eff:
        lab = _term_labels(result)
        scale = str(est.get("quantity") or "model scale").split(";")[0]
        p = _payload(result, rec, how, "fixed_effects", "mixed_fixed_effects", "Fixed effects with their intervals",
                     scale, f"{float(conf) * 100:g}% Wald interval with the model's df method (as stored)")
        _estimates(p, [lab.get(e["column_id"], str(e["column_id"]).removeprefix("col:")) for e in eff],
                   [e.get("estimate") for e in eff], [e.get("ci_low") for e in eff], [e.get("ci_high") for e in eff],
                   "coefficient with its confidence interval", null=0.0)
        p.ylab = "coefficient"
        p.notes.append("Conditional (subject-specific) coefficients on the model's link scale; an interval excluding 0 is "
                       "not by itself evidence that the effect matters, nor of cause and effect.")
        out.append(p)
    fit = _fit_values(result)
    rf = fit.get("ranef")
    if isinstance(rf, dict) and rf.get("level") and rf.get("cond_sd") is not None:
        keys = list(dict.fromkeys(zip(rf["block"], rf["effect"])))
        gl = next((t for t in result.tables if t.name == "Grouping levels" and "group" in t.columns), None)
        groups = [str(r[gl.columns.index("group")]) for r in gl.rows] if gl is not None else []

        def gname(b: Any) -> str:
            return groups[int(b) - 1] if isinstance(b, (int, float)) and 1 <= int(b) <= len(groups) else str(b)
        for b, e in keys[:6]:
            idx = [i for i in range(len(rf["level"])) if rf["block"][i] == b and rf["effect"][i] == e]
            idx.sort(key=lambda i: (_f(rf["mode"][i]) is None, _f(rf["mode"][i]) or 0.0))
            m = [_f(rf["mode"][i]) for i in idx]
            s = [_f(rf["cond_sd"][i]) for i in idx]
            p = _payload(result, rec, how, f"ranef:{b}:{e}", "mixed_ranef", f"Conditional modes of {e} by {gname(b)}",
                         "random-effect scale (deviation from the fixed effect, link scale)",
                         f"conditional mode +/- {Z95:.4g} conditional SD (approximate prediction interval of each "
                         "cluster's effect; not a confidence interval of the variance component)")
            _estimates(p, [str(rf["level"][i]) for i in idx], m,
                       [None if a is None or c is None else a - Z95 * c for a, c in zip(m, s)],
                       [None if a is None or c is None else a + Z95 * c for a, c in zip(m, s)],
                       "conditional mode with +/- 1.96 conditional SD", null=0.0)
            p.xlab, p.ylab = "level (sorted by conditional mode)", "conditional mode"
            p.notes.append("Conditional modes are shrunken predictions, not estimates of fixed cluster effects; ranking "
                           "clusters by them ignores their uncertainty.")
            out.append(p)
        if len(keys) > 6:
            out[-1].notes.append(f"{len(keys) - 6} further random-effect columns are not drawn here (see the tables).")
    dg = fit.get("diagnostics")
    if isinstance(dg, dict) and isinstance(dg.get("fitted"), list):
        res_key = "pearson" if isinstance(dg.get("pearson"), list) else "residual" if isinstance(dg.get("residual"),
                                                                                                     list) else None
        if res_key and len(dg[res_key]) == len(dg["fitted"]):
            x, y = _nums(dg["fitted"]), _nums(dg[res_key])
            keep = [i for i in range(len(x)) if x[i] is not None and y[i] is not None]
            p = _payload(result, rec, how, "residuals", "mixed_diagnostics",
                         f"{res_key.capitalize()} residuals against fitted values", "residual scale",
                         "none (diagnostic display)")
            xs, ys = [x[i] for i in keep], [y[i] for i in keep]
            p.layers.append(Layer("resid", "point", "raw", f"one point per analysed row ({res_key} residual)",
                                  {"x": xs, "xd": xs, "y": ys}, len(x), len(keep)))
            p.layers.append(Layer("zero", "hline", "reference", "residual 0", {"y": [0.0]}))
            p.xlab, p.ylab = "fitted value", f"{res_key} residual"
            p.notes.append("A diagnostic display is evidence, not a test: it cannot prove the model assumptions.")
            out.append(p)
    out += _table_estimates(result, rec, how, ("Predict", "Contrast", "Growth: slopes"))
    from . import long_viz as LV

    if result.kind == "mixed_longitudinal":
        for q in LV.payloads(result):
            q.source.update({k: v for k, v in _source(result, rec, how, q.source.get("panel", "")).items()
                             if k != "panel"})
            out.append(q)
    return out


def _table_estimates(result, rec, how, prefixes: tuple[str, ...]) -> list[Payload]:
    """Stored prediction / contrast / slope tables with estimate and interval columns (drawn as stored)."""
    out = []
    for t in result.tables:
        if not t.name.startswith(prefixes) or not t.rows:
            continue
        cols = list(t.columns)
        if not {"estimate", "ci_low", "ci_high"} <= set(cols):
            continue
        lab_col = next((c for c in ("label", "contrast", "term", "quantity", "contrast_id") if c in cols), None)
        if lab_col is None:
            continue
        rows = t.rows[:40]
        g = lambda c: [r[cols.index(c)] for r in rows]  # noqa: E731
        p = _payload(result, rec, how, f"table:{t.name}", "mixed_contrasts", t.name, "as stated in the table",
                     "stored confidence interval of each row (as in the table; not a prediction interval)")
        _estimates(p, [str(v) for v in g(lab_col)], g("estimate"), g("ci_low"), g("ci_high"),
                   "estimate with its stored interval")
        p.ylab = "estimate"
        if t.notes:
            p.notes.append(t.notes)
        if len(t.rows) > 40:
            p.notes.append(f"first 40 of {len(t.rows)} rows drawn")
        out.append(p)
    return out


# ---- multilevel mediation / moderation --------------------------------------------------------------------------------

def _mediation(result, rec, how) -> list[Payload]:
    eff = [e for e in rec.get("effects") or [] if isinstance(e, dict) and e.get("quantity")]
    if not eff:
        return []
    est = rec.get("estimand") or {}
    conf = est.get("confidence_level")
    p = _payload(result, rec, how, "indirect", "mlmed_indirect", "Level-specific indirect associations",
                 "product of path coefficients (outcome units per predictor unit)",
                 f"{(result.inputs.get('options') or {}).get('interval', 'stored')} interval"
                 + (f" ({conf * 100:g}%)" if conf else ""))
    _estimates(p, [str(e["quantity"]) for e in eff], [e.get("estimate") for e in eff], [e.get("ci_low") for e in eff],
               [e.get("ci_high") for e in eff], "indirect association with its interval", null=0.0)
    p.ylab = "indirect association"
    ident = str(est.get("identification") or "none")
    p.notes.append("Within and between quantities are separate level-specific estimands. "
                   + ("Without declared identification assumptions these are associations, not causal mediation effects."
                      if ident in ("none", "") else f"Declared identification: {ident} (a design assumption, not "
                                                    "checked by the data)."))
    out = [p]
    out += _table_estimates(result, rec, how, ("Conditional indirect",))
    return out


def _moderation(result, rec, how) -> list[Payload]:
    eff = [e for e in rec.get("effects") or [] if isinstance(e, dict) and e.get("quantity")]
    cond = [e for e in eff if e.get("w") is not None]
    out: list[Payload] = []
    if cond:
        conf = (result.inputs.get("options") or {}).get("conf") or 0.95
        p = _payload(result, rec, how, "simple_slopes", "mlmed_simple_slopes",
                     "Conditional effect of X at the declared moderator values", "outcome units per predictor unit",
                     f"{float(conf) * 100:g}% interval as stored")
        lo = [e.get("ci_low") for e in cond]
        hi = [e.get("ci_high") for e in cond]
        _estimates(p, [f"W = {e['w']:g}" if isinstance(e["w"], (int, float)) else str(e["w"]) for e in cond],
                   [e.get("estimate") for e in cond], lo, hi, "conditional effect (simple slope)", null=0.0)
        p.ylab = "conditional effect of X"
        if all(v is None for v in lo):
            p.notes.append("No interval is stored for these rows (see the result table for SE, df and p).")
        p.notes.append("Moderator values are the user's declared values; an interaction is an association, not by "
                       "itself evidence of a causal effect modification.")
        out.append(p)
    out += _mixed(result, rec, how)
    return out


# ---- time to an event (v1.9.0) ------------------------------------------------------------------------------------------

def _survival(result, rec, how) -> list[Payload]:
    from .survival_viz import payloads as build

    return build(result, rec, how)


def _counts(result, rec, how) -> list[Payload]:
    from .counts_viz import counts as build

    return build(result, rec, how)


def _accuracy(result, rec, how) -> list[Payload]:
    from .counts_viz import accuracy as build

    return build(result, rec, how)


# ---- power curve ------------------------------------------------------------------------------------------------------

def _power(result) -> list[Payload]:
    pc = (result.values or {}).get("power_curve")
    if not isinstance(pc, dict) or not isinstance(pc.get("curve"), dict):
        raise PayloadError(f"result {result.id} has no stored power curve")
    if curve_digest(pc["curve"]) != pc.get("sha256"):
        raise PayloadError(f"the stored power curve of result {result.id} does not match its recorded SHA-256 binding "
                           "(edited or damaged record): not drawn")
    from .power_viz import curve_payload

    p = curve_payload(pc["curve"], title=f"Simulated power curve ({result.title})")
    p.source = {"kind": "result", "result_id": result.id, "result_kind": result.kind, "panel": "power_curve",
                "source_schema": SOURCE_SCHEMA, "curve_sha256": pc["sha256"]}
    p.spec = {"panel": "power_curve", "result_id": result.id}
    p.verification = ["stored curve matches its SHA-256 binding (recorded when stored)"]
    p.notes.append("Monte Carlo estimates: each point's interval is its Monte Carlo uncertainty (finite replicates), "
                   "not uncertainty about the design assumptions.")
    return [p]


# ---- entry point -------------------------------------------------------------------------------------------------------

_BUILD = {"reliability": _reliability, "agreement": _agreement, "factor": _factor, "mixed": _mixed,
          "mediation": _mediation, "moderation": _moderation, "survival": _survival,
          "counts": _counts, "accuracy": _accuracy}


def payloads(result, project=None) -> list[Payload]:
    """The verified payloads of a v1.6.0 result (PayloadError with the reason when it cannot be drawn)."""
    fam = family(str(result.kind))
    if fam is None:
        raise PayloadError(f"{result.kind}: not a v1.6.0 result kind")
    if not has_panels(result):
        raise PayloadError(f"result {result.id} has status {result.status.value}: nothing is drawn")
    if fam == "power":
        return _power(result)
    rec, how = _typed(result, project)
    if rec.get("result_id") != result.id or rec.get("production_key") != result.kind:
        raise PayloadError(f"the typed record does not belong to result {result.id}")
    out = _BUILD[fam](result, rec, how)
    ver = (f"typed record ({rec.get('schema')}, {how}) verified against result {result.id}; configuration "
           f"{rec.get('config_id')}, test {rec.get('test_id')}")
    for p in out:
        p.verification = [ver] + list(p.verification)
        if not any(n.startswith("Drawn from the stored") for n in p.notes):
            p.notes.append(f"Drawn from the stored values of result {result.id} ({result.title}); nothing is refitted.")
    if not out:
        raise PayloadError(f"result {result.id} ({result.title}) stores no drawable quantities")
    return out
