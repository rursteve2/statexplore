"""Alpha.7 workstream V (validation): EXT-A4-21 adverse controls, owner decision 1 (ordinal / multinomial AMD
validation metrics), owner decision 2 (exposure offsets exactly once; Gamma / longitudinal exposure refused).

Every test name starts with the finding / requirement it covers.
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


def _checks(findings):
    return {f.check for f in findings}


def _ids_of(problems):
    """Stable check ids of the inherited helper's problem texts ("[check] part: detail")."""
    return {p[1:p.index("]")] for p in problems}


# ================================================================ EXT-A4-21: fixtures (pure Python)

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


CASES = {   # ordinary (rows), grouped (participant / cluster / participants within clusters), all with bootstrap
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


def _time_plan():
    times = {i: float((i - 1) % 6) for i in range(1, 61)}
    times[60] = float("nan")
    u = pd.DataFrame({"row_id": list(times), "participant": [repr(("id", (i - 1) // 6)) for i in times], "cluster": ""})
    cfg = V.ValidationConfig(target="forecast", modes=["time"], time_cuts=[3.0, 4.0])
    sp = V.make_splits(u, cfg, times)
    units = [{"row_id": int(r), "participant": p, "cluster": c} for r, p, c in zip(u.row_id, u.participant, u.cluster)]
    return u, times, cfg, units, V.manifest_records(u, sp), sp


# ================================================================ EXT-A4-21: valid controls still pass

@pytest.mark.parametrize("case", sorted(CASES))
def test_ext_a4_21_valid_ordinary_grouped_and_bootstrap_plans_pass(case):
    u, cfg, units, man, draws, splits = _plan(case)
    for sp in splits:
        assert V.check_split(u, sp, cfg.target, k=cfg.k) == [], sp["id"]
        assert V.check_split(u, sp, cfg.target) == [], sp["id"]          # without the configuration (inherited call)
    assert PV.verify_manifest(units, man, cfg.to_dict()) == []
    assert PV.verify_draws(units, draws, cfg.to_dict()) == []
    # bootstrap multiplicities are preserved: a unit drawn twice is two whole drawn units, not a duplicate error
    from collections import Counter

    for b in range(1, cfg.B + 1):
        rr = [r for r in draws if r["b"] == b]
        drawn = Counter(r["original_participant"] for r in {(r["draw_participant"], r["original_participant"]): r
                                                              for r in rr}.values())
        per = Counter(r["original_participant"] for r in rr)
        rows_per = Counter(u["participant"]) if case != "rows" else Counter(str(i) for i in u["row_id"])
        assert all(per[p] == drawn[p] * rows_per[p] for p in per)


def test_ext_a4_21_valid_temporal_plan_passes():
    u, times, cfg, units, man, sp = _time_plan()
    assert PV.verify_manifest(units, man, cfg.to_dict(), times) == []
    assert V.check_split(u, sp[0], "forecast", times, cuts=cfg.time_cuts) == []
    assert V.check_split(u, sp[0], "forecast", times) == []
    # the design-aware time rule still holds: a later row moved into training is refused on chronology
    leak = dict(sp[0], folds={**sp[0]["folds"], next(r for r, t in times.items() if t == 5.0): 0})
    assert _ids_of(V.check_split(u, leak, "forecast", times)) == {"time.chronology"}


def test_ext_a4_21_valid_grouped_rule_participant_overlap_still_refused():
    u, cfg, units, man, _, splits = _plan("participant")
    cv = next(s for s in splits if s["id"] == "cv1")
    pid = u["participant"].iloc[0]
    rows = list(u.loc[u["participant"] == pid, "row_id"])
    other = cv["folds"][int(rows[0])] % cfg.k + 1
    bad = dict(cv, folds={**cv["folds"], int(rows[0]): other})         # one row of a participant in another fold
    assert "unit.overlap" in _ids_of(V.check_split(u, bad, "participant", k=cfg.k))


# ================================================================ EXT-A4-21: inherited helper adverse controls
# (red on alpha.6: check_split ignored extra rows, missing rows, empty parts and illegal fold IDs and returned [])

def test_ext_a4_21_inherited_helper_extra_partition_rows_refused():
    u, cfg, _, _, _, splits = _plan("rows")
    for sp in splits:
        bad = dict(sp, folds={**sp["folds"], 9999: 1})                 # a row that is not an analysed row
        got = V.check_split(u, bad, "rows", k=cfg.k)
        assert _ids_of(got) == {"id.unexpected"}, (sp["id"], got)
        assert any("9999" in p for p in got)


def test_ext_a4_21_inherited_helper_missing_partition_rows_refused():
    u, cfg, _, _, _, splits = _plan("participant")
    for sp in splits:
        f = dict(sp["folds"])
        del f[int(u["row_id"].iloc[5])]                                  # an analysed row in no part of the split
        got = V.check_split(u, dict(sp, folds=f), "participant", k=cfg.k)
        assert _ids_of(got) == {"id.missing"}, (sp["id"], got)


def test_ext_a4_21_inherited_helper_empty_partitions_refused():
    u, cfg, _, _, _, splits = _plan("rows")
    ho = next(s for s in splits if s["id"] == "holdout")
    assert _ids_of(V.check_split(u, dict(ho, folds={r: 1 for r in ho["folds"]}), "rows")) == {"fold.empty_train"}
    assert _ids_of(V.check_split(u, dict(ho, folds={r: 0 for r in ho["folds"]}), "rows")) == {"fold.empty_test"}
    cv = next(s for s in splits if s["id"] == "cv1")
    f = {r: (1 if v == cfg.k else v) for r, v in cv["folds"].items()}  # fold K emptied (its rows moved to fold 1)
    assert _ids_of(V.check_split(u, dict(cv, folds=f), "rows", k=cfg.k)) == {"fold.empty_test"}
    assert any(f"cv1:fold{cfg.k}" in p for p in V.check_split(u, dict(cv, folds=f), "rows", k=cfg.k))


@pytest.mark.parametrize("mode, fold", [("holdout", 2), ("holdout", -1), ("cv", 0), ("cv", 99), ("cv", -3)])
def test_ext_a4_21_inherited_helper_illegal_partitions_refused(mode, fold):
    u, cfg, _, _, _, splits = _plan("rows")
    sp = next(s for s in splits if s["mode"] == mode)
    r0 = int(u["row_id"].iloc[0])
    got = V.check_split(u, dict(sp, folds={**sp["folds"], r0: fold}), "rows", k=cfg.k)
    assert "fold.illegal" in _ids_of(got), got
    assert _ids_of(got) <= {"fold.illegal", "fold.empty_test"}         # moving the row may empty its old fold


def test_ext_a4_21_inherited_helper_malformed_identities_refused():
    u, cfg, _, _, _, splits = _plan("rows")
    ho = next(s for s in splits if s["id"] == "holdout")
    r0 = int(u["row_id"].iloc[0])
    for fold in (0.9, False, True, 1.5, None, "1", float("nan")):
        f = {**ho["folds"], r0: fold}
        got = _ids_of(V.check_split(u, dict(ho, folds=f), "rows", k=cfg.k))
        if fold == "1":
            assert got == set()                                         # canonical integer text is an exact integer
        else:
            assert "fold.malformed" in got, fold
    f = dict(ho["folds"])
    f[r0 + 0.9] = f.pop(r0)                                             # row 1 recorded as 1.9
    assert {"id.malformed", "id.missing"} <= _ids_of(V.check_split(u, dict(ho, folds=f), "rows", k=cfg.k))
    assert _ids_of(V.check_split(u, {"id": "holdout", "mode": "holdout"}, "rows")) == {"schema.fields"}


# ================================================================ EXT-A4-21: new verifier adverse controls
# (red on alpha.6: int(0.9) == 0 and int(False) == 0 made a training-only fold, int(1.9) == 1 made row 1, and a missing
# row ID raised an uncontrolled KeyError)

def _first(man, split):
    return next(i for i, r in enumerate(man) if r["split"] == split)


@pytest.mark.parametrize("case", sorted(CASES))
def test_ext_a4_21_new_verifier_fractional_fold_refused(case):
    u, cfg, units, man, _, _ = _plan(case)
    m = copy.deepcopy(man)
    i = next(i for i, r in enumerate(m) if r["split"] == "holdout" and r["fold"] == 0)
    m[i]["fold"] = 0.9
    got = PV.verify_manifest(units, m, cfg.to_dict())
    assert "fold.malformed" in _checks(got)
    assert any("0.9" in f.detail for f in got if f.check == "fold.malformed")


@pytest.mark.parametrize("case", sorted(CASES))
def test_ext_a4_21_new_verifier_boolean_fold_refused(case):
    u, cfg, units, man, _, _ = _plan(case)
    m = copy.deepcopy(man)
    i = next(i for i, r in enumerate(m) if r["split"] == "holdout" and r["fold"] == 0)
    m[i]["fold"] = False
    assert "fold.malformed" in _checks(PV.verify_manifest(units, m, cfg.to_dict()))
    m[i]["fold"] = np.False_
    assert "fold.malformed" in _checks(PV.verify_manifest(units, m, cfg.to_dict()))


@pytest.mark.parametrize("case", sorted(CASES))
def test_ext_a4_21_new_verifier_fractional_row_id_refused(case):
    u, cfg, units, man, _, _ = _plan(case)
    m = copy.deepcopy(man)
    i = _first(m, "holdout")
    m[i]["row_id"] = m[i]["row_id"] + 0.9                              # 1 -> 1.9
    got = _checks(PV.verify_manifest(units, m, cfg.to_dict()))
    assert {"id.malformed", "id.missing"} <= got


@pytest.mark.parametrize("case", sorted(CASES))
def test_ext_a4_21_new_verifier_missing_row_id_refused(case):
    u, cfg, units, man, _, _ = _plan(case)
    for how in ("absent", "none", "nan"):
        m = copy.deepcopy(man)
        i = _first(m, "cv1")
        if how == "absent":
            del m[i]["row_id"]
        else:
            m[i]["row_id"] = None if how == "none" else float("nan")
        got = PV.verify_manifest(units, m, cfg.to_dict())          # controlled: no KeyError / TypeError
        assert {"id.malformed", "id.missing"} <= _checks(got), how


def test_ext_a4_21_new_verifier_schema_is_exact():
    u, cfg, units, man, draws, _ = _plan("participant")
    m = copy.deepcopy(man)
    m[0]["extra"] = 1
    assert "schema.fields" in _checks(PV.verify_manifest(units, m, cfg.to_dict()))
    m = copy.deepcopy(man)
    del m[0]["participant"]
    assert "schema.fields" in _checks(PV.verify_manifest(units, m, cfg.to_dict()))
    m = copy.deepcopy(man)
    m[0]["repeat"] = 1.5
    assert "fold.malformed" in _checks(PV.verify_manifest(units, m, cfg.to_dict()))
    bad_units = copy.deepcopy(units)
    bad_units[0]["row_id"] = True
    assert "id.malformed" in _checks(PV.verify_manifest(bad_units, man, cfg.to_dict()))
    assert "schema.fields" in _checks(PV.verify_manifest(units, man + ["not a record"], cfg.to_dict()))


def test_ext_a4_21_malformed_identities_refused_by_draw_roster_and_accounting_verifiers():
    u, cfg, units, man, draws, splits = _plan("participant")
    c = cfg.to_dict()
    for field, val in (("b", 1.5), ("position", False), ("row_id", 2.9)):
        d = copy.deepcopy(draws)
        d[0][field] = val
        assert _checks(PV.verify_draws(units, d, c)) & {"fold.malformed", "id.malformed"}, field
    # actual R roster: a fold 1.9 / True is never part 1
    sp = [s for s in splits if s["id"] == "cv1"]
    good = []
    for s in sp:
        for f, pt in PV.manifest_parts(man, s["id"], s["mode"]).items():
            good.append({"split": s["id"], "fold": f, "train": sorted(pt["train"]), "test": sorted(pt["test"]),
                         "fit": sorted(pt["train"]), "predicted": sorted(pt["test"]), "selection_ok": True})
    parts = [f"cv1:fold{r['fold']}" for r in good]
    assert PV.verify_roster(man, sp, good, parts, units, c) == []
    for val in (1.9, True, None):
        ro = copy.deepcopy(good)
        ro[0]["fold"] = val
        got = _checks(PV.verify_roster(man, sp, ro, parts, units, c))
        assert "fold.malformed" in got and "roster.part" in got, val     # and part 1 counts as not returned
    ro = copy.deepcopy(good)
    ro[0]["test"] = ro[0]["test"][:-1] + [ro[0]["test"][-1] + 0.5]
    assert "id.malformed" in _checks(PV.verify_roster(man, sp, ro, parts, units, c))
    # bootstrap roster
    gd = []
    for b in (1, 2, 3):
        rr = sorted((r for r in draws if r["b"] == b), key=lambda r: r["position"])
        gd.append({"b": b, "rows": [r["row_id"] for r in rr], "gid": [r["draw_participant"] for r in rr],
                   "dropped": 0, "selection_ok": True})
    assert PV.verify_boot_roster(draws, gd, [1, 2, 3]) == []
    g2 = copy.deepcopy(gd)
    g2[0]["b"] = True
    assert "fold.malformed" in _checks(PV.verify_boot_roster(draws, g2, [1, 2, 3]))
    g2 = copy.deepcopy(gd)
    g2[0]["dropped"] = 0.5
    assert "roster.draw_mismatch" in _checks(PV.verify_boot_roster(draws, g2, [1, 2, 3]))
    # failed-part accounting
    v = {"execution": {"parts": [{"part": "holdout:fold1", "committed": True}]},
         "folds": [{"split": "holdout", "fold": 1, "status": "scored", "reason": "", "n_test": 1}],
         "predictions": [{"split": "holdout", "fold": 1, "row_id": 1}],
         "failure_accounting": {"parts_returned": 1, "parts_scored": 1, "parts_not_scored": 0}}
    assert PV.verify_accounting(v) == []
    w = copy.deepcopy(v)
    w["folds"][0]["fold"] = 0.9
    assert "fold.malformed" in _checks(PV.verify_accounting(w))
    w = copy.deepcopy(v)
    w["predictions"][0]["fold"] = True
    assert "fold.malformed" in _checks(PV.verify_accounting(w))


def test_ext_a4_21_stored_record_with_malformed_identity_is_not_verified():
    u, cfg, units, man, draws, splits = _plan("rows")
    c = cfg.to_dict()
    v = {"config": c, "units": units, "manifest": man, "draws": draws, "folds": [], "predictions": [],
         "bootstrap": [], "execution": {"parts": []}, "failure_accounting": {}}
    ok = PV.verify_record(v)
    assert ok["legacy"] and ok["identity"] and not ok["findings"]
    for mut in ("fold", "row_id"):
        w = copy.deepcopy(v)
        w["manifest"][0][mut] = 0.9 if mut == "fold" else 1.9
        got = PV.verify_record(w)
        assert not got["verified"] and got["identity"] is None
        assert {"fold.malformed", "id.malformed"} & {f["check"] for f in got["findings"]}


def test_ext_a4_21_workspace_verifier_refuses_fractional_row_ids():
    """Validation workspace (R-generated folds): a fractional analysed / part row ID refuses the result."""
    from statexplore.analysis import validation as AV
    from statexplore.core.schema import AnalysisResult, EngineInfo, Status

    universe = list(range(1, 21))
    parts = [{"part": f"fold {f}", "fold": f, "train": [r for r in universe if (r - 1) % 4 + 1 != f],
              "test": [r for r in universe if (r - 1) % 4 + 1 == f], "fitted": False, "predicted_known": False,
              "selected": False} for f in range(1, 5)]

    def res():
        return AnalysisResult(kind="cross_validation", title="t", engine=EngineInfo("R", "test"), script="", inputs={})
    r = res()
    AV._verify(r, {"roster": parts, "universe": universe}, "kfold", k=4)
    assert r.values["partition"]["verified"], r.values["partition"]["findings"]
    bad = copy.deepcopy(parts)
    bad[0]["test"][0] = bad[0]["test"][0] + 0.9
    r = res()
    AV._verify(r, {"roster": bad, "universe": universe}, "kfold", k=4)
    assert not r.values["partition"]["verified"] and r.status == Status.FAILED
    assert "id.malformed" in {f["check"] for f in r.values["partition"]["findings"]}
    r = res()
    AV._verify(r, {"roster": parts, "universe": universe[:-1] + [20.5]}, "kfold", k=4)
    assert "id.malformed" in {f["check"] for f in r.values["partition"]["findings"]}
    bad = copy.deepcopy(parts)
    bad[1]["fold"] = 1.9
    r = res()
    AV._verify(r, {"roster": bad, "universe": universe}, "kfold", k=4)
    assert "fold.malformed" in {f["check"] for f in r.values["partition"]["findings"]}


def test_ext_a4_21_strict_int_never_coerces():
    for x in (0.9, 1.9, False, True, np.True_, None, float("nan"), float("inf"), "1.0", "", " 1", "01", [1]):
        assert PV.strict_int(x) is None, x
    for x, want in ((0, 0), (3, 3), (np.int64(7), 7), (3.0, 3), (np.float64(4.0), 4), ("12", 12), ("-1", -1)):
        assert PV.strict_int(x) == want


# ================================================================ owner decision 1: ordinal / multinomial validation

def _ord_data(tmp_path, n=360, seed=11, rare=False):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    g = rng.integers(0, 2, n)
    z = rng.normal(size=n)
    latent = 0.5 * x + 0.4 * g + 1.2 * x * g + rng.logistic(size=n)
    y = (np.digitize(latent, [-1.0, 0.3, 1.5]) + 1).astype(float)          # 1..4 (declared order lowest first)
    if rare:                                                                 # class 5 observed exactly once
        y[np.argmax(latent)] = 5.0
    df = pd.DataFrame({"y": y, "x": x, "g": g.astype(float), "z": z})
    return _load(tmp_path, df, name="ord.csv", y="ordinal", g="nominal"), df


def _mn_data(tmp_path, n=450, seed=5):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    g = rng.integers(0, 2, n)
    z = rng.normal(size=n)
    eta1 = 0.3 + 0.5 * x + 1.4 * x * g
    eta2 = -0.2 - 0.4 * x + 0.6 * g
    P = np.column_stack([np.ones(n), np.exp(eta1), np.exp(eta2)])
    P /= P.sum(1, keepdims=True)
    y = np.array([rng.choice(3, p=row) for row in P]) + 1
    df = pd.DataFrame({"y": y.astype(float), "x": x, "g": g.astype(float), "z": z})
    return _load(tmp_path, df, name="mn.csv", y="nominal", g="nominal"), df


def _search(ds, tmp_path, **kw):
    from statexplore.discovery.engine import create_run, execute, results_frame
    from statexplore.discovery.space import SearchSettings

    s = SearchSettings(outcome="y", candidates=["x", "g", "z"], workers=1, max_models=None, max_minutes=None, **kw)
    run = create_run(ds, s)
    execute(run, ds, workdir=tmp_path / "w")
    return run, results_frame(run)


def _row(df, a, b):
    return df[df["focal"].apply(lambda f: set(f) == {a, b})].iloc[0]


def _by_hand(y, P, ordinal):
    """Independent, loop-based metric definitions (not the app's vectorised code)."""
    n, K = len(y), len(P[0])
    ll = br = rps = acc = 0.0
    for yi, p in zip(y, P):
        ll -= math.log(min(max(p[yi - 1], 1e-12), 1 - 1e-12))
        br += sum((p[k] - (1.0 if k == yi - 1 else 0.0)) ** 2 for k in range(K))
        c = o = 0.0
        s = 0.0
        for k in range(K - 1):
            c += p[k]
            o += 1.0 if k == yi - 1 else 0.0
            s += (c - o) ** 2
        rps += s / (K - 1)
        best = max(range(K), key=lambda k: (p[k], -k))
        acc += 1.0 if best == yi - 1 else 0.0
    out = {"log_loss": ll / n, "Brier_multiclass": br / n, "accuracy": acc / n}
    if ordinal:
        out["ranked_probability_score"] = rps / n
    return out


def _probs(v):
    Q = pd.DataFrame(v["class_probs"])
    W = Q.pivot_table(index=["split", "fold", "row_id"], columns="class_index", values="probability")
    return W


def _export_and_replay(v, ds, run, tmp_path, tamper=None):
    import shutil
    import subprocess
    from pathlib import Path

    from statexplore.discovery.space import view
    from statexplore.rbridge.locate import find_rscript

    (tmp_path / "export").mkdir(parents=True, exist_ok=True)
    out = Path(V.export(v, str(tmp_path / "export"), ds=view(ds, run.settings), include_data=True)[-1]).parent
    moved = tmp_path / ("moved" if tamper is None else "tampered")
    shutil.copytree(out, moved)
    if tamper is not None:
        tamper(moved)
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    env = dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")
    r = subprocess.run([str(find_rscript()), "--vanilla", "validation_reproduce.R"], cwd=moved, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=1800, env=env)
    chk = pd.read_csv(moved / "validation_check_results.csv") if (moved / "validation_check_results.csv").exists() \
        else pd.DataFrame(columns=["check", "status", "detail"])
    return r, chk


@pytest.mark.r
def test_owner_decision_1_ordinal_validation_metrics_match_independent_refits(tmp_path, r_session):
    from statsmodels.miscmodels.ordinal_model import OrderedModel

    ds, df = _ord_data(tmp_path)
    run, res = _search(ds, tmp_path, family="ordinal")
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "cv"], pipeline="fixed", k=3, seed=7,
                             candidate=int(_row(res, "x", "g")["idx"]))
    assert V.refusals(run, cfg) == [] and not V.feasibility(ds, run, cfg)["problems"]
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    assert v["status"] == "complete", v["problems"]
    assert v["metric_kind"] == "ordinal" and v["classes"] == ["1", "2", "3", "4"]
    assert v["partition"]["roster_verified"] and v["partition_identity"] == v["partition"]["identity"]
    W = _probs(v)
    P = pd.DataFrame(v["predictions"])
    assert len(W) == len(P) == sum(f["n_test"] for f in v["folds"])
    assert np.allclose(W.sum(axis=1), 1.0, atol=1e-9)
    X = pd.DataFrame({"x": df.x, "g": df.g, "xg": df.x * df.g})
    perf = {(p["split"], p["fold"], p["weighting"]): p for p in v["performance"]}
    for (split, fold), g in P.groupby(["split", "fold"]):
        test = sorted(g["row_id"])
        train = [i for i in range(len(df)) if i + 1 not in set(test)]
        fit = OrderedModel(df.y.iloc[train], X.iloc[train], distr="logit").fit(method="bfgs", disp=False,
                                                                                maxiter=5000, gtol=1e-10)
        oracle = np.asarray(fit.predict(X.iloc[[r - 1 for r in g["row_id"]]]))
        got = W.loc[[(split, fold, r) for r in g["row_id"]]].to_numpy()
        assert np.allclose(got, oracle, atol=2e-5), (split, fold, np.abs(got - oracle).max())
        y = g["observed"].astype(int).to_numpy()
        assert (y == df.y.iloc[[r - 1 for r in g["row_id"]]].astype(int).to_numpy()).all()   # class index = level
        ref = _by_hand(y, oracle, True)
        mine = _by_hand(y, got, True)
        p = perf[(split, fold, "fold")]
        for m in ("log_loss", "Brier_multiclass", "ranked_probability_score"):
            assert p[m] == pytest.approx(mine[m], rel=1e-10, abs=1e-12), m      # exact recomputation
            assert p[m] == pytest.approx(ref[m], rel=1e-4), m                   # independent statsmodels refit
        assert p["accuracy"] == pytest.approx(mine["accuracy"], abs=1e-12)
    # pooled over the three folds = every held-out row of the mode once
    cv = P[P["split"].str.startswith("cv")]
    pooled = _by_hand(cv["observed"].astype(int).to_numpy(), W.loc[list(zip(cv.split, cv.fold, cv.row_id))].to_numpy(), True)
    pc = perf[("cv", 0, "observation-weighted (pooled rows)")]
    assert pc["n"] == len(cv) and pc["ranked_probability_score"] == pytest.approx(pooled["ranked_probability_score"], rel=1e-10)
    # class metrics in class order
    cp = [r for r in v["class_performance"] if r["split"] == "holdout" and r["weighting"] == "fold"]
    assert [r["class"] for r in cp] == ["1", "2", "3", "4"] and sum(r["n_observed"] for r in cp) == cp[0]["n"]
    assert sum(r["n_predicted"] for r in cp) == cp[0]["n"]
    names = [t[0] for t in V.tables(v)]
    assert "Class performance" in names and "Validation performance" in names
    # native replay in a fresh R process: every evidence file (incl. class probabilities and class metrics) verified
    r, chk = _export_and_replay(v, ds, run, tmp_path)
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-3000:])
    assert {"class probabilities: probability", "class performance (recomputed in R from the reproduced class "
            "probabilities): recall"} <= set(chk.loc[chk["status"] == "PASS", "check"])

    def tamper(folder):
        f = folder / "class_probabilities.csv"
        lines = f.read_bytes().decode().split("\n")
        parts = lines[1].split(",")
        parts[-1] = repr(float(parts[-1]) + 0.01)
        lines[1] = ",".join(parts)
        f.write_bytes("\n".join(lines).encode())
    r2, chk2 = _export_and_replay(v, ds, run, tmp_path, tamper=tamper)
    assert r2.returncode != 0
    assert "class probabilities: probability" in set(chk2.loc[chk2["status"] == "FAIL", "check"])


@pytest.mark.r
def test_owner_decision_1_multinomial_validation_preserves_class_order(tmp_path, r_session):
    from statsmodels.discrete.discrete_model import MNLogit
    import statsmodels.api as sm

    ds, df = _mn_data(tmp_path)
    run, res = _search(ds, tmp_path, family="multinomial", reference=3.0)     # baseline 3 is not the first class
    cfg = V.ValidationConfig(target="rows", modes=["holdout"], pipeline="fixed", seed=3,
                             candidate=int(_row(res, "x", "g")["idx"]))
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    assert v["status"] == "complete", v["problems"]
    assert v["metric_kind"] == "multinomial" and v["classes"] == ["1", "2", "3"]     # declared order, not ref-first
    W = _probs(v)
    P = pd.DataFrame(v["predictions"])
    test = sorted(P["row_id"])
    train = [i for i in range(len(df)) if i + 1 not in set(test)]
    X = sm.add_constant(pd.DataFrame({"x": df.x, "g": df.g, "xg": df.x * df.g}))
    fit = MNLogit(df.y.iloc[train], X.iloc[train]).fit(disp=False, method="newton", maxiter=200)
    oracle = np.asarray(fit.predict(X.iloc[[r - 1 for r in P["row_id"]]]))        # columns: sorted classes 1, 2, 3
    got = W.loc[list(zip(P.split, P.fold, P.row_id))].to_numpy()
    assert np.allclose(got, oracle, atol=2e-5), np.abs(got - oracle).max()
    y = P["observed"].astype(int).to_numpy()
    assert (y == df.y.iloc[[r - 1 for r in P["row_id"]]].astype(int).to_numpy()).all()
    assert (P["predicted"].astype(int).to_numpy() == got.argmax(1) + 1).all()
    p = next(q for q in v["performance"] if q["weighting"] == "fold")
    ref = _by_hand(y, oracle, False)
    for m in ("log_loss", "Brier_multiclass"):
        assert p[m] == pytest.approx(ref[m], rel=1e-4), m
    assert "ranked_probability_score" not in p                                   # no order: no RPS
    cp = [r for r in v["class_performance"] if r["weighting"] == "fold"]
    for r in cp:
        k = r["class_index"]
        pred = got.argmax(1) + 1
        assert r["n_observed"] == int((y == k).sum()) and r["n_predicted"] == int((pred == k).sum())
        assert r["mean_probability"] == pytest.approx(got[:, k - 1].mean(), rel=1e-10)
        if r["n_observed"]:
            assert r["recall"] == pytest.approx(((y == k) & (pred == k)).sum() / (y == k).sum(), abs=1e-12)
    r, chk = _export_and_replay(v, ds, run, tmp_path)
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-3000:])


