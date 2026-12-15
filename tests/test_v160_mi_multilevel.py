"""v1.6.0 workstream I, I03 (PF121 part B): design-aware two-level imputation with mice 3.20.0 built-in methods
(2l.lmer / 2l.norm / 2l.bin level 1, 2lonly.norm / 2lonly.pmm level 2), cluster code -2 and random slopes code 2,
level-2 broadcast consistency, observed-cell preservation and the typed refusals (OWN-160-11 multilevel categorical,
crossed, three-level, inconsistent level-2 values, cluster ids, irregular wide schedule).

Oracle: a hand-written native R script (mice called once per L'Ecuyer-CMRG stream with maxit iterations at once, the
predictor matrix written out by hand from the design, not from the app's setup script) - REPLAY tier (bit-identical
draws). Level-2 consistency and observed cells are checked directly on the completed data."""
from __future__ import annotations

import json
import subprocess

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Role, Storage, VariableMeta, make_alias
from statexplore.mi import engine, multilevel as ML
from statexplore.mi.capabilities import MIRefusal
from statexplore.mi.missingness import freeze_view
from statexplore.mi.plan import TargetSpec, assess


def frame(seed: int = 121101, J: int = 30, n_j: int = 10) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    clinic = np.repeat(np.arange(1, J + 1), n_j)
    u = rng.normal(0, 0.7, J)[clinic - 1]
    w = rng.normal(0, 1, J)[clinic - 1]                       # level-2 covariate (constant within clinic)
    x = rng.normal(size=J * n_j)
    y = 1 + 0.5 * x + 0.4 * w + u + rng.normal(size=J * n_j)
    b = (rng.uniform(size=J * n_j) < 1 / (1 + np.exp(-(-0.2 + 0.8 * x + u)))).astype(float)
    df = pd.DataFrame({"clinic": clinic.astype(float), "x": x.round(6), "w": w.round(6), "y": y.round(6), "b": b,
                       "grade": rng.integers(1, 4, J * n_j).astype(float)})
    df.loc[rng.uniform(size=len(df)) < 1 / (1 + np.exp(-(-1.5 + 0.8 * df.x))), "y"] = np.nan
    df.loc[rng.uniform(size=len(df)) < 0.15, "b"] = np.nan
    gone = rng.choice(np.arange(1, J + 1), 6, replace=False)  # whole clinics without the level-2 value
    df.loc[df.clinic.isin(gone), "w"] = np.nan
    df.loc[rng.uniform(size=len(df)) < 0.1, "grade"] = np.nan
    return df


def make_ds(df: pd.DataFrame) -> Dataset:
    meas = {"b": Measure.BINARY, "grade": Measure.ORDINAL}
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, meas.get(c, Measure.CONTINUOUS))
             for i, c in enumerate(df.columns)]
    ds = Dataset(df, metas, SourceInfo(path="pf121b.csv", format="csv"))
    ds.var("b").value_labels = {0.0: "no", 1.0: "yes"}
    ds.var("grade").value_labels = {1.0: "low", 2.0: "mid", 3.0: "high"}
    ds.set_variable_field("clinic", "role", Role.CLUSTER)
    return ds


def _rec(view, **kw):
    return ML.recommend(view, ["y", "b", "w"], "clinic", auxiliaries=["x"], level2=["w"],
                        random_slopes={"y": ["x"]}, seed=121103, maxit=3, **kw)


def test_I03_recommendation_methods_codes_and_plan_identity():
    df = frame()
    view = freeze_view(make_ds(df), ["clinic", "x", "w", "y", "b"])
    rec = _rec(view)
    p = rec.plan
    assert [(t.name, t.method, t.cluster, t.random) for t in p.targets] == [
        ("y", "2l.lmer", "clinic", ("x",)), ("b", "2l.bin", "clinic", ()), ("w", "2lonly.norm", "clinic", ())]
    assert dict(p.roles)["clinic"] == "key" and all("clinic" not in t.predictors for t in p.targets)
    assert not [f for f in rec.flags if f.capability_id == "mi.plan.single_level_fcs"]
    assert rec.runnable, [f.to_dict() for f in rec.blocking]
    # a single-level target keeps the v1.5.1 dict layout (no new keys) - plan ids of v1.5.1 plans are unchanged
    assert set(TargetSpec("y", "pmm", ("x",), 5).to_dict()) == {"name", "method", "predictors", "donors", "lower", "upper"}
    assert p.target("y").to_dict()["cluster"] == "clinic" and p.target("y").to_dict()["random"] == ["x"]
    setup = engine.setup_script(p, view, "d")
    a = {n: view.var(n).alias for n in p.variables}
    assert f'pred["{a["y"]}", "{a["clinic"]}"] <- -2L' in setup and f'pred["{a["y"]}", c("{a["x"]}")] <- 2L' in setup
    assert f"dat${a['clinic']} <- as.integer(factor(dat${a['clinic']}))" in setup


