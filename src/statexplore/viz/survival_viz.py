"""v1.9.0: Studio drawings of the time-to-event results (S01-S06), from the tables of the verified typed record. Curves are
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
    censored = any("competing event is treated as censored" in m for m in result.messages)
    net = " without the competing event" if censored else ""
    if result.kind == "surv_km":
        p = _payload(result, rec, how, "survival", "survival_curve", "Survival curves (Kaplan-Meier)" + net, "probability without the event",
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
    elif result.kind == "surv_aft" or result.kind == "surv_fg" or result.kind.startswith("surv_cox"):
        named = (result.inputs.get("options") or {}).get("competing") is not None
        co = [r for r in _rows(rec, "Coefficients") if r["term"] != "(Intercept)"]
        col, word, lo, hi = {"surv_fg": ("subdistribution_hr", "Subdistribution hazard ratio", "shr_ci_low", "shr_ci_high"),
                             "surv_aft": ("time_ratio", "Time ratio", "tr_ci_low", "tr_ci_high")}.get(
            result.kind, ("hazard_ratio", "Hazard ratio", "hr_ci_low", "hr_ci_high"))
        kind = {"surv_fg": "subdistribution_ratios", "surv_aft": "time_ratios"}.get(result.kind, "hazard_ratios")
        p = _payload(result, rec, how, kind, kind, word + "s" + net, word.lower() + " (log axis)", ci + "Wald interval")
        _estimates(p, [str(r["term"]) for r in co], [r[col] for r in co], [r[lo] for r in co], [r[hi] for r in co],
                   word.lower() + " with its interval", null=1.0)
        p.ylab, p.y_log = word.lower(), True
        out.append(p)
        rows = _rows(rec, "Adjusted survival curves")
        if rows:
            p = _payload(result, rec, how, "adjusted", "adjusted_survival", "Adjusted survival curves for named profiles" + (" (without the competing event)" if named else ""),
                         "predicted probability without the event", ci + "pointwise limits, log-log scale")
            _steps(p, rows, 1.0)
            p.ylab = "predicted probability without the event"
            out.append(p)
        rows = _rows(rec, "Predicted cumulative incidence")
        if rows:
            p = _payload(result, rec, how, "predicted_incidence", "predicted_incidence", "Predicted cumulative incidence for named profiles",
                         "predicted probability of the event", "none")
            _steps(p, rows, 0.0)
            p.ylab = "predicted cumulative incidence"
            out.append(p)
    return out
