"""v1.7.0 workstream meas (group D, tracker D02-D04): multigroup CFA, continuous and ordered invariance sequences,
partial invariance, nested tests, latent-means gate and structural equality across groups.

References (independent of lavaan / semTools / statexplore):
  * tests/fixtures/v170/oracle/b02_continuous.json (mg_configural / metric / scalar / strict), b07_nested.json (LR and
    SB2001 differences), d04_group_structural.json (beta per group, LR and Wald tests), d03_ordinal_shift.json
    (per-group sample thresholds of both ordinal files, the a2 / B shift);
  * tests/fixtures/v170/oracle_meas/d02_partial.json (partial releases; tools/meas170/case_d02_partial.py on the frozen
    oracle engine tools/oracle170/semcore.py).
Ordinal multigroup invariance tests have no independent reference: "R-replay verified only" + structural checks
(which thresholds / intercepts differ), never a pass from one p value.
Tolerances (PLAN.md, predeclared): estimates and SEs 1e-6 absolute, fit statistics 1e-6 relative, WLSMV thresholds vs
the DWLS / marginal reference 1e-5, recomputation of lavaan's own difference tests 1e-8 relative.
The ML / MLR steps pass the PLAN predeclared lavaan options explicitly (information = observed, h1.information =
structured, observed.information = hessian; MLR test = yuan.bentler.mplus), so SEs are compared with se_observed.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from statexplore.analysis.sem import SemOptions, SemRefused, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import invariance as I
from statexplore.analysis.sem import multigroup as MG
from statexplore.analysis.sem import refusals as RF
from statexplore.core.importers import import_file
from tests.v170_rlib import have_sem_r, need_sem_r, sem_library  # noqa: E402,F401  (freeze fix: shared R guard)

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
ORC = ROOT / "tests" / "fixtures" / "v170" / "oracle"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
ITEMS = ("a1", "a2", "a3", "b1", "b2", "b3")
SEQ4 = ("configural", "metric", "scalar", "strict")
HAVE_R = sem_library() is not None             # freeze fix: the app's own R libraries (tests/v170_rlib.py)


def _j(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


B02, B07, D03, D04 = (_j(ORC / n) for n in ("b02_continuous.json", "b07_nested.json", "d03_ordinal_shift.json",
                                             "d04_group_structural.json"))
PART = _j(ROOT / "tests/fixtures/v170/oracle_meas/d02_partial.json")


def _rel(a: float, b: float) -> float:
    return abs(a - b) / max(1.0, abs(b))


def _ord(path: Path):
    from statexplore.core.variables import Measure

    ds = import_file(path)
    for n in ITEMS:
        ds.set_variable_field(n, "measure", Measure.ORDINAL)
    return ds


def _mut(tmp: Path, name: str, src: str, edit) -> Path:
    """Copy-only mutation (the reference input is never changed)."""
    p = tmp / f"mut_{name}.csv"
    edit(pd.read_csv(INPUTS / src)).to_csv(p, index=False)
    return p


ORD_MODEL = parse(CFA, SemOptions(group="group", estimator="WLSMV", ordered=ITEMS))


# ---- refusals and planning (no R) -----------------------------------------------------------------------------------

def _refused(base, spec, rid):
    with pytest.raises(SemRefused) as e:
        I.plan(base, spec)
    assert e.value.rid == rid, e.value
    return e.value


def test_INV_declared_refusal_ids():
    for rid in ("sem.invariance.needs_groups", "sem.invariance.base_constrained",
                "sem.invariance.not_measurement_model", "sem.invariance.mixed_indicators",
                "sem.invariance.bad_sequence", "sem.invariance.bad_release",
                "sem.invariance.structural_needs_metric", "sem.invariance.latent_means_not_comparable"):
        d = RF.lookup(rid)
        assert d.reason and d.alternative


def test_INV_unsupported_inputs_are_refused_before_r():
    g = SemOptions(group="group")
    sp = I.InvarianceSpec(steps=SEQ4)
    _refused(parse(CFA), sp, "sem.invariance.needs_groups")
    _refused(parse(CFA, SemOptions(group="group", group_equal=("loadings",))), sp, "sem.invariance.base_constrained")
    _refused(parse("A =~ a1 + l2*a2 + a3\nB =~ b1 + b2 + b3\n", g), sp, "sem.invariance.base_constrained")
    _refused(parse(CFA + "B ~ A\n", g), sp, "sem.invariance.not_measurement_model")
    _refused(parse(CFA + "G =~ A + B\n", g), sp, "sem.invariance.not_measurement_model")
    _refused(parse(CFA, g), I.InvarianceSpec(steps=("metric", "scalar")), "sem.invariance.bad_sequence")
    _refused(parse(CFA, g), I.InvarianceSpec(steps=("configural", "scalar", "metric")), "sem.invariance.bad_sequence")
    _refused(parse(CFA, g), I.InvarianceSpec(steps=("configural", "thresholds")), "sem.invariance.bad_sequence")
    _refused(parse(CFA, g), I.InvarianceSpec(steps=("configural",)), "sem.invariance.bad_sequence")
    _refused(ORD_MODEL, I.InvarianceSpec(steps=("configural", "metric")), "sem.invariance.bad_sequence")
    e = _refused(ORD_MODEL, I.InvarianceSpec(steps=("configural", "thresholds", "loadings", "intercepts",
                                                    "residuals")), "sem.invariance.bad_sequence")
    assert "theta" in e.detail
    _refused(ORD_MODEL, I.InvarianceSpec(steps=("configural", "thresholds"), id_cat="millsap"),
             "sem.invariance.bad_sequence")
    mixed = parse(CFA, SemOptions(group="group", estimator="WLSMV", ordered=("a1", "a2", "a3")))
    _refused(mixed, I.InvarianceSpec(steps=("configural", "thresholds")), "sem.invariance.mixed_indicators")


def test_INV_partial_release_rules():
    g = parse(CFA, SemOptions(group="group"))
    sp = lambda *r, steps=("configural", "metric", "scalar"): I.InvarianceSpec(steps=steps, releases=r)  # noqa
    e = _refused(g, sp("A =~ a1"), "sem.invariance.bad_release")                 # marker loading
    assert "marker" in e.detail
    _refused(g, sp("A =~ zz"), "sem.invariance.bad_release")                     # not in the model
    _refused(g, sp("A =~ b1"), "sem.invariance.bad_release")                     # no such loading
    _refused(g, sp("a1 ~ 1", steps=("configural", "metric")), "sem.invariance.bad_release")   # no effect
    _refused(g, sp("a1 | t1"), "sem.invariance.bad_release")                     # threshold of a continuous item
    _refused(g, sp("a1 ~ 1", "a2 ~ 1", "a3 ~ 1"), "sem.invariance.bad_release")  # no intercept anchor left
    uv = parse(CFA, SemOptions(group="group", scaling="unit_variance"))
    _refused(uv, sp("A =~ a1", "A =~ a2", "A =~ a3"), "sem.invariance.bad_release")   # no loading anchor
    _refused(g, sp("A =~ a2", "A =~ a2"), "sem.invariance.bad_release")
    pl = I.plan(g, sp("A =~ a2", "a3 ~ 1"))
    assert [s["releases"] for s in pl.steps] == [[], ["A =~ a2"], ["A =~ a2", "a3 ~ 1"]]
    assert pl.steps[2]["model"].options.group_partial == ("A =~ a2", "a3 ~ 1")
    assert pl.steps[2]["model"].options.group_equal == ("loadings", "intercepts")
    o = I.plan(ORD_MODEL, I.InvarianceSpec(steps=("configural", "thresholds"), releases=("a2 | t2",)))
    assert o.releases[0].type == "thresholds" and o.steps[1]["releases"] == ["a2 | t2"]


def test_INV_spec_identity_is_stable_and_complete():
    a = I.InvarianceSpec(steps=SEQ4, releases=("A =~ a2",))
    b = I.InvarianceSpec.from_dict(json.loads(json.dumps(a.to_dict())))
    assert a == b and a.spec_hash() == b.spec_hash()
    assert a.spec_hash() != I.InvarianceSpec(steps=SEQ4).spec_hash()
    assert I.InvarianceSpec(parameterization="theta").spec_hash() != I.InvarianceSpec().spec_hash()


def _step(name, ge, rel=(), rows="r1", df=10.0, chisq=20.0, est="ML", conv=True, groups=("A", "B"), c=1.0):
    return {"name": name, "group_equal": list(ge), "releases": list(rel), "converged": conv, "rows_sha256": rows,
            "sample_mismatch": False, "group_order": list(groups),
            "lavaan_options": {"estimator": est, "test": "standard"},
            "fit": {"df": df, "chisq": chisq, "chisq.scaling.factor": c}}


def test_INV_comparison_compatibility_checks_fail_closed():
    b = type("B", (), {"model": parse(CFA, SemOptions(group="group")), "group_labels": ["A", "B"],
                       "names": type("N", (), {"from_r": {}})()})()
    pl = type("P", (), {"family": "measurement"})()
    raw = {"chisq_diff": 3.0, "df_diff": 4.0, "pvalue": 0.5}
    u = _step("configural", ())
    ok = I._compare(u, _step("metric", ("loadings",), df=14.0, chisq=23.0), raw, b, pl)
    assert ok["available"] and ok["recomputed"]["agree"]
    for r, why in ((_step("metric", ("loadings",), rows="r2", df=14.0), "same analysed rows"),
                   (_step("metric", ("loadings",), est="MLR", df=14.0), "same estimator"),
                   (_step("metric", ("loadings",), groups=("B", "A"), df=14.0), "same groups"),
                   (_step("metric", ("loadings",), df=8.0), "degrees of freedom")):
        out = I._compare(u, r, raw, b, pl)
        assert out["available"] is False and why in out["reason"], out
    eq = I._compare(u, _step("thresholds", ("thresholds",), df=10.0), raw, b, pl)
    assert eq["available"] is False and eq["equivalent"] is True
    nc = I._compare(u, _step("metric", ("loadings",), conv=False, df=14.0), raw, b, pl)
    assert nc["available"] is False and "converge" in nc["reason"]
    wide = I._compare(_step("metric", ("loadings",)), _step("configural", (), df=14.0), raw, b, pl)
    assert wide["available"] is False and "nested" in wide["reason"]


# ---- R fixtures -----------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def sess(tmp_path_factory):
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    if find_rscript() is None or not HAVE_R:
        pytest.skip("R or the v1.7.0 SEM packages not found in the application's R libraries")
    w = RWorker()
    w.start()
    try:
        yield RSession(w, tmp_path_factory.mktemp("sem_inv"))
    finally:
        w.stop()


_CACHE: dict[str, object] = {}


def _cached(key, fn):
    if key not in _CACHE:
        _CACHE[key] = fn()
    return _CACHE[key]


@pytest.fixture(scope="module")
def ml_seq(sess):
    ds = import_file(INPUTS / "continuous.csv")
    return ds, _cached("ml", lambda: I.run(sess, ds, parse(CFA, SemOptions(group="group")),
                                           I.InvarianceSpec(steps=SEQ4)))


@pytest.fixture(scope="module")
def mlr_seq(sess):
    ds = import_file(INPUTS / "continuous.csv")
    return _cached("mlr", lambda: I.run(sess, ds, parse(CFA, SemOptions(group="group", estimator="MLR")),
                                        I.InvarianceSpec(steps=SEQ4)))


def _steps(res) -> dict[str, dict]:
    return {s["name"]: s for s in res.values[I.KIND]["steps"]}


def _parse_cell(txt: str) -> tuple[str, str, str]:
    for op in ("=~", "~~", "~1", "~"):
        if f" {op}" in txt:
            lhs, rhs = txt.split(f" {op}")
            return lhs.strip(), op, rhs.strip()
    raise ValueError(txt)


# v170/fix2 (review F-6): the former DEV-170-D02 allowance (three cells below 1.3e-6) is removed: every cell must
# meet the PLAN tolerance 1e-6 (the history xfail it served is gone).


def _match(params: list[dict], oracle_params: list[dict], se_key: str = "se_observed") -> tuple[int, list]:
    """Compare every oracle cell (est and se, 1e-6 absolute); returns (cells compared, mismatches)."""
    idx = {}
    for p in params:
        idx[(p["group_label"], p["lhs"], p["op"], p["rhs"])] = p
        if p["op"] == "~~":
            idx[(p["group_label"], p["rhs"], p["op"], p["lhs"])] = p
    n, bad = 0, []
    for op_ in oracle_params:
        for cell in op_["cells"]:
            lhs, op, rhs = _parse_cell(cell["lavaan"])
            p = idx[(cell["group"], lhs, op, rhs)]
            for what, a, b in (("est", p["est"], op_["est"]), ("se", p["se"], op_[se_key])):
                if not abs(a - b) <= 1e-6:
                    bad.append((cell["group"], cell["lavaan"], what, a - b))
            n += 1
    return n, bad


# ---- D02: continuous ML sequence vs oracle --------------------------------------------------------------------------

@pytest.mark.r
def test_D02_ml_sequence_fit_vs_oracle(ml_seq):
    ds, res = ml_seq
    c = res.values[I.KIND]
    assert res.status.value == "ok", res.messages
    assert c["schema"] == I.INVARIANCE_SCHEMA and c["state"] == "fitted" and c["indicator_kind"] == "continuous"
    assert c["reference_group"] == "A" and c["groups"] == ["A", "B"]
    st = _steps(res)
    for name, df, npar in (("configural", 16, 38), ("metric", 20, 34), ("scalar", 24, 30), ("strict", 30, 24)):
        o = B02["mg_" + name]
        f = st[name]["fit"]
        assert f["df"] == df == o["df"] and f["npar"] == npar == o["npar"], name
        assert _rel(f["chisq"], o["chisq"]) <= 1e-6 and _rel(f["logl"], o["loglik"]) <= 1e-6, name
        assert st[name]["converged"] and st[name]["post_check"] and not st[name]["sample_mismatch"]
        assert st[name]["nobs"] == [600, 600] and st[name]["rows_sha256"] == c["sample"]["case_rows_sha256"]
        assert st[name]["lavaan_options"]["information"] == ["observed", "observed"]


@pytest.mark.r
def test_D02_ml_step_estimates_intercepts_residuals_latent_means_vs_oracle(ml_seq):
    _ds, res = ml_seq
    st = _steps(res)
    out = {name: _match(st[name]["parameters"], B02["mg_" + name]["parameters"]) for name in SEQ4}
    assert {k: v[0] for k, v in out.items()} == {"configural": 38, "metric": 38, "scalar": 40, "strict": 40}
    assert {k: v[1] for k, v in out.items()} == {k: [] for k in SEQ4}


@pytest.mark.r
def test_D02_constraints_are_recorded_per_step(ml_seq):
    _ds, res = ml_seq
    st = _steps(res)
    assert st["configural"]["equal_across_groups"] == []
    assert sorted(st["metric"]["equal_across_groups"]) == ["A =~ a2", "A =~ a3", "B =~ b2", "B =~ b3"]
    assert {f"{i} ~ 1" for i in ITEMS} <= set(st["scalar"]["equal_across_groups"])
    assert {f"{i} ~~ {i}" for i in ITEMS} <= set(st["strict"]["equal_across_groups"])
    for name, ge in zip(SEQ4, ((), ("loadings",), ("loadings", "intercepts"), ("loadings", "intercepts",
                                                                                "residuals"))):
        assert tuple(st[name]["group_equal"]) == ge
        assert st[name]["model"]["options"].get("group_equal", []) == list(ge)
        assert st[name]["model_hash"] == parse(CFA, SemOptions(group="group", group_equal=ge)).model_hash()
    lm = [p for p in st["scalar"]["parameters"] if p["op"] == "~1" and p["lhs"] in ("A", "B")]
    assert {(p["group_label"], bool(p["free"])) for p in lm} == {("A", False), ("B", True)}
    assert "group.equal" in res.script and "information = \"observed\"" in res.script


@pytest.mark.r
def test_D02_ml_lr_differences_vs_b07(ml_seq):
    _ds, res = ml_seq
    cmp = {(k["restricted"], k["unrestricted"]): k for k in res.values[I.KIND]["comparisons"]}
    for (r, u), key, d in ((("metric", "configural"), "metric_vs_configural", 4),
                           (("scalar", "metric"), "scalar_vs_metric", 4),
                           (("strict", "scalar"), "strict_vs_scalar", 6)):
        k, o = cmp[(r, u)], B07["comparisons"][key]
        assert k["available"] and k["method"] == "standard" and k["family"] == "measurement"
        assert k["df_diff"] == d == o["df"]
        assert _rel(k["chisq_diff"], o["lr_chisq"]) <= 1e-6 and abs(k["pvalue"] - o["lr_pvalue"]) <= 1e-6
        assert k["recomputed"]["agree"] and all(x["ok"] for x in k["checks"])


@pytest.mark.r
def test_D02_partial_releases_vs_independent_reference(sess):
    ds = import_file(INPUTS / "continuous.csv")
    res = _cached("partial", lambda: I.run(sess, ds, parse(CFA, SemOptions(group="group")),
                                           I.InvarianceSpec(steps=("configural", "metric", "scalar"),
                                                            releases=("A =~ a2", "a3 ~ 1"))))
    c = res.values[I.KIND]
    assert res.status.value == "ok", res.messages
    assert c["spec"]["releases"] == ["A =~ a2", "a3 ~ 1"] and c["spec_hash"] == I.InvarianceSpec(
        steps=("configural", "metric", "scalar"), releases=("A =~ a2", "a3 ~ 1")).spec_hash()
    st = _steps(res)
    for name, key in (("metric", "metric_partial"), ("scalar", "scalar_partial")):
        o = PART[key]
        f = st[name]["fit"]
        assert f["df"] == o["df"] and _rel(f["chisq"], o["chisq"]) <= 1e-6 and _rel(f["logl"], o["loglik"]) <= 1e-6
        n, bad = _match(st[name]["parameters"], o["parameters"])
        assert n >= 38 and not bad, (name, bad)
        assert "A =~ a2" not in st[name]["equal_across_groups"] and "A =~ a3" in st[name]["equal_across_groups"]
        assert st[name]["model"]["options"]["group_partial"] == st[name]["releases"]
    assert st["scalar"]["releases"] == ["A =~ a2", "a3 ~ 1"]
    assert "a3 ~ 1" not in st["scalar"]["equal_across_groups"] and "a1 ~ 1" in st["scalar"]["equal_across_groups"]
    cmp = {k["restricted"]: k for k in c["comparisons"]}
    for name, key in (("metric", "lr_metric_partial"), ("scalar", "lr_scalar_partial")):
        assert cmp[name]["df_diff"] == PART[key]["df"] and _rel(cmp[name]["chisq_diff"], PART[key]["chisq_diff"]) \
            <= 1e-6
    lm = c["latent_means"]                         # A keeps only one full anchor (a1): not compared
    assert lm["available"] is False and "fewer than two anchor items" in lm["reason"] and "A (a1)" in lm["reason"]
    assert lm["refusal"]["id"] == "sem.invariance.latent_means_not_comparable"


@pytest.mark.r
def test_D02_latent_means_after_scalar_vs_oracle(ml_seq):
    _ds, res = ml_seq
    lm = res.values[I.KIND]["latent_means"]
    assert lm["available"] and lm["step"] == "scalar" and set(lm["anchors"]["A"]) == {"a1", "a2", "a3"}
    o = {p["label"]: p for p in B02["mg_scalar"]["parameters"]}
    rows = {r["factor"]: r for r in lm["rows"]}
    assert set(rows) == {"A", "B"} and all(r["group"] == "B" and r["reference_group"] == "A" for r in rows.values())
    for f in ("A", "B"):
        assert abs(rows[f]["est"] - o[f"al_{f}.g2"]["est"]) <= 1e-6
        assert abs(rows[f]["se"] - o[f"al_{f}.g2"]["se_observed"]) <= 1e-6
    assert "does not decide" in lm["note"]
    assert any(t.name == "Latent mean differences" and len(t.rows) == 2 for t in res.tables)


@pytest.mark.r
def test_D02_latent_means_refused_without_scalar_step(sess):
    ds = import_file(INPUTS / "continuous.csv")
    res = I.run(sess, ds, parse(CFA, SemOptions(group="group")), I.InvarianceSpec(steps=("configural", "metric")))
    lm = res.values[I.KIND]["latent_means"]
    assert lm["available"] is False and "no fitted step constrains the intercepts" in lm["reason"]
    tab = next(t for t in res.tables if t.name == "Latent mean differences")
    assert tab.rows[0][0].startswith("not compared")


@pytest.mark.r
def test_D02_mlr_sb2001_is_lavaans_formula_and_never_a_robust_difference(mlr_seq):
    res = mlr_seq
    st = _steps(res)
    for k in res.values[I.KIND]["comparisons"]:
        assert k["available"] and k["method"] == "satorra.bentler.2001" == k["lavaan_method"]
        assert k["recomputed"]["agree"], k["recomputed"]
        naive = st[k["restricted"]]["fit"]["chisq.scaled"] - st[k["unrestricted"]]["fit"]["chisq.scaled"]
        assert abs(naive - k["chisq_diff"]) > 1e-3                     # the naive difference is not what is shown
        assert "not used" in k["naive_robust_difference"]
    for name in SEQ4:                                                    # ML point estimates unchanged by MLR
        assert _rel(st[name]["fit"]["chisq"], B02["mg_" + name]["chisq"]) <= 1e-6
        assert st[name]["lavaan_options"]["test"][-1] == "yuan.bentler.mplus"


@pytest.mark.r
def test_D02_mlr_robust_se_vs_oracle_observed_bread(mlr_seq):
    st = _steps(mlr_seq)
    for name in SEQ4:
        n, bad = _match(st[name]["parameters"], B02["mg_" + name]["parameters"],
                        se_key="se_robust_huber_white_observed_bread")
        assert n >= 38 and bad == [], (name, bad)


@pytest.mark.r
@pytest.mark.xfail(strict=True, reason="DEV-170-D01 / DEV-170-03 (history): the predeclared oracle variant is not "
                                       "lavaan's yuan.bentler.mplus statistic; compared with the corrected variant "
                                       "lavaan_yb_mplus in test_D02_mlr_scaled_difference_vs_corrected_oracle_variant")
def test_D02_mlr_scaled_difference_vs_oracle_predeclared_variant(mlr_seq):
    cmp = {k["restricted"]: k for k in mlr_seq.values[I.KIND]["comparisons"]}
    for r, key in (("metric", "metric_vs_configural"), ("scalar", "scalar_vs_metric"),
                   ("strict", "strict_vs_scalar")):
        o = B07["comparisons"][key]["sb2001"]["h1_structured_A1_observed"]
        assert _rel(cmp[r]["chisq_diff"], o["T_scaled_diff"]) <= 1e-6, (r, cmp[r]["chisq_diff"], o)



@pytest.mark.r
def test_D02_mlr_scaled_difference_vs_corrected_oracle_variant(mlr_seq):
    """v170/cfa successor test (DEV-170-03): D's MLR SB2001 differences vs the corrected oracle variant
    lavaan_yb_mplus at the predeclared fit-statistic tolerance (1e-6 relative)."""
    cmp = {k["restricted"]: k for k in mlr_seq.values[I.KIND]["comparisons"]}
    for r, key in (("metric", "metric_vs_configural"), ("scalar", "scalar_vs_metric"),
                   ("strict", "strict_vs_scalar")):
        o = B07["comparisons"][key]["sb2001"]["lavaan_yb_mplus"]
        assert _rel(cmp[r]["chisq_diff"], o["T_scaled_diff"]) <= 1e-6, (r, cmp[r]["chisq_diff"], o)

def _replay(res, tmp_path) -> dict:
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    out = tmp_path / "out.json"
    script = tmp_path / "replay.R"
    script.write_text(res.script + "\nwriteLines(jsonlite::toJSON(lapply(sx_steps, function(s) s$fit), digits = "
                      f"I(17), auto_unbox = TRUE, na = 'null'), {json.dumps(out.as_posix())})\n", encoding="utf-8")
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    done = subprocess.run([str(find_rscript()), "--vanilla", str(script)], env=env, capture_output=True, text=True,
                          timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.mark.r
def test_D02_recorded_script_replays_exactly(ml_seq, tmp_path):
    _ds, res = ml_seq
    fresh = _replay(res, tmp_path)
    for name, s in _steps(res).items():
        assert fresh[name]["chisq"] == s["fit"]["chisq"] and fresh[name]["logl"] == s["fit"]["logl"], name


@pytest.mark.r
def test_D03_ordered_sequence_replays_exactly_in_fresh_r(sess, tmp_path):
    """The basis of "R-replay verified" for the ordinal invariance tests: the recorded script (data load + measEq
    syntax generation + fits) rerun in a fresh Rscript --vanilla gives bit-identical step statistics."""
    res = _ord_run(sess, INPUTS / "ordinal_shift.csv")
    fresh = _replay(res, tmp_path)
    for name, s in _steps(res).items():
        for k in ("chisq", "chisq.scaled", "df", "npar"):
            assert fresh[name][k] == s["fit"][k], (name, k)


@pytest.mark.r
def test_D02_staleness_and_engine_layout(ml_seq, tmp_path):
    ds, res = ml_seq
    base = parse(CFA, SemOptions(group="group"))
    assert I.result_current(res, base, ds)
    assert not I.result_current(res, parse(CFA + "a1 ~~ a2\n", SemOptions(group="group")), ds)
    ds2 = import_file(_mut(tmp_path, "one_value", "continuous.csv", lambda d: d.assign(a1=d.a1.where(d.id != 1,
                                                                                                   0.5))))
    assert not I.result_current(res, base, ds2)
    # one fit per step, no stray engine fit; the engine's data preparation is reused verbatim
    assert res.script.count("lavaan::sem(") == 4 and "sx_fit <- tryCatch" not in res.script
    b, view, pre = E.prepare(ds, base)
    full = E.build_body(E.Ctx(b, pre))
    assert full[:full.index("\nsx_model <- ")].split("\n")[-1] in res.script


@pytest.mark.r
def test_D02_multigroup_overview_and_per_group_tables(sess):
    res, _ = E.fit(sess, import_file(INPUTS / "continuous.csv"),
                   parse(CFA, SemOptions(group="group", group_equal=("loadings", "intercepts"),
                                         group_partial=("a3 ~ 1",))))
    s = MG.summary(res.values["sem"])
    assert s["reference_group"] == "A" and s["groups"] == ["A", "B"]
    eq = {e["parameter"] for e in s["equal_across_groups"]}
    assert {"A =~ a2", "a1 ~ 1"} <= eq and "a3 ~ 1" not in eq and "a3 ~ 1" in s["free_per_group"]
    assert s["latent_means_estimated_in"] == ["B"] and s["group_partial"] == ["a3 ~ 1"]
    assert [g["analysis_n"] for g in s["per_group_sample"]] == [600, 600]
    names = [t.name for t in res.tables]
    assert "Multigroup overview" in names and "Per-group estimates" in names
    pg = next(t for t in res.tables if t.name == "Per-group estimates")
    row = next(r for r in pg.rows if r[0] == "A =~ a2")
    assert abs(row[1] - row[3]) <= 1e-12 and row[-1] == "equal (constrained)"
    assert next(r for r in pg.rows if r[0] == "a3 ~ 1")[-1] == "free per group"
    single, _ = E.fit(sess, import_file(INPUTS / "continuous.csv"), parse(CFA))
    assert MG.summary(single.values["sem"]) is None


# ---- D03: ordered items --------------------------------------------------------------------------------------------

ORD_SEQ = ("configural", "thresholds", "loadings", "intercepts")


def _ord_run(sess, path, releases=(), steps=ORD_SEQ, key=None):
    return _cached(key or f"ord:{path}:{releases}:{steps}", lambda: I.run(
        sess, _ord(path), ORD_MODEL, I.InvarianceSpec(steps=steps, releases=releases)))


def _thr(step) -> dict:
    return {(p["lhs"], p["group_label"]): [q["est"] for q in sorted(
        [x for x in step["parameters"] if x["op"] == "|" and x["lhs"] == p["lhs"] and
         x["group_label"] == p["group_label"]], key=lambda x: int(x["rhs"][1:]))]
            for p in step["parameters"] if p["op"] == "|"}


def _nu(step) -> dict:
    return {(p["lhs"], p["group_label"]): p for p in step["parameters"] if p["op"] == "~1" and p["lhs"] in ITEMS}


@pytest.mark.r
def test_D03_configural_thresholds_vs_oracle_both_files(sess):
    for fname, key in (("ordinal.csv", "ordinal"), ("ordinal_shift.csv", "ordinal_shift")):
        res = _ord_run(sess, INPUTS / fname)
        c = res.values[I.KIND]
        assert c["state"] == "fitted" and c["indicator_kind"] == "ordered", res.messages
        assert c["categories"] == {n: 5 for n in ITEMS}
        th = _thr(_steps(res)["configural"])
        for g in ("A", "B"):
            for it in ITEMS:
                ref = D03["per_group"][key][g][it]["tau"]
                assert max(abs(a - b) for a, b in zip(th[(it, g)], ref)) <= 1e-5, (fname, g, it)
                assert th[(it, g)] == sorted(th[(it, g)])                    # threshold order


@pytest.mark.r
def test_D03_only_a2_in_group_B_changes_between_files(sess):
    t0 = _thr(_steps(_ord_run(sess, INPUTS / "ordinal.csv"))["configural"])
    t1 = _thr(_steps(_ord_run(sess, INPUTS / "ordinal_shift.csv"))["configural"])
    for k in t0:
        d = [b - a for a, b in zip(t0[k], t1[k])]
        if k == ("a2", "B"):
            assert max(abs(x - y) for x, y in zip(d, D03["a2_group_B_threshold_shift"])) <= 1e-5
            assert all(x < -0.7 for x in d)
        else:
            assert max(abs(x) for x in d) <= 1e-10, k


@pytest.mark.r
def test_D03_wu_estabrook_identification_is_documented_and_applied(sess):
    res = _ord_run(sess, INPUTS / "ordinal_shift.csv")
    c = res.values[I.KIND]
    assert any("Wu & Estabrook 2016" in n and "parameterization = delta" in n and "ID.fac = std.lv" in n and
               "ID.cat = Wu.Estabrook.2016" in n for n in c["identification"])
    st = _steps(res)
    assert "semTools::measEq.syntax(" in res.script and 'ID.cat = "Wu.Estabrook.2016"' in res.script
    assert "a2 | c(NA, NA)*t1 + c(a2.thr1, a2.thr1)*t1" in st["thresholds"]["syntax"]   # user names in the record
    assert "v0" not in st["thresholds"]["syntax"]
    for name, nu_free_B, scale_free_B in (("configural", False, False), ("thresholds", True, True),
                                          ("loadings", True, True), ("intercepts", False, True)):
        ps = st[name]["parameters"]
        nu = _nu(st[name])
        sc = {(p["lhs"], p["group_label"]): p for p in ps if p["op"] == "~*~"}
        assert all(not nu[(i, "A")]["free"] and nu[(i, "A")]["est"] == 0 for i in ITEMS), name
        assert all(bool(nu[(i, "B")]["free"]) == nu_free_B for i in ITEMS), name
        assert all(not sc[(i, "A")]["free"] and sc[(i, "A")]["est"] == 1 for i in ITEMS), name
        assert all(bool(sc[(i, "B")]["free"]) == scale_free_B for i in ITEMS), name
        lv = {(p["lhs"], p["group_label"]): p for p in ps if p["op"] == "~~" and p["lhs"] == p["rhs"] and
              p["lhs"] in ("A", "B")}
        assert all(not lv[(f, "A")]["free"] and lv[(f, "A")]["est"] == 1 for f in ("A", "B"))   # std.lv reference
    assert "inseparable" not in st["thresholds"]                                  # five categories: separable
    assert c["lrt_method"] == "satorra.2000" and all(k["method"] == "satorra.2000" for k in c["comparisons"])


@pytest.mark.r
def test_D03_shift_appears_in_a2_intercept_of_group_B_not_in_other_items(sess):
    """Under Wu & Estabrook identification a uniform shift of a2's latent response in B is absorbed by a2's group-B
    intercept once thresholds are equal. Structural check (no p value): the change in that intercept between the two
    files lies within the range of the independently computed threshold shifts; every other item's intercept is
    unchanged (identical data)."""
    n0 = _nu(_steps(_ord_run(sess, INPUTS / "ordinal.csv"))["thresholds"])
    n1 = _nu(_steps(_ord_run(sess, INPUTS / "ordinal_shift.csv"))["thresholds"])
    shifts = [-x for x in D03["a2_group_B_threshold_shift"]]
    d = n1[("a2", "B")]["est"] - n0[("a2", "B")]["est"]
    assert min(shifts) <= d <= max(shifts), (d, shifts)
    others = {i: abs(n1[(i, "B")]["est"] - n0[(i, "B")]["est"]) for i in ITEMS if i != "a2"}
    assert max(others.values()) < 0.05 * d, others
    big = max(ITEMS, key=lambda i: abs(n1[(i, "B")]["est"]))
    assert big == "a2"


@pytest.mark.r
def test_D03_partial_release_of_a2_intercept_is_auditable(sess):
    res = _ord_run(sess, INPUTS / "ordinal_shift.csv", releases=("a2 ~ 1",))
    c = res.values[I.KIND]
    st = _steps(res)
    assert c["spec"]["releases"] == ["a2 ~ 1"] and st["intercepts"]["releases"] == ["a2 ~ 1"]
    assert st["thresholds"]["releases"] == [] and st["loadings"]["releases"] == []
    nu = _nu(st["intercepts"])
    assert nu[("a2", "B")]["free"] and all(not nu[(i, "B")]["free"] for i in ITEMS if i != "a2")
    full = _nu(_steps(_ord_run(sess, INPUTS / "ordinal_shift.csv"))["thresholds"])
    assert abs(nu[("a2", "B")]["est"] - full[("a2", "B")]["est"]) < 0.1        # same shift estimate, re-located
    full_run = _ord_run(sess, INPUTS / "ordinal_shift.csv")
    d_full = next(k for k in full_run.values[I.KIND]["comparisons"] if k["restricted"] == "intercepts")
    d_part = next(k for k in c["comparisons"] if k["restricted"] == "intercepts")
    assert d_part["df_diff"] == d_full["df_diff"] - 1                          # one constraint fewer
    lm = c["latent_means"]
    assert lm["available"] and lm["anchors"]["A"] == ["a1", "a3"]


@pytest.mark.r
def test_D03_binary_and_three_category_items_are_not_tested_like_continuous(sess, tmp_path):
    binp = _mut(tmp_path, "bin", "ordinal_shift.csv", lambda d: d.assign(**{n: (d[n] >= 3).astype(int) + 1
                                                                             for n in ITEMS}))
    res = I.run(sess, _ord(binp), ORD_MODEL, I.InvarianceSpec(steps=ORD_SEQ))
    c = res.values[I.KIND]
    assert c["categories"] == {n: 2 for n in ITEMS}
    st = _steps(res)
    assert "thresholds + loadings inseparable" in st["thresholds"]["inseparable"][0]
    assert "cannot be tested separately" in st["intercepts"]["inseparable"][0]
    cmp = {k["restricted"]: k for k in c["comparisons"]}
    assert cmp["thresholds"]["available"] is False and cmp["thresholds"]["equivalent"] is True
    assert cmp["loadings"]["available"] is True
    assert cmp["intercepts"]["available"] is False and "nested" in cmp["intercepts"]["reason"]
    lm = c["latent_means"]                      # review P2-1: no latent means from a non-nested step
    assert lm["available"] is False and "not a testable restriction" in lm["reason"]
    assert "cannot be tested separately" in lm["reason"]
    three = _mut(tmp_path, "three", "ordinal_shift.csv",
                 lambda d: d.assign(**{n: d[n].map({1: 1, 2: 1, 3: 2, 4: 3, 5: 3}) for n in ITEMS}))
    r3 = I.run(sess, _ord(three), ORD_MODEL, I.InvarianceSpec(steps=("configural", "thresholds", "loadings")))
    c3 = r3.values[I.KIND]
    assert "three-category" in _steps(r3)["thresholds"]["inseparable"][0]
    assert c3["comparisons"][0]["equivalent"] is True and c3["comparisons"][1]["available"] is True
    poly = _steps(_ord_run(sess, INPUTS / "ordinal_shift.csv"))
    assert "inseparable" not in poly["thresholds"]                                # five categories: a real test
    assert next(k for k in _ord_run(sess, INPUTS / "ordinal_shift.csv").values[I.KIND]["comparisons"]
                if k["restricted"] == "thresholds")["df_diff"] == 12


@pytest.mark.r
def test_D03_negative_control_relabelled_group(sess, tmp_path):
    """Copy-only mutation: swap the group labels. The changed item follows the data (now in the reference group A),
    so a2's group-B intercept change reverses sign; labels never decide where the shift is reported."""
    p = _mut(tmp_path, "relab", "ordinal_shift.csv", lambda d: d.assign(group=d.group.map({"A": "B", "B": "A"})))
    res = I.run(sess, _ord(p), ORD_MODEL, I.InvarianceSpec(steps=("configural", "thresholds")))
    st = _steps(res)
    th = _thr(st["configural"])
    ref = D03["per_group"]["ordinal_shift"]
    assert max(abs(a - b) for a, b in zip(th[("a2", "A")], ref["B"]["a2"]["tau"])) <= 1e-5
    n_relab = _nu(st["thresholds"])[("a2", "B")]["est"]
    n_orig = _nu(_steps(_ord_run(sess, INPUTS / "ordinal_shift.csv"))["thresholds"])[("a2", "B")]["est"]
    assert n_orig > 0.5 and n_relab < -0.5


