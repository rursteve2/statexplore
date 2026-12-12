"""v1.5.0 M05 / V15-PF13: designed Monte Carlo experiment on the Monte Carlo error rule (predeclared in
tests/fixtures/v150/V15-PF13/pf13_cases.json before the implementation): across independent replicate sets of the same
data, the SD of the pooled point estimate must agree with the predicted MC SE sqrt(B / m) within the chi-square bounds.
Real mice runs (40 sets x 5 imputations); a statistical check with predeclared bounds, not a replay check."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import engine
from statexplore.mi.missingness import freeze_view
from statexplore.mi.plan import monte_carlo_precision, recommend

FIX = Path(__file__).parent / "fixtures" / "v150"
CASE = json.loads((FIX / "V15-PF13" / "pf13_cases.json").read_text())["mc_experiment"]


def test_M05_pf13_mc_error_rule_matches_replicate_variability(tmp_path):
    raw = pd.read_csv(FIX / "V15-PF13" / CASE["data"])
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, Measure.CONTINUOUS) for i, c in enumerate(raw.columns)]
    view = freeze_view(Dataset(raw, metas, SourceInfo(path="pf13.csv", format="csv")), ["x", "y"])
    base = recommend(view, ["y"], auxiliaries=["x"], maxit=CASE["maxit"]).plan
    n = view.n_rows
    qbars, bs = [], []
    for r in range(CASE["replicates"]):
        plan = base.with_changes(seed=13001 + r).with_m(CASE["m"])
        s = engine.run(plan, view, tmp_path / f"r{r}")
        assert s.is_complete
        q = [float(df["y"].mean()) for df in s.completed_all()]
        u = [float(df["y"].var(ddof=1)) / n for df in s.completed_all()]
        prec = monte_carlo_precision(q, u)
        qbars.append(prec["qbar"])
        bs.append(prec["between_variance"])
    ratio = float(np.var(qbars, ddof=1) / (np.mean(bs) / CASE["m"]))
    lo, hi = CASE["bounds"]
    assert lo <= ratio <= hi, ratio
    (tmp_path / "mc_result.json").write_text(json.dumps({"ratio": ratio, "qbars": qbars, "B": bs}))
