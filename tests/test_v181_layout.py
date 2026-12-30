"""v1.8.1: number fields of a settings column are never narrower than their longest value (audit of 1.8.0, follow-up to MA-039).

On the audit's Linux run `fa_retention` failed; on this Windows style four analyses did (equivalence_tost at 100 %, fa_retention at
125 %, fa_pca and mlmed_mediation at 150 %), while the offscreen style of the test suite was wide enough by chance."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("pytestqt")

from PySide6.QtWidgets import QDoubleSpinBox, QFormLayout, QGroupBox, QSpinBox, QVBoxLayout, QWidget  # noqa: E402

from statexplore.gui.widgets.layout import make_responsive, section_scroll  # noqa: E402


@pytest.mark.parametrize("size", [8, 9, 12, 16])
def test_a_narrow_form_keeps_number_fields_readable(qtbot, size):
    host = QWidget()
    lay = QVBoxLayout(host)
    box = QGroupBox("Options")
    form = QFormLayout(box)
    spins = [QSpinBox(), QDoubleSpinBox()]
    spins[0].setRange(0, 2_000_000_000)
    spins[1].setRange(-1e9, 1e9)
    spins[1].setDecimals(4)
    for i, s in enumerate(spins):
        form.addRow("A label that takes most of the row " + "x" * i, s)
    lay.addWidget(box)
    f = host.font()
    f.setPointSize(size)
    host.setFont(f)
    scroll = section_scroll(host)
    qtbot.addWidget(scroll)
    scroll.resize(260, 200)
    scroll.show()
    qtbot.waitExposed(scroll)
    for s in spins:
        assert s.width() >= s.minimumSizeHint().width(), (s.size(), s.minimumSizeHint())
        assert s.minimumWidth() >= s.minimumSizeHint().width()             # also where this style happens to leave room


def test_a_fixed_maximum_is_respected(qtbot):
    host = QWidget()
    s = QSpinBox(host)
    s.setRange(0, 2_000_000_000)
    s.setMaximumWidth(50)
    qtbot.addWidget(host)
    make_responsive(host)
    assert s.minimumWidth() <= 50