@pytest.mark.r
def test_D03_negative_control_reversed_category_order_without_mapping(sess, tmp_path):
    """Copy-only mutation: a2 reverse-coded in group B without declaring the mapping. The fitted configural loading
    turns negative in B and the unit-weight reliability of A in B is withheld (item direction)."""
    p = _mut(tmp_path, "rev", "ordinal_shift.csv", lambda d: d.assign(a2=d.a2.where(d.group != "B", 6 - d.a2)))
    res, _ = E.fit(sess, _ord(p), ORD_MODEL)
    c = res.values["sem"]
    std = {p["group_label"]: p["std_all"] for p in c["parameters"] if p["op"] == "=~" and p["rhs"] == "a2"}
    assert std["A"] > 0.5 and std["B"] < -0.5
    q = c["blocks"]["measurement_quality"]
    assert q["groups"][1]["factors"]["A"]["omega"]["computed"] is False
    assert q["groups"][0]["factors"]["A"]["omega"]["computed"] is True
    inv = I.run(sess, _ord(p), ORD_MODEL, I.InvarianceSpec(steps=("configural", "thresholds", "loadings")))
    lo = next(k for k in inv.values[I.KIND]["comparisons"] if k["restricted"] == "loadings")
    orig = next(k for k in _ord_run(sess, INPUTS / "ordinal_shift.csv").values[I.KIND]["comparisons"]
                if k["restricted"] == "loadings")
    assert lo["chisq_diff"] > 10 * orig["chisq_diff"]                 # the sign flip shows in the loading test


