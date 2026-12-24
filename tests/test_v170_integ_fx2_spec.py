"""v1.7.0 acceptance P1 (built portable): the PyInstaller spec excluded matplotlib while viz/sem_diagram.py imports it
lazily, so the frozen program could not draw the SEM diagram. No module imported anywhere under src/statexplore
(module level or inside functions) may be in the spec's excludes. Red on the spec of 94b87fd2, green after."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "packaging" / "statexplore.spec"


def _spec_list(keyword: str) -> list[str]:
    tree = ast.parse(SPEC.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Analysis":
            for kw in node.keywords:
                if kw.arg == keyword:
                    val = kw.value.left if isinstance(kw.value, ast.BinOp) else kw.value
                    return [e.value for e in val.elts if isinstance(e, ast.Constant)]
    raise AssertionError(f"no Analysis({keyword}=...) in the spec")


def _imported_top_levels() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for p in sorted((ROOT / "src" / "statexplore").rglob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for node in ast.walk(tree):                      # every depth: lazy imports inside functions included
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            for n in names:
                out.setdefault(n.split(".")[0], []).append(p.relative_to(ROOT).as_posix())
    return out


def test_FX2_spec_excludes_no_module_the_app_imports():
    excl = set(_spec_list("excludes"))
    used = _imported_top_levels()
    bad = {m: sorted(set(used[m]))[:3] for m in excl if m in used}
    assert not bad, f"excluded from the frozen build but imported by the app: {bad}"


def test_FX2_spec_collects_the_diagram_backends():
    hidden = set(_spec_list("hiddenimports"))
    assert {"matplotlib.figure", "matplotlib.backends.backend_agg", "matplotlib.backends.backend_svg",
            "matplotlib.backends.backend_pdf"} <= hidden
