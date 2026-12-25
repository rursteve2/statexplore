"""v1.7.1 workstream pre: what the SEM engine does with uncovered items and extreme units (AUD170-001, AUD170-002), in
the application's own R library.

Independent references: tools/oracle170/semcore.py (NumPy / SciPy FIML engine: likelihood per missing pattern, exact
Newton solution) for the estimates, standard errors and log-likelihood; lavaan's parameter table for
coverage.parameter_table; the exactly rescaled fit for the units. Tolerances are the inherited ones of
docs/v1.7.0/PLAN.md (estimates and standard errors 1e-6 absolute, fit statistics 1e-6 relative).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import engine as E
from statexplore.core.importers import import_file
from tests.test_v171_pre_preflight import CFA, INPUTS, ITEMS, STRICT, absent, disjoint, frame, overlap
from tests.v170_rlib import need_sem_r

ROOT = Path(__file__).resolve().parents[1]
FIML = dict(missing="fiml", group="group")
EST_TOL, FIT_REL = 1e-6, 1e-6
pytestmark = pytest.mark.r


@pytest.fixture(scope="module")
def sess(tmp_path_factory):
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.worker import RWorker

    need_sem_r()
    w = RWorker()
    w.start()
    try:
        yield RSession(w, tmp_path_factory.mktemp("pre"))
    finally:
        w.stop()


def fit(sess, tmp_path, df, syntax=CFA, **options):
    path = tmp_path / "input.csv"
    df.to_csv(path, index=False)
    ds = import_file(path)
    res, _ = E.fit(sess, ds, parse(syntax, SemOptions(**{**FIML, **options})))
    return res, res.values["sem"], ds


# ---- the application's parameter table is lavaan's --------------------------------------------------------------------

MODELS = {
    "cfa": (CFA, {}),
    "unit_variance": (CFA, {"scaling": "unit_variance"}),
    "unit_variance_strict": (CFA, {"scaling": "unit_variance", "group_equal": STRICT}),
    "scalar_partial": (CFA, {"group_equal": STRICT[:2], "group_partial": ("A =~ a2", "b2 ~ 1")}),
    "all_equal": (CFA, {"group_equal": STRICT + ("lv.variances", "lv.covariances", "means")}),
    "cross_and_residual": (CFA.replace("a3\n", "a3 + b1\n") + "a2 ~~ b2\n", {"group_equal": STRICT + (
        "residual.covariances",)}),
    "second_order": ("F =~ a1 + a2 + a3\nG =~ b1 + b2 + b3\nH =~ F + G\nF ~~ 0.2*F\n", {}),
    "labels": ("A =~ a1 + c(k, k)*a2 + a3\nB =~ b1 + m*b2 + m*b3\na1 ~~ c(0.4, NA)*a1\n", {}),
    "sem": ("A =~ a1 + a2 + a3\nA ~ b1 + b2\nb3 ~ A + b1\n", {"group_equal": ("loadings", "regressions")}),
    "path": ("a2 ~ a1\na3 ~ a2 + a1\nb1 ~ a1\nb2 ~ a3\n", {"group_equal": ("regressions", "intercepts")}),
    "latent_regression": (CFA + "B ~ A\n", {"group_equal": STRICT[:2]}),
    "single_indicator": ("A =~ a1\nB =~ b1 + b2 + b3\nB ~ A\n", {}),
}


@pytest.mark.parametrize("name", MODELS)
def test_PRE_parameter_table_equals_lavaans(name, sess, tmp_path):
    from statexplore.analysis.sem.coverage import _key, parameter_table

    syntax, opt = MODELS[name]
    _res, c, _ds = fit(sess, tmp_path, frame("missing.csv"), syntax, **opt)
    assert c["state"] == "fitted", _res.messages

    def classes(rows):                                   # free parameters and which of them are one parameter
        by: dict[str, set] = {}
        for i, (key, label) in enumerate(rows):
            by.setdefault(label or f"#{i}", set()).add(key)
        return {frozenset(v) for v in by.values()}

    lav = [((_key(p["op"], p["lhs"], p["rhs"]), p["group"] - 1), p["label"]) for p in c["parameters"]
           if p["group"] and p["free"]]
    own = [((_key(r.op, r.lhs, r.rhs), r.group), r.label) for r in parameter_table(parse(syntax, SemOptions(
        **{**FIML, **opt})), 2) if r.free]
    assert classes(own) == classes(lav)


# ---- estimates against the independent engine -----------------------------------------------------------------------

def _oracle(df, equal=False):
    sys.path.insert(0, str(ROOT / "tools" / "oracle170"))
    try:
        import semcore as sc
    finally:
        sys.path.pop(0)
    fac = {"A": ITEMS[:3], "B": ITEMS[3:]}
    keep = ([f"l_{f}_{i}" for f in fac for i in fac[f]] + [f"{k}_{i}" for i in ITEMS for k in ("nu", "th")]) if equal \
        else []
    m = sc.Model([sc.cfa_group(ITEMS, fac, gtag=".A"),
                  sc.cfa_group(ITEMS, fac, gtag=".B", shared={k: k + ".A" for k in keep}, fix_mean=not equal)])
    r = sc.fit(m, sc.blocks_fiml([df.loc[df.group == g, ITEMS].to_numpy(float) for g in "AB"]))
    assert r["grad_max_abs_per_N"] < 1e-10 and r["neg_hessian_min_eig"] > 0
    se = np.sqrt(np.diag(np.linalg.inv(-r["H"])))
    return dict(zip(m.labels, zip(r["theta"], se))), r["loglik"], m.K


def _compare(c, ref, equal):
    prefix = {"=~": lambda p: f"l_{p['lhs']}_{p['rhs']}",
              "~1": lambda p: f"{'al' if p['lhs'] in 'AB' else 'nu'}_{p['lhs']}",
              "~~": lambda p: (f"th_{p['lhs']}" if p["lhs"] in ITEMS else f"psi_{p['lhs']}" if p["lhs"] == p["rhs"] else
                               "psi_B_A")}
    worst, seen = 0.0, set()
    for p in c["parameters"]:
        if not p["free"]:
            continue
        name = prefix[p["op"]](p)
        lab = f"{name}.{p['group_label']}" if f"{name}.{p['group_label']}" in ref else f"{name}.A"
        seen.add(lab)
        worst = max(worst, abs(p["est"] - ref[lab][0]), abs(p["se"] - ref[lab][1]))
    assert seen == set(ref)
    assert worst <= EST_TOL, worst


def test_PRE_overlap_control_matches_the_independent_fiml(sess, tmp_path):
    df = overlap(frame())
    res, c, _ = fit(sess, tmp_path, df)
    assert res.status.value == "ok" and res.n_used == 1200 and c["sample"]["nobs"] == [600, 600], res.messages
    ref, ll, k = _oracle(df)
    _compare(c, ref, False)
    assert abs(c["fit"]["logl"] / ll - 1) <= FIT_REL and c["fit"]["npar"] == k and c["fit"]["df"] == 16
    assert c["admissibility"]["interpretable"] and "fit_unavailable" not in c


@pytest.mark.parametrize("case", ["absent", "pair", "pair_strict"])
def test_PRE_identified_gap_is_estimated_correctly_and_without_a_test(case, sess, tmp_path):
    from statexplore.analysis.sem import report as RP

    df, equal = (absent if case == "absent" else disjoint)(frame()), case != "pair"
    res, c, ds = fit(sess, tmp_path, df, group_equal=STRICT if equal else ())
    assert c["state"] == "fitted" and res.status.value == "warning" and res.n_used == 1200, res.messages
    ref, ll, k = _oracle(df, equal)
    _compare(c, ref, equal)
    assert abs(c["fit"]["logl"] / ll - 1) <= FIT_REL and c["fit"]["npar"] == k == c["preflight"]["identification"]["npar"]
    assert abs(c["fit"]["aic"] / (-2 * ll + 2 * k) - 1) <= FIT_REL
    ad = c["admissibility"]
    assert ad["interpretable"] and ad["identified"], ad                   # lavaan's own information has full rank
    # no test, no index: lavaan counts moments without data (its df would be too large)
    assert not {"chisq", "df", "pvalue", "cfi", "rmsea", "srmr"} & set(c["fit"])
    assert c["fit_report"]["tests"] == [] and c["fit_report"]["indices"] == {} and c["fit_report"]["judgment"] is None
    text = RP.narrative(res)
    named = "a1 in group B (0 of 600 values observed)" if case == "absent" else "a1 and b1 in group B"
    assert named in text and "No chi-square test and no fit index exist" in text and "χ²(" not in text
    assert "Item coverage in group B: observed values a1 " + ("0" if case == "absent" else "300") + " of 600" in text
    assert any(named in m for m in res.messages)
    table = next(t for t in res.tables if t.name == "Item coverage")
    assert ["B", "a1", 0 if case == "absent" else 300, 600, 0.0 if case == "absent" else 50.0] in table.rows
    assert "# Item coverage in group B: observed values a1" in res.script and '"none"' in res.script


def test_PRE_replay_and_export_carry_the_coverage(sess, tmp_path):
    from statexplore.core.project import Project
    from statexplore.export.sem_export import export_publication
    from statexplore.analysis.sem import state as S
    from statexplore.rbridge.locate import find_rscript, r_libs_env, r_library

    res, c, ds = fit(sess, tmp_path, absent(frame()), group_equal=STRICT)
    script, out = tmp_path / "replay.R", tmp_path / "out.json"
    script.write_text(res.script + "\nwriteLines(jsonlite::toJSON(sx_result$blocks$parameters, digits = I(17), "
                      f"na = 'null'), {json.dumps(out.as_posix())})\n", encoding="utf-8")
    done = subprocess.run([str(find_rscript()), "--vanilla", str(script)], capture_output=True, text=True, timeout=600,
                          env=dict(os.environ, R_LIBS=r_libs_env(str(r_library()))))
    assert done.returncode == 0, done.stderr[-2000:]
    fresh = json.loads(out.read_text(encoding="utf-8"))
    assert [p["est"] for p in c["parameters"]] == fresh["est"] and [p["se"] for p in c["parameters"]] == fresh["se"]
    project = Project(ds)
    slot = S.SemSlot(parse(CFA, SemOptions(**FIML, group_equal=STRICT)), "m")
    project.sem.add(slot)
    project.results.append(res)
    slot.record_fit(res, ds)
    paths = export_publication(project, res.id, tmp_path / "x", formats=("svg",))
    md = next(p for p in paths if p.name == "narrative.md").read_text(encoding="utf-8")
    assert "a1 in group B (0 of 600 values observed)" in md and "observed values a1 0 of 600" in md


# ---- refusals: preflight and fit agree, nothing is run ------------------------------------------------------------------

@pytest.mark.parametrize("case,rid", [
    ("absent", "sem.data.item_not_observed"), ("one", "sem.data.zero_variance"),
    ("large", "sem.data.scale_unsupported"), ("small", "sem.data.scale_unsupported"),
    ("mlr", "sem.data.no_saturated_model"), ("listwise", "sem.data.item_not_observed")])
def test_PRE_refused_fit_agrees_with_the_preflight(case, rid, sess, tmp_path):
    df, opt = frame(), {}
    if case in ("absent", "listwise"):
        df, opt = absent(df), {"missing": "listwise" if case == "listwise" else "fiml"}
    elif case == "one":
        df = absent(df, keep=1)
    elif case == "mlr":
        df, opt = disjoint(df), {"estimator": "MLR"}
    else:
        df["a1"] *= {"large": 1e200, "small": 1e-200}[case]
    res, c, ds = fit(sess, tmp_path, df, **opt)
    assert res.status.value == "invalid" and res.script == "" and c["state"] == "refused" and not res.tables
    assert c["refusal"]["id"] == rid == E.prepare(ds, parse(CFA, SemOptions(**{**FIML, **opt})))[2].blockers()[0].rid
    assert "parameters" not in c and c["preflight"]["item_coverage"]


def test_PRE_sequence_and_nested_comparison_refuse_without_a_saturated_model(sess, tmp_path):
    from statexplore.analysis.sem import invariance as I
    from statexplore.analysis.sem import nested as N

    r1, _c, ds = fit(sess, tmp_path, disjoint(frame()))
    r0, _c = E.fit(sess, ds, parse(CFA, SemOptions(**FIML, group_equal=("loadings",))))
    out, _ = N.compare(sess, ds, r0, r1)
    assert out.values["refusal"]["id"] == "sem.data.no_saturated_model"
    inv = I.run(sess, ds, parse(CFA, SemOptions(**FIML)), I.InvarianceSpec())
    assert inv.values["refusal"]["id"] == "sem.data.no_saturated_model" and inv.script == ""
    assert "a1 and b1 in group B" in inv.messages[0]
    path = tmp_path / "abs.csv"
    absent(frame()).to_csv(path, index=False)
    inv = I.run(sess, import_file(path), parse(CFA, SemOptions(**FIML)), I.InvarianceSpec())
    assert inv.values["refusal"]["id"] == "sem.data.item_not_observed"


# ---- units --------------------------------------------------------------------------------------------------------------

_BASE: dict = {}


@pytest.mark.parametrize("factor", [6e-3, 1e-2, 1e3, 9e3])
@pytest.mark.parametrize("estimator,missing", [("ML", "fiml"), ("MLR", "listwise")])
def test_PRE_units_inside_the_range_keep_estimates_and_standard_errors(factor, estimator, missing, sess, tmp_path):
    """The whole supported range against the fit in ordinary units: chi-square to 1e-6, z statistics to 0.5 %."""
    opt = dict(estimator=estimator, missing=missing)
    if (estimator, missing) not in _BASE:
        _BASE[estimator, missing] = fit(sess, tmp_path, frame("missing.csv"), **opt)[1]
    base = _BASE[estimator, missing]
    df = frame("missing.csv")
    df["a2"] *= factor
    res, c, ds = fit(sess, tmp_path, df, **opt)
    assert c["state"] == "fitted" and c["admissibility"]["interpretable"], res.messages
    assert abs(c["fit"]["chisq"] / base["fit"]["chisq"] - 1) <= FIT_REL
    for p, q in zip(c["parameters"], base["parameters"]):
        if p["free"] and abs(q["z"]) > 0.2:
            assert abs(p["z"] / q["z"] - 1) <= 5e-3, (p["lhs"], p["op"], p["rhs"], p["z"], q["z"])
        k = {"=~": 1, "~1": 1, "~~": 2}[p["op"]] if "a2" in (p["lhs"], p["rhs"]) else 0
        assert p["est"] == pytest.approx(q["est"] * factor ** k, abs=2e-5 * factor ** k)      # units of the data


@pytest.mark.parametrize("factor", [1e-3, 3e4])
@pytest.mark.parametrize("estimator", ["ML", "MLR"])
def test_PRE_inaccurate_standard_errors_are_withheld_not_shown(factor, estimator, sess, tmp_path):
    """v1.7.0 showed these as interpretable: chi-square and estimates are right, standard errors are 2 to 100 % off."""
    base = fit(sess, tmp_path, frame(), missing="listwise", estimator=estimator)[1]
    df = frame()
    df["a2"] *= factor
    res, c, _ = fit(sess, tmp_path, df, missing="listwise", estimator=estimator)
    ad = c["admissibility"]
    assert c["state"] == "fitted" and ad["identified"] is True and ad["standard_errors_usable"] is False
    assert not ad["interpretable"] and res.messages[0].startswith("NOT INTERPRETABLE") and "a2" in res.messages[0]
    assert abs(c["fit"]["chisq"] / base["fit"]["chisq"] - 1) <= FIT_REL
    assert all(p["se"] is None and p["pvalue"] is None for p in c["parameters"] if p["free"])
    for p, q in zip(c["parameters"], base["parameters"]):
        if p["op"] == "=~":
            assert abs(p["std_all"] - q["std_all"]) <= EST_TOL


@pytest.mark.parametrize("factor", [6e-5, 1.8e5])
@pytest.mark.parametrize("items", [["a1"], ["b3"], ITEMS])
def test_PRE_no_exception_at_the_edge_of_the_supported_range(factor, items, sess, tmp_path):
    df = frame()
    df[items] *= factor
    res, c, _ = fit(sess, tmp_path, df)
    assert c["state"] in ("fitted", "failed") and res.status.value in ("warning", "failed")
    if c["state"] == "fitted":
        assert not c["admissibility"]["interpretable"] and "extreme units" in res.messages[0]


def test_PRE_unit_failure_is_not_presented_as_a_property_of_the_model(sess, tmp_path):
    df = frame()
    df["a1"] *= 100
    df["a2"] *= 0.01
    res, c, _ = fit(sess, tmp_path, df)
    assert c["preflight"]["issues"][0]["rid"] == "sem.data.scale_caution"
    if not c["admissibility"]["interpretable"]:
        first = c["admissibility"]["explanations"][0]
        assert first.startswith("The variables have very different or extreme units") and "a2" in first and "a1" in first
        assert first in res.messages[0]


def test_PRE_linear_combination_under_fiml_is_named_and_not_interpretable(sess, tmp_path):
    df = frame()
    df["a3"] = df["a1"] + df["a2"]
    _res, c, _ = fit(sess, tmp_path, df)
    hits = [i for i in c["preflight"]["issues"] if i["rid"] == "sem.data.not_positive_definite"]
    assert [i["facts"]["group"] for i in hits] == ["A", "B"] and not c["admissibility"]["interpretable"]
