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
