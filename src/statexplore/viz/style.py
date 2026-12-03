"""Presentation settings of Studio plots (D-08 / D-13).

Style never changes a payload: it only changes how the same numbers are drawn (`presentation_id`). Precedence:
built-in defaults < application global (QSettings ``viz/style``) < project (``project.settings["viz"]["style"]``) <
the individual plot's overrides. Unknown keys are dropped and every value is validated, so an old or edited
settings file cannot inject anything into the generated R code.
"""
from __future__ import annotations

import json
from typing import Any

from ..core.identity import digest

STYLE_SCHEMA = 1
# Okabe–Ito: colour-blind safe; shapes and line types also differ by series, so colour is never the only cue.
PALETTES: dict[str, list[str]] = {
    "okabe_ito": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442", "#000000"],
    "viridis": ["#440154", "#3B528B", "#21908C", "#5DC863", "#FDE725", "#2C728E", "#75D054", "#472D7B"],
    "grey": ["#000000", "#555555", "#888888", "#AAAAAA", "#333333", "#777777", "#999999", "#BBBBBB"],
    "set2": ["#66C2A5", "#FC8D62", "#8DA0CB", "#E78AC3", "#A6D854", "#FFD92F", "#E5C494", "#B3B3B3"],
}
THEMES = ("minimal", "classic", "monochrome", "publication")
LEGEND_POSITIONS = ("bottom", "right", "top", "left", "none")
FONTS = ("sans", "serif", "mono")
UNITS = ("in", "cm")

DEFAULTS: dict[str, Any] = {
    "theme": "minimal", "palette": "okabe_ito", "base_size": 12.0, "font": "sans",
    "point_size": 1.8, "point_alpha": 0.55, "line_width": 1.0, "ribbon_alpha": 0.2,
    "show_intervals": True, "show_raw": True, "legend": "bottom", "grid": True,
    "title": None, "subtitle": None, "caption": None, "xlab": None, "ylab": None,
    "xlim": None, "ylim": None, "width": 7.0, "height": 5.0, "units": "in", "dpi": 300,
}
_PRESETS = {
    "minimal": {"theme": "minimal", "palette": "okabe_ito"},
    "classic": {"theme": "classic", "palette": "okabe_ito"},
    "monochrome": {"theme": "monochrome", "palette": "grey"},
    "publication": {"theme": "publication", "palette": "okabe_ito", "base_size": 11.0, "grid": False,
                    "dpi": 600, "width": 6.5, "height": 4.5},
}
PRESETS = tuple(_PRESETS)


class StyleError(ValueError):
    pass


def _clean(key: str, v: Any) -> Any:
    """Validated value, or StyleError."""
    if v is None and key in ("title", "subtitle", "caption", "xlab", "ylab", "xlim", "ylim"):
        return None
    if key == "theme" and v in THEMES or key == "palette" and v in PALETTES or key == "legend" and \
            v in LEGEND_POSITIONS or key == "font" and v in FONTS or key == "units" and v in UNITS:
        return v
    if key in ("show_intervals", "show_raw", "grid") and isinstance(v, bool):
        return v
    if key in ("title", "subtitle", "caption", "xlab", "ylab") and isinstance(v, str):
        if len(v) > 300:
            raise StyleError(f"{key} is too long (300 characters at most)")
        return v
    if key in ("xlim", "ylim") and isinstance(v, (list, tuple)) and len(v) == 2:
        a, b = (float(x) for x in v)
        if not a < b:
            raise StyleError(f"{key}: the lower limit must be below the upper limit")
        return [a, b]
    ranges = {"base_size": (6, 30), "point_size": (0.2, 8), "point_alpha": (0.05, 1), "line_width": (0.2, 5),
              "ribbon_alpha": (0.0, 1), "width": (1, 40), "height": (1, 40), "dpi": (72, 1200)}
    if key in ranges and isinstance(v, (int, float)) and not isinstance(v, bool):
        lo, hi = ranges[key]
        if not lo <= v <= hi:
            raise StyleError(f"{key} must be between {lo} and {hi}")
        return int(v) if key == "dpi" else float(v)
    raise StyleError(f"invalid value for {key}: {v!r}")


def validate(style: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for k, v in style.items():
        if k in DEFAULTS:
            out[k] = _clean(k, v)
    return out


def lenient(layer: Any) -> dict[str, Any]:
    """A stored layer (global / project): keep the valid keys, drop the rest (never fails on old files)."""
    if isinstance(layer, str):
        try:
            layer = json.loads(layer)
        except ValueError:
            return {}
    if not isinstance(layer, dict):
        return {}
    out = {}
    for k, v in layer.items():
        if k in DEFAULTS:
            try:
                out[k] = _clean(k, v)
            except (StyleError, TypeError, ValueError):
                pass
    return out


def effective(global_: Any = None, project: Any = None, plot: dict[str, Any] | None = None) -> dict[str, Any]:
    """built-in < global < project < plot (plot overrides are validated strictly)."""
    s = dict(DEFAULTS)
    s.update(lenient(global_))
    s.update(lenient(project))
    s.update(validate(plot or {}))
    return s


def preset(name: str) -> dict[str, Any]:
    if name not in _PRESETS:
        raise StyleError(f"unknown preset {name!r}")
    return dict(_PRESETS[name])


def presentation_id(style: dict[str, Any], engine: str) -> str:
    return digest(["sx-viz-style", STYLE_SCHEMA, engine, {k: style[k] for k in sorted(style)}])


def pixel_size(style: dict[str, Any], dpi: int | None = None) -> tuple[int, int]:
    """Raster size in pixels = inches × DPI."""
    f = 1 / 2.54 if style["units"] == "cm" else 1.0
    d = dpi or style["dpi"]
    return round(style["width"] * f * d), round(style["height"] * f * d)


def inches(style: dict[str, Any]) -> tuple[float, float]:
    f = 1 / 2.54 if style["units"] == "cm" else 1.0
    return style["width"] * f, style["height"] * f
