"""v1.7.0 fix2: findings of the independent final review (FINAL/REVIEW_FINAL.md), analysis side. Red on d5a6570c,
green after (docs/v1.7.0/WS_FIX2_NOTES.md).

* F-1: identification on a scale-free criterion (equilibrated, constraint-projected expected information; near-singular
  observed information) - the same verdict for every scaling and estimator;
* F-2: invariance / structural steps carry group B's verdict; no difference test from an inadmissible step; the
  sequence stops at the first unusable step; latent means gated on it;
* F-3: FIML with observed predictors follows lavaan's row rule (rows with all outcomes missing are kept and stated);
  withheld steps tabulate no statistics and no Wald tests;
* F-4 / F-5 / F-8 / F-9 (analysis part) / F-10 / F-11 and the privacy items H-1 / H-2.
Synthetic data only."""
from __future__ import annotations

import dataclasses
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.sem import SemOptions, SemRefused, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import invariance as I
from statexplore.analysis.sem import report as RP
from statexplore.core.importers import import_file

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "v170"
NI = RP.NOT_INTERPRETABLE
TWO_BY_TWO = "A =~ a1 + a2\nB =~ b1 + b2\nA ~~ 0*B\n"           # 4 free parameters per factor for 3 moments
ONE_BY_TWO = "A =~ a1 + a2\nb1 ~~ b1\n"


@pytest.fixture(scope="module")
def sess(tmp_path_factory):
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.worker import RWorker

    w = RWorker()
    w.start()
    try:
        yield RSession(w, tmp_path_factory.mktemp("fx2"))
    finally:
        w.stop()


def _fit(sess, path, text, **opts):
    res, _ = E.fit(sess, import_file(path), parse(text, SemOptions(**opts)))
    assert res.values["sem"]["state"] == "fitted", res.messages
    return res


# ---- F-1 ----------------------------------------------------------------------------------------------------------

@pytest.mark.r
@pytest.mark.parametrize("text", [TWO_BY_TWO, ONE_BY_TWO], ids=["two_by_two", "one_by_two"])
@pytest.mark.parametrize("scaling", ["unit_variance", "marker"])
@pytest.mark.parametrize("est", ["ML", "MLR"])
def test_FX2_F1_unidentified_model_flagged_under_every_scaling_and_estimator(sess, text, scaling, est):
    res = _fit(sess, FIX / "inputs" / "continuous.csv", text, scaling=scaling, estimator=est)
    c = res.values["sem"]
    ad = c["admissibility"]
    assert ad["identified"] is False and ad["interpretable"] is False, (ad["checks"], res.messages[:2])
    assert res.status.value == "warning" and res.messages[0].startswith(NI)
    assert "not identified" in res.messages[0]
    assert RP.not_interpretable(c)
    info = ad["information"]
    assert info["basis"] == "expected" and info["full_rank"] is False      # structural: exactly singular
    assert info["expected_ratio"] is not None and info["expected_ratio"] < 1e-12
    assert any(t.name.endswith("NOT INTERPRETABLE (see Admissibility)") for t in res.tables)


@pytest.mark.r
@pytest.mark.parametrize("scaling", ["unit_variance", "marker"])
def test_FX2_F1_identified_control_keeps_its_verdict(sess, scaling):
    res = _fit(sess, FIX / "inputs" / "continuous.csv", "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n", scaling=scaling)
    ad = res.values["sem"]["admissibility"]
    assert ad["interpretable"] is True and ad["identified"] is True
    assert ad["information"]["expected_ratio"] > 1e-3 and not ad["information"]["near_singular"]


def test_FX2_F1_information_check_criteria_are_scale_free():
    from statexplore.analysis.sem.cfa import NEAR_TOL, RANK_TOL, information_check

    full = {"eigen": [2.0, 1.0, 0.3], "nonpositive_diagonal": 0, "dim": 3, "projected": False}
    sing = dict(full, eigen=[2.0, 1.0, 2.0 * RANK_TOL / 10])
    near = dict(full, eigen=[2.0, 1.0, 2.0 * NEAR_TOL / 10])
    zero = dict(full, eigen=[], nonpositive_diagonal=1)
    assert information_check({"info_expected_eq": full, "info_observed_eq": full})["full_rank"] is True
    r = information_check({"info_expected_eq": sing, "info_observed_eq": full})
    assert r["full_rank"] is False and r["rank"] == 2
    r = information_check({"info_expected_eq": full, "info_observed_eq": near})
    assert r["full_rank"] is True and r["near_singular"] is True and "nearly singular" in r["near_reason"]
    assert information_check({"info_expected_eq": zero, "info_observed_eq": full})["full_rank"] is False
    # scaling all eigenvalues (units) changes nothing
    big = {k: dict(v, eigen=[x * 1e6 for x in v["eigen"]]) for k, v in (("info_expected_eq", sing),
                                                                         ("info_observed_eq", near))}
    r = information_check(big)
    assert r["full_rank"] is False and r["near_singular"] is True


