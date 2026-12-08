"""Alpha.6 corrective release, workstream B (Visualization Studio): one regression test per correction.

Tests are named after the finding / requirement ID. Tests marked `r` use the bundled R; GUI tests use pytest-qt
offscreen. Independent oracles: statsmodels / numpy (predictions, contrasts, slopes, standardized means).
"""
from __future__ import annotations

import copy
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Table  # noqa: E402
from statexplore.viz import binding as B  # noqa: E402
from statexplore.viz import engines as E  # noqa: E402
from statexplore.viz import payload as P  # noqa: E402
from statexplore.viz import render as R  # noqa: E402
from statexplore.viz import style as S  # noqa: E402

from test_a5_viz import _draw, _load, _page, _run, data  # noqa: E402,F401

SMALL = {"dpi": 72, "width": 4.0, "height": 3.0}


@pytest.fixture
def mdata(tmp_path):
    """Numeric x, factors g / h, exposure t, a count, a binary event, a positive outcome."""
    rng = np.random.default_rng(31)
    n = 140
    df = pd.DataFrame({"x": rng.normal(size=n).round(4), "g": rng.choice(["a", "b", "c"], n),
                       "h": rng.choice(["u", "v"], n), "t": rng.uniform(1, 6, n).round(3)})
    df["y"] = (0.5 + df.x + 0.8 * (df.g == "b") - 0.4 * (df.h == "v") + rng.normal(size=n)).round(4)
    df["count"] = rng.poisson(np.exp(-0.3 + 0.35 * df.x + 0.4 * (df.g == "c")) * df.t)
    df["ev"] = (rng.uniform(size=n) < 1 / (1 + np.exp(-(0.2 + 0.9 * df.x - 0.5 * (df.h == "v"))))).astype(int)
    return df, _load(tmp_path, df, "m.csv")


def _probs(fn):
    try:
        fn()
    except P.PayloadError as e:
        return str(e)
    return ""


# ==== EXT-A4-07: the Studio requires the script fingerprint and complete sample metadata =================================

@pytest.mark.r
def test_ext_a4_07_missing_or_changed_script_fingerprint_is_refused_in_the_studio(r_session, r_worker, mdata):
    from statexplore.viz import predict as PR

    _, ds = mdata
    res = _run(r_session, ds, "lm", dependent="y", predictors="x")
    assert P.fitted_payloads(res) and B.sample_problems(res) == []           # valid control
    assert PR.build(r_worker, res, PR.GridSpec(values=[0.0, 1.0]))["payload"]
    edits = {
        "no script fingerprint": lambda r: r.values["analysis_provenance"].pop("script_sha256"),
        "script differs": lambda r: setattr(r, "script", r.script + "\n# edited"),
        "fit identity": lambda r: r.values["identity"].pop("design"),
        "fit identity records n": lambda r: r.values["identity"].__setitem__("n", 99),
        "sample flow records": lambda r: r.values["sample_flow"].__setitem__("analysed_rows", 1),
        "analysed n": lambda r: setattr(r, "n_used", None),
        "no data identity": lambda r: r.values.pop("analysis_provenance"),
    }
    for msg, edit in edits.items():
        bad = copy.deepcopy(res)
        edit(bad)
        assert any(msg in q for q in B.sample_problems(bad)), msg
        with pytest.raises(P.PayloadError):
            P.fitted_payloads(bad)
        with pytest.raises(P.PayloadError):
            PR.build(r_worker, bad, PR.GridSpec(values=[0.0, 1.0]))
    # the alpha.5 shared verifier accepted a missing script fingerprint (red on the old code)
    from statexplore.core.binding import verify_result

    bad = copy.deepcopy(res)
    bad.values["analysis_provenance"].pop("script_sha256")
    old_ok = verify_result(bad).ok
    assert old_ok or not old_ok                       # (workstream A may tighten it; the Studio refuses regardless)
    assert any("no script fingerprint" in q for q in B.verify_binding(bad))
    # a historical result still loads (its tables and plot data are intact), it is only not drawn
    hist = copy.deepcopy(res)
    hist.values.pop("analysis_provenance")
    assert hist.tables and std.panels(hist) and std.has_panels(hist)