@pytest.mark.r
def test_owner_decision_1_ordinal_pipeline_and_class_absence(tmp_path, r_session):
    """Whole-pipeline validation (selection repeated on training rows only) and an explicit refusal of a part whose
    training rows lack an outcome class (never scored, counted with its reason); bootstrap stability runs."""
    ds, df = _ord_data(tmp_path, n=240, seed=4, rare=True)
    run, res = _search(ds, tmp_path, family="ordinal", strategy="main")
    cfg = V.ValidationConfig(target="rows", modes=["cv", "bootstrap"], pipeline="pipeline", k=3, B=3, seed=2)
    assert not V.feasibility(ds, run, cfg)["problems"]
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    rare_row = int(df["y"].idxmax()) + 1
    fold_of = next(r["fold"] for r in v["manifest"] if r["split"] == "cv1" and r["row_id"] == rare_row)
    bad = next(f for f in v["folds"] if f["fold"] == fold_of)
    assert bad["status"] == "failed" and "absent from the training part" in bad["reason"] and "5" in bad["reason"]
    assert v["status"] == "partial" and v["failure_accounting"]["parts_not_scored"] == 1
    assert not any(p["fold"] == fold_of for p in v["predictions"])
    assert not any(p["fold"] == fold_of for p in v["class_probs"])
    assert v["classes"] == ["1", "2", "3", "4", "5"]
    ok = [f for f in v["folds"] if f["status"] == "scored"]
    assert len(ok) == 2 and all(f["selected_key"] for f in ok)
    assert v["partition"]["roster_verified"]
    assert len(v["bootstrap"]) == 3
    r, chk = _export_and_replay(v, ds, run, tmp_path)
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-3000:])


