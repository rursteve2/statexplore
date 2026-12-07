"""Alpha.6 integration findings (found while integrating the workstreams; red on the merged tree before the fix)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.viz import export as X  # noqa: E402
from statexplore.viz import payload as P  # noqa: E402
from statexplore.viz import render as R  # noqa: E402
from statexplore.viz import style as S  # noqa: E402

from test_a6_viz import mdata  # noqa: E402,F401
from test_a5_viz import _run  # noqa: E402


@pytest.mark.r
def test_a6_i01_flexplot_on_a_fitted_payload_is_refused_in_the_api_before_anything_is_written(r_session, mdata, tmp_path):
    """A6-I01: viz.render / viz.export raised KeyError 'formula' for flexplot on a fitted payload (the Studio's engine
    check refused it, the API did not). Now a controlled per-class refusal, before any staging folder exists."""
    _, ds = mdata
    res = _run(r_session, ds, "lm", dependent="y", predictors="x")
    p = P.fitted_payloads(res)[0]
    s = S.effective()
    with pytest.raises(ValueError, match="flexplot is not offered for fitted results"):
        R.script(p, s, "flexplot", "", "out.png")
    with pytest.raises(ValueError, match="flexplot is not offered for fitted results"):
        R.render(None, p, s, "flexplot", tmp_path / "r")
    out = tmp_path / "exp"
    out.mkdir()
    with pytest.raises(ValueError, match="flexplot is not offered for fitted results"):
        X.export(None, p, s, "flexplot", out, "png")
    assert list(out.iterdir()) == []
    assert R.engine_refusal(p, "ggplot2") is None


@pytest.mark.r
def test_a6_i02_fitted_line_panel_title_names_the_variable_not_the_internal_alias(r_session, mdata):
    """A6-I02: the lm fitted-line panel was titled 'Fitted relationship: v002' (R alias)."""
    _, ds = mdata
    res = _run(r_session, ds, "lm", dependent="y", predictors="x")
    titles = [p["title"] for p in std.panels(res) if p["id"] == "fitted_line"]
    assert titles == ["Fitted relationship: x"]


@pytest.mark.r
def test_a6_i03_studio_tables_require_the_verified_validation_partition(r_session, mdata):
    """A6-I03 (integration of EXT-A4-21 with REQ-11): the Studio table helper checked only B's partition fingerprint;
    a validation result whose actual roster failed discovery.partition's checks (or whose verified partition identity is
    missing / altered) is now refused."""
    import copy

    from statexplore.analysis import validation
    from statexplore.analysis.models import ModelSpec
    from statexplore.viz import tables as TB

    _, ds = mdata
    cv, _ = validation.cross_validate(r_session, ds, ModelSpec("y", [("x",)], "gaussian"))
    assert cv.values["partition"]["verified"] is True and TB.table_payloads(cv)          # valid control
    for edit, msg in ((lambda r: r.values["partition"].__setitem__("verified", False), "not verified"),
                      (lambda r: r.values.pop("partition"), "not verified"),
                      (lambda r: r.values.__setitem__("partition_identity", None), "partition identity"),
                      (lambda r: r.values.__setitem__("partition_identity", "0" * 64), "partition identity")):
        bad = copy.deepcopy(cv)
        edit(bad)
        with pytest.raises(P.PayloadError, match=msg):
            TB.table_payloads(bad)
