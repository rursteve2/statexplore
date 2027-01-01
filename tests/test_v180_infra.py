"""v1.8.0 workstream infra: the pinned meta-analysis R library (OWN-180-05) and project format 6."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOCK = {"metafor": ("5.2-1", "a245333e4fa3c548625b40cf759e7f62416b837130a02855b2ba8e32fb26cda3"),      # SPEC section 3
        "metadat": ("1.6-0", "328cf00f640b0e789e70814b62acccff244f0bd9c04264804705dde1f4225710"),
        "mathjaxr": ("2.0-0", "77da8c606e16300aa88c88b7ff037036b68f403a1e6805efcf4ec27b5427f935"),
        "pbapply": ("1.7-5", "80d68b04bf3327bf9bd5e7b9598813a29912ccf6493ad5216037b6e5b4ce1ada"),
        "digest": ("0.6.39", "f5f20228e3e75ab39b62018e9d8acfa2075c49fbbd346e9c5eb1ac3f82be4ef6")}


def _lock(name: str) -> dict:
    return json.loads((ROOT / "r" / name).read_text(encoding="utf-8"))


def _library() -> Path | None:
    from statexplore.rbridge import locate

    return next((Path(d) for d in [*locate.r_library_extras(), locate.r_library()]
                 if all((Path(d) / p).is_dir() for p in LOCK)), None)


def test_lock_pins_versions_hashes_licenses():
    lock = _lock("packages_v180_additions.lock.json")
    assert lock["packages"] == {k: v for k, (v, _h) in LOCK.items()}
    assert lock["sha256"] == {k: h for k, (_v, h) in LOCK.items()}
    assert lock["license"] == {p: "GPL-3" if p == "mathjaxr" else "GPL (>= 2)" for p in LOCK}
    assert set(lock["source"]) == set(LOCK) and "archived" in lock["archive_required"]
    older = [_lock(n) for n in ("packages.lock.json", "packages_v160_additions.lock.json",
                                "packages_v170_additions.lock.json")]
    for old in older:
        assert lock["R"] == old["R"] and not set(LOCK) & set(old["packages"])     # never replaces an earlier package
    notices = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
    for p, (v, _h) in LOCK.items():
        assert f"{p} {v}" in notices and f"cran.r-project.org/package={p}" in notices
    assert "MathJax 4.0.0" in notices and "Apache-2.0" in notices


def test_library_on_disk_matches_lock():
    lib = _library()
    if lib is None:
        pytest.skip("the v1.8.0 packages are not in the application's R libraries")
    for p, (v, _h) in LOCK.items():
        assert f"\nVersion: {v}\n" in (lib / p / "DESCRIPTION").read_text(encoding="utf-8"), p
    archive = os.environ.get("SX180_RPKG_ARCHIVE")                    # development machine only
    for p, (v, h) in LOCK.items() if archive else ():
        assert hashlib.sha256((Path(archive) / f"{p}_{v}.zip").read_bytes()).hexdigest() == h, p


def test_library_is_wired_last_and_merged_by_the_build(tmp_path):
    from statexplore.rbridge import locate

    lib, lock = locate.ADDITION_LIBRARIES[2]                          # v1.9.0 successor edit: pscl follows
    assert (lib, lock) == (locate.DEFAULT_R_LIB_V180, locate.ADDITIONS_LOCK_V180)
    assert lib == ROOT / "r/library_v180" and lock == ROOT / "r/packages_v180_additions.lock.json"
    src = (ROOT / "src/statexplore/rbridge/locate.py").read_text(encoding="utf-8")
    assert 'DEFAULT_R_LIB_V180 = APP_DIR / ("rlib" if FROZEN else "r/library_v180")' in src
    if not lib.is_dir():
        pytest.skip("r/library_v180 not present")
    spec = importlib.util.spec_from_file_location("sx_build_v180", ROOT / "packaging" / "build.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    dest = tmp_path / "rlib"
    dest.mkdir()
    assert b.merge_extra_library(dest, lib, lock, dest) == sorted(LOCK)
    assert not (dest / "mathjaxr" / "doc").exists()                   # as THIRD-PARTY-NOTICES.md says about MathJax
    with pytest.raises(SystemExit, match="replace baseline"):
        b.merge_extra_library(dest, lib, lock, tmp_path / "d2")


@pytest.mark.r
def test_worker_fits_reml_without_version_check():
    """Equal sampling variances: mu = mean(y), REML tau2 = var(y) - v exactly. metafor's CRAN version check runs only
    in interactive R; the worker is not interactive."""
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    if find_rscript() is None or _library() is None:
        pytest.skip("R or the v1.8.0 packages not present")
    with RWorker() as w:
        r = w.run("f <- metafor::rma.uni(yi = c(0.1, 0.3, 0.5, 0.9), vi = rep(0.01, 4), method = 'REML')\n"
                  "sx_result <- list(mu = as.numeric(f$beta), tau2 = f$tau2, i = interactive(),"
                  " v = as.character(utils::packageVersion('metafor')))", packages=["metafor"], isolate=True)
    assert abs(r.result["mu"] - 0.45) < 1e-8 and abs(r.result["tau2"] - (0.35 / 3 - 0.01)) < 1e-6
    assert r.result["i"] is False and r.result["v"] == "5.2.1" and r.warnings == []


# ---- project format 6 ------------------------------------------------------------------------------------------------
FORMAT3 = ROOT / "tests/fixtures/v151/store_v150_format3/project.sxp"
FORMAT5 = ROOT / "tests/fixtures/v171/stored_v170/stored_v170_wlsmv_bound.sxp"


def _dataset(tmp_path):
    from statexplore.core.importers import import_file

    p = tmp_path / "studies.csv"
    p.write_text("study,e1,n1,e2,n2\nA,5,50,9,50\nB,8,60,12,61\nC,3,40,7,42\n", encoding="utf-8")
    return import_file(p)


def _tables(path: Path) -> dict:
    con = sqlite3.connect(path)
    try:
        names = [n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        return {n: con.execute(f"SELECT * FROM {n}").fetchall() for n in names}
    finally:
        con.close()


def _set_meta(path: Path, key: str, value) -> None:
    con = sqlite3.connect(path)
    con.execute("UPDATE meta SET value = ? WHERE key = ?", (json.dumps(value), key))
    con.commit()
    con.close()


def _add_synthesis(project):
    from statexplore.analysis.meta.model import Synthesis
    from statexplore.analysis.meta.state import MetaSlot

    return project.meta.add(MetaSlot(Synthesis(
        columns={"study": "study", "event_t": "e1", "total_t": "n1", "event_c": "e2", "total_c": "n2"}), "Main"))


@pytest.mark.parametrize("version", [2, 3, 4, 5])
def test_project_without_synthesis_keeps_its_format(version, tmp_path):
    from statexplore.core import persistence
    from statexplore.core.derive import DerivedSpec
    from statexplore.core.project import Project

    src, out = tmp_path / "src.sxp", tmp_path / "out.sxp"
    if version in (3, 5):
        shutil.copy2(FORMAT3 if version == 3 else FORMAT5, src)          # written by v1.5.0 / v1.7.0
    else:
        ds = _dataset(tmp_path)
        if version == 4:
            ds.add_derived(DerivedSpec("z", "zscore", ["e1"]))
        Project(ds).save(src)
    assert persistence.file_version(src) == version
    project = Project.open(src)
    project.save(out)
    assert persistence.file_version(out) == version and project.backup_path is None
    before, after = _tables(src), _tables(out)
    assert after["meta"] == before["meta"] and "v180" not in dict(after["meta"])
    assert after == before


def test_format6_round_trip_and_back(tmp_path):
    from statexplore.core import persistence
    from statexplore.core.project import PROJECT_VERSION_V180, Project

    project = Project(_dataset(tmp_path))
    slot = _add_synthesis(project)
    p = tmp_path / "p.sxp"
    project.save(p)
    assert persistence.file_version(p) == PROJECT_VERSION_V180 == 6
    again = Project.open(p)
    assert again.loaded_version == 6 and again.meta.to_payload() == project.meta.to_payload()
    assert again.meta.slots[0].to_dict() == slot.to_dict()
    again.save(tmp_path / "q.sxp")
    assert _tables(tmp_path / "q.sxp") == _tables(p)
    again.meta.remove(slot.id)                                       # no synthesis left: format 2 again
    again.save(tmp_path / "r.sxp")
    assert persistence.file_version(tmp_path / "r.sxp") == 2 and "v180" not in dict(_tables(tmp_path / "r.sxp")["meta"])


def test_one_unreadable_synthesis_never_locks_the_project(tmp_path):
    """MA-032 #11, review finding: shown with its reason, the rest opens, saving keeps it byte for byte."""
    import copy

    from statexplore.core import persistence
    from statexplore.core.project import Project

    project = Project(_dataset(tmp_path))
    _add_synthesis(project)
    p, q, r = tmp_path / "p.sxp", tmp_path / "q.sxp", tmp_path / "r.sxp"
    project.save(p)
    good = project.meta.to_payload()
    one = good["syntheses"][0]

    def changed(**kw):
        d = copy.deepcopy(one)
        d["id"], d["name"] = "other", "Damaged"
        d["synthesis"].update(kw)
        return d

    bad = [changed(model="magic"), changed(future=1), changed(schema="sx-meta-model/9"), changed(level=float("nan")),
           changed(level="95"), changed(columns=[1]), changed(decisions=[{"row": 1}]), {**one, "name": "Twin"}, {}, "text", None]
    for x in bad:
        shutil.copy2(p, q)
        _set_meta(q, "v180", {**good, "syntheses": [x, one] if x != bad[7] else [one, x]})
        again = Project.open(q)
        assert len(again.meta.slots) == 1 and len(again.meta.unreadable) == 1 and again.meta.unreadable[0].reason, x
        assert again.dataset.n_rows == project.dataset.n_rows
        again.save(r)
        back = Project.open(r)
        assert json.dumps(back.meta.unreadable[0].raw) == json.dumps(x)
        back.meta.remove(back.meta.slots[0].id)
        assert len(back.meta) == 1 and back.format_version() == 6          # still kept when it is the only one
        back.meta.remove_unreadable(back.meta.unreadable[0].id)
        back.save(r)
        assert persistence.file_version(r) == 2


