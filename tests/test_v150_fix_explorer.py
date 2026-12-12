"""v1.5.0 fix workstream item 5 (docs/v1.5.0/WS_FIX_NOTES.md), A11: the Dataset Explorer missing-percentage texts
(summary line and missing-data tables) use numfmt kind "percent" (PRECISION_POLICY 4.2: bounds 0 and 100): a value
below 100 is never shown as 100.0 (red on v1.4.0 and on the migui fix fa5a46f, which used kind "estimate"); whole values
and ordinary values keep their one-decimal v1.4 text."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.gui.state import AppState  # noqa: E402


# ---- item 5: Dataset Explorer percentages ------------------------------------------------------------------------------
@pytest.fixture
def explorer(qtbot):
    from statexplore.gui.pages.dataset_explorer import DatasetExplorerPage

    st = AppState()
    p = DatasetExplorerPage(st)
    qtbot.addWidget(p)
    return p


def _missing_project(tmp_path, n_rows: int, missing: dict[int, int]) -> Project:
    rng = np.random.default_rng(15)
    df = pd.DataFrame({f"v{i}": rng.normal(size=n_rows).round(3) for i in range(10)})
    for col, k in missing.items():
        df.iloc[:k, col] = np.nan
    path = tmp_path / f"d{n_rows}_{sum(missing.values())}.csv"
    df.to_csv(path, index=False)
    return Project(import_file(path))


def test_A11_fix_explorer_percentage_below_100_is_never_shown_as_100(explorer, tmp_path):
    # every variable: 1999 of 2000 values missing = 99.95 %; all cells: 19,990 of 20,000 = 99.95 %
    explorer.state.set_project(_missing_project(tmp_path, 2000, {c: 1999 for c in range(10)}))
    stats = explorer.stats_label.text()
    assert "19,990</b> missing cells" in stats
    pct = stats.split("missing cells (")[1].split("%)")[0]
    assert pct != "100.0" and float(pct) == pytest.approx(99.95) and float(pct) < 100       # red on v1.4.0: 100.0
    explorer.tabs.setCurrentWidget(explorer.missing_view)                                   # the "Missing data" tab
    cells = explorer.missing_view.toPlainText().split()
    assert "Missing values by variable" in explorer.missing_view.toPlainText()
    assert "100.0" not in cells and cells.count("99.95") == 11, cells[:40]      # 10 variables + the one pattern
    # the overview table (numfmt column kind "percent" since prec) agrees: nothing reads 100
    model = explorer.overview_model
    col = [model.headerData(c, Qt.Horizontal) for c in range(model.columnCount())].index("% missing")
    shown = {model.data(model.index(r, col)) for r in range(model.rowCount())}
    assert shown and all(not s.startswith("100") for s in shown), shown


def test_A11_fix_explorer_whole_and_ordinary_percentages_keep_their_text(explorer, tmp_path):
    explorer.state.set_project(_missing_project(tmp_path, 200, {0: 20}))     # 20 of 2,000 cells = 1.0 %
    assert "missing cells (1.0%)" in explorer.stats_label.text()
    explorer.state.set_project(_missing_project(tmp_path, 400, {0: 50}))     # 50 of 4,000 = 1.25 % -> 1.2 (v1.4 text)
    assert "missing cells (1.2%)" in explorer.stats_label.text()
