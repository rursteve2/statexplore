"""Builds docs/v1.7.1/ROUTES_v1.7.1.csv: the CFA / SEM route roster of the current code. Run with the application's Python from the
repository root:  python docs/v1.7.1/make_routes.py [--check]

The rows come from the v1.7.0 generator (docs/v1.7.0/binding/make_routes.py, unchanged), which reads the refusal ids from the live code.
Here the tests of v1.7.1 count too, and one column says which rows are new since the published docs/v1.7.0/binding/ROUTES_v1.7.0.csv. That
file is history and stays as published.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "ROUTES_v1.7.1.csv"
V170 = HERE.parent / "v1.7.0" / "binding"


def _v170():
    spec = importlib.util.spec_from_file_location("make_routes_v170_for_v171", V170 / "make_routes.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _v171_tests() -> dict[str, set]:
    """refusal id -> v1.7.1 tests whose body names it"""
    out: dict[str, set] = {}
    for f in sorted((ROOT / "tests").glob("test_v171_*.py")):
        for body in re.split(r"(?m)^(?=def test_)", f.read_text(encoding="utf-8"))[1:]:
            for rid in re.findall(r"sem\.[a-z_]+\.[a-z_0-9]+", body):
                out.setdefault(rid, set()).add(f"{f.stem}::{re.match(r'def (test_[A-Za-z0-9_]+)', body).group(1)}")
    return out


def render() -> str:
    g, mine = _v170(), _v171_tests()
    with (V170 / "ROUTES_v1.7.0.csv").open(encoding="utf-8", newline="") as f:
        old = {r[0] for r in csv.reader(f)}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow([*g.COLUMNS, "v171_note"])
    for r in g.rows():
        if r[6] == "REFUSE_WITH_REASON":
            r = [*r[:10], "; ".join(x for x in (r[10], *sorted(mine.get(r[7], ()))) if x)]
        w.writerow([*r, "carried from v1.7.0" if r[0] in old else "NEW_V171"])
    return buf.getvalue()


if __name__ == "__main__":
    text = render().encode("utf-8")
    if "--check" in sys.argv[1:]:
        same = OUT.is_file() and OUT.read_bytes() == text
        print("route roster up to date" if same else "route roster DIFFERS from the live code")
        sys.exit(0 if same else 1)
    OUT.write_bytes(text)
    rows = list(csv.DictReader(io.StringIO(text.decode("utf-8"))))
    print(f"{OUT.name}: {len(rows)} rows, {sum(r['v171_note'] == 'NEW_V171' for r in rows)} new; without a test:",
          [r["route_id"] for r in rows if not r["test_ids"]])
