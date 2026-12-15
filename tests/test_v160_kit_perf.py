"""v1.6.0 workstream K, deliverable 4 (G4 matched performance, PERF_OFFLINE_PROTOCOL.md Part A): SX-BENCH-FROZEN 1.1.0
session / block machinery and the new-workload driver SX-PERF-NEWWL-V160.

Pure / synthetic checks only (no portable, no R, no frozen exe): seeded schedule, whole repetitions per block, resume
and killed-run recording through the real `cmd_block` with the run function replaced, LOADED rule incl. the < 4 GB
memory rule, unchanged 1.0.0 flag constants, comparison only among artifacts having a metric, identity verification of
an extracted tree against its archive, the inherited budget rule, the 2.5 h session cap and the stub refusals.
Oracles are hand-computed values written in the tests (never the harness's own output).
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import perf_newwl_v160 as D  # noqa: E402
import sx_bench_frozen as H  # noqa: E402

LABELS = ["v140", "v150", "v151", "v160"]


# ---------------------------------------------------------------------------------------------------- A2 schedule
def test_G4_A2_harness_version_and_seed_pinned():
    assert H.HARNESS_VERSION == "1.1.0" and H.LABEL == "SX-BENCH-FROZEN 1.1.0"
    assert H.SESSION_SEED == 20261214 and H.SESSION_REPS == 20 and H.SESSION_WARMUP == 2
    assert H.SESSION_MAX_ATTEMPTS == 30


def test_G4_A2_schedule_deterministic_from_seed():
    a = H.make_schedule(LABELS, 20261214, 30, 2, 30)
    b = H.make_schedule(LABELS, 20261214, 30, 2, 30)
    c = H.make_schedule(LABELS, 20261215, 30, 2, 30)
    assert a == b
    assert a["slots"] != c["slots"]
    assert len(a["slots"]) == 30 and len(a["warmups"]) == 30 and all(len(w) == 2 for w in a["warmups"].values())
    assert len({tuple(p) for p in a["slots"].values()}) > 1           # orders actually vary between repetitions


def test_G4_A4_every_repetition_holds_each_artifact_exactly_once():
    sch = H.make_schedule(LABELS, 20261214, 30, 2, 30)
    for perm in list(sch["slots"].values()) + [w for ws in sch["warmups"].values() for w in ws]:
        assert sorted(perm) == sorted(LABELS)


def test_G4_A4_blocks_hold_whole_repetitions():
    # 4 artifacts, 3.8 min/run, 120 min: (120/3.8 - 2*4) // 4 = (31.58 - 8) // 4 = 5 repetitions per block
    p = H.plan_blocks(4, 20, 2, 30, None, 120, 3.8)
    assert p["reps_per_block"] == 5 and p["planned_blocks"] == 4
    assert p["block_minutes_estimate"] == pytest.approx((8 + 20) * 3.8, abs=0.1)
    p7 = H.plan_blocks(4, 20, 2, 30, 7, None, 3.8)
    assert p7["planned_blocks"] == 3 and p7["block_minutes_estimate"] == pytest.approx(36 * 3.8, abs=0.1)
    with pytest.raises(SystemExit):
        H.plan_blocks(4, 20, 2, 30, None, 40, 3.8)                   # cannot hold one repetition after warm-ups


# ---------------------------------------------------------------------------------------------------- A5 resume
def _session(tmp: Path, labels=("a", "b", "c"), reps=2, rpb=2, warm=1, cap=4) -> Path:
    sd = tmp / "S"
    sd.mkdir()
    s = {"harness": H.LABEL, "harness_sha256": H.sha256(Path(H.__file__)), "candidate": labels[-1],
         "primary": labels[0], "baselines": list(labels[:-1]), "reps": reps, "warmup": warm, "max_attempts": cap,
         "seed": 20261214, "size": 10, "tiers": ["E"], "kit_cases": "60", "sx001": "x.csv",
         "artifacts": {lab: {"spec": {"label": lab, "portable": str(tmp / lab)}, "identity": {}} for lab in labels},
         "plan": {"reps_per_block": rpb, "planned_blocks": -(-reps // rpb)},
         "schedule": H.make_schedule(list(labels), 20261214, cap, warm, cap)}
    (sd / "session.json").write_text(json.dumps(s), encoding="utf-8")
    return sd


@pytest.fixture
def fake_runs(monkeypatch):
    calls = []
    state = {"loaded": set(), "die_on": None}

    def run_one(label, portable, work, size, rep, tiers, kit, kit_cases, sx001):
        key = f"{label}:{rep}"
        if key == state["die_on"]:
            raise KeyboardInterrupt                      # the controller is killed mid-run
        calls.append(key)
        return {"loaded": key in state["loaded"], "load_reasons": {}, "anomalies": [], "survivors": []}
    monkeypatch.setattr(H, "run_one", run_one)
    monkeypatch.setattr(H, "identity_check", lambda spec, sums, pinned=None: {"ok": True, "problems": []})
    monkeypatch.setattr(H, "block_environment", lambda s, att: {"attestation": att, "loaded_at_block_start": []})
    return calls, state


def _block(sd: Path, k: int) -> int:
    return H.cmd_block(argparse.Namespace(session=str(sd), block=k, no_attest_prompt=True, no_minimize=True))


def test_G4_A5_block_runs_warmups_then_whole_repetitions_in_schedule_order(tmp_path, fake_runs):
    calls, _ = fake_runs
    sd = _session(tmp_path)
    s = json.loads((sd / "session.json").read_text())
    assert _block(sd, 1) == 0
    warm = [f"{x}:k1i1w1" for x in s["schedule"]["warmups"]["1"][0]]
    meas = [f"{x}:r{i:02d}" for i in (1, 2) for x in s["schedule"]["slots"][str(i)]]
    assert calls == warm + meas
    st = H.session_state(s, H.ledger_read(sd))
    assert sorted(st["valid"]) == ["1", "2"] and st["complete"]
    assert _block(sd, 2) == 0 and len(calls) == len(warm + meas)       # complete: nothing more runs


def test_G4_A5_resume_skips_completed_runs_and_records_killed_run(tmp_path, fake_runs):
    calls, state = fake_runs
    sd = _session(tmp_path)
    s = json.loads((sd / "session.json").read_text())
    victim = s["schedule"]["slots"]["1"][1]
    state["die_on"] = f"{victim}:r01"
    with pytest.raises(KeyboardInterrupt):
        _block(sd, 1)
    done_before = list(calls)
    state["die_on"] = None
    calls.clear()
    assert _block(sd, 1) == 0                              # resume the same block
    ev = H.ledger_read(sd)
    killed = [e for e in ev if e["ev"] == "run_killed"]
    assert [e["key"] for e in killed] == [f"{victim}:r01"]  # recorded once, never retried
    assert f"{victim}:r01" not in calls
    assert not set(done_before) & {c for c in calls if ":r" in c}    # completed measured runs are not re-run
    assert all(c.split(":")[1].startswith(("k1i2w", "r02")) for c in calls)   # warm-ups repeated, slot 2 run
    st = H.session_state(s, ev)
    assert st["slots"]["1"]["status"] == "invalid" and "killed" in st["slots"]["1"]["runs"][victim]
    assert st["valid"] == ["2"] and not st["complete"]
    assert H.slots_for_new_block(s, st) == [3]              # the invalid repetition is replaced by a new slot
    calls.clear()
    assert _block(sd, 2) == 0
    assert {c.split(":")[1] for c in calls if ":r" in c} == {"r03"}
    assert H.session_state(s, H.ledger_read(sd))["complete"]


def test_G4_A5_loaded_repetitions_rerun_until_cap_then_blocked(tmp_path, fake_runs):
    calls, state = fake_runs
    sd = _session(tmp_path, reps=2, rpb=2, cap=3)
    s = json.loads((sd / "session.json").read_text())
    state["loaded"] = {f"{x}:r{i:02d}" for i in (1, 2, 3) for x in ("a",)}
    _block(sd, 1)
    st = H.session_state(s, H.ledger_read(sd))
    assert st["valid"] == [] and all(st["slots"][x]["loaded_only"] for x in ("1", "2"))
    _block(sd, 2)
    st = H.session_state(s, H.ledger_read(sd))
    assert len(st["assigned"]) == 3 and st["blocked"] and not st["complete"]
    assert _block(sd, 3) == 3                                # BLOCKED: never PASS


def test_G4_A5_blocks_run_in_order_and_harness_change_refused(tmp_path, fake_runs):
    sd = _session(tmp_path)
    with pytest.raises(SystemExit):
        _block(sd, 2)
    s = json.loads((sd / "session.json").read_text())
    s["harness_sha256"] = "0" * 64
    (sd / "session.json").write_text(json.dumps(s))
    with pytest.raises(SystemExit, match="harness file changed"):
        _block(sd, 1)


# ---------------------------------------------------------------------------------------------------- A5 LOADED
def _ld(cpu=5.0, procs=None, errors=None, mem=8000.0):
    return {"cpu_busy_pct": cpu, "processes": procs or {}, "inspection_errors": errors or [],
            "memory": None if mem is None else {"avail_phys_mb": mem}}


def test_G4_A5_loaded_rule_including_memory_below_4gb_at_start():
    assert not H.is_loaded(_ld(), at_start=True)
    assert H.is_loaded(_ld(cpu=25.1))
    assert not H.is_loaded(_ld(cpu=25.0))
    assert H.is_loaded(_ld(cpu=None))                                    # unknown CPU = LOADED (reviewer fix)
    assert H.is_loaded(_ld(procs={"rscript.exe": 1}))
    assert H.is_loaded(_ld(errors=["unreadable process x"]))             # unreadable process = LOADED
    assert H.is_loaded(_ld(mem=4095.9), at_start=True)
    assert not H.is_loaded(_ld(mem=4096.0), at_start=True)
    assert H.is_loaded(_ld(mem=None), at_start=True)                     # a measurement needs a value
    assert not H.is_loaded(_ld(mem=1000.0), at_start=False)              # the memory rule applies at the start only
    assert H.LOW_MEMORY_MB == 4096.0 and H.LOAD_CPU_BUSY == 25.0


def test_G4_A5_controller_excluded_only_with_matching_create_time():
    rows = [{"pid": 10, "name": "python.exe", "create_time": 111}, {"pid": 11, "name": "python.exe", "create_time": 5},
            {"pid": 12, "name": "Rscript.exe", "create_time": 7}, {"pid": 13, "name": "chrome.exe", "create_time": 1}]
    names, observed, excluded = H.classify_processes(rows, {10: 111, 11: 999})
    assert [r["pid"] for r in excluded] == [10]
    assert names["python.exe"] == 1 and names["rscript.exe"] == 1 and len(observed) == 3


def test_G4_A5_stray_survivor_descends_from_tree():
    start = {"observed": [{"pid": 5, "name": "Rscript.exe", "create_time": 1}]}
    end = {"observed": [{"pid": 5, "name": "Rscript.exe", "create_time": 1, "ppid": 1},        # pre-existing
                        {"pid": 21, "name": "Rscript.exe", "create_time": 30, "ppid": 20},     # child of conhost 20
                        {"pid": 30, "name": "Rterm.exe", "create_time": 30, "ppid": 99}]}      # foreign
    table = [{"pid": 20, "ppid": 100, "name": "conhost.exe"}, {"pid": 21, "ppid": 20, "name": "Rscript.exe"},
             {"pid": 30, "ppid": 99, "name": "Rterm.exe"}, {"pid": 5, "ppid": 1, "name": "Rscript.exe"}]
    tree = [{"pid": 100, "created_ft": 10, "exited_ft": 50}]
    s = H.stray_survivors(start, end, tree, table, details={20: 20}.get)
    assert [r["pid"] for r in s] == [21]


def test_G4_A5_recycled_parent_pid_is_not_a_survivor():
    # dry run 2026-12-15: a foreign Rscript whose recorded parent pid was RE-USED by a (later) process of the tree
    start = {"observed": []}
    end = {"observed": [{"pid": 7, "name": "Rscript.exe", "create_time": 40, "ppid": 100},
                        {"pid": 8, "name": "Rscript.exe", "create_time": 90, "ppid": 100}]}
    tree = [{"pid": 100, "created_ft": 50, "exited_ft": 80}]          # created after pid 7, exited before pid 8
    assert H.stray_survivors(start, end, tree, None, details=lambda p: None) == []
    alive = [{"pid": 100, "created_ft": 50, "exited_ft": None}]
    assert [r["pid"] for r in H.stray_survivors(start, end, alive, None, details=lambda p: None)] == [8]


# ---------------------------------------------------------------------------------------------------- A6 comparison
def test_G4_A6_flag_constants_unchanged_from_1_0_0():
    assert (H.REGRESSION_REL, H.NOISE_FLOOR_S, H.NOISE_FLOOR_MB, H.ABS_DELAY_S) == (0.20, 0.05, 10.0, 1.0)
    assert H.metric_flags("B.fit.x.wall_s", 1.0, 1.3) == [">20% REGRESSION"]
    assert H.metric_flags("B.fit.y.wall_s", 10.0, 11.5) == ["ABSOLUTE DELAY >= 1 s"]
    assert H.metric_flags("B.fit.z.wall_s", 0.01, 0.02) == []                  # below the noise floor
    assert H.metric_flags("E.app_peak_ws_mb", 40.0, 49.0) == []                # +22.5 % but < 10 MB
    assert H.metric_flags("E.app_peak_ws_mb", 40.0, 50.0) == [">20% REGRESSION"]
    assert H.metric_flags("E.app_peak_ws_mb", 100.0, 1100.0) == [">20% REGRESSION"]   # no absolute-delay rule for MB


def _r(metrics, identity=None):
    return {"harness": H.LABEL, "metrics": metrics, "identity": identity or {}}


def test_G4_A3_metric_compared_only_among_artifacts_having_it():
    cand = {"1": _r({"B.fit.a.wall_s": 1.3, "B.fit.new.wall_s": 2.0}), "2": _r({"B.fit.a.wall_s": 1.3,
                                                                                 "B.fit.new.wall_s": 2.0})}
    base = {"1": _r({"B.fit.a.wall_s": 1.0}), "2": _r({"B.fit.a.wall_s": 1.0})}
    t = H.pair_table(cand, base, "v160", "v151")
    assert [r["metric"] for r in t["metrics"]] == ["B.fit.a.wall_s"]
    assert t["not_compared_absent"] == [{"metric": "B.fit.new.wall_s", "absent_in": "v151"}]
    row = t["metrics"][0]
    assert row["paired_n"] == 2 and row["paired_median_diff"] == pytest.approx(0.3)
    assert row["flags"] == [">20% REGRESSION"] and t["flags"][0]["metric"] == "B.fit.a.wall_s"
    tabs = [{"name": "T", "columns": ["r"], "rows": [[0.5]]}]
    ident = H.identity_table({"v151": {"1": _r({}, {"B.result.x.tables": tabs})},
                              "v140": {"1": _r({}, {})},
                              "v160": {"1": _r({}, {"B.result.x.tables": tabs})}}, "v160", {})
    e = ident[0]
    assert e["present_in"] == ["v151", "v160"] and e["absent_in"] == ["v140"]
    assert e["vs_candidate"] == {"v151": "IDENTICAL"}


def test_G4_A6_compare_session_refuses_other_harness_versions(tmp_path, fake_runs):
    sd = _session(tmp_path, reps=1, rpb=1)
    _block(sd, 1)
    s = json.loads((sd / "session.json").read_text())
    for lab in s["artifacts"]:
        d = sd / "runs" / f"{lab}_repr01"
        d.mkdir(parents=True)
        (d / "run.json").write_text(json.dumps(_r({"E.x.wall_s": 1.0})))
    H.cmd_compare_session(argparse.Namespace(session=str(sd)))
    rep = json.loads((sd / "comparison_session.json").read_text())
    assert [p["baseline"] for p in rep["pairs"]] == ["a", "b"] and rep["pairs"][0]["role"] == "primary"
    (d / "run.json").write_text(json.dumps(dict(_r({"E.x.wall_s": 1.0}), harness="SX-BENCH-FROZEN 1.0.0")))
    with pytest.raises(SystemExit, match="another harness version"):
        H.cmd_compare_session(argparse.Namespace(session=str(sd)))


# ---------------------------------------------------------------------------------------------------- A1 identity
def test_G4_A1_tree_verified_against_archive_crc(tmp_path):
    z = tmp_path / "p.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("StatExplore/", "")
        zf.writestr("StatExplore/a.txt", "alpha")
        zf.writestr("StatExplore/sub/b.bin", b"\x00\x01")
    k = tmp_path / "k.zip"                                         # no folder entries (as the acceptance kits)
    with zipfile.ZipFile(k, "w") as zf:
        zf.writestr("Kit-1/fixtures/f.csv", "a,b\n")
    (tmp_path / "kit" / "fixtures").mkdir(parents=True)
    (tmp_path / "kit" / "fixtures" / "f.csv").write_bytes(b"a,b\n")
    assert H.verify_tree(tmp_path / "kit" / "fixtures", k)["archive_prefix"] == "Kit-1/fixtures/"
    root = tmp_path / "x" / "StatExplore"
    (root / "sub").mkdir(parents=True)
    (root / "a.txt").write_bytes(b"alpha")
    (root / "sub" / "b.bin").write_bytes(b"\x00\x01")
    assert H.verify_tree(root, z)["ok"]
    (root / "a.txt").write_bytes(b"alphb")                        # same size, different bytes
    v = H.verify_tree(root, z)
    assert not v["ok"] and v["mismatches"] == ["crc a.txt"]
    (root / "a.txt").write_bytes(b"alpha")
    (root / "extra.dll").write_bytes(b"x")
    v = H.verify_tree(root, z)
    assert not v["ok"] and v["extra_files"] == ["extra.dll"]


def test_G4_A1_official_sums_parsed_from_both_formats(tmp_path):
    a = tmp_path / "SHA256SUMS.txt"
    a.write_text("ab" * 32 + "  StatExplore-1.5.1-portable.zip\n")
    b = tmp_path / "Baseline_Assets.csv"
    b.write_text("file,sha256,release\nStatExplore-1.4.0-portable.zip," + "CD" * 32 + ",v1.4.0\n")
    s = H.load_sums([str(a), str(b)])
    assert s == {"StatExplore-1.5.1-portable.zip": "ab" * 32, "StatExplore-1.4.0-portable.zip": "cd" * 32}


# ---------------------------------------------------------------------------------------------------- A7 driver
@pytest.mark.parametrize("cal_max,metric,want", [
    (2.0, "wall_s", 3.0),          # max(3.0, 3.0)
    (10.0, "wall_s", 15.0),        # 1.5x dominates
    (0.5, "cancel_latency_s", 1.5),     # + 1 s floor dominates
    (100.0, "ui_latency_p95_ms", 150.0),
    (20.0, "ui_latency_p95_ms", 70.0),  # + 50 ms floor
    (1234.0, "peak_commit_mb", 1900.0),  # 1851 rounded UP to 2 significant digits
    (61.0, "wall_s", 92.0),        # 91.5 -> 92
])
def test_G4_A7_budget_rule(cal_max, metric, want):
    assert D.budget(cal_max, metric) == want


def test_G4_A7_protocol_counts_and_ceilings_pinned():
    assert D.PROTOCOL["calibration"] == {"reps": 5, "warmup": 2}
    assert D.PROTOCOL["timing"] == {"reps": 5, "warmup": 2}        # protocol revision PERF-REV-1 (OWN-160-20; was 10)
    assert D.CEILINGS["cancel_latency_s"] == 5.0 and D.CEILINGS["ui_latency_p95_ms"] == 250.0
    assert D.CEILINGS["peak_commit_mb"] == 4096.0 and D.SESSION_CAP_S == 9000.0
    assert D.protocol("timing", {"protocol": {"reps": 1, "warmup": 0}}) == {"reps": 1, "warmup": 0}   # F151 MI-W03


def test_G4_A7_session_cap_refusal():
    vs = [{"vid": "X/1", "allowance_s": 1400.0, "protocol": None}]       # PERF-REV-1: timing 2 + 5 runs
    se = D.session_estimate("timing", vs, {})
    assert se["total_s"] == pytest.approx(D.HOST_BUILD_S + 7 * (1400 + D.PER_RUN_OVERHEAD_S))   # (2 + 5) runs > 9000 s
    assert not se["within_cap"]
    small = D.session_estimate("calibration", [{"vid": "X/1", "allowance_s": 30.0, "protocol": None}], {})
    assert small["within_cap"] and small["variants"][0]["runs"] == 7


def test_G4_A7_ceiling_flag_and_insufficient_reps():
    v = {"vid": "PW-W01/cancel", "metrics": ["wall_s", "cancel_latency_s"], "protocol": None}
    recs = [{"vid": v["vid"], "rep": str(i), "attempt": 1, "status": "ok", "loaded": False, "anomalies": [],
             "metrics": {"wall_s": 1.0, "cancel_latency_s": 5.5}, "identity": {"x": 1}} for i in range(1, 6)]
    s = D.summarize(recs, [v], "calibration")
    flags = {f["flag"] for f in s["flags"]}
    assert flags == {"ABSOLUTE_CEILING_EXCEEDED"}
    s2 = D.summarize(recs[:3], [v], "calibration")
    assert "INSUFFICIENT_VALID_REPS" in {f["flag"] for f in s2["flags"]}
    with pytest.raises(D.DriverRefusal):
        D.budgets_from_summary(s, [v])                               # never a budget from a flagged calibration


def test_G4_A7_gated_workloads_refuse_without_config_entry(tmp_path):
    vs = {v["wid"]: v for v in D.roster({"stubs": {}})}                    # no config entry: the driver defaults
    assert D.stub_refusal(vs["MI-W11"]) == "NOT_AVAILABLE_UNTIL_MERGED"
    assert D.stub_refusal(vs["AM-W01"]) == "NOT_AVAILABLE_UNTIL_MERGED"
    assert D.stub_refusal(vs["ME-W01"]) == "PENDING_PROTOCOL_REVISION"
    assert D.stub_refusal(vs["ME-W01"], smoke=True) == "PENDING_PROTOCOL_REVISION"   # no implementation entry
    assert {v["wid"] for v in D.select(list(vs.values()), None)} == set(D.NEW_FUNCS)
    cfg = {"stubs": {"MI-W11": {"status": "ENABLED"}, "ME-W01": {"status": "ENABLED", "entry": "m:f"}}}
    vs2 = {v["wid"]: v for v in D.roster(cfg)}
    assert D.stub_refusal(vs2["MI-W11"]) == "STUB_ENABLED_WITHOUT_ENTRY"
    assert D.stub_refusal(vs2["ME-W01"]) == "PENDING_PROTOCOL_REVISION"      # still needs a protocol revision
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({vs["MI-W11"]["vid"]: vs["MI-W11"]}))
    rc = D.main(["inner", "--vid", vs["MI-W11"]["vid"], "--spec", str(spec), "--out", str(tmp_path / "o"),
                 "--fixtures", str(tmp_path / "f"), "--harness", str(D.HARNESS_FILE)])
    rec = json.loads((tmp_path / "o" / "inner.json").read_text())
    assert rc == 0 and rec["status"] == "refused" and rec["refusal"] == "NOT_AVAILABLE_UNTIL_MERGED"
    assert rec["metrics"] == {}


def test_G4_A7_shipped_config_enables_mi_amd_and_gates_mediation(tmp_path):
    cfg = D.load_config()
    vs = {v["wid"]: v for v in D.roster(cfg)}
    assert cfg["stubs"]["MI-W11"]["entry"] == "driver:wl_mi11" and D.stub_refusal(vs["MI-W11"]) is None
    assert cfg["stubs"]["AM-W01"]["entry"] == "driver:wl_am01" and D.stub_refusal(vs["AM-W01"]) is None
    assert D.resolve_entry("driver:wl_mi11") is D.wl_mi11 and D.resolve_entry("driver:wl_am01") is D.wl_am01
    # ME-W01: enabled by the dated protocol revision PERF-REV-1 (2026-12-15, OWN-160-20); without a revision id it is
    # refused for calibration / timing and only a SOURCE_SMOKE sizing run may execute it
    assert cfg["stubs"]["ME-W01"]["protocol_revision"] == "PERF-REV-1 (2026-12-15)"
    assert D.stub_refusal(vs["ME-W01"]) is None and D.stub_refusal(vs["ME-W01"], smoke=True) is None
    sel = {v["wid"] for v in D.select(list(vs.values()), None)}
    assert "MI-W11" in sel and "AM-W01" in sel
    rev = {"stubs": dict(cfg["stubs"], **{"ME-W01": dict(cfg["stubs"]["ME-W01"], protocol_revision=None)})}
    vs = {v["wid"]: v for v in D.roster(rev)}
    assert D.stub_refusal(vs["ME-W01"]) == "PENDING_PROTOCOL_REVISION"
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({vs["ME-W01"]["vid"]: vs["ME-W01"]}))
    D.main(["inner", "--vid", vs["ME-W01"]["vid"], "--spec", str(spec), "--out", str(tmp_path / "o"),
            "--fixtures", str(tmp_path / "f"), "--harness", str(D.HARNESS_FILE)])     # not a smoke: refused
    rec = json.loads((tmp_path / "o" / "inner.json").read_text())
    assert rec["status"] == "refused" and rec["refusal"] == "PENDING_PROTOCOL_REVISION" and rec["metrics"] == {}


def test_G4_A7_gated_variants_predeclared():
    g = {w["id"]: w for w in D.STUB_WORKLOADS}
    mi = g["MI-W11"]["variants"][0]["params"]
    assert (mi["n"], mi["clusters"], mi["m"]) == (10000, 200, 20)                  # protocol A7 table
    am = g["AM-W01"]["variants"][0]["params"]
    assert (am["candidates"], am["folds"]) == (12, 5)
    assert all(v["params"]["paths"] == "fixed" for v in g["ME-W01"]["variants"])   # random paths refused by the app


def test_G4_A7_roster_covers_protocol_table():
    ids = {w["id"] for w in D.NEW_WORKLOADS} | {w["id"] for w in D.STUB_WORKLOADS}
    assert ids == {"SC-W01", "SC-W02", "RE-W01", "RE-W02", "AG-W01", "FA-W01", "FA-W02", "LM-W01", "LM-W02", "LM-W03",
                   "PW-W01", "MI-W11", "AM-W01", "ED-W01", "ME-W01"}
    assert set(D.NEW_FUNCS) == {w["id"] for w in D.NEW_WORKLOADS}
    sc = next(w for w in D.NEW_WORKLOADS if w["id"] == "SC-W01")
    assert [v["params"]["n"] for v in sc["variants"]] == [10000, 100000]
