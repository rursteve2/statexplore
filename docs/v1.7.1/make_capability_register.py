"""Builds docs/v1.7.1/capability_register_v1.7.1.csv from the LIVE code (never hand-edited). Run from the repository root with
the application's Python:

    python docs/v1.7.1/make_capability_register.py [--check]

Exactly the rows the v1.7.0 generator (docs/v1.7.0/make_capability_register.py, unchanged) derives from the live code, with one
more column `v171_note`: "unchanged since v1.7.0" when the row equals the published docs/v1.7.0/capability_register_v1.7.0.csv
row, else the differing columns, or "NEW since v1.7.0". A new id must be listed in outcomes_v171.json `new_refusal_ids` (the
reviewed list); an id of v1.7.0 may not disappear. Qualification status is NOT claimed here.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "capability_register_v1.7.1.csv"
V170 = HERE.parent / "v1.7.0"


def _v170():
    spec = importlib.util.spec_from_file_location("make_capability_register_v170", V170 / "make_capability_register.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def build(reviewed=None) -> str:
    g = _v170()
    fields, rows = g.build()
    with (V170 / "capability_register_v1.7.0.csv").open(encoding="utf-8", newline="") as f:
        old = {r["id"]: r for r in csv.DictReader(f)}
    reviewed = set(json.loads((HERE / "outcomes_v171.json").read_text(encoding="utf-8"))["new_refusal_ids"] if reviewed is None else reviewed)
    new = {r["id"] for r in rows} - set(old)
    gone = set(old) - {r["id"] for r in rows}
    if gone or new != reviewed:
        raise SystemExit(f"capability ids: missing {sorted(gone)}; new and not reviewed {sorted(new - reviewed)}; reviewed but absent {sorted(reviewed - new)}")
    for r in rows:
        o = old.get(r["id"])
        diff = [k for k in fields if o and (r.get(k) or "") != (o.get(k) or "")]
        r["v171_note"] = "NEW since v1.7.0" if o is None else "changed since v1.7.0: " + ", ".join(diff) if diff else "unchanged since v1.7.0"
        if o is None:
            r["v170_note"] = "-"
    return g.render(fields + ["v171_note"], rows)


def main(argv) -> int:
    text = build()
    if "--check" in argv:
        same = OUT.is_file() and OUT.read_bytes() == text.encode("utf-8")
        print("capability register up to date" if same else "capability register DIFFERS from the live code")
        return 0 if same else 1
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT.name}: {text.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
