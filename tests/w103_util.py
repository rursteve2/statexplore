"""Shared helpers for the W1.03 tests (categorical, rank, margin): fixture pinning, dataset loading, table access and
the archived per-key comparator. Expected values come from the archived fixtures or from independent SciPy /
statsmodels / own-formula oracles; never from application output."""
from __future__ import annotations

import csv
import hashlib
import math
from pathlib import Path

import pandas as pd

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.importers import import_file

A3 = Path(__file__).parent / "fixtures" / "a3"
# SHA-256 of the byte copies (identical to Permanent Fixtures v0.16.0 SHA256SUMS_v0160.txt)
PINS = {
    "PF005/SX021_Equivalence.csv": "a7681e35ca128c0e6162c25eeff4d6ada820eae959d465b4d6263ce2ba6f98d2",
    "PF005/SX021_Cases.csv": "d8d3c685b947fb8a380ba479ec7cb3b52abb4e907339eb2368c63bf89a8682c2",
    "PF005/PF005_expected.csv": "8128f066ea071fccdccc11a370f4b91a6273895e92200ae5d7a926f0f1cceca6",
    "PF019_031/expected.csv": "82b1aeeaf434f34330345b0e8b691fd6ec330066ce3dc0ce2f9c122864bc2f2f",
    "PF019_031/SX001_Independent_Groups.csv": "d3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f",
    "PF019_031/SX002_Paired_Repeated.csv": "77e15168b85d1ab35fac89680c955888079c8200ff8a99bcb4e227da8278c90b",
    "PF032_041/accepted_comparisons.csv": "4974998fe0f12ad1ae34ba47bbfdfb406f6c494ae0fac62d78f44a36be77e467",
    "PF002/SX006_Independent.csv": "1e8bd8c188895d22403971f63979109cf1c963d36367334cb951faf0aa7de10b",
    "PF002/SX006_Paired.csv": "92048cef150c12066093313ae1490b22b20fe77185d97b2662063ae03927f1fb",
    "PF002/SX006_Tables.csv": "3a418e327b418bd653a59556a5f042bb63b8e7d7f2c11c4cafb5433e2bdb6559",
    "PF002/expected.csv": "4d86ca283f47fb67c49b36667bddbee4153c383d4e9bd33ab33bba9a335a194a",
    "PF002/expected_status.csv": "62f0c6ebe9abdfe5bad9dcd392c22472cf6fd422a6f21a48364a433889257759",
    "PF010_012/expected.csv": "1789e43ae90282bd13c9b4ef1de2388793b3844cb1402a5850f081753cf5a0c2",
    "PF010_012/expected_status.csv": "93fcda9416ec8a4d0557ff93bf18fd34b142586c4a9f9f23571d82a11a048705",
}


def pinned(rel: str) -> Path:
    p = A3 / rel
    assert hashlib.sha256(p.read_bytes()).hexdigest() == PINS[rel], f"fixture bytes changed: {rel}"
    return p


def rows(rel: str) -> list[dict[str, str]]:
    with open(pinned(rel), newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def pf_keys(rel: str, campaign: str | None = None, prefix: str = "") -> dict[str, tuple[float, float, float]]:
    """PF019_031-style expected.csv (campaign,key,expected,atol,rtol) -> key -> (value, atol, rtol)."""
    out = {}
    for r in rows(rel):
        if (campaign is None or r["campaign"] == campaign) and r["key"].startswith(prefix):
            out[r["key"]] = (float(r["expected"]), float(r["atol"]), float(r["rtol"]))
    return out


def close(got: float, value: float, atol: float, rtol: float) -> bool:
    return got is not None and math.isfinite(got) and abs(got - value) <= atol + rtol * abs(value)


def load(tmp_path, df: pd.DataFrame | Path, measures: dict[str, str] | None = None, name: str = "d.csv"):
    if isinstance(df, Path):
        p = df
    else:
        p = tmp_path / name
        df.to_csv(p, index=False)
    ds = import_file(p)
    for v, m in (measures or {}).items():
        if ds.var(v).measure.value != m:
            ds.set_variable_field(v, "measure", m)
    return ds


def run(session, ds, key, vars_, opts=None):
    res, _ = run_analysis(session, ds, BY_KEY[key], vars_, opts or {})
    return res


def tab(res, name) -> list[dict]:
    hits = [t for t in res.tables if t.name == name]
    assert len(hits) == 1, (name, [t.name for t in res.tables], res.messages)
    return [dict(zip(hits[0].columns, r)) for r in hits[0].rows]


def errors(res) -> str:
    return " | ".join(res.messages)
