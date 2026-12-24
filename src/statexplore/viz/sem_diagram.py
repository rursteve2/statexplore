"""v1.7.0 workstream res (E): publication path diagrams of a fitted SEM result.

Built ONLY from the stored result contract (`result.values["sem"]`, schema sx-sem-result/1): the parameter table and
the binding's name kinds. Nothing is refitted or recomputed; a stale or failed result is drawn only when the caller
asks and is then titled as such (exports refuse stale results before drawing, analysis.sem.report.require_current).

Layout (deterministic: model order only, no randomness, no dependence on fonts or screen):
* CFA (no regression among the modelled variables): factors in one row in model order, each factor's indicators in a
  row below it, the indicator residuals below the indicators; factor covariances as arcs above the factors.
* SEM / path models: structural nodes (factors and observed variables that are not indicators) in columns by
  structural depth, left to right (exogenous first); within a column in model order. Indicators of a first-column
  factor are stacked on its left, of a last-column factor on its right, of a middle-column factor in a row below.
  Disturbances (residuals of endogenous factors / observed outcomes) sit above or beside their node.
Every endogenous variable gets an explicit residual circle with its variance; fixed parameters are dashed and say
"fixed"; covariances are double-headed arcs. A legend explains every mark and states the scale of the numbers.

Rendering: matplotlib vector output (SVG with text kept as text, PDF with embedded TrueType fonts) and PNG; one drawing
for all formats, so the numbers are identical. SVG / PDF are zoom-independent. Output bytes are deterministic for the
same contract (fixed hash salt, no dates).
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

from ..core import numfmt

FORMATS = ("svg", "pdf", "png")
PNG_DPI = 200
FONT = 9.0                     # points
SMALL = 7.5
OBS_H = 0.42                   # inches
LAT_W, LAT_H = 1.35, 0.72
RES_R = 0.15
GAP = 0.22
LABEL_W = 0.95                 # width of an "0.00 (0.00)" edge label at SMALL size


@dataclass
class Node:
    name: str
    kind: str                  # latent | observed
    x: float = 0.0             # centre, inches
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    role: str = ""             # factor | indicator | structural
    residual: tuple[float, float] | None = None      # centre of the residual / disturbance circle
    residual_label: str = ""


@dataclass
class Edge:
    kind: str                  # loading | regression | covariance | residual_cov
    src: str
    dst: str
    param: dict[str, Any]
    rad: float = 0.0           # arc curvature (covariances)


@dataclass
class Layout:
    kind: str                  # cfa | sem
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    residual_params: dict[str, dict[str, Any]] = field(default_factory=dict)   # node -> its residual variance row
    variance_params: dict[str, dict[str, Any]] = field(default_factory=dict)   # exogenous node -> variance row
    width: float = 0.0
    height: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "width": round(self.width, 4), "height": round(self.height, 4),
                "nodes": {k: {"kind": n.kind, "role": n.role, "x": round(n.x, 4), "y": round(n.y, 4),
                              "w": round(n.w, 4), "h": round(n.h, 4),
                              "residual": [round(v, 4) for v in n.residual] if n.residual else None}
                          for k, n in self.nodes.items()},
                "edges": [{"kind": e.kind, "src": e.src, "dst": e.dst, "rad": e.rad} for e in self.edges]}


class DiagramError(ValueError):
    pass


def _kinds(contract: dict[str, Any]) -> dict[str, str]:
    return dict(((contract.get("binding") or {}).get("names") or {}).get("kind") or {})


def _display(contract: dict[str, Any]) -> dict[str, str]:
    return dict(((contract.get("binding") or {}).get("names") or {}).get("display") or {})


def groups(contract: dict[str, Any]) -> list[tuple[int, str]]:
    """(group number, label) of a fitted contract; one entry (1, "") without groups."""
    gl = list((contract.get("binding") or {}).get("group_labels") or [])
    return [(i + 1, g) for i, g in enumerate(gl)] or [(1, "")]


def _text_w(s: str, size: float = FONT) -> float:
    return 0.0074 * size * len(s) + 0.22


def layout(contract: dict[str, Any], group: int = 1) -> Layout:
    """Deterministic layout of one group's parameters (see module docstring)."""
    params = [p for p in contract.get("parameters") or [] if int(p.get("group") or 0) in (group, 0)]
    if not params:
        raise DiagramError("the result has no parameter table (not fitted, or its parameters block failed)")
    kinds = _kinds(contract)
    disp = _display(contract)
    latent = [n for n, k in kinds.items() if k == "latent"]
    ind: dict[str, list[str]] = {}
    for p in params:
        if p["op"] == "=~":
            ind.setdefault(p["lhs"], [])
            if p["rhs"] not in ind[p["lhs"]]:
                ind[p["lhs"]].append(p["rhs"])
    regs = [p for p in params if p["op"] == "~"]
    indicators = {i for v in ind.values() for i in v}
    order: list[str] = []
    for p in params:                                   # model order of every variable that appears
        for n in (p["lhs"], p["rhs"]):
            if n and p["op"] in ("=~", "~", "~~") and n not in order and (n in kinds or n in indicators):
                order.append(n)
    structural = [n for n in order if n not in indicators or n in latent]
    lay = Layout("sem" if regs else "cfa")

    def node(n: str, role: str) -> Node:
        if kinds.get(n) == "latent":
            w = max(LAT_W, _text_w(disp.get(n, n), FONT + 1) + 0.3)
            return Node(n, "latent", w=w, h=LAT_H, role=role)
        return Node(n, "observed", w=max(0.72, _text_w(disp.get(n, n))), h=OBS_H, role=role)

    if not regs:
        _layout_cfa(lay, [f for f in order if f in ind] + [n for n in structural if n not in ind], ind, node)
    else:
        _layout_sem(lay, structural, ind, regs, node)
    endo = {p["lhs"] for p in regs} | indicators
    for p in params:
        if p["op"] == "=~":
            lay.edges.append(Edge("loading", p["lhs"], p["rhs"], p))
        elif p["op"] == "~":
            lay.edges.append(Edge("regression", p["rhs"], p["lhs"], p))
        elif p["op"] == "~~" and p["lhs"] == p["rhs"] and p["lhs"] in lay.nodes:
            (lay.residual_params if p["lhs"] in endo else lay.variance_params)[p["lhs"]] = p
        elif p["op"] == "~~" and p["lhs"] in lay.nodes and p["rhs"] in lay.nodes:
            both_res = p["lhs"] in endo and p["rhs"] in endo
            lay.edges.append(Edge("residual_cov" if both_res else "covariance", p["lhs"], p["rhs"], p))
    _place_residuals(lay, endo)
    _arc_curvature(lay)
    _bounds(lay)
    return lay


