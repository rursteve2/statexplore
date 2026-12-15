"""v1.6.0 protocol revision PERF-REV-1 (2026-12-15, OWN-160-20): the dated revision of PERF_OFFLINE_PROTOCOL.md and the
harness / driver configuration that enforce it (pure tests, no portable, no R)."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REV = ROOT / "tools" / "perf_protocol_v160_rev1.json"


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def H():
    return _load("sx_bench_frozen_rev", "sx_bench_frozen.py")


@pytest.fixture(scope="module")
def D():
    return _load("perf_newwl_v160_rev", "perf_newwl_v160.py")


def test_OWN16020_revision_file_and_document_agree():
    rev = json.loads(REV.read_text(encoding="utf-8"))
    assert rev["id"] == "PERF-REV-1" and rev["date"] == "2026-12-15" and rev["decision"] == "OWN-160-20"
    m = rev["matched"]
    assert sorted(m["artifacts"]) == ["v140", "v150", "v151", "v160"] and (m["warmup"], m["reps"]) == (2, 20)
    assert m["reps_per_block"] == 7 and m["planned_blocks"] == -(-m["reps"] // m["reps_per_block"]) == 3
    assert rev["new_workloads"]["timing"] == {"reps": 5, "warmup": 2}
    assert rev["new_workloads"]["calibration"] == {"reps": 5, "warmup": 2}
    doc = (ROOT / "docs" / "v1.6.0" / "binding" / "PERF_OFFLINE_PROTOCOL.md").read_text(encoding="utf-8")
    sec = doc[doc.index("## Revision 1 — 2026-12-15"):doc.index("## Part A")]
    for frag in ("OWN-160-20", "before any v1.6.0 candidate measurement", "2 warm-ups + 20 measured repeats",
                 "7 repetitions per block = 3 attended blocks", "timed with 2 warm-ups + 5 repeats", "Justification",
                 "ME-W01 | Multilevel mediation 1-1-1", "half-width of 0.015", "pre-registered"):
        assert frag in sec, frag
    assert "**2 warm-ups + 20 measured repeats** per artifact (protocol 11 minimum)." in doc   # original kept


def test_OWN16020_driver_times_new_workloads_2_plus_5_and_records_revision(D):
    assert D.PROTOCOL["timing"] == {"reps": 5, "warmup": 2} and D.PROTOCOL["calibration"] == {"reps": 5, "warmup": 2}
    assert D.PROTOCOL_REVISION_FILE == REV and D.PROTOCOL_REVISION.startswith("PERF-REV-1")
    assert D.protocol("timing", {"protocol": None}) == {"reps": 5, "warmup": 2}
    assert D.protocol("timing", {"protocol": {"reps": 1, "warmup": 0}}) == {"reps": 1, "warmup": 0}   # F151 MI-W03
    src = (ROOT / "tools" / "perf_newwl_v160.py").read_text(encoding="utf-8")
    assert '"protocol_revision": PROTOCOL_REVISION' in src and "protocol_revision_sha256" in src


def test_OWN16020_me_w01_enabled_and_pw_half_width_pinned(D):
    cfg = D.load_config()
    vs = {v["wid"]: v for v in D.roster(cfg)}
    assert cfg["stubs"]["ME-W01"]["status"] == "ENABLED" and D.stub_refusal(vs["ME-W01"]) is None
    assert cfg["stubs"]["ME-W01"]["protocol_revision"] == D.PROTOCOL_REVISION
    pw = {v["vid"]: v for v in D.roster(cfg) if v["wid"] == "PW-W01"}["PW-W01/adaptive_cap"]
    rev = json.loads(REV.read_text(encoding="utf-8"))
    assert pw["params"]["half_width"] == rev["new_workloads"]["driver_parameters_fixed_before_measurement"][
        "PW-W01/adaptive_cap"]["half_width"] == 0.015


def _args(**kw):
    a = dict(protocol_revision=str(REV), candidate="v160", warmup=2, reps=20, reps_per_block=7, seed=20261214,
             max_attempts=30)
    a.update(kw)
    return argparse.Namespace(**a)


def test_OWN16020_matched_session_refused_unless_it_equals_the_revision(H):
    labels = ["v140", "v150", "v151", "v160"]
    rec = H.check_protocol_revision(_args(), labels, "v151")
    assert rec["id"] == "PERF-REV-1" and len(rec["sha256"]) == 64 and rec["matched"]["reps_per_block"] == 7
    for bad in (dict(reps=10), dict(warmup=1), dict(reps_per_block=5), dict(seed=1), dict(max_attempts=40)):
        with pytest.raises(SystemExit, match="PROTOCOL_REVISION"):
            H.check_protocol_revision(_args(**bad), labels, "v151")
    with pytest.raises(SystemExit, match="PROTOCOL_REVISION"):
        H.check_protocol_revision(_args(), labels[1:], "v151")             # all four versions are required
    with pytest.raises(SystemExit, match="PROTOCOL_REVISION"):
        H.check_protocol_revision(_args(), labels, "v150")                 # primary baseline is v1.5.1
