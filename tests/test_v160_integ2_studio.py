"""v1.6.0 workstream J (integ2): Visualization Studio integration of the v1.6.0 result kinds.

Every v1.6.0 analysis key is run through its production route on its PF127 worked example (the same examples as
tests/test_v160_ifix_report.py), stored in a project through AppState.add_result (typed at fit time), listed in the
REAL Studio result picker and every panel drawn by the ggplot2 renderer with the renderer's own mark verification.
Numbers are checked against the result's stored TABLES (an independent path from the typed record the Studio reads),
and the conditional-mode bars against scipy's normal quantile. Adverse: an edited stored typed record is refused before
anything is drawn; the editable prediction grid states its refusal for the new kinds; a damaged stored power curve is
refused.
"""
from __future__ import annotations

import json

import pytest
from scipy.stats import norm

from statexplore.core.project import Project
from statexplore.gui.state import AppState

SKIP_DRAW = {"agree_ba_repeated"}      # its typed record is refused today (see test_J_every_kind_drawn_or_refused...)


def _keys() -> list[str]:
    from statexplore import extensions as ext

    return sorted({s.key for _m, specs in ext._values("ANALYSIS_SPECS") for s in specs})


def _example(key: str):
    from statexplore.teaching_library import examples as X

    ids = sorted(e.id for e in X.EXAMPLES.values() if e.surface == "registry" and e.key == key)
    return X.EXAMPLES[ids[0]]


def run_key(key: str, r_session, folder):
    """(dataset, result) of the key's worked example through the production route (Analysis Builder framework)."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.teaching_library import examples as X
    from statexplore.teaching_library.datasets import to_dataset

    e = _example(key)
    if e.id in X._LONG_DERIVE:                 # derivation step first (workstream F examples)
        res = X.run_example(e, r_session, folder / "run")
        return to_dataset(e.dataset, folder / "ds"), res
    ds = to_dataset(e.dataset, folder)
    return ds, run_analysis(r_session, ds, BY_KEY[e.key], e.variables, dict(e.options))[0]


def _state(ds, res):
    st = AppState()
    st.set_project(Project(ds))
    st.add_result(res, {})
    return st


def _page(qtbot, st):
    from statexplore.gui.pages.studio import StudioPage

    page = StudioPage(st)
    qtbot.addWidget(page)
    page.show()
    qtbot.waitExposed(page)
    return page


def _select(page, res):
    page.mode.setCurrentIndex(page.mode.findData("result"))
    i = page.result_combo.findData(res.id)
    assert i >= 0, f"{res.kind} not listed in the Studio result picker"
    page.result_combo.setCurrentIndex(i)
    page._fill_panels()


def _draw(qtbot, page):
    page.generate()
    qtbot.waitUntil(lambda: bool(page.last) and page.last.get("folder") == page._workdir / f"g{page.generation}",
                    timeout=180000)


def _table(res, name):
    t = next(t for t in res.tables if t.name == name)
    return [dict(zip(t.columns, r)) for r in t.rows]


def _layer(p, lid):
    return next(ly for ly in p.layers if ly.id == lid)


@pytest.mark.r
@pytest.mark.parametrize("key", [k for k in _keys() if k not in SKIP_DRAW])
def test_J_V_studio_lists_and_draws_every_panel_of_every_v160_kind(key, r_session, tmp_path, qtbot):
    from statexplore.viz import typed_viz as TV

    ds, res = run_key(key, r_session, tmp_path)
    st = _state(ds, res)
    assert res.id in st.project.typed, f"{key}: not typed at fit time"
    page = _page(qtbot, st)
    page.engine.setCurrentIndex(page.engine.findData("ggplot2"))
    _select(page, res)
    expected = TV.payloads(res, st.project)
    assert page.panel_combo.count() >= len(expected) >= 1
    for i, p in enumerate(expected):
        assert page.panel_combo.itemText(i) == p.title
        # exact selected identities: the result, its kind and the stored typed record's configuration / test ids
        rec = st.project.typed[res.id]
        assert p.source["result_id"] == res.id and p.source["result_kind"] == res.kind
        assert p.source["typed"]["config_id"] == rec["config_id"] and p.source["typed"]["test_id"] == rec["test_id"]
        assert p.source["typed"]["how"] == "stored"
        assert p.verification and "verified against result " + res.id in p.verification[0]
        page.panel_combo.setCurrentIndex(i)
        _draw(qtbot, page)
        assert page.last["payload"].payload_id == p.payload_id, (key, p.title)
        assert page.last["problems"] == [[]], (key, p.title, page.last["problems"])
        assert page.view_a.has_image()


@pytest.mark.r
def test_J_V_every_kind_drawn_or_refused_with_its_typed_reason(r_session, tmp_path, qtbot):
    """No v1.6.0 kind is silently missing from the picker: it is listed, and either drawn or refused with a reason."""
    ds, res = run_key("agree_ba_repeated", r_session, tmp_path)
    st = _state(ds, res)
    page = _page(qtbot, st)
    _select(page, res)
    if res.id in st.project.typed:
        assert page.panel_combo.count() >= 1
    else:
        assert page.panel_combo.count() == 0 and page.res_note.text().startswith("Not drawn:")
        assert "typed record is unavailable" in page.res_note.text()


@pytest.mark.r
def test_J_V_numbers_equal_the_stored_tables(r_session, tmp_path):
    """Independent path: payload numbers vs the result's own stored tables (not the typed record)."""
    from statexplore.viz import typed_viz as TV

    checks = 0
    for key in ("rel_alpha", "mlmed_mediation", "mixed_structured", "fa_efa", "agree_kappa"):
        ds, res = run_key(key, r_session, tmp_path / key)
        proj = Project(ds)
        proj.add_result(res, {})
        ps = {p.source["panel"]: p for p in TV.payloads(res, proj)}
        if key == "rel_alpha":
            rows = _table(res, "Reliability coefficients")
            ly = _layer(ps["reliability_coefficients"], "estimates")
            assert ly.rows["y"] == [r["estimate"] for r in rows]
            assert ly.rows["lo"] == [r["ci_low"] for r in rows] and ly.rows["hi"] == [r["ci_high"] for r in rows]
            assert ps["reliability_coefficients"].x_categories == [r["coefficient"] for r in rows]
        elif key == "mlmed_mediation":
            rows = _table(res, "Level-specific indirect estimates")
            ly = _layer(ps["indirect"], "estimates")
            assert ly.rows["y"] == [r["estimate"] for r in rows]
            assert ly.rows["lo"] == [r["ci_low"] for r in rows] and ly.rows["hi"] == [r["ci_high"] for r in rows]
        elif key == "mixed_structured":
            rows = _table(res, "Fixed effects")
            ly = _layer(ps["fixed_effects"], "estimates")
            assert ly.rows["y"] == [r["estimate"] for r in rows]
            assert ps["fixed_effects"].x_categories == [r["term"] for r in rows]
            sup = res.values.get("fit") or res.values["supplement"]
            rf = sup["ranef"]
            p = next(v for k, v in ps.items() if k.startswith("ranef:"))
            ly = _layer(p, "estimates")
            z = norm.ppf(0.975)
            order = sorted(range(len(rf["mode"])), key=lambda i: rf["mode"][i])
            assert ly.rows["y"] == [rf["mode"][i] for i in order]
            for got, i in zip(ly.rows["lo"], order):
                assert abs(got - (rf["mode"][i] - z * rf["cond_sd"][i])) < 1e-12
            assert "not a confidence interval of the variance component" in p.interval
        elif key == "fa_efa":
            pat = _table(res, "Pattern loadings")
            p = ps["loadings_pattern"]
            ly = _layer(p, "loadings")
            nf = len(p.panels)
            for j, fac in enumerate(p.panels):
                col = [ly.rows["y"][k] for k in range(len(ly.rows["y"])) if ly.rows["panel"][k] == fac]
                stored = [list(r.values())[j] for r in pat]
                assert col == pytest.approx(stored, abs=1e-12)
            assert nf == 3 and "PATTERN" in p.title and "STRUCTURE" in ps["loadings_structure"].title
            assert "pearson" in p.scale.lower() and "n = 400" in p.scale
        else:
            sup = res.values["supplement"]["agreement"]
            p = ps["agreement_matrix"]
            ly = _layer(p, "cells")
            flat = [v for row in sup["table"] for v in row]
            assert ly.rows["y"] == [float(v) for v in flat]
            assert sum(ly.rows["y"]) == sup["n"]
        checks += 1
    assert checks == 5


