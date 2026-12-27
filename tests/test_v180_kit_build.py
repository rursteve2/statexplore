"""v1.8.0 KIT, MA-043 and the installer: build_integrity.py on a small synthetic build (every row green, then one fault per row), the setup
script of the private installer in its isolated variant (small stand-in programs; no registry entry, no shortcut)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools" / "fq180"), str(ROOT / "tools" / "platform180")]
import build_integrity as B  # noqa: E402

COMMIT = "c" * 40
NEW = {"digest": "0.6.39", "mathjaxr": "2.0-0", "metadat": "1.6-0", "metafor": "5.2-1", "pbapply": "1.7-5"}


def _zip(path: Path, files: dict, comment: str = "") -> Path:
    with zipfile.ZipFile(path, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)
        z.comment = comment.encode()
    return path


@pytest.fixture
def build(tmp_path, monkeypatch):
    """A synthetic build that satisfies every row; `change(rel, bytes | None)` damages it."""
    from sx_provenance import tree_digest

    app, arc = tmp_path / "StatExplore", tmp_path / "archive"
    arc.mkdir()
    src = {r: (ROOT / r).read_bytes() for r in (*B.LOCKS, B.WORKER)} | {"src/statexplore/a.py": b"x = 1\n"}
    pk = {p: _zip(arc / f"{p}_{v}.zip", {f"{p}/DESCRIPTION": f"Version: {v}\n", f"{p}/doc/x.html": "left out"}) for p, v in NEW.items()}
    for p, v in NEW.items():
        (arc / f"{p}_{v}.tar.gz").write_bytes(b"source")
    lock = {"packages": NEW, "sha256": {p: B.file_sha(z) for p, z in pk.items()}}
    root = tmp_path / "root"
    (root / "r").mkdir(parents=True)
    (root / B.LOCKS[-1]).write_text(json.dumps(lock))
    monkeypatch.setattr(B, "ROOT", root)
    old = {"R/bin/R.exe": b"r", "rlib/stats2/DESCRIPTION": b"1"}
    files = {**old, **{f"rlib/{p}/DESCRIPTION": f"Version: {v}\n".encode() for p, v in NEW.items()}, "StatExplore.exe": b"exe",
             **{f"R/share/licenses/{n}": b"text" for n in ("GPL-2", "GPL-3", "Apache-2.0")}, "rlib/packages.lock.json": b'{"R": "R version 4.6.2"}',
             "_internal/statexplore/r/worker.R": (ROOT / B.WORKER).read_bytes(), "THIRD-PARTY-NOTICES.md": (ROOT / "THIRD-PARTY-NOTICES.md").read_bytes(),
             "_internal/statexplore/_build.json": json.dumps({"version": "1.8.0", "commit": COMMIT, "clean": True, "src_digest": tree_digest(src.items())[0]}).encode()}
    inv = {k: hashlib.sha256(v).hexdigest() for k, v in files.items() if k.startswith("R/") or k in old} | {"rlib/packages.lock.json": "0" * 64}
    (tmp_path / "inv.json").write_text(json.dumps({"files": inv}))
    (tmp_path / "build.txt").write_text("privacy check: 9 files (and their compressed contents), no builder identity\n" * 3)
    (tmp_path / "setup.exe").write_bytes(b"setup")
    res = _zip(tmp_path / "kit.zip", {"environment.json": '{"frozen": true}', "results.csv": "check_id,status\nX180.packages.bundled,PASS\n"})
    source = _zip(tmp_path / "source.zip", {f"statexplore-1.8.0/{k}": v for k, v in src.items()}, COMMIT)

    def run(rebuild=True, **change) -> dict[int, str]:
        now = {**files, **{k.replace("__", "/"): v for k, v in change.get("files", {}).items()}}
        shutil.rmtree(app, ignore_errors=True)
        for k, v in now.items():
            if v is not None:
                (app / k).parent.mkdir(parents=True, exist_ok=True)
                (app / k).write_bytes(v)
        portable = _zip(tmp_path / "portable.zip", {f"StatExplore/{k}": v for k, v in (change.get("zip") or now).items() if v is not None})
        sums = {p.name: B.file_sha(p) for p in (portable, source, tmp_path / "setup.exe", app / "StatExplore.exe")} | change.get("sums", {})
        (tmp_path / "sums.txt").write_text("".join(f"{h}  cand/{n}\n" for n, h in sums.items()))
        args = ["--commit", COMMIT, "--app", app, "--portable", portable, "--source", source, "--setup", tmp_path / "setup.exe", "--archive", arc, "--inventory-171",
                tmp_path / "inv.json", "--build-log", tmp_path / "build.txt", "--sums", tmp_path / "sums.txt", "--kit-results", res, "--out", tmp_path / "out.json"]
        rc = B.main([str(x) for x in args + (["--rebuild", app] if rebuild else [])])
        r = json.loads((tmp_path / "out.json").read_text())
        assert rc == {"PASS": 0, "FAIL": 1, "INCOMPLETE": 3}[r["verdict"]]
        return {x["row"]: x["status"] for x in r["rows"]}
    return run, files


def test_MA043_complete_build_passes_and_a_missing_input_is_never_a_pass(build):
    run, _f = build
    assert run() == dict.fromkeys(range(1, 11), "PASS")
    assert run(rebuild=False) == {**dict.fromkeys(range(1, 10), "PASS"), 10: "NOT RUN"}


def test_MA043_each_fault_fails_its_row(build):
    run, files = build
    rec = json.loads(files["_internal/statexplore/_build.json"])
    cases = {
        1: {"files": {"_internal/statexplore/_build.json": json.dumps({**rec, "clean": False}).encode()}},
        2: {"sums": {"setup.exe": "0" * 64}}, 3: {"files": {"rlib/metafor/DESCRIPTION": b"Version: 5.2-1 rebuilt\n"}},
        5: {"files": {"R/bin/R.exe": b"other"}}, 6: {"files": {"_internal/statexplore/r/worker.R": b"changed"}},
        8: {"files": {"R/share/licenses/GPL-3": None, "THIRD-PARTY-NOTICES.md": b"nothing"}}, 9: {"files": {"tests/fixtures/x.csv": b"1"}}}
    for row, change in cases.items():
        assert run(**change)[row] == "FAIL", row
    assert run(zip={**files, "extra.txt": b"1"})[1] == "FAIL"


ISCC = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe"


def test_setup_script_keeps_the_release_free_of_the_test_variant():
    iss = (ROOT / "packaging/statexplore.iss").read_text(encoding="utf-8")
    assert iss.count("#ifdef IsolatedTest") == 2 and iss.count("#ifndef IsolatedTest") == 1 and "#define IsolatedTest" not in iss
    build = (ROOT / "packaging/build.py").read_text(encoding="utf-8")
    assert "IsolatedTest" not in build                                                   # the released Setup has its list entry and shortcuts
    assert "Nothing was changed." in iss and "Nothing was removed." in iss
    for part in ("{app}\\_internal", "{app}\\R", "{app}\\rlib"):
        assert f'Name: "{part}"' in iss
    assert not re.search(r"\[UninstallDelete\]", iss)                                    # uninstall removes only installed files


@pytest.mark.skipif(os.name != "nt" or not ISCC.is_file(), reason="Inno Setup 6 not installed")
def test_MA041_MA042_installer_logic_in_a_temporary_folder(tmp_path):
    system = Path(os.environ["SystemRoot"]) / "System32"
    for v in ("old", "new"):
        app = tmp_path / v / "StatExplore"
        (app / "R/bin/x64").mkdir(parents=True), (app / "_internal").mkdir()
        shutil.copy2(system / "PING.EXE", app / "StatExplore.exe"), shutil.copy2(system / "whoami.exe", app / "R/bin/x64/Rscript.exe")
        (app / "_internal" / f"{v}.txt").write_text(v)
    p = subprocess.run([sys.executable, "-B", str(ROOT / "tools/platform180/installer_trial.py"), "--iscc", str(ISCC), "--old", str(tmp_path / "old/StatExplore"),
                        "--new", str(tmp_path / "new/StatExplore"), "--work", str(tmp_path / "w"), "--hold=-n 120 127.0.0.1"], capture_output=True, text=True, timeout=300)
    assert p.returncode == 0 and "10 of 10" in p.stdout, p.stdout[-3000:] + p.stderr[-1500:]