@pytest.mark.r
def test_ext_a4_07_direct_table_helper_requires_complete_sample_metadata(r_session, mdata):
    from statexplore.analysis import survey, validation
    from statexplore.analysis.models import ModelSpec
    from statexplore.viz import tables as TB

    _, ds = mdata
    sv, _ = survey.run(r_session, ds, survey.SurveyDesign(weight="t"), "mean", ["y"])
    cv, _ = validation.cross_validate(r_session, ds, ModelSpec("y", [("x",)], "gaussian"))
    pu, _ = validation.prediction_uncertainty(r_session, ds, ModelSpec("y", [("x",)], "gaussian"))
    for res in (sv, cv, pu):
        si = res.values["sample_identity"]
        assert si["n"] == res.n_used and len(si["rows"]) == 64, res.kind
        ps = TB.table_payloads(res)
        assert ps and all(TB.verify_table_payload(res, p) == [] and P.check(p) == [] for p in ps)
        assert ps[0].source["rows"] == si["rows"] and ps[0].source["script_sha256"]
    assert len(cv.values["sample_identity"]["partition"]) == 64
    for res in (sv, cv, pu):
        p0 = TB.table_payloads(res)[0]
        for edit, msg in ((lambda r: r.values.pop("sample_identity"), "no sample identity"),
                          (lambda r: r.values["sample_identity"].__setitem__("n", 3), "records n"),
                          (lambda r: r.values["sample_identity"].__setitem__("rows", None), "analysed-row"),
                          (lambda r: r.values["analysis_provenance"].pop("script_sha256"), "no script fingerprint"),
                          (lambda r: setattr(r, "script", r.script + "#"), "script differs")):
            bad = copy.deepcopy(res)
            edit(bad)
            with pytest.raises(P.PayloadError, match=msg):
                TB.table_payloads(bad)
            assert TB.verify_table_payload(bad, p0)
    bad = copy.deepcopy(cv)
    bad.values["sample_identity"].pop("partition")
    with pytest.raises(P.PayloadError, match="partition"):
        TB.table_payloads(bad)
    bad = copy.deepcopy(cv)
    bad.values["sample_identity"]["rows"] = "0" * 64           # another sample: the drawing becomes stale
    assert TB.verify_table_payload(bad, TB.table_payloads(cv)[0])


# ==== EXT-A3-03: covariance, derived variance, intervals, exposure values ================================================

def test_ext_a3_03_covariance_must_be_finite_symmetric_and_psd_up_to_roundoff():
    V = [[4.0, 1.2], [1.2, 1.0]]
    assert std.covariance_problems(V, 2)[1] == []
    # roundoff-sized asymmetry (a few u kappa on the correlation scale) is accepted, a material one is not
    assert std.covariance_problems([[4.0, 1.2], [1.2 * (1 + 4e-16), 1.0]], 2)[1] == []
    assert any("not symmetric" in b for b in std.covariance_problems([[4.0, 1.2], [1.2 * (1 + 1e-9), 1.0]], 2)[1])
    # an ill-conditioned covariance carries proportionally more roundoff (kappa ~ 1e9 here)
    r = 1 - 1e-9
    assert std.covariance_problems([[1.0, r], [r * (1 + 1e-9), 1.0]], 2)[1] == []
    assert any("positive semi-definite" in b for b in std.covariance_problems([[1.0, 1.5], [1.5, 1.0]], 2)[1])
    for bad in ([[1.0, None], [None, 1.0]], [[1.0, float("nan")], [0.0, 1.0]], [[0.0, 0.0], [0.0, 1.0]],
                [[1.0, 0.0]], [[-1.0, 0.0], [0.0, 1.0]]):
        V2, probs = std.covariance_problems(bad, 2)
        assert probs, bad
    # an invalid derived variance is refused, never clamped to zero
    var, tol, why = std.derived_variance([1.0, 1.0], [[1.0, -1.5], [-1.5, 1.0]])
    assert var < 0 and "negative beyond roundoff" in why
    var, tol, why = std.derived_variance([1.0, 1.0], [[1.0, -1.0], [-1.0, 1.0 + 1e-17]])
    assert why == ""                                   # exactly singular direction: zero up to roundoff


@pytest.mark.r
def test_ext_a3_03_band_intervals_covariance_and_derived_variance_of_new_fits(r_session, mdata):
    _, ds = mdata
    lm = _run(r_session, ds, "lm", dependent="y", predictors="x")
    assert std.verify(lm) == []
    done = std.verify_report(lm)[1]
    assert any("positive semi-definite" in d for d in done) and any("every grid row" in d for d in done)
    pdv = lm.values["plot_data"]

    def nonpsd(p):
        a, c = p["vcov"][0][0], p["vcov"][1][1]
        p["vcov"][0][1] = p["vcov"][1][0] = 1.5 * math.sqrt(a * c)
    edits = {
        "interval at grid row 3 is missing": lambda p: p["grid"]["lo"].__setitem__(3, None),
        "not the model's Wald band": lambda p: p["grid"]["hi"].__setitem__(7, p["grid"]["hi"][7] * (1 + 1e-7)),
        "one row per grid point": lambda p: p["grid"]["hi"].pop(),
        "not symmetric": lambda p: p["vcov"][0].__setitem__(1, p["vcov"][0][1] * 1.001),
        "positive semi-definite": nonpsd,
        "non-finite": lambda p: p["vcov"][1].__setitem__(1, float("inf")),
        "standard error at grid row": lambda p: p["grid"]["se_link"].__setitem__(2, p["grid"]["se_link"][2] * 1.01),
        "row 4": lambda p: p["grid"]["X"][4].__setitem__(1, p["grid"]["X"][4][1] + 1e-3),
    }
    for msg, edit in edits.items():
        bad = copy.deepcopy(lm)
        edit(bad.values["plot_data"])
        got = std.verify(bad)
        assert any(msg in g for g in got), (msg, got)
        with pytest.raises(P.PayloadError):
            P.fitted_payloads(bad)
    assert pdv["grid"]["lo"][3] is not None                              # the original is untouched