def test_owner_decision_1_refusal_scope_after_lifting():
    from types import SimpleNamespace

    def run(family, **kw):
        st = dict(participant=None, structure="ri", workflow="fixed", sample="shared")
        st.update(kw)
        return SimpleNamespace(family=family, settings=SimpleNamespace(**st))
    cfg = V.ValidationConfig(target="rows")
    assert V.refusals(run("ordinal"), cfg) == [] and V.refusals(run("multinomial"), cfg) == []
    assert V.metric_kind(run("ordinal")) == "ordinal" and V.metric_kind(run("multinomial")) == "multinomial"
    for fam, cap in [("glmm", "amd.validation.family.glmm"), ("clmm", "amd.validation.family.clmm")]:
        assert [r["capability"] for r in V.refusals(run(fam), cfg)] == [cap]
    assert [r["capability"] for r in V.refusals(run("lmm", participant="p", structure="mmrm_us"), cfg)] == \
        ["amd.validation.mmrm"]
    assert "amd.validation.survey" in V.VALIDATION_CAPABILITIES


def test_owner_decision_1_metric_definitions_by_hand():
    P = np.array([[0.7, 0.2, 0.1], [0.1, 0.3, 0.6], [0.4, 0.4, 0.2]])
    y = np.array([1, 2, 3])
    got = V._cat_metrics(y, P, True)
    # row 1: RPS = ((0.7-1)^2 + (0.9-1)^2)/2 = 0.05; row 2: ((0.1)^2 + (0.4-1)^2)/2 = 0.185; row 3: (0.16 + 0.64)/2 = 0.4
    assert got["ranked_probability_score"] == pytest.approx((0.05 + 0.185 + 0.4) / 3, abs=1e-15)
    assert got["log_loss"] == pytest.approx(-(math.log(0.7) + math.log(0.3) + math.log(0.2)) / 3, abs=1e-15)
    assert got["Brier_multiclass"] == pytest.approx((0.09 + 0.04 + 0.01 + 0.01 + 0.49 + 0.36 + 0.16 + 0.16 + 0.64) / 3)
    assert got["accuracy"] == pytest.approx(1 / 3)          # row 3 tie (0.4, 0.4) -> class 1 (lowest), observed 3
    assert set(V._cat_metrics(y, P, False)) == {"log_loss", "Brier_multiclass", "accuracy"}
    rows = V._class_rows(y, P, ["a", "b", "c"])
    assert [(r["n_observed"], r["n_predicted"]) for r in rows] == [(1, 2), (1, 0), (1, 1)]
    assert math.isnan(rows[1]["precision"]) and rows[0]["recall"] == 1.0


