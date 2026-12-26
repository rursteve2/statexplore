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
NOT_CHECKED = "currentness not checked: no project"
WRAP_OVER, WRAP_AT = 24, 22    # a name longer than 24 characters is drawn in lines of up to 22 (publication diagram)
SLOT_BELOW = 1.0               # width kept per indicator of a middle-column SEM factor (its loading label converges)
LINE_H = 0.16                  # inches per extra line of a wrapped name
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
    text: str = ""             # the name as drawn (line breaks of a wrapped name)


@dataclass
class Edge:
    kind: str                  # loading | regression | covariance | residual_cov
    src: str
    dst: str
    param: dict[str, Any]
    rad: float = 0.0           # arc curvature (covariances)
    at: float = 0.5            # where its number is printed: the fraction of the path from src (not for loadings)
    on_boxes: bool = False     # a residual covariance drawn between the indicators themselves (see _arc_curvature)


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


def _wrapped(name: str) -> str:
    import textwrap

    return name if len(name) <= WRAP_OVER else "\n".join(textwrap.wrap(name, WRAP_AT, break_on_hyphens=False))


def layout(contract: dict[str, Any], group: int = 1, wrap: bool = False) -> Layout:
    """Deterministic layout of one group's parameters (see module docstring). ``wrap``: long names in several lines
    (`draw`); without it every name is one line (the base-R view draws them so)."""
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
        text = _wrapped(disp.get(n, n)) if wrap else disp.get(n, n)
        lines = text.split("\n")
        longest, extra = max(lines, key=len), (len(lines) - 1) * LINE_H
        if kinds.get(n) == "latent":
            w = max(LAT_W, _text_w(longest, FONT + 1) + 0.3)
            return Node(n, "latent", w=w, h=LAT_H + 1.4 * extra, role=role, text=text)
        return Node(n, "observed", w=max(0.72, _text_w(longest)), h=OBS_H + extra, role=role, text=text)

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
    _arc_curvature(lay, wrap)
    _bounds(lay)
    return lay


def _levels(top: list[str], ind: dict[str, list[str]]) -> dict[str, int]:
    """0 = a factor measured by observed indicators (or a structural node); k = a higher-order factor whose
    indicators are factors of level < k."""
    lv: dict[str, int] = {}

    def L(f: str, seen: tuple[str, ...] = ()) -> int:
        if f in lv:
            return lv[f]
        kids = [k for k in ind.get(f, []) if k in ind and k not in seen]
        v = 0 if not kids or any(k not in ind for k in ind.get(f, [])) else 1 + max(L(k, seen + (f,)) for k in kids)
        lv[f] = v
        return v

    for f in top:
        L(f)
    return lv


