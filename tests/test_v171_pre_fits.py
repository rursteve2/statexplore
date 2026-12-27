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


@pytest.mark.parametrize("unit", [1.0, 700.0, 1e-3, 1e6])
def test_PRE_overlap_control_matches_the_independent_fiml(unit, sess, tmp_path):
    """Not one complete row; also with the marker a1 in other units (the reference stays in the original units)."""
    df = overlap(frame())
    res, c, _ = fit(sess, tmp_path, df.assign(a1=df["a1"] * unit))
    assert res.n_used == 1200 and c["sample"]["nobs"] == [600, 600], res.messages
    assert unit != 1 or res.status.value == "ok"
    ref, ll, k = _oracle(df)
    for p in c["parameters"]:
        u = _unit(p, {"a1": unit}, {"A": "a1", "B": "b1"})
        p.update(est=p["est"] / u, se=p["se"] / u if p["se"] is not None else None)
    _compare(c, ref, False)
    ll -= 1000 * np.log(unit)                             # 1,000 observed values of a1: density in the new units
    assert abs(c["fit"]["logl"] / ll - 1) <= FIT_REL and c["fit"]["npar"] == k and c["fit"]["df"] == 16
    assert c["fit"]["cfi"] is not None and c["admissibility"]["interpretable"] and "fit_unavailable" not in c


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


# ---- numerical method (PRE_NUMERICS_PROTOCOL.md): the same solution in any units -----------------------------------------
# A committed subset of the qualification grid; limits of the protocol: estimates 1e-3 SE, standard errors 1e-4 relative,
# chi-squares 1e-6 relative. The reference is the fit in the original units, transformed exactly.

_BASE: dict = {}
MEASURES = ("chisq", "chisq.scaled", "baseline.chisq", "baseline.chisq.scaled", "cfi", "tli", "rmsea", "srmr")


def _base(sess, tmp_path, name, syntax, opt):
    key = (name, syntax, tuple(sorted(opt.items())))
    if key not in _BASE:
        _BASE[key] = fit(sess, tmp_path, frame(name), syntax, **opt)[1]
    return _BASE[key]


def _unit(p, k, marker):
    u = lambda n: k.get(marker.get(n, n), 1.0)  # noqa: E731
    return {"=~": lambda: u(p["rhs"]) / u(p["lhs"]), "~": lambda: u(p["lhs"]) / u(p["rhs"]),
            "~~": lambda: u(p["lhs"]) * u(p["rhs"]), "~1": lambda: u(p["lhs"])}[p["op"]]()


def _same_solution(c, base, k, marker=None, shift=None):
    marker = {"A": "a1", "B": "b1"} if marker is None else marker
    assert c["state"] == "fitted" and c["admissibility"]["interpretable"], c["admissibility"]["explanations"]
    for p, q in zip(c["parameters"], base["parameters"]):
        if p["op"] == ":=" or not q["free"]:
            continue
        u, name = _unit(p, k, marker), (p["lhs"], p["op"], p["rhs"], p["group"])
        est = p["est"] - ((shift or {}).get(p["lhs"], 0.0) if p["op"] == "~1" else 0.0)
        assert abs(est / u - q["est"]) <= 1e-3 * q["se"], name
        assert abs(p["se"] / u / q["se"] - 1) <= 1e-4, (name, p["se"] / u, q["se"])
    m, n = c["blocks"]["fit_full"]["measures"], base["blocks"]["fit_full"]["measures"]
    assert m["df"] == n["df"] and m["npar"] == n["npar"]
    for key in MEASURES:
        assert (m.get(key) is None) == (n.get(key) is None), key
        if n.get(key) is not None:
            assert abs(m[key] - n[key]) <= 1e-6 * max(1.0, abs(n[key])), (key, m[key], n[key])


ROUTES = {"ML": ("continuous.csv", {"missing": "listwise"}), "FIML": ("missing.csv", {}),
          "MLR FIML": ("missing.csv", {"estimator": "MLR"}),
          "MLR strict": ("missing.csv", {"estimator": "MLR", "group_equal": STRICT}),
          "std.lv": ("continuous.csv", {"missing": "listwise", "scaling": "unit_variance"})}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("units", [{"a1": 300.0}, {"a1": 700.0}, {"b1": 4000.0}, {"b1": 8000.0}, {"a1": 1e-3},
                                   {"a2": 5e4}, {"a1": 1e5, "a2": 1e-3}, dict.fromkeys(ITEMS, 1e6)],
                         ids=lambda u: "+".join(f"{k}x{v:g}" for k, v in u.items()) if len(u) < 3 else "all")
def test_PRE_solution_does_not_depend_on_units(route, units, sess, tmp_path):
    """Review F1 / F2: v1.7.0 returned chi-square 458.52 instead of 21.45 for a1 x 700 and called it interpretable."""
    name, opt = ROUTES[route]
    base = _base(sess, tmp_path, name, CFA, opt)
    df = frame(name)
    for k, v in units.items():
        df[k] *= v
    res, c, _ds = fit(sess, tmp_path, df, **opt)
    _same_solution(c, base, units, {} if route == "std.lv" else None)
    assert not [m for m in res.messages if "identified" in m or "positive definite" in m]


