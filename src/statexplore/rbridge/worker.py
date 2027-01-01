"""Persistent R worker process with a JSON-lines protocol (see r/worker.R).

No shell is ever involved: Rscript is started with an argument list, and all
user-derived content travels inside JSON on stdin.
"""
from __future__ import annotations

import itertools
import json
import logging
import os
import queue
import secrets
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .locate import WORKER_SCRIPT, find_rscript, r_library, r_libs_env

log = logging.getLogger(__name__)
PREFIX = "@@SX@@ "
# EXT-A4-15: the largest protocol line accepted (characters). A legitimate result is far smaller (the 100,000-row
# acceptance fixtures stay below 100 MB); a longer line is a protocol failure, never buffered without bound.
MAX_MESSAGE_CHARS = 256 * 1024 * 1024


class REngineError(Exception):
    """R is unavailable, crashed, or timed out."""


class RTimeoutError(REngineError):
    """R did not answer within the time limit (the worker was stopped)."""


class RProtocolError(REngineError):
    """EXT-A4-15: the worker sent a malformed, partial, oversized or unexpected protocol message. The worker was
    stopped (it restarts on next use, as a new generation); no result of the failed request is delivered."""


class _Fault:
    """A protocol fault seen by a reader thread, queued in order with the responses."""

    def __init__(self, reason: str):
        self.reason = reason


def _message_problem(msg: Any) -> str:
    """Why a decoded response is not a valid protocol message ('' when it is)."""
    if not isinstance(msg, dict):
        return f"a response is a JSON {type(msg).__name__}, not an object"
    if not isinstance(msg.get("id"), str) or not msg["id"]:
        return "a response has no request id"
    if not isinstance(msg.get("ok"), bool):
        return f"response {msg['id']!r} has no ok flag"
    if msg["ok"]:
        if not isinstance(msg.get("warnings", []), (list, type(None))):
            return f"response {msg['id']!r}: warnings is not a list"
        if not isinstance(msg.get("versions", {}), (dict, type(None))):
            return f"response {msg['id']!r}: versions is not an object"
        el = msg.get("elapsed", 0)
        if el is not None and (isinstance(el, bool) or not isinstance(el, (int, float))):
            return f"response {msg['id']!r}: elapsed is not a number"
    elif not isinstance(msg.get("error", ""), (str, type(None))):
        return f"response {msg['id']!r}: error is not text"
    return ""


class RScriptError(Exception):
    """The R script raised an error (worker stays alive)."""

    def __init__(self, message: str, script: str = ""):
        super().__init__(message)
        self.script = script


# B3-MAN-01 (ATA-compatible design): every application request starts from the synchronized data-load baseline.
# The data load records which objects it created (`.sx_keep_read` after the read script, `.sx_keep` after the prepare
# script); before each per-request script the worker removes every other object of the persistent session environment
# and closes leftover graphics devices. The request itself then runs exactly as recorded (top level of `.sx_env`, no
# wrapper), so its objects stay readable AFTER it (read-only probes such as the accepted ATA adapter's capture), but the
# NEXT request can never inherit them. The housekeeping lines (sent around the data-load scripts, and as a separate
# request before an isolated script) are never part of any recorded script.
RESET_ALL_R = ("rm(list = ls(environment(), all.names = TRUE)); grDevices::graphics.off(); sx_result <- TRUE\n")
# v1.9.0: the baseline keeps the objects, not only their names. A script that overwrote one of them (`sx_raw`, `sx_z`) left its own
# value behind: an agreement analysis after a removed filter used the filtered rows, an ordinary analysis after a pooled one (`dat`) used the
# imputed rows. The kind of random numbers goes back to the default of R too: a script that changed it gave the next one other draws for a seed.
# R copies an object only when it is changed, so an unchanged baseline takes no extra memory.


def _mark(name: str) -> str:
    return f"\n{name} <- mget(ls(environment(), all.names = TRUE), envir = environment())\n"


def _reset(name: str) -> str:
    return (f"rm(list = setdiff(ls(environment(), all.names = TRUE), \"{name}\"))\n"
            f"if (exists(\"{name}\", envir = environment(), inherits = FALSE)) list2env({name}, envir = environment())\n"
            "RNGkind(\"default\", \"default\", \"default\"); grDevices::graphics.off(); sx_result <- TRUE\n")


MARK_READ_R, RESET_TO_READ_R = _mark(".sx_keep_read"), _reset(".sx_keep_read")
MARK_PREPARED_R, RESET_R = _mark(".sx_keep"), _reset(".sx_keep")


