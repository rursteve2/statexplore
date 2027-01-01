"""Builds docs/v1.9.0/EXCEL_CHECKLIST_v1.9.0.md: the checklist of 1.8.1 (its generator, unchanged) for the 1.9.0 program.

    python docs/v1.9.0/make_excel_checklist_v190.py [--check]
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "EXCEL_CHECKLIST_v1.9.0.md"


def render() -> str:
    spec = importlib.util.spec_from_file_location("make_excel_checklist_v181_for_v190", HERE.parent / "v1.8.1" / "make_excel_checklist_v181.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    text = g.render()
    for a, b in (("1.8.1", "1.9.0"), ("SX181OB", "SX190OB"), ("make_excel_checklist_v181.py", "make_excel_checklist_v190.py")):
        text = text.replace(a, b)
    return text


def main(argv) -> int:
    sys.path.insert(0, str(HERE.parents[1] / "src"))
    t = render().encode("utf-8")
    if "--check" in argv:
        ok = OUT.is_file() and OUT.read_bytes() == t
        print(OUT.name, "equals its regeneration" if ok else "STALE")
        return 0 if ok else 1
    OUT.write_bytes(t)
    print("written", OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
