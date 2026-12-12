"""Native file-dialog acceptance checks on a REAL Windows display (v1.5, A10 / F140-QUAL-04).

Separate from the frozen kit contract (SX-ACC-1.4.0-1, 345 checks): run with
    StatExplore.exe --acceptance --native-dialogs --out <folder>          (Run_Acceptance.ps1 -NativeDialogs)
on a real Windows display (QT_QPA_PLATFORM unset / "windows"). A real MainWindow performs the ordinary user routes that
open the NATIVE Windows file dialogs - Import dataset (open), Save project as (save), Open project (open), Reports >
Export to folder (folder picker) - each also cancelled. Every native dialog is operated from a separate process
(acceptance.native_dialogs: UI Automation finds the dialog, its own name box and Open / Save / Select Folder / Cancel
button get the input); Qt's own message boxes and the CSV options dialog (Qt widgets, not native) are answered
in-process as in the kit. On an offscreen / minimal platform there is no native dialog: every check is BLOCKED (never a
PASS), so an offscreen run can never stand in for this one. A native-dialog crash ends the process: no results file and
a non-zero exit code (the launcher reports it).

The proposed contract ids (for the integrator's next kit contract) are NATIVE_CHECKS.
"""
from __future__ import annotations

import json
import os
import random
import sys
import time
import traceback
from pathlib import Path
from typing import Any

NATIVE_CHECKS = [
    ("N1.native.platform", "the run uses the real Windows display: file dialogs are the native Windows dialogs"),
    ("N1.native.import_cancel", "Import dataset: the native open dialog cancelled - nothing imported"),
    ("N1.native.import_open", "Import dataset: a CSV chosen in the native open dialog is imported (rows, variables)"),
    ("N1.native.save_as", "Save project as: the native save dialog writes the project file; it reopens equal"),
    ("N1.native.open_cancel", "Open project: the native open dialog cancelled - the open project is kept"),
    ("N1.native.open_project", "Open project: a project chosen in the native open dialog is opened (its rows)"),
    ("N1.native.export_cancel", "Reports > Export to folder: the native folder dialog cancelled - nothing written"),
    ("N1.native.export_folder", "Reports > Export to folder: the folder chosen in the native dialog receives the files"),
    ("N1.native.drivers", "every native dialog was operated from a separate UI Automation process and closed by its own "
                          "button (no in-process accept, no COMDLG32 crash: the process is alive)"),
]


def _csv(path: Path, n: int, seed: str) -> Path:
    r = random.Random(seed)
    lines = ["id,x,y,g"] + [f"{i},{r.gauss(0, 1):.4f},{r.gauss(5, 2):.4f},{r.choice('abc')}" for i in range(1, n + 1)]
    path.write_bytes(("\n".join(lines) + "\n").encode("ascii"))
    return path


