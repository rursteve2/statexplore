"""v1.7.0 workstream res (E01, A "five existing R views"): the five R views of SEM results.

Oracles: the stored contract of the same fit. complete: bit-identical estimates / SEs in a fresh `Rscript --vanilla`
with the pinned libraries. educational (edu.sem, EXACT_EQUIVALENT): the exported concise lavaan script on the
consented prepared data, fresh Rscript, estimates / SEs / fit measures within rel 1e-8 (same data and options; only
summation order may differ). visualization: the script runs and draws both diagrams from its own sx_fit.
Negative controls: a refused / failed fit has no views (reasons only); a categorical item that is neither ordered
nor listed as continuous gives NOT_AVAILABLE, never silent recoding.
"""
from __future__ import annotations

import json

import pytest

from tests import v170_res_common as C

pytestmark = pytest.mark.r
REL = 1e-8


@pytest.fixture(scope="module")
def fits(tmp_path_factory):
    C.need_r()
    from statexplore.analysis.sem import SemOptions, parse
    from statexplore.analysis.sem import engine as E
    from statexplore.teaching_library import examples_sem as X

    base = tmp_path_factory.mktemp("res_rv")
    ws = []
    try:
        nurse = X.to_dataset(base / "nurse")
        paths = C.ds("paths.csv")
        miss = C.ds("missing.csv")
        out = {}
        for k, d, m in (("nurse_sem", nurse, X.sem_model()), ("paths", paths, C.paths_model(paths)),
                        ("mg", miss, parse(C.CFA, SemOptions(group="group", missing="fiml",
                                                             group_equal=("loadings",))))):
            ws.append(C.Worker(base / f"sess_{k}"))      # own session: the exact script names its data file
            r, _ = E.fit(ws[-1].session, d, m)
            assert r.status.value == "ok", (k, r.messages)
            out[k] = (d, r)
        yield out
    finally:
        for w in ws:
            w.close()


