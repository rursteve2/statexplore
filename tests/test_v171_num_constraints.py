"""Round 2 of the independent review (R2-1 to R2-5): WLSMV models with explicit constraints or an iteration limit keep
lavaan's nlminb, a solution that runs off to infinity is named as such, and the educational script of a multigroup WLSMV fit
prints no withheld index. References: docs/v1.7.1/NUMERICAL_PROTOCOL_CONSTRAINTS.md."""
from __future__ import annotations

import math
import random

import pytest

from statexplore.analysis.sem import SemOptions, SemRefused, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import invariance as I
from tests.v171_num_common import CFA, ITEMS, ORDERED, Compare, app_session, dataset, ref

MODEL = "A =~ a1 + l2*a2 + l3*a3\nB =~ b1 + m2*b2 + b3\n"
LINES = {"nonlinear_equality": "l2 == l3*m2", "linear_equality": "l2 == l3 + m2 - 1", "active_bound": "l2 > 1.2",
         "active_inequality": "l2 > l3 + 0.3", "inactive_inequality": "l3 > l2 - 5"}
ACTIVE = ("active_bound", "active_inequality")
WLS = {"estimator": "WLSMV", "ordered": ITEMS}


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    yield from app_session(tmp_path_factory, "num_con")


def _fit(app, text, **o):
    return E.fit(app.sess, dataset("num_ordinal", True), parse(text, SemOptions(**WLS, **o)))[0]


@pytest.mark.r
@pytest.mark.parametrize("name", list(LINES))
def test_R2_1_and_2_constrained_models_vs_reference(app, name):
    o, res = ref("wls_constraints")["models"][name], _fit(app, MODEL + LINES[name] + "\n")
    assert o["constraint"] == LINES[name]
    c, cmp = res.values["sem"], Compare(f"R2.{name}")
    par = {(p["lhs"], p["op"], p["rhs"]): p for p in c["parameters"]}
    for item, v in o["loadings"].items():
        cmp(item, par[("A" if item[0] == "a" else "B", "=~", item)]["est"], v, "E4")
    for k, v in o["psi"].items():
        a, b = k.split("~~")
        cmp(k, (par.get((a, "~~", b)) or par.get((b, "~~", a)))["est"], v, "E4")
    cmp("chisq", c["fit"].get("chisq"), o["chisq"], "E5")
    cmp("converged", c["convergence"]["converged"], True, "exact")
    ses = [p["se"] for p in c["parameters"] if p["op"] == "=~" and p["free"]]
    if name in ACTIVE:                       # no SE for a solution on a bound, and never presented as interpretable
        cmp("no SE", all(x is None for x in ses), True, "exact")
        cmp("interpretable", c["admissibility"]["interpretable"], False, "exact")
        assert res.status.value == "warning" and "Standard errors unreliable" in res.messages[0]
    else:
        cmp("SE", all(isinstance(x, float) and x > 0 for x in ses), True, "exact")
        cmp("interpretable", c["admissibility"]["interpretable"], True, "exact")
    cmp.finish()


@pytest.mark.r
def test_R2_1_nested_test_with_a_constrained_model(app):
    """The other route that refits a constrained WLSMV model (sem/nested.py): both refits converge."""
    from statexplore.analysis.sem import nested as N

    ds = dataset("num_ordinal", True)
    r0 = E.fit(app.sess, ds, parse(MODEL + LINES["nonlinear_equality"] + "\n", SemOptions(**WLS)))[0]
    r1 = E.fit(app.sess, ds, parse(MODEL, SemOptions(**WLS)))[0]
    out = N.compare(app.sess, ds, r0, r1)[0]
    assert out.status.value in ("ok", "warning") and "refusal" not in out.values, out.messages


def test_R2_optimizer_choice_and_its_disclosure_without_r():
    """Every way a restriction can enter a WLSMV model: only explicit constraint lines and iter_max leave Gauss-Newton."""
    from statexplore.analysis.sem.estimators import ESTIMATORS, optimizer_note

    def args(text, **o):
        m = parse(text, SemOptions(**{**WLS, **o}))
        return ESTIMATORS["WLSMV"].lavaan_args(m), optimizer_note(m)

    gn = [(CFA, {}), (CFA, {"parameterization": "theta"}), (CFA, {"scaling": "unit_variance"}),
          (CFA, {"group": "group", "group_equal": ("loadings",), "group_partial": ("A =~ a2",)}),
          ("A =~ a1 + l*a2 + l*a3\nB =~ b1 + b2 + b3\n", {}), ("A =~ a1 + 0.8*a2 + a3\nB =~ b1 + b2 + b3\n", {}),
          (MODEL + "d := l2 - l3\n", {})]
    for text, o in gn:
        a, note = args(text, **o)
        assert a["optim.method"] == '"GN"' and note == "", (text, o)
    for text, o, why in [(MODEL + x + "\n", {}, "constraint") for x in LINES.values()] + [(CFA, {"iter_max": 50}, "iter")]:
        a, note = args(text, **o)
        assert "optim.method" not in a and "gn.args" not in a, text
        assert why in note and "nlminb" in note
    for text in ("A =~ a1 + lower(0)*a2 + a3\nB =~ b1 + b2 + b3\n", "A =~ a1 + upper(1)*a2 + a3\nB =~ b1 + b2 + b3\n"):
        with pytest.raises(SemRefused):              # a bound has no other way in
            parse(text, SemOptions(**WLS))
    assert args(CFA, iter_max=50)[0]["control"] == "list(iter.max = 50L)"
    assert optimizer_note(parse(CFA, SemOptions(estimator="ML", iter_max=50))) == ""


