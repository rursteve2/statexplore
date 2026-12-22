"""Builds docs/v1.6.2/capability_register_v1.6.2.csv from the LIVE code (never hand-edited). Run from the repository root
with the application's Python:

    python docs/v1.6.2/make_capability_register.py [--check]

Rows: exactly the rows the v1.6.1 generator (docs/v1.6.1/make_capability_register.py, unchanged; it derives them from the
live code through the v1.6.0 generator and adds the erratum row reason:reiter_domain) gives, in its order, + `v162_note`:
- "unchanged since v1.6.1" when the row equals the published docs/v1.6.1/capability_register_v1.6.1.csv row (every
  column including v161_note), else the differing columns (a v1.6.2 change must show up here);
- the v1.6.2 corrections that use an existing id: the AUD161-001 date / duration refusal and the binding wide-to-long
  declared coding (d03.reshape.invalid_spec, INT-162-02 / -03), the occasion-index refusal of irregular declared
  wide-to-long times and the shared spacing tolerance of G5-04 (d03.time.equidistant_substitution).
v1.6.2 adds no capability, refusal id or education-code route. Qualification status is NOT claimed here.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / "capability_register_v1.6.2.csv"
V161_GEN = ROOT / "docs" / "v1.6.1" / "make_capability_register.py"
V161_CSV = ROOT / "docs" / "v1.6.1" / "capability_register_v1.6.1.csv"
NOTES = {
    "d03.reshape.invalid_spec": "v1.6.2 AUD161-001: also raised for dates (datetime64 at any resolution, time-zone aware, "
                                "periods, object dates) and durations under numeric / occasion-index coding, pointing to "
                                "Date / time coding with explicit units and an origin (no new id, INT-162-02); for lost "
                                "missingness after numeric coercion; under Date / time coding for numbers, durations and "
                                "a naive / aware origin mismatch (DEV162-01); and for invalid declared wide -> long times "
                                "under their declared coding (W2L-01..04, INT-162-03)",
    "d03.time.equidistant_substitution": "v1.6.2: also raised for irregular declared wide -> long times under "
                                         "occasion-index coding (W2L-05, INT-162-03); the spacing test is the shared "
                                         "tolerance equally_spaced, also used by the inspector's irregular-gap count "
                                         "(G5-04, INT-162-04)",
}


def _v161():
    spec = importlib.util.spec_from_file_location("make_capability_register_v161", V161_GEN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def build() -> tuple[list[str], list[dict]]:
    fields, rows = _v161().build()
    with V161_CSV.open(encoding="utf-8", newline="") as f:
        old = {r["id"]: r for r in csv.DictReader(f)}
    for r in rows:
        o = old.get(r["id"])
        if o is None:
            note = "NEW since v1.6.1"
        else:
            diff = [k for k in fields if (r.get(k) or "") != (o.get(k) or "")]
            note = "unchanged since v1.6.1" if not diff else "changed since v1.6.1: " + ", ".join(diff)
        if r["id"] in NOTES:
            note += "; " + NOTES[r["id"]]
        r["v162_note"] = note
    gone = sorted(set(old) - {r["id"] for r in rows})
    if gone:
        raise SystemExit(f"ids of the v1.6.1 register missing from the live code: {gone[:10]}")
    return fields + ["v162_note"], rows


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
