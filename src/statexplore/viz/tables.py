"""Studio routes for survey and validation results (REQ-11).

These results have no separate plot data: what they display IS their stored tables. A table payload draws exactly
the stored estimates and intervals of one named table, bound to the result id, its kind, n, its analysed-row
fingerprint when it has one, and the SHA-256 of the table content (`table_sha256`). The payload is rebuilt and
re-checked from the stored table every time; a table that changed (or a result that is gone) gives a different
payload id, which the Studio's snapshot treats as stale. Nothing is refitted or recomputed.

Routes: survey means, proportions and survey-weighted coefficients (odds ratios on a log axis), weighted
row percentages of a cross-tabulation; prediction uncertainty (predicted mean with its confidence interval and, for a
Gaussian model, the prediction interval); cross-validation per-fold metrics with the cross-validated mean; holdout
training vs holdout metrics. Other validation results (discovery stability, full-procedure CV) are refused with a
reason.

EXT-A4-07 (Alpha.6): this direct table route requires the same complete sample metadata as fitted plots: the data
identity recorded at fit time with the PRESENT, matching script fingerprint, n used, and the result's recorded sample
identity (analysed-row fingerprint with the same n; for cross-validation and holdout results also the partition
fingerprint) - `binding.table_sample_problems`. The payload source carries them, so a changed sample, partition,
script or table changes the payload id and the drawing becomes stale. Historical results without them load and show
their tables, but are not drawn. REQ-11: per-row values (predictions over a grid of x) and metrics (one value per split
or sample, not per row) are labelled as such; no row-level data is drawn.
"""
from __future__ import annotations

import math
from typing import Any

from ..core.identity import digest
from .binding import table_sample_problems
from .payload import Layer, Payload, PayloadError

KINDS = ("survey", "prediction_uncertainty", "cross_validation", "holdout_evaluation")
REFUSED = {"discovery_stability": "selection frequencies of a search are not an estimate with an interval",
           "procedure_cv": "full-procedure validation summaries have no per-estimate interval to draw",
           "procedure_cv_longitudinal": "full-procedure validation summaries have no per-estimate interval to draw"}


