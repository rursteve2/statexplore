"""Builds docs/v1.6.1/capability_register_v1.6.1.csv from the LIVE code (never hand-edited). Run from the repository root
with the application's Python:

    python docs/v1.6.1/make_capability_register.py [--check]

Rows: exactly the rows the v1.6.0 generator (docs/v1.6.0/make_capability_register.py, unchanged) derives from the live
code and the v1.6.0 route roster, in its order, + `v161_note`:
- "unchanged since v1.6.0" when the row equals the published docs/v1.6.0/capability_register_v1.6.0.csv row, else the
  differing columns (a v1.6.1 change must show up here);
- the v1.6.1 corrections that use an existing id (AUD160-003 refusals raised with d03.reshape.invalid_spec, the
  occasion-index refusal change, the ambiguous-key report of R1-F3) and the record errata ERR161-01 / ERR161-02;
+ one erratum row `reason:reiter_domain` (ERR161-01): the live D1 non-estimable reason key of mi/pooling.py that the
  released matrix row I04.refuse.reiter_domain names in free text (not a typed refusal id; carried as a reason key).
v1.6.1 adds no capability, refusal id or education-code route. Qualification status is NOT claimed here.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / "capability_register_v1.6.1.csv"
V160_GEN = ROOT / "docs" / "v1.6.0" / "make_capability_register.py"
V160_CSV = ROOT / "docs" / "v1.6.0" / "capability_register_v1.6.0.csv"
NOTES = {
    "d03.reshape.invalid_spec": "v1.6.1 AUD160-003: also raised for non-finite (+/-inf) and non-numeric non-missing time "
                                "values in numeric / occasion-index coding, the inspector, long -> wide and wide -> long "
                                "declared times; the detail names the column, the count and an example (R1-F4)",
    "d03.time.equidistant_substitution": "v1.6.1: unchanged for finite irregular times; an infinite / non-numeric time is "
                                         "now refused earlier with d03.reshape.invalid_spec; the occasion index is "
                                         "ranked over the rows with a complete key (R1-F2)",
    "d03.keys.ambiguous_nesting": "v1.6.1 R1-F3: while local ids are reused without a declared nesting, the inspector "
                                  "also withholds the visit-conflict and eligibility lines (stated with the reason)",
    "v02.validation.clmm.uncalibrated": "ERRATUM ERR161-02: CLMM validation PASSED its predeclared calibration for the "
                                        "new-cluster target (docs/v1.6.0/WS_AMD_NOTES.md); this id refuses only forecast "
                                        "/ crossed targets; the live text is unchanged application text in v1.6.1",
    "v02.validation.mmrm.uncalibrated": "ERRATUM ERR161-02: MMRM validation PASSED its predeclared calibration for the "
                                        "new-cluster target (docs/v1.6.0/WS_AMD_NOTES.md); this id refuses only forecast "
                                        "/ crossed targets; the live text is unchanged application text in v1.6.1",
}


def _v160():
    spec = importlib.util.spec_from_file_location("make_capability_register_v160", V160_GEN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def build() -> tuple[list[str], list[dict]]:
    g = _v160()
    rows = g.build()
    with V160_CSV.open(encoding="utf-8", newline="") as f:
        old = {r["id"]: r for r in csv.DictReader(f)}
    for r in rows:
        o = old.get(r["id"])
        if o is None:
            note = "NEW since v1.6.0"
        else:
            diff = [k for k in g.FIELDS if (r.get(k) or "") != (o.get(k) or "")]
            note = "unchanged since v1.6.0" if not diff else "changed since v1.6.0: " + ", ".join(diff)
        if r["id"] in NOTES:
            note += "; " + NOTES[r["id"]]
        r["v161_note"] = note
    gone = sorted(set(old) - {r["id"] for r in rows})
    if gone:
        raise SystemExit(f"ids of the v1.6.0 register missing from the live code: {gone[:10]}")
    import sys

    sys.path.insert(0, str(ROOT / "src"))
    from statexplore.mi import pooling

    reason = pooling.REASONS["reiter_domain"]
    rows.append({k: "" for k in g.FIELDS} | {
        "id": "reason:reiter_domain", "family": "MI_POOL_REASON",
        "capability": reason,
        "live_status": "NONESTIMABLE_REASON", "roster_disposition": "REFUSE_WITH_REASON",
        "roster_routes": "I04.refuse.reiter_domain", "implementation": "mi/pooling.py (d1: _wfail nonestimable "
                                                                         "reiter_domain; OWN-151-03)",
        "v160_kind": "-", "v161_note": "ERRATUM ERR161-01: reason key, not a typed refusal id; registered so that the "
                                        "matrix row I04.refuse.reiter_domain resolves to a live record"})
    return g.FIELDS + ["v161_note"], rows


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
