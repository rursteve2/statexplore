"""Power-curve visualization for the Simulation Power workspace (v1.6.0 workstream H; P06): a typed
`viz.payload.Payload` drawn ONLY from the stored curve points (Monte Carlo power estimates with their stored interval
bounds) and the target line - nothing is re-simulated. Panel type `power_curve` is registered for the Visualization
Studio adapters (hook VIZ_ADAPTERS), so the Studio's renderers (ggplot2 / Base R scripts) draw it identically."""
from __future__ import annotations

from typing import Any

from .payload import Layer, Payload, _nums


def _fit_power_curve(p: Payload, pn: dict[str, Any]) -> None:
    pts = [q for q in pn["points"] if q.get("power") is not None]
    x = [float(q["n"]) for q in pts]
    p.layers.append(Layer("power", "line", "summary", "Monte Carlo power estimate (unconditional)",
                          {"x": x, "y": _nums([q["power"] for q in pts])}))
    p.layers.append(Layer("interval", "pointrange", "summary", f"Monte Carlo interval ({pn['interval_label']})",
                          {"x": x, "xd": x, "y": _nums([q["power"] for q in pts]), "lo": _nums([q["low"] for q in pts]),
                           "hi": _nums([q["high"] for q in pts])}))
    p.layers.append(Layer("target", "hline", "reference", "target power", {"y": [float(pn["target"])]}))
    p.xlab, p.ylab = "units per arm (grid)", "power"


ADAPTERS = {"power_curve": _fit_power_curve}


def curve_payload(curve: dict[str, Any], title: str = "Simulated power curve") -> Payload:
    """Payload of a finished (or partial, labelled) power curve from design.simulate.curve."""
    pts = curve["points"]
    lab = "Wilson / Clopper-Pearson; descriptive under adaptive stopping"
    panel = {"type": "power_curve", "points": pts, "target": curve["search"]["target"], "interval_label": lab}
    p = Payload(plot_type="fitted_power_curve", mode="fitted", title=title,
                source={"kind": "simulation", "points": [[q["n"], q["power"], q["low"], q["high"]] for q in pts]},
                spec={"panel": "power_curve"}, layers=[], scale="probability", interval=lab, teaching_key="power_curve")
    ADAPTERS["power_curve"](p, panel)
    if not all(q.get("final") for q in pts):
        p.notes.append("PARTIAL curve: at least one grid point was cancelled (not final).")
    p.notes.append(curve["search"]["note"])
    p.notes.append(curve.get("note", ""))
    return p
