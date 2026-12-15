"""v1.6.0 workstream I, I07 through the REAL Missing Data & Imputation workspace (offscreen Qt, real mice runs): the
custom contrast / joint test / margin-decision editor of the Pooled Analyses tab (V150-MIGUI-02 / CF-04 closed),
the locked rerun, the stored typed record and tables, project-switch isolation, visible refusals with ids, and the
educational "Your analysis in R" code verified in a FRESH native Rscript on the app's own consented long export
(oracle B) against the stored pooled record (oracle A); tolerance as V15-PF15 class 'closed_form' (rel 1e-8)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import math  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtCore import QSettings, Qt  # noqa: E402

from tests import v150_rcode_harness as H  # noqa: E402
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


def _flow_to_pooled(window, qtbot, tmp_path):
    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS

    window.state.set_project(Project(dataset(tmp_path, 1555, 80)))
    window.sidebar.setCurrentRow(SECTIONS.index(SECTION))
    page = window.pages[SECTION]
    page.freeze_btn.click()
    page.maxit.setValue(2)
    page.seed.setValue(16007)
    page.recommend_btn.click()
    page.m_spin.setValue(3)
    page.apply_btn.click()
    page.confirm_btn.click()
    page.run_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    assert page.current_set is not None and page.current_set.is_complete
    page._refresh_sets(select=page.current_set.set_id)
    page.analysis.setCurrentIndex(page.analysis.findData("lm"))
    dep = page.slot_widgets["dependent"]
    dep.combo.setCurrentIndex(dep.combo.findData("y"))
    page.slot_widgets["predictors"].selector.set_selected(["x", "g"])
    page._sync()
    assert page.pool_btn.isEnabled(), page.pool_note.text()
    page.pool_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    return page


def test_I07_gui_editor_defines_runs_and_stores_custom_contrasts(window, qtbot, tmp_path):
    from statexplore.export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, for_result
    from statexplore.mi import records
    from statexplore.mi.store import ExportConsent

    page = _flow_to_pooled(window, qtbot, tmp_path)
    ed = page.con_editor
    base = page.current_result
    # bound to the shown result: its coefficient basis, explicit coding / reference and the analysis level
    assert ed.basis and "g=b" in ed.display and "reference a" in ed.coding.text()
    assert "95" in ed.level_label.text()
    assert not ed.run_btn.isEnabled() and "[UI-MI-CON-EMPTY]" in ed.note.text()
    # an invalid definition is refused with its id (all weights 0)
    assert not ed.add_contrast() and "[i07.contrast.invalid_spec]" in ed.edit_note.text()
    ed.set_weight("g=b", 1.0)
    ed.con_name.setText("group b - a")
    ed.con_null.setValue(0.2)
    ed.con_alt.setCurrentIndex(ed.con_alt.findData("greater"))
    assert ed.add_contrast()
    ed.set_weight("x", 1.0)
    ed.con_name.setText("x slope")
    ed.margin_type.setCurrentIndex(ed.margin_type.findData("equivalence"))
    ed.lower.setValue(-0.1)
    ed.upper.setValue(1.5)
    assert ed.add_contrast()
    ed.check_row("C1")
    ed.check_row("x")
    ed.joint_method.setCurrentIndex(ed.joint_method.findData("D1"))
    assert ed.add_joint()
    ed.adjust.setCurrentIndex(ed.adjust.findData("bonferroni"))
    page._sync_contrasts()
    assert ed.run_btn.isEnabled(), ed.note.text()
    ed.run_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    res = page.current_result
    assert res is not None and res.id != base.id
    rec = records.verify(res.values["mi_pooled"])
    assert rec["schema"] == "sx-mi-pooled-result/1.1" and rec["custom"]["adjust"] == "bonferroni"
    # the rerun used the LOCKED stored spec (same analysis, same set) plus the custom block
    b = records.verify(base.values["mi_pooled"])
    assert {k: v for k, v in rec["spec"].items() if k != "custom"} == b["spec"]
    assert res.values["imputation_set"] == base.values["imputation_set"]
    c1 = next(c for c in rec["custom"]["contrasts"] if c["id"] == "C1")
    assert c1["status"] == "ok" and c1["alternative"] == "greater" and c1["ci_high"] == "Inf"
    gb = next(t for t in b["terms"] if t["term"] == "g=b")
    assert c1["qbar"] == pytest.approx(gb["qbar"], rel=1e-12) and c1["t"] == pytest.approx(gb["t"], rel=1e-12)
    assert next(c for c in rec["custom"]["contrasts"] if c["id"] == "C2")["margin_decision"]["type"] == "equivalence"
    assert rec["custom"]["joint_tests"][0]["status"] == "ok"
    # stored tables (export path) and the on-screen view carry the new tables
    names = [t.name for t in res.tables]
    for n in ("Custom pooled contrasts", "Margin decisions (contrasts)", "Custom joint tests",
              "Coefficient identities and coding"):
        assert n in names, names
    html_ = page.pooled_view.toPlainText()
    assert "Custom pooled contrasts" in html_ and "bonferroni-adjusted" in html_
    # the editor stays bound (same basis + spec): definitions kept for refinement
    assert len(ed.contrasts) == 2 and len(ed.joints) == 1

    # ---- educational code: fresh native Rscript on the app's own imputations reproduces the stored numbers ----
    edu = for_result(res)
    assert edu.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, edu.reason
    assert "pool_contrast(fit_app" in edu.code and "pool_D1(fit_app" in edu.code
    out = tmp_path / "edu"
    out.mkdir()
    (out / "analysis.R").write_bytes(edu.code.encode("utf-8"))
    page.current_set.export_long(out / "imputations_long.csv", ExportConsent(row_level=True, include_original=True))
    run = H.run_fresh(out, {"c1": "contrasts[['C1']]", "c2": "contrasts[['C2']]",
                            "padj": "contrast_table[, 'p_adjusted']",
                            "j1": "pool_D1(fit_app, make_rows(list(c(gb = 1), c(x = 1))), c(0, 0), dfcom = dfcom)"})
    assert run.returncode == 0, run.stderr[-3000:]
    keys = ("estimate", "se", "df", "fmi", "t", "p", "lower", "upper")
    for cid, probe in (("C1", "c1"), ("C2", "c2")):
        c = next(x for x in rec["custom"]["contrasts"] if x["id"] == cid)
        got = dict(zip(keys, run.values[probe]))
        for k, mine in (("estimate", c["qbar"]), ("se", c["se"]), ("df", c["df"]), ("fmi", c["fmi"]),
                        ("t", c["stat"]), ("p", c["p"])):
            assert abs(got[k] - float(mine)) <= 1e-8 * max(abs(float(mine)), 1e-300), (cid, k, got[k], mine)
    pa = [next(x for x in rec["custom"]["contrasts"] if x["id"] == i)["p_adjusted"] for i in ("C1", "C2")]
    assert run.values["padj"] == pytest.approx(pa, rel=1e-8)
    j = rec["custom"]["joint_tests"][0]
    assert run.values["j1"][0] == pytest.approx(j["F"], rel=1e-8)
    assert run.values["j1"][2] == pytest.approx(float(j["df2"]), rel=1e-8)

    # ---- I07 sensitivity: the complete-case comparator of the SAME locked spec compares the custom contrasts ----
    page._sync()
    assert page.cc_btn.isEnabled(), page.sens_note.text()
    page.cc_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=240000)
    sres = page.sens_result
    body = sres.values["mi_sensitivity"]
    rows = {r["term"]: r for r in body["rows"]}
    assert "contrast: group b - a" in rows and rows["contrast: group b - a"]["cc_estimate"] is not None
    assert body["complete_case"]["schema"] == "sx-mi-pooled-result/1.1"
    # the delta-grid estimand list offers the custom contrasts (stable id contrast:<id>)
    page.show_result(res)
    assert page.delta_term.findData("contrast:C1") >= 0

    # ---- project switch clears the editor (no stale binding) -------------------------------------------------------
    from statexplore.core.project import Project

    window.state.dirty = False
    window.state.set_project(Project(dataset(tmp_path / "p2", 1556, 60)) if (tmp_path / "p2").mkdir() is None else None)
    assert ed.basis == [] and ed.contrasts == [] and not ed.run_btn.isEnabled()
    assert "[UI-MI-CON-NO-BASE]" in ed.note.text()


def test_I07_gui_controls_are_keyboard_reachable_and_named(window, qtbot, tmp_path):
    page = window.pages[SECTION]
    ed = page.con_editor
    for w in (ed.add_btn, ed.joint_add, ed.remove_btn, ed.run_btn, ed.terms, ed.con_alt, ed.adjust, ed.joint_method,
              ed.margin_type, ed.con_null, ed.alpha):
        assert w.accessibleName(), w
    assert ed.note.focusPolicy() & Qt.TabFocus
