"""Alpha.5 corrective workstream WS-C: screening identity and records, count and survey screening, survey rank tests,
Guided Assistant intent, and AMD families / multiplicity / validation.

Every test name starts with the finding / requirement it covers (EXT-A4-05, EXT-A4-06, EXT-A4-10, EXT-A4-11, REQ-01..05).
"""
from __future__ import annotations

import copy
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import multiplicity as M  # noqa: E402
from statexplore.analysis import screening as S  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402

TOL = 1e-10


def _load(tmp_path, df, name="d.csv", **measures):
    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for k, v in measures.items():
        ds.set_variable_field(k, "measure", v)
    return ds


@pytest.fixture
def mixed(tmp_path):
    rng = np.random.default_rng(11)
    n = 160
    x = rng.normal(size=n)
    g = rng.choice(["a", "b"], n)
    c3 = rng.choice(["p", "q", "r"], n)
    y = 0.5 * x + 0.4 * (g == "b") + rng.normal(size=n)
    ev = np.where(rng.uniform(size=n) < 1 / (1 + np.exp(-(0.9 * x))), "yes", "no")
    cnt = rng.poisson(np.exp(0.3 + 0.4 * x + 0.3 * (g == "b")))
    df = pd.DataFrame({"y": y, "x": x, "g": g, "c3": c3, "ev": ev, "cnt": cnt})
    df.loc[[3, 9], "x"] = np.nan
    return _load(tmp_path, df, g="nominal", c3="nominal", ev="nominal", cnt="continuous"), df


def _hyp(res, pred):
    return next(h for h in res.values["screening"]["hypotheses"] if h["predictor"] == pred)


# ================================================================ EXT-A4-05: hypothesis / family / run identity

def test_ext_a4_05_event_reference_direction_design_change_the_identity(mixed):
    ds, _ = mixed
    base = S.ScreeningSpec("ev", ["x", "g"], event="yes", references={"g": "a"})
    variants = {
        "event": S.ScreeningSpec("ev", ["x", "g"], event="no", references={"g": "a"}),
        "direction": S.ScreeningSpec("ev", ["x", "g"], event="yes", references={"g": "a"}, alternative="greater"),
        "survey": S.ScreeningSpec("ev", ["x", "g"], event="yes", references={"g": "a"}, design="survey",
                                  survey={"weight": None, "psu": "c3", "strata": None}),
    }
    t0 = S.plan(ds, base)
    f0 = S.family_id(base, t0)
    assert f0.startswith("fam-v2-") and len(set(S.plan_identity(t0))) == 2
    for what, sp in variants.items():
        t1 = S.plan(ds, sp)
        assert [t.key for t in t1][:1] == [t.key for t in t0][:1] or what == "survey"   # readable key unchanged
        assert S.plan_identity(t1) != S.plan_identity(t0), what
        assert S.family_id(sp, t1) != f0, what
    # the reference category of a categorical predictor (logistic) changes that hypothesis only
    sp = S.ScreeningSpec("ev", ["x", "g"], event="yes", references={"g": "b"}, methods={"bin_cat": "logistic"})
    t1 = S.plan(ds, sp)
    t0b = S.plan(ds, S.ScreeningSpec("ev", ["x", "g"], event="yes", references={"g": "a"},
                                     methods={"bin_cat": "logistic"}))
    assert t1[0].hypothesis_id == t0b[0].hypothesis_id and t1[1].hypothesis_id != t0b[1].hypothesis_id
    # the legacy (alpha.4) family id could not tell the event apart: the defect this corrects
    assert S.legacy_family_id(base, t0) == S.legacy_family_id(variants["event"], S.plan(ds, variants["event"]))


def test_ext_a4_05_effective_values_only(mixed):
    """The identity records EFFECTIVE values: an omnibus test is two-sided whatever was asked, and a chi-square test
    does not depend on the event category."""
    ds, _ = mixed
    a = S.plan(ds, S.ScreeningSpec("ev", ["c3"], event="yes"))[0]
    b = S.plan(ds, S.ScreeningSpec("ev", ["c3"], event="no", alternative="greater"))[0]
    assert a.method == b.method == "chisq" and a.event is None and b.alternative == "two.sided"
    assert a.hypothesis_id == b.hypothesis_id


def test_ext_a4_05_gui_refuses_a_plan_changed_after_confirmation(qtbot, mixed, monkeypatch):
    """Changing the event after confirmation keeps the readable keys but changes the hypotheses: refused."""
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core.project import Project
    from statexplore.gui.pages.screening import ScreeningPage
    from statexplore.gui.state import AppState

    ds, _ = mixed
    st = AppState()
    ran = []
    st.run_r = lambda fn, done, err: ran.append(fn)
    page = ScreeningPage(st)
    qtbot.addWidget(page)
    st.set_project(Project(ds))
    page.outcome.setCurrentIndex(page.outcome.findData("ev"))
    page.pred_sel.set_selected(["x"])
    assert page._preview()
    page.confirm.setChecked(True)
    msgs = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: msgs.append(a[2]))
    page.event_combo.blockSignals(True)                       # a change that bypasses the invalidation signal
    page.event_combo.setCurrentIndex(1 - page.event_combo.currentIndex())
    page.event_combo.blockSignals(False)
    page._run()
    assert not ran and msgs and "plan changed" in msgs[0]


# ================================================================ EXT-A4-06: complete, valid records

def _rows_for(ds, spec, tests, rng_seed=0):
    """Plausible R rows (Pearson / Welch) computed in Python for finalize() tests."""
    from scipy import stats as st

    out = []
    for t in tests:
        if not t.evaluated:
            continue
        stat, df1 = 2.5, 40.0
        lp = math.log(2) + st.t(df1).logsf(abs(stat))
        out.append({"key": t.key, "predictor": t.predictor, "method": t.method, "n": 42.0, "n_missing": 0.0,
                    "n_base": 42.0, "alternative": t.alternative, "effect_name": "r", "effect": 0.3,
                    "ci_low": 0.1, "ci_high": 0.5, "ci_method": "", "statistic_name": "t" if t.method == "pearson"
                    else "t", "statistic": stat, "df1": df1, "df2": None, "p": math.exp(lp), "log_p": lp,
                    "diagnostics": "", "failure": ""})
    return out


def test_ext_a4_06_duplicate_or_unknown_rows_reject_the_run(mixed):
    ds, _ = mixed
    spec = S.ScreeningSpec("y", ["x", "cnt"])
    tests = S.plan(ds, spec)
    rows = _rows_for(ds, spec, tests)
    rec = S.finalize(ds, spec, tests, rows, n_base=42)
    assert rec["counts"]["valid"] == 2 and rec["family"]["complete"] and not S.validate_record(rec)
    with pytest.raises(S.ScreeningError, match="duplicate"):
        S.finalize(ds, spec, tests, rows + [dict(rows[0])], n_base=42)
    bad = dict(rows[0], key="screen:y~zzz:pearson")
    with pytest.raises(S.ScreeningError, match="unplanned"):
        S.finalize(ds, spec, tests, [bad, rows[1]], n_base=42)


@pytest.mark.parametrize("mutation, phrase", [
    (dict(statistic_name="z"), "not a pearson statistic"),
    (dict(df1=None), "degrees-of-freedom"),
    (dict(effect=1.7), "outside"),
    (dict(n=2.0), "n >= 3"),
    (dict(n_missing=5.0), "does not equal"),
    (dict(statistic=None), "statistic is missing"),
    (dict(log_p=-0.5), "does not follow"),
    (dict(alternative="greater"), "alternative"),
    (dict(method="spearman"), "method"),
])
def test_ext_a4_06_incomplete_rows_fail_and_are_not_adjusted(mixed, mutation, phrase):
    ds, _ = mixed
    spec = S.ScreeningSpec("y", ["x", "cnt"], adjust="bonferroni")
    tests = S.plan(ds, spec)
    rows = _rows_for(ds, spec, tests)
    if "log_p" in mutation:
        mutation = dict(mutation, p=math.exp(mutation["log_p"]))
    rows[0].update(mutation)
    rec = S.finalize(ds, spec, tests, rows, n_base=42)
    h = rec["hypotheses"][0]
    assert h["status"] == "failed" and phrase in h["failure"] and "incomplete or inconsistent" in h["failure"]
    assert h["p_adj"] is None and h["log_p"] is None
    f = rec["family"]
    assert (f["m"], f["m_valid"], f["m_planned"], f["complete"]) == (1, 1, 2, False)
    assert rec["counts"] == {"planned": 2, "evaluated": 2, "valid": 1, "failed": 1, "refused": 0}
    assert "INCOMPLETE" in S.display_table(rec).notes
    assert not S.validate_record(rec)