@pytest.mark.r
def test_D03_negative_control_single_remaining_category_is_refused(sess, tmp_path):
    for name, edit in (("one_all", lambda d: d.assign(a2=3)),
                       ("one_B", lambda d: d.assign(a2=d.a2.where(d.group != "B", 3)))):
        p = _mut(tmp_path, name, "ordinal_shift.csv", edit)
        res = I.run(sess, _ord(p), ORD_MODEL, I.InvarianceSpec(steps=("configural", "thresholds")))
        assert res.status.value == "invalid" and res.script == ""                    # nothing fitted
        assert res.values[I.KIND]["refusal"]["id"] in ("sem.data.zero_variance", "sem.data.empty_category")


@pytest.mark.r
def test_D03_reference_inputs_unchanged():
    sums = dict(line.split("  ")[::-1] for line in (INPUTS / "SHA256SUMS").read_text().splitlines())
    import hashlib

    for n in ("ordinal.csv", "ordinal_shift.csv", "continuous.csv"):
        assert hashlib.sha256((INPUTS / n).read_bytes()).hexdigest() == sums[n]


# ---- D04: structural equality and the latent-means guard ------------------------------------------------------------

D04_MODEL = parse("X =~ x1 + x2 + x3\nY =~ y1 + y2 + y3\nY ~ X\n", SemOptions(group="group",
                                                                            group_equal=("loadings",)))


