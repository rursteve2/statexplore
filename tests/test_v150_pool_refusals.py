"""V15-PF09 / V15-PF12 and matrix 08 completeness: every MI route R01-R22 is registered with a status, capability id
and (when refused) reason + alternatives; every production analysis key is either MI-poolable or refused with a stable
id; design-aware routes and AMD + MI refuse with their evidence; the v1.4 AMD validation deferrals are unchanged."""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from statexplore.analysis.builders import SPECS
from statexplore.mi import amd_mi
from statexplore.mi import routes as R
from statexplore.mi.route_capabilities import METRIC_REFUSALS

FX = Path(__file__).parent / "fixtures" / "v150"


def test_MI_R22_every_route_registered_and_every_production_key_decided():
    assert sorted(R.ROUTES) == [f"MI-R{i:02d}" for i in range(1, 23)]
    for r in R.ROUTES.values():
        assert r.capability_id.startswith("mi.route.r")
        if r.status == "refused":
            assert r.refusal and r.capability_id.endswith(".refused")
    for s in SPECS:
        if R.mi_pool_allowed(s.key):
            assert R.route_for(s.key) is not None
        else:
            cap, why = R.refusal_text(s.key)
            assert cap == "mi.route.r22.refused" and why, s.key
    core = {"t_one_sample", "t_independent", "t_welch", "t_paired", "lm", "ancova", "logistic", "glm_poisson"}
    assert core <= {s.key for s in SPECS if R.mi_pool_allowed(s.key)}


@pytest.mark.parametrize("rid", ["MI-R12", "MI-R13", "MI-R14", "MI-R20"])
def test_MI_R12_R14_R20_design_aware_routes_refused_with_reason(rid):
    r = R.ROUTES[rid]
    assert r.status == "refused" and r.capability_id == f"mi.route.{rid[3:].lower()}.refused"
    assert "design-aware" in r.refusal or "design contract" in r.refusal
    assert r.alternatives
    for key in ("anova_rm", "anova_mixed"):
        assert not R.mi_pool_allowed(key)
    assert "survey" in METRIC_REFUSALS["mi.design.weights_clusters"]


def test_MI_R18_R19_amd_refusals_and_ignore_evidence():
    cap, why = amd_mi.refusal("selection")
    assert cap == "mi.route.r18.refused" and "Alternatives" in why and "averaging AIC" in why
    cap, why = amd_mi.refusal("validation")
    assert cap == "mi.route.r19.refused" and "polr and polyreg" in why
    pinned = {r["target_method"].split(":")[1]: r["outcome"] for r in
              csv.DictReader((FX / "V15-PF12" / "ignore_experiment.csv").open(encoding="utf-8"))}
    for m, outcome in pinned.items():
        if outcome in ("isolated", "LEAKS"):
            assert amd_mi.IGNORE_EVIDENCE[m] == outcome, m
    assert pinned["polr"] == "LEAKS" and pinned["polyreg"] == "LEAKS" and pinned["pmm"] == "isolated"
    assert amd_mi.deferrals_unchanged()
    assert R.ROUTES["MI-R18"].status == R.ROUTES["MI-R19"].status == "refused"
    with pytest.raises(KeyError):
        amd_mi.refusal("anything")
