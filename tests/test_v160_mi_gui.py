"""v1.6.0 workstream I GUI surfaces other than the I07 editor (offscreen Qt, real mice runs): I01 PMM guidance in the
Imputation Plan tab (guidance table, warnings with ids, declared analysis terms), the explicit norm alternative plan
(new, unconfirmed plan; original set unchanged) and the side-by-side comparison of imputed values in the Imputation
Sets tab; the guidance is carried into the stored pooled result's messages."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402

from tests.v150_migui_data import dataset  # noqa: E402

pytestmark = pytest.mark.r
SECTION = "Missing Data & Imputation"


@pytest.fixture
def window(qtbot, tmp_path):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    yield w
    page = w.pages[SECTION]
    if page.running is not None:
        page.running["cancel"].set()
    qtbot.waitUntil(lambda: page.running is None, timeout=120000)
    w.state.wait_idle(120000)
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def _open(window, tmp_path):
    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS

    window.state.set_project(Project(dataset(tmp_path, 1555, 80)))
    window.sidebar.setCurrentRow(SECTIONS.index(SECTION))
    return window.pages[SECTION]


def _plan(page, m=2):
    page.freeze_btn.click()
    page.maxit.setValue(2)
    page.seed.setValue(16011)
    page.subst_edit.setText("x*y")
    page.recommend_btn.click()
    assert page.plan is not None
    page.m_spin.setValue(m)
    page.apply_btn.click()


def _run(page, qtbot):
    page.confirm_btn.click()
    assert page.run_btn.isEnabled(), page.run_note.text()
    page.run_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    return page.current_set


def test_I01_gui_guidance_norm_alternative_and_comparison(window, qtbot, tmp_path):
    page = _open(window, tmp_path)
    _plan(page)
    pmm = [t.name for t in page.plan.targets if t.method == "pmm"]
    assert pmm, "the recommended plan has a PMM target"
    text = page.plan_view.toPlainText()
    assert "PMM guidance (I01)" in text and "mi.plan.pmm_interaction_risk" in text
    assert any(k.startswith("pmm_guidance:") for k, _ in page.plan.rationale)
    s1 = _run(page, qtbot)
    assert any(k.startswith("pmm_guidance:") for k, _ in s1.manifest["plan_rationale"])
    # explicit norm alternative: a NEW unconfirmed plan, recorded overrides, the first set unchanged
    page.norm_btn.click()
    assert all(page.plan.target(n).method == "norm" for n in pmm)
    assert page.confirmed_id != page.plan.plan_id and "norm alternative" in page.status.text()
    assert any(u[0] == f"method:{pmm[0]}" for u in page.plan.user_overrides)
    s2 = _run(page, qtbot)
    assert s2.set_id != s1.set_id and s1.manifest["plan"]["targets"][0]["method"] in ("pmm", "logreg", "polyreg",
                                                                                       "polr")
    page._refresh_sets(select=s1.set_id)
    page.cmp_set.setCurrentIndex(page.cmp_set.findData(s2.set_id))
    page.cmp_btn.click()
    info = page.set_info.toPlainText()
    assert "Imputed values compared" in info and "norm" in info and "pmm" in info
    # a second click without a different set is refused with its id
    page.cmp_set.setCurrentIndex(page.cmp_set.findData(s1.set_id))
    page.cmp_btn.click()
    assert "[UI-MI-NO-SET]" in page.cmp_note.text()
    # the pooled result of the PMM set carries the guidance in its messages
    page.pool_set.setCurrentIndex(page.pool_set.findData(s1.set_id))
    page.analysis.setCurrentIndex(page.analysis.findData("lm"))
    dep = page.slot_widgets["dependent"]
    dep.combo.setCurrentIndex(dep.combo.findData("y"))
    page.slot_widgets["predictors"].selector.set_selected(["x", "g"])
    page._sync()
    page.pool_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    assert any("PMM guidance for" in m for m in page.current_result.messages)


def test_I01_gui_norm_button_refuses_without_plan_and_unknown_terms(window, qtbot, tmp_path):
    page = _open(window, tmp_path)
    page.norm_btn.click()
    assert "[UI-MI-PMM-NO-PLAN]" in page.norm_note.text()
    page.freeze_btn.click()
    page.subst_edit.setText("x*nope")
    page.recommend_btn.click()
    assert page.plan is not None and page.guidance is None      # an unknown term gives no guidance, never a crash
    assert "[mi.view.unknown_variable]" in page.recommend_note.text() and "nope" in page.recommend_note.text()
    assert page.norm_btn.accessibleName() or page.norm_btn.text()


def test_I03_gui_two_level_plan_run_and_refusal(window, qtbot, tmp_path):
    from PySide6.QtCore import Qt

    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS
    from tests.test_v160_mi_multilevel import frame, make_ds

    df = frame()
    window.state.set_project(Project(make_ds(df)))
    window.sidebar.setCurrentRow(SECTIONS.index(SECTION))
    page = window.pages[SECTION]
    page.var_select.set_selected(["clinic", "x", "w", "y", "b"])
    page.freeze_btn.click()
    assert page.cluster_combo.findData("clinic") >= 0
    page.cluster_combo.setCurrentIndex(page.cluster_combo.findData("clinic"))
    page.level2_edit.setText("w")
    page.slopes_edit.setText("y: x")
    page.maxit.setValue(2)
    page.recommend_btn.click()
    assert page.plan is not None, page.recommend_note.text()
    assert {t.name: t.method for t in page.plan.targets} == {"w": "2lonly.norm", "y": "2l.lmer", "b": "2l.bin"}
    # the method editor offers only two-level methods for a two-level plan; an edit keeps cluster and slopes
    row = [page.target_table.item(i, 0).data(0x0100) for i in range(page.target_table.rowCount())].index("y")
    combo = page.target_table.cellWidget(row, 1)
    assert combo.findData("pmm") < 0 and combo.findData("2l.norm") >= 0
    combo.setCurrentIndex(combo.findData("2l.norm"))
    page.m_spin.setValue(2)
    page.apply_btn.click()
    assert page.plan.target("y").method == "2l.norm" and page.plan.target("y").random == ("x",)
    page.confirm_btn.click()
    page.run_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    s = page.current_set
    assert s is not None and s.is_complete
    for f in s.completed_all():
        assert (f.groupby(df.clinic.to_numpy())["w"].nunique() == 1).all()
    # ---- I04: pooled mixed model on the two-level set, then a custom contrast on its fixed effects (I07) ----
    from statexplore.mi import records

    page._refresh_sets(select=s.set_id)
    page.pool_set.setCurrentIndex(page.pool_set.findData(s.set_id))
    page._fill_mixed_form()
    assert page.mx_group.findData("clinic") >= 0 and page.mx_outcome.findData("clinic") < 0
    page.mx_outcome.setCurrentIndex(page.mx_outcome.findData("y"))
    page.mx_group.setCurrentIndex(page.mx_group.findData("clinic"))
    for i in range(page.mx_preds.count()):
        it = page.mx_preds.item(i)
        it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in ("x", "w") else Qt.Unchecked)
    page.mx_slopes.setText("x")
    page.mx_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    rec = records.verify(page.current_result.values["mi_pooled"])
    assert rec["status"] in ("ok", "warning"), rec.get("message")
    assert rec["route_id"] == "MI-R12" and rec["df_com"] == "Inf" and {t["term"] for t in rec["terms"]} >= {"x", "w"}
    _edu_check(page, tmp_path / "edu_mixed", rec, {"est": "pooled_app[, 'estimate']", "se": "pooled_app[, 'se']",
                                                    "df": "pooled_app[, 'df']"}, lme4=True)
    ed = page.con_editor
    assert "x" in ed.display
    ed.set_weight("x", 1.0)
    ed.set_weight("w", -1.0)
    assert ed.add_contrast()
    page._sync_contrasts()
    ed.run_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    rec2 = records.verify(page.current_result.values["mi_pooled"])
    c = rec2["custom"]["contrasts"][0]
    tx = {t["term"]: t["qbar"] for t in rec2["terms"]}
    assert c["status"] == "ok" and c["qbar"] == pytest.approx(tx["x"] - tx["w"], abs=1e-12)
    assert rec2["spec"]["model"] == rec["spec"]["model"]
    # OWN-160-11: a 3-category ordinal target in a two-level plan is refused with its id (visible, nothing planned)

    page.var_select.set_selected(["clinic", "x", "grade"])
    page.freeze_btn.click()
    page.cluster_combo.setCurrentIndex(page.cluster_combo.findData("clinic"))
    page.level2_edit.setText("")
    page.slopes_edit.setText("")
    for i in range(page.target_list.count()):
        it = page.target_list.item(i)
        it.setCheckState(Qt.Checked if it.data(Qt.UserRole) == "grade" else Qt.Unchecked)
    page.recommend_btn.click()
    assert "[i03.multilevel_categorical]" in page.recommend_note.text()


def test_I02_I05_I06_I08_gui_measurement_routes(window, qtbot, tmp_path):
    from PySide6.QtCore import Qt

    from statexplore.core.project import Project
    from statexplore.core.scoring import ScaleDefinition, register_definition
    from statexplore.gui.main_window import SECTIONS
    from statexplore.mi import records
    from tests.test_v160_mi_items import DEF, ITEMS, _data, _ds

    ds = _ds(_data())
    register_definition(ds, ScaleDefinition.from_simple("wellbeing", DEF, confirmed=True))
    window.state.set_project(Project(ds))
    window.sidebar.setCurrentRow(SECTIONS.index(SECTION))
    page = window.pages[SECTION]
    page.var_select.set_selected(ITEMS + ["age"])
    page.freeze_btn.click()
    page.maxit.setValue(2)
    page.recommend_btn.click()
    page.m_spin.setValue(2)
    page.apply_btn.click()
    page.confirm_btn.click()
    page.run_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    s = page.current_set
    assert s is not None and s.is_complete
    page._refresh_sets(select=s.set_id)
    page.pool_set.setCurrentIndex(page.pool_set.findData(s.set_id))
    page._fill_measure_form()

    def run(kind, sel=(), outcome=None):
        page.ms_kind.setCurrentIndex(page.ms_kind.findData(kind))
        for i in range(page.ms_vars.count()):
            it = page.ms_vars.item(i)
            it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in sel else Qt.Unchecked)
        if outcome:
            page.ms_outcome.setCurrentIndex(page.ms_outcome.findData(outcome))
        page.ms_btn.click()
        qtbot.waitUntil(lambda: page.running is None, timeout=240000)
        return records.verify(page.current_result.values["mi_pooled"])

    rec = run("alpha", ITEMS)
    assert rec["status"] == "ok" and rec["route_id"] == "I05.pool.alpha.transformed"
    from statexplore.export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, for_result
    from statexplore.mi.store import ExportConsent
    from tests import v150_rcode_harness as H

    edu = for_result(page.current_result)
    assert edu.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, edu.reason
    out = tmp_path / "edu_alpha"
    out.mkdir()
    (out / "analysis.R").write_bytes(edu.code.encode("utf-8"))
    s.export_long(out / "imputations_long.csv", ExportConsent(row_level=True, include_original=True))
    r_ = H.run_fresh(out, {"a": "alpha_app"})
    assert r_.returncode == 0, r_.stderr[-2000:]
    c = rec["terms"][0]["coefficient"]
    assert r_.values["a"][:3] == pytest.approx([c["estimate"], c["ci_low"], c["ci_high"]], rel=1e-8)
    assert "Calibration status" in " ".join(rec["notes"]) or rec["calibration"]["status"] == "PASS"
    rec = run("efa", ITEMS)                                   # 2 factors for 4 items: refused with its id
    assert rec["status"] == "refused" and rec["capability_id"] == "i06.efa.structure_mismatch"
    page.ms_factors.setValue(1)
    rec = run("efa", ITEMS)
    assert rec["route_id"] == "I06.efa.aligned_summary" and "Aligned factor loadings" in page.pooled_view.toPlainText()
    page.ms_design["weight"].setCurrentIndex(page.ms_design["weight"].findData("age"))
    rec = run("survey", ["i1"], outcome="i2")
    assert rec["status"] == "refused"                         # gated (calibration) or design refusal, with its id
    assert rec["capability_id"] in ("mi.route.r14.refused", "i08.survey.unsupported_design")
    page.ms_scale.setCurrentIndex(0)
    rec = run("score", (), outcome="total")
    assert rec["status"] in ("ok", "warning"), rec.get("message")
    assert any("computed by wellbeing v1" in n for n in rec["notes"])


def _edu_check(page, out, rec, probes, lme4=False):
    """T04: the concise 'Your analysis in R' code of a stored v1.6.0 MI result, run in a FRESH native Rscript on the
    app's own consented long export, reproduces the stored pooled numbers (rel 1e-8)."""
    from statexplore.export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, for_result
    from statexplore.mi.store import ExportConsent
    from tests import v150_rcode_harness as H

    edu = for_result(page.current_result)
    assert edu.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, edu.reason
    assert ("lme4::lmer" in edu.code) is lme4
    out.mkdir()
    (out / "analysis.R").write_bytes(edu.code.encode("utf-8"))
    page.current_set.export_long(out / "imputations_long.csv", ExportConsent(row_level=True, include_original=True))
    r = H.run_fresh(out, probes)
    assert r.returncode == 0, r.stderr[-3000:]
    for j, t in enumerate(rec["terms"]):
        assert r.values["est"][j] == pytest.approx(t["qbar"], rel=1e-8, abs=1e-12), t["term"]
        assert r.values["se"][j] == pytest.approx(t["se"], rel=1e-8), t["term"]
        assert r.values["df"][j] == pytest.approx(float(t["df"]), rel=1e-8), t["term"]
