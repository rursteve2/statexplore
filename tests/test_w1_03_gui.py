"""W1.03: every new categorical / rank / margin analysis builds its Analysis Builder form (including the new free-text
option kind used for prespecified goodness-of-fit probabilities and the margin rationale) and reads its options back
with the types the validator expects. No R is run."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis.builders import BY_KEY  # noqa: E402
from statexplore.core import registry as reg  # noqa: E402

W103 = sorted(k for k in reg.NEW_KEYS if reg.capability(k).capability_id in {f"C{i}" for i in range(19, 40)})


@pytest.fixture
def window(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    w = MainWindow(AppState())
    yield w
    w.state.dirty = False
    w.close()


def test_every_w103_spec_builds_its_form(window, qtbot, tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLineEdit

    assert len(W103) == 18
    import pyreadstat

    p = tmp_path / "d.sav"                     # a .sav file imports without the CSV options dialog
    pyreadstat.write_sav(pd.DataFrame({"y": [1.0, 2.5, 3.1, 4.7, 2.2, 3.3], "z": [2.0, 1.5, 3.3, 4.0, 2.9, 3.0],
                                       "g": [1.0, 1.0, 2.0, 2.0, 1.0, 1.0]}), str(p),
                         variable_value_labels={"g": {1.0: "a", 2.0: "b"}},
                         variable_measure={"y": "scale", "z": "scale", "g": "nominal"})
    window.import_path(str(p))
    qtbot.waitUntil(lambda: window.state.project is not None, timeout=10000)
    page = window.pages["Analysis Builder"]
    items = {page.tree.topLevelItem(i).child(j).data(0, Qt.UserRole): page.tree.topLevelItem(i).child(j)
             for i in range(page.tree.topLevelItemCount()) for j in range(page.tree.topLevelItem(i).childCount())}
    for key in W103:
        page.tree.setCurrentItem(items[key])
        assert page.spec.key == key
        assert set(page.option_widgets) == {o.key for o in BY_KEY[key].options}
        _vars, opts = page._values()
        for o in BY_KEY[key].options:
            if o.kind == "text":
                assert isinstance(page.option_widgets[o.key], QLineEdit) and opts[o.key] == ""
            elif o.kind == "float":
                assert opts[o.key] == pytest.approx(o.default)
