"""v1.6.0 workstream I, I05 (PF123): pooled alpha / ICC(1) / variance components on the transformed scale, on the
FROZEN completions of tests/fixtures/v160/PF123_mi_bounded, against the independent native-R oracle (psych::alpha and
the van Zyl et al. 2000 variance written out; stats::aov mean squares; Rubin with df = Inf). Tier CF
(|a - o| <= 1e-10 max(1, |o|)). Refusal controls: boundary variance component in one imputation, unbalanced
clusters, raw-scale pooling, calibration-failed gate. The release status of each route follows the predeclared C3
calibration (transformed.CALIBRATION)."""
from __future__ import annotations

import csv
import math
from pathlib import Path

import pandas as pd
import pytest

from statexplore.core.importers import import_file
from statexplore.mi import records
from statexplore.mi import routes as R
from statexplore.mi import transformed as T

FX = Path(__file__).parent / "fixtures" / "v160" / "PF123_mi_bounded"
EXP = {r["key"]: float(r["expected"]) for r in csv.DictReader((FX / "expected.csv").open(encoding="utf-8"))}


def _load(tmp, stem):
    p = tmp / f"{stem}_data.csv"
    p.write_bytes((FX / f"{stem}_data.csv").read_bytes())
    ds = import_file(p)
    for v in ds.variables:
        if ds.var(v).storage.value == "numeric":
            ds.set_variable_field(v, "measure", "continuous")
    long = pd.read_csv(FX / f"{stem}_completions.csv")
    frames = []
    for i in sorted(long[".imp"].unique()):
        f = long[long[".imp"] == i].drop(columns=[".imp", ".id"]).reset_index(drop=True)
        f.index = ds.raw.index
        frames.append(f)
    return ds, frames


def _cf(a, o, key):
    assert abs(float(a) - o) <= 1e-10 * max(1.0, abs(o)), (key, a, o)


ID = R.SetIdentity(set_id="PF123", m_planned=5)


@pytest.fixture(autouse=True)
def _algebra_gate(request, monkeypatch):
    """The pooling algebra is checked with the release gate opened; the SHIPPED gate (C3 FAIL) is tested separately."""
    if "shipped" not in request.node.name:
        for k in T.KINDS:
            monkeypatch.setitem(T.CALIBRATION, k, "PASS")


def test_I05_shipped_state_is_typed_refusal_after_failed_calibration(tmp_path):
    assert T.CALIBRATION == {"alpha": "FAIL", "icc1": "FAIL", "vc_oneway": "FAIL"}
    ds, fr = _load(tmp_path, "items")
    rec = T.run(ds, "alpha", fr, ID, items=[f"i{j}" for j in range(1, 6)])
    assert rec["status"] == "refused" and rec["capability_id"] == "i05.pool.calibration_failed"
    assert "PF123" in rec["message"]


def test_I05_alpha_transformed_pooling_matches_oracle(tmp_path):
    ds, fr = _load(tmp_path, "items")
    rec = T.run(ds, "alpha", fr, ID, items=[f"i{j}" for j in range(1, 6)])
    assert rec["status"] == "ok" and rec["route_id"] == "I05.pool.alpha.transformed"
    for i, p in enumerate(rec["per_imputation"], start=1):
        _cf(p["coefficient"], EXP[f"alpha.imp{i}"], f"alpha {i}")
        _cf(p["variance"], EXP[f"alpha.var{i}"], f"var {i}")
    t = rec["terms"][0]
    for k, o in (("qbar", "qbar"), ("ubar", "ubar"), ("b", "b"), ("t", "t"), ("df", "df"), ("ci_low", "lo"),
                 ("ci_high", "hi")):
        _cf(t[k], EXP[f"alpha.{o}"], k)
    c = t["coefficient"]
    _cf(c["estimate"], EXP["alpha.est"], "est")
    _cf(c["ci_low"], EXP["alpha.ci_low"], "lo")
    _cf(c["ci_high"], EXP["alpha.ci_high"], "hi")
    assert c["ci_low"] < c["estimate"] < c["ci_high"] < 1
    disp = records.display(records.seal(rec))
    assert disp["pooled"]["rows"][0][0] == "alpha" and disp["pooled"]["columns"][-1] == "ratio"
    assert disp["pooled"]["rows"][0][-1].startswith("alpha 0.81")


def test_I05_icc_and_variance_components_match_oracle(tmp_path):
    ds, fr = _load(tmp_path, "cluster2")
    rec = T.run(ds, "icc1", fr, ID, outcome="y", cluster="g")
    t = rec["terms"][0]
    for k, o in (("qbar", "qbar"), ("t", "t"), ("df", "df"), ("ci_low", "lo"), ("ci_high", "hi")):
        _cf(t[k], EXP[f"cluster2.z.{o}"], k)
    _cf(t["coefficient"]["estimate"], EXP["cluster2.icc.est"], "icc")
    _cf(t["coefficient"]["ci_low"], EXP["cluster2.icc.ci_low"], "icc lo")
    vc = T.run(ds, "vc_oneway", fr, ID, outcome="y", cluster="g")
    assert vc["status"] == "ok"
    for j, nm in ((0, "b"), (1, "w")):
        for k, o in (("qbar", "qbar"), ("t", "t"), ("df", "df"), ("ci_low", "lo"), ("ci_high", "hi")):
            _cf(vc["terms"][j][k], EXP[f"cluster2.{nm}.{o}"], f"{nm}.{k}")
        assert vc["terms"][j]["p"] is None          # no test of 'variance = 1'
        assert vc["terms"][j]["coefficient"]["estimate"] == pytest.approx(math.exp(EXP[f"cluster2.{nm}.qbar"]),
                                                                          rel=1e-12)


def test_I05_boundary_component_in_one_imputation_is_refused(tmp_path):
    ds, fr = _load(tmp_path, "cluster")
    assert EXP["cluster.sb.imp1"] < 0                       # the oracle confirms MSB < MSW in imputation 1
    rec = T.run(ds, "vc_oneway", fr, ID, outcome="y", cluster="g")
    assert rec["status"] == "refused" and rec["capability_id"] == "i05.pool.singular" and "imputation 1" in rec["message"]
    icc = T.run(ds, "icc1", fr, ID, outcome="y", cluster="g")     # a negative ICC is inside the z domain
    assert icc["status"] == "ok"
    _cf(icc["terms"][0]["qbar"], EXP["cluster.z.qbar"], "z")


def test_I05_refusals_raw_scale_unbalanced_and_calibration_gate(tmp_path, monkeypatch):
    ds, fr = _load(tmp_path, "cluster2")
    assert T.run(ds, "icc1", fr, ID, outcome="y", cluster="g", scale="raw")["capability_id"] == "i05.pool.bounded_naive"
    src = pd.read_csv(FX / "cluster2_data.csv")
    src.loc[0, "g"] = 2                                       # cluster 1 now has 3 rows, cluster 2 has 5
    p = tmp_path / "unb.csv"
    p.write_bytes(src.to_csv(index=False, na_rep="", lineterminator="\n").encode())
    dsu = import_file(p)
    fru = [f.assign(g=src["g"].to_numpy()) for f in fr]
    rec = T.run(dsu, "icc1", fru, ID, outcome="y", cluster="g")
    assert rec["status"] == "refused" and rec["capability_id"] == "i05.pool.singular" and "unbalanced" in rec["message"]
    monkeypatch.setitem(T.CALIBRATION, "icc1", "FAIL")
    r = T.run(ds, "icc1", fr, ID, outcome="y", cluster="g")
    assert r["capability_id"] == "i05.pool.calibration_failed" and "PF123" in r["message"]