def _layout_cfa(lay: Layout, top: list[str], ind: dict[str, list[str]], node) -> None:
    x = 0.0
    y_f, y_i = 0.0, -1.55
    for f in top:
        items = [node(i, "indicator") for i in ind.get(f, [])]
        slot = [max(n.w, LABEL_W) for n in items]          # room for the loading label above each indicator
        block = sum(slot) + GAP * max(len(items) - 1, 0)
        fn = node(f, "factor" if f in ind else "structural")
        width = max(block, fn.w)
        fn.x, fn.y = x + width / 2, y_f
        lay.nodes[f] = fn
        cx = x + (width - block) / 2
        for n, sw in zip(items, slot):
            n.x, n.y = cx + sw / 2, y_i
            cx += sw + GAP
            lay.nodes.setdefault(n.name, n)
        x += width + 0.55


def _depths(structural: list[str], regs: list[dict[str, Any]]) -> dict[str, int]:
    preds: dict[str, list[str]] = {n: [] for n in structural}
    for p in regs:
        if p["lhs"] in preds and p["rhs"] in preds:
            preds[p["lhs"]].append(p["rhs"])
    depth: dict[str, int] = {}

    def d(n: str, seen: tuple[str, ...]) -> int:
        if n in depth:
            return depth[n]
        if n in seen:                       # non-recursive (should be refused upstream): keep model order
            return 0
        v = 0 if not preds[n] else 1 + max(d(m, seen + (n,)) for m in preds[n])
        depth[n] = v
        return v

    for n in structural:
        d(n, ())
    return depth


