"""The two parts that other modules deliver: plots (viz.meta_plots) and explanations (analysis.meta.teaching). While a part is
missing or fails, the page says so in its place; nothing else depends on it."""
from __future__ import annotations

import importlib
import io
import logging
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger(__name__)
PLOTS = {"forest": "Forest plot", "funnel": "Funnel plot", "bubble": "Bubble plot"}
LEVELS = (("beginner", "Beginner"), ("intermediate", "Intermediate"), ("advanced", "Advanced"))
DPI = 130


@dataclass
class Drawn:
    png: bytes | None = None
    rows: list[str] = field(default_factory=list)
    note: str = ""


def _part(module: str, name: str) -> Any:
    try:
        return getattr(importlib.import_module(module), name, None)
    except ModuleNotFoundError as e:
        if e.name and module.startswith(e.name):
            return None
        raise


def draw(kind: str, contract: dict[str, Any], options: dict[str, Any] | None = None) -> Drawn:
    try:
        fn = _part("statexplore.viz.meta_plots", kind)
        if fn is None:
            return Drawn(note=f"{PLOTS[kind]}: not available in this build. The numbers are in the tables.")
        fig, rows = fn(contract, dict(options or {}))
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=DPI)
        return Drawn(buf.getvalue(), [str(r) for r in rows])
    except Exception as e:  # noqa: BLE001 - a plot never takes the page down; the reason is shown
        log.exception("meta plot %s", kind)
        return Drawn(note=f"{PLOTS[kind]} could not be drawn: {e}. The numbers are in the tables.")


def explain(contract: dict[str, Any], level: str) -> list[str]:
    try:
        fn = _part("statexplore.analysis.meta.teaching", "explain")
        return list(fn(contract, level)) if fn is not None else ["Explanations are not available in this build."]
    except Exception as e:  # noqa: BLE001
        log.exception("meta explanation")
        return [f"The explanation could not be written: {e}"]
