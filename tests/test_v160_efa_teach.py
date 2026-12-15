"""v1.6.0 workstream D teaching (T01 lessons, T03 examples / exercises / worked examples, T02 SIM15): PCA / EFA.

Oracles are independent of the app and of the native-R reference scripts: numpy / scipy formulas written here recompute
every lesson number, exercise answer and the closed-form parts of the worked-example expected values (eigen, SMC, MAP,
two-step polychoric with an Owen's-T bivariate normal, ML / PAF communalities by independent optimisation / iteration).
The inherited library test (tests/test_v150_teach_library.py) additionally runs every r_check in native R; the worked
examples are compared with tests/fixtures/v160/PF127_efa_teaching/examples_expected.json (independent native R, written
before the app ran). Tiers (CONTRACTS 0.1): CF 1e-10 closed form; PAR 1e-4 for optimised / iterated quantities.
"""
from __future__ import annotations

import itertools
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import optimize, special, stats

from statexplore import teaching_library as TL
from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X
from statexplore.teaching_library import render as RD
from statexplore.teaching_library import schema as S
from statexplore.teaching_library import sim_factor as SF
from statexplore.teaching_library import simulate as sim
from statexplore.teaching_library.routes import all_routes

LIB = TL.load()
F_LESSONS = ["method.F01", "method.F02", "method.F03", "method.F05", "method.F07", "method.F08", "method.F09"]
FIX = Path(__file__).parent / "fixtures" / "v160" / "PF127_efa_teaching"
REF = json.loads((FIX / "examples_expected.json").read_text(encoding="utf-8"))
F_EXAMPLES = ["ex.F01", "ex.F02", "ex.F03", "ex.F05", "ex.F07", "ex.F08"]
F_DATASETS = ["ds.efa_symptoms9", "ds.efa_climate8", "ds.efa_ability6"]
CF, PAR = 1e-10, 1e-4


def close(a, b, tol=CF):
    return abs(float(a) - float(b)) <= tol * max(1.0, abs(float(b)))


# ------------------------------------------------------------------------------------------------ independent numpy

def eig_desc(A):
    w, V = np.linalg.eigh(A)
    o = np.argsort(w)[::-1]
    V = V[:, o]
    for j in range(V.shape[1]):
        if V[np.argmax(np.abs(V[:, j])), j] < 0:
            V[:, j] = -V[:, j]
    return w[o], V


def smc_reduced(R):
    Rr = R.copy()
    np.fill_diagonal(Rr, 1 - 1 / np.diag(np.linalg.inv(R)))
    return Rr


def map_sq(R):
    w, V = eig_desc(R)
    p = len(R)
    out = []
    for m in range(p):
        C = R - (V[:, :m] * w[:m]) @ V[:, :m].T if m else R
        d = np.sqrt(np.diag(C))
        Rs = C / np.outer(d, d)
        out.append(float(np.mean(Rs[~np.eye(p, dtype=bool)] ** 2)))
    return out


def kmo(R):
    Q = np.linalg.inv(R)
    P = -Q / np.sqrt(np.outer(np.diag(Q), np.diag(Q)))
    r2, q2 = R ** 2, P ** 2
    np.fill_diagonal(r2, 0)
    np.fill_diagonal(q2, 0)
    return r2.sum() / (r2.sum() + q2.sum()), r2.sum(0) / (r2.sum(0) + q2.sum(0))


def ml_fit(R, m):
    """Independent ML: minimise the concentrated discrepancy over psi (scipy, several starts)."""
    def f(psi):
        s = 1 / np.sqrt(psi)
        e = np.linalg.eigvalsh(R * np.outer(s, s))[::-1][m:]
        return float(np.sum(e - np.log(e) - 1))
    best = None
    for st in (1 - smc_reduced(R).diagonal(), np.full(len(R), .5)):
        r = optimize.minimize(f, st, method="L-BFGS-B", bounds=[(0.005, 1)] * len(R),
                              options={"ftol": 1e-15, "gtol": 1e-11, "maxiter": 20000})
        best = r if best is None or r.fun < best.fun else best
    return best.x, best.fun


def paf(R, m, tol=1e-6, maxit=1000):
    h2 = np.diag(smc_reduced(R)).copy()
    comm = h2.sum()
    for _ in range(maxit):
        Rr = R.copy()
        np.fill_diagonal(Rr, h2)
        w, V = eig_desc(Rr)
        L = V[:, :m] * np.sqrt(w[:m])
        h2 = (L ** 2).sum(1)
        if abs(h2.sum() - comm) < tol:
            break
        comm = h2.sum()
    return h2