# ================================================================ owner decision 2: exposure offsets exactly once

def _expo_data(tmp_path, kind="count", n=400, seed=41):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    g = rng.integers(0, 2, n).astype(float)
    z = rng.normal(size=n)
    t = rng.uniform(0.2, 5.0, n)                     # exposure (time at risk)
    mu = t * np.exp(0.1 + 0.4 * x + 0.3 * g + 0.5 * x * g)
    y = (rng.poisson(mu) if kind == "count" else rng.negative_binomial(3.0, 3.0 / (3.0 + mu))).astype(float)
    df = pd.DataFrame({"y": y, "x": x, "g": g, "z": z, "t": t, "pid": np.repeat(np.arange(n // 4), 4),
                       "gy": rng.gamma(2.0, mu / 2.0) + 0.01})
    return _load(tmp_path, df, name=f"e{kind}.csv", y="continuous", g="nominal"), df


def _sm_poisson(df, k=1.0, rows=None):
    import statsmodels.api as sm

    d = df if rows is None else df.iloc[rows]
    X = sm.add_constant(pd.DataFrame({"x": d.x, "g": d.g, "xg": d.x * d.g}))
    return sm.GLM(d.y, X, family=sm.families.Poisson(), offset=k * np.log(d.t)).fit(tol=1e-12, maxiter=200), X


def _rscript_run(code, cwd):
    import subprocess
    from pathlib import Path

    from statexplore.rbridge.locate import find_rscript

    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    (cwd / "chk.R").write_text(code, encoding="utf-8")
    return subprocess.run([str(find_rscript()), "--vanilla", str(cwd / "chk.R")], cwd=cwd, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=900,
                          env=dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1"))


@pytest.mark.r
def test_owner_decision_2_offset_helper_adds_the_exposure_exactly_once(tmp_path):
    import re

    from statexplore.discovery import rcode

    src = rcode.DISCOVERY_HELPERS
    add = re.search(r"^sx_add <- function.*$", src, re.M).group(0)
    off = re.search(r"^sx_offf <- function\(f\) \{.*?^\}", src, re.M | re.S).group(0)
    r = _rscript_run("\n".join([add, "sx_glm4 <- function() TRUE", 'sx_disc_exposure <- "t"', off,
                                "f1 <- sx_offf(y ~ x); f2 <- sx_offf(f1)",
                                'cat("@@", length(attr(terms(f1), "offset")), length(attr(terms(f2), "offset")), '
                                'deparse(f2), "\\n")',
                                'e <- tryCatch(sx_offf(y ~ x + offset(log(u))), error = function(e) conditionMessage(e))',
                                'cat("@@E", e, "\\n")',
                                'sx_disc_exposure <- ""; cat("@@N", deparse(sx_offf(y ~ x)), "\\n")']), tmp_path)
    assert r.returncode == 0, r.stderr[-2000:]
    out = {ln.split()[0]: ln for ln in r.stdout.splitlines() if ln.startswith("@@")}
    assert out["@@"].split()[1:3] == ["1", "1"] and "offset(log(t))" in out["@@"]
    assert "exactly once" in out["@@E"]                     # a second (different) offset is refused, never summed
    assert "offset" not in out["@@N"]                       # no exposure: no offset


@pytest.mark.r
@pytest.mark.parametrize("family", ["poisson", "quasipoisson"])
def test_owner_decision_2_offset_exactly_once_in_fit(tmp_path, family):
    ds, df = _expo_data(tmp_path)
    run, res = _search(ds, tmp_path, family=family, exposure="t")
    assert run.family == family                              # no silent family substitution
    r = _row(res, "x", "g")
    once, _ = _sm_poisson(df, 1.0)
    twice, _ = _sm_poisson(df, 2.0)
    assert r["estimate"] == pytest.approx(once.params["xg"], rel=1e-7)
    assert abs(twice.params["xg"] - once.params["xg"]) > 1e-4      # a doubled offset would be detectable here
    if family == "poisson":
        assert r["aic"] == pytest.approx(once.aic, rel=1e-9)
        assert abs(r["aic"] - twice.aic) > 1.0


@pytest.mark.r
@pytest.mark.parametrize("family", ["poisson", "nb2"])
def test_owner_decision_2_offset_exactly_once_in_transfer_and_native_replay(tmp_path, r_session, family):
    import re

    from statexplore.discovery.detail import candidate_from_row, full_analysis
    from statexplore.discovery.space import view
    from statexplore.export.exporters import write_portable

    ds, df = _expo_data(tmp_path, "count" if family == "poisson" else "overdispersed")
    run, res = _search(ds, tmp_path, family=family, exposure="t")
    assert run.family == family
    r = _row(res, "x", "g")
    out, _ = full_analysis(r_session, ds, run, candidate_from_row(run, r.to_dict()))
    assert out.values["identity_check"] == "verified", out.messages[:3]
    forms = [ln for ln in out.script.splitlines() if ln.startswith("sx_form <-")]
    assert forms and all(len(re.findall(r"offset\(log\(", f)) == 1 for f in forms), forms
    assert ("glm.nb" in out.script) == (family == "nb2")             # the search's family, never substituted
    folder = write_portable(out.script, tmp_path / "export", view(ds, run.settings), include_data=True)[0].parent
    rr = _rscript_run(f'source("{(folder / "analysis.R").as_posix()}")\n'
                      'cat("@@", length(attr(terms(formula(sx_fit)), "offset")), sprintf("%.15g", coef(sx_fit)), '
                      'sprintf("%.15g", as.numeric(logLik(sx_fit))), "\\n")\n', tmp_path)
    assert rr.returncode == 0, rr.stderr[-3000:]
    vals = next(ln for ln in rr.stdout.splitlines() if ln.startswith("@@")).split()[1:]
    assert vals[0] == "1"
    coef = np.array([float(x) for x in vals[1:-1]])
    if family == "poisson":
        once, _ = _sm_poisson(df, 1.0)
        assert np.allclose(coef, once.params.to_numpy(), rtol=1e-7, atol=1e-9)
        assert float(vals[-1]) == pytest.approx(once.llf, rel=1e-10)
    else:
        assert float(vals[-1]) == pytest.approx(r["loglik"], rel=1e-8)       # same fit as the search's candidate


@pytest.mark.r
def test_owner_decision_2_offset_exactly_once_in_validation_and_its_replay(tmp_path, r_session):
    ds, df = _expo_data(tmp_path)
    run, res = _search(ds, tmp_path, family="poisson", exposure="t")
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "cv"], k=3, pipeline="fixed", seed=5,
                             candidate=int(_row(res, "x", "g")["idx"]))
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    assert v["status"] == "complete" and v["partition"]["roster_verified"]
    P = pd.DataFrame(v["predictions"])
    for (split, fold), g in P.groupby(["split", "fold"]):
        train = [i for i in range(len(df)) if i + 1 not in set(g["row_id"])]
        fit, X = _sm_poisson(df, 1.0, train)
        idx = [r - 1 for r in g["row_id"]]
        import statsmodels.api as sm

        Xt = sm.add_constant(pd.DataFrame({"x": df.x, "g": df.g, "xg": df.x * df.g})).iloc[idx]
        pred = fit.predict(Xt, offset=np.log(df.t.iloc[idx]))
        assert np.allclose(g["predicted"].to_numpy(float), pred.to_numpy(), rtol=1e-6), (split, fold)
    r, chk = _export_and_replay(v, ds, run, tmp_path)
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-3000:])
    assert "predictions: predicted" in set(chk.loc[chk["status"] == "PASS", "check"])


