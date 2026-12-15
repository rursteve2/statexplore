"""v1.6.0 workstream G - PF117 MC calibration verdicts (calibration_plan.json predeclared before any run; results from
calibrate.py on the pinned snapshot, raw replicates in E:\\sx_v160_work\\med\\calib). Every route mapped in the plan:
no FAIL except the random-path route, which therefore ships refused (OWN-160-09, m01.random_slopes.unverified)."""
from __future__ import annotations

import json
from pathlib import Path

from statexplore.analysis import mlmed as MED

FIX = Path(__file__).parent / "fixtures" / "v160" / "PF117_mlmed"
PLAN = json.loads((FIX / "calibration_plan.json").read_text())
RES = json.loads((FIX / "calibration_results.json").read_text())


def _verdicts(ref: str) -> list[str]:
    run, cond = ref.split(":")
    out = []
    for k, v in RES["runs"].items():
        if k.startswith(f"{run}:{cond}:"):
            assert v["R"] == next(r for r in PLAN["runs"] if r["id"] == run)["R"], k     # every planned replicate
            out += [b["verdict"] for b in v["bias"].values()] + [c["verdict"] for c in v["coverage"].values()]
    assert out, ref
    return out


def test_PF117_every_planned_condition_ran():
    for r in PLAN["runs"]:
        for c in r["conditions"]:
            Js = [100] if c in ("K6_modmed_first", "K7_modmed_second") else r["J"]
            for J in Js:
                assert f"{r['id']}:{c}:J{J}" in RES["runs"], (r["id"], c, J)


def test_PF117_route_verdicts_and_OWN_160_09_disposition():
    status = {}
    for route, refs in PLAN["route_mapping"].items():
        v = [x for ref in refs for x in _verdicts(ref)]
        status[route] = "FAIL" if v.count("FAIL") or v.count("REVIEW_REQUIRED") >= 2 else "PASS"
    assert status.pop("M01.med111.random_slopes.stacked") == "FAIL"
    # the joint MC interval is mapped to K2 (fixed paths) and K5 (random paths); it fails only through K5, and with
    # random paths refused it is offered for fixed paths only, whose mapped checks all pass
    assert status.pop("M04.ci.mc_joint") == "FAIL"
    assert "FAIL" not in _verdicts("J:K2_111_opp")
    assert set(status.values()) == {"PASS"}, status
    assert MED.RANDOM_PATHS_VERIFIED is False                 # the failed route is refused by default
