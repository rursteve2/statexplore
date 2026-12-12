"""v1.5.0 M07 diagnostics payloads of real imputation sets (deterministic; no refit)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import diagnostics as dg
from statexplore.mi import engine
from statexplore.mi.missingness import freeze_view
from statexplore.mi.plan import recommend
from statexplore.viz.payload import check

FIX = Path(__file__).parent / "fixtures" / "v150"


@pytest.fixture(scope="module")
def mset(tmp_path_factory):
    raw = pd.read_csv(FIX / "V15-PF04" / "pf04_categorical.csv")
    ms = {"grp": Measure.NOMINAL, "b": Measure.BINARY, "c": Measure.NOMINAL, "o": Measure.ORDINAL}
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, ms.get(c, Measure.CONTINUOUS))
             for i, c in enumerate(raw.columns)]
    ds = Dataset(raw, metas, SourceInfo(path="pf04.csv", format="csv"))
    view = freeze_view(ds, ["x", "grp", "b", "c", "o", "z"])
    plan = recommend(view, ["b", "c", "o", "z"], auxiliaries=["x", "grp"], seed=99, maxit=4).plan
    plan = plan.with_m(3, recommended=plan.m)
    return view, engine.run(plan, view, tmp_path_factory.mktemp("dg") / "w")


def test_M07_numeric_trace_payload_matches_set_and_is_valid(mset):
    view, s = mset
    p = dg.trace_payload(s, "z")
    assert check(p) == [] and p.panels == ["mean", "SD"] and len(p.layers) == 2 * s.m
    for k, c in enumerate(s.chains):
        mean = next(ly for ly in p.layers if ly.id == f"mean_{c['stream']}")
        assert len(mean.rows["x"]) == 4
        assert mean.rows["y"][-1] == pytest.approx(float(s.imputed[k]["z"].mean()), rel=1e-12)
        sd = next(ly for ly in p.layers if ly.id == f"SD_{c['stream']}")
        assert sd.rows["y"][-1] == pytest.approx(float(s.imputed[k]["z"].std(ddof=1)), rel=1e-12)
    assert "do not prove convergence" in p.notes[0]
    assert dg.trace_payload(s, "z").payload_id == p.payload_id                # deterministic, no refit


def test_M07_categorical_trace_is_category_proportions(mset):
    view, s = mset
    p = dg.trace_payload(s, "c")
    assert check(p) == [] and p.panels == list(view.var("c").level_labels)
    for k, c in enumerate(s.chains):
        counts = np.bincount(s.imputed[k]["c"], minlength=3)
        for lev in range(3):
            ly = next(ly for ly in p.layers if ly.id == f"p{lev}_{c['stream']}")
            assert ly.rows["y"][-1] == pytest.approx(counts[lev] / counts.sum(), rel=1e-15)


def test_M07_observed_vs_imputed_distributions_with_denominators(mset):
    view, s = mset
    ps = dg.distribution_payloads(s, "z")
    kinds = [p.plot_type for p in ps]
    assert kinds == ["mi_ecdf", "mi_density", "mi_histogram", "mi_box"]
    n_obs = int((view.state("z") == 0).sum())
    n_imp = int(view.missing_mask("z").sum())
    for p in ps:
        assert check(p) == [], (p.plot_type, check(p))
        assert p.series_order[0] == f"observed (n = {n_obs})"
        assert p.series_order[1] == f"imputation 1 (n = {n_imp} imputed)"
    hist = ps[2]
    for ly in hist.layers:
        assert sum(ly.rows["y"]) == pytest.approx(1.0, abs=1e-12)
    box = ps[3].layers[0]
    assert box.rows["med"][1] == pytest.approx(float(np.median(s.imputed[0]["z"])), rel=1e-15)
    cat = dg.distribution_payloads(s, "o")
    assert [p.plot_type for p in cat] == ["mi_categories"] and check(cat[0]) == []


def test_M07_donor_plausibility_and_event_accounting(mset):
    view, s = mset
    d = dg.donor_plausibility(s, "z")
    assert d["applicable"] and d["all_members"]
    assert all(r["share_observed_values"] == 1.0 for r in d["per_imputation"])
    assert not dg.donor_plausibility(s, "b")["applicable"]
    ev = dg.events(s)
    assert (ev["m_planned"], ev["m_completed"], ev["m_failed"]) == (3, 3, 0) and ev["eligible_for_pooling"]
    full = dg.summary(s)
    json.dumps(full)
    assert set(full["traces"]) == {"b", "c", "o", "z"}
