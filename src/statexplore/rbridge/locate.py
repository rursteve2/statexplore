"""Locate an R installation (Rscript.exe) and the project-local R library."""
from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
# In an installed (PyInstaller) build, R and its library are bundled next to the executable.
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parents[3]
PROJECT_ROOT = APP_DIR
# Windows paths are case-insensitive: the bundled library must not be "r/library", which is R's own "R/library".
DEFAULT_R_LIB = APP_DIR / ("rlib" if FROZEN else "r/library")
# v1.6.0 X04 / OWN-160-05: owner-approved package additions live in a separate pinned library in source runs
# (r/library_v160, lock r/packages_v160_additions.lock.json) and are merged into rlib/ in builds. The worker puts it
# on R_LIBS, so worker.R's STATEXPLORE_R_LIB prepend keeps the order [baseline, extra, R]: an addition can never mask
# a baseline package.
DEFAULT_R_LIB_EXTRA = APP_DIR / ("rlib" if FROZEN else "r/library_v160")
ADDITIONS_LOCK = APP_DIR / "r" / "packages_v160_additions.lock.json"
# v1.7.0 / OWN-170-05: the CFA/SEM additions (lavaan, pbivnorm, quadprog, semTools) are a second pinned library
# (r/library_v170, lock r/packages_v170_additions.lock.json), searched after the v1.6.0 additions and merged into rlib/
# in builds like them. ADDITION_LIBRARIES is the single list every consumer (worker, package manager, build) reads.
DEFAULT_R_LIB_V170 = APP_DIR / ("rlib" if FROZEN else "r/library_v170")
ADDITIONS_LOCK_V170 = APP_DIR / "r" / "packages_v170_additions.lock.json"
# v1.8.0 / OWN-180-05: the meta-analysis additions (metafor, metadat, mathjaxr, pbapply, digest), searched last.
DEFAULT_R_LIB_V180 = APP_DIR / ("rlib" if FROZEN else "r/library_v180")
ADDITIONS_LOCK_V180 = APP_DIR / "r" / "packages_v180_additions.lock.json"
# v1.9.0 / OWN-190-03: pscl (zero-inflated and hurdle count models), searched last.
DEFAULT_R_LIB_V190 = APP_DIR / ("rlib" if FROZEN else "r/library_v190")
ADDITIONS_LOCK_V190 = APP_DIR / "r" / "packages_v190_additions.lock.json"
ADDITION_LIBRARIES = ((DEFAULT_R_LIB_EXTRA, ADDITIONS_LOCK), (DEFAULT_R_LIB_V170, ADDITIONS_LOCK_V170),
                      (DEFAULT_R_LIB_V180, ADDITIONS_LOCK_V180), (DEFAULT_R_LIB_V190, ADDITIONS_LOCK_V190))
BUNDLED_RSCRIPT = APP_DIR / "R" / "bin" / "x64" / "Rscript.exe"
WORKER_SCRIPT = Path(__file__).resolve().parents[1] / "r" / "worker.R"

PHASE1_PACKAGES = ["jsonlite", "psych", "ggplot2"]
PHASE2_PACKAGES = ["car", "afex", "emmeans", "effectsize", "ppcor", "lmtest", "detectseparation"]
PHASE5_PACKAGES = ["lme4", "lmerTest", "nlme", "mmrm", "performance"]
V11_PACKAGES = ["ordinal", "nnet", "mclogit", "geepack", "survey", "vcd", "pbkrtest", "MASS"]
REQUIRED_PACKAGES = PHASE1_PACKAGES + PHASE2_PACKAGES + PHASE5_PACKAGES + V11_PACKAGES


def _version_key(path: Path) -> tuple[int, ...]:
    m = re.search(r"R-(\d+)\.(\d+)\.(\d+)", str(path))
    return tuple(int(x) for x in m.groups()) if m else (0,)


def _registry_candidates() -> list[Path]:
    if sys.platform != "win32":
        return []
    import winreg

    found: list[Path] = []
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for key in (r"SOFTWARE\R-core\R64", r"SOFTWARE\R-core\R"):
            try:
                with winreg.OpenKey(hive, key) as k:
                    install, _ = winreg.QueryValueEx(k, "InstallPath")
                    found.append(Path(install) / "bin" / "Rscript.exe")
            except OSError:
                continue
    return found


def _directory_candidates() -> list[Path]:
    roots = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "R",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "R",
        Path.home() / "AppData" / "Local" / "Programs" / "R",
    ]
    found: list[Path] = []
    for root in roots:
        if root.is_dir():
            found.extend(root.glob("R-*/bin/Rscript.exe"))  # mapped to bin/x64 by _real_rscript
    return sorted(found, key=_version_key, reverse=True)


def find_rscript(configured: str | None = None) -> Path | None:
    """Resolution order: explicit setting, STATEXPLORE_RSCRIPT, PATH, registry, standard dirs."""
    candidates: list[Path] = [BUNDLED_RSCRIPT] if FROZEN else []
    for explicit in (configured, os.environ.get("STATEXPLORE_RSCRIPT")):
        if explicit:
            candidates.append(Path(explicit))
    on_path = shutil.which("Rscript")
    if on_path:
        candidates.append(Path(on_path))
    candidates += _registry_candidates() + _directory_candidates()
    for c in candidates:
        if c.is_file():
            return _real_rscript(c)
    return None


def _real_rscript(path: Path) -> Path:
    """On Windows, R/bin/Rscript.exe is a launcher that spawns bin/x64/Rscript.exe via cmd.exe.
    Use the real binary so the process we control (and may kill) is R itself."""
    x64 = path.parent / "x64" / path.name
    return x64 if path.parent.name.lower() == "bin" and x64.is_file() else path


def r_library() -> Path:
    return Path(os.environ.get("STATEXPLORE_R_LIB", DEFAULT_R_LIB))


def r_library_extra() -> Path:
    """The library of approved v1.6.0 package additions (X04): STATEXPLORE_R_LIB_EXTRA, else r/library_v160 in source
    runs and rlib (the merged bundle library) when frozen. It is searched AFTER r_library(). v1.7.0: the first entry
    of r_library_extras()."""
    return r_library_extras()[0]


def r_library_extras() -> list[Path]:
    """Every approved-additions library in search order (v1.6.0, v1.7.0, v1.8.0, v1.9.0). STATEXPLORE_R_LIB_EXTRA, when set,
    replaces the whole list (os.pathsep-separated; a single path keeps its v1.6.0 meaning). Frozen: just rlib."""
    env = os.environ.get("STATEXPLORE_R_LIB_EXTRA")
    paths = [Path(p) for p in env.split(os.pathsep) if p] if env else [lib for lib, _lock in ADDITION_LIBRARIES]
    out: list[Path] = []
    for p in paths:
        if p not in out:
            out.append(p)
    return out


def r_libs_env(existing: str | None = None, extra: str | None = None) -> str:
    """Value for R_LIBS: the extra libraries (`extra`, an os.pathsep list, else r_library_extras()), then any R_LIBS
    the caller already set (kept, never dropped)."""
    parts = [p for p in extra.split(os.pathsep) if p] if extra else [str(p) for p in r_library_extras()]
    if existing:
        parts += [p for p in existing.split(os.pathsep) if p and p not in parts]
    return os.pathsep.join(parts)
