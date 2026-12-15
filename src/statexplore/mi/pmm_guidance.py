"""Improved PMM guidance at plan time (v1.6.0 I01; carry-forward CF-03 / V150-PF17-01, owner decision OWN-150-10).

Nothing here changes a plan: it DESCRIBES the risks of predictive mean matching for each PMM target of a plan and
offers an explicit `norm` alternative plan that the user must confirm and run as a separate set (no silent
substitution, no universal guarantee). Contract (predeclared, docs/v1.6.0/WS_MI_NOTES.md section I01):

* Predictor-tail risk (`mi.plan.pmm_tail_risk`). For a PMM target t with predictors P (the plan's predictor row):
  an ordinary least-squares fit of t on P (categorical predictors dummy-coded, reference = first declared level) on
  the rows where t and every predictor are observed; its linear predictor eta is evaluated for the rows where t is
  missing and every predictor is observed ("evaluable rows"). PMM draws donors near eta among the OBSERVED rows'
  predicted values, so a missing row whose eta lies beyond the observed rows' eta range cannot get a donor with a
  similar predicted value. Reported per target: n observed / missing / evaluable, the share of evaluable rows with eta
  outside [min, max] of the observed rows' eta ("beyond range"), the share outside the observed rows' 5 % / 95 %
  quantiles ("outer tails"; about 0.10 when missingness is unrelated to eta), the standardized difference of mean eta
  (missing - observed) / SD(observed eta), and per predictor the share of evaluable rows outside the observed range.
  Flag when (evaluable >= 5) and (beyond range >= 0.05 or outer tails >= 0.30). Thresholds are fixed here, not tuned.
* Interaction / nonlinearity risk (`mi.plan.pmm_interaction_risk`): a PMM target enters (a) a substantive analysis
  term the user declared (interaction "x*z" or square "x^2"), or (b) a passive variable of the plan whose expression
  multiplies it or raises it to a power. Reported with whether a compatible passive term is in the plan (for (a)).
* `norm_alternative(plan, targets)` returns a NEW plan with method `norm` for the chosen PMM targets (donors removed;
  each change recorded in user_overrides as ("method:<t>", "pmm", "norm")); bounds are refused for norm (the engine
  never clamps). `compare_sets` summarises the imputed values of two sets side by side (means, SDs, share outside the
  observed range) - the pooled comparison is the Sensitivity tab's alternative-plan comparison.
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Mapping, Sequence

import numpy as np

from .capabilities import MIRefusal
from .missingness import CellState, FrozenView, same_level

TAIL_BEYOND = 0.05
TAIL_OUTER = 0.30
MIN_EVALUABLE = 5
GUIDANCE_VERSION = "sx-mi-pmm-guidance/1"
NO_GUARANTEE = ("Guidance only: these diagnostics describe where PMM cannot extrapolate; they do not prove that pmm or "
                "norm is valid (MAR cannot be verified from the observed data), and nothing is changed automatically.")


def _design(view: FrozenView, preds: Sequence[str]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """(X with intercept, row mask of complete predictors, column names) for the predictors."""
    n = view.n_rows
    cols = [np.ones(n)]
    names = ["(Intercept)"]
    ok = np.ones(n, dtype=bool)
    for p in preds:
        v = view.var(p)
        obs = view.state(p) == CellState.OBSERVED
        ok &= obs
        vals = view.values[p].to_numpy()
        if v.is_categorical:
            for code in list(v.levels or ())[1:]:
                cols.append(np.array([1.0 if (o and same_level(x, code)) else 0.0 for o, x in zip(obs, vals)]))
                names.append(f"{p}={code}")
        else:
            col = np.where(obs, vals, np.nan).astype(float)
            cols.append(np.nan_to_num(col, nan=0.0))
            names.append(p)
    return np.column_stack(cols), ok, names


def target_diagnostics(view: FrozenView, target: str, predictors: Sequence[str]) -> dict[str, Any]:
    y_obs = view.state(target) == CellState.OBSERVED
    y_mis = view.missing_mask(target)
    X, ok, names = _design(view, predictors)
    fit_rows = y_obs & ok
    ev_rows = y_mis & ok
    out: dict[str, Any] = {"target": target, "predictors": list(predictors), "n_observed": int(y_obs.sum()),
                           "n_missing": int(y_mis.sum()), "n_fit": int(fit_rows.sum()), "n_evaluable": int(ev_rows.sum())}
    if not predictors:
        out.update(status="no_predictors", note="no predictors: PMM draws from the marginal observed values")
        return out
    Xf = X[fit_rows]
    y = view.values[target].to_numpy(dtype=float)[fit_rows]
    if Xf.shape[0] <= Xf.shape[1] or np.linalg.matrix_rank(Xf) < Xf.shape[1]:
        out.update(status="not_computable", note="too few complete rows or a rank-deficient predictor design")
        return out
    beta, *_ = np.linalg.lstsq(Xf, y, rcond=None)
    eta_o = Xf @ beta
    eta_m = X[ev_rows] @ beta
    out["status"] = "ok"
    if len(eta_m) == 0:
        out.update(beyond_range=0.0, outer_tails=0.0, std_mean_difference=None, per_predictor={})
        return out
    lo, hi = float(eta_o.min()), float(eta_o.max())
    q05, q95 = (float(x) for x in np.quantile(eta_o, [0.05, 0.95]))
    sd = float(eta_o.std(ddof=1)) if len(eta_o) > 1 else 0.0
    out.update(beyond_range=float(np.mean((eta_m < lo) | (eta_m > hi))),
               outer_tails=float(np.mean((eta_m < q05) | (eta_m > q95))),
               std_mean_difference=(float(eta_m.mean() - eta_o.mean()) / sd) if sd > 0 else None,
               eta_observed_range=[lo, hi], eta_missing_range=[float(eta_m.min()), float(eta_m.max())])
    per = {}
    for p in predictors:
        if view.var(p).is_categorical:
            continue
        x = view.values[p].to_numpy(dtype=float)
        xo, xm = x[fit_rows], x[ev_rows]
        per[p] = float(np.mean((xm < xo.min()) | (xm > xo.max())))
    out["per_predictor"] = per
    return out


def _term_tuple(term: Any) -> tuple[str, ...]:
    if isinstance(term, str):
        t = term.replace(" ", "")
        if "^" in t:
            v, _p = t.split("^", 1)
            return (v, v)
        return tuple(x for x in t.replace(":", "*").split("*") if x)
    return tuple(str(x) for x in term)


def _passive_terms(plan: Any) -> list[tuple[str, tuple[str, ...]]]:
    """Passive variables whose expression multiplies sources or raises one to a power: (name, sources)."""
    out = []
    for p in plan.passives:
        node = p.expression

        def has_nonlinear(n: Mapping[str, Any]) -> bool:
            if "op" in n:
                if n["op"] in ("*", "^") and any("var" in a or "op" in a or "fn" in a for a in n["args"]):
                    if n["op"] == "^" or sum(1 for a in n["args"] if "const" not in a) >= 2:
                        return True
                return any(has_nonlinear(a) for a in n["args"])
            if "arg" in n:
                return has_nonlinear(n["arg"])
            return False

        if has_nonlinear(node):
            out.append((p.name, tuple(p.expr.sources())))
    return out


def guidance(plan: Any, view: FrozenView, substantive_terms: Iterable[Any] = ()) -> dict[str, Any]:
    """Per PMM target diagnostics and warning flags (plan.Flag); never modifies the plan."""
    from .plan import _flag

    terms = [_term_tuple(t) for t in substantive_terms]
    passive = _passive_terms(plan)
    out: dict[str, Any] = {"version": GUIDANCE_VERSION, "thresholds": {"beyond_range": TAIL_BEYOND,
                           "outer_tails": TAIL_OUTER, "min_evaluable": MIN_EVALUABLE},
                           "targets": [], "flags": [], "note": NO_GUARANTEE}
    for t in plan.targets:
        if t.method != "pmm":
            continue
        d = target_diagnostics(view, t.name, list(t.predictors))
        d["interaction_terms"] = []
        for tt in terms:
            if t.name in tt:
                compat = any(sorted(src) == sorted(set(tt)) or (len(set(tt)) == 1 and set(src) == set(tt))
                             for _n, src in passive)
                d["interaction_terms"].append({"term": "*".join(tt) if len(set(tt)) > 1 else f"{tt[0]}^2",
                                               "source": "declared analysis term",
                                               "compatible_passive_in_plan": compat})
        for name, src in passive:
            if t.name in src:
                d["interaction_terms"].append({"term": name, "source": "passive variable of the plan",
                                               "compatible_passive_in_plan": True})
        if d.get("status") == "ok" and d["n_evaluable"] >= MIN_EVALUABLE and (
                d["beyond_range"] >= TAIL_BEYOND or d["outer_tails"] >= TAIL_OUTER):
            f = _flag("mi.plan.pmm_tail_risk", t.name,
                      f"{d['beyond_range']:.0%} of {d['n_evaluable']} evaluable missing rows beyond the observed "
                      f"predicted range, {d['outer_tails']:.0%} in the outer 5 % tails")
            out["flags"].append(f)
            d["tail_flag"] = True
        else:
            d["tail_flag"] = False
        if d["interaction_terms"]:
            miss = [x["term"] for x in d["interaction_terms"] if not x["compatible_passive_in_plan"]]
            out["flags"].append(_flag("mi.plan.pmm_interaction_risk", t.name,
                                      ", ".join(x["term"] for x in d["interaction_terms"])
                                      + (f"; not represented in the imputation model: {', '.join(miss)} (add a passive "
                                         "product / square as a predictor)" if miss else "")))
        out["targets"].append(d)
    return out


def rationale_lines(g: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The guidance as plan rationale entries ('pmm_guidance:<target>', text): stored with the set (the rationale is
    not part of the plan identity) and shown in the pooled report."""
    out = []
    for d in g.get("targets", []):
        if d.get("status") != "ok":
            continue
        txt = (f"PMM guidance for {d['target']}: {d['n_evaluable']} of {d['n_missing']} missing rows evaluable; "
               f"{d['beyond_range']:.1%} beyond the observed predicted range, {d['outer_tails']:.1%} in the outer 5 % "
               "tails (about 10 % expected without tail concentration)")
        if d.get("tail_flag"):
            txt += "; tail risk flagged (mi.plan.pmm_tail_risk): compare with the norm alternative"
        if d.get("interaction_terms"):
            txt += "; enters " + ", ".join(x["term"] for x in d["interaction_terms"]) + \
                   " (mi.plan.pmm_interaction_risk)"
        out.append((f"pmm_guidance:{d['target']}", txt + ". " + NO_GUARANTEE))
    return out


