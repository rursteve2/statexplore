"""Processes and their external connections, by the folder of the executable (standard library, read only)."""
from __future__ import annotations

import ctypes
import os
import subprocess
import threading
import time
from ctypes import wintypes
from pathlib import Path

LOOPBACK = ("127.", "0.0.0.0", "[::1]", "[::]", "*")


def processes(folder: Path) -> dict[int, str]:
    """pid -> executable path of every process whose program file lies below `folder`."""
    k32, psapi = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("psapi")
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    pids, got = (wintypes.DWORD * 8192)(), wintypes.DWORD()
    psapi.EnumProcesses(ctypes.byref(pids), ctypes.sizeof(pids), ctypes.byref(got))
    root, out = str(Path(folder).resolve()).lower().rstrip("\\") + "\\", {}
    for pid in pids[:got.value // 4]:
        h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) and buf.value.lower().startswith(root):
                out[pid] = buf.value
            k32.CloseHandle(h)
    return out


def contain(max_seconds: float) -> None:
    """Everything this process starts from now on ends with it, however it ends: a finished run, Ctrl+C, a kill from outside, or
    `max_seconds`, after which it ends itself with exit code 124. (A `timeout` in WSL ends only its own Linux side, never the Windows
    program.) A Windows job object with KILL_ON_JOB_CLOSE; its handle stays open until the process is gone."""
    class Basic(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", wintypes.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                    ("e", wintypes.DWORD), ("f", ctypes.c_size_t), ("g", wintypes.DWORD), ("h", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = k.GetCurrentProcess.restype = wintypes.HANDLE
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job, info = k.CreateJobObjectW(None, None), Extended()
    info.basic.flags = 0x2000
    if not job or not k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) or not k.AssignProcessToJobObject(job, k.GetCurrentProcess()):
        raise ctypes.WinError(ctypes.get_last_error())

    def give_up():
        print(f"STOPPED: not finished after {max_seconds / 60:.0f} minutes; every started program is ended", flush=True)
        os._exit(124)
    t = threading.Timer(max_seconds, give_up)
    t.daemon = True
    t.start()


def free_commit_mb() -> int:
    """Memory that Windows can still promise to programs. Starts fail without a clear reason when it runs out."""
    class Status(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [(n, ctypes.c_ulonglong) for n in (
            "phys", "phys_free", "commit", "commit_free", "virtual", "virtual_free", "extended")]
    s = Status()
    s.length = ctypes.sizeof(s)
    ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(s))
    return s.commit_free >> 20


def external(pids: set[int], netstat: str | None = None) -> list[str]:
    """Lines of `netstat -ano` of these processes whose remote address is not this computer."""
    if netstat is None:
        netstat = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, errors="replace").stdout
    out = []
    for ln in netstat.splitlines():
        f = ln.split()
        if len(f) >= 4 and f[0] in ("TCP", "UDP") and f[-1].isdigit() and int(f[-1]) in pids and not f[2].startswith(LOOPBACK):
            out.append(" ".join(f))
    return out


def crash_text(pids: set[int]) -> str:
    """The text of the packaged program's "Unhandled exception" message, which would otherwise wait for a click. Windows are only read."""
    u, found = ctypes.WinDLL("user32"), []
    proto = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    u.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p, wintypes.UINT, wintypes.UINT, ctypes.c_void_p]

    def text(h) -> str:
        b, r = ctypes.create_unicode_buffer(8000), ctypes.c_size_t()
        u.SendMessageTimeoutW(h, 0x000D, 8000, ctypes.cast(b, ctypes.c_void_p), 2, 2000, ctypes.byref(r))     # WM_GETTEXT
        return b.value

    def child(h, _l):
        found.append(text(h))
        return True

    def top(h, _l):
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value in pids and text(h).startswith("Unhandled exception"):
            u.EnumChildWindows(h, child_cb, 0)
            found.append("(end)")
        return True
    child_cb = proto(child)
    u.EnumWindows(proto(top), 0)
    return "\n".join(x for x in found if x.strip())


class Monitor:
    """Samples processes and connections of one program folder about once per second. A sample, not a proof."""

    def __init__(self, folder: Path):
        self.folder, self.samples, self.with_processes, self.hits, self.names, self.crash = folder, 0, 0, [], set(), ""
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.is_set():
            p = processes(self.folder)
            self.samples += 1
            if p:
                self.with_processes += 1
                self.names |= {Path(x).name for x in p.values()}
                self.hits += external(set(p))
                self.crash = self.crash or crash_text(set(p))
            self._stop.wait(1.0)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join(15)


def wait_gone(folder: Path, seconds: float = 20) -> dict[int, str]:
    """The processes that are still there after `seconds` (empty = all gone)."""
    end = time.monotonic() + seconds
    while (left := processes(folder)) and time.monotonic() < end:
        time.sleep(0.5)
    return left
