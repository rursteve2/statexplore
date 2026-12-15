"""v1.6.0 workstream E - L11 model comparison: eligibility refusals, ML refits for fixed-effect LRTs, REML random-
effect comparisons, the 50:50 chi-bar boundary rule (with its MC Type I calibration, PF113 calibration_chibar.json) and
the parametric bootstrap. Oracle log-likelihoods: PF113 lmm_oracle.py (independent optimisation)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from statexplore.analysis import mixed as MX
from statexplore.analysis import mixed_struct as MS
from statexplore.analysis import model_builder as MB
from statexplore.core.refusals import Refused

from tests.test_v160_mixed_builder import load as _load

pytestmark = pytest.mark.r
FIX = Path(__file__).parent / "fixtures" / "v160" / "PF113_struct_lmm"
_s = importlib.util.spec_from_file_location("pf113_lmm_oracle_c", FIX / "lmm_oracle.py")
LO = importlib.util.module_from_spec(_s)
sys.modules["pf113_lmm_oracle_c"] = LO
_s.loader.exec_module(LO)
G = dict(method="REML", inference="satterthwaite")


def load(tmp_path, csv, df=None):
    d = pd.read_csv(FIX / f"{csv}.csv") if df is None else df
    return _load(tmp_path, d, f"{csv}.csv"), d


def P(ds, f, **kw):
    return MB.parse_formula(f, set(ds.variables), **{**G, **kw})


def tab(res, name):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)


def test_L11_fixed_effects_lrt_on_ml_refits(r_session, tmp_path):
    ds, d = load(tmp_path, "nested")
    small, large = P(ds, "y ~ x + (1 | site/person)"), P(ds, "y ~ x + w + (1 | site/person)")
    res, _ = MS.compare(r_session, ds, small, large, "lrt")
    blk = lambda: [LO.Block(d.site.astype(str).to_numpy(), np.ones((len(d), 1))),  # noqa: E731
                   LO.Block((d.site.astype(str) + "/" + d.person.astype(str)).to_numpy(), np.ones((len(d), 1)))]
    l0 = LO.LMM(d.y, np.column_stack([np.ones(len(d)), d.x]), blk()).fit(False)["logLik"]
    l1 = LO.LMM(d.y, np.column_stack([np.ones(len(d)), d.x, d.w]), blk()).fit(False)["logLik"]
    T = 2 * (l1 - l0)
    assert res.values["relation"] == "fixed" and res.values["df"] == 1
    assert abs(res.values["T"] - T) <= 1e-5
    assert abs(np.log10(res.values["p"]) - np.log10(stats.chi2.sf(T, 1))) <= 1e-3
    assert "ML fits" in res.tables[1].notes


def test_L11_boundary_chibar_and_naive_refused(r_session, tmp_path):
    ds, d = load(tmp_path, "crossed")
    small = P(ds, "y ~ x + (1 | rater)")
    large = P(ds, "y ~ x + (1 | rater) + (1 | item)", crossed=[("rater", "item")])
    for t in ("naive", "lrt"):
        with pytest.raises(Refused) as e:
            MS.compare(r_session, ds, small, large, t)
        assert e.value.rid == "l11.compare.boundary_naive"
    res, _ = MS.compare(r_session, ds, small, large, "chibar")
    X = np.column_stack([np.ones(len(d)), d.x])
    br = LO.Block(d.rater.astype(str).to_numpy(), np.ones((len(d), 1)))
    bi = LO.Block(d.item.astype(str).to_numpy(), np.ones((len(d), 1)))
    T = 2 * (LO.LMM(d.y, X, [br, bi]).fit(True)["logLik"] - LO.LMM(d.y, X, [br]).fit(True)["logLik"])
    assert abs(res.values["T"] - T) <= 1e-5 and res.values["relation"] == "boundary1"
    assert res.values["p"] == pytest.approx(0.5 * stats.chi2.sf(res.values["T"], 1), rel=1e-12)


def test_L11_chibar_mc_type1_calibration():
    """MC tier (CONTRACTS 0.1): R = 2000 null replicates; rejection <= alpha + 3 MCSE (and not below by > 4 MCSE)."""
    c = json.loads((FIX / "calibration_chibar.json").read_text())
    assert c["valid"] + c["failed"] == c["R"] == 2000 and c["failed"] == 0
    assert c["rejection_chibar"] <= 0.05 + 3 * c["mcse"]
    assert c["rejection_chibar"] >= 0.05 - 4 * c["mcse"]
    assert c["rejection_naive"] < c["rejection_chibar"]          # the refused rule is conservative


def test_L11_interior_covariance_comparison_ordinary_lrt(r_session, tmp_path):
    ds, d = load(tmp_path, "slopes")
    small, large = P(ds, "y ~ x1 + x2 + (1 + x1 || group)"), P(ds, "y ~ x1 + x2 + (1 + x1 | group)")
    res, _ = MS.compare(r_session, ds, small, large, "lrt")
    assert res.values["relation"] == "interior" and res.values["df"] == 1
    import json as _j
    e = _j.loads((FIX / "expected.json").read_text())["cases"]
    T = 2 * (e["slope_corr_reml"]["logLik"] - e["slope_indep_reml"]["logLik"])
    assert abs(res.values["T"] - T) <= 1e-5


def test_L11_parametric_bootstrap_counts(r_session, tmp_path):
    ds, d = load(tmp_path, "crossed")
    small = P(ds, "y ~ x + (1 | rater)", method="ML")
    large = P(ds, "y ~ x + (1 | rater) + (1 | item)", crossed=[("rater", "item")], method="ML")
    res, _ = MS.compare(r_session, ds, small, large, "pboot", B=60, seed=11)
    pb = res.values["pboot"]
    assert pb["valid"] + pb["failed"] == 60 and 0 <= pb["p"] <= 1
    assert abs(pb["LRT"] - res.values["T"]) <= 1e-6
    assert "B = 60, seed 11" in res.tables[1].notes


def test_L11_eligibility_refusals(r_session, tmp_path):
    ds, d = load(tmp_path, "nested")
    a, _ = MX.run(r_session, ds, MX.MixedSpec.from_model(P(ds, "y ~ x + (1 | site/person)")))
    b, _ = MX.run(r_session, ds, MX.MixedSpec.from_model(P(ds, "y ~ x + w + (1 | site/person)")))
    with pytest.raises(Refused) as e:
        MS.compare_check(a, b)
    assert e.value.rid == "l11.compare.reml_different_fixed"
    c, _ = MX.run(r_session, ds, MX.MixedSpec.from_model(P(ds, "y ~ x + w + (1 | site/person)", method="ML")))
    with pytest.raises(Refused) as e:
        MS.compare_check(b, c)
    assert e.value.rid == "l11.compare.incompatible_likelihood"
    d2 = d.copy()
    d2.loc[d2.index[:7], "w"] = np.nan
    ds2, _ = load(tmp_path, "nested_missing", d2)
    with pytest.raises(Refused) as e:
        MS.compare(r_session, ds2, P(ds2, "y ~ x + (1 | site/person)"), P(ds2, "y ~ x + w + (1 | site/person)"), "lrt")
    assert e.value.rid == "l11.compare.different_sample"
