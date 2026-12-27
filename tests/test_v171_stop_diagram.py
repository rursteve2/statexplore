"""v1.7.1 workstream stop (V171-04, R170G-7-LABELS): the 6 factor x 6 item model is legible in the model diagram and in
the results' Diagram tab, can be zoomed / fitted / reset / resized, and its SVG, PDF and PNG exports clip and overprint
nothing at their nominal size. A small control model keeps its look.

Everything is measured: label heights in rendered pixels (ink rows of a grabbed image), item boxes against the scene and
the page, text extents against the figure and the SVG viewBox. Synthetic data and stand-in results: no R.
"""
from __future__ import annotations

import os
import re
import struct
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("pytestqt")

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase, QFontMetricsF, QImage, QPixmap, QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from statexplore.analysis.sem import parse  # noqa: E402
from statexplore.analysis.sem.binding import data_identity  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status  # noqa: E402

import matplotlib  # noqa: E402
from matplotlib import get_data_path  # noqa: E402

DEJAVU = Path(get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
WINDOWS_UI = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"      # what users see
UI_FONTS = [DEJAVU] + ([WINDOWS_UI] if WINDOWS_UI.is_file() else [])
BOTH_FONTS = pytest.mark.parametrize("page", UI_FONTS, indirect=True, ids=lambda f: f.stem)
MIN_INK = 7                  # px: the smallest accepted rendered height (first to last ink row) of a node name
LONG = "How satisfied are you with the way the service handled your request, aspect {f}.{i}"
SMALL_MODEL = "F1 =~ x11 + x12 + x13\nF2 =~ x21 + x22 + x23\nF1 ~~ F2\n"


def syntax(nf=6, ni=6, sem=False):
    out = [f"F{f} =~ " + " + ".join(f"x{f}{i}" for i in range(1, ni + 1)) for f in range(1, nf + 1)]
    if sem:
        out += [f"F{f + 1} ~ F{f}" for f in range(1, nf)]
    else:
        out += [f"F{a} ~~ F{b}" for a in range(1, nf + 1) for b in range(a + 1, nf + 1)]
    return "\n".join(out) + "\n"


def contract(nf=6, ni=6, sem=False, long=False, structure=None):
    """A stored fitted contract of that model (made-up estimates: only the drawing is under test). `structure`: the
    structural part instead of the default one."""
    text = syntax(nf, ni, sem) if structure is None else "\n".join(
        [ln for ln in syntax(nf, ni).splitlines() if "=~" in ln] + [structure]) + "\n"
    model, kind, disp, params = parse(text), {}, {}, []
    for p in model.params:
        fixed = p.op == "=~" and p.rhs.endswith("1")
        params.append({"lhs": p.lhs, "op": p.op, "rhs": p.rhs, "est": 1.0 if fixed else -0.87, "group": 1,
                       "se": 0.0 if fixed else 0.05, "std_all": 0.71, "free": 0 if fixed else 1})
        for n in (p.lhs, p.rhs):
            kind[n] = "latent" if n[0] in "FG" else "observed"
            if n[0] == "x":
                disp[n] = LONG.format(f=n[1], i=n[2]) if long else n
    for n in kind:
        params.append({"lhs": n, "op": "~~", "rhs": n, "est": 0.51, "se": 0.04, "std_all": 0.5, "free": 1, "group": 1})
    return {"schema": "sx-sem-result/1", "state": "fitted", "parameters": params, "model": model.to_dict(),
            "model_hash": model.model_hash(), "binding": {"names": {"kind": kind, "display": disp}},
            "sample": {"analysis_n": 200, "nobs": [200]}, "options": model.options.to_dict(), "blocks": {}}


@pytest.fixture
def page(qtbot, tmp_path, monkeypatch, request):
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.state import AppState

    # the offscreen platform has no fonts (every glyph is a hollow box): measure with real ones, loaded from files
    from statexplore.gui.sem import diagram as DG

    file = getattr(request, "param", DEJAVU)
    family = QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(file)))[0]
    assert family == {"DejaVuSans": "DejaVu Sans", "segoeui": "Segoe UI"}[file.stem]
    default, make = QApplication.font(), DG._font

    def real(*a, **k):
        f = make(*a, **k)
        f.setFamily(family)
        return f
    monkeypatch.setattr(DG, "_font", real)
    QApplication.setFont(QFont(family, default.pointSize() if default.pointSize() > 0 else 9))
    rng = np.random.default_rng(171)
    f = rng.normal(size=(200, 6))
    pd.DataFrame({f"x{a}{b}": np.round(f[:, a - 1] + rng.normal(size=200), 4) for a in range(1, 7)
                  for b in range(1, 7)}).to_csv(tmp_path / "six.csv", index=False)
    st = AppState()
    st.set_project(Project(import_file(tmp_path / "six.csv")))
    p = SemPage(st)
    p.resize(1500, 950)
    p.show()
    yield p
    st.dirty = False
    p.close()
    st.cleanup()
    QApplication.setFont(default)


def scale(view):
    return view.transform().m11()