@pytest.fixture(scope="module")
def d04(sess):
    ds = import_file(ROOT / "tests/fixtures/v170/inputs_oracle/d04_groups.csv")
    return _cached("d04", lambda: I.run(sess, ds, D04_MODEL, I.InvarianceSpec(family="structural",
                                                                            steps=I.STRUCTURAL_STEPS)))


@pytest.mark.r
def test_D04_structural_path_equality_vs_oracle(d04):
    c = d04.values[I.KIND]
    assert d04.status.value == "ok", d04.messages
    assert c["family"] == "structural" and c["indicator_kind"] == "structural"
    st = _steps(d04)
    for name, key in (("measurement", "beta_free"), ("structural", "beta_equal")):
        o = D04[key]
        assert st[name]["fit"]["df"] == o["df"] and _rel(st[name]["fit"]["chisq"], o["chisq"]) <= 1e-6
        n, bad = _match(st[name]["parameters"], o["parameters"])
        assert n == 38 and not bad, (name, bad)
    assert "Y ~ X" in st["structural"]["equal_across_groups"] and "Y ~ X" not in st["measurement"][
        "equal_across_groups"]
    k = c["comparisons"][0]
    assert k["family"] == "structural" and k["constraints_added"] == ["regressions"]
    assert k["df_diff"] == 1 and _rel(k["chisq_diff"], D04["lr_beta_equal"]["chisq_diff"]) <= 1e-6
    w = c["structural_tests"][0]
    assert w["path"] == "Y ~ X" and w["df"] == 1
    assert _rel(w["stat"], D04["wald_beta_equal_observed"]["wald_chisq"]) <= 1e-6
    beta = {p["group_label"]: p["est"] for p in st["measurement"]["parameters"] if p["op"] == "~"}
    assert abs(beta["A"] - D04["wald_beta_equal_observed"]["beta_A"]) <= 1e-6
    assert abs(beta["B"] - D04["wald_beta_equal_observed"]["beta_B"]) <= 1e-6
    assert next(t for t in d04.tables if t.name == "Nested comparisons").rows[0][1] == "structural"


