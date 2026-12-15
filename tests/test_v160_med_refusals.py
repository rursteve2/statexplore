"""v1.6.0 workstream G - typed refusals and flags of M01-M05 (no R needed: every refusal is decided before any
computation, except the interval-level ones, which are typed from the stored interval record). Each refusal: stable
id, visible reason, supported alternative (EXACT on ids)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from statexplore.analysis import mlmed as MED
from statexplore.core.importers import import_file
from statexplore.core.refusals import Refused, definitions
from statexplore.core.schema import AnalysisResult, EngineInfo, Status
from statexplore.extensions import ws_med

FIX = Path(__file__).parent / "fixtures" / "v160" / "PF117_mlmed"
V = dict(outcome=["y"], predictor=["x"], mediator=["m"], cluster=["cluster"])
BASE = dict(design="111", paths="fixed", interval="bootstrap", B=2000, R=20000, seed=1, weight="cluster", stage="none",
            target="within", w_values="", estimand="product", decomposition="within_between", order="x_m_y",
            identification="none", note="", conf=0.95)


def load(tmp_path, name, df=None):
    df = pd.read_csv(FIX / f"{name}.csv") if df is None else df
    p = tmp_path / f"{name}.csv"
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    for c in df.columns:
        ds.set_variable_field(c, "measure", "nominal" if c == "cluster" else "continuous")
    return ds


def refused(tmp_path, name, rid, vars_=None, key=MED.KIND_MED, df=None, **opts):
    ds = load(tmp_path, name, df)
    o = dict(BASE, **opts)
    res, art = MED.run(None, ds, key, vars_ or V, o)      # no session: a refusal never reaches R
    assert res.status is Status.INVALID, res.messages
    rec = res.values["refusal"]
    assert rec["id"] == rid
    assert rec["reason"].strip() and rec["alternative"].strip()
    assert f"[{rid}]" in res.messages[0] and "Supported alternative" in res.messages[0]
    assert art == {}
    return rec


def test_REF_every_declared_id_has_reason_and_alternative():
    d = definitions()
    for rid in ws_med.REFUSALS:
        assert d[rid].reason and d[rid].alternative, rid
    roster = {"m01.random_slopes.separate_models", "m01.conflated_levels", "m03.too_few_clusters", "m04.nonlinear",
              "m04.unaligned_draws", "m04.time_order", "m05.causal_language"}
    assert roster <= set(ws_med.REFUSALS)
    assert "l09.l2_varies_within" not in ws_med.REFUSALS          # E's id, reused, never redeclared


def test_M01_refuse_random_paths_failed_calibration_OWN_160_09(tmp_path):
    """Default: the random-path route failed its PF117 calibration and is refused with that evidence."""
    rec = refused(tmp_path, "med111_rs", "m01.random_slopes.unverified", paths="random", interval="mc_joint")
    assert "K5_111_rs" in rec["detail"]


@pytest.fixture
def random_on(monkeypatch):
    monkeypatch.setattr(MED, "RANDOM_PATHS_VERIFIED", True)      # developer verification of the refused route


def test_M01_refuse_separate_random_slopes(tmp_path, random_on):
    refused(tmp_path, "med111_rs", "m01.random_slopes.separate_models", paths="random", interval="mc_independent")


def test_M01_refuse_conflated_levels(tmp_path):
    refused(tmp_path, "med111_opp", "m01.conflated_levels", decomposition="none")


def test_M01_refuse_level1_without_within_variance(tmp_path):
    rec = refused(tmp_path, "med211", "m01.no_within_variance", design="111")      # X is level 2 in med211
    assert "x" in rec["detail"]


def test_M01_refuse_random_paths_design_and_bootstrap(tmp_path, random_on):
    refused(tmp_path, "med211", "m01.random_slopes.design", design="211", paths="random", interval="mc_joint")
    refused(tmp_path, "med111_rs", "m01.random_slopes.bootstrap", paths="random", interval="bootstrap")


def test_M02_refuse_level2_predictor_varying_within(tmp_path):
    rec = refused(tmp_path, "med111_opp", "l09.l2_varies_within", design="211")
    assert "2-1-1" in rec["detail"]
    refused(tmp_path, "med211", "l09.l2_varies_within", design="221")              # M varies within in med211


def test_M03_refuse_too_few_clusters(tmp_path):
    rec = refused(tmp_path, "few_clusters", "m03.too_few_clusters")
    assert rec["detail"].startswith("8 clusters")


def test_M03_refuse_collinear_cluster_level_paths(tmp_path):
    df = pd.read_csv(FIX / "med221.csv")
    rec = refused(tmp_path, "med221_col", "m03.collinear_paths", df=df.assign(m=2 * df.x + 1), design="221")
    assert "Y equation" in rec["detail"] or "M equation" in rec["detail"]
    ds = load(tmp_path, "med221")
    MED.plan(ds, V, dict(BASE, design="221"))                       # the real data: full rank, accepted


def test_M03_refuse_mc_joint_for_221(tmp_path):
    refused(tmp_path, "med221", "m03.mc_joint_unavailable", design="221", interval="mc_joint")


def test_M04_refuse_nonlinear_mediator_and_natural_effect(tmp_path):
    refused(tmp_path, "med111_opp_binm", "m04.nonlinear")
    refused(tmp_path, "med111_opp", "m04.nonlinear", estimand="natural")


def test_M04_refuse_time_order(tmp_path):
    refused(tmp_path, "med111_opp", "m04.time_order", order="m_before_x")
    refused(tmp_path, "med111_opp", "m04.time_order", order="y_before_m")


def test_M04_refuse_moderator_level_and_random_modmed(tmp_path, random_on):
    v = dict(V, moderator=["w"])
    refused(tmp_path, "modmed_second", "m04.moderator_level", v, stage="first", target="between")
    refused(tmp_path, "modmed_first", "m04.modmed_random", v, stage="first", paths="random", interval="mc_joint")


def test_M04_refuse_unaligned_draws():
    iv = {"B": 4, "invalid_ids": [2], "replicates": {"ind.within": [0.1, None, 0.2, 0.3], "ind.between": [0.1, None, 0.2]}}
    with pytest.raises(Refused) as e:
        MED.verify_aligned(iv)
    assert e.value.rid == "m04.unaligned_draws"
    iv["replicates"]["ind.between"] = [0.1, None, None, 0.3]          # a missing replicate that is not invalid
    with pytest.raises(Refused):
        MED.verify_aligned(iv)
    iv["replicates"]["ind.between"] = [0.1, None, 0.2, 0.3]
    MED.verify_aligned(iv)                                             # aligned: accepted


def _fake(iv, **opts):
    r = AnalysisResult(kind=MED.KIND_MED, title="t", engine=EngineInfo("R", ""), script="",
                       inputs={"options": dict(BASE, **opts)})
    r.values["supplement"] = {"mlmed": {"design": "111", "n_obs": 100, "n_clusters": 20, "cluster_sizes":
                                        {"min": 5, "median": 5, "max": 5}, "quantities": {"ind.within": 0.1},
                                        "ci_low": {"ind.within": 0.0}, "ci_high": {"ind.within": 0.2}, "interval": iv,
                                        "wvals": []}}
    return MED.finalize_mediation(r)


def test_M04_interval_withheld_unstable_bootstrap_and_cov_unavailable():
    res = _fake({"method": "bootstrap", "B": 100, "valid": 90, "invalid_error": 6, "invalid_convergence": 4,
                 "singular": 0, "withheld": "m04.unstable_bootstrap", "replicates": {"ind.within": [0.1] * 100},
                 "invalid_ids": list(range(1, 11))})
    assert res.values["interval_refusal"]["id"] == "m04.unstable_bootstrap"
    t = next(t for t in res.tables if t.name == "Level-specific indirect estimates")
    row = t.rows[0]
    assert row[5] is None and row[6] is None and "withheld [m04.unstable_bootstrap]" in row[7]
    assert res.status is Status.WARNING
    res = _fake({"method": "mc_joint", "R": 100, "withheld": "m04.mc_cov_unavailable"}, paths="random",
                interval="mc_joint")
    assert res.values["interval_refusal"]["id"] == "m04.mc_cov_unavailable"


def test_M05_refuse_causal_language(tmp_path):
    refused(tmp_path, "med111_opp", "m05.causal_language", note="Workload causes burnout through stress.")
    refused(tmp_path, "mod_cross", "m05.causal_language", dict(outcome=["y"], predictor=["x"], moderator=["w"],
                                                               cluster=["cluster"]), key=MED.KIND_MOD,
            note="The effect of x on y depends on w", family="gaussian", inference="satterthwaite",
            random_slope=False, w_level="auto")
    MED.causal_guard("Workload causes burnout through stress.", "assumptions_declared")    # declared: allowed
    MED.causal_guard("The indirect association was positive.", "none")                      # neutral wording


def test_M05_refuse_moderator_values(tmp_path):
    refused(tmp_path, "modmed_first", "m05.moderator_values", dict(V, moderator=["w"]), stage="first", w_values="1, a")
    with pytest.raises(Refused):
        MED.parse_values("1, 1")
    assert MED.parse_values(" -1; 0 , 2 ") == [-1.0, 0.0, 2.0]


def test_M05_refuse_declared_level2_moderator_varying_within(tmp_path):
    refused(tmp_path, "mod_cross", "l09.l2_varies_within", dict(outcome=["y2"], predictor=["x"], moderator=["w1"],
                                                                cluster=["cluster"]), key=MED.KIND_MOD,
            family="gaussian", inference="satterthwaite", random_slope=False, w_level="L2")


def test_FLAGS_few_clusters_concurrent_and_levels(tmp_path):
    df = pd.read_csv(FIX / "med111_opp.csv")
    ds = load(tmp_path, "med111_opp20", df[df.cluster <= 20])
    P = MED.plan(ds, V, dict(BASE, order="concurrent"))
    ids = [f["id"] for f in P.flags]
    assert ids == ["m03.few_clusters", "m04.concurrent"]
    assert P.levels == {"x": "L1", "m": "L1", "y": "L1"} and P.n_clusters == 20
    assert P.route_ids()[:2] == ["M01.med111.fixed.within", "M01.med111.fixed.between"]
