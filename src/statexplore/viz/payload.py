"""Visualization Studio payloads (Milestone D, D-06 / D-10 / D-14).

One typed payload per logical plot. A payload holds every number a renderer draws, as layer tables in DATA
coordinates, plus the statistical context (source identity, scale, interval definition, n). Renderers (ggplot2, base R,
flexplot) only DRAW a payload; they never compute a fitted value, a summary or an interval (no `geom_smooth`,
`stat_summary`, `predict`). Two identities are kept apart:

* ``payload_id`` — SHA-256 of the statistical content (source, plot spec, layers). A change of data, grid, estimand,
  interval level or sample changes it.
* ``presentation_id`` (see `style.py`) — SHA-256 of the style. Theme, colours, labels, size, engine never change the
  payload id.

Raw-mode payloads are computed in Python from the current dataset view (descriptive summaries, t intervals of means,
Tukey boxes, histogram bins, an optional descriptive OLS trend that is labelled as a NEW fit). Fitted-mode payloads are
adapted from the result's stored plot data (`analysis.plots.panels`), which the analysis computed from its own fitted
object in the same R run: nothing is refitted.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from ..core.identity import digest

SCHEMA = "sx-viz-payload/1"
DISPLAY_CAP = 10_000            # default display-only cap on raw points (D-09)
COLUMNS = ("layer", "kind", "role", "series", "panel", "x", "xd", "y", "lo", "hi",
           "q1", "med", "q3", "wlo", "whi", "xmin", "xmax")
DISPLAY_ONLY = ("xd",)           # cosmetic (seeded jitter / dodge): excluded from the payload identity
LAYER_KINDS = ("point", "line", "ribbon", "pointrange", "rect", "box", "bar", "hline", "identity")
RAW_TYPES = {
    "scatter": "Scatter plot (two numeric variables)",
    "histogram": "Histogram (one numeric variable)",
    "box": "Box plot (numeric by category)",
    "means": "Means with confidence intervals (numeric by category)",
    "bar": "Bar chart of counts (categorical)",
}


class PayloadError(ValueError):
    pass


@dataclass
class Layer:
    id: str
    kind: str                      # one of LAYER_KINDS
    role: str                      # raw | summary | model | reference
    label: str                     # what the layer shows (legend / teaching / audit)
    rows: dict[str, list[Any]] = field(default_factory=dict)   # column -> values (COLUMNS subset)
    n_full: int | None = None      # raw layers: rows before the display cap
    n_plotted: int | None = None
    open_ends: bool = False        # a one-sided interval: one bound may be missing (infinite), declared per layer
    steps: bool = False            # v1.9.0: a step curve: two neighbouring elements may share one position (a vertical step)

    def n(self) -> int:
        return len(next(iter(self.rows.values()))) if self.rows else 0


@dataclass
class Payload:
    plot_type: str
    mode: str                      # raw | fitted
    title: str
    source: dict[str, Any]         # identity of what is drawn (dataset view or result + binding)
    spec: dict[str, Any]           # statistical plot specification (variables, options) — part of the identity
    layers: list[Layer]
    xlab: str = ""
    ylab: str = ""
    x_categories: list[str] | None = None      # categorical x: position i+1 has label x_categories[i]
    series_order: list[str] = field(default_factory=list)
    series_title: str = ""
    panels: list[str] = field(default_factory=list)
    y_log: bool = False
    scale: str = ""                # e.g. "outcome units (raw data)", "response scale (inverse logit link)"
    interval: str = "none"         # interval definition, or "none"
    notes: list[str] = field(default_factory=list)
    teaching_key: str = ""
    flexplot: dict[str, Any] | None = None     # raw data + formula for the flexplot route (raw mode only)
    seed: int = 20261203
    verification: list[str] = field(default_factory=list)   # checks done on the source (fitted); not identity

    @property
    def payload_id(self) -> str:
        layers = [[ly.id, ly.kind, ly.role, ly.label, {k: v for k, v in sorted(ly.rows.items()) if k not in DISPLAY_ONLY},
                   ly.n_full] for ly in self.layers]
        return digest([SCHEMA, self.plot_type, self.mode, self.source, self.spec, layers, self.x_categories,
                       self.series_order, self.panels, self.y_log, self.scale, self.interval])

    def n_full(self) -> int | None:
        ns = [ly.n_full for ly in self.layers if ly.role == "raw" and ly.n_full is not None]
        return max(ns) if ns else None

    def n_plotted(self) -> int | None:
        ns = [ly.n_plotted for ly in self.layers if ly.role == "raw" and ly.n_plotted is not None]
        return max(ns) if ns else None

    def capped(self) -> bool:
        return any(ly.n_full is not None and ly.n_plotted is not None and ly.n_plotted < ly.n_full
                   for ly in self.layers)

    def table(self) -> pd.DataFrame:
        """The long plot-data table (one row per drawn element), in COLUMNS order (+ layer label)."""
        frames = []
        for ly in self.layers:
            n = ly.n()
            d = {c: ly.rows.get(c, [None] * n) for c in COLUMNS if c not in ("layer", "kind", "role")}
            d = {"layer": [ly.id] * n, "kind": [ly.kind] * n, "role": [ly.role] * n, **d}
            frames.append(pd.DataFrame(d, columns=list(COLUMNS)))
        if not frames:
            return pd.DataFrame(columns=list(COLUMNS))
        return pd.concat(frames, ignore_index=True)

    def to_dict(self) -> dict[str, Any]:
        return {"schema": SCHEMA, "payload_id": self.payload_id, "plot_type": self.plot_type, "mode": self.mode,
                "title": self.title, "source": self.source, "spec": self.spec, "xlab": self.xlab, "ylab": self.ylab,
                "x_categories": self.x_categories, "series_order": self.series_order,
                "series_title": self.series_title, "panels": self.panels, "y_log": self.y_log, "scale": self.scale,
                "interval": self.interval, "notes": self.notes, "n_full": self.n_full(),
                "n_plotted": self.n_plotted(), "seed": self.seed,
                "layers": [{"id": ly.id, "kind": ly.kind, "role": ly.role, "label": ly.label, "n_full": ly.n_full,
                            "n_plotted": ly.n_plotted, "n": ly.n()} for ly in self.layers]}


# ---- helpers ------------------------------------------------------------------------------------------------------------

def _num(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _nums(vs: Any) -> list[float | None]:
    return [_num(v) for v in (vs or [])]


def _jitter(n: int, seed: int, width: float = 0.12) -> np.ndarray:
    """Seeded, display-only horizontal jitter (never changes data or identity)."""
    return np.random.default_rng(seed).uniform(-width, width, n)


def display_sample(n: int, cap: int, seed: int) -> np.ndarray:
    """Deterministic display-only sample of row positions (sorted). Analysis / summaries never use it."""
    if cap <= 0 or n <= cap:
        return np.arange(n)
    return np.sort(np.random.default_rng(seed).choice(n, size=cap, replace=False))


def _t_interval(x: np.ndarray, conf: float) -> tuple[float | None, float | None, float | None]:
    from scipy import stats

    n = len(x)
    if n == 0:
        return None, None, None
    m = float(np.mean(x))
    if n < 2:
        return m, None, None
    h = float(stats.t.ppf((1 + conf) / 2, n - 1) * np.std(x, ddof=1) / math.sqrt(n))
    return m, m - h, m + h


def _tukey(x: np.ndarray) -> dict[str, Any]:
    """Box statistics: type-7 quartiles (R's default), whiskers at the most extreme values within 1.5 IQR."""
    q1, med, q3 = (float(v) for v in np.quantile(x, [0.25, 0.5, 0.75]))
    iqr = q3 - q1
    inside = x[(x >= q1 - 1.5 * iqr) & (x <= q3 + 1.5 * iqr)]
    wlo, whi = float(inside.min()), float(inside.max())
    out = x[(x < wlo) | (x > whi)]
    return {"q1": q1, "med": med, "q3": q3, "wlo": wlo, "whi": whi, "outliers": [float(v) for v in out]}


def _dodge(k: int, i: int, width: float = 0.5) -> float:
    """Deterministic horizontal offset of series i of k at one category (same in every renderer)."""
    if k <= 1:
        return 0.0
    return -width / 2 + width * i / (k - 1)


# ---- raw mode -------------------------------------------------------------------------------------------------------------

@dataclass
class RawSpec:
    plot_type: str                     # key of RAW_TYPES
    x: str | None = None               # variable names (not aliases)
    y: str | None = None
    group: str | None = None
    panel: str | None = None
    conf: float = 0.95
    bins: int | None = None            # histogram: None = Sturges
    trend: bool = False                # scatter: descriptive OLS line per series (a NEW fit, labelled)
    show_points: bool = True           # box / means: raw points
    cap: int = DISPLAY_CAP
    seed: int = 20261203

    def to_dict(self) -> dict[str, Any]:
        return {"plot_type": self.plot_type, "x": self.x, "y": self.y, "group": self.group, "panel": self.panel,
                "conf": self.conf, "bins": self.bins, "trend": self.trend, "show_points": self.show_points,
                "cap": self.cap, "seed": self.seed}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "RawSpec":
        return cls(**{k: d[k] for k in cls.__dataclass_fields__ if k in d})


def requirements(plot_type: str) -> dict[str, str]:
    """Which roles a raw plot type needs: role -> 'numeric' | 'categorical' | 'optional-categorical'."""
    return {
        "scatter": {"x": "numeric", "y": "numeric", "group": "optional-categorical", "panel": "optional-categorical"},
        "histogram": {"x": "numeric", "group": "optional-categorical", "panel": "optional-categorical"},
        "box": {"x": "categorical", "y": "numeric", "group": "optional-categorical", "panel": "optional-categorical"},
        "means": {"x": "categorical", "y": "numeric", "group": "optional-categorical", "panel": "optional-categorical"},
        "bar": {"x": "categorical", "group": "optional-categorical", "panel": "optional-categorical"},
    }[plot_type]


def _labels(ds, name: str) -> tuple[pd.Series, list[str]]:
    """Category labels of a column (ordered by the dataset's level order). EXT-A4-03: the category CODE is the identity;
    two codes with the same value label keep separate labels, made distinct exactly as the R factor levels are
    ("Label", "Label [2]", `rbridge.codegen.level_labels`), so their rows are never pooled into one group."""
    from ..rbridge.codegen import level_labels

    col = ds.analysis_column(name)
    levels = ds.levels(name)
    labs = level_labels(ds, name, levels)
    if len(set(labs)) != len(labs):                  # cannot happen (unique_labels); refuse rather than pool codes
        raise PayloadError(f"the categories of {name!r} have labels that cannot be told apart")
    mapping = dict(zip(levels, labs))
    out = col.map(lambda v: mapping.get(v, None if pd.isna(v) else str(v)))
    unmapped = {v for v in col.dropna().unique().tolist() if v not in mapping}
    clash = {str(v) for v in unmapped} & set(labs)
    if clash:                                        # an unlisted code whose text equals another category's label
        raise PayloadError(f"category codes of {name!r} would share the label {sorted(clash)[0]!r}")
    return out, labs


def raw_payload(ds, spec: RawSpec) -> Payload:
    """A descriptive payload from the current dataset view (filters / holdout applied, user-missing = missing)."""
    from ..core.identity import content_id, view_id

    if spec.plot_type not in RAW_TYPES:
        raise PayloadError(f"unknown plot type {spec.plot_type!r}")
    if not 0.5 <= spec.conf < 1:
        raise PayloadError("the confidence level must be between 0.5 and 1")
    req = requirements(spec.plot_type)
    roles = {"x": spec.x, "y": spec.y, "group": spec.group, "panel": spec.panel}
    used = []
    for role, need in req.items():
        name = roles[role]
        if name is None:
            if not need.startswith("optional"):
                raise PayloadError(f"choose a variable for {role}")
            continue
        v = ds.var(name)
        if need.endswith("categorical") and not v.is_categorical:
            raise PayloadError(f"{role} must be categorical: {name!r} is {v.measure.value}")
        if need == "numeric" and v.is_categorical:
            raise PayloadError(f"{role} must be numeric: {name!r} is {v.measure.value}")
        used.append(name)
    if len(set(used)) != len(used):
        raise PayloadError("a variable can play only one role in a plot")
    for role in roles:
        if roles[role] is not None and role not in req:
            raise PayloadError(f"{spec.plot_type} does not use a {role} variable")
    frame = ds.analysis_frame(used)
    n_view = len(frame)
    frame = frame.dropna()
    n = len(frame)
    if n == 0:
        raise PayloadError("no complete rows for these variables in the current view")
    cat = {}
    order = {}
    for role in ("x", "group", "panel"):
        name = roles[role]
        if name and req[role].endswith("categorical"):
            labs, lv = _labels(ds, name)
            cat[role] = labs.loc[frame.index].astype(str)
            order[role] = [lab for lab in lv if lab in set(cat[role])]
    series = cat.get("group", pd.Series("all", index=frame.index))
    series_order = order.get("group", ["all"])
    panel = cat.get("panel", pd.Series("all", index=frame.index))
    panels = order.get("panel", ["all"])
    name_of = {r: ds.var(n_).display_name for r, n_ in roles.items() if n_}
    source = {"kind": "dataset_view", "content_id": content_id(ds), "view_id": view_id(ds), "n_view": n_view,
              "n_complete": n, "variables": used}
    p = Payload(plot_type=spec.plot_type, mode="raw", title="", source=source, spec=spec.to_dict(), layers=[],
                series_order=series_order if "group" in cat else [], series_title=name_of.get("group", ""),
                panels=panels if "panel" in cat else [], seed=spec.seed, teaching_key=f"raw_{spec.plot_type}")
    dropped = n_view - n
    p.notes.append(f"{n:,} complete rows of {n_view:,} in the current view"
                   + (f" ({dropped:,} with a missing value on a plotted variable are not drawn)" if dropped else "")
                   + ".")
    builder = {"scatter": _raw_scatter, "histogram": _raw_hist, "box": _raw_box, "means": _raw_means,
               "bar": _raw_bar}[spec.plot_type]
    builder(p, spec, frame, roles, cat, order, series, series_order, panel, panels, name_of)
    p.flexplot = _flexplot_input(spec, frame, roles, cat, name_of, order)
    return p


def _cap_layer(p: Payload, ly: Layer, spec: RawSpec) -> Layer:
    n = ly.n()
    keep = display_sample(n, spec.cap, spec.seed)
    ly.n_full, ly.n_plotted = n, len(keep)
    if len(keep) < n:
        ly.rows = {k: [v[i] for i in keep] for k, v in ly.rows.items()}
        p.notes.append(f"Display cap: {len(keep):,} of {n:,} points drawn (deterministic random sample, seed "
                       f"{spec.seed}); every summary, line and interval uses all {n:,} rows.")
    return ly


def _raw_scatter(p, spec, frame, roles, cat, order, series, series_order, panel, panels, name_of):
    x = frame[roles["x"]].astype(float)
    y = frame[roles["y"]].astype(float)
    p.title = f"{name_of['y']} by {name_of['x']}"
    p.xlab, p.ylab = name_of["x"], name_of["y"]
    p.scale = "raw data (outcome units)"
    rows = {"series": series.tolist(), "panel": panel.tolist(), "x": x.tolist(), "xd": x.tolist(), "y": y.tolist()}
    p.layers.append(_cap_layer(p, Layer("points", "point", "raw", "observations", rows), spec))
    if spec.trend:
        from scipy import stats

        lx, ly_, llo, lhi, ls, lp = [], [], [], [], [], []
        for pn in (panels or ["all"]):
            for s in (series_order or ["all"]):
                m = (series == s) & (panel == pn)
                xs, ys = x[m].to_numpy(), y[m].to_numpy()
                if len(xs) < 3 or np.ptp(xs) == 0:
                    p.notes.append(f"Trend not drawn for {s}/{pn}: fewer than 3 rows or no spread in x.")
                    continue
                b1, b0 = np.polyfit(xs, ys, 1)
                res = ys - (b0 + b1 * xs)
                df = len(xs) - 2
                s2 = float(res @ res) / df
                xbar, sxx = xs.mean(), float(((xs - xs.mean()) ** 2).sum())
                grid = np.linspace(xs.min(), xs.max(), 100)
                se = np.sqrt(s2 * (1 / len(xs) + (grid - xbar) ** 2 / sxx))
                q = stats.t.ppf((1 + spec.conf) / 2, df)
                fit = b0 + b1 * grid
                lx += grid.tolist(); ly_ += fit.tolist()
                llo += (fit - q * se).tolist(); lhi += (fit + q * se).tolist()
                ls += [s] * 100; lp += [pn] * 100
        p.layers.append(Layer("trend_band", "ribbon", "model", f"{spec.conf:.0%} CI of the descriptive trend",
                              {"series": ls, "panel": lp, "x": lx, "lo": llo, "hi": lhi}))
        p.layers.append(Layer("trend", "line", "model", "descriptive linear trend (new OLS fit of y on x only)",
                              {"series": ls, "panel": lp, "x": lx, "y": ly_}))
        p.interval = (f"{spec.conf:.0%} t interval of the mean of y at x from a NEW descriptive OLS fit of y on x within "
                      "each series (not any analysis result; no other variables adjusted)")
        p.notes.append("The trend line is a new descriptive fit made for this plot. It is not an analysis result and "
                       "adjusts for nothing.")


def _raw_hist(p, spec, frame, roles, cat, order, series, series_order, panel, panels, name_of):
    x = frame[roles["x"]].astype(float).to_numpy()
    k = spec.bins or int(math.ceil(math.log2(len(x)) + 1))       # Sturges
    if not 1 <= k <= 500:
        raise PayloadError("the number of bins must be between 1 and 500")
    lo, hi = float(x.min()), float(x.max())
    if lo == hi:
        lo, hi = lo - 0.5, hi + 0.5
    edges = np.linspace(lo, hi, k + 1)
    edges[0], edges[-1] = lo, hi                    # the end edges are exactly the data range
    rows: dict[str, list] = {"series": [], "panel": [], "xmin": [], "xmax": [], "y": [], "x": []}
    for pn in (panels or ["all"]):
        for s in (series_order or ["all"]):
            m = ((series == s) & (panel == pn)).to_numpy()
            counts = hist_counts(x[m], edges)
            rows["series"] += [s] * k; rows["panel"] += [pn] * k
            rows["xmin"] += edges[:-1].tolist(); rows["xmax"] += edges[1:].tolist()
            rows["x"] += ((edges[:-1] + edges[1:]) / 2).tolist(); rows["y"] += [int(c) for c in counts]
    p.layers.append(Layer("bins", "rect", "summary", f"counts in {k} equal-width bins", rows))
    p.title = f"Distribution of {name_of['x']}"
    p.xlab, p.ylab = name_of["x"], "count"
    p.scale = "count of rows per bin (raw data)"
    p.notes.append(f"{k} equal-width bins from {lo:g} to {hi:g}" + (" (Sturges' rule)" if spec.bins is None else "")
                   + "; " + HIST_CLOSURE)


HIST_CLOSURE = ("each bin (a, b] contains the values above its lower edge a up to AND including its upper edge b "
                "(right-closed, as R's hist()); the first bin also contains its lower edge, so a value on an inner edge "
                "is counted in the bin to its left.")


def hist_counts(x: np.ndarray, edges: np.ndarray) -> list[int]:
    """EXT-A4-02: counts in right-closed bins (a, b], the first bin [a, b] (R hist(right = TRUE, include.lowest =
    TRUE)); the edges are the exact stored xmin / xmax values, so the counts and the explanation agree on every edge."""
    x = np.asarray(x, float)
    if len(x) and (x.min() < edges[0] or x.max() > edges[-1]):
        raise PayloadError("a value lies outside the histogram range")
    idx = np.searchsorted(edges, x, side="left")          # edges[i-1] < x <= edges[i]
    idx = np.clip(idx, 1, len(edges) - 1) - 1              # x == edges[0] -> the first bin
    return [int(c) for c in np.bincount(idx, minlength=len(edges) - 1)]


def _cat_positions(cat_x: pd.Series, xcats: list[str]) -> pd.Series:
    pos = {c: i + 1 for i, c in enumerate(xcats)}
    return cat_x.map(pos).astype(float)


def _raw_box(p, spec, frame, roles, cat, order, series, series_order, panel, panels, name_of):
    y = frame[roles["y"]].astype(float)
    xcats = order["x"]
    xpos = _cat_positions(cat["x"], xcats)
    k = len(series_order or ["all"])
    box = {c: [] for c in ("series", "panel", "x", "xd", "q1", "med", "q3", "wlo", "whi", "y")}
    outl = {c: [] for c in ("series", "panel", "x", "xd", "y")}
    for pn in (panels or ["all"]):
        for si, s in enumerate(series_order or ["all"]):
            for xi, xc in enumerate(xcats):
                m = (series == s) & (panel == pn) & (cat["x"] == xc)
                v = y[m].to_numpy()
                if not len(v):
                    continue
                t = _tukey(v)
                off = _dodge(k, si)
                box["series"].append(s); box["panel"].append(pn); box["x"].append(xi + 1.0)
                box["xd"].append(xi + 1.0 + off); box["y"].append(len(v))
                for c in ("q1", "med", "q3", "wlo", "whi"):
                    box[c].append(t[c])
                for o in t["outliers"]:
                    outl["series"].append(s); outl["panel"].append(pn); outl["x"].append(xi + 1.0)
                    outl["xd"].append(xi + 1.0 + off); outl["y"].append(o)
    p.layers.append(Layer("boxes", "box", "summary", "quartiles (type 7), whiskers to the last value within 1.5 IQR",
                          box))
    if spec.show_points:
        offs = series.map({s: _dodge(k, i) for i, s in enumerate(series_order or ["all"])}).astype(float)
        jit = _jitter(len(y), spec.seed)
        rows = {"series": series.tolist(), "panel": panel.tolist(), "x": xpos.tolist(),
                "xd": (xpos + offs + jit * (0.5 / max(k, 1))).tolist(), "y": y.tolist()}
        p.layers.append(_cap_layer(p, Layer("points", "point", "raw", "observations (jittered horizontally for "
                                            "display only)", rows), spec))
    else:
        p.layers.append(Layer("outliers", "point", "summary", "values beyond the whiskers", outl))
    p.x_categories = xcats
    p.title = f"{name_of['y']} by {name_of['x']}"
    p.xlab, p.ylab = name_of["x"], name_of["y"]
    p.scale = "raw data (outcome units)"


def _raw_means(p, spec, frame, roles, cat, order, series, series_order, panel, panels, name_of):
    y = frame[roles["y"]].astype(float)
    xcats = order["x"]
    xpos = _cat_positions(cat["x"], xcats)
    k = len(series_order or ["all"])
    pr = {c: [] for c in ("series", "panel", "x", "xd", "y", "lo", "hi")}
    for pn in (panels or ["all"]):
        for si, s in enumerate(series_order or ["all"]):
            for xi, xc in enumerate(xcats):
                v = y[(series == s) & (panel == pn) & (cat["x"] == xc)].to_numpy()
                if not len(v):
                    continue
                m, lo, hi = _t_interval(v, spec.conf)
                pr["series"].append(s); pr["panel"].append(pn); pr["x"].append(xi + 1.0)
                pr["xd"].append(xi + 1.0 + _dodge(k, si) * 0.6); pr["y"].append(m); pr["lo"].append(lo)
                pr["hi"].append(hi)
                if lo is None:
                    p.notes.append(f"No interval for {xc}" + (f" / {s}" if s != "all" else "") + ": only one row.")
    if spec.show_points:
        offs = series.map({s: _dodge(k, i) * 0.6 for i, s in enumerate(series_order or ["all"])}).astype(float)
        jit = _jitter(len(y), spec.seed, 0.08)
        rows = {"series": series.tolist(), "panel": panel.tolist(), "x": xpos.tolist(),
                "xd": (xpos + offs + jit).tolist(), "y": y.tolist()}
        p.layers.append(_cap_layer(p, Layer("points", "point", "raw", "observations (jittered horizontally for "
                                            "display only)", rows), spec))
    p.layers.append(Layer("means", "pointrange", "summary", f"group means with {spec.conf:.0%} t intervals", pr))
    if k > 1:
        p.layers.append(Layer("profile", "line", "summary", "means joined within each series",
                              {c: pr[c] for c in ("series", "panel", "x", "xd", "y")}))
    p.x_categories = xcats
    p.title = f"Mean {name_of['y']} by {name_of['x']}"
    p.xlab, p.ylab = name_of["x"], name_of["y"]
    p.scale = "raw data (outcome units)"
    p.interval = (f"{spec.conf:.0%} t interval of each group mean (descriptive, separate-variance per group; not a "
                  "test and not adjusted for anything)")


def _raw_bar(p, spec, frame, roles, cat, order, series, series_order, panel, panels, name_of):
    xcats = order["x"]
    k = len(series_order or ["all"])
    rows = {c: [] for c in ("series", "panel", "x", "xd", "y")}
    for pn in (panels or ["all"]):
        for si, s in enumerate(series_order or ["all"]):
            for xi, xc in enumerate(xcats):
                c = int(((series == s) & (panel == pn) & (cat["x"] == xc)).sum())
                rows["series"].append(s); rows["panel"].append(pn); rows["x"].append(xi + 1.0)
                rows["xd"].append(xi + 1.0 + _dodge(k, si, 0.6)); rows["y"].append(c)
    p.layers.append(Layer("counts", "bar", "summary", "number of rows per category", rows))
    p.x_categories = xcats
    p.title = f"Counts of {name_of['x']}"
    p.xlab, p.ylab = name_of["x"], "count"
    p.scale = "count of rows (raw data)"


def _flexplot_input(spec, frame, roles, cat, name_of, order=None) -> dict[str, Any] | None:
    """Data + formula for flexplot's own raw exploratory plot (it computes its own summaries / fit). Categories keep
    the payload's level order (`levels`). The rows are ALL complete rows (the display cap does not apply)."""
    if spec.plot_type == "bar":
        return None
    cols, data, levels = {}, {}, {}
    for role in ("y", "x", "group", "panel"):
        name = roles.get(role)
        if not name:
            continue
        alias = f"sx_{role}"
        cols[role] = alias
        data[alias] = cat[role].tolist() if role in cat else frame[name].astype(float).tolist()
        if role in cat:
            levels[alias] = list((order or {}).get(role) or dict.fromkeys(cat[role].tolist()))
    if spec.plot_type == "histogram":
        lhs, rhs = cols["x"], "1"
    else:
        lhs, rhs = cols["y"], cols["x"]
    if "group" in cols:
        rhs += f" + {cols['group']}"
    if "panel" in cols:
        rhs += f" | {cols['panel']}"
    return {"formula": f"{lhs} ~ {rhs}", "data": data, "labels": {cols[r]: name_of[r] for r in cols},
            "method": "lm" if spec.plot_type == "scatter" else None, "levels": levels,
            "variables": [name_of[r] for r in cols]}


# ---- row-level content and its disclosure (EXT-A4-04) ---------------------------------------------------------------------

ROW_LEVEL_IDS = ("outliers",)          # summary-role layers whose every element is one observed row


def row_level_layers(p: Payload) -> list[Layer]:
    """Layers whose elements are individual rows: raw points / lines AND the outlier points of a box plot."""
    return [ly for ly in p.layers if ly.role == "raw" or ly.id in ROW_LEVEL_IDS]


def extreme_value_layers(p: Payload) -> list[Layer]:
    """Summary layers that contain individual observed values: box whisker ends (the most extreme values within
    1.5 IQR) and the histogram's outer edges (the observed minimum and maximum)."""
    return [ly for ly in p.layers if ly.kind == "box" or (ly.kind == "rect" and p.plot_type == "histogram")]


def row_level(p: Payload) -> bool:
    return bool(row_level_layers(p))


def disclosure(p: Payload, engine: str = "") -> dict[str, Any]:
    """What the figure and the data files of `p` actually contain (EXT-A4-04): every row-level layer with its number of
    rows and columns, layers with individual extreme values, and flexplot's own data file (all complete rows of the
    plotted variables). `consent_needed` = a data file would hold individual observed values."""
    rl = [{"layer": ly.id, "label": ly.label, "rows": ly.n(),
           "columns": [c for c in ly.rows if c != "xd" and any(v is not None for v in ly.rows[c])]}
          for ly in row_level_layers(p)]
    ex = [{"layer": ly.id, "label": ly.label} for ly in extreme_value_layers(p)]
    fx = None
    if engine == "flexplot" and p.flexplot:
        data = p.flexplot.get("data") or {}
        n = len(next(iter(data.values()))) if data else 0
        fx = {"rows": n, "variables": list(p.flexplot.get("variables") or [])}
    parts = []
    for r in rl:
        parts.append(f"{r['rows']:,} individual rows in layer '{r['layer']}' ({r['label']}; columns "
                     f"{', '.join(r['columns'])})")
    for e in ex:
        parts.append(f"individual observed extreme values in layer '{e['layer']}' ({e['label']})")
    if fx:
        parts.append(f"flexplot_data.csv: all {fx['rows']:,} complete rows of {', '.join(fx['variables'])} (not "
                     "display-capped), needed to replay the flexplot figure")
    text = ("Contains " + "; ".join(parts) + "." if parts else
            "Contains only summaries / model values (no individual observed values).")
    return {"row_level": bool(rl), "row_layers": rl, "extreme_layers": ex, "flexplot_data": fx,
            "consent_needed": bool(rl or ex or fx), "text": text}


# ---- fitted mode: the stored plot data of a result -----------------------------------------------------------------------

def fitted_payloads(result, verify: bool = True) -> list[Payload]:
    """One payload per stored panel of `result` (nothing is recomputed: every number is a stored value).
    EXT-A4-07 / EXT-A3-03: the stored plot data must be bound to exactly this result and its analysed rows and must pass
    the result-level verification (means, intervals, covariance, exposure, n) before anything is drawn; otherwise
    PayloadError (refused, never drawn)."""
    from ..analysis import plots as std
    from .binding import verify_result

    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else None
    binding = pd_.get("binding") if isinstance(pd_, dict) else None
    checks: list[str] = []
    if verify:
        problems, checks = verify_result(result)
        if problems:
            raise PayloadError(f"the stored plot data of result {result.id} failed verification and is not drawn: "
                               + "; ".join(problems[:4]))
    out = []
    for panel in std.panels(result):
        source = {"kind": "result", "result_id": result.id, "result_kind": result.kind, "binding": binding,
                  "plot_schema": (pd_ or {}).get("schema"), "panel": panel.get("id")}
        p = Payload(plot_type=f"fitted_{panel['type']}", mode="fitted", title=panel.get("title", ""), source=source,
                    spec={"panel": panel.get("id"), "result_id": result.id}, layers=[],
                    scale=panel.get("scale", ""), interval=panel.get("interval", "none"),
                    teaching_key=f"fitted_{panel['type']}")
        _adapters()[panel["type"]](p, panel)
        if panel.get("band_withheld"):           # EXT-A3-03 (alpha.7): an unverifiable band is withheld, visibly
            p.layers = [ly for ly in p.layers if ly.id != "band"]
            p.notes.append("Interval band withheld: " + panel["band_withheld"])
        p.notes.append(f"Drawn from the stored plot data of result {result.id} ({result.title}); nothing is refitted.")
        p.verification = list(checks)
        out.append(p)
    return out


def _fit_points_ci(p, pn):
    cats = [str(c) for c in pn["x"]]
    p.x_categories = cats
    xs = [i + 1.0 for i in range(len(cats))]
    p.layers.append(Layer("estimates", "pointrange", "summary", "means with intervals",
                          {"x": xs, "xd": xs, "y": _nums(pn["y"]), "lo": _nums(pn["lo"]), "hi": _nums(pn["hi"])}))
    raw = pn.get("raw")
    if raw and raw[0] is not None and isinstance(raw[1], list):
        g, ys = raw
        pos = {c: i + 1.0 for i, c in enumerate(cats)}
        x = [pos.get(str(v)) for v in g]
        jit = _jitter(len(x), p.seed)
        p.layers.insert(0, Layer("raw", "point", "raw", "observations (jittered for display only)",
                                 {"x": x, "xd": [float(a + j) if a is not None else None for a, j in zip(x, jit)],
                                  "y": _nums(ys)}, n_full=len(x), n_plotted=len(x)))
    p.xlab, p.ylab = "", "outcome"


def _fit_estimate_ci(p, pn):
    lo, hi = _num(pn.get("lo")), _num(pn.get("hi"))
    if lo is None or hi is None:
        p.notes.append("An infinite bound of a one-sided interval is not drawn (open interval).")
    p.x_categories = ["estimate"]
    p.layers.append(Layer("estimate", "pointrange", "model", "estimate with the test's interval",
                          {"x": [1.0], "xd": [1.0], "y": [_num(pn.get("y"))], "lo": [lo], "hi": [hi]},
                          open_ends=(lo is None) != (hi is None)))
    if pn.get("null") is not None:
        p.layers.append(Layer("null", "hline", "reference", "null value", {"y": [_num(pn["null"])]}))
    p.ylab = "estimate"


def _fit_strip(p, pn):
    ys = _nums(pn["y"])
    jit = _jitter(len(ys), p.seed)
    p.x_categories = [""]
    p.layers.append(Layer("raw", "point", "raw", "observations (jittered for display only)",
                          {"x": [1.0] * len(ys), "xd": (1.0 + jit).tolist(), "y": ys}, len(ys), len(ys)))
    if pn.get("ref") is not None:
        p.layers.append(Layer("ref", "hline", "reference", "reference value", {"y": [_num(pn["ref"])]}))
    p.ylab = "value"


def _fit_pairs(p, pn):
    a, b = _nums(pn["a"]), _nums(pn["b"])
    ser = [f"pair {i + 1}" for i in range(len(a)) for _ in (0, 1)]
    xs = [1.0, 2.0] * len(a)
    ys = [v for pair in zip(a, b) for v in pair]
    p.x_categories = ["first", "second"]
    p.layers.append(Layer("pairs", "line", "raw", "one line per pair", {"series": ser, "x": xs, "xd": xs, "y": ys},
                          len(a), len(a)))
    p.notes.append("Lines join each pair; colours are not used for pairs.")
    p.ylab = "value"


def _fit_scatter(p, pn):
    x, y = _nums(pn["x"]), _nums(pn["y"])
    p.layers.append(Layer("points", "point", "raw", "rows", {"x": x, "xd": x, "y": y}, len(x), len(x)))
    if pn.get("identity_line"):
        p.layers.append(Layer("identity", "identity", "reference", "y = x", {}))
    if pn.get("hline") is not None:
        p.layers.append(Layer("zero", "hline", "reference", "zero", {"y": [_num(pn["hline"])]}))
    p.xlab, p.ylab = pn.get("xlab", ""), pn.get("ylab", "")


def _fit_line_band(p, pn):
    x = _nums(pn["x"])
    p.layers.append(Layer("band", "ribbon", "model", "interval of the fitted mean",
                          {"x": x, "lo": _nums(pn["lo"]), "hi": _nums(pn["hi"])}))
    p.layers.append(Layer("fit", "line", "model", "fitted mean", {"x": x, "y": _nums(pn["y"])}))
    p.ylab = "fitted mean"


def _fit_forest(p, pn):
    labels = [str(v) for v in pn["labels"]]
    xs = [i + 1.0 for i in range(len(labels))]
    p.x_categories = labels
    p.y_log = bool(pn.get("log"))
    p.layers.append(Layer("coef", "pointrange", "model", "estimates with intervals (coefficient table)",
                          {"x": xs, "xd": xs, "y": _nums(pn["y"]), "lo": _nums(pn["lo"]), "hi": _nums(pn["hi"])}))
    p.layers.append(Layer("null", "hline", "reference", "no effect", {"y": [_num(pn.get("null"))]}))
    p.ylab = "estimate"


def _fit_interaction(p, pn):
    cats = [str(c) for c in pn["categories"]]
    p.x_categories = cats
    k = len(pn["series"])
    rows = {c: [] for c in ("series", "x", "xd", "y", "lo", "hi")}
    for si, s in enumerate(pn["series"]):
        for xi in range(len(cats)):
            rows["series"].append(str(s["name"])); rows["x"].append(xi + 1.0)
            rows["xd"].append(xi + 1.0 + _dodge(k, si) * 0.6)
            rows["y"].append(_num(s["y"][xi])); rows["lo"].append(_num(s["lo"][xi])); rows["hi"].append(_num(s["hi"][xi]))
    p.series_order = [str(s["name"]) for s in pn["series"]] if k > 1 else []
    p.series_title = pn.get("legend", "")
    if k == 1:
        rows["series"] = ["all"] * len(rows["x"])
    p.layers.append(Layer("cells", "pointrange", "summary", "cell means with intervals", rows))
    if k > 1:
        p.layers.append(Layer("profile", "line", "summary", "cell means joined within series",
                              {c: rows[c] for c in ("series", "x", "xd", "y")}))
    p.xlab, p.ylab = pn.get("xlab", ""), "mean"


def _fit_trajectories(p, pn):
    rows = {c: [] for c in ("series", "x", "y", "lo", "hi")}
    for s in pn["series"]:
        n = len(s["x"])
        rows["series"] += [str(s["name"])] * n
        rows["x"] += _nums(s["x"]); rows["y"] += _nums(s["y"]); rows["lo"] += _nums(s["lo"]); rows["hi"] += _nums(s["hi"])
    raw = pn.get("raw") or {}
    if raw:
        rr = {"series": [], "x": [], "y": []}
        for i, (t, yv) in raw.items():
            rr["series"] += [f"id {i}"] * len(t); rr["x"] += _nums(t); rr["y"] += _nums(yv)
        p.layers.append(Layer("observed", "line", "raw", "observed trajectories (grey)", rr, len(rr["x"]),
                              len(rr["x"])))
    p.layers.append(Layer("band", "ribbon", "model", "interval of the predicted mean",
                          {c: rows[c] for c in ("series", "x", "lo", "hi")}))
    p.layers.append(Layer("fit", "line", "model", "predicted trajectory", {c: rows[c] for c in ("series", "x", "y")}))
    names = [str(s["name"]) for s in pn["series"]]
    p.series_order = names if len(names) > 1 else []
    if len(names) == 1:
        for ly in p.layers[-2:]:
            ly.rows["series"] = ["all"] * ly.n()
    p.xlab, p.ylab = "time", "predicted mean"


_ADAPT = {"points_ci": _fit_points_ci, "estimate_ci": _fit_estimate_ci, "strip": _fit_strip, "pairs": _fit_pairs,
          "scatter": _fit_scatter, "line_band": _fit_line_band, "forest": _fit_forest, "interaction": _fit_interaction,
          "trajectories": _fit_trajectories}
_ADAPT_ALL: dict | None = None


def _adapters() -> dict:
    """_ADAPT plus the extensions' panel types (v1.6.0 hook VIZ_ADAPTERS; a type may not repeat an inherited one)."""
    global _ADAPT_ALL
    if _ADAPT_ALL is None:
        from statexplore import extensions as ext

        _ADAPT_ALL = ext.extend_dict("VIZ_ADAPTERS", _ADAPT)
    return _ADAPT_ALL


# ---- payload checks (D-14) -------------------------------------------------------------------------------------------------

_PER_UNIT_SERIES = ("observed", "pairs")      # one series per participant / pair: drawn grey, not in the legend
# EXT-A4-01: the complete roster of every layer kind: required columns, the columns that may hold an explicitly
# supported missing value, and the key that must be unique in a summary / model layer.
_REQUIRED_COLS = {"point": ("x", "y"), "line": ("x", "y"), "ribbon": ("x", "lo", "hi"),
                  "pointrange": ("x", "y", "lo", "hi"), "rect": ("xmin", "xmax", "y"),
                  "box": ("x", "q1", "med", "q3", "wlo", "whi"), "bar": ("x", "y"), "hline": ("y",), "identity": ()}
_NULLABLE_COLS = {"pointrange": ("y", "lo", "hi"),   # an empty cell (all three), no interval (lo and hi), open end
                  "line": ("y",),                    # a gap in a profile (an empty cell)
                  "ribbon": ("lo", "hi"),            # a withheld band (both bounds)
                  "bar": ("y",)}                     # an empty cell of a stored table
_KEYS = {"line": ("x",), "ribbon": ("x",), "pointrange": ("x",), "bar": ("x",), "box": ("x",),
         "rect": ("xmin", "xmax")}


def _step_problem(ly: Layer, keys: list[tuple]) -> str:
    """A declared step curve: positions never go back, at most two elements at one position, and never the same one twice."""
    last: dict[tuple, tuple] = {}
    for i, k in enumerate(keys):
        g, x = k[:2], k[2:]
        full = tuple(ly.rows[c][i] for c in ("y", "lo", "hi") if c in ly.rows)
        px, pfull, n = last.get(g, (None, None, 0))
        if px is not None and (x < px or (x == px and (n >= 2 or full == pfull))):
            return "not a step curve (a position goes back or is used too often)"
        last[g] = (x, full, n + 1 if x == px else 1)
    return ""


def check(p: Payload) -> list[str]:
    """Structural problems of a payload ([] = valid): unknown kinds, ragged or missing columns, missing values where
    none is supported, unpaired interval bounds, duplicate keys in summary / model layers, reversed intervals,
    nonfinite numbers, unknown series / panels / categories (EXT-A4-01)."""
    bad = []
    ids = [ly.id for ly in p.layers]
    if len(set(ids)) != len(ids):
        bad.append("duplicate layer ids")
    for ly in p.layers:
        if ly.kind not in LAYER_KINDS:
            bad.append(f"{ly.id}: unknown layer kind {ly.kind!r}")
            continue
        lens = {len(v) for v in ly.rows.values()}
        if len(lens) > 1:
            bad.append(f"{ly.id}: columns of different lengths")
            continue
        for c in ly.rows:
            if c not in COLUMNS:
                bad.append(f"{ly.id}: unknown column {c!r}")
        n = ly.n()
        missing = [c for c in _REQUIRED_COLS[ly.kind] if c not in ly.rows]
        if missing and ly.rows:
            bad.append(f"{ly.id}: missing column(s) {', '.join(missing)}")
            continue
        for c in ("x", "y", "lo", "hi", "q1", "med", "q3", "wlo", "whi", "xmin", "xmax", "xd"):
            for v in ly.rows.get(c, []):
                if v is not None and not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)):
                    bad.append(f"{ly.id}: non-finite or non-numeric {c}")
                    break
        nullable = _NULLABLE_COLS.get(ly.kind, ()) + (("y",) if ly.kind == "point" and ly.role == "summary" else ())
        for c in _REQUIRED_COLS[ly.kind]:
            if c not in nullable and any(v is None for v in ly.rows.get(c, [])):
                bad.append(f"{ly.id}: missing {c} (no missing value is supported there)")
                break
        lo, y, hi = ly.rows.get("lo"), ly.rows.get("y"), ly.rows.get("hi")
        if ly.kind in ("pointrange", "ribbon") and lo is not None and hi is not None:
            for i, (a, b) in enumerate(zip(lo, hi)):
                one = (a is None) != (b is None)
                if one and not (ly.kind == "pointrange" and ly.open_ends):
                    bad.append(f"{ly.id}: row {i + 1} has only one interval bound (unpaired interval)")
                    break
                if ly.kind == "pointrange" and y is not None and y[i] is None and (a is not None or b is not None):
                    bad.append(f"{ly.id}: row {i + 1} has an interval without its estimate")
                    break
        if ly.role != "raw" and ly.kind in _KEYS and ly.id not in _PER_UNIT_SERIES:
            keys = list(zip(ly.rows.get("panel") or ["all"] * n, ly.rows.get("series") or ["all"] * n,
                            *[ly.rows.get(c) or [None] * n for c in _KEYS[ly.kind]]))
            if ly.steps and ly.kind in ("line", "ribbon"):
                if problem := _step_problem(ly, keys):
                    bad.append(f"{ly.id}: {problem}")
            elif len(set(keys)) != len(keys):
                bad.append(f"{ly.id}: duplicate elements (the same panel, series and position twice)")
        if lo and hi:
            for i, (a, b) in enumerate(zip(lo, hi)):
                if a is not None and b is not None and a > b:
                    bad.append(f"{ly.id}: reversed interval at row {i + 1}")
                    break
            if y and ly.kind == "pointrange":
                for i, (a, m, b) in enumerate(zip(lo, y, hi)):
                    if None not in (a, m, b) and not a - 1e-9 * abs(m) <= m <= b + 1e-9 * abs(m):
                        bad.append(f"{ly.id}: estimate outside its interval at row {i + 1}")
                        break
        if p.series_order and "series" in ly.rows and ly.id not in _PER_UNIT_SERIES:
            unknown = {s for s in ly.rows["series"] if s not in p.series_order}
            if unknown:
                bad.append(f"{ly.id}: series not in the declared order: {sorted(map(str, unknown))[:3]}")
        if p.panels and "panel" in ly.rows:
            unknown = {s for s in ly.rows["panel"] if s not in p.panels}
            if unknown:
                bad.append(f"{ly.id}: panels not declared: {sorted(map(str, unknown))[:3]}")
        if p.x_categories is not None and "x" in ly.rows and ly.kind not in ("hline", "identity"):
            k = len(p.x_categories)
            if any(v is not None and not (isinstance(v, (int, float)) and 1 <= v <= k and float(v).is_integer())
                   for v in ly.rows["x"]):
                bad.append(f"{ly.id}: x outside the declared categories")
    if p.y_log:
        for ly in p.layers:
            for c in ("y", "lo", "hi"):
                if any(v is not None and isinstance(v, (int, float)) and v <= 0 for v in ly.rows.get(c, [])):
                    bad.append(f"{ly.id}: non-positive value on a log axis ({c})")
                    break
    return bad


