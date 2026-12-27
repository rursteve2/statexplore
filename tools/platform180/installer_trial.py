"""The installer logic (packaging/statexplore.iss) tried in a temporary folder: install, upgrade, both refused while the program runs, a
stopped installation repaired by a second one, uninstall that keeps user files (MA-041 rows 2, 3, 5, 6; MA-042 rows 4 to 6).

    python installer_trial.py --iscc <ISCC.exe> --old <1.7.1 StatExplore folder> --new <candidate StatExplore folder> --work <new empty folder>

Both setups are compiled with IsolatedTest: the same files and code, but no entry in the list of installed programs and no shortcuts.
They run silently for the current user. NOT shown here, attended in a separate Windows account: the real Setup.exe with its prompts,
list entry, shortcuts, an account without administrator rights, a full disk. Exit 0 = every check passed, 1 = one failed, 2 = refused.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import winproc as W  # noqa: E402
from trial import ROOT, Trial, differences, owner_state, tree  # noqa: E402

SILENT = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER"]


def our_files(app: Path) -> dict:
    return {k: v for k, v in tree(app).items() if not k.startswith("unins000")}           # Inno Setup's own uninstaller


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for n in ("iscc", "old", "new", "work"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    ap.add_argument("--hold", default="", help="arguments that keep StatExplore.exe of --old running (default: its window, offscreen)")
    ap.add_argument("--iss", type=Path, default=ROOT / "packaging" / "statexplore.iss")
    ap.add_argument("--max-minutes", type=float, default=30)
    a = ap.parse_args(argv)
    work = a.work.resolve()
    if work.exists() and any(work.iterdir()):
        print(f"REFUSED: {work} is not empty")
        return 2
    if not a.iscc.is_file() or not all((p / "StatExplore.exe").is_file() and p.name == "StatExplore" for p in (a.old, a.new)):
        print("REFUSED: ISCC.exe or a folder named StatExplore with StatExplore.exe is missing")
        return 2
    W.contain(60 * a.max_minutes)
    work.mkdir(parents=True, exist_ok=True)
    T, owner, app, docs = Trial(work), owner_state(), work / "Installed Programs" / "StatExplore", work / "Documents"
    docs.mkdir()
    (docs / "study.sxp").write_bytes(b"a project of the user")
    want = {"old": tree(a.old), "new": tree(a.new)}

    def compile_setup(name: str, dist: Path) -> Path:
        r = subprocess.run([str(a.iscc), "/Q", "/DIsolatedTest", f"/DDistDir={dist.resolve().parent}", f"/O{work}", f"/Fsetup_{name}",
                            str(a.iss)], capture_output=True, text=True, errors="replace")
        T.check(f"C-{name}", f"the setup script compiles ({name})", r.returncode == 0, (r.stdout + r.stderr)[-800:])
        return work / f"setup_{name}.exe"

    def run(exe: Path, *extra: str, kill_after: float | None = None) -> int | None:
        p = subprocess.Popen([str(exe), *SILENT, f"/LOG={work / (exe.stem + time.strftime('_%H%M%S') + '.log')}", *extra], cwd=work)
        try:
            return p.wait(kill_after or 900)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)      # started here
            p.wait(30)
            return None

    def uninstall() -> int:
        r = subprocess.run([str(app / "unins000.exe"), *SILENT[:3]], cwd=work)
        end = time.monotonic() + 120                       # the uninstaller finishes in a copy of itself
        while (app / "unins000.exe").exists() and time.monotonic() < end and r.returncode == 0:
            time.sleep(0.5)
        return r.returncode
    old, new = compile_setup("old", a.old), compile_setup("new", a.new)
    if any(r["status"] != "PASS" for r in T.rows):
        return 1
    d = f"/DIR={app}"
    rc = run(old, d)
    T.check("N1", "installation: every file, nothing else", rc == 0 and our_files(app) == want["old"], (rc, differences(want["old"], our_files(app))[:5]))
    (app / "_internal").mkdir(exist_ok=True)
    (app / "_internal" / "left_over.txt").write_text("a file of an older version")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "STATEXPLORE_PROFILE_DIR": str(work / "profile"), "TEMP": str(work), "TMP": str(work)}
    (work / "profile").mkdir()
    before = our_files(app)
    p = subprocess.Popen([str(app / "StatExplore.exe"), *a.hold.split()], env=env, cwd=work, stdout=subprocess.DEVNULL)
    try:
        time.sleep(3)
        running = p.poll() is None
        rc = run(new, d)
        T.check("N2", "upgrade while the program runs: stopped, nothing changed", running and rc != 0 and our_files(app) == before, (running, rc))
        rc = uninstall()
        T.check("N3", "uninstall while the program runs: stopped, nothing removed", p.poll() is None and rc != 0 and our_files(app) == before, rc)
    finally:
        p.kill()
        p.wait(30)
    T.check("N4", "no process of the program left", not W.wait_gone(app), W.processes(app))
    rc = run(new, d, kill_after=0.6)
    T.check("N5", "a stopped or finished upgrade followed by a second one: complete, no file of the old version left",
            run(new, d) == 0 and our_files(app) == want["new"], (rc, differences(want["new"], our_files(app))[:5]))
    rc = uninstall()
    T.check("N6", "uninstall: every program file gone", rc == 0 and not app.exists(), (rc, sorted(our_files(app))[:5] if app.exists() else ""))
    T.check("N7", "user files unchanged", (docs / "study.sxp").read_bytes() == b"a project of the user", "")
    T.check("N8", "the user's own StatExplore settings and data folder unchanged", owner_state() == owner, "")
    bad = [r["id"] for r in T.rows if r["status"] != "PASS"]
    (work / "installer_report.json").write_text(json.dumps({"schema": "sx-installer-trial/1", "verdict": "FAIL" if bad else "PASS (isolated variant of the setup)", "checks": T.rows,
                                                            "not_covered": "the released Setup.exe itself, its prompts, list entry and shortcuts, a restricted account, a full disk, "
                                                                           "a clean computer: attended or unresolved, never a pass from here"}, indent=1), encoding="utf-8")
    for f in work.glob("setup_*.exe"):
        f.unlink()
    print(f"{'FAIL ' + str(bad) if bad else 'PASS (isolated variant of the setup)'}: {len(T.rows) - len(bad)} of {len(T.rows)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
