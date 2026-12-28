"""v1.8.0 44C display scaling (MA-039), old pages: nothing is clipped, overlapping or outside at 100, 125 and 150 %.

Simulated scaling (QT_SCALE_FACTOR in a process of its own, offscreen screen of 1920 x 1080). The real Windows setting is
checked by a person: docs/v1.8.0/DISPLAY_CHECKLIST_v1.8.0.md."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402

import v180_layout as L  # noqa: E402
from tests.v180_gc import collector_guard  # noqa: E402, F401

FX = Path(__file__).parent / "fixtures"
# physical screen, scale -> logical size: 1920 x 1080, 1536 x 864, 1280 x 720; and a real 1536 x 864 screen
MATRIX = [(1920, 1080, "1"), (1920, 1080, "1.25"), (1920, 1080, "1.5"), (1536, 864, "1")]


def _start(folder: Path, width: int, height: int, scale: str):
    d = folder / f"{width}_{scale}"
    d.mkdir()
    shutil.copy(FX / "v1_0_project.sxp", d / "p.sxp")
    env = dict(os.environ, QT_QPA_PLATFORM=L.screen_config(d / "screen.json", width, height), QT_SCALE_FACTOR=scale,
               QT_QPA_FONTDIR=r"C:\Windows\Fonts", STATEXPLORE_PROFILE_DIR=str(d / "profile"),
               STATEXPLORE_RECOVERY_DIR=str(d / "recovery"))
    return d / "out.json", subprocess.Popen([sys.executable, L.__file__, str(d / "p.sxp"), str(d / "out.json")],
                                            cwd=d, env=env, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                            errors="replace")


@pytest.fixture(scope="module")
def matrix(tmp_path_factory) -> dict:
    folder, out = tmp_path_factory.mktemp("matrix"), {}
    for k in range(0, len(MATRIX), 2):              # two processes at a time
        pair = [(run, *_start(folder, *run)) for run in MATRIX[k:k + 2]]
        for run, path, proc in pair:
            err = proc.communicate(timeout=300)[1]
            assert proc.returncode == 0, err[-3000:]
            out[run] = json.loads(path.read_text(encoding="utf-8"))
    return out


@pytest.mark.parametrize("run", MATRIX, ids=lambda r: f"{r[0]}x{r[1]}@{r[2]}")
def test_ma039_every_page_and_tab_fits(matrix, run):
    from statexplore.gui.main_window import SECTIONS

    info = matrix[run]
    assert info["dpr"] == float(run[2])
    assert info["screen"] == [round(run[0] / float(run[2])), round(run[1] / float(run[2]))]
    seen = {k.split(" | ")[1].split("[")[0] for k in info["pages"]}
    assert set(SECTIONS) <= seen, "a page was not visited"
    bad = [f"{page}: {f}" for page, found in info["pages"].items() for f in found]
    bad += [f for state in ("window empty", "window project") for f in info[state]["frame"]]
    assert not bad, "\n".join(bad)


@pytest.mark.parametrize("run", MATRIX, ids=lambda r: f"{r[0]}x{r[1]}@{r[2]}")
def test_ma039_dialogs_open_inside_the_screen(matrix, run):
    dialogs = matrix[run]["dialogs"]
    assert len(dialogs) == 14
    assert not [f"{n}: {f}" for n, found in dialogs.items() for f in found]


# ---- the inspection finds what it is meant to find ---------------------------------------------------------------------

def _rules(qtbot, build) -> list[str]:
    from PySide6.QtWidgets import QWidget

    w = QWidget()
    qtbot.addWidget(w)
    build(w)
    w.show()
    qtbot.wait(20)
    return [f.rule for f in L.layout_findings(w)]


def test_ma039_inspection_reports_seeded_defects(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QGridLayout, QLabel, QPushButton, QScrollArea, QTableWidget, QVBoxLayout, QWidget

    from statexplore.gui.widgets.plot_view import PlotCanvas

    def cut_label(w):
        w.resize(300, 100)
        QLabel("A sentence that is much too long for its place", w).setGeometry(0, 0, 60, 20)

    def cut_button(w):
        w.resize(300, 100)
        QPushButton("Calculate everything", w).setGeometry(0, 0, 30, 24)

    def outside(w):
        w.resize(100, 100)
        QPushButton("X", w).setGeometry(60, 0, 80, 24)

    def overlap(w):
        w.resize(300, 100)
        lay = QGridLayout(w)                      # two controls put into the same cell
        lay.addWidget(QPushButton("one"), 0, 0)
        lay.addWidget(QPushButton("two"), 0, 0)

    def no_scroll(w):
        w.resize(200, 200)
        s = QScrollArea()
        inner = QWidget()
        inner.setMinimumWidth(600)
        s.setWidget(inner)
        s.setWidgetResizable(True)
        s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        QVBoxLayout(w).addWidget(s)

    def flat_table(w):
        w.resize(300, 100)
        QTableWidget(3, 3, w).setGeometry(0, 0, 200, 25)

    def small_plot(w):
        w.resize(300, 300)
        p = PlotCanvas(w)
        p.setMinimumSize(10, 10)
        p.setGeometry(0, 0, 100, 60)

    for build, rule in ((cut_label, "CLIP"), (cut_button, "CLIP"), (outside, "OUTSIDE"), (overlap, "OVERLAP"),
                        (no_scroll, "NOSCROLL"), (flat_table, "CLIP"), (small_plot, "PLOT")):
        assert rule in _rules(qtbot, build), build.__name__


# ---- single corrections -------------------------------------------------------------------------------------------------

def test_ma039_view_buttons_stay_whole_after_a_resize_on_another_page(qtbot):
    """The menu bar places its corner only on a resize: after one on a page with options, the next page without them
    showed 'Unavailabl  Nav...ion'."""
    from statexplore.gui.main_window import SECTIONS, MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    w.resize(1536, 785)
    w.show()
    qtbot.waitExposed(w)
    w.sidebar.setCurrentRow(SECTIONS.index("Analysis Builder"))
    qtbot.wait(20)
    w.resize(1500, 785)
    qtbot.wait(20)
    w.sidebar.setCurrentRow(SECTIONS.index("Dashboard"))
    qtbot.wait(20)
    assert w.options_note.isVisible()
    for b in [w.options_note, *w.toggle_buttons.values()]:
        assert b.width() >= b.sizeHint().width(), b
    assert w.view_corner.geometry().right() < w.width()
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def test_ma039_plot_pictures_use_the_real_pixels_of_a_scaled_screen(qtbot):
    from PySide6.QtGui import QPixmap

    from statexplore.gui.widgets.layout import fit_pixmap

    pix = QPixmap(1200, 800)
    for ratio, shown in ((1.0, 600), (1.25, 750), (1.5, 900)):
        out = fit_pixmap(pix, 600, 600, ratio)
        assert out.width() == shown and out.devicePixelRatio() == ratio           # sharp ...
        assert out.deviceIndependentSize().toSize().toTuple() == (600, 400)       # ... and as large as before
    small = fit_pixmap(QPixmap(300, 200), 600, 600, 1.0)
    assert small.size().toTuple() == (300, 200)                                   # never above 100 %
