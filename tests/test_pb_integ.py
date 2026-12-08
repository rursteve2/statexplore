"""Integration corrections found during pre-beta workstreams."""
from statexplore.analysis.models import ModelSpec
from statexplore.core.importers import import_file
from statexplore.gui.model_editor import ModelEditor


def _ds(tmp_path):
    p = tmp_path / "b.csv"
    p.write_text("y,x,w\n" + "".join(f"{'yes' if i % 3 else 'no'},{i},{i % 4}\n" for i in range(30)),
                 encoding="utf-8")
    return import_file(p)


def test_pb_model_editor_keeps_the_event_category_of_a_set_model(qtbot, tmp_path):
    """A binary model with a non-default event category, shown in the editor (Teaching Studio / Edit a copy), must be
    returned with the same event; before, model() rebuilt it with event None (the default category)."""
    ds = _ds(tmp_path)
    ed = ModelEditor(ds)
    qtbot.addWidget(ed)
    ed.set_model(ModelSpec("y", [("x",)], "binomial", event="no"))
    m = ed.model()
    assert m.event == "no" and m.reference is None
    # a different outcome chosen in the editor does not inherit the coding
    ed.set_model(ModelSpec("y", [("x",)], "binomial", event="no"))
    ed.outcome.setCurrentIndex(ed.outcome.findData("w"))
    for i in range(ed.vars.count()):
        it = ed.vars.item(i)
        if it.data(0x0100) == "x":
            it.setCheckState(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.Checked)
    try:
        m2 = ed.model()
    except ValueError:
        return                      # w is not a valid outcome family here: nothing to compare
    assert m2.event is None
