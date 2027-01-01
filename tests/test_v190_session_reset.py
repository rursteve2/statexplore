"""v1.9.0: every analysis starts from the loaded data, also when an earlier script overwrote a loaded object (`sx_raw`, `dat`, `sx_z`).

Before, the reset deleted additional objects only. An agreement analysis after a removed filter then silently used the filtered rows (1.8.1 too)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis import agreement as AG
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.derive import DerivedSpec, FilterSpec
from statexplore.core.importers import import_file
from statexplore.teaching_library import examples as X
from statexplore.teaching_library.datasets import to_dataset

pytestmark = pytest.mark.r


@pytest.fixture
def raters(tmp_path):
    g = np.random.default_rng(3)
    a = g.integers(1, 4, 200)
    pd.DataFrame({"r1": a, "r2": np.where(g.random(200) < .7, a, g.integers(1, 4, 200)), "age": g.normal(50, 9, 200).round(1)}).to_csv(tmp_path / "k.csv", index=False)
    ds = import_file(tmp_path / "k.csv")
    for v, m in (("r1", "nominal"), ("r2", "nominal"), ("age", "continuous")):
        ds.set_variable_field(v, "measure", m)
    return ds


@pytest.mark.parametrize("key", ["agree_kappa", "agree_multi", "agree_kripp"])
def test_agreement_after_a_removed_filter(r_session, raters, key):
    slot = next(s for s in AG.specs() if s.key == key).slots[0].key

    def run():
        r = AG.run(r_session, raters, key, {slot: ["r1", "r2"]}, {})[0]
        return r.status.value, r.n_used, r.tables[0].rows
    full = run()
    raters.add_filter(FilterSpec("r1", "in", [1, 2]))
    part = run()
    raters.remove_filter(0)
    assert full[1] == 200 and part[1] < 200 and run() == full


@pytest.mark.parametrize("name,value", [("sx_raw", "sx_raw[1:5, , drop = FALSE]"), ("dat", "dat[1:5, , drop = FALSE]"), ("sx_z", "1"), ("sx_names", "NULL")])
def test_overwritten_objects_are_restored(r_session, raters, name, value):
    raters.add_derived(DerivedSpec("age_z", "zscore", ["age"]))
    probe = "sx_result <- list(raw = nrow(sx_raw), dat = nrow(dat), f = is.function(sx_z), n = length(sx_names))"
    r_session.ensure_data(raters)
    before = r_session.worker.run(probe, isolate=True).result
    r_session.worker.run(f"{name} <- {value}; sx_result <- TRUE", isolate=True)
    assert r_session.worker.run(probe, isolate=True).result == before         # the next analysis of the same data
    r_session.worker.run(f"{name} <- {value}; sx_result <- TRUE", isolate=True)
    raters.add_filter(FilterSpec("age", ">", 0))                              # keeps every row; the data are prepared again
    r_session.ensure_data(raters)
    assert r_session.worker.run(probe, isolate=True).result == before


NEW = [k for k in BY_KEY if k.startswith(("surv_", "cnt_", "dx_"))]


@pytest.mark.parametrize("key", NEW)
def test_new_analyses_then_a_data_change(r_session, tmp_path, key):
    """The note of an out-of-date result says: run the analysis again. That has to work, also with a z-score variable in the project."""
    ex = next(e for e in X.EXAMPLES.values() if e.key == key)
    ds = to_dataset(ex.dataset, tmp_path / "d")
    num = next(n for n in ds.names() if ds.raw[n].dtype.kind in "if" and ds.raw[n].nunique() > 5)
    ds.add_derived(DerivedSpec("num_z", "zscore", [num]))
    vars_ = {k: v for k, v in ex.variables.items() if v}

    def run():
        r = run_analysis(r_session, ds, BY_KEY[key], vars_, dict(ex.options))[0]
        assert r.status.value in ("ok", "warning"), r.messages
        return r.n_used, [t.rows for t in r.tables]
    full = run()
    ds.add_filter(FilterSpec(num, ">", float(ds.raw[num].min())))
    part = run()
    ds.remove_filter(0)
    assert part != full and run() == full
