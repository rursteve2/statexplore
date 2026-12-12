"""Native Windows file dialogs in the acceptance kit (v1.5, A10 / F140-QUAL-04).

On a real Windows display Qt's static file dialogs (QFileDialog.getOpenFileName / getSaveFileName /
getExistingDirectory) show the NATIVE common item dialog (COMDLG32 IFileDialog), with a hidden QFileDialog as its Qt
handle. The v1.4 kit accepted every file dialog from INSIDE the process (`dlg.setDirectory(...); dlg.accept()` from a
timer running in the dialog's own modal loop). With Qt's widget dialog (offscreen) that is fine; with the native dialog
it tore the native dialog down under its own message loop: 0xC0000005 in COMDLG32.dll (3 of 3 real-display runs).

This module drives a native dialog the way a person does, from OUTSIDE the process: a separate PowerShell process (part
of Windows; no Python dependency is added) finds the dialog window (class #32770) among the application's top-level
windows - whichever window owns it, so a dialog opened from another modal dialog (the code window's Save) is found too -
types the path into its file-name / folder box (WM_CHAR to that box only, read back and verified) and presses its own Open / Save /
Select Folder or Cancel button (BM_CLICK).
No keystroke is sent to the desktop: nothing can reach another program, and the dialog's own code path (the one a user
triggers) returns the chosen path to the application.

Every interaction is recorded in ROUTES with the route actually used, so an offscreen run (Qt's widget dialog, accepted
in-process) is never reported as a native-dialog pass.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROUTE_NATIVE = "native-uia"            # the native Windows dialog, driven from a separate process (UI Automation)
ROUTE_WIDGET = "qt-widget-in-process"  # Qt's own widget dialog (offscreen / DontUseNativeDialog), accepted in-process
ROUTES: list[dict[str, Any]] = []      # every dialog interaction of this process (evidence)

# The UI Automation driver. Arguments: -ProcId <pid of the application> -Action accept|cancel -Kind folder|open|save
# -Path <text for the name / folder box> -Log <jsonl> [-TimeoutSec n]. Writes one JSON object per line; exit 0 = done.
DRIVER_PS1 = r"""
param([int]$ProcId, [string]$Action, [string]$Kind, [string]$Path = "", [string]$Log, [int]$TimeoutSec = 30)
$ErrorActionPreference = "Stop"
Add-Type @"
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public class SxW32 {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr p, EnumProc f, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder b, int n);
  [DllImport("user32.dll")] public static extern int GetDlgCtrlID(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetParent(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindowEnabled(IntPtr h);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, string l);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, StringBuilder l);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  // type `s` into the Edit `h` as a person does (select all, then one WM_CHAR per character, to that window only): the
  // dialog sees its own edit notifications, so a preset name (getSaveFileName's "analysis.R") is really replaced -
  // a bare WM_SETTEXT changes the text without the dialog noticing, and the dialog then returns its preset name
  public static void Type(IntPtr h, string s) {
    SendMessage(h, 0x00B1, IntPtr.Zero, (IntPtr)(-1));   // EM_SETSEL: all
    SendMessage(h, 0x0303, IntPtr.Zero, IntPtr.Zero);    // WM_CLEAR
    foreach (char c in s) SendMessage(h, 0x0102, (IntPtr)c, (IntPtr)1);   // WM_CHAR
  }
  public static string Cls(IntPtr h) { var b = new StringBuilder(256); GetClassName(h, b, 256); return b.ToString(); }
  public static string Text(IntPtr h) { var b = new StringBuilder(4096); SendMessage(h, 0x000D, (IntPtr)4096, b); return b.ToString(); }
  public static List<IntPtr> Children(IntPtr p) { var r = new List<IntPtr>(); EnumChildWindows(p, (h, l) => { r.Add(h); return true; }, IntPtr.Zero); return r; }
  // the visible, enabled Edit of the box with control id `id` (the Edit itself, or inside a ComboBox(Ex) with that id)
  public static IntPtr Box(IntPtr dlg, int id) {
    foreach (var h in Children(dlg)) {
      if (Cls(h) != "Edit" || !IsWindowVisible(h) || !IsWindowEnabled(h)) continue;
      for (IntPtr a = h; a != IntPtr.Zero && a != dlg; a = GetParent(a)) if (GetDlgCtrlID(a) == id) return h;
    }
    return IntPtr.Zero;
  }
  public static IntPtr Button(IntPtr dlg, int id) {
    foreach (var h in Children(dlg)) if (Cls(h) == "Button" && GetDlgCtrlID(h) == id && IsWindowVisible(h)) return h;
    return IntPtr.Zero;
  }
  // every visible top-level dialog window (class #32770) of process `pid`, whichever window owns it: a dialog opened
  // from another modal dialog is owned by that dialog, and UI Automation nests it below its owner's owner
  public static IntPtr Dialog(uint pid) {
    IntPtr found = IntPtr.Zero;
    EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p);
      if (p == pid && IsWindowVisible(h) && Cls(h) == "#32770") { found = h; return false; } return true; }, IntPtr.Zero);
    return found;
  }
  public static string Dump(IntPtr dlg) {
    var sb = new StringBuilder();
    foreach (var h in Children(dlg)) if (IsWindowVisible(h)) sb.Append(Cls(h) + "#" + GetDlgCtrlID(h) + "; ");
    return sb.ToString();
  }
}
"@
function Cond($p, $v) { New-Object System.Windows.Automation.PropertyCondition($p, $v) }
function Out($o) { ($o | ConvertTo-Json -Compress -Depth 4) | Out-File -Append -Encoding utf8 -FilePath $Log }
function Fail($step, $msg) { Out @{ ok = $false; step = $step; error = $msg; action = $Action; kind = $Kind }; exit 2 }
# The application's dialog window (class #32770, this process only) is found among the top-level windows (Win32
# EnumWindows: any owner, any depth of modal nesting); the text and the button press go to the dialog's own Win32
# controls (WM_SETTEXT to its name / folder box, BM_CLICK posted to its Open / Save / Select Folder / Cancel button): the
# messages the dialog gets from typing and clicking, without any desktop keystroke.
function FindDialog() { return [SxW32]::Dialog([uint32]$ProcId) }
try {
  $end = (Get-Date).AddSeconds($TimeoutSec); $dlg = [IntPtr]::Zero
  while ($dlg -eq [IntPtr]::Zero -and (Get-Date) -lt $end) { $dlg = FindDialog; if ($dlg -eq [IntPtr]::Zero) { Start-Sleep -Milliseconds 150 } }
  if ($dlg -eq [IntPtr]::Zero) { Fail "find" "no native dialog (window class #32770) of process $ProcId within $TimeoutSec s" }
  $title = [SxW32]::Text($dlg)
  Out @{ ok = $true; step = "found"; title = $title; hwnd = [int64]$dlg; controls = [SxW32]::Dump($dlg) }
  if ($Action -eq "cancel") {
    $btn = [SxW32]::Button($dlg, 2)
    if ($btn -ne [IntPtr]::Zero) {
      [SxW32]::PostMessage($btn, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
      Out @{ ok = $true; step = "pressed"; button = [SxW32]::Text($btn) }
    } else {   # a task dialog (e.g. "Confirm Save As": Yes / No, no Win32 Cancel button): its own No (TDM_CLICK_BUTTON)
      [SxW32]::PostMessage($dlg, 0x0466, [IntPtr]7, [IntPtr]::Zero) | Out-Null
      Out @{ ok = $true; step = "pressed"; button = "task dialog: No" }
    }
  } else {
    $box = [IntPtr]::Zero
    foreach ($id in @(1148, 1152, 1001)) { $box = [SxW32]::Box($dlg, $id); if ($box -ne [IntPtr]::Zero) { break } }
    if ($box -eq [IntPtr]::Zero) { Fail "edit" "no file-name / folder box (control id 1148 / 1152 / 1001)" }
    [SxW32]::Type($box, $Path)
    $got = [SxW32]::Text($box)
    if ($got -ne $Path) { Fail "edit" "the box holds '$got', not the requested text" }
    Out @{ ok = $true; step = "typed"; value = $got }
    $btn = [SxW32]::Button($dlg, 1)
    if ($btn -eq [IntPtr]::Zero) { Fail "accept" "no default (Open / Save / Select Folder) button (control id 1)" }
    [SxW32]::PostMessage($btn, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
    Out @{ ok = $true; step = "pressed"; button = [SxW32]::Text($btn) }
  }
  # done when the dialog window is gone; a folder picker may first navigate into a typed folder: press once more (only a
  # folder picker: a second Save on a file dialog that asked "Confirm Save As" would raise that question again)
  $pressed = Get-Date; $end = $pressed.AddSeconds($TimeoutSec); $again = $false
  while ((Get-Date) -lt $end) {
    if (-not [SxW32]::IsWindow($dlg)) { Out @{ ok = $true; step = "closed"; action = $Action; kind = $Kind; title = $title }; exit 0 }
    Start-Sleep -Milliseconds 300
    if ($Action -ne "cancel" -and $Kind -eq "folder" -and -not $again -and ((Get-Date) - $pressed).TotalSeconds -gt 2.5) {
      $again = $true; $b2 = [SxW32]::Button($dlg, 1)
      if ($b2 -ne [IntPtr]::Zero) { Out @{ ok = $true; step = "pressed-again"; button = [SxW32]::Text($b2) }; [SxW32]::PostMessage($b2, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null }
    }
  }
  Fail "close" "the dialog '$title' is still open after $TimeoutSec s (controls: $([SxW32]::Dump($dlg)))"
} catch { Fail "exception" ($_.Exception.Message) }
"""


def platform_name() -> str:
    from PySide6.QtGui import QGuiApplication

    return QGuiApplication.platformName() if QGuiApplication.instance() is not None else ""


def native_active(dlg) -> bool:
    """True when `dlg` (the QFileDialog in front) is shown as the NATIVE Windows dialog: Windows, a real display
    platform (not offscreen / minimal), and the dialog does not force Qt's own widget dialog."""
    from PySide6.QtWidgets import QFileDialog

    if sys.platform != "win32" or platform_name() in ("", "offscreen", "minimal"):
        return False
    try:
        return not dlg.testOption(QFileDialog.DontUseNativeDialog)
    except (AttributeError, RuntimeError):
        return False


class Driver:
    """One external UI Automation interaction with this process's native dialog (asynchronous: the dialog's modal loop
    must keep running while the driver works)."""

    def __init__(self, action: str, kind: str, path: str = "", timeout: int = 30, workdir: Path | None = None):
        if action not in ("accept", "cancel") or kind not in ("folder", "open", "save"):
            raise ValueError(f"unknown native dialog interaction {action!r} / {kind!r}")
        base = Path(workdir or tempfile.gettempdir()) / "sx_native_dialogs"
        base.mkdir(parents=True, exist_ok=True)
        self.script = base / "uia_dialog_driver.ps1"
        if not self.script.is_file() or self.script.read_text(encoding="utf-8") != DRIVER_PS1:
            self.script.write_text(DRIVER_PS1, encoding="utf-8")
        self.log = base / f"driver_{os.getpid()}_{time.monotonic_ns()}.jsonl"
        self.action, self.kind, self.path = action, kind, str(path)
        args = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                str(self.script), "-ProcId", str(os.getpid()), "-Action", action, "-Kind", kind, "-Path", self.path,
                "-Log", str(self.log), "-TimeoutSec", str(int(timeout))]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, creationflags=flags)
        self.record = {"route": ROUTE_NATIVE, "action": action, "kind": kind, "path": self.path, "result": None}
        ROUTES.append(self.record)

    def events(self) -> list[dict[str, Any]]:
        try:
            raw = self.log.read_text(encoding="utf-8-sig")
        except OSError:
            return []
        out = []
        for ln in raw.splitlines():
            ln = ln.strip().lstrip("﻿")
            if ln:
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    out.append({"ok": False, "step": "log", "error": ln[:200]})
        return out

    def finished(self) -> bool:
        return self.proc.poll() is not None

    def result(self) -> dict[str, Any]:
        """The driver's outcome once finished: {"ok": bool, "events": [...], "exit": code}."""
        ev = self.events()
        res = {"ok": self.proc.poll() == 0 and any(e.get("step") == "closed" for e in ev), "exit": self.proc.poll(),
               "events": ev}
        self.record["result"] = {"ok": res["ok"], "exit": res["exit"],
                                 "steps": [e.get("step") for e in ev], "title": next(
                                     (e.get("title") for e in ev if e.get("title")), None),
                                 "error": next((e.get("error") for e in ev if e.get("error")), None)}
        return res

    def wait(self, timeout: float = 40.0) -> dict[str, Any]:
        """Wait for the driver, processing Qt events (the dialog's caller returns meanwhile)."""
        from PySide6.QtWidgets import QApplication

        end = time.monotonic() + timeout
        while not self.finished() and time.monotonic() < end:
            if QApplication.instance() is not None:
                QApplication.processEvents()
            time.sleep(0.02)
        if not self.finished():
            self.proc.kill()
        return self.result()


DRIVERS: list[Driver] = []


def accept(dlg, *, kind: str, folder: Path | None = None, name: str | None = None) -> str:
    """Accept the QFileDialog `dlg` in front with `folder` (a directory) or `folder / name` (a file): through the
    native dialog from outside the process when it is native, else in-process on Qt's widget dialog. Returns the
    route used (also recorded in ROUTES)."""
    if native_active(dlg):
        target = str(folder) if name is None else str(Path(folder) / name) if folder is not None else name
        DRIVERS.append(Driver("accept", kind, target, workdir=_workdir()))
        return ROUTE_NATIVE
    from PySide6.QtWidgets import QLineEdit

    if folder is not None:
        dlg.setDirectory(str(folder))
    if name is None:
        dlg.selectFile("")
    else:
        edit = dlg.findChild(QLineEdit, "fileNameEdit") or dlg.findChild(QLineEdit)
        edit.setText(name)
    ROUTES.append({"route": ROUTE_WIDGET, "action": "accept", "kind": kind,
                   "path": str(folder if name is None else Path(folder or ".") / name), "result": {"ok": True}})
    dlg.accept()
    return ROUTE_WIDGET


def cancel(dlg, kind: str = "open") -> str:
    """Cancel (reject) the dialog in front: the native one from outside the process, Qt's widget one in-process."""
    if native_active(dlg):
        DRIVERS.append(Driver("cancel", kind, workdir=_workdir()))
        return ROUTE_NATIVE
    ROUTES.append({"route": ROUTE_WIDGET, "action": "cancel", "kind": kind, "path": "", "result": {"ok": True}})
    dlg.reject()
    return ROUTE_WIDGET


def settle(timeout: float = 40.0) -> list[dict[str, Any]]:
    """Wait for every started driver (outside any dialog's modal loop); the outcomes, in order."""
    out = [d.wait(timeout) for d in DRIVERS]
    DRIVERS.clear()
    return out


def routes_summary() -> str:
    """One evidence line: how the file dialogs of this run were operated (an offscreen run never claims native)."""
    nat = [r for r in ROUTES if r["route"] == ROUTE_NATIVE]
    wid = [r for r in ROUTES if r["route"] == ROUTE_WIDGET]
    bad = [r for r in nat if not (r.get("result") or {}).get("ok")]
    return (f"File dialogs: {len(nat)} native Windows dialog interaction(s) driven from a separate UI Automation "
            f"process ({len(nat) - len(bad)} completed, {len(bad)} not completed); {len(wid)} Qt widget dialog "
            "interaction(s) accepted in-process (offscreen: NOT a native-dialog test).")


_WORKDIR: list[Path] = []


def set_workdir(p: Path) -> None:
    _WORKDIR[:] = [Path(p)]


def _workdir() -> Path | None:
    return _WORKDIR[0] if _WORKDIR else None