def test_unknown_synthesis_layout_or_later_version_refuses_the_project(tmp_path):
    from statexplore.core.project import Project, ProjectError

    project = Project(_dataset(tmp_path))
    _add_synthesis(project)
    p, q = tmp_path / "p.sxp", tmp_path / "q.sxp"
    project.save(p)
    good = project.meta.to_payload()
    for bad in ({**good, "schema": "sx-project-v180/9"}, [], {**good, "syntheses": 5}):
        shutil.copy2(p, q)
        _set_meta(q, "v180", bad)
        with pytest.raises(ProjectError, match="syntheses"):
            Project.open(q)
    shutil.copy2(p, q)
    _set_meta(q, "version", 8)                                   # v1.9.0 successor edit: 7 is a format of this version
    raw = q.read_bytes()
    with pytest.raises(ProjectError, match="newer"):
        Project.open(q)
    assert q.read_bytes() == raw


@pytest.mark.parametrize("src,old", [(FORMAT3, 3), (FORMAT5, 5)], ids=["format3", "format5"])
def test_adding_a_synthesis_backs_up_the_older_file(src, old, tmp_path):
    from statexplore.core import persistence
    from statexplore.core.project import Project

    p = tmp_path / "old.sxp"
    shutil.copy2(src, p)
    raw = p.read_bytes()
    project = Project.open(p)
    _add_synthesis(project)
    project.save(p)
    assert persistence.file_version(p) == 6
    assert project.backup_path == tmp_path / f"old.v{old}-backup.sxp" and project.backup_path.read_bytes() == raw
    again = Project.open(p)
    assert len(again.meta) == 1 and again.sem.to_payload() == project.sem.to_payload()
    assert len(again.imputation_sets) == len(project.imputation_sets) and len(again.results) == len(project.results)
