"""Alpha.6 workstream D: AUD19-04 (owner decision 4) - centred numeric time is the default for NEW non-transferred
quadratic fits on the Mixed page; the API / stored / transferred specifications keep raw time."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402


def _load(tmp_path, df, name="cal.csv"):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("year", "y"):
        ds.set_variable_field(v, "measure", "continuous")
    return ds


def _calendar(tmp_path, offset=0):
    rng = np.random.default_rng(19)
    n, years = 30, np.arange(2000, 2012, 2)
    ids, yr = np.repeat(np.arange(1, n + 1), len(years)), np.tile(years, n)
    y = 20 + rng.normal(0, 1, n).repeat(len(years)) + 0.5 * (yr - 2006) - 0.08 * (yr - 2006) ** 2 + \
        rng.normal(0, 1, len(yr))
    return _load(tmp_path, pd.DataFrame({"id": ids, "year": yr - offset, "y": y.round(4)}))


def _page(qtbot, tmp_path, offset=0):
    from statexplore.core.project import Project
    from statexplore.gui.pages.mixed import MixedPage
    from statexplore.gui.state import AppState

    st = AppState()
    page = MixedPage(st)
    qtbot.addWidget(page)
    st.set_project(Project(_calendar(tmp_path, offset)))
    for combo, v in ((page.outcome, "y"), (page.idv, "id"), (page.time, "year")):
        combo.setCurrentIndex(combo.findData(v))
    return page


def _set_type(page, t):
    page.time_type.setCurrentIndex(page.time_type.findData(t))


def test_aud19_04_api_default_stays_raw_for_stored_and_frozen_specs():
    from statexplore.analysis import mixed

    s = mixed.MixedSpec(outcome="y", id="id", time="year", time_type="quadratic")
    assert s.centre_time is False and s.to_dict()["centre_time"] is False      # frozen / stored specs keep raw time
    assert not mixed.centred(s)


def test_aud19_04_new_quadratic_fit_defaults_to_centred_time(qtbot, tmp_path):
    page = _page(qtbot, tmp_path)
    _set_type(page, "continuous")
    assert page.centre_time_chk.isEnabled() and not page._spec().centre_time        # linear: raw by default
    _set_type(page, "quadratic")
    assert page.centre_time_chk.isChecked() and page._spec().centre_time             # NEW quadratic: centred (red on a5)
    _set_type(page, "categorical")
    assert not page._spec().centre_time                                                 # no polynomial to centre
    _set_type(page, "quadratic")
    assert page._spec().centre_time


def test_aud19_04_raw_time_option_is_kept_after_the_user_unticks(qtbot, tmp_path):
    page = _page(qtbot, tmp_path)
    _set_type(page, "quadratic")
    page.centre_time_chk.click()                                                       # the user chooses raw time
    assert not page._spec().centre_time
    _set_type(page, "continuous")
    _set_type(page, "quadratic")
    assert not page._spec().centre_time                                                 # the explicit choice is kept


def test_aud19_04_transferred_raw_quadratic_keeps_its_recorded_setting_and_lineage(qtbot, tmp_path):
    from statexplore.analysis import mixed

    page = _page(qtbot, tmp_path)
    origin = mixed.MixedSpec(outcome="y", id="id", time="year", time_type="quadratic", source="Discovery candidate 1")
    spec = mixed.MixedSpec(**{**origin.to_dict()})
    spec.origin = origin.to_dict()
    page.load_spec(spec)
    assert not page._spec().centre_time and page._spec().to_dict() == spec.to_dict()   # recorded raw time kept
    assert "Unchanged" in page.lineage.text()
    _set_type(page, "continuous")                                                      # editing never applies a default
    _set_type(page, "quadratic")
    assert not page._spec().centre_time
    page.centre_time_chk.click()                                                       # user centres the transfer:
    assert page._spec().centre_time and "time centring" in page.lineage.text()          # an explicit modification
    assert "Modified" in page.lineage.text()
    page.return_to_origin()
    assert not page._spec().centre_time and "Unchanged" in page.lineage.text()


def test_aud19_04_restored_form_keeps_saved_raw_quadratic(qtbot, tmp_path):
    from statexplore.analysis import mixed

    page = _page(qtbot, tmp_path)
    saved = mixed.MixedSpec(outcome="y", id="id", time="year", time_type="quadratic").to_dict()
    saved.pop("centre_time")                                                           # a pre-alpha.5 saved form
    page.restore_form({"spec": saved, "fitted": None})
    assert page._spec().centre_time is False
    # a new project resets to the new-model default
    page._new_project()
    for combo, v in ((page.outcome, "y"), (page.idv, "id"), (page.time, "year")):
        combo.setCurrentIndex(combo.findData(v))
    _set_type(page, "continuous")
    _set_type(page, "quadratic")
    assert page._spec().centre_time


@pytest.mark.r
def test_aud19_04_default_centred_fit_equals_raw_fit_where_structures_are_equivalent(qtbot, tmp_path, r_session):
    """The GUI default request (centred) and the raw polynomial are the SAME model for the same random/residual
    structure: equal logLik, highest-order coefficient and original-scale predictions. No equivalence is claimed across
    different random-effects structures. Time 0..10 keeps the RAW design well conditioned, so the comparison measures
    the reparametrization, not the raw fit's rounding (calendar years are checked against a hand-centred oracle in
    test_a5_teach)."""
    from statexplore.analysis import mixed
    from statexplore.core.schema import Status

    page = _page(qtbot, tmp_path, offset=2000)
    _set_type(page, "quadratic")
    page.random.setCurrentIndex(page.random.findData("intercept"))
    cen = page._spec()
    assert cen.centre_time
    raw = mixed.MixedSpec(**{**cen.to_dict(), "centre_time": False})
    ds = page.state.dataset
    rc, _ = mixed.run(r_session, ds, cen)
    rr, _ = mixed.run(r_session, ds, raw)
    assert rc.status is Status.OK and rr.status in (Status.OK, Status.WARNING), (rc.messages, rr.messages)

    def tab(res, name):
        t = next(t for t in res.tables if t.name == name)
        return t.columns, t.rows

    fc, fr = tab(rc, "Model fit")
    rc_fit, rr_fit = dict(zip(fc, fr[0])), dict(zip(*[tab(rr, "Model fit")[0], tab(rr, "Model fit")[1][0]]))
    assert rc_fit["logLik"] == pytest.approx(rr_fit["logLik"], rel=1e-8)
    bc = [r[1] for r in tab(rc, "Fixed effects")[1]]
    br = [r[1] for r in tab(rr, "Fixed effects")[1]]
    assert bc[-1] == pytest.approx(br[-1], rel=1e-5)                       # quadratic coefficient: invariant
    c = rc.values["time_transform"]["centre"]
    assert bc[1] == pytest.approx(br[1] + 2 * br[2] * c, rel=1e-5)          # linear coefficient = raw slope AT the centre
    assert "intercept is the expected outcome" in rc.values["time_transform"]["note"]
    cols, rows = tab(rc, "Population-level trajectory")
    cols2, rows2 = tab(rr, "Population-level trajectory")
    pc = {r[cols.index("year")]: r[cols.index("predicted")] for r in rows}
    pr = {r[cols2.index("year")]: r[cols2.index("predicted")] for r in rows2}
    assert pc.keys() == pr.keys() and all(pc[k] == pytest.approx(pr[k], rel=1e-6) for k in pc)   # original time scale
    assert "time_transform" not in rr.values and "poly(sx_time, 2, raw = TRUE)" in rr.script     # raw option intact