@pytest.mark.parametrize("route", ["ML", "MLR FIML"])
def test_PRE_solution_does_not_depend_on_the_mean(route, sess, tmp_path):
    name, opt = ROUTES[route]
    df = frame(name)
    df["a2"] += 5e5
    ref = df.assign(a2=df["a2"] - 5e5)                    # the shifted column as stored
    path = tmp_path / "ref.csv"
    ref.to_csv(path, index=False)
    base = E.fit(sess, import_file(path), parse(CFA, SemOptions(**{**FIML, **opt})))[0].values["sem"]
    _same_solution(fit(sess, tmp_path, df, **opt)[1], base, {}, shift={"a2": 5e5})


BOUNDS = {"active": "l3 > 0.95", "inactive": "l3 > 0.3", "active_with_equality": "l3 > 0.95\nl2 == l3",
          "order": "l3 > l2", "product": "l2*l3 > 0.9", "curved_equality": "l2*l3 == 0.6"}


@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("case", BOUNDS)
def test_PRE_constrained_models_in_any_units(case, estimator, sess, tmp_path):
    """Inequalities and nonlinear equalities use nlminb. On an active bound the gradient is not zero by definition: the check
    accepts the solution, and the bound itself makes it not interpretable (NUM R3-1)."""
    text = "A =~ a1 + l2*a2 + l3*a3\nB =~ b1 + b2 + b3\n" + BOUNDS[case] + "\n"
    opt, got = {"missing": "listwise", "group": None, "estimator": estimator}, []
    for a, b in ((1.0, 1.0), (700.0, 1e-3)):
        df = frame()
        df[ITEMS[:3]] *= a
        df[ITEMS[3:]] *= b
        res, c, _ = fit(sess, tmp_path, df, text, **opt)
        assert c["state"] == "fitted" and c["convergence"]["converged"], res.messages
        assert c["lavaan_options"]["optim.method"] == "nlminb"
        ad = c["admissibility"]
        check = next(x for x in ad["checks"] if x["check"] == "solution at the maximum")
        assert check["ok"] is True, check
        assert ad["interpretable"] is (case in ("inactive", "curved_equality")), ad["explanations"]
        assert "not the solution of the model" not in " ".join(ad["explanations"])
        got.append([c["fit"]["chisq"], c["fit"]["cfi"]] + [p["est"] for p in c["parameters"] if p["op"] == "=~" and p["lhs"] == "A"])
    assert got[1] == pytest.approx(got[0], rel=1e-5)


@pytest.mark.parametrize("estimator", ["ML", "MLR"])
def test_PRE_path_model_with_predictors_far_from_zero(estimator, sess, tmp_path):
    med, opt = "a3 ~ a1 + a2\nb3 ~ a3 + a1\n", {"missing": "listwise", "group": None, "estimator": estimator}
    df = frame()
    shift = {v: 1.9e3 for v in ("a1", "a2", "a3")}
    for v in shift:
        df[v] += 1.9e3
    ref = df.assign(**{v: df[v] - 1.9e3 for v in shift})             # the shifted columns as stored
    path = tmp_path / "ref.csv"
    ref.to_csv(path, index=False)
    base = E.fit(sess, import_file(path), parse(med, SemOptions(**opt)))[0].values["sem"]
    c = fit(sess, tmp_path, df, med, **opt)[1]
    for x in (c, base):                    # intercepts move with the predictors' means by definition
        x["parameters"] = [p for p in x["parameters"] if p["op"] != "~1"]
    _same_solution(c, base, {}, {})


@pytest.mark.parametrize("units", [{"a1": 700.0}, {"b3": 1e-3, "a1": 1e4}])
def test_PRE_every_block_of_the_result_is_free_of_units(units, sess, tmp_path):
    base = _base(sess, tmp_path, "missing.csv", CFA, {"estimator": "MLR"})["blocks"]
    df = frame("missing.csv")
    for k, v in units.items():
        df[k] *= v
    c = fit(sess, tmp_path, df, estimator="MLR")[1]["blocks"]
    mi = lambda b: {(r["lhs"], r["op"], r["rhs"], r["group"]): (r["mi"], r["sepc_all"]) for r in b["modindices"]["rows"]}  # noqa: E731
    assert set(mi(c)) == set(mi(base)) and len(mi(c)) >= 40            # no row is dropped because of its units
    for k, v in mi(base).items():
        assert mi(c)[k] == pytest.approx(v, rel=1e-4, abs=1e-4), k
    for part in ("cor", "z"):
        for g, m in enumerate(base["residuals"][part]):
            assert np.allclose(c["residuals"][part][g]["rows"], m["rows"], atol=1e-4), (part, g)
    pick = lambda b: [(r["est"], r["se"]) for r in next(v for k, v in b["std_solution"].items() if "all" in k)]  # noqa: E731
    assert np.allclose(np.array(pick(c), float), np.array(pick(base), float), atol=1e-5)


def test_PRE_paths_defined_effects_and_latent_paths_in_any_units(sess, tmp_path):
    med = "a3 ~ p*a1\nb3 ~ q*a3 + r*a1\nind := p*q\n"
    opt = {"missing": "listwise", "group": None}
    base = _base(sess, tmp_path, "continuous.csv", med, opt)
    k = {"a1": 1e-3, "b3": 3e4}
    df = frame()
    for n, v in k.items():
        df[n] *= v
    c = fit(sess, tmp_path, df, med, **opt)[1]
    _same_solution(c, base, k, {})
    a, b = (next(p for p in x["parameters"] if p["op"] == ":=") for x in (c, base))
    assert a["z"] == pytest.approx(b["z"], rel=1e-5) and a["est"] / (3e4 / 1e-3) == pytest.approx(b["est"], rel=1e-6)
    lat = CFA + "B ~ A\n"
    base = _base(sess, tmp_path, "missing.csv", lat, {"estimator": "MLR"})
    df = frame("missing.csv")
    df["a1"] *= 700
    df["b1"] /= 200
    _same_solution(fit(sess, tmp_path, df, lat, estimator="MLR")[1], base, {"a1": 700.0, "b1": 1 / 200})


