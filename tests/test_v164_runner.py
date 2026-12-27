"""v1.6.4 RUN: FREEZE163-02 (runner-root limit derived from the deepest path of each planned stage) and FREEZE163-03
(interrupted stage: contained child-process cleanup that never touches unrelated processes, recovery / resume with the
interrupted attempt preserved as adverse evidence, and consistently sealed evidence), tools/fq170/f170_root.py and
tools/fq170/f170_proc.py (successor modules for runner F170; tools/fq163 and the bound F163 runner are unchanged history).

Red on 45b4b87: there the only runner-root preflight is f163_rules.root_length_problem (20 characters for every stage),
which accepts roots the v163_kit stage cannot use, and no contained / sealing successor exists.
Synthetic processes and files only; the published v1.5.1 runner ZIP (SX_F151_RUNNER_ZIP) is used for the measured-depth
check when available (declared skip otherwise, as in tests/test_v163_kit_fq163.py)."""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FQ170 = ROOT / "tools" / "fq170"
F151_ZIP = os.environ.get("SX_F151_RUNNER_ZIP", r"E:\sx_v160_work\in\References\StatExplore-1.5.1-Qualification-Runner.zip")
WIN = os.name == "nt"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _successor(stem: str):
    p = FQ170 / f"{stem}.py"
    return _load(p, f"_sx164_{stem}") if p.is_file() else None


def _f163_rules():
    sys.path.insert(0, str(ROOT / "tools" / "fq162"))
    try:
        return _load(ROOT / "tools" / "fq163" / "f163_rules.py", "_sx164_f163_rules")
    finally:
        sys.path.remove(str(ROOT / "tools" / "fq162"))


def _preflight(root, stages):
    """the runner-root preflight of this build for the planned stages."""
    R = _successor("f170_root")
    if R is None:                                    # 45b4b87: one fixed rule for every stage
        return _f163_rules().root_length_problem(root)
    return R.root_problem(root, stages)


def _proc():
    P = _successor("f170_proc")
    if P is None:
        pytest.fail("FREEZE163-03: no contained process-tree runner / evidence sealing successor at this build")
    return P


def _root(n: int, spaces: bool = False) -> str:
    """an absolute root of exactly n characters ('E:\\' + name), with inner spaces when asked."""
    name = "".join(("q" if i % 2 == 0 or not spaces else " ") for i in range(n - 3))
    name = "q" + name[1:-1] + "q" if len(name) > 1 else name
    r = "E:\\" + name
    assert len(r) == n and r == r.rstrip(" .") and (" " in r) == (spaces and n > 5)
    return r


# ---------------------------------------------------------------------------------------------------- FREEZE163-02
KIT = ["suite_g1", "v163_kit", "v163_time"]          # a Q1 selection that includes the affected stage


@pytest.mark.parametrize("spaces", [False, True])
def test_FREEZE163_02_v163_kit_boundary_limit_minus_1_limit_plus_1(spaces):
    # measured: <root>\Q1\W\tmp_v163_kit\fq1630\ + 224 -> 249 below the root -> at most 9 characters (E:\sx163fq = 10 gave 260)
    assert _preflight(_root(8, spaces), KIT) is None
    assert _preflight(_root(9, spaces), KIT) is None
    msg = _preflight(_root(10, spaces), KIT)
    assert msg is not None, "a 10-character root is accepted although v163_kit creates 260-character paths below it"
    assert "v163_kit" in msg and "260" in msg and "at most 9" in msg
    assert _preflight("E:\\sx163fq", KIT) is not None                       # the FREEZE163-02 root itself


def test_FREEZE163_02_general_rule_without_the_kit_stage_and_owner_bundle_rules_unchanged():
    R = _successor("f170_root")
    assert R is not None, "FREEZE163-02: no stage-derived root rule at this build"
    other = ["suite_g1", "v163_time", "q2_v163_aud162"]
    for spaces in (False, True):                                            # general rule: 20 (inherited)
        assert R.root_problem(_root(19, spaces), other) is None and R.root_problem(_root(20, spaces), other) is None
        assert "general rule" in R.root_problem(_root(21, spaces), other)
    assert R.root_limit(other) == (20, None) and R.root_limit(KIT) == (9, "v163_kit")
    owner = list(_f163_rules().SEPARATE_ROUNDS)                            # PERF / PERFNEW / OFFLINE: the owner rounds
    assert R.root_limit(owner) == (20, None)
    # historical rules are untouched: F161..F163 general rule and the owner-bundle limits (bundle 40, runner 20)
    assert _f163_rules().ROOT_MAX_CHARS == 20 == R.GENERAL_ROOT_MAX
    tree = ast.parse((ROOT / "tools" / "fq163" / "mk_owner_bundle_f163.py").read_text(encoding="utf-8"))
    consts = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
              if isinstance(t, ast.Name) and isinstance(n.value, ast.Constant)}
    assert consts["BUNDLE_ROOT_MAX"] == 40 and consts["RUNNER_ROOT_MAX"] == 20


