"""Install, upgrade, return and uninstall of the portable StatExplore, tried in isolated folders (44E / 44F, MA-041 / MA-042).

    python trial.py --candidate <folder or portable.zip> --previous <1.7.1 program folder> --work <new empty folder>
                    [--build-commit <40 hex>] [--inventory <Candidate_Runtime_Inventory json>] [--expect-version 1.8.0]
                    [--new-format-project <file>] [--acceptance X180] [--rehearsal]

StatExplore is published as a portable folder only, so here "install" = extract into a new folder, "upgrade" = extract the
new version into its own folder and keep using the same settings, "return" = start the old folder again, "uninstall" = delete the
program folder. The private installer (packaging/statexplore.iss) is NOT covered: it writes the list of installed programs and the
Start menu, so it is tried by a person in a separate Windows account (docs/v1.8.0/OWNER_ATTENDED_STEPS_v1.8.0.md).

Isolation: every program start gets its own profile (settings, recovery, log, user packages), TEMP, LOCALAPPDATA, APPDATA and
USERPROFILE below --work, no R or Python variable of the caller, and the offscreen display. The user's own StatExplore settings
are only read, before and after, to prove that nothing changed. --previous is never written; its files are hashed before and after.
No mouse or keyboard input is sent. Only processes started here are ended; they all end with this script (winproc.contain), also when it is stopped from outside.

A rehearsal (an older version as candidate) proves the tool, not the release: its verdict can never be PASS.
Exit code: 0 = every check passed, 1 = a check failed, 2 = refused before anything was started.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import winproc as W  # noqa: E402

FX = ROOT / "tests" / "fixtures"
PROJECTS = ("v1_0_project.sxp", "f140_val/f140_beta3_validation.sxp", "v151/store_v150_format3/project.sxp",
            "v160/OWN160_14_sanitized/StatExplore_Test52S_Persistence.sxp", "v171/stored_v170/stored_v170_wlsmv_bound.sxp")
STUDIES = FX / "v180" / "inputs" / "restraints.csv"
PREVIOUS_EXE = "87e5f199cd6b68420e68c7ab15d1a5fd8d079fd871ca963b7829f7c91a00727d"      # published v1.7.1 StatExplore.exe
SETTINGS = {"trial/text": "kept value", "persistence/backups": "7",
            "builder/favourites": json.dumps({"schema": "sx-builder-prefs/1", "items": ["lm", "logistic"]})}
MOVED = "Program files \u00e4\u00f6\u00e9 test"
# what this tool can never show; each stays NOT RUN / unresolved in the report
NOT_COVERED = {
    "MA-041 row 1, 3, 5, 6, 7 for the installer": "NOT RUN: attended, separate Windows account (installer not published)",
    "MA-041 row 1 with the network switched off": "NOT RUN: here connections are sampled once per second; the firewall round or an unplugged "
                                                  "network needs a person",
    "MA-042 row 4 shortcuts and list entry, row 6": "NOT RUN: attended, separate Windows account",
    "clean computer": "UNRESOLVED SCOPE: no clean computer available; never a pass",
}


def file_sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def tree(folder: Path) -> dict[str, str]:
    files = sorted(p for p in Path(folder).rglob("*") if p.is_file())
    with ThreadPoolExecutor(4) as ex:
        return dict(zip((p.relative_to(folder).as_posix() for p in files), ex.map(file_sha, files)))


def differences(a: dict, b: dict) -> list[str]:
    return [f"{'missing' if k not in b else 'added' if k not in a else 'changed'}: {k}" for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


def owner_state() -> dict:
    """The user's real settings and data folder, read only (names, sizes, times and value digests; no content is reported)."""
    out: dict = {"registry": None, "folder": {}}
    try:
        import winreg

        def walk(path):
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
                n_sub, n_val, _t = winreg.QueryInfoKey(k)
                vals = sorted(repr(winreg.EnumValue(k, i)) for i in range(n_val))
                return [path, vals, [walk(path + "\\" + winreg.EnumKey(k, i)) for i in range(n_sub)]]
        out["registry"] = hashlib.sha256(repr(walk(r"Software\StatExplore")).encode("utf-8", "replace")).hexdigest()
    except (ImportError, OSError):
        pass
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "StatExplore"
    if base.is_dir():
        s = [(p.relative_to(base).as_posix(), p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(base.rglob("*")) if p.is_file()]
        out["folder"] = {"files": len(s), "digest": hashlib.sha256(repr(s).encode("utf-8", "replace")).hexdigest()}
    return out


def isolated_env(work: Path, profile: Path) -> dict[str, str]:
    home = work / "home"
    drop = ("STATEXPLORE_", "R_", "PYTHON", "QT_", "RSTUDIO", "SX_")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(drop)}
    sysroot = os.environ.get("SystemRoot", r"C:\Windows")
    dirs = {"TEMP": work / "tmp", "TMP": work / "tmp", "LOCALAPPDATA": home / "AppData/Local", "APPDATA": home / "AppData/Roaming",
            "USERPROFILE": home, "HOME": home, "STATEXPLORE_PROFILE_DIR": profile}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    env.update({k: str(v) for k, v in dirs.items()})
    env.update(PATH=os.pathsep.join([rf"{sysroot}\System32", sysroot, rf"{sysroot}\System32\Wbem", rf"{sysroot}\System32\WindowsPowerShell\v1.0"]), QT_QPA_PLATFORM="offscreen", OPENBLAS_NUM_THREADS="1")
    return env


