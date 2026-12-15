"""v1.6.0 SX151-KL-01 / CF-27: the collapsed-level read-time notice is shown in the Missing Data workspace (selected
imputation set details); the stored set, its manifest and its trust root are unchanged.

Fixture: the GENUINE v1.5.0 format-3 project tests/fixtures/v151/store_v150_format3 (text category `.id`). A v1.5.0
set whose descriptor collapsed a numeric-looking text level is simulated by re-sealing the same set with the `.id`
level set no longer listing one observed category (new set id; the original set is never modified). Oracle: the observed
categories of `.id` are recomputed here from the set's original frame (pandas), independently of the notice code."""
from __future__ import annotations

import copy
import shutil
import uuid
from pathlib import Path

import pytest

pytest.importorskip("pytestqt")

FIX = Path(__file__).parent / "fixtures" / "v151" / "store_v150_format3" / "project.sxp"


def _open(tmp_path):
    from statexplore.core.project import Project

    p = tmp_path / "p.sxp"
    shutil.copy(FIX, p)
    return Project.open(p)


def _collapsed_copy(proj):
    """A re-sealed copy of the fixture set whose `.id` levels omit one observed category (the v1.5.0 KL-01 shape)."""
    from statexplore.mi import store

    ps = proj.imputation_sets
    sid = next(iter(ps.entries))
    s = ps.get(sid)
    observed = sorted({x for x in s.original[".id"].dropna().tolist() if isinstance(x, str)})
    mf = copy.deepcopy(s.manifest)
    v = next(x for x in mf["variables"] if x["name"] == ".id")
    assert v["storage"] == "string" and sorted(v["levels"]) == observed        # the genuine set is complete
    dropped = observed[-1]
    # the level count stays (imputed level indices remain valid); one observed id is no longer listed, as when
    # v1.5.0 collapsed '01' / '1' into one stored id
    v["levels"] = [x if x != dropped else observed[0] for x in v["levels"]]
    mf["set_id"] = uuid.uuid4().hex
    bad = store.ImputationSet(manifest=mf, original=s.original, states=s.states, where=s.where, imputed=s.imputed,
                              chains=s.chains)
    ps.add(bad)
    return s, bad, dropped


def _page(proj, qtbot):
    from statexplore.gui.pages.missing_data import MissingDataPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(proj)
    page = MissingDataPage(st)
    qtbot.addWidget(page)
    return page


def _select(page, set_id):
    from PySide6.QtCore import Qt

    page._refresh_sets()
    for i in range(page.sets_table.rowCount()):
        if page.sets_table.item(i, 0).data(Qt.UserRole) == set_id:
            page.sets_table.selectRow(i)
            page.sets_table.setCurrentCell(i, 0)
            page._set_selected()
            return
    raise AssertionError("set not listed")


def test_SX151_KL_01_notice_shown_for_collapsed_level_set(qtbot, tmp_path):
    proj = _open(tmp_path)
    good, bad, dropped = _collapsed_copy(proj)
    sha_before = proj.imputation_sets.entries[good.set_id].manifest_sha256
    page = _page(proj, qtbot)
    _select(page, bad.set_id)
    text = page.set_info.toPlainText()
    assert "SX151-KL-01" in text and repr(dropped) in text and "The stored set is unchanged" in text
    # adverse / positive control: the genuine (complete) set shows no notice
    _select(page, good.set_id)
    assert "SX151-KL-01" not in page.set_info.toPlainText()
    # nothing stored changed (trust roots and manifests)
    assert proj.imputation_sets.entries[good.set_id].manifest_sha256 == sha_before
    assert proj.imputation_sets.get(bad.set_id).manifest == bad.manifest


def test_SX151_KL_01_genuine_v150_fixture_has_no_false_notice(qtbot, tmp_path):
    from statexplore.gui.pages.missing_data import MissingDataPage

    proj = _open(tmp_path)
    ps = proj.imputation_sets
    for sid in ps.entries:
        assert MissingDataPage._set_notices(ps.get(sid)) == []
