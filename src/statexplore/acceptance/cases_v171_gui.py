"""X171, window part (v1.7.1, SX-ACC-1.7.1-1): Stop and the large path diagram, driven in a real main window (cases_b2._Win:
isolated profile, real pages, real AppState, the bundled R). Buttons are pressed with their own click() method; no input is
sent to the desktop. A dialog nobody expected or an exception in an application slot fails every check of the window.

Stop (R170E-P3-5): the phase in which Stop is pressed is reached by an event of the application's own code (request written to
R, data export entered, worker start waited for, worker thread finished), never by a pause. After each Stop the message is a
cancellation, no result was added, and the previous result is still the current one.
  X171.stop.queued              the fit waits behind another R job; that job is not disturbed
  X171.stop.starting_r          the first R process is starting
  X171.stop.preparing_data      the data are being written for R; R is not started again for the cancelled fit
  X171.stop.active_fit          a bootstrap fit is running in R: ends within 30 s, its R process is gone
  X171.stop.finished_not_shown  R has answered, the result is not handled yet
  X171.stop.invariance          an invariance sequence is running
  X171.stop.refit_identical     after all of them the same fit gives the identical numbers
  X171.stop.saved_project       the project saved then and opened again holds the completed results only, still current
Large diagram (R170G-7-LABELS): six factors with six items each, a real fit.
  X171.diagram.six_factor_view  model diagram: all 42 nodes, none overlapping, each can be scrolled into view, names at least
                                7 pixels high at the default view
  X171.diagram.controls         zoom in and out, fit, reset; a resize keeps the user's zoom
  X171.diagram.exports          SVG, PDF and PNG of the fitted model: every name present, all text inside the page and at
                                least 7.5 pt, blank page border, one page size (the page size itself is evidence only: OWN-171-13)
  X171.diagram.small_control    two factors with three items: the whole diagram is inside the view without scrolling
"""
from __future__ import annotations

import re
import struct
import threading
import time
from html import unescape

STOP_CHECKS = [
    ("X171.stop.queued", "Stop a fit that waits behind another R job; the other job completes"),
    ("X171.stop.starting_r", "Stop while the R process starts"),
    ("X171.stop.preparing_data", "Stop while the data are prepared; R is not started for the cancelled fit"),
    ("X171.stop.active_fit", "Stop a running bootstrap fit: prompt, R process ended, previous result current"),
    ("X171.stop.finished_not_shown", "Stop after R has answered and before the result is shown: nothing recorded"),
    ("X171.stop.invariance", "Stop a running invariance sequence: nothing recorded"),
    ("X171.stop.refit_identical", "the same fit after every Stop gives identical numbers"),
    ("X171.stop.saved_project", "saved and reopened: the completed results only, still current"),
]
DIAGRAM_CHECKS = [
    ("X171.diagram.six_factor_view", "six factors x six items: 42 legible, separate, reachable nodes at the default view"),
    ("X171.diagram.controls", "zoom, fit, reset and resize of the six-factor diagram"),
    ("X171.diagram.exports", "SVG, PDF and PNG of the fitted six-factor model: complete and unclipped"),
    ("X171.diagram.small_control", "a small model is still shown whole"),
]
_NAME = dict(STOP_CHECKS + DIAGRAM_CHECKS)
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
CANCELLED = "Cancelled by the user"
WAIT = 180.0
MIN_INK, MIN_PT = 7, 7.5
FACTORS, PER = 6, 6


def windows(ctx, S) -> None:
    from .cases_b2 import _with_window

    _with_window(ctx, "stop", STOP_CHECKS, lambda g, check: _stop(ctx, S, g, check))
    _with_window(ctx, "diagram", DIAGRAM_CHECKS, lambda g, check: _diagram(ctx, g, check))


def _until(g, cond, what: str, seconds: float = WAIT) -> None:
    end = time.monotonic() + seconds
    while not cond():
        if time.monotonic() > end:
            raise RuntimeError(f"not reached in {seconds:.0f} s: {what}")
        g.pump(0.02)


def _open(g, path):
    from ..core.importers import import_file
    from ..core.project import Project

    g.st.set_project(Project(import_file(path)))
    g.pump()
    return g.page("CFA / SEM")


