"""v1.6.0 workstream D: F09 comparison / explicit selection / loading diagnostics / publication table, typed records
(schema 0.12) and the factor visualizations (payloads built from stored values only).

Oracles: independent numpy (tests/v160_efa_oracle.py congruence / alignment), exact algebra on the stored numbers, and
immutability checks (the stored result is byte-identical before and after every F09 operation).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pytest

import v160_efa_oracle as O
from statexplore.analysis import factor_compare as FC
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.importers import import_file
from statexplore.core.refusals import Refused

F111 = Path(__file__).parent / "fixtures" / "v160" / "PF111_factor_matrices"


@pytest.fixture(scope="module")
def sess(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    return RSession(r_worker, tmp_path_factory.mktemp("efa_cmp") / "rs")


@pytest.fixture(scope="module")
def fits(sess):
    d = import_file(F111 / "cont12.csv")
    items = {"items": list(d.variables)}
    out = {}
    for name, opts in {"ml3_oblimin": {"n_factors": 3, "rotation": "oblimin"},
                       "ml3_varimax": {"n_factors": 3, "rotation": "varimax"},
                       "pa3_promax": {"n_factors": 3, "method": "pa", "rotation": "promax"},
                       "ml2_oblimin": {"n_factors": 2, "rotation": "oblimin"}}.items():
        out[name] = run_analysis(sess, d, BY_KEY["fa_efa"], items, opts)[0]
    out["pca3"] = run_analysis(sess, d, BY_KEY["fa_pca"], items, {"n_comp": 3, "rotate": "varimax"})[0]
    out["ret"] = run_analysis(sess, d, BY_KEY["fa_retention"], items, {"pa_B": 50})[0]
    out["pca_scores"] = run_analysis(sess, d, BY_KEY["fa_pca"], items, {"scores": "raw", "biplot_alpha": 0})[0]
    return out


def _frozen(res):
    return json.dumps(res.to_dict(), sort_keys=True, default=str)


def test_F09_same_sample_side_by_side_alignment_matches_oracle(fits):
    a, b, c = fits["ml3_oblimin"], fits["ml3_varimax"], fits["pa3_promax"]
    before = [_frozen(r) for r in (a, b, c)]
    sols = [FC.solution(r) for r in (a, b, c)]
    cmp = FC.compare(sols, reference=0)
    assert [r.n_used for r in (a, b, c)] == [490] * 3
    for k, row in enumerate(cmp["solutions"]):
        assert row["same_sample"] is True and "refusal" not in row
        al = row["alignment"]
        _La, _Pa, cong, perm = O.align(sols[k].pattern, sols[0].pattern)            # independent alignment
        assert al["order"] == list(perm)
        assert np.allclose(al["congruence"], cong, atol=1e-12)
        assert all(cg >= 0.85 for cg in al["congruence"])
        A = np.array(al["aligned_pattern"])
        assert np.allclose(A, _La, atol=1e-12)
    assert [_frozen(r) for r in (a, b, c)] == before                                   # immutable results


def test_F09_different_factor_counts_show_unmatched_never_forced(fits):
    sols = [FC.solution(fits["ml3_oblimin"]), FC.solution(fits["ml2_oblimin"])]
    cmp = FC.compare(sols, reference=0)
    al = cmp["solutions"][1]["alignment"]
    assert al["order"].count(None) == 1 and "different numbers of factors" in al["note"]
    assert np.isnan(np.array(al["aligned_pattern"], float)).any()


def test_F09_loading_diagnostics_descriptive_configurable(fits):
    sol = FC.solution(fits["ml3_oblimin"])
    for th in (FC.Thresholds(0.30, 0.20), FC.Thresholds(0.15, 0.40, "structure")):
        diag = FC.diagnostics(sol, th)
        M = sol.pattern if th.use == "pattern" else sol.structure
        for i, d in enumerate(diag):
            sal = [j + 1 for j in range(sol.m) if abs(M[i, j]) >= th.salient]
            assert d["salient_factors"] == sal and d["cross_loading"] == (len(sal) >= 2)
            assert d["low_communality"] == (sol.communality[i] < th.low_communality)
            assert d["thresholds"]["salient"] == th.salient
    with pytest.raises(FC.CompareError):
        FC.Thresholds(1.2, 0.2)


def test_F09_publication_table_labels_pattern_structure_phi(fits):
    t = FC.publication_table(FC.solution(fits["ml3_oblimin"]))
    assert t["columns"][1].endswith("pattern") and any(c.endswith("structure") for c in t["columns"])
    assert t["phi"] is not None and t["meta"]["n"] == 490 and t["meta"]["kind"] == "common factors"
    sol = FC.solution(fits["ml3_oblimin"])
    assert np.allclose([r["communality"] for r in t["rows"]], sol.communality)
    p = FC.publication_table(FC.solution(fits["pca3"]))
    assert p["meta"]["kind"] == "principal components" and "not common factors" in p["notes"] and p["phi"] is None


def test_F09_explicit_selection_record_append_only_and_round_trip(fits):
    sol = FC.solution(fits["ml3_oblimin"])
    sel = FC.FactorSelection(sol.items)
    with pytest.raises(FC.CompareError):
        sel.select(sol, items=list(sol.items), reason="three factors as designed", confirmed=False)
    with pytest.raises(FC.CompareError):
        sel.select(sol, items=list(sol.items), reason="  ", confirmed=True)
    e1 = sel.select(sol, items=list(sol.items), reason="three factors as designed", confirmed=True)
    e2 = sel.select(sol, items=list(sol.items[:-1]), reason="i12 off-topic content (my judgement)", confirmed=True)
    assert e1["number"] == 1 and e2["removed"] == [sol.items[-1]] and e2["confirmed_by_user"] is True
    d = sel.to_dict()
    back = FC.FactorSelection.from_dict(json.loads(json.dumps(d)))
    assert back.to_dict() == d
    bad = copy.deepcopy(d)
    bad["entries"][0]["items"] = bad["entries"][0]["items"][:3]
    with pytest.raises(FC.CompareError):
        FC.FactorSelection.from_dict(bad)                                           # tampering detected
    with pytest.raises(FC.CompareError):
        FC.FactorSelection.from_dict({**d, "payload": "sx-factor-selection/2"})      # newer payload refused
    ev = FC.scale_step_evidence(sel)
    assert ev["factor_selection"]["removed_by_user"] == [sol.items[-1]] and ev["reviewed"] == sol.result_id
    with pytest.raises(Refused):
        sel.auto_delete()


def test_F09_scale_assistant_api_integration_if_available(fits):
    """Workstream B's ScaleAssistant (v16/rel) consumes scale_step_evidence via attach('factor', ...). Skipped on a
    branch without it (the integrator runs it after merging)."""
    SA = pytest.importorskip("statexplore.analysis.scale_assistant")
    sol = FC.solution(fits["ml3_oblimin"])
    sel = FC.FactorSelection(sol.items)
    sel.select(sol, items=list(sol.items), reason="as designed", confirmed=True)
    a = SA.ScaleAssistant("wellbeing", list(sol.items))
    a.attach("factor", **FC.scale_step_evidence(sel))
    assert a.steps["factor"].evidence["factor_selection"]["number"] == 1
    assert a.active.items == tuple(sol.items)                                        # nothing removed by the call


def test_F_typed_records_schema_012(fits):
    from statexplore.core.registry import _typed_table
    from statexplore.core.typed_result import SCHEMA_012

    table = _typed_table()
    for key in ("ml3_oblimin", "pca3", "ret"):
        res = fits[key]
        from statexplore.analysis.factor import typed_body

        body = typed_body(res, table[res.kind], {})
        assert body["sample"]["n"] == 490 and body["estimand"]["routes"]
        json.dumps(body)
    b = typed_body(fits["ml3_oblimin"], table["fa_efa"], {})["descriptives"]
    assert b["rotation"] == "oblimin" and b["oblique"] is True and len(b["communality"]) == 12
    assert SCHEMA_012


def test_F_viz_payloads_from_stored_values(fits):
    from statexplore.viz import factor_viz as V
    from statexplore.viz.payload import check

    ps = V.payloads(fits["ret"])
    assert len(ps) == 1 and check(ps[0]) == []
    sup = fits["ret"].values["supplement"]["factor"]
    lay = {ly.id: ly for ly in ps[0].layers}
    assert lay["pca"].rows["y"] == sup["eig_pca"] and lay["null_fa"].rows["y"] == sup["pa"]["null_fa"]
    bp = V.payloads(fits["pca_scores"])
    assert len(bp) == 1 and check(bp[0]) == [] and "column principal" in bp[0].scale
    b = fits["pca_scores"].values["supplement"]["factor"]["biplot"]
    lay = {ly.id: ly for ly in bp[0].layers}
    assert lay["columns"].rows["x"] == b["columns"][0] and lay["rows"].rows["y"] == b["rows"][1]
    hp = V.heat_cells(fits["ml3_oblimin"], "pattern")
    hs = V.heat_cells(fits["ml3_oblimin"], "structure")
    sol = FC.solution(fits["ml3_oblimin"])
    assert hp["label"] == "PATTERN coefficients" and hs["label"].startswith("STRUCTURE")
    assert np.allclose(hp["values"], sol.pattern) and np.allclose(hs["values"], sol.pattern @ sol.phi)
    ho = V.heat_cells(fits["ml3_varimax"], "structure")
    assert "orthogonal" in ho["label"]