@pytest.mark.r
def test_D04_latent_means_guard(d04):
    lm = d04.values[I.KIND]["latent_means"]
    assert lm["available"] is False and lm["refusal"]["id"] == "sem.invariance.latent_means_not_comparable"
    assert "intercepts" in lm["reason"]
    assert not any(t.name == "Latent mean differences" and t.columns[0] == "factor" for t in d04.tables)


def test_D04_structural_family_refusals():
    m = parse("X =~ x1 + x2 + x3\nY =~ y1 + y2 + y3\nY ~ X\n", SemOptions(group="group"))
    _refused(m, I.InvarianceSpec(family="structural", steps=I.STRUCTURAL_STEPS),
             "sem.invariance.structural_needs_metric")
    _refused(D04_MODEL, I.InvarianceSpec(family="structural", steps=("measurement",)), "sem.invariance.bad_sequence")
    _refused(parse(CFA, SemOptions(group="group", group_equal=("loadings",))),
             I.InvarianceSpec(family="structural", steps=I.STRUCTURAL_STEPS), "sem.invariance.bad_sequence")
    pl = I.plan(D04_MODEL, I.InvarianceSpec(family="structural", steps=I.STRUCTURAL_STEPS))
    assert [s["group_equal"] for s in pl.steps] == [("loadings",), ("loadings", "regressions")]


