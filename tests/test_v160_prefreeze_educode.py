"""v1.6.0 OWN-160-10 (T05): the 7 previously NOT_AVAILABLE "Your analysis in R" routes the owner approved, generated
from the PRODUCTION result, exported with consent (edu_data.export, the GUI's function) and run in a FRESH ordinary
Rscript (pinned library; not the app worker). Their numbers must agree with the stored result (predeclared tolerance:
relative 1e-9 for closed-form / IRLS outputs, 1e-6 for iterative mixed-model and PQL fits, the V15-PF15 convention).
Independent oracles (numpy / pandas) check the exploratory-plot data. The 4 routes the owner kept NOT_AVAILABLE
(AMD validation, Statistical Screening, internal stability summary, R Console) stay so, with their reasons.
Data: the seeded V15-PF15 generators (tests/v150_rcode_data.py)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from tests import v150_rcode_harness as H

pytestmark = pytest.mark.r
REL_EXACT, REL_ITER = 1e-9, 1e-6
Y, G2, G3, X, Z = "score (pre)", "grp:a", "Größe", "log(x)", "back`tick"
MEAS = {"rating": "ordinal", "falls": "continuous", "nb_count": "continuous"}


def _edu(res, **kw):
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.static import check

    assert res.status.value in ("ok", "warning"), res.messages
    edu = for_result(res, **kw)
    assert edu.status == EXACT_EQUIVALENT, edu.reason
    assert check(edu.code) == [], check(edu.code)
    return edu


def _fresh(edu, res, ds, tmp_path, probes, code_edit=None):
    from statexplore.export import edu_data

    folder = edu_data.export(edu, res, ds, tmp_path / "out", include_data=True, name="export")
    if code_edit is not None:
        p = folder / "analysis.R"
        p.write_text(code_edit(p.read_text(encoding="utf-8")), encoding="utf-8")
    run = H.run_fresh(folder, probes)
    assert run.returncode == 0, run.stderr[-3000:]
    return run.values


def _tab(res, name, col):
    t = next(t for t in res.tables if t.name.startswith(name))
    return pd.DataFrame(t.rows, columns=t.columns)[col].to_numpy()


def _close(got, want, rel, what):
    g, w = np.asarray(got, float), np.asarray(want, float)
    assert not isinstance(got, str), (what, got)
    assert g.shape == w.shape, (what, g, w)
    d = float(np.max(np.abs(g - w) / np.maximum(1.0, np.abs(w)))) if g.size else 0.0
    assert d <= rel, (what, d, g, w)


# ------------------------------------------------------------------------------------------- mixed.mblogit
def test_T05_mblogit_route_agrees_in_fresh_R(r_session, tmp_path):
    from statexplore.analysis import mixed as MX

    ds = H.dataset(tmp_path, "long", {"comfort": "nominal"})
    res, _ = MX.run(r_session, ds, MX.MixedSpec(outcome="comfort", id="patient id", time="time", predictors=["arm"],
                                                family="multinomial", random="intercept", reference=2))
    edu = _edu(res)
    assert "mclogit::mblogit(" in edu.code and 'method = "PQL"' in edu.code and 'ref = "2"' in edu.code
    v = _fresh(edu, res, ds, tmp_path, {"b": "coef(fit)", "se": "sqrt(diag(vcov(fit)))", "dev": "fit$deviance"})
    _close(v["b"], _tab(res, "Fixed effects", "B"), REL_ITER, "B")
    _close(v["se"], _tab(res, "Fixed effects", "se"), REL_ITER, "se")
    _close(v["dev"], _tab(res, "Model fit", "deviance"), REL_ITER, "deviance")


# ------------------------------------------------------------------------------------------- mixed comparison
@pytest.mark.parametrize("which,spec", [
    ("random", dict(outcome="pain", id="patient id", time="time", predictors=["arm"])),
    ("time", dict(outcome="pain", id="patient id", time="time", predictors=["arm"], random="slope")),
    ("residual", dict(outcome="pain", id="patient id", time="time", predictors=["arm"])),
])
def test_T05_mixed_comparison_route_agrees_in_fresh_R(which, spec, r_session, tmp_path):
    from statexplore.analysis import mixed as MX

    ds = H.dataset(tmp_path, "long", {"comfort": "ordinal"})
    res, _ = MX.compare_specs(r_session, ds, MX.MixedSpec(**spec), which)
    edu = _edu(res)
    st = _tab(res, "Specification comparison", "status")
    assert list(st) == ["fitted"] * len(st)
    v = _fresh(edu, res, ds, tmp_path, {"ll": "sapply(fits, function(f) as.numeric(logLik(f)))",
                                        "aic": "sapply(fits, AIC)", "bic": "sapply(fits, BIC)"})
    _close(v["ll"], _tab(res, "Specification comparison", "logLik"), REL_ITER, "logLik")
    _close(v["aic"], _tab(res, "Specification comparison", "AIC"), REL_ITER, "AIC")
    _close(v["bic"], _tab(res, "Specification comparison", "BIC"), REL_ITER, "BIC")


# ------------------------------------------------------------------------------------------- model comparison
def _ms(outcome, terms_list, family="gaussian", **kw):
    from statexplore.analysis.models import ModelSpec

    return [ModelSpec(outcome=outcome, terms=[tuple(t) for t in terms], family=family, label=f"M{k}", **kw)
            for k, terms in enumerate(terms_list, start=1)]


@pytest.mark.parametrize("case", ["gaussian_common", "gaussian_own", "binomial_event", "ordinal"])
def test_T05_model_comparison_route_agrees_in_fresh_R(case, r_session, tmp_path):
    from statexplore.analysis import comparison as C

    ds = H.dataset(tmp_path, "basic", MEAS)
    if case == "gaussian_common":
        models = _ms(Y, [[(X,)], [(X,), (G2,), (G3,)], [(X,), (Z,)]])
    elif case == "gaussian_own":       # M1 does not use X (missing in row 9): its own complete cases differ
        models = _ms(Y, [[(G2,)], [(G2,), (X,)], [(G2,), (Z,)]])
    elif case == "binomial_event":
        models = _ms("event", [[(X,)], [(X,), (G2,)]], family="binomial", event="none")
    else:
        models = _ms("rating", [[(X,)], [(X,), (G2,)]], family="ordinal")
    res, _ = C.compare(r_session, ds, models, common_sample=case != "gaussian_own")
    edu = _edu(res)
    v = _fresh(edu, res, ds, tmp_path, {"ll": "sapply(fits, function(f) as.numeric(logLik(f)))",
                                        "aic": "sapply(fits, AIC)", "bic": "sapply(fits, BIC)",
                                        "n": "sapply(fits, nobs)"})
    for k, col in (("ll", "logLik"), ("aic", "AIC"), ("bic", "BIC"), ("n", "n")):
        _close(v[k], _tab(res, "Model fit", col), REL_EXACT, col)
    if case == "gaussian_common":     # M1 nested in M2 and in M3: F test of the added terms
        v2 = _fresh(edu, res, ds, tmp_path / "b", {"F": "c(anova(fit1, fit2)$F[2], anova(fit1, fit3)$F[2])"})
        _close(v2["F"], _tab(res, "Nested model tests", "statistic"), REL_EXACT, "F")
    if case == "gaussian_own":
        assert len(set(_tab(res, "Model fit", "n"))) > 1        # own complete cases really differ (X missing rows)


def test_T05_model_comparison_multinomial_stays_not_available(r_session, tmp_path):
    from statexplore.analysis import comparison as C
    from statexplore.export.edu_code import EXACT_POINTER, NOT_AVAILABLE, for_result

    ds = H.dataset(tmp_path, "basic", MEAS)
    res, _ = C.compare(r_session, ds, _ms("travel", [[(X,)], [(X,), (G2,)]], family="multinomial"))
    e = for_result(res)
    assert e.status == NOT_AVAILABLE and "verified-optimum rule" in e.reason and EXACT_POINTER in e.reason


# ------------------------------------------------------------------------------------------- teaching plot
@pytest.mark.parametrize("family", ["gaussian", "binomial"])
def test_T05_teaching_plot_route_agrees_in_fresh_R(family, r_session, tmp_path):
    from statexplore.analysis import teaching as T

    ds = H.dataset(tmp_path, "basic", MEAS)
    if family == "gaussian":
        m = _ms(Y, [[(X,), (G2,), (X, G2), (Z,)]])[0]
        p = T.PlotSpec(x=X, group=G2, conf=0.9)
    else:
        m = _ms("event", [[(X,), (Z,), (X, Z)]], family="binomial", event="event")[0]
        p = T.PlotSpec(x=X, group=Z, moderator_values="quantiles")
    res, _ = T.run(r_session, ds, m, p)
    edu = _edu(res)
    v = _fresh(edu, res, ds, tmp_path, {
        "stat": "anova(reduced, fit, test = " + ('"F")$F[2]' if family == "gaussian" else '"Chisq")$Deviance[2]'),
        "pred": "nd$predicted", "lo": "nd$ci_low", "hi": "nd$ci_high"})
    _close(v["stat"], _tab(res, "Interaction test", "statistic"), REL_EXACT, "interaction statistic")
    for k, col in (("pred", "predicted"), ("lo", "ci_low"), ("hi", "ci_high")):
        _close(v[k], _tab(res, "Plotted predictions", col), REL_EXACT, col)


# ------------------------------------------------------------------------------------------- exploratory plot
@pytest.mark.parametrize("kind,variables,group", [
    ("bar_clustered", [G3], G2), ("bar_percent", ["b1"], None), ("ordinal_dist", ["rating"], G2),
    ("histogram", [Y], G2), ("boxplot", [X], None), ("scatter", [X, Y], None),
    ("correlation", [Y, X, Z], None), ("missing", [Y, X, "falls"], None)])
def test_T05_eda_plot_route_agrees_in_fresh_R(kind, variables, group, r_session, tmp_path):
    """Plotted data against the app's 'Plotted counts' table (categorical) and against an independent pandas oracle
    (row counts, pairwise Pearson r, % missing) computed from the generator's data."""
    import tests.v150_rcode_data as D
    from statexplore.analysis import eda as E

    ds = H.dataset(tmp_path, "basic", MEAS)
    res, _ = E.plot(r_session, ds, E.PlotRequest(kind, variables, group))
    edu = _edu(res)
    df = D.basic()
    probes = {"n": "nrow(your_data)", "pn": "nrow(ggplot2::layer_data(p))"}
    if kind.startswith("bar") or kind == "ordinal_dist":
        probes.update({"cnt": "cnt$n", "pct": "cnt$percent"})
    if kind == "correlation":
        probes["r"] = "r"
    if kind == "missing":
        probes["mis"] = "mis$percent"
    v = _fresh(edu, res, ds, tmp_path, probes)
    used = variables + ([group] if group else [])
    if kind in ("correlation", "missing"):
        assert v["n"] == [len(df)]
    else:
        assert v["n"] == [int(df[used].notna().all(axis=1).sum())]
    if "cnt" in probes:
        _close(v["cnt"], _tab(res, "Plotted counts", "n"), 0.0, "counts")
        _close(v["pct"], _tab(res, "Plotted counts", "percent"), REL_EXACT, "percent")
    if kind == "correlation":
        _close(v["r"], df[variables].corr(method="pearson").to_numpy().ravel(order="F"), 1e-12, "r")
    if kind == "missing":
        _close(v["mis"], 100 * df[variables].isna().mean().to_numpy(), 1e-12, "% missing")
    if kind == "scatter":
        assert v["pn"] == v["n"]          # one point per complete row


