"""v1.7.0 integration: the CFA / SEM page wiring of groups B / C / D / E (tracker A01 GUI side, B07, E01; review B
P2-3). Real lavaan fits through the page's background path (AppState.run_r).

* results: diagram (render_result with the project), three explanation levels (Intermediate default), narrative,
  the five R views and the publication export - each fed the PROJECT, so a previous result is labelled / refused;
* group B blocks rendered with their own tables (admissibility first), NOT INTERPRETABLE header, modification indices
  applied only with the explicit confirmation as a NEW model version, nested test of two versions (B07);
* group C: mediation builder -> named effects; bootstrap gated to the validated route, seed required;
* group D: measurement-quality tables, invariance runner with a partial release, latent-means gate, the multigroup
  listing labelled as a listing (not a comparison);
* A01: EFA -> CFA copy from the Factor Analysis page through the controller (explicit assignment);
* builder: treatment selector for regression-only variables.
"""
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("pytestqt")

from statexplore.analysis.sem import SemRefused, parse  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"


def _page(qtbot, ds):
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(Project(ds))
    p = SemPage(st)
    p.resize(1500, 950)
    return st, p


@pytest.fixture
def page(qtbot):
    st, p = _page(qtbot, import_file(INPUTS / "continuous.csv"))
    yield p
    st.dirty = False
    p.close()
    st.cleanup()


def _fit(qtbot, page):
    assert page.fit()
    qtbot.waitUntil(lambda: not page.ctl.fitting, timeout=300000)
    r = page.results.result
    assert r is not None and r.values["sem"]["state"] == "fitted", r.messages
    return r


def _wait(qtbot, box):
    qtbot.waitUntil(lambda: box.result is not None, timeout=300000)
    return box.result


@pytest.mark.r
def test_INTEG_E01_result_views_levels_rviews_diagram_and_publication(page, qtbot, tmp_path):
    from statexplore.export.bundle import ExportError

    c = page.ctl
    assert c.edit_syntax(CFA)
    r = _fit(qtbot, page)
    rep = page.results.report
    assert rep is not None and rep.level.currentData() == "intermediate"           # default level
    texts = {lv: rep.explanation_text(lv) for lv in ("beginner", "intermediate", "advanced")}
    assert all(t.startswith("# Explanation (") for t in texts.values()) and len(set(texts.values())) == 3
    assert "Currentness not checked" not in rep.narrative_text()                  # the project is passed
    assert set(rep.views) == {"complete", "educational", "visualization", "sensitivity", "design"}
    assert rep.views["complete"].available and "PREVIOUS RESULT" not in rep.views["complete"].text
    assert rep.png.startswith(b"\x89PNG")
    names = [t.name for t in page.results.tables]
    assert names[0] == "Admissibility" and any(n.startswith("Fit statistics") for n in names)                # group B's own tables
    assert any(n.startswith("Modification indices") for n in names)
    out = tmp_path / "pub"
    out.mkdir()
    assert page.results.pub_btn.isEnabled() and page.results.export_publication_to(out)
    # after a model edit: previous result -> views labelled, publication refused before writing
    assert c.edit_syntax(CFA + "a1 ~~ a2\n")
    c.select(c.slot.id)
    page.results.show_result(r)
    rep = page.results.report
    assert rep.views["complete"].text.startswith("# PREVIOUS RESULT") and "PREVIOUS RESULT" in rep.narrative_text()
    assert not page.results.pub_btn.isEnabled()
    stale = tmp_path / "stale"
    stale.mkdir()
    with pytest.raises(ExportError, match="sem.state.stale"):
        page.results.export_publication_to(stale)
    assert list(stale.iterdir()) == []