def test_ext_a4_06_stored_record_validation(mixed):
    ds, _ = mixed
    spec = S.ScreeningSpec("y", ["x", "cnt"])
    tests = S.plan(ds, spec)
    rec = S.finalize(ds, spec, tests, _rows_for(ds, spec, tests), n_base=42)
    assert S.validate_record(rec) == []
    mutations = {
        "duplicate hypothesis": lambda r: r["hypotheses"].append(copy.deepcopy(r["hypotheses"][0])),
        "changed p": lambda r: r["hypotheses"][0].update(p=0.5, log_p=math.log(0.5)),
        "changed adjusted p": lambda r: r["hypotheses"][1].update(log_p_adj=-0.01),
        "changed m": lambda r: r["family"].update(m=5),
        "changed identity": lambda r: r["hypotheses"][0]["identity"].update(alternative="less"),
        "changed family id": lambda r: r["family"].update(id="fam-v2-0"),
        "counts": lambda r: r["counts"].update(valid=1),
        "member missing": lambda r: r["family"]["members"].pop(),
        "excluded with p_adj": lambda r: r["hypotheses"][0].update(status="failed"),
    }
    for what, mut in mutations.items():
        r = copy.deepcopy(rec)
        mut(r)
        assert S.validate_record(r), what
    # transfer refuses an inconsistent record
    from statexplore.core.schema import AnalysisResult, EngineInfo

    res = AnalysisResult(kind="screening", title="t", engine=EngineInfo(engine="R", version="x"), script="",
                         inputs={})
    res.values["screening"] = copy.deepcopy(rec)
    assert S.transfer_payload(res, ["x"])["provenance"]["family_id"] == rec["family"]["id"]
    res.values["screening"]["family"]["m"] = 9
    with pytest.raises(S.ScreeningError, match="not consistent"):
        S.transfer_payload(res, ["x"])


def test_ext_a4_06_legacy_records_stay_viewable(mixed):
    """An alpha.4 (sx-screening/1) record without hypothesis ids validates as LEGACY and is labelled."""
    ds, _ = mixed
    spec = S.ScreeningSpec("y", ["x", "cnt"])
    tests = S.plan(ds, spec)
    rec = S.finalize(ds, spec, tests, _rows_for(ds, spec, tests), n_base=42)
    old = copy.deepcopy(rec)
    old["schema"] = "sx-screening/1"
    old["family"]["id"] = S.legacy_family_id(spec, tests)
    for h in old["hypotheses"]:
        h.pop("hypothesis_id"), h.pop("identity")
    for k in ("member_ids", "m_planned", "m_valid", "complete", "identity_version", "design", "incomplete_policy"):
        old["family"].pop(k)
    old.pop("run")
    assert S.validate_record(old) == [] and "alpha.4" in S.legacy_note(old)
    S.display_table(old), S.family_table(old)


@pytest.mark.r
def test_ext_a4_05_06_end_to_end_record_is_bound_and_valid(mixed, r_session):
    ds, _ = mixed
    spec = S.ScreeningSpec("ev", ["x", "g", "c3"], event="yes", references={"g": "a"}, alternative="greater",
                           methods={"bin_cat": "logistic"})
    res, _ = S.run(r_session, ds, spec)
    rec = res.values["screening"]
    assert S.validate_record(rec) == []
    assert rec["run"]["bound"] and rec["run"]["view_id"] == res.values["analysis_provenance"]["view_id"]
    assert rec["family"]["id"] == S.family_id(spec, S.plan(ds, spec)) and rec["family"]["complete"]
    assert [h["alternative"] for h in rec["hypotheses"]] == ["greater", "greater", "two.sided"]
    res2, _ = S.run(r_session, ds, S.ScreeningSpec("ev", ["x", "g", "c3"], event="no", references={"g": "a"},
                                                   alternative="greater", methods={"bin_cat": "logistic"}))
    rec2 = res2.values["screening"]
    assert rec2["family"]["id"] != rec["family"]["id"] and rec2["run"]["id"] != rec["run"]["id"]
    assert _hyp(res2, "x")["effect"] == pytest.approx(1 / _hyp(res, "x")["effect"], rel=1e-8)


# ================================================================ REQ-02: count screening

@pytest.mark.r
def test_req_02_count_screening_matches_direct_glm(mixed, r_session):
    ds, df = mixed
    spec = S.ScreeningSpec("cnt", ["x", "g", "c3"], outcome_kind="count", references={"g": "a", "c3": "p"})
    tests = S.plan(ds, spec)
    assert [t.pair_type for t in tests] == ["count_cont", "count_bin", "count_cat"]
    assert all(t.method == "poisson" for t in tests) and "ratio of expected counts" in tests[0].estimand
    out = {}
    for meth in ("poisson", "nb2", "quasipoisson"):
        sp = S.ScreeningSpec("cnt", ["x", "g", "c3"], outcome_kind="count", references={"g": "a", "c3": "p"},
                             methods={k: meth for k in ("count_cont", "count_bin", "count_cat")})
        res, _ = S.run(r_session, ds, sp)
        assert S.validate_record(res.values["screening"]) == []
        out[meth] = res
    a = lambda n: ds.var(n).alias  # noqa: E731
    ref = r_session.worker.run(
        f"d <- dat[!is.na(dat${a('x')}) & !is.na(dat${a('cnt')}), ]\n"
        "ctl <- glm.control(epsilon = 1e-11, maxit = 200)\n"
        f"p1 <- glm(d${a('cnt')} ~ d${a('x')}, family = poisson, control = ctl)\n"
        f"q1 <- glm(d${a('cnt')} ~ d${a('x')}, family = quasipoisson, control = ctl)\n"
        "phi <- sum(residuals(q1, 'pearson')^2) / df.residual(q1)\n"
        "sq <- summary(q1, dispersion = phi)$coefficients\n"
        f"e <- dat[!is.na(dat${a('c3')}), ]\n"
        f"p3 <- glm(e${a('cnt')} ~ e${a('c3')}, family = poisson, control = ctl)\n"
        f"p0 <- glm(e${a('cnt')} ~ 1, family = poisson, control = ctl)\n"
        "sx_result <- list(b = coef(p1)[[2]], z = summary(p1)$coefficients[2, 3],\n"
        "  tq = sq[2, 3], dfq = df.residual(q1), lr = 2 * (logLik(p3)[1] - logLik(p0)[1]))").result
    h = _hyp(out["poisson"], "x")
    assert h["effect"] == pytest.approx(math.exp(ref["b"]), rel=1e-8)
    assert h["statistic"] == pytest.approx(ref["z"], rel=1e-8) and h["statistic_name"] == "z (Wald)"
    hq = _hyp(out["quasipoisson"], "x")
    assert hq["statistic"] == pytest.approx(ref["tq"], rel=1e-8) and hq["df1"] == ref["dfq"]
    h3 = _hyp(out["poisson"], "c3")
    assert h3["statistic_name"] == "LR chi-square" and h3["statistic"] == pytest.approx(ref["lr"], rel=1e-8)
    assert _hyp(out["nb2"], "x")["status"] in ("valid", "failed")        # NB2 may sit at its Poisson boundary
    if _hyp(out["nb2"], "x")["status"] == "failed":
        assert "boundary" in _hyp(out["nb2"], "x")["failure"]


def test_req_02_count_kind_is_declared_and_validated(tmp_path):
    df = pd.DataFrame({"y": [0, 1, 2.5, 3, 0, 1], "x": [1.0, 2, 3, 4, 5, 6], "z": [0, 0, 0, 0, 0, 0]})
    ds = _load(tmp_path, df, z="continuous")
    with pytest.raises(S.ScreeningError, match="whole numbers"):
        S.plan(ds, S.ScreeningSpec("y", ["x"], outcome_kind="count"))
    with pytest.raises(S.ScreeningError, match="every count is 0"):
        S.plan(ds, S.ScreeningSpec("z", ["x"], outcome_kind="count"))
    t, = S.plan(ds, S.ScreeningSpec("y", ["x"]))                      # not declared: continuous outcome
    assert t.pair_type == "cont_cont"