# ---- recorded deviation DEV-170-D02: lavaan's default optimizer precision ------------------------------------------

@pytest.mark.r
# DEV-170-D02 resolved by DEV-170-01 (v170/cfa merge successor edit): the strict xfail was removed because the
# app-wide BFGS / reltol 1e-14 pin brings these estimates within the unchanged 1e-6 tolerance.
def test_D02_D04_partial_and_structural_estimates_vs_oracle_1e6(sess, d04):
    ds = import_file(INPUTS / "continuous.csv")
    res = _cached("partial", lambda: I.run(sess, ds, parse(CFA, SemOptions(group="group")),
                                           I.InvarianceSpec(steps=("configural", "metric", "scalar"),
                                                            releases=("A =~ a2", "a3 ~ 1"))))
    st, sd = _steps(res), _steps(d04)
    bad = (_match(st["metric"]["parameters"], PART["metric_partial"]["parameters"])[1] +
           _match(st["scalar"]["parameters"], PART["scalar_partial"]["parameters"])[1] +
           _match(sd["measurement"]["parameters"], D04["beta_free"]["parameters"])[1] +
           _match(sd["structural"]["parameters"], D04["beta_equal"]["parameters"])[1])
    assert bad == [], bad


@pytest.mark.r
def test_D02_stale_invariance_result_is_not_exported_as_current(ml_seq, tmp_path):
    from statexplore.analysis.sem import state as S
    from statexplore.core.project import Project
    from statexplore.export.bundle import ExportError
    from statexplore.export.exporters import export

    ds, res = ml_seq
    proj = Project(ds)
    proj.add_result(res, {})
    with pytest.raises(ExportError, match=r"sem\.state\.stale"):          # no slot holds the base model
        export(proj, [res.id], tmp_path / "noslot", {"xlsx"})
    slot = proj.sem.add(S.SemSlot(parse(CFA, SemOptions(group="group"))))
    assert export(proj, [res.id], tmp_path / "ok", {"xlsx"})
    slot.edit_syntax(CFA + "a1 ~~ b1\n")
    with pytest.raises(ExportError, match=r"sem\.state\.stale"):
        export(proj, [res.id], tmp_path / "stale", {"xlsx"})


