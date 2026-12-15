"""v1.6.0 workstream I, I07 (PF124): custom pooled contrasts, joint tests (D1 / D2), multiplicity and margin decisions
on the FROZEN completed datasets of tests/fixtures/v160/PF124_mi_contrasts, against the independent native-R oracle
(oracle.R: plain lm / glm per completed dataset + published formulas; no StatExplore code). Tolerance tier CF
(CONTRACTS.md 0.1, predeclared in the fixture README): |a - o| <= 1e-10 max(1, |o|); log p |a - o| <= 1e-8;
EXACT for ids, df1, refusal ids."""
from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.importers import import_file
from statexplore.core.refusals import Refused
from statexplore.mi import contrasts as C
from statexplore.mi import pooling as P
from statexplore.mi import records
from statexplore.mi import routes as R
from statexplore.mi import sensitivity as S

FX = Path(__file__).parent / "fixtures" / "v160" / "PF124_mi_contrasts"
EXP = {r["key"]: float(r["expected"]) for r in csv.DictReader((FX / "expected.csv").open(encoding="utf-8"))}


def _dataset(tmp):
    p = tmp / "PF124_data.csv"
    p.write_bytes((FX / "PF124_data.csv").read_bytes())
    ds = import_file(p)
    labels = {"grp": {1: "A", 2: "B"}, "arm3": {1: "Control", 2: "Low", 3: "High"}, "ybin": {0: "No", 1: "Yes"}}
    for v in ds.variables:
        if v in labels:
            ds.set_variable_field(v, "measure", "nominal")
            ds.var(v).value_labels = dict(labels[v])
        elif ds.var(v).storage.value == "numeric":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _completed(ds):
    long = pd.read_csv(FX / "PF124_completions.csv")
    out = []
    for i in sorted(long[".imp"].unique()):
        f = long[long[".imp"] == i].drop(columns=[".imp", ".id"]).reset_index(drop=True)
        f.index = ds.raw.index
        out.append(f)
    return out


K1_CONTRASTS = [
    {"id": "C1", "label": "High - Low", "weights": {"arm3=High": 1, "arm3=Low": -1}},
    {"id": "C2", "label": "High vs Control > 0.2", "weights": {"arm3=High": 1}, "null": 0.2, "alternative": "greater"},
    {"id": "C3", "label": "mean of active arms", "weights": {"arm3=Low": 0.5, "arm3=High": 0.5}, "null": 1.5,
     "alternative": "less", "margin": {"type": "noninferiority", "margin": -0.2, "direction": "higher_better",
                                       "alpha": 0.025}},
    {"id": "C4", "label": "x1 slope", "weights": {"x1": 1},
     "margin": {"type": "equivalence", "lower": 0.2, "upper": 0.9, "alpha": 0.05}},
]
K1_JOINT = [{"id": "J1", "method": "D1", "rows": ["C1", "x1"]},
            {"id": "J2", "method": "D2", "rows": ["arm3=Low", "arm3=High"]},
            {"id": "J3", "method": "D1", "rows": ["arm3=Low", "arm3=High"], "null": [0.3, 0.8]}]
K1 = dict(production_key="lm", variables={"dependent": ["y"], "predictors": ["x1", "x2", "grp", "arm3"]})
K2 = dict(production_key="logistic", variables={"dependent": ["ybin"], "predictors": ["x1", "arm3"]},
          options={"event": 1})
K3 = dict(production_key="ancova", variables={"dependent": ["y"], "factors": ["arm3"], "covariates": ["x1"]})
HL = [{"id": "C1", "label": "High - Low", "weights": {"arm3=High": 1, "arm3=Low": -1}}]
LH = [{"id": "J1", "method": "D1", "rows": ["arm3=Low", "arm3=High"]},
      {"id": "J2", "method": "D2", "rows": ["arm3=Low", "arm3=High"]}]