def run(out: Path) -> dict[str, Any]:
    """Run the native-dialog checks; writes native_dialogs_results.json and native_dialogs_summary.md into `out`."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    work = out / f"native_dialogs_{stamp}"
    work.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []

    def check(cid: str, expected: Any, actual: Any, ok: bool | None = None, evidence: str = "") -> None:
        name = dict(NATIVE_CHECKS)[cid]
        passed = (expected == actual) if ok is None else bool(ok)
        rows.append({"check_id": cid, "check": name, "expected": expected, "actual": actual,
                     "status": "PASS" if passed else "FAIL", "evidence": evidence})

    from ..core import profile

    profile.set_profile_dir(work / "profile")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton

    from . import native_dialogs as ND
    from .cases_b2 import _box_open, _click, _modal, _Script

    app = QApplication.instance() or QApplication(sys.argv[:1])
    ND.ROUTES.clear()
    ND.set_workdir(work)
    platform = app.platformName()
    env = {"platform": platform, "python": sys.version.split()[0], "frozen": bool(getattr(sys, "frozen", False)),
           "pid": os.getpid()}
    if sys.platform != "win32" or platform in ("offscreen", "minimal", ""):
        for cid, _name in NATIVE_CHECKS:
            rows.append({"check_id": cid, "check": dict(NATIVE_CHECKS)[cid], "expected": "native Windows dialog",
                         "actual": f"platform {platform!r}", "status": "BLOCKED",
                         "evidence": "no native dialog exists on this platform: an offscreen run is not a native test"})
        return _finish(out, work, stamp, env, rows)

    from ..core.project import Project
    from ..gui.main_window import SECTIONS, CsvOptionsDialog, MainWindow
    from ..gui.state import AppState

    def script(steps, trigger) -> list[str]:
        s = _Script(steps, timeout=90).start()
        try:
            trigger()
        finally:
            errs = s.done()
        return errs

    def file_dialog():
        return _modal(QFileDialog) is not None

    def wait(cond, secs: float = 60) -> bool:
        end = time.monotonic() + secs
        while not cond() and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.02)
        return bool(cond())

    data = _csv(work / "native import data.csv", 37, "a10-native-import")
    other = _csv(work / "other.csv", 23, "a10-native-open")
    proj2 = work / "second project.sxp"
    from ..core.importers import import_file

    Project(import_file(other)).save(proj2)
    w = MainWindow(AppState())
    w.resize(1200, 800)
    w.show()
    QTest.qWaitForWindowExposed(w, 5000)
    try:
        st = w.state
        n_routes = len(ND.ROUTES)
        native_first = []

        def accept_native(kind, folder, name=None):
            def act():
                dlg = _modal(QFileDialog)
                native_first.append(ND.native_active(dlg))
                ND.accept(dlg, kind=kind, folder=folder, name=name)
            return act

        def cancel_native(kind):
            def act():
                dlg = _modal(QFileDialog)
                native_first.append(ND.native_active(dlg))
                ND.cancel(dlg, kind)
            return act

        check("N1.native.platform", "windows", platform)
        # 1. Import dataset, cancelled
        errs = script([(file_dialog, cancel_native("open"), "import dialog cancelled")], w.import_dialog)
        check("N1.native.import_cancel", (True, [], None), (native_first[-1:] == [True], errs, st.project),
              evidence=json.dumps(ND.ROUTES[n_routes:], default=str))
        # 2. Import dataset, a CSV chosen
        n_routes = len(ND.ROUTES)
        errs = script([(file_dialog, accept_native("open", data.parent, data.name), "import file chosen"),
                       (lambda: _modal(CsvOptionsDialog) is not None, lambda: _modal(CsvOptionsDialog).accept(),
                        "CSV options accepted")], w.import_dialog)
        wait(lambda: st.project is not None)
        ds = st.project.dataset if st.project else None
        check("N1.native.import_open", (True, [], 37, ["id", "x", "y", "g"]),
              (native_first[-1:] == [True], errs, ds.n_rows if ds else None,
               [v.name for v in ds.variables.values()] if ds else None),
              evidence=json.dumps(ND.ROUTES[n_routes:], default=str))
        # 3. Save project as
        target = work / "saved via native dialog.sxp"
        n_routes = len(ND.ROUTES)
        errs = script([(file_dialog, accept_native("save", target.parent, target.name), "project file named")],
                      w.save_project_as)
        reopened = Project.open(target) if target.is_file() else None
        check("N1.native.save_as", (True, [], True, False, 37),
              (native_first[-1:] == [True], errs, target.is_file(), st.dirty,
               reopened.dataset.n_rows if reopened else None), evidence=json.dumps(ND.ROUTES[n_routes:], default=str))
        # 4. Open project, cancelled: the open project is kept
        before = st.project
        n_routes = len(ND.ROUTES)
        errs = script([(file_dialog, cancel_native("open"), "open dialog cancelled")], w.open_dialog)
        check("N1.native.open_cancel", (True, [], True), (native_first[-1:] == [True], errs, st.project is before),
              evidence=json.dumps(ND.ROUTES[n_routes:], default=str))
        # 5. Open project, a file chosen
        n_routes = len(ND.ROUTES)
        errs = script([(file_dialog, accept_native("open", proj2.parent, proj2.name), "project chosen")], w.open_dialog)
        p = st.project
        check("N1.native.open_project", (True, [], True, 23),
              (native_first[-1:] == [True], errs, p is not before and p is not None and Path(p.path) == proj2,
               p.dataset.n_rows if p else None), evidence=json.dumps(ND.ROUTES[n_routes:], default=str))
        # 6. / 7. Reports > Export to folder: cancelled, then a folder chosen
        w.sidebar.setCurrentRow(SECTIONS.index("Reports"))
        app.processEvents()
        page = w.pages["Reports"]
        go = next(b for b in page.findChildren(QPushButton) if b.text().startswith("Export to folder"))
        dest = work / "export destination"
        dest.mkdir()
        n_routes = len(ND.ROUTES)
        errs = script([(file_dialog, cancel_native("folder"), "export folder cancelled")], go.click)
        check("N1.native.export_cancel", (True, [], [], ""),
              (native_first[-1:] == [True], errs, sorted(x.name for x in dest.rglob("*")), page.log.toPlainText()),
              evidence=json.dumps(ND.ROUTES[n_routes:], default=str))
        n_routes = len(ND.ROUTES)
        errs = script([(file_dialog, accept_native("folder", dest), "export folder chosen"),
                       (_box_open("Wrote"), _click(QMessageBox.Ok), "export message")], go.click)
        written = sorted(x.relative_to(dest).as_posix() for x in dest.rglob("*") if x.is_file())
        last = getattr(page, "last_export", None)
        check("N1.native.export_folder", (True, [], True, True),
              (native_first[-1:] == [True], errs, len(written) > 0,
               last is not None and Path(last).resolve().is_relative_to(dest.resolve())),
              evidence=json.dumps({"files": written, "routes": ND.ROUTES[n_routes:]}, default=str))
        nat = [r for r in ND.ROUTES if r["route"] == ND.ROUTE_NATIVE]
        check("N1.native.drivers", (7, 7, 0, True),
              (len(nat), sum(bool((r.get("result") or {}).get("ok")) for r in nat),
               sum(r["route"] == ND.ROUTE_WIDGET for r in ND.ROUTES), all(native_first)),
              evidence=json.dumps(ND.ROUTES, default=str))
    except Exception as e:  # noqa: BLE001 - a crash of a step is a FAIL with its traceback, never a pass
        rows.append({"check_id": "N1.native.crash", "check": "the native-dialog run completed",
                     "expected": "no error", "actual": f"{type(e).__name__}: {e}", "status": "FAIL",
                     "evidence": traceback.format_exc()})
    finally:
        w.state.dirty = False
        w.close()
        w.state.cleanup()
        app.processEvents()
    return _finish(out, work, stamp, env, rows)


def _finish(out: Path, work: Path, stamp: str, env: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    from . import native_dialogs as ND

    declared = [c for c, _n in NATIVE_CHECKS]
    got = [r["check_id"] for r in rows]
    missing = [c for c in declared if c not in got]
    ok = not missing and all(r["status"] == "PASS" for r in rows)
    verdict = {"overall": "PASS" if ok else "FAIL", "declared": len(declared), "missing": missing,
               "pass": sum(r["status"] == "PASS" for r in rows), "fail": sum(r["status"] == "FAIL" for r in rows),
               "blocked": sum(r["status"] == "BLOCKED" for r in rows)}
    doc = {"suite": "native file dialogs (A10 / F140-QUAL-04; proposed N1 checks)", "environment": env,
           "verdict": verdict, "results": rows, "routes": ND.ROUTES, "routes_summary": ND.routes_summary()}
    (out / f"native_dialogs_results_{stamp}.json").write_text(json.dumps(doc, indent=1, default=str), encoding="utf-8")
    lines = [f"# Native file-dialog checks {stamp}", "",
             f"Platform: {env.get('platform')} (automated on the real display by a separate UI Automation process; not "
             "a person's session)", "", f"**Overall: {verdict['overall']}** - {verdict['pass']} PASS, {verdict['fail']} "
             f"FAIL, {verdict['blocked']} BLOCKED of {verdict['declared']} declared", "", ND.routes_summary(), ""]
    lines += [f"- {r['status']} [{r['check_id']}] {r['check']}: expected {r['expected']}, actual {r['actual']}"
              for r in rows]
    if missing:
        lines += ["", f"Missing checks: {missing}"]
    (out / f"native_dialogs_summary_{stamp}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    return verdict


def main(argv: list[str]) -> int:
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv and argv.index("--out") + 1 < len(argv) else \
        Path.home() / "Documents" / "StatExplore_Acceptance"
    return 0 if run(out)["overall"] == "PASS" else 1