def _layout_sem(lay: Layout, structural: list[str], ind: dict[str, list[str]], regs, node) -> None:
    depth = _depths(structural, regs)
    last = max(depth.values()) if depth else 0
    cols: dict[int, list[str]] = {}
    for n in structural:
        cols.setdefault(depth[n], []).append(n)
    x = 0.0
    for c in range(last + 1):
        members = cols.get(c, [])
        side = "left" if c == 0 else ("right" if c == last else "below")
        blocks = []
        for n in members:
            sn = node(n, "factor" if n in ind else "structural")
            items = [node(i, "indicator") for i in ind.get(n, [])]
            if not items:
                bw, bh = sn.w, sn.h + 0.5
            elif side == "below":
                row = sum(i.w for i in items) + GAP * (len(items) - 1)
                bw, bh = max(sn.w, row), sn.h + 0.75 + OBS_H + 2 * RES_R + 0.55
            else:
                stack = len(items) * OBS_H + (len(items) - 1) * 0.16
                bw = sn.w + 1.0 + max(i.w for i in items) + 2 * RES_R + 0.35
                bh = max(sn.h, stack) + 0.35
            blocks.append((sn, items, bw, bh))
        colw = max((b[2] for b in blocks), default=1.0)
        y = 0.0
        for sn, items, bw, bh in blocks:
            top = y
            if not items or side == "below":
                sn.x, sn.y = x + colw / 2, top - 0.25 - sn.h / 2
                lay.nodes[sn.name] = sn
                if items:
                    row = sum(i.w for i in items) + GAP * (len(items) - 1)
                    cx = x + (colw - row) / 2
                    for it in items:
                        it.x, it.y = cx + it.w / 2, sn.y - sn.h / 2 - 0.75 - OBS_H / 2
                        cx += it.w + GAP
                        lay.nodes.setdefault(it.name, it)
            else:
                mid = top - bh / 2
                iw = max(i.w for i in items)
                stack = len(items) * OBS_H + (len(items) - 1) * 0.16
                if side == "left":
                    ix = x + 2 * RES_R + 0.35 + iw / 2
                    sn.x = ix + iw / 2 + 1.0 + sn.w / 2
                else:
                    sn.x = x + colw - (2 * RES_R + 0.35 + iw + 1.0) - sn.w / 2
                    ix = sn.x + sn.w / 2 + 1.0 + iw / 2
                sn.y = mid
                lay.nodes[sn.name] = sn
                iy = mid + stack / 2 - OBS_H / 2
                for it in items:
                    it.x, it.y = ix, iy
                    it.w = iw
                    iy -= OBS_H + 0.16
                    it.role = f"indicator_{side}"
                    lay.nodes.setdefault(it.name, it)
            y -= bh + 0.45
        x += colw + 1.1


def _place_residuals(lay: Layout, endo: set[str]) -> None:
    for n in lay.nodes.values():
        if n.name not in endo:
            continue
        if n.role == "indicator_left":
            n.residual = (n.x - n.w / 2 - 0.3 - RES_R, n.y)
        elif n.role == "indicator_right":
            n.residual = (n.x + n.w / 2 + 0.3 + RES_R, n.y)
        elif n.role == "indicator":
            n.residual = (n.x, n.y - n.h / 2 - 0.3 - RES_R)
        else:                                  # endogenous structural node: disturbance above
            n.residual = (n.x + n.w / 2 - 0.1, n.y + n.h / 2 + 0.28 + RES_R)


