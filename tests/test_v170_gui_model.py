"""v1.7.0 workstream gui (group A interface, OWN-170-02; tracker A02 / A03 GUI side): the CFA / SEM page
(gui/sem) -- guided builder, editable diagram and synchronized syntax over ONE SemModel, typed refusals that keep the
previous valid model, undo / redo, compare copies, stale-result labelling and export refusal, preflight, project
save / reopen of the page state and the MainWindow registration. No R here (the R-backed fit / cancel / export route
is tests/test_v170_gui_fit.py).

Oracles: hand-written expected models (parsed by the foundation's allowlist parser, whose own round trip is tested
in test_v170_sem_infra.py), refusal ids declared in analysis/sem/refusals.py, the owner fixture README counts
(missing.csv: listwise 1,080 rows, 540 per group) and the foundation's state.py fitted-state rules.
"""
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("pytestqt")

from statexplore.analysis.sem import Param, SemRefused, emit, parse  # noqa: E402
from statexplore.analysis.sem.binding import data_identity  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
SEM = CFA + "B ~ A\n"


def _state(name: str = "continuous.csv"):
    from statexplore.gui.state import AppState

    st = AppState()
    st.set_project(Project(import_file(INPUTS / name)))
    return st


@pytest.fixture
def page(qtbot):
    from statexplore.gui.sem.page import SemPage

    st = _state()
    p = SemPage(st)
    p.resize(1500, 950)
    yield p
    st.dirty = False
    p.close()
    st.cleanup()


def _hash(page) -> str:
    return page.ctl.model.model_hash()


def _fake_fit(page, blocks=None):
    """Engine output stand-in (no R) delivered through the controller's real completion path: a fitted contract of
    exactly the current model and data, as engine.fit returns it."""
    m, ds = page.ctl.model, page.ctl.dataset
    r = AnalysisResult(kind="sem", title="stand-in fit", engine=EngineInfo("R", "test stand-in"), script="",
                       inputs={"analysis": "sem"}, status=Status.OK)
    r.values["sem"] = {"schema": "sx-sem-result/1", "state": "fitted", "model": m.to_dict(),
                       "model_hash": m.model_hash(), "data_identity": data_identity(ds), "options": m.options.to_dict(),
                       "sample": {"analysis_n": len(ds.raw)},
                       "blocks": blocks if blocks is not None else {
                           "parameters": [{"lhs": "A", "op": "=~", "rhs": "a1", "est": 1.0, "se": 0.0}],
                           "fit_basic": {"chisq": 3.25, "df": 8}, "broken": {"error": "stand-in block failure"}}}
    page.ctl.fitting = True
    page.ctl._fit_done((r, {}), page.ctl.slot, m)
    return r


# ---- A03: one model across builder, diagram and syntax ------------------------------------------------------------------

def test_GUI_A03_builder_to_model_syntax_and_diagram(page):
    b = page.builder
    b.add_factor("A", ["a1", "a2", "a3"])
    b.add_factor("B", ["b1", "b2", "b3"])
    b.add_regression("B", "A")
    b.add_covariance("a1", "b1")
    b.request_apply()
    expected = parse(SEM + "a1 ~~ b1\n")
    m = page.ctl.model
    assert m.params == expected.params and m.options == expected.options
    assert page.syntax.editor.toPlainText() == emit(m)                     # syntax shows the emitted allowlist text
    d = page.diagram
    assert {n: d.nodes[n].kind for n in d.nodes} == {"A": "latent", "B": "latent", **{x: "observed" for x in
                                                     ("a1", "a2", "a3", "b1", "b2", "b3")}}
    assert sorted(e.key for e in d.edges) == sorted(p.key() for p in m.params if not (p.op == "~~" and p.lhs == p.rhs))
    assert {e.kind for e in d.edges if e.key == ("~~", "a1", "b1")} == {"cov"}
    from statexplore.gui.sem.diagram import ResidualItem

    res = [it.node.name for it in d.scene.items() if isinstance(it, ResidualItem)]
    assert sorted(res) == sorted(m.endogenous())                           # explicit residuals: 6 indicators + B
    # builder -> model -> builder is lossless; re-applying an unchanged builder is no edit (no undo step, no stale)
    h, undo = _hash(page), len(page.ctl.slot.undo_stack)
    b.load_model()
    b.request_apply()
    assert _hash(page) == h and len(page.ctl.slot.undo_stack) == undo