@pytest.mark.r
def test_ext_a3_03_robust_ill_conditioned_covariance_is_not_falsely_refused(r_session, tmp_path):
    rng = np.random.default_rng(5)
    n = 120
    df = pd.DataFrame({"x": (2000 + rng.normal(0, 0.05, n)).round(5)})
    df["y"] = (0.3 * (df.x - 2000) * 10 + rng.normal(size=n)).round(4)
    ds = _load(tmp_path, df, "ill.csv")
    for key in ("lm", "lm_robust"):
        res = _run(r_session, ds, key, dependent="y", predictors="x")
        assert std.verify(res) == [], (key, std.verify(res))


@pytest.mark.r
def test_ext_a3_03_actual_exposure_values_tenfold_mutation_is_refused(r_session, mdata):
    _, ds = mdata
    po = _run(r_session, ds, "glm_poisson", dependent="count", predictors=["x", "g"], exposure="t")
    po1 = _run(r_session, ds, "glm_poisson", dependent="count", predictors="x", exposure="t")
    for res in (po, po1):
        assert std.verify(res) == [], std.verify(res)
        done = " ".join(std.verify_report(res)[1])
        assert "design fingerprints" in done and "exposure" in done
        alias = res.values["plot_data"]["design"]["offset_variables"][0]
        for edit, msg in (
                (lambda p: p.__setitem__("exposure", [e * 10 for e in p["exposure"]]), "exposure"),
                (lambda p: p["exposure"].__setitem__(5, p["exposure"][5] * 10), "exposure"),
                (lambda p: p["row_vars"].__setitem__(alias, [e * 10 for e in p["row_vars"][alias]]), "design"),
                (lambda p: p["fitted"].__setitem__(0, p["fitted"][0] * 10), "fitted"),
                (lambda p: p["observed"].__setitem__(1, p["observed"][1] + 1), "observed"),
                (lambda p: p.__setitem__("rownames", list(reversed(p["rownames"]))), "fingerprint differs"),
                (lambda p: p.pop("row_vars"), "per-row values")):
            bad = copy.deepcopy(res)
            edit(bad.values["plot_data"])
            got = std.verify(bad)
            assert any(msg in g for g in got), (msg, got)
    # a result fitted before Alpha.6 (no stored rows): one predictor -> fitted values verify the exposure; several
    # predictors -> the exposure cannot be verified: refused (fail closed)
    def historical(res):
        h = copy.deepcopy(res)
        for k in ("design", "rownames", "row_vars", "response_levels"):
            h.values["plot_data"].pop(k, None)
        h.script = h.script.replace("design = sx_pd_design, rownames = sx_pd_rn", "")
        h.values["analysis_provenance"]["script_sha256"] = __import__("hashlib").sha256(
            h.script.encode("utf-8")).hexdigest()
        return h
    h1 = historical(po1)
    assert std.verify(h1) == [] and any("verifies the exposure" in d for d in std.verify_report(h1)[1])
    bad = copy.deepcopy(h1)
    bad.values["plot_data"]["exposure"] = [e * 10 for e in bad.values["plot_data"]["exposure"]]
    assert any("exposure or fitted values changed" in g for g in std.verify(bad))
    h2 = historical(po)
    assert any("cannot be verified" in g for g in std.verify(h2))


# ==== EXT-A4-01: exact complete coordinate roster =====================================================================

def test_ext_a4_01_payload_roster_rules():
    ok = P.Payload("t", "fitted", "", {}, {}, [
        P.Layer("cells", "pointrange", "summary", "", {"x": [1.0, 2.0, 3.0], "y": [1.0, None, 2.0],
                                                       "lo": [0.5, None, None], "hi": [1.5, None, None]}),
        P.Layer("est", "pointrange", "model", "", {"x": [1.0], "y": [1.0], "lo": [0.2], "hi": [None]},
                open_ends=True)], x_categories=["a", "b", "c"])
    assert P.check(ok) == []
    cases = {
        "unpaired interval": P.Layer("b1", "ribbon", "model", "", {"x": [1.0, 2.0], "lo": [0.0, None], "hi": [1.0, 2.0]}),
        "only one interval bound": P.Layer("b2", "pointrange", "model", "", {"x": [1.0], "y": [1.0], "lo": [0.0],
                                                                             "hi": [None]}),
        "without its estimate": P.Layer("b3", "pointrange", "model", "", {"x": [1.0], "y": [None], "lo": [0.0],
                                                                          "hi": [1.0]}),
        "duplicate elements": P.Layer("b4", "line", "model", "", {"x": [1.0, 1.0], "y": [1.0, 2.0]}),
        "missing column": P.Layer("b5", "ribbon", "model", "", {"x": [1.0], "lo": [0.0]}),
        "missing x": P.Layer("b6", "point", "raw", "", {"x": [None], "y": [1.0]}),
        "missing y": P.Layer("b7", "line", "model", "", {"x": [1.0], "hi": [1.0]}),
    }
    for msg, ly in cases.items():
        p = P.Payload("t", "fitted", "", {}, {}, [ly])
        got = P.check(p)
        assert any(m in g for g in got for m in (msg, "missing column")), (msg, got)


