"""v1.9.0: Studio drawings of the count models (N01-N03) and of diagnostic accuracy (D01, D02R), from the tables of the verified typed
record. Nothing is refitted."""
from __future__ import annotations

from typing import Any

from .payload import Layer, Payload, _nums
from .typed_viz import _estimates, _f, _payload


def _rows(rec: dict[str, Any], group: str, name: str) -> list[dict[str, Any]]:
    t = ((rec.get("descriptives") or {}).get(group) or {}).get(name)
    return [dict(zip(t["columns"], r)) for r in t["rows"]] if t else []


def _conf(result: Any) -> str:
    return f"{float((result.inputs.get('options') or {}).get('conf') or 0.95) * 100:g}% "


def counts(result: Any, rec: dict[str, Any], how: str) -> list[Payload]:
    out = []
    d = _rows(rec, "counts", "Observed and fitted counts")
    p = _payload(result, rec, how, "distribution", "count_distribution", "Observed and fitted counts", "share of all rows", "none")
    x = [float(i + 1) for i in range(len(d))]
    p.x_categories = [str(r["count"]) for r in d]
    p.layers.append(Layer("observed", "bar", "summary", "observed share", {"x": x, "xd": x, "y": _nums([r["observed"] for r in d])}))
    p.layers.append(Layer("fitted", "point", "model", "fitted share", {"x": x, "xd": x, "y": _nums([r["fitted"] for r in d])}))
    p.xlab, p.ylab = "count", "share of rows"
    out.append(p)
    for name, pid, col in (("Count part", "count_ratios", None), ("Extra-zero part", "zero_ratios", "odds_ratio"), ("Any-event part", "any_ratios", "odds_ratio")):
        t = [r for r in _rows(rec, "counts", name) if r["term"] != "(Intercept)"]
        if not t:
            continue
        col = col or ("rate_ratio" if "rate_ratio" in t[0] else "count_ratio")
        word = col.replace("_", " ")
        p = _payload(result, rec, how, pid, pid, f"{name}: {word}s", f"{word} (log axis)", _conf(result) + "Wald interval")
        _estimates(p, [str(r["term"]) for r in t], [r[col] for r in t], [r["ratio_ci_low"] for r in t], [r["ratio_ci_high"] for r in t],
                   f"{word} with its interval", null=1.0)
        p.ylab, p.y_log = word, True
        out.append(p)
    t = _rows(rec, "counts", "Predicted means")
    p = _payload(result, rec, how, "means", "count_means", "Predicted overall means for named profiles", "mean count (per unit of exposure, if given)", _conf(result) + "delta-method interval")
    _estimates(p, [str(r["group"]) for r in t], [r["mean"] for r in t], [r["mean_ci_low"] for r in t], [r["mean_ci_high"] for r in t], "predicted mean with its interval")
    p.ylab = "predicted mean"
    return [*out, p]


def accuracy(result: Any, rec: dict[str, Any], how: str) -> list[Payload]:
    conf = _conf(result)
    if result.kind == "dx_table":
        t = _rows(rec, "accuracy", "Accuracy")
        p = _payload(result, rec, how, "accuracy", "accuracy_shares", "Accuracy at the chosen cutoff", "share", conf + "Wilson interval")
        _estimates(p, [str(r["measure"]) for r in t], [r["estimate"] for r in t], [r["ci_low"] for r in t], [r["ci_high"] for r in t], "share with its interval")
        p.ylab = "share"
        return [p]
    rows: dict[str, list] = {"x": [], "xd": [], "y": [], "series": []}
    curves = list(dict.fromkeys(str(r["curve"]) for r in _rows(rec, "accuracy", "ROC curve")))
    for c in curves:
        at: dict[float, list[float]] = {}
        for r in _rows(rec, "accuracy", "ROC curve"):
            if str(r["curve"]) == c:
                x = _f(1 - r["specificity"])
                at.setdefault(0.0 if abs(x) < 1e-12 else x, []).append(_f(r["sensitivity"]))
        for x, ys in at.items():                                 # the ends of every vertical piece draw the same line as all its points
            for y in dict.fromkeys((min(ys), max(ys))):
                for k, v in (("x", x), ("xd", x), ("y", y), ("series", c)):
                    rows[k].append(v)
    p = _payload(result, rec, how, "roc", "roc_curve", "ROC curve", "share", "none")
    p.layers.append(Layer("roc", "line", "model", "ROC curve", rows, steps=True))
    p.layers.append(Layer("chance", "line", "reference", "no better than chance", {"x": [0.0, 1.0], "xd": [0.0, 1.0], "y": [0.0, 1.0], "series": [curves[0]] * 2}))
    p.series_order, p.xlab, p.ylab = curves, "1 - specificity", "sensitivity"
    out = [p]
    t = _rows(rec, "accuracy", "Area under the curve")
    p = _payload(result, rec, how, "auc", "auc", "Area under the curve", "AUC", conf + "DeLong interval")
    _estimates(p, [str(r["curve"]) for r in t], [r["auc"] for r in t], [r["ci_low"] for r in t], [r["ci_high"] for r in t], "AUC with its interval", null=0.5)
    p.ylab = "AUC"
    return [*out, p]
