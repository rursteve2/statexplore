"""Integrity of a v1.8.1 build: the ten rows of tools/fq180/build_integrity.py (unchanged, same arguments) with the values of f181_rules.
v1.8.1 changes no R package, so R and the libraries are compared with the 1.7.1 inventory + the same five packages, as for v1.8.0."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "fq180")]
import build_integrity as B  # noqa: E402
import f181_rules  # noqa: E402

B.R = f181_rules
main = B.main

if __name__ == "__main__":
    sys.exit(main())
