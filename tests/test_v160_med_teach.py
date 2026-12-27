"""v1.6.0 workstream G teaching (T01, T03): multilevel mediation / moderation lessons method.M01 / method.M05, worked
examples ex.M01 / ex.M05, exercises groupM, glossary terms and the teaching datasets ds.ward_strain /
ds.overtime_support.

Oracles are independent of the app: numpy formulas written here (lesson numbers, exercise answers, dataset structure),
and the PF127_med_teaching fixture's native R reference (examples_reference.R: decomposition by ave(), separate lmerTest
REML equations at a tighter optimum, Monte Carlo draws regenerated from the declared seed, contest1D simple slopes),
produced before the app's worked examples were run. Worked examples are compared at the PAR tier (relative 1e-4,
declared in teaching_library/examples_med.py). The inherited library tests additionally run every r_check in native R.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from statexplore import teaching_library as TL
from statexplore.analysis import mlmed
from statexplore.extensions import ws_med, ws_mixed
from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X
from statexplore.teaching_library import schema as S
from statexplore.teaching_library.routes import all_routes

LIB = TL.load()
LESSONS = ["method.M01", "method.M05"]
PF127 = Path(__file__).parent / "fixtures" / "v160" / "PF127_med_teaching"
DATASETS = ("ds.ward_strain", "ds.overtime_support")
CF = 1e-10


def close(a, b, tol=CF):
    return abs(a - b) <= tol * max(1.0, abs(b))


def _text(lid):
    return json.dumps(LIB.lessons[lid])


# ---------------------------------------------------------------------------------------------------- T01 lessons

def test_T01_mlmed_routes_all_mapped_to_M01_M05():
    mine = [r for r in all_routes() if r.startswith(("registry:mlmed_mediation", "registry:mlmed_moderation"))]
    assert len(mine) >= 39
    for r in mine:
        assert any(o in LESSONS for o in LIB.route_index.get(r, [])), r
        assert r in LIB.lessons["method.M01" if "mediation" in r else "method.M05"]["routes"], r
    for lid in LESSONS:
        les = LIB.lessons[lid]
        assert les["status"] == "supported" and set(les["levels"]) == set(S.LEVELS)
        for r in les["routes"]:
            if "?" in r:
                assert les["options"][r].strip(), (lid, r)
        assert S.validate_lesson(les, routes=set(all_routes()), refs=set(LIB.references), lessons=set(LIB.lessons),
                                 examples=set(X.example_ids()), exercises=set(LIB.exercises)) == []
    assert [r for r in TL.uncovered_routes(LIB) if r.startswith("registry:mlmed")] == []


@pytest.mark.parametrize("lid", LESSONS)
def test_T01_no_causal_claim_and_assumptions_stated(lid):
    les = LIB.lessons[lid]
    lv = json.dumps(les["levels"]).lower()
    assert "no causal claim" in lv
    assert "observational association is not causal mediation" in lv
    assert "m05.causal_language" in lv
    for st in S.STYLES:                       # reporting templates pass the production causal-wording guard
        txt = les["reporting"]["examples"][st]
        assert mlmed.causal_terms(txt) == [], (st, mlmed.causal_terms(txt))
        assert "caus" not in txt.lower()
    a = " ".join(les["assumptions"]).lower()
    for need in ("temporal order", "unmeasured confounding", "exposure-induced", "missing at random"):
        assert need in a, (lid, need)


PINNED = {   # facts pinned by WS_MED_NOTES section 1 and analysis/mlmed.py
    "method.M01": ["a_w b_w", "a_b b_b", "E[a_j b_j] = a_w b_w + sigma_ab", "never multiply conflated coefficients",
                   "B = 2000", "R = 20000", "relabelled clusters", "20261215", "L'Ecuyer-CMRG", "SHA-256", "5 %",
                   "quantile type 7", "(a + a3 w) b", "a (b + b3 w)", "a3 b", "a b3", "index x (w_k - w_l)",
                   "every cluster once", "weight n_j", "manifest", "latent", "joint stacked model", "varIdent",
                   "exposure-induced confounding", "m01.random_slopes.separate_models", "m01.conflated_levels",
                   "m01.no_within_variance", "m01.random_slopes.design", "m01.random_slopes.bootstrap",
                   "m03.too_few_clusters", "m03.few_clusters", "m03.mc_joint_unavailable", "m04.nonlinear",
                   "m04.unaligned_draws", "m04.time_order", "m04.concurrent", "m04.moderator_level",
                   "m04.modmed_random", "m04.mc_cov_unavailable", "m04.unstable_bootstrap", "m05.causal_language",
                   "l09.l2_varies_within"],
    "method.M05": ["L b", "sqrt(L V L')", "within-level", "cross-level", "cluster-level", "link scale",
                   "slope of X at W = 0 only", "temporal order", "no unmeasured confounding of each path at each level",
                   "exposure-induced confounding", "observational association is not causal mediation",
                   "m05.causal_language", "m05.moderator_values", "m05.uncentred_level1", "l09.l2_varies_within",
                   "mean - 1 SD", "random slope", "Satterthwaite", "Kenward-Roger", "Laplace"],
}


@pytest.mark.parametrize("lid", LESSONS)
def test_T01_lessons_state_the_pinned_conventions(lid):
    text = _text(lid).lower()
    for phrase in PINNED[lid]:
        assert phrase.lower() in text, (lid, phrase)
    both = (_text("method.M01") + _text("method.M05")).lower()
    for rid in re.findall(r"(?<![\w.])([lm]\d\d\.[a-z0-9_.]+[a-z0-9])", both):
        assert rid in ws_med.REFUSALS or rid in ws_mixed.REFUSALS, rid        # every cited id exists
    assert set(ws_med.REFUSALS) <= set(re.findall(r"(?<![\w.])(m\d\d\.[a-z0-9_.]+[a-z0-9])", both))
    # the pinned numbers agree with the production constants they describe
    spec = {o.key: o for o in mlmed.BY_KEY["mlmed_mediation"].options}
    assert spec["B"].default == 2000 and (spec["B"].min, spec["B"].max) == (200, 10000)
    assert spec["R"].default == 20000 and spec["seed"].default == mlmed.DEFAULT_SEED == 20261215
    assert spec["interval"].default == "bootstrap" and spec["decomposition"].default == "within_between"
    assert mlmed.MAX_INVALID == 0.05 and (mlmed.MIN_CLUSTERS, mlmed.WARN_CLUSTERS) == (10, 30)
    assert "type = 7" in mlmed.MLMED_R and "L'Ecuyer-CMRG" in mlmed.MLMED_R
    assert "relabel" in mlmed.MLMED_R and "varIdent" in mlmed.MLMED_R


def _vals(lid):
    return LIB.lessons[lid]["numeric_example"]["values"]


def test_T01_lesson_numeric_examples_match_independent_numpy():
    v = _vals("method.M01")
    aw, bw, ab, bb = 0.5, 0.4, 0.8, 0.15
    G = np.array([[0.2 ** 2, 0.4 * 0.2 * 0.25], [0.4 * 0.2 * 0.25, 0.25 ** 2]])      # Cov(a_j, b_j) matrix
    assert close(v["ind_within"], aw * bw) and close(v["ind_between"], ab * bb)
    assert close(v["sigma_ab"], G[0, 1]) and close(v["e_ab"], aw * bw + G[0, 1])
    rng = np.random.Generator(np.random.PCG64(160604))                                  # E[a_j b_j] by simulation
    ab_j = rng.multivariate_normal([aw, bw], G, size=400000)
    prod = ab_j[:, 0] * ab_j[:, 1]
    assert abs(prod.mean() - v["e_ab"]) <= 4.5 * prod.std(ddof=1) / math.sqrt(len(prod))
    w = np.array([-1.0, 0.0, 1.0])
    cond = (aw + 0.1 * w) * bw
    assert np.allclose([v["cond_lo"], v["cond_mid"], v["cond_hi"]], cond, rtol=CF, atol=CF)
    assert close(v["index"], np.polyfit(w, cond, 1)[0], 1e-9)                         # slope of theta(w)
    v = _vals("method.M05")
    b = np.array([0.3, -0.12])
    V = np.array([[0.0025, -0.0004], [-0.0004, 0.0016]])
    L = np.array([[1, -1], [1, 0], [1, 1], [0, 2]], float)
    est, se = L @ b, np.sqrt(np.einsum("ij,jk,ik->i", L, V, L))
    assert np.allclose([v["slope_lo"], v["slope_mid"], v["slope_hi"], v["diff"]], est, rtol=CF, atol=CF)
    assert np.allclose([v["se_lo"], v["se_mid"], v["se_hi"], v["se_diff"]], se, rtol=CF, atol=CF)
    assert close(v["or_mid"], math.exp(est[1]))
    # the SE ignoring the covariance differs: the lesson's point that the full V is needed is not vacuous
    assert abs(math.sqrt(V[0, 0] + V[1, 1]) - v["se_hi"]) > 0.1 * v["se_hi"]


# ------------------------------------------------------------------------------- T03 exercises, glossary, data

def test_T03_exercise_answers_independent():
    e = LIB.exercises
    assert close(e["exr.M01.within_indirect"]["answer"], round(0.45 * 0.30, 3))
    assert close(e["exr.M01.random_eab"]["answer"], round(0.4 * 0.5 + 0.5 * 0.3 * 0.2, 3))
    assert close(e["exr.M01.cond_indirect"]["answer"], round((0.5 + 0.2 * 1.5) * 0.3, 3))
    cond = lambda w: 0.6 * (0.25 - 0.1 * w)  # noqa: E731   second stage a (b + b3 w)
    assert close(e["exr.M01.contrast"]["answer"], round(cond(2) - cond(-1), 3))
    L, V = np.array([1.0, 2.0]), np.array([[0.004, -0.001], [-0.001, 0.0009]])
    assert close(e["exr.M05.simple_slope"]["answer"], round(L @ np.array([0.25, -0.10]), 3))
    assert close(e["exr.M05.slope_se"]["answer"], round(float(np.sqrt(L @ V @ L)), 3))
    for k, rid in (("exr.M01.refusal", "m01.random_slopes.separate_models"), ("exr.M05.uncentred", "m05.uncentred_level1"),
                   ("exr.M05.causal", "m05.causal_language"), ("exr.M01.conflated", "m01.conflated_levels")):
        assert rid in ws_med.REFUSALS and rid in " ".join(e[k]["options"] + e[k]["feedback"]), k
    assert e["exr.M01.design"]["options"][e["exr.M01.design"]["correct"][0]] == "2-1-1"
    # the causal exercise's note really is refused by the production guard, and the alternative wording passes
    from statexplore.analysis.route_refusals import RouteRefusal

    with pytest.raises(RouteRefusal) as ei:
        mlmed.causal_guard("Leadership support buffers the effect of overtime on exhaustion", "none")
    assert ei.value.refusal_id == "m05.causal_language"
    mlmed.causal_guard("The association of overtime with exhaustion was weaker in wards with more support.", "none")
    for lid in LESSONS:
        modes = {x["mode"] for x in e.values() if lid in x["lessons"]}
        assert modes == {"choice", "numeric"}, lid
        assert set(LIB.lessons[lid]["exercises"]) == {k for k, x in e.items() if lid in x["lessons"]}
        for k in LIB.lessons[lid]["exercises"]:
            assert S.validate_exercise(e[k], set(LIB.lessons)) == []


def test_T03_glossary_terms_appended_and_valid():
    terms = {g["term"]: g for g in LIB.glossary}
    for t in ("Within-cluster effect", "Between-cluster effect", "1-1-1 mediation", "Conditional indirect effect",
              "Index of moderated mediation", "Cross-level interaction", "Cluster bootstrap", "Manifest cluster mean"):
        assert t in terms and set(terms[t]["see"]) <= set(LESSONS)
        assert S.validate_glossary_entry(terms[t], set(LIB.lessons)) == []
    assert len(terms) == len(LIB.glossary)                                             # no duplicate term
    assert TL.search("cross-level interaction", LIB)[0] in (("glossary", "Cross-level interaction"),
                                                            ("lesson", "method.M05"))


@pytest.mark.parametrize("ds_id", DATASETS)
def test_T03_med_datasets_byte_pinned_to_PF127(ds_id):
    s = D.DATASETS[ds_id]
    assert s.csv_text().encode("utf-8") == (PF127 / "data" / f"{ds_id}.csv").read_bytes()
    assert s.domain == "nursing" and s.seed in (160601, 160602) and s.truth and s.design
    assert 20 <= len(s.frame()) <= 500


def test_T03_dataset_structure_matches_the_declared_design():
    df = D.DATASETS["ds.ward_strain"].frame()
    sizes = df.groupby("ward").size()
    assert len(sizes) == 45 and sizes.between(8, 11).all() and len(df) == int(sizes.sum())
    assert f"({len(df)} nurses)" in D.DATASETS["ds.ward_strain"].design
    for v in ("workload", "stress", "exhaustion"):                                       # 1-1-1: all vary within
        assert (df.groupby("ward")[v].nunique() > 1).all()
        assert mlmed.level_of(df, v, "ward") == "L1"
    df = D.DATASETS["ds.overtime_support"].frame()
    assert len(df) == 400 and df.groupby("ward").size().eq(10).all()
    assert np.abs(df.groupby("ward")["overtime_w"].mean().to_numpy()).max() < 1e-12
    wm = df.groupby("ward")["overtime"].transform("mean")
    assert np.allclose(df["overtime"] - wm, df["overtime_w"], atol=1e-9)                # D04 within component
    assert mlmed.level_of(df, "support", "ward") == "L2" and mlmed.level_of(df, "overtime_w", "ward") == "L1"
    assert np.var(df.groupby("ward")["overtime"].mean()) > 1                           # raw overtime is not centred


def test_T03_worked_examples_expected_equal_PF127_reference():
    ref = json.loads((PF127 / "examples_expected.json").read_text(encoding="utf-8"))
    mine = {k: v for k, v in X.expected().items() if k.startswith("ex.M0")}   # v1.8.0 successor: ex.META01 is the meta-analysis example
    assert mine == ref and set(ref) == {k for k in X.EXAMPLES if k.startswith("ex.M0")} == {"ex.M01", "ex.M05"}
    for eid in ref:
        e = X.EXAMPLES[eid]
        assert e.lesson in LESSONS and e.surface == "registry" and X.checks(eid)
        assert {c.name for c in X.checks(eid)} <= set(ref[eid])
        assert X.TOLERANCE[eid][0] == 1e-4                                             # PAR tier, declared before
    r = ref["ex.M01"]
    assert close(r["ind_within"], r["a_w"] * r["b_w"]) and close(r["ind_between"], r["a_b"] * r["b_b"])
    assert r["ind_within_lo"] < r["ind_within"] < r["ind_within_hi"]
    r = ref["ex.M05"]
    assert close(r["slope_mid"] - r["slope_lo"], r["b_cross"], 1e-8) and close(r["slope_diff"], 2 * r["b_cross"], 1e-8)
    e5 = X.EXAMPLES["ex.M05"]
    assert f"{r['slope_lo']:.2f}" in e5.narrative and f"{r['slope_hi']:.2f}" in e5.narrative
    assert X.EXAMPLES["ex.M01"].options["seed"] == 160603 and X.EXAMPLES["ex.M01"].options["R"] == 20000
    for eid in ref:                                                    # narratives disclaim a causal reading
        assert "not a causal" in X.EXAMPLES[eid].narrative and "association" in X.EXAMPLES[eid].narrative


PATH_ROWS = [("M", "(Intercept)"), ("M", "xw"), ("M", "xb"), ("Y", "(Intercept)"), ("Y", "mw"), ("Y", "mb"),
             ("Y", "xw"), ("Y", "xb")]


@pytest.mark.r
@pytest.mark.parametrize("eid", ["ex.M01", "ex.M05"])
def test_T03_worked_example_runs_production_route(eid, r_session, tmp_path):
    from statexplore.core.schema import Status

    e = X.EXAMPLES[eid]
    res = X.run_example(e, r_session, tmp_path)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    exp = X.expected()[eid]
    for c in X.checks(eid):
        got = X.find_cell(res, c)
        assert isinstance(got, (int, float)) and math.isfinite(got), (c, got)
        assert got == pytest.approx(exp[c.name], rel=X.TOLERANCE[eid][0], abs=1e-10), (eid, c.name, got, exp[c.name])
    if eid == "ex.M01":
        pt = next(t for t in res.tables if t.name == "Path coefficients")
        ie, it = pt.columns.index("equation"), pt.columns.index("term")
        assert [(r[ie], r[it]) for r in pt.rows] == PATH_ROWS                          # positions used by the checks
        iv = res.values["mlmed"]["interval"]
        assert iv["method"] == "mc_independent" and iv["seed"] == 160603 and iv["R"] == 20000
        assert "M05.report.assumptions" in res.values["routes"] and res.values["flags"] == []
        assert any(t.name == "Assumptions" for t in res.tables)
        assert "indirect association" in res.values["interpretation"]
    else:
        m = res.values["moderation"]
        assert m["kind"] == "cross-level" and m["wvals"] == [-1.0, 0.0, 1.0]
        assert not any(f["id"] == "m05.uncentred_level1" for f in res.values["flags"])
        ct = next(t for t in res.tables if t.name.startswith("Conditional effects of X"))
        iw = ct.columns.index("w")
        assert [r[iw] for r in ct.rows] == [-1.0, 0.0, 1.0, None]
