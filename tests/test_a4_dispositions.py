"""Alpha.4: code changes of the owner-approved Alpha.3 dispositions (AUD10-06 eta^2 interval display; text time
level order warning)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.optimize as so  # noqa: E402
import scipy.stats as sst  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402


def _ds(tmp_path, df):
    p = tmp_path / "d.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


@pytest.mark.r
def test_oneway_eta2_interval_is_displayed(r_session, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.gui.result_view import eta2_interval_text

    rng = np.random.default_rng(4)
    df = pd.DataFrame({"g": np.repeat(["a", "b", "c"], 20), "y": np.r_[rng.normal(0, 1, 20), rng.normal(.6, 1, 20),
                                                                         rng.normal(1, 1, 20)].round(5)})
    ds = _ds(tmp_path, df)
    res, _ = run_analysis(r_session, ds, BY_KEY["anova_oneway"], {"dependent": ["y"], "factors": ["g"]}, {})
    txt = eta2_interval_text(res)
    # independent oracle: invert the noncentral F at the observed F (SciPy)
    F, d1, d2, N = sst.f_oneway(*[df.y[df.g == k] for k in "abc"]).statistic, 2, 57, 60
    lam = lambda p: so.brentq(lambda l: sst.ncf.cdf(F, d1, d2, l) - p, 1e-9, 500) if sst.f.cdf(F, d1, d2) >= p else 0
    lo, hi = lam(0.975) / (lam(0.975) + N), lam(0.025) / (lam(0.025) + N)
    sup = res.values["supplement"]
    assert sup["eta2_ci_low"] == pytest.approx(lo, rel=1e-6) and sup["eta2_ci_high"] == pytest.approx(hi, rel=1e-6)
    assert "95% CI [" in txt and f"{lo:.4g}" in txt and f"{hi:.4g}" in txt


def test_eta2_text_absent_for_other_kinds():
    from statexplore.core.schema import AnalysisResult, EngineInfo
    from statexplore.gui.result_view import eta2_interval_text

    r = AnalysisResult(kind="lm", title="x", engine=EngineInfo(engine="R", version=""), script="", inputs={})
    assert eta2_interval_text(r) == ""


def test_text_time_order_warning(tmp_path):
    from statexplore.analysis.mixed import text_time_order_warning

    df = pd.DataFrame({"id": [1, 1, 1, 2, 2, 2], "t": ["pre", "mid", "post"] * 2, "w": [1, 2, 3] * 2,
                       "y": [1., 2, 3, 2, 3, 4]})
    ds = _ds(tmp_path, df)
    w = text_time_order_warning(ds, "t")
    assert "mid → post → pre" in w and "category order" in w
    assert text_time_order_warning(ds, "w") == "" and text_time_order_warning(ds, None) == ""
    ds.set_variable_field("t", "category_order", ["pre", "mid", "post"])
    assert text_time_order_warning(ds, "t") == ""
