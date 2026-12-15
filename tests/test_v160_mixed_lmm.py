"""v1.6.0 workstream E - L01-L03 Gaussian structured LMM fitted by the app against PF113 (committed before these
runs): independent numpy oracle (expected.json, lmm_oracle.py) and native lme4/lmerTest/pbkrtest (reference_r.json).
Tiers (CONTRACTS.md 0.1, predeclared): OBJ, PAR, EXACT."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis import mixed as MX
from statexplore.analysis import mixed_struct as MS
from statexplore.analysis import model_builder as MB

from tests.test_v160_mixed_builder import load

pytestmark = pytest.mark.r
FIX = Path(__file__).parent / "fixtures" / "v160" / "PF113_struct_lmm"
EXP = json.loads((FIX / "expected.json").read_text())["cases"]
REF = json.loads((FIX / "reference_r.json").read_text())
_spec = importlib.util.spec_from_file_location("pf113_oracle", FIX / "expected.py")
ORC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ORC)

CASES = {
    "nested_reml": ("nested", "y ~ x + w + (1 | site/person)", "REML", {}),
    "nested_ml": ("nested", "y ~ x + w + (1 | site/person)", "ML", {}),
    "nested_as_crossed_reml": ("nested", "y ~ x + w + (1 | site) + (1 | person)", "REML",
                               {"crossed": [("site", "person")]}),
    "crossed_reml": ("crossed", "y ~ x + (1 | rater) + (1 | item)", "REML", {"crossed": [("rater", "item")]}),
    "crossed_ml": ("crossed", "y ~ x + (1 | rater) + (1 | item)", "ML", {"crossed": [("rater", "item")]}),
    "slope_corr_reml": ("slopes", "y ~ x1 + x2 + (1 + x1 | group)", "REML", {}),
    "slope_corr_ml": ("slopes", "y ~ x1 + x2 + (1 + x1 | group)", "ML", {}),
    "slope_indep_reml": ("slopes", "y ~ x1 + x2 + (1 + x1 || group)", "REML", {}),
    "multi_slopes_reml": ("slopes", "y ~ x1 + x2 + (1 + x1 + x2 | group)", "REML", {}),
    "slopes_two_groups_reml": ("slopes", "y ~ x1 + x2 + (1 + x1 | group) + (1 + x2 | clinic)", "REML",
                               {"crossed": [("group", "clinic")]}),
    "singular_reml": ("singular", "y ~ x + (1 | g)", "REML", {}),
}


def fit(r_session, tmp_path, case, inference="satterthwaite", **opt):
    csv, f, method, kw = CASES[case]
    ds = load(tmp_path, csv, f"{case}.csv")
    m = MB.parse_formula(f, set(ds.variables), method=method, inference=inference, **kw)
    res, _ = MX.run(r_session, ds, MX.MixedSpec.from_model(m)) if not opt else \
        MS.run(r_session, ds, MX.MixedSpec.from_model(m), MS.StructOptions(**opt))
    assert res.status.value in ("ok", "warning"), res.messages
    return ds, m, res


def table(res, name):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)


def fixed(res):
    fx = table(res, "Fixed effects")
    return fx.set_index("term")


def name_of(ds, col_term):
    return col_term


@pytest.mark.parametrize("case", list(CASES))
def test_L02_L03_lmm_par_and_obj_vs_oracle_and_native(r_session, tmp_path, case):
    ds, m, res = fit(r_session, tmp_path, case)
    e, r = EXP[case], REF[case]
    fx = fixed(res)
    # EXACT: n, grouping level counts, stable ids
    assert res.n_used == e["n"]
    gl = table(res, "Grouping levels")
    assert gl["levels"].tolist() == e["levels"] and gl["block_id"].tolist() == [b.bid() for b in m.random]
    # PAR: fixed effects / SE / Satterthwaite df vs the numpy oracle (independent optimum)
    for nm, o in e["beta"].items():
        a = fx.loc[nm]
        assert abs(a.estimate - o) <= 1e-4 * max(1, abs(o)), (nm, a.estimate, o)
        assert abs(a.se / e["se"][nm] - 1) <= 1e-3, (nm, a.se, e["se"][nm])
        if "satterthwaite_df" in e:
            assert abs(a.df / e["satterthwaite_df"][nm] - 1) <= 1e-3, (nm, a.df, e["satterthwaite_df"][nm])
        assert abs(a.df / r["df_satt"][nm] - 1) <= 1e-3                      # native lmerTest
        p_o = 2 * __import__("scipy.stats", fromlist=["t"]).t.sf(abs(a.estimate / a.se), a.df)
        assert abs(np.log10(a.p) - np.log10(p_o)) <= 1e-8                      # CF: p from its own t and df
    # PAR: variance parameters on the SD scale
    fv = res.values["fit"]
    assert abs(np.sqrt(fv["sigma2"]) - np.sqrt(e["sigma2"])) <= 1e-3 * max(1, np.sqrt(e["sigma2"]))
    for G_app, G_o in zip(fv["G"], e["G"]):
        A, O = np.array(G_app["matrix"], float), np.array(G_o)
        sd_a, sd_o = np.sqrt(np.diag(A)), np.sqrt(np.diag(O))
        assert np.all(np.abs(sd_a - sd_o) <= 1e-3 * np.maximum(1, sd_o)), (sd_a, sd_o)
    # OBJ: the oracle's objective at the app's theta reproduces the app's logLik, and the app is at the optimum
    lmm, reml, _ = ORC.model(case)
    s2 = fv["sigma2"]
    th = lmm.theta_of([np.array(g["matrix"], float) for g in fv["G"]], s2)
    ll_at_app = -lmm.deviance(th, reml) / 2
    assert abs(ll_at_app - fv["logLik"]) <= 1e-9 * abs(fv["logLik"]), (ll_at_app, fv["logLik"])
    assert fv["logLik"] >= e["logLik"] - 1e-6
    # native lme4 logLik (same estimator)
    assert abs(fv["logLik"] - r["logLik"]) <= 1e-6 + 1e-9 * abs(r["logLik"])


def test_L02_singular_reported_never_simplified(r_session, tmp_path):
    e = json.loads((FIX / "expected_boundary.json").read_text())["boundary_reml"]
    ds = load(tmp_path, "boundary")
    m = MB.parse_formula("y ~ x + (1 | g)", set(ds.variables), method="REML", inference="satterthwaite")
    res, _ = MX.run(r_session, ds, MX.MixedSpec.from_model(m))
    assert res.status.value == "warning", res.messages
    assert any("[l02.singular]" in x for x in res.messages)
    assert "l02.singular" in [f["id"] for f in res.values["flags"]]
    assert table(res, "Model fit").singular.iloc[0]
    vc = table(res, "Random effects (variance components)")
    assert vc.block_id.tolist() == ["re:g:1", "residual"]          # the block is kept (never dropped / refitted)
    assert abs(vc.sd_or_corr.iloc[0] - np.sqrt(e["G"][0][0][0])) <= 1e-3      # PAR: SD at the boundary 0
    fx = fixed(res)
    assert abs(fx.estimate.iloc[1] - e["beta"][1]) <= 1e-4
    assert abs(res.values["fit"]["logLik"] - e["logLik"]) <= 1e-6
    rec = table(res, "Suggestions (not applied)")
    assert rec.id.tolist() == ["rec.singular"]
    with pytest.raises(Exception) as ex:
        MS.recommendation_action("auto_refit")
    assert getattr(ex.value, "rid", "") == "l12.recommend.auto_refit"


def test_L01_nesting_changes_the_model_reused_ids(r_session, tmp_path):
    """Adverse control: the same local IDs read as crossed give a different model (both oracle-checked above);
    the app refuses the undeclared reading."""
    _, _, a = fit(r_session, tmp_path, "nested_reml")
    _, _, b = fit(r_session, tmp_path, "nested_as_crossed_reml")
    la, lb = a.values["fit"]["logLik"], b.values["fit"]["logLik"]
    assert abs(la - lb) > 1.0
    assert table(a, "Grouping levels")["levels"].tolist() == [12, 180]
    assert table(b, "Grouping levels")["levels"].tolist() == [12, 15]


def test_L11_kenward_roger_vs_native(r_session, tmp_path):
    ds, m, res = fit(r_session, tmp_path, "nested_reml", inference="kenward_roger")
    fx, r = fixed(res), REF["nested_reml"]
    for nm in r["df_kr"]:
        assert abs(fx.loc[nm].df / r["df_kr"][nm] - 1) <= 1e-3
        assert abs(fx.loc[nm].se / r["se_kr"][nm] - 1) <= 1e-3


def test_L11_asymptotic_z_option(r_session, tmp_path):
    ds, m, res = fit(r_session, tmp_path, "crossed_ml", inference="z")
    fx = fixed(res)
    e = EXP["crossed_ml"]
    for nm in e["beta"]:
        assert pd.isna(fx.loc[nm].df)
        assert abs(fx.loc[nm].se / e["se"][nm] - 1) <= 1e-3
    assert "Wald z" in next(t for t in res.tables if t.name == "Fixed effects").notes


def test_L03_blup_condvar_vs_oracle(r_session, tmp_path):
    ds, m, res = fit(r_session, tmp_path, "nested_reml")
    re = pd.DataFrame(res.values["fit"]["ranef"])
    site = re[(re.block == 1) & (re.effect == "(Intercept)")].set_index("level")["mode"]
    for lev, u in EXP["nested_reml"]["blup_site"].items():
        assert abs(site.loc[lev] - u) <= 1e-3 * max(1, abs(u))      # PAR (BLUPs follow the variance parameters)
    assert (re.cond_sd > 0).all()


def test_L01_design_round_trip_and_nonestimable_retained(r_session, tmp_path):
    ds = load(tmp_path, "rankdef")
    m = MB.parse_formula("y ~ x1 + x2 + x3 + (1 | g)", set(ds.variables), method="REML", inference="satterthwaite")
    res, _ = MX.run(r_session, ds, MX.MixedSpec.from_model(m))
    assert res.status.value in ("ok", "warning"), res.messages
    fx = table(res, "Fixed effects")
    assert fx.column_id.tolist() == ["col:(Intercept)", "col:x1", "col:x2", "col:x3"]
    assert fx.estimable.tolist() == [True, True, True, False]
    assert fx.estimate.isna().tolist() == [False, False, False, True]
    assert res.values["design"]["nonestimable"] == ["col:x3"]


def test_L01_analysis_builder_route_and_typed_record_012(r_session, tmp_path):
    """The same route through the Analysis Builder framework (formula text option) and its schema 0.12 record."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import AnalysisInputError, run_analysis
    from statexplore.core import typed_result as tr

    ds = load(tmp_path, "crossed")
    spec = BY_KEY["mixed_structured"]
    opts = {"formula": "x + (1 | rater) + (1 | item)", "crossed": "rater x item", "family": "gaussian", "link": "",
            "method": "REML", "inference": "satterthwaite", "approximation": "laplace", "nagq": 15, "conf": 0.95}
    res, _ = run_analysis(r_session, ds, spec, {"outcome": ["y"]}, opts)
    assert res.status.value in ("ok", "warning"), res.messages
    fx = fixed(res)
    e = EXP["crossed_reml"]
    for nm, o in e["beta"].items():
        assert abs(fx.loc[nm].estimate - o) <= 1e-4 * max(1, abs(o))
    rec = tr.typed_record(res, origin="at_fit")
    assert rec["schema"] == "sx-typed-result/0.12" and rec["capability_id"] == "L01"
    assert [x["term_id"] for x in rec["effects"]] == ["(Intercept)", "fx:x"]
    import json as _json
    assert tr.verify_stored(_json.loads(_json.dumps(rec)), res)
    bad = _json.loads(_json.dumps(rec))
    bad["effects"][1]["estimate"] = 0.123
    with pytest.raises(tr.TypedResultError):
        tr.verify_stored(bad, res)
    with pytest.raises((AnalysisInputError, Exception)) as ex:          # free-form text refused before any R run
        run_analysis(r_session, ds, spec, {"outcome": ["y"]}, {**opts, "formula": "x + q(1) + (1 | rater)"})
    assert "l01.editor.free_form" in str(ex.value)