def _close(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= REL * max(1.0, abs(b))


def test_RES_E01_five_views_present_for_a_fitted_sem_result(fits):
    from statexplore.export.code_views import VIEW_ORDER, result_views

    d, r = fits["nurse_sem"]
    v = result_views(r, d, None)
    assert tuple(v) == VIEW_ORDER
    from statexplore.analysis.sem.rviews import stale_header, with_data_check

    sha = r.values["analysis_provenance"]["input_sha256"]                   # review round 1: data check + label
    assert v["complete"].text == stale_header(r, None) + with_data_check(r.script, sha) != r.script
    assert v["educational"].available and "lavaan::sem(model, data = your_data" in v["educational"].text
    assert v["visualization"].available and "lavaan::sem(" in v["visualization"].text
    assert not v["sensitivity"].available and "project" in v["sensitivity"].reason
    assert not v["design"].available
    for t in (v["complete"].text, v["educational"].text, v["visualization"].text):
        assert "http://" not in t and "https://" not in t                           # no network dependency


@pytest.mark.parametrize("key", ["nurse_sem", "mg"])
def test_RES_E01_complete_view_replays_bit_identically_in_fresh_r(fits, key, tmp_path):
    d, r = fits[key]
    out = tmp_path / "pe.json"
    done = C.run_fresh(r.script + C.dump_json("sx_result$blocks$parameters", out), tmp_path)
    assert done.returncode == 0, done.stderr[-2000:]
    fresh = json.loads(out.read_text(encoding="utf-8"))
    ps = r.values["sem"]["parameters"]
    assert len(fresh["est"]) == len(ps)
    for i, p in enumerate(ps):
        assert fresh["est"][i] == p["est"] and fresh["se"][i] == p["se"], p


@pytest.mark.parametrize("key", ["nurse_sem", "paths", "mg"])
def test_RES_E01_educational_route_is_exact_equivalent_in_fresh_r(fits, key, tmp_path):
    from statexplore.export import edu_code, edu_data

    d, r = fits[key]
    edu = edu_code.for_result(r)
    assert edu.status == "EXACT_EQUIVALENT" and edu.route_id == "edu.sem", edu.reason
    folder = edu_data.export(edu, r, d, tmp_path, include_data=True)
    script = (folder / edu_data.SCRIPT_NAME).read_text(encoding="utf-8")
    assert "sx_" not in script.split("# ---- Data ----")[-1].split("# ---- Model ----")[-1].replace("sx_pkg", "")
    out = tmp_path / "edu.json"
    probe = ("list(est = pe$est, se = pe$se, fm = as.list(lavaan::fitMeasures(fit, c('chisq', 'df', 'cfi', "
             "'rmsea', 'srmr'))), conv = lavaan::lavInspect(fit, 'converged'))")
    done = C.run_fresh(script + C.dump_json(probe, out), folder, name="run_edu.R")
    assert done.returncode == 0, done.stderr[-3000:]
    got = json.loads(out.read_text(encoding="utf-8"))
    c = r.values["sem"]
    want = [p for p in c["parameters"]]
    assert got["conv"] is True and len(got["est"]) == len(want)
    for i, p in enumerate(want):
        assert _close(got["est"][i], p["est"]) and _close(got["se"][i], p["se"]), (i, p, got["est"][i])
    for k in ("chisq", "df", "cfi", "rmsea", "srmr"):
        assert _close(got["fm"][k], c["fit"][k]), k


def test_RES_E01_visualization_view_draws_from_its_own_fit_in_fresh_r(fits, tmp_path):
    from statexplore.analysis.sem.rviews import PLOT_MARKER
    from statexplore.export.code_views import result_views

    d, r = fits["nurse_sem"]
    v = result_views(r, d, None)["visualization"]
    assert v.text.count(PLOT_MARKER) == 2 and "lavaan::parameterEstimates(sx_fit" in v.text
    done = C.run_fresh(v.text, tmp_path, name="vis.R")
    assert done.returncode == 0, done.stderr[-2000:]
    for f in ("sem_diagram.png", "sem_diagram_standardized.png"):
        assert (tmp_path / f).read_bytes()[:4] == b"\x89PNG", f


def test_RES_E01_sensitivity_view_lists_explicit_alternative_fits(fits, tmp_path):
    from statexplore.analysis.sem import engine as E
    from statexplore.analysis.sem import parse
    from statexplore.core.project import Project
    from statexplore.export.code_views import result_views

    C.need_r()
    d, r = fits["mg"]
    w = C.Worker(tmp_path / "s")
    try:
        from statexplore.analysis.sem import SemOptions

        alt, _ = E.fit(w.session, d, parse(C.CFA, SemOptions(group="group", missing="fiml")))   # configural copy
    finally:
        w.close()
    proj = Project(d)
    proj.add_result(r, {})
    proj.add_result(alt, {})
    v = result_views(r, d, proj)["sensitivity"]
    assert v.available and alt.script in v.text and "Nothing here selects" in v.text


def test_RES_E01_refused_result_has_reasons_not_code():
    from statexplore.analysis.sem import engine as E
    from statexplore.analysis.sem import parse
    from statexplore.export.code_views import result_views

    class NoR:
        def run(self, *a, **k):
            raise AssertionError("R must not run")

    res, _ = E.fit(NoR(), C.ds(), parse("A =~ id + a1 + a2"))
    v = result_views(res, None, None)
    assert all(not v[k].available and v[k].reason for k in v)
    from statexplore.export import edu_code

    assert edu_code.for_result(res).status == "NOT_AVAILABLE"


def test_RES_E01_edu_route_refuses_a_tampered_model_record(fits):
    import copy

    from statexplore.export import edu_code

    d, r = fits["nurse_sem"]
    r2 = copy.deepcopy(r)
    r2.values["sem"]["model"]["params"][1]["rhs"] = "opt3"           # stored model_hash no longer matches
    e = edu_code.for_result(r2)
    assert e.status == "NOT_AVAILABLE" and e.reason