def with_guidance(plan: Any, view: FrozenView, substantive_terms: Iterable[Any] = ()) -> tuple[Any, dict[str, Any]]:
    """(plan with the guidance appended to its rationale - identity unchanged -, guidance)."""
    g = guidance(plan, view, substantive_terms)
    keep = tuple(r for r in plan.rationale if not str(r[0]).startswith("pmm_guidance:"))
    return plan.with_changes(rationale=keep + tuple(rationale_lines(g))), g


def norm_alternative(plan: Any, targets: Iterable[str] | None = None) -> Any:
    """A NEW plan with method norm for the chosen PMM targets (default: every PMM target); recorded overrides; the
    plan must be confirmed and run as its own set. Bounds are refused (norm draws are never clamped)."""
    chosen = set(targets) if targets is not None else {t.name for t in plan.targets if t.method == "pmm"}
    if not chosen:
        raise MIRefusal("mi.plan.method_unknown", "no PMM target to compare with norm")
    new, over = [], list(plan.user_overrides)
    for t in plan.targets:
        if t.name in chosen:
            if t.method != "pmm":
                raise MIRefusal("mi.plan.method_ineligible", f"{t.name} is imputed by {t.method}, not pmm")
            if t.lower is not None or t.upper is not None:
                raise MIRefusal("mi.plan.constraint_method", f"{t.name}: bounds are kept by pmm only; norm draws are "
                                "never clamped")
            new.append(t.__class__(t.name, "norm", t.predictors, None, None, None))
            over.append((f"method:{t.name}", "pmm", "norm"))
        else:
            new.append(t)
    rat = tuple(r for r in plan.rationale if not str(r[0]).startswith("pmm_guidance:")) + (
        ("norm_alternative", "Alternative plan for the PMM comparison (I01): " + ", ".join(sorted(chosen))
         + " imputed by norm (Bayesian linear regression; can impute values outside the observed range; assumes a "
           "normal linear model). Run it as a separate set and compare the pooled results in the Sensitivity tab; "
           "neither plan is chosen because of its result."),)
    return plan.with_changes(targets=tuple(new), user_overrides=tuple(over), rationale=rat,
                             scenario_label=(plan.scenario_label + " " if plan.scenario_label else "") + "norm alternative")