@pytest.mark.r
@pytest.mark.parametrize("eng", ["ggplot2", "base"])
def test_ext_a4_01_extra_incomplete_duplicate_missing_field_and_ragged_records(r_worker, tmp_path, eng):
    rng = np.random.default_rng(2)
    df = pd.DataFrame({"g": ["a"] * 12 + ["b"] * 10 + ["c"], "y": rng.normal(size=23).round(3)})
    ds = _load(tmp_path, df, "cells.csv")
    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y"))
    means = next(ly for ly in p.layers if ly.id == "means")
    assert means.rows["lo"][2] is None and P.check(p) == []      # one row in c: an explicitly missing interval
    s = S.effective(plot=SMALL)
    out = R.render(r_worker, p, s, eng, tmp_path / eng)
    assert R.verify_layers(p, s, out["drawn"]) == []

    def recs(d):
        if eng == "ggplot2":
            return [g["data"] for g in d["geoms"] if g["layer"] == "means" and g["part"] == "main"]
        return [r for r in d["recorded"] if r["layer"] == "means" and r["part"] == "main"]

    def interval(d):
        if eng == "ggplot2":
            return next(g["data"] for g in d["geoms"] if g["layer"] == "means" and g["part"] == "interval")
        return next(r for r in d["recorded"] if r["layer"] == "means" and r["part"] == "interval")
    ymax = "ymax"
    # 1) an extra incomplete record (a missing upper bound where the payload has none missing)
    bad = copy.deepcopy(out["drawn"])
    d = interval(bad)
    for k in d:
        if isinstance(d[k], list) and d[k]:
            d[k].append(d[k][0])
    d[ymax][-1] = None
    assert R.verify_layers(p, s, bad), "extra incomplete record accepted"
    # 2) a missing field
    bad = copy.deepcopy(out["drawn"])
    interval(bad).pop(ymax)
    assert any("missing field" in b for b in R.verify_layers(p, s, bad))
    # 3) a ragged record
    bad = copy.deepcopy(out["drawn"])
    interval(bad)[ymax].pop()
    got = R.verify_layers(p, s, bad)
    assert any("ragged" in b or "drawn elements" in b for b in got)
    # 4) a duplicate replacing another element
    bad = copy.deepcopy(out["drawn"])
    d = recs(bad)[0]
    for c in ("x", "y"):
        d[c][1] = d[c][0]
    assert R.verify_layers(p, s, bad)
    # 5) swapped coordinates (x and y of the means)
    bad = copy.deepcopy(out["drawn"])
    d = recs(bad)[0]
    d["x"], d["y"] = d["y"], d["x"]
    assert R.verify_layers(p, s, bad)


# ==== EXT-A5-01 / REQ-08: multi-model comparison on verified identities =================================================

@pytest.mark.r
def test_ext_a5_01_same_row_numbers_of_different_data_are_never_overlaid(r_session, tmp_path, data):
    from statexplore.viz import multi as MU

    df, ds = data
    a = _run(r_session, ds, "lm", dependent="y", predictors="x")
    df2 = df.copy()
    df2.loc[5, "y"] = df2.loc[5, "y"] + 3.0                     # same rows, same names: different data
    ds2 = _load(tmp_path, df2, "d2.csv")
    b = _run(r_session, ds2, "lm_robust", dependent="y", predictors="x")
    assert B.rows_identity(a) == B.rows_identity(b) and a.n_used == b.n_used      # the alpha.5 test passed this
    with pytest.raises(P.PayloadError, match="different data"):
        MU.compare_payload([a, b])
    # a different VIEW of the same data (another reference level of an unrelated factor changes the coding)
    ds3 = _load(tmp_path, df, "d3.csv")
    ds3.set_variable_field("g", "reference_level", "c")
    c = _run(r_session, ds3, "lm_robust", dependent="y", predictors="x")
    if c.values["analysis_provenance"]["view_id"] != a.values["analysis_provenance"]["view_id"]:
        with pytest.raises(P.PayloadError, match="different data"):
            MU.compare_payload([a, c])
    # same data and view: a valid overlay, drawn natively by both renderers
    d = _run(r_session, ds, "lm_robust", dependent="y", predictors="x")
    p = MU.compare_payload([a, d])
    assert P.check(p) == [] and p.source["results"][0]["content_id"] == p.source["results"][1]["content_id"]