@pytest.fixture(scope="module")
def runs(r_worker, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pf124")
    ds = _dataset(tmp)
    comp = _completed(ds)
    ident = R.SetIdentity(set_id="PF124-fixed", plan_id="fixture", plan_hash="n/a", m_planned=8)
    specs = {
        "K1": R.MIAnalysisSpec(**K1, contrast_specs=K1_CONTRASTS, joint_specs=K1_JOINT, contrast_adjust="holm"),
        "K1b": R.MIAnalysisSpec(**K1, contrast_specs=K1_CONTRASTS, contrast_adjust="bonferroni"),
        "K1plain": R.MIAnalysisSpec(**K1),
        "K2": R.MIAnalysisSpec(**K2, contrast_specs=HL, joint_specs=LH),
        "K3": R.MIAnalysisSpec(**K3, contrast_specs=HL + [{"id": "C9", "weights": {"(Intercept)": 1}}]),
    }
    out = {k: R.run(r_worker, ds, s, comp, ident, workdir=tmp / k) for k, s in specs.items()}
    cc = R.complete_case(r_worker, ds, specs["K1"], workdir=tmp / "cc")
    return ds, comp, specs, out, cc


def _num(x):
    return math.inf if x == "Inf" else -math.inf if x == "-Inf" else float(x)


def _cf(a, o, key):
    a, o = _num(a), float(o)
    if math.isinf(o):
        assert a == o, key
        return
    assert abs(a - o) <= 1e-10 * max(1.0, abs(o)), (key, a, o)


def _con(rec, cid):
    return next(c for c in rec["custom"]["contrasts"] if c["id"] == cid)


def _joint(rec, jid):
    return next(j for j in rec["custom"]["joint_tests"] if j["id"] == jid)


SCAL = ("qbar", "ubar", "b", "t", "se", "df", "fmi", "riv", "lambda", "stat", "ci_low", "ci_high")


@pytest.mark.parametrize("cid", ["C1", "C2", "C3", "C4"])
def test_I07_custom_contrast_lm_matches_native_oracle(runs, cid):
    _ds, _c, _s, out, _cc = runs
    rec = out["K1"]
    assert rec["status"] in ("ok", "warning") and rec["schema"] == R.RESULT_SCHEMA_V11
    c = _con(rec, cid)
    assert c["status"] == "ok"
    for k in SCAL:
        _cf(c[k], EXP[f"K1.{cid}.{k}"], f"{cid}.{k}")
    assert abs(c["log_p"] - EXP[f"K1.{cid}.logp"]) <= 1e-8
    assert abs(c["p_adjusted"] - EXP[f"K1.{cid}.p_holm"]) <= 1e-10 * max(1.0, EXP[f"K1.{cid}.p_holm"])
    assert c["adjustment"] == "holm"


def test_I07_bonferroni_family_matches_p_adjust(runs):
    out = runs[3]
    for cid in ("C1", "C2", "C3", "C4"):
        c = _con(out["K1b"], cid)
        assert abs(c["p_adjusted"] - EXP[f"K1.{cid}.p_bonferroni"]) <= 1e-10, cid
    assert out["K1b"]["custom"]["family_size"] == 4 and out["K1b"]["custom"]["adjust"] == "bonferroni"


def test_I07_margin_decisions_match_oracle(runs):
    rec = runs[3]["K1"]
    ni = _con(rec, "C3")["margin_decision"]
    assert ni["type"] == "noninferiority" and ni["direction"] == "higher_better"
    assert abs(ni["log_p"] - EXP["K1.C3.ni.logp"]) <= 1e-8
    _cf(ni["decision_bound"], EXP["K1.C3.ni.bound"], "ni bound")
    want = math.exp(EXP["K1.C3.ni.logp"]) < 0.025
    assert ni["noninferior"] is want
    eq = _con(rec, "C4")["margin_decision"]
    assert abs(eq["log_p_lower"] - EXP["K1.C4.eq.logp_lower"]) <= 1e-8
    assert abs(eq["log_p_upper"] - EXP["K1.C4.eq.logp_upper"]) <= 1e-8
    _cf(eq["ci_low"], EXP["K1.C4.eq.ci_low"], "eq low")
    _cf(eq["ci_high"], EXP["K1.C4.eq.ci_high"], "eq high")
    assert eq["equivalent"] is (max(EXP["K1.C4.eq.logp_lower"], EXP["K1.C4.eq.logp_upper"]) < math.log(0.05))


@pytest.mark.parametrize("jid", ["J1", "J2", "J3"])
def test_I07_custom_joint_tests_D1_D2_match_oracle(runs, jid):
    j = _joint(runs[3]["K1"], jid)
    assert j["status"] == "ok" and j["method"] == ("D2" if jid == "J2" else "D1")
    for k in ("F", "df1", "df2", "riv"):
        _cf(j[k], EXP[f"K1.{jid}.{k}"], f"{jid}.{k}")
    assert abs(j["log_p"] - EXP[f"K1.{jid}.logp"]) <= 1e-8


def test_I07_logistic_contrast_odds_ratio_and_joint(runs):
    rec = runs[3]["K2"]
    c = _con(rec, "C1")
    for k in SCAL:
        _cf(c[k], EXP[f"K2.C1.{k}"], k)
    assert c["ratio"]["name"] == "odds_ratio"
    assert c["ratio"]["estimate"] == pytest.approx(math.exp(EXP["K2.C1.qbar"]), rel=1e-12)
    assert c["ratio"]["ci_low"] == pytest.approx(math.exp(EXP["K2.C1.ci_low"]), rel=1e-9)
    assert rec["df_com"] == "Inf"
    for jid in ("J1", "J2"):
        j = _joint(rec, jid)
        for k in ("F", "df1", "df2"):
            _cf(j[k], EXP[f"K2.{jid}.{k}"], f"K2.{jid}.{k}")
        assert abs(j["log_p"] - EXP[f"K2.{jid}.logp"]) <= 1e-8


def test_I07_ancova_contrast_and_intercept_refused(runs):
    rec = runs[3]["K3"]
    c = _con(rec, "C1")
    for k in ("qbar", "t", "df", "fmi"):
        _cf(c[k], EXP[f"K3.C1.{k}"], k)
    bad = _con(rec, "C9")
    assert bad["status"] == "refused" and bad["capability_id"] == "i07.contrast.unknown_term"
    assert bad["unknown_terms"] == ["(Intercept)"]
    assert rec["custom"]["family_size"] == 1        # a refused contrast is not part of the multiplicity family


def test_I07_term_identities_state_coding_and_reference(runs):
    rec = runs[3]["K1"]
    ids = {e["display"]: e for e in rec["custom"]["term_identities"]}
    assert ids["arm3=High"]["factors"][0]["reference"] == "Control"
    assert ids["arm3=High"]["coding"].startswith("treatment")
    assert ids["grp=B"]["factors"][0]["reference"] == "A"
    assert ids["x1"]["coding"].startswith("numeric")
    # weights are stored on the stable R ids AND shown in display form
    c = _con(rec, "C1")
    assert set(c["weights_display"]) == {"arm3=High", "arm3=Low"}
    assert set(c["weights"]) == {ids["arm3=High"]["id"], ids["arm3=Low"]["id"]}
    assert rec["custom"]["basis"] == [t["term_r"] for t in rec["terms"]]


def test_I07_record_schema_seal_display_and_plain_record_unchanged(runs):
    out = runs[3]
    sealed = records.seal(out["K1"])
    assert records.verify(sealed)["schema"] == R.RESULT_SCHEMA_V11
    disp = records.display(sealed)
    for key in ("term_identities", "custom_contrasts", "margin_decisions", "custom_joint_tests"):
        assert disp.get(key) and disp[key]["rows"], key
    assert len(disp["custom_contrasts"]["rows"]) == 4 and "holm" in disp["custom_contrasts"]["columns"][10]
    # no false p = 0 and no bare 0 on the surface
    for row in disp["custom_contrasts"]["rows"]:
        assert row[9] not in ("0", "0.000", "p = 0")
    # a spec without custom contrasts serializes exactly as in v1.5.1 (no new key) and keeps schema 1.0
    plain = out["K1plain"]
    assert plain["schema"] == R.RESULT_SCHEMA and "custom" not in plain and "custom" not in plain["spec"]
    assert set(R.MIAnalysisSpec(**K1).to_dict()) == {"production_key", "variables", "options", "contrasts",
                                                     "joint_tests", "prediction_grid", "level"}


def test_I07_v151_reader_refuses_new_schema():
    """The v1.5.1 reader accepted only 1.0; a 1.1 record must be 'preserved, not interpreted' there. Emulated with the
    v1.5.1 READABLE tuple (the inherited reader code is unchanged apart from the tuple)."""
    rec = {"schema": R.RESULT_SCHEMA_V11, "status": "ok"}
    assert R.RESULT_SCHEMA_V11 not in (R.RESULT_SCHEMA,)
    sealed = records.seal(rec)
    old = records.READABLE
    try:
        records.READABLE = (R.RESULT_SCHEMA,)
        with pytest.raises(records.RecordError, match="preserved, not interpreted"):
            records.verify(sealed)
    finally:
        records.READABLE = old


def test_I07_complete_case_custom_contrasts_numpy_oracle(runs):
    ds, _comp, _specs, _out, cc = runs
    assert cc["schema"] == R.RESULT_SCHEMA_V11
    d = pd.read_csv(FX / "PF124_data.csv").dropna(subset=["y", "x1", "x2", "grp", "arm3"])
    X = np.column_stack([np.ones(len(d)), d.x1, d.x2, (d.grp == 2).astype(float), (d.arm3 == 2).astype(float),
                         (d.arm3 == 3).astype(float)])
    y = d.y.to_numpy()
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ b
    dfr = len(y) - X.shape[1]
    V = (res @ res / dfr) * np.linalg.inv(X.T @ X)
    L = np.array([0, 0, 0, 0, -1, 1.0])
    c = next(x for x in cc["custom_contrasts"] if x["id"] == "C1")
    assert c["estimate"] == pytest.approx(L @ b, rel=1e-9, abs=1e-12)
    assert c["se"] == pytest.approx(math.sqrt(L @ V @ L), rel=1e-9)
    assert c["df"] == dfr and cc["sample"]["analysed"] == len(y)


def test_I07_sensitivity_compares_custom_contrasts_and_locks_spec(runs):
    out = runs[3]
    cmp_ = S.compare_plans(out["K1"], out["K1"])
    terms = {r["term"] for r in cmp_["terms"]}
    assert "contrast: High - Low" in terms
    diff = S.specification_differences(out["K1"], out["K1b"])
    assert any("custom contrasts" in x for x in diff)
    cc = S.with_complete_case(out["K1"], runs[4])
    row = next(r for r in cc["rows"] if r["term"] == "contrast: High - Low")
    assert row["cc_estimate"] is not None and row["mi_estimate"] == _con(out["K1"], "C1")["qbar"]
    r_ = S._row(0.0, out["K1"], "contrast:C2")
    assert r_["status"] == "ok" and r_["estimate"] == _con(out["K1"], "C2")["qbar"]


# ---------------------------------------------------------------------------------------------- refusal controls

def _refusal(r_worker, tmp, **kw):
    ds = _dataset(tmp)
    return R.run(r_worker, ds, R.MIAnalysisSpec(**K1, **kw), _completed(ds), R.SetIdentity(set_id="x"), workdir=tmp)


@pytest.mark.parametrize("kw, rid", [
    (dict(contrast_specs=HL, contrast_adjust="tukey"), "i07.contrast.invalid_adjustment"),
    (dict(contrast_specs=[{**HL[0], "level": 0.9}]), "i07.contrast.invalid_adjustment"),
    (dict(contrast_specs=[{"id": "Z", "weights": {"arm3=High": 0}}]), "i07.contrast.invalid_spec"),
    (dict(contrast_specs=[{"id": "Z", "weights": {"x1": float("nan")}}]), "i07.contrast.invalid_spec"),
    (dict(contrast_specs=[{**HL[0], "alternative": "different"}]), "i07.contrast.invalid_spec"),
    (dict(contrast_specs=HL + HL), "i07.contrast.invalid_spec"),
    (dict(contrast_specs=[{**HL[0], "margin": {"type": "noninferiority", "margin": 0.0, "direction": "higher_better"}}]),
     "i07.contrast.invalid_spec"),
    (dict(contrast_specs=[{**HL[0], "margin": {"type": "equivalence", "lower": 1, "upper": -1}}]),
     "i07.contrast.invalid_spec"),
    (dict(joint_specs=[{"id": "J", "rows": ["x1"], "alternative": "greater"}]), "i07.joint.invalid"),
    (dict(joint_specs=[{"id": "J", "rows": ["x1"], "method": "D3"}]), "i07.joint.invalid"),
    (dict(joint_specs=[{"id": "J", "rows": ["x1", "x2"], "null": [0]}]), "i07.joint.invalid"),
])
def test_I07_refusals_before_any_fit(r_worker, tmp_path, kw, rid):
    rec = _refusal(r_worker, tmp_path, **kw)
    assert rec["status"] == "refused" and rec["capability_id"] == rid and rec["reason"] == rid
    assert rec["schema"] == R.RESULT_SCHEMA_V11 and "Supported alternative" in rec["message"]
    assert "per_imputation" not in rec           # nothing was fitted


def test_I07_rank_deficient_and_unknown_rows_refused_in_record(runs, r_worker, tmp_path):
    rec = _refusal(r_worker, tmp_path, contrast_specs=HL,
                   joint_specs=[{"id": "JR", "rows": ["arm3=Low", "arm3=High", "C1"]},
                                {"id": "JU", "rows": ["nope"]}])
    assert rec["status"] in ("ok", "warning")
    jr = _joint(rec, "JR")
    assert jr["status"] == "refused" and jr["capability_id"] == "i07.joint.rank_deficient"
    assert _joint(rec, "JU")["capability_id"] == "i07.joint.invalid"


def test_I07_basis_change_refused(runs, r_worker, tmp_path):
    basis = runs[3]["K1"]["custom"]["basis"]
    rec = _refusal(r_worker, tmp_path, contrast_specs=[{**HL[0], "basis": basis[:-1]}])
    c = _con(rec, "C1")
    assert c["status"] == "refused" and c["capability_id"] == "i07.contrast.basis"
    rec = _refusal(r_worker, tmp_path, contrast_specs=[{**HL[0], "basis": basis}])
    assert _con(rec, "C1")["status"] == "ok"


def test_I07_route_without_coefficient_vector_refused(r_worker, tmp_path):
    ds = _dataset(tmp_path)
    spec = R.MIAnalysisSpec("t_independent", {"dependent": ["y"], "group": ["grp"]},
                            contrast_specs=[{"id": "C", "weights": {"difference": 1}}])
    rec = R.run(r_worker, ds, spec, _completed(ds), R.SetIdentity(set_id="x"), workdir=tmp_path)
    assert rec["custom"]["status"] == "refused" and rec["custom"]["capability_id"] == "i07.contrast.route"
    assert records.display(records.seal(rec))["custom_contrasts"]["rows"][0][1] == "refused"


# ---------------------------------------------------------------------------------------------- pure algebra controls

def _vp(seed=7, m=6, k=3, dfc=40.0):
    rng = np.random.default_rng(seed)
    Q = rng.normal(size=(m, k))
    U = []
    for _ in range(m):
        A = rng.normal(size=(k, k))
        U.append(A @ A.T / 10 + np.eye(k) * 0.05)
    return P.pool_vector(Q.tolist(), [u.tolist() for u in U], dfc, ["a", "b", "c"])


def test_I07_adjust_log_p_equals_p_adjust_semantics():
    lps = [math.log(0.01), math.log(0.04), None, math.log(0.03)]
    holm = C.adjust_log_p(lps, "holm")
    assert [None if x is None else round(math.exp(x), 12) for x in holm] == [0.03, 0.06, None, 0.06]
    bon = C.adjust_log_p(lps, "bonferroni")
    assert [None if x is None else round(math.exp(x), 12) for x in bon] == [0.03, 0.12, None, 0.09]
    # deep tail: no underflow to p = 0 (log scale kept)
    deep = C.adjust_log_p([-900.0, -1.0], "holm")
    assert deep[0] == pytest.approx(-900.0 + math.log(2)) and math.exp(deep[0]) == 0.0


def test_I07_one_sided_bound_and_pooled_variance_identity():
    vp = _vp()
    L = np.array([1.0, -1.0, 0.5])
    out = C.compute("lm", vp, ["a", "b", "c"], ["a", "b", "c"],
                    [{"id": "G", "label": "G", "weights": {"a": 1, "b": -1, "c": 0.5}, "null": 0.1,
                      "alternative": "greater"}], [], "none", 0.9)
    c = out["contrasts"][0]
    # T_L = L' T L exactly (Rubin's total variance of the combination)
    assert c["t"] == pytest.approx(float(L @ vp.T @ L), rel=1e-12)
    crit = P.t_quantile(0.9, c["df"])
    assert c["ci_high"] == "Inf" and c["ci_low"] == pytest.approx(c["qbar"] - crit * c["se"], rel=1e-14)
    assert c["level"] == 0.9 and c["p_adjusted"] == c["p"]


def test_I07_D2_refused_for_quasi_routes():
    vp = _vp()
    out = C.compute("glm_quasipoisson", vp, ["a", "b", "c"], ["a", "b", "c"], [],
                    [{"id": "J", "label": "J", "method": "D2", "rows": ["a", "b"], "null": None}], "holm", 0.95)
    assert out["joint_tests"][0]["capability_id"] == "i07.joint.d2_quasi"


def test_I07_normalize_rejects_unknown_adjustment_and_declares_every_id():
    with pytest.raises(Refused) as e:
        C.normalize([], [], "tukey", 0.95)
    assert e.value.rid == "i07.contrast.invalid_adjustment"
    from statexplore.core.refusals import lookup
    for rid in ("i07.contrast.invalid_adjustment", "i07.contrast.invalid_spec", "i07.contrast.unknown_term",
                "i07.contrast.basis", "i07.contrast.route", "i07.joint.invalid", "i07.joint.rank_deficient",
                "i07.joint.d2_quasi"):
        d = lookup(rid)
        assert d.reason and d.alternative