@pytest.mark.r
def test_req_02_count_infinite_estimate_is_refused(tmp_path, r_session):
    df = pd.DataFrame({"y": [0, 0, 0, 0, 1, 3, 2, 4, 0, 5], "g": ["a"] * 4 + ["b"] * 6,
                       "x": [1.0, 2, 3, 4, 5, 5, 5, 5, 0.5, 5]})
    ds = _load(tmp_path, df, g="nominal", y="continuous")
    res, _ = S.run(r_session, ds, S.ScreeningSpec("y", ["g", "x"], outcome_kind="count"))
    hg, hx = _hyp(res, "g"), _hyp(res, "x")
    assert hg["status"] == "failed" and "infinite estimate" in hg["failure"]
    assert hx["status"] == "failed" and "infinite estimate" in hx["failure"]
    assert res.values["screening"]["family"]["complete"] is False


# ================================================================ REQ-02 / REQ-04: survey screening and rank tests

@pytest.fixture
def svy(tmp_path):
    rng = np.random.default_rng(23)
    rows = []
    for h in range(1, 5):
        for c in range(1, 6):
            u = rng.normal(0, 0.5)
            for _ in range(rng.integers(6, 12)):
                x = rng.normal()
                g = rng.choice(["ctl", "trt"])
                k = rng.choice(["a", "b", "c"])
                y = 1 + 0.4 * x + 0.5 * (g == "trt") + u + rng.normal()
                ev = "yes" if rng.uniform() < 1 / (1 + math.exp(-(0.7 * x))) else "no"
                rows.append((h, h * 10 + c, rng.uniform(0.5, 3.0), x, y, g, k, ev,
                             int(rng.poisson(math.exp(0.2 + 0.3 * x)))))
    df = pd.DataFrame(rows, columns=["stratum", "psu", "w", "x", "y", "g", "k", "ev", "cnt"])
    df.loc[[2, 17, 30], "y"] = np.nan
    ds = _load(tmp_path, df, g="nominal", k="nominal", ev="nominal", cnt="continuous")
    return ds, df


SVY = {"weight": "w", "psu": "psu", "strata": "stratum", "fpc": None, "nest": True, "lonely_psu": "fail"}


@pytest.mark.r
def test_req_02_survey_screening_matches_direct_survey_calls(svy, r_session):
    ds, df = svy
    spec = S.ScreeningSpec("y", ["x", "g", "k"], design="survey", survey=SVY, references={"g": "ctl", "k": "a"})
    tests = S.plan(ds, spec)
    assert [t.method for t in tests] == ["svy_slope", "svy_meandiff", "svy_wald"]
    res, _ = S.run(r_session, ds, spec)
    rec = res.values["screening"]
    assert S.validate_record(rec) == [] and rec["family"]["design"]["design"] == "survey"
    assert rec["counts"]["valid"] == 3 and "survey" in res.engine.packages
    a = lambda n: ds.var(n).alias  # noqa: E731
    ref = r_session.worker.run(
        "library(survey)\n"
        f"des <- svydesign(ids = ~{a('psu')}, strata = ~{a('stratum')}, weights = ~{a('w')}, nest = TRUE, data = dat)\n"
        f"s1 <- subset(des, !is.na({a('y')}) & !is.na({a('x')}))\n"
        f"f1 <- svyglm({a('y')} ~ {a('x')}, s1)\n"
        f"f2 <- svyglm({a('y')} ~ {a('g')}, subset(des, !is.na({a('y')})))\n"
        f"f3 <- svyglm({a('y')} ~ {a('k')}, subset(des, !is.na({a('y')})))\n"
        f"w3 <- regTermTest(f3, ~{a('k')})\n"
        "sx_result <- list(b1 = coef(f1)[[2]], t1 = summary(f1)$coefficients[2, 3], df1 = df.residual(f1),\n"
        "  b2 = coef(f2)[[2]], t2 = summary(f2)$coefficients[2, 3], F3 = as.numeric(w3$Ftest), ddf3 = w3$ddf,\n"
        "  p3 = as.numeric(w3$p), n1 = nrow(s1))").result
    h1, h2, h3 = (_hyp(res, n) for n in ("x", "g", "k"))
    assert h1["effect"] == pytest.approx(ref["b1"], rel=1e-9) and h1["statistic"] == pytest.approx(ref["t1"], rel=1e-9)
    assert h1["df1"] == ref["df1"] and h1["n"] == ref["n1"]
    assert h2["effect"] == pytest.approx(ref["b2"], rel=1e-9) and h2["statistic"] == pytest.approx(ref["t2"], rel=1e-9)
    assert h3["statistic"] == pytest.approx(ref["F3"], rel=1e-9) and h3["df2"] == pytest.approx(ref["ddf3"])
    assert h3["p"] == pytest.approx(ref["p3"], rel=1e-8)
    # the estimand says population and the design is part of the hypothesis
    assert "population" in h1["estimand"] and h1["identity"]["design"] == "survey"


@pytest.mark.r
def test_req_02_survey_binary_count_and_rank_screening(svy, r_session):
    ds, _ = svy
    spec = S.ScreeningSpec("ev", ["x", "k"], design="survey", survey=SVY, event="yes")
    res, _ = S.run(r_session, ds, spec)
    hx, hk = _hyp(res, "x"), _hyp(res, "k")
    assert hx["method"] == "svy_logistic" and hx["effect_name"] == "odds ratio" and hx["status"] == "valid"
    assert hk["method"] == "svy_chisq" and hk["statistic_name"] == "F (Rao-Scott)" and hk["status"] == "valid"
    a = lambda n: ds.var(n).alias  # noqa: E731
    ref = r_session.worker.run(
        "library(survey)\n"
        f"des <- svydesign(ids = ~{a('psu')}, strata = ~{a('stratum')}, weights = ~{a('w')}, nest = TRUE, data = dat)\n"
        f"ch <- svychisq(~{a('ev')} + {a('k')}, des, statistic = 'F')\n"
        f"des <- update(des, e = as.integer({a('ev')} == 'yes'))\n"
        f"f <- svyglm(e ~ {a('x')}, des, family = quasibinomial())\n"
        "sx_result <- list(F = unname(ch$statistic), b = coef(f)[[2]])").result
    assert hk["statistic"] == pytest.approx(ref["F"], rel=1e-9)
    assert math.log(hx["effect"]) == pytest.approx(ref["b"], rel=1e-9)
    # counts with a survey design: design-based log-linear (quasi-Poisson) only
    rc, _ = S.run(r_session, ds, S.ScreeningSpec("cnt", ["x"], design="survey", survey=SVY, outcome_kind="count"))
    assert _hyp(rc, "x")["method"] == "svy_quasipoisson" and _hyp(rc, "x")["status"] == "valid"
    # design-based rank test (REQ-04) in screening
    rr, _ = S.run(r_session, ds, S.ScreeningSpec("y", ["g", "k"], design="survey", survey=SVY,
                                                 methods={"cont_bin": "svy_rank", "cont_cat": "svy_rank"},
                                                 references={"g": "ctl"}))
    hg, hk = _hyp(rr, "g"), _hyp(rr, "k")
    assert hg["statistic_name"] == "t (design-based rank)" and hk["statistic_name"] == "F (design-based rank)"
    ref = r_session.worker.run(
        "library(survey)\n"
        f"des <- svydesign(ids = ~{a('psu')}, strata = ~{a('stratum')}, weights = ~{a('w')}, nest = TRUE, data = dat)\n"
        f"r2 <- svyranktest({a('y')} ~ {a('g')}, subset(des, !is.na({a('y')})))\n"
        f"r3 <- svyranktest({a('y')} ~ {a('k')}, subset(des, !is.na({a('y')})))\n"
        "sx_result <- list(t = unname(r2$statistic), est = unname(r2$estimate), p2 = r2$p.value, p3 = r3$p.value)"
    ).result
    assert hg["statistic"] == pytest.approx(ref["t"], rel=1e-9) and hg["effect"] == pytest.approx(ref["est"], rel=1e-9)
    p2, p3 = (float(np.ravel(ref[k])[0]) for k in ("p2", "p3"))
    assert hg["p"] == pytest.approx(p2, rel=1e-8) and hk["p"] == pytest.approx(p3, rel=1e-8)


