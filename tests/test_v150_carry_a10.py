"""v1.5.0 carry-forward A10 (F140-QUAL-04): the acceptance kit operates NATIVE Windows file dialogs from outside the
process (acceptance.native_dialogs), never in-process; an offscreen run is never reported as a native-dialog pass.

Red evidence on the real display (the v1.4.0 source, kit case B3): the process ended with 0xC0000005 (exit
-1073741819) at the first bundle-folder dialog (E:\\sx_v150_work\\carry\\a10\\kitreal_red_b3.txt); v1.4.0's own real-display
runs: 3 of 3 crashed in COMDLG32. Green on the real display: kit cases B3 / B2 and the N1 native checks (see
docs/v1.5.0/WS_CARRY_NOTES.md). The tests below run offscreen (the in-process widget route must be unchanged, the native
suite must be BLOCKED) plus one opt-in real-display test (SX_REAL_DISPLAY=1: native dialogs pop up for a few seconds).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402


def test_A10_offscreen_widget_dialog_route_is_unchanged_and_recorded(qtbot, tmp_path):
    """Offscreen Qt shows its own widget dialog: the kit's helpers accept it in-process exactly as before (directory,
    empty selection / file name, accept) and record the route as NOT native."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

    from statexplore.acceptance import cases_b2, cases_b3
    from statexplore.acceptance import native_dialogs as ND

    ND.ROUTES.clear()
    w = QWidget()
    qtbot.addWidget(w)
    dest = tmp_path / "chosen folder"

    def later(fn):
        def tick():
            m = QApplication.activeModalWidget()
            if isinstance(m, QFileDialog):
                assert not ND.native_active(m)
                fn()
            else:
                QTimer.singleShot(20, tick)
        QTimer.singleShot(50, tick)

    later(cases_b2._accept_folder(dest))
    got = QFileDialog.getExistingDirectory(w, "folder", str(tmp_path))
    assert Path(got) == dest and dest.is_dir()
    later(cases_b3._accept_name(tmp_path / "analysis.R"))
    got2, _ = QFileDialog.getSaveFileName(w, "save", str(tmp_path), "R (*.R)")
    assert Path(got2) == tmp_path / "analysis.R"
    assert [r["route"] for r in ND.ROUTES] == [ND.ROUTE_WIDGET, ND.ROUTE_WIDGET]
    assert "NOT a native-dialog test" in ND.routes_summary() and "0 native" in ND.routes_summary()
    assert ND.settle() == []


def test_A10_native_suite_offscreen_is_blocked_never_a_pass(qtbot, tmp_path, monkeypatch):
    """The N1 native-dialog checks on an offscreen platform: every check BLOCKED, overall not PASS (an offscreen run
    can never stand in for the native one)."""
    from statexplore.acceptance import native_suite as NS
    from statexplore.core import profile

    if os.environ.get(profile.PROFILE_ENV) is None:      # the suite sets an isolated profile: restored afterwards
        monkeypatch.delenv(profile.PROFILE_ENV, raising=False)
    else:
        monkeypatch.setenv(profile.PROFILE_ENV, os.environ[profile.PROFILE_ENV])

    v = NS.run(tmp_path)
    assert v["overall"] == "FAIL" and v["blocked"] == len(NS.NATIVE_CHECKS) == 9 and v["pass"] == 0
    res = json.loads(next(tmp_path.glob("native_dialogs_results_*.json")).read_text(encoding="utf-8"))
    assert {r["status"] for r in res["results"]} == {"BLOCKED"}
    assert all("offscreen" in r["evidence"] for r in res["results"])


@pytest.mark.skipif(sys.platform != "win32", reason="the UI Automation driver is a Windows PowerShell script")
def test_A10_driver_script_parses_and_refuses_unknown_interactions(tmp_path):
    """The shipped PowerShell driver parses without errors (PowerShell's own parser); a request outside
    accept / cancel x folder / open / save is refused before anything is started; a driver that finds no dialog fails
    closed (no window of the process within its time limit)."""
    from statexplore.acceptance import native_dialogs as ND

    ps1 = tmp_path / "d.ps1"
    ps1.write_text(ND.DRIVER_PS1, encoding="utf-8")
    cmd = ("$e = $null; [void][System.Management.Automation.Language.Parser]::ParseFile('" + str(ps1) +
           "', [ref]$null, [ref]$e); $e.Count")
    out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd], capture_output=True,
                         text=True, timeout=120)
    assert out.stdout.strip() == "0", (out.stdout, out.stderr)
    for bad in (("press", "folder"), ("accept", "printer")):
        with pytest.raises(ValueError):
            ND.Driver(*bad, workdir=tmp_path)
    d = ND.Driver("cancel", "open", timeout=2, workdir=tmp_path)    # this test process shows no dialog
    r = d.wait(60)
    assert r["ok"] is False and r["events"] and r["events"][-1]["step"] == "find", r