NATIVE = r"""
.libPaths(c(LIB))
suppressPackageStartupMessages(library(mice))
raw <- read.csv(file.path(DIR, "data.csv"), colClasses = "character", na.strings = "")
wh <- read.csv(file.path(DIR, "where.csv"), colClasses = "character")
dat <- data.frame(clinic = as.integer(factor(as.numeric(raw[[1]]))), x = as.numeric(raw[[2]]), w = as.numeric(raw[[3]]),
                  y = as.numeric(raw[[4]]), b = factor(as.integer(raw[[5]]), levels = 1:2, labels = c("L1", "L2")))
names(dat) <- names(raw)
where <- matrix(FALSE, nrow(dat), ncol(dat), dimnames = list(NULL, names(dat)))
for (v in names(wh)) where[, v] <- wh[[v]] == "1"
meth <- setNames(c("", "", "2lonly.norm", "2l.lmer", "2l.bin"), names(dat))
pred <- matrix(0L, 5, 5, dimnames = list(names(dat), names(dat)))
pred[3, ] <- c(-2L, 1L, 0L, 1L, 1L)     # w: cluster, x, y, b
pred[4, ] <- c(-2L, 2L, 1L, 0L, 1L)     # y: cluster, random slope x, w, b
pred[5, ] <- c(-2L, 1L, 1L, 1L, 0L)     # b: cluster, x, w, y
visit <- VISIT
out <- lapply(seq_len(MM), function(k) {
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(SEED)
  s <- .Random.seed; for (i in seq_len(k)) s <- parallel::nextRNGStream(s)
  assign(".Random.seed", s, envir = globalenv())
  imp <- mice(dat, m = 1, maxit = MAXIT, method = meth, predictorMatrix = pred, where = where, visitSequence = visit,
              seed = NA, printFlag = FALSE)
  list(w = sprintf("%a", imp$imp[[3]][[1]]), y = sprintf("%a", imp$imp[[4]][[1]]), b = as.integer(imp$imp[[5]][[1]]))
})
jsonlite::write_json(out, file.path(DIR, "native.json"))
"""