def test_FREEZE163_02_root_normalisation():
    R = _successor("f170_root")
    assert R is not None
    assert R.normalise("E:\\q3\\") == "E:\\q3" and R.normalise("E:/q3") == "E:\\q3"
    assert R.root_problem("E:\\12345\\", KIT) is None                       # trailing separator does not count
    assert R.root_problem("E:\\", KIT) is None                              # drive root: 3 + 249 = 252
    for bad in ("q3", "\\q3", "E:q3", "E:\\q3 ", "E:\\q3.", "E:\\a \\b"):
        assert R.root_problem(bad, KIT) is not None, bad


def test_FREEZE163_02_exact_rule_and_projection():
    R = _successor("f170_root")
    assert R is not None
    d = R.stage_depth_of("Q1", "v163_kit", "fq1630", 224)
    assert d == R.STAGE_DEPTH["v163_kit"] == 249 and R.stage_root_max(d) == 9
    assert len("E:\\sx163fq") + 1 + d == 260                               # reproduces the FREEZE163-02 path length
    # projection (not a measurement): an F170 runner fixture with one more nested assembly level cannot fit below ANY root
    d170 = R.stage_depth_of("Q1", "v170_kit", "fq1700", len("_f163_assembly\\") + 224)
    msg = R.root_problem("E:\\", ["v170_kit"], depths={"v170_kit": d170})
    assert d170 == 264 and "short workspace" in msg


@pytest.mark.skipif(not WIN, reason="creates a real path of 259 characters below an absolute Windows path; the rule itself: "
                                     "test_FREEZE163_02_short_workspace_rule_on_any_system")    # v1.8.0 successor edit
def test_FREEZE163_02_short_workspace_is_fresh_and_verified(tmp_path):
    R = _successor("f170_root")
    assert R is not None
    base = str(tmp_path)
    room = R.WINDOWS_PATH_MAX - 1 - len(base) - 1 - len("ws1")
    ws = R.short_workspace(room, [base], name="ws1")                       # a real file of exactly 259 characters
    assert ws.is_dir() and list(ws.iterdir()) == []
    with pytest.raises(FileExistsError):
        R.short_workspace(10, [base], name="ws1")                          # never reuses a folder
    with pytest.raises(R.RootRefused, match="no short workspace"):
        R.short_workspace(room + 1, [base], name="ws2")
    assert not (tmp_path / "ws2").exists()


def test_FREEZE163_02_short_workspace_rule_on_any_system(tmp_path, monkeypatch):
    """v1.8.0: the same decisions for a Windows base on every system; only the folder and the probe file are stand-ins."""
    from pathlib import PureWindowsPath

    R = _successor("f170_root")
    assert R is not None
    probed = []
    monkeypatch.setattr(R, "Path", lambda s: tmp_path / PureWindowsPath(s).name)
    monkeypatch.setattr(R, "_probe", lambda ws, depth: probed.append((ws, depth)))
    base = "E:\\some\\base"
    room = R.WINDOWS_PATH_MAX - 1 - len(base) - 1 - len("ws1")
    ws = R.short_workspace(room, ["relative", base + "\\much\\deeper", base], name="ws1")   # the first base that can hold it
    assert ws == tmp_path / "ws1" and ws.is_dir() and list(ws.iterdir()) == [] and probed == [(ws, room)]
    with pytest.raises(FileExistsError):
        R.short_workspace(10, [base], name="ws1")
    with pytest.raises(R.RootRefused, match="no short workspace"):
        R.short_workspace(room + 1, [base], name="ws2")
    assert not (tmp_path / "ws2").exists() and len(probed) == 1


def test_FREEZE163_02_declared_depth_is_the_measured_assembly_depth(tmp_path_factory):
    R = _successor("f170_root")
    assert R is not None
    if not Path(F151_ZIP).is_file():
        pytest.skip("declared skip: SX_F151_RUNNER_ZIP (published v1.5.1 runner) not available")
    out = tmp_path_factory.mktemp("m")                                     # short fixture folder (path budget)
    m = R.measure_assembly(ROOT / "tools" / "fq163", "mk_runner_f163", F151_ZIP, out)
    assert m["rc"] == 0 and m["rel"].startswith("_f162_assembly\\_f161_assembly\\_f160_assembly\\_f151_extract\\")
    assert R.stage_depth_of("Q1", "v163_kit", "fq1630", m["rel_len"]) == R.STAGE_DEPTH["v163_kit"], m


