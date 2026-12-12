"""A11: inherited display defects fixed by the precision policy (red on v1.4.0, green on v1.5).

Each test states what v1.4.0 showed. Red run: the same file with the v1.4.0 source first on PYTHONPATH
(raw output kept in E:/sx_v150_work/prec/red_defects_v140.txt)."""
from __future__ import annotations

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402


def _shown(text: str) -> float:
    return float(text.replace("−", "-").replace(",", ""))


def test_A11_frame_p_column_never_zero(qtbot):
    """v1.4: a result frame column named 'p' that the page did not register as a p column showed p = 1e-7 as '0.000'."""
    from statexplore.gui.models import FrameModel

    m = FrameModel(pd.DataFrame({"term": ["x"], "p": [1e-7]}))
    t = m.index(0, 1).data(Qt.DisplayRole)
    assert t not in ("0.000", "0", "0.0000") and _shown(t) > 0


def test_A11_frame_small_estimate_never_zero(qtbot):
    """v1.4: a result frame showed an estimate of 0.0004 as '0.000'."""
    from statexplore.gui.models import FrameModel

    m = FrameModel(pd.DataFrame({"estimate": [0.0004, 2.5]}))
    t = m.index(0, 0).data(Qt.DisplayRole)
    assert _shown(t) != 0 and abs(_shown(t) - 0.0004) < 1e-7


def test_A11_frame_infinity_not_blank(qtbot):
    """v1.4: an infinite value (an unbounded interval end) was shown blank in a result frame, like a missing value."""
    from statexplore.gui.models import FrameModel

    m = FrameModel(pd.DataFrame({"ci_high": [math.inf, 1.0], "ci_low": [-math.inf, 0.5]}))
    assert m.index(0, 0).data(Qt.DisplayRole) == "∞"
    assert m.index(0, 1).data(Qt.DisplayRole) == "−∞"


def test_A11_data_grid_tiny_value_never_zero(qtbot, tmp_path):
    """v1.4: the data grid showed an imported 1e-09 as '0.000000'."""
    from statexplore.core.importers import import_file
    from statexplore.gui.models import DataPreviewModel

    p = tmp_path / "d.csv"
    p.write_bytes(b"y\n0.000000001\n0.5\n")
    m = DataPreviewModel(import_file(p))
    t = m.index(0, 0).data(Qt.DisplayRole)
    assert _shown(t) != 0 and abs(_shown(t) - 1e-9) < 1e-12
    assert m.index(1, 0).data(Qt.DisplayRole) == "0.500000"          # ordinary values unchanged


def test_A11_result_page_bounded_value_not_shown_as_one(qtbot):
    """v1.4: R² = 0.99996 was shown as '1.000' on the result page (a bound it does not reach)."""
    from statexplore.core.schema import Table
    from statexplore.gui.result_view import table_html

    html = table_html(Table("Model fit", ["R2", "adj_R2"], [[0.99996, 0.12]]))
    assert ">1.000<" not in html and ">0.99996<" in html


def test_A11_result_page_interval_end_distinct_from_estimate(qtbot):
    """v1.4: estimate 1.23451 with interval [1.23449, 1.2346] was shown as 1.235 [1.234, 1.235]: the upper end looked
    equal to the estimate."""
    from statexplore.core.schema import Table
    from statexplore.gui.result_view import table_html

    html = table_html(Table("Coefficients", ["term", "estimate", "ci_low", "ci_high"],
                            [["x", 1.23451, 1.23449, 1.2346]]))
    assert ">1.23451<" in html and ">1.23449<" in html and ">1.23460<" in html