@pytest.mark.r
def test_R2_4_the_other_optimizer_is_stated_in_the_result(app):
    from statexplore.analysis.sem import report as RP

    res = _fit(app, MODEL + LINES["linear_equality"] + "\n")
    note = res.values["sem"]["optimizer_note"]
    assert "nlminb" in note and note in RP.narrative(res) and note in res.messages
    assert "optimizer_note" not in _fit(app, MODEL).values["sem"]


def _improper(n, seed):
    """One group with a Heywood population: no finite solution under theta (hard case heywood0)."""
    r, rows = random.Random(seed), []
    for _ in range(n):
        c = r.gauss(0, 1)
        f = [math.sqrt(.4) * c + math.sqrt(.6) * r.gauss(0, 1) for _ in range(2)]
        lam = (.985, .5, .45, .97, .55, .4)
        y = [lam[k] * f[k // 3] + math.sqrt(1 - lam[k] ** 2) * r.gauss(0, 1) for k in range(6)]
        rows.append([1 + sum(v > x for x in (-1.2, -.4, .4, 1.2)) for v in y])
    return rows


def _improper_ds(folder, two_groups=False):
    from statexplore.core.importers import import_file
    from statexplore.core.variables import Measure

    rows = [("B", *x) for x in _improper(220, 3)]
    if two_groups:                                    # group A: ordinary data
        import csv

        with open(dataset.__globals__["FIX"] / "v170" / "inputs" / "ordinal.csv", encoding="utf-8") as fh:
            rows = [("A", *r[2:]) for r in list(csv.reader(fh))[1:601]] + rows
    p = folder / f"improper{two_groups}.csv"
    p.write_text("group," + ",".join(ITEMS) + "\n" + "\n".join(",".join(map(str, r)) for r in rows) + "\n",
                 encoding="utf-8")
    ds = import_file(p)
    for n in ITEMS:
        ds.set_variable_field(n, "measure", Measure.ORDINAL)
    return ds


@pytest.mark.r
def test_R2_5_no_finite_solution_is_named_as_the_reason(app, tmp_path):
    res = E.fit(app.sess, _improper_ds(tmp_path), parse(CFA, SemOptions(**WLS, parameterization="theta",
                                                                      scaling="unit_variance")))[0]
    c = res.values["sem"]
    assert c["convergence"]["converged"] and max(abs(p["est"]) for p in c["parameters"]) > 1000    # as the optimizer said
    ad = c["admissibility"]
    text = " ".join(ad["reasons"])
    assert ad["interpretable"] is False and "No finite solution was found" in text and "a1" in text
    assert "The model is not identified" not in text and "No finite solution was found" in res.messages[0]


@pytest.mark.r
def test_R2_NUM5_a_step_reported_converged_at_huge_estimates_stops_the_sequence(app, tmp_path):
    ds = _improper_ds(tmp_path, two_groups=True)
    res = I.run(app.sess, ds, parse(CFA, SemOptions(group="group", **WLS)),
                I.InvarianceSpec(steps=ORDERED[:4], parameterization="theta"))
    c = res.values[I.KIND]
    s = c["steps"][0]
    assert s["converged"] is True and max(abs(p["est"]) for p in s["parameters"]) > 1000
    assert s["interpretable"] is False and "No finite solution was found" in " ".join(s["admissibility"]["reasons"])
    assert c["sequence"]["index"] == 0 and c["sequence"]["last_valid"] is None
    assert not any(k["available"] for k in c["comparisons"]) and c["latent_means"]["available"] is False
    rows = next(t for t in res.tables if t.name == "Invariance sequence").rows
    assert "NOT INTERPRETABLE" in rows[0][-1] and all(r[4] is None and "not evaluated" in r[-1] for r in rows[1:])


@pytest.mark.r
def test_R2_3_educational_script_prints_no_withheld_index(app, tmp_path):
    """Run the generated script in a fresh R: the withheld values are not printed; single-group scripts are unchanged."""
    from statexplore.export import edu_code, edu_data
    from tests import v170_res_common as C

    ds, texts, outs = dataset("num_ordinal", True), {}, {}
    res = app.fit("num_ordinal", group="group", **WLS)
    for key, r in (("two", res), ("one", app.fit("num_ordinal", **WLS))):
        folder = edu_data.export(edu_code.for_result(r), r, ds, tmp_path / key, include_data=True)
        texts[key] = (folder / edu_data.SCRIPT_NAME).read_text(encoding="utf-8")
        done = C.run_fresh(texts[key], folder, name="run_edu.R")
        assert done.returncode == 0, done.stderr[-1500:]
        outs[key] = done.stdout
    assert "fit.measures = TRUE" not in texts["two"]
    assert "not reported for WLSMV models with more than one group" in texts["two"]
    assert "fit.measures = TRUE" in texts["one"] and "not reported for" not in texts["one"]
    assert "Robust Comparative Fit Index" in outs["one"]
    fm = res.values["sem"]["blocks"]["fit_full"]["measures"]
    assert f"{fm['cfi.scaled']:.3f}" in outs["two"] and "Robust Comparative Fit Index" not in outs["two"]
    fit_lines = [x for x in outs["two"].splitlines() if any(w in x.lower() for w in ("cfi", "tli", "index"))]
    assert fit_lines and "cfi.robust" not in outs["two"] and "tli.robust" not in outs["two"]