def test_GUI_A03_diagram_to_model(page):
    d = page.diagram
    d.add_variable("a1")                                  # placed on the canvas, not in the model yet
    assert d.pending == ["a1"] and d.nodes["a1"].kind == "pending" and page.ctl.model is None
    assert d.add_factor("A", ["a1", "a2", "a3"])
    assert d.pending == [] and d.nodes["a1"].kind == "observed"           # joined the model when connected
    assert d.add_factor("B", ["b1", "b2", "b3"])
    d.select("A", "B")                                    # first selected = source
    assert d.connect_selected("~")
    assert page.ctl.model.params == parse(SEM).params
    assert page.syntax.editor.toPlainText() == emit(parse(SEM))
    # covariance and delete through the diagram edit the same model
    assert d.connect("~~", "a2", "b2")
    assert ("~~", "a2", "b2") in {p.key() for p in page.ctl.model.params}
    d.select_edge(("~~", "a2", "b2"))
    assert d.delete_selected()
    assert page.ctl.model.params == parse(SEM).params
    d.add_variable("b3")                                  # already in the model: nothing to place
    assert d.pending == []


def test_GUI_A03_syntax_to_model_builder_keeps_modifiers(page):
    text = "A =~ a1 + l2*a2 + a3\nB =~ b1 + b2 + 0.5*b3\nB ~ A\na1 ~~ a1\n"
    assert page.syntax.editor is not None
    page.syntax.editor.setPlainText(text)
    assert page.syntax.apply()
    m = page.ctl.model
    assert m.params == parse(text).params
    assert m.meta["source_syntax"] == text                                # the text exactly as typed is preserved
    # the builder does not show labels / fixed values / variances: applying it keeps them exactly
    page.builder.load_model()
    assert page.builder.draft.factors == [("A", ["a1", "a2", "a3"]), ("B", ["b1", "b2", "b3"])]
    page.builder.request_apply()
    assert _hash(page) == m.model_hash()
    # diagram shows the modifiers on their paths
    lab = {e.key: e.text for e in page.diagram.edges}
    assert lab[("=~", "A", "a2")] == "l2" and lab[("=~", "B", "b3")] == "0.5"


def test_GUI_A03_original_labels_preserved_and_unusual_names_escaped(page):
    ds = page.ctl.dataset
    ds.set_variable_field("a1", "display_name", "Item one")
    page.state.notify_metadata_changed()
    assert page.ctl.edit_syntax("A =~ `Item one` + a2 + a3\n")             # display name resolves to the column
    m = page.ctl.model
    assert m.params[0] == Param("=~", "A", "a1")                           # model holds the immutable column name
    assert page.diagram.nodes["a1"].text == "Item one"                     # the diagram shows the user's label
    assert "a1" in page.diagram.nodes["a1"].toolTip()
    row = next(r for r in range(page.builder.vars.rowCount()) if page.builder.vars.item(r, 0).text() == "a1")
    assert page.builder.vars.item(row, 1).text() == "Item one"


def test_GUI_A03_reverse_scored_mapping_shown(qtbot):
    from statexplore.core.derive import DerivedSpec
    from statexplore.gui.sem.builder import reverse_text
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.sem.preflight_panel import preflight_html

    st = _state("ordinal.csv")
    try:
        ds = st.dataset
        from statexplore.core.variables import Measure

        ds.add_derived(DerivedSpec("a1r", "reverse", ["a1"], {"min": 1, "max": 5}), confirmed=True)
        for n in ("a2", "a3"):                     # imported as nominal codes: declared continuous scores here
            ds.set_variable_field(n, "measure", Measure.CONTINUOUS)
        st.notify_metadata_changed()
        p = SemPage(st)
        assert reverse_text(ds, "a1r").startswith("reverse-scored from a1 (1 + 5 - x)")
        assert reverse_text(ds, "a2") == "raw"
        assert p.ctl.edit_syntax("A =~ a1r + a2 + a3\n")
        out = preflight_html(ds, p.ctl.model)
        assert "Raw / reverse-scored mapping" in out and "min + max - x from a1" in out
        p.close()
    finally:
        st.dirty = False
        st.cleanup()


# ---- A02: refusals keep the previous valid model --------------------------------------------------------------------------

