"""v1.5.0 carry-forward A07 (F140-OD-01): typed coefficient wording from VERIFIED design metadata.

v1.4.0 typed records described every coefficient row with the library's generic text ("OLS coefficient B (change in the
mean outcome per unit / vs the reference level, other terms fixed)"; the same for odds / rate / relative-risk ratios),
including spline / polynomial basis columns, interaction columns and main effects that are conditional on an
interaction (owner-approved residual P3, corrected in v1.5). Now each coefficient effect states what it is - a per-unit
slope, a contrast against a NAMED reference level, a transformed column, a basis column without a per-unit reading, an
interaction, a conditional (simple) effect, the intercept - from the fit's own design metadata (R terms(), variable
types / levels, contrasts and model.matrix() column names stored with the result), verified by rebuilding R's
design-column names; never from a ':' or a function name in a label. Unverifiable structure -> no per-unit claim.
Stored records are never rewritten: a stored description that the term structure contradicts gets a read-time notice.
Numbers, effect ids and the record layout (schema 0.11) are unchanged.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import sqlite3
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "v150" / "A07"
D10 = FIX / "v140_a07_d10.sxp"
SLOT = FIX / "v140_a07_slot.sxp"
SHA = {D10: "14ba3ed66f3fef6ed175cfb0b4b503845a47203030202c6251ca3bb0e674c0e0",
       SLOT: "2fa81ade4cd9af4f5a8ebd11c5d579f7c8ca37dcb475e16d8afe678205e2f636"}
GENERIC = "OLS coefficient B (change in the mean outcome per unit / vs the reference level, other terms fixed)"
NOT_PER_UNIT = "not an effect per unit of the original variable"
OD01 = "F140-OD-01"


# ---- helpers ---------------------------------------------------------------------------------------------------------
def _design(variables, types, levels, terms, coding, xnames, contrasts=None, intercept=1):
    return {"status": "ok", "variables": variables, "types": types, "levels": levels, "term_labels": [":".join(t) for t in terms],
            "term_vars": terms, "term_coding": coding, "X_names": xnames, "intercept": intercept,
            "contrasts": contrasts if contrasts is not None else {v: "contr.treatment" for v, t in zip(variables, types)
                                                                  if t == "factor"}}


def _result(labels, design, kind="lm", names=None, where="plot"):
    """A stored lm result built by hand (no R) with the given coefficient labels and stored design record."""
    rows = [[lab, 0.5 + i / 10, 0.1, 5.0, 1e-4, 0.3 + i / 10, 0.7 + i / 10, None] for i, lab in enumerate(labels)]
    res = AnalysisResult(kind=kind, title="Linear regression", engine=EngineInfo("R", "R"), script="", status=Status.OK,
                         n_used=100, inputs={"options": {"conf": 0.95}, "variables": {"predictors": [
                             {"name": n, "alias": a} for a, n in (names or {}).items()]}},
                         tables=[Table("Coefficients", ["term", "estimate", "se", "t", "p", "ci_low", "ci_high",
                                                        "std_beta"], rows),
                                 Table("Model fit", ["n", "R2", "adj_R2", "F", "df1", "df2", "p", "sigma", "AIC", "BIC"],
                                       [[100, 0.3, 0.28, 10.0, len(labels) - 1, 95, 1e-6, 1.0, 300.0, 310.0]]),
                                 Table("Term tests (nested model comparison)", ["term", "df", "F", "p", "delta_R2"], [])])
    if design is not None:
        if where == "plot":
            res.values["plot_data"] = {"status": "ok", "design": design}
        else:
            res.values["pred_basis"] = design
    return res


SPLINE_DESIGN = _design(["v001", "v002"], ["factor", "numeric"], [["a", "b", "c"], []],
                        [["v001"], ["splines::ns(v002, df = 2)"]], [[1], [1]],
                        ["(Intercept)", "v001b", "v001c", "splines::ns(v002, df = 2)1", "splines::ns(v002, df = 2)2"])
SPLINE_LABELS = ["(Intercept)", "g=b", "g=c", "splines::ns(x, df = 2)1", "splines::ns(x, df = 2)2"]


def _provenance(res):
    from statexplore.core.identity import IDENTITY_SCHEMA

    res.values["analysis_provenance"] = {"view_id": "v" * 16, "content_id": "c" * 16, "identity_schema": IDENTITY_SCHEMA}
    return res


def _copy(tmp_path: Path, src: Path):
    from statexplore.core.project import Project

    p = tmp_path / src.name
    shutil.copyfile(src, p)
    return Project.open(p), p


def _coef_effects(rec):
    return {e["hypothesis"][5:]: e for e in rec["effects"] if e["hypothesis"].startswith("coef:")
            and e["effect_id"] != "coef.std_beta"}


# ==== pure: the verified design-column map ==============================================================================
def test_A07_od01_design_map_rebuilds_R_columns_and_refuses_what_it_cannot_reproduce():
    """The column -> term / role map is accepted only when it reproduces R's design-column names exactly; any other
    stored structure (missing, edited names, sum contrasts, an unknown variable type) gives no map and a reason."""
    from statexplore.analysis import model_terms as MT

    dm, src = MT.design_map(_result(SPLINE_LABELS, SPLINE_DESIGN))
    assert dm is not None and "model.matrix" in src
    assert [(c.name, c.role) for c in dm.columns] == [
        ("(Intercept)", "intercept"), ("v001b", "factor_contrast"), ("v001c", "factor_contrast"),
        ("splines::ns(v002, df = 2)1", "basis"), ("splines::ns(v002, df = 2)2", "basis")]
    assert dm.columns[1].parts[0].reference == "a" and dm.columns[4].parts[0].column == 2
    assert dm.columns[4].parts[0].columns == 2
    # interaction of a factor with a spline basis: the first component varies fastest (R's model.matrix order)
    inter = _design(["v001", "v002"], ["factor", "numeric"], [["a", "b", "c"], []],
                    [["v001"], ["splines::ns(v002, df = 2)"], ["v001", "splines::ns(v002, df = 2)"]], [[1], [1], [1, 1]],
                    ["(Intercept)", "v001b", "v001c", "splines::ns(v002, df = 2)1", "splines::ns(v002, df = 2)2",
                     "v001b:splines::ns(v002, df = 2)1", "v001c:splines::ns(v002, df = 2)1",
                     "v001b:splines::ns(v002, df = 2)2", "v001c:splines::ns(v002, df = 2)2"])
    dm, _ = MT.design_map(_result(["x"] * 9, inter))
    assert [c.role for c in dm.columns] == ["intercept"] + ["factor_contrast"] * 2 + ["basis"] * 2 + ["interaction"] * 4
    assert dm.columns[1].conditional_on == ("splines::ns(v002, df = 2)",) and dm.columns[5].conditional_on == ()
    # one-column expressions are transformed columns; a full-indicator factor (no intercept) has no reference level
    tr = _design(["v001", "v002"], ["factor", "numeric"], [["a", "b"], []], [["v001"], ["base::log(v002)"], ["I(v002^2)"]],
                 [[2], [1], [1]], ["v001a", "v001b", "base::log(v002)", "I(v002^2)"], intercept=0)
    dm, _ = MT.design_map(_result(["x"] * 4, tr))
    assert [c.role for c in dm.columns] == ["factor_indicator", "factor_indicator", "transformed", "transformed"]
    # refusals: the names do not reproduce, sum contrasts, an 'other' variable type, nothing stored
    bad = dict(SPLINE_DESIGN, X_names=["(Intercept)", "v001b", "splines::ns(v002, df = 2)1", "splines::ns(v002, df = 2)2"])
    assert MT.design_map(_result(SPLINE_LABELS, bad))[0] is None
    assert "not reproduced" in MT.design_map(_result(SPLINE_LABELS, bad))[1]
    assert MT.design_map(_result(SPLINE_LABELS, dict(SPLINE_DESIGN, contrasts={"v001": "contr.sum"})))[0] is None
    assert MT.design_map(_result(SPLINE_LABELS, dict(SPLINE_DESIGN, types=["other", "numeric"])))[0] is None
    assert MT.design_map(_result(SPLINE_LABELS, None)) == (None, "the result has no stored design structure")
    # the prediction basis is read first (same layout)
    assert "prediction basis" in MT.design_map(_result(SPLINE_LABELS, SPLINE_DESIGN, where="basis"))[1]
    # row alignment: counts, intercept and components must agree
    assert MT.coefficient_columns(_result(SPLINE_LABELS, SPLINE_DESIGN), SPLINE_LABELS[1:])[0] is not None   # no intercept row
    assert MT.coefficient_columns(_result(SPLINE_LABELS, SPLINE_DESIGN), SPLINE_LABELS[:-1])[0] is None


def test_A07_od01_roles_never_come_from_the_label_text():
    """Adverse names: a numeric predictor whose DISPLAY name looks like a call ('height(cm)', 'splines::ns') is a
    per-unit slope; a factor whose level labels contain ':' ('10:00') is a contrast, not an interaction; a level
    label that looks like a call is a contrast. The roles follow the stored design only."""
    from statexplore.core.typed_result import typed_record

    d = _design(["v001", "v002", "v003"], ["numeric", "factor", "numeric"], [[], ["09:00", "10:00", "11:30"], []],
                [["v001"], ["v002"], ["v003"]], [[1], [1], [1]],
                ["(Intercept)", "v001", "v00210:00", "v00211:30", "v003"])
    labels = ["(Intercept)", "height(cm)", "slot=10:00", "slot=11:30", "splines::ns"]
    res = _result(labels, d, names={"v001": "height(cm)", "v002": "slot", "v003": "splines::ns"})
    eff = _coef_effects(typed_record(_provenance(res)))
    assert eff["height(cm)"]["orientation"] == "per unit increase of height(cm)"
    assert eff["splines::ns"]["orientation"] == "per unit increase of splines::ns"
    assert NOT_PER_UNIT not in eff["splines::ns"]["estimand"]
    for lvl in ("10:00", "11:30"):
        e = eff[f"slot=" + lvl]
        assert e["orientation"] == f"level {lvl} vs the reference level 09:00", e
        assert "of slot," in e["estimand"] and "interaction" not in e["estimand"]
    assert eff["(Intercept)"]["estimand"].startswith("OLS intercept")
    # a level label that looks like a call is still a contrast
    d2 = _design(["v001"], ["factor"], [["base", "log(x)"]], [["v001"]], [[1]], ["(Intercept)", "v001log(x)"])
    res2 = _result(["(Intercept)", "g=log(x)"], d2, names={"v001": "g"})
    e = _coef_effects(typed_record(_provenance(res2)))["g=log(x)"]
    assert e["orientation"] == "level log(x) vs the reference level base" and NOT_PER_UNIT not in e["estimand"]


def test_A07_od01_unverified_structure_makes_no_per_unit_or_interaction_claim():
    """No stored design (older results, kinds that record none) or a design that does not reproduce: the typed
    description, the interpretation and the report state that the structure is not verified - no per-unit reading and
    no interaction claim made from the labels (v1.4.0: generic 'per unit' text; the label ':' / call fallback)."""
    from statexplore.analysis import interpret
    from statexplore.core.typed_result import typed_record

    for design in (None, dict(SPLINE_DESIGN, X_names=["(Intercept)", "v001b"])):
        res = _result(SPLINE_LABELS, design, names={"v001": "g", "v002": "x"})
        for e in _coef_effects(typed_record(_provenance(res))).values():
            assert e["orientation"] == "not stated (term structure not verified)", e
            assert "per unit /" not in e["estimand"] and "not verified" in e["estimand"]
        text = interpret.brief(res)
        assert "per unit of the predictor (a factor level" not in text and "could not be verified" in text, text
        res3 = _result(["(Intercept)", "g=b", "x", "g=b:x"], design)
        assert "The model contains interactions" not in interpret.brief(res3)
    # positive control: the same labels with a verified design are described
    ok = _result(SPLINE_LABELS, SPLINE_DESIGN, names={"v001": "g", "v002": "x"})
    text = interpret.brief(ok)
    assert "the exceptions are the coefficients of splines::ns(x, df = 2)" in text, text


# ==== real fits ========================================================================================================
def _kit_csv(tmp_path, name):
    import importlib

    mod = importlib.import_module("statexplore.acceptance.cases_b1")
    p = tmp_path / name
    p.write_bytes(("\n".join(mod.GENERATORS[name](random.Random(f"{mod.SEED}:{name}"))) + "\n").encode("ascii"))
    return p


def _import(path, continuous=(), nominal=()):
    from statexplore.core.importers import import_file

    ds = import_file(path)
    for v in continuous:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    for v in nominal:
        if ds.var(v).measure.value != "nominal":
            ds.set_variable_field(v, "measure", "nominal")
    return ds


def _fit(session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


def _slot_csv(tmp_path):
    r = random.Random("v150-a07-slot-test")
    lines = ["x,z,slot,y,b,m"]
    for _ in range(180):
        x, z = round(r.gauss(0, 1), 4), round(r.gauss(0, 1), 4)
        slot = r.choice(["09:00", "10:00", "11:30"])
        y = x + 0.8 * (slot == "10:00") + 0.6 * x * (slot == "11:30") + r.gauss(0, 1)
        b = int(r.random() < 1 / (1 + 2.718281828 ** (-x)))
        lines.append(f"{x:.4f},{z:.4f},{slot},{y:.4f},{b},{r.choice('pqr')}")
    p = tmp_path / "slot.csv"
    p.write_bytes(("\n".join(lines) + "\n").encode("ascii"))
    return p


@pytest.mark.r
def test_A07_od01_typed_spline_and_polynomial_rows_real_fit_numbers_unchanged(r_session, r_worker, tmp_path):
    """b1_d10 (manual D10): y ~ g + splines::ns(x, df = 2) and y ~ g + poly(x, 2, raw = TRUE). Basis rows: 'design
    column k of 2 of ...', no per-unit direction; factor rows name the reference level 'a'; the intercept is not an
    effect. The typed estimates equal the stored table and a fresh native R lm (rel 1e-12)."""
    from statexplore.core.typed_result import typed_record

    p = _kit_csv(tmp_path, "b1_d10.csv")
    ds = _import(p, continuous=("x", "y"))
    path = str(p).replace("\\", "/")
    for nl, rhs, call in (("spline", "g + splines::ns(x, df = 2)", "splines::ns(x, df = 2)"),
                          ("poly", "g + poly(x, 2, raw = TRUE)", "poly(x, 2, raw = TRUE)")):
        res = _fit(r_session, ds, "lm", {"nl_type": nl}, dependent="y", predictors=["g"], nonlinear=["x"])
        eff = _coef_effects(typed_record(res))
        assert list(eff) == ["(Intercept)", "g=b", "g=c", f"{call}1", f"{call}2"]
        for k in (1, 2):
            e = eff[f"{call}{k}"]
            assert f"design column {k} of 2 of {call}" in e["estimand"] and NOT_PER_UNIT in e["estimand"], e
            assert e["orientation"] == "none (a basis column has no per-unit direction of its own)"
            assert e["scale"] == "basis coefficient" and "per unit" not in e["denominator"]
        for lvl in ("b", "c"):
            assert eff[f"g={lvl}"]["orientation"] == f"level {lvl} vs the reference level a"
        assert eff["(Intercept)"]["estimand"].startswith("OLS intercept")
        assert all(GENERIC != e["estimand"] for e in eff.values())
        # numbers unchanged: typed estimate = table = native lm
        t = res.tables[0]
        assert [eff[r[0]]["estimate"] for r in t.rows] == [r[1] for r in t.rows]
        ora = r_worker.run("sx_result <- local({ d <- utils::read.csv(\"" + path + "\"); d$g <- factor(d$g)\n"
                           f"list(b = unname(stats::coef(stats::lm(y ~ {rhs}, data = d)))) }})", timeout=120).result
        assert [r[1] for r in t.rows] == pytest.approx(ora["b"], rel=1e-12)


@pytest.mark.r
def test_A07_od01_typed_interactions_conditional_effects_and_reference_levels(r_session, tmp_path):
    """Factor slot (levels '09:00' / '10:00' / '11:30': ':' inside the labels) x numeric x: interaction rows are
    interactions; the main effects are conditional (simple) effects at x = 0 / slot at 09:00; additive fits of the
    same data and every coefficient family (OLS, odds ratio, cumulative OR, RRR, rate ratio) name the reference
    level and make no conditional claim."""
    from statexplore.core.typed_result import typed_record

    ds = _import(_slot_csv(tmp_path), continuous=("x", "z", "y"), nominal=("slot", "m"))
    for key, dep in (("lm", "y"), ("logistic", "b")):
        eff = _coef_effects(typed_record(_fit(r_session, ds, key, {"interactions": "two_way"}, dependent=dep,
                                              predictors=["slot", "x"])))
        for lvl in ("10:00", "11:30"):
            e = eff[f"slot={lvl}:x"]
            assert "of the interaction" in e["estimand"] and "not an overall effect" in e["estimand"]
            assert f"slot (level {lvl} vs the reference level 09:00) by x (per unit)" in e["estimand"], e
            assert e["orientation"].startswith("interaction")
            m = eff[f"slot={lvl}"]
            assert "conditional (simple) effect when x is 0" in m["estimand"], m
            assert m["orientation"].startswith(f"level {lvl} vs the reference level 09:00")
        assert "conditional (simple) effect when slot is at its reference level 09:00" in eff["x"]["estimand"]
        assert eff["x"]["orientation"].startswith("per unit increase of x")
    # additive fits: plain contrasts / slopes, no conditional or interaction wording
    for key, dep in (("lm", "y"), ("logistic", "b"), ("multinom_reg", "m")):
        rec = typed_record(_fit(r_session, ds, key, {}, dependent=dep, predictors=["slot", "x"]))
        for e in rec["effects"]:
            if e["effect_id"] in ("coef.ols", "ratio.or.logistic", "ratio.rrr.multinomial") and "(Intercept)" not in e["hypothesis"]:
                assert "conditional" not in e["estimand"] and "interaction" not in e["estimand"], e
                assert e["orientation"].startswith(("level 10:00 vs the reference level 09:00",
                                                    "level 11:30 vs the reference level 09:00", "per unit increase of x")), e


@pytest.mark.r
def test_A07_od01_hierarchical_regression_without_design_states_unverified(r_session, tmp_path):
    """lm_hierarchical stores no design metadata: its final-model coefficient effects say the structure is not verified
    (v1.4.0: 'per unit / vs the reference level' asserted for every row)."""
    from statexplore.core.typed_result import typed_record

    ds = _import(_slot_csv(tmp_path), continuous=("x", "z", "y"), nominal=("slot",))
    rec = typed_record(_fit(r_session, ds, "lm_hierarchical", {}, dependent="y", block1=["slot"], block2=["x"]))
    eff = [e for e in rec["effects"] if e["effect_id"] == "coef.ols"]
    assert len(eff) == 4 and all(e["orientation"] == "not stated (term structure not verified)" for e in eff)
    assert all("per unit /" not in e["estimand"] for e in eff)


# ==== genuine v1.4.0 stored records: read-time disclosure, never a rewrite =============================================
def test_A07_od01_genuine_v140_records_get_a_read_time_notice_and_stay_unchanged(tmp_path):
    """The genuine v1.4.0 records (fixture) stored the generic text on basis, interaction and conditional rows. Read
    now: the verified record carries the derived description plus an F140-OD-01 notice quoting the stored text; the
    plain per-unit control has no notice; the stored record, the project and the fixture bytes are unchanged; every
    number (facts) is identical; the report (Derivation section) shows the notice."""
    from statexplore.analysis import reporting
    from statexplore.core import typed_result as tr

    for f, sha in SHA.items():
        assert hashlib.sha256(f.read_bytes()).hexdigest() == sha, f
    # contradicted rows: basis columns, interaction columns, conditional main effects and the OLS intercept (the
    # generic text called it a change per unit); plain slopes / level contrasts of an additive model are not flagged
    expect = {"beb5d73842f3": {"(Intercept)", "splines::ns(x, df = 2)1", "splines::ns(x, df = 2)2"},
              "d21344dec251": {"(Intercept)", "poly(x, 2, raw = TRUE)1", "poly(x, 2, raw = TRUE)2"},
              "013b6278b0ec": {"(Intercept)", "slot=10:00", "slot=11:30", "x", "slot=10:00:x", "slot=11:30:x"},
              "2b485b6f99e9": {"slot=10:00", "slot=11:30", "x", "slot=10:00:x", "slot=11:30:x"},
              "848028634daa": {"(Intercept)"}}
    seen = set()
    for src in (D10, SLOT):
        proj, path = _copy(tmp_path, src)
        raw = {rid: json.loads(rec) for rid, rec in sqlite3.connect(path).execute("select result_id, record from typed_results")}
        for r in proj.results:
            seen.add(r.id)
            stored = proj.typed[r.id]
            assert stored["schema"] == "sx-typed-result/0.11-provisional"
            rec, how = proj.typed_record(r)
            assert how == "stored" and rec is not None
            assert json.dumps(tr._facts(rec), sort_keys=True) == json.dumps(tr._facts(stored), sort_keys=True)
            noted = set()
            old = {(e["effect_id"], e["hypothesis"]): e for e in stored["effects"]}
            for e in rec["effects"]:
                notes = [n for n in e.get("notes") or [] if OD01 in n]
                if notes:
                    noted.add(e["hypothesis"][5:])
                    o = old[(e["effect_id"], e["hypothesis"])]
                    assert o["estimand"] in notes[0] and "Numbers are unchanged" in notes[0]
                    assert e["estimand"] != o["estimand"]
            assert noted == expect[r.id], (r.id, noted)
            # the stored record itself is unchanged (in memory and in the file)
            assert stored == raw[r.id]
            assert {e["estimand"] for e in stored["effects"] if e["effect_id"] in ("coef.ols", "ratio.or.logistic")} \
                <= {GENERIC, "exp(B): odds of the modelled event per unit / vs the reference level"}
            if len(expect[r.id]) > 1:
                rep = reporting.render(r, "advanced", "technical", typed=rec)
                assert OD01 in rep.text(), r.id
    assert seen == set(expect)
    for f, sha in SHA.items():
        assert hashlib.sha256(f.read_bytes()).hexdigest() == sha, f


def test_A07_od01_report_gives_no_direction_verdict_for_basis_rows(tmp_path):
    """Report 'Interpretation' of the genuine v1.4.0 spline / polynomial results: a basis row is described as a basis
    column (no 'excludes the null value ... direction ... positive / negative'); a factor row keeps the ordinary
    interval line (positive control)."""
    from statexplore.analysis import reporting

    proj, _p = _copy(tmp_path, D10)
    for r in proj.results:
        rec, _how = proj.typed_record(r)
        sec = reporting.render(r, "advanced", "technical", typed=rec).sections["Interpretation"]
        call = "splines::ns(x, df = 2)" if r.id == "beb5d73842f3" else "poly(x, 2, raw = TRUE)"
        for k in (1, 2):
            line = sec.split(f"{call}{k}: ", 1)[1].split(f"{call}{k + 1}: " if k == 1 else "This is an", 1)[0]
            assert f"basis column {k} of 2 of {call}" in line and "direction of the estimate" not in line, line
        assert "g=b: the 95% interval" in sec, sec