# ---------------------------------------------------------------------------------------------------- FREEZE163-03
STAGE = r'''
import os, subprocess, sys, time
from pathlib import Path
d, level, mode = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
d.mkdir(parents=True, exist_ok=True)
if level < 2:
    subprocess.Popen([sys.executable, __file__, str(d), str(level + 1), mode])
(d / f"pid_{level}.txt").write_text(str(os.getpid()))
if mode == "exit" and level == 0:
    time.sleep(1.0); sys.exit(0)                     # the root returns, its descendants linger
if mode == "done":
    (d / f"done_{level}.txt").write_text("ok"); sys.exit(0)
n = 0
while True:                                          # synthetic long-running stage: heartbeat every 0.05 s
    n += 1; (d / f"heartbeat_{level}.txt").write_text(str(n)); time.sleep(0.05)
'''


@pytest.fixture
def control():
    """an unrelated process (not started by the runner): it must survive every cleanup."""
    c = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
    yield c
    c.kill(); c.wait(10)


def _stage(tmp_path: Path, d: Path, mode: str):
    s = tmp_path / "stage.py"
    s.write_text(STAGE, encoding="utf-8")
    return [sys.executable, "-B", s, d, "0", mode]


def _pids(d: Path) -> list[int]:
    return [int((d / f"pid_{i}.txt").read_text()) for i in range(3) if (d / f"pid_{i}.txt").is_file()]


def _running(d: Path):
    def ready():
        return len(_pids(d)) == 3 and all((d / f"heartbeat_{i}.txt").is_file() for i in range(3))
    return ready


def _assert_tree_dead_and_quiet(P, d: Path, control):
    pids = _pids(d)
    assert len(pids) == 3 and not any(P.pid_alive(p) for p in pids), pids
    assert control.poll() is None and P.pid_alive(control.pid)             # the unrelated process survived
    beats = {p.name: p.read_bytes() for p in d.glob("heartbeat_*.txt")}
    time.sleep(0.6)
    assert {p.name: p.read_bytes() for p in d.glob("heartbeat_*.txt")} == beats   # nothing writes any more


def _run(P, tmp_path, d, mode, **kw):
    return P.run_tree(_stage(tmp_path, d, mode), tmp_path / f"{mode}.log", tmp_path, dict(os.environ), kw.pop("timeout", 120), **kw)


def test_FREEZE163_03_operator_interrupt_kills_only_the_stage_tree(tmp_path, control):
    P = _proc()
    d = tmp_path / "ev"
    with pytest.raises(P.StageInterrupted) as x:
        _run(P, tmp_path, d, "run", stop=_running(d))
    rec = x.value.process
    assert x.value.reason == rec["interrupted"] == "OPERATOR_STOP" and rec["remaining_after_cleanup"] == []
    assert set(_pids(d)) <= set(rec["tree_pids_seen"]) and control.pid not in rec["tree_pids_seen"]
    assert rec["containment"] == ("WINDOWS_JOB_OBJECT_KILL_ON_CLOSE" if WIN else "POSIX_SESSION_PROCESS_GROUP")
    _assert_tree_dead_and_quiet(P, d, control)


def test_FREEZE163_03_observation_failure_still_cleans_up(tmp_path, control, monkeypatch):
    # FREEZE163-03: [WinError 1455] during observation left the suite_g8 tree running (inherited observe/clean)
    P = _proc()
    monkeypatch.setattr(P, "OBSERVATION_FAILURE_LIMIT", 5)
    d = tmp_path / "ev"
    ready = _running(d)

    def fault():
        if ready():
            raise OSError(22, "The paging file is too small for this operation to complete", None, 1455)
    with pytest.raises(P.StageInterrupted) as x:
        _run(P, tmp_path, d, "run", fault=fault)
    rec = x.value.process
    assert rec["interrupted"] == "OBSERVATION_FAILURE" and len(rec["observation_errors"]) == 5
    assert "paging file" in rec["observation_errors"][0] and rec["remaining_after_cleanup"] == []
    _assert_tree_dead_and_quiet(P, d, control)