@pytest.mark.r
def test_I03_two_level_set_native_replay_level2_broadcast_observed_cells(tmp_path):
    from statexplore.rbridge.locate import find_rscript, r_library

    df = frame()
    ds = make_ds(df)
    view = freeze_view(ds, ["clinic", "x", "w", "y", "b"])
    rec = _rec(view)
    plan = rec.plan.with_m(2, recommended=rec.plan.m)
    s = engine.run(plan, view, tmp_path / "run", ds=ds)
    assert s.is_complete and s.m == 2, s.status_reason if hasattr(s, "status_reason") else s.manifest["status_reason"]
    for f in s.completed_all():
        # level-2 values: one per clinic (broadcast), observed clinics unchanged
        per = f.groupby(df.clinic.to_numpy())["w"].nunique()
        assert (per == 1).all()
        obs = df.w.notna().to_numpy()
        assert np.array_equal(f["w"].to_numpy(dtype=float)[obs], df.w.to_numpy()[obs])
        for c in ("x", "clinic"):
            assert np.array_equal(f[c].to_numpy(dtype=float), df[c].to_numpy())
        oy = df.y.notna().to_numpy()
        assert np.array_equal(f["y"].to_numpy(dtype=float)[oy], df.y.to_numpy()[oy])
    d = tmp_path / "native"
    d.mkdir()
    data, where = engine.data_files(plan, view)
    (d / "data.csv").write_bytes(data)
    (d / "where.csv").write_bytes(where)
    names = list(plan.variables)
    visit = "c(" + ", ".join(f"{names.index(n) + 1}L" for n in plan.visit_sequence()) + ")"
    code = (NATIVE.replace("LIB", json.dumps(str(r_library()).replace("\\", "/"))).replace("DIR", json.dumps(d.as_posix()))
            .replace("MAXIT", "3L").replace("SEED", "121103L").replace("MM", "2L").replace("VISIT", visit))
    (d / "native.R").write_text(code, encoding="utf-8")
    r = subprocess.run([str(find_rscript()), "--vanilla", str(d / "native.R")], capture_output=True, text=True,
                       timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    nat = json.loads((d / "native.json").read_text())
    for i in range(2):
        assert [float.fromhex(x) for x in nat[i]["w"]] == s.imputed[i]["w"].tolist(), ("w", i)
        assert [float.fromhex(x) for x in nat[i]["y"]] == s.imputed[i]["y"].tolist(), ("y", i)
        assert [x - 1 for x in nat[i]["b"]] == s.imputed[i]["b"].tolist(), ("b", i)


def test_I03_refusals_with_ids():
    df = frame()
    ds = make_ds(df)
    view = freeze_view(ds, ["clinic", "x", "w", "y", "b", "grade"])
    # OWN-160-11: ordinal with 3 categories in a two-level plan
    with pytest.raises(MIRefusal) as e:
        ML.recommend(view, ["grade"], "clinic", auxiliaries=["x"])
    assert e.value.capability_id == "i03.multilevel_categorical" and "Supported alternative" in str(e.value)
    rec = _rec(freeze_view(ds, ["clinic", "x", "w", "y", "b"]))
    v5 = freeze_view(ds, ["clinic", "x", "w", "y", "b"])
    # random slope on a non-predictor / level-2 random slope / wrong method for the level
    bad = rec.plan.with_changes(targets=tuple(t if t.name != "w" else TargetSpec("w", "2lonly.norm", t.predictors,
                                                                                    cluster="clinic", random=("x",))
                                              for t in rec.plan.targets))
    with pytest.raises(MIRefusal) as e:
        assess(bad, v5)
    assert e.value.capability_id == "i03.method_level"
    bad = rec.plan.with_changes(targets=tuple(t if t.name != "b" else TargetSpec("b", "2l.lmer", t.predictors,
                                                                                    cluster="clinic")
                                              for t in rec.plan.targets))
    with pytest.raises(MIRefusal) as e:
        assess(bad, v5)
    assert e.value.capability_id == "mi.plan.method_ineligible"     # inherited type eligibility applies first


def test_I03_level2_inconsistent_and_cluster_invalid():
    df = frame()
    df.loc[0, "w"] = df.loc[1, "w"] + 1.0 if not np.isnan(df.loc[1, "w"]) else 5.0   # differs within clinic 1
    df.loc[1, "w"] = 2.0
    ds = make_ds(df)
    view = freeze_view(ds, ["clinic", "x", "w", "y"])
    with pytest.raises(MIRefusal) as e:
        ML.recommend(view, ["w", "y"], "clinic", auxiliaries=["x"], level2=["w"])
    assert e.value.capability_id == "i03.level2_inconsistent"
    df2 = frame()
    first = df2.index[df2.clinic == df2.loc[df2.w.notna(), "clinic"].iloc[0]]
    df2.loc[first[0], "w"] = np.nan                              # partially observed level-2 value in one clinic
    with pytest.raises(MIRefusal) as e:
        ML.recommend(freeze_view(make_ds(df2), ["clinic", "x", "w", "y"]), ["w", "y"], "clinic", auxiliaries=["x"],
                     level2=["w"])
    assert e.value.capability_id == "i03.level2_inconsistent" and "some rows" in e.value.reason
    df3 = frame()
    df3.loc[3, "clinic"] = np.nan
    with pytest.raises(MIRefusal) as e:
        ML.recommend(freeze_view(make_ds(df3), ["clinic", "x", "y"]), ["y"], "clinic", auxiliaries=["x"])
    assert e.value.capability_id == "i03.cluster_invalid"


def test_I03_crossed_and_three_level_refused():
    df = frame()
    df["site"] = ((df.clinic - 1) // 5 + 1).astype(float)            # clinics nested in sites
    df["rater"] = (np.arange(len(df)) % 7 + 1).astype(float)          # crossed with clinic
    for extra, rid in (("site", "i03.three_level"), ("rater", "i03.crossed")):
        ds = make_ds(df)
        ds.set_variable_field(extra, "role", Role.CLUSTER)
        view = freeze_view(ds, ["clinic", extra, "x", "y"])
        with pytest.raises(MIRefusal) as e:
            ML.recommend(view, ["y"], "clinic", auxiliaries=["x", extra])
        assert e.value.capability_id == rid, extra


def test_I03_wide_schedule_check():
    ML.check_wide_schedule({"y1": [0, 0, 0], "y2": [6, 6, 6]})
    with pytest.raises(MIRefusal) as e:
        ML.check_wide_schedule({"y1": [0, 0, 0], "y2": [5, 6, 9]})
    assert e.value.capability_id == "i03.irregular_time_wide"
    ML.check_wide_schedule({"y2": [5.9, 6.0, 6.1]}, tolerance=0.25)


@pytest.mark.r
def test_I03_educational_plan_code_carries_two_level_codes(tmp_path):
    from statexplore.export.edu_code_routes.mi import for_plan
    from statexplore.export.edu_code_routes.static import check
    from statexplore.mi import edu_binding, routes

    df = frame()
    ds = make_ds(df)
    view = freeze_view(ds, ["clinic", "x", "w", "y", "b"])
    rec = _rec(view)
    plan = rec.plan.with_m(2, recommended=rec.plan.m)
    s = engine.run(plan, view, tmp_path / "run", ds=ds)
    spec = routes.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x", "w"]})
    vals = edu_binding.edu_values(plan, s, spec, ds, {"route_id": "MI-R03"})
    assert vals["plan"]["multilevel"]["y"] == {"cluster": "clinic", "random": ["x"]}
    code = for_plan(vals["plan"], vals["analysis"], vals["columns"], app=vals["app"]).render()
    assert 'pred["y", "clinic"] <- -2' in code and 'pred["y", c("x")] <- 2' in code
    assert "your_data$clinic <- as.integer(factor(your_data$clinic))" in code
    assert 'method["y"] <- "2l.lmer"' in code and check(code) == []
