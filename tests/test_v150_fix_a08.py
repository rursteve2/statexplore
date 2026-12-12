"""v1.5.0 fix workstream item 3 (docs/v1.5.0/WS_FIX_NOTES.md): A08 (defect F140-AUD-T01) follow-up. The two refusal
sites that still explained themselves by tooltip only -- the Visualization Studio favourite button for recent plots and
the Teaching flexplot backend when flexplot is missing -- show the visible "Unavailable: <reason> [UI-...]" line.

Real widgets of a shown top-level: the saved-list filter and the backend combo are driven by key presses, the page's
own R request completes through a deferred `run_r`. The checks read only visible texts and accessible properties, so
the file also runs against the exact v1.4.0 source (red run, see the notes)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.gui.state import AppState  # noqa: E402
from tests.test_v150_carry_a08 import Deferred as _Deferred  # noqa: E402
from tests.test_v150_carry_a08 import _assert_refusal, _desc_clean, _none_visible, _show, _visible  # noqa: E402


@pytest.fixture(autouse=True)
def _boxes(monkeypatch):
    seen: list = []
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, staticmethod(lambda *a, k=kind, **kw: seen.append((k, a[1:3]))))
    return seen


def _project(tmp_path, name: str, n: int = 30) -> Project:
    rng = np.random.default_rng(3)
    p = tmp_path / f"{name}.csv"
    pd.DataFrame({"x": rng.normal(size=n).round(4), "y": rng.normal(size=n).round(4),
                  "g": rng.choice(["a", "b"], n)}).to_csv(p, index=False)
    return Project(import_file(p))


def _rec(name: str, fav: bool = False) -> dict:
    return {"schema": 1, "name": name, "mode": "raw", "engine": "auto", "engine_b": "auto", "overrides": {},
            "payload_id": f"pid-{name}", "created": "2026-12-07T10:00:00", "favourite": fav,
            "raw_spec": {"plot_type": "scatter", "x": "x", "y": "y"}}


def _choose_by_keyboard(combo, data) -> None:
    """Select the combo item holding `data` with real key presses (Home, then Down)."""
    combo.setFocus(Qt.TabFocusReason)
    QTest.keyClick(combo, Qt.Key_Home)
    for _ in range(combo.count()):
        if combo.currentData() == data:
            return
        QTest.keyClick(combo, Qt.Key_Down)
    assert combo.currentData() == data, (combo.currentData(), data)


# ---- item 3: Studio favourite button (existed in v1.4.0: red there) ---------------------------------------------------
def test_A08_fix_studio_favourite_refusal_for_recent_plots_is_visible_and_cleared(qtbot, tmp_path):
    from statexplore.gui.pages.studio import StudioPage

    st = AppState()
    st.set_project(_project(tmp_path, "a"))
    viz = st.project.settings.setdefault("viz", {})
    viz["saved"] = [_rec("first"), _rec("second")]
    viz["recent"] = [_rec("recent-a")]
    page = StudioPage(st)
    qtbot.addWidget(page)
    _show(qtbot, page, (1500, 1050))
    try:
        page.refresh()
        _choose_by_keyboard(page.saved_filter, "saved")
        assert page.fav_btn.isEnabled()
        _none_visible(page, "UI-STUDIO-FAVOURITE")
        _choose_by_keyboard(page.saved_filter, "recent")                  # recent plots: favourite refused
        lab = _assert_refusal(qtbot, page, "UI-STUDIO-FAVOURITE", "recent plots cannot be favourites", [page.fav_btn])
        assert lab.text().startswith("Unavailable: ")
        assert "Unavailable" in page.fav_btn.toolTip()                     # the v1.4 tooltip is kept unchanged
        page.saved.setCurrentRow(0)
        page.fav_btn.click()                                               # disabled: nothing is marked
        assert not any(r.get("favourite") for r in viz["recent"])
        _choose_by_keyboard(page.saved_filter, "favourites")               # available again: the line is gone
        assert page.fav_btn.isEnabled()
        _none_visible(page, "UI-STUDIO-FAVOURITE")
        _desc_clean(page.fav_btn, "UI-STUDIO-FAVOURITE")
        _choose_by_keyboard(page.saved_filter, "recent")
        assert _visible(page, "UI-STUDIO-FAVOURITE")
        st.set_project(_project(tmp_path, "b"))                            # real switch: list refilled, still recent
        assert not page.fav_btn.isEnabled() and len(_visible(page, "UI-STUDIO-FAVOURITE")) == 1
        _choose_by_keyboard(page.saved_filter, "saved")
        _none_visible(page, "UI-STUDIO-FAVOURITE")
    finally:
        _choose_by_keyboard(page.saved_filter, "saved")                    # leave the stored preference as found
        st.shutdown_r()


# ---- item 3: Teaching flexplot backend (existed in v1.4.0: red there) --------------------------------------------------
def test_A08_fix_teaching_missing_flexplot_backend_is_refused_visibly(qtbot, tmp_path, _boxes):
    from statexplore.gui.pages.teaching import TeachingPage

    st = AppState()
    st.set_project(_project(tmp_path, "a"))
    r = _Deferred(st)
    page = TeachingPage(st)
    qtbot.addWidget(page)
    _show(qtbot, page, (1500, 1050))
    try:
        _none_visible(page, "UI-TEACH-BACKEND")
        _choose_by_keyboard(page.backend, "flexplot")                     # the page asks R once whether flexplot exists
        assert len(r.jobs) == 1
        r.complete(False)                                                 # ... it does not
        assert _boxes and _boxes[-1][0] == "information"                  # the one-time message box (unchanged)
        assert page.backend.currentData() == "ggplot2"
        item = page.backend.model().item(page.backend.findData("flexplot"))
        assert not item.isEnabled()
        lab = _assert_refusal(qtbot, page, "UI-TEACH-BACKEND", "flexplot is not installed", [])
        assert lab.text().startswith("Unavailable: ")
        assert "[UI-TEACH-BACKEND]" in page.backend.accessibleDescription()
        # keyboard never selects the refused backend, and no second R check is made
        page.backend.setFocus(Qt.TabFocusReason)
        for key in (Qt.Key_End, Qt.Key_Down, Qt.Key_Down):
            QTest.keyClick(page.backend, key)
            assert page.backend.currentData() != "flexplot"
        assert r.jobs == []
        # an installation property, not a project one: the reason stays while the backend stays refused
        st.set_project(_project(tmp_path, "b"))
        assert not item.isEnabled() and len(_visible(page, "UI-TEACH-BACKEND")) == 1
    finally:
        st.shutdown_r()


def test_A08_fix_teaching_installed_flexplot_shows_no_refusal(qtbot, tmp_path):
    from statexplore.gui.pages.teaching import TeachingPage

    st = AppState()
    st.set_project(_project(tmp_path, "a"))
    r = _Deferred(st)
    page = TeachingPage(st)
    qtbot.addWidget(page)
    _show(qtbot, page, (1500, 1050))
    try:
        _choose_by_keyboard(page.backend, "flexplot")
        r.complete(True)
        assert page.backend.currentData() == "flexplot"
        assert page.backend.model().item(page.backend.findData("flexplot")).isEnabled()
        _none_visible(page, "UI-TEACH-BACKEND")
    finally:
        st.shutdown_r()


def test_A08_fix_new_ids_are_declared_in_the_registry():
    from statexplore.core import registry as R

    for rid in ("UI-STUDIO-FAVOURITE", "UI-TEACH-BACKEND"):
        assert R.ui_refusal(rid)
