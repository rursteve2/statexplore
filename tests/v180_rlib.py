"""Shared R guard for the v1.8.0 meta-analysis tests: they run whenever a library the application searches holds the
pinned packages; only a source extract without them skips."""
from __future__ import annotations

from pathlib import Path

import pytest

PACKAGES = ("metafor", "metadat", "mathjaxr", "pbapply", "digest")


def meta_library() -> Path | None:
    from statexplore.rbridge import locate

    return next((Path(p) for p in [*locate.r_library_extras(), locate.r_library()]
                 if all((Path(p) / x).is_dir() for x in PACKAGES)), None)


def need_meta_r() -> None:
    from statexplore.rbridge.locate import find_rscript

    if find_rscript() is None or meta_library() is None:
        pytest.skip("R or the v1.8.0 packages (metafor) not found in the application's R libraries")
