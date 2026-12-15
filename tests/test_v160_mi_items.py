"""v1.6.0 workstream I, I02 (PF121 part C): questionnaire item imputation (polr for ordinal items) and post-imputation
scoring with the confirmed D02 definition in every completed dataset, pooled by an inherited route; refusals for a
score imputed alongside its items, an unconfirmed / incomplete definition, and passive scoring of a non-simple scale.
Oracle: the score recomputed here with plain numpy from each completed dataset (reverse = min + max - x, sum), and
the pooled mean by Rubin's rules written out in numpy (Barnard-Rubin df, dfcom = n - 1)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.scoring import ScaleDefinition
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import engine, items as IT
from statexplore.mi import routes as R
from statexplore.mi.capabilities import MIRefusal
from statexplore.mi.missingness import freeze_view

ITEMS = ["i1", "i2", "i3", "i4"]
DEF = {"items": ITEMS, "range": [1, 5], "reverse": ["i3"], "rule": "complete", "aggregate": "sum"}


def _data(seed=121201, n=150):
    rng = np.random.default_rng(seed)
    f = rng.normal(size=n)
    cols = {}
    for j, it in enumerate(ITEMS):
        lat = (0.8 if it != "i3" else -0.8) * f + rng.normal(size=n)
        cols[it] = np.digitize(lat, [-1.2, -0.4, 0.4, 1.2]).astype(float) + 1
    df = pd.DataFrame(cols)
    df["age"] = (40 + 10 * f + rng.normal(0, 5, n)).round(2)
    for it in ("i1", "i2", "i4"):
        df.loc[rng.uniform(size=n) < 1 / (1 + np.exp(-(-2.0 + 0.04 * (df.age - 40)))), it] = np.nan
    full = df[ITEMS].notna().all(axis=1)
    rev = df[ITEMS].copy()
    rev["i3"] = 6 - rev["i3"]
    df["total"] = np.where(full, rev.sum(axis=1), np.nan)
    return df


def _ds(df):
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, Measure.ORDINAL if c in ITEMS else Measure.CONTINUOUS)
             for i, c in enumerate(df.columns)]
    ds = Dataset(df, metas, SourceInfo(path="pf121c.csv", format="csv"))
    for it in ITEMS:
        ds.var(it).value_labels = {float(k): str(k) for k in range(1, 6)}
    return ds


def test_I02_items_polr_post_imputation_scoring_and_pooled_mean(r_worker, tmp_path):
    df = _data()
    ds = _ds(df)
    defn = ScaleDefinition.from_simple("wellbeing", DEF, confirmed=True)
    view = freeze_view(ds, ITEMS + ["age", "total"])
    rec = IT.recommend(view, defn, auxiliaries=["age"], score_var="total", seed=121202, maxit=4)
    assert {t.name: t.method for t in rec.plan.targets} == {"i1": "polr", "i2": "polr", "i4": "polr"}
    assert "total" not in {t.name for t in rec.plan.targets} and all("total" not in t.predictors for t in rec.plan.targets)
    plan = rec.plan.with_m(3, recommended=rec.plan.m)
    s = engine.run(plan, view, tmp_path / "run", ds=ds)
    assert s.is_complete
    frames = IT.score_frames(defn, s.completed_all(), "total")
    for f in frames:
        x = f[ITEMS].to_numpy(dtype=float)
        assert set(np.unique(x)) <= {1.0, 2.0, 3.0, 4.0, 5.0}          # imputed within the declared categories
        oracle = x[:, 0] + x[:, 1] + (6 - x[:, 2]) + x[:, 3]
        assert np.array_equal(f["total"].to_numpy(dtype=float), oracle)
        obs = df.total.notna().to_numpy()
        assert np.array_equal(f["total"].to_numpy(dtype=float)[obs], df.total.to_numpy()[obs])   # observed scores kept
    spec = R.MIAnalysisSpec("t_one_sample", {"dependent": ["total"]}, {"mu": 0.0})
    out = R.run(r_worker, ds, spec, [f[ITEMS + ["age", "total"]] for f in frames], R.SetIdentity(set_id=s.set_id),
                workdir=tmp_path / "pool")
    assert out["status"] in ("ok", "warning"), out.get("message")
    q = np.array([f["total"].mean() for f in frames])
    u = np.array([f["total"].var(ddof=1) / len(f) for f in frames])
    m, n = len(q), len(frames[0])
    b, ubar = q.var(ddof=1), u.mean()
    t = ubar + (1 + 1 / m) * b
    lam = (1 + 1 / m) * b / t
    dfc = n - 1
    nu = 1 / (1 / ((m - 1) / lam ** 2) + 1 / ((dfc + 1) / (dfc + 3) * dfc * (1 - lam)))
    term = out["terms"][0]
    assert term["qbar"] == pytest.approx(q.mean(), rel=1e-12)
    assert term["t"] == pytest.approx(t, rel=1e-9) and term["df"] == pytest.approx(nu, rel=1e-9)
    assert term["ci_low"] == pytest.approx(q.mean() - stats.t.ppf(0.975, nu) * math.sqrt(t), rel=1e-9)


def test_I02_refusals_and_passive_score():
    df = _data()
    ds = _ds(df)
    view = freeze_view(ds, ITEMS + ["age", "total"])
    unconf = ScaleDefinition.from_simple("wellbeing", DEF, confirmed=False)
    with pytest.raises(MIRefusal) as e:
        IT.recommend(view, unconf, auxiliaries=["age"], score_var="total")
    assert e.value.capability_id == "i02.score.definition"
    defn = ScaleDefinition.from_simple("wellbeing", DEF, confirmed=True)
    from statexplore.mi.plan import recommend
    both = recommend(view, ["i1", "i2", "i4", "total"], auxiliaries=["age", "i3"]).plan
    with pytest.raises(MIRefusal) as e:
        IT.check_plan(both, defn, "total")
    assert e.value.capability_id == "i02.score_items_inconsistent"
    short = recommend(freeze_view(ds, ["i1", "i2", "age"]), ["i1"], auxiliaries=["age"]).plan
    with pytest.raises(MIRefusal) as e:
        IT.check_plan(short, defn, "total")
    assert e.value.capability_id == "i02.score.definition" and "i3" in e.value.reason
    ex = IT.passive_expr(defn)
    cols = {c: df[c].fillna(3).to_numpy(dtype=float) for c in ITEMS}
    assert np.array_equal(ex.evaluate(cols), cols["i1"] + cols["i2"] + (6 - cols["i3"]) + cols["i4"])
    pro = ScaleDefinition.from_simple("w2", {**DEF, "rule": "min_answered", "min_answered": {"count": 3},
                                             "aggregate": "prorated_sum"}, confirmed=True)
    with pytest.raises(MIRefusal) as e:
        IT.passive_expr(pro)
    assert e.value.capability_id == "i02.score.definition"
