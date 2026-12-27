"""v1.8.0 Meta-analysis page: "Export for a publication…" (rules MA-031 and MA-033): preview = files, fields, consent, stop without
leftovers, out-of-date results, keyboard, names and size."""
from __future__ import annotations

import gc
import json
import os
import threading

import pytest

pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QFileDialog, QListWidget, QPlainTextEdit, QProgressBar  # noqa: E402

from statexplore.export import meta_export as MX  # noqa: E402
from statexplore.export import meta_fields as MF  # noqa: E402
from tests import v180_meta_cases as C  # noqa: E402
from tests.v180_rlib import need_meta_r  # noqa: E402

pytestmark = pytest.mark.r


@pytest.fixture(scope="module")
def lab(tmp_path_factory):
    need_meta_r()
    x = C.Lab(tmp_path_factory.mktemp("gexp"))
    yield x
    x.close()


@pytest.fixture
def make(lab, qtbot):
    """make(case) -> a page in the Interpret step with the result of that case."""
    from statexplore.gui.meta.page import MetaPage
    from statexplore.gui.state import AppState

    made = []

    def build(case="excluded"):
        source, syn = C.CASES[case]
        project, _r = lab.project(C.dataset(source), syn())
        st = AppState()
        st.set_project(project)
        p = MetaPage(st)
        qtbot.addWidget(p)
        p.resize(1230, 740)
        p.show()
        p.go("Interpret")
        made.append((st, p))
        return p

    yield build
    for st, p in made:
        if p.results.dialog is not None:
            p.results.dialog.reject()
        st.wait_idle()
        st.dirty = False
        st.cleanup()
        p.close()
    made.clear()
    gc.collect()                                                           # old Qt objects go here, on the GUI thread


def opened(qtbot, page):
    page.results.publish.click()
    d = page.results.dialog
    qtbot.waitUntil(lambda: d.plan is not None, timeout=30000)
    return d


def renew(qtbot, d, change):
    change()
    assert d.plan is None and not d.go.isEnabled()                         # nothing old can be exported meanwhile
    qtbot.waitUntil(lambda: d.plan is not None, timeout=30000)


def listed(d):
    return [d.files.item(i).data(Qt.UserRole) for i in range(d.files.count())]


def written(folder):
    (root,) = folder.iterdir()
    return root, {f.relative_to(root).as_posix(): f.read_bytes() for f in root.rglob("*") if f.is_file()}


def choose(d, monkeypatch, folder):
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(folder)))
    d.choose.click()