def bvn(h, k, r):
    """P(Z1 <= h, Z2 <= k) for a standard bivariate normal (Owen's T representation)."""
    if h <= -8 or k <= -8:
        return 0.0
    if h >= 8:
        return stats.norm.cdf(k)
    if k >= 8:
        return stats.norm.cdf(h)
    h = h if abs(h) > 1e-12 else 1e-12
    k = k if abs(k) > 1e-12 else 1e-12
    s = math.sqrt(1 - r * r)
    beta = 0.5 if (h * k < 0 or (h * k == 0 and h + k < 0)) else 0.0
    return (0.5 * (stats.norm.cdf(h) + stats.norm.cdf(k)) - special.owens_t(h, (k - r * h) / (h * s))
            - special.owens_t(k, (h - r * k) / (k * s)) - beta)


def thresholds(x, k):
    cnt = np.array([(x == c).sum() for c in range(1, k + 1)])
    return stats.norm.ppf(np.cumsum(cnt)[:-1] / len(x))


def polychoric_pair(x, y, k):
    tx = np.r_[-9, thresholds(x, k), 9]
    ty = np.r_[-9, thresholds(y, k), 9]
    N = np.array([[np.sum((x == i) & (y == j)) for j in range(1, k + 1)] for i in range(1, k + 1)])

    def nll(r):
        F = np.array([[bvn(a, b, r) for b in ty] for a in tx])
        P = F[1:, 1:] - F[:-1, 1:] - F[1:, :-1] + F[:-1, :-1]
        return -float(np.sum(N * np.log(np.maximum(P, 1e-300))))
    return optimize.minimize_scalar(nll, bounds=(-0.995, 0.995), method="bounded",
                                    options={"xatol": 1e-10}).x


def data(ds_id):
    return pd.read_csv(FIX / "data" / f"{ds_id}.csv").iloc[:, 1:].to_numpy(float)


# ------------------------------------------------------------------------------------------------ T01 lessons

_CUTOFF = re.compile(r"(loading|kmo|msa|communalit\w*|rmsea|tli|eigenvalue)s?[^.;]{0,25}(>=|>|≥|above|at least|"
                     r"greater than)\s*0?\.\d", re.I)
PINNED = {
    "method.F01": ["largest-|coefficient|", "f01.pca.constant_column", "f01.pca.rank_deficient", "alpha = 1",
                   "alpha = 0", "not common factors", "f01.pca.matrix_only_scores"],
    "method.F02": ["1e-6", "1000", "f02.efa.heywood", "0.005", "f02.efa.nonconvergence", "f02.efa.too_many_factors",
                   "f02.efa.fit_tests_invalid_matrix", "(n - 1 - (2p + 5)/6 - 2m/3)", "rotational indeterminacy"],
    "method.F03": ["correct = 0", "smooth = false", "f03.polychoric.sparse_cells", "f03.matrix.hidden_smoothing",
                   "f04.bartlett.invalid_matrix", "f04.bartlett.n_unknown", "f04.kmo.singular",
                   "f03.matrix.ordinal_unconfirmed", "1e-10"],
    "method.F05": ["smc", "humphreys", "permutation", "type 7", "f05.retention.auto_select", "f05.pa.ordinal_normal_null",
                   "f06.map.singular", "m = 0", "fourth-power", "ties do not exceed"],
    "method.F07": ["kaiser normalization", "seed 1606", "kappa = m/(2p)", "gamma = 0", "power 4", "delta = 0.01",
                   "f07.rot.nonconvergence", "s = p phi", "every attempt"],
    "method.F08": ["r^-1 p phi", "psi^-1 p (p' psi^-1 p)^-1", "ten berge", "f08.scores.matrix_only",
                   "f08.scores.missing_items", "f08.scores.unidentified", "l'ecuyer-cmrg", "0.85", "5 %",
                   "f08.bootstrap.unstable", "f08.bootstrap.unaligned", "never redrawn"],
    "method.F09": ["f09.auto_delete", "f09.compare.different_samples", "0.85", "append-only", "immutable",
                   "never forced"],
}
REFUSED_VALUES = {"auto_select=true": "f05.retention.auto_select", "score_incomplete=true": "f08.scores.missing_items",
                  "average_unaligned=true": "f08.bootstrap.unaligned", "smooth_consent=false": "f03.matrix.hidden_smoothing",
                  "ordinal_as_interval=false": "f03.matrix.ordinal_unconfirmed",
                  "fit_tests=require": "f02.efa.fit_tests_invalid_matrix", "pa_null=normal": "f05.pa.ordinal_normal_null"}