def test_FREEZE163_03_keyboard_interrupt_and_timeout(tmp_path, control):
    P = _proc()
    d1, d2 = tmp_path / "k", tmp_path / "t"
    ready = _running(d1)

    def stop():
        if ready():
            raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt) as x:
        _run(P, tmp_path, d1, "run", stop=stop)
    assert x.value.sx_process["interrupted"] == "KEYBOARD_INTERRUPT" and x.value.sx_process["remaining_after_cleanup"] == []
    _assert_tree_dead_and_quiet(P, d1, control)
    ready2 = _running(d2)
    rec = _run(P, tmp_path, d2, "run", timeout=8)                          # timeout after the tree is complete
    assert rec["timeout"] is True and rec["interrupted"] is None and rec["remaining_after_cleanup"] == [] and ready2()
    _assert_tree_dead_and_quiet(P, d2, control)


def test_FREEZE163_03_lingering_descendants_after_normal_exit_are_reported_and_ended(tmp_path, control):
    P = _proc()
    d = tmp_path / "ev"
    rec = _run(P, tmp_path, d, "exit", grace=1.0)
    assert rec["exit"] == 0 and rec["owned_descendants_remaining_before_cleanup"] and rec["remaining_after_cleanup"] == []
    _assert_tree_dead_and_quiet(P, d, control)
    rec2 = _run(P, tmp_path, tmp_path / "ok", "done")                     # a clean stage stays clean
    assert rec2["exit"] == 0 and rec2["owned_descendants_remaining_before_cleanup"] == [] and rec2["timeout"] is False


def test_FREEZE163_03_interrupt_resume_and_sealed_evidence(tmp_path, control):
    P = _proc()
    e, results = tmp_path / "Session", tmp_path / "Results"
    e.mkdir(); results.mkdir()
    stages, name = {}, "synthetic_long"
    # attempt 1: interrupted -> adverse evidence, sealed once its tree is dead
    d1 = P.begin_attempt(stages, name, e)
    assert d1 == e / name and stages[name]["status"] == "BLOCKED_OR_INTERRUPTED"
    with pytest.raises(P.StageInterrupted) as x:
        _run(P, tmp_path, d1 / "work", "run", stop=_running(d1 / "work"))
    P.finish_attempt(stages, name, {"status": "BLOCKED_OR_INTERRUPTED", "error": str(x.value), "process": x.value.process}, d1, e)
    _assert_tree_dead_and_quiet(P, d1 / "work", control)
    (e / "session.json").write_text(json.dumps(stages), encoding="utf-8")
    s1 = P.seal_evidence(e, results / "SX_T_Q1_1.zip")
    assert s1["status"] == "SEALED" and s1["late_writes"] == [] and P.verify_sealed(results / "SX_T_Q1_1.zip") == s1["entries"]
    with pytest.raises(FileExistsError):
        P.seal_evidence(e, results / "SX_T_Q1_1.zip")                     # evidence is never overwritten
    # resume: the interrupted attempt stays recorded and sealed; a fresh folder for the retry
    d2 = P.begin_attempt(stages, name, e)
    assert d2.parent == d1 and d2.name.startswith("retry_")
    prior = stages[name]["prior_attempts"]
    assert len(prior) == 1 and prior[0]["status"] == "BLOCKED_OR_INTERRUPTED" and prior[0]["process"]["interrupted"] == "OPERATOR_STOP"
    rec = _run(P, tmp_path, d2 / "work", "done")
    P.finish_attempt(stages, name, {"status": "PASS_WITHIN_SCOPE", "process": rec}, d2, e)
    assert stages[name]["prior_attempts"] == prior and P.verify_attempts(e, stages) == []
    assert P.begin_attempt(stages, name, e) is None                         # a completed stage is never re-run
    (e / "session.json").write_text(json.dumps(stages), encoding="utf-8")
    s2 = P.seal_evidence(e, results / "SX_T_Q1_2.zip")
    assert s2["status"] == "SEALED" and P.verify_sealed(results / "SX_T_Q1_2.zip") == s2["entries"]
    assert P.verify_sealed(results / "SX_T_Q1_1.zip") == s1["entries"]     # the first package is unchanged
    with zipfile.ZipFile(results / "SX_T_Q1_2.zip") as z:
        names = set(z.namelist())
        adverse = json.loads(z.read(f"{name}/ATTEMPT.json"))
        assert adverse["status"] == "BLOCKED_OR_INTERRUPTED" and adverse["process"]["remaining_after_cleanup"] == []
        assert f"{name}/ATTEMPT_SHA256SUMS.txt" in names and f"{d2.relative_to(e).as_posix()}/work/done_2.txt" in names
    # the preserved attempt is tamper-evident
    (d1 / "work" / "heartbeat_0.txt").write_text("edited")
    assert any("changed work/heartbeat_0.txt" in p for p in P.verify_attempts(e, stages))