def test_req_02_survey_refusals(svy):
    ds, _ = svy
    with pytest.raises(S.ScreeningError, match="declared survey design"):
        S.plan(ds, S.ScreeningSpec("y", ["x"], design="survey"))
    with pytest.raises(S.ScreeningError, match="JKn|Fay|rscales|rho"):
        S.plan(ds, S.ScreeningSpec("y", ["x"], design="survey",
                                   survey={"replicate_weights": ["w"], "replicate_type": "JKn"}))
    with pytest.raises(S.ScreeningError, match="design variable"):
        S.plan(ds, S.ScreeningSpec("y", ["x", "w"], design="survey", survey=SVY))
    with pytest.raises(S.ScreeningError, match="never ignored"):
        S.plan(ds, S.ScreeningSpec("y", ["x"], survey=SVY))
    with pytest.raises(S.ScreeningError, match="compatible"):        # an ordinary method under a survey design
        S.plan(ds, S.ScreeningSpec("y", ["x"], design="survey", survey=SVY, methods={"cont_cont": "pearson"}))
    with pytest.raises(S.ScreeningError, match="paired"):
        S.plan(ds, S.ScreeningSpec("y", ["x"], design="paired"))


def _lumley_scott_two_group(df, ycol, gcol, ref, comp):
    """Independent Python evaluation of the Lumley-Scott design-based Wilcoxon test (2 groups) for a stratified
    with-replacement PSU design: estimated population mid-ranks, weighted least squares of the rank score on the group,
    influence functions, Taylor (between-PSU within-stratum) variance of their weighted total."""
    d = df[df[ycol].notna()].copy()
    w = d["w"].to_numpy(float)
    y = d[ycol].to_numpy(float)
    o = np.argsort(y, kind="stable")
    cum = np.cumsum(w[o]) - w[o] / 2
    rank = np.empty(len(y))
    rank[o] = cum
    rank = pd.Series(rank).groupby(y).transform("mean").to_numpy()          # R's ave() over tied values
    s = rank / w.sum()
    X = np.column_stack([np.ones(len(y)), (d[gcol] == comp).to_numpy(float)])
    XtWX = X.T @ (X * w[:, None])
    beta = np.linalg.solve(XtWX, X.T @ (w * s))
    e = s - X @ beta
    infn = (X * e[:, None]) @ np.linalg.inv(XtWX)
    z = infn * w[:, None]
    var = np.zeros((2, 2))
    for _h, part in pd.DataFrame(z, index=d.index).assign(h=d["stratum"], c=d["psu"]).groupby("h"):
        tot = part.groupby("c")[[0, 1]].sum().to_numpy()
        nh = len(tot)
        dev = tot - tot.mean(axis=0)
        var += nh / (nh - 1) * dev.T @ dev
    df_design = d["psu"].nunique() - d["stratum"].nunique()
    return beta[1], beta[1] / math.sqrt(var[1, 1]), df_design - 1


@pytest.mark.r
def test_req_04_survey_rank_workspace_matches_independent_formula(svy, r_session):
    from statexplore.analysis import survey as SV

    ds, df = svy
    d = SV.SurveyDesign(weight="w", psu="psu", strata="stratum", nest=True)
    res, _ = SV.run(r_session, ds, d, "rank", ["g"], outcome="y")
    tab = next(t for t in res.tables if t.name == "Design-based rank test")
    row = dict(zip(tab.columns, tab.rows[0]))
    est, t, dfree = _lumley_scott_two_group(df, "y", "g", "ctl", "trt")
    assert (row["reference"], row["comparison"]) == ("ctl", "trt")
    assert row["estimate"] == pytest.approx(est, rel=1e-9) and row["t"] == pytest.approx(t, rel=1e-8)
    assert row["df"] == dfree
    from scipy import stats as st

    assert row["p"] == pytest.approx(2 * st.t(dfree).sf(abs(t)), rel=1e-7)
    assert "not an ordinary rank test" in tab.notes
    # 3 groups: F on (k - 1, degf - (k - 1))
    res3, _ = SV.run(r_session, ds, d, "rank", ["k"], outcome="y", rank_scores="vanderWaerden")
    t3 = next(t for t in res3.tables if t.name == "Design-based rank test")
    r3 = dict(zip(t3.columns, t3.rows[0]))
    assert r3["df1"] == 2 and r3["df2"] == (df["psu"].nunique() - df["stratum"].nunique()) - 2
    assert r3["scores"] == "vanderWaerden" and r3["F"] == pytest.approx(r3["chisq"] / 2)


def test_req_04_survey_rank_refusals(svy, tmp_path):
    from statexplore.analysis import survey as SV

    ds, _ = svy
    d = SV.SurveyDesign(weight="w", psu="psu", strata="stratum")
    with pytest.raises(SV.SurveyInputError, match="not categorical"):
        SV.build(ds, d, "rank", ["x"], outcome="y")
    with pytest.raises(SV.SurveyInputError, match="nominal"):
        SV.build(ds, d, "rank", ["g"], outcome="k")
    with pytest.raises(SV.SurveyInputError, match="exactly one grouping"):
        SV.build(ds, d, "rank", ["g", "k"], outcome="y")
    with pytest.raises(SV.SurveyInputError, match="scores"):
        SV.build(ds, d, "rank", ["g"], outcome="y", rank_scores="ansari")
    with pytest.raises(SV.SurveyInputError, match="JKn"):
        SV.check_design(ds, SV.SurveyDesign(weight="w", replicate_weights=["x"], replicate_type="JKn"))
    df = pd.DataFrame({"y": ["lo", "mid", "hi", "lo", "mid", "hi"], "g": ["a", "a", "a", "b", "b", "b"],
                       "w": [1.0, 2, 1, 2, 1, 2]})
    ds2 = _load(tmp_path, df, name="o.csv", y="ordinal", g="nominal")
    with pytest.raises(SV.SurveyInputError, match="explicit category order"):
        SV.build(ds2, SV.SurveyDesign(weight="w"), "rank", ["g"], outcome="y")
    ds2.set_variable_field("y", "category_order", ["lo", "mid", "hi"])
    assert "svyranktest" in SV.build(ds2, SV.SurveyDesign(weight="w"), "rank", ["g"], outcome="y")


# ================================================================ EXT-A4-11 / EXT-A4-10: Guided Assistant

from statexplore.analysis import assistant as A  # noqa: E402


def _ask(**kw):
    return A.recommend({"missing": "none", **kw})


def test_ext_a4_11_survey_comparison_asks_groups_and_pairing():
    a = {"objective": "compare", "survey": "yes", "outcome": "continuous"}
    assert [q.key for q in A.next_questions(a)] == ["groups"]
    assert [q.key for q in A.next_questions({**a, "groups": "two"})] == ["dependence"]
    assert _ask(**a).status == "incomplete"                 # alpha.4 recommended svyglm here without asking


@pytest.mark.parametrize("outcome", ["continuous", "skewed", "binary", "ordinal", "nominal"])
def test_ext_a4_11_survey_paired_and_one_sample_are_refused(outcome):
    paired = _ask(objective="compare", survey="yes", outcome=outcome, groups="two", dependence=["paired"])
    assert paired.status == "unsupported" and "pairing" in paired.reason and not paired.recommendations
    one = _ask(objective="compare", survey="yes", outcome=outcome, groups="one")
    assert one.status == "unsupported" and "reference value" in one.reason and A.MANUAL_ACCESS in one.reason
    both = _ask(objective="compare", survey="yes", outcome=outcome, groups="two", dependence=["paired", "independent"])
    assert both.status == "clarify"


def test_ext_a4_11_survey_independent_comparison_stays_design_based():
    adv = _ask(objective="compare", survey="yes", outcome="continuous", groups="three_plus",
               dependence=["independent"])
    assert adv.status == "recommend"
    targets = [adv.recommendations[0].target, *[x.target for x in adv.recommendations[0].alternatives]]
    assert all(t.page == A.SURVEY for t in targets) and A.S("rank") in targets
    assert A.eligibility_problems({"objective": "compare", "survey": "yes", "outcome": "continuous",
                                   "groups": "three_plus", "dependence": ["independent"], "missing": "none"}) == []


@pytest.mark.parametrize("outcome", ["continuous", "binary", "ordinal"])
def test_ext_a4_11_clustered_one_sample_keeps_the_reference_value(outcome):
    adv = _ask(objective="compare", survey="no", outcome=outcome, groups="one", clusters="yes")
    assert adv.status == "unsupported" and "reference value" in adv.reason
    # independent rows: a one-sample test against the reference value
    adv = _ask(objective="compare", survey="no", outcome=outcome, groups="one", clusters="no", shape="none")
    assert adv.status == "recommend" and adv.recommendations[0].target.key in A.ONE_SAMPLE_KEYS