# ==== Stop ==============================================================================================================
class _Phases:
    """Events raised by the application's own calls: `fit` a request with a lavaan script was written to R, `ready` the
    start-up answer is awaited, `export` the data export was entered (held until `go` when `hold` is set)."""

    def __init__(self):
        from ..analysis import session as SS
        from ..rbridge.worker import RWorker

        self.fit, self.ready, self.export, self.go = (threading.Event() for _ in range(4))
        self.hold = False
        flag = {"lavaan": False}
        self._undo = [(RWorker, "request", RWorker.request), (RWorker, "_await", RWorker._await), (SS, "export_data", SS.export_data)]
        request, wait, export = (o[2] for o in self._undo)

        def _request(w, cmd, args=None, *a, **k):
            flag["lavaan"] = "lavaan" in ((args or {}).get("script") or "")
            return request(w, cmd, args, *a, **k)

        def _wait(w, req_id, *a, **k):
            if req_id == "ready":
                self.ready.set()
            elif flag["lavaan"]:
                self.fit.set()
            return wait(w, req_id, *a, **k)

        def _export(*a, **k):
            self.export.set()
            if self.hold and not self.go.wait(WAIT):
                raise RuntimeError("the held export was not released")
            return export(*a, **k)
        RWorker.request, RWorker._await, SS.export_data = _request, _wait, _export

    def clear(self) -> None:
        for e in (self.fit, self.ready, self.export, self.go):
            e.clear()

    def restore(self) -> None:
        self.go.set()
        for owner, name, fn in self._undo:
            setattr(owner, name, fn)