def _blocked(lay: Layout, e: Edge) -> bool:
    """Does the straight segment src -> dst pass through another node's box?"""
    a, b = lay.nodes[e.src], lay.nodes[e.dst]
    for n in lay.nodes.values():
        if n.name in (e.src, e.dst):
            continue
        for t in (i / 20 for i in range(1, 20)):
            x, y = a.x + t * (b.x - a.x), a.y + t * (b.y - a.y)
            if abs(x - n.x) <= n.w / 2 and abs(y - n.y) <= n.h / 2:
                return True
    return False


def _arc_curvature(lay: Layout) -> None:
    for e in lay.edges:                          # a path that would cross another node is drawn as an arc below
        if e.kind == "regression" and _blocked(lay, e):
            e.rad = 0.35 if lay.nodes[e.src].x <= lay.nodes[e.dst].x else -0.35
    for e in lay.edges:
        if e.kind in ("covariance", "residual_cov"):
            role = lay.nodes[e.src].role             # distance counted among nodes of the same row / stack
            order = [k for k, n in lay.nodes.items() if n.role == role]
            gap = abs(order.index(e.dst) - order.index(e.src)) if e.dst in order else 1
            e.rad = round(min(0.15 + 0.08 * gap, 0.6), 3)


def arc_mid(src: tuple[float, float], dst: tuple[float, float], rad: float) -> tuple[float, float]:
    """Midpoint of matplotlib's arc3 quadratic curve (control point = midpoint + rad * (dy, -dx))."""
    dx, dy = dst[0] - src[0], dst[1] - src[1]
    return (src[0] + dst[0]) / 2 + rad * dy / 2, (src[1] + dst[1]) / 2 - rad * dx / 2


def signed_rad(lay: Layout, e: Edge, src: tuple[float, float], dst: tuple[float, float]) -> float:
    """Arcs bulge away from the drawing: above a CFA factor row, below a CFA residual row, outward in SEM."""
    rad = -e.rad if src[0] < dst[0] else e.rad
    if lay.kind == "cfa" and e.kind == "residual_cov":
        rad = -rad
    if abs(src[0] - dst[0]) < 1e-9:              # vertical pair (stacked indicators / column): bulge outward
        n = lay.nodes[e.src]
        left = n.role == "indicator_left" or (n.role not in ("indicator_right",) and n.x < lay.width / 2)
        rad = e.rad if (src[1] > dst[1]) == left else -e.rad
    return rad


def edge_ends(lay: Layout, e: Edge) -> tuple[tuple[float, float], tuple[float, float], bool]:
    a, b = lay.nodes[e.src], lay.nodes[e.dst]
    if e.kind == "residual_cov" and a.residual and b.residual:
        return a.residual, b.residual, True
    return (a.x, a.y), (b.x, b.y), False


def _bounds(lay: Layout) -> None:
    xs, ys = [], []
    for e in lay.edges:
        if e.kind in ("covariance", "residual_cov") or (e.kind == "regression" and e.rad):
            src, dst, _r = edge_ends(lay, e)
            mx, my = arc_mid(src, dst, signed_rad(lay, e, src, dst) if e.kind != "regression" else e.rad)
            xs += [mx - 0.5, mx + 0.5]
            ys += [my - 0.2, my + 0.2]
    for n in lay.nodes.values():
        xs += [n.x - n.w / 2, n.x + n.w / 2]
        ys += [n.y - n.h / 2, n.y + n.h / 2]
        if n.residual:
            xs += [n.residual[0] - RES_R - 0.4, n.residual[0] + RES_R + 0.4]
            ys += [n.residual[1] - RES_R - 0.2, n.residual[1] + RES_R + 0.2]
    x0, y0 = min(xs), min(ys)
    for n in lay.nodes.values():
        n.x -= x0
        n.y -= y0
        if n.residual:
            n.residual = (n.residual[0] - x0, n.residual[1] - y0)
    lay.width, lay.height = max(xs) - x0, max(ys) - y0