@pytest.mark.r
def test_INTEG_B_modification_needs_confirmation_and_creates_a_version_then_nested_test(page, qtbot):
    c = page.ctl
    assert c.edit_syntax(CFA)
    base_slot = c.slot
    r = _fit(qtbot, page)
    box = page.results.modification
    assert box is not None and box.rows and box.apply_btn.isEnabled()
    box.confirm.setChecked(False)
    assert box.apply_selected() is None and c.last_refusal.rid == "sem.cfa.modification_unconfirmed"
    assert c.slot is base_slot and len(c.slots()) == 1
    box.confirm.setChecked(True)
    new = box.apply_selected()
    assert new is not None and c.slot is new and len(c.slots()) == 2
    assert base_slot.fitted.result_id == r.id and base_slot.status(c.dataset).current      # fitted version kept
    assert new.model.meta["modifications"][-1]["from_result"] == r.id and new.fitted is None
    assert len(new.model.params) == len(base_slot.model.params) + 1
    _fit(qtbot, page)
    page.cmp_a.setCurrentIndex(page.cmp_a.findData(base_slot.id))              # restricted
    page.cmp_b.setCurrentIndex(page.cmp_b.findData(new.id))
    assert page.nested.run()
    res = _wait(qtbot, page.nested)
    assert res.kind == "sem_nested" and res.status.value in ("ok", "warning"), res.messages
    assert "LR chi-square difference" in page.nested.out.text()


def test_INTEG_B07_nested_needs_two_current_fits(page):
    c = page.ctl
    assert c.edit_syntax(CFA)
    a = c.slot
    b = c.compare_copy()
    assert not c.run_nested(a, b) and c.last_refusal.rid == "sem.nested.incompatible"


@pytest.mark.r
def test_INTEG_B06_not_interpretable_header_on_the_page(qtbot, tmp_path):
    from statexplore.analysis.sem import SemOptions

    st, page = _page(qtbot, import_file(INPUTS / "continuous.csv"))
    try:
        assert page.ctl.apply(parse(CFA + "A ~~ 1.2*B", SemOptions(scaling="unit_variance")), "syntax")
        _fit(qtbot, page)
        texts = [w.text() for w in page.results.scroll.widget().findChildren(type(page.results.banner))]
        assert any("NOT INTERPRETABLE" in t for t in texts)
        assert "NOT INTERPRETABLE" in page.results.report.narrative_text()
    finally:
        st.dirty = False
        page.close()
        st.cleanup()


def test_INTEG_C_mediation_builder_and_bootstrap_gate(qtbot, tmp_path):
    st, page = _page(qtbot, import_file(INPUTS / "paths.csv"))
    try:
        ds = page.ctl.dataset
        tc = [n for n in ("x", "m", "y") if ds.var(n).is_categorical]
        page.left.setCurrentIndex(2)
        mb = page.mediation
        mb.reload()
        mb.set_spec("x", ["m"], "y")
        if tc:                                             # explicit treatment through the builder options
            from statexplore.analysis.sem import SemOptions

            assert page.ctl.apply(parse("m ~ x\ny ~ m", SemOptions(treat_continuous=tuple(tc))), "syntax")
            mb.reload()
            mb.set_spec("x", ["m"], "y")
        assert mb.build()
        m = page.ctl.model
        assert {d.name for d in m.defined} >= {"ind_1", "direct", "total"}
        bb = page.bootstrap
        bb.reload()
        assert bb.route_reason() == "" and bb.apply_btn.isEnabled()
        bb.B.setValue(200)
        bb.seed.setText("")
        assert not bb.apply() and page.ctl.last_refusal.rid == "sem.bootstrap.seed_required"
        bb.seed.setText(str(2 ** 31))
        assert not bb.apply() and page.ctl.last_refusal.rid == "sem.options.unsupported"
        bb.seed.setText("20261224")
        assert bb.apply() and page.ctl.model.options.bootstrap == 200 and page.ctl.model.options.seed == 20261224
        assert page.ctl.apply_options("estimator", estimator="MLR") is False       # refused: bootstrap + MLR
        assert page.ctl.apply_options("bootstrap", bootstrap=0)
        assert page.ctl.apply_options("estimator", estimator="MLR")
        bb.reload()
        assert "not offered for estimator MLR" in bb.note.text() and not bb.apply_btn.isEnabled()
    finally:
        st.dirty = False
        page.close()
        st.cleanup()


