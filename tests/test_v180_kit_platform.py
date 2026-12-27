"""v1.8.0 KIT, 44E / 44F: the tools of the install, upgrade, return and uninstall trial (tools/platform180). The trial itself starts real
programs and is run by hand (docs/v1.8.0/WS_KIT_NOTES.md); here: refusals before anything starts, the comparison helpers,
the isolation of the environment, the process and connection filters, and the snapshot script for the attended installer checks."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PF = ROOT / "tools" / "platform180"
sys.path.insert(0, str(PF))
import trial  # noqa: E402
import winproc  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows tools")


def _program(folder: Path, name="StatExplore.exe") -> Path:
    folder.mkdir(parents=True)
    (folder / name).write_bytes(b"not a program")
    return folder


def _args(tmp_path, **kw) -> list[str]:
    prev = tmp_path / "prev"
    if not prev.exists():
        _program(prev)
    a = {"candidate": tmp_path / "cand", "previous": prev, "work": tmp_path / "w", "previous-exe-sha256": trial.file_sha(prev / "StatExplore.exe"),
         "build-commit": "a" * 40, **kw}
    return [x for k, v in a.items() if v is not None for x in ((f"--{k}",) if v is True else (f"--{k}", str(v)))]


@pytest.mark.parametrize("change,text", [
    ({"previous-exe-sha256": "0" * 64}, "not the published version"), ({"build-commit": None}, "needs --build-commit"),
    ({"new-format-project": "x.sxp"}, "makes its own new-format project"), ({"expect-version": "1.7.1"}, "use --rehearsal")])
def test_trial_refuses_before_it_starts_anything(tmp_path, capsys, monkeypatch, change, text):
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("a program was started"))
    assert trial.main(_args(tmp_path, **change)) == 2
    assert text in capsys.readouterr().out and not (tmp_path / "w").exists()


def test_trial_refuses_a_used_or_overlapping_work_folder(tmp_path, capsys):
    (tmp_path / "w").mkdir()
    (tmp_path / "w" / "old.txt").write_text("x")
    assert trial.main(_args(tmp_path)) == 2 and "not empty" in capsys.readouterr().out
    assert trial.main(_args(tmp_path, work=tmp_path / "prev" / "w")) == 2 and "program folder" in capsys.readouterr().out


def test_every_start_is_isolated(tmp_path, monkeypatch):
    for k in ("R_LIBS", "R_HOME", "PYTHONPATH", "STATEXPLORE_R_LIB", "STATEXPLORE_RECOVERY_DIR", "QT_SCALE_FACTOR"):
        monkeypatch.setenv(k, "C:\\other")
    e = trial.isolated_env(tmp_path / "w", tmp_path / "w" / "profile")
    assert not any(v == "C:\\other" for v in e.values()) and e["QT_QPA_PLATFORM"] == "offscreen"
    for k in ("TEMP", "TMP", "LOCALAPPDATA", "APPDATA", "USERPROFILE", "HOME", "STATEXPLORE_PROFILE_DIR"):
        assert Path(e[k]).is_dir() and tmp_path in Path(e[k]).parents, k
    system = os.environ["SystemRoot"].lower()
    assert all(p.lower().startswith(system) for p in e["PATH"].split(os.pathsep))              # no R, Python or Git of this computer


def test_differences_and_tree(tmp_path):
    (tmp_path / "a" / "s").mkdir(parents=True)
    (tmp_path / "a" / "s" / "x").write_text("1")
    t = trial.tree(tmp_path / "a")
    assert list(t) == ["s/x"] and trial.differences(t, dict(t)) == []
    assert trial.differences({"x": 1, "y": 1}, {"y": 2, "z": 1}) == ["missing: x", "changed: y", "added: z"]


def test_connections_of_other_computers_only():
    text = ("  TCP    127.0.0.1:5000   127.0.0.1:5001   ESTABLISHED     7\n  TCP    [::1]:5000   [::1]:9   ESTABLISHED   7\n"
            "  TCP    0.0.0.0:80   0.0.0.0:0   LISTENING   7\n  UDP    0.0.0.0:5353   *:*   7\n"
            "  TCP    10.0.0.2:5000   203.0.113.9:443   ESTABLISHED   7\n  TCP    10.0.0.2:5001   203.0.113.9:443   ESTABLISHED   8\n")
    assert winproc.external({7}, text) == ["TCP 10.0.0.2:5000 203.0.113.9:443 ESTABLISHED 7"]


def test_processes_are_found_by_program_folder(tmp_path):
    import shutil

    exe = tmp_path / "program" / "tool.exe"
    exe.parent.mkdir()
    shutil.copy2(Path(os.environ["SystemRoot"]) / "System32" / "ping.exe", exe)
    p = subprocess.Popen([str(exe), "-n", "30", "127.0.0.1"], stdout=subprocess.DEVNULL)
    try:
        assert set(winproc.processes(exe.parent)) == {p.pid} and winproc.processes(tmp_path / "other") == {}
        assert winproc.wait_gone(exe.parent, 0.1) and winproc.crash_text({p.pid}) == ""
        assert trial.not_renamed(exe.parent).startswith("refused") or exe.parent.exists()
    finally:
        p.kill()
        p.wait(10)
    assert winproc.wait_gone(exe.parent, 10) == {}


def test_probe_refuses_without_a_profile(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "STATEXPLORE_PROFILE_DIR"}
    (tmp_path / "a.json").write_text("[]")
    r = subprocess.run([sys.executable, "-B", str(PF / "probe.py"), str(tmp_path), str(tmp_path / "a.json"), str(tmp_path / "o.json")],
                       env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 2 and "REFUSED" in r.stdout and not (tmp_path / "o.json").exists()


def test_report_never_calls_uncovered_scope_a_pass():
    text = json.dumps(trial.NOT_COVERED)
    assert "PASS" not in text and trial.NOT_COVERED["clean computer"].startswith("UNRESOLVED SCOPE")
    assert sum("NOT RUN" in v for v in trial.NOT_COVERED.values()) == 3


def test_snapshot_script_only_reads_and_finds_changes(tmp_path):
    script = PF / "Platform_Snapshot.ps1"
    src = script.read_text(encoding="utf-8")
    assert not re.search(r"(?i)\b(Remove|Set|New|Clear|Rename|Move|Copy)-Item|Stop-Process|Start-Process|reg(\.exe)? (add|delete)", src)
    prog, docs = _program(tmp_path / "prog"), tmp_path / "docs"
    docs.mkdir()
    (docs / "study.sxp").write_text("1")

    def ps(*a):
        return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *map(str, a)], capture_output=True, text=True, timeout=100)
    one, two, three = (tmp_path / f"{i}.json" for i in "123")
    assert ps("-Program", prog, "-Documents", docs, "-Out", one).returncode == 0
    assert ps("-Program", prog, "-Documents", docs, "-Out", one).returncode != 0                       # never overwritten
    ps("-Program", prog, "-Documents", docs, "-Out", two)
    r = ps("-Compare", f"{one},{two}")
    assert r.returncode == 0 and "NO DIFFERENCE" in r.stdout, r.stdout + r.stderr
    (prog / "StatExplore.exe").unlink()
    (docs / "study.sxp").write_text("2")
    ps("-Program", prog, "-Documents", docs, "-Out", three)
    r = ps("-Compare", f"{one},{three}")
    assert r.returncode == 1 and "gone: StatExplore.exe" in r.stdout and "changed: study.sxp" in r.stdout
    snap = json.loads(one.read_text(encoding="utf-8"))
    assert snap["documents"]["study.sxp"] == trial.hashlib.sha256(b"1").hexdigest()


@pytest.mark.parametrize("end", ["deadline", "killed"])
def test_everything_started_ends_with_the_tool(tmp_path, end):
    """A program that ignores its parent (ping) must not survive the tool: neither at the time limit nor when the tool is killed."""
    import shutil
    import time

    exe = tmp_path / "program" / "tool.exe"
    exe.parent.mkdir()
    shutil.copy2(Path(os.environ["SystemRoot"]) / "System32" / "ping.exe", exe)
    code = (f"import sys, subprocess, time; sys.path.insert(0, {str(PF)!r}); import winproc as W\nW.contain({3 if end == 'deadline' else 100})\n"
            f"subprocess.Popen([{str(exe)!r}, '-n', '90', '127.0.0.1'], stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)\n"
            "print('started', flush=True); time.sleep(90)")
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "started" and winproc.processes(exe.parent)
    t = time.monotonic()
    if end == "killed":
        p.kill()
    rc = p.wait(30)
    assert winproc.wait_gone(exe.parent, 5) == {} and time.monotonic() - t < 20
    assert end == "killed" or (rc == 124 and "STOPPED" in p.stdout.read())