def ink_height(img: QImage, box) -> int:
    """Rows of `box` between the first and the last (anti-aliased) ink pixel: the rendered height of the text in it."""
    rows = [y for y in range(max(0, box.top()), min(img.height(), box.bottom() + 1))
            if any(img.pixelColor(x, y).lightness() < 160
                   for x in range(max(0, box.left()), min(img.width(), box.right() + 1)))]
    return rows[-1] - rows[0] + 1 if rows else 0


def node_ink(view, node) -> int:
    img = view.viewport().grab().toImage()
    k = img.width() / view.viewport().width()
    r = node.mapRectToScene(QRectF(-node.w / 2 + 14, -node.h / 2 + 6, node.w - 28, node.h - 12)
                            if node.kind == "latent" else
                            QRectF(-node.w / 2 + 5, -node.h / 2 + 5, node.w - 10, node.h - 10))
    r = view.mapFromScene(r).boundingRect()
    return ink_height(img, QRectF(r.x() * k, r.y() * k, r.width() * k, r.height() * k).toRect())


def boxes_overlap(nodes):
    ns = list(nodes)
    return [(a.name, b.name) for i, a in enumerate(ns) for b in ns[i + 1:]
            if abs(a.x() - b.x()) < (a.w + b.w) / 2 and abs(a.y() - b.y()) < (a.h + b.h) / 2]


# ---- the model diagram -------------------------------------------------------------------------------------------------

@BOTH_FONTS
@pytest.mark.parametrize("sem", [False, True])
def test_VIEW_6x6_every_label_is_legible_and_reachable_in_the_default_view(page, qtbot, sem):
    assert page.ctl.edit_syntax(syntax(sem=sem))
    d = page.diagram
    v = d.view
    assert len(d.nodes) == 42 and not boxes_overlap(d.nodes.values())
    assert v.sceneRect().contains(d.scene.itemsBoundingRect())
    small = {}
    for n in d.nodes.values():
        v.ensureVisible(n, 5, 5)                                         # what scrolling does
        vis = v.mapToScene(v.viewport().rect()).boundingRect()
        assert vis.contains(n.sceneBoundingRect()), f"{n.name} cannot be scrolled into view"
        h = node_ink(v, n)
        if h < MIN_INK:
            small[n.name] = h
    assert small == {}, f"illegible names (ink height in px) at the default view, scale {scale(v):.2f}"
    from statexplore.gui.sem import diagram as DG

    assert QFontMetricsF(DG._font(8)).height() * scale(v) >= 9           # the residual text, the smallest of the diagram


def test_VIEW_zoom_fit_reset_and_resize(page, qtbot):
    assert page.ctl.edit_syntax(syntax())
    d = page.diagram
    v = d.view
    s0 = scale(v)
    d.buttons["zin"].click()
    assert scale(v) == pytest.approx(1.2 * s0)
    d.buttons["zout"].click()
    d.buttons["zout"].click()
    assert scale(v) == pytest.approx(s0 / 1.2)
    page.resize(1300, 800)
    qtbot.wait(20)
    assert scale(v) == pytest.approx(s0 / 1.2), "a resize must not undo the user's zoom"
    d.buttons["fit"].click()                                             # the overview: everything inside the viewport
    qtbot.wait(20)                                                       # (Qt hides the scroll bars in the next event)
    seen = v.mapFromScene(d.scene.itemsBoundingRect()).boundingRect()
    assert v.viewport().rect().adjusted(-1, -1, 1, 1).contains(seen) and scale(v) < s0
    page.resize(1500, 950)
    qtbot.wait(20)
    assert v.viewport().rect().adjusted(-1, -1, 1, 1).contains(
        v.mapFromScene(d.scene.itemsBoundingRect()).boundingRect()), "fit follows a resize"
    d.buttons["reset"].click()
    assert scale(v) == pytest.approx(s0)
    top_left = v.mapToScene(QPoint(0, 0))
    b = d.scene.itemsBoundingRect()
    assert top_left.x() <= b.left() and top_left.y() <= b.top(), "the default view starts at the top left"
    page.resize(1700, 1000)
    qtbot.wait(20)
    assert scale(v) >= s0 * 0.999                                        # still readable after a resize
    for _ in range(60):
        d.buttons["zin"].click()
    top = scale(v)
    for _ in range(120):
        d.buttons["zout"].click()
    assert 2 <= top <= 5 and 0 < scale(v) and v.transform().isInvertible()


def test_VIEW_ctrl_wheel_zooms_and_the_plain_wheel_scrolls(page, qtbot):
    assert page.ctl.edit_syntax(syntax())
    v = page.diagram.view
    s0, y0 = scale(v), v.verticalScrollBar().value()

    def wheel(dy, mod):
        p = QPointF(v.viewport().rect().center())
        v.wheelEvent(QWheelEvent(p, v.viewport().mapToGlobal(p), QPoint(), QPoint(0, dy), Qt.NoButton, mod,
                                 Qt.NoScrollPhase, False))
    wheel(-120, Qt.NoModifier)
    assert scale(v) == s0 and v.verticalScrollBar().value() > y0
    wheel(120, Qt.ControlModifier)
    assert scale(v) == pytest.approx(1.2 * s0)
    wheel(-120, Qt.ControlModifier)
    assert scale(v) == pytest.approx(s0)


