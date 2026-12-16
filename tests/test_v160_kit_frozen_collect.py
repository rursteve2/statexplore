"""Freeze defect (v1.6.0, found by the frozen ATA pilot on 13857de): the PyInstaller analysis only collects modules that are
imported statically. The v1.6.0 workstream registries `statexplore.extensions.ws_*` are discovered with
pkgutil.iter_modules and the GUI pages / routes they register are named as "module:callable" strings, so the frozen
program contained only ws_agreement / ws_reliability (imported elsewhere) and lacked the other analyses and workspaces
(frozen ATA-222..227: KeyError 'fa_pca'; every frozen GUI case crashed). The spec must collect every statexplore module.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "packaging" / "statexplore.spec"


def _dynamic_modules() -> set[str]:
    """Modules only reachable dynamically: every extensions.ws_* module and every "module:callable" string in them."""
    ext = ROOT / "src/statexplore/extensions"
    mods = {f"statexplore.extensions.{p.stem}" for p in ext.glob("ws_*.py")}
    for p in ext.glob("ws_*.py"):
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(r"statexplore(\.\w+)+:\w+", node.value):
                mods.add(node.value.split(":")[0])
    return mods


def test_FRZ160_spec_collects_every_statexplore_module():
    spec = SPEC.read_text(encoding="utf-8")
    assert 'collect_submodules("statexplore"' in spec and "+ _ALL" in spec
    mods = _dynamic_modules()
    assert len(mods) >= 12, sorted(mods)                       # the registries + the pages they name
    for m in mods:                                            # every one exists in the source tree (so it is collected)
        rel = Path(*m.split("."))
        assert (ROOT / "src" / rel).with_suffix(".py").is_file() or (ROOT / "src" / rel / "__init__.py").is_file(), m


def test_FRZ160_build_collected_the_dynamic_modules_when_a_build_is_given():
    """Positive control on a real build when SX_BUILD_XREF names its xref-statexplore.html (declared no-op otherwise)."""
    import os
    x = os.environ.get("SX_BUILD_XREF")
    if not x:
        return
    text = Path(x).read_text(encoding="utf-8", errors="replace")
    missing = sorted(m for m in _dynamic_modules() if m not in text)
    assert not missing, missing
