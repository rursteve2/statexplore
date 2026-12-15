"""A finished simulation power curve stored as a project result ON USER REQUEST (v1.6.0 workstream J).

Simulation power runs (workstream H) plan a study: they fit no project data and are not project results by default.
When the user presses "Store curve in project" in the Simulation Power workspace, the curve becomes an ordinary
(untyped) project result of kind ``sim_power_curve`` so it can be drawn in the Visualization Studio, exported in
Reports and kept with the project:

- ``values["power_curve"] = {"curve": <the curve exactly as computed>, "sha256": <binding>, "spec", "settings", ...}``;
  the SHA-256 of the canonical curve JSON is verified before the Studio draws it (viz.typed_viz), so an edited or
  damaged record is refused, never drawn;
- one table "Power curve" (one row per grid value: units per arm, arms, Monte Carlo power, interval bounds, valid fits /
  attempts, final) and one table "Decision" (the pinned rule, target, decision);
- status WARNING (and a message) when any grid point is PARTIAL (cancelled) or had excess failures;
- no R script: the curve was produced by the simulation engine's per-replicate batch scripts (their SHA-256 is in each
  run's journal header); the result records that the exact engine replay is the Simulation Power workspace itself and
  that "Your analysis in R" there is an ILLUSTRATIVE template. Nothing here refits or re-simulates.
"""
from __future__ import annotations

import copy
from typing import Any

from ..core.schema import AnalysisResult, EngineInfo, Status, Table
from ..viz.typed_viz import POWER_KIND, curve_digest

CURVE_COLUMNS = ["units_per_arm", "arms", "power", "mc_low", "mc_high", "valid", "attempts", "final",
                 "excess_failures", "power_conditional"]
NO_SCRIPT = ("A simulation power curve fits no project data; it was produced by the simulation engine's per-replicate "
             "R batch scripts (fingerprints in each run's journal header). Re-run it in the Simulation Power workspace "
             "with the stored design, settings and seed; 'Your analysis in R' there is an illustrative template.")


def curve_result(curve: dict[str, Any], spec: dict[str, Any] | None = None, settings: dict[str, Any] | None = None,
                 grid: list[int] | None = None, ratio: float = 1.0, title: str = "") -> AnalysisResult:
    if not isinstance(curve, dict) or not curve.get("points") or not isinstance(curve.get("search"), dict):
        raise ValueError("no finished power curve to store")
    c = copy.deepcopy(curve)
    pts = c["points"]
    rows = [[p["n"], " / ".join(str(a) for a in p.get("arms") or []), p.get("power"), p.get("low"), p.get("high"),
             p.get("valid"), p.get("attempts"), bool(p.get("final")), bool(p.get("excess_failures")),
             p.get("power_conditional")] for p in pts]
    s = c["search"]
    partial = not all(p.get("final") for p in pts)
    excess = any(p.get("excess_failures") for p in pts)
    msgs = [s.get("note", ""), c.get("note", ""), NO_SCRIPT]
    if partial:
        msgs.insert(0, "PARTIAL curve: at least one grid point was cancelled (not final); its estimate is not final.")
    if excess:
        msgs.insert(0, "At least one grid point had more than 10 % failed fits (p06.excess_failures): its power is "
                       "reported but excluded from the decision.")
    seed = (settings or {}).get("seed")
    res = AnalysisResult(
        kind=POWER_KIND, title=title or "Simulated power curve",
        engine=EngineInfo("R", "simulation engine (design.simulate)", {}), script="",
        inputs={"analysis": POWER_KIND, "spec": copy.deepcopy(spec or {}), "settings": copy.deepcopy(settings or {}),
                "grid": list(grid or [p["n"] for p in pts]), "ratio": ratio, "target": s.get("target")},
        status=Status.WARNING if (partial or excess) else Status.OK, n_used=None,
        missing_data="not applicable (simulated data; no project data are used)",
        tables=[Table("Power curve", list(CURVE_COLUMNS), rows,
                      notes="Monte Carlo power (unconditional: failed fits count as non-rejections) with its Monte Carlo "
                            "interval (Wilson / Clopper-Pearson; descriptive under adaptive stopping); common random "
                            "numbers across grid points."),
                Table("Decision", ["rule", "target", "units_per_arm", "non_monotone_estimates"],
                      [[s.get("rule"), s.get("target"), s.get("n"), bool(s.get("non_monotone_estimates"))]],
                      notes="Neither monotonicity nor an exact minimal n is claimed.")],
        values={"power_curve": {"curve": c, "sha256": curve_digest(c), "schema": "sx-power-curve/1"}},
        messages=[m for m in msgs if m], seed=seed)
    return res