# ---- alpha.7 (REQ-10): class-specific checks of prediction-grid payloads (separate from `check`) ----------------------
def prediction_problems(p: Payload) -> list[str]:
    """Problems of a `fitted_prediction_grid` payload beyond the structural roster of `check` ([] = consistent):

    * class probabilities (spec["classes"]): the series are exactly the stored classes in their order; at every grid
      position the drawn probabilities sum to one (within 1e-9) and lie strictly inside (0, 1) with their interval;
    * prediction intervals: a prediction-interval layer ("pband" / "pi") exists if and only if the request asked for
      one (spec["grid"]["interval"] == "prediction"), and it encloses the confidence interval of the mean at every
      position (its variance adds sigma^2 to the mean's);
    * every prediction payload states its scale and interval definition."""
    if p.plot_type != "fitted_prediction_grid":
        return []
    bad = []
    if not p.scale or not p.interval or p.interval == "none":
        bad.append("the prediction payload does not state its scale and interval definition")
    by_id = {ly.id: ly for ly in p.layers}
    classes = p.spec.get("classes") if isinstance(p.spec, dict) else None
    if classes:
        if p.series_order != list(classes):
            bad.append("the class-probability series are not the model's classes in their stored order")
        ly = by_id.get("pred") or by_id.get("fit")
        if ly is None:
            return bad + ["the class-probability payload has no estimate layer"]
        sums: dict[Any, float] = {}
        for s, x, y in zip(ly.rows.get("series", []), ly.rows.get("x", []), ly.rows.get("y", [])):
            if s not in classes or y is None or not 0 < y < 1:
                bad.append(f"class probability outside (0, 1) or of an unknown class at x = {x}")
                break
            sums[x] = sums.get(x, 0.0) + y
        if any(abs(v - 1.0) > 1e-9 for v in sums.values()):
            bad.append("the class probabilities do not sum to one at every grid position")
        if any(len([s for s, x2 in zip(ly.rows.get("series", []), ly.rows.get("x", [])) if x2 == x]) != len(classes)
               for x in sums):
            bad.append("a grid position lacks a class")
        band = by_id.get("pred") or by_id.get("band")
        if band is not None and any(a is None or b is None or not 0 < a <= b < 1
                                    for a, b in zip(band.rows.get("lo", []), band.rows.get("hi", []))):
            bad.append("a class-probability interval is missing or outside (0, 1)")
    grid = (p.spec.get("grid") or {}) if isinstance(p.spec, dict) else {}
    want_pi = grid.get("interval") == "prediction"
    pi = by_id.get("pband") or by_id.get("pi")
    if want_pi != (pi is not None):
        bad.append("a prediction-interval layer is drawn without being requested" if pi is not None else
                   "the requested prediction interval is not drawn")
    ci = by_id.get("band") or by_id.get("pred")
    if pi is not None and ci is not None:
        for a, b, c, d in zip(pi.rows.get("lo", []), pi.rows.get("hi", []), ci.rows.get("lo", []), ci.rows.get("hi", [])):
            if None in (a, b, c, d) or not (a <= c and d <= b):
                bad.append("the prediction interval does not enclose the confidence interval of the mean")
                break
    return bad


