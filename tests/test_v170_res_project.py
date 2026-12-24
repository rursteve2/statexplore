"""v1.7.0 workstream res (E02): projects with SEM results - save / reopen, autosave recovery copy, older projects,
failure recovery and offline replay.

Oracles: the stored result contract before saving (byte-equal JSON after reopening), state.result_current (the slot
binding survives), the existing historical project fixtures (they open; their results are unchanged in number), the
atomic-save contract of core.persistence (an interrupted save leaves the previous file byte-identical), and a fresh
offline `Rscript --vanilla` replay of the exported reproducibility bundle (no proxy reachable, no package
installation) that reproduces the stored estimates bit for bit.
"""
from __future__ import annotations

import json
import os
import shutil

import pytest

from tests import v170_res_common as C

pytestmark = pytest.mark.r

OLD_PROJECTS = [C.ROOT / "tests/fixtures/v1_0_project.sxp",
                C.ROOT / "tests/fixtures/v151/store_v150_format3/project.sxp",
                C.ROOT / "tests/fixtures/v160/OWN160_14_sanitized/StatExplore_Test52S_Persistence.sxp"]


@pytest.fixture(scope="module")
def worker(tmp_path_factory):
    C.need_r()
    w = C.Worker(tmp_path_factory.mktemp("res_proj") / "sess")
    yield w
    w.close()


def _fitted_project(worker, tmp):
    from statexplore.analysis.sem import engine as E
    from statexplore.analysis.sem import state as S
    from statexplore.core.project import Project
    from statexplore.teaching_library import examples_sem as X

    d = X.to_dataset(tmp / "nurse")
    proj = Project(d)
    out = []
    for name, m in (("cfa", X.cfa_model()), ("sem", X.sem_model())):
        r, art = E.fit(worker.session, d, m)
        assert r.status.value == "ok", r.messages
        proj.add_result(r, art)
        slot = proj.sem.add(S.SemSlot(m, name))
        assert slot.record_fit(r, d)
        out.append(r)
    return proj, out


def test_RES_E02_save_reopen_keeps_sem_results_current_and_exportable(worker, tmp_path):
    from statexplore.analysis.sem import report as RP
    from statexplore.analysis.sem import state as S
    from statexplore.core import persistence
    from statexplore.core.project import PROJECT_VERSION_V170, Project
    from statexplore.export.sem_export import export_publication

    proj, rs = _fitted_project(worker, tmp_path)
    before = {r.id: json.dumps(r.values["sem"], sort_keys=True, default=str) for r in rs}
    narr = {r.id: RP.narrative(r, proj) for r in rs}
    p = tmp_path / "sem_project.sxp"
    proj.save(p)
    assert persistence.file_version(p) == PROJECT_VERSION_V170
    again = Project.open(p)
    for r in rs:
        r2 = next(x for x in again.results if x.id == r.id)
        assert json.dumps(r2.values["sem"], sort_keys=True, default=str) == before[r.id]
        assert r2.script == r.script and r2.status == r.status
        assert S.result_current(r2, again.sem, again.dataset).current
        assert RP.narrative(r2, again) == narr[r.id]
    assert export_publication(again, rs[1].id, tmp_path / "pub")


def test_RES_E02_autosave_recovery_copy_restores_sem_state(worker, tmp_path, monkeypatch):
    from statexplore.analysis.sem import state as S
    from statexplore.core import persistence
    from statexplore.core.project import Project

    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "recovery"))
    proj, rs = _fitted_project(worker, tmp_path)
    own = tmp_path / "mine.sxp"
    proj.save(own)
    from statexplore.teaching_library import examples_sem as X

    proj.sem.slots[0].edit_syntax(X.CFA_SYNTAX + "opt1 ~~ opt2\n")                # unsaved edit
    own_bytes = own.read_bytes()
    copy = persistence.autosave(proj, own, "session-A")
    assert own.read_bytes() == own_bytes and proj.path in (None, own)            # the user's file untouched
    found = persistence.recoverable(exclude_session="session-B")
    assert [m["file"] for m in found] == [copy]
    rec = Project.open(copy)
    assert len(rec.sem) == 2 and rec.sem.slots[0].model == proj.sem.slots[0].model
    assert not S.result_current(next(r for r in rec.results if r.id == rs[0].id), rec.sem, rec.dataset).current
    assert S.result_current(next(r for r in rec.results if r.id == rs[1].id), rec.sem, rec.dataset).current
    assert rec.sem.slots[0].undo() is not None and rec.sem.slots[0].status(rec.dataset).current   # undo -> current
    persistence.clear_autosave(own, "session-A")
    assert persistence.recoverable() == []


