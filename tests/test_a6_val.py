"""Alpha.6 workstream C (validation, AMD families, screening, survey rank).

Every test name starts with the finding / requirement it covers (EXT-A4-21, REQ-01..05, REQ-11).
"""
from __future__ import annotations

import copy
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.discovery import partition as PV  # noqa: E402
from statexplore.discovery import validate as V  # noqa: E402


def _load(tmp_path, df, name="d.csv", **measures):
    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for k, v in measures.items():
        ds.set_variable_field(k, "measure", v)
    return ds


# ================================================================ EXT-A4-21: planned rosters (pure Python)

def _units(kind: str) -> pd.DataFrame:
    if kind == "rows":
        return pd.DataFrame({"row_id": np.arange(1, 41), "participant": [str(i) for i in range(1, 41)], "cluster": ""})
    if kind == "participant":
        rid = np.arange(1, 61)
        return pd.DataFrame({"row_id": rid, "participant": [repr(("id", (i - 1) // 3)) for i in rid], "cluster": ""})
    rows = []      # 6 clusters x 4 participants x 2 rows
    r = 0
    for c in range(6):
        for p in range(4):
            for _ in range(2):
                r += 1
                rows.append((r, repr(("c", c, "id", p)), repr(("c", c))))
    return pd.DataFrame(rows, columns=["row_id", "participant", "cluster"])


CASES = {
    "rows": ("rows", dict(target="rows", modes=["holdout", "cv", "bootstrap"], k=4, repeats=2, B=3)),
    "participant": ("participant", dict(target="participant", modes=["holdout", "cv", "bootstrap"], k=5, B=3)),
    "cluster": ("cluster", dict(target="cluster", modes=["holdout", "cv", "bootstrap"], k=3, B=3)),
    "pic": ("cluster", dict(target="participant_in_cluster", modes=["holdout", "cv", "bootstrap"], k=2, B=3)),
}


def _plan(case: str):
    kind, kw = CASES[case]
    u = _units(kind)
    cfg = V.ValidationConfig(**kw)
    splits = V.make_splits(u, cfg)
    units = [{"row_id": int(r), "participant": p, "cluster": c} for r, p, c in zip(u.row_id, u.participant, u.cluster)]
    return u, cfg, units, V.manifest_records(u, splits), V.draw_records(V.make_draws(u, cfg)), splits


def _checks(findings):
    return {f.check for f in findings}


@pytest.mark.parametrize("case", sorted(CASES))
def test_ext_a4_21_valid_plans_pass_every_check(case):
    u, cfg, units, man, draws, _ = _plan(case)
    assert PV.verify_manifest(units, man, cfg.to_dict()) == []
    assert PV.verify_draws(units, draws, cfg.to_dict()) == []


def _first(man, split, pred=lambda r: True):
    return next(i for i, r in enumerate(man) if r["split"] == split and pred(r))


def _mut_unexpected(man, units):
    m = copy.deepcopy(man)
    m.append(dict(m[_first(m, "holdout")], row_id=9999))
    return m


def _mut_duplicate(man, units):
    m = copy.deepcopy(man)
    m.append(dict(m[_first(m, "cv1")]))
    return m


def _mut_missing(man, units):
    m = copy.deepcopy(man)
    del m[_first(m, "cv1")]
    return m


def _mut_illegal_fold(man, units):
    m = copy.deepcopy(man)
    m[_first(m, "holdout")]["fold"] = 2
    return m


def _mut_unit_keys(man, units):
    m = copy.deepcopy(man)
    i = _first(m, "holdout")
    m[i]["participant"] = "someone else"
    return m


def _mut_split_roster(man, units):
    return [r for r in man if r["split"] != "holdout"]


def _mut_repeat(man, units):
    m = copy.deepcopy(man)
    for r in m:
        if r["split"] == "cv1":
            r["repeat"] = 2
    return m


MUTATIONS = {"id.unexpected": _mut_unexpected, "id.duplicate": _mut_duplicate, "id.missing": _mut_missing,
             "fold.illegal": _mut_illegal_fold, "id.unit_mismatch": _mut_unit_keys, "split.roster": _mut_split_roster}


@pytest.mark.parametrize("case", sorted(CASES))
@pytest.mark.parametrize("check", sorted(MUTATIONS))
def test_ext_a4_21_each_manifest_mutation_fails_on_its_own_check(case, check):
    u, cfg, units, man, _, _ = _plan(case)
    bad = MUTATIONS[check](man, units)
    assert _checks(PV.verify_manifest(units, bad, cfg.to_dict())) == {check}


def test_ext_a4_21_repeat_structure_is_checked():
    u, cfg, units, man, _, _ = _plan("rows")
    assert _checks(PV.verify_manifest(units, _mut_repeat(man, units), cfg.to_dict())) == {"split.roster"}


@pytest.mark.parametrize("case", ["participant", "cluster", "pic"])
def test_ext_a4_21_participant_overlap_fails_on_unit_overlap(case):
    u, cfg, units, man, _, _ = _plan(case)
    m = copy.deepcopy(man)
    # move ONE row of a held-out participant into training: the participant is now in both parts
    i = _first(m, "holdout", lambda r: r["fold"] == 1)
    m[i]["fold"] = 0
    assert _checks(PV.verify_manifest(units, m, cfg.to_dict())) == {"unit.overlap"}


def test_ext_a4_21_cluster_without_training_participant_fails_on_its_check():
    u, cfg, units, man, _, _ = _plan("pic")
    m = copy.deepcopy(man)
    cl = next(r["cluster"] for r in m if r["split"] == "holdout" and r["fold"] == 1)
    for r in m:
        if r["split"] == "holdout" and r["cluster"] == cl:
            r["fold"] = 1           # every participant of the cluster held out (whole participants: no overlap)
    assert _checks(PV.verify_manifest(units, m, cfg.to_dict())) == {"cluster.no_training"}


def test_ext_a4_21_empty_training_and_test_parts_fail_on_their_checks():
    u, cfg, units, man, _, _ = _plan("rows")
    m = [dict(r, fold=1) if r["split"] == "holdout" else r for r in man]
    assert _checks(PV.verify_manifest(units, m, cfg.to_dict())) == {"fold.empty_train"}
    m = [dict(r, fold=0) if r["split"] == "holdout" else r for r in man]
    assert _checks(PV.verify_manifest(units, m, cfg.to_dict())) == {"fold.empty_test"}
    m = [dict(r, fold=1) if r["split"] == "cv1" and r["fold"] == 4 else r for r in man]
    assert _checks(PV.verify_manifest(units, m, cfg.to_dict())) == {"fold.empty_test"}


def _time_plan():
    times = {i: float((i - 1) % 6) for i in range(1, 61)}
    times[60] = float("nan")
    u = pd.DataFrame({"row_id": list(times), "participant": [repr(("id", (i - 1) // 6)) for i in times], "cluster": ""})
    cfg = V.ValidationConfig(target="forecast", modes=["time"], time_cuts=[3.0, 4.0])
    sp = V.make_splits(u, cfg, times)
    units = [{"row_id": int(r), "participant": p, "cluster": c} for r, p, c in zip(u.row_id, u.participant, u.cluster)]
    return times, cfg, units, V.manifest_records(u, sp), sp


def test_ext_a4_21_forecast_chronology_and_missing_time_rows():
    times, cfg, units, man, sp = _time_plan()
    assert PV.verify_manifest(units, man, cfg.to_dict(), times) == []
    m = copy.deepcopy(man)
    i = next(i for i, r in enumerate(m) if times[r["row_id"]] == 5.0)
    m[i]["fold"] = 0                 # a later row placed in the training-only fold
    assert _checks(PV.verify_manifest(units, m, cfg.to_dict(), times)) == {"time.chronology"}
    # alpha.5 defect found by the verifier: a row without a time value (fold -1) was planned as a part "time:fold-1"
    plan = V.execution_plan(sp, [], 10)
    assert sorted(plan["parts"]) == ["time:fold1", "time:fold2"]


def test_ext_a4_21_bootstrap_draw_mutations_fail_on_their_own_checks():
    for case in ("participant", "cluster", "pic", "rows"):
        u, cfg, units, _, draws, _ = _plan(case)
        d = copy.deepcopy(draws)
        d = [r for r in d if not (r["b"] == 1 and r["position"] == 1)]       # one row of a drawn unit lost
        for r in d:
            if r["b"] == 1:
                r["position"] -= 1
        want = {"draw.unit_integrity"} if case != "rows" else {"draw.size"}
        assert _checks(PV.verify_draws(units, d, cfg.to_dict())) == want, case
        d = copy.deepcopy(draws)
        d[0]["position"] = d[1]["position"]
        assert _checks(PV.verify_draws(units, d, cfg.to_dict())) == {"draw.position"}, case
        d = [r for r in copy.deepcopy(draws) if r["b"] != 2]
        assert _checks(PV.verify_draws(units, d, cfg.to_dict())) == {"draw.roster"}, case
        d = copy.deepcopy(draws)
        n1 = sum(1 for r in d if r["b"] == 1)
        d.append(dict(d[0], row_id=9999, position=n1 + 1, draw_participant="dzz"))
        assert _checks(PV.verify_draws(units, d, cfg.to_dict())) == {"draw.unexpected_id"}, case


def test_ext_a4_21_bootstrap_multiplicity_is_respected():
    u, cfg, units, _, draws, _ = _plan("participant")
    from collections import Counter

    b1 = [r for r in draws if r["b"] == 1]
    per = Counter(r["original_participant"] for r in b1)
    drawn = Counter(r["original_participant"] for r in {(r["draw_participant"], r["original_participant"]): r
                                                          for r in b1}.values())
    assert any(c > 1 for c in drawn.values())                      # a unit drawn twice = two sampled units
    assert all(per[p] == 3 * drawn[p] for p in per)                # each drawn copy carries all 3 of its rows
    # an extra drawn unit (a declared multiplicity changed) fails the size check
    extra = [dict(r, draw_participant="d999", position=len(b1) + k + 1) for k, r in
             enumerate(r for r in b1 if r["draw_participant"] == b1[0]["draw_participant"])]
    assert _checks(PV.verify_draws(units, draws + extra, cfg.to_dict())) == {"draw.size"}


# ================================================================ EXT-A4-21: actual (R) rosters (pure Python)

def _roster_for(man, sp, units):
    out = []
    for s in sp:
        for f, pt in PV.manifest_parts(man, s["id"], s["mode"]).items():
            out.append({"split": s["id"], "fold": f, "train": sorted(pt["train"]), "test": sorted(pt["test"]),
                        "fit": sorted(pt["train"])[:-1], "predicted": sorted(pt["test"]), "selection_ok": True})
    return out


@pytest.mark.parametrize("case", ["rows", "participant", "pic"])
def test_ext_a4_21_actual_roster_mutations_fail_on_their_own_checks(case):
    u, cfg, units, man, _, splits = _plan(case)
    sp = [s for s in splits if s["id"] == "cv1"]
    good = _roster_for(man, sp, units)
    parts = [f"cv1:fold{r['fold']}" for r in good]
    c = cfg.to_dict()
    assert PV.verify_roster(man, sp, good, parts, units, c) == []

    def run(mut):
        ro = copy.deepcopy(good)
        mut(ro)
        return _checks(PV.verify_roster(man, sp, ro, parts, units, c))

    assert run(lambda ro: ro[0]["test"].append(9999)) >= {"roster.unexpected_id"}
    assert run(lambda ro: ro[0]["train"].append(ro[0]["train"][0])) == {"roster.duplicate_id"}
    assert run(lambda ro: ro[0]["fit"].append(ro[0]["test"][0])) == {"roster.fit_outside_train"}
    assert run(lambda ro: ro[0]["predicted"].append(ro[0]["train"][0])) == {"roster.prediction_outside_test"}
    assert run(lambda ro: ro[0].update(selection_ok=False)) == {"roster.selection"}
    assert run(lambda ro: ro.pop()) == {"roster.part"}
    assert run(lambda ro: ro[0]["train"].pop()) == {"roster.train_mismatch"}
    # a test row also kept in training: overlap (and the training set is no longer the planned one)
    assert "roster.overlap" in run(lambda ro: ro[0]["train"].append(ro[0]["test"][0]))


def test_ext_a4_21_actual_bootstrap_roster_multiplicities():
    u, cfg, units, _, draws, _ = _plan("participant")
    good = []
    for b in (1, 2, 3):
        rr = sorted((r for r in draws if r["b"] == b), key=lambda r: r["position"])
        good.append({"b": b, "rows": [r["row_id"] for r in rr], "gid": [r["draw_participant"] for r in rr],
                     "dropped": 0, "selection_ok": True})
    assert PV.verify_boot_roster(draws, good, [1, 2, 3]) == []
    rev = copy.deepcopy(good)               # R reorders rows within the draw (by unit and time): same multiset
    rev[0]["rows"].reverse(); rev[0]["gid"].reverse()
    assert PV.verify_boot_roster(draws, rev, [1, 2, 3]) == []
    one = copy.deepcopy(good)
    one[0]["rows"] = one[0]["rows"][:-1]; one[0]["gid"] = one[0]["gid"][:-1]       # a multiplicity lost
    assert _checks(PV.verify_boot_roster(draws, one, [1, 2, 3])) == {"roster.draw_mismatch"}
    drop = copy.deepcopy(good)
    drop[1]["dropped"] = 1
    assert _checks(PV.verify_boot_roster(draws, drop, [1, 2, 3])) == {"roster.draw_mismatch"}


def test_ext_a4_21_failed_part_accounting():
    v = {"execution": {"parts": [{"part": "holdout:fold1", "committed": True}, {"part": "cv1:fold1", "committed": True},
                                 {"part": "cv1:fold2", "committed": True}]},
         "folds": [{"split": "holdout", "fold": 1, "status": "scored", "reason": "", "n_test": 2},
                   {"split": "cv1", "fold": 1, "status": "failed", "reason": "fit error", "n_test": 0},
                   {"split": "cv1", "fold": 2, "status": "budget", "reason": "fit budget", "n_test": 0}],
         "predictions": [{"split": "holdout", "fold": 1, "row_id": 1}, {"split": "holdout", "fold": 1, "row_id": 2}],
         "failure_accounting": {"parts_returned": 3, "parts_scored": 1, "parts_not_scored": 2}}
    assert PV.verify_accounting(v) == []

    def run(mut):
        w = copy.deepcopy(v)
        mut(w)
        return _checks(PV.verify_accounting(w))

    assert run(lambda w: w["folds"][1].update(reason="")) == {"accounting.reason"}
    assert run(lambda w: w["folds"][1].update(status="ok")) == {"accounting.status"}
    assert run(lambda w: w["predictions"].append({"split": "cv1", "fold": 1, "row_id": 3})) == {"accounting.predictions"}
    assert run(lambda w: w["folds"][0].update(n_test=3)) == {"accounting.predictions"}
    assert run(lambda w: w["folds"].pop()) >= {"accounting.part"}
    assert run(lambda w: w["failure_accounting"].update(parts_scored=2)) == {"accounting.totals"}


# ================================================================ REQ-04: survey rank route record, native oracle

def _rscript(code: str, cwd, name: str = "oracle.R"):
    import subprocess
    from pathlib import Path

    from statexplore.rbridge.locate import find_rscript

    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    env = dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")
    (cwd / name).write_text(code, encoding="utf-8")
    return subprocess.run([str(find_rscript()), "--vanilla", str(cwd / name)], cwd=cwd, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=600, env=env)


@pytest.fixture
def svy6(tmp_path):
    rng = np.random.default_rng(29)
    rows = []
    for h in range(1, 5):
        for c in range(1, 6):
            u = rng.normal(0, 0.5)
            for _ in range(int(rng.integers(6, 12))):
                g = str(rng.choice(["ctl", "trt"]))
                k = str(rng.choice(["a", "b", "c"]))
                y = 1 + 0.5 * (g == "trt") + 0.3 * (k == "c") + u + rng.normal()
                rows.append((h, h * 10 + c, float(rng.uniform(0.5, 3.0)), y, g, k))
    df = pd.DataFrame(rows, columns=["stratum", "psu", "w", "y", "g", "k"])
    for j in range(1, 9):              # bootstrap-style replicate weights (for the replicate route)
        df[f"rw{j}"] = df["w"] * rng.choice([0.0, 1.0, 2.0], len(df))
    df.loc[[2, 17, 30], "y"] = np.nan
    df.loc[[5], "g"] = np.nan
    ds = _load(tmp_path, df, g="nominal", k="nominal")
    return ds, df


_ORACLE = r'''
suppressMessages(library(survey))
d <- read.csv("svy.csv", stringsAsFactors = FALSE)
options(survey.lonely.psu = "fail")
des <- if (REPL) svrepdesign(data = d, repweights = d[, paste0("rw", 1:8)], weights = ~w, type = "bootstrap",
                             combined.weights = TRUE) else
  svydesign(ids = ~psu, strata = ~stratum, weights = ~w, nest = TRUE, data = d)
keep <- !is.na(d$y) & !is.na(d[[GROUP]]) & d[[GROUP]] != ""
des <- update(des, gg = factor(d[[GROUP]]))
sub <- subset(des, keep)
r <- svyranktest(y ~ gg, sub, test = SCORES)
out <- c(degf = degf(sub), n = sum(keep))
if (length(unique(d[[GROUP]][keep])) == 2) out <- c(out, est = unname(r$estimate), t = unname(r$statistic),
  df = unname(r$parameter), p = unname(r$p.value)) else
  out <- c(out, chisq = unname(r$parameter), df1 = unname(r$statistic), df2 = r$ddf, p = unname(r$p.value))
cat(sprintf("%s=%.17g", names(out), out), sep = "\n")
'''


def _oracle(tmp_path, df, group, scores, repl):
    df.to_csv(tmp_path / "svy.csv", index=False)
    code = (_ORACLE.replace("REPL", "TRUE" if repl else "FALSE").replace("GROUP", repr(group))
            .replace("SCORES", repr(scores)))
    r = _rscript(code, tmp_path)
    assert r.returncode == 0, r.stderr[-2000:]
    return {k: float(v) for k, v in (ln.split("=") for ln in r.stdout.strip().splitlines())}


@pytest.mark.r
@pytest.mark.parametrize("group, scores, repl", [("g", "wilcoxon", False), ("g", "median", True),
                                                 ("k", "vanderWaerden", False), ("k", "wilcoxon", True)])
def test_req_04_rank_record_matches_native_svyranktest(svy6, r_session, tmp_path, group, scores, repl):
    from statexplore.analysis import survey as SV

    ds, df = svy6
    d = (SV.SurveyDesign(weight="w", replicate_weights=[f"rw{j}" for j in range(1, 9)], replicate_type="bootstrap")
         if repl else SV.SurveyDesign(weight="w", psu="psu", strata="stratum", nest=True))
    res, _ = SV.run(r_session, ds, d, "rank", [group], outcome="y", rank_scores=scores)
    rk = res.values["rank_test"]
    o = _oracle(tmp_path, df, group, scores, repl)
    keep = df["y"].notna() & df[group].notna()
    assert rk["capability"] == "survey.rank.eligible" and rk["engine"] == "survey::svyranktest"
    assert rk["scores"] == scores and rk["alternative"] == "two-sided" and rk["interval"] is None
    assert rk["design"]["type"] == ("replicate" if repl else "taylor")
    assert rk["domain"]["rows_analysed"] == int(keep.sum()) == int(o["n"]) == res.n_used
    assert rk["group_n"] == {str(k): int(v) for k, v in df.loc[keep, group].value_counts().sort_index().items()}
    assert rk["degf_design"] == o["degf"]
    tab = next(t for t in res.tables if t.name == "Design-based rank test")
    row = dict(zip(tab.columns, tab.rows[0]))
    if group == "g":
        assert (rk["reference"], rk["comparison"], rk["direction"]) == ("ctl", "trt", "comparison minus reference")
        assert rk["estimate"] == pytest.approx(o["est"], rel=1e-12, abs=1e-14)
        assert rk["t"] == pytest.approx(o["t"], rel=1e-12)
        assert rk["df"] == o["df"] == o["degf"] - 1 and rk["df_rule"] == "degf(design) - 1"
        assert row["estimate"] == rk["estimate"] and row["t"] == rk["t"] and row["df"] == rk["df"]
    else:
        assert rk["k"] == 3 and rk["chisq"] == pytest.approx(o["chisq"], rel=1e-12)
        assert rk["F"] == pytest.approx(o["chisq"] / 2, rel=1e-12)
        assert rk["df1"] == o["df1"] == 2 and rk["df2"] == o["df2"] == o["degf"] - 3 + 1
        assert row["F"] == rk["F"] and row["df2"] == rk["df2"]
    assert rk["p"] == pytest.approx(o["p"], rel=1e-9)


def test_req_04_rank_refusals_carry_stable_capability_ids(tmp_path):
    from statexplore.analysis import survey as SV

    df = pd.DataFrame({"y": [1.0, 2, 3, 4, 5, 6], "g": ["a", "a", "a", "b", "b", "b"], "x": [1.0, 2, 3, 4, 5, 6],
                       "t": ["lo", "mid", "hi", "lo", "mid", "hi"], "w": [1.0, 2, 1, 2, 1, 2]})
    ds = _load(tmp_path, df, g="nominal", t="ordinal")
    d = SV.SurveyDesign(weight="w")
    cases = [(lambda: SV.build(ds, d, "rank", ["x"], outcome="y"), "survey.rank.continuous_group"),
             (lambda: SV.build(ds, d, "rank", ["g"], outcome="t"), "survey.rank.unordered_outcome"),
             (lambda: SV.build(ds, d, "rank", ["g", "x"], outcome="y"), "survey.rank.groups_count"),
             (lambda: SV.build(ds, d, "rank", ["g"], outcome=None), "survey.rank.outcome_missing"),
             (lambda: SV.build(ds, d, "rank", ["g"], outcome="y", rank_scores="ansari"), "survey.rank.scores"),
             (lambda: SV.check_design(ds, SV.SurveyDesign(weight="w", replicate_weights=["x"], replicate_type="JKn")),
              "survey.design.replicate_jkn"),
             (lambda: SV.check_design(ds, SV.SurveyDesign(weight="w", replicate_weights=["x"], replicate_type="Fay")),
              "survey.design.replicate_fay")]
    for fn, cap in cases:
        with pytest.raises(SV.SurveyInputError) as e:
            fn()
        assert e.value.capability == cap and cap in SV.RANK_CAPABILITIES


# ================================================================ REQ-01: exposure offsets in AMD count searches

def _expo_data(tmp_path, kind="count", n=400, seed=41):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    g = rng.integers(0, 2, n).astype(float)
    z = rng.normal(size=n)
    t = rng.uniform(0.2, 5.0, n)                     # exposure (time at risk)
    mu = t * np.exp(0.1 + 0.4 * x + 0.3 * g + 0.5 * x * g)
    y = (rng.poisson(mu) if kind == "count" else rng.negative_binomial(3.0, 3.0 / (3.0 + mu))).astype(float)
    df = pd.DataFrame({"y": y, "x": x, "g": g, "z": z, "t": t})
    return _load(tmp_path, df, name=f"e{kind}.csv", y="continuous", g="nominal"), df


def _esearch(ds, tmp_path, **kw):
    from statexplore.discovery.engine import create_run, execute, results_frame
    from statexplore.discovery.space import SearchSettings

    s = SearchSettings(outcome="y", candidates=["x", "g", "z"], workers=1, max_models=None, max_minutes=None, **kw)
    run = create_run(ds, s)
    execute(run, ds, workdir=tmp_path / "w")
    return run, results_frame(run)


def _erow(df, a, b):
    return df[df["focal"].apply(lambda f: set(f) == {a, b})].iloc[0]


@pytest.mark.r
@pytest.mark.parametrize("family", ["poisson", "quasipoisson"])
def test_req_01_exposure_offset_matches_statsmodels(tmp_path, family):
    import statsmodels.api as sm
    from scipy import stats as st

    ds, df = _expo_data(tmp_path)
    X = lambda cols: sm.add_constant(pd.DataFrame({c: (df.x * df.g if c == "xg" else df[c]) for c in cols}))  # noqa
    off = np.log(df.t)
    full = sm.GLM(df.y, X(["x", "g", "xg"]), family=sm.families.Poisson(), offset=off).fit(tol=1e-12, maxiter=200)
    red = sm.GLM(df.y, X(["x", "g"]), family=sm.families.Poisson(), offset=off).fit(tol=1e-12, maxiter=200)
    run, res = _esearch(ds, tmp_path, family=family, exposure="t")
    assert run.status == "complete" and "exposure" in run.coding
    r = _erow(res, "x", "g")
    assert r["estimate"] == pytest.approx(full.params["xg"], rel=1e-7)
    if family == "poisson":
        assert r["statistic"] == pytest.approx(red.deviance - full.deviance, rel=1e-7)
        assert r["aic"] == pytest.approx(full.aic, rel=1e-8)
    else:
        phi = full.pearson_chi2 / full.df_resid
        F = (red.deviance - full.deviance) / phi
        assert r["statistic"] == pytest.approx(F, rel=1e-7) and pd.isna(r["aic"]) and pd.isna(r["loglik"])
        assert r["p"] == pytest.approx(st.f(1, full.df_resid).sf(F), rel=1e-6)
    # without the exposure the estimates differ (the offset really entered every model)
    run0, res0 = _esearch(ds, tmp_path / "n", family=family)
    assert abs(_erow(res0, "x", "g")["estimate"] - r["estimate"]) > 1e-4
    assert run0.fit_id != run.fit_id


@pytest.mark.r
def test_req_01_nb2_exposure_matches_statsmodels(tmp_path):
    from statsmodels.discrete.discrete_model import NegativeBinomial
    import statsmodels.api as sm

    ds, df = _expo_data(tmp_path, "overdispersed")
    run, res = _esearch(ds, tmp_path, family="nb2", exposure="t")
    r = _erow(res, "x", "g")

    def nb(cols):
        X = sm.add_constant(pd.DataFrame({c: (df.x * df.g if c == "xg" else df[c]) for c in cols}))
        return NegativeBinomial(df.y, X, loglike_method="nb2", offset=np.log(df.t)).fit(
            disp=False, method="bfgs", maxiter=5000, gtol=1e-10)
    full, red = nb(["x", "g", "xg"]), nb(["x", "g"])
    assert r["loglik"] == pytest.approx(full.llf, rel=1e-6)
    assert r["statistic"] == pytest.approx(2 * (full.llf - red.llf), rel=1e-4)


@pytest.mark.r
def test_req_01_exposure_transfers_to_the_full_analysis(tmp_path, r_session):
    from statexplore.discovery.detail import candidate_from_row, full_analysis

    ds, df = _expo_data(tmp_path)
    run, res = _esearch(ds, tmp_path, family="poisson", exposure="t")
    r = _erow(res, "x", "g")
    out, _ = full_analysis(r_session, ds, run, candidate_from_row(run, r.to_dict()))
    assert "offset(log(" in out.script
    assert out.values["identity_check"] == "verified", out.messages[:3]
    co = next(t for t in out.tables if t.name.startswith("Coefficients"))
    assert "rate_ratio" in co.columns
    # the search WITHOUT exposure does not verify against a full analysis WITH it (and vice versa): identity differs
    run0, res0 = _esearch(ds, tmp_path / "n", family="poisson")
    assert _erow(res0, "x", "g")["identity"] != r["identity"]


@pytest.mark.r
def test_req_01_exposure_validation_predicts_with_the_offset(tmp_path, r_session):
    import statsmodels.api as sm

    ds, df = _expo_data(tmp_path)
    run, res = _esearch(ds, tmp_path, family="poisson", exposure="t")
    cand = int(_erow(res, "x", "g")["idx"])
    cfg = V.ValidationConfig(target="rows", modes=["holdout"], pipeline="fixed", candidate=cand, seed=5)
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    assert v["status"] == "complete" and v["partition"]["roster_verified"] and v["partition_identity"] == v["partition"]["identity"]
    P = pd.DataFrame(v["predictions"])
    test = set(P["row_id"])
    train = [i for i in range(len(df)) if i + 1 not in test]
    X = sm.add_constant(pd.DataFrame({"x": df.x, "g": df.g, "xg": df.x * df.g}))
    fit = sm.GLM(df.y.iloc[train], X.iloc[train], family=sm.families.Poisson(),
                 offset=np.log(df.t.iloc[train])).fit(tol=1e-12, maxiter=200)
    idx = [r - 1 for r in P["row_id"]]
    pred = fit.predict(X.iloc[idx], offset=np.log(df.t.iloc[idx]))
    assert np.allclose(P["predicted"].to_numpy(float), pred.to_numpy(), rtol=1e-6)


def test_req_01_exposure_refusals(tmp_path):
    from statexplore.discovery.space import SearchSettings, SearchSpaceError, validate_settings

    df = pd.DataFrame({"y": [0, 1, 2, 3, 0, 1] * 5, "x": np.arange(30.0), "pid": np.repeat(np.arange(10), 3),
                       "t": [1.0, 2, 3, 4, 5, 6] * 5, "t0": [0.0, 2, 3, 4, 5, 6] * 5,
                       "tm": [np.nan, 2, 3, 4, 5, 6] * 5, "gy": [1.5, 2, 3, 4, 5, 6] * 5})
    ds = _load(tmp_path, df, y="continuous")
    ok = SearchSettings("y", ["x"], family="poisson", exposure="t", strategy="main")
    assert validate_settings(ds, ok) == "poisson"
    for kw, phrase in [(dict(exposure="t0"), "finite and > 0"), (dict(exposure="tm"), "never imputed"),
                       (dict(exposure="x"), "outcome or a predictor"), (dict(exposure="nope"), "Unknown exposure")]:
        with pytest.raises(SearchSpaceError, match=phrase):
            validate_settings(ds, SearchSettings("y", ["x"], family="poisson", strategy="main", **kw))
    with pytest.raises(SearchSpaceError, match="count models"):
        validate_settings(ds, SearchSettings("gy", ["x"], family="gamma", exposure="t", strategy="main"))
    with pytest.raises(SearchSpaceError, match="count models"):
        validate_settings(ds, SearchSettings("gy", ["x"], family="gaussian", exposure="t", strategy="main"))


# ================================================================ REQ-05: refused configurations carry capability ids

def test_req_05_refused_configurations_have_stable_capability_ids():
    from types import SimpleNamespace

    def run(family, **kw):
        st = dict(participant=None, structure="ri", workflow="fixed", sample="shared")
        st.update(kw)
        return SimpleNamespace(family=family, settings=SimpleNamespace(**st))
    cfg = V.ValidationConfig(target="rows")
    assert V.refusals(run("gaussian"), cfg) == []
    assert V.refusals(run("poisson"), cfg) == []
    # alpha.7 (owner decision 1): ordinal / multinomial validation implemented; their alpha.6 refusals are lifted
    # (tests/test_a7_valid.py::test_owner_decision_1_*)
    assert V.refusals(run("ordinal"), cfg) == [] and V.refusals(run("multinomial"), cfg) == []
    for fam, cap in [("glmm", "amd.validation.family.glmm"), ("clmm", "amd.validation.family.clmm")]:
        assert [r["capability"] for r in V.refusals(run(fam), cfg)] == [cap]
        assert cap in V.VALIDATION_CAPABILITIES and V.refusals(run(fam), cfg)[0]["reason"]
    assert [r["capability"] for r in V.refusals(run("lmm", participant="p", structure="mmrm_us"), cfg)] == \
        ["amd.validation.mmrm"]
    aic = V.ValidationConfig(target="rows", rule="aic")
    assert [r["capability"] for r in V.refusals(run("gamma"), aic)] == ["amd.validation.rule.aic_quasi"]
    assert [r["capability"] for r in V.refusals(run("gee", participant="p"), aic)] == ["amd.validation.rule.aic_gee"]
    assert "amd.validation.rule.aic_per_model" in [r["capability"] for r in V.refusals(run("gaussian", sample="per_model"), aic)]
    assert "amd.validation.survey" in V.VALIDATION_CAPABILITIES


# ================================================================ EXT-A4-21: Validation workspace (R-generated folds)

def _ws_repeated(tmp_path):
    rng = np.random.default_rng(12)
    ids = np.repeat(np.arange(1, 61), 4)
    person = rng.normal(0, 1.5, 60)[ids - 1]
    df = pd.DataFrame({"pid": ids, "wave": np.tile([1, 2, 3, 4], 60), "x": rng.normal(size=240) + person,
                       "g": np.repeat(rng.choice(["a", "b"], 60), 4)})
    df["y"] = 0.5 * df["x"] + person + 0.3 * df["wave"] + rng.normal(size=240)
    df.loc[[5, 77], "x"] = np.nan
    ds = _load(tmp_path, df, name="rep.csv")
    ds.set_variable_field("pid", "role", "id")
    ds.set_variable_field("wave", "role", "time")
    return df, ds


def _capture(monkeypatch):
    from statexplore.analysis import validation as AV

    seen = []
    real = AV._verify

    def spy(res, raw, scheme, **kw):
        seen.append((copy.deepcopy(raw), scheme, kw))
        return real(res, raw, scheme, **kw)
    monkeypatch.setattr(AV, "_verify", spy)
    return seen, real


@pytest.mark.r
@pytest.mark.parametrize("scheme", ["kfold", "grouped", "temporal"])
def test_ext_a4_21_workspace_cv_rosters_are_verified_and_mutations_refused(tmp_path, r_session, monkeypatch, scheme):
    from statexplore.analysis import validation as AV
    from statexplore.analysis.models import ModelSpec
    from statexplore.core.schema import AnalysisResult, Status

    df, ds = _ws_repeated(tmp_path)
    seen, real = _capture(monkeypatch)
    res, _ = AV.cross_validate(r_session, ds, ModelSpec("y", [("x",), ("wave",)], "gaussian"), scheme, k=5, seed=2)
    pb = res.values["partition"]
    assert pb["verified"] is True and res.status is not Status.FAILED, pb["findings"]
    assert pb["rows"] == 238 and pb["scheme"] == scheme
    assert res.values["partition_identity"] == pb["identity"]
    assert res.values["result_scope"]["metric"]
    raw, sch, kw = seen[0]

    def mutated(fn):
        r = copy.deepcopy(raw)
        fn(r)
        out = copy.deepcopy(res)
        out.status, out.messages = Status.OK, []
        real(out, r, sch, **kw)
        return out, {f["check"] for f in out.values["partition"]["findings"]}

    out, checks = mutated(lambda r: r["roster"][0]["test"].append(r["roster"][1]["test"][0]))
    assert out.status is Status.FAILED and checks and out.values["partition_identity"] is None
    _, checks = mutated(lambda r: r["roster"][0]["fit"].append(r["roster"][0]["test"][0]))
    assert "roster.fit_outside_train" in checks
    _, checks = mutated(lambda r: r["universe"].append(9999))
    assert "id.unexpected" in checks
    if scheme == "grouped":
        def leak(r):          # one row of a test participant moved into training
            x = r["roster"][0]["test"].pop()
            r["roster"][0]["train"].append(x)
        _, checks = mutated(leak)
        assert "unit.overlap" in checks
    if scheme == "temporal":
        def late(r):
            last = r["roster"][-1]["test"][0]
            r["roster"][0]["train"].append(last)
        _, checks = mutated(late)
        assert "time.chronology" in checks


@pytest.mark.r
def test_ext_a4_21_workspace_holdout_roster_is_the_reserved_split(tmp_path, r_session):
    from statexplore.analysis import validation as AV
    from statexplore.analysis.models import ModelSpec
    from statexplore.core.dataset import HoldoutSpec

    df, ds = _ws_repeated(tmp_path)
    ds.set_holdout(HoldoutSpec(fraction=0.25, seed=7, group="pid"))
    res, _ = AV.holdout_evaluate(r_session, ds, ModelSpec("y", [("x",)], "gaussian"))
    pb = res.values["partition"]
    assert pb["verified"] is True, pb["findings"]
    p = pb["parts"][0]
    assert p["train_rows"] == len(ds.analysis_frame(["y", "x"]).dropna())
    assert p["test_rows"] == len(ds.analysis_frame(["y", "x"], part="holdout").dropna())


@pytest.mark.r
def test_ext_a4_21_workspace_stability_and_procedure_cv_rosters(tmp_path, r_session):
    from statexplore.analysis import validation as AV
    from statexplore.discovery.engine import create_run, execute
    from statexplore.discovery.space import SearchSettings

    rng = np.random.default_rng(5)
    df = pd.DataFrame(rng.normal(size=(200, 3)), columns=["a", "b", "c"])
    df["y"] = df["a"] * df["b"] * 0.5 + rng.normal(size=200)
    ds = _load(tmp_path, df, name="st.csv")
    run = execute(create_run(ds, SearchSettings(outcome="y", candidates=["a", "b", "c"], workers=1,
                                                max_models=None, max_minutes=None)), ds)
    rs = AV.ResampleSpec(resamples=4, fraction=0.8, seed=3, folds=4)
    res, _ = AV.stability(r_session, ds, run, rs)
    assert res.values["partition"]["verified"] is True, res.values["partition"]["findings"]
    assert all(p["train_rows"] == 160 for p in res.values["partition"]["parts"])
    res, _ = AV.procedure_cv(r_session, ds, run, rs)
    pb = res.values["partition"]
    assert pb["verified"] is True and len(pb["parts"]) == 4, pb["findings"]
    assert sum(p["test_rows"] for p in pb["parts"]) == 200


@pytest.mark.r
@pytest.mark.parametrize("target", ["cluster", "participant", "temporal"])
def test_ext_a4_21_workspace_longitudinal_procedure_rosters(r_session, target):
    from statexplore.analysis import validation as AV
    from tests.test_v132 import disc as _disc
    from tests.test_v132 import ds as _ds

    d = _ds("T38")
    run = _disc(d, candidates=["GROUP"], required=["TIME"], participant="ID", time="TIME", structure="ri",
                cluster="SCHOOL", strategy="main")
    res, _ = AV.procedure_cv(r_session, d, run, AV.ResampleSpec(folds=5, seed=3, target=target))
    pb = res.values["partition"]
    assert pb["verified"] is True, pb["findings"]
    assert pb["scheme"] == ("temporal" if target == "temporal" else "grouped")
    if target != "temporal":
        assert sum(p["test_rows"] for p in pb["parts"]) == pb["rows"]      # every row tested exactly once