# ------------------------------------------------------------------------------------------- count screening
@pytest.mark.parametrize("policy,adjust", [("per_test", "BH"), ("common", "holm")])
def test_T05_count_screening_route_agrees_in_fresh_R(policy, adjust, r_session, tmp_path):
    from statexplore.analysis import screening as S
    from statexplore.export.edu_code_routes import route_key

    ds = H.dataset(tmp_path, "basic", MEAS)
    spec = S.ScreeningSpec("falls", [X, G2, G3, Z], outcome_kind="count", sample_policy=policy, adjust=adjust)
    tests = S.plan(ds, spec)
    meth = {t.predictor: t.method for t in tests}
    res, _ = S.run(r_session, ds, spec)
    assert route_key(res) == "other.count"
    edu = _edu(res)
    hyp = [h for h in res.values["screening"]["hypotheses"] if h["status"] == "valid"]
    assert len(hyp) == 4 and {h["method"] for h in hyp} == set(meth.values())
    v = _fresh(edu, res, ds, tmp_path, {"stat": "res$statistic", "p": "res$p", "padj": "res$p_adj", "n": "res$n"})
    _close(v["stat"], [h["statistic"] for h in hyp], REL_EXACT, "statistic")
    _close(v["p"], [h["p"] for h in hyp], REL_EXACT, "p")
    _close(v["padj"], [h["p_adj"] for h in hyp], REL_EXACT, "p_adj")
    _close(v["n"], [h["n"] for h in hyp], 0.0, "n")