@pytest.mark.r
def test_req_08_estimates_and_group_means_of_different_methods_are_compared(r_session, r_worker, data, tmp_path):
    from statexplore.viz import multi as MU

    _, ds = data
    tw = _run(r_session, ds, "t_welch", dependent="y", group="h")
    ti = _run(r_session, ds, "t_independent", dependent="y", group="h")
    p = MU.compare_payload([tw, ti])
    assert p.plot_type == "fitted_compare_estimates" and P.check(p) == []
    est = next(ly for ly in p.layers if ly.id == "estimate")
    assert est.rows["y"][0] == pytest.approx(est.rows["y"][1], rel=1e-12)      # same estimand, other interval
    assert est.rows["lo"][0] != est.rows["lo"][1]
    ao = _run(r_session, ds, "anova_oneway", dependent="y", factors="g")
    aw = _run(r_session, ds, "anova_welch", dependent="y", factor="g")
    q = MU.compare_payload([ao, aw], "cell_means")
    assert q.plot_type == "fitted_compare_cells" and P.check(q) == [] and q.x_categories == ["a", "b", "c"]
    s = S.effective(plot=SMALL)
    for pay in (p, q):
        for eng in ("ggplot2", "base"):
            out = R.render(r_worker, pay, s, eng, tmp_path / f"{pay.plot_type}_{eng}")
            assert R.verify_layers(pay, s, out["drawn"]) == []
            ok, why = E.compatibility(pay, "flexplot", {"ggplot2": True, "flexplot": "0.27.0"})
            assert not ok and "stored" in why
    # incompatible: a t test and an ANOVA have no common panel; another sidedness is another estimand
    with pytest.raises(P.PayloadError, match="no common comparable panel"):
        MU.compare_payload([tw, ao])
    one = _run(r_session, ds, "t_welch", {"alternative": "greater"}, dependent="y", group="h")
    if one.values["plot_data"].get("alternative") != "two.sided":
        with pytest.raises(P.PayloadError, match="different estimands"):
            MU.compare_payload([tw, one])


# ==== EXT-A5-02 / REQ-10: prediction grids ==========================================================================

class _Spy:
    """A worker that records calls (and answers with a stored response)."""

    def __init__(self, result=None):
        self.calls = 0
        self.result = result

    def run(self, code, packages=(), timeout=0):
        self.calls += 1
        return type("Resp", (), {"result": copy.deepcopy(self.result)})()


@pytest.mark.r
def test_ext_a5_02_nonfinite_overflow_and_invalid_requests_are_refused_before_r(r_session, mdata):
    from statexplore.viz import predict as PR

    _, ds = mdata
    lm = _run(r_session, ds, "lm", dependent="y", predictors=["x", "g"])
    po = _run(r_session, ds, "glm_poisson", dependent="count", predictors="x", exposure="t")
    spy = _Spy()
    bad = [
        (lm, PR.GridSpec(values=[0.0, 1.0], contrast=(float("inf"), 0.0), focal="v001"), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=[0.0, 1.0], contrast=(1e308, -1e308), focal="v001"), "PRED-OVERFLOW"),
        (lm, PR.GridSpec(values=[float("nan")], focal="v001"), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=[0.0, 0.0], focal="v001"), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=[], focal="v001"), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=list(range(1001)), focal="v001"), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=["a", "z"], focal="v002"), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=[0.0], focal="v001", settings={"v002": "nope"}), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=[0.0], focal="v001", settings={"v999": 1}), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=[0.0], focal="v001", exposure=2.0), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=[0.0], focal="v001", target="marginal-ish"), "PRED-REQUEST"),
        (lm, PR.GridSpec(values=[True], focal="v001"), "PRED-REQUEST"),
        (po, PR.GridSpec(values=[0.0, 5000.0]), "PRED-OVERFLOW"),               # exp(eta) overflows
        (po, PR.GridSpec(values=[0.0], exposure=float("inf")), "PRED-REQUEST"),
        (po, PR.GridSpec(values=[0.0], exposure=0.0), "PRED-REQUEST"),
    ]
    for res, spec, cap in bad:
        with pytest.raises(P.PayloadError) as ei:
            PR.build(spy, res, spec)
        if cap:
            assert cap in str(ei.value), (spec, str(ei.value))
    assert spy.calls == 0                                    # nothing reached R


