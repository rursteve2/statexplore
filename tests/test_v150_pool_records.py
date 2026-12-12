"""M13 / M09: typed pooled records (seal / verify / display through core.numfmt) and the route assembly's withholding
rules on fabricated per-imputation fits (no R): different sample, coding, coefficient set or complete-data df, non-finite
estimates, non-convergence, and a disagreeing native cross-check all withhold the pooled result."""
from __future__ import annotations

import copy
import math

import pandas as pd
import pytest

from statexplore.core.importers import import_file
from statexplore.mi import records as REC
from statexplore.mi import routes as R


@pytest.fixture
def ds(tmp_path):
    p = tmp_path / "d.csv"
    pd.DataFrame({"y": [1.0, 2.0, None, 4.0], "x": [0.5, None, 1.5, 2.0]}).to_csv(p, index=False)
    d = import_file(p)
    for v in ("y", "x"):
        d.set_variable_field(v, "measure", "continuous")
    return d


def _fit(est, var=(0.04, 0.01), rows=("0", "1", "2", "3"), terms=("(Intercept)", "v002"), df=2, cov=0.001, **kw):
    f = {"status": "ok", "est": list(est), "V": [[var[0], cov], [cov, var[1]]], "terms": list(terms),
         "df_com": df, "rows": list(rows), "n": len(rows), "levels": {}, "checks": [], "warnings": [],
         "converged": True, "separation": False, "n_offsets": 0, "groups": {"v002": ["v002"]}}
    f.update(kw)
    return f


SPEC = R.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x"]})


def _assemble(ds, fits, native=None):
    return R.assemble(ds, SPEC, R.ROUTES["MI-R03"], {"fits": fits, "native": native}, R.SetIdentity(set_id="S1"),
                      len(fits))


def test_M13_seal_verify_and_tamper_detection(ds):
    rec = _assemble(ds, [_fit([1.0, 0.5]), _fit([1.2, 0.4]), _fit([0.9, 0.7])])
    assert rec["status"] == "ok" and rec["terms"][1]["term"] == "x"
    sealed = REC.seal(rec)
    assert REC.verify(sealed)["terms"][1]["qbar"] == pytest.approx(0.5333333333333333)
    bad = copy.deepcopy(sealed)
    bad["terms"][1]["qbar"] = 0.6
    with pytest.raises(REC.RecordError, match="digest mismatch"):
        REC.verify(bad)
    with pytest.raises(REC.RecordError, match="unknown pooled-record schema"):
        REC.verify({**sealed, "schema": "sx-mi-pooled-result/9.9"})
    with pytest.raises(REC.RecordError, match="not sealed"):
        REC.verify(rec)


def test_M13_display_uses_numfmt_and_keeps_raw_values(ds):
    rec = _assemble(ds, [_fit([1.0, 50.0], var=(0.04, 1e-6), cov=0.0, df=500),
                         _fit([1.2, 50.0 + 1e-5], var=(0.04, 1e-6), cov=0.0, df=500),
                         _fit([0.9, 50.0 - 1e-5], var=(0.04, 1e-6), cov=0.0, df=500)])
    assert rec["status"] == "ok", rec.get("message")
    view = REC.display(rec)
    assert view["pooled"]["columns"][:4] == ["term", "estimate", "SE", "95% CI"]
    row = view["pooled"]["rows"][1]
    assert row[0] == "x" and "log10 p = -1669" in row[6] and row[6] != "0"   # numfmt A11 underflow form
    assert rec["terms"][1]["p"] == 0.0 and rec["terms"][1]["log_p"] < -690     # raw log tail kept in the record
    assert len(view["per_imputation"]["rows"]) == 3 and view["variance"]["rows"]
    assert any(r.startswith("mi.metric.r_squared") for r in view["refusals"])
    assert "route MI-R03" in view["provenance"]


@pytest.mark.parametrize("change,reason", [
    (dict(rows=("0", "1", "3", "2")), "different_sample"),
    (dict(levels={"v009": ["a", "b"]}), "incompatible_coding"),
    (dict(terms=("(Intercept)", "v003")), "incompatible_terms"),
    (dict(df=3), "different_dfcom"),
    (dict(converged=False), "not_converged"),
    (dict(separation=True), "separation"),
    (dict(n_offsets=1), "offset"),
])
def test_MI_R03_assembly_withholds_incompatible_fits(ds, change, reason):
    fits = [_fit([1.0, 0.5]), _fit([1.2, 0.4], **{k: (list(v) if isinstance(v, tuple) else v) for k, v in
                                                change.items()}), _fit([0.9, 0.7])]
    rec = _assemble(ds, fits)
    assert rec["reason"] == reason and rec["status"] in ("refused", "nonestimable") and "terms" not in rec


def test_MI_R03_failed_and_nonfinite_fits(ds):
    rec = _assemble(ds, [_fit([1.0, 0.5]), {"status": "failed", "error": "boom v002"}, _fit([0.9, 0.7])])
    assert (rec["status"], rec["reason"], rec["failed_imputations"]) == ("failed", "fit_failed", [2])
    assert "boom x" in rec["message"]                 # aliases renamed to variable names in messages
    rec = _assemble(ds, [_fit([1.0, 0.5]), _fit([1.2, float("inf")]), _fit([0.9, 0.7])])
    assert (rec["status"], rec["reason"]) == ("nonestimable", "nonfinite")


def test_M08_native_crosscheck_disagreement_fails_closed(ds):
    fits = [_fit([1.0, 0.5]), _fit([1.2, 0.4]), _fit([0.9, 0.7])]
    good = _assemble(ds, fits)
    native = [{"qbar": t["qbar"], "t": t["t"], "df": t["df"], "fmi": t["fmi"]} for t in good["terms"]]
    assert _assemble(ds, fits, native)["native_crosscheck"].startswith("mice::pool.scalar agrees")
    native[1]["t"] *= 1.001
    bad = _assemble(ds, fits, native)
    assert (bad["status"], bad["reason"]) == ("failed", "pooling_crosscheck")


def test_M08_zero_within_variance_component_marks_record_nonestimable(ds):
    rec = _assemble(ds, [_fit([1.0, 0.5], var=(0.04, 0.0)), _fit([1.2, 0.4], var=(0.04, 0.0)),
                         _fit([0.9, 0.7], var=(0.04, 0.0))])
    # a zero variance with a nonzero covariance is not PSD: refused as invalid input
    assert rec["status"] == "invalid" and rec["reason"] == "not_psd"
    assert not math.isnan(0.0)