@pytest.mark.r
def test_INTEG_D_invariance_runner_partial_release_and_multigroup_listing(page, qtbot):
    from statexplore.analysis.sem import SemOptions

    c = page.ctl
    assert c.apply(parse(CFA, SemOptions(group="group")), "syntax")
    r = _fit(qtbot, page)
    texts = " ".join(w.text() for w in page.results.scroll.widget().findChildren(type(page.results.banner)))
    assert "not a comparison of latent means" in texts and "Multigroup overview" in [t.name for t in
                                                                                     page.results.tables]
    assert any(t.name.startswith(("Measurement quality", "Reliability", "Composite", "Omega"))
               or "omega" in t.name.lower() for t in page.results.tables), [t.name for t in page.results.tables]
    inv = page.invariance
    inv.reload()
    assert inv.run_btn.isEnabled() and set(inv.steps) == {"configural", "metric", "scalar", "strict"}
    for i in range(inv.releases.count()):
        if inv.releases.item(i).text() == "A =~ a2":
            inv.releases.item(i).setSelected(True)
    assert inv.spec().releases == ("A =~ a2",)
    assert inv.run()
    res = _wait(qtbot, inv)
    assert res.kind == "sem_invariance" and res.status.value in ("ok", "warning"), res.messages
    names = [t.name for t in inv.tables]
    assert names[:2] == ["Invariance sequence", "Nested comparisons"] and "Latent mean differences" in names
    assert "A =~ a2" in inv.out.text() and r is not res


@pytest.mark.r
def test_INTEG_A01_efa_copy_from_the_factor_page_through_the_controller(qtbot):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.gui.sem.efa_copy import EfaCopyDialog

    st, page = _page(qtbot, import_file(INPUTS / "continuous.csv"))
    try:
        ds = st.dataset
        efa = run_analysis(st.r_session(), ds, BY_KEY["fa_efa"], {"items": ["a1", "a2", "a3", "b1", "b2", "b3"]},
                           {"n_factors": 2, "rotation": "oblimin"})[0]
        dlg = EfaCopyDialog(efa, ds)
        with pytest.raises(SemRefused) as e:                  # nothing chosen: never copied from the suggestion
            dlg.build()
        assert e.value.rid in ("sem.cfa.efa_copy_incomplete", "sem.cfa.efa_copy_invalid")
        dlg.use_suggestion()
        dlg.set_choice("b3", None)                           # explicit exclusion
        m = dlg.build()
        assert m.meta["efa_source"]["excluded"] == ["b3"]
        assert page.receive({"sem_model": m, "name": "CFA from EFA"})
        assert page.ctl.slot.name == "CFA from EFA" and page.ctl.model.model_hash() == m.model_hash()
        assert page.ctl.model.meta["efa_source"]["result_id"] == efa.id
    finally:
        st.dirty = False
        page.close()
        st.cleanup()


def test_INTEG_builder_treatment_selector_for_regression_only_variables(qtbot):
    st, page = _page(qtbot, import_file(INPUTS / "paths.csv"))
    try:
        b = page.builder
        b.add_regression("y", "m")
        b.add_regression("m", "x")
        b._render()
        rows = {b.path_treat.topLevelItem(i).data(0, 0x0100) for i in range(b.path_treat.topLevelItemCount())}
        assert rows == {"x", "m", "y"}
        b.set_treatment("x", "explicit")
        for n in ("m", "y"):
            b.set_treatment(n, "explicit" if page.ctl.dataset.var(n).is_categorical else "continuous")
        b.request_apply()
        m = page.ctl.model
        assert m is not None and "x" in m.observed()
        if page.ctl.dataset.var("x").is_categorical:          # the selector's explicit choice reached the model
            assert "x" in m.options.treat_continuous
        b.set_treatment("x", "undeclared")
        b.request_apply()
        if page.ctl.dataset.var("x").is_categorical:          # "not declared" is refused, the model is kept
            assert page.ctl.last_refusal is not None and "x" in page.ctl.model.options.treat_continuous
    finally:
        st.dirty = False
        page.close()
        st.cleanup()