# ---- labels -----------------------------------------------------------------------------------------------------------

_FIX = numfmt.Policy(mode="fixed", decimals=2)


def num(v: Any, d: int = 2) -> str:
    if v is None:
        return numfmt.MISSING
    return numfmt.fmt_num(v, policy=numfmt.Policy(mode="fixed", decimals=d) if d != 2 else _FIX)


def is_fixed(p: dict[str, Any]) -> bool:
    return p.get("free") == 0


def label(p: dict[str, Any], standardized: bool) -> str:
    if standardized:
        return num(p.get("std_all"))
    if is_fixed(p):
        return f"{num(p.get('est'))} (fixed)"
    return f"{num(p.get('est'))} ({num(p.get('se'))})"


# ---- drawing ----------------------------------------------------------------------------------------------------------

def scale_text(standardized: bool) -> str:
    return ("Completely standardized estimates (std.all; latent and observed variances 1). Standard errors refer to "
            "the unstandardized scale and are not shown." if standardized else
            "Unstandardized estimates with standard errors in parentheses; \"fixed\" = fixed by the model (marker "
            "loading or constraint), not estimated.") + (" Intercepts, means, thresholds and defined effects are reported "
                                                 "in the results table.")


def caption(contract: dict[str, Any], group: int, standardized: bool, *, stale_reasons: tuple[str, ...] = ()) -> str:
    gl = dict(groups(contract)).get(group, "")
    s = contract.get("sample") or {}
    lo = contract.get("lavaan_options") or {}
    est = lo.get("estimator") or (contract.get("options") or {}).get("estimator", "")
    ng = (s.get("nobs") or [None])[group - 1] if len(s.get("nobs") or []) >= group else s.get("analysis_n")
    parts = [("Standardized" if standardized else "Unstandardized") + " solution",
             f"group {gl}" if gl else "", f"N = {ng}" if ng is not None else "", f"estimator {est}" if est else "",
             f"model {str(contract.get('model_hash', ''))[:12]}"]
    head = ", ".join(x for x in parts if x)
    if stale_reasons:
        head = "PREVIOUS RESULT, NOT CURRENT (" + "; ".join(stale_reasons) + ") - " + head
    return head


