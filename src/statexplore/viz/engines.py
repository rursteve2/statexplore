"""Renderer compatibility, automatic selection and manual override (D-02 – D-05).

Selection is deterministic and explained. The rule (proposed default, D-04): fitted payloads and every payload with an
explicit interval → ggplot2 (identity layers of the payload); raw exploratory plots → flexplot when it is installed and
the plot type has a flexplot route (it draws the raw data with ITS OWN summaries / fit, labelled), otherwise ggplot2.
Base R draws the same payload and is chosen only manually or when ggplot2 is missing. A failed or incompatible manual
choice never falls back silently.
"""
from __future__ import annotations

from dataclasses import dataclass

from .payload import Payload

ENGINES = {"ggplot2": "ggplot2", "base": "Base R graphics", "flexplot": "flexplot"}
PACKAGES = {"ggplot2": ["ggplot2"], "base": [], "flexplot": ["flexplot", "ggplot2"]}
FLEXPLOT_TYPES = ("scatter", "histogram", "box", "means")
SAME_PAYLOAD = ("ggplot2", "base")          # engines that draw exactly the payload numbers
FLEXPLOT_VERSION = "0.27.0"                  # the bundled, verified version (AD-02); any other version is refused
# REQ-07: what flexplot draws per raw route (its OWN summaries, verified against independent computations)
FLEXPLOT_DRAWS = {
    "scatter": "the raw points and its own least-squares line with a 95% confidence band per series and panel "
               "(verified against independent OLS fits; the band is always 95%, whatever interval level is set)",
    "histogram": "its own histogram bins (verified: right-closed counts on its own bin edges; its bin edges differ "
                 "from the Studio payload's)",
    "box": "the raw points (jittered) with the MEDIAN and the first / third QUARTILES of each cell (verified, type 7) "
           "— not a Tukey box with whiskers; flexplot orders the categories itself (by its summaries)",
    "means": "the raw points (jittered) with the MEDIAN and the first / third QUARTILES of each cell (verified, "
             "type 7) — NOT the payload's means and t intervals; flexplot orders the categories itself (by its "
             "summaries)",
}
# REQ-07: fitted (stored-result) payloads, per class, with the reason flexplot is refused
FLEXPLOT_FITTED_REFUSAL = {
    "fitted_line_band": "flexplot would refit the model (its line comes from its own lm / glm fit); the Studio never "
                        "refits a stored result, and the stored Wald band (link scale, the result's covariance) is not "
                        "a flexplot band",
    "fitted_trajectories": "flexplot::visualize() needs the fitted mixed / GEE model object, which is not stored; "
                           "refitting it is not allowed",
    "fitted_forest": "flexplot has no route for a stored coefficient table",
    "fitted_estimate_ci": "flexplot has no route for a stored estimate with the test's interval",
    "fitted_points_ci": "flexplot would draw medians / quartiles, not the stored group means and t intervals",
    "fitted_interaction": "flexplot would compute raw cell summaries, not the stored model-based cell means",
    "fitted_scatter": "the stored diagnostic coordinates (fitted values, residuals) are not raw variables flexplot "
                      "can draw without refitting",
    "fitted_strip": "flexplot has no route for stored values with a reference line",
    "fitted_pairs": "flexplot has no route for stored paired trajectories",
    "fitted_compare_lines": "flexplot would refit each model; a multi-model overlay draws the stored numbers only",
    "fitted_compare_estimates": "flexplot has no route for stored estimates of several analyses",
    "fitted_compare_cells": "flexplot would compute raw cell summaries, not the stored group means of each analysis",
    "fitted_prediction_grid": "flexplot::visualize() would refit or predict from a model object; the Studio predicts "
                              "from the stored coefficients and covariance only",
}


@dataclass(frozen=True)
class Choice:
    engine: str
    reason: str


def compatibility(p: Payload, engine: str, available: dict[str, bool]) -> tuple[bool, str]:
    """(ok, reason) for drawing payload `p` with `engine` on this installation."""
    if engine not in ENGINES:
        return False, f"unknown engine {engine!r}"
    missing = [pk for pk in PACKAGES[engine] if not available.get(pk, False)]
    if missing:
        return False, f"the R package {', '.join(missing)} is not installed in the bundled R library"
    if engine == "flexplot":
        ver = available.get("flexplot")
        if isinstance(ver, str) and ver != FLEXPLOT_VERSION:
            return False, (f"flexplot {ver} is installed, but only the bundled, verified flexplot {FLEXPLOT_VERSION} "
                           "is used")
        if p.mode != "raw":
            why = FLEXPLOT_FITTED_REFUSAL.get(p.plot_type, "flexplot cannot draw a stored result exactly")
            return False, f"flexplot is not offered for fitted results ({p.plot_type}): {why}"
        if p.plot_type not in FLEXPLOT_TYPES or not p.flexplot:
            return False, f"flexplot has no route for a {p.plot_type} plot here"
        what = FLEXPLOT_DRAWS[p.plot_type]
        if p.capped():
            return True, (f"flexplot draws {what}; it receives all rows (the display cap does not apply)")
        return True, f"flexplot draws {what}"
    return True, f"{ENGINES[engine]} draws the payload numbers exactly (identity layers, no recomputation)"


def auto(p: Payload, available: dict[str, bool]) -> Choice:
    # flexplot is never selected automatically in alpha.4: it draws its own summaries / fit instead of the payload's
    # numbers, and per-route equality with the payload is not verified (D-04 "where exactness verified"). It stays a
    # manual, labelled choice for raw exploratory plots.
    if compatibility(p, "ggplot2", available)[0]:
        why = ("fitted payload: drawn exactly from the stored numbers" if p.mode == "fitted" else
               "raw plot drawn exactly from the payload (summaries computed once, shared by every engine)")
        return Choice("ggplot2", f"Automatic: ggplot2 — {why}")
    if compatibility(p, "base", available)[0]:
        return Choice("base", "Automatic: Base R — ggplot2 is not available; Base R draws the same payload")
    return Choice("", "No compatible renderer is available")


def resolve(p: Payload, requested: str, available: dict[str, bool]) -> Choice:
    """The effective engine for a request ('auto' or an engine). Raises ValueError for an incompatible manual choice
    (no silent fallback)."""
    if requested == "auto":
        c = auto(p, available)
        if not c.engine:
            raise ValueError(c.reason)
        return c
    ok, why = compatibility(p, requested, available)
    if not ok:
        raise ValueError(f"{ENGINES.get(requested, requested)} cannot draw this plot: {why}")
    return Choice(requested, f"Manual choice: {why}")