def _stop(ctx, S, g, check) -> None:
    if not S.inputs_ok:
        raise RuntimeError("the regenerated input differs from its pin: nothing is compared")
    f = ctx.dir("data") / "stop.csv"
    f.write_bytes(S.cache["csv"])
    page = _open(g, f)
    st, ctl = g.st, page.ctl
    project = ctl.project
    if not ctl.edit_syntax(CFA):
        raise RuntimeError(f"the model was refused: {ctl.last_refusal}")
    P = _Phases()

    def idle(what):
        _until(g, lambda: not st._busy, what)

    def numbers(r):
        return [(p["lhs"], p["op"], p["rhs"], p["group"], p["est"], p["se"]) for p in r.values["sem"]["parameters"]]

    def press():
        b = page.btn["cancel"]
        on = b.isEnabled()
        b.click()
        return on

    def state(n, current=True):
        """What the page and the project show after a Stop, against `n` recorded results."""
        return {"message": CANCELLED in page.status.text(), "results": len(project.results), "current": ctl.status().current if current else None,
                "stop_disabled": not page.btn["cancel"].isEnabled()}

    def want(n, current=True, **kw):
        return {"message": True, "results": n, "current": True if current else None, "stop_disabled": True, **kw}
    try:
        # -- the first R process is starting (no result exists yet)
        P.clear()
        page.fit()
        _until(g, P.ready.is_set, "R starting")
        on = press()
        idle("Stop while R starts")
        w = st._worker
        check("X171.stop.starting_r", _NAME["X171.stop.starting_r"], want(0, False, button=True, r_left=False),
              {**state(0, False), "button": on, "r_left": bool(w is not None and w.alive)}, kind="app+R", evidence=page.status.text())
        page.fit()
        idle("the reference fit")
        if not project.results or project.results[-1].values["sem"]["state"] != "fitted":
            raise RuntimeError(f"the reference fit did not complete: {page.status.text()}")
        ref, n = numbers(project.results[-1]), len(project.results)

        # -- queued behind another job of the application
        release, other = threading.Event(), []
        st.run_r(lambda ses: release.wait(WAIT), other.append, lambda m: other.append(m))
        P.clear()
        page.fit()
        g.pump(0.2)
        on = press()
        g.pump(0.2)
        started = P.fit.is_set() or P.export.is_set()
        release.set()
        idle("Stop of a queued fit")
        check("X171.stop.queued", _NAME["X171.stop.queued"], want(n, button=True, fit_started=False, other_job=[True]),
              {**state(n), "button": on, "fit_started": started or P.fit.is_set(), "other_job": other}, kind="app+R", evidence=page.status.text())

        # -- the data are being prepared
        st._session.invalidate()
        st._session._data_signature = None
        P.clear()
        P.hold = True
        page.fit()
        _until(g, P.export.is_set, "the data export")
        on = press()
        P.go.set()
        idle("Stop while the data are prepared")
        P.hold = False
        check("X171.stop.preparing_data", _NAME["X171.stop.preparing_data"], want(n, button=True, fit_sent=False),
              {**state(n), "button": on, "fit_sent": P.fit.is_set()}, kind="app+R", evidence=page.status.text())
        page.fit()
        idle("a fit after that Stop")
        n = len(project.results)
        same = [numbers(project.results[-1]) == ref]

        # -- a running fit: the bootstrap refits the model 20,000 times
        before = ctl.model
        if not ctl.apply_options("test", bootstrap=20000, seed=171):
            raise RuntimeError(f"bootstrap refused: {ctl.last_refusal}")
        P.clear()
        proc = st._worker._proc
        page.fit()
        _until(g, P.fit.is_set, "the bootstrap fit in R")
        on, t0 = press(), time.monotonic()
        idle("Stop of a running fit")
        took = time.monotonic() - t0
        text = page.status.text()                      # read before the model without the bootstrap is put back
        ctl.apply(before, "test")
        g.pump()
        got = {**state(n), "message": CANCELLED in text}
        check("X171.stop.active_fit", _NAME["X171.stop.active_fit"], want(n, button=True, prompt=True, r_left=False),
              {**got, "button": on, "prompt": took < 30, "r_left": proc.poll() is None}, kind="app+R", evidence=f"{took:.1f} s after Stop; {text}")
        page.fit()
        idle("a fit after that Stop")
        same.append(numbers(project.results[-1]) == ref)
        n = len(project.results)

        # -- R has answered; the window has not handled it (the worker thread is waited for without processing events)
        page.fit()
        done = st._r_pool.waitForDone(int(WAIT * 1000))
        on = press()
        idle("Stop after the answer")
        check("X171.stop.finished_not_shown", _NAME["X171.stop.finished_not_shown"], want(n, button=True, r_finished=True),
              {**state(n), "button": on, "r_finished": bool(done)}, kind="app+R", evidence=page.status.text())

        # -- an invariance sequence
        from ..analysis.sem import SemOptions, parse
        from ..analysis.sem.invariance import InvarianceSpec

        got, failed = [], []
        ctl.analysis_finished.connect(lambda _k, r: got.append(r))
        ctl.analysis_failed.connect(lambda _k, m: failed.append(m))
        if not ctl.apply(parse(CFA, SemOptions(group="group")), "test"):
            raise RuntimeError(f"the grouped model was refused: {ctl.last_refusal}")
        P.clear()
        ctl.run_invariance(InvarianceSpec(family="measurement", steps=("configural", "metric", "scalar")))
        _until(g, P.fit.is_set, "the invariance sequence in R")
        on = press()
        idle("Stop of the invariance sequence")
        check("X171.stop.invariance", _NAME["X171.stop.invariance"], {"button": True, "finished": 0, "cancelled": [True], "results": n},
              {"button": on, "finished": len(got), "cancelled": [m.startswith(CANCELLED) for m in failed], "results": len(project.results)},
              kind="app+R", evidence=str(failed))
        ctl.apply(before, "test")
        page.fit()
        idle("the last fit")
        same.append(numbers(project.results[-1]) == ref)
        n = len(project.results)
        check("X171.stop.refit_identical", _NAME["X171.stop.refit_identical"], [True] * 3, same, kind="app+R",
              evidence=f"{len(ref)} parameters, estimates and standard errors compared without a tolerance")

        # -- saved and opened again
        from ..core.project import Project

        path = ctx.dir("project") / "after_stop.sxp"
        project.save(path)
        again = Project.open(path)
        kept = [numbers(r) for r in again.results]
        st.dirty = False
        st.set_project(again)
        g.pump()
        check("X171.stop.saved_project", _NAME["X171.stop.saved_project"], {"results": n, "numbers": True, "current": True},
              {"results": len(kept), "numbers": all(k == ref for k in kept), "current": page.ctl.status().current}, kind="app+R")
    finally:
        P.restore()


# ==== the large diagram =================================================================================================
def _syntax(nf: int, ni: int) -> str:
    out = [f"F{f} =~ " + " + ".join(f"x{f}{i}" for i in range(1, ni + 1)) for f in range(1, nf + 1)]
    return "\n".join(out) + "\n"