@pytest.mark.parametrize("unit", [1.0, 1e-3, 8000.0])
def test_PRE_chi_square_and_cfi_of_a_path_model_equal_the_direct_calculation(unit, sess, tmp_path):
    """Predictors fixed: both chi-squares are ratios of residual variances from ordinary least squares."""
    d = frame()
    c = fit(sess, tmp_path, d.assign(a1=d["a1"] * unit), "a3 ~ a1 + a2\nb3 ~ a3 + a1\n", missing="listwise", group=None)[1]
    n = len(d)

    def resid(y, xs):
        X = np.column_stack([np.ones(n), d[xs]]) if xs else np.ones((n, 1))
        return d[y].to_numpy() - X @ np.linalg.lstsq(X, d[y], rcond=None)[0]

    var = lambda e: float(e @ e / n)  # noqa: E731
    E1 = np.column_stack([resid("a3", ["a1", "a2"]), resid("b3", ["a1", "a2"])])
    full = np.log(np.linalg.det(E1.T @ E1 / n))
    chi = n * (np.log(var(resid("a3", ["a1", "a2"])) * var(resid("b3", ["a3", "a1"]))) - full)
    base = n * (np.log(var(resid("a3", [])) * var(resid("b3", []))) - full)
    m = c["blocks"]["fit_full"]["measures"]
    assert m["df"] == 1 and m["baseline.df"] == 5
    assert m["chisq"] == pytest.approx(chi, rel=1e-6) and m["baseline.chisq"] == pytest.approx(base, rel=1e-6)
    assert m["cfi"] == pytest.approx(1 - max(chi - 1, 0) / (base - 5), abs=1e-6)


def test_PRE_invariance_and_nested_tests_in_any_units(sess, tmp_path):
    from statexplore.analysis.sem import invariance as I
    from statexplore.analysis.sem import nested as N

    out = []
    for k in (1.0, 700.0):
        df = frame("missing.csv")
        df["a1"] *= k
        r1, _c, ds = fit(sess, tmp_path, df, estimator="MLR")
        r0, _ = E.fit(sess, ds, parse(CFA, SemOptions(**FIML, estimator="MLR", group_equal=("loadings",))))
        nest = N.compare(sess, ds, r0, r1)[0].values[N.KIND]["lavaan"]
        inv = I.run(sess, ds, parse(CFA, SemOptions(**FIML, estimator="MLR")), I.InvarianceSpec()).values[I.KIND]
        assert all(s["interpretable"] for s in inv["steps"]) and "own scale" in inv["numerical_method"]
        out.append([nest["diff"], nest["pvalue"]] + [v for x in inv["comparisons"] for v in (x["chisq_diff"], x["pvalue"])])
    assert out[1] == pytest.approx(out[0], rel=1e-5)


def _rscript(tmp_path, body):
    from statexplore.analysis.sem import numerics
    from statexplore.rbridge.locate import find_rscript, r_libs_env, r_library

    need_sem_r()
    script, out = tmp_path / "x.R", tmp_path / "x.json"
    script.write_text(numerics.helpers_r() + body + f"\nwriteLines(jsonlite::toJSON(out, digits = I(17)), "
                      f"{json.dumps(out.as_posix())})\n", encoding="utf-8")
    done = subprocess.run([str(find_rscript()), "--vanilla", str(script)], capture_output=True, text=True, timeout=600,
                          env=dict(os.environ, R_LIBS=r_libs_env(str(r_library()))))
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(out.read_text(encoding="utf-8"))


def test_PRE_verification_detects_the_wrong_solutions_of_the_plain_call(tmp_path):
    """The v1.7.0 call (optimizer on raw parameters): `converged` is TRUE for each, only the distance tells."""
    body = f"""
d <- read.csv({json.dumps((INPUTS / 'continuous.csv').as_posix())})
one <- function(k, scaled) {{ d$a1 <- d$a1 * k
  a <- list("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3", d, group = "group", meanstructure = TRUE, information = "observed",
    observed.information = "hessian", optim.method = "BFGS", control = list(reltol = 1e-14))
  if (scaled) a$optim.parscale <- "standardized"
  f <- suppressWarnings(suppressMessages(do.call(lavaan::sem, a)))
  list(converged = lavaan::lavInspect(f, "converged"), chisq = f@test[[1]]$stat, distance = sx_solution(f)$distance) }}
out <- list(base = one(1, FALSE), wrong300 = one(300, FALSE), wrong700 = one(700, FALSE), right = one(700, TRUE))
"""
    o = {k: {a: b[0] for a, b in v.items()} for k, v in _rscript(tmp_path, body).items()}
    assert all(v["converged"] for v in o.values())
    assert o["base"]["distance"] <= 1e-3 and o["right"]["distance"] <= 1e-3
    assert o["right"]["chisq"] == pytest.approx(o["base"]["chisq"], rel=1e-8)
    assert o["wrong700"]["chisq"] > 400 and o["wrong700"]["distance"] > 1 and o["wrong300"]["distance"] > 1e-2


