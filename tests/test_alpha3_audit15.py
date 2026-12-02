"""ALPHA3-AUD15 corrections (docs/w1/W1_02_06_REPORT.md, AUD15 section); each fails on b01506e unless marked as a
mutant guard. Real runs through the R builder and the display tables, not only the typed layer."""
from __future__ import annotations

import hashlib
import itertools
import json
import subprocess

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.core.assessment import assess_untyped
from statexplore.core.schema import AnalysisResult, Status
from statexplore.core.typed_result import TypedResultError, typed_record, verify_stored
from w103_util import A3, errors, load, run, tab


def ok(res):
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    return res


def _long(Y, cols=None, groups=None):
    n, k = Y.shape
    cols = cols or [f"c{j}" for j in range(k)]
    d = pd.DataFrame({"id": np.repeat(np.arange(n), k), "t": np.tile(cols, n), "y": Y.ravel()})
    if groups is not None:
        d["g"] = np.repeat(groups, k)
    return d


def _uncorrected(Y):
    n, k = Y.shape
    gm = Y.mean()
    E = Y - Y.mean(1, keepdims=True) - Y.mean(0) + gm
    F = (n * ((Y.mean(0) - gm) ** 2).sum() / (k - 1)) / ((E ** 2).sum() / ((n - 1) * (k - 1)))
    return F, st.f.sf(F, k - 1, (n - 1) * (k - 1))


# ------------------------------------------------------------------------------------------------ AUD15-01

