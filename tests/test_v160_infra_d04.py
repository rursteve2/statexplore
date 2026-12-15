"""v1.6.0 D04: person / group / grand means and centred variables with explicit eligible rows and weighting.

Oracle: PF106 `expected_center.csv` (pure-Python oracle_pf106.py, committed before this code ran)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, DerivedRefused, SourceInfo
from statexplore.core.derive import DerivedSpec, FilterSpec
from statexplore.core.importers import _infer_meta
from statexplore.core.lineage import mask_digest

PF = Path(__file__).resolve().parent / "fixtures" / "v160" / "PF106_longitudinal"
EXP = pd.read_csv(PF / "expected_center.csv")
LE3 = [{"variable": "visit", "op": "<=", "value": 3}]


def _ds() -> Dataset:
    df = pd.read_csv(PF / "long.csv", dtype={"site": str, "pid": str, "date": str})
    return Dataset(df, [_infer_meta(i, c, df[c]) for i, c in enumerate(df.columns)], SourceInfo("long.csv", "csv"))


def _close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    assert np.array_equal(np.isnan(a), np.isnan(b))
    m = ~np.isnan(b)
    assert np.all(np.abs(a[m] - b[m]) <= 1e-10 * np.maximum(1, np.abs(b[m])))


@pytest.mark.parametrize("label, elig", [("all", []), ("visit_le_3", LE3)])
def test_D04_center_ops_match_oracle(label, elig):
    ds = _ds()
    e = EXP[EXP.elig == label].sort_values("row")
    specs = {"pm": DerivedSpec("pm", "group_mean", ["x"], {"group": "pid", "eligible": elig}),
             "w": DerivedSpec("w", "center_within", ["x"], {"group": "pid", "eligible": elig}),
             "bo": DerivedSpec("bo", "between_grand", ["x"], {"group": "pid", "eligible": elig, "weight": "observation"}),
             "bp": DerivedSpec("bp", "between_grand", ["x"], {"group": "pid", "eligible": elig, "weight": "person"}),
             "go": DerivedSpec("go", "center_grand", ["x"], {"eligible": elig, "weight": "observation"}),
             "gp": DerivedSpec("gp", "center_grand", ["x"], {"group": "pid", "eligible": elig, "weight": "person"})}
    for s in specs.values():
        ds.add_derived(s, confirmed=True)
    _close(ds.column("pm"), e["pm"])
    _close(ds.column("w"), e["within"])
    _close(ds.column("bo"), e["between_obs"])
    _close(ds.column("bp"), e["between_person"])
    x = pd.read_csv(PF / "long.csv")["x"].to_numpy(float)
    in_elig = np.ones(len(x), bool) if not elig else pd.read_csv(PF / "long.csv")["visit"].to_numpy() <= 3
    _close(ds.column("go"), np.where(in_elig, x - e["grand_obs"].to_numpy(), np.nan))
    _close(ds.column("gp"), np.where(in_elig, x - e["grand_person"].to_numpy(), np.nan))
    node = ds.lineage.node("w")
    want = pd.Series(in_elig, index=ds.raw.index)
    assert node.sample_digest == mask_digest(want) and "pid" in node.source_ids
    flags = node.extra.get("flags", [])
    assert any(f["id"] == "d04.center.singleton" for f in flags)        # S10-30 has a single eligible observation


def test_D04_stale_sample_refused_until_samples_match():
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import AnalysisInputError, validate

    ds = _ds()
    ds.add_derived(DerivedSpec("w3", "center_within", ["x"], {"group": "pid", "eligible": LE3}))
    with pytest.raises(DerivedRefused) as e:          # centred on visits <= 3, analysed on all rows
        ds.require_current(["w3"])
    assert e.value.rid == "d04.center.stale_sample"
    with pytest.raises(AnalysisInputError, match=r"d04.center.stale_sample"):
        validate(BY_KEY["t_one_sample"], ds, {"dependent": ["w3"]}, {})
    ds.add_filter(FilterSpec("visit", "<=", 3))       # the analysed rows now equal the centring sample
    ds.require_current(["w3"])
    ds.add_derived(DerivedSpec("wall", "center_within", ["x"], {"group": "pid", "eligible": []}))
    with pytest.raises(DerivedRefused) as e:          # centred on all rows, analysed on a filtered subset
        ds.require_current(["wall"])
    assert e.value.rid == "d04.center.stale_sample"


def test_D04_refuse_mixed_or_missing_group_ids_and_undeclared_weight():
    df = pd.DataFrame({"g": pd.Series(["a", "a", 3, 3], dtype=object), "h": [1.0, None, 2.0, 2.0],
                       "x": [1.0, 2.0, 3.0, 4.0]})
    ds = Dataset(df, [_infer_meta(i, c, df[c]) for i, c in enumerate(df.columns)], SourceInfo("m.csv", "csv"))
    for group in ("g", "h"):
        with pytest.raises(DerivedRefused) as e:
            ds.add_derived(DerivedSpec("c", "center_within", ["x"], {"group": group, "eligible": []}))
        assert e.value.rid == "d04.center.mixed_ids", group
    from statexplore.core.dataset import DatasetError
    with pytest.raises(DatasetError):                  # grand-mean weighting must be declared
        ds.add_derived(DerivedSpec("c", "center_grand", ["x"], {"eligible": []}))
    with pytest.raises(DatasetError):                  # a group op needs its group
        ds.add_derived(DerivedSpec("c", "group_mean", ["x"], {"eligible": []}))
    assert ds.derived == {}