def test_PRE_lavaan_is_unchanged_outside_the_scope(tmp_path):
    body = """
ns <- asNamespace("lavaan"); nm <- names(sx_num_old); before <- mget(nm, ns)
same <- function() identical(before, mget(nm, ns)) && all(vapply(nm, bindingIsLocked, NA, env = ns))
sx_numerics(inside <- !same()); after <- same()
try(sx_numerics(stop("x")), silent = TRUE)
out <- list(inside = inside, after = after, after_error = same(), replaced = length(nm) == length(sx_num_new))
"""
    assert all(v == [True] for v in _rscript(tmp_path, body).values())


def test_PRE_unverified_solution_is_not_interpretable_and_claims_nothing_about_identification():
    import copy
    from types import SimpleNamespace

    from statexplore.analysis.sem import cfa, numerics

    info = {"eigen": [1.5, 1.0, 1e-13], "nonpositive_diagonal": 0, "dim": 3, "projected": False}
    ok = {"eigen": [1.5, 1.0, 0.5], "nonpositive_diagonal": 0, "dim": 3, "projected": False}
    c = {"convergence": {"converged": True, "iterations": 9, "post_check": True}, "parameters": [], "fit": {"df": 2},
         "lavaan_options": {}, "blocks": {"admissibility": {
             "solution": {"distance": 5.4, "min_eigen": 1e-13, "asymmetry": 1e-9}, "df": 2, "info_dim": 3, "vcov_ok": True,
             "vcov_finite": True, "info_eigen": [1.0], "info_expected_eq": info, "info_observed_eq": info, "vcov_eq": ok}}}
    b = SimpleNamespace(model=SimpleNamespace(latents=lambda: [], constraints=(), defined=()))
    ad = cfa.admissibility(c, b)
    text = " ".join(ad["explanations"])
    assert ad["interpretable"] is False and ad["identified"] is None and "5.4 standard errors away" in text
    assert "is not identified" not in text and "must not be used" in text
    good = copy.deepcopy(c)
    good["blocks"]["admissibility"].update(solution={"distance": 1e-6, "min_eigen": 0.3, "asymmetry": 1e-9},
                                           info_expected_eq=ok, info_observed_eq=ok)
    assert cfa.admissibility(good, b)["interpretable"] is True
    good["blocks"]["admissibility"]["solution"]["asymmetry"] = 1e-3          # inaccurate derivative: SEs only
    ad = cfa.admissibility(good, b)
    assert ad["standard_errors_usable"] is False and ad["identified"] is True and "symmetry" in ad["explanations"][0]
    assert numerics.verdict(None) is None                                    # results before v1.7.1


def test_PRE_path_model_with_an_absent_outcome_keeps_fixed_predictors(sess, tmp_path):
    """Review F4. With equal regressions, intercepts and residual variances the ML solution is ordinary least squares on the
    rows that observe each outcome, and the log-likelihood is conditional on the predictors, as for complete data."""
    df = absent(frame(), "b2")
    res, c, _ = fit(sess, tmp_path, df, "b1 ~ a1 + a2\nb2 ~ b1 + a1\n",
                    group_equal=("regressions", "intercepts", "residuals"))
    assert c["state"] == "fitted" and c["admissibility"]["interpretable"], res.messages
    ll, want = 0.0, {}
    for y, xs in (("b1", ["a1", "a2"]), ("b2", ["b1", "a1"])):
        d = df.dropna(subset=[y])
        X = np.column_stack([np.ones(len(d)), d[xs]])
        beta, *_ = np.linalg.lstsq(X, d[y], rcond=None)
        e = d[y] - X @ beta
        v = float(e @ e / len(d))
        ll += -len(d) / 2 * (np.log(2 * np.pi * v) + 1)
        want.update({(y, "~1", ""): beta[0], (y, "~~", y): v, **{(y, "~", x): b for x, b in zip(xs, beta[1:])}})
    got = {(p["lhs"], p["op"], p["rhs"]): p for p in c["parameters"] if p["group"] == 1}
    for k, v in want.items():
        assert got[k]["free"] and abs(got[k]["est"] - v) <= EST_TOL, k
    assert c["fit"]["npar"] == len(want) == 8 == c["preflight"]["identification"]["npar"]
    assert abs(c["fit"]["logl"] / ll - 1) <= FIT_REL and c["lavaan_options"]["fixed.x"] is True
    assert not any(p["free"] for p in c["parameters"] if {p["lhs"], p["rhs"]} <= {"a1", "a2", ""})


def test_PRE_method_is_stated_and_the_plain_code_view_is_limited_to_its_units(sess, tmp_path):
    from statexplore.analysis.sem import report as RP
    from statexplore.analysis.sem.rviews import views

    res, c, ds = fit(sess, tmp_path, frame())
    assert "Numerical method: observed information as the Hessian" in RP.narrative(res)
    assert "sx_num_hessian <- function(" in res.script and 'optim.parscale = "standardized"' in res.script
    assert "sx_num_hessian" not in views(res, ds)["educational"].text
    df = frame()
    df["a1"] *= 5e4
    res, c, ds = fit(sess, tmp_path, df)
    assert c["admissibility"]["interpretable"] and "units of a variable" in views(res, ds)["educational"].text