def test_owner_decision_2_gamma_and_longitudinal_exposure_refused_with_capability(tmp_path):
    from statexplore.discovery.space import (EXPOSURE_CAPABILITIES, SearchSettings, SearchSpaceError,
                                             validate_settings)

    ds, df = _expo_data(tmp_path)
    assert validate_settings(ds, SearchSettings("y", ["x"], family="poisson", exposure="t", strategy="main")) == "poisson"
    cases = [(dict(outcome="gy", family="gamma"), "amd.exposure.gamma"),
             (dict(outcome="gy", family="gaussian"), "amd.exposure.family"),
             (dict(outcome="gy"), "amd.exposure.family"),                       # inferred family: controlled too
             (dict(outcome="y", family="poisson", participant="pid"), "amd.exposure.longitudinal"),
             (dict(outcome="gy", family="gaussian", participant="pid"), "amd.exposure.longitudinal")]
    for kw, cap in cases:
        o = kw.pop("outcome")
        with pytest.raises(SearchSpaceError) as e:
            validate_settings(ds, SearchSettings(o, ["x"], exposure="t", strategy="main", **kw))
        assert e.value.capability == cap and cap in EXPOSURE_CAPABILITIES, (kw, str(e.value))
    # the same Gamma search without an exposure is still a Gamma search (never turned into a count model)
    assert validate_settings(ds, SearchSettings("gy", ["x"], family="gamma", strategy="main")) == "gamma"