def draw(contract: dict[str, Any], *, standardized: bool = False, group: int = 1, title: str = "",
         stale_reasons: tuple[str, ...] = ()):
    """A matplotlib Figure of one group's diagram (no pyplot; thread-safe)."""
    import matplotlib

    matplotlib.rcParams["svg.hashsalt"] = "statexplore-sem-diagram"
    matplotlib.rcParams["svg.fonttype"] = "none"
    matplotlib.rcParams["pdf.fonttype"] = 42
    from matplotlib.figure import Figure
    from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch

    lay = layout(contract, group)
    disp = _display(contract)
    legend_h = 1.05
    head_h = 0.55 if (title or stale_reasons) else 0.35
    margin = 0.35
    W = max(lay.width + 2 * margin, 6.2)
    H = lay.height + 2 * margin + legend_h + head_h
    fig = Figure(figsize=(W, H))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_axis_off()
    ox = (W - lay.width) / 2
    oy = margin + legend_h
    ink, grey = "#1a1a1a", "#555555"
    P = {n: (v.x + ox, v.y + oy) for n, v in lay.nodes.items()}
    patches: dict[str, Any] = {}
    for name, n in lay.nodes.items():
        cx, cy = P[name]
        if n.kind == "latent":
            pt = Ellipse((cx, cy), n.w, n.h, fc="white", ec=ink, lw=1.2, zorder=3)
        else:
            pt = FancyBboxPatch((cx - n.w / 2, cy - n.h / 2), n.w, n.h, boxstyle="square,pad=0", fc="white", ec=ink,
                                lw=1.0, zorder=3)
        ax.add_patch(pt)
        patches[name] = pt
        var = lay.variance_params.get(name)
        two = var is not None and n.kind == "latent"
        ax.text(cx, cy + (0.09 if two else 0), disp.get(name, name), ha="center", va="center",
                fontsize=FONT + (1 if n.kind == "latent" else 0), zorder=4, parse_math=False,
                fontweight="bold" if n.kind == "latent" else "normal")
        if two:                                  # exogenous factor: its variance inside the ellipse
            ax.text(cx, cy - 0.15, "var " + label(var, standardized), ha="center", va="center", fontsize=SMALL,
                    color=grey, zorder=4, parse_math=False)
    box = dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.92)
    for e in lay.edges:
        a, b = patches[e.src], patches[e.dst]
        dashed = is_fixed(e.param)
        if e.kind in ("loading", "regression"):
            arr = FancyArrowPatch(P[e.src], P[e.dst], patchA=a, patchB=b, arrowstyle="-|>", mutation_scale=11,
                                  lw=1.0, color=ink, linestyle="--" if dashed else "-", zorder=2, shrinkA=1, shrinkB=1,
                                  connectionstyle=f"arc3,rad={e.rad}")
            ax.add_patch(arr)
            t = 0.62 if e.kind == "loading" else 0.5
            mx = P[e.src][0] + t * (P[e.dst][0] - P[e.src][0])
            my = P[e.src][1] + t * (P[e.dst][1] - P[e.src][1])
            if e.rad:
                mx, my = arc_mid(P[e.src], P[e.dst], e.rad)
            ax.text(mx, my, label(e.param, standardized), ha="center", va="center", fontsize=SMALL, bbox=box,
                    zorder=5, parse_math=False)
        else:
            (sx, sy), (dx_, dy_), res = edge_ends(lay, e)
            src, dst = (sx + ox, sy + oy), (dx_ + ox, dy_ + oy)
            pa, pb = (None, None) if res else (a, b)
            rad = signed_rad(lay, e, (sx, sy), (dx_, dy_))
            arr = FancyArrowPatch(src, dst, patchA=pa, patchB=pb, arrowstyle="<|-|>", mutation_scale=9, lw=0.9,
                                  color=grey, connectionstyle=f"arc3,rad={rad}", linestyle="--" if dashed else "-",
                                  zorder=1, shrinkA=RES_R * 72 if res else 1, shrinkB=RES_R * 72 if res else 1)
            ax.add_patch(arr)
            mx, my = arc_mid(src, dst, rad)
            ax.text(mx, my, label(e.param, standardized), ha="center", va="center", fontsize=SMALL, bbox=box,
                    zorder=5, color=ink, parse_math=False)
    for name, n in lay.nodes.items():
        if not n.residual:
            continue
        rx, ry = n.residual[0] + ox, n.residual[1] + oy
        c = Circle((rx, ry), RES_R, fc="white", ec=grey, lw=0.9, zorder=3)
        ax.add_patch(c)
        ax.add_patch(FancyArrowPatch((rx, ry), P[name], patchA=c, patchB=patches[name], arrowstyle="-|>",
                                     mutation_scale=8, lw=0.8, color=grey, zorder=2, shrinkA=0, shrinkB=1))
        rp = lay.residual_params.get(name)
        txt = label(rp, standardized) if rp else numfmt.MISSING
        if n.role == "indicator_left":
            ax.text(rx - RES_R - 0.05, ry, txt, ha="right", va="center", fontsize=SMALL, color=ink, parse_math=False)
        elif n.role == "indicator_right":
            ax.text(rx + RES_R + 0.05, ry, txt, ha="left", va="center", fontsize=SMALL, color=ink, parse_math=False)
        elif n.role == "indicator":
            ax.text(rx, ry - RES_R - 0.05, txt, ha="center", va="top", fontsize=SMALL, color=ink, parse_math=False)
        else:
            ax.text(rx + RES_R + 0.05, ry, txt, ha="left", va="center", fontsize=SMALL, color=ink, parse_math=False)
    # header and legend
    head = caption(contract, group, standardized, stale_reasons=stale_reasons)
    if title:
        ax.text(margin, H - 0.22, title, ha="left", va="top", fontsize=FONT + 1.5, fontweight="bold", parse_math=False)
        ax.text(margin, H - 0.48, head, ha="left", va="top", fontsize=SMALL + 0.5, color=grey, parse_math=False)
    else:
        ax.text(margin, H - 0.22, head, ha="left", va="top", fontsize=SMALL + 0.5, color=grey, parse_math=False)
    _legend(ax, margin, legend_h, W, standardized, ink, grey)
    return fig


