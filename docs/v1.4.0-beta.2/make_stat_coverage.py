"""Build docs/v1.4.0-beta.2/STAT_COVERAGE.csv from the evidence rows written by tests/test_b2_stat*.py
(b2_stat_util.check / control / record, environment variable SX_B2_STAT_EVIDENCE).

    python make_stat_coverage.py OUT.csv evidence1.jsonl [evidence2.jsonl ...]

One CSV row per executed comparison or control. A row is COVERED only when its comparison was executed and passed;
'known open' and 'measurement' rows are kept with their own status, never counted as coverage. Overlapping
requirements are listed per row (rev4_rows) and are not summed.
"""
from __future__ import annotations

import csv
import json
import sys

REV4 = {
    "C01": "C01", "C24": "C24; G08; A-02", "G08": "G08; C24; A-02", "B2-STAT-D01": "C24; G08; A-02",
    "C23": "C23; A-02", "C27": "C27; A-02", "C47": "C47; G15 (inherited only)", "B2-STAT-D02": "C47",
    "C55": "C55; C-06", "C-06": "C-06", "G19": "G19; C-06", "B2-STAT-D04": "G19; C-06; C55", "C42": "C42",
    "B2-STAT-D03": "C42", "WARN-W1": "Beta.1 warnings (test-side oracle)", "WARN-W2": "Beta.1 warnings (test-side oracle)",
    "WARN-W3": "Beta.1 warnings (test-side oracle)",
}
COLS = ["requirement", "rev4_rows", "quantity", "kind", "fixture", "fixture_sha256", "options", "seed_draws", "oracle",
        "rtol", "atol", "tolerance_source", "expected", "observed", "runtime", "test_node", "outcome", "status", "note"]


def status(r: dict) -> str:
    if r["kind"] == "known-open" or r["requirement"] == "B2-STAT-D03" and r["outcome"] == "FAIL":
        return "KNOWN_OPEN (owner decision)"
    if r["kind"] in ("measurement",) or r["outcome"] == "recorded":
        return "MEASURED (not coverage)"
    return "COVERED" if r["outcome"] == "pass" else "FAILED"


def main(out: str, paths: list[str]) -> None:
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            rows += [json.loads(line) for line in f if line.strip()]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLS)
        for r in rows:
            w.writerow([r["requirement"], REV4.get(r["requirement"], ""), r["quantity"], r["kind"], r["fixture"],
                        r["fixture_sha256"], r["options"], r.get("seed", ""), r["oracle"], r["rtol"], r["atol"],
                        r["tolerance_source"], repr(r["expected"]) if isinstance(r["expected"], float) else r["expected"],
                        repr(r["observed"]) if isinstance(r["observed"], float) else r["observed"], r["runtime"],
                        r["node"], r["outcome"], status(r), r.get("note", "")])
    print(f"{len(rows)} rows -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