def _layout_cfa(lay: Layout, top: list[str], ind: dict[str, list[str]], node) -> None:
    """First-order factors in one row over their indicators; a higher-order factor on its own row above, centred
    over the factors it loads on (its loadings then never pass through another ellipse)."""
    x = 0.0
    y_f, y_i = 0.0, -1.55
    lv = _levels(top, ind)
    higher = sorted((f for f in top if lv.get(f, 0) > 0), key=lambda f: (lv[f], top.index(f)))
    top = [f for f in top if lv.get(f, 0) == 0]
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
            n.x, n.y = cx + sw / 2, y_i + (OBS_H - n.h) / 2         # one line of box tops, below the loading labels
            cx += sw + GAP
            lay.nodes.setdefault(n.name, n)
        x += width + 0.55
    placed: dict[int, list[Node]] = {}
    for f in higher:
        fn = node(f, "factor_higher")
        kids = [lay.nodes[k] for k in ind[f] if k in lay.nodes]
        fn.x = sum(k.x for k in kids) / len(kids) if kids else x
        fn.y = y_f + 1.75 * lv[f]
        for other in placed.get(lv[f], []):            # keep higher-order factors of one row apart
            if abs(other.x - fn.x) < (other.w + fn.w) / 2 + 0.4:
                fn.x = other.x + (other.w + fn.w) / 2 + 0.4
        placed.setdefault(lv[f], []).append(fn)
        lay.nodes[f] = fn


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
                row = sum(max(i.w, SLOT_BELOW) for i in items) + GAP * (len(items) - 1)
                bw, bh = max(sn.w, row), sn.h + 0.75 + max(i.h for i in items) + 2 * RES_R + 0.55
            else:
                stack = sum(i.h for i in items) + (len(items) - 1) * 0.16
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
                    row = sum(max(i.w, SLOT_BELOW) for i in items) + GAP * (len(items) - 1)
                    cx = x + (colw - row) / 2
                    for it in items:
                        slot = max(it.w, SLOT_BELOW)            # room for the loading label above each indicator
                        it.x, it.y = cx + slot / 2, sn.y - sn.h / 2 - 0.75 - it.h / 2
                        cx += slot + GAP
                        lay.nodes.setdefault(it.name, it)
            else:
                mid = top - bh / 2
                iw = max(i.w for i in items)
                stack = sum(i.h for i in items) + (len(items) - 1) * 0.16
                if side == "left":
                    ix = x + 2 * RES_R + 0.35 + iw / 2
                    sn.x = ix + iw / 2 + 1.0 + sn.w / 2
                else:
                    sn.x = x + colw - (2 * RES_R + 0.35 + iw + 1.0) - sn.w / 2
                    ix = sn.x + sn.w / 2 + 1.0 + iw / 2
                sn.y = mid
                lay.nodes[sn.name] = sn
                iy = mid + stack / 2
                for it in items:
                    it.x, it.y = ix, iy - it.h / 2
                    it.w = iw
                    iy -= it.h + 0.16
                    it.role = f"indicator_{side}"
                    lay.nodes.setdefault(it.name, it)
            # below a row of indicators: also room for their residual values and the next factor's disturbance
            y -= bh + (0.7 if items and side == "below" else 0.45)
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
        elif lay.kind == "cfa" and n.role in ("factor", "factor_higher"):   # first-order factor of a higher-order
            par = [lay.nodes[e.src].x for e in lay.edges if e.kind == "loading" and e.dst == n.name]
            side = -1 if par and min(par) > n.x + 1e-6 else 1      # away from the loading that comes from above
            n.residual = (n.x + side * (n.w / 2 + 0.12 + RES_R), n.y + n.h / 2 + 0.1)
        else:                                  # endogenous structural node: disturbance above
            dy = n.h / 2 + 0.28 + RES_R
            fan = [0.62 * (lay.nodes[e.dst].y - n.y) for e in lay.edges if e.kind == "loading" and e.src == n.name
                   and lay.nodes[e.dst].role == "indicator_right"]        # heights of the loading labels beside it
            side = -1 if any(abs(f - dy) < 0.2 for f in fan) else 1
            n.residual = (n.x + side * (n.w / 2 - 0.1), n.y + dy)


def aim(lay: Layout, e: Edge) -> tuple[float, float]:
    """Where a path points: the centre of its target; with wrapped (taller) indicator boxes the near side of the
    indicator, so that a wide fan of loadings does not run through the neighbouring boxes."""
    n = lay.nodes[e.dst]
    if e.kind == "loading" and any(k.kind == "observed" and k.h > OBS_H + 1e-9 for k in lay.nodes.values()):
        if n.role == "indicator":
            return n.x, n.y + n.h / 2 - OBS_H / 2
        if n.role in ("indicator_left", "indicator_right"):
            return n.x + (n.w / 2 - 0.05) * (1 if n.role == "indicator_left" else -1), n.y
    return n.x, n.y


def _blocked(lay: Layout, e: Edge) -> bool:
    """Does the straight segment src -> dst pass through another node's box?"""
    a, b = lay.nodes[e.src], aim(lay, e)
    for n in lay.nodes.values():
        if n.name in (e.src, e.dst):
            continue
        for t in (i / 20 for i in range(1, 20)):
            x, y = a.x + t * (b[0] - a.x), a.y + t * (b[1] - a.y)
            if abs(x - n.x) <= n.w / 2 and abs(y - n.y) <= n.h / 2:
                return True
    return False


