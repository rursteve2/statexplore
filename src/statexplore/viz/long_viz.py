"""Longitudinal visualizations (v1.6.0 workstream F, L06-L08): individual traces with conditional and fixed-only fitted
values, the fixed curve per declared profile, the fixed curve at declared times with its confidence interval, and the
within / between scatter panels. Typed `viz.payload.Payload`s built ONLY from the numbers a longitudinal result stored
(result.values["fit"]["traces"] / ["long"] and its contrast tables): nothing is recomputed or refitted. Panel types are
registered for the Visualization Studio adapters (hook VIZ_ADAPTERS); `payloads(result)` gives the ready payloads."""
from __future__ import annotations

from typing import Any

from .payload import Layer, Payload, _nums


def _fit_traces(p: Payload, pn: dict[str, Any]) -> None:
    tr = pn["traces"]
    obs = {"series": [str(s) for s in tr["subject"]], "x": _nums(tr["time"]), "y": _nums(tr["observed"])}
    p.layers.append(Layer("observed", "line", "raw", f"observed traces of the first {pn['n_subjects']} subjects "
                                                     "(sorted ids)", obs, pn["n_total"], len(obs["x"])))
    if pn.get("conditional"):
        p.layers.append(Layer("conditional", "point", "model", "conditional fitted values (with the subject's "
                                                               "random effects)",
                              {"x": obs["x"], "y": _nums(tr["conditional"])}))
    rows = {"series": [], "x": [], "y": []}
    for c in pn["curves"]:
        rows["series"] += [c["label"]] * len(c["time"])
        rows["x"] += _nums(c["time"])
        rows["y"] += _nums(c["fixed"])
    if rows["x"]:
        p.layers.append(Layer("fixed", "line", "model", "fixed-effects curve (random effects 0) per declared profile",
                              rows))
        p.series_order = [c["label"] for c in pn["curves"]]
    p.xlab, p.ylab = pn["xlab"], pn["ylab"]


def _fit_curve_ci(p: Payload, pn: dict[str, Any]) -> None:
    rows = {"series": [str(s) for s in pn["series"]], "x": _nums(pn["x"]), "xd": _nums(pn["x"]),
            "y": _nums(pn["y"]), "lo": _nums(pn["lo"]), "hi": _nums(pn["hi"])}
    p.layers.append(Layer("curve", "pointrange", "model", "fixed curve at the declared times with its confidence "
                                                          "interval (mean, not a prediction interval)", rows))
    p.series_order = list(dict.fromkeys(rows["series"]))
    p.xlab, p.ylab = pn["xlab"], pn["ylab"]


def _fit_wb(p: Payload, pn: dict[str, Any]) -> None:
    x, y = _nums(pn["x"]), _nums(pn["y"])
    p.layers.append(Layer("points", "point", "raw", pn["points_label"], {"x": x, "xd": x, "y": y}, len(x), len(x)))
    slope = pn.get("slope")
    xs = sorted(v for v in x if v is not None)
    if slope is not None and xs:
        x0, y0 = pn["anchor"]
        lo, hi = xs[0], xs[-1]
        p.layers.append(Layer("slope", "line", "model", pn["slope_label"],
                              {"x": [lo, hi], "y": [y0 + slope * (lo - x0), y0 + slope * (hi - x0)]}))
    p.xlab, p.ylab = pn["xlab"], pn["ylab"]


ADAPTERS = {"long_traces": _fit_traces, "long_curve_ci": _fit_curve_ci, "long_within_between": _fit_wb}


def panels(result) -> list[dict[str, Any]]:
    if result.status.value not in ("ok", "warning"):
        return []
    fit = result.values.get("fit") or {}
    lo = result.values.get("long") or {}
    spec = lo.get("spec") or {}
    out: list[dict[str, Any]] = []
    tr = fit.get("traces")
    sched = lo.get("schedule") or {}
    units = sched.get("units") or ""
    xlab = f"{sched.get('time', 'time')}{f' ({units})' if units else ''}"
    yname = (spec.get("outcome") or "outcome")
    if isinstance(tr, dict) and tr.get("subject"):
        cg = (lo.get("curve_grid") or {}).get("curves") or []
        out.append({"id": "traces", "type": "long_traces", "title": "Individual trajectories and fixed curve",
                    "traces": tr, "curves": cg, "conditional": spec.get("engine") not in ("mmrm", "gls"),
                    "n_subjects": len(set(tr["subject"])), "n_total": result.n_used, "xlab": xlab, "ylab": yname,
                    "scale": "outcome units", "interval": "none"})
    cur = next((t for t in result.tables if t.name == "Growth: fixed curve at declared times"), None)
    if cur is not None and cur.rows and "label" in cur.columns:
        c = {k: [r[cur.columns.index(k)] for r in cur.rows] for k in ("contrast_id", "label", "estimate", "ci_low",
                                                                       "ci_high")}
        prof = [lbl.split("(", 1)[-1].rstrip(")") for lbl in c["label"]]
        xs = [float(cid.split(".t", 1)[1]) for cid in c["contrast_id"]]
        out.append({"id": "curve_ci", "type": "long_curve_ci", "title": "Fixed curve at the declared times",
                    "series": prof, "x": xs, "y": c["estimate"], "lo": c["ci_low"], "hi": c["ci_high"],
                    "xlab": xlab, "ylab": f"mean {yname}", "scale": "outcome units",
                    "interval": "Wald confidence interval of the mean with the model's df method"})
    for w in lo.get("wb_plot") or []:
        b, wi, sl = w["between"], w["within"], w["slopes"]
        bx = [v for v in b["x"] if v is not None]
        by = [v for v in b["y_mean"] if v is not None]
        anchor = (sum(bx) / len(bx), sum(by) / len(by)) if bx else (0.0, 0.0)
        out.append({"id": f"between{w['decl']}", "type": "long_within_between",
                    "title": f"Between {w['group']}: person means of {w['x']}", "x": b["x"], "y": b["y_mean"],
                    "slope": sl.get("between"), "anchor": anchor,
                    "points_label": "one point per group: mean outcome vs group mean (unadjusted)",
                    "slope_label": "between effect from the model (adjusted), drawn through the means",
                    "xlab": f"group mean of {w['x']}", "ylab": "group mean outcome", "scale": "outcome units",
                    "interval": "none"})
        out.append({"id": f"within{w['decl']}", "type": "long_within_between",
                    "title": f"Within {w['group']}: deviations from own mean", "x": wi["x"], "y": wi["y_dev"],
                    "slope": sl.get("within"), "anchor": (0.0, 0.0),
                    "points_label": "one point per observation: deviation from own means (unadjusted)",
                    "slope_label": "within effect from the model (adjusted), through the origin",
                    "xlab": f"{w['x']} - own mean", "ylab": "outcome - own mean", "scale": "outcome units",
                    "interval": "none"})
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
        out.append(p)
    return out
