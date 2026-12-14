"""v1.6.0 workstream B: R01 alpha, R04 item-rest / if-deleted, R05 split-half, R07 KR, R08 intervals / comparison.

Fixture PF107 (tests/fixtures/v160/PF107_reliability: generator, seeds, expected.json from numpy/scipy, reference_r.json
from an independent native R script) was committed before the application was run against it. Tolerance tiers are the
binding ones (CONTRACTS.md 0.1): CF |a - o| <= 1e-10 max(1, |o|); EXACT for counts and ids; BOOTFIX = CF on the
identical stored resamples (the index matrix is pinned by the SHA-256 the native reference computed).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import v160_rel_oracle as O
from b2_stat_util import rjson
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.analysis.route_refusals import RouteRefusal
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

FIX = Path(__file__).parent / "fixtures" / "v160" / "PF107_reliability"
EXP = json.loads((FIX / "expected.json").read_text())["cases"]
REF = json.loads((FIX / "reference_r.json").read_text())


def cf(a, o, tol=1e-10):
    a, o = np.asarray(a, float), np.asarray(o, float)
    assert np.all(np.abs(a - o) <= tol * np.maximum(1, np.abs(o))), (a, o)


def tab(res, name):
    t = [t for t in res.tables if t.name == name]
    assert len(t) == 1, [x.name for x in res.tables]
    return pd.DataFrame(t[0].rows, columns=t[0].columns)


def ds(name):
    return import_file(FIX / f"{name}.csv")


def items(d):
    return list(d.variables)


def run(session, d, key, opts=None, internal=None, **vars_):
    vv = {k: list(v) for k, v in vars_.items()}
    return run_analysis(session, d, BY_KEY[key], vv, opts or {}, internal=internal)[0]


class NoR:
    """A refused configuration must never reach R."""

    def new_plot_path(self):
        raise AssertionError("plot path requested")

    def run(self, *a, **k):
        raise AssertionError("a refused configuration reached the R session")


@pytest.fixture(scope="module")
def sess(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    return RSession(r_worker, tmp_path_factory.mktemp("rel") / "rs")


# ------------------------------------------------------------------------------------------------------- R01 / R04

def test_R01_R04_alpha_item_analysis_tau300_cf_and_psych(sess):
    d = ds("tau300")
    res = run(sess, d, "rel_alpha", {"ci": "feldt"}, items=items(d))
    e = EXP["tau300"]
    assert res.status is Status.OK and res.n_used == e["n"] == 294
    c = tab(res, "Reliability coefficients")
    cf(c.estimate, [e["raw_alpha"], e["std_alpha"]])
    cf([c.ci_low[0], c.ci_high[0]], e["feldt"])                                 # R08.ci.alpha.feldt
    it = tab(res, "Item statistics")
    cf(it.item_rest_r, e["item_rest"])
    cf(it.alpha_if_deleted, e["alpha_if_deleted"])
    cf(it["mean"], e["means"]); cf(it.sd, e["sds"])
    assert list(it.n) == [294] * 6
    cf(tab(res, "Inter-item correlations").to_numpy(float), e["inter_item"])
    # native psych::alpha (independent R process, reference_r.json)
    cf(c.estimate[0], REF["tau300"]["raw_alpha"], 1e-12); cf(c.estimate[1], REF["tau300"]["std_alpha"], 1e-12)
    cf(it.item_rest_r, REF["tau300"]["r_drop"], 1e-12); cf(it.alpha_if_deleted, REF["tau300"]["alpha_drop"], 1e-12)


def test_R04_if_deleted_changed_n_is_separate_and_flagged(sess):
    d = ds("tau300")
    res = run(sess, d, "rel_alpha", {"ci": "none"}, items=items(d))
    ch = tab(res, "If deleted: changed sample (different N)")
    want = EXP["tau300"]["changed_n"]
    assert list(ch.item_deleted) == [f"t{w['item']}" for w in want]
    assert list(ch.n) == [w["n"] for w in want] and set(ch.n_same_sample) == {294}
    cf(ch.alpha_changed_sample, [w["alpha"] for w in want])
    assert set(ch.flag) == {"r04.if_deleted.changed_sample"}


def test_R01_cong50_small_n(sess):
    d = ds("cong50")
    res = run(sess, d, "rel_alpha", {"ci": "none"}, items=items(d))
    e = EXP["cong50"]
    c = tab(res, "Reliability coefficients")
    cf(c.estimate, [e["raw_alpha"], e["std_alpha"]])
    cf(tab(res, "Item statistics").item_rest_r, e["item_rest"])
    assert "If deleted: changed sample (different N)" not in [t.name for t in res.tables]


def test_R01_negative_alpha_retained_not_clipped(sess):
    d = ds("negcov")
    res = run(sess, d, "rel_alpha", {"ci": "none"}, items=items(d))
    e = EXP["negcov"]
    c = tab(res, "Reliability coefficients")
    assert c.estimate[0] < 0
    cf(c.estimate, [e["raw_alpha"], e["std_alpha"]])
    assert res.status is Status.WARNING and any("negative" in m for m in res.messages)


def test_R01_constant_item_std_alpha_refused_raw_kept(sess):
    d = ds("const")
    res = run(sess, d, "rel_alpha", {"ci": "none"}, items=items(d))
    c = tab(res, "Reliability coefficients")
    cf(c.estimate[0], EXP["const"]["raw_alpha"])
    assert pd.isna(c.estimate[1]) and c.refusal_id[1] == "r01.alpha.std.constant_item"
    assert res.status is Status.WARNING and any("r01.alpha.std.constant_item" in m for m in res.messages)
    it = tab(res, "Item statistics")
    assert it.item_rest_refusal_id[3] == "r04.item_rest.zero_variance" and pd.isna(it.item_rest_r[3])


def test_R01_zero_total_variance_typed_refusal(sess):
    d = ds("zerotot")
    res = run(sess, d, "rel_alpha", {"ci": "none"}, items=items(d))
    assert res.status is Status.INVALID and not res.tables
    assert res.values["refusal"]["id"] == "r01.alpha.zero_total_variance"
    assert res.values["refusal"]["alternative"] and "[r01.alpha.zero_total_variance]" in res.messages[-1]


@pytest.mark.parametrize("key,opts,nitems,rid", [
    ("rel_alpha", {}, 1, "r01.alpha.too_few_items"),
    ("rel_alpha", {"sample_rule": "pairwise"}, 6, "r01.alpha.pairwise"),
    ("rel_alpha", {"ci": "wald"}, 6, "r08.ci.unverified_method"),
    ("rel_split_half", {"split": "max_search"}, 6, "r05.split.search_max"),
    ("rel_split_half", {"split": "odd_even", "coefficient": "spearman_brown"}, 5, "r05.sb.unequal_halves"),
    ("rel_kr", {}, 6, "r07.kr.non_binary"),
    ("rel_compare", {"version_b": "1-5", "sample_rule": "each_own"}, 6, "r08.compare.different_samples"),
    ("rel_compare", {"version_b": "1-5", "ci": "wald"}, 6, "r08.ci.unverified_method"),
])
def test_R0x_refusals_before_r(tmp_path, key, opts, nitems, rid):
    d = ds("tau300")
    with pytest.raises(RouteRefusal) as ei:
        run(NoR(), d, key, opts, items=items(d)[:nitems])
    assert ei.value.refusal_id == rid
    assert f"[{rid}]" in str(ei.value) and "Supported alternative:" in str(ei.value)


def test_R08_feldt_refused_with_cluster(tmp_path):
    p = tmp_path / "cl.csv"
    df = pd.read_csv(FIX / "tau300.csv")
    df["site"] = np.arange(300) % 30 + 1
    df.to_csv(p, index=False)
    d = import_file(p)
    with pytest.raises(RouteRefusal) as ei:
        run(NoR(), d, "rel_alpha", {"ci": "feldt"}, items=[f"t{j}" for j in range(1, 7)], cluster=["site"])
    assert ei.value.refusal_id == "r08.ci.unverified_method"


# ------------------------------------------------------------------------------------------------------ R08 BCa

def test_R08_alpha_bca_bootfix_on_pinned_index(sess):
    d = ds("tau300")
    ref = REF["index"]["tau300_B2000_seed20261214"]
    res = run(sess, d, "rel_alpha", {"ci": "bca", "boot": 2000, "seed": 20261214}, internal={"keep_index": True},
              items=items(d))
    bt = res.values["supplement"]["reliability"]["bootstrap"]
    idx = np.array(bt["index"], dtype=int)
    assert idx.shape == (2000, 294) and bt["index_sha256"] == ref["sha256"] == O.index_sha256(idx)
    raw = pd.read_csv(FIX / "tau300.csv").dropna().to_numpy(float)
    reps = np.array([O.alpha(raw[i - 1]) for i in idx])
    cf(bt["replicates"][0], reps)
    jack = np.array([O.alpha(np.delete(raw, i, axis=0)) for i in range(len(raw))])
    lo, hi = O.bca(EXP["tau300"]["raw_alpha"], reps, jack, 0.95)
    c = tab(res, "Reliability coefficients")
    cf([c.ci_low[0], c.ci_high[0]], [lo, hi])
    assert c.replicates_valid[0] == 2000 and c.replicates_invalid[0] == 0 and c.ci_status[0] == "ok"
    reps_s = np.array([O.alpha_std(raw[i - 1]) for i in idx])
    jack_s = np.array([O.alpha_std(np.delete(raw, i, axis=0)) for i in range(len(raw))])
    cf([c.ci_low[1], c.ci_high[1]], O.bca(EXP["tau300"]["std_alpha"], reps_s, jack_s, 0.95))


def test_R08_percentile_and_seed_reproducible(sess):
    d = ds("cong50")
    r1 = run(sess, d, "rel_alpha", {"ci": "percentile", "boot": 2000, "seed": 7}, internal={"keep_index": True},
             items=items(d))
    r2 = run(sess, d, "rel_alpha", {"ci": "percentile", "boot": 2000, "seed": 7}, items=items(d))
    b1 = r1.values["supplement"]["reliability"]["bootstrap"]
    assert b1["index_sha256"] == REF["index"]["cong50_B2000_seed7"]["sha256"]
    assert r2.values["supplement"]["reliability"]["bootstrap"]["index_sha256"] == b1["index_sha256"]
    assert "index" not in r2.values["supplement"]["reliability"]["bootstrap"] or \
        not r2.values["supplement"]["reliability"]["bootstrap"]["index"]
    raw = pd.read_csv(FIX / "cong50.csv").to_numpy(float)
    reps = np.array([O.alpha(raw[i - 1]) for i in np.array(b1["index"])])
    c = tab(r1, "Reliability coefficients")
    cf([c.ci_low[0], c.ci_high[0]], O.percentile(reps, 0.95))


def test_R08_cluster_bootstrap_resamples_clusters(sess, tmp_path):
    df = pd.read_csv(FIX / "tau300.csv")
    df["site"] = np.arange(300) % 30 + 1
    p = tmp_path / "cl.csv"
    df.to_csv(p, index=False)
    d = import_file(p)
    res = run(sess, d, "rel_alpha", {"ci": "bca", "boot": 500, "seed": 3}, internal={"keep_index": True},
              items=[f"t{j}" for j in range(1, 7)], cluster=["site"])
    bt = res.values["supplement"]["reliability"]["bootstrap"]
    assert bt["unit"] == "cluster" and bt["n_units"] == 30
    cc = df.dropna()
    X = cc[[f"t{j}" for j in range(1, 7)]].to_numpy(float)
    order = sorted(cc.site.unique(), key=lambda v: str(v)) if d.var("site").is_categorical else sorted(cc.site.unique())
    units = [np.where(cc.site.to_numpy() == s)[0] for s in order]
    reps = np.array([O.alpha(X[np.concatenate([units[g - 1] for g in row])]) for row in np.array(bt["index"])])
    cf(bt["replicates"][0], reps)
    jack = np.array([O.alpha(X[np.concatenate([u for h, u in enumerate(units) if h != g])]) for g in range(30)])
    c = tab(res, "Reliability coefficients")
    cf([c.ci_low[0], c.ci_high[0]], O.bca(O.alpha(X), reps, jack, 0.95))
    assert "cluster resampling" in c.ci_method[0]


# ------------------------------------------------------------------------------------------------------ R05

@pytest.mark.parametrize("split,opts", [("odd_even", {}), ("first_last", {}), ("user", {"half_a": "1, 2, 6"})])
def test_R05_declared_splits_cf(sess, split, opts):
    d = ds("tau300")
    res = run(sess, d, "rel_split_half", {"split": split, "ci": "none", **opts}, items=items(d))
    e = EXP["tau300"]["split"][split]
    c = tab(res, "Split-half reliability")
    cf(c.estimate, [e["spearman_brown"], e["flanagan_rulon"]])
    cf(c.half_r[0], e["r"])
    comp = tab(res, "Split composition")
    assert list(comp.position[comp.half == "first"]) == e["first"]


def test_R05_unequal_halves_sb_row_refused_fr_reported(sess):
    d = ds("cong50")
    res = run(sess, d, "rel_split_half", {"split": "odd_even", "ci": "none"}, items=items(d)[:5])
    c = tab(res, "Split-half reliability")
    e = EXP["unequal5"]["split"]["odd_even"]
    assert pd.isna(c.estimate[0]) and c.refusal_id[0] == "r05.sb.unequal_halves"
    cf(c.estimate[1], e["flanagan_rulon"])
    assert list(c.k_first) == [3, 3] and list(c.k_second) == [2, 2]


def test_R05_random_split_is_one_seeded_split_native_r(sess, tmp_path):
    d = ds("tau300")
    res = run(sess, d, "rel_split_half", {"split": "random", "split_seed": 99, "ci": "none"}, items=items(d))
    comp = tab(res, "Split composition")
    first = list(comp.position[comp.half == "first"])
    nat = rjson('RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(99L)\n'
                'out <- list(a = sort(sample.int(6L, 3L)))', tmp_path)
    assert first == nat["a"]
    raw = pd.read_csv(FIX / "tau300.csv").dropna().to_numpy(float)
    e = O.split_half(raw, [j - 1 for j in first])
    cf(tab(res, "Split-half reliability").estimate, [e["spearman_brown"], e["flanagan_rulon"]])


def test_R05_undefined_half_refused(sess, tmp_path):
    p = tmp_path / "u.csv"
    rng = np.random.default_rng(1)
    pd.DataFrame({"a": rng.normal(size=20), "b": 3.0, "c": rng.normal(size=20), "e": 5.0}).to_csv(p, index=False)
    d = import_file(p)
    res = run(sess, d, "rel_split_half", {"split": "odd_even", "coefficient": "spearman_brown", "ci": "none"},
              items=["a", "b", "c", "e"])           # second half (b, e) is constant
    assert res.status is Status.INVALID and res.values["refusal"]["id"] == "r05.sb.undefined"


def test_R08_split_half_bca_bootfix(sess):
    d = ds("cong50")
    res = run(sess, d, "rel_split_half", {"split": "first_last", "ci": "bca", "boot": 1000, "seed": 5},
              internal={"keep_index": True}, items=items(d))
    bt = res.values["supplement"]["reliability"]["bootstrap"]
    raw = pd.read_csv(FIX / "cong50.csv").to_numpy(float)
    a = [0, 1, 2]
    reps = np.array([O.split_half(raw[i - 1], a)["spearman_brown"] for i in np.array(bt["index"])])
    cf(bt["replicates"][0], reps)
    jack = np.array([O.split_half(np.delete(raw, i, axis=0), a)["spearman_brown"] for i in range(50)])
    c = tab(res, "Split-half reliability")
    cf([c.ci_low[0], c.ci_high[0]], O.bca(EXP["cong50"]["split"]["first_last"]["spearman_brown"], reps, jack, .95))


# ------------------------------------------------------------------------------------------------------ R07

def test_R07_kr20_equals_alpha_kr21_restrictive_warned(sess):
    d = ds("rasch300")
    res = run(sess, d, "rel_kr", {"ci": "feldt"}, items=items(d))
    e = EXP["rasch300"]
    c = tab(res, "KR coefficients")
    cf(c.estimate, [e["kr20"], e["kr21"]])
    cf(c.estimate[0], e["raw_alpha"], 1e-12)
    cf([c.ci_low[0], c.ci_high[0]], e["feldt"])
    cf(tab(res, "Item difficulty").p, e["p"])
    assert c.flag[1] == "r07.kr21.unequal_difficulty" and res.status is Status.WARNING
    cf(REF["rasch300"]["raw_alpha"], e["kr20"], 1e-12)


def test_R07_threshold_is_configurable_descriptive(sess):
    d = ds("rasch_eq")
    e = EXP["rasch_eq"]
    lo = run(sess, d, "rel_kr", {"difficulty_threshold": round(e["spread"] - 0.01, 6)}, items=items(d))
    hi = run(sess, d, "rel_kr", {"difficulty_threshold": round(e["spread"] + 0.01, 6)}, items=items(d))
    assert tab(lo, "KR coefficients").flag[1] == "r07.kr21.unequal_difficulty"
    assert tab(hi, "KR coefficients").flag[1] == "" and hi.status is Status.OK
    cf(tab(hi, "KR coefficients").estimate, [e["kr20"], e["kr21"]])


# ------------------------------------------------------------------------------------------------- R08 compare

def test_R08_compare_same_sample_paired_bootfix(sess):
    d = ds("tau300")
    res = run(sess, d, "rel_compare", {"version_b": "1-5", "boot": 1000, "seed": 11}, internal={"keep_index": True},
              items=items(d))
    t = tab(res, "Scale comparison (same respondents)")
    raw = pd.read_csv(FIX / "tau300.csv").dropna().to_numpy(float)
    a, b = O.alpha(raw), O.alpha(raw[:, :5])
    cf(t.estimate, [a, b, a - b])
    assert set(t.n) == {294}
    idx = np.array(res.values["supplement"]["reliability"]["bootstrap"]["index"])
    reps = np.array([O.alpha(raw[i - 1]) - O.alpha(raw[i - 1][:, :5]) for i in idx])
    jack = np.array([O.alpha(np.delete(raw, i, 0)) - O.alpha(np.delete(raw, i, 0)[:, :5]) for i in range(294)])
    cf([t.ci_low[2], t.ci_high[2]], O.bca(a - b, reps, jack, 0.95))


# ------------------------------------------------------------------------------------------- typed record 0.12

def test_R01_R08_typed_record_schema_012_roundtrip(sess):
    import json as _json

    from statexplore.core import typed_result as tr

    d = ds("cong50")
    res = run(sess, d, "rel_alpha", {"ci": "bca", "boot": 300, "seed": 2}, items=items(d))
    rec = tr.typed_record(res, origin="at_fit")
    assert rec["schema"] == "sx-typed-result/0.12" and rec["capability_id"] == "R01"
    c = rec["descriptives"]["coefficients"]
    assert [x["coefficient"] for x in c] == ["Raw alpha", "Standardized alpha"]
    cf(c[0]["estimate"], EXP["cong50"]["raw_alpha"])
    assert rec["descriptives"]["bootstrap"]["seed"] == 2 and len(rec["descriptives"]["bootstrap"]["index_sha256"]) == 64
    stored = _json.loads(_json.dumps(rec))
    assert tr.verify_stored(stored, res)
    with pytest.raises(tr.TypedResultError):
        bad = _json.loads(_json.dumps(rec))
        bad["descriptives"]["coefficients"][0]["estimate"] = 0.1
        tr.verify_stored(bad, res)
    zr = run(sess, ds("zerotot"), "rel_alpha", {"ci": "none"}, items=["z1", "z2"])
    zrec = tr.typed_record(zr, origin="at_fit")
    assert zrec["status"] != "ok" and zrec["descriptives"] is None