@pytest.mark.parametrize("text, rid", [
    ("A =~ a1 + a2\nx <- 1\n", "sem.syntax.free_form"),                     # R code is never accepted
    ("A =~ a1 + a2 +\n", "sem.syntax.parse_error"),
    ("A =~ a1 + a2 + a3\na1 | t1\n", "sem.syntax.operator_not_allowed"),
    ("A =~ a1 + a2 + a3\nA ~ B\nB =~ b1 + b2\nB ~ A\n", "sem.model.nonrecursive"),     # cycle
    ("a1 =~ a2 + a3\n", "sem.model.ambiguous_name"),                        # factor named like a variable
    ("A =~ a1 + a2 + nosuch\n", "sem.model.unknown_name"),                  # variable names validated separately
    ("A =~ a1 + a2 + id\n", "sem.model.id_as_indicator"),                   # numeric ID column
    ("A =~ a1 + a2 + group\n", "sem.model.nominal_indicator"),              # group column (text)
    ("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\nb3 ~ A:B\n", "sem.model.latent_interaction"),
])
def test_GUI_A02_syntax_refusal_keeps_previous_model(page, text, rid):
    from statexplore.analysis.sem.refusals import definitions

    assert rid in definitions()
    assert page.ctl.edit_syntax(SEM)
    h, undo, shown = _hash(page), len(page.ctl.slot.undo_stack), page.syntax.editor.toPlainText()
    page.syntax.editor.setPlainText(text)
    assert not page.syntax.apply()
    e = page.ctl.last_refusal
    assert isinstance(e, SemRefused) and e.rid == rid, (e.rid if e else None)
    assert _hash(page) == h and len(page.ctl.slot.undo_stack) == undo     # previous valid model intact
    assert rid in page.syntax.status.text() and "previous valid model is unchanged" in page.syntax.status.text()
    assert page.syntax.editor.toPlainText() == text                        # the typed text stays for correction
    assert sorted(e.key for e in page.diagram.edges) == sorted(p.key() for p in parse(SEM).params)
    page.syntax.show_model()
    assert page.syntax.editor.toPlainText() == shown


def test_GUI_A02_diagram_and_builder_refusals_keep_previous_model(page):
    assert page.ctl.edit_syntax(SEM)
    h = _hash(page)
    d = page.diagram
    assert not d.connect("~", "B", "A")                                     # A ~ B closes a cycle
    assert page.ctl.last_refusal.rid == "sem.model.nonrecursive"
    assert not d.connect("=~", "A", "id")                                   # ID column as an indicator
    assert page.ctl.last_refusal.rid == "sem.model.id_as_indicator"
    assert not d.connect("~", "a1", "a1")                                   # self loop
    assert page.ctl.last_refusal.rid == "sem.model.nonrecursive"
    assert _hash(page) == h
    assert sorted(e.key for e in d.edges) == sorted(p.key() for p in parse(SEM).params)
    # builder: a factor whose name is a variable's display name is ambiguous
    page.ctl.dataset.set_variable_field("b3", "display_name", "Trust")
    page.state.notify_metadata_changed()
    page.builder.load_model()
    page.builder.add_factor("Trust", ["b1", "b2"])
    page.builder.request_apply()
    assert page.ctl.last_refusal.rid == "sem.model.ambiguous_name" and _hash(page) == h
    assert "sem.model.ambiguous_name" in page.refusal.text()
    # ID / text columns are listed but cannot be selected as indicators in the builder
    rows = {page.builder.vars.item(r, 0).text(): r for r in range(page.builder.vars.rowCount())}
    from PySide6.QtCore import Qt

    assert not page.builder.vars.item(rows["id"], 0).flags() & Qt.ItemIsSelectable
    assert "identifier" in page.builder.vars.item(rows["id"], 4).text()
    page.builder.select_variables(["id", "a1"])
    assert page.builder.selected_variables() == ["a1"]


