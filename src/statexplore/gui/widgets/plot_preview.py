"""Interactive Studio preview (REQ-09): zoom, pan and data tooltips on the rendered image.

Zooming and panning only transform the VIEW of the image R drew; nothing is redrawn, refitted or recomputed, and the
payload is untouched. A tooltip is looked up in the payload table (`viz.render.locate`): the row drawn nearest to the
pointer, with its exact stored values, using the panel positions and data ranges the renderer reported.

Keyboard: + / - zoom, 0 fits the image, arrow keys pan. Mouse: wheel zooms, drag pans, hover shows the data.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView, QToolTip

ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.1, 20.0, 1.25


class PlotView(QGraphicsView):
    def __init__(self, name: str = "Plot preview"):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self._item: QGraphicsPixmapItem | None = None
        self._pix: QPixmap | None = None
        self.lookup: Callable[[float, float], str | None] | None = None
        self.zoom = 1.0
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(200, 150)
        self.setAccessibleName(name)
        self.setAccessibleDescription("Rendered plot. Plus and minus zoom, 0 fits the plot, arrow keys pan; hovering "
                                      "shows the stored values of the nearest drawn element.")

    # ---- image ------------------------------------------------------------------------------------------------------
    def set_image(self, pix: QPixmap) -> None:
        self.scene().clear()
        self._pix = pix
        self._item = self.scene().addPixmap(pix)
        self.scene().setSceneRect(self._item.boundingRect())
        self.fit()

    def clear(self) -> None:
        self.scene().clear()
        self._item = None
        self._pix = None
        self.lookup = None
        self.resetTransform()
        self.zoom = 1.0

    def has_image(self) -> bool:
        return self._pix is not None and not self._pix.isNull()

    # ---- zoom / pan (view only) -------------------------------------------------------------------------------------
    def fit(self) -> None:
        if not self.has_image():
            return
        self.resetTransform()
        r = self._item.boundingRect()
        vw, vh = max(self.viewport().width(), 1), max(self.viewport().height(), 1)
        z = min(vw / max(r.width(), 1), vh / max(r.height(), 1), 1.0)
        self.zoom = 1.0
        self.set_zoom(z)

    def set_zoom(self, z: float) -> None:
        z = max(ZOOM_MIN, min(ZOOM_MAX, z))
        f = z / self.zoom
        self.scale(f, f)
        self.zoom = z

    def zoom_in(self) -> None:
        self.set_zoom(self.zoom * ZOOM_STEP)

    def zoom_out(self) -> None:
        self.set_zoom(self.zoom / ZOOM_STEP)

    def wheelEvent(self, e) -> None:
        if not self.has_image():
            return
        (self.zoom_in if e.angleDelta().y() > 0 else self.zoom_out)()
        e.accept()

    def keyPressEvent(self, e) -> None:
        k = e.key()
        if k in (Qt.Key_Plus, Qt.Key_Equal):
            self.zoom_in()
        elif k == Qt.Key_Minus:
            self.zoom_out()
        elif k == Qt.Key_0:
            self.fit()
        elif k in (Qt.Key_Left, Qt.Key_Right):
            b = self.horizontalScrollBar()
            b.setValue(b.value() + (-40 if k == Qt.Key_Left else 40))
        elif k in (Qt.Key_Up, Qt.Key_Down):
            b = self.verticalScrollBar()
            b.setValue(b.value() + (-40 if k == Qt.Key_Up else 40))
        else:
            super().keyPressEvent(e)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if self.has_image() and self.zoom <= 1.0:
            self.fit()

    # ---- tooltips (payload lookup) ----------------------------------------------------------------------------------
    def image_pixel(self, view_pos) -> tuple[float, float] | None:
        """Image pixel under a viewport position (None outside the image)."""
        if not self.has_image():
            return None
        sp: QPointF = self.mapToScene(view_pos)
        if not self._item.boundingRect().contains(sp):
            return None
        return sp.x(), sp.y()

    def tooltip_at(self, px: float, py: float) -> str | None:
        return self.lookup(px, py) if self.lookup is not None else None

    def mouseMoveEvent(self, e) -> None:
        super().mouseMoveEvent(e)
        if e.buttons():
            return
        pos = e.position().toPoint() if hasattr(e, "position") else e.pos()
        px = self.image_pixel(pos)
        text = self.tooltip_at(*px) if px else None
        if text:
            QToolTip.showText(e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos(), text,
                              self)
        else:
            QToolTip.hideText()
