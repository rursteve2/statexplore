"""v1.9.0 shared parts: project format 7, backup, older files unchanged, and the fields for later Bayesian results (D7)."""
from __future__ import annotations

import copy
import sqlite3
from pathlib import Path

import pytest

from statexplore.core import persistence
from statexplore.core.project import PROJECT_VERSION_V190, Project
from statexplore.teaching_library import examples as X
from statexplore.teaching_library.datasets import to_dataset

pytestmark = pytest.mark.r


@pytest.fixture
def project(r_session, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    e = X.EXAMPLES["ex.D01"]
    ds = to_dataset(e.dataset, tmp_path / "ds")
    p = Project(ds)
    p.add_result(*run_analysis(r_session, ds, BY_KEY[e.key], e.variables, dict(e.options)))
    return p


def tables(path: Path) -> dict:
    con = sqlite3.connect(path)
    try:
        return {t: con.execute(f"SELECT * FROM {t}").fetchall() for t in ("meta", "variables", "results", "typed_results", "data")}
    finally:
        con.close()


def test_format_7_only_with_new_results_and_back(project, tmp_path):
    p = tmp_path / "p.sxp"
    project.save(p)
    assert persistence.file_version(p) == PROJECT_VERSION_V190 == 7
    again = Project.open(p)
    again.save(tmp_path / "q.sxp")
    assert tables(tmp_path / "q.sxp") == tables(p)
    again.results.clear()
    again.typed.clear()
    again.save(tmp_path / "r.sxp")
    assert persistence.file_version(tmp_path / "r.sxp") == 2


def test_an_older_file_gets_a_backup_before_the_new_format(project, tmp_path):
    old = Project(project.dataset)
    p = tmp_path / "old.sxp"
    old.save(p)
    before = p.read_bytes()
    q = Project.open(p)
    q.add_result(project.results[0])
    q.save(p)
    assert persistence.file_version(p) == 7 and q.backup_path is not None
    assert q.backup_path.read_bytes() == before and ".v2-backup" in q.backup_path.name


def test_a_later_bayesian_record_is_kept_explained_and_not_used(project, tmp_path):
    r = project.results[0]
    assert project.typed[r.id]["inference"] == {"framework": "frequentist", "interval": "confidence", "level": 0.95, "prior": None, "engine": None}
    rec = copy.deepcopy(project.typed[r.id])
    rec["inference"] = {"framework": "bayesian", "interval": "credible", "level": 0.95, "prior": "normal(0, 1)", "engine": "future 1.0", "draws": 4000}
    project.typed[r.id] = rec
    got, why = project.typed_record(r)
    assert got is None and "bayesian inference" in why and "normal(0, 1)" in why and "kept unchanged" in why
    p = tmp_path / "b.sxp"
    project.save(p)
    assert Project.open(p).typed[r.id] == rec
