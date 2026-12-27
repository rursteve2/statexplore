"""v1.8.0 work package F, AUD171-001 (docs/v1.8.0/PLAN_v1.8.0.md section 3, validation row MA-036): data exactly on a published
limit of the preflight. Whole numbers with a sample SD of exactly 1, so the distance from the limit is known without rounding."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import parse
from statexplore.analysis.sem import preflight as PF
from statexplore.core.importers import import_file

PATH_MODEL = "m ~ x\ny ~ x + m"
SIZES = {1 + sum(j * j for j in range(-k, k + 1)): k for k in range(5, 12)}          # rows: k
STORED = Path(__file__).parent / "fixtures" / "v171" / "stored_v171" / "stored_v171_limit.sxp"


def unit(n, order=None):
    """n whole numbers with mean 0 and sample SD exactly 1."""
    k = SIZES[n]
    d = np.zeros(n, dtype=int)
    d[:2 * k + 1] = np.arange(-k, k + 1)
    assert d.sum() == 0 and d @ d == n - 1
    return d if order is None else np.random.default_rng(order).permutation(d)


def preflight(tmp_path, df, syntax=PATH_MODEL, **options):
    path = tmp_path / "d.csv"
    df.to_csv(path, index=False)
    return E.prepare(import_file(path), parse(syntax).with_options(**options))[2]


def refused(pre):
    assert {i.rid for i in pre.blockers()} <= {"sem.data.scale_unsupported"}, pre.issues
    return pre.blocked


def noise(n):
    return np.random.default_rng(n).normal(size=(2, n))


@pytest.mark.parametrize("design", ["one", "fiml", "group"])
@pytest.mark.parametrize("n", SIZES)
def test_MA036_predictor_mean_follows_the_published_limit(n, design, tmp_path):
    """126 cases: below 2,000 SD accepted, refused from 2,000 on."""
    m, y = noise(n)
    got = {}
    for mean in (-2001, -2000, -1999, 1999, 2000, 2001):
        df, opt = pd.DataFrame({"x": unit(n) + mean, "m": m, "y": y}), {}
        if design == "fiml":
            df.loc[df.index % 7 == 3, "y"] = np.nan
            opt = {"missing": "fiml"}
        if design == "group":
            df, opt = pd.concat([df.assign(g="A"), df.assign(g="B")], ignore_index=True), {"group": "g"}
        got[mean] = refused(preflight(tmp_path, df, **opt))
    assert got == {mean: abs(mean) >= 2000 for mean in got}


INCLUDED = {                      # values of y as written in the file, accepted?
    "mean 999,999": (lambda d: d + 999_999, True), "mean 1,000,000": (lambda d: d + 1_000_000, True),
    "mean 1,000,001": (lambda d: d + 1_000_001, False), "SD 1e7": (lambda d: d * 10 ** 7, True),
    "SD 1.0001e7": (lambda d: d * 10_001_000, False), "SD 1e-4": (lambda d: [f"{v}e-4" for v in d], True),
    "SD 0.9999e-4": (lambda d: [f"{v * 0.9999:.4f}e-4" for v in d], False)}


@pytest.mark.parametrize("n", SIZES)
def test_MA036_included_limits_accept_data_exactly_on_them(n, tmp_path):
    """49 cases: outcome mean 1,000,000 SD, SD 0.0001 and 10,000,000 are inside."""
    m, x = noise(n)
    d = unit(n, order=n)
    got = {k: not refused(preflight(tmp_path, pd.DataFrame({"x": x, "m": m, "y": f(d)}))) for k, (f, _ok) in INCLUDED.items()}
    assert got == {k: ok for k, (_f, ok) in INCLUDED.items()}


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("n", [111, 183, 571])
def test_MA036_neither_row_order_nor_sign_decides(n, sign, tmp_path):
    m, y = noise(n)
    for order in range(4):
        d = unit(n, order=order)
        assert refused(preflight(tmp_path, pd.DataFrame({"x": sign * (d + 2000), "m": m, "y": y}))), order
        assert not refused(preflight(tmp_path, pd.DataFrame({"x": m, "m": y, "y": sign * (d + 1_000_000)}))), order


@pytest.mark.parametrize("n", [111, 183])
@pytest.mark.parametrize("limit, inside", [(2000, False), (1_000_000, True)])
def test_MA036_a_millionth_beside_the_limit_is_not_on_it(n, limit, inside, tmp_path):
    m, z = noise(n)
    d = unit(n).astype(float)
    for e, beyond in ((-1e-6, False), (1e-6, True)):
        v = d + limit * (1 + e)
        other = {"x": v, "y": z} if limit == 2000 else {"x": z, "y": v}
        assert refused(preflight(tmp_path, pd.DataFrame({**other, "m": m}))) is beyond, e
    for f, sd_ok in ((1 - 1e-6, True), (1 + 1e-6, False)):       # the largest SD, in the same way
        assert refused(preflight(tmp_path, pd.DataFrame({"x": z, "m": m, "y": d * 1e7 * f}))) is (not sd_ok), f


@pytest.mark.parametrize("limit", [2e3, 1e6, 1e-4, 1e7])
def test_MA036_comparison_function(limit):
    assert [PF.beside(limit * (1 + e), limit) for e in (-1e-6, -1e-12, 0.0, 1e-12, 1e-6)] == [-1, 0, 0, 0, 1]
    assert PF.beside(float("inf"), limit) == 1 and PF.beside(0.0, limit) == -1


def test_MA036_message_names_variable_group_and_way_out(tmp_path):
    m, y = noise(111)
    d = unit(111)
    df = pd.concat([pd.DataFrame({"x": d, "m": m, "y": y, "g": "A"}), pd.DataFrame({"x": d + 2000, "m": m, "y": y, "g": "B"})])
    i, = preflight(tmp_path, df, group="g").blockers()
    assert i.facts["variable"] == "x" and i.facts["group"] == "B" and i.detail.startswith("x in group B (")
    assert "2,000 standard deviations away from 0" in i.detail and "supported: below 2,000 for a predictor" in i.detail
    assert "subtract a constant, for example the overall mean, the same in every group" in i.detail


def test_MA036_stored_v171_result_on_the_limit_opens_unchanged(tmp_path):
    """Written by the unmodified v1.7.1 (fixtures/v171/stored_v171/make.py), which accepted this data by rounding."""
    from statexplore.analysis.sem import report as RP
    from statexplore.core.project import Project

    p = tmp_path / "stored.sxp"
    shutil.copyfile(STORED, p)
    proj = Project.open(p)
    old, = proj.results
    c, before = old.values["sem"], json.dumps(old.values, sort_keys=True)
    assert {s["variable"]: round(s["mean_in_sd"], 6) for s in c["preflight"]["scales"]}["x"] == 2000
    assert c["state"] == "fitted" and c["admissibility"]["interpretable"] is True
    assert c["fit"]["chisq"] == 0.1286165375630901 and "χ²(1" in RP.narrative(old)
    assert [s.status(proj.dataset).current for s in proj.sem.slots] == [True]
    assert json.dumps(old.values, sort_keys=True) == before
    proj.save(tmp_path / "again.sxp")
    again, = Project.open(tmp_path / "again.sxp").results
    assert json.dumps(again.values, sort_keys=True) == before
    assert E.prepare(proj.dataset, parse("m ~ x\ny ~ m"))[2].blocked                   # a new fit follows the rule
