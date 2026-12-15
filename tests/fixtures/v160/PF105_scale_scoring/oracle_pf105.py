"""PF105 independent oracle (hand scoring in numpy; never imports statexplore).

Run: python -I oracle_pf105.py <dir>. Reads data.csv / ordinal.csv / definitions.json, writes expected_scores.csv
(one row per respondent and definition), expected_reverse.csv and expected_flags.json.

Contract (docs/v1.6.0/binding/CONTRACTS.md §1 D02, pinned in WS_INFRA_NOTES.md):
- cell classes per item: structural (stored value in the item's structural codes), missing (empty), out_of_range
  (numeric outside [min, max] / category not in the explicit map), answered.
- reverse: x' = min + max - x with the DECLARED range; ordinal: explicit map by category id (exact string).
- k_i = k, minus the structural cells when structural_rule = exclude_from_denominator; a_i = answered cells.
- complete: scored iff a_i == k_i and k_i > 0. min_answered: count c -> a_i >= c; proportion p -> a_i >= ceil(p k_i).
- sum = sum w x'; mean = sum w x' / sum w (answered); prorated_sum = (sum_applicable w / sum_answered w) sum w x'.
- a_i == 0 -> NA, reason zero_answered (never a division by zero).
"""
import csv
import hashlib
import json
import struct
import math
import sys
from pathlib import Path


def _read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def score_row(row, d):
    items = d["items"]
    lo, hi = (d["range"] if "range" in d else (None, None))
    w = d.get("weights") or {j: 1.0 for j in items}
    structural = {j: set(d["structural_codes"].get(j, [])) for j in items}
    excl = d["structural_rule"] == "exclude_from_denominator"
    cls, val = {}, {}
    for j in items:
        s = row[j]
        if "ordinal_map" in d:
            m = d["ordinal_map"][j]
            if s == "":
                cls[j] = "missing"
            elif s in m:
                cls[j], val[j] = "answered", float(m[s])
            else:
                cls[j] = "out_of_range"
            continue
        if s == "":
            cls[j] = "missing"
            continue
        x = float(s)
        if x in structural[j]:
            cls[j] = "structural"
        elif x < lo or x > hi:
            cls[j] = "out_of_range"
        else:
            cls[j] = "answered"
            val[j] = (lo + hi - x) if j in d.get("reverse", []) else x
    k = len(items)
    n_struct = sum(1 for j in items if cls[j] == "structural")
    k_i = k - n_struct if excl else k
    ans = [j for j in items if cls[j] == "answered"]
    a = len(ans)
    out = {"k": k, "k_i": k_i, "a_i": a, "n_missing": sum(1 for j in items if cls[j] == "missing"),
           "n_structural": n_struct, "n_out_of_range": sum(1 for j in items if cls[j] == "out_of_range"),
           "out_of_range_items": ";".join(j for j in items if cls[j] == "out_of_range"),
           "structural_items": ";".join(j for j in items if cls[j] == "structural"),
           "missing_items": ";".join(j for j in items if cls[j] == "missing")}
    if a == 0 or k_i == 0:
        return {**out, "score": "", "reason": "zero_answered"}
    if d["rule"] == "complete":
        ok = a == k_i
    else:
        ma = d["min_answered"]
        need = ma["count"] if "count" in ma else math.ceil(ma["proportion"] * k_i - 1e-12)
        ok = a >= need
    if not ok:
        return {**out, "score": "", "reason": "below_minimum_answered"}
    swx = 0.0
    for j in ans:                                   # explicit left-to-right accumulation
        swx += float(w[j]) * val[j]
    sw_ans = 0.0
    for j in ans:
        sw_ans += float(w[j])
    if d["aggregate"] == "sum":
        s = swx
    elif d["aggregate"] == "mean":
        s = swx / sw_ans
    else:
        applicable = [j for j in items if not (excl and cls[j] == "structural")]
        sw_app = 0.0
        for j in applicable:
            sw_app += float(w[j])
        s = (sw_app / sw_ans) * swx
    return {**out, "score": repr(s), "reason": ""}