@BOTH_FONTS
def test_VIEW_small_control_model_is_still_fitted_whole(page, qtbot):
    """The control: 2 factors x 3 items. As in v1.7.0 the whole diagram is fitted to the view, never smaller."""
    assert page.ctl.edit_syntax(SMALL_MODEL)
    d = page.diagram
    v = d.view
    s = scale(v)
    assert v.viewport().rect().contains(v.mapFromScene(d.scene.itemsBoundingRect()).boundingRect())
    assert all(node_ink(v, n) >= MIN_INK for n in d.nodes.values())
    v.fitInView(d.scene.itemsBoundingRect().adjusted(-30, -30, 30, 30), Qt.KeepAspectRatio)      # v1.7.0
    assert s >= scale(v)


MODELS = [(1, 3), (2, 3), (2, 6), (3, 3), (4, 4), (6, 6)]
SEGOE = pytest.mark.parametrize("page", UI_FONTS[-1:], indirect=True, ids=lambda f: f.stem)      # as users see it


@SEGOE
@pytest.mark.parametrize("model", MODELS, ids=lambda m: f"{m[0]}x{m[1]}")
def test_VIEW_opens_whole_when_legible_at_any_pane_size(page, qtbot, model):
    """REC-S1. Pane widths 400 to 1200 px at three heights: the whole model is shown whenever its names are then at
    least 7 px high, else the view stays at the smallest legible scale and scrolls. The scale never jumps."""
    from statexplore.gui.sem import diagram as DG

    assert page.ctl.edit_syntax(syntax(*model))
    d = DG.SemDiagram(page.ctl)
    qtbot.addWidget(d)
    d.rebuild()
    d.show()
    v, low = d.view, DG.MIN_SCALE
    seen = {True: 0, False: 0}
    for height in (480, 620, 860):
        last = None
        for width in range(400, 1201, 50):
            d.resize(width, height)
            qtbot.wait(1)
            d.buttons["reset"].click()
            opened = scale(v)
            box, port = d.scene.itemsBoundingRect(), v.maximumViewportSize()
            fits = min(port.width() / box.width(), port.height() / box.height())       # without any margin
            whole = v.viewport().rect().contains(v.mapFromScene(box).boundingRect())
            bars = sum(b.maximum() - b.minimum() for b in (v.horizontalScrollBar(), v.verticalScrollBar()))
            assert opened >= low - 1e-9, (width, height, opened)
            if fits >= low * 1.06:                                       # (the margin around the drawing is below 6 %)
                assert whole and bars == 0, (width, height, opened, fits)
            elif fits < low:
                assert opened == pytest.approx(low) and bars > 0, (width, height, opened, fits)
            seen[whole] += 1
            if last is not None and last[1] == port.height():            # (the button rows may wrap: another height)
                assert opened == pytest.approx(last[0], rel=0.17), "the scale jumped"      # 50 px of 400: at most 13 %
            last = (opened, port.height())
            n = d.nodes["x11"]
            v.ensureVisible(n, 5, 5)
            if width in (400, 800, 1200):
                assert node_ink(v, n) >= MIN_INK, (width, height, opened)
    if model in ((1, 3), (2, 3)):
        assert seen[True] >= 34, seen                                    # at least at the two larger heights
    if model == (6, 6):
        assert seen[True] == 0
    # a resize in the default mode gives the same view as opening at that size; the user's own zoom is kept
    d.resize(700, 700)
    qtbot.wait(1)
    a = scale(v)
    d.view.default_view()
    assert scale(v) == a
    d.buttons["zin"].click()
    z = scale(v)
    for width in (400, 900, 1200):
        d.resize(width, 700)
        qtbot.wait(1)
        assert scale(v) == z


@SEGOE
@pytest.mark.parametrize("size", [(1366, 768), (1440, 900), (1536, 864), (1600, 900), (1920, 1080)],
                         ids=lambda s: f"{s[0]}x{s[1]}")
def test_VIEW_small_control_is_whole_in_the_real_main_window(page, qtbot, size):
    """REC-S1: at ordinary window sizes the 1 x 3 and 2 x 3 models open whole with legible names."""
    from statexplore.gui.main_window import SECTIONS, MainWindow

    w = MainWindow()
    try:
        w.state.set_project(page.ctl.project)
        w.sidebar.setCurrentRow(SECTIONS.index("CFA / SEM"))
        w.resize(*size)
        w.show()
        qtbot.waitExposed(w)
        qtbot.wait(20)
        p = w.pages["CFA / SEM"]
        for nf in (2, 1):
            assert p.ctl.edit_syntax(syntax(nf, 3))
            qtbot.wait(20)
            v = p.diagram.view
            at = (v.viewport().width(), v.viewport().height(), round(scale(v), 2))
            assert w.width() == size[0] and v.viewport().rect().contains(
                v.mapFromScene(p.diagram.scene.itemsBoundingRect()).boundingRect()), at
            assert min(node_ink(v, n) for n in p.diagram.nodes.values()) >= MIN_INK, at
    finally:
        qtbot.waitUntil(lambda: w.state._busy == 0, timeout=60000)
        w.state.dirty = False
        w.close()