def test_GUI_A02_unsupported_settings_refused_or_not_offered(page):
    assert page.ctl.edit_syntax(CFA)
    h = _hash(page)
    b = page.builder
    # estimator / missing combinations: only the registered ones are offered
    b.set_options(estimator="WLSMV")
    assert [b.missing.itemData(i) for i in range(b.missing.count())] == ["listwise"]
    b.set_options(estimator="ML")
    assert [b.missing.itemData(i) for i in range(b.missing.count())] == ["listwise", "fiml"]
    # ordered items with ML: the foundation's typed refusal
    b.set_treatment("a1", "ordered")
    b.request_apply()
    assert page.ctl.last_refusal.rid == "sem.options.ordered_requires_wlsmv" and _hash(page) == h
    # design settings are refused explicitly, never dropped
    assert not page.ctl.apply(page.ctl.model.with_options(cluster="group"), "builder")
    assert page.ctl.last_refusal.rid == "sem.options.design_not_supported" and _hash(page) == h
    # groups: equality constraints without a group are refused; a group variable cannot be an indicator
    assert not page.ctl.apply(page.ctl.model.with_options(group_equal=("loadings",)), "builder")
    assert page.ctl.last_refusal.rid == "sem.options.unsupported"
    assert [b.group.itemData(i) for i in range(b.group.count())] == [None, "group"]
    b.load_model()
    b.set_options(group="group", group_equal=("loadings",))
    b.request_apply()
    assert page.ctl.model.options.group == "group" and page.ctl.model.options.group_equal == ("loadings",)


def test_GUI_A02_ordinal_items_need_an_explicit_treatment(qtbot):
    from statexplore.core.variables import Measure
    from statexplore.gui.sem.page import SemPage

    st = _state("ordinal.csv")
    try:
        for n in ("a1", "a2", "a3"):
            st.dataset.set_variable_field(n, "measure", Measure.ORDINAL)
        st.notify_metadata_changed()
        p = SemPage(st)
        b = p.builder
        b.add_factor("A", ["a1", "a2", "a3"])
        assert b.draft.treatment == {"a1": "undeclared", "a2": "undeclared", "a3": "undeclared"}
        b.request_apply()
        assert p.ctl.model is None and p.ctl.last_refusal.rid == "sem.model.ordinal_undeclared"
        for n in ("a1", "a2", "a3"):
            b.set_treatment(n, "ordered")
        b.set_options(estimator="WLSMV")
        b.request_apply()
        m = p.ctl.model
        assert m.options.ordered == ("a1", "a2", "a3") and m.options.estimator == "WLSMV"
        p.close()
    finally:
        st.dirty = False
        st.cleanup()


# ---- undo / redo and compare copies -------------------------------------------------------------------------------------

def test_GUI_undo_redo(page):
    c = page.ctl
    assert c.edit_syntax(CFA)
    h1 = _hash(page)
    assert c.edit_syntax(SEM)
    h2 = _hash(page)
    assert page.diagram.connect("~~", "a1", "b1")
    h3 = _hash(page)
    assert c.undo() and _hash(page) == h2
    assert page.syntax.editor.toPlainText() == emit(parse(SEM))
    assert c.undo() and _hash(page) == h1 and not c.undo()
    assert c.redo() and _hash(page) == h2
    assert c.redo() and _hash(page) == h3 and not c.redo()
    assert c.undo() and c.edit_syntax(CFA + "A ~~ B\n")                    # a new edit clears the redo list
    assert not c.can_redo()
    assert page.btn["undo"].isEnabled() and not page.btn["redo"].isEnabled()
    assert c.undo() and c.undo() and _hash(page) == h1
    assert len({h1, h2, h3}) == 3


def test_GUI_compare_copy(page):
    c = page.ctl
    assert c.edit_syntax(SEM)
    orig = c.slot
    _fake_fit(page)
    assert orig.status(c.dataset).current
    copy = c.compare_copy()
    assert c.slot is copy and copy.model.model_hash() == orig.model.model_hash() and copy.fitted is None
    assert c.edit_syntax(SEM + "a1 ~~ b1\n")
    assert orig.model.model_hash() != copy.model.model_hash()
    assert orig.status(c.dataset).current                                  # the original keeps its current fit
    page.cmp_a.setCurrentIndex(page.cmp_a.findData(orig.id))
    page.cmp_b.setCurrentIndex(page.cmp_b.findData(copy.id))
    page.refresh_compare()
    txt = page.compare_view.toPlainText()
    assert "+a1 ~~ b1" in txt and orig.name in txt and copy.name in txt
    assert "chisq 3.25" in txt                                             # only the current fit shows fit values
    c.select(orig.id)
    assert c.model.model_hash() == orig.model.model_hash() and page.results.result is not None


