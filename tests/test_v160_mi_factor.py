"""v1.6.0 workstream I, I06 (PF123): EFA after MI - reference solution of the average correlation matrix, alignment
of each imputation's varimax solution (permutation / signs by Tucker congruence), the labelled descriptive aligned
summary, the gated pooled inference (bootstrap within-variance, Rubin df = Inf) and the refusals, on the FROZEN
completions of tests/fixtures/v160/PF123_mi_efa against the independent native-R oracle (oracle.R; same seed rule for
the bootstrap draws). Tiers: ROT for aligned loadings (abs 1e-4; same factanal call: observed agreement is ~1e-12),
BOOTFIX for the bootstrap variances (identical stored seed rule; rel 1e-6)."""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
import pytest

from statexplore.core.importers import import_file
from statexplore.mi import factor_mi as FM
from statexplore.mi import records
from statexplore.mi import routes as R

pytestmark = pytest.mark.r
FX = Path(__file__).parent / "fixtures" / "v160" / "PF123_mi_efa"
EXP = {r["key"]: float(r["expected"]) for r in csv.DictReader((FX / "expected.csv").open(encoding="utf-8"))}
ITEMS = [f"q{j}" for j in range(1, 7)]
ID = R.SetIdentity(set_id="PF123-efa", m_planned=4)


def _load(tmp, stem):
    p = tmp / f"{stem}_data.csv"
    p.write_bytes((FX / f"{stem}_data.csv").read_bytes())
    ds = import_file(p)
    for v in ITEMS:
        ds.set_variable_field(v, "measure", "continuous")
    long = pd.read_csv(FX / f"{stem}_completions.csv")
    frames = []
    for i in sorted(long[".imp"].unique()):
        f = long[long[".imp"] == i].drop(columns=[".imp", ".id"]).reset_index(drop=True)
        f.index = ds.raw.index
        frames.append(f)
    return ds, frames


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    return _load(tmp_path_factory.mktemp("efa"), "efa")


@pytest.fixture(scope="module")
def data2(tmp_path_factory):
    return _load(tmp_path_factory.mktemp("efa2"), "efa2")


def test_I06_aligned_summary_and_reference_match_oracle(r_worker, data, tmp_path):
    ds, fr = data
    rec = FM.run(r_worker, ds, ITEMS, 2, fr, ID, workdir=tmp_path)
    assert rec["status"] == "ok" and rec["route_id"] == "I06.efa.aligned_summary" and "terms" not in rec
    for a in range(1, 7):
        for f in (1, 2):
            k = f"q{a}:F{f}"
            assert abs(rec["aligned_summary"]["loadings"][k] - EXP[f"efa.{k}.mean"]) <= 1e-4
            assert abs(rec["reference"]["loadings"][k] - EXP[f"efa.{k}.ref"]) <= 1e-4
    for i, p in enumerate(rec["per_imputation"], start=1):
        assert abs(min(p["congruence"]) - EXP[f"efa.cong.min.{i}"]) <= 1e-6
    assert "DESCRIPTIVE" in rec["aligned_summary"]["label"] and "not pooled loadings" in rec["reference"]["label"]
    records.seal(rec)


def test_I06_pooled_inference_gated_by_calibration_and_invalid_bootstrap(r_worker, data, data2, tmp_path, monkeypatch):
    ds, fr = data
    monkeypatch.setitem(FM.CALIBRATION, "pooled_inference", "FAIL")
    rec = FM.run(r_worker, ds, ITEMS, 2, fr, ID, inference=True, B=20, seed=77, workdir=tmp_path / "a")
    assert rec["status"] == "ok" and "terms" not in rec
    assert any("[i06.efa.pooled_inference]" in n and "calibration status FAIL" in n for n in rec["notes"])
    monkeypatch.setitem(FM.CALIBRATION, "pooled_inference", "PASS")
    # weak loadings: Heywood bootstrap fits above 5 % in imputations 2-4 -> inference withheld (counts = oracle)
    rec = FM.run(r_worker, ds, ITEMS, 2, fr, ID, inference=True, B=20, seed=77, workdir=tmp_path / "b")
    assert "terms" not in rec and any("invalid bootstrap" in n for n in rec["notes"])
    assert [p["boot_invalid"] for p in rec["per_imputation"]] == [int(EXP[f"efa.boot_invalid.{i}"]) for i in range(1, 5)]
    ds2, fr2 = data2
    rec = FM.run(r_worker, ds2, ITEMS, 2, fr2, ID, inference=True, B=20, seed=77, workdir=tmp_path / "c")
    assert rec["route_id"] == "I06.efa.pooled_inference", rec["notes"]
    for t in rec["terms"]:
        k = f"efa2.{t['term']}"
        assert abs(t["qbar"] - EXP[f"{k}.mean"]) <= 1e-4
        assert t["ubar"] == pytest.approx(EXP[f"{k}.ubar"], rel=1e-6)
        assert t["t"] == pytest.approx(EXP[f"{k}.t"], rel=1e-6)
        assert t["df"] == pytest.approx(EXP[f"{k}.df"], rel=1e-6)


def test_I06_refusals(r_worker, data, tmp_path):
    ds, fr = data
    assert FM.run(r_worker, ds, ITEMS, 2, fr, ID, aligned=False)["capability_id"] == "i06.efa.unaligned_average"
    assert FM.run(r_worker, ds, ITEMS, 2, fr, ID, rotation="promax")["capability_id"] == "i06.efa.structure_mismatch"
    assert FM.run(r_worker, ds, ITEMS, 3, fr, ID)["capability_id"] == "i06.efa.structure_mismatch"
    # one imputation whose items carry a different structure (columns permuted within the factor): congruence fails
    bad = [f.copy() for f in fr]
    bad[2][["q1", "q4"]] = bad[2][["q4", "q1"]].to_numpy()
    obs1, obs4 = ds.raw["q1"].notna(), ds.raw["q4"].notna()
    r = FM.run(r_worker, ds, ITEMS, 2, bad, ID, workdir=tmp_path / "c")
    assert r["status"] == "refused" and r["capability_id"] in ("i06.efa.structure_mismatch",)
    del obs1, obs4
