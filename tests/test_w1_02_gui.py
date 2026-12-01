"""W1.02: the new options (C07 sums-of-squares type, C08 adjusted-mean weights, C11 prediction points) appear in the
generated Analysis Builder form with the builder's defaults (Type III, equal weights, no predictions) and read back
with the values the validator and the registry configuration expect. No R is run."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis.builders import BY_KEY  # noqa: E402
from statexplore.core import registry as reg  # noqa: E402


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


def test_w102_options_in_the_form_with_registry_defaults(window, qtbot, tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QComboBox, QLineEdit

    import pyreadstat

    p = tmp_path / "d.sav"
    pyreadstat.write_sav(pd.DataFrame({"y": [1.0, 2.5, 3.1, 4.7, 2.2, 3.3], "z": [2.0, 1.5, 3.3, 4.0, 2.9, 3.0],
                                       "g": [1.0, 1.0, 2.0, 2.0, 1.0, 1.0]}), str(p),
                         variable_value_labels={"g": {1.0: "a", 2.0: "b"}},
                         variable_measure={"y": "scale", "z": "scale", "g": "nominal"})
    window.import_path(str(p))
    qtbot.waitUntil(lambda: window.state.project is not None, timeout=10000)
    page = window.pages["Analysis Builder"]
    items = {page.tree.topLevelItem(i).child(j).data(0, Qt.UserRole): page.tree.topLevelItem(i).child(j)
             for i in range(page.tree.topLevelItemCount()) for j in range(page.tree.topLevelItem(i).childCount())}
    for key, opt, widget, default, variant in (("anova_factorial", "ss_type", QComboBox, "3", "ss_type=3"),
                                               ("ancova", "emm_weights", QComboBox, "equal", "emm_weights=equal"),
                                               ("lm", "predict_at", QLineEdit, "", "")):
        page.tree.setCurrentItem(items[key])
        assert page.spec.key == key and set(page.option_widgets) == {o.key for o in BY_KEY[key].options}
        assert isinstance(page.option_widgets[opt], widget)
        _vars, opts = page._values()
        assert opts[opt] == default
        assert reg.configured(key, opts).variant == variant
    page.tree.setCurrentItem(items["anova_factorial"])
    combo = page.option_widgets["ss_type"]
    combo.setCurrentIndex([combo.itemData(i) for i in range(combo.count())].index("1"))
    assert page._values()[1]["ss_type"] == "1"
    assert reg.configured("anova_factorial", page._values()[1]).config_id == "C07:anova_factorial:cfg1:ss_type=1"