@BOTH_FONTS
@pytest.mark.parametrize("name", [LONG, "Extraordinarilylongunbrokenvariablename_with_suffix_{f}_{i}", "Short {i}"])
def test_VIEW_long_display_names_stay_inside_their_box_and_distinct(page, qtbot, name):
    from statexplore.gui.sem import diagram as DG

    ds = page.ctl.dataset
    for f in (1, 2):
        for i in (1, 2, 3):
            ds.set_variable_field(f"x{f}{i}", "display_name", name.format(f=f, i=i) if "{f}" in name
                                  else name.format(i=i) + f"{f}")
    page.state.notify_metadata_changed()
    assert page.ctl.edit_syntax(SMALL_MODEL)
    nodes = [n for n in page.diagram.nodes.values() if n.kind == "observed"]
    shown = []
    for n in nodes:
        font, box = DG._font(10), n.label_rect()
        t = DG.fit_label(n.text, font, box.width(), box.height())
        r = QFontMetricsF(font).boundingRect(QRectF(0, 0, box.width(), 1e4), Qt.AlignCenter | Qt.TextWordWrap, t)
        assert r.width() <= box.width() + 0.5 and r.height() <= box.height() + 0.5, (t, r)
        assert n.text in n.toolTip()
        shown.append(t)
    assert len(set(shown)) == len(shown), shown
    if name.startswith("Short"):
        assert shown == [n.text for n in nodes]                          # a name that fits is not changed


# ---- the results' Diagram tab ------------------------------------------------------------------------------------------

def _tab(page, width, **kw):
    from statexplore.gui.sem.report_panel import ReportTabs

    c = contract(**kw)
    c["data_identity"] = data_identity(page.ctl.dataset)
    r = AnalysisResult(kind="sem", title="stand-in", engine=EngineInfo("R", "stand-in"), script="",
                       inputs={"analysis": "sem"}, status=Status.OK)
    r.values["sem"] = c
    page.ctl.project.results.append(r)
    t = ReportTabs(page.ctl)
    t.resize(width, 600)
    t.show()
    t.show_result(r)
    return t


def test_TAB_6x6_labels_are_legible_and_scroll(page, qtbot):
    from statexplore.viz import sem_diagram as D

    t = _tab(page, 560)
    try:
        qtbot.wait(20)
        v = t.diagram_view
        s = scale(v)
        c = t.result.values["sem"]
        lay = D.layout(c)
        W, H = (x / D.PNG_DPI for x in struct.unpack(">II", t.png[16:24]))
        img_h, ox, oy = H * D.PNG_DPI, (W - lay.width) / 2, None
        # the bottom of the drawing holds margin + legend + footer: find the vertical offset from the first box
        pm = QImage.fromData(t.png)
        assert (pm.width(), pm.height()) == (round(W * D.PNG_DPI), round(H * D.PNG_DPI))
        base = 0.35 + 0.75 + 0.3 * (D._legend_rows(W, 0.35, False) - 1) + 0.14 * len(
            D.footer_lines(c, False, W - 0.7)) + 0.12
        oy = base
        heights = {}
        for name in ("x11", "x36", "x66"):
            n = lay.nodes[name]
            box = QRectF((n.x + ox - n.w / 2 + 0.05) * D.PNG_DPI, img_h - (n.y + oy + n.h / 2 - 0.05) * D.PNG_DPI,
                         (n.w - 0.1) * D.PNG_DPI, (n.h - 0.1) * D.PNG_DPI)
            v.ensureVisible(box, 5, 5)
            grab = v.viewport().grab().toImage()
            heights[name] = ink_height(grab, v.mapFromScene(box).boundingRect())
        assert min(heights.values()) >= MIN_INK, f"{heights} px at scale {s:.2f}"
        assert v.horizontalScrollBar().maximum() > 0
        v.default_view()                                                 # opens on the factors, not on empty arcs
        vis = v.mapToScene(v.viewport().rect()).boundingRect()
        f1 = lay.nodes["F1"]
        assert vis.contains(QPointF((f1.x + ox) * D.PNG_DPI, img_h - (f1.y + oy) * D.PNG_DPI))
        seen = []
        for k, action in ((k, a) for k, _t, a, _tip in v.actions_spec()):
            action()
            seen.append((k, round(scale(v) / s, 3)))
        assert seen[0] == ("zin", 1.2) and seen[1] == ("zout", 1.0) and seen[2][1] < 1 and seen[3] == ("reset", 1.0)
    finally:
        t.close()


