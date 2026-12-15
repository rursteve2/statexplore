"""v1.6.0 workstream I, I01 (PF121 part A): improved PMM guidance at plan time (CF-03 / V150-PF17-01) - predictor-tail
risk, interaction / nonlinearity risk, the explicit norm alternative (no silent substitution), the side-by-side
comparison, observed-cell preservation and native mice replay of the norm alternative.

Oracles: the tail metrics are recomputed in this file with plain numpy (normal equations + numpy quantiles, written
independently of statexplore.mi.pmm_guidance); the norm alternative's draws are replayed by a hand-written native R
script (one mice() call per L'Ecuyer-CMRG stream, maxit iterations at once; the app runs one iteration per call) and
must be bit-identical (REPLAY tier). Thresholds of the flags are the predeclared ones (beyond range >= 0.05 or outer
tails >= 0.30 with >= 5 evaluable rows)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import engine
from statexplore.mi import pmm_guidance as PG
from statexplore.mi.capabilities import MIRefusal
from statexplore.mi.missingness import freeze_view
from statexplore.mi.plan import Expr, recommend


def _frame(kind: str, seed: int = 121001, n: int = 300) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    z = rng.integers(0, 2, n).astype(float)
    y = 1 + 0.8 * x + 0.5 * z + rng.normal(size=n)
    if kind == "tail":
        miss = (x > np.quantile(x, 0.75)) & (rng.uniform(size=n) < 0.8)
    else:
        miss = rng.uniform(size=n) < 0.25
    y[miss] = np.nan
    return pd.DataFrame({"x": x.round(6), "z": z, "y": y.round(6)})


def _ds(df: pd.DataFrame) -> Dataset:
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, Measure.BINARY if c == "z" else Measure.CONTINUOUS)
             for i, c in enumerate(df.columns)]
    ds = Dataset(df, metas, SourceInfo(path="pf121.csv", format="csv"))
    ds.var("z").value_labels = {0.0: "no", 1.0: "yes"}
    return ds


def _numpy_oracle(df: pd.DataFrame) -> tuple[float, float]:
    obs = df.y.notna().to_numpy()
    X = np.column_stack([np.ones(len(df)), df.x, df.z])
    beta = np.linalg.solve(X[obs].T @ X[obs], X[obs].T @ df.y.to_numpy()[obs])
    eo, em = X[obs] @ beta, X[~obs] @ beta
    q05, q95 = np.quantile(eo, [0.05, 0.95])
    return float(np.mean((em < eo.min()) | (em > eo.max()))), float(np.mean((em < q05) | (em > q95)))


@pytest.mark.parametrize("kind, flagged", [("tail", True), ("mcar", False)])
def test_I01_tail_risk_metric_matches_numpy_and_flags_only_tail_missingness(kind, flagged):
    df = _frame(kind)
    view = freeze_view(_ds(df), ["x", "z", "y"])
    rec = recommend(view, ["y"], auxiliaries=["x", "z"], seed=121, maxit=5)
    assert rec.plan.target("y").method == "pmm"            # the default is unchanged (OWN-150-10)
    g = PG.guidance(rec.plan, view)
    d = g["targets"][0]
    beyond, outer = _numpy_oracle(df)
    assert d["beyond_range"] == pytest.approx(beyond, abs=1e-12) and d["outer_tails"] == pytest.approx(outer, abs=1e-12)
    ids = [f.capability_id for f in g["flags"]]
    assert ("mi.plan.pmm_tail_risk" in ids) is flagged
    assert all(f.severity == "warning" for f in g["flags"])   # guidance never blocks
    if flagged:
        assert beyond >= 0.05 or outer >= 0.30


def test_I01_interaction_risk_declared_and_passive_terms():
    df = _frame("mcar")
    view = freeze_view(_ds(df), ["x", "z", "y"])
    rec = recommend(view, ["y"], auxiliaries=["x", "z"], seed=121, maxit=5)
    g = PG.guidance(rec.plan, view, ["x*y"])
    f = next(f for f in g["flags"] if f.capability_id == "mi.plan.pmm_interaction_risk")
    assert f.variable == "y" and "not represented in the imputation model: x*y" in f.detail
    # with the compatible passive product in the plan the declared term is represented (still a warning)
    df2 = df.assign(xy=df.x * df.y)
    view2 = freeze_view(_ds(df2), ["x", "z", "y", "xy"])
    rec2 = recommend(view2, ["y"], auxiliaries=["x", "z"], passives={"xy": Expr.var("x") * Expr.var("y")}, seed=121,
                     maxit=5)
    g2 = PG.guidance(rec2.plan, view2, ["x*y"])
    f2 = next(f for f in g2["flags"] if f.capability_id == "mi.plan.pmm_interaction_risk")
    assert "not represented" not in f2.detail and "xy" in f2.detail
    # no analysis term and no nonlinear passive: no interaction flag
    assert not [f for f in PG.guidance(rec.plan, view)["flags"] if f.capability_id == "mi.plan.pmm_interaction_risk"]


def test_I01_guidance_is_rationale_only_identity_unchanged():
    df = _frame("tail")
    view = freeze_view(_ds(df), ["x", "z", "y"])
    rec = recommend(view, ["y"], auxiliaries=["x", "z"], seed=121, maxit=5)
    p2, g = PG.with_guidance(rec.plan, view)
    assert p2.plan_id == rec.plan.plan_id and p2.targets == rec.plan.targets
    keys = [k for k, _ in p2.rationale if k.startswith("pmm_guidance:")]
    assert keys == ["pmm_guidance:y"] and "do not prove" in g["note"]
    p3, _ = PG.with_guidance(p2, view)                       # idempotent (no duplicated lines)
    assert [k for k, _ in p3.rationale if k.startswith("pmm_guidance:")] == ["pmm_guidance:y"]


def test_I01_norm_alternative_is_explicit_new_plan_and_refuses_bounds():
    df = _frame("tail")
    view = freeze_view(_ds(df), ["x", "z", "y"])
    rec = recommend(view, ["y"], auxiliaries=["x", "z"], seed=121, maxit=5)
    alt = PG.norm_alternative(rec.plan)
    assert alt.target("y").method == "norm" and alt.target("y").donors is None
    assert ("method:y", "pmm", "norm") in alt.user_overrides and alt.plan_id != rec.plan.plan_id
    assert rec.plan.target("y").method == "pmm"              # the original plan is not modified
    assert "norm alternative" in alt.scenario_label
    bounded = rec.plan.with_changes(targets=(rec.plan.target("y").__class__("y", "pmm", ("x", "z"), 5, -10.0, 10.0),))
    with pytest.raises(MIRefusal) as e:
        PG.norm_alternative(bounded)
    assert e.value.capability_id == "mi.plan.constraint_method"
    with pytest.raises(MIRefusal):
        PG.norm_alternative(alt)                              # no PMM target left


NATIVE = r"""
.libPaths(c(LIB))
suppressPackageStartupMessages(library(mice))
raw <- read.csv(file.path(DIR, "data.csv"), colClasses = "character", na.strings = "")
w <- read.csv(file.path(DIR, "where.csv"), colClasses = "character")
dat <- data.frame(x = as.numeric(raw[[1]]), z = factor(as.integer(raw[[2]]), levels = 1:2), y = as.numeric(raw[[3]]))
names(dat) <- names(raw)
where <- matrix(FALSE, nrow(dat), 3, dimnames = list(NULL, names(dat)))
where[, 3] <- w[[1]] == "1"
meth <- c("", "", "norm"); names(meth) <- names(dat)
pred <- matrix(0L, 3, 3, dimnames = list(names(dat), names(dat))); pred[3, 1:2] <- 1L
out <- lapply(seq_len(M), function(k) {
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(SEED)
  s <- .Random.seed; for (i in seq_len(k)) s <- parallel::nextRNGStream(s)
  assign(".Random.seed", s, envir = globalenv())
  imp <- mice(dat, m = 1, maxit = MAXIT, method = meth, predictorMatrix = pred, where = where, seed = NA,
              printFlag = FALSE)
  sprintf("%a", imp$imp[[3]][[1]])
})
jsonlite::write_json(out, file.path(DIR, "native.json"))
"""


@pytest.mark.r
def test_I01_norm_alternative_set_native_replay_and_observed_cells(tmp_path):
    from statexplore.rbridge.locate import find_rscript, r_library

    df = _frame("tail")
    ds = _ds(df)
    view = freeze_view(ds, ["x", "z", "y"])
    rec = recommend(view, ["y"], auxiliaries=["x", "z"], seed=121007, maxit=4)
    alt = PG.norm_alternative(rec.plan).with_m(3, recommended=rec.plan.m)
    s = engine.run(alt, view, tmp_path / "run", ds=ds)
    assert s.is_complete and s.m == 3
    # observed cells identical in every completed dataset
    for f in s.completed_all():
        obs = df.y.notna().to_numpy()
        assert np.array_equal(f["y"].to_numpy(dtype=float)[obs], df.y.to_numpy()[obs])
        assert np.array_equal(f["x"].to_numpy(dtype=float), df.x.to_numpy())
    d = tmp_path / "native"
    d.mkdir()
    data, where = engine.data_files(alt, view)
    (d / "data.csv").write_bytes(data)
    (d / "where.csv").write_bytes(where)
    lib = str(r_library()).replace("\\", "/")
    code = (NATIVE.replace("LIB", json.dumps(lib)).replace("DIR", json.dumps(d.as_posix()))
            .replace("MAXIT", "4L").replace("SEED", "121007L").replace("M)", "3L)"))
    (d / "native.R").write_text(code, encoding="utf-8")
    r = subprocess.run([str(find_rscript()), "--vanilla", str(d / "native.R")], capture_output=True, text=True,
                       timeout=300)
    assert r.returncode == 0, r.stderr
    nat = json.loads((d / "native.json").read_text())
    for i in range(3):
        assert [float.fromhex(x) for x in nat[i]] == s.imputed[i]["y"].tolist(), i
    # norm can impute beyond the observed range (the point of the comparison); pmm never does
    pm = engine.run(rec.plan.with_m(3, recommended=rec.plan.m), view, tmp_path / "pmm", ds=ds)
    cmp_ = PG.compare_sets(pm, s, ["y"])
    row = cmp_["rows"][0]
    assert row["a"]["method"] == "pmm" and row["b"]["method"] == "norm"
    assert row["a"]["outside_observed_range"] == 0.0
    assert row["a"]["n_imputed"] == row["b"]["n_imputed"] == 3 * int(df.y.isna().sum())