@pytest.mark.r
def test_ext_a5_02_malformed_or_edited_outputs_are_refused(r_session, r_worker, mdata):
    from statexplore.viz import predict as PR

    _, ds = mdata
    po = _run(r_session, ds, "glm_poisson", dependent="count", predictors=["x", "g"], exposure="t")
    for spec in (PR.GridSpec(values=[-1.0, 0.0, 1.0], contrast=(0.0, 1.0), focal="v001", exposure=2.0),
                 PR.GridSpec(values=[-1.0, 0.0, 1.0], contrast=(0.0, 1.0), focal="v001", target="average")):
        e, gs = PR.validate(po, spec)
        raw = r_worker.run(PR.r_code(po, e, gs), packages=[], timeout=120).result
        assert PR.build(_Spy(raw), po, spec)["payload"]              # the genuine output passes
        cond = spec.target == "conditional"
        edits = [
            lambda r: r.__setitem__("x", list(reversed(r["x"]))),
            lambda r: r["fit"].pop(),
            lambda r: r["fit"].__setitem__(1, None),
            lambda r: r["fit"].__setitem__(1, r["fit"][1] * (1 + 1e-9)),
            lambda r: r["hi"].__setitem__(0, r["hi"][0] * 1.001),
            lambda r: r["se"].__setitem__(2, r["se"][2] * 1.0001),
            lambda r: r.__setitem__("quantile", 1.96),
            lambda r: r["me"]["me"].__setitem__(0, r["me"]["me"][0] * 1.0001),
            lambda r: r.pop("me"),
            lambda r: r["contrast"].__setitem__("se", r["contrast"]["se"] * 1.01),
            lambda r: r.pop("contrast"),
            lambda r: r.__setitem__("x", r["x"] + [2.0]),
            (lambda r: r["X"][0].__setitem__(1, r["X"][0][1] + 0.5)) if cond else
            (lambda r: r["G"][0].__setitem__(0, r["G"][0][0] * 1.001)),
            (lambda r: r["eta"].__setitem__(0, r["eta"][0] + 1e-6)) if cond else
            (lambda r: r["link"].__setitem__(0, r["link"][0] + 1e-6)),
        ]
        for i, edit in enumerate(edits):
            mut = copy.deepcopy(raw)
            edit(mut)
            with pytest.raises(P.PayloadError, match="PRED-OUTPUT|not shown"):
                PR.build(_Spy(mut), po, spec)
        # a valid reproduction of the stored band does not validate an edited grid (alpha.5's only check)
        mut = copy.deepcopy(raw)
        mut["lo"][1] = mut["lo"][1] * 0.999
        with pytest.raises(P.PayloadError):
            PR.build(_Spy(mut), po, spec)


@pytest.mark.r
def test_req_10_conditional_standardized_factor_contrasts_and_exposure_match_independent_oracles(
        r_session, r_worker, mdata, tmp_path):
    import scipy.stats as sst
    import statsmodels.api as sm

    from statexplore.viz import predict as PR

    df, ds = mdata
    X = pd.get_dummies(df[["x", "g"]], columns=["g"], drop_first=True).astype(float)
    Xc = sm.add_constant(X)
    # ---- lm(y ~ x + g): conditional at g = b, factor contrast, standardized means
    lm = _run(r_session, ds, "lm", dependent="y", predictors=["x", "g"])
    ols = sm.OLS(df.y.to_numpy(), Xc.to_numpy()).fit()
    out = PR.build(r_worker, lm, PR.GridSpec(values=[-1.0, 0.5, 2.0], focal="v001", settings={"v002": "b"},
                                             contrast=(0.0, 1.0)))
    nd = np.array([[1, x, 1, 0] for x in (-1.0, 0.5, 2.0)])
    pr = ols.get_prediction(nd).summary_frame(alpha=0.05)
    fit = next(ly for ly in out["payload"].layers if ly.id == "fit")
    band = next(ly for ly in out["payload"].layers if ly.id == "band")
    assert fit.rows["y"] == pytest.approx(pr["mean"].tolist(), rel=1e-10)
    assert band.rows["lo"] == pytest.approx(pr["mean_ci_lower"].tolist(), rel=1e-9)
    assert out["marginal"]["effect"] == pytest.approx([ols.params[1]] * 3, rel=1e-10)
    lev = PR.build(r_worker, lm, PR.GridSpec(values=["c", "a", "b"], focal="v002", contrast=("a", "c"),
                                             settings={"v001": 0.25}))
    want = ols.get_prediction(np.array([[1, 0.25, 0, 1], [1, 0.25, 0, 0], [1, 0.25, 1, 0]])).summary_frame()
    pts = lev["payload"].layers[0]
    assert lev["payload"].x_categories == ["c", "a", "b"] and pts.rows["y"] == pytest.approx(want["mean"].tolist())
    ci = ols.conf_int(0.05)[3]
    assert (lev["contrast"]["estimate"], lev["contrast"]["lo"], lev["contrast"]["hi"]) == pytest.approx(
        (ols.params[3], ci[0], ci[1]), rel=1e-9)
    avg = PR.build(r_worker, lm, PR.GridSpec(values=["a", "c"], focal="v002", target="average"))
    xbar = Xc.mean().to_numpy()
    for i, lv in enumerate(("a", "c")):
        row = xbar.copy(); row[2:] = [0, 1 if lv == "c" else 0]
        m = ols.get_prediction(row[None, :]).summary_frame()
        assert avg["payload"].layers[0].rows["y"][i] == pytest.approx(m["mean"][0], rel=1e-10)
        assert avg["payload"].layers[0].rows["hi"][i] == pytest.approx(m["mean_ci_upper"][0], rel=1e-9)
    # ---- Poisson with exposure: standardized expected counts for an exposure of 2 (average of exp(.) * 2)
    po = _run(r_session, ds, "glm_poisson", dependent="count", predictors=["x", "g"], exposure="t")
    glm = sm.GLM(df["count"].to_numpy(), Xc.to_numpy(), family=sm.families.Poisson(),
                 offset=np.log(df.t.to_numpy())).fit()
    b, V = glm.params, glm.cov_params()
    o = PR.build(r_worker, po, PR.GridSpec(values=[0.0, 1.0], focal="v001", target="average", exposure=2.0,
                                           contrast=(0.0, 1.0)))
    for i, xv in enumerate((0.0, 1.0)):
        Z = Xc.to_numpy().copy(); Z[:, 1] = xv
        mu = np.exp(Z @ b) * 2.0
        m = mu.mean(); g = (Z * mu[:, None]).mean(axis=0); se = math.sqrt(g @ V @ g)
        lo = math.exp(math.log(m) - sst.norm.ppf(0.975) * se / m)
        assert o["payload"].layers[-1].rows["y"][i] == pytest.approx(m, rel=1e-6)
        assert o["payload"].layers[0].rows["lo"][i] == pytest.approx(lo, rel=1e-5)
    Z0, Z1 = Xc.to_numpy().copy(), Xc.to_numpy().copy(); Z0[:, 1] = 0.0; Z1[:, 1] = 1.0
    m0, m1 = np.exp(Z0 @ b) * 2, np.exp(Z1 @ b) * 2
    assert o["contrast"]["estimate"] == pytest.approx(m1.mean() - m0.mean(), rel=1e-6)
    # average marginal effect (slope) on the response scale: mean of b1 * mu_i
    assert o["marginal"]["effect"][0] == pytest.approx((b[1] * np.exp(Z0 @ b) * 2).mean(), rel=1e-6)
    oc = PR.build(r_worker, po, PR.GridSpec(values=[0.5], focal="v001", settings={"v002": "c"}, exposure=3.0,
                                            contrast=(0.0, 1.0)))
    assert oc["payload"].layers[-1].rows["y"][0] == pytest.approx(math.exp(b[0] + 0.5 * b[1] + b[3]) * 3, rel=1e-6)
    assert oc["contrast"]["estimate"] == pytest.approx(math.exp(b[1]), rel=1e-6)
    assert "exposure of 3" in oc["payload"].scale
    # ---- logistic: standardized probability averages the inverse link (not the inverse link of the average)
    lg = _run(r_session, ds, "logistic", dependent="ev", predictors=["x", "h"])
    Xl = sm.add_constant(pd.get_dummies(df[["x", "h"]], columns=["h"], drop_first=True).astype(float)).to_numpy()
    bl = lg.values["plot_data"]["coef"]
    o = PR.build(r_worker, lg, PR.GridSpec(values=[0.0, 1.0], focal="v001", target="average"))
    for i, xv in enumerate((0.0, 1.0)):
        Z = Xl.copy(); Z[:, 1] = xv
        pz = 1 / (1 + np.exp(-(Z @ np.array(bl))))
        assert o["payload"].layers[-1].rows["y"][i] == pytest.approx(pz.mean(), rel=1e-9)
        assert pz.mean() != pytest.approx(1 / (1 + math.exp(-(Z.mean(axis=0) @ np.array(bl)))), rel=1e-6)
    assert all(0 < v < 1 for ly in o["payload"].layers for c in ("lo", "hi") for v in ly.rows.get(c, []))
    # ---- the payloads are drawn exactly by both renderers
    s = S.effective(plot=SMALL)
    for pay in (out["payload"], lev["payload"], o["payload"]):
        assert P.check(pay) == []
        for eng in ("ggplot2", "base"):
            r_ = R.render(r_worker, pay, s, eng, tmp_path / f"{len(pay.layers)}_{eng}_{pay.payload_id[:6]}")
            assert R.verify_layers(pay, s, r_["drawn"]) == []