@pytest.mark.skipif(os.environ.get("SX_REAL_DISPLAY") != "1",
                    reason="opt-in real-display test (SX_REAL_DISPLAY=1): shows native dialogs for a few seconds")
def test_A10_real_display_native_dialogs_accept_and_cancel(tmp_path):
    """REAL display: Qt's static dialogs show the native Windows dialogs; folder / open / save accepted with the
    requested path and folder / open cancelled (empty result), each operated from a separate UI Automation process; the
    process stays alive (no COMDLG32 crash)."""
    code = r'''
import json, os, sys, threading
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "windows"
threading.Timer(120, lambda: os._exit(9)).start()
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget
from statexplore.acceptance import native_dialogs as N
out = Path(sys.argv[1]); app = QApplication([]); N.set_workdir(out)
w = QWidget(); w.show()
(out / "pick").mkdir(); (out / "in.csv").write_text("a\n1\n")
def later(fn):
    def tick():
        d = QApplication.activeModalWidget()
        if isinstance(d, QFileDialog):
            res.setdefault("native", []).append(N.native_active(d)); fn(d)
        else:
            QTimer.singleShot(100, tick)
    QTimer.singleShot(300, tick)
res = {"platform": app.platformName()}
later(lambda d: N.accept(d, kind="folder", folder=out / "pick")); res["folder"] = QFileDialog.getExistingDirectory(w, "f", str(out)); res["d1"] = N.settle()
later(lambda d: N.cancel(d, kind="folder")); res["folder_cancel"] = QFileDialog.getExistingDirectory(w, "f", str(out)); res["d2"] = N.settle()
later(lambda d: N.accept(d, kind="open", folder=out, name="in.csv")); res["open"] = QFileDialog.getOpenFileName(w, "o", str(out))[0]; res["d3"] = N.settle()
later(lambda d: N.cancel(d, kind="open")); res["open_cancel"] = QFileDialog.getOpenFileName(w, "o", str(out))[0]; res["d4"] = N.settle()
later(lambda d: N.accept(d, kind="save", folder=out, name="new name.sxp")); res["save"] = QFileDialog.getSaveFileName(w, "s", str(out))[0]; res["d5"] = N.settle()
from PySide6.QtWidgets import QDialog
code = QDialog(w)   # a dialog opened from ANOTHER modal dialog (the code window's bundle Save): owned by that dialog
def inner():
    res["nested"] = QFileDialog.getExistingDirectory(code, "n", str(out)); res["d6"] = N.settle(); code.accept()
QTimer.singleShot(200, inner); later(lambda d: N.accept(d, kind="folder", folder=out / "pick")); code.exec()
# a PRESET file name (the code window's getSaveFileName(..., "analysis.R")) is replaced by the typed path
later(lambda d: N.accept(d, kind="save", folder=out / "pick", name="analysis.R")); res["preset"] = QFileDialog.getSaveFileName(w, "s", "analysis.R", "R script (*.R)")[0]; res["d7"] = N.settle()
# an existing file: Save raises the task dialog "Confirm Save As" (Yes / No); cancel answers No, then cancels the dialog
def confirm(d):
    res["a8"] = N.Driver("accept", "save", str(out / "pick" / "analysis.R"), timeout=5, workdir=out)
    QTimer.singleShot(2500, lambda: N.DRIVERS.append(N.Driver("cancel", "save", workdir=out)))
    QTimer.singleShot(8000, lambda: N.DRIVERS.append(N.Driver("cancel", "save", workdir=out)))
(out / "pick" / "analysis.R").write_text("x"); later(confirm); res["confirm"] = QFileDialog.getSaveFileName(w, "s", str(out / "pick"), "R script (*.R)")[0]
import time; time.sleep(3); res["d8"] = N.settle()
print(json.dumps(res, default=str), flush=True); os._exit(0)
'''
    env = dict(os.environ, QT_QPA_PLATFORM="windows")
    p = subprocess.run([sys.executable, "-c", code, str(tmp_path)], capture_output=True, text=True, timeout=180,
                       env=env)
    assert p.returncode == 0, (p.returncode, p.stderr[-2000:])
    res = json.loads(p.stdout.strip().splitlines()[-1])
    assert res["platform"] == "windows" and res["native"] == [True] * 8
    assert Path(res["folder"]) == tmp_path / "pick" and res["folder_cancel"] == ""
    assert Path(res["open"]) == tmp_path / "in.csv" and res["open_cancel"] == ""
    assert Path(res["save"]) == tmp_path / "new name.sxp" and Path(res["nested"]) == tmp_path / "pick"
    assert all(r["ok"] for k in ("d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8") for r in res[k])
    assert Path(res["preset"]) == tmp_path / "pick" / "analysis.R" and res["confirm"] == ""
    assert [r["events"][0]["title"] for r in res["d8"]] == ["Confirm Save As", "s"]
