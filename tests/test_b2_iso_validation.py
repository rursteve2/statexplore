"""Beta.2 workstream ISO: BETA1-AUD-03 - validation-panel export after its modal dialogs (destination folder and the
include-data consent question).

Project A (synthetic) carries a REAL search and a REAL fixed-model holdout validation (R), saved to A.sxp. Each check
opens A in the real MainWindow, selects the record in the real Discovery page / ValidationPanel, clicks the real Export
button and drives the real QFileDialog / QMessageBox exec() loops. The context change happens INSIDE a dialog: a real
background import released through a barrier around the real run_io import path, a same-project data change, or a
same-project validation record completing (the queued completion path ``ValidationPanel._done``). The export folder
is checked on disk: manifest identity, data file, no partial / stale folder. Synthetic data only."""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QFileDialog, QMessageBox  # noqa: E402

from b2_iso_util import (  # noqa: E402
    ImportGate, Script, accept_file_dialog, box_open, click_box, close_window, dialog_open, frame, make_window,
    track_imports, write_data,
)
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402

pytestmark = pytest.mark.r


@pytest.fixture(scope="module")
def validated(tmp_path_factory, r_worker):
    """A.sxp: one complete search of A with one complete fixed-model holdout validation record (real R)."""
    from statexplore.analysis.session import RSession
    from statexplore.discovery import engine
    from statexplore.discovery import validate as V
    from statexplore.discovery.space import SearchSettings

    tmp = tmp_path_factory.mktemp("aud03")
    a_file = write_data(tmp, "A", frame(n=60))
    a = Project(import_file(a_file))
    s = SearchSettings(outcome="y", candidates=["x", "g"], family="gaussian", workers=1, max_models=None,
                       max_minutes=None, strategy="main")
    run = engine.create_run(a.dataset, s)
    engine.execute(run, a.dataset, workdir=tmp / "w")
    assert run.status == "complete"
    best = next(r for r in run.rows if r.get("status") in ("ok", "warning"))
    cfg = V.ValidationConfig(target="rows", modes=["holdout"], seed=5, max_fits=100_000, pipeline="fixed",
                             candidate=int(best["idx"]))
    v1 = V.ValidationRunner(RSession(r_worker, tmp / "rs"), a.dataset, run, cfg).execute()
    cfg2 = V.ValidationConfig(target="rows", modes=["holdout"], seed=6, max_fits=100_000, pipeline="fixed",
                              candidate=int(best["idx"]))
    v2 = V.ValidationRunner(RSession(r_worker, tmp / "rs2"), a.dataset, run, cfg2).execute()
    assert v1["status"] == v2["status"] == "complete" and v1["validation_id"] != v2["validation_id"]
    run.validation_runs.append(v1)
    a.searches.append(run)
    a.save(tmp / "A.sxp")
    return {"sxp": tmp / "A.sxp", "a_file": a_file, "v1_id": v1["validation_id"], "v2": v2}


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    w, st = make_window(monkeypatch, tmp_path)
    gate = ImportGate(monkeypatch)
    yield w, st, gate
    for p in list(gate.started):
        gate.release(p)
    close_window(w)


def _open(w, st, validated):
    w.open_project(str(validated["sxp"]))
    a = st.project
    page = w.pages["Automated Model Discovery"]
    run = a.searches[0]
    page.run = run
    page._show_run()
    panel = page.validation_panel
    assert panel.current is run.validation_runs[0] and panel.current["validation_id"] == validated["v1_id"]
    assert not st.dirty
    return a, page, panel, run