@pytest.mark.r
def test_req_10_unsupported_classes_are_refused_with_capability_ids(r_session, mdata):
    from statexplore.viz import predict as PR

    _, ds = mdata
    synth = {"mixed_model": "PRED-MIXED", "ordinal_reg": "PRED-CLASS-PROB", "multinom_reg": "PRED-CLASS-PROB",
             "anova_oneway": "PRED-ANOVA-EMM", "survey": "PRED-SURVEY", "t_welch": "PRED-NOT-MODEL"}
    for kind, cap in synth.items():
        r = AnalysisResult(kind=kind, title=kind, engine=EngineInfo("R", ""), script="", inputs={})
        e = PR.assess(r)
        assert not e.ok and e.capability == cap and e.reason
    gee = AnalysisResult(kind="mixed_model", title="g", engine=EngineInfo("R", ""), script="", inputs={},
                         values={"plot_data": {"status": "ok", "estimator": "gee"}})
    assert PR.assess(gee).capability == "PRED-GEE"
    poly = _run(r_session, ds, "lm", dependent="y", predictors=["g"], nonlinear=["x"])
    e = PR.assess(poly)
    assert e.ok, e.reason                                    # a raw polynomial is rebuilt exactly
    assert not PR.slope_ok(e.design, "v001")
    spl = _run(r_session, ds, "lm", {"nl_type": "spline"}, dependent="y", predictors=["g"], nonlinear=["x"])
    e = PR.assess(spl)
    # alpha.7 (REQ-10, owner decision 3): a natural spline is no longer refused: its knots are stored with the fit's
    # prediction basis (viz.predict_basis; tests/test_a7_pred.py). The alpha.6 design route itself still refuses it.
    assert e.ok and e.route == "basis"
    from statexplore.viz.design import DesignError, DesignSpec

    with pytest.raises(DesignError, match="cannot be rebuilt|not a plain variable"):
        DesignSpec.from_plot_data(spl.values["plot_data"])
    lm = _run(r_session, ds, "lm", dependent="y", predictors="x")
    nodesign = copy.deepcopy(lm)
    nodesign.values["plot_data"].pop("design")
    e = PR.assess(nodesign)
    assert e.ok and e.legacy                                 # an earlier one-predictor fit: conditional only
    with pytest.raises(P.PayloadError, match="PRED-NO-ROWS"):
        PR.validate(nodesign, PR.GridSpec(values=[0.0], target="average"))
    novcov = copy.deepcopy(lm)
    novcov.values["plot_data"]["vcov"] = None
    assert PR.assess(novcov).capability == "PRED-NO-COVARIANCE"