def test_D02_partial_reference_provenance_matches_committed_generator():
    import hashlib

    prov = PART["provenance"]
    files = {"case_d02_partial.py": ROOT / "tools/meas170/case_d02_partial.py"}
    files.update({n: ROOT / "tools/oracle170" / n for n in ("common.py", "semcore.py", "ordcore.py", "case_b02.py")})
    eff = dict(prov["script_sha256"])                 # v170/fix2: append-only re-pin revisions (review H-2)
    for rev in prov.get("script_sha256_revisions", []):
        for n, ch in rev["script_sha256"].items():
            assert eff[n] == ch["previous"], n
            eff[n] = ch["current"]
    for name, path in files.items():
        assert eff[name] == hashlib.sha256(path.read_bytes()).hexdigest(), name
    assert prov["inputs"]["continuous"]["sha256"] == hashlib.sha256((INPUTS / "continuous.csv").read_bytes()
                                                                     ).hexdigest()
    assert "NOT imported" in prov["independence"]


@pytest.mark.r
def test_D04_endogenous_factor_intercept_is_never_a_latent_mean(sess):
    """Review P1-1: with equal intercepts, Y ~ 1 of the regressed factor Y is a regression intercept; only the
    exogenous X gets a latent mean difference, in marker units, and the note does not cite a test that was not run."""
    ds = import_file(ROOT / "tests/fixtures/v170/inputs_oracle/d04_groups.csv")
    m = parse("X =~ x1 + x2 + x3\nY =~ y1 + y2 + y3\nY ~ X\n",
              SemOptions(group="group", group_equal=("loadings", "intercepts")))
    res = I.run(sess, ds, m, I.InvarianceSpec(family="structural", steps=I.STRUCTURAL_STEPS))
    lm = res.values[I.KIND]["latent_means"]
    assert lm["available"] and [r["factor"] for r in lm["rows"]] == ["X"]
    assert lm["not_reported"][0]["factor"] == "Y" and "regression intercept" in lm["not_reported"][0]["reason"]
    assert "marker item" in lm["units"] and "not tested in this analysis" in lm["note"]
    assert "scalar test" not in lm["note"]
    tab = next(t for t in res.tables if t.name == "Latent mean differences")
    assert [r[0] for r in tab.rows] == ["X"]
    fit, _ = E.fit(sess, ds, m)
    s = MG.summary(fit.values["sem"])
    assert s["endogenous_factors"] == ["Y"] and s["latent_means_estimated_in"] == ["B"]
    assert s["factor_intercepts_estimated_in"] == ["B"]
    pg = next(t for t in fit.tables if t.name == "Per-group estimates")
    assert any(r[0] == "Y ~ 1 (regression intercept)" for r in pg.rows)
    assert not any(r[0] == "Y ~ 1" for r in pg.rows)
    ov = next(t for t in fit.tables if t.name == "Multigroup overview")
    assert any(r[0].startswith("regression intercepts of regressed factors (Y)") for r in ov.rows)
    assert "parameter listing, not a comparison" in ov.notes


def test_D04_all_factors_endogenous_gives_no_latent_means():
    base = parse("X =~ x1 + x2 + x3\nY =~ y1 + y2 + y3\nY ~ X\nX ~ z\n", SemOptions(group="group"))
    pl = type("P", (), {"kind": "continuous", "releases": []})()
    lm = I.latent_means({"base_model": base.to_dict(), "steps": [], "groups": ["A", "B"]}, pl)
    assert lm["available"] is False and "regression intercepts" in lm["reason"]