def _arc_curvature(lay: Layout, wrap: bool) -> None:
    for e in lay.edges:                          # a path that would cross another node is drawn as an arc below
        if e.kind in ("regression", "loading") and _blocked(lay, e):
            e.rad = 0.35 if lay.nodes[e.src].x <= lay.nodes[e.dst].x else -0.35
    for e in lay.edges:
        if e.kind in ("covariance", "residual_cov"):
            role = lay.nodes[e.src].role             # distance counted among nodes of the same row / stack
            order = [k for k, n in lay.nodes.items() if n.role == role]
            gap = abs(order.index(e.dst) - order.index(e.src)) if e.dst in order else 1
            e.rad = round(min(0.15 + 0.08 * gap, 0.6), 3)
    for e in lay.edges:                          # still over a node, a residual or a label spot: the flattest clear arc
        if e.kind != "loading" and any(collisions(lay, e)):
            tries = [e.rad] + [s * k / 20 for k in range(0, 25) for s in (1, -1)]

            def cost(rad: float) -> tuple[int, float]:
                over, numbers = collisions(lay, e, rad)
                return len(over), numbers + abs(rad)
            e.rad = min(tries, key=cost)
            if wrap and e.kind == "residual_cov" and collisions(lay, e)[0]:
                # no arc leaves the residual circle without running behind boxes: join the two indicators instead
                before, circles = cost(e.rad), e.rad
                e.on_boxes = True
                e.rad = min(tries, key=cost)
                if cost(e.rad) >= before:
                    e.on_boxes, e.rad = False, circles
    lines = _lines(lay)
    for e in lay.edges:                          # a number among or on other paths moves along its own path
        if e.kind != "loading" and _crowded(lay, e, lines):
            def spot(at: float) -> tuple[int, float, float]:
                e.at = at
                over, numbers = collisions(lay, e)
                return len(over), numbers + _crowded(lay, e, lines), abs(at - 0.5)
            e.at = min((0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8), key=spot)


LABEL_HALF = (0.36, 0.08)      # half width / height of an "-0.00 (0.00)" label at SMALL size, inches


def _ends(lay: Layout, e: Edge, rad: float | None) -> tuple[tuple[float, float], tuple[float, float], float]:
    """(start, end, matplotlib arc3 curvature) of a path as `draw` draws it."""
    r = e.rad if rad is None else rad
    if e.kind in ("loading", "regression"):
        return (lay.nodes[e.src].x, lay.nodes[e.src].y), aim(lay, e), r
    a, b, _res = edge_ends(lay, e)
    return a, b, signed_rad(lay, e, a, b, r)


def label_at(lay: Layout, e: Edge, rad: float | None = None) -> tuple[float, float]:
    a, b, r = _ends(lay, e, rad)
    return _along(a, b, r, e.at if e.kind != "loading" else 0.5 if r else 0.62)