@dataclass
class RResponse:
    result: Any
    warnings: list[str] = field(default_factory=list)
    versions: dict[str, Any] = field(default_factory=dict)
    elapsed: float = 0.0


def _kill_tree(proc: subprocess.Popen[str]) -> None:
    """Kill the process and any children (e.g. if a user-configured Rscript is a launcher)."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                       capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.poll() is None:
        proc.kill()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        log.error("R worker process %s did not exit after kill", proc.pid)


class RWorker:
    """One long-lived Rscript process. Requests are serialised with a lock."""

    def __init__(self, rscript: str | Path | None = None, startup_timeout: float = 60.0,
                 script: str | Path | None = None, extra_env: dict[str, str] | None = None):
        path = Path(rscript) if rscript else find_rscript()
        if path is None or not Path(path).is_file():
            raise REngineError(
                "R was not found. Install R for Windows (https://cloud.r-project.org) "
                "or set the Rscript path in Settings."
            )
        self.rscript = Path(path)
        self.startup_timeout = startup_timeout
        self.script = Path(script) if script else WORKER_SCRIPT   # the R console uses its own worker script
        self.extra_env = dict(extra_env or {})
        self._ids = itertools.count(1)
        self._lock = threading.RLock()   # RLock: run(isolate=True) holds it over two requests
        self._proc: subprocess.Popen[str] | None = None
        self._responses: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self.stderr_tail: list[str] = []
        self.ready_info: dict[str, Any] = {}
        self.generation = 0  # increments on every (re)start; session state lives per generation

    # ---- lifecycle --------------------------------------------------
    def start(self) -> None:
        env = os.environ.copy()
        env["STATEXPLORE_R_LIB"] = str(r_library())
        env["R_DEFAULT_PACKAGES"] = "utils,stats,graphics,grDevices,methods"
        env["LANGUAGE"] = "en"   # R messages in English: error hints and typed failure classes match them (W1-AUD-13)
        env.update(self.extra_env)
        # X04: approved additions after the baseline library (worker.R prepends STATEXPLORE_R_LIB to .libPaths())
        env["R_LIBS"] = r_libs_env(env.get("R_LIBS"), env.get("STATEXPLORE_R_LIB_EXTRA"))
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self._responses = queue.Queue()
        self._proc = subprocess.Popen(
            [str(self.rscript), "--vanilla", str(self.script)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
            env=env, creationflags=flags,
        )
        # Each process gets its own queue so a dying process's EOF can't reach its successor.
        threading.Thread(target=self._read_stdout, args=(self._proc, self._responses), daemon=True).start()
        threading.Thread(target=self._read_stderr, args=(self._proc,), daemon=True).start()
        msg = self._await("ready", self.startup_timeout)
        if not msg.get("ok"):
            self.stop()
            raise REngineError(f"R worker failed to start: {msg.get('error')}")
        self.ready_info = msg.get("result") or {}
        self.generation += 1

    def stop(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        try:
            if proc.poll() is None and proc.stdin:
                proc.stdin.write(json.dumps({"id": "bye", "cmd": "shutdown", "args": {}}) + "\n")
                proc.stdin.flush()
                proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired, ValueError):
            pass
        if proc.poll() is None:
            _kill_tree(proc)

    def kill(self) -> None:
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            _kill_tree(proc)

    def restart(self) -> None:
        self.stop()
        self.start()

    @property
    def alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    # ---- io ---------------------------------------------------------
    @staticmethod
    def _read_stdout(proc: subprocess.Popen[str], responses: queue.Queue[Any],
                     limit: int | None = None) -> None:
        """Queue every protocol message of `proc` in order (EXT-A4-15): a decoded message, a _Fault for a garbled,
        partial (no line end before EOF) or oversized line, and None at EOF. Other output is logged."""
        assert proc.stdout
        limit = int(limit or MAX_MESSAGE_CHARS)
        while True:
            line = proc.stdout.readline(limit + 1)
            if not line:
                break
            if len(line) > limit and not line.endswith("\n"):
                is_msg = PREFIX in line
                while True:                                   # drain the rest of the line without keeping it
                    more = proc.stdout.readline(1 << 20)
                    is_msg = is_msg or PREFIX in more
                    if not more or more.endswith("\n"):
                        break
                if is_msg:
                    responses.put(_Fault(f"a response line exceeds the {limit:,}-character protocol limit"))
                else:
                    log.debug("R stdout: (overlong line discarded)")
                continue
            ended = line.endswith("\n")
            line = line.rstrip("\r\n")
            at = line.find(PREFIX)
            if at > 0:                  # script output without a final line end, then the response on the same line
                log.debug("R stdout: %s", line[:at])
                line = line[at:]
            if line.startswith(PREFIX):
                if not ended:
                    responses.put(_Fault("a partial response (the worker stopped mid-message)"))
                    continue
                try:
                    responses.put(json.loads(line[len(PREFIX):]))
                except (json.JSONDecodeError, RecursionError, ValueError):
                    log.error("Unparseable R response: %.200s", line)
                    responses.put(_Fault("an unparseable response"))
            elif line:
                log.debug("R stdout: %s", line)
        responses.put(None)  # EOF sentinel

    def _read_stderr(self, proc: subprocess.Popen[str]) -> None:
        assert proc.stderr
        for line in proc.stderr:
            line = line.rstrip()
            if line:
                self.stderr_tail = (self.stderr_tail + [line])[-50:]
                log.debug("R stderr: %s", line)

    def _await(self, req_id: str, timeout: float) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self.kill()
                raise RTimeoutError(f"R did not respond within {timeout:.0f}s; the R worker was stopped "
                                    "and will restart on next use.")
            try:
                msg = self._responses.get(timeout=remaining)
            except queue.Empty:
                continue
            if msg is None:
                tail = "\n".join(self.stderr_tail[-10:])
                self._proc = None
                raise REngineError(f"R worker exited unexpectedly.\n{tail}".strip())
            why = msg.reason if isinstance(msg, _Fault) else _message_problem(msg)
            if not why and msg.get("id") == "invalid":
                why = "the worker could not read the request"
            if why:
                self._protocol_failure(why)
            if msg.get("id") == req_id:
                return msg
            log.warning("Discarding stale R response %s", msg.get("id"))

    def _protocol_failure(self, why: str) -> None:
        """EXT-A4-15: stop the worker (its queue and any late message die with it) and raise a controlled error."""
        self.kill()
        raise RProtocolError(f"R worker protocol failure: {why}. The R worker was stopped and will restart on "
                             "next use; no result was taken from it.")

    def request(self, cmd: str, args: dict[str, Any] | None = None, timeout: float = 120.0) -> RResponse:
        with self._lock:
            if not self.alive:
                self.start()
            # EXT-A4-15: an unguessable id per request, so neither a stale reply of an earlier request nor text a
            # script prints can be taken as this request's result
            req_id = f"{next(self._ids)}-{secrets.token_hex(8)}"
            payload = json.dumps({"id": req_id, "cmd": cmd, "args": args or {}}, ensure_ascii=True)
            assert self._proc and self._proc.stdin
            try:
                self._proc.stdin.write(payload + "\n")
                self._proc.stdin.flush()
            except (OSError, ValueError) as e:
                self.kill()
                raise REngineError(f"Could not send request to R: {e}") from e
            msg = self._await(req_id, timeout)
        if not msg.get("ok"):
            raise RScriptError(msg.get("error") or "Unknown R error", (args or {}).get("script", ""))
        return RResponse(
            result=msg.get("result"), warnings=list(msg.get("warnings") or []),
            versions=msg.get("versions") or {}, elapsed=float(msg.get("elapsed") or 0.0),
        )

    def run(self, script: str, packages: list[str] | None = None, timeout: float = 120.0, *,
            isolate: bool = False) -> RResponse:
        """Evaluate `script` at the top level of the persistent session environment, exactly as given (worker.R).
        `isolate=True` (B3-MAN-01; every per-request application script) first resets the session to its data-load
        baseline (`RESET_R`: removes every object not created by the data load, closes graphics devices) in a separate,
        non-recorded request, so the script cannot inherit anything an earlier request left behind; what the script
        itself creates stays readable after it until the next isolated request. `isolate=False` is only for scripts
        that set persistent state (the data load, the discovery setup / batches of a dedicated pool worker).
        Application call sites state their choice explicitly (guarded by tests/test_f140_iso.py)."""
        with self._lock:                  # reset + script as one unit: no other request can run in between
            if isolate:
                self.request("run", {"script": RESET_R, "packages": []}, 60)
            return self.request("run", {"script": script, "packages": packages or []}, timeout)

    def ping(self) -> bool:
        return self.request("ping", timeout=10).result == "pong"

    def __enter__(self) -> "RWorker":
        self.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.stop()
