"""Isolated user profile (alpha.6, directive section 6: safe install / upgrade / rollback with isolated profiles).

When a profile directory is chosen -- `--profile <dir>` on the command line (parsed in `__main__`, which sets the
environment variable) or the environment variable `STATEXPLORE_PROFILE_DIR` -- every per-user location of StatExplore
lives under that directory instead of the Windows registry and %LOCALAPPDATA%:

- application settings (QSettings): `<dir>/settings.ini` (INI format; see `gui.settings.app_settings`)
- autosave recovery copies: `<dir>/recovery`
- console-import snapshots of untitled projects: `<dir>/snapshots`
- the R user package library root: `<dir>/StatExplore/R/<major.minor>/user-library`
- the application log: `<dir>/statexplore.log`

Explicit, more specific environment variables (STATEXPLORE_RECOVERY_DIR, STATEXPLORE_USER_LIB_ROOT) keep precedence.
Without a profile, every location is exactly what earlier versions used (same registry keys and paths), so existing
settings are kept.
"""
from __future__ import annotations

import os
from pathlib import Path

PROFILE_ENV = "STATEXPLORE_PROFILE_DIR"


def profile_dir() -> Path | None:
    """The isolated profile directory, or None for the ordinary per-user locations."""
    value = os.environ.get(PROFILE_ENV, "").strip()
    return Path(value) if value else None


def set_profile_dir(path: str | os.PathLike) -> Path:
    """Select (and create) an isolated profile for this process and the processes it starts."""
    p = Path(path).expanduser().resolve()
    p.mkdir(parents=True, exist_ok=True)
    os.environ[PROFILE_ENV] = str(p)
    return p


def settings_file() -> Path | None:
    p = profile_dir()
    return None if p is None else p / "settings.ini"


def take_profile_argument(argv: list[str]) -> list[str]:
    """Remove `--profile <dir>` / `--profile=<dir>` from `argv`, select that profile and return the rest.
    A `--profile` without a directory raises ValueError (an explicit, actionable refusal)."""
    out: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--profile":
            if i + 1 >= len(argv) or not argv[i + 1] or argv[i + 1].startswith("--"):
                raise ValueError("--profile needs a directory, e.g. --profile D:\\StatExploreTestProfile")
            set_profile_dir(argv[i + 1])
            i += 2
            continue
        if a.startswith("--profile="):
            value = a.split("=", 1)[1]
            if not value:
                raise ValueError("--profile needs a directory, e.g. --profile=D:\\StatExploreTestProfile")
            set_profile_dir(value)
            i += 1
            continue
        out.append(a)
        i += 1
    return out