def test_TAB_small_control_model_looks_unchanged(page, qtbot):
    """The control at a tab width where v1.7.0 was readable: the same drawing at the same size (v1.7.0: the PNG scaled
    to the tab width - 40 px)."""
    t = _tab(page, 900, nf=2, ni=3)
    try:
        qtbot.wait(20)
        v = t.diagram_view
        old = QPixmap()
        old.loadFromData(t.png, "PNG")
        w_old = min(900 - 40, old.width())
        assert scale(v) * old.width() == pytest.approx(w_old, rel=0.03)
        a = v.viewport().grab().toImage()
        b = old.scaledToWidth(round(scale(v) * old.width()), Qt.SmoothTransformation).toImage()
        diff = [abs(a.pixelColor(x, y).lightness() - b.pixelColor(x, y).lightness())
                for y in range(0, min(a.height(), b.height()), 3) for x in range(0, min(a.width(), b.width()) - 2, 3)]
        assert float(np.mean(diff)) < 4, float(np.mean(diff))            # of 255: resampling differences only
        assert v.horizontalScrollBar().maximum() == 0
    finally:
        t.close()


@pytest.mark.parametrize("model", MODELS, ids=lambda m: f"{m[0]}x{m[1]}")
def test_TAB_opens_whole_when_legible_at_any_width(page, qtbot, model):
    """REC-S1 in the results tab: widths 400 to 1200 px. The page is shown over its whole width whenever its scale keeps
    the names and numbers at least 7 px high, else at that smallest scale with scrolling; no jump, own zoom kept."""
    from statexplore.gui.sem.report_panel import MIN_PNG_SCALE

    t = _tab(page, 400, nf=model[0], ni=model[1])
    try:
        v = t.diagram_view
        wide = t.pixmap.boundingRect().width()
        last = None
        for width in range(400, 1201, 50):
            t.resize(width, 600)
            qtbot.wait(1)
            s, port = scale(v), v.maximumViewportSize().width()
            assert s == pytest.approx(max(MIN_PNG_SCALE, min(1.0, port / wide)))
            assert (v.horizontalScrollBar().maximum() <= 1) == (port / wide >= MIN_PNG_SCALE), (width, s)
            assert last is None or s <= last * 1.17
            last = s
        t.diagram_view.zoom(1.2)
        z = scale(v)
        t.resize(500, 600)
        qtbot.wait(1)
        assert scale(v) == z
    finally:
        t.close()


@SEGOE
@pytest.mark.parametrize("size", [(1366, 768), (1536, 864)], ids=lambda s: f"{s[0]}x{s[1]}")
def test_TAB_view_buttons_are_visible_without_scrolling_in_the_main_window(page, qtbot, size):
    """Review R3-1: the results panel can be wider than its pane; the zoom / fit / reset buttons stay inside it."""
    from statexplore.gui.main_window import SECTIONS, MainWindow
    from statexplore.gui.sem.report_panel import ReportTabs

    w = MainWindow()
    try:
        w.state.set_project(page.ctl.project)
        w.sidebar.setCurrentRow(SECTIONS.index("CFA / SEM"))
        w.resize(*size)
        w.show()
        qtbot.waitExposed(w)
        p = w.pages["CFA / SEM"]
        c = contract(2, 3)
        c["data_identity"] = data_identity(p.ctl.dataset)
        r = AnalysisResult(kind="sem", title="stand-in", engine=EngineInfo("R", "stand-in"), script="",
                           inputs={"analysis": "sem"}, status=Status.OK)
        r.values["sem"] = c
        p.ctl.project.results.append(r)
        p._show(r)
        p.right.setCurrentWidget(p.results)
        qtbot.wait(50)
        t = p.results.findChild(ReportTabs)
        assert t is not None and t.isVisible() and list(t.view_buttons) == ["zin", "zout", "fit", "reset"]
        pane = p.right.mapToGlobal(QPoint(0, 0)).x()
        for key, b in t.view_buttons.items():
            left = b.mapToGlobal(QPoint(0, 0)).x() - pane
            assert b.isVisible() and 0 <= left and left + b.width() <= p.right.width(), (key, left, b.width(),
                                                                                         p.right.width())
            assert b.visibleRegion().boundingRect().width() == b.width(), f"{key} is cut off"
    finally:
        qtbot.waitUntil(lambda: w.state._busy == 0, timeout=60000)
        w.state.dirty = False
        w.close()


def test_TAB_smallest_scale_keeps_names_and_numbers_legible(page):
    """Ink of a name and of a residual value of the 2 x 3 drawing at the smallest scale of the tab."""
    from statexplore.gui.sem.report_panel import MIN_PNG_SCALE as S
    from statexplore.viz import sem_diagram as D

    c = contract(2, 3)
    lay, img = D.layout(c), QImage.fromData(D.render(c, "png"))
    small = img.scaledToWidth(round(img.width() * S), Qt.SmoothTransformation)
    W = img.width() / D.PNG_DPI
    base = 0.35 + 0.75 + 0.3 * (D._legend_rows(W, 0.35, False) - 1) + 0.14 * len(D.footer_lines(c, False, W - 0.7)) + 0.12

    def ink(x, y, w, h):                                                 # centre and size in layout inches
        k = D.PNG_DPI * S
        return ink_height(small, QRectF((x + (W - lay.width) / 2 - w / 2) * k, small.height() - (y + base + h / 2) * k,
                                        w * k, h * k).toRect())
    n = lay.nodes["x12"]
    vx, vy = D.residual_value_at(lay, n)
    assert ink(n.x, n.y, n.w - 0.12, n.h - 0.12) >= MIN_INK and ink(vx, vy, 0.6, 0.16) >= MIN_INK