@pytest.mark.parametrize("case", ["n4_k6", "n3_k4", "e1_rank1_error"])
def test_aud15_01_unavailable_sphericity_is_stated_in_the_display(r_session, tmp_path, case):
    rng = np.random.default_rng(1501)
    if case == "e1_rank1_error":
        n, k = 12, 3
        Y = rng.normal(0, 3, (n, 1)) + np.array([0, 0.5, 1.0]) + rng.normal(0, 1, (n, 1)) * np.array([1.0, -1.0, 0.0])
    else:
        n, k = (4, 6) if case == "n4_k6" else (3, 4)
        Y = rng.normal(0, 3, (n, 1)) + np.linspace(0, 1.5, k) + rng.normal(0, 1, (n, k))
    res = ok(run(r_session, load(tmp_path, _long(Y), {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"]}))
    assert res.status is Status.WARNING and any("could not be computed for: t" in m for m in res.messages), res.messages
    (a,) = tab(res, "ANOVA table")
    note = next(t.notes for t in res.tables if t.name == "ANOVA table")
    assert "UNCORRECTED" in note and "use the Greenhouse-Geisser correction" not in note
    F, p = _uncorrected(Y)
    assert a["df1"] == k - 1 and a["F"] == pytest.approx(F, rel=1e-7) and a["p"] == pytest.approx(p, rel=1e-6)
    assert "Sphericity (Mauchly) and corrections" not in [t.name for t in res.tables]
    rec = typed_record(res)
    h = next(h for h in rec["hypotheses"] if h["key"] == "term:t")
    assert "could not be computed" in h["correction"]
    assert next(x for x in rec["assessment"] if x["check"] == "Sphericity: t")["status"] == "not_assessable"


# ------------------------------------------------------------------------------------------------ AUD15-02

def test_aud15_02_between_df_do_not_count_as_within_contrasts(r_session, tmp_path):
    rng = np.random.default_rng(1502)
    sizes = {"g1": 5, "g2": 6, "g3": 7}
    groups = np.concatenate([[g] * m for g, m in sizes.items()])
    n = len(groups)
    cells = [f"a{i}_b{j}" for i in range(3) for j in range(2)]
    Y = rng.normal(0, 2, (n, 1)) + np.tile([0, 0.3, 0.6, 0.2, 1.0, 0.5], (n, 1)) + rng.normal(0, 1, (n, 6))
    d = pd.DataFrame({"id": np.repeat(np.arange(n), 6), "A": np.tile([c[:2] for c in cells], n),
                      "B": np.tile([c[3:] for c in cells], n), "g": np.repeat(groups, 6), "y": Y.ravel()})
    res = ok(run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_mixed",
                 {"dependent": ["y"], "id": ["id"], "within": ["A", "B"], "between": ["g"]}))
    assert not [m for m in res.messages if "could not be computed" in m], res.messages
    note = next(t.notes for t in res.tables if t.name == "ANOVA table")
    assert "UNCORRECTED" not in note
    rec = typed_record(res)
    s = next(x for x in rec["assessment"] if x["check"] == "Sphericity: g:B")
    assert s["status"] == "not_applicable"
    assert not [x for x in rec["assessment"] if x["kind"] == "native_warning" and "could not be computed" in x["check"]]


# ------------------------------------------------------------------------------------------------ AUD15-03

R577 = A3 / "r577908e" / "r577908e_records.json"
R577_SHA = "db7d703abeecbc2ada48fb2707984d189e17c3b91f5b15f672aabb68803eebf4"


@pytest.mark.parametrize("case", ["lm_two_way", "lm_predict_at", "cor_perfect", "anova_oneway", "ancova", "factorial",
                                  "logistic", "glm_poisson", "glm_nb2", "t_independent", "anova_welch", "anova_rm",
                                  "anova_mixed", "mcnemar", "sign", "tost", "cochran", "mann_whitney"])
def test_aud15_03_genuine_577908e_06_records_verify(case):
    assert hashlib.sha256(R577.read_bytes()).hexdigest() == R577_SHA, "fixture bytes changed"
    d = json.loads(R577.read_text(encoding="utf-8"))[case]
    res, rec = AnalysisResult.from_dict(d["result"]), d["typed"]
    assert rec["schema"] == "sx-typed-result/0.6-provisional"
    assert verify_stored(rec, res)["result_id"] == res.id
    if rec.get("assessment"):
        bad = json.loads(json.dumps(rec))
        bad["assessment"][0]["n"] = 12345
        with pytest.raises(TypedResultError):
            verify_stored(bad, res)


# ------------------------------------------------------------------------------------------------ AUD15-04

def test_aud15_04_mcnemar_b_zero_table_and_record_agree(r_session, tmp_path):
    a = ["no"] * 5 + ["yes"] * 10 + ["no"] * 10
    b = ["yes"] * 5 + ["yes"] * 10 + ["no"] * 10
    res = ok(run(r_session, load(tmp_path, pd.DataFrame({"a": a, "b": b})), "mcnemar", {"first": ["a"], "second": ["b"]},
                 {"event": "yes"}))
    row = next(r for r in tab(res, "Paired effect measures") if r["measure"] == "Matched odds ratio")
    assert row["estimate"] is None and row["status"].startswith("unavailable: b = 0")
    e = next(x for x in typed_record(res)["effects"] if x["effect_id"] == "ratio.matched_or")
    assert e["status"] == "nonestimable" and "b = 0" in e["reason"]


# ------------------------------------------------------------------------------------------------ AUD15-05

def test_aud15_05_mauchly_p_matches_stats_mauchly_test_for_a_3x3_interaction(r_session, tmp_path):
    """Oracle: stats::mauchly.test on each term's own orthonormal contrasts of the wide data (cells ordered A-major,
    as in the long data: a0b0, a0b1, ..., a2b2)."""
    from statexplore.rbridge.locate import find_rscript

    rng = np.random.default_rng(1505)
    n = 20
    cells = [(i, j) for i in range(3) for j in range(3)]
    scale = np.array([0.5, 1, 1.5, 1, 2, 0.7, 1.2, 0.4, 2.5])
    Y = rng.normal(0, 2, (n, 1)) + rng.normal(0, 1, (n, 9)) * scale
    d = pd.DataFrame({"id": np.repeat(np.arange(n), 9), "A": np.tile([f"a{i}" for i, _ in cells], n),
                      "B": np.tile([f"b{j}" for _, j in cells], n), "y": Y.ravel()})
    res = ok(run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["A", "B"]}))
    sph = {r["effect"]: r for r in tab(res, "Sphericity (Mauchly) and corrections")}
    np.savetxt(tmp_path / "w.csv", Y, delimiter=",")
    script = tmp_path / "m.R"
    script.write_text(
        f'Y <- as.matrix(read.csv("{(tmp_path / "w.csv").as_posix()}", header = FALSE))\n'
        'hel <- function(L) { C <- contr.helmert(L); sweep(C, 2, sqrt(colSums(C^2)), "/") }\n'
        'one <- matrix(1 / sqrt(3), 3, 1)\n'
        'for (C in list(kronecker(hel(3), one), kronecker(one, hel(3)), kronecker(hel(3), hel(3)))) {\n'
        '  t <- stats::mauchly.test(lm(Y %*% C ~ 1)); cat(format(t$statistic, digits = 17), format(t$p.value, digits = 17), "\\n") }\n',
        encoding="utf-8")
    out = subprocess.run([str(find_rscript()), "--vanilla", str(script)], capture_output=True, text=True, timeout=120)
    vals = [list(map(float, line.split())) for line in out.stdout.strip().splitlines()]
    for term, (W, p) in zip(("A", "B", "A:B"), vals):
        assert sph[term]["mauchly_W"] == pytest.approx(W, rel=1e-9), term
        assert sph[term]["mauchly_p"] == pytest.approx(p, rel=1e-9), term


# ------------------------------------------------------------------------------------------------ mutant guards

def test_aud15_m03_generalized_eta2_without_absolute_tolerance(r_session, tmp_path):
    rng = np.random.default_rng(1302)
    n = 12
    Y = rng.normal(0, 1e7, (n, 1)) + np.array([0, 0.05, 0.12]) + rng.normal(0, 0.1, (n, 3))
    res = ok(run(r_session, load(tmp_path, _long(Y), {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"]}))
    gm = Y.mean()
    ss_t = n * ((Y.mean(0) - gm) ** 2).sum()
    ss_s = 3 * ((Y.mean(1) - gm) ** 2).sum()
    E = Y - Y.mean(1, keepdims=True) - Y.mean(0) + gm
    (a,) = tab(res, "ANOVA table")
    assert a["generalized_eta2"] == pytest.approx(ss_t / (ss_t + ss_s + (E ** 2).sum()), rel=1e-6, abs=0)


def test_aud15_n04_between_mse_in_user_units(r_session, tmp_path):
    rng = np.random.default_rng(1504)
    g = np.array(["a"] * 6 + ["b"] * 8)
    Y = (20 + rng.normal(0, 3, (14, 1)) + np.array([0, 1.0, 2.0]) + (g == "b")[:, None] + rng.normal(0, 1, (14, 3))) * 1e-5
    res = ok(run(r_session, load(tmp_path, _long(Y, groups=g), {"y": "continuous"}), "anova_mixed",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"], "between": ["g"]}))
    m = Y.mean(1)
    ss_w = sum(((m[g == x] - m[g == x].mean()) ** 2).sum() for x in ("a", "b"))
    b = next(r for r in tab(res, "ANOVA table") if r["effect"] == "g")
    assert b["MSE"] == pytest.approx(3 * ss_w / (14 - 2), rel=1e-9)


def test_aud15_w01_w07_sign_sides_and_a_non_equivalent_tost(r_session, tmp_path):
    rng = np.random.default_rng(1507)
    y = rng.normal(0.3, 1, 30)
    ds = load(tmp_path, pd.DataFrame({"y": y}), {"y": "continuous"})
    s = typed_record(ok(run(r_session, ds, "sign_one_sample", {"dependent": ["y"]}, {"alternative": "less"})))
    assert s["hypotheses"][0]["ci"]["sides"] == "less" and s["effects"][0]["ci"]["sides"] == "less"
    assert s["hypotheses"][0]["ci"]["low"] == 0
    t = typed_record(ok(run(r_session, ds, "equivalence_tost", {"dependent": ["y"]},
                            {"design": "one_sample", "lower": -0.05, "upper": 0.05})))
    h = next(h for h in t["hypotheses"] if h["key"] == "tost")
    assert h["decision"]["equivalent"] is False and h["p_raw"] > 0.05


def test_aud15_n24_paired_pairwise_family_excludes_untested_pairs(r_session, tmp_path):
    rng = np.random.default_rng(1524)
    x = rng.normal(0, 1, 20)
    d = pd.DataFrame({"u": x, "v": x, "w": x + rng.normal(0.5, 1, 20)})
    rec = typed_record(ok(run(r_session, load(tmp_path, d, {c: "continuous" for c in d}), "pairwise_wilcoxon",
                              {"conditions": ["u", "v", "w"]}, {"design": "paired"})))
    fam = rec["families"][0]
    assert fam["size"] == 2 and "u - v" not in fam["members"]
    assert next(h for h in rec["hypotheses"] if h["key"] == "pair:u - v")["family"] is None


def _mixed(r_session, tmp_path):
    from statexplore.analysis import mixed

    rng = np.random.default_rng(1525)
    d = pd.DataFrame({"pid": np.repeat(np.arange(30), 4), "time": np.tile(np.arange(4), 30), "x": rng.normal(size=120)})
    d["y"] = np.repeat(rng.normal(0, 1, 30), 4) + rng.normal(0, 1, 120)
    ds = load(tmp_path, d, {"y": "continuous", "x": "continuous", "time": "continuous"})
    res, _ = mixed.run(r_session, ds, mixed.MixedSpec(outcome="y", id="pid", time="time", predictors=["x"],
                                                      interactions="none", terms=[["time"], ["x"]], random="intercept",
                                                      method="REML", estimator="mixed"))
    return ok(res)


def test_aud15_n25_n27_residual_never_at_boundary_and_singular_not_convergence(r_session, tmp_path):
    res = _mixed(r_session, tmp_path)
    bad = AnalysisResult.from_dict(res.to_dict())
    t = next(t for t in bad.tables if t.name.startswith("Random effects"))
    resid = list(t.rows[0])
    resid[t.columns.index("group")] = "Residual"
    resid[t.columns.index("variance_or_cov")] = 1e-9
    t.rows = [t.rows[0], resid]
    f = next(t for t in bad.tables if t.name == "Model fit")
    f.rows[0][f.columns.index("singular")] = True
    bad.values["diagnostics"] = {"status": "singular", "flags": ["singular fit"], "optimizer": "nloptwrap"}
    by = {x["check"]: x for x in assess_untyped(bad)["items"]}
    assert by["Random-effect variance at the boundary: Residual: (Intercept)"]["status"] == "no_detected_concern"
    assert by["Convergence"]["status"] == "no_detected_concern"
    assert by["Singular fit"]["status"] == "serious_concern"