def test_ext_a4_10_ordinal_never_gets_a_signed_rank_test():
    adv = _ask(objective="compare", survey="no", outcome="ordinal", groups="two", dependence=["paired"])
    assert [r.target.key for r in adv.recommendations] == ["sign_paired"]
    adv = _ask(objective="change", survey="no", outcome="ordinal", occasions="two", between="no")
    assert [r.target.key for r in adv.recommendations] == ["sign_paired"]
    for leaf in A.iter_leaves():
        if leaf.get("outcome") != "ordinal":
            continue
        for r in A.recommend(leaf).recommendations:
            keys = {r.target.key, *(x.target.key for x in r.alternatives)}
            assert not keys & {"wilcoxon_paired", "wilcoxon_one_sample", "t_paired", "t_one_sample"}, leaf


def test_ext_a4_10_every_leaf_is_consistent_with_registry_eligibility():
    """Exhaustive: every decided leaf of the c07-2 tree (614 paths; 588 under c07-1) recommends only targets whose
    registry roles accept the outcome scale, that respect the declared survey design, pairing and one-sample intent."""
    leaves = list(A.iter_leaves())
    assert len(leaves) == 614 and A.RULESET_VERSION == "c07-2"
    bad = {i: A.eligibility_problems(x) for i, x in enumerate(leaves)}
    assert {i: p for i, p in bad.items() if p} == {}
    # the checker reads the registry: C30 / C31 refuse ordinal inputs, sign tests accept them
    assert "ordinal" not in A.target_scales(A.B("wilcoxon_paired"))
    assert "ordinal" in A.target_scales(A.B("sign_paired")) and "ordinal" in A.target_scales(A.B("friedman"))
    # negative controls: the alpha.4 answers are flagged
    leaf = {"objective": "compare", "survey": "no", "outcome": "ordinal", "groups": "two", "dependence": ["paired"],
            "missing": "none"}
    good = A.recommend(leaf)
    wrong = A.Advice("recommend", "x", recommendations=(A._explain(A.B("wilcoxon_paired"), "w", "r", [], ()),))
    assert A.eligibility_problems(leaf, good) == [] and "does not accept a ordinal" in A.eligibility_problems(leaf, wrong)[0]
    leaf = {"objective": "compare", "survey": "yes", "outcome": "binary", "groups": "two", "dependence": ["paired"],
            "missing": "none"}
    wrong = A.Advice("recommend", "x", recommendations=(A._explain(A.B("prop_two"), "w", "r", [], ()),))
    probs = A.eligibility_problems(leaf, wrong)
    assert any("survey design" in p for p in probs) and any("not a paired" in p for p in probs)
    leaf = {"objective": "compare", "survey": "no", "outcome": "continuous", "groups": "one", "clusters": "yes",
            "missing": "none"}
    wrong = A.Advice("recommend", "x", recommendations=(A._explain(A.M("gaussian"), "w", "r", [], ()),))
    assert any("reference value" in p for p in A.eligibility_problems(leaf, wrong))


def test_ext_a4_11_record_keeps_the_new_ruleset_version():
    leaf = {"objective": "compare", "survey": "yes", "outcome": "binary", "groups": "two", "dependence": ["paired"],
            "missing": "none"}
    rec = A.record(leaf, A.recommend(leaf))
    assert rec["ruleset_version"] == "c07-2" and rec["status"] == "unsupported" and rec["answers"]["dependence"] == ["paired"]


# ================================================================ REQ-01 / REQ-03: GLM families and adjustments in AMD

def _glm_data(tmp_path, kind="count", n=500, seed=31):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    g = rng.integers(0, 2, n).astype(float)
    z = rng.normal(size=n)
    mu = np.exp(0.3 + 0.4 * x + 0.3 * g + 0.5 * x * g)
    if kind == "count":
        y = rng.poisson(mu).astype(float)
    elif kind == "overdispersed":
        y = rng.negative_binomial(2.0, 2.0 / (2.0 + mu)).astype(float)
    else:
        y = rng.gamma(2.0, mu / 2.0)
    df = pd.DataFrame({"y": y, "x": x, "g": g, "z": z})
    ds = _load(tmp_path, df, name=f"{kind}.csv", y="continuous", g="nominal")
    return ds, df


def _search(ds, tmp_path, **kw):
    from statexplore.discovery.engine import create_run, execute, results_frame
    from statexplore.discovery.space import SearchSettings

    s = SearchSettings(outcome="y", candidates=["x", "g", "z"], workers=1, max_models=None, max_minutes=None, **kw)
    run = create_run(ds, s)
    execute(run, ds, workdir=tmp_path / "w")
    return run, results_frame(run)


def _row(df, a, b):
    return df[df["focal"].apply(lambda f: set(f) == {a, b})].iloc[0]


def _sm_fit(df, family, cols):
    import statsmodels.api as sm

    X = sm.add_constant(pd.DataFrame({c: (df.x * df.g if c == "xg" else df[c]) for c in cols}))
    return sm.GLM(df.y, X, family=family).fit(tol=1e-12, maxiter=200)


@pytest.mark.r
def test_req_01_poisson_and_quasipoisson_families_match_statsmodels(tmp_path):
    import statsmodels.api as sm
    from scipy import stats as st

    from statexplore.discovery import engine as E

    ds, df = _glm_data(tmp_path)
    fam = sm.families.Poisson()
    full, red = _sm_fit(df, fam, ["x", "g", "xg"]), _sm_fit(df, fam, ["x", "g"])
    run, res = _search(ds, tmp_path, family="poisson")
    assert run.family == "poisson" and run.status == "complete"
    r = _row(res, "x", "g")
    assert r["statistic"] == pytest.approx(red.deviance - full.deviance, rel=1e-7) and r["df1"] == 1
    assert r["estimate"] == pytest.approx(full.params["xg"], rel=1e-6) and r["aic"] == pytest.approx(full.aic, rel=1e-8)
    assert r["test_method"].startswith("likelihood-ratio")
    comp, note = E.model_comparison(res, run)
    assert len(comp) and "comparable" in note
    # quasi-Poisson: deviance F with the full model's Pearson dispersion; no likelihood criteria, no AIC ranking
    runq, resq = _search(ds, tmp_path / "q", family="quasipoisson")
    rq = _row(resq, "x", "g")
    phi = full.pearson_chi2 / full.df_resid
    F = (red.deviance - full.deviance) / phi
    assert rq["statistic"] == pytest.approx(F, rel=1e-7) and rq["df2"] == full.df_resid
    assert rq["p"] == pytest.approx(st.f(1, full.df_resid).sf(F), rel=1e-6)
    assert rq["se"] == pytest.approx(full.bse["xg"] * math.sqrt(phi), rel=1e-6)
    assert pd.isna(rq["aic"]) and pd.isna(rq["bic"]) and pd.isna(rq["loglik"])
    assert "deviance F" in rq["test_method"]
    comp, note = E.model_comparison(resq, runq)
    assert comp.empty and "no likelihood" in note and "not ranked" in note


@pytest.mark.r
def test_req_01_nb2_and_gamma_families(tmp_path):
    import statsmodels.api as sm

    from statexplore.discovery import engine as E

    ds, df = _glm_data(tmp_path, "overdispersed")
    run, res = _search(ds, tmp_path, family="nb2")
    r = _row(res, "x", "g")
    from statsmodels.discrete.discrete_model import NegativeBinomial

    def nb(cols):
        X = sm.add_constant(pd.DataFrame({c: (df.x * df.g if c == "xg" else df[c]) for c in cols}))
        return NegativeBinomial(df.y, X, loglike_method="nb2").fit(disp=False, method="bfgs", maxiter=5000, gtol=1e-10)
    full, red = nb(["x", "g", "xg"]), nb(["x", "g"])
    assert r["statistic"] == pytest.approx(2 * (full.llf - red.llf), rel=1e-4) and r["df1"] == 1
    assert r["loglik"] == pytest.approx(full.llf, rel=1e-6) and pd.isna(r["effect"])
    assert "theta re-estimated" in r["test_method"]
    dsg, dfg = _glm_data(tmp_path, "gamma")
    rung, resg = _search(dsg, tmp_path / "g", family="gamma")
    rg = _row(resg, "x", "g")
    fam = sm.families.Gamma(sm.families.links.Log())
    fullg, redg = _sm_fit(dfg, fam, ["x", "g", "xg"]), _sm_fit(dfg, fam, ["x", "g"])
    phi = fullg.pearson_chi2 / fullg.df_resid
    assert rg["statistic"] == pytest.approx((redg.deviance - fullg.deviance) / phi, rel=1e-6)
    assert pd.isna(rg["aic"]) and E.model_comparison(resg, rung)[0].empty


