"""The version step 1.7.1 -> 1.8.0 in one reviewed place. Nothing else may change with it, and it refuses when a text is not found exactly.

    python tools/fq180/version_step.py [--write]        without --write: says whether the step can be applied, is done, or is blocked

To run once, by the integrator, after every workstream is merged and before the build commit. The kit contract, the ATA adapter, the runner and the
tests already expect 1.8.0. The README text ("New in 1.8.0", private candidate) is written by hand; "Current version" stays 1.7.1 until publication.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KIT = "packaging/acceptance_kit/README.md"
STEP = [     # file, old, new
    ("src/statexplore/__init__.py", '__version__ = "1.7.1"', '__version__ = "1.8.0"'),
    ("pyproject.toml", 'version = "1.7.1"', 'version = "1.8.0"'),
    ("packaging/statexplore.iss", "AppVersion=1.7.1\n", "AppVersion=1.8.0\n"),
    ("packaging/statexplore.iss", "OutputBaseFilename=StatExplore-1.7.1-Setup", "OutputBaseFilename=StatExplore-1.8.0-Setup"),
    (KIT, "# StatExplore 1.7.1 ", "# StatExplore 1.8.0 "),
    (KIT, "1. Extract `StatExplore-1.7.1-portable.zip` (1.7.1 metadata; no candidate label)", "1. Extract `StatExplore-1.8.0-portable.zip` (1.8.0 metadata; no candidate label)"),
    (KIT, "(v1.7.0 kits named `StatExplore-1.7.0-portable.zip`,", "(v1.7.1 kits named `StatExplore-1.7.1-portable.zip`, v1.7.0 kits named `StatExplore-1.7.0-portable.zip`,"),
    (KIT, "results\\StatExplore_v1.7.1_Acceptance_Results_", "results\\StatExplore_v1.8.0_Acceptance_Results_"),
]


def plan(root: Path = ROOT) -> tuple[str, dict[Path, str]]:
    """("READY" | "DONE" | "BLOCKED: ...", new texts)."""
    texts, todo, done = {}, 0, 0
    for rel, old, new in STEP:
        p = root / rel
        t = texts.setdefault(p, p.read_bytes().decode("utf-8").replace("\r\n", "\n"))
        if t.count(old) == 1 and new not in t:
            texts[p] = t.replace(old, new)
            todo += 1
        elif t.count(new) == 1:
            done += 1
        else:
            return f"BLOCKED: {rel}: {old!r} found {t.count(old)} times", {}
    return ("DONE" if not todo else "READY" if not done else "BLOCKED: only a part of the step is done"), texts


def main(argv) -> int:
    state, texts = plan()
    print(state)
    if state != "READY" or "--write" not in argv:
        return 0 if state in ("READY", "DONE") else 1
    for p, t in texts.items():
        crlf = b"\r\n" in p.read_bytes()
        p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
        print("written", p.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