def _ink(view, node) -> int:
    """Height in pixels of the text drawn inside the node (first to last row with dark pixels) in a grabbed image."""
    from PySide6.QtCore import QRectF

    img = view.viewport().grab().toImage()
    k = img.width() / view.viewport().width()
    mx, my = (14, 6) if node.kind == "latent" else (5, 5)
    r = view.mapFromScene(node.mapRectToScene(QRectF(-node.w / 2 + mx, -node.h / 2 + my, node.w - 2 * mx, node.h - 2 * my))).boundingRect()
    x0, x1 = max(0, int(r.left() * k)), min(img.width(), int(r.right() * k) + 1)
    rows = [y for y in range(max(0, int(r.top() * k)), min(img.height(), int(r.bottom() * k) + 1))
            if any(img.pixelColor(x, y).lightness() < 160 for x in range(x0, x1))]
    return round((rows[-1] - rows[0] + 1) / k) if rows else 0


def _scale(v) -> float:
    return v.transform().m11()


def _diagram(ctx, g, check) -> None:
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(171)
    common = rng.normal(size=(400, 1))
    f = 0.5 * common + rng.normal(size=(400, FACTORS))
    path = ctx.dir("data") / "six.csv"
    pd.DataFrame({f"x{a}{b}": np.round(f[:, a - 1] + rng.normal(size=400), 4) for a in range(1, FACTORS + 1)
                  for b in range(1, PER + 1)}).to_csv(path, index=False)
    page = _open(g, path)
    d = page.diagram
    v = d.view

    page.left.setCurrentWidget(d)
    # -- the small control first (its default view must not depend on an earlier large one)
    if not page.ctl.edit_syntax(_syntax(2, 3)):
        raise RuntimeError(f"the small model was refused: {page.ctl.last_refusal}")
    g.pump(0.3)
    inside = v.viewport().rect().contains(v.mapFromScene(d.scene.itemsBoundingRect()).boundingRect())
    low = min(_ink(v, n) for n in d.nodes.values())
    check("X171.diagram.small_control", _NAME["X171.diagram.small_control"], {"nodes": 8, "inside": True, "legible": True},
          {"nodes": len(d.nodes), "inside": inside, "legible": low >= MIN_INK}, evidence=f"smallest name {low} px, scale {_scale(v):.2f}, view {v.viewport().width()} x {v.viewport().height()} px")

    if not page.ctl.edit_syntax(_syntax(FACTORS, PER)):
        raise RuntimeError(f"the large model was refused: {page.ctl.last_refusal}")
    g.pump(0.3)
    ns = list(d.nodes.values())
    overlap = [(a.name, b.name) for i, a in enumerate(ns) for b in ns[i + 1:]
               if abs(a.x() - b.x()) < (a.w + b.w) / 2 and abs(a.y() - b.y()) < (a.h + b.h) / 2]
    unreachable, small, s0 = [], {}, _scale(v)
    for n in ns:
        v.ensureVisible(n, 5, 5)
        g.pump(0.02)
        if not v.mapToScene(v.viewport().rect()).boundingRect().contains(n.sceneBoundingRect()):
            unreachable.append(n.name)
        h = _ink(v, n)
        if h < MIN_INK:
            small[n.name] = h
    check("X171.diagram.six_factor_view", _NAME["X171.diagram.six_factor_view"],
          {"nodes": FACTORS * (PER + 1), "overlap": [], "unreachable": [], "too_small": {}},
          {"nodes": len(ns), "overlap": overlap, "unreachable": unreachable, "too_small": small}, evidence=f"scale {s0:.2f}")

    _fitted_exports(ctx, g, page, check)

    # -- controls
    page.left.setCurrentWidget(d)
    g.pump(0.2)
    got = {}
    d.buttons["reset"].click()
    s0 = _scale(v)
    d.buttons["zin"].click()
    got["in"] = _scale(v) > s0 * 1.05
    s1 = _scale(v)
    g.w.resize(1400, 800)
    g.pump(0.3)
    got["resize_keeps_zoom"] = abs(_scale(v) - s1) < 1e-9
    d.buttons["zout"].click()
    d.buttons["zout"].click()
    got["out"] = _scale(v) < s0
    d.buttons["fit"].click()
    g.pump(0.1)
    got["fit_shows_all"] = v.viewport().rect().adjusted(-1, -1, 1, 1).contains(v.mapFromScene(d.scene.itemsBoundingRect()).boundingRect())
    g.w.resize(1536, 864)
    g.pump(0.3)
    d.buttons["reset"].click()
    got["reset"] = abs(_scale(v) - s0) < 1e-6
    check("X171.diagram.controls", _NAME["X171.diagram.controls"],
          dict.fromkeys(("in", "resize_keeps_zoom", "out", "fit_shows_all", "reset"), True), got, evidence=f"default scale {s0:.2f}")