def test_PRE_ordered_fit_is_verified_too(sess, tmp_path):
    """WLSMV models hold ordered items only (no units); the distance to the minimum is checked like any other fit."""
    from statexplore.core.variables import Measure

    ds = import_file(INPUTS / "ordinal.csv")
    for n in ITEMS:
        ds.set_variable_field(n, "measure", Measure.ORDINAL)
    res, _ = E.fit(sess, ds, parse(CFA, SemOptions(estimator="WLSMV", group="group", ordered=tuple(ITEMS))))
    c = res.values["sem"]
    check = next(x for x in c["admissibility"]["checks"] if x["check"] == "solution at the maximum")
    assert check["ok"] is True and c["admissibility"]["interpretable"], c["admissibility"]["explanations"]
    assert c["blocks"]["admissibility"]["solution"]["distance"] <= 1e-3


def test_PRE_unverified_baseline_withholds_the_indices_that_use_it():
    from statexplore.analysis.sem import numerics as N

    s = {"distance": 1e-7, "min_eigen": 0.2, "asymmetry": 1e-9, "baseline": True, "baseline_chisq": 2000.0}
    assert N.verdict({**s, "baseline_distance": 1e-2})["baseline_ok"] is True
    assert N.verdict({**s, "baseline_distance": 24.5})["baseline_ok"] is False
    assert N.verdict({**s, "baseline_distance": None})["baseline_ok"] is False
    assert N.verdict({**s, "baseline": False, "baseline_distance": None})["baseline_ok"] is True


def test_PRE_linear_combination_under_fiml_is_named_and_not_interpretable(sess, tmp_path):
    df = frame()
    df["a3"] = df["a1"] + df["a2"]
    _res, c, _ = fit(sess, tmp_path, df)
    hits = [i for i in c["preflight"]["issues"] if i["rid"] == "sem.data.not_positive_definite"]
    assert [i["facts"]["group"] for i in hits] == ["A", "B"] and not c["admissibility"]["interpretable"]


# ---- round 2 of the review -------------------------------------------------------------------------------------------

PATH = "y1 ~ x1 + x2\ny2 ~ y1 + x1\ny3 ~ y2\n"
SECOND = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\nC =~ c1 + c2 + c3\nG =~ A + B + C\n"


def _path_data(seed):
    r = np.random.default_rng(seed)
    n = 300
    x1 = r.normal(size=n)
    x2 = 0.4 * x1 + r.normal(size=n)
    y1 = 0.5 * x1 + 0.3 * x2 + r.normal(size=n)
    y2 = 0.6 * y1 - 0.2 * x1 + r.normal(size=n)
    df = pd.DataFrame({"x1": x1, "x2": x2, "y1": y1, "y2": y2, "y3": 0.3 * y2 + r.normal(size=n)})
    for v in ("y1", "y3"):
        df.loc[r.choice(n, 45, replace=False), v] = np.nan
    return df


def _second_order_data(seed):
    r = np.random.default_rng(seed)
    f = 0.6 * r.normal(size=(400, 1)) + 0.8 * r.normal(size=(400, 3))
    return pd.DataFrame({f"{'abc'[j]}{i + 1}": [1.0, 0.7, 1.3][i] * f[:, j] + [0.7, 0.9, 0.6][i] * r.normal(size=400)
                         for j in range(3) for i in range(3)})


@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("seed", [1761, 1762])
def test_PRE_path_model_under_fiml_with_a_year_as_predictor(seed, estimator, sess, tmp_path):
    """R2-1: an intercept and the slope of a predictor far from 0 are almost collinear."""
    opt = {"group": None, "estimator": estimator}
    df = _path_data(seed)
    for spec in ({"x1": (5.0, 2000.0)}, {"x1": (1.0, 1000.0)}, {"x1": (1.0, 1700.0), "x2": (1.0, 700.0)}):
        d, ref = df.copy(), df.copy()
        for v, (k, m) in spec.items():
            d[v] = d[v] * k + m
            ref[v] = (d[v] - m) / k                              # the shifted column as stored
        base = fit(sess, tmp_path, ref, PATH, **opt)[1]
        c = fit(sess, tmp_path, d, PATH, **opt)[1]
        for x in (c, base):                                      # intercepts move by definition: compared below
            x["slopes"], x["parameters"] = x["parameters"], [p for p in x["parameters"] if p["op"] != "~1"]
        _same_solution(c, base, {v: k for v, (k, _m) in spec.items()}, {})
        for y in ("y1", "y2", "y3"):                             # intercept = the base intercept minus the shift's part
            get = lambda x, op: {p["rhs"]: p["est"] for p in x["slopes"] if p["op"] == op and p["lhs"] == y}  # noqa: B023, E731
            (a,), (b,) = (list(get(x, "~1").values()) for x in (c, base))
            moved = sum(get(c, "~").get(v, 0.0) * m for v, (_k, m) in spec.items())
            assert a + moved == pytest.approx(b, abs=1e-4), y


@pytest.mark.parametrize("units", [{"a1": 1e4}, {"c1": 1e-3}, {"a1": 100.0, "c1": 0.01}, {"a1": 1e-4, "c2": 1e6}],
                         ids=lambda u: "+".join(f"{k}x{v:g}" for k, v in u.items()))