def compare_sets(a: Any, b: Any, targets: Sequence[str] | None = None) -> dict[str, Any]:
    """Side-by-side summary of the imputed values of two sets of the same view (pooled over each set's imputations):
    n imputed cells, mean, SD, share outside the observed range of the variable. Descriptive only."""
    if a.manifest["plan"].get("view_hash") != b.manifest["plan"].get("view_hash"):
        raise MIRefusal("mi.plan.view_mismatch", "the two sets were made on different views")
    names = targets or [v["name"] for v in a.variables if v.get("method") and v.get("levels") is None]
    rows = []
    for n in names:
        rec: dict[str, Any] = {"variable": n}
        for lab, s in (("a", a), ("b", b)):
            frames = s.completed_all()
            orig = frames[0][n].to_numpy(dtype=float)
            mask = _imputed_mask(s, n)
            obs = orig[~mask]
            vals = np.concatenate([f[n].to_numpy(dtype=float)[mask] for f in frames]) if mask.any() else np.array([])
            rec[lab] = {"method": next((v.get("method") for v in s.variables if v["name"] == n), ""),
                        "n_imputed": int(len(vals)), "mean": float(vals.mean()) if len(vals) else None,
                        "sd": float(vals.std(ddof=1)) if len(vals) > 1 else None,
                        "outside_observed_range": float(np.mean((vals < obs.min()) | (vals > obs.max())))
                        if len(vals) and len(obs) else None,
                        "observed_mean": float(obs.mean()) if len(obs) else None}
        rows.append(rec)
    return {"rows": rows, "note": "Descriptive comparison of imputed values (pooled over imputations); compare the "
                                  "pooled analyses in the Sensitivity tab. " + NO_GUARANTEE}


def _imputed_mask(s: Any, name: str) -> np.ndarray:
    """Imputed cell positions of `name` (store.ImputationSet.where: 0-based view rows) as a boolean row mask."""
    mask = np.zeros(len(s.row_ids()), dtype=bool)
    pos = s.where.get(name)
    if pos is not None:
        mask[np.asarray(pos, dtype=int)] = True
    return mask