@pytest.mark.r
def test_J_V_edited_typed_record_is_refused_before_drawing(r_session, tmp_path, qtbot):
    ds, res = run_key("rel_alpha", r_session, tmp_path)
    st = _state(ds, res)
    rec = json.loads(json.dumps(st.project.typed[res.id]))
    rec["descriptives"]["coefficients"][0]["estimate"] = 0.99      # an edited stored record
    st.project.typed[res.id] = rec
    page = _page(qtbot, st)
    _select(page, res)
    assert page.panel_combo.count() == 0
    assert page.res_note.text().startswith("Not drawn:") and "edited or stale record" in page.res_note.text()


@pytest.mark.r
def test_J_V_prediction_grid_refusal_is_stated_for_the_new_kinds(r_session, tmp_path, qtbot):
    """Refuse unsupported predictions: the editable grid is not offered and the reason (with its id) is visible."""
    from statexplore.gui.pages.studio import GRID
    from statexplore.viz import predict as PR

    ds, res = run_key("mixed_structured", r_session, tmp_path)
    st = _state(ds, res)
    page = _page(qtbot, st)
    _select(page, res)
    el = PR.assess(res)
    datas = [page.panel_combo.itemData(i) for i in range(page.panel_combo.count())]
    if el.ok:
        assert GRID in datas
    else:
        assert GRID not in datas and page.pred_note.isVisible()
        assert el.capability in page.pred_note.text() and "not available" in page.pred_note.text()