def _legend(ax, margin: float, legend_h: float, W: float, standardized: bool, ink: str, grey: str) -> None:
    from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch

    y0 = margin + legend_h - 0.2
    ax.plot([margin, W - margin], [y0 + 0.12, y0 + 0.12], color="#bbbbbb", lw=0.6)
    x = margin
    items = [("ellipse", "latent factor"), ("rect", "observed variable"), ("circle", "residual / disturbance (its "
             "variance)" if not standardized else "residual (unexplained proportion)"),
             ("arrow", "loading / regression"), ("dash", "fixed parameter"),
             ("double", "covariance" if not standardized else "correlation")]
    y = y0 - 0.18
    for kind, text in items:
        if kind == "ellipse":
            ax.add_patch(Ellipse((x + 0.22, y), 0.4, 0.22, fc="white", ec=ink, lw=1.0))
        elif kind == "rect":
            ax.add_patch(FancyBboxPatch((x + 0.04, y - 0.1), 0.36, 0.2, boxstyle="square,pad=0", fc="white", ec=ink,
                                        lw=0.9))
        elif kind == "circle":
            ax.add_patch(Circle((x + 0.22, y), 0.09, fc="white", ec=grey, lw=0.9))
        elif kind in ("arrow", "dash"):
            ax.add_patch(FancyArrowPatch((x + 0.02, y), (x + 0.42, y), arrowstyle="-|>", mutation_scale=9, lw=1.0,
                                         color=ink, linestyle="--" if kind == "dash" else "-"))
        else:
            ax.add_patch(FancyArrowPatch((x + 0.02, y - 0.05), (x + 0.42, y - 0.05), arrowstyle="<|-|>",
                                         mutation_scale=8, lw=0.9, color=grey, connectionstyle="arc3,rad=-0.5"))
        ax.text(x + 0.5, y, text, ha="left", va="center", fontsize=SMALL, parse_math=False)
        x += 0.62 + _text_w(text, SMALL)
        if x > W - margin - 1.6:
            x = margin
            y -= 0.3
    ax.text(margin, margin - 0.05, scale_text(standardized), ha="left", va="top", fontsize=SMALL, color=grey,
            parse_math=False, wrap=True)


def render(contract: dict[str, Any], fmt: str, *, standardized: bool = False, group: int = 1, title: str = "",
           stale_reasons: tuple[str, ...] = ()) -> bytes:
    """Bytes of the diagram in `fmt` (svg | pdf | png). Deterministic for the same contract."""
    if fmt not in FORMATS:
        raise DiagramError(f"unknown diagram format {fmt!r}")
    fig = draw(contract, standardized=standardized, group=group, title=title, stale_reasons=stale_reasons)
    buf = io.BytesIO()
    meta = {"svg": {"Date": None, "Creator": "StatExplore"}, "pdf": {"CreationDate": None, "ModDate": None,
                                                                    "Creator": "StatExplore", "Producer": "StatExplore"},
            "png": {"Software": "StatExplore"}}[fmt]
    fig.savefig(buf, format=fmt, dpi=PNG_DPI if fmt == "png" else 72, metadata=meta)
    return buf.getvalue()