def test_PRE_second_order_model_in_any_units(units, sess, tmp_path):
    """R2-2"""
    opt = {"group": None, "missing": "listwise"}
    df = _second_order_data(1771)
    marker = {"A": "a1", "B": "b1", "C": "c1", "G": "a1"}
    base = fit(sess, tmp_path, df, SECOND, **opt)[1]
    c = fit(sess, tmp_path, df.assign(**{k: df[k] * v for k, v in units.items()}), SECOND, **opt)[1]
    _same_solution(c, base, units, marker)


def test_PRE_unit_advice_of_lavaan_is_recorded_but_not_shown(sess, tmp_path):
    """R2-6"""
    df = frame()
    df["a1"] *= 1e4
    res, c, _ = fit(sess, tmp_path, df, missing="listwise")
    assert any("factor" in w and "variances" in w for w in c["warnings"]), c["warnings"]
    assert not [m for m in res.messages if "variances" in m] and res.status.value == "ok"


def test_PRE_a_second_maximum_is_said_to_be_undetected(sess, tmp_path):
    """R2-4"""
    res, c, _ = fit(sess, tmp_path, frame(), missing="listwise")
    assert "higher maximum" in c["numerical_method"] and "higher maximum" in res.script


def _lavaan_is_original(session):
    """After a request the worker's lavaan holds its own functions again, locked."""
    out = session.worker.run("""
fn <- c("lav_model_est", "lav_model_hessian", "lav_start", "lav_model_est_parscale", "modindices", "lav_residuals")
sx_result <- list(ok = all(vapply(fn, function(f) !grepl("sx_num", paste(deparse(get(f, asNamespace("lavaan"))), collapse = " ")) &&
  bindingIsLocked(f, asNamespace("lavaan")), NA)))
""", packages=["lavaan"]).result
    return out["ok"] in (True, [True])


def test_PRE_stop_during_a_fit_and_the_next_fit(tmp_path):
    """Stop ends the R process, so no half-restored lavaan survives; the next request starts a new one."""
    import threading
    import time

    from statexplore.analysis.session import RSession
    from statexplore.rbridge.worker import RWorker

    need_sem_r()
    with RWorker() as w:
        s = RSession(w, tmp_path / "s")
        first = fit(s, tmp_path, frame(), missing="listwise")[1]
        pid = w._proc.pid
        big = tmp_path / "big"
        big.mkdir()
        box: dict = {}

        def slow():
            try:
                box["res"] = fit(s, big, pd.concat([frame("missing.csv")] * 40, ignore_index=True), estimator="MLR")[0]
            except Exception as e:  # noqa: BLE001 - the outcome of a stopped request
                box["error"] = e

        t = threading.Thread(target=slow, daemon=True)
        t.start()
        time.sleep(4.0)
        assert t.is_alive(), "the fit ended before Stop"
        w.kill()
        t.join(30)
        assert not t.is_alive() and ("error" in box or box["res"].status.value in ("failed", "invalid")), box
        again = fit(s, tmp_path, frame(), missing="listwise")[1]
        assert w._proc.pid != pid and _lavaan_is_original(s)
        assert [p["est"] for p in again["parameters"]] == [p["est"] for p in first["parameters"]]
        assert again["fit"]["chisq"] == first["fit"]["chisq"]


def test_PRE_adapter_session_after_requests(sess, tmp_path):
    """The certification adapter runs each model through a counting wrapper of the production session."""
    from statexplore import ata_pilot_x21 as X
    from statexplore.core.importers import import_file as imp

    path = tmp_path / "d.csv"
    df = frame()
    df["a1"] *= 1e4
    df.to_csv(path, index=False)
    ds = imp(path)
    out = tmp_path / "out"
    out.mkdir()
    sub = lambda name, syntax: {"entry": "sem_fit", "sub": name, "syntax": syntax, "options": {"missing": "listwise"}}  # noqa: E731
    ok = X.run_sub(sess, ds, sub("ok", CFA), out)
    bound = sess.bound
    wrap = X._Counting(sess)
    assert (wrap.bound, wrap.load_script) == (bound, sess.load_script) and wrap.requests == 0
    assert bound["input_sha256"] and _lavaan_is_original(sess)
    wrong = X.run_sub(sess, ds, sub("bad", CFA + "A =~ nothere\n"), out)
    again = X.run_sub(sess, ds, sub("again", CFA), out)
    assert ok["record"]["converged"] is True and ok["record"]["r_requests"] >= 1
    assert wrong["record"]["parameters"] is None
    assert again["record"]["parameters"] == ok["record"]["parameters"] and again["script_sha256"] == ok["script_sha256"]
    assert sess.bound == bound and _lavaan_is_original(sess)


@pytest.mark.parametrize("units", [{"a1": 1e6}, {"b1": 5e6}], ids=lambda u: "+".join(f"{k}x{v:g}" for k, v in u.items()))
def test_PRE_equality_constraints_hold_in_extreme_units(units, sess, tmp_path):
    """Found by the round-2 grid: a start that broke an equality by the rounding of a parameter 1e12 times larger."""
    opt = {"missing": "listwise", "group_equal": STRICT}
    base = _base(sess, tmp_path, "continuous.csv", CFA, opt)
    df = frame()
    for k, v in units.items():
        df[k] *= v
    _same_solution(fit(sess, tmp_path, df, **opt)[1], base, units)


