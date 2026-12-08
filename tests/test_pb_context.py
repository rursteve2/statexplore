"""EXT-A7-03 shared primitive: AppState.context() / is_current() identify the open project and its data."""
from statexplore.core.project import Project
from statexplore.core.importers import import_file
from statexplore.gui.state import AppState


def _project(tmp_path, name="a.csv", shift=0.0):
    p = tmp_path / name
    p.write_text("y,x\n" + "".join(f"{i + shift},{i % 3}\n" for i in range(10)), encoding="utf-8")
    return Project(import_file(p))


def test_ext_a7_03_context_changes_on_every_switch_and_data_change(qtbot, tmp_path):
    st = AppState()
    assert not st.is_current(st.context())          # no project
    st.set_project(_project(tmp_path))
    a = st.context()
    assert st.is_current(a)
    st.notify_metadata_changed()
    assert not st.is_current(a) and st.is_current(a, data=False)
    b0 = st.context()
    same = st.project
    st.set_project(same)                             # re-set of the same object (replacement) is a new identity
    assert not st.is_current(b0, data=False)
    st.set_project(_project(tmp_path, "a.csv", 100.0))  # same name, different identity
    assert not st.is_current(b0, data=False) and st.is_current(st.context())
    st.set_project(None)
    assert not st.is_current(st.context())