# ---- F-2 ----------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def heywood_mg(tmp_path_factory):
    hb = pd.read_csv(FIX / "inputs_oracle" / "b06_heywood.csv")[["x1", "x2", "x3"]]
    rng = np.random.default_rng(170)
    f = rng.standard_normal(300)
    ga = pd.DataFrame({k: lam * f + np.sqrt(1 - lam * lam) * rng.standard_normal(300)
                       for k, lam in (("x1", .7), ("x2", .6), ("x3", .5))})
    ga["group"], hb["group"] = "A", "B"
    p = tmp_path_factory.mktemp("hey") / "hey_mg.csv"
    pd.concat([ga, hb], ignore_index=True).to_csv(p, index=False)
    return import_file(p)


@pytest.mark.r
def test_FX2_F2_inadmissible_steps_marked_and_no_difference_test(sess, heywood_mg):
    m = parse("F =~ x1 + x2 + x3", SemOptions(group="group"))
    r = I.run(sess, heywood_mg, m, I.InvarianceSpec(steps=("configural", "metric", "scalar")))
    c = r.values[I.KIND]
    assert all(s["interpretable"] is False for s in c["steps"])
    assert all("negative" in " ".join(s["admissibility"]["reasons"]).lower() or
               "heywood" in " ".join(s["admissibility"]["reasons"]).lower() for s in c["steps"])
    assert c["sequence"]["step"] == "configural" and c["sequence"]["index"] == 0
    for k in c["comparisons"]:
        assert k["available"] is False and k.get("chisq_diff") is None and k.get("pvalue") is None, k
    assert r.status.value == "warning" and r.messages[0].startswith(NI)
    assert c["latent_means"]["available"] is False
    seq = next(t for t in r.tables if t.name == "Invariance sequence")
    assert all(NI in row[-1] for row in seq.rows)
    assert "stops at the configural step" in seq.notes
    cmp = next(t for t in r.tables if t.name == "Nested comparisons")
    assert all(row[3] is None and row[5] is None and row[6] for row in cmp.rows)


@pytest.mark.r
def test_FX2_F2_admissible_sequence_unchanged(sess):
    ds = import_file(FIX / "inputs" / "continuous.csv")
    m = parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n", SemOptions(group="group"))
    r = I.run(sess, ds, m, I.InvarianceSpec(steps=("configural", "metric", "scalar")))
    c = r.values[I.KIND]
    assert all(s["interpretable"] is True for s in c["steps"]) and c["sequence"]["step"] is None
    assert all(k["available"] is True and isinstance(k["chisq_diff"], float) for k in c["comparisons"])
    assert not any(NI in x for x in r.messages)


def test_FX2_F2_sequence_stops_at_first_unusable_step():
    ok = {"name": "configural", "converged": True, "interpretable": True}
    bad = {"name": "metric", "converged": True, "interpretable": False,
           "admissibility": {"reasons": ["negative residual variance"]}}
    st = I._sequence_stop([ok, bad, dict(ok, name="scalar")])
    assert st["index"] == 1 and st["step"] == "metric" and "NOT INTERPRETABLE" in st["reason"]
    assert I._sequence_stop([ok, dict(ok, name="metric")])["index"] is None


# ---- F-3 ----------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def paths_missing(tmp_path_factory):
    d = pd.read_csv(FIX / "inputs" / "paths.csv")
    d.loc[0:19, "y"] = np.nan
    d.loc[20:39, ["m", "y"]] = np.nan
    d.loc[40:49, "x"] = np.nan
    p = tmp_path_factory.mktemp("p2") / "p2_data.csv"
    d.to_csv(p, index=False)
    return p, len(d)


@pytest.mark.r
@pytest.mark.parametrize("est", ["ML", "MLR"])
@pytest.mark.parametrize("text,lost,kept_without_outcome", [("m ~ a*x\ny ~ b*m + cp*x\nind := a*b", 10, 20),
                                                            ("y ~ x + m", 30, 20)], ids=["mediation", "single"])
