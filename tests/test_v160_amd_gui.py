"""v1.6.0 workstream V - GUI of V01-V04: the Structured Model Discovery workspace (roster search, validation with
grouped / time-aware targets, visible typed refusals, transfer to the structured builders after confirmation with the
exact model). Numbers: test_v160_amd_search.py / _validation.py / _leakage.py."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

from statexplore.core.importers import import_file

pytestmark = pytest.mark.r
FIX = Path(__file__).parent / "fixtures" / "v160" / "PF125_amd_group_time"


class _Host:
    def __init__(self, state, page):
        self.state, self.page = state, page


@pytest.fixture
def window(qtbot, tmp_path):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    from statexplore.gui.pages.amd_structured import StructuredDiscoveryPage
    from statexplore.gui.state import AppState

    st = AppState()
    page = StructuredDiscoveryPage(st)
    qtbot.addWidget(page)
    yield _Host(st, page)
    st.wait_idle(120000)
    st.dirty = False
    st.shutdown_r()


def _project(window, tmp_path, name, ids):
    from statexplore.core.project import Project

    p = tmp_path / name
    shutil.copyfile(FIX / name, p)
    ds = import_file(p)
    for c in ds.variables:
        ds.set_variable_field(c, "measure", "nominal" if c in ids else "continuous")
    window.state.set_project(Project(ds))
    return window.page


def _set(combo, data):
    i = combo.findData(data)
    assert i >= 0, data
    combo.setCurrentIndex(i)


def _growth(page):
    _set(page.roster, "growth")
    _set(page.outcome, "y")
    _set(page.subject, "subj")
    _set(page.time, "time")
    page.units.setText("visits")
    page.covariates.set_selected(["trt", "w"])
    page.forms.set_keys(["linear", "quadratic"])
    page.random_growth.set_keys(["intercept", "linear"])
    page.residuals.set_keys([None])
    _set(page.method, "ML")


def test_V01_V04_page_registration_and_visible_refusals(window, tmp_path):
    from statexplore.extensions import ws_amd

    assert [(p.title, p.factory, p.after) for p in ws_amd.GUI_PAGES] == [
        ("Structured Model Discovery", "statexplore.gui.pages.amd_structured:StructuredDiscoveryPage",
         "Automated Model Discovery")]
    page = _project(window, tmp_path, "long_gauss.csv", {"subj", "trt"})
    ids = page.note.ids()
    assert {"v01.amd.auto_alter", "v04.causal_claim", "amd.validation.survey", "v02.cv.leakage"} <= set(ids)
    for w in (page.auto_simplify, page.causal, page.survey, page.rowsplit):
        assert not w.isEnabled() and "[" in w.accessibleDescription()
    assert not page.val_btn.isEnabled() and not page.transfer_btn.isEnabled()      # nothing to validate yet
    # a cross-engine roster is refused before anything runs, with id, reason and alternative
    _growth(page)
    page.random_growth.set_keys(["intercept", "none"])
    page.residuals.set_keys([None, "ar1"])
    page._run_search()
    txt = page.output.toPlainText()
    assert "v01.amd.incompatible_likelihood" in txt and "Supported alternative" in txt
    assert window.state.project.results == []


def test_V01_V02_V04_search_validate_and_transfer(window, qtbot, tmp_path):
    page = _project(window, tmp_path, "long_gauss.csv", {"subj", "trt"})
    _growth(page)
    page._run_search()
    qtbot.waitUntil(lambda: page.search is not None, timeout=180000)
    assert "Search roster" in page.output.toPlainText() and "Ranking" in page.output.toPlainText()
    assert page.val_btn.isEnabled() and page.transfer_btn.isEnabled()
    rec = page.search.values["search"]
    assert rec["ranking"]["selected"] is not None
    # validation: whole pipeline, new subjects
    _set(page.target, "cluster")
    _set(page.pipeline, "pipeline")
    page.k.setValue(5)
    page.seed.setValue(125)
    page._run_validation()
    qtbot.waitUntil(lambda: page.validation is not None, timeout=180000)
    v = page.validation.values["validation"]
    assert v["counts"]["scored"] == 5 and "Held-out metrics" in page.output.toPlainText()
    # singleton folds refused visibly before fitting
    page.k.setValue(40)
    page._run_validation()
    assert "v02.cv.singleton_folds" in page.output.toPlainText()
    # transfer to the longitudinal builder: exact model, provenance, the search unchanged
    from statexplore.discovery import amd16 as A
    from statexplore.gui.pages.long_builder import LongBuilderPage

    target = LongBuilderPage(window.state)
    qtbot.addWidget(target)
    before = page.search.to_dict()
    tr = A.confirm(page.transfer_record(), True)
    m = page.transfer_to(target, tr)
    assert m is not None and A.model_digest(m) == tr["model_digest"]
    assert A.model_digest(target.model()[0]) == tr["model_digest"]
    assert "Transferred from structured model discovery" in target.output.toPlainText()
    assert page.search.to_dict() == before
    # the uncorrelated growth slope cannot be held by the longitudinal builder: refused, nothing kept silently
    import dataclasses
    bad_m = dataclasses.replace(m, random=(dataclasses.replace(m.random[0], correlated=False),))
    bad = dict(tr, model=bad_m.to_dict(), model_digest=A.model_digest(bad_m))
    assert page.transfer_to(target, bad) is None
    assert "v04.hidden_fallback" in page.output.toPlainText()


def test_V04_transfer_guided_count_candidate_to_structured_builder(window, qtbot, tmp_path):
    from statexplore.discovery import amd16 as A
    from statexplore.gui.pages.mixed_builder import MixedBuilderPage

    page = _project(window, tmp_path, "long_count.csv", {"subj", "trt"})
    _set(page.roster, "guided")
    _set(page.outcome, "count")
    _set(page.subject, "subj")
    _set(page.time, "time")
    page.covariates.set_selected(["trt"])
    page.families.set_keys(["poisson", "nb2"])
    page.random_guided.set_keys(["intercept"])
    page._run_search()
    qtbot.waitUntil(lambda: page.search is not None, timeout=180000)
    tr = A.confirm(page.transfer_record(), True)
    target = MixedBuilderPage(window.state)
    qtbot.addWidget(target)
    m = page.transfer_to(target, tr)
    assert m is not None and A.model_digest(m) == tr["model_digest"] and m.family in ("poisson", "nb2")
    assert A.model_digest(target.model()) == tr["model_digest"]
