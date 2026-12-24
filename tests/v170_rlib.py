"""Shared R guard for the v1.7.0 SEM tests (freeze fix): a SEM test runs whenever the R libraries the application itself
uses hold the v1.7.0 additions, not only when the developer checkout's r/library_v170 junction exists. The libraries are
locate.r_library_extras() (STATEXPLORE_R_LIB_EXTRA when set: the suite of record passes both addition libraries) and
locate.r_library() (STATEXPLORE_R_LIB: the frozen portable's merged rlib). A clean source extract without either is the
only case that skips."""
from __future__ import annotations

from pathlib import Path

import pytest

SEM_PACKAGES = ("lavaan", "semTools")


def sem_library() -> Path | None:
    """The first library the app searches that holds every v1.7.0 SEM package, else None."""
    from statexplore.rbridge import locate

    for lib in [*locate.r_library_extras(), locate.r_library()]:
        if all((Path(lib) / p).is_dir() for p in SEM_PACKAGES):
            return Path(lib)
    return None


def have_sem_r() -> bool:
    from statexplore.rbridge.locate import find_rscript

    return find_rscript() is not None and sem_library() is not None


def need_sem_r() -> None:
    if not have_sem_r():
        pytest.skip("R or the v1.7.0 SEM packages (lavaan, semTools) not found in the application's R libraries")