def test_req_01_family_qualification_refusals(tmp_path):
    from statexplore.discovery.space import SearchSettings, SearchSpaceError, validate_settings

    df = pd.DataFrame({"y": [0, 1.5, 2, 3, 0, 1] * 5, "x": np.arange(30.0), "pid": np.repeat(np.arange(10), 3),
                       "neg": [-1.0, 2, 3, 4, 5, 6] * 5, "c": [0, 1, 2, 3, 0, 1] * 5})
    ds = _load(tmp_path, df, y="continuous", c="continuous")
    with pytest.raises(SearchSpaceError, match="whole numbers"):
        validate_settings(ds, SearchSettings("y", ["x"], family="poisson"))
    with pytest.raises(SearchSpaceError, match="> 0"):
        validate_settings(ds, SearchSettings("neg", ["x"], family="gamma"))
    with pytest.raises(SearchSpaceError, match="independent rows only"):
        validate_settings(ds, SearchSettings("c", ["x"], family="quasipoisson", participant="pid"))


@pytest.mark.r
def test_req_01_infinite_estimates_are_refused_exactly(tmp_path):
    """A category with only zero counts makes the Poisson MLE infinite: the candidate is invalid (never a fit with
    infinite estimates), decided by the same LP as the Analysis Builder's preflight (analysis.glm)."""
    from statexplore.analysis.glm import infinite_estimates

    rng = np.random.default_rng(3)
    n = 120
    g = rng.choice(["a", "b", "c"], n)
    x = rng.normal(size=n)
    y = np.where(g == "c", 0, rng.poisson(2.0, n)).astype(float)
    df = pd.DataFrame({"y": y, "g": g, "x": x})
    ds = _load(tmp_path, df, y="continuous", g="nominal")
    assert infinite_estimates(ds, {"dependent": ["y"], "predictors": ["g", "x"]}, {}) == 1
    assert infinite_estimates(ds, {"dependent": ["y"], "predictors": ["x"]}, {}) == 0
    from statexplore.discovery.engine import create_run, execute, results_frame
    from statexplore.discovery.space import SearchSettings

    s = SearchSettings(outcome="y", candidates=["g", "x"], workers=1, max_models=None, max_minutes=None,
                       family="poisson", strategy="main")
    run = create_run(ds, s)
    execute(run, ds, workdir=tmp_path / "w")
    res = results_frame(run)
    with_g = res[res["covariates"].apply(lambda c: "g" in c)]
    without = res[res["covariates"].apply(lambda c: "g" not in c)]
    assert len(with_g) and (with_g["status"] == "invalid").all()
    assert with_g["reason"].str.contains("infinite").all()
    assert (without["status"].isin(["ok", "warning"])).all()


@pytest.mark.r
@pytest.mark.parametrize("correction", ["BY", "bonferroni"])
def test_req_03_by_and_bonferroni_in_amd(tmp_path, correction):
    from statexplore.discovery import engine as E

    ds, df = _glm_data(tmp_path)
    run, res = _search(ds, tmp_path, family="poisson", correction=correction, strategy="combinations")
    tf = E.tests_frame(run)
    fam = tf[tf["in_family"]]
    assert fam["adj_method"].str.startswith(E.correction_label(correction)).all()
    for ttype, g in fam.groupby("test_type"):
        want = M.adjust_log(g["log_p"].to_numpy(float), correction)
        assert np.allclose(g["log_p_adj"].to_numpy(float), want, atol=1e-12, rtol=0)
        assert g["family_id"].nunique() == 1 and g["family_id"].iloc[0].startswith("amdfam-")
        assert (g["family_size"] == len(g)).all()
        p = np.exp(g["log_p"].to_numpy(float))
        if (p > 1e-300).all():          # representable: the p scale equals R's p.adjust definition
            assert np.allclose(g["p_adj"].to_numpy(float), M.adjust(p, correction), rtol=1e-10)
    assert fam["family_id"].nunique() == fam["test_type"].nunique()
    assert (fam["sig_adj"] == (fam["log_p_adj"] < math.log(run.settings.alpha))).all()
    # BH / Holm columns stay for comparison; the selected method is the adjusted column
    assert {"log_p_bh", "log_p_holm"} <= set(tf.columns)
    assert any(E.correction_label(correction) in h for h in E.headline(run))


def test_req_03_unknown_correction_refused(tmp_path):
    from statexplore.discovery.space import SearchSettings, SearchSpaceError, validate_settings

    ds, _ = _glm_data(tmp_path)
    with pytest.raises(SearchSpaceError, match="adjustment"):
        validate_settings(ds, SearchSettings("y", ["x", "z"], family="poisson", correction="hommel"))


@pytest.mark.r
def test_req_01_glm_candidate_opens_as_the_exact_full_analysis(tmp_path, r_session):
    """Transfer: the candidate opens in the alpha.3 GLM analysis on the search's shared rows (complete_on), and the
    structural identity (rows, outcome, design) is verified against the search."""
    from statexplore.discovery.detail import candidate_from_row, full_analysis

    ds, df = _glm_data(tmp_path)
    df2 = df.copy()
    df2.loc[[1, 2, 3], "z"] = np.nan                 # z missing: the shared sample drops these rows for every model
    ds = _load(tmp_path, df2, name="cz.csv", y="continuous", g="nominal")
    run, res = _search(ds, tmp_path, family="poisson")
    r = _row(res, "x", "g")
    out, _ = full_analysis(r_session, ds, run, candidate_from_row(run, r.to_dict()))
    assert out.inputs.get("analysis") == "glm_poisson" or "glm_poisson" in str(out.inputs)
    assert out.values["identity_check"] == "verified", out.messages[:2]
    assert out.n_used == len(df2) - 3
    from statexplore.analysis.descriptor import TransferError
    from statexplore.analysis.models import from_candidate

    with pytest.raises(TransferError, match="Model Comparison does not fit"):
        from_candidate(run, r.to_dict())


# ================================================================ REQ-05: validation of GLM discovery searches

@pytest.mark.r
@pytest.mark.parametrize("family, kind", [("poisson", "count"), ("quasipoisson", "count"), ("gamma", "gamma")])
def test_req_05_glm_validation_metrics_from_training_fits_only(tmp_path, r_session, family, kind):
    import statsmodels.api as sm

    from statexplore.discovery import validate as V

    ds, df = _glm_data(tmp_path, "gamma" if family == "gamma" else "count")
    run, res = _search(ds, tmp_path, family=family)
    cand = int(_row(res, "x", "g")["idx"])
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "cv"], pipeline="fixed", candidate=cand, k=4, seed=7)
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    assert v["status"] == "complete" and v["metric_kind"] == kind and v["grammar"] == "validation-5"
    fa = v["failure_accounting"]
    assert fa["parts_planned"] == 5 and fa["parts_scored"] == 5 and fa["parts_not_scored"] == 0
    # independent check: refit the candidate on each training part with statsmodels, predict the held-out rows
    P = pd.DataFrame(v["predictions"])
    fam = {"poisson": sm.families.Poisson(), "quasipoisson": sm.families.Poisson(),
           "gamma": sm.families.Gamma(sm.families.links.Log())}[family]
    X = sm.add_constant(pd.DataFrame({"x": df.x, "g": df.g, "xg": df.x * df.g}))
    for (split, fold), g in P.groupby(["split", "fold"]):
        test = set(g["row_id"])
        train = [i for i in range(len(df)) if i + 1 not in test]
        fit = sm.GLM(df.y.iloc[train], X.iloc[train], family=fam).fit(tol=1e-12, maxiter=200)
        pred = fit.predict(X.iloc[[r - 1 for r in g["row_id"]]])
        assert np.allclose(g["predicted"].to_numpy(float), pred.to_numpy(), rtol=1e-6), (split, fold)
    # metrics recomputed from the predictions (never from a refit on all data)
    perf = {(p["split"], p["fold"], p["weighting"]): p for p in v["performance"]}
    for (split, fold), g in P.groupby(["split", "fold"]):
        y, mu = g["observed"].to_numpy(float), g["predicted"].to_numpy(float)
        p = perf[(split, fold, "fold")]
        if kind == "count":
            with np.errstate(divide="ignore", invalid="ignore"):
                dev = 2 * (np.where(y > 0, y * np.log(y / mu), 0.0) - (y - mu))
            assert p["mean_poisson_deviance"] == pytest.approx(dev.mean(), rel=1e-10)
        else:
            assert p["mean_gamma_deviance"] == pytest.approx((2 * (-np.log(y / mu) + (y - mu) / mu)).mean(), rel=1e-10)
        assert p["RMSE"] == pytest.approx(math.sqrt(np.mean((y - mu) ** 2)), rel=1e-10)
    assert "sx_kind <- \"" + kind + "\"" in v["reproduce_script"]
    names = [t[0] for t in V.tables(v)]
    assert "Failure accounting" in names
    cols = [c[0] for c in V.evidence_columns("performance", v["performance"])]
    assert ("mean_poisson_deviance" if kind == "count" else "mean_gamma_deviance") in cols


