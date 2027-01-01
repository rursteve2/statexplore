"""Integrity of a v1.9.0 build: the ten rows of tools/fq180/build_integrity.py (unchanged, same arguments) with the values of f190_rules.
v1.9.0 adds one R package (pscl, OWN-190-03) to the five of v1.8.0, so rows 3, 5, 7 and 8 cover all six: each package is the archived file of its
own lock, R and the libraries are the 1.7.1 inventory + the six folders, and the kit checks X180.packages.bundled and X190.packages.bundled passed.
--archive is one folder with the archived zips and source packages of both locks."""
from __future__ import annotations

import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "fq180"), str(HERE.parent / "fq181")]
import build_integrity as B  # noqa: E402
import f190_rules as R  # noqa: E402

LOCKS = (*B.LOCKS, "r/packages_v190_additions.lock.json")
ADDED = {**R.RUNTIME_ADDITION_V180, **R.RUNTIME_ADDITION_V190}
CHECKS = ("X180.packages.bundled", "X190.packages.bundled")
ROW_TEXT = {3: "the six R packages are the archived files of their locks",
            7: "packages loaded by a meta-analysis or a count model come from the program only (kit checks X180.packages.bundled, X190.packages.bundled)"}
_package_rows, _loaded_rows = B.r_package_rows, B.loaded_rows


def r_package_rows(a, app_files: dict) -> list:
    """The unchanged comparison, once for each of the two locks (it reads the last entry of LOCKS)."""
    bad = []
    try:
        for lock in LOCKS[-2:]:
            B.LOCKS = (lock,)
            bad += _package_rows(a, app_files)
    finally:
        B.LOCKS = LOCKS
    return bad


def loaded_rows(results: Path) -> list:
    """The unchanged check of X180.packages.bundled and the same one for X190.packages.bundled."""
    bad = _loaded_rows(results)
    with B.zipfile.ZipFile(results) as z:
        rows = {r["check_id"]: r["status"] for r in B.csv.DictReader(B.io.StringIO(z.read("results.csv").decode("utf-8-sig")))}
    return bad + [f"{c}: {rows.get(c, 'not in these results')}" for c in CHECKS[1:] if rows.get(c) != "PASS"]


class Report(B.Report):
    def add(self, n: int, what: str, problems: list | None, detail="") -> None:
        super().add(n, ROW_TEXT.get(n, what), problems, detail)


B.R = types.SimpleNamespace(CANDIDATE_VERSION=R.CANDIDATE_VERSION, SOURCE_PINS=R.SOURCE_PINS, SOURCE_PINS_NEW=R.SOURCE_PINS_NEW, RUNTIME_ADDITION_V180=ADDED)
B.LOCKS, B.Report, B.r_package_rows, B.loaded_rows = LOCKS, Report, r_package_rows, loaded_rows
main = B.main

if __name__ == "__main__":
    sys.exit(main())