def lineage_digest(columns, row_ids):
    """sx-lineage-digest/1, written from its documented byte layout (README) without numpy:
    'sx-lineage-digest/1\n' + <q n + <q row ids; per column: 'C' + name + '\n', then numeric: 'N' + null bitmap
    (np.packbits order: MSB first, padded) + <d values (null -> 0.0); text: 'T' + per value 0x00 (missing) or
    0x01 + <I length + UTF-8."""
    h = hashlib.sha256(b"sx-lineage-digest/1\n")
    h.update(struct.pack("<q", len(row_ids)))
    h.update(b"".join(struct.pack("<q", r) for r in row_ids))
    for name, kind, values in columns:
        h.update(b"C" + name.encode("utf-8") + b"\n")
        if kind == "num":
            h.update(b"N")
            bits = [v is None for v in values]
            packed = bytearray()
            for i in range(0, len(bits), 8):
                byte = 0
                for b, flag in enumerate(bits[i:i + 8]):
                    byte |= (1 << (7 - b)) if flag else 0
                packed.append(byte)
            h.update(bytes(packed))
            h.update(b"".join(struct.pack("<d", 0.0 if v is None else float(v)) for v in values))
        else:
            h.update(b"T")
            for v in values:
                h.update(b"\x00" if v is None else b"\x01" + struct.pack("<I", len(v.encode("utf-8"))) + v.encode("utf-8"))
    return h.hexdigest()


def main(base):
    base = Path(base)
    data, ordinal = _read(base / "data.csv"), _read(base / "ordinal.csv")
    defs = json.loads((base / "definitions.json").read_text(encoding="utf-8"))
    rows = []
    for name, d in defs.items():
        src = ordinal if "ordinal_map" in d else data
        for i, r in enumerate(src):
            rows.append({"definition": name, "row": i, "pid": r["pid"], **score_row(r, d)})
    cols = list(rows[0])
    text = ",".join(cols) + "\n" + "".join(",".join(str(r[c]) for c in cols) + "\n" for r in rows)
    (base / "expected_scores.csv").write_bytes(text.encode("utf-8"))
    # reverse: q03 with declared range [1, 5] (out-of-range cells: not reversed, flagged)
    rev = ["row,q03,q03_rev,status"]
    for i, r in enumerate(data):
        s = r["q03"]
        if s == "":
            rev.append(f"{i},,,missing")
        else:
            x = float(s)
            rev.append(f"{i},{s},{repr(6.0 - x)},ok" if 1 <= x <= 5 else f"{i},{s},,out_of_range")
    (base / "expected_reverse.csv").write_bytes(("\n".join(rev) + "\n").encode("utf-8"))
    items = [f"q{i:02d}" for i in range(1, 14)]
    flags = {"zero_variance_items": [], "all_missing_items": [], "zero_answered_rows_D1": []}
    for j in items:
        v = [float(r[j]) for r in data if r[j] != "" and r[j] != "9" and 1 <= float(r[j]) <= 5]
        if not v:
            flags["all_missing_items"].append(j)
        elif max(v) == min(v):
            flags["zero_variance_items"].append(j)
    flags["zero_answered_rows_D1"] = [x["row"] for x in rows if x["definition"] == "D1_total_sum_complete"
                                      and x["reason"] == "zero_answered"]
    flags["scored_counts"] = {n: sum(1 for x in rows if x["definition"] == n and x["score"] != "") for n in defs}
    ids = list(range(len(data)))
    num = lambda j: [None if r[j] == "" else float(r[j]) for r in data]
    d5 = [None if x["score"] == "" else float(x["score"]) for x in rows if x["definition"] == "D5_A_weighted_sum"]
    digests = {
        "sources_q01_q06": lineage_digest([(j, "num", num(j)) for j in [f"q{i:02d}" for i in range(1, 7)]], ids),
        "output_D5": lineage_digest([("D5", "num", d5)], ids),
        "ordinal_o1_o2": lineage_digest([(j, "txt", [None if r[j] == "" else r[j] for r in ordinal]) for j in ("o1", "o2")],
                                        list(range(len(ordinal)))),
    }
    (base / "expected_digests.json").write_bytes(json.dumps(digests, indent=1, sort_keys=True).encode("utf-8") + b"\n")
    (base / "expected_flags.json").write_bytes(json.dumps(flags, indent=1, sort_keys=True).encode("utf-8") + b"\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