def test_T01_F_lessons_cover_every_fa_route():
    fa = [r for r in all_routes() if r.startswith("registry:fa_")]
    assert len(fa) > 100
    for r in fa:
        assert any(o in F_LESSONS for o in LIB.route_index.get(r, [])), r
    assert TL.uncovered_routes(LIB) == []


@pytest.mark.parametrize("lid", F_LESSONS)
def test_T01_F_lessons_four_levels_and_pinned_conventions(lid):
    les = LIB.lessons[lid]
    assert TL.validate_all(LIB) == []
    facts = None
    for level in S.LEVELS:
        r = RD.render_lesson(lid, level, LIB)
        assert r.sections and (facts is None or r.facts == facts)
        facts = r.facts
        for s in r.sections:
            assert "{{" not in s.text
    text = json.dumps(les).lower()
    for phrase in PINNED[lid]:
        assert phrase in text, (lid, phrase)
    body = json.dumps({k: v for k, v in les.items() if k not in ("mistakes", "reporting")})
    assert not _CUTOFF.search(body), _CUTOFF.search(body).group(0)
    for st in S.STYLES:
        assert not _CUTOFF.search(les["reporting"]["examples"][st])
    assert "no universal cutoff" in json.dumps(les["levels"]).lower()
    for r, txt in les["options"].items():
        for val, rid in REFUSED_VALUES.items():
            if r.endswith("?" + val):
                assert rid in txt, (lid, r)
    assert les["simulations"] == [] or les["simulations"] == ["SIM15"]
    assert S.validate_lesson(les) == []


def test_T01_F_pca_and_efa_are_distinguished_and_rotation_indeterminacy_taught():
    f01 = json.dumps(LIB.lessons["method.F01"]).lower()
    f02 = json.dumps(LIB.lessons["method.F02"]).lower()
    f07 = json.dumps(LIB.lessons["method.F07"]).lower()
    assert "not common factors" in f01 and "shared" in f02 and "total" in f01
    assert "arbitrary" in f07 and "no rotation is 'correct'" in f07 and "rotational indeterminacy" in f02
    assert "pattern" in f07 and "structure" in f07


# ------------------------------------------------------------------------------------------------ T03 numbers

R4 = np.array([[1, .6, .5, .3], [.6, 1, .45, .25], [.5, .45, 1, .2], [.3, .25, .2, 1]])


def _v(lid):
    return LIB.lessons[lid]["numeric_example"]["values"]


def _f01():
    w, V = eig_desc(R4)
    return {"ev1": w[0], "ev2": w[1], "pct1": 25 * w[0], "vec11": V[0, 0], "load11": V[0, 0] * math.sqrt(w[0]),
            "sum_ev": w.sum()}


def _f02():
    psi, F = ml_fit(R4, 1)
    s = 1 / np.sqrt(psi)
    w, V = np.linalg.eigh(R4 * np.outer(s, s))
    lam = np.sqrt(psi) * V[:, -1] * math.sqrt(w[-1] - 1)
    lam = lam * np.sign(lam[np.argmax(np.abs(lam))])
    chi = (199 - 13 / 6 - 2 / 3) * F
    return {"lam1": lam[0], "psi1": psi[0], "objective": F, "chi2": chi, "df": 2.0,
            "rmsea": math.sqrt(max((chi - 2) / (2 * 199), 0)), "r12_reproduced": lam[0] * lam[1]}


def _f03():
    R3 = np.array([[1, .5, .4], [.5, 1, .3], [.4, .3, 1]])
    k, msa = kmo(R3)
    chi = -(150 - 1 - 11 / 6) * math.log(np.linalg.det(R3))
    tau = stats.norm.ppf(np.array([10, 35, 75]) / 100)
    return {"kmo": k, "msa1": msa[0], "chi2": chi, "df": 3.0, "p_bartlett": stats.chi2.sf(chi, 3), "tau1": tau[0],
            "tau2": tau[1], "tau3": tau[2]}