def _tree(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*"))


def _manifest(folder: Path) -> tuple[Path, dict]:
    subs = [p for p in folder.iterdir() if p.is_dir()]
    assert len(subs) == 1, _tree(folder)
    return subs[0], json.loads((subs[0] / "validation_manifest.json").read_text(encoding="utf-8"))


def _infos(monkeypatch) -> list:
    """Final notices (information / warning) are recorded instead of shown; the dialogs under test stay real."""
    seen: list = []
    for kind in ("information", "warning"):
        monkeypatch.setattr(QMessageBox, kind, staticmethod(lambda *a, k=kind, **kw: seen.append((k, a[2]))))
    return seen


def _consent_open():
    return box_open("Include the data?")


@pytest.mark.parametrize("include", ["yes", "no"])
def test_beta1_aud_03_valid_export_positive_control(win, tmp_path, validated, monkeypatch, include):
    """Ordinary export of the selected record: written once, exact record identity, data only with consent."""
    w, st, gate = win
    infos = _infos(monkeypatch)
    a, page, panel, run = _open(w, st, validated)
    dest = tmp_path / "dest"
    dest.mkdir()
    s = Script([
        (dialog_open(QFileDialog), accept_file_dialog(dest), "destination"),
        (_consent_open(), click_box(QMessageBox.Yes if include == "yes" else QMessageBox.No), "consent"),
    ]).start()
    panel.export_btn.click()
    s.check()
    folder, man = _manifest(dest)
    assert man["validation_id"] == validated["v1_id"] and man["search_id"] == run.id
    assert man["data_sha256"] == run.validation_runs[0]["data_sha256"]
    files = _tree(folder)
    assert not any(".incomplete" in f for f in _tree(dest))
    assert man["reproduction"]["runnable"] is True
    assert man["reproduction"]["data_included"] is (include == "yes")
    print("export tree:", files)
    assert not st.dirty and infos and infos[-1][0] == "information"


@pytest.mark.parametrize("where", ["destination_dialog", "consent_question"])
@pytest.mark.parametrize("variant", ["same_schema_different_values", "A_B_A_reimport_same_file"])
def test_beta1_aud_03_import_completing_inside_export_dialogs_exports_nothing(win, tmp_path, validated, monkeypatch,
                                                                              where, variant):
    w, st, gate = win
    infos = _infos(monkeypatch)
    a, page, panel, run = _open(w, st, validated)
    b_file = (write_data(tmp_path, "B", frame(shift=100.0, seed=99, n=60)) if variant.startswith("same")
              else validated["a_file"])
    seen = track_imports(w)
    w.import_path(str(b_file))
    gate.wait_started(b_file)
    dest = tmp_path / "dest"
    dest.mkdir()
    marks: dict = {}

    def note():
        marks.update(project=st.project, dirty=st.dirty, rev=getattr(st, "revision", None))
    switched = (lambda: len(seen) == 1 and st.project is not a)
    if where == "destination_dialog":
        steps = [(dialog_open(QFileDialog), lambda: gate.release(b_file), "release inside the folder dialog"),
                 (switched, lambda: (note(), accept_file_dialog(dest)()), "choose the folder after the switch"),
                 # beta.1 still asks the consent question after the switch: it is answered Yes when it comes
                 (lambda: _consent_open()() or len(infos) > 0,
                  lambda: _consent_open()() and click_box(QMessageBox.Yes)(), "consent Yes if asked")]
    else:
        steps = [(dialog_open(QFileDialog), accept_file_dialog(dest), "destination"),
                 (_consent_open(), lambda: gate.release(b_file), "release inside the consent question"),
                 (switched, lambda: (note(), click_box(QMessageBox.Yes)()), "consent Yes after the switch")]
    s = Script(steps).start()
    try:
        panel.export_btn.click()
    except Exception as e:  # noqa: BLE001 - beta.1: an unhandled error is a failure of this check, recorded as such
        pytest.fail(f"export raised {e!r}")
    s.check()
    assert st.project is marks["project"] and st.project is not a
    assert _tree(dest) == [], f"something was written after the project changed: {_tree(dest)}"
    assert st.dirty == marks["dirty"] and getattr(st, "revision", None) == marks["rev"]
    assert any("Nothing was exported" in t for _k, t in infos)


def test_beta1_aud_03_same_project_record_completing_inside_dialog_exports_the_chosen_record(win, tmp_path, validated,
                                                                                           monkeypatch):
    """A validation of the same search completing inside the folder dialog becomes the panel's shown record; the export
    still writes exactly the record the user chose (no implicit retarget)."""
    w, st, gate = win
    infos = _infos(monkeypatch)
    a, page, panel, run = _open(w, st, validated)
    chosen = panel.current
    dest = tmp_path / "dest"
    dest.mkdir()
    import copy

    def complete_other():
        panel._running = True
        panel._done(run, copy.deepcopy(validated["v2"]))      # the queued completion path of a same-project validation
    s = Script([
        (dialog_open(QFileDialog), complete_other, "another record completes"),
        (lambda: panel.current is not chosen, accept_file_dialog(dest), "destination"),
        (_consent_open(), click_box(QMessageBox.No), "consent No"),
    ]).start()
    panel.export_btn.click()
    s.check()
    assert len(run.validation_runs) == 2 and panel.current["validation_id"] == validated["v2"]["validation_id"]
    _folder, man = _manifest(dest)
    assert man["validation_id"] == validated["v1_id"], "the export was retargeted to the newly shown record"
    assert man["reproduction"].get("data_included") in (False, None)


def test_beta1_aud_03_same_project_data_change_and_cancel_and_invalid_destination(win, tmp_path, validated, monkeypatch):
    w, st, gate = win
    infos = _infos(monkeypatch)
    a, page, panel, run = _open(w, st, validated)
    dest = tmp_path / "dest"
    dest.mkdir()

    def change_data():
        st.project.dataset.var("y").label = "relabelled"
        st.notify_metadata_changed()
        click_box(QMessageBox.Yes)()
    s = Script([(dialog_open(QFileDialog), accept_file_dialog(dest), "destination"),
                (_consent_open(), change_data, "data change inside the consent question, then Yes")]).start()
    panel.export_btn.click()
    s.check()
    assert _tree(dest) == [] and any("Nothing was exported" in t for _k, t in infos)
    # consent Cancel: nothing written, nothing changed
    st.dirty = False
    a2, page, panel, run = _open(w, st, validated)
    s = Script([(dialog_open(QFileDialog), accept_file_dialog(dest), "destination"),
                (_consent_open(), click_box(QMessageBox.Cancel), "cancel")]).start()
    panel.export_btn.click()
    s.check()
    assert _tree(dest) == [] and not st.dirty
    # invalid destination (the chosen folder is replaced by a FILE while the consent question is open): controlled
    # refusal, nothing written anywhere
    gone = tmp_path / "gone"
    gone.mkdir()
    n = len(infos)

    def break_destination():
        gone.rmdir()
        gone.write_bytes(b"not a folder")
        click_box(QMessageBox.Yes)()
    s = Script([(dialog_open(QFileDialog), accept_file_dialog(gone), "destination"),
                (_consent_open(), break_destination, "destination replaced by a file, Yes")]).start()
    try:
        panel.export_btn.click()
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"an invalid destination raised {e!r} instead of a controlled refusal")
    s.check()
    assert gone.is_file() and gone.read_bytes() == b"not a folder" and len(infos) == n + 1
    assert infos[-1][0] == "warning" and _tree(tmp_path / "dest") == []
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".") or "incomplete" in p.name]
    assert "Nothing was exported" in infos[-1][1] and not st.dirty