class Trial:
    def __init__(self, work: Path):
        self.work, self.rows, self.t0 = work, [], time.monotonic()

    def check(self, cid: str, what: str, ok: bool, detail="") -> bool:
        self.rows.append({"id": cid, "check": what, "status": "PASS" if ok is True else "FAIL", "detail": str(detail)[:1500],
                          "at_s": round(time.monotonic() - self.t0, 1)})
        print(f"[{self.rows[-1]['at_s']:7.1f} s] {self.rows[-1]['status']} {cid} {what}{'' if ok is True else ' -- ' + str(detail)[:600]}", flush=True)
        return ok is True

    def probe(self, app: Path, profile: Path, actions: list, label: str) -> dict:
        a, o = self.work / f"{label}.actions.json", self.work / f"{label}.answers.json"
        a.write_text(json.dumps(actions), encoding="utf-8")
        env = {**isolated_env(self.work, profile), "PYTHONIOENCODING": "utf-8"}
        r = subprocess.run([sys.executable, "-B", str(HERE / "probe.py"), str(app), str(a), str(o)], env=env, cwd=self.work,
                           capture_output=True, text=True, errors="replace", timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"probe {label}: exit {r.returncode}: {(r.stdout + r.stderr)[-900:]}")
        return json.loads(o.read_text(encoding="utf-8"))

    def run(self, app: Path, profile: Path, args: list[str], label: str, timeout: int) -> dict:
        """The real executable, to its own end. No process of the program folder may be left afterwards."""
        env, t = isolated_env(self.work, profile), time.monotonic()
        report = Path(env["TEMP"]) / "statexplore_selftest.txt"
        report.unlink(missing_ok=True)
        with W.Monitor(app) as m:
            p = subprocess.Popen([str(app / "StatExplore.exe"), *args], env=env, cwd=self.work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            rc = None
            while rc is None:
                try:
                    rc = p.wait(1)
                except subprocess.TimeoutExpired:
                    if m.crash or time.monotonic() - t > timeout:
                        p.kill()
                        p.wait(30)
                        rc = f"crashed: {m.crash}" if m.crash else f"no end within {timeout} s"
        left = W.wait_gone(app)
        text = report.read_text(encoding="utf-8", errors="replace") if report.is_file() else ""
        (self.work / f"{label}.txt").write_text(text, encoding="utf-8")
        return {"exit": rc, "text": text, "left": left, "external": sorted(set(m.hits)), "seconds": round(time.monotonic() - t, 1),
                "samples": m.with_processes, "processes": sorted(m.names)}

    def window(self, app: Path, profile: Path, project: Path, during=None) -> dict:
        """Start with a project, wait until R runs, call `during`, end the program hard and look for processes left behind."""
        env, log = isolated_env(self.work, profile), profile / "statexplore.log"
        log.unlink(missing_ok=True)
        p = subprocess.Popen([str(app / "StatExplore.exe"), str(project)], env=env, cwd=self.work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end, seen = time.monotonic() + 90, {}
        while time.monotonic() < end and p.poll() is None:
            seen = {pid: Path(x).name for pid, x in W.processes(app).items()}
            if any(n.lower() in ("rscript.exe", "rterm.exe", "r.exe") for n in seen.values()):
                break
            time.sleep(0.5)
        time.sleep(3)
        alive, extra = p.poll() is None, during(app) if during and p.poll() is None else None
        p.kill()
        left = W.wait_gone(app)
        text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
        return {"alive": alive, "processes": sorted(seen.values()), "left": left, "during": extra,
                "errors": [ln for ln in text.splitlines() if " ERROR " in ln or "Traceback" in ln]}


def ended_well(r: dict) -> bool:
    return r["exit"] == 0 and r["text"].rstrip().endswith("OK") and "BAD" not in r["text"] and not r["left"]


def short(r: dict) -> dict:
    return {**{k: v for k, v in r.items() if k != "text"}, "bad": [ln for ln in r["text"].splitlines() if "BAD" in ln or "FAIL" in ln]}


def refuse(msg: str) -> int:
    print("REFUSED:", msg)
    return 2


def not_renamed(app: Path) -> str:
    try:
        app.rename(app.with_name("in_use"))
    except OSError as e:
        return f"refused by Windows: {type(e).__name__}"
    app.with_name("in_use").rename(app)
    return "renamed"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidate", type=Path, required=True)
    ap.add_argument("--previous", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--build-commit")
    ap.add_argument("--inventory", type=Path)
    ap.add_argument("--expect-version", default="1.8.0")
    ap.add_argument("--previous-exe-sha256", default=PREVIOUS_EXE)
    ap.add_argument("--new-format-project", type=Path, help="rehearsal only: a file in a format --previous does not know")
    ap.add_argument("--acceptance", default="X180,P180", help="kit case(s) without external fixtures; empty = none")
    ap.add_argument("--rehearsal", action="store_true")
    ap.add_argument("--max-minutes", type=float, default=40, help="the trial ends itself and everything it started after this time")
    a = ap.parse_args(argv)
    work, prev = a.work.resolve(), a.previous.resolve()
    if os.name != "nt":
        return refuse("Windows Python 3.11 with PyInstaller is needed")
    if work.exists() and any(work.iterdir()):
        return refuse(f"{work} is not empty; every trial gets a new folder")
    for p in (prev, a.candidate.resolve()):
        if work == p or work in p.parents or p in work.parents:
            return refuse("--work must not contain, or lie in, a program folder")
    if not (prev / "StatExplore.exe").is_file() or file_sha(prev / "StatExplore.exe") != a.previous_exe_sha256:
        return refuse("--previous is not the published version (SHA-256 of StatExplore.exe)")
    if not a.rehearsal and (a.new_format_project or a.expect_version == "1.7.1" or not a.build_commit):
        return refuse("a trial of a build needs --build-commit and makes its own new-format project; use --rehearsal otherwise")
    if W.processes(prev):
        return refuse(f"the previous version is running: {W.processes(prev)}")
    if W.free_commit_mb() < 2500:
        return refuse(f"only {W.free_commit_mb()} MB of memory can still be committed; close other programs first (2,500 MB needed)")
    if shutil.disk_usage(work.anchor).free < 5 * 2**30:
        return refuse("less than 5 GB free")
    W.contain(60 * a.max_minutes)
    work.mkdir(parents=True, exist_ok=True)
    T = Trial(work)
    owner, prev_before = owner_state(), tree(prev)
    app, profile, docs = work / "program" / "StatExplore", work / "profile", work / "Documents" / "Projects" / "sub folder"
    docs.mkdir(parents=True)
    installed = False
    try:
        # ---- install: extract / copy into a new folder ----
        if a.candidate.is_file():
            with zipfile.ZipFile(a.candidate) as z:
                want = {i.filename.split("/", 1)[1]: None for i in z.infolist() if not i.is_dir()}
                z.extractall(app.parent)
            have = tree(app)
            T.check("I1", "every file of the ZIP is extracted (ZIP checksums verified), nothing else", set(want) == set(have), differences(want, dict.fromkeys(have))[:5])
        else:
            shutil.copytree(a.candidate, app)
            have = tree(app)
            T.check("I1", "the copy equals the candidate folder", not (d := differences(tree(a.candidate), have)), d[:5])
        installed = True
        if a.inventory:
            inv = json.loads(a.inventory.read_text(encoding="utf-8"))["files"]
            rt = {k: v for k, v in have.items() if k.startswith(("R/", "rlib/"))}
            T.check("I2", "R and its libraries equal the build inventory by name and SHA-256", not (d := differences(inv, rt)), d[:5])
        projects = {}
        for rel in PROJECTS:
            if a.new_format_project and Path(rel).name == a.new_format_project.name:
                continue                                 # a rehearsal with two older versions: this one is the newer format there
            shutil.copy2(FX / rel, docs / Path(rel).name)
            projects[Path(rel).name] = docs / Path(rel).name
        user_before = tree(work / "Documents")

        # ---- the state before the upgrade, made by the previous version ----
        opens = [["describe", str(p)] for p in projects.values()]
        old = T.probe(prev, profile, [["settings", SETTINGS], *opens], "previous")
        T.check("U1", f"the previous version ({old['version']}) opens all {len(opens)} projects and stores settings",
                all(x.get("opened") and x["unchanged"] for x in old["answers"][1:]) and old["answers"][0].get("values", {}).items() >= SETTINGS.items(), old["answers"])
        # ---- offline first start with an empty profile ----
        r = T.run(app, work / "first_profile", ["--selftest", "--full"], "selftest_first", 900)
        T.check("I3", "first start with an empty profile: full self-test (R, every library, exports, save and reopen)", ended_well(r), short(r))
        T.check("I4", "no connection to another computer in the samples of the first start", not r["external"] and r["samples"] > 5, short(r))
        if not a.rehearsal:
            T.check("I5", "the self-test loaded metafor 5.2.1", "meta-analysis (metafor 5.2.1)" in r["text"], r["text"][-400:])
        if a.acceptance:
            (work / "fixtures").mkdir()                  # these cases need no fixture file, only the kit's list of the pinned names
            shutil.copy2(ROOT / "packaging/acceptance_kit/fixtures_SHA256SUMS.txt", work / "fixtures")
            r = T.run(app, work / "first_profile", ["--acceptance", "--only", a.acceptance, "--fixtures", str(work / "fixtures"),
                                                    "--out", str(work / "acceptance")], "acceptance", 900)
            why = [ln for p in (work / "acceptance").glob("*.md") for ln in p.read_text(encoding="utf-8").splitlines() if ln.startswith(("**Overall", "- "))]
            T.check("I6", f"acceptance case(s) {a.acceptance} in the installed program", r["exit"] == 0 and not r["left"], {**short(r), "summary": why[:6]})

        # ---- upgrade: the new folder with the same profile and projects ----
        new = T.probe(app, profile, [["settings"], *opens], "candidate")
        T.check("U2", f"the new program reports {a.expect_version}", new["version"] == a.expect_version, new["version"])
        b = new["build"]
        T.check("U3", "build record: clean tree" + ("" if a.rehearsal else " and the expected commit"),
                b["clean"] is True and (a.rehearsal or b["commit"] == a.build_commit) and b["version"] == new["version"], {k: b[k] for k in ("version", "commit", "clean")})
        T.check("U4", "settings kept: every value reads as before", new["answers"][0].get("values") == old["answers"][0].get("values"), new["answers"][0])
        T.check("U5", "projects open with the same data, results and artifacts; files unchanged", new["answers"][1:] == old["answers"][1:],
                [n for n, x, y in zip(projects, new["answers"][1:], old["answers"][1:]) if x != y])
        r = T.window(app, profile, next(iter(projects.values())), during=not_renamed)
        T.check("U6", "the window starts with an older project and the kept profile; R runs", r["alive"] and len(r["processes"]) > 1 and not r["errors"], r)
        T.check("U7", "program ended hard: no process of the program or R left after 20 s", not r["left"], r["left"])
        T.check("U8", "the program folder cannot be renamed while the program runs", str(r["during"]).startswith("refused"), r["during"])

        # ---- a project in the new format; return to the previous version ----
        base = work / "Documents" / "new_format.sxp"
        source = projects["f140_beta3_validation.sxp"]
        if a.new_format_project:
            shutil.copy2(a.new_format_project, base)
            backup = None
        else:
            shutil.copy2(source, base)
            made = T.probe(app, profile, [["add_synthesis", str(base), str(STUDIES)]], "new_format")["answers"][0]
            backup = Path(made["backup"]) if made.get("backup") else None
            T.check("R1", "first save in the new format keeps a backup equal to the older file", made.get("backup_sha256") == file_sha(source), made)
        fmt_before = file_sha(base)
        extra = [["describe", str(base)]] + ([["describe", str(backup)]] if backup else [])
        back = T.probe(prev, profile, [["settings"], *opens, *extra], "returned")
        ans, n = back["answers"], len(opens)
        T.check("R2", "return: the previous version opens the older projects as before", ans[1:n + 1] == old["answers"][1:], "")
        T.check("R3", "return: settings usable, every value as before", SETTINGS.items() <= ans[0].get("values", {}).items(), ans[0])
        T.check("R4", "the previous version refuses the new format by name and leaves the file unchanged",
                ans[n + 1].get("opened") is False and "newer" in ans[n + 1].get("message", "") and file_sha(base) == fmt_before, ans[n + 1])
        if backup:
            T.check("R5", "the backup from before the first new save opens in the previous version", ans[n + 2].get("opened") is True, ans[n + 2])
        r = T.run(prev, work / "return_profile", ["--selftest", "--full"], "selftest_returned", 900)
        T.check("R6", "return: full self-test of the previous version", ended_well(r), short(r))
        again = T.probe(app, profile, extra[:1], "again")["answers"][0]
        T.check("R7", "upgrade again: the new-format project opens unchanged", again.get("opened") is True and again["unchanged"] and
                (a.rehearsal or (again["format"], again["syntheses"]) == (6, 1)) and file_sha(base) == fmt_before, again)

        # ---- folder with spaces and letters outside ASCII ----
        T.check("P1", "the program changed nothing in its own folder", not (d := differences(have, tree(app))), d[:10])
        moved = work / MOVED / "StatExplore"
        moved.parent.mkdir()
        app.rename(moved)
        r = T.run(moved, work / "moved_profile", ["--selftest", "--full"], "selftest_moved", 900)
        T.check("P2", "full self-test from a folder with spaces and non-English letters", ended_well(r), short(r))
        moved.rename(app)

        # ---- uninstall: delete the program folder ----
        keep = tree(work / "Documents"), tree(profile)
        shutil.rmtree(app)
        T.check("X1", "uninstall: program folder gone, no process left", not app.exists() and not W.processes(app), "")
        after = tree(work / "Documents")
        T.check("X2", "uninstall: projects, backups and settings unchanged", (after, tree(profile)) == keep and
                {k: after.get(k) for k in user_before} == user_before, differences(user_before, after)[:5])
        T.check("X3", "the previous version is unchanged by all runs", not (d := differences(prev_before, tree(prev))), d[:5])
        T.check("X4", "the user's own StatExplore settings and data folder are unchanged", owner_state() == owner, "")
    except Exception as e:  # noqa: BLE001 - an interrupted trial is a failed trial, with its report
        T.check("ERR", "the trial ran to its end", False, f"{type(e).__name__}: {e}")
    finally:
        if installed and app.exists():
            print(f"program copy kept for inspection: {app}")
    bad = [r["id"] for r in T.rows if r["status"] != "PASS"]
    verdict = "FAIL" if bad else "REHEARSAL OK (no evidence for a release)" if a.rehearsal else "PASS (portable, isolated folders)"
    rep = {"schema": "sx-platform-trial/1", "verdict": verdict, "failed": bad, "rehearsal": a.rehearsal, "finished": dt.datetime.now().isoformat(timespec="seconds"),
           "windows": sys.getwindowsversion()[:3], "candidate_exe_sha256": have.get("StatExplore.exe") if installed else None, "candidate_files": len(have) if installed else 0,
           "build_commit": a.build_commit, "previous_exe_sha256": a.previous_exe_sha256, "seconds": round(time.monotonic() - T.t0), "checks": T.rows, "not_covered": NOT_COVERED}
    (work / "trial_report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{verdict}: {len(T.rows) - len(bad)} of {len(T.rows)} checks passed in {rep['seconds']} s; report {work / 'trial_report.json'}")
    for k, v in NOT_COVERED.items():
        print(f"not covered: {k}: {v}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