@pytest.mark.parametrize("src", OLD_PROJECTS, ids=lambda p: p.parent.name)
def test_RES_E02_older_projects_open_take_a_sem_fit_and_keep_their_results(worker, src, tmp_path):
    from statexplore.analysis.sem import Param, SemModel
    from statexplore.analysis.sem import engine as E
    from statexplore.analysis.sem import state as S
    from statexplore.core import persistence
    from statexplore.core.project import Project

    p = tmp_path / "old.sxp"
    shutil.copy2(src, p)
    old_v = persistence.file_version(p)
    proj = Project.open(p)
    n_old = len(proj.results)
    old_ids = [r.id for r in proj.results]
    num = [n for n, v in proj.dataset.variables.items() if not v.is_categorical and v.storage.value == "numeric"
           and not proj.dataset.is_derived(n) and proj.dataset.var(n).role.value != "id"][:3]
    if len(num) < 3:
        pytest.skip("fixture has fewer than three numeric variables")
    m = SemModel(tuple(Param("=~", "F", n) for n in num))
    r, art = E.fit(worker.session, proj.dataset, m)
    assert r.status.value in ("ok", "warning", "failed", "invalid"), r.messages      # data-dependent; recorded
    proj.add_result(r, art)
    slot = proj.sem.add(S.SemSlot(m))
    fitted = slot.record_fit(r, proj.dataset)
    # review F-12: the binding follows the outcome exactly (a fitted OK / WARNING result binds, nothing else does)
    assert fitted == (r.status.value in ("ok", "warning") and r.values["sem"].get("state") == "fitted"), r.messages
    proj.save(p)
    assert persistence.file_version(p) == 5 and proj.backup_path and persistence.file_version(proj.backup_path) == old_v
    again = Project.open(p)
    assert [x.id for x in again.results][:n_old] == old_ids and len(again.results) == n_old + 1
    s2 = again.sem.slots[0]
    assert (s2.fitted is not None) == fitted
    if fitted:
        assert S.result_current(again.results[-1], again.sem, again.dataset).current


def test_RES_E02_interrupted_save_leaves_previous_file_intact(worker, tmp_path, monkeypatch):
    from statexplore.core.project import Project

    proj, rs = _fitted_project(worker, tmp_path)
    p = tmp_path / "p.sxp"
    proj.save(p)
    good = p.read_bytes()
    proj.sem.slots[1].edit_syntax(
        "Optimism =~ opt1 + opt2 + opt3 + opt4\nComfort =~ cmf1 + cmf2 + cmf3 + cmf4\n"
        "Collaboration =~ col1 + col2 + col3 + col4\nCollaboration ~ Optimism\n")

    def boom(*a, **k):
        raise OSError("disk full (simulated)")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        proj.save(p)
    monkeypatch.undo()
    assert p.read_bytes() == good                                             # atomic: nothing half-written
    assert not [x for x in tmp_path.iterdir() if x.name.endswith(".sxp.tmp")]
    again = Project.open(p)
    assert again.sem.slots[1].status(again.dataset).current                   # the saved (current) state


def test_RES_E02_offline_replay_of_exported_reproducibility_bundle(worker, tmp_path):
    from statexplore.core.project import Project
    from statexplore.export.exporters import export

    proj, rs = _fitted_project(worker, tmp_path)
    p = tmp_path / "p.sxp"
    proj.save(p)
    again = Project.open(p)
    r = rs[1]
    paths = export(again, [r.id], tmp_path / "bundle", {"R"}, include_history=False, include_data=True)
    rs_files = [x for x in paths if x.suffix == ".R"]
    assert rs_files, [x.name for x in paths]
    script = rs_files[0]
    text = script.read_text(encoding="utf-8")
    import re

    assert not re.search(r"^\s*(utils::)?install\.packages\(", text, re.M)        # only named in a stop() message
    for bad in ("download.file(", "url(", "http://", "https://"):
        assert bad not in text, bad
    env = C.fresh_env()
    env.update(http_proxy="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9", no_proxy="",
               R_REPOS="http://127.0.0.1:9")                                     # no reachable network
    out = script.parent / "pe.json"
    done = C.run_fresh(text + C.dump_json("sx_result$blocks$parameters", out), script.parent, env=env,
                       name="offline_replay.R")
    assert done.returncode == 0, done.stderr[-2000:]
    fresh = json.loads(out.read_text(encoding="utf-8"))
    ps = r.values["sem"]["parameters"]
    assert [fresh["est"][i] for i in range(len(ps))] == [p["est"] for p in ps]
    assert [fresh["se"][i] for i in range(len(ps))] == [p["se"] for p in ps]