def test_PRE_verification_detects_a_broken_equality_constraint(tmp_path):
    """The point is the maximum of the neighbouring model `p == q + 0.05`: along `p == q` its gradient is zero, so only the
    constraint itself tells that it is not a solution of the model with equal loadings (round 3, R3-3)."""
    body = f"""
d <- read.csv({json.dumps((INPUTS / 'continuous.csv').as_posix())})
one <- function(rule) suppressWarnings(lavaan::sem(paste0("A =~ a1 + c(p, q)*a2 + a3\nB =~ b1 + b2 + b3\n", rule), d,
  group = "group", meanstructure = TRUE, information = "observed", control = list(rel.tol = 1e-14)))
f <- one("p == q"); near <- one("p == q + 0.05")
right <- sx_solution(f)$distance; own <- sx_solution(near)$distance
x <- lavaan:::lav_model_get_parameters(near@Model); m <- lavaan:::lav_model_set_parameters(f@Model, x = x)
g <- sx_num_grad(m, f@SampleStats, f@Data, f@Cache, TRUE, x)
along <- max(abs(crossprod(sx_num_null(m@ceq.JAC), g)))
f@Model <- m
out <- list(right = right, own = own, along = along, broken = sx_solution(f)$distance)
"""
    o = {k: v[0] for k, v in _rscript(tmp_path, body).items()}
    assert o["right"] <= 1e-3 and o["own"] <= 1e-3 and o["along"] < 1e-6
    assert o["broken"] > 0.1


def test_PRE_equal_slopes_with_every_variable_far_from_zero(sess, tmp_path):
    """Found by the round-2 grid: the start averaged the groups' slopes but not their intercepts; no solution after 10,000
    iterations for these data (round 3, R3-3: the earlier data converged without the fix)."""
    opt, df = {"group_equal": ("regressions",)}, _path_data(1761)
    df["group"] = np.where(np.arange(len(df)) % 2, "A", "B")
    d, ref = df.copy(), df.copy()
    for v in ("x1", "x2", "y1", "y2", "y3"):
        shift = 1800 * min(df[df.group == g][v].std() for g in ("A", "B"))
        d[v] = df[v] + shift
        ref[v] = d[v] - shift
    c = fit(sess, tmp_path, d, PATH, **opt)[1]
    assert c["convergence"]["converged"] and c["convergence"]["iterations"] < 500, c["convergence"]
    base = fit(sess, tmp_path, ref, PATH, **opt)[1]
    for x in (c, base):                                          # intercepts move by definition
        x["parameters"] = [p for p in x["parameters"] if p["op"] != "~1"]
    assert len({round(p["est"], 9) for p in base["parameters"] if p["op"] == "~"}) == 5    # equal in both groups
    _same_solution(c, base, {}, {})


# ---- round 3 of the review -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("a, b", [(1e3, 1e-2), (1e3, 1e-3), (1e6, 1e-3)], ids=["ratio1e10", "ratio1e12", "ratio1e18"])
def test_PRE_robust_indices_with_an_equality_between_different_units(a, b, estimator, sess, tmp_path):
    """R3-1: the constraint lost a term when its coefficients differed by 1e12; robust CFI 0.468 instead of 0.987."""
    text = CFA + "a2 ~~ c(t1,t2)*a2\nb2 ~~ c(u1,u2)*b2\n"
    opt = {"estimator": estimator, "group_equal": ("loadings",)}
    base = _base(sess, tmp_path, "missing.csv", text + "t1 == 2*u2\n", opt)
    df = frame("missing.csv")
    df["a2"] *= a
    df["b2"] *= b
    c = fit(sess, tmp_path, df, text + f"t1/{a ** 2!r} == 2*u2/{b ** 2!r}\n", **opt)[1]
    _same_solution(c, base, {"a2": a, "b2": b})
    m, n = (x["blocks"]["fit_full"]["measures"] for x in (c, base))
    robust = [k for k, v in n.items() if "robust" in k and v is not None]
    assert {"cfi.robust", "tli.robust", "rmsea.robust"} <= set(robust)
    for k in robust:
        assert m[k] == pytest.approx(n[k], rel=1e-6, abs=1e-6), k


def _far_data(seed=1, leak=0.0):
    """A factor with four items and a predictor; w1 and w2 are uncorrelated with all of them (up to `leak`)."""
    r = np.random.default_rng(seed)
    n = 600
    x = r.normal(size=n)
    f = 0.5 * x + r.normal(size=n)
    d = pd.DataFrame({"group": np.where(np.arange(n) % 2, "A", "B"), "x1": x})
    for name, l, s in (("y1", 1.0, 0.7), ("y2", 0.7, 0.9), ("y3", 1.3, 0.6), ("y4", 0.8, 1.0)):
        d[name] = l * f + s * r.normal(size=n)
    w = r.normal(size=(n, 2))
    for g in ("A", "B"):
        i = (d.group == g).to_numpy()
        o = np.column_stack([np.ones(i.sum()), d.loc[i, ["x1", "y1", "y2", "y3", "y4"]]])
        w[i] -= o @ np.linalg.lstsq(o, w[i], rcond=None)[0]
    d["w1"], d["w2"] = w[:, 0] + leak * (d["y1"] - d["y1"].mean()), 0.5 * w[:, 0] + w[:, 1]
    return d


FAR = "F =~ y1 + y2 + y3 + y4\nF ~ x1\n"