# ---- publication exports -----------------------------------------------------------------------------------------------

CASES = {"cfa_6x6": {}, "sem_6x6": {"sem": True}, "cfa_6x6_long": {"long": True}, "sem_6x6_long": {"sem": True,
         "long": True}, "cfa_2x3": {"nf": 2, "ni": 3}, "sem_3x3": {"nf": 3, "ni": 3, "sem": True}}


def _drawn(c, std=False):
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    from statexplore.viz import sem_diagram as D

    fig = D.draw(c, standardized=std, title="Title")
    fig.set_dpi(100)
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    return fig, canvas.get_renderer()


@pytest.mark.parametrize("std", [False, True])
@pytest.mark.parametrize("case", CASES)
def test_EXPORT_nothing_is_clipped_or_overprinted_at_the_nominal_size(case, std):
    fig, rend = _drawn(contract(**CASES[case]), std)
    W, H = fig.bbox.width, fig.bbox.height
    ax = fig.axes[0]
    texts = [(t.get_text(), t.get_window_extent(rend), t.get_fontsize()) for t in ax.texts if t.get_text()]
    items = [(n, b) for n, b, _s in texts] + [(type(p).__name__, p.get_window_extent(rend)) for p in ax.patches]
    out = [n for n, b in items if b.x0 < -0.5 or b.y0 < -0.5 or b.x1 > W + 0.5 or b.y1 > H + 0.5]
    assert out == [], f"clipped by the page: {out[:5]}"
    assert min(s for _n, _b, s in texts) >= 7.5                          # points, at the nominal size
    over = [(a, b) for i, (a, p, _s) in enumerate(texts) for b, q, _r in texts[i + 1:]      # < 2 px apart on a line
            if min(p.x1, q.x1) - max(p.x0, q.x0) > -2 and min(p.y1, q.y1) - max(p.y0, q.y0) > 1]
    assert over == [], f"{len(over)} labels printed over each other: {over[:4]}"


@pytest.mark.parametrize("case", CASES)
def test_EXPORT_names_fit_their_boxes_and_the_page_size_is_bounded(case):
    from statexplore.viz import sem_diagram as D

    c = contract(**CASES[case])
    lay = D.layout(c, wrap=True) if "long" in case else D.layout(c)
    fig, rend = _drawn(c)
    ns = list(lay.nodes.values())
    assert not [(a.name, b.name) for i, a in enumerate(ns) for b in ns[i + 1:]
                if abs(a.x - b.x) < (a.w + b.w) / 2 and abs(a.y - b.y) < (a.h + b.h) / 2]
    texts = [t for t in fig.axes[0].texts]
    for n in ns:
        name = c["binding"]["names"]["display"].get(n.name, n.name)
        t = next(t for t in texts if t.get_text().replace("\n", " ") == name)
        b = t.get_window_extent(rend)
        assert b.width / 100 <= n.w and b.height / 100 <= n.h, (name, b.width / 100, n.w)
    # the PNG can be opened by the application's own viewer (Qt refuses images above 256 MB)
    assert fig.get_figwidth() * fig.get_figheight() * D.PNG_DPI ** 2 * 4 < 256 * 2 ** 20


@pytest.mark.parametrize("case", CASES)
def test_EXPORT_svg_text_extents_are_inside_the_viewbox_and_pdf_png_have_the_same_page(case):
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    from statexplore.viz import sem_diagram as D

    c = contract(**CASES[case])
    svg = D.render(c, "svg", title="Title").decode("utf-8")
    x0, y0, w, h = map(float, re.search(r'viewBox="([^"]+)"', svg).group(1).split())
    n = 0
    for attrs, body in re.findall(r"<text ([^>]*)>([^<]*)</text>", svg):
        size = float(re.search(r"(?:font-size|font): (?:bold )?([\d.]+)px", attrs).group(1))
        m = re.search(r'translate\(([-\d.]+) ([-\d.]+)\)', attrs)
        x, y = (float(m.group(1)), float(m.group(2))) if m else (
            float(re.search(r' x="([-\d.]+)"', " " + attrs).group(1)), float(re.search(r' y="([-\d.]+)"',
                                                                                      " " + attrs).group(1)))
        for a, b in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&amp;", "&")):
            body = body.replace(a, b)
        if not body.strip():
            continue
        ext = TextPath((0, 0), body, size=size, prop=FontProperties(weight="bold" if "bold" in attrs else "normal"),
                       usetex=False).get_extents()
        left = x - (ext.x1 / 2 if "middle" in attrs else ext.x1 if "text-anchor: end" in attrs else 0)
        assert size >= 7.5, (body, size)
        assert x0 - 0.5 <= left + ext.x0 and left + ext.x1 <= x0 + w + 0.5, body
        assert y0 - 0.5 <= y - ext.y1 and y - ext.y0 <= y0 + h + 0.5, body
        n += 1
    assert n > len(c["parameters"])                                      # a label per parameter, names, legend
    box = re.search(rb"/MediaBox\s*\[\s*([\d. ]+)\]", D.render(c, "pdf", title="Title")).group(1).split()
    assert float(box[2]) == pytest.approx(w, abs=1) and float(box[3]) == pytest.approx(h, abs=1)
    pw, ph = struct.unpack(">II", D.render(c, "png", title="Title")[16:24])
    assert pw / D.PNG_DPI * 72 == pytest.approx(w, abs=1) and ph / D.PNG_DPI * 72 == pytest.approx(h, abs=1)


