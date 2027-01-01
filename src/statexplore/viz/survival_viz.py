"""v1.9.0: Studio drawings of the time-to-event results (S01-S03), from the tables of the verified typed record. Curves are
drawn as steps and end at the last stored time of their group. Nothing is refitted."""
from __future__ import annotations

from typing import Any

from .payload import Layer, Payload
from .typed_viz import _estimates, _f, _payload


def _rows(rec: dict[str, Any], name: str) -> list[dict[str, Any]]:
    t = ((rec.get("descriptives") or {}).get("survival") or {}).get(name)
    return [dict(zip(t["columns"], r)) for r in t["rows"]] if t else []


def _steps(p: Payload, rows: list[dict[str, Any]], start: float) -> None:
    line: dict[str, list] = {"x": [], "xd": [], "y": [], "series": []}
    band: dict[str, list] = {"x": [], "lo": [], "hi": [], "series": []}
    marks: dict[str, list] = {"x": [], "xd": [], "y": [], "series": []}
    groups = list(dict.fromkeys(str(r["group"]) for r in rows))

    def add(d: dict[str, list], **v: Any) -> None:
        for k, x in v.items():
            d[k].append(x)

    for g in groups:
        t0, y0, lim = 0.0, start, None
        add(line, x=t0, xd=t0, y=y0, series=g)
        for r in (r for r in rows if str(r["group"]) == g):
            t, y, lo, hi = (_f(r.get(k)) for k in ("time", "estimate", "ci_low", "ci_high"))
            new = (lo, hi) if lo is not None and hi is not None else None
            if t > t0:
                add(line, x=t, xd=t, y=y0, series=g)
            if y != y0:
                add(line, x=t, xd=t, y=y, series=g)
            if lim:
                add(band, x=t, lo=lim[0], hi=lim[1], series=g)
            if new and new != lim:
                add(band, x=t, lo=lo, hi=hi, series=g)
            if r.get("censored"):
                add(marks, x=t, xd=t, y=y, series=g)
            t0, y0, lim = t, y, new
    if band["x"]:
        p.layers.append(Layer("limits", "ribbon", "model", "pointwise confidence limits", band, steps=True))
    p.layers.append(Layer("curve", "line", "model", "estimated curve (steps)", line, steps=True))
    if marks["x"]:
        p.layers.append(Layer("censored", "point", "summary", "times at which people were censored", marks))
    p.series_order = groups
    p.xlab = "time"


def payloads(result: Any, rec: dict[str, Any], how: str) -> list[Payload]:
    conf = (result.inputs.get("options") or {}).get("conf") or 0.95
    ci, out = f"{float(conf) * 100:g}% ", []
    if result.kind == "surv_km":
        p = _payload(result, rec, how, "survival", "survival_curve", "Survival curves (Kaplan-Meier)", "probability without the event",
                     ci + "pointwise limits, log-log scale")
        _steps(p, _rows(rec, "Survival curve"), 1.0)
        p.ylab = "probability without the event"
        out.append(p)
    elif result.kind == "surv_cif":
        rows = _rows(rec, "Cumulative incidence curve")
        for i, cause in enumerate(dict.fromkeys(str(r["outcome"]) for r in rows)):
            p = _payload(result, rec, how, f"incidence_{i + 1}", "incidence_curve", f"Cumulative incidence: {cause}", "probability",
                         ci + "pointwise limits, log-log scale")
            _steps(p, [r for r in rows if str(r["outcome"]) == cause], 0.0)
            p.ylab = "cumulative incidence"
            out.append(p)
    else:
        co = _rows(rec, "Coefficients")
        p = _payload(result, rec, how, "hazard_ratios", "hazard_ratios", "Hazard ratios", "hazard ratio (log axis)", ci + "Wald interval")
        _estimates(p, [str(r["term"]) for r in co], [r["hazard_ratio"] for r in co], [r["hr_ci_low"] for r in co],
                   [r["hr_ci_high"] for r in co], "hazard ratio with its interval", null=1.0)
        p.ylab, p.y_log = "hazard ratio", True
        out.append(p)
        rows = _rows(rec, "Adjusted survival curves")
        if rows:
            p = _payload(result, rec, how, "adjusted", "adjusted_survival", "Adjusted survival curves for named profiles",
                         "predicted probability without the event", ci + "pointwise limits, log-log scale")
            _steps(p, rows, 1.0)
            p.ylab = "predicted probability without the event"
            out.append(p)
    return out
