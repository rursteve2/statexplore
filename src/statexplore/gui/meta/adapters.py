"""The parts that other modules deliver: plots (viz.meta_plots, a `MetaPlot`) and explanations (analysis.meta.teaching). While a
part is missing or fails, the page says so in its place; nothing else depends on it."""
from __future__ import annotations

import importlib
import logging
from typing import Any

log = logging.getLogger(__name__)
PLOTS = {"forest": "Forest plot", "leave_one_out": "Leave-one-out plot", "funnel": "Funnel plot", "bubble": "Bubble plot"}
LEVELS = (("beginner", "Beginner"), ("intermediate", "Intermediate"), ("advanced", "Advanced"))


def _part(module: str, name: str) -> Any:
    try:
        return getattr(importlib.import_module(module), name, None)
    except ModuleNotFoundError as e:
        if e.name and module.startswith(e.name):
            return None
        raise


def plot(kind: str, contract: dict[str, Any], options: dict[str, Any]) -> tuple[Any, str]:
    """(MetaPlot or None, why there is none)."""
    try:
        fn = _part("statexplore.viz.meta_plots", kind)
        if fn is None:
            return None, f"{PLOTS[kind]}: not available in this build. The numbers are in the tables."
        p = fn(contract, options)
        return (p, "") if p.ok else (None, p.reason)
    except Exception as e:  # noqa: BLE001 - a plot never takes the page down; the reason is shown
        log.exception("meta plot %s", kind)
        return None, f"{PLOTS[kind]} could not be drawn: {e}. The numbers are in the tables."


def explain(contract: dict[str, Any], level: str, status: Any) -> list[str]:
    try:
        fn = _part("statexplore.analysis.meta.teaching", "explain")
        return list(fn(contract, level, status)) if fn is not None else ["Explanations are not available in this build."]
    except Exception as e:  # noqa: BLE001
        log.exception("meta explanation")
        return [f"The explanation could not be written: {e}"]