STRUCTURES = {                    # (factors, items per factor, structural part)
    "chain of 6": (6, 6, "\n".join(f"F{i + 1} ~ F{i}" for i in range(1, 6))),
    "mediation": (3, 6, "F2 ~ F1\nF3 ~ F1 + F2"),
    "mediation, 3 items": (3, 3, "F2 ~ F1\nF3 ~ F1 + F2"),
    "all earlier factors": (4, 6, "F2 ~ F1\nF3 ~ F1 + F2\nF4 ~ F1 + F2 + F3"),
    "two exogenous": (4, 6, "F3 ~ F1 + F2\nF4 ~ F1 + F2 + F3\nF1 ~~ F2"),
    "four exogenous": (5, 6, "F5 ~ F1 + F2 + F3 + F4\n" + "\n".join(
        f"F{a} ~~ F{b}" for a in range(1, 5) for b in range(a + 1, 5))),
    "parallel mediators": (4, 4, "F2 ~ F1\nF3 ~ F1\nF4 ~ F1 + F2 + F3"),
    "two outcomes": (5, 6, "F2 ~ F1\nF3 ~ F1\nF4 ~ F2 + F3\nF5 ~ F2 + F3\nF4 ~~ F5"),
    "observed variables": (2, 4, "F1 ~ age + inc\nF2 ~ F1 + age\nout ~ F2 + F1"),
    "higher order": (4, 4, "G =~ F1 + F2 + F3 + F4"),
    "residual covariances": (2, 6, "F1 ~~ F2\nx11 ~~ x13\nx12 ~~ x24"),
    # the reviewer's structures (round 2)
    "chain of 6 with skips": (6, 6, "\n".join(f"F{i + 1} ~ F{i}" for i in range(1, 6))
                              + "\nF3 ~ F1\nF6 ~ F1\nF5 ~ F2\nF6 ~ F3"),
    "fan-in with covariances": (4, 4, "F4 ~ F1 + F2 + F3\nF1 ~~ F2\nF1 ~~ F3\nF2 ~~ F3"),
    "residual covariances across factors": (3, 4, "F2 ~ F1\nF3 ~ F2\nx11 ~~ x12\nx21 ~~ x23\nx31 ~~ x34\nx13 ~~ x22"),
    "path model": (0, 0, "x13 ~ x11 + x12\nx14 ~ x13 + x11\nx15 ~ x14 + x13 + x12\nx11 ~~ x12"),
    "second order": (3, 3, "G =~ F1 + F2 + F3"),
    "CFA residual covariances": (3, 4, "F1 ~~ F2\nF1 ~~ F3\nF2 ~~ F3\nx11 ~~ x12\nx14 ~~ x21\nx12 ~~ x33")}


# numbers another path still runs through in the most crowded models (owner decision OWN-171-17, WS_STOP_NOTES.md)
CROSSED_NUMBERS = {("mediation, 3 items", True): 1, ("all earlier factors", True): 1, ("residual covariances", False): 1,
                   ("residual covariances across factors", False): 2, ("residual covariances across factors", True): 1}
# v1.8.0 successor edit: the counts belong to this renderer (text is a few hundredths of an inch wider or narrower in another
# version, which decides whether a line touches a number)
PINNED_RENDERER = ("win32", "3.11.2")                                    # system, matplotlib


def crossings_allowed(struck, reference, renderer):
    """The pinned renderer must give the reference count; any other one at most the reference count."""
    return struck == reference if renderer == PINNED_RENDERER else struck <= reference


