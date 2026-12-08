"""A7-P01: a direct `Rscript <exported script>.R` run of a large exported script.

R's file mode (Rscript on Windows) reads a script line by line and re-parses the whole pending top-level expression
after every line, so an expression wrapped over N lines costs O(N^2) parse work: the 100,000-row bootstrap draw
manifest of a validation export (one data.frame literal over ~31,000 lines) took ~25 min, against ~10 s through
source(). Every portable exported script now starts with a short launcher: a direct run evaluates the same file through
source() and stops before file mode reads the rest. These tests pin the semantics (exactly one evaluation, global
environment, visible values printed, warnings, errors / quit status, data checksum and locator, paths with spaces and
Unicode, interruption) and the cost (a large literal no longer scales with its line count).
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.importers import import_file

LIB = Path(__file__).resolve().parents[1] / "r" / "library"


def _env() -> dict[str, str]:
    return dict(os.environ, R_LIBS=str(LIB), R_LIBS_USER=str(LIB), OPENBLAS_NUM_THREADS="1")


def _rscript(args: list[str], cwd: Path, timeout: int = 600) -> subprocess.CompletedProcess:
    from statexplore.rbridge.locate import find_rscript

    return subprocess.run([str(find_rscript()), "--vanilla", *args], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=_env())


def _ds(tmp_path: Path, n: int = 40):
    rng = np.random.default_rng(7)
    f = tmp_path / "src.csv"
    pd.DataFrame({"y": rng.normal(size=n).round(6), "x": rng.normal(size=n).round(6)}).to_csv(f, index=False)
    return import_file(f)


LOAD = ('sx_data_file <- "will_be_replaced.csv"\n'
        "sx_raw <- utils::read.csv(sx_data_file, check.names = FALSE, stringsAsFactors = FALSE)\n"
        "dat <- sx_raw\n")


def _export(tmp_path: Path, body: str, parent: str = "export", n_big: int = 0) -> Path:
    """A portable bundle (with the data, consent given) whose script = data load + an optional big integer literal
    (one line here; the exporter wraps it at 100 characters, as it wraps a validation's draw manifest) + `body`."""
    from statexplore.export.exporters import write_portable

    big = ""
    if n_big:
        big = "sx_big <- c(" + ", ".join(f"{(i * 7919) % 100003}L" for i in range(n_big)) + ")\n"
    script = LOAD + big + body
    files = write_portable(script, tmp_path / parent, _ds(tmp_path), name="analysis", include_data=True)
    return next(p for p in files if p.name == "analysis.R").parent


PROBE = (
    'cat("RUN", file = "runs.txt", append = TRUE)\n'               # one line per evaluation of the file
    'cat("NESTED", sys.nframe() > 0L, "\\n")\n'                   # TRUE when evaluated through source()
    'cat("ROWS", nrow(dat), "\\n")\n'
    'sx_probe <- data.frame(k = c(1L, 2L), v = c("a", "\\u00fc"))\n'
    "sx_probe\n"                                                    # a visible value: printed, as in the REPL
    'invisible("not printed")\n'
    'warning("probe warning")\n'
    'cat("GLOBAL", exists("sx_probe", envir = globalenv(), inherits = FALSE), "\\n")\n'
    'cat("DONE\\n")\n')


@pytest.mark.r
def test_a7_p01_direct_rscript_runs_through_source_exactly_once(tmp_path):
    """Red on alpha.7 (NESTED FALSE: file mode). The direct run evaluates the file once, through source(), in the
    global environment, prints visible values and the warning, and its output equals an explicit source() run."""
    from statexplore.export.exporters import DIRECT_RUN_MARKER

    folder = _export(tmp_path, PROBE)
    text = (folder / "analysis.R").read_text(encoding="utf-8")
    assert text.splitlines()[0] == DIRECT_RUN_MARKER
    r = _rscript(["analysis.R"], folder)
    assert r.returncode == 0, r.stderr[-2000:]
    assert "NESTED TRUE" in r.stdout and "ROWS 40" in r.stdout and "GLOBAL TRUE" in r.stdout and "DONE" in r.stdout
    assert "\u00fc" in r.stdout and "not printed" not in r.stdout and "probe warning" in r.stderr
    assert (folder / "runs.txt").read_text() == "RUN"                    # evaluated exactly once
    (folder / "runs.txt").unlink()
    s = _rscript(["-e", "source('analysis.R', print.eval = TRUE)"], folder)   # = REPL printing of visible values
    assert s.returncode == 0 and (folder / "runs.txt").read_text() == "RUN"
    assert s.stdout == r.stdout


@pytest.mark.r
def test_a7_p01_large_literal_direct_run_cost_does_not_scale_with_lines(tmp_path):
    """A 40,000-element literal wraps over ~4,000 lines: alpha.7's direct Rscript run took ~22 s on the reference PC
    (quadratic in the line count; the 100k validation manifest is ~31,000 lines -> ~25 min). It now parses once."""
    folder = _export(tmp_path, 'cat("SUM", sum(as.numeric(sx_big)), length(sx_big), "\\n")\n', n_big=40_000)
    text = (folder / "analysis.R").read_text(encoding="utf-8")
    start = next(i for i, ln in enumerate(text.splitlines()) if ln.startswith("sx_big <- c("))
    assert sum(1 for ln in text.splitlines()[start:start + 6000] if ln.startswith("    ")) > 3000   # really wrapped
    t = time.perf_counter()
    r = _rscript(["analysis.R"], folder)
    wall = time.perf_counter() - t
    want = sum((i * 7919) % 100003 for i in range(40_000))
    assert r.returncode == 0 and f"SUM {want} 40000" in r.stdout, r.stderr[-2000:]
    assert wall < 12, f"direct Rscript run took {wall:.1f} s"


@pytest.mark.r
def test_a7_p01_paths_with_spaces_and_unicode_and_other_working_directory(tmp_path):
    """An absolute --file path with spaces and Unicode works from the bundle folder; from ANOTHER working directory
    the source()d script finds its data next to itself (alpha.7's file mode stopped: 'Data file not found')."""
    folder = _export(tmp_path, PROBE, parent="dir with space \u00fc\u20ac")
    assert " " in str(folder) and "\u00fc" in str(folder)
    r = _rscript([str(folder / "analysis.R")], folder)
    assert r.returncode == 0 and "NESTED TRUE" in r.stdout and "ROWS 40" in r.stdout, r.stderr[-2000:]
    other = tmp_path / "elsewhere \u00e9"
    other.mkdir()
    r2 = _rscript([str(folder / "analysis.R")], other)
    assert r2.returncode == 0 and "ROWS 40" in r2.stdout, r2.stderr[-2000:]
    assert (other / "runs.txt").read_text() == "RUN"                      # outputs go to the working directory


@pytest.mark.r
def test_a7_p01_missing_or_tampered_data_and_errors_fail_nonzero(tmp_path):
    folder = _export(tmp_path, PROBE + 'stop("probe failure")\ncat("AFTER", file = "after.txt")\n')
    r = _rscript(["analysis.R"], folder)
    assert r.returncode != 0 and "probe failure" in r.stderr                    # an error halts with a nonzero exit
    assert not (folder / "after.txt").exists() and (folder / "runs.txt").read_text() == "RUN"
    data = folder / "analysis_data.csv"
    raw = data.read_bytes()
    data.write_bytes(raw.replace(b"\n", b"\n9", 1))                             # tampered data: checksum refusal
    r = _rscript(["analysis.R"], folder)
    assert r.returncode != 0 and "SHA-256" in r.stderr and (folder / "runs.txt").read_text() == "RUN"
    data.unlink()                                                               # missing data: controlled refusal
    r = _rscript(["analysis.R"], folder)
    assert r.returncode != 0 and "Data file not found" in r.stderr and (folder / "runs.txt").read_text() == "RUN"


@pytest.mark.r
def test_a7_p01_quit_status_and_syntax_error_propagate(tmp_path):
    folder = _export(tmp_path, 'cat("BEFORE", file = "before.txt")\nquit(save = "no", status = 3)\ncat("X\\n")\n')
    r = _rscript(["analysis.R"], folder)
    assert r.returncode == 3 and (folder / "before.txt").exists() and "X" not in r.stdout
    folder2 = _export(tmp_path, 'cat("BEFORE", file = "before.txt")\n', parent="syntax")
    p = folder2 / "analysis.R"
    p.write_text(p.read_text(encoding="utf-8") + "this is ( not R\n", encoding="utf-8")
    r = _rscript(["analysis.R"], folder2)
    # the whole file is parsed before anything runs: nonzero exit and nothing evaluated (file mode ran the prefix)
    assert r.returncode != 0 and not (folder2 / "before.txt").exists()


@pytest.mark.r
def test_a7_p01_launcher_inert_when_sourced_wrapped_or_edited(tmp_path):
    """source() from another script, or a script whose first line is no longer the marker, never relaunches: the
    caller's later statements run and nothing is evaluated twice."""
    folder = _export(tmp_path, PROBE)
    (folder / "wrapper.R").write_text('source("analysis.R")\ncat("WRAPPER AFTER\\n")\n', encoding="utf-8")
    r = _rscript(["wrapper.R"], folder)
    assert r.returncode == 0 and "WRAPPER AFTER" in r.stdout and (folder / "runs.txt").read_text() == "RUN"
    (folder / "runs.txt").unlink()
    p = folder / "analysis.R"
    p.write_text('cat("EDITED\\n")\n' + p.read_text(encoding="utf-8"), encoding="utf-8")
    r = _rscript(["analysis.R"], folder)       # plain file mode (the edited first line is not the marker)
    assert r.returncode == 0 and "EDITED" in r.stdout and "NESTED FALSE" in r.stdout
    assert (folder / "runs.txt").read_text() == "RUN"
    (folder / "runs.txt").unlink()
    p.write_text(p.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")      # marker first again
    from statexplore.rbridge.locate import find_rscript
    rterm = Path(find_rscript()).with_name("Rterm.exe")
    if rterm.is_file():          # input echo on (as R CMD BATCH): file mode keeps its transcript, no relaunch
        r = subprocess.run([str(rterm), "--vanilla", "--file=analysis.R"], cwd=folder, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600, env=_env())
        assert r.returncode == 0 and "NESTED FALSE" in r.stdout and "> sx_probe" in r.stdout, r.stdout[-2000:]
        assert (folder / "runs.txt").read_text() == "RUN"


def test_a7_p01_launcher_has_no_dependencies_or_network():
    """Base R only (no `pkg::`), no network or shell access, and it adds no declared package."""
    from statexplore.export.exporters import DIRECT_RUN_LAUNCHER, required_packages

    assert required_packages(DIRECT_RUN_LAUNCHER) == []
    low = DIRECT_RUN_LAUNCHER.lower()
    for bad in ("::", "url(", "download", "http", "system(", "system2(", "shell(", "library(", "require(",
                "setwd(", "options("):
        assert bad not in low, bad


@pytest.mark.r
def test_a7_p01_interrupted_direct_run_leaves_no_r_process(tmp_path):
    """A killed direct run (cancellation) leaves no R process behind: the launcher runs in the same R process (no
    child), so killing the process tree ends it; the partial output is not a completed run."""
    folder = _export(tmp_path, 'cat("STARTED", file = "started.txt")\nSys.sleep(120)\ncat("END", file = "end.txt")\n')
    from statexplore.rbridge.locate import find_rscript

    p = subprocess.Popen([str(find_rscript()), "--vanilla", "analysis.R"], cwd=folder, env=_env(),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + 60
    while not (folder / "started.txt").exists() and time.time() < deadline:
        time.sleep(0.2)
    assert (folder / "started.txt").exists()
    if os.name == "nt":     # Rscript.exe (x64) hosts R itself; any child (none expected) is killed with the tree
        kids = subprocess.run(["powershell", "-NoProfile", "-Command",
                               f"(Get-CimInstance Win32_Process -Filter 'ParentProcessId={p.pid}').ProcessId"],
                              capture_output=True, text=True).stdout.split()
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        kids = []
        p.kill()
    p.wait(timeout=30)
    time.sleep(1)
    assert not (folder / "end.txt").exists() and p.returncode != 0
    if os.name == "nt":
        alive = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
        assert all(f'"{k}"' not in alive for k in [str(p.pid), *kids]), (p.pid, kids)
