"""Beta.2 PERF (directive 45C.2 section 8): the frozen matched-benchmark harness tools/sx_bench_frozen.py.

Pure checks only (no R, no frozen exe): the harness's workloads and 100,000-row fixture are those of the source A4
harness tools/sx_bench140a3.py, the matched comparison flags > 20 % regressions and absolute delays and never treats a
warm-up or a changed numeric result as acceptable, and the oracle matcher finds base-R values in result tables.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import sx_bench140a3 as ref  # noqa: E402
import sx_bench_frozen as H  # noqa: E402


def test_b2_perf_workloads_equal_source_a4_harness():
    assert H.INH == ref.INH and H.NEW == ref.NEW and H.MEASURES == ref.MEASURES
    assert set(H.A4_CORE) <= {k for k, _, _ in H.INH + H.NEW}
    assert H.HARNESS_ID == "SX-BENCH-FROZEN" and H.HARNESS_VERSION


@pytest.mark.parametrize("n", [500, 2000])
def test_b2_perf_fixture_bytes_equal_source_generator(tmp_path, n):
    (tmp_path / "a").mkdir()
    a, b = ref.make_data(tmp_path / "a", n), H.make_fixture(tmp_path / "b", n)
    assert a.read_bytes() == b.read_bytes()


def _run(work: Path, label: str, rep: str, metrics: dict, identity: dict | None = None, loaded=False):
    d = work / "runs" / f"{label}_rep{rep}"
    d.mkdir(parents=True)
    (d / "run.json").write_text(json.dumps({"label": label, "rep": rep, "metrics": metrics,
                                            "identity": identity or {}, "loaded": loaded}), encoding="utf-8")


def _session(work: Path):
    (work / "session.json").write_text(json.dumps({"oracle": {"values": {"cor_pair": {"r": 0.5}}}}), encoding="utf-8")


def test_b2_perf_compare_flags_regression_delay_and_mismatch(tmp_path):
    _session(tmp_path)
    tab_a = [{"name": "Test", "columns": ["r", "p"], "rows": [[0.5, 0.01]]}]
    tab_b_more = [{"name": "Test", "columns": ["r", "p", "note"], "rows": [[0.5, 0.01, "x"]]}]
    for rep in ("1", "2", "3"):
        _run(tmp_path, "beta1", rep, {"B.fit.x.wall_s": 1.0, "B.fit.y.wall_s": 10.0, "B.fit.z.wall_s": 0.01,
                                      "E.app_peak_ws_mb": 100.0},
             {"B.result.cor_pair.tables": tab_a, "E.ata.ATA-004.tables": tab_a})
        _run(tmp_path, "beta2", rep, {"B.fit.x.wall_s": 1.3, "B.fit.y.wall_s": 11.5, "B.fit.z.wall_s": 0.02,
                                      "E.app_peak_ws_mb": 105.0},
             {"B.result.cor_pair.tables": tab_b_more,
              "E.ata.ATA-004.tables": [{"name": "Test", "columns": ["r", "p"], "rows": [[0.51, 0.01]]}]})
    _run(tmp_path, "beta2", "w1", {"B.fit.x.wall_s": 99.0})          # warm-up: never evidence
    H.cmd_compare(type("A", (), {"work": str(tmp_path), "a": "beta1", "b": "beta2"})())
    rep = json.loads((tmp_path / "comparison.json").read_text(encoding="utf-8"))
    flags = {f["metric"]: f["flags"] for f in rep["flags"]}
    assert flags["B.fit.x.wall_s"] == [">20% REGRESSION"]                       # +30 %, +0.3 s
    assert flags["B.fit.y.wall_s"] == ["ABSOLUTE DELAY >= 1 s"]                 # +15 %, +1.5 s
    assert "B.fit.z.wall_s" not in flags                                        # +100 % but below the noise floor
    assert "E.app_peak_ws_mb" not in flags                                      # +5 %
    x = next(r for r in rep["metrics"] if r["metric"] == "B.fit.x.wall_s")
    assert x["beta2"]["n"] == 3 and x["beta2"]["max"] == 1.3                    # the warm-up (99 s) is excluded
    ident = {e["key"]: e for e in rep["identity"]}
    assert ident["B.result.cor_pair.tables"]["between_artifacts"].startswith("SAME VALUES ON COMMON CELLS")
    assert ident["B.result.cor_pair.tables"]["oracle"] == {"beta1": {"r": True}, "beta2": {"r": True}}
    assert ident["E.ata.ATA-004.tables"]["between_artifacts"].startswith("MISMATCH")


def test_b2_perf_loaded_runs_and_dry_run_are_labelled(tmp_path):
    _session(tmp_path)
    _run(tmp_path, "beta1", "1", {"B.fit.x.wall_s": 1.0}, loaded=True)
    H.cmd_compare(type("A", (), {"work": str(tmp_path), "a": "beta1", "b": None})())
    md = (tmp_path / "comparison.md").read_text(encoding="utf-8")
    assert "LOADED runs (not acceptance evidence): beta1 rep 1" in md
    assert "Differences from the source harness" in md


def test_b2_perf_oracle_match_relative_tolerance():
    t = [{"name": "T", "columns": ["F"], "rows": [[3.000000000001], ["text"], [True]]}]
    assert H.oracle_match(t, {"F": 3.0}) == {"F": True}
    assert H.oracle_match(t, {"F": 3.0001}) == {"F": False}
    assert H.oracle_match(None, {"F": 1.0}) == {"F": False}