@pytest.mark.parametrize("long", [False, True])
@pytest.mark.parametrize("name", STRUCTURES)
def test_EXPORT_no_path_or_label_runs_through_a_node_or_residual(name, long, record_property):
    """Review F3. Read from the drawn figure (not from the layout's own collision check): every arrow is already cut at
    the outlines it starts and ends on, so a point of it inside any box, factor or residual circle is a crossing."""
    from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch

    nf, ni, struct = STRUCTURES[name]
    fig, rend = _drawn(contract(nf, ni, long=long, structure=struct))
    ax = fig.axes[0]
    W, H = fig.get_size_inches()
    shapes, bad = [], []
    for p in ax.patches:
        if p.get_zorder() != 3:                                          # (the legend samples)
            continue
        if isinstance(p, FancyBboxPatch):
            shapes.append(("box", p.get_x() + p.get_width() / 2, p.get_y() + p.get_height() / 2, p.get_width() / 2,
                           p.get_height() / 2))
        elif isinstance(p, Circle):
            shapes.append(("residual", *p.center, p.radius, p.radius))
        elif isinstance(p, Ellipse):
            shapes.append(("factor", *p.center, p.width / 2, p.height / 2))
    paths = [p for p in ax.patches if isinstance(p, FancyArrowPatch) and p.get_zorder() in (1, 2)
             and p.axes is not None and p.get_mutation_scale() in (8, 9, 11)]
    numbers = [t.get_window_extent(rend).transformed(ax.transData.inverted()) for t in ax.texts
               if t.get_fontsize() == 7.5 and t.get_text()[-1:] == ")" and len(t.get_text()) < 15]
    legend_top = min(s[2] - s[4] for s in shapes) - 0.3
    struck = 0
    seen = 0
    for p in paths:
        line = p.get_path().interpolated(40).vertices if p.get_connectionstyle().rad == 0 else np.array(
            [xy for seg, _c in p.get_path().iter_bezier() for xy in seg(np.linspace(0, 1, 60))])
        if line[:, 1].max() < legend_top:
            continue
        seen += 1
        assert line.min() >= 0 and line[:, 0].max() <= W and line[:, 1].max() <= H, "the path leaves the page"
        for kind, cx, cy, w, h in shapes:
            x, y = np.abs(line[:, 0] - cx), np.abs(line[:, 1] - cy)
            inside = (x < w - 0.02) & (y < h - 0.02) if kind == "box" else (x / (w - 0.02)) ** 2 + (
                y / (h - 0.02)) ** 2 < 1
            if inside.any():
                bad.append(f"path over a {kind} at ({cx:.1f}, {cy:.1f})")
        # a path runs through its own number (printed on a white ground), never through another one
        struck += max(0, sum(bool(((line[:, 0] > b.x0) & (line[:, 0] < b.x1) & (line[:, 1] > b.y0 + 0.02)
                                   & (line[:, 1] < b.y1 - 0.02)).any()) for b in numbers) - (p.get_mutation_scale() != 8))
    assert seen >= nf * ni * 2                                           # loadings and residual arrows at least
    for t in ax.texts:
        if t.get_text()[-1:] != ")" or t.get_text().startswith("var") or len(t.get_text()) > 14:
            continue                                                     # (the numbers of paths and of residuals)
        b = t.get_window_extent(rend).transformed(ax.transData.inverted())
        for kind, cx, cy, w, h in shapes:
            if min(b.x1, cx + w) - max(b.x0, cx - w) > 0.02 and min(b.y1, cy + h) - max(b.y0, cy - h) > 0.02:
                bad.append(f"label {t.get_text()!r} over a {kind} at ({cx:.1f}, {cy:.1f})")
    assert bad == [], bad[:6]
    texts = [(t.get_text(), t.get_window_extent(rend)) for t in ax.texts if t.get_text()]
    over = [(a, b) for i, (a, p) in enumerate(texts) for b, q in texts[i + 1:]      # (numbers printed over numbers)
            if min(p.x1, q.x1) - max(p.x0, q.x0) > 0 and min(p.y1, q.y1) - max(p.y0, q.y0) > 1]
    assert over == [], over[:6]
    # last, so that every other check has run
    reference, renderer = CROSSED_NUMBERS.get((name, long), 0), (sys.platform, matplotlib.__version__)
    if renderer != PINNED_RENDERER:                                      # the actual count, in the report
        record_property("crossed_numbers", f"{struck} (reference {reference}, {' '.join(renderer)})")
        print(f"crossed numbers with {' '.join(renderer)}: {struck}, reference {reference}")
    assert crossings_allowed(struck, reference, renderer), (struck, reference, renderer)


def test_EXPORT_crossing_rule_per_renderer():
    other = ("linux", "3.10.0")
    assert [crossings_allowed(n, 1, PINNED_RENDERER) for n in (0, 1, 2)] == [False, True, False]
    assert [crossings_allowed(n, 1, other) for n in (0, 1, 2)] == [True, True, False] and not crossings_allowed(1, 0, other)


def test_EXPORT_small_control_cfa_is_drawn_exactly_as_before():
    """The control's layout (inches) as v1.7.0 drew it."""
    from statexplore.viz import sem_diagram as D

    lay = D.layout(contract(nf=2, ni=3))
    assert (round(lay.width, 2), round(lay.height, 2)) == (7.28, 3.2)
    wrapped = D.layout(contract(nf=2, ni=3), wrap=True)
    assert wrapped.to_dict() == lay.to_dict() and all(e.at == 0.5 for e in wrapped.edges)