def test_preview_is_exactly_what_is_written(make, qtbot, monkeypatch, tmp_path):
    p = make()
    d = opened(qtbot, p)
    assert {k for k, b in d.fields.items() if b.isChecked()} == set(MF.default_fields()) and not d.numbers.isChecked()
    assert "no R code file" in d.consequence.text() and not [n for n in listed(d) if n.endswith(".R")]
    assert not d.go.isEnabled() and "folder" in d.go.toolTip()
    renew(qtbot, d, lambda: d.numbers.setChecked(True))
    assert "R/complete.R" in listed(d) and "will contain" in d.consequence.text()
    renew(qtbot, d, lambda: d.formats["png"].setChecked(False))
    names, shown = listed(d), {}
    for i, n in enumerate(names):
        d.files.setCurrentRow(i)
        if n.endswith((".svg", ".pdf")):
            qtbot.waitUntil(d.image.has_image, timeout=30000)
            assert d.view.currentWidget() is d.image and d.image.accessibleDescription()
        else:
            shown[n] = d.text.toPlainText()
    keep = tmp_path / "keep.txt"
    keep.write_text("mine", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    choose(d, monkeypatch, out)
    d.go.click()
    assert d.busy and d.stop.isVisible() and not d.numbers.isEnabled()
    qtbot.waitUntil(lambda: not d.busy, timeout=60000)
    root, files = written(out)
    assert set(files) == set(names) and not [n for n in names if n.endswith(".png")]
    for n, t in shown.items():
        if n == "bundle_inventory.json":
            assert "list of all files" in t
        elif n == "versions.json":
            assert json.loads(t.partition("\n\nThe digest")[0]) == {k: v for k, v in json.loads(files[n]).items() if k != "files"}
        else:
            assert files[n].decode("utf-8") == t, n
    assert str(root) in d.note.text() and all(n in d.note.text() for n in names) and d.show_folder.isVisible()
    # a second export makes another folder; the first one is unchanged
    d.go.click()
    qtbot.waitUntil(lambda: not d.busy, timeout=60000)
    assert len(list(out.iterdir())) == 2 and all((root / n).read_bytes() == b for n, b in files.items())
    assert keep.read_text(encoding="utf-8") == "mine"


def test_fields_are_kept_with_the_project_only_when_exported(make, qtbot, monkeypatch, tmp_path):
    p = make()
    p.state.dirty = False
    d = opened(qtbot, p)
    renew(qtbot, d, lambda: d.fields["study"].setChecked(False))
    d.files.setCurrentRow(listed(d).index("effects.csv"))
    assert "Row 1" in d.text.toPlainText() and "Ward" not in d.text.toPlainText()
    d.close_btn.click()
    assert MF.KEY not in p.state.project.settings and not p.state.dirty    # closing changes nothing
    d = opened(qtbot, p)
    assert d.fields["study"].isChecked()
    renew(qtbot, d, lambda: d.fields["study"].setChecked(False))
    choose(d, monkeypatch, tmp_path)
    d.go.click()
    qtbot.waitUntil(lambda: not d.busy, timeout=60000)
    assert "study" not in MF.fields_of(p.state.project) and p.state.dirty
    assert all(b"Ward-" not in b for b in written(tmp_path)[1].values())


@pytest.mark.parametrize("way", ["stop", "close"])
def test_stop_or_close_leaves_no_file(make, qtbot, monkeypatch, tmp_path, way):
    from statexplore.viz import meta_plots as MP

    p = make()
    d = opened(qtbot, p)
    choose(d, monkeypatch, tmp_path)
    gate, at, real, seen = threading.Event(), threading.Event(), MP.MetaPlot.render, []

    def slow(self, fmt, page=0, dpi=None):
        seen.append(gc.isenabled())
        at.set()
        gate.wait(20)
        return real(self, fmt, page, dpi)

    monkeypatch.setattr(MP.MetaPlot, "render", slow)
    d.go.click()
    qtbot.waitUntil(at.is_set, timeout=20000)
    (d.stop if way == "stop" else d.close_btn).click()
    gate.set()
    qtbot.waitUntil(lambda: not d.busy, timeout=30000)
    p.state.wait_idle()
    assert list(tmp_path.iterdir()) == [] and len(seen) == 1               # no further page was drawn
    assert seen == [False] and gc.isenabled()                              # garbage collection waits while the thread draws
    if way == "stop":
        assert d.note.text() == "Stopped. Nothing was exported." and d.go.isEnabled() and not d.bar.isVisible()


def test_an_error_while_drawing_is_shown_and_leaves_nothing(make, qtbot, monkeypatch, tmp_path):
    from statexplore.viz import meta_plots as MP

    p = make()
    d = opened(qtbot, p)
    choose(d, monkeypatch, tmp_path)
    monkeypatch.setattr(MP.MetaPlot, "render", lambda *a, **k: (_ for _ in ()).throw(MemoryError("no memory for this page")))
    d.go.click()
    qtbot.waitUntil(lambda: not d.busy, timeout=30000)
    assert "Not exported" in d.note.text() and "no memory" in d.note.text() and list(tmp_path.iterdir()) == []


def test_only_a_current_result_can_be_exported(make, qtbot, monkeypatch, tmp_path):
    p = make()
    r = p.results
    assert r.publish.isEnabled() and r.export.isEnabled() and not r.export_note.isVisible()
    d = opened(qtbot, p)
    choose(d, monkeypatch, tmp_path)
    p.ctl.change(level=0.9)                                                # something else changed the project meanwhile
    d.go.click()
    assert "Not exported" in d.note.text() and list(tmp_path.iterdir()) == []
    d.reject()
    r.refresh()
    assert not r.publish.isEnabled() and "the definition changed" in r.publish.toolTip()
    assert r.export_note.isVisible() and "Export is not possible" in r.export_note.text()
    assert r.publish.accessibleDescription() == r.publish.toolTip()


def test_refused_result_gives_the_reason(lab, qtbot):
    from statexplore.analysis.meta import engine as E
    from statexplore.gui.meta.page import MetaPage
    from statexplore.gui.state import AppState

    ds = C.dataset("Z01")
    st = AppState()
    project, _ = lab.project(ds, C.binary())                               # zero cell without a choice: refused
    st.set_project(project)
    p = MetaPage(st)
    qtbot.addWidget(p)
    project.results[0].values["meta_synthesis_id"] = p.ctl.slot.id
    p.show()
    p.go("Interpret")
    assert project.results[0].values["meta"]["state"] == "refused" and E.KIND == project.results[0].kind
    assert not p.results.publish.isEnabled() and "Zero cells" in p.results.publish.toolTip()
    st.dirty = False
    st.cleanup()


def test_result_that_changes_while_figures_are_drawn_is_not_written(lab, tmp_path):
    project, r = lab.project(C.dataset("restraints"), C.binary(model="common"))
    plan = MX.plan(project, r, include_data=False, formats=("svg",))
    slot = project.meta.slots[0]

    def change(done, pages):
        if done == 1:
            slot.set(slot.synthesis.with_(level=0.9))

    with pytest.raises(MX.ExportError, match="out of date"):
        MX.export_publication(project, r.id, tmp_path, include_data=False, prepared=plan, progress=change)
    assert list(tmp_path.iterdir()) == []
    slot.undo()
    with pytest.raises(MX.ExportError, match="other settings"):
        MX.export_publication(project, r.id, tmp_path, include_data=True, prepared=plan)


def test_keyboard_names_and_size(make, qtbot):
    p = make()
    d = opened(qtbot, p)
    d.resize(1100, 700)
    assert d.minimumSizeHint().width() <= 1100 and d.minimumSizeHint().height() <= 700
    for w in [*d.findChildren(QAbstractButton), *d.findChildren(QListWidget), *d.findChildren(QPlainTextEdit),
              *d.findChildren(QProgressBar)]:
        if w.objectName().startswith("qt_") or not w.isVisibleTo(d):
            continue
        name = w.accessibleName() or (w.text() if isinstance(w, QAbstractButton) else "")
        assert name.strip(), w
        assert isinstance(w, QProgressBar) or w.focusPolicy() & Qt.TabFocus, name
    d.files.setFocus()
    d.files.setCurrentRow(0)
    qtbot.keyClick(d.files, Qt.Key_Down)
    assert d.files.currentRow() == 1 and d.shown.text() == listed(d)[1]
    b = d.fields["note"]
    b.setFocus()
    qtbot.keyClick(b, Qt.Key_Space)
    assert b.isChecked()
    qtbot.keyClick(d, Qt.Key_Escape)
    assert not d.isVisible()