def _along(a: tuple[float, float], b: tuple[float, float], r: float, t: float) -> tuple[float, float]:
    """The point at fraction t of matplotlib's arc3 curve (control point = midpoint + r * (dy, -dx))."""
    cx, cy = (a[0] + b[0]) / 2 + r * (b[1] - a[1]), (a[1] + b[1]) / 2 - r * (b[0] - a[0])
    return ((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * cx + t * t * b[0],
            (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * cy + t * t * b[1])


def track(lay: Layout, e: Edge, rad: float | None = None) -> list[tuple[float, float]]:
    """Points along the drawn path."""
    a, b, r = _ends(lay, e, rad)
    return [_along(a, b, r, i / 80) for i in range(81)]


def _lines(lay: Layout) -> list[tuple[Edge | None, list[tuple[float, float]]]]:
    """Every drawn line: the paths (with their edge) and the arrows from the residual circles."""
    return [(k, track(lay, k)) for k in lay.edges] + [
        (None, [_along(n.residual, (n.x, n.y), 0.0, i / 80) for i in range(81)]) for n in lay.nodes.values() if n.residual]


def _crowded(lay: Layout, e: Edge, lines: list[tuple[Edge | None, list[tuple[float, float]]]]) -> int:
    """How many numbers of other paths stand within a line's height of this path's number, plus how many other lines
    run under it."""
    lx, ly = label_at(lay, e)
    hw, hh = LABEL_HALF
    return sum(1 for k in lay.edges if k is not e and abs(lx - label_at(lay, k)[0]) < 2 * hw
               and abs(ly - label_at(lay, k)[1]) < 4 * hh) + sum(
        1 for k, pts in lines if k is not e and any(abs(x - lx) < hw and abs(y - ly) < hh for x, y in pts))


def collisions(lay: Layout, e: Edge, rad: float | None = None) -> tuple[list[str], float]:
    """(nodes other than its ends and residual circles that the path or its label is drawn over; a penalty in units of
    curvature for the numbers it is drawn over: 1 per number under the label, 0.3 per number under the line)."""
    pts, (lx, ly) = track(lay, e, rad), label_at(lay, e, rad)
    on_residuals = edge_ends(lay, e)[2]
    hw, hh = LABEL_HALF
    out, numbers = [], 0.0
    for n in lay.nodes.values():
        end = n.name in (e.src, e.dst)
        w, h = n.w / 2, n.h / 2
        if not end or on_residuals:
            hit = ((lambda x, y: (x / (w + 0.03)) ** 2 + (y / (h + 0.03)) ** 2 < 1) if n.kind == "latent" else
                   (lambda x, y: abs(x) < w + 0.03 and abs(y) < h + 0.03))
            if any(hit(x - n.x, y - n.y) for x, y in pts):
                out.append(f"path over {n.name}")
        if abs(lx - n.x) < w + hw and abs(ly - n.y) < h + hh:
            out.append(f"label over {n.name}")
        if n.residual:
            rx, ry = n.residual
            if not (end and on_residuals) and any((x - rx) ** 2 + (y - ry) ** 2 < (RES_R + 0.03) ** 2 for x, y in pts):
                out.append(f"path over the residual of {n.name}")
            if abs(lx - rx) < RES_R + hw and abs(ly - ry) < RES_R + hh:
                out.append(f"label over the residual of {n.name}")
            vx, vy = residual_value_at(lay, n)
            if not (end and on_residuals) and any(abs(x - vx) < hw + 0.02 and abs(y - vy) < hh for x, y in pts):
                numbers += 0.3
            if abs(lx - vx) < 2 * hw and abs(ly - vy) < 2 * hh:
                numbers += 1
    for k in lay.edges:
        if k is not e:
            kx, ky = label_at(lay, k)
            if abs(lx - kx) < 2 * hw and abs(ly - ky) < 2 * hh:
                numbers += 1
            if any(abs(x - kx) < hw + 0.02 and abs(y - ky) < hh for x, y in pts):
                numbers += 0.3
    return out, numbers


def residual_value_at(lay: Layout, n: Node) -> tuple[float, float]:
    """Centre of the number printed beside a residual circle (as placed by `draw`)."""
    rx, ry = n.residual
    side = RES_R + 0.05 + LABEL_HALF[0]
    if n.role == "indicator":
        return rx, ry - RES_R - 0.05 - LABEL_HALF[1]
    return (rx - side if n.role == "indicator_left" or (n.role != "indicator_right" and rx < n.x) else rx + side), ry


def arc_mid(src: tuple[float, float], dst: tuple[float, float], rad: float) -> tuple[float, float]:
    """Midpoint of matplotlib's arc3 quadratic curve (control point = midpoint + rad * (dy, -dx))."""
    dx, dy = dst[0] - src[0], dst[1] - src[1]
    return (src[0] + dst[0]) / 2 + rad * dy / 2, (src[1] + dst[1]) / 2 - rad * dx / 2


def signed_rad(lay: Layout, e: Edge, src: tuple[float, float], dst: tuple[float, float],
               rad: float | None = None) -> float:
    """Arcs bulge away from the drawing: above a CFA factor row, below a CFA residual row, outward in SEM."""
    size = e.rad if rad is None else rad          # (negative: bulges to the other side, see _arc_curvature)
    rad = -size if src[0] < dst[0] else size
    if lay.kind == "cfa" and e.kind == "residual_cov":
        rad = -rad
    if abs(src[0] - dst[0]) < 1e-9:              # vertical pair (stacked indicators / column): bulge outward
        n = lay.nodes[e.src]
        xs = [k.x for k in lay.nodes.values()]
        centre = (min(xs) + max(xs)) / 2         # (not lay.width: it is only known after the arcs are placed)
        left = n.role == "indicator_left" or (n.role not in ("indicator_right",) and n.x < centre)
        rad = size if (src[1] > dst[1]) == left else -size
    return rad


def edge_ends(lay: Layout, e: Edge) -> tuple[tuple[float, float], tuple[float, float], bool]:
    a, b = lay.nodes[e.src], lay.nodes[e.dst]
    if e.kind == "residual_cov" and not e.on_boxes and a.residual and b.residual:
        return a.residual, b.residual, True
    return (a.x, a.y), (b.x, b.y), False


def _bounds(lay: Layout) -> None:
    xs, ys = [], []
    for e in lay.edges:
        if e.kind in ("covariance", "residual_cov") or (e.kind == "regression" and e.rad):
            pts, (mx, my) = track(lay, e), label_at(lay, e)
            xs += [mx - 0.5, mx + 0.5] + [x for x, _y in pts]
            ys += [my - 0.2, my + 0.2] + [y for _x, y in pts]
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
    """Fixed decimals for every label (a fixed 1 reads 1.00, like the estimates); no "-0.00"."""
    import math

    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
        return numfmt.MISSING
    t = f"{float(v):.{d}f}"
    return t[1:] if t.startswith("-") and float(t) == 0 else t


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
    from ..teaching_library.examples_sem import is_example_result

    if is_example_result(contract):
        head = "SYNTHETIC teaching data (not a validated measure) - " + head
    from ..analysis.sem.report import NOT_INTERPRETABLE, not_interpretable

    if not_interpretable(contract):          # v170/integ (review B P1-1)
        head = f"{NOT_INTERPRETABLE} (see the admissibility check; diagnosis only) - " + head
    if stale_reasons == (NOT_CHECKED,):
        head = "CURRENTNESS NOT CHECKED (no project) - " + head
    elif stale_reasons:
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

    lay = layout(contract, group, wrap=True)
    margin = 0.35
    W = max(lay.width + 2 * margin, 6.2)
    import textwrap

    head_lines = textwrap.wrap(caption(contract, group, standardized, stale_reasons=stale_reasons),
                               max(40, int((W - 2 * margin) / (0.0074 * (SMALL + 0.5) * 1.05))))
    head_h = (0.55 if title else 0.35) + 0.15 * (len(head_lines) - 1)
    legend_h = 0.75 + 0.3 * (_legend_rows(W, margin, standardized) - 1)
    foot = footer_lines(contract, standardized, W - 2 * margin)
    if any(e.on_boxes for e in lay.edges):
        foot = ["A double-headed arc between two indicators is the covariance of their residuals."] + foot
    footer_h = 0.14 * len(foot) + 0.12
    H = lay.height + 2 * margin + legend_h + head_h + footer_h
    fig = Figure(figsize=(W, H))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_axis_off()
    ox = (W - lay.width) / 2
    oy = margin + legend_h + footer_h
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
        ax.text(cx, cy + (0.09 if two else 0), n.text, ha="center", va="center",
                fontsize=FONT + (1 if n.kind == "latent" else 0), zorder=4, parse_math=False,
                fontweight="bold" if n.kind == "latent" else "normal")
        if two:                                  # exogenous factor: its variance inside the ellipse
            ax.text(cx, cy - 0.15 - n.text.count("\n") * LINE_H / 2, "var " + label(var, standardized), ha="center",
                    va="center", fontsize=SMALL, color=grey, zorder=4, parse_math=False)
        elif var is not None:                    # exogenous observed variable: its variance above the box
            ax.text(cx, cy + n.h / 2 + 0.06, "var " + label(var, standardized), ha="center", va="bottom",
                    fontsize=SMALL, color=grey, zorder=4, parse_math=False)
    box = dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.92)
    for e in lay.edges:
        a, b = patches[e.src], patches[e.dst]
        dashed = is_fixed(e.param)
        if e.kind in ("loading", "regression"):
            to = aim(lay, e)
            to = (to[0] + ox, to[1] + oy)
            arr = FancyArrowPatch(P[e.src], to, patchA=a, patchB=b, arrowstyle="-|>", mutation_scale=11,
                                  lw=1.0, color=ink, linestyle="--" if dashed else "-", zorder=2, shrinkA=1, shrinkB=1,
                                  connectionstyle=f"arc3,rad={e.rad}")
            ax.add_patch(arr)
            mx, my = label_at(lay, e)
            ax.text(mx + ox, my + oy, label(e.param, standardized), ha="center", va="center", fontsize=SMALL, bbox=box,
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
            mx, my = label_at(lay, e)
            ax.text(mx + ox, my + oy, label(e.param, standardized), ha="center", va="center", fontsize=SMALL, bbox=box,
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
        elif rx < P[name][0]:                     # disturbance on the left of its factor: label on the left
            ax.text(rx - RES_R - 0.05, ry, txt, ha="right", va="center", fontsize=SMALL, color=ink, parse_math=False)
        else:
            ax.text(rx + RES_R + 0.05, ry, txt, ha="left", va="center", fontsize=SMALL, color=ink, parse_math=False)
    # header and legend
    if title:
        ax.text(margin, H - 0.22, title, ha="left", va="top", fontsize=FONT + 1.5, fontweight="bold", parse_math=False)
    ax.text(margin, H - (0.48 if title else 0.22), "\n".join(head_lines), ha="left", va="top", fontsize=SMALL + 0.5,
            color=grey, parse_math=False, linespacing=1.25)
    _legend(ax, margin, legend_h, W, standardized, ink, grey, base=margin + footer_h)
    ax.text(margin, margin + footer_h - 0.06, "\n".join(foot), ha="left", va="top", fontsize=SMALL, color=grey,
            parse_math=False, linespacing=1.25)
    return fig


def _legend(ax, margin: float, legend_h: float, W: float, standardized: bool, ink: str, grey: str,
            base: float | None = None) -> None:
    """Legend rows above `base` (default: the margin); items wrap exactly as `_legend_rows` counts them."""
    from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch

    y0 = (margin if base is None else base) + legend_h - 0.2
    ax.plot([margin, W - margin], [y0 + 0.12, y0 + 0.12], color="#bbbbbb", lw=0.6)
    x = margin
    items = _legend_items(standardized)
    y = y0 - 0.18
    for kind, text in items:
        need = 0.62 + _text_w(text, SMALL)
        if x > margin and x + need > W - margin:          # wrap BEFORE an item that would not fit
            x = margin
            y -= 0.3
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
        x += need


def _legend_items(standardized: bool) -> list[tuple[str, str]]:
    return [("ellipse", "latent factor"), ("rect", "observed variable"),
            ("circle", "residual / disturbance (its variance)" if not standardized else
             "residual (unexplained proportion)"), ("arrow", "loading / regression"),
            ("dash", "fixed parameter (incl. fixed exogenous variances)"),
            ("double", "covariance" if not standardized else "correlation")]


def _legend_rows(W: float, margin: float, standardized: bool) -> int:
    x, rows = margin, 1
    for _k, text in _legend_items(standardized):
        need = 0.62 + _text_w(text, SMALL)
        if x > margin and x + need > W - margin:
            x, rows = margin, rows + 1
        x += need
    return rows


def footer_lines(contract: dict[str, Any], standardized: bool, width_in: float) -> list[str]:
    """The scale statement (and, for the synthetic worked example, the not-validated notice) wrapped to the figure
    width, so no line is cut off on a narrow figure."""
    import textwrap

    text = scale_text(standardized)
    from ..teaching_library.examples_sem import is_example_result

    chars = max(40, int(width_in / (0.0074 * SMALL * 1.05)))
    out = textwrap.wrap(text, chars)
    if is_example_result(contract):
        from ..teaching_library.datasets_sem import NOT_VALIDATED

        out += textwrap.wrap("SYNTHETIC worked-example data. " + NOT_VALIDATED, chars)
    return out


def render_result(result: Any, project: Any, fmt: str, **kw: Any) -> bytes:
    """`render` of a stored result with its currentness decided here (analysis.sem.report.status): a stale result,
    or one without a project to confirm it, is titled PREVIOUS RESULT / not checked. Use this, not `render`, in views."""
    from ..analysis.sem import report as RP

    c = RP.contract_of(result)
    if project is None:
        why: tuple[str, ...] = (NOT_CHECKED,)
    else:
        cur, reasons = RP.status(result, project)
        why = () if cur else tuple(reasons)
    return render(c, fmt, stale_reasons=why, **kw)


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