def _f05():
    m = map_sq(R4)
    return {"map0": m[0], "map1": m[1], "map2": m[2], "argmin": float(np.argmin(m)), "ev_pca1": eig_desc(R4)[0][0],
            "ev_fa1": eig_desc(smc_reduced(R4))[0][0]}


def _f07():
    P = np.array([[.7, 0], [.6, .1], [0, .7], [.1, .6]])
    Phi = np.array([[1, .4], [.4, 1]])
    S_ = P @ Phi
    # an orthogonal equivalent solution: any L with L L' = P Phi P'; rotating it keeps the communalities
    L0 = P @ np.linalg.cholesky(Phi)
    T = np.array([[math.cos(math.pi / 6), -math.sin(math.pi / 6)], [math.sin(math.pi / 6), math.cos(math.pi / 6)]])
    return {"s11": S_[0, 0], "s12": S_[0, 1], "s31": S_[2, 0], "h2_1": P[0] @ Phi @ P[0], "h2_2": P[1] @ Phi @ P[1],
            "r13": P[0] @ Phi @ P[2], "h2_2_rot": float(((L0 @ T)[1] ** 2).sum())}


def _f08():
    lam = np.array([.8, .7, .6])
    psi = 1 - lam ** 2
    R = np.outer(lam, lam) + np.diag(psi)
    wr = np.linalg.solve(R, lam)
    wb = lam / psi / (lam ** 2 / psi).sum()
    z = np.array([1, .5, -.5])
    b = np.array([.75, .72, .5])
    return {"w1_reg": wr[0], "w1_bartlett": wb[0], "score_reg": z @ wr, "score_bartlett": z @ wb,
            "determinacy": math.sqrt(lam @ wr), "congruence": lam @ b / math.sqrt((lam @ lam) * (b @ b))}


def _f09():
    A = np.array([[.7, .1], [.65, .05], [.1, .6], [0, .7]])
    B = np.array([[.12, -.68], [.02, -.66], [.62, .08], [.69, -.03]])
    C = (A.T @ B) / np.sqrt(np.outer((A ** 2).sum(0), (B ** 2).sum(0)))
    pm = max(itertools.permutations(range(2)), key=lambda q: sum(abs(C[i, j]) for i, j in enumerate(q)))
    return {"raw11": C[0, 0], "aligned1": abs(C[0, pm[0]]), "aligned2": abs(C[1, pm[1]]),
            "sign1": float(np.sign(C[0, pm[0]])), "sign2": float(np.sign(C[1, pm[1]]))}


ORACLE = {"method.F01": (_f01, CF), "method.F02": (_f02, 1e-6), "method.F03": (_f03, 1e-9),
          "method.F05": (_f05, CF), "method.F07": (_f07, CF), "method.F08": (_f08, CF), "method.F09": (_f09, CF)}


@pytest.mark.parametrize("lid", F_LESSONS)
def test_T03_F_numeric_examples_match_independent_numpy(lid):
    fn, tol = ORACLE[lid]
    want = fn()
    got = _v(lid)
    assert set(got) == set(want), lid
    for k, v in want.items():
        assert close(got[k], v, tol), (lid, k, got[k], v)


def test_T03_F_pattern_vs_structure_example_teaches_the_difference():
    v = _v("method.F07")
    assert v["s12"] > 0.2 and abs(v["s12"] - 0.7 * 0.4) < CF          # structure non-zero while pattern is 0
    assert close(v["h2_2"], v["h2_2_rot"], 1e-12)                       # rotation keeps communalities
    v9 = _v("method.F09")
    assert v9["raw11"] < 0.3 and v9["aligned1"] > 0.95 and v9["sign1"] == -1   # naive comparison misleads


def test_T03_F_exercise_keys_match_independent_numpy():
    ex = {e: LIB.exercises[e] for e in LIB.exercises if e.startswith("exr.F")}
    assert len(ex) == 14 and sum(e["mode"] == "choice" for e in ex.values()) == 7
    a = ex
    assert close(a["exr.F01.share"]["answer"], 100 * 2.2 / 4.0)
    assert a["exr.F02.df"]["answer"] == ((10 - 3) ** 2 - 13) / 2 and a["exr.F03.df"]["answer"] == 28
    obs, nul = [2.9, 1.4, 0.9, 0.7], [1.3, 1.15, 1.05, 0.95]
    assert a["exr.F05.pa_count"]["answer"] == next(i for i, (o, z) in enumerate(zip(obs, nul)) if o <= z)
    assert close(a["exr.F07.structure"]["answer"], 0.6 * 0.5)
    assert abs(a["exr.F08.congruence"]["answer"] - 0.96) <= a["exr.F08.congruence"]["tolerance"]
    v9 = _f09()
    assert abs(a["exr.F09.align"]["answer"] - v9["aligned1"]) <= a["exr.F09.align"]["tolerance"]
    for e in ex.values():
        assert S.validate_exercise(e, set(LIB.lessons)) == []
        if e["mode"] == "choice":
            assert e["correct"] == [1] and len(e["feedback"]) == len(e["options"])
        assert not re.search(r"delete[sd]? (?:the )?items? automatically", e["rationale"], re.I)