def _num(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def has_table_panels(result) -> bool:
    try:
        return bool(_routes(result))
    except PayloadError:
        return False


def unavailable_reason(result) -> str:
    return REFUSED.get(result.kind, "no Studio route is defined for this result")


def _tab(result, name: str):
    return next((t for t in result.tables if t.name == name and t.rows), None)


def _routes(result) -> list[tuple[str, Any]]:
    if result.kind not in KINDS:
        return []
    out = []
    for t in result.tables:
        if not t.rows:
            continue
        c = t.columns
        if result.kind == "survey":
            if t.name == "Weighted means" and {"variable", "mean", "ci_low", "ci_high"} <= set(c):
                out.append(("estimates", t))
            elif t.name.startswith("Weighted proportions: ") and {"category", "proportion", "ci_low", "ci_high"} <= set(c):
                out.append(("estimates", t))
            elif t.name == "Survey-weighted coefficients" and {"term", "estimate", "ci_low", "ci_high"} <= set(c):
                out.append(("estimates", t))
            elif t.name == "Weighted row percentages" and t.row_names:
                out.append(("bars", t))
        elif result.kind == "prediction_uncertainty" and t.name == "Predictions" and \
                {"predicted", "ci_low", "ci_high"} <= set(c):
            out.append(("prediction", t))
        elif result.kind == "cross_validation" and t.name == "Per-fold results" and "split" in c:
            out.append(("folds", t))
        elif result.kind == "holdout_evaluation" and t.name == "Holdout performance" and \
                {"metric", "training", "holdout"} <= set(c):
            out.append(("holdout", t))
    return out


def _source(result, t) -> dict[str, Any]:
    v = result.values if isinstance(result.values, dict) else {}
    si = v.get("sample_identity") if isinstance(v.get("sample_identity"), dict) else {}
    prov = v.get("analysis_provenance") if isinstance(v.get("analysis_provenance"), dict) else {}
    return {"kind": "result_table", "result_id": result.id, "result_kind": result.kind, "table": t.name,
            "table_sha256": digest([t.name, t.columns, t.rows, t.row_names]), "rows": si.get("rows"),
            "partition": si.get("partition"), "n_used": result.n_used, "content_id": prov.get("content_id"),
            "view_id": prov.get("view_id"), "script_sha256": prov.get("script_sha256")}


def table_payloads(result) -> list[Payload]:
    """One payload per drawable stored table (exact stored numbers)."""
    routes = _routes(result)
    if not routes:
        raise PayloadError(f"no Studio route for this result: {unavailable_reason(result)}")
    bad = table_sample_problems(result)
    if bad:
        raise PayloadError(f"the result {result.id} cannot be drawn: " + "; ".join(bad[:4]))
    out = []
    for how, t in routes:
        out += {"estimates": _estimates, "bars": _bars, "prediction": _prediction, "folds": _folds,
                "holdout": _holdout}[how](result, t)
    for p in out:
        p.notes.append(f"Drawn from the stored table '{p.source['table']}' of result {result.id} ({result.title}); "
                       "nothing is refitted or recomputed.")
        p.verification = [f"bound to result {result.id} and the SHA-256 of its table '{p.source['table']}'",
                          "data identity and script fingerprint recorded at fit time; analysed rows and n"
                          + (" and the partition" if p.source.get("partition") else "") + " recorded with the result"]
    return out


def _base(result, t, plot_type: str, title: str, key: str) -> Payload:
    return Payload(plot_type=plot_type, mode="fitted", title=title, source=_source(result, t),
                   spec={"result_id": result.id, "table": t.name}, layers=[], teaching_key=key)


def _check_interval(name, est, lo, hi):
    for e, a, b in zip(est, lo, hi):
        if e is None:
            raise PayloadError(f"the table '{name}' has a missing estimate")
        if a is not None and b is not None and not a - 1e-12 * abs(e) <= e <= b + 1e-12 * abs(e):
            raise PayloadError(f"the table '{name}' has an estimate outside its interval")


def _estimates(result, t) -> list[Payload]:
    c = t.columns
    if t.name == "Weighted means":
        lab, est, lo, hi = "variable", "mean", "ci_low", "ci_high"
        what, log = "Survey-weighted means", False
    elif t.name.startswith("Weighted proportions: "):
        lab, est, lo, hi = "category", "proportion", "ci_low", "ci_high"
        what, log = t.name.replace("Weighted proportions: ", "Survey-weighted proportions of "), False
    elif "odds_ratio" in c:
        lab, est, lo, hi = "term", "odds_ratio", "or_ci_low", "or_ci_high"
        what, log = "Survey-weighted odds ratios", True
    else:
        lab, est, lo, hi = "term", "estimate", "ci_low", "ci_high"
        what, log = "Survey-weighted coefficients", False
    rows = [r for r in t.rows if not (lab == "term" and r[c.index("term")] == "(Intercept)")]
    labels = [str(r[c.index(lab)]) for r in rows]
    y = [_num(r[c.index(est)]) for r in rows]
    a = [_num(r[c.index(lo)]) for r in rows]
    b = [_num(r[c.index(hi)]) for r in rows]
    _check_interval(t.name, y, a, b)
    p = _base(result, t, "table_estimates", what, "table_estimates")
    xs = [i + 1.0 for i in range(len(labels))]
    p.x_categories = labels
    p.y_log = log
    p.layers.append(Layer("estimates", "pointrange", "summary", "design-based estimates with intervals",
                          {"x": xs, "xd": xs, "y": y, "lo": a, "hi": b}))
    if lab == "term":
        p.layers.append(Layer("null", "hline", "reference", "no effect", {"y": [1.0 if log else 0.0]}))
    p.scale = "ratio scale (log axis)" if log else ("proportion" if est == "proportion" else "outcome units")
    p.interval = "design-based interval as in the table (" + (t.notes or "survey::svymean / svyglm") + ")"
    p.ylab = est.replace("_", " ")
    return [p]


def _bars(result, t) -> list[Payload]:
    cols = list(t.columns)
    rows = t.row_names
    p = _base(result, t, "table_bars", "Weighted row percentages", "table_bars")
    k = len(cols)
    data = {c: [] for c in ("series", "x", "xd", "y")}
    for xi, rn in enumerate(rows):
        for si, cn in enumerate(cols):
            v = _num(t.rows[xi][si])
            data["series"].append(str(cn)); data["x"].append(xi + 1.0)
            data["xd"].append(xi + 1.0 + (-0.3 + 0.6 * si / (k - 1) if k > 1 else 0.0)); data["y"].append(v)
    p.x_categories = [str(r) for r in rows]
    p.series_order = [str(c) for c in cols]
    p.layers.append(Layer("percent", "bar", "summary", "weighted row percentages", data))
    p.scale, p.interval, p.ylab = "percent of the row (weighted)", "none", "row percent"
    return [p]


def _prediction(result, t) -> list[Payload]:
    c = t.columns
    xcol = c[0]
    xs = [_num(r[0]) for r in t.rows]
    y = [_num(r[c.index("predicted")]) for r in t.rows]
    lo = [_num(r[c.index("ci_low")]) for r in t.rows]
    hi = [_num(r[c.index("ci_high")]) for r in t.rows]
    _check_interval(t.name, y, lo, hi)
    p = _base(result, t, "table_prediction", f"Predictions over {xcol}", "table_prediction")
    p.xlab, p.ylab = str(xcol), "predicted"
    if any(v is None for v in xs):                        # a categorical x: one point with its interval per level
        labels = [str(r[0]) for r in t.rows]
        pos = [i + 1.0 for i in range(len(labels))]
        p.x_categories = labels
        p.layers.append(Layer("ci", "pointrange", "model", "predicted mean with its confidence interval",
                              {"x": pos, "xd": pos, "y": y, "lo": lo, "hi": hi}))
    else:
        has_pi = {"pi_low", "pi_high"} <= set(c)
        ci_s = "confidence interval" if has_pi else "all"
        if has_pi:
            p.layers.append(Layer("pi", "ribbon", "model", "prediction interval for one new observation",
                                  {"series": ["prediction interval"] * len(xs), "x": xs,
                                   "lo": [_num(r[c.index("pi_low")]) for r in t.rows],
                                   "hi": [_num(r[c.index("pi_high")]) for r in t.rows]}))
        p.layers.append(Layer("ci", "ribbon", "model", "confidence interval of the predicted mean",
                              {"series": [ci_s] * len(xs), "x": xs, "lo": lo, "hi": hi}))
        p.layers.append(Layer("fit", "line", "model", "predicted mean",
                              {"series": [ci_s] * len(xs), "x": xs, "y": y}))
        if has_pi:
            p.series_order = ["confidence interval", "prediction interval"]
            p.series_title = "interval"
    p.scale = "response scale (one prediction per grid value of the stored table; no individual rows)"
    p.interval = "as in the table: confidence interval of the mean" + (
        " and prediction interval for one new observation" if "pi_low" in c else "")
    return [p]


def _folds(result, t) -> list[Payload]:
    c = t.columns
    metrics = [m for m in c if m not in ("split", "n_train", "n_test")]
    summ = _tab(result, "Cross-validation summary")
    mean = {}
    if summ is not None:
        sc = summ.columns
        mean = {str(r[sc.index("metric")]): _num(r[sc.index("cv_mean")]) for r in summ.rows}
    out = []
    splits = [str(r[c.index("split")]) for r in t.rows]
    for m in metrics:
        y = [_num(r[c.index(m)]) for r in t.rows]
        p = _base(result, t, "table_folds", f"Cross-validated {m} per split", "table_folds")
        p.spec["metric"] = m
        xs = [i + 1.0 for i in range(len(splits))]
        p.x_categories = splits
        p.layers.append(Layer("folds", "point", "summary", f"{m} of each test split (one metric per split, computed over "
                              "that split's test rows; not a per-row value)", {"x": xs, "xd": xs, "y": y}))
        if mean.get(m) is not None:
            p.layers.append(Layer("cv_mean", "hline", "reference", "mean over the splits (summary table)",
                                  {"y": [mean[m]]}))
        p.scale, p.interval, p.ylab = f"{m}: one value per split (a metric, not per-row data)", "none", m
        if any(v is None for v in y):
            p.notes.append(f"{m} is undefined in {sum(v is None for v in y)} split(s) (not drawn).")
        out.append(p)
    return out


def _holdout(result, t) -> list[Payload]:
    c = t.columns
    out = []
    for r in t.rows:
        m = str(r[c.index("metric")])
        p = _base(result, t, "table_holdout", f"{m}: training vs holdout", "table_holdout")
        p.spec["metric"] = m
        p.x_categories = ["training", "holdout"]
        p.layers.append(Layer("metric", "point", "summary", f"{m} on the training rows and on the holdout (one metric "
                              "per sample, not per-row values)",
                              {"x": [1.0, 2.0], "xd": [1.0, 2.0],
                               "y": [_num(r[c.index("training")]), _num(r[c.index("holdout")])]}))
        p.scale, p.interval, p.ylab = m, "none", m
        out.append(p)
    return out


def verify_table_payload(result, p: Payload) -> list[str]:
    """[] when `p` is still exactly what the result's stored table gives (EXT-A4-16 / REQ-11)."""
    if result is None or result.id != p.source.get("result_id"):
        return ["the result behind this plot is no longer in the project"]
    bad = table_sample_problems(result)
    if bad:
        return bad
    t = _tab(result, p.source.get("table"))
    if t is None or _source(result, t)["table_sha256"] != p.source.get("table_sha256"):
        return ["the stored table behind this plot has changed"]
    if _source(result, t) != p.source:
        return ["the sample, partition, data identity or script behind this plot has changed"]
    return []
