"""v1.5.1 mcar workstream: Little's MCAR test under changes of origin / units (SX150-AUD-001) and degenerate inputs
(SX150-AUD-002).

Oracles (never the app's output; fixture tests/fixtures/v151/SX150-AUD-001, ref_aud001.R, README.md):
* invariance law: every transform is exact in binary64, so d2 / df / p of a transformed data set equal those of the
  untransformed set mathematically; the expected values are the native V15-PF02 tight values (norm::em.norm 1e-12 +
  Little d2 in R, tests/fixtures/v150/V15-PF02/expected.json);
* native norm::em.norm (tight) on each transformed set, and an independent base-R EM written in ref_aud001.R;
* SX150-AUD-002: closed-form algebra (a constant column has zero variance: Sigma singular) and the typed refusal
  contract (mi.mcar.singular_covariance, statexplore.mi.capabilities).
Tolerances: the predeclared V15-PF02 tolerance_vs_tight_native (mi_predeclared_defaults.json, mcar_little).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi.capabilities import capability
from statexplore.mi.mcar import em_mvn, little_mcar
from statexplore.mi.missingness import freeze_view

V150 = Path(__file__).parent / "fixtures" / "v150"
PF02 = V150 / "V15-PF02"
FX = Path(__file__).parent / "fixtures" / "v151" / "SX150-AUD-001"
EXP150 = json.loads((PF02 / "expected.json").read_text(encoding="utf-8"))
EXP = json.loads((FX / "expected.json").read_text(encoding="utf-8"))
TOL = json.loads((V150 / "mi_predeclared_defaults.json").read_text(encoding="utf-8"))["mcar_little"][
    "tolerance_vs_tight_native"]
TRANSFORMS = EXP["transforms"]


def _ds(raw: pd.DataFrame) -> Dataset:
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, Measure.CONTINUOUS) for i, c in enumerate(raw.columns)]
    return Dataset(raw, metas, SourceInfo(path="synthetic.csv", format="csv"))


def _mcar(raw: pd.DataFrame):
    return little_mcar(freeze_view(_ds(raw), list(raw.columns)))


def _transform(raw: pd.DataFrame, name: str) -> pd.DataFrame:
    tr = TRANSFORMS[name]
    out = raw.copy()
    for j, c in enumerate(raw.columns):
        out[c] = raw[c] * float(tr["b"][j]) + float(tr["a"][j])
    back = out.copy()
    for j, c in enumerate(raw.columns):
        back[c] = (out[c] - float(tr["a"][j])) / float(tr["b"][j])
    assert back.equals(raw)                                     # the transform is exact (also checked in R)
    return out


def _close_stat(r, e) -> bool:
    return (abs(r.statistic - e["statistic"]) <= TOL["statistic_abs"] + TOL["statistic_rel"] * abs(e["statistic"])
            and abs(r.p_value - e["p_value"]) <= TOL["p_rel"] * e["p_value"] and r.df == e["df"])


@pytest.mark.parametrize("case", ["pf02_mar", "pf02_mcar"])
@pytest.mark.parametrize("tname", [t for t in TRANSFORMS if t != "identity"])
def test_SX150_AUD_001_mcar_statistic_invariant_to_origin_and_units(case, tname):
    raw = pd.read_csv(PF02 / f"{case}.csv")
    base = _mcar(raw)
    r = _mcar(_transform(raw, tname))
    law = EXP150[case]["tight"]                                  # invariance law: the untransformed native value
    assert r.status == "ok", (r.capability_id, r.reason)
    assert _close_stat(r, law), (r.statistic, law["statistic"])
    assert r.n_patterns == law["n_patterns"] and r.n_used == law["n_used"]
    # app vs itself under the exact transform: far inside the native tolerance (no catastrophic cancellation)
    assert abs(r.statistic - base.statistic) <= 1e-9 * base.statistic and r.df == base.df
    # mu / Sigma transform back exactly as the parameters of the transformed variables
    tr = TRANSFORMS[tname]
    a, b = np.array(tr["a"], float), np.array(tr["b"], float)
    assert np.allclose(np.array(r.mu), a + b * np.array(base.mu), rtol=1e-9, atol=0)
    assert np.allclose(np.array(r.sigma), np.array(base.sigma) * np.outer(b, b), rtol=1e-8, atol=0)
    # native norm::em.norm on the transformed data agrees within the predeclared tolerance where it is itself
    # accurate (it centres in the raw scale; affine_mixed costs it 8e-8 relative: recorded, law is the oracle)
    nat = EXP["cases"][f"{case}|{tname}"]["norm_tight"]
    assert abs(nat["statistic"] - law["statistic"]) <= 1e-7 * law["statistic"]


@pytest.mark.parametrize("case", ["pf02_mar", "pf02_mcar"])
def test_SX150_AUD_001_positive_control_unshifted_fixture_unchanged_and_matches_two_native_oracles(case):
    r = _mcar(pd.read_csv(PF02 / f"{case}.csv"))
    e = EXP150[case]["tight"]
    assert r.status == "ok" and _close_stat(r, e)
    assert np.max(np.abs(np.array(r.mu) - np.array(e["mu"]))) <= TOL["mu_sigma_abs"]
    assert np.max(np.abs(np.array(r.sigma) - np.array(e["sigma"]))) <= TOL["mu_sigma_abs"]
    base_em = EXP["cases"][f"{case}|identity"]["base_em"]                # independent base-R EM
    assert abs(r.statistic - base_em["statistic"]) <= TOL["statistic_abs"] + TOL["statistic_rel"] * base_em["statistic"]


@pytest.mark.parametrize("offset", [1e5, 1e7, 1e8])
def test_SX150_AUD_001_audit_counterexample_offsets(offset):
    """v1.5.0: offset 1e5 -> statistic 25.3917030 (5.3e-6 relative error, outside the predeclared 1e-7: a silently
    inaccurate number); 1e7 -> 100,000 EM iterations (~39 s on the GUI thread) then nonconvergence; 1e8 -> refused as
    singular. All three offsets are exact for PF02 (multiples of 2^-10)."""
    raw = pd.read_csv(PF02 / "pf02_mar.csv")
    r = _mcar(raw + offset)
    assert r.status == "ok" and _close_stat(r, EXP150["pf02_mar"]["tight"])
    assert r.em_iterations < 1000


def test_SX150_AUD_001_em_mvn_public_helper_is_invariant():
    X = pd.read_csv(PF02 / "pf02_mar.csv").to_numpy(float)
    e0 = em_mvn(X)
    e1 = em_mvn(X * 2.0 ** 20 + 1e8)
    assert e0.converged and e1.converged
    assert np.allclose(e1.mu, e0.mu * 2.0 ** 20 + 1e8, rtol=1e-12, atol=0)
    assert np.allclose(e1.sigma, e0.sigma * 2.0 ** 40, rtol=1e-9, atol=0)


def test_SX150_AUD_001_near_singular_positive_control_matches_native():
    raw = pd.read_csv(FX / "near_singular.csv")
    r = _mcar(raw)
    e = EXP["near_singular"]
    assert 1e-10 < e["cor_eigen_ratio"] < 1e-4                           # near-singular but identified
    assert r.status == "ok", (r.capability_id, r.reason)
    assert _close_stat(r, e["norm_tight"]) and _close_stat(r, e["base_em"])
    r2 = _mcar(_transform(raw, "shift_all_1e8"))
    assert r2.status == "ok" and _close_stat(r2, e["norm_tight"])


def test_SX150_AUD_001_genuinely_singular_still_refused_after_shift_and_scale():
    raw = pd.read_csv(PF02 / "pf02_singular.csv")
    for t in ("identity", "shift_all_1e8", "scale_x1_up", "affine_mixed"):
        r = _mcar(_transform(raw, t))
        assert r.status == "refused" and r.capability_id == "mi.mcar.singular_covariance", t
        assert r.statistic is None and r.p_value is None


# ---------------------------------------------------------------------------------------- SX150-AUD-002

def test_SX150_AUD_002_constant_observed_column_typed_refusal_not_LinAlgError():
    raw = pd.read_csv(PF02 / "pf02_mar.csv")
    raw = raw.assign(x1=raw.x1.where(raw.x1.isna(), 1.0))                 # the audit's counterexample
    r = _mcar(raw)                                                       # v1.5.0: numpy.linalg.LinAlgError
    assert r.status == "refused" and r.capability_id == "mi.mcar.singular_covariance"
    assert "x1" in r.reason and r.statistic is None and r.df is None and r.p_value is None
    assert capability("mi.mcar.singular_covariance").kind == "refusal"
    # native: norm stops with a singular-system error, naniar returns a number (recorded, documented divergence)
    assert EXP["constant_x1"]["norm"]["ok"] is False and EXP["constant_x1"]["naniar"]["ok"] is True


@pytest.mark.parametrize("what", ["constant_complete_column", "constant_shifted", "two_constant", "single_value",
                                  "all_missing", "duplicate_column", "linear_combination"])
def test_SX150_AUD_002_degenerate_patterns_return_typed_refusals(what):
    raw = pd.read_csv(PF02 / "pf02_mar.csv")
    if what == "constant_complete_column":
        raw = raw.assign(x4=7.0)                                          # complete constant column
    elif what == "constant_shifted":
        raw = raw.assign(x2=raw.x2.where(raw.x2.isna(), 1e8 + 0.5))
    elif what == "two_constant":
        raw = raw.assign(x1=raw.x1.where(raw.x1.isna(), 2.0), x3=raw.x3.where(raw.x3.isna(), -1.0))
    elif what == "single_value":
        raw = raw.assign(x1=[raw.x1.dropna().iloc[0] if i == raw.x1.first_valid_index() else np.nan
                             for i in raw.index])
    elif what == "all_missing":
        raw = raw.assign(x1=np.nan)
    elif what == "duplicate_column":
        raw = raw.assign(x4=raw.x1)
    elif what == "linear_combination":
        raw = raw.assign(x4=2.0 * raw.x1 - raw.x2)
    expected = {"single_value": "mi.mcar.too_few_observations", "all_missing": "mi.mcar.all_missing_variable"}
    r = _mcar(raw)                                                       # never an exception
    assert r.status == "refused" and r.statistic is None and r.p_value is None and r.reason
    assert r.capability_id == expected.get(what, "mi.mcar.singular_covariance"), (r.capability_id, r.reason)


def test_SX150_AUD_002_pattern_with_one_row_is_valid_positive_control():
    # PF02 MAR has a pattern with a single row ("101"): estimable, matches native (no refusal for few rows)
    r = _mcar(pd.read_csv(PF02 / "pf02_mar.csv"))
    assert r.status == "ok" and any(p["rows"] == 1 for p in r.patterns)