# ------------------------------------------------------------------------------------------------ worked examples

@pytest.mark.parametrize("ds_id", F_DATASETS)
def test_T03_F_datasets_byte_pinned_to_PF127(ds_id):
    s = D.DATASETS[ds_id]
    assert s.csv_text().encode("utf-8") == (FIX / "data" / f"{ds_id}.csv").read_bytes()
    assert s.domain in ("clinical", "nursing", "general") and 20 <= len(s.frame()) <= 500


def test_T03_F_datasets_cover_three_domains_and_climate_has_no_sparse_cells():
    assert {D.DATASETS[d].domain for d in F_DATASETS} == {"clinical", "nursing", "general"}
    X_ = data("ds.efa_climate8").astype(int)
    for i, j in itertools.combinations(range(8), 2):
        tab = pd.crosstab(X_[:, i], X_[:, j])
        assert tab.shape == (4, 4) and (tab.to_numpy() > 0).all()


def test_T03_F_shipped_expected_equals_PF127_native_R_reference():
    shipped = X.expected()
    for eid in F_EXAMPLES:
        assert shipped[eid] == REF[eid], eid
        assert {c.name for c in X.checks(eid)} == set(REF[eid])
        e = X.EXAMPLES[eid]
        assert e.surface == "registry" and e.dataset in D.DATASETS and e.lesson in LIB.lessons
    keys = {X.EXAMPLES[e].key for e in F_EXAMPLES}
    assert keys == {"fa_matrix", "fa_pca", "fa_retention", "fa_efa"}


def test_T03_F_expected_values_match_independent_numpy():
    Xa = data("ds.efa_ability6")
    w, V = eig_desc(np.corrcoef(Xa, rowvar=False))
    r = REF["ex.F01"]
    assert close(r["ev1"], w[0], 1e-9) and close(r["ev2"], w[1], 1e-9) and close(r["pct1"], 100 * w[0] / 6, 1e-9)
    assert close(r["load11"], V[0, 0] * math.sqrt(w[0]), 1e-9) and close(r["load42"], V[3, 1] * math.sqrt(w[1]), 1e-9)
    Xs = data("ds.efa_symptoms9")
    Rs = np.corrcoef(Xs, rowvar=False)
    r = REF["ex.F05"]
    m = map_sq(Rs)
    assert close(r["ev1"], eig_desc(Rs)[0][0], 1e-9) and close(r["evr1"], eig_desc(smc_reduced(Rs))[0][0], 1e-9)
    assert close(r["map0"], m[0], 1e-9) and close(r["map3"], m[3], 1e-9)
    psi, _F = ml_fit(Rs, 3)                                             # ML communality (rotation invariant)
    assert abs(REF["ex.F02"]["h2_1"] - (1 - psi[0])) <= PAR
    assert REF["ex.F02"]["df"] == ((9 - 3) ** 2 - 12) / 2
    Xc = data("ds.efa_climate8").astype(int)                           # two-step polychoric, KMO, PAF communality
    Rp = np.eye(8)
    for i, j in itertools.combinations(range(8), 2):
        Rp[i, j] = Rp[j, i] = polychoric_pair(Xc[:, i], Xc[:, j], 4)
    r = REF["ex.F03"]
    tau = thresholds(Xc[:, 0], 4)
    assert close(r["tau11"], tau[0], 1e-10) and close(r["tau13"], tau[2], 1e-10)
    assert abs(r["r12"] - Rp[0, 1]) <= PAR and abs(r["kmo"] - kmo(Rp)[0]) <= PAR
    assert abs(REF["ex.F07"]["h2_1"] - paf(Rp, 2)[0]) <= PAR
    assert REF["ex.F07"]["phi12"] < 0                                   # workload and support correlate negatively


