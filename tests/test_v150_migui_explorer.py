"""v1.5.0 A11 open item (WS_PREC_NOTES, migui item 5): the Dataset Explorer never shows a nonzero missing-cell
percentage as 0.0%. Red on v1.4.0 (`0.0%` for 1 missing cell in 20,000), green here; whole values keep their text."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402


@pytest.fixture
def page(qtbot, tmp_path):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    from statexplore.gui.pages.dataset_explorer import DatasetExplorerPage
    from statexplore.gui.state import AppState

    state = AppState()
    p = DatasetExplorerPage(state)
    qtbot.addWidget(p)
    return p


def _project(tmp_path, n_rows: int, n_missing: int):
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project

    rng = np.random.default_rng(15)
    df = pd.DataFrame({f"v{i}": rng.normal(size=n_rows).round(3) for i in range(10)})
    df.iloc[:n_missing, 0] = np.nan
    path = tmp_path / "d.csv"
    df.to_csv(path, index=False)
    return Project(import_file(path))


def test_A11_explorer_tiny_missing_percentage_is_not_shown_as_zero(page, tmp_path):
    page.state.set_project(_project(tmp_path, 2000, 1))          # 1 of 20,000 cells = 0.005 %
    text = page.stats_label.text()
    assert "1</b> missing cells" in text
    assert "(0.0%)" not in text                                     # red on v1.4.0
    pct = text.split("missing cells (")[1].split("%)")[0]
    assert float(pct) == pytest.approx(0.005, rel=0.05) and float(pct) > 0


def test_A11_explorer_whole_and_ordinary_percentages_keep_their_text(page, tmp_path):
    page.state.set_project(_project(tmp_path, 200, 20))           # 20 of 2,000 cells = 1.0 %
    assert "missing cells (1.0%)" in page.stats_label.text()
    page.state.set_project(_project(tmp_path, 300, 1))            # 1 of 3,000 cells = 0.0333... %
    assert "missing cells (3.333e-02%)" in page.stats_label.text()