def effect_problems(p: Payload, contrast: Any, marginal: Any) -> list[str]:
    """Pre-beta (REQ-10 / 42A-03): problems of the effects computed with a `fitted_prediction_grid` payload ([] =
    consistent). Contrasts: finite, the interval contains the estimate; class-probability contrasts list exactly the
    payload's classes in their stored order, each difference lies in [-1, 1] and the differences sum to zero. Slopes:
    at the payload's grid values in order (per class, classes in their stored order), finite, the interval contains the
    estimate, class slopes sum to zero at each grid value. A standardized target is labelled as such in the payload."""
    import math

    if p.plot_type != "fitted_prediction_grid":
        return []
    bad: list[str] = []
    grid = (p.spec.get("grid") or {}) if isinstance(p.spec, dict) else {}
    classes = p.spec.get("classes") if isinstance(p.spec, dict) else None

    def fin(*xs) -> bool:
        return all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in xs)

    if grid.get("target") == "average" and "standardized" not in (p.title + " " + " ".join(p.notes)).lower():
        bad.append("a standardized prediction is not labelled as standardized")
    if contrast is not None:
        if not isinstance(contrast, dict):
            bad.append("the contrast is malformed")
        elif contrast.get("classes") is not None:
            rows = contrast["classes"]
            if not classes or [r.get("class") for r in rows] != list(classes):
                bad.append("the class-probability contrast does not list the model's classes in their stored order")
            elif any(not fin(r.get("estimate"), r.get("lo"), r.get("hi"), r.get("se")) or
                     not r["lo"] <= r["estimate"] <= r["hi"] or not -1 <= r["estimate"] <= 1 for r in rows):
                bad.append("a class-probability contrast is not finite, outside [-1, 1] or outside its interval")
            elif abs(math.fsum(r["estimate"] for r in rows)) > 1e-9:
                bad.append("the class-probability contrasts do not sum to zero")
        elif not fin(contrast.get("estimate"), contrast.get("lo"), contrast.get("hi")) or \
                not contrast["lo"] <= contrast["estimate"] <= contrast["hi"]:
            bad.append("the contrast is not finite or lies outside its interval")
    if marginal:
        if not isinstance(marginal, dict):
            return bad + ["the slopes are malformed"]
        xs, ef, lo, hi = (marginal.get(k) or [] for k in ("x", "effect", "lo", "hi"))
        vals = [float(v) for v in grid.get("values") or [] if not isinstance(v, str)]
        cl = marginal.get("class")
        if cl is not None:
            K = len(classes or [])
            want_x = [v for v in vals for _ in range(K)]
            want_c = [c for _ in vals for c in (classes or [])]
            if list(cl) != want_c or [float(x) for x in xs] != want_x:
                bad.append("the class slopes are not at the grid values in the stored class order")
            else:
                for i in range(0, len(ef), max(K, 1)):
                    part = ef[i:i + K]
                    if fin(*part) and abs(math.fsum(part)) > 1e-6 * max(1.0, math.fsum(abs(x) for x in part)):
                        bad.append("the class slopes do not sum to zero at a grid value")
                        break
        elif vals and [float(x) for x in xs] != vals:
            bad.append("the slopes are not at the grid values")
        if len({len(xs), len(ef), len(lo), len(hi)}) != 1 or any(
                not fin(e, a, b) or not a <= e <= b for e, a, b in zip(ef, lo, hi)):
            bad.append("a slope is not finite or lies outside its interval")
    return bad
