"""Builds docs/v1.6.3/capability_register_v1.6.3.csv from the LIVE code (never hand-edited). Run from the repository root
with the application's Python:

    python docs/v1.6.3/make_capability_register.py [--check]

Rows: exactly the rows the v1.6.2 generator (docs/v1.6.2/make_capability_register.py, unchanged; it derives them from the
live code through the v1.6.1 / v1.6.0 generators) gives, in its order, every column including v162_note, + `v163_note`:
- "unchanged since v1.6.2" when the row equals the published docs/v1.6.2/capability_register_v1.6.2.csv row, else the
  differing columns (a v1.6.3 change must show up here);
- the v1.6.3 corrections that use an existing id (INT-163-04): AUD162-001 / AUD162-002 / TIME-D1 / REV1-P3-2 refusals
  under d03.reshape.invalid_spec.
v1.6.3 adds no capability, refusal id or education-code route. Qualification status is NOT claimed here.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / "capability_register_v1.6.3.csv"
V162_GEN = ROOT / "docs" / "v1.6.2" / "make_capability_register.py"
V162_CSV = ROOT / "docs" / "v1.6.2" / "capability_register_v1.6.2.csv"
NOTES = {
    "d03.reshape.invalid_spec": "v1.6.3 (no new id, INT-163-04): also raised under Date / time coding for values and "
                                "origins that are not fixed, complete ISO dates (relative, time-only, partial, locale "
                                "text; AUD162-001), for numeric / mixed schedules under a declared Date / time coding "
                                "in wide -> long and a stored column that does not read back (AUD162-002), for two "
                                "spellings of one time in long -> wide (TIME-D1) and for two declared wide -> long "
                                "occasions with the same time (REV1-P3-2)",
}


def _v162():
    spec = importlib.util.spec_from_file_location("make_capability_register_v162", V162_GEN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def build() -> tuple[list[str], list[dict]]:
    fields, rows = _v162().build()
    with V162_CSV.open(encoding="utf-8", newline="") as f:
        old = {r["id"]: r for r in csv.DictReader(f)}
    for r in rows:
        o = old.get(r["id"])
        if o is None:
            note = "NEW since v1.6.2"
        else:
            diff = [k for k in fields if (r.get(k) or "") != (o.get(k) or "")]
            note = "unchanged since v1.6.2" if not diff else "changed since v1.6.2: " + ", ".join(diff)
        if r["id"] in NOTES:
            note += "; " + NOTES[r["id"]]
        r["v163_note"] = note
    gone = sorted(set(old) - {r["id"] for r in rows})
    if gone:
        raise SystemExit(f"ids of the v1.6.2 register missing from the live code: {gone[:10]}")
    return fields + ["v163_note"], rows


def render(fields: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fields, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = render(*build())
    if a.check:
        same = OUT.is_file() and OUT.read_bytes() == text.encode("utf-8")
        print("capability register up to date" if same else "capability register DIFFERS from the live code")
        return 0 if same else 1
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT.name}: {text.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