@pytest.mark.r
@pytest.mark.parametrize("family", ["ordinal", "multinomial"])
def test_owner_decision_1_categorical_forecast_and_bootstrap(tmp_path, r_session, family):
    """Time-ordered (forecast) splits of a single-level ordinal / multinomial search (training rows strictly earlier),
    the AIC selection rule inside the training parts, and bootstrap selection stability; native replay."""
    ds, df = (_ord_data if family == "ordinal" else _mn_data)(tmp_path)
    n = len(df)
    df["t"] = np.arange(n, dtype=float) / n * 10
    ds = _load(tmp_path, df, name="tc.csv", y="ordinal" if family == "ordinal" else "nominal", g="nominal")
    run, res = _search(ds, tmp_path, family=family, strategy="main")
    cfg = V.ValidationConfig(target="forecast", modes=["time"], time_var="t", time_cuts=[6.0, 8.0],
                             pipeline="pipeline", rule="aic", seed=1)
    assert not V.feasibility(ds, run, cfg)["problems"] and V.refusals(run, cfg) == []
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    assert v["status"] == "complete", v["problems"]
    assert v["partition"]["roster_verified"] and v["metric_kind"] == family
    P = pd.DataFrame(v["predictions"])
    times = dict(zip(range(1, n + 1), df["t"]))
    for f in v["folds"]:
        test = set(P.loc[P["fold"] == f["fold"], "row_id"])
        assert min(times[r] for r in test) >= [6.0, 8.0][f["fold"] - 1]
    assert {p["weighting"] for p in v["performance"]} == {"fold", "observation-weighted (pooled rows)"}
    r, chk = _export_and_replay(v, ds, run, tmp_path / "f")
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-3000:])
    # bootstrap selection stability (rows): runs and replays; multinomial has no single coefficient per term
    bcfg = V.ValidationConfig(target="rows", modes=["bootstrap"], pipeline="pipeline", B=3, seed=4)
    vb = V.ValidationRunner(r_session, ds, run, bcfg).execute()
    assert vb["status"] == "complete", vb["problems"]
    assert sum(s["selected"] for s in vb["stability"]) == 3
    if family == "multinomial":
        # BETA1-AUD-05 (beta.2): explicitly UNAVAILABLE (stable id; n_coef not recorded, never zero) instead of the
        # beta.1 silent n_coef = 0 this assertion used to pin
        assert all(b["coef_status"] == "unavailable" and V._missing(b.get("n_coef")) for b in vb["bootstrap"])
        assert V.estimand_availability(vb)["status"] == "unavailable" and vb["estimands"] == []
    else:
        assert all(b["n_coef"] >= 1 for b in vb["bootstrap"])
    r, chk = _export_and_replay(vb, ds, run, tmp_path / "b")
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-3000:])
