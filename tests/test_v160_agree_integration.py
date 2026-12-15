"""v1.6.0 workstream C integration: registration through extensions/ws_agreement (builders, registry, refusals, typed
schema 0.12 records), the agreement visualizations (payloads drawn only from stored values), the Agreement workspace
(GUI, offscreen) and 'Your analysis in R' (T04) verified in a fresh Rscript against the stored results.

Inputs are the PF109 / PF110 fixtures (synthetic; independent oracles in their folders)."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from statexplore.analysis import agreement as AG
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

FX = Path(__file__).parent / "fixtures" / "v160"
P109, P110 = FX / "PF109_agreement", FX / "PF110_icc_ba"


def _load(path, measures):
    ds = import_file(path)
    for v, m in measures.items():
        if ds.var(v).measure.value != m:
            ds.set_variable_field(v, "measure", m)
    return ds


def _run(sess, ds, key, vars_, opts=None):
    res, art = AG.run(sess, ds, key, vars_, opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


# ------------------------------------------------------------------------------------------------- registration

def test_A_registration_hooks():
    from statexplore.analysis.builders import BY_KEY
    from statexplore.core import refusals, registry
    from statexplore.export.edu_code_routes import routes
    from statexplore.extensions import ws_agreement as W
    from statexplore.teaching_library.schema import SIM_IDS
    from statexplore.teaching_library.simulate import CATALOG

    for k in W.agreement_keys:
        assert k in BY_KEY and registry.capability(k).feature_status.value == "implemented_unverified"
        assert k in registry.NEW_KEYS and k in routes()
    for rid, d in AG.REFUSALS.items():
        assert refusals.lookup(rid).reason == d.reason and registry.refusal_id(rid)
    assert "SIM13" in SIM_IDS and "SIM13" in CATALOG


def test_A_typed_record_schema_012(r_session):
    from statexplore.core import typed_result as TR

    ds = _load(P110 / "icc_balanced.csv", {f"r{j}": "continuous" for j in range(1, 5)})
    res = _run(r_session, ds, "agree_icc", {"raters": ["r1", "r2", "r3", "r4"]}, {"universe": "random"})
    rec = TR.typed_record(res, "at_fit")
    assert TR.verify_stored(rec, res) is not None
    assert rec["schema"] == "sx-typed-result/0.12" and rec["production_key"] == "agree_icc"
    ag = rec["descriptives"]["agreement"]
    assert ag["route"] == "A05.icc.twoway_random.agreement.single" and ag["estimate"] == res.values["agreement"]["estimate"]
    assert rec["estimand"]["route"] == ag["route"]
    refused, _ = AG.run(r_session, _load(P110 / "icc_zero.csv", {f"r{j}": "continuous" for j in range(1, 4)}),
                        "agree_icc", {"raters": ["r1", "r2", "r3"]}, {"universe": "random"})
    rec2 = TR.typed_record(refused, "derived")
    assert rec2["status"] != "ok" and rec2["descriptives"] is None


# ------------------------------------------------------------------------------------------------- visualizations

def test_A07_bland_altman_payload_is_the_stored_numbers(r_session):
    from statexplore.viz import payload as P
    from statexplore.viz.agreement_viz import payloads

    ds = _load(P110 / "ba_proportional.csv", {"A": "continuous", "B": "continuous"})
    res = _run(r_session, ds, "agree_ba", {"method_a": ["A"], "method_b": ["B"]}, {"regression_loa": True})
    ps = payloads(res)
    ba = [p for p in ps if p.plot_type == "fitted_agreement_ba"][0]
    assert P.check(ba) == []
    ag = res.values["agreement"]
    lay = {ly.id: ly for ly in ba.layers}
    assert lay["pairs"].rows["x"] == ag["mean"] and lay["pairs"].rows["y"] == ag["difference"]
    assert lay["bias"].rows["y"] == [ag["bias"]] and lay["upper"].rows["y"] == [ag["upper"]]
    assert lay["upper_ci"].rows["y"] == ag["upper_ci"] and lay["bias_ci"].rows["y"] == ag["bias_ci"]
    assert {"reg_bias", "reg_lower", "reg_upper"} <= set(lay)
    assert "Drawn from the stored values" in ba.notes[-1]
    from statexplore.viz.payload import _adapters
    assert {"agreement_ba", "agreement_icc_forms", "agreement_pairwise"} <= set(_adapters())


def test_A05_icc_interval_display_and_A04_pairwise(r_session):
    from statexplore.viz import payload as P
    from statexplore.viz.agreement_viz import payloads

    ds = _load(P110 / "icc_scale.csv", {f"r{j}": "continuous" for j in range(1, 5)})
    res = _run(r_session, ds, "agree_icc", {"raters": ["r1", "r2", "r3", "r4"]}, {"universe": "fixed"})
    p = [p for p in payloads(res) if p.plot_type == "fitted_agreement_icc_forms"][0]
    assert P.check(p) == [] and len(p.x_categories) == 10
    forms = [r for r in res.tables if r.name == "All ICC forms (same data)"][0]
    est = [dict(zip(forms.columns, r))["estimate"] for r in forms.rows]
    assert p.layers[0].rows["y"] == est
    ds = _load(P109 / "m_nominal.csv", {f"r{j}": "nominal" for j in range(1, 6)})
    res = _run(r_session, ds, "agree_multi", {"raters": [f"r{j}" for j in range(1, 6)]}, {"bootstrap": False})
    p = [p for p in payloads(res) if p.plot_type == "fitted_agreement_pairwise"][0]
    assert P.check(p) == [] and len(p.layers[0].rows["y"]) == 10


# ------------------------------------------------------------------------------------------------- GUI

@pytest.fixture
def page(qtbot, r_session):
    from statexplore.core.project import Project
    from statexplore.gui.pages.agreement import AgreementPage
    from statexplore.gui.state import AppState

    st = AppState()
    st.run_r = lambda fn, done, err: done(fn(r_session))
    pg = AgreementPage(st)
    qtbot.addWidget(pg)
    return st, pg, Project


def _choose(pg, key):
    pg.route.setCurrentIndex(pg.route.findData(key))


def test_A_gui_agreement_workspace_runs_kappa_and_shows_heat_map(page):
    st, pg, Project = page
    st.set_project(Project(_load(P109 / "k2_ordinal.csv", {"r1": "ordinal", "r2": "ordinal"})))
    _choose(pg, "agree_kappa")
    pg.slot_widgets["raters"].set_selected(["r1", "r2"])
    pg.option_widgets["weights"].setCurrentIndex(pg.option_widgets["weights"].findData("quadratic"))
    pg.option_widgets["bootstrap"].setChecked(False)
    pg._run()
    assert pg.current is not None and pg.current.status in (Status.OK, Status.WARNING)
    assert "Cohen's kappa" in pg.output.toPlainText()
    html = pg.matrices.toHtml()
    assert "Confusion matrix" in html and "background" in html
    assert pg.current in st.project.results if hasattr(st.project, "results") else True


def test_A_gui_refusal_shows_id_reason_alternative(page):
    st, pg, Project = page
    st.set_project(Project(_load(P110 / "icc_balanced.csv", {f"r{j}": "continuous" for j in range(1, 5)})))
    _choose(pg, "agree_icc")
    pg.slot_widgets["raters"].set_selected(["r1", "r2", "r3", "r4"])
    pg._run()                                         # rater universe left undeclared
    text = pg.output.toPlainText()
    assert "a05.icc.ambiguous_universe" in text and "Supported alternative" in text
    _choose(pg, "agree_icc")
    st.set_project(Project(_load(P110 / "icc_zero.csv", {f"r{j}": "continuous" for j in range(1, 4)})))
    pg.slot_widgets["raters"].set_selected(["r1", "r2", "r3"])
    pg.option_widgets["universe"].setCurrentIndex(pg.option_widgets["universe"].findData("random"))
    pg._run()                                         # data-level refusal from R
    assert pg.current.values["refusal"]["id"] == "a05.icc.zero_variance"
    assert "a05.icc.zero_variance" in pg.output.toPlainText()


def test_A07_gui_bland_altman_canvas_draws_stored_marks(page, qtbot):
    st, pg, Project = page
    st.set_project(Project(_load(P110 / "ba_paired.csv", {"A": "continuous", "B": "continuous"})))
    _choose(pg, "agree_ba")
    pg.slot_widgets["method_a"].setCurrentIndex(pg.slot_widgets["method_a"].findData("A"))
    pg.slot_widgets["method_b"].setCurrentIndex(pg.slot_widgets["method_b"].findData("B"))
    pg._run()
    ag = pg.current.values["agreement"]
    c = [c for c in pg.canvases if c.payload.plot_type == "fitted_agreement_ba"][0]
    c.resize(600, 400)
    c.grab()                                          # paint offscreen
    hl = [m[2][0] for m in c.marks if m[1] == "hline"]
    assert ag["bias"] in hl and ag["lower"] in hl and ag["upper"] in hl and ag["upper_ci"][1] in hl
    pts = [m[2] for m in c.marks if m[0] == "pairs"]
    assert len(pts) == ag["n"]


# ------------------------------------------------------------------------------------------------- T04 edu code

def _fresh(res, ds, probes, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import for_result
    from statexplore.export.edu_code_routes.static import check
    from tests import v150_rcode_harness as H

    edu = for_result(res)
    assert edu.status == "EXACT_EQUIVALENT", edu.reason
    assert check(edu.code) == []
    folder = edu_data.export(edu, res, ds, tmp_path / "out", include_data=True, name="export")
    run = H.run_fresh(folder, probes)
    assert run.returncode == 0, run.stderr[-2000:]
    return run.values


CF = 1e-10


def _close(got, want, tol=CF):
    g = np.asarray(got, float)
    w = np.asarray(want, float)
    return g.shape == w.shape and np.allclose(g, w, rtol=0, atol=tol * max(1.0, float(np.max(np.abs(w)))))


T04 = [
    ("kappa_quad_boot", P109 / "k2_ordinal.csv", {"r1": "ordinal", "r2": "ordinal"}, "agree_kappa",
     {"raters": ["r1", "r2"]}, {"weights": "quadratic", "boot_b": 300, "seed": 5},
     {"k": "est[c('kappa', 'se', 'se_null')]", "b": "boot"},
     lambda a: {"k": [a["estimate"], a["se"], a["se_null"]], "b": a["boot"]["ci"]}),
    ("fleiss_boot", P109 / "m_nominal.csv", {f"r{j}": "nominal" for j in range(1, 6)}, "agree_multi",
     {"raters": [f"r{j}" for j in range(1, 6)]}, {"boot_b": 300, "seed": 2},
     {"k": "kappa", "b": "boot"}, lambda a: {"k": [a["estimate"]], "b": a["boot"]["ci"]}),
    ("light", P109 / "m_nominal.csv", {f"r{j}": "nominal" for j in range(1, 6)}, "agree_multi",
     {"raters": [f"r{j}" for j in range(1, 6)]}, {"method": "light", "bootstrap": False},
     {"k": "kappa"}, lambda a: {"k": [a["estimate"]]}),
    ("kripp_ordinal_boot", P109 / "m_missing.csv", {f"r{j}": "ordinal" for j in range(1, 5)}, "agree_kripp",
     {"raters": [f"r{j}" for j in range(1, 5)]}, {"metric": "ordinal", "boot_b": 200, "seed": 8},
     {"a": "alpha", "b": "boot"}, lambda a: {"a": [a["estimate"]], "b": a["boot"]["ci"]}),
    ("kripp_ratio", P109 / "kripp2011.csv", {c: "continuous" for c in "ABCD"}, "agree_kripp",
     {"raters": list("ABCD")}, {"metric": "ratio", "bootstrap": False}, {"a": "alpha"},
     lambda a: {"a": [a["estimate"]]}),
    ("gwet_ac2", P109 / "m_missing.csv", {f"r{j}": "ordinal" for j in range(1, 5)}, "agree_kripp",
     {"raters": [f"r{j}" for j in range(1, 5)]}, {"coefficient": "ac2", "ac2_weights": "ordinal"},
     {"a": "c(ac, se, ci)"}, lambda a: {"a": [a["estimate"], a["se"], *a["ci"]]}),
    ("kendall", P109 / "kendall_ties.csv", {f"j{i}": "continuous" for i in range(1, 5)}, "agree_kendall",
     {"raters": [f"j{i}" for i in range(1, 5)]}, {}, {"w": "c(W, chi2)"},
     lambda a: {"w": [a["estimate"], a["chi_square"]]}),
    ("icc_A1", P110 / "icc_scale.csv", {f"r{j}": "continuous" for j in range(1, 5)}, "agree_icc",
     {"raters": [f"r{j}" for j in range(1, 5)]}, {"universe": "random"}, {"i": "c(icc, ci)"},
     lambda a: {"i": [a["estimate"], *a["ci"]]}),
    ("icc_Ck", P110 / "icc_scale.csv", {f"r{j}": "continuous" for j in range(1, 5)}, "agree_icc",
     {"raters": [f"r{j}" for j in range(1, 5)]}, {"universe": "fixed", "type": "consistency", "unit": "average"},
     {"i": "c(icc, ci)"}, lambda a: {"i": [a["estimate"], *a["ci"]]}),
    ("icc_vc", P110 / "vc_crossed.csv", {"score": "continuous"}, "agree_icc_vc",
     {"score": ["score"], "id": ["subject"], "rater": ["rater"]}, {"boot_b": 100, "seed": 3}, {"i": "c(icc, ci)"},
     lambda a: {"i": [a["estimate"], *a["ci"]]}),
    ("ba_exact_log", P110 / "ba_positive.csv", {"A": "continuous", "B": "continuous"}, "agree_ba",
     {"method_a": ["A"], "method_b": ["B"]}, {"scale": "log_ratio"},
     {"l": "c(bias, s, loa, bias_ci, lower_ci, upper_ci)"},
     lambda a: {"l": [a["bias"], a["sd"], a["lower"], a["upper"], *a["bias_ci"], *a["lower_ci"], *a["upper_ci"]]}),
    ("ba_repeated_varies", P110 / "ba_replicates.csv", {"A": "continuous", "B": "continuous"}, "agree_ba_repeated",
     {"id": ["subject"], "method_a": ["A"], "method_b": ["B"]}, {"future_target": "single", "boot_b": 200, "seed": 6},
     {"e": "est", "c": "ci"}, lambda a: {"e": [a["bias"], a["lower"], a["upper"]],
                                         "c": [x for pair in zip(a["ci"][0], a["ci"][1]) for x in pair]}),
    ("ccc", P110 / "ccc_pairs.csv", {"X": "continuous", "Y": "continuous"}, "agree_ccc", {"x": ["X"], "y": ["Y"]}, {},
     {"c": "c(ccc, ci)"}, lambda a: {"c": [a["estimate"], *a["ci"]]}),
    ("sem_residual", P110 / "icc_balanced.csv", {f"r{j}": "continuous" for j in range(1, 5)}, "agree_sem",
     {"scores": [f"r{j}" for j in range(1, 5)]}, {"source": "residual"}, {"s": "c(sem, mdc)"},
     lambda a: {"s": [a["sem"], a["mdc"]]}),
]


@pytest.mark.r
@pytest.mark.parametrize("case", T04, ids=[c[0] for c in T04])
def test_T04_agreement_route_agrees_in_fresh_R(case, r_session, tmp_path):
    name, path, meas, key, vars_, opts, probes, want = case
    ds = _load(path, meas)
    res = _run(r_session, ds, key, vars_, opts)
    got = _fresh(res, ds, probes, tmp_path)
    exp = want(res.values["agreement"])
    for k, w in exp.items():
        assert not isinstance(got[k], str), got[k]
        tol = CF
        assert _close(got[k], w, tol), (k, got[k], w)


def test_T04_large_n_exact_limits_are_labelled_different_method(r_session):
    from statexplore.export.edu_code import for_result

    ds = _load(P110 / "ba_large.csv", {"A": "continuous", "B": "continuous"})
    res = _run(r_session, ds, "agree_ba", {"method_a": ["A"], "method_b": ["B"]})
    assert for_result(res).status == "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"


def test_T02_sim13_icc_simulation_truth_and_coverage():
    from statexplore.teaching_library import simulate as S

    r = S.run("SIM13", {"reps": 2000, "n": 30, "k": 4, "var_subject": 4.0, "var_rater": 0.25, "var_error": 1.0})
    assert math.isclose(r.reference["true_icc_agreement"]["value"], 4 / 5.25)
    assert math.isclose(r.reference["true_icc_consistency"]["value"], 0.8)
    for key in ("coverage_agreement", "coverage_consistency"):
        c = r.empirical[key]
        assert abs(c["estimate"] - 0.95) <= 4 * math.sqrt(0.95 * 0.05 / c["reps"]), (key, c)
    assert r.empirical["mean_icc_consistency"]["estimate"] > r.empirical["mean_icc_agreement"]["estimate"]
    r2 = S.run("SIM13", {"reps": 2000, "n": 30, "k": 4, "var_subject": 4.0, "var_rater": 0.25, "var_error": 1.0})
    assert r2.empirical == r.empirical and r2.record() == r.record()          # seeded, deterministic
    low = S.run("SIM13", {"reps": 500, "n": 10, "k": 3, "var_subject": 0.05, "var_rater": 0.0, "var_error": 1.0})
    assert low.empirical["share_negative_agreement"]["estimate"] > 0.2        # negative estimates are shown, not clipped


def test_A_gui_page_is_registered_in_the_main_window_sections():
    from statexplore import extensions as ext

    titles = [p.title for p in ext.pages()]
    assert "Agreement" in titles
    from statexplore.gui import main_window as MW

    assert "Agreement" in MW.SECTIONS