def test_T05_count_route_only_for_declared_count_independent(r_session, tmp_path):
    from statexplore.analysis import screening as S
    from statexplore.export.edu_code import NOT_AVAILABLE, for_result
    from statexplore.export.edu_code_routes import route_key

    ds = H.dataset(tmp_path, "basic", MEAS)
    res, _ = S.run(r_session, ds, S.ScreeningSpec(Y, [X, G2]))
    assert route_key(res) == "other.screening"
    e = for_result(res)
    assert e.status == NOT_AVAILABLE and "Statistical Screening fits many models" in e.reason


# ------------------------------------------------------------------------------------------- compare approaches
def test_T05_approach_comparison_route_agrees_in_fresh_R(r_session, tmp_path, qtbot):
    from statexplore.analysis import compare_approaches as CA
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.export.edu_code import NEEDS_PROJECT, NOT_AVAILABLE, for_result

    ds = H.dataset(tmp_path, "basic", MEAS)
    src, _ = run_analysis(r_session, ds, BY_KEY["t_independent"], {"dependent": [Y], "group": [G2]}, {"conf": 0.95})
    plan = CA.plan(src, ds, keys=None, mode="common")
    out = CA.run(r_session, plan)
    cmp = out[-1][0]
    fits = [r for r, _a in out[:-1]]
    project = SimpleNamespace(results=[src] + fits + [cmp])
    assert for_result(cmp).status == NOT_AVAILABLE and NEEDS_PROJECT in for_result(cmp).reason
    edu = _edu(cmp, project=project)
    from statexplore.gui.pages.eda import CodeDialog       # GUI: the code window passes its project to the route

    dlg = CodeDialog(cmp, None, dataset=ds, project=project)
    qtbot.addWidget(dlg)
    assert dlg.edu_panel.edu.status == "EXACT_EQUIVALENT" and dlg.edu_panel.edu.code == edu.code
    dlg.close()
    keys = [f.inputs.get("analysis") for f in fits]
    blocks = edu.code.split("\n# ---- Approach ")
    assert len(blocks) == len(fits) + 1

    def tap(code):     # test-only: keep each approach's test statistic before the next block overwrites it
        parts = code.split("\n# ---- Approach ")
        return parts[0] + "".join((f"\nsx_tap_{k} <- tryCatch(unname(test$statistic), error = function(e) NA_real_)"
                                   if k else "") + f"\n# ---- Approach {p}" for k, p in enumerate(parts[1:]))
    probes = {f"s{k}": f"sx_tap_{k + 1}" for k in range(len(fits) - 1)}
    probes[f"s{len(fits) - 1}"] = "unname(test$statistic)"
    v = _fresh(edu, cmp, ds, tmp_path, probes, code_edit=tap)
    stat_cols = {"t_independent": "t", "t_welch": "t", "mann_whitney": "U"}
    for k, (f, key) in enumerate(zip(fits, keys)):
        if key not in stat_cols:
            continue
        t = next(t for t in f.tables if stat_cols[key] in t.columns)
        want = pd.DataFrame(t.rows, columns=t.columns)[stat_cols[key]].to_numpy()[:1]
        _close(v[f"s{k}"], want, REL_EXACT, key)


# ------------------------------------------------------------------------------------------- the 4 kept refusals
def test_T05_owner_kept_routes_stay_not_available_with_reasons():
    from statexplore.export.edu_code_routes import routes

    r = routes()
    kept = ("other.amd_validation", "other.screening", "other.stable", "other.r_console")
    for k in kept:
        assert r[k].status == "NOT_AVAILABLE" and r[k].build is None and len(r[k].reason) > 20, k
    added = ("mixed.mblogit", "other.mixed_comparison", "other.model_comparison", "other.approach_comparison",
             "other.count", "eda.eda_plot", "other.teaching_plot")
    for k in added:
        assert r[k].status == "EXACT_EQUIVALENT" and r[k].build is not None, k
    assert json.dumps(sorted(added)) and len(added) == 7