def test_FREEZE163_03_resume_after_runner_death_seals_the_unsealed_attempt(tmp_path):
    P = _proc()
    e = tmp_path / "Session"
    (e / "st").mkdir(parents=True)
    (e / "st" / "execution.log").write_text("partial output\n")
    stages = {"st": {"status": "BLOCKED_OR_INTERRUPTED", "evidence": "st", "note": "started; not yet completed"}}
    d = P.begin_attempt(stages, "st", e)
    prior = stages["st"]["prior_attempts"][0]
    assert d.name.startswith("retry_") and prior["sealed_at_resume"] and (e / "st" / "ATTEMPT_SHA256SUMS.txt").is_file()
    assert json.loads((e / "st" / "ATTEMPT.json").read_text())["note"].startswith("unsealed at interruption")
    assert P.verify_attempts(e, stages) == []


def test_FREEZE163_03_late_writer_is_reported_and_package_stays_consistent(tmp_path):
    # the FREEZE163-03 orphan wrote after hashing: the inherited package no longer verified; here the ZIP always
    # verifies and the late write is reported as adverse evidence
    P = _proc()
    e = tmp_path / "Session"
    e.mkdir()
    (e / "a.txt").write_text("a")
    w = subprocess.Popen([sys.executable, "-c", "import sys, time\nn=0\nwhile True:\n    n+=1; open(sys.argv[1],'w').write(str(n)); time.sleep(0.02)\n",
                          str(e / "orphan.txt")])
    try:
        t0 = time.monotonic()
        while not (e / "orphan.txt").is_file():
            assert time.monotonic() - t0 < 30
            time.sleep(0.05)
        seal = None
        for i in range(20):                                                # the writer runs every 20 ms
            seal = P.seal_evidence(e, tmp_path / f"S{i}.zip")
            assert P.verify_sealed(tmp_path / f"S{i}.zip") == seal["entries"]
            if seal["late_writes"]:
                break
            time.sleep(0.1)
        assert seal["status"] == "SEALED_LATE_WRITES_DETECTED" and "changed orphan.txt" in seal["late_writes"]
        assert json.loads((tmp_path / f"S{i}.zip.seal.json").read_text())["late_writes"] == seal["late_writes"]
    finally:
        w.kill(); w.wait(10)


def test_FREEZE163_03_unrecorded_retry_folder_under_sealed_attempt_is_reported_R164_06(tmp_path):
    # review R164-06: only retry_* folders the session records as later attempts are skipped below a sealed attempt
    P = _proc()
    e = tmp_path / "Session"
    stages = {}
    d1 = P.begin_attempt(stages, "st", e)
    (d1 / "out.txt").write_text("partial")
    P.finish_attempt(stages, "st", {"status": "BLOCKED_OR_INTERRUPTED", "error": "x"}, d1, e)
    d2 = P.begin_attempt(stages, "st", e)
    (d2 / "out.txt").write_text("ok")
    P.finish_attempt(stages, "st", {"status": "PASS_WITHIN_SCOPE"}, d2, e)
    assert d2.parent == d1 and P.verify_attempts(e, stages) == []             # the recorded retry is not "added"
    (d1 / "retry_evil").mkdir()
    (d1 / "retry_evil" / "x.txt").write_text("planted")
    assert P.verify_attempts(e, stages) == ["st: st: added retry_evil/x.txt"]


def test_FREEZE163_03_stale_partial_is_recorded_and_does_not_block_sealing_R164_07(tmp_path):
    # review R164-07: a <zip>.partial left by a crash during sealing made every later seal to that name fail
    P = _proc()
    e, res = tmp_path / "Session", tmp_path / "Results"
    e.mkdir(); res.mkdir()
    (e / "a.txt").write_text("a")
    stale = res / "pkg.zip.partial"
    stale.write_bytes(b"stale")
    seal = P.seal_evidence(e, res / "pkg.zip")
    assert seal["status"] == "SEALED" and P.verify_sealed(res / "pkg.zip") == seal["entries"] and not stale.exists()
    import hashlib
    assert seal["stale_partial_removed"] == {"name": "pkg.zip.partial", "bytes": 5,
                                             "sha256": hashlib.sha256(b"stale").hexdigest()}
    assert json.loads((res / "pkg.zip.seal.json").read_text())["stale_partial_removed"] == seal["stale_partial_removed"]
    assert "stale_partial_removed" not in P.seal_evidence(e, res / "pkg2.zip")     # normal seal: no such key
    (res / "pkg3.zip.partial").mkdir()                                              # not a regular file: left alone
    with pytest.raises(FileExistsError):
        P.seal_evidence(e, res / "pkg3.zip")
    assert (res / "pkg3.zip.partial").is_dir() and not (res / "pkg3.zip").exists()