# ---- A03: stale results ------------------------------------------------------------------------------------------------

def test_GUI_A03_stale_result_labelled_and_never_exported_as_current(page, tmp_path):
    from statexplore.export.bundle import ExportError

    c = page.ctl
    assert c.edit_syntax(SEM)
    r = _fake_fit(page)
    assert c.status().current and page.results.result is r
    assert page.results.banner.text().startswith("Current result")
    names = [t.name for t in page.results.tables]
    assert names[:2] == ["Parameter estimates", "fit basic"]               # tables per block (generic shell)
    c.export_guard(r)                                                      # current: allowed
    # model change -> previous results, export refused
    assert c.edit_syntax(SEM + "a1 ~~ b1\n")
    assert page.results.banner.text().startswith("Previous results — model changed")
    assert "previous results" in page.status.text()
    with pytest.raises(SemRefused) as ei:
        c.export_guard(r)
    assert ei.value.rid == "sem.state.stale"
    with pytest.raises(ExportError, match="sem.state.stale"):
        page.results.export_to(tmp_path)
    assert list(tmp_path.iterdir()) == []                                  # nothing written
    # undo restores the fitted model: current again
    assert c.undo() and c.status().current
    assert page.results.banner.text().startswith("Current result")
    # data change -> previous results (data changed) until a successful refit
    c.dataset.set_variable_field("b3", "display_name", "B three")
    page.state.notify_metadata_changed()
    assert c.status().state == "stale"
    assert page.results.banner.text().startswith("Previous results — data changed")
    with pytest.raises(SemRefused):
        c.export_guard(r)
    r2 = _fake_fit(page)
    assert c.status().current and page.results.result is r2


def test_GUI_failed_fit_changes_nothing(page):
    c = page.ctl
    assert c.edit_syntax(SEM)
    r = _fake_fit(page)
    r_bad = AnalysisResult(kind="sem", title="failed", engine=EngineInfo("R", "x"), script="", inputs={},
                           status=Status.FAILED)
    r_bad.values["sem"] = {"state": "failed", "model_hash": c.model.model_hash(),
                           "refusal": {"id": "sem.engine.failed", "reason": "lavaan error", "detail": "",
                                       "alternative": "check the model"}}
    c.fitting = True
    c._fit_done((r_bad, {}), c.slot, c.model)
    assert c.slot.fitted.result_id == r.id and c.status().current          # the earlier fit stays current
    assert page.results.result is r_bad and "fit was failed" in page.results.banner.text()
    # a fit requested for a model that was edited while it ran is kept as a previous result only
    m_old = c.model
    assert c.edit_syntax(CFA)
    r3 = AnalysisResult(kind="sem", title="late", engine=EngineInfo("R", "x"), script="", inputs={},
                        status=Status.OK)
    r3.values["sem"] = {"state": "fitted", "model_hash": m_old.model_hash(), "data_identity": data_identity(c.dataset)}
    c.fitting = True
    c._fit_done((r3, {}), c.slot, m_old)
    assert c.slot.fitted.result_id == r.id and c.status().state == "stale"
    assert page.results.banner.text().startswith("Previous results")


def test_GUI_results_shell_renders_blocks_generically_and_hooks():
    from statexplore.gui.sem import results as R

    tables = R.block_tables("thing", {"a": 1.5, "b": "x", "rows": [{"k": 1, "v": 2.0}], "sub": {"c": 3}})
    assert [t.name for t in tables] == ["thing", "thing / rows", "thing / sub"]
    assert tables[0].rows == [["a", 1.5], ["b", "x"]] and tables[1].columns == ["k", "v"]
    assert "This block failed" in R.block_tables("x", {"error": "boom"})
    c = {"blocks": {"parameters": [{"lhs": "A", "op": "=~", "rhs": "a1", "est": 1.0, "extra": 7}], "new_block":
                    [{"x": 1}]}, "options": {}}
    shown = dict(R.render_blocks(c))
    assert shown["parameters"][0].columns == [col for col in R.PARAM_COLUMNS if col != "group_label"]
    assert shown["new_block"][0].columns == ["x"]                          # a block added by another group
    R.BLOCK_RENDERERS["new_block"] = lambda payload, contract: "<p>custom</p>"
    try:
        assert dict(R.render_blocks(c))["new_block"] == "<p>custom</p>"
    finally:
        del R.BLOCK_RENDERERS["new_block"]