@pytest.fixture(scope="module")
def sess(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    return RSession(r_worker, tmp_path_factory.mktemp("efa_teach") / "rs")


@pytest.mark.r
@pytest.mark.parametrize("eid", F_EXAMPLES)
def test_T03_F_worked_example_matches_app(eid, sess, tmp_path):
    e = X.EXAMPLES[eid]
    res = X.run_example(e, sess, tmp_path / "ds")
    assert res.status.value in ("ok", "warning"), res.messages
    assert not res.values.get("refusal")
    tol = X.TOLERANCE.get(eid, (1e-7, ""))[0]
    for chk in X.checks(eid):
        got = X.find_cell(res, chk)
        want = REF[eid][chk.name]
        assert isinstance(got, (int, float)), (eid, chk)
        assert abs(got - want) <= tol * max(1.0, abs(want)), (eid, chk.name, got, want)


# ------------------------------------------------------------------------------------------------ T02 SIM15

SMALL = {"n": 120, "reps": 20}


def test_T02_SIM15_registered_and_deterministic_for_a_seed():
    assert "SIM15" in S.SIM_IDS and "SIM15" in sim.CATALOG
    a = sim.run("SIM15", SMALL, seed=11)
    b = sim.run("SIM15", SMALL, seed=11)
    c = sim.run("SIM15", SMALL, seed=12)
    assert a.record() == b.record() and a.empirical == b.empirical and a.one_sample == b.one_sample
    assert a.one_sample != c.one_sample
    assert a.rng.startswith("numpy") and a.seed == 11 and a.reps_completed + a.failures == 20


def test_T02_SIM15_slider_bounds_accepted_and_out_of_range_refused():
    spec = sim.CATALOG["SIM15"]
    for c in spec.controls:
        if c.kind == "choice":
            for v, _ in c.choices:
                assert sim.validate("SIM15", {c.key: v})[c.key] == v
            with pytest.raises(sim.SimError):
                sim.validate("SIM15", {c.key: "bogus"})
            continue
        for v in (c.lo, c.hi):
            assert sim.validate("SIM15", {c.key: int(v) if c.kind == "int" else v})[c.key] == v
        step = 1 if c.kind == "int" else 1e-6
        for v in (c.lo - step, c.hi + step):
            with pytest.raises(sim.SimError):
                sim.validate("SIM15", {c.key: int(v) if c.kind == "int" else v})
    with pytest.raises(sim.SimError):
        sim.validate("SIM15", {"phi": float("nan")})


def test_T02_SIM15_infeasible_population_refused_and_cancel_shows_nothing():
    with pytest.raises(sim.SimError, match="communality"):
        sim.run("SIM15", {"loading": 0.9, "cross": 0.6, "phi": 0.9, "reps": 20, "n": 50})
    with pytest.raises(sim.SimCancelled):
        sim.run("SIM15", SMALL, seed=1, cancel=lambda: True)


def test_T02_SIM15_population_algebra_is_lambda_phi():
    for lam, c, phi, k in ((0.7, 0.0, 0.4, 4), (0.6, 0.3, -0.5, 3), (0.5, -0.2, 0.0, 5)):
        L, Phi, Sigma = SF.population(k, lam, c, phi)
        Lt = np.zeros((2 * k, 2))
        Lt[:k, 0] = lam
        Lt[k:, 1] = lam
        Lt[0, 1] = c
        Ph = np.array([[1, phi], [phi, 1]])
        Sg = Lt @ Ph @ Lt.T
        np.fill_diagonal(Sg, 1)
        assert np.allclose(L, Lt, atol=0, rtol=0) and np.allclose(Sigma, Sg, atol=1e-15)
        res = sim.run("SIM15", {"k": k, "loading": lam, "cross": c, "phi": phi, "n": 100, "reps": 20}, seed=3)
        ref = res.reference
        assert close(ref["true_structure_item_k1_f1"]["value"], lam * phi)
        assert ref["true_pattern_item1_f2"]["value"] == c and ref["true_phi"]["value"] == phi


def test_T02_SIM15_dynamic_labels_and_notes_follow_the_settings():
    base = dict(SMALL)
    n0 = " ".join(sim.run("SIM15", {**base, "phi": 0.0}, seed=2).notes)
    nv = sim.run("SIM15", {**base, "rotation": "varimax"}, seed=2)
    nneg = " ".join(sim.run("SIM15", {**base, "phi": -0.5}, seed=2).notes)
    ncross = " ".join(sim.run("SIM15", {**base, "cross": 0.3}, seed=2).notes)
    assert "coincide" in n0 and "forces phi = 0" in " ".join(nv.notes)
    assert "orthogonal" in nv.labels["mean_phi"] and nv.empirical["mean_phi"]["estimate"] == 0.0
    assert "negative phi" in nneg.lower() and "cross-loading" in ncross
    assert "0.280" in " ".join(sim.run("SIM15", base, seed=2).notes)        # lambda x phi = .7 x .4, computed text


def test_T02_SIM15_paf_matches_independent_iteration():
    L, Phi, Sigma = SF.population(4, 0.7, 0.2, 0.3)
    A, ok, it = SF.paf(Sigma, 2)
    assert ok and it > 1
    assert np.allclose((A ** 2).sum(1), paf(Sigma, 2), atol=1e-6)
    # exact population matrix: PAF recovers the population communalities up to the iteration tolerance
    assert np.allclose((A ** 2).sum(1), np.sum((L @ Phi) * L, 1), atol=1e-3)


def _varimax_classic(A, eps=1e-10, maxit=1000):
    """Kaiser's SVD varimax (independent of the gradient-projection code)."""
    h = np.sqrt((A ** 2).sum(1))
    Z = A / h[:, None]
    p, m = Z.shape
    T = np.eye(m)
    d = 0
    for _ in range(maxit):
        Lr = Z @ T
        U, s, Vt = np.linalg.svd(Z.T @ (Lr ** 3 - Lr @ np.diag((Lr ** 2).sum(0)) / p))
        T = U @ Vt
        if s.sum() < d * (1 + eps):
            break
        d = s.sum()
    return (Z @ T) * h[:, None]


def _quartimin(L):
    L2 = L ** 2
    N = np.ones((L.shape[1],) * 2) - np.eye(L.shape[1])
    return float(np.sum(L2 * (L2 @ N))) / 4


def test_T02_SIM15_gpa_rotations_match_independent_optimisation():
    L, Phi, Sigma = SF.population(4, 0.7, 0.1, 0.4)
    A, ok, _ = SF.paf(Sigma, 2)
    P, _Phi, f, conv = SF.gpa(A, np.eye(2), "varimax")
    V = _varimax_classic(A)
    Pa, _P, _c = SF.align(P, np.eye(2), V)
    assert conv and np.allclose(Pa, V, atol=1e-4)
    # oblique quartimin: the GPA minimum equals an independent scipy minimisation over normalized T columns
    h = np.sqrt((A ** 2).sum(1))
    An = A / h[:, None]

    def crit(t):
        T = np.array([[math.cos(t[0]), math.cos(t[1])], [math.sin(t[0]), math.sin(t[1])]])
        if abs(np.linalg.det(T)) < 1e-6:
            return 1e9
        return _quartimin(An @ np.linalg.inv(T).T)
    best = min((optimize.minimize(crit, x0, method="Nelder-Mead", options={"xatol": 1e-12, "fatol": 1e-15,
                                                                           "maxiter": 20000})
                for x0 in ([0.1, 1.4], [-0.5, 1.0], [0.3, 2.0], [0.0, 1.0])), key=lambda r: r.fun)
    Po, Phio, fo, convo = SF.gpa(A, np.eye(2), "oblimin")
    assert convo and abs(fo - best.fun) <= 1e-6 * max(1, abs(best.fun))
    assert np.allclose(np.diag(Phio), 1) and abs(Phio[0, 1]) > 0.2       # factors recovered as correlated
    assert abs(_quartimin(Po / h[:, None]) - fo) <= 1e-12


def test_T02_SIM15_orthogonal_rotation_leaks_factor_correlation_into_cross_loadings():
    p = {"n": 300, "reps": 60, "phi": 0.5}
    obl = sim.run("SIM15", {**p, "rotation": "oblimin"}, seed=5)
    orth = sim.run("SIM15", {**p, "rotation": "varimax"}, seed=5)
    eo = obl.empirical["mean_pattern_item1_f2"]
    ev = orth.empirical["mean_pattern_item1_f2"]
    assert ev["estimate"] - eo["estimate"] > 4 * math.hypot(ev["mc_se"], eo["mc_se"])
    assert abs(obl.empirical["mean_phi"]["estimate"] - 0.5) < 0.1
