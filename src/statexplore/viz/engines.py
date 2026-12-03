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
        if p.mode != "raw":
            return False, ("flexplot draws raw data with its own fit; it cannot draw a stored model payload exactly, "
                           "so it is not offered for fitted results")
        if p.plot_type not in FLEXPLOT_TYPES or not p.flexplot:
            return False, f"flexplot has no route for a {p.plot_type} plot here"
        if p.capped():
            return True, ("flexplot receives all rows (the display cap does not apply to its own summaries); "
                          "it draws its own summaries")
        return True, "flexplot draws the raw data with its own summaries / fit (labelled in the plot notes)"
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