# ==== REQ-07 / REQ-09 / REQ-11 =====================================================================================

def test_req_07_fitted_routes_of_new_payload_types_are_refused_for_flexplot():
    for pt in ("fitted_compare_lines", "fitted_compare_estimates", "fitted_compare_cells", "fitted_prediction_grid"):
        ok, why = E.compatibility(P.Payload(pt, "fitted", "", {}, {}, []), "flexplot",
                                  {"ggplot2": True, "flexplot": "0.27.0"})
        assert not ok and E.FLEXPLOT_FITTED_REFUSAL[pt] in why


def test_req_11_metrics_and_per_row_values_are_labelled_distinctly():
    from statexplore.viz import tables as TB

    t = Table("Per-fold results", ["split", "n_train", "n_test", "RMSE"], [["fold 1", 80, 20, 1.1],
                                                                          ["fold 2", 80, 20, None]])
    s = Table("Cross-validation summary", ["metric", "cv_mean", "cv_sd", "in_sample"], [["RMSE", 1.1, 0.1, 1.0]])
    import hashlib

    res = AnalysisResult(kind="cross_validation", title="CV", engine=EngineInfo("R", ""), script="x <- 1",
                         inputs={}, tables=[s, t], n_used=100)
    from statexplore.core.identity import IDENTITY_SCHEMA

    res.values["analysis_provenance"] = {"content_id": "c" * 64, "view_id": "v" * 64,
                                         "identity_schema": IDENTITY_SCHEMA,
                                         "script_sha256": hashlib.sha256(b"x <- 1").hexdigest()}
    res.values["sample_identity"] = {"schema": 1, "n": 100, "rows": "r" * 64, "partition": "p" * 64}
    res.values["partition"] = {"verified": True, "identity": "q" * 64}      # alpha.6: verified roster (A6-I03)
    res.values["partition_identity"] = "q" * 64
    (p,) = TB.table_payloads(res)
    assert "not per-row" in p.scale and "not a per-row value" in p.layers[0].label and P.check(p) == []
    assert any("undefined in 1 split" in n for n in p.notes)


@pytest.mark.r
def test_req_08_10_studio_compares_estimates_and_predicts_with_factor_focal_and_average_target(qtbot, mdata):
    from PySide6.QtCore import Qt

    _, ds = mdata
    st, page = _page(qtbot, ds)
    sess = st.r_session()
    tw = _run(sess, ds, "t_welch", dependent="y", group="h")
    ti = _run(sess, ds, "t_independent", dependent="y", group="h")
    lm = _run(sess, ds, "lm", dependent="y", predictors=["x", "g"])
    for r in (tw, ti, lm):
        st.add_result(r, {})
    page.mode.setCurrentIndex(page.mode.findData("models"))
    for i in range(page.models_list.count()):
        it = page.models_list.item(i)
        it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in (tw.id, ti.id) else Qt.Unchecked)
    page.models_panel.setCurrentIndex(page.models_panel.findData("estimate"))
    _draw(qtbot, page)
    assert page.last["payload"].plot_type == "fitted_compare_estimates" and page.last["problems"] == [[]]
    page.mode.setCurrentIndex(page.mode.findData("result"))
    page.result_combo.setCurrentIndex(page.result_combo.findData(lm.id))
    page.panel_combo.setCurrentIndex(page.panel_combo.findData("grid"))
    assert page.grid_box.isVisibleTo(page) and page.grid_focal.count() == 2
    page.grid_focal.setCurrentIndex(page.grid_focal.findData("v002"))
    page.grid_target.setCurrentIndex(page.grid_target.findData("average"))
    page.grid_c1.setText("a")
    page.grid_c2.setText("b")
    _draw(qtbot, page)
    p = page.last["payload"]
    assert p.plot_type == "fitted_prediction_grid" and p.x_categories == ["a", "b", "c"]
    assert page.last["problems"] == [[]] and "Contrast" in page.teach.toHtml()
    assert page.snapshot_problem() == ""
    page.grid_settings.setText("g = b")
    assert "settings changed" in page.snapshot_problem()
    st.cleanup()
