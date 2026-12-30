"""MA-032, row 10, with the code of a frozen program: the process is ended from outside while it saves a project.

    python save_kill.py <program folder> <new work folder> <project.sxp> [<project.sxp> ...]

Works on disposable copies in an isolated profile (tools/platform180/trial.py). Per project and per moment ("writing": the new file is
incomplete, "exchange": it is complete but has not taken the old one's place):
  1. a process with the program's own code opens the copy, changes it, writes the automatic recovery copy and starts the save;
  2. at the moment it reports, it is ended with TerminateProcess;
  3. a new process must find the old file byte for byte, open it, be offered the recovery copy with the last state, save it over
     the file, and read that state back. A leftover temporary file is removed by a later save once it is a day old.
Exit 0 only when every row passes. Writes save_kill.json without paths outside the work folder."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "platform180"))
MOMENTS = {"writing": "fsync_file", "exchange": "validate_written"}


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def child(app: str, what: str, path: str, moment: str) -> None:
    import probe

    probe.install(Path(app))
    from statexplore.core import persistence as PS
    from statexplore.core.project import Project

    path = Path(path)
    if what == "save":
        p = Project.open(path)
        p.settings["save_kill"] = moment
        PS.autosave(p, path, "ended")
        real = getattr(PS, MOMENTS[moment])

        def wait(*a, **k):
            if moment == "exchange":
                real(*a, **k)
            print("READY", flush=True)
            time.sleep(120)
        setattr(PS, MOMENTS[moment], wait)
        p.save(path)
        print("SAVED", flush=True)
        return
    out = {"opens": len(Project.open(path).dataset.raw), "old_state": Project.open(path).settings.get("save_kill")}
    offered = [x for x in PS.recoverable() if x["session"] == "ended"]
    out["offered"], out["live"] = len(offered), [x["possibly_live"] for x in offered]
    q = Project.open(offered[0]["file"])
    out["recovered_state"], out["recovered_rows"], out["recovered_results"] = q.settings.get("save_kill"), len(q.dataset.raw), len(q.results)
    left = sorted(path.parent.glob("*.sxp.tmp"))
    for t in left:
        os.utime(t, (time.time() - 25 * 3600,) * 2)
    q.save(path)
    out["left_after_kill"], out["left_after_next_save"] = len(left), len(list(path.parent.glob("*.sxp.tmp")))
    back = Project.open(path)
    out["saved_state"], out["saved_rows"], out["saved_results"] = back.settings.get("save_kill"), len(back.dataset.raw), len(back.results)
    print("ANSWER " + json.dumps(out), flush=True)


def main(argv: list[str]) -> int:
    if argv[0] == "--child":
        child(*argv[1:])
        return 0
    import trial

    app, work, rows = Path(argv[0]).resolve(), Path(argv[1]).resolve(), []
    if work.exists():
        raise SystemExit("the work folder must be new")
    for i, src in enumerate(argv[2:]):
        for moment in MOMENTS:
            d = work / f"{i}_{moment}"
            d.mkdir(parents=True)
            path = d / "study.sxp"
            shutil.copyfile(src, path)
            old, env = sha(path), {**trial.isolated_env(d / "env", d / "profile"), "PYTHONIOENCODING": "utf-8"}
            cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "--child", str(app)]
            p = subprocess.Popen([*cmd, "save", str(path), moment], env=env, cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            first = next((ln.strip() for ln in p.stdout if ln.strip() in ("READY", "SAVED")), "")
            p.kill()
            p.wait(30)
            same = sha(path) == old
            r = subprocess.run([*cmd, "after", str(path), moment], env=env, cwd=d, capture_output=True, text=True, errors="replace", timeout=200)
            a = next((json.loads(ln[7:]) for ln in r.stdout.splitlines() if ln.startswith("ANSWER ")), {})
            ok = bool(first == "READY" and same and a and a["old_state"] is None and a["offered"] == 1 and a["live"] == [False]
                      and a["recovered_state"] == a["saved_state"] == moment and a["opens"] == a["recovered_rows"] == a["saved_rows"]
                      and a["recovered_results"] == a["saved_results"] and a["left_after_next_save"] == 0)
            rows.append({"project": Path(src).name, "moment": moment, "status": "PASS" if ok else "FAIL", "ended_while": first,
                         "old_file_unchanged": same, "answer": a, "error": "" if a else (r.stdout + r.stderr)[-600:]})
            print(rows[-1]["status"], rows[-1]["project"], moment, "" if ok else rows[-1], flush=True)
    (work / "save_kill.json").write_text(json.dumps({"program_sha256": sha(app / "StatExplore.exe"), "rows": rows}, indent=1), encoding="utf-8")
    bad = sum(r["status"] != "PASS" for r in rows)
    print(f"{len(rows) - bad} of {len(rows)} pass")
    return 1 if bad or not rows else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