@pytest.mark.r
def test_req_05_quasi_families_refuse_the_aic_rule(tmp_path):
    from statexplore.discovery import validate as V

    ds, df = _glm_data(tmp_path)
    run, _ = _search(ds, tmp_path, family="quasipoisson")
    f = V.feasibility(ds, run, V.ValidationConfig(target="rows", rule="aic"))
    assert any("AIC rule is not available" in p for p in f["problems"])
    assert not [p for p in V.feasibility(ds, run, V.ValidationConfig(target="rows", rule="p"))["problems"]
                if "not implemented" in p]


def test_req_05_failure_accounting_counts_every_planned_part():
    from statexplore.discovery import validate as V

    F = pd.DataFrame({"split": ["holdout", "cv1", "cv1"], "fold": [1, 1, 2], "status": ["scored", "failed", "budget"],
                      "reason": ["", "fit error", "fit budget"]})
    Bt = pd.DataFrame({"b": [1, 2, 3], "status": ["fitted", "failed", "fitted"]})
    fa = V.failure_accounting(F, Bt, V.ValidationConfig(modes=["holdout", "cv", "bootstrap"], k=3, B=5))
    assert (fa["parts_planned"], fa["parts_returned"], fa["parts_scored"], fa["parts_missing"]) == (4, 3, 1, 1)
    assert fa["not_scored_by_reason"] == {"budget: fit budget": 1, "failed: fit error": 1}
    assert (fa["draws_planned"], fa["draws_returned"], fa["draws_fitted"], fa["draws_failed"]) == (5, 3, 2, 1)


# ================================================================ GUI smoke: survey and count screening

@pytest.mark.r
def test_req_02_gui_survey_and_count_screening(qtbot, svy, r_session):
    from statexplore.core.project import Project
    from statexplore.gui.pages.screening import ScreeningPage
    from statexplore.gui.state import AppState

    ds, _ = svy
    st = AppState()
    st.run_r = lambda fn, done, err: done(fn(r_session))
    page = ScreeningPage(st)
    qtbot.addWidget(page)
    st.set_project(Project(ds))
    page.outcome.setCurrentIndex(page.outcome.findData("y"))
    page.pred_sel.set_selected(["x", "g"])
    page.design_combo.setCurrentIndex(page.design_combo.findData("survey"))
    assert page.method_combos["cont_cont"].currentData() == "svy_slope"
    assert page.method_combos["cat_cat"].currentData() == "svy_chisq"
    for combo, name in ((page.svy_weight, "w"), (page.svy_psu, "psu"), (page.svy_strata, "stratum")):
        combo.setCurrentIndex(combo.findData(name))
    assert page.spec().design == "survey" and page.spec().survey["weight"] == "w"
    assert page._preview()
    page.confirm.setChecked(True)
    page._run()
    rec = page.current.values["screening"]
    assert rec["family"]["design"]["design"] == "survey" and rec["counts"]["valid"] == 2
    assert page.send_btn.isEnabled() and not page.record_problems
    # count outcome, independent design
    page.design_combo.setCurrentIndex(page.design_combo.findData("independent"))
    page.outcome.setCurrentIndex(page.outcome.findData("cnt"))
    page.pred_sel.set_selected(["x"])
    page.count_chk.setChecked(True)
    assert page._preview() and page.tests[0].method == "poisson"
    page.confirm.setChecked(True)
    page._run()
    assert page.current.values["screening"]["hypotheses"][0]["status"] == "valid"


# ================================================================ REQ-05: time-ordered (forecast) validation splits

def test_req_05_time_folds_and_split_checks():
    from statexplore.discovery import validate as V

    times = {1: 0.0, 2: 1.0, 3: 2.0, 4: 2.5, 5: 3.0, 6: float("nan")}
    f = V.time_folds(times, [2.0, 3.0])
    assert f == {1: 0, 2: 0, 3: 1, 4: 1, 5: 2, 6: -1}          # at the origin -> test; no time -> in no part
    u = pd.DataFrame({"row_id": list(times), "participant": ["a", "a", "a", "b", "b", "b"], "cluster": ""})
    sp = {"id": "time", "mode": "time", "repeat": 1, "ordered": True, "folds": f}
    assert V.check_split(u, sp, "forecast", times) == []          # same participant in both parts is allowed
    leak = dict(sp, folds={**f, 5: 0})                             # a later row placed in training
    assert any("not earlier" in p for p in V.check_split(u, leak, "forecast", times))
    cfg = V.ValidationConfig(target="forecast", modes=["time"], time_cuts=[2.0, 3.0])
    assert V.planned_parts(cfg) == 2


def _long_data(tmp_path, n_id=40, n_t=6, seed=17):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_id):
        u = rng.normal(0, 0.8)
        x = rng.normal()
        for t in range(n_t):
            rows.append((i, float(t), x, 1 + 0.5 * x + 0.3 * t + u + rng.normal(0, 0.5)))
    df = pd.DataFrame(rows, columns=["pid", "t", "x", "y"])
    late = df[(df.pid == 0) & (df.t < 4)].index           # participant 0 has no rows before origin 4
    df = df.drop(index=late).reset_index(drop=True)
    return _load(tmp_path, df, name="long.csv"), df


def test_req_05_forecast_refusals(tmp_path):
    from statexplore.discovery import engine as E
    from statexplore.discovery import validate as V
    from statexplore.discovery.space import SearchSettings

    ds, _ = _glm_data(tmp_path)
    run = E.create_run(ds, SearchSettings("y", ["x", "z"], family="poisson", workers=1))
    probs = lambda **kw: V.feasibility(ds, run, V.ValidationConfig(**kw))["problems"]  # noqa: E731
    assert any("time variable" in p for p in probs(target="forecast", modes=["time"], time_cuts=[0.0]))
    assert any("forecast origin" in p for p in probs(target="forecast", modes=["time"], time_var="z"))
    assert any("strictly increasing" in p for p in probs(target="forecast", modes=["time"], time_var="z",
                                                       time_cuts=[1.0, 0.0]))
    assert any("future information" in p for p in probs(target="forecast", modes=["time", "cv"], time_var="z",
                                                        time_cuts=[0.0]))
    assert any("goes with" in p for p in probs(target="rows", modes=["time"], time_var="z", time_cuts=[0.0]))
    assert not [p for p in probs(target="forecast", modes=["time"], time_var="z", time_cuts=[0.0])
                if "time" in p.lower() or "origin" in p]