# ---- preflight ----------------------------------------------------------------------------------------------------------

def test_GUI_preflight_panel_counts_groups_patterns(qtbot):
    from statexplore.gui.sem.page import SemPage

    st = _state("missing.csv")
    try:
        p = SemPage(st)
        assert p.ctl.edit_syntax(CFA)
        p.builder.load_model()
        p.builder.set_options(group="group")
        p.builder.request_apply()
        txt = p.preflight.view.toPlainText()
        assert "N = 1,080 of 1,200 imported rows" in txt                  # owner README: listwise 1,080
        assert "540" in txt and "Groups" in txt and "Missing-data patterns" in txt
        assert "missing value on a model variable (listwise deletion)" in txt
        assert "cannot establish identification or power" in txt
        p.close()
    finally:
        st.dirty = False
        st.cleanup()


def test_GUI_preflight_blockers_listed(qtbot, tmp_path):
    import pandas as pd

    from statexplore.gui.sem.preflight_panel import preflight_html

    df = pd.read_csv(INPUTS / "continuous.csv")
    df["a3"] = df["a2"]                                                    # duplicate column (copy-only mutation)
    df["b3"] = 1.0                                                         # zero variance
    path = tmp_path / "mut.csv"
    df.to_csv(path, index=False)
    ds = import_file(path)
    from statexplore.core.variables import Measure

    ds.set_variable_field("b3", "measure", Measure.CONTINUOUS)            # a constant column imports as nominal
    out = preflight_html(ds, parse(CFA))
    assert "Blocking problems" in out
    for rid in ("sem.data.duplicate_columns", "sem.data.zero_variance", "sem.data.not_positive_definite"):
        assert rid in out


# ---- project save / reopen of the page state ------------------------------------------------------------------------------

def test_GUI_project_save_reopen_page_state(page, tmp_path):
    c = page.ctl
    assert c.edit_syntax(CFA)
    assert c.edit_syntax(SEM)
    r = _fake_fit(page)
    first = c.slot
    copy = c.compare_copy()
    assert c.edit_syntax(SEM + "a1 ~~ b1\n")
    c.rename("Variant with error covariance")
    path = tmp_path / "sem.sxp"
    page.state.project.save(path)
    page.state.dirty = False
    p2 = Project.open(path)
    page.state.set_project(p2)
    c = page.ctl
    assert [s.name for s in c.slots()] == [first.name, "Variant with error covariance"]
    assert c.slot.id == copy.id                                            # the selected version is restored
    assert c.model.model_hash() == parse(SEM + "a1 ~~ b1\n").model_hash()
    assert page.syntax.editor.toPlainText() == emit(c.model)
    assert len(c.slot.undo_stack) == 1 and c.undo() and c.model.model_hash() == parse(SEM).model_hash()
    c.select(first.id)
    assert c.slot.fitted is not None and c.slot.fitted.result_id == r.id and c.status().current
    assert page.results.result is not None and page.results.result.id == r.id
    assert page.results.banner.text().startswith("Current result")
    assert [page.slot_combo.itemText(i) for i in range(page.slot_combo.count())] == \
        [first.name, "Variant with error covariance"]


# ---- registration ------------------------------------------------------------------------------------------------------

def test_GUI_mainwindow_registers_cfa_sem_page(qtbot):
    from statexplore import extensions as ext
    from statexplore.gui.main_window import SECTIONS, MainWindow
    from statexplore.gui.sem.page import SemPage
    from statexplore.gui.state import AppState

    assert "CFA / SEM" in [p.title for p in ext.pages()]
    assert SECTIONS.index("CFA / SEM") > SECTIONS.index("Factor Analysis")
    assert SECTIONS == ext.sections([s for s in SECTIONS if s not in {p.title for p in ext.pages()}])
    w = MainWindow(AppState())
    try:
        page = w.pages["CFA / SEM"]
        assert isinstance(page, SemPage)
        w.sidebar.setCurrentRow(SECTIONS.index("CFA / SEM"))
        assert w.stack.currentWidget() is page
        w.state.set_project(Project(import_file(INPUTS / "continuous.csv")))
        assert page.ctl.edit_syntax(CFA) and len(w.state.project.sem) == 1
        assert w.state.dirty
    finally:
        w.state.dirty = False
        w.close()