def test_FX2_F3_fiml_follows_lavaan_row_rule_and_states_it(sess, paths_missing, est, text, lost, kept_without_outcome):
    """lavaan 0.7-4, missing = "ml", fixed.x: rows with a missing exogenous predictor are deleted (mediation: x, 10
    rows; single outcome: x and m are exogenous, 30 rows); rows whose outcomes are all missing are kept (20 each)."""
    p, n = paths_missing
    ds = import_file(p)
    tc = tuple(v for v in ("x", "m", "y") if ds.var(v).is_categorical)
    res, _ = E.fit(sess, ds, parse(text, SemOptions(estimator=est, missing="fiml", treat_continuous=tc)))
    c = res.values["sem"]
    assert c["state"] == "fitted" and res.status.value in ("ok", "warning"), res.messages[:2]
    assert c["sample"]["analysis_n"] == n - lost == sum(c["sample"]["nobs"]) == res.n_used     # lavaan's own N
    reasons = " ".join(c["preflight"]["reasons"])
    assert f"{lost} rows with a missing exogenous predictor" in reasons
    disc = next(x for x in res.messages if x.startswith("FIML sample"))
    assert f"analysis N {n - lost}" in disc and "missing exogenous predictor" in disc
    assert f"includes {kept_without_outcome} rows whose endogenous variables are all missing" in reasons
    assert "endogenous variables are all missing" in disc
    nar = RP.narrative(res, None)
    assert f"Analysis N = {n - lost}" in nar and "missing exogenous predictor" in nar


@pytest.mark.r
def test_FX2_F3_withheld_steps_tabulate_no_statistics_or_wald(sess, monkeypatch):
    d = pd.read_csv(FIX / "inputs_oracle" / "d04_groups.csv")
    ds = import_file(FIX / "inputs_oracle" / "d04_groups.csv")
    grp = [c for c in d.columns if c.lower().startswith("g")][0]
    orig = E.prepare

    def short(ds_, model):                    # the preflight sample loses one row: every step mismatches
        b, view, pre = orig(ds_, model)
        return b, view, dataclasses.replace(pre, case_rows=pre.case_rows[1:])

    monkeypatch.setattr(E, "prepare", short)
    m = parse("X =~ x1 + x2 + x3\nY =~ y1 + y2 + y3\nY ~ X\n", SemOptions(group=grp, group_equal=("loadings",)))
    r = I.run(sess, ds, m, I.InvarianceSpec(family="structural", steps=I.STRUCTURAL_STEPS))
    c = r.values[I.KIND]
    assert r.status.value == "failed" and all(s["sample_mismatch"] for s in c["steps"])
    seq = r.tables[0]
    assert all(all(v is None for v in row[3:10]) and row[-1].startswith("withheld") for row in seq.rows)
    assert all(k["available"] is False and k.get("chisq_diff") is None for k in c["comparisons"])
    wald = next(t for t in r.tables if t.name == "Structural paths: Wald tests")
    assert wald.rows and all(row[1] is None and row[3] is None for row in wald.rows)
    assert "withheld" in wald.notes


# ---- F-4 / F-5 / F-8 / F-10 / F-11 ---------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def heywood(sess):
    return _fit(sess, FIX / "inputs_oracle" / "b06_heywood.csv", "F =~ x1 + x2 + x3", scaling="unit_variance")


@pytest.fixture(scope="module")
def nonconv(sess):
    return _fit(sess, FIX / "inputs" / "continuous.csv", "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n", iter_max=2)


@pytest.mark.r
def test_FX2_F5_every_table_of_a_flagged_fit_carries_the_verdict(heywood):
    for t in heywood.tables:
        assert NI in t.name or NI in (t.notes or "") or "NOT interpretable" in (t.notes or ""), t.name


@pytest.mark.r
def test_FX2_F8_modification_refused_from_unusable_fit(nonconv, heywood):
    from statexplore.analysis.sem import modindex as MI
    from statexplore.analysis.sem.state import SemSlot

    from statexplore.analysis.sem.model import SemModel

    for res, rel in ((nonconv, "inputs/continuous.csv"), (heywood, "inputs_oracle/b06_heywood.csv")):
        c = res.values["sem"]
        assert MI.not_usable(res)
        ds = import_file(FIX / rel)
        slot = SemSlot(SemModel.from_dict(c["model"]))
        assert slot.record_fit(res, ds) and slot.result_status(res, ds).current
        rows = ((c["blocks"].get("modindices") or {}).get("rows") or [])
        row = rows[0] if rows else {"lhs": "x1", "op": "~~", "rhs": "x2", "group": 1}
        with pytest.raises(SemRefused) as e:
            MI.apply_modification(slot, res, ds, row, confirmed=True)
        assert e.value.rid == "sem.cfa.modification_not_interpretable"