@pytest.mark.r
def test_req_05_single_level_forecast_trains_on_earlier_rows_only(tmp_path, r_session):
    import statsmodels.api as sm

    from statexplore.discovery import validate as V

    rng = np.random.default_rng(5)
    n = 300
    t = np.sort(rng.uniform(0, 10, n))
    x = rng.normal(size=n)
    y = rng.poisson(np.exp(0.2 + 0.3 * x + 0.05 * t)).astype(float)
    df = pd.DataFrame({"y": y, "x": x, "g": rng.integers(0, 2, n).astype(float), "z": rng.normal(size=n), "t": t})
    ds = _load(tmp_path, df, name="ts.csv", y="continuous", g="nominal")
    run, res = _search(ds, tmp_path, family="poisson")
    cand = int(_row(res, "x", "g")["idx"])
    cfg = V.ValidationConfig(target="forecast", modes=["time"], time_var="t", time_cuts=[6.0, 8.0], pipeline="fixed",
                             candidate=cand)
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    assert v["status"] == "complete" and v["failure_accounting"]["parts_planned"] == 2
    assert v["failure_accounting"]["parts_scored"] == 2 and v["metric_kind"] == "count"
    P = pd.DataFrame(v["predictions"])
    X = sm.add_constant(pd.DataFrame({"x": df.x, "g": df.g, "xg": df.x * df.g}))
    for fold, (lo, hi) in {1: (6.0, 8.0), 2: (8.0, np.inf)}.items():
        g = P[P["fold"] == fold]
        want_test = set(np.flatnonzero((df.t >= lo) & (df.t < hi)) + 1)
        assert set(g["row_id"]) == want_test
        train = np.flatnonzero(df.t < lo)                       # earlier rows only (never later folds)
        fit = sm.GLM(df.y.iloc[train], X.iloc[train], family=sm.families.Poisson()).fit(tol=1e-12, maxiter=200)
        pred = fit.predict(X.iloc[[r - 1 for r in g["row_id"]]])
        assert np.allclose(g["predicted"].to_numpy(float), pred.to_numpy(), rtol=1e-6)
    folds = {f["fold"]: f for f in v["folds"]}
    assert folds[1]["n_train"] == int((df.t < 6).sum()) and folds[2]["n_train"] == int((df.t < 8).sum())
    assert "ordered = TRUE" in v["reproduce_script"]
    assert {r["requested_fraction"] for r in v["realized"]} == {0.0}


@pytest.mark.r
def test_req_05_longitudinal_forecast_uses_participant_effects(tmp_path, r_session):
    from statexplore.discovery import engine as E
    from statexplore.discovery import validate as V
    from statexplore.discovery.space import SearchSettings

    ds, df = _long_data(tmp_path)
    s = SearchSettings(outcome="y", candidates=["x"], family="gaussian", workers=1, max_models=None, max_minutes=None,
                       study="longitudinal", participant="pid", time="t", structure="ri", strategy="main")
    run = E.create_run(ds, s)
    E.execute(run, ds, workdir=tmp_path / "w")
    cand = int(run.rows[0]["idx"])
    cfg = V.ValidationConfig(target="forecast", modes=["time"], time_cuts=[4.0], pipeline="fixed", candidate=cand)
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    assert v["status"] == "complete"
    fo = v["folds"][0]
    assert fo["excluded_unseen_levels"] == len(df[(df.pid == 0) & (df.t >= 4)])     # no earlier rows: not forecast
    P = pd.DataFrame(v["predictions"])
    assert set(P["row_id"]) == set(np.flatnonzero((df.t >= 4) & (df.pid != 0)) + 1)
    a = lambda n: ds.var(n).alias  # noqa: E731
    ref = r_session.worker.run(
        f"d <- dat; d$rid <- seq_len(nrow(d)); tr <- d[d${a('t')} < 4, ]; te <- d[d${a('t')} >= 4 & d${a('pid')} != 0, ]\n"
        f"tr$id <- factor(tr${a('pid')}); te$id <- factor(te${a('pid')}, levels = levels(tr$id))\n"
        f"m <- lme4::lmer({a('y')} ~ {a('x')} + (1 | id), data = tr, REML = FALSE)\n"
        "sx_result <- list(rid = te$rid, p = as.numeric(predict(m, newdata = te, re.form = NULL)))").result
    got = dict(zip(P["row_id"], P["predicted"]))
    want = dict(zip(ref["rid"], ref["p"]))
    assert got.keys() == want.keys(), run.rows[0].get("formula")
    assert max(abs(got[k] - want[k]) for k in got) < 1e-6, (run.rows[0].get("formula"), list(got.items())[:3],
                                                             list(want.items())[:3])


@pytest.mark.r
def test_req_05_forecast_reproduction_script_verifies_in_fresh_r(tmp_path, r_session):
    """The exported R reproduction replays the time-ordered parts (ordered = TRUE) and independently recomputes the
    manifest sizes and the count metrics against the exported evidence."""
    import os
    import shutil
    import subprocess
    from pathlib import Path

    from statexplore.discovery import validate as V
    from statexplore.discovery.space import view
    from statexplore.rbridge.locate import find_rscript

    rng = np.random.default_rng(8)
    n = 240
    t = np.sort(rng.uniform(0, 10, n))
    x = rng.normal(size=n)
    df = pd.DataFrame({"y": rng.poisson(np.exp(0.2 + 0.3 * x)).astype(float), "x": x,
                       "g": rng.integers(0, 2, n).astype(float), "z": rng.normal(size=n), "t": t})
    ds = _load(tmp_path, df, name="tsr.csv", y="continuous", g="nominal")
    run, res = _search(ds, tmp_path, family="poisson")
    cfg = V.ValidationConfig(target="forecast", modes=["time"], time_var="t", time_cuts=[5.0, 7.5], pipeline="fixed",
                             candidate=int(_row(res, "x", "g")["idx"]))
    v = V.ValidationRunner(r_session, ds, run, cfg).execute()
    out = Path(V.export(v, str(tmp_path / "export"), ds=view(ds, run.settings), include_data=True)[-1]).parent
    moved = tmp_path / "moved"
    shutil.copytree(out, moved)
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    env = dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib))
    r = subprocess.run([str(find_rscript()), "--vanilla", "validation_reproduce.R"], cwd=moved, capture_output=True,
                       text=True, timeout=1800, env=env)
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-3000:])
    assert "Predictions reproduced" in r.stdout


@pytest.mark.r
def test_req_05_gui_forecast_validation(qtbot, tmp_path, r_session):
    """AMD Validation tab: time variable (defaults to the search's own), origins entry with inline validation and
    refusal reasons, and a small forecast run through the panel's own path."""
    from types import SimpleNamespace

    from statexplore.discovery import engine as E
    from statexplore.discovery.space import SearchSettings
    from statexplore.gui.widgets.validation_panel import ValidationPanel

    ds, df = _long_data(tmp_path)
    s = SearchSettings(outcome="y", candidates=["x"], family="gaussian", workers=1, max_models=None, max_minutes=None,
                       study="longitudinal", participant="pid", time="t", structure="ri", strategy="main")
    run = E.create_run(ds, s)
    E.execute(run, ds, workdir=tmp_path / "w")
    st = SimpleNamespace(r_session=lambda: r_session, run_r=lambda fn, done, err, **_k: done(fn(r_session)),
                         cancel_r=lambda *_task: None, dirty=False)
    panel = ValidationPanel(st, lambda: run, lambda: ds)
    qtbot.addWidget(panel)
    panel.set_run(run)
    assert panel.time_var.currentData() == "t" and panel.time_var.count() == 1     # the search's own time variable
    panel.target.setCurrentIndex(panel.target.findData("forecast"))
    assert [k for k, c in panel.mode_checks.items() if c.isChecked()] == ["time"]
    assert panel.time_var.isEnabled() and panel.origins.isEnabled()
    assert "forecast origin" in panel.feas.text() and not panel.run_btn.isEnabled()   # no origin yet: refused inline
    panel.origins.setText("4, x")
    assert "not a list of numbers" in panel.feas.text() and not panel.run_btn.isEnabled()
    panel.origins.setText("5, 4")
    assert "strictly increasing" in panel.feas.text() and not panel.run_btn.isEnabled()
    panel.mode_checks["cv"].setChecked(True)
    assert "future information" in panel.feas.text()
    panel.mode_checks["cv"].setChecked(False)
    panel.origins.setText("4")
    panel.pipeline.setCurrentIndex(panel.pipeline.findData("fixed"))
    assert "Forecast origin 4: " in panel.feas.text() and panel.run_btn.isEnabled(), panel.feas.text()
    panel.preview()
    assert "disjointness checks: OK" in panel.view.toPlainText()
    panel.start()
    assert len(run.validation_runs) == 1
    v = run.validation_runs[0]
    assert v["status"] == "complete" and v["config"]["target"] == "forecast" and v["config"]["time_cuts"] == [4.0]
    assert v["config"]["time_var"] == "t" and "complete" in panel.status.text()
    # switching back to an ordinary target clears the time-ordered mode
    panel.target.setCurrentIndex(panel.target.findData("participant"))
    assert not panel.mode_checks["time"].isChecked() and not panel.origins.isEnabled()