@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("mean", [1800, 1990])
def test_PRE_factor_with_a_predictor_near_the_limit(mean, estimator, sess, tmp_path):
    """R3-2: called "observed information nearly singular" (1.2e-8) at the maximum."""
    df = _far_data()
    for v in ("y2", "y4"):
        df.loc[np.random.default_rng(5).choice(len(df), 90, replace=False), v] = np.nan
    shift = mean * min(df[df.group == g]["x1"].std() for g in ("A", "B"))
    d = df.assign(x1=df["x1"] + shift)
    ref = df.assign(x1=d["x1"] - shift)
    base, c = fit(sess, tmp_path, ref, FAR, estimator=estimator)[1], fit(sess, tmp_path, d, FAR, estimator=estimator)[1]
    info = [x["admissibility"]["information"] for x in (c, base)]
    for key in ("observed_ratio", "expected_ratio"):             # the information does not depend on the origin of x1
        assert info[0][key] == pytest.approx(info[1][key], rel=1e-3), key
    for x in (c, base):                                          # intercepts move by definition
        x["parameters"] = [p for p in x["parameters"] if p["op"] != "~1"]
    _same_solution(c, base, {}, {})


SINGULAR = {
    "structural": (FAR + "H =~ w1 + w2\nH ~~ 0*F\n", 0.0, False),
    "slopes": (FAR + "y1 ~ x1\ny2 ~ x1\ny3 ~ x1\ny4 ~ x1\n", 0.0, False),          # the singular direction contains x1's slopes
    "empirical": (FAR + "H =~ w1 + w2\nH ~~ F\n", 0.0, False),
    "near": (FAR + "H =~ w1 + w2\nH ~~ F\n", 1e-4, True)}                             # full rank, but below the accuracy


@pytest.mark.parametrize("group", [None, "group"])
@pytest.mark.parametrize("mean", [0, 1900])
@pytest.mark.parametrize("case", SINGULAR)
def test_PRE_far_predictor_does_not_hide_a_singularity(case, mean, group, sess, tmp_path):
    text, leak, identified = SINGULAR[case]
    df = _far_data(leak=leak)
    df["x1"] += mean * min(df[df.group == g]["x1"].std() for g in ("A", "B"))
    c = fit(sess, tmp_path, df, text, missing="listwise", group=group)[1]
    ad = c["admissibility"]
    assert ad["interpretable"] is False, ad["checks"]
    if case != "near" or group is None:
        assert ad["identified"] is identified and ad["information"]["near_singular"], ad["information"]


# ---- review round 4: a message must not give a wrong reason ----------------------------------------------------------

def test_PRE_nested_comparison_that_cannot_be_verified_does_not_say_not_nested(sess, tmp_path, monkeypatch):
    """R4-2: scalar against metric. v1.8.0 successor edit: v1.7.1 refused the comparison in mixed units, because lavaan could not
    run its nesting check there. It runs now and the comparison is computed; for the message the check is made to fail."""
    from statexplore.analysis.sem import nested as N

    out = {}
    for name, k in (("same", {}), ("mixed", {"a1": 1e3, "a2": 1e3, "b2": 1e-3})):
        df = frame("missing.csv")
        for v, f in k.items():
            df[v] *= f
        r1, _c, ds = fit(sess, tmp_path, df, group_equal=("loadings",))
        r0, _ = E.fit(sess, ds, parse(CFA, SemOptions(**FIML, group_equal=("loadings", "intercepts"))))
        out[name] = N.compare(sess, ds, r0, r1)[0]
    assert out["same"].values[N.KIND]["state"] == "computed", out["same"].messages
    res = out["mixed"]
    assert res.values[N.KIND]["state"] == "computed" and res.values[N.KIND]["nesting"]["net"]["nested"] is True, res.messages
    a, b = (out[k].values[N.KIND]["lavaan"] for k in ("mixed", "same"))
    assert (a["diff"], a["pvalue"]) == pytest.approx((b["diff"], b["pvalue"]), rel=1e-6)
    from statexplore.analysis.sem import numerics

    runs = "    lav_test_net_implied = sx_num_replace(sx_num_old$lav_test_net_implied, "
    assert numerics._R.count(runs) == 1
    monkeypatch.setattr(numerics, "_R", numerics._R.replace(runs, "    lav_test_net_implied = (function(...) function(...) NULL)("))
    res = N.compare(sess, ds, r0, r1)[0]
    assert res.status.value == "invalid" and res.tables == []
    assert res.values["refusal"]["id"] == "sem.nested.nesting_unverified", res.messages
    assert res.values[N.KIND]["nesting"]["net"]["nested"] is None
    assert "does not mean that they are not nested" in res.messages[0] and "similar units" in res.messages[0]


@pytest.mark.parametrize("mean", [0.0, 1990.0])
def test_PRE_far_predictor_of_a_factor_under_equal_intercepts_names_the_way_out(mean, sess, tmp_path):
    """R4-1. v1.8.0 successor edit: v1.7.1 withheld the result at 1,990 SD and named centering as the way out; since the
    correction of PRE-R4-1 the result is interpretable there, so nothing has to be named (values: test_v180_fix_sem.py)."""
    df = _far_data()
    df["x1"] += mean * min(df[df.group == g]["x1"].std() for g in ("A", "B"))
    c = fit(sess, tmp_path, df, FAR, group_equal=("loadings", "intercepts"))[1]
    ad = c["admissibility"]
    assert ad["interpretable"] is True, ad
    assert "center the predictor" not in " ".join(ad["reasons"])