@pytest.mark.r
def test_FX2_F10_xlsx_verdict_on_every_result_sheet(heywood, tmp_path):
    import openpyxl

    from statexplore.export.exporters import write_xlsx

    p = tmp_path / "h.xlsx"
    write_xlsx([heywood], p)
    wb = openpyxl.load_workbook(p)
    for ws in wb.worksheets:
        txt = " ".join(str(x.value) for row in ws.iter_rows() for x in row if x.value is not None)
        assert NI in txt, ws.title


@pytest.mark.r
def test_FX2_F4_declared_cluster_variable_gets_a_specific_notice(sess):
    from statexplore.core.variables import Role

    ds = import_file(FIX / "inputs" / "continuous.csv")
    ds.set_variable_field("group", "role", Role.CLUSTER)
    res, _ = E.fit(sess, ds, parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"))
    note = next(x for x in res.messages if x.startswith("Design: the dataset declares group as a cluster variable"))
    assert "independent observations" in note
    assert any(note in x for x in RP.assumptions(res.values["sem"]))


@pytest.mark.r
def test_FX2_F11_saved_view_has_no_session_temp_path(heywood):
    from statexplore.analysis.sem.rviews import DATA_LINE, neutral_data_path, views

    v = views(heywood)
    for key in ("complete", "visualization"):
        text = v[key].text
        assert DATA_LINE.search(text)                                   # the in-app view: exact, runnable path
        saved = neutral_data_path(text)
        line = next(x for x in saved.splitlines() if x.startswith("sx_data_file <- "))
        assert line.startswith('sx_data_file <- "data.csv"')
        assert "statexplore_" not in saved and not re.search(r"[A-Za-z]:[\\/]", saved)
        assert "sx_input_sha256 <- " in saved                           # the input check stays


# ---- privacy (H-1 / H-2) --------------------------------------------------------------------------------------------

HOST = re.compile(r"[A-Za-z]:\\|[A-Za-z]:/(?!/)|/mnt/[a-z]/|\\Users\\|/home/|sx_v1\d\d_work", re.I)


def test_FX2_privacy_lock_notes_and_tests_have_no_host_work_paths():
    files = [ROOT / "r" / "packages_v170_additions.lock.json", *sorted((ROOT / "docs" / "v1.7.0").glob("WS_*_NOTES.md")),
             ROOT / "tests" / "test_v170_res_stress.py", ROOT / "tests" / "test_v170_sem_infra.py",
             ROOT / "tests" / "test_v170_oracle.py", ROOT / "tools" / "oracle170" / "common.py",
             ROOT / "tools" / "oracle170" / "regen_fixtures.py"]
    bad = {}
    for p in files:
        text = "\n".join(x for x in p.read_text(encoding="utf-8").splitlines() if " not in " not in x)  # assertions
        hits = [m.group(0) for m in HOST.finditer(text) if not text[max(0, m.start() - 6):m.start()].endswith("http")]
        if hits:
            bad[p.name] = hits[:3]
    assert not bad, bad


# ---- re-review F-13 / F-14 -------------------------------------------------------------------------------------------

MED = "m ~ a*x\ny ~ b*m + cp*x\nind := a*b"


@pytest.mark.r
@pytest.mark.parametrize("case", ["complete_listwise", "modified_fiml"])
def test_FX2_F13_singular_robust_vcov_flagged_with_its_true_reason(sess, paths_missing, case):
    """paths.csv has 8 distinct rows: the MLR sandwich 'meat' is rank deficient while the information is fine."""
    p = FIX / "inputs" / "paths.csv" if case == "complete_listwise" else paths_missing[0]
    ds = import_file(p)
    tc = tuple(v for v in ("x", "m", "y") if ds.var(v).is_categorical)
    res, _ = E.fit(sess, ds, parse(MED, SemOptions(estimator="MLR", missing="listwise" if case.startswith("complete")
                                                   else "fiml", treat_continuous=tc)))
    c = res.values["sem"]
    ad = c["admissibility"]
    assert ad["identified"] is True and ad["information"]["full_rank"] is True       # not an identification issue
    assert ad["standard_errors_usable"] is False and ad["interpretable"] is False
    assert "not identified" not in " ".join(ad["reasons"])
    assert "sem.cfa.se_unreliable" in " ".join(ad["reasons"]) and "robust (sandwich)" in " ".join(ad["reasons"])
    se_chk = next(k for k in ad["checks"] if k["check"] == "standard errors")
    assert se_chk["ok"] is False
    free = [q for q in c["parameters"] if q["free"] or q["op"] == ":="]
    assert all(q["se"] is None and q["pvalue"] is None and q["ci_lower"] is None for q in free)
    assert all(isinstance(q["est"], (int, float)) for q in free)                            # estimates kept
    assert res.messages[0].startswith(NI) and "Standard errors unreliable" in res.messages[0]


@pytest.mark.r
def test_FX2_F13_ml_control_has_usable_standard_errors(sess, paths_missing):
    ds = import_file(paths_missing[0])
    tc = tuple(v for v in ("x", "m", "y") if ds.var(v).is_categorical)
    res, _ = E.fit(sess, ds, parse(MED, SemOptions(estimator="ML", missing="fiml", treat_continuous=tc)))
    ad = res.values["sem"]["admissibility"]
    assert ad["standard_errors_usable"] is True and ad["interpretable"] is True


def test_FX2_F14_preflight_covariance_check_is_scale_free(tmp_path):
    d = pd.read_csv(FIX / "inputs" / "continuous.csv")
    d["a1"] = d["a1"] * 1000
    d["b3"] = d["b3"] / 1000
    p = tmp_path / "rescaled.csv"
    d.to_csv(p, index=False)
    _b, _v, pre = E.prepare(import_file(p), parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"))
    assert not pre.blocked, [i.detail for i in pre.blockers()]
    assert all(x["status"] == "positive definite" for x in pre.covariance)
    # an exact linear dependency is still refused, whatever the units
    d["b3"] = d["a1"] / 1000 + d["a2"]
    d.to_csv(p, index=False)
    _b, _v, pre = E.prepare(import_file(p), parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"))
    assert "sem.data.not_positive_definite" in {i.rid for i in pre.blockers()}


# ---- re-review 2: F-15 / F-16 / line-break names ---------------------------------------------------------------------

@pytest.mark.r
def test_FX2_F15_se_unreliable_withholds_ses_in_every_block(sess):
    ds = import_file(FIX / "inputs" / "paths.csv")
    tc = tuple(v for v in ("x", "m", "y") if ds.var(v).is_categorical)
    res, _ = E.fit(sess, ds, parse(MED, SemOptions(estimator="MLR", treat_continuous=tc)))
    c = res.values["sem"]
    assert c["admissibility"]["standard_errors_usable"] is False
    eff = c["blocks"]["defined_effects"]["effects"]
    assert eff and all(r["se"] is None and r["ci_lower"] is None and r["pvalue"] is None for r in eff)
    assert all(r["est"] is not None for r in eff)
    for typ, rows in c["blocks"]["std_solution"].items():
        assert rows and all(r["se"] is None and r["ci_lower"] is None for r in rows), typ
    tab = next(t for t in res.tables if t.name == "Defined effects")
    i = tab.columns.index("se")
    assert all(row[i] is None for row in tab.rows)


@pytest.mark.r
def test_FX2_F16_numerical_conditioning_is_not_called_non_identification(sess, tmp_path):
    d = pd.read_csv(FIX / "inputs" / "continuous.csv")
    d["a1"] = d["a1"] * 1e4
    d["b3"] = d["b3"] / 1e4
    p = tmp_path / "rescaled_1e8.csv"
    d.to_csv(p, index=False)
    # v1.7.1 successor (workstream pre, AUD170-002): these units are now fitted correctly, so the numerical failure
    # itself no longer occurs; the rule for its text is checked on the same result with a failed spectrum
    from types import SimpleNamespace

    from statexplore.analysis.sem.cfa import admissibility

    res = _fit(sess, p, "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n")
    c = res.values["sem"]
    ref = _fit(sess, FIX / "inputs" / "continuous.csv", "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n").values["sem"]
    assert c["admissibility"]["interpretable"] is True
    assert c["fit"]["chisq"] == pytest.approx(ref["fit"]["chisq"], rel=1e-8)
    c["blocks"]["admissibility"]["info_observed_eq"]["eigen"][-1] = -0.2
    ad = admissibility(c, SimpleNamespace(model=parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n")))
    assert ad["interpretable"] is False and ad["identified"] is True and ad["information"]["full_rank"] is True
    text = " ".join(ad["reasons"])
    assert "Numerical problem" in text and "Rescale the variables" in text and "not identified" not in text


def test_FX2_line_break_names_never_become_r_lines():
    from statexplore.analysis.sem.rviews import _one_line
    from statexplore.analysis.sem.state import SemSlot

    bad = 'M1\nsystem("echo x")\r tail'
    assert "\n" not in _one_line(bad) and "\r" not in _one_line(bad) and " " not in _one_line(bad)
    d = SemSlot(parse("A =~ a1 + a2 + a3\n")).to_dict()
    d["name"] = bad
    s = SemSlot.from_dict(d)
    assert "\n" not in s.name and s.name.startswith("M1 system(")