def _fitted_exports(ctx, g, page, check) -> None:
    from PySide6.QtGui import QImage

    from ..viz.sem_diagram import render_result

    page.fit()
    _until(g, lambda: not g.st._busy, "the six-factor fit", 600)
    project = page.ctl.project
    r = project.results[-1] if project.results else None
    if r is None or r.values["sem"]["state"] != "fitted":
        raise RuntimeError(f"the six-factor fit did not complete: {page.status.text()}")
    out = {fmt: render_result(r, project, fmt) for fmt in ("svg", "pdf", "png")}
    for fmt, data in out.items():
        (ctx.dir("exports") / f"six_factors.{fmt}").write_bytes(data)
    svg = out["svg"].decode("utf-8")
    x0, y0, w, h = map(float, re.search(r'viewBox="([^"]+)"', svg).group(1).split())
    names, outside, low = set(), [], 99.0
    for attrs, body in re.findall(r"<text ([^>]*)>([^<]*)</text>", svg):
        body = unescape(body).strip()
        if not body:
            continue
        names.add(body)
        size, left, right, top, bottom = _extent(attrs, body)
        low = min(low, size)
        if left < x0 - 0.5 or right > x0 + w + 0.5 or top < y0 - 0.5 or bottom > y0 + h + 0.5:
            outside.append(body)
    want = {f"F{a}" for a in range(1, FACTORS + 1)} | {f"x{a}{b}" for a in range(1, FACTORS + 1) for b in range(1, PER + 1)}
    box = re.search(rb"/MediaBox\s*\[\s*([\d. ]+)\]", out["pdf"]).group(1).split()
    pw, ph = struct.unpack(">II", out["png"][16:24])
    img = QImage.fromData(out["png"])
    border = [(x, y) for x in range(0, img.width(), 3) for y in (0, img.height() - 1)] + \
        [(x, y) for y in range(0, img.height(), 3) for x in (0, img.width() - 1)]
    check("X171.diagram.exports", _NAME["X171.diagram.exports"],
          {"missing_names": [], "outside_page": [], "readable_size": True, "png_opens": True, "blank_border": True, "one_page_size": True},
          {"missing_names": sorted(want - names), "outside_page": outside, "readable_size": low >= MIN_PT, "png_opens": not img.isNull(),
           "blank_border": not img.isNull() and all(img.pixelColor(x, y).lightness() > 245 for x, y in border),
           "one_page_size": abs(float(box[2]) - w) < 1 and abs(float(box[3]) - h) < 1 and abs(pw / ph - w / h) < 0.01},
          kind="app+R", evidence=f"page {w / 72:.1f} x {h / 72:.1f} in, PNG {pw} x {ph} px, smallest text {low} pt")


def _extent(attrs: str, body: str) -> tuple:
    """(size, left, right, top, bottom) of a text element of matplotlib's SVG, from the glyph outlines of the same font."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    size = float(re.search(r"(?:font-size|font): (?:bold )?([\d.]+)px", attrs).group(1))
    m = re.search(r"translate\(([-\d.]+) ([-\d.]+)\)", attrs)
    x, y = (float(m.group(1)), float(m.group(2))) if m else tuple(
        float(re.search(rf' {k}="([-\d.]+)"', " " + attrs).group(1)) for k in "xy")
    e = TextPath((0, 0), body, size=size, prop=FontProperties(weight="bold" if "bold" in attrs else "normal"), usetex=False).get_extents()
    left = x - (e.x1 / 2 if "middle" in attrs else e.x1 if "text-anchor: end" in attrs else 0)
    return size, left + e.x0, left + e.x1, y - e.y1, y - e.y0
