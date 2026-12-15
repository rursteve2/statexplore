"""v1.6.0 workstream G - registration and records: typed records schema 0.12 (verify_stored), capabilities, the
Analysis Builder surface (run_analysis applies the spec's finalize hook, so the builder result carries the same
level-specific table, assumptions and flags as the workspace), and stored-record isolation of refusals."""
from __future__ import annotations

import pytest

from statexplore.analysis import mlmed as MED
from tests.test_v160_med_mediation import V, load, table

pytestmark = pytest.mark.r


def test_REG_typed_record_schema_012_and_registry(r_session, tmp_path):
    from statexplore.core import registry
    from statexplore.core import typed_result as TR

    ds, d = load(tmp_path, "med111_opp")
    res, _ = MED.run(r_session, ds, MED.KIND_MED, V, dict(interval="mc_independent", R=2000))
    rec = TR.typed_record(res, "at_fit")
    assert rec["schema"] == "sx-typed-result/0.12" and rec["production_key"] == "mlmed_mediation"
    assert TR.verify_stored(rec, res) is not None
    eff = {e["quantity"]: e for e in rec["effects"]}
    assert eff["ind.within"]["estimate"] == res.values["mlmed"]["quantities"]["ind.within"]
    assert rec["sample"]["clusters"] == 40
    assert registry.capability("mlmed_mediation").capability_id == "M01"
    assert registry.capability("mlmed_moderation").capability_id == "M05"
    refused, _ = MED.run(None, ds, MED.KIND_MED, V, dict(decomposition="none"))
    rec2 = TR.typed_record(refused, "derived")
    assert rec2["status"] != "ok"


def test_REG_analysis_builder_surface_is_finalized(r_session, tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import AnalysisInputError, run_analysis

    ds, d = load(tmp_path, "med111_opp")
    res, _ = run_analysis(r_session, ds, BY_KEY["mlmed_mediation"], V, dict(interval="mc_independent", R=2000,
                                                                          order="concurrent"))
    t = table(res, "Level-specific indirect estimates")
    assert t.quantity.tolist() == ["ind.within", "ind.between"]
    assert "Assumptions" in [x.name for x in res.tables]
    assert [f["id"] for f in res.values["flags"]] == ["m04.concurrent"]
    assert "indirect association" in res.values["interpretation"]
    with pytest.raises(AnalysisInputError) as e:             # typed refusal before R on the builder surface
        run_analysis(r_session, ds, BY_KEY["mlmed_mediation"], V, dict(order="y_before_m"))
    assert "[m04.time_order]" in str(e.value) and "Supported alternative" in str(e.value)
