"""docs/v1.8.1/acceptance_tracker_v1.8.1.csv: the auditor's 69 rows with the evidence of the candidate.

    python tools/release/tracker_v181.py <Review_69.csv> <candidate.json> <junit.xml> [<junit.xml> ...]

The auditor's columns are copied unchanged. New columns: candidate id, environment, test ids, measured result, tolerance, digest,
disposition. A row passes only when every test id listed for it in the junit files of the candidate passed and nothing in PERSON names it. `candidate.json`:
{"build": 40 hex, "exe_sha256": ..., "environment": ..., "kit": {check id: "PASS"|...}, "extra": {"MA-043": {"measured": ..., "digest": ..., "status": ...}}}"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "docs" / "v1.8.1" / "acceptance_tracker_v1.8.1.csv"
# rows of 1.8.0 whose tests do not carry the row id in their name, or that have new evidence
GROUPS = ["test_audit_hold_unresolved[A180-01", "test_audit_valid_inputs[independent", "test_a_group_used_twice", "test_the_message_names_group", "test_separate_groups", "test_one_mapped_arm", "test_an_excluded_row_frees",
          "test_a_local_label", "test_one_name_stored", "test_names_that_differ_only", "test_coded_arms", "test_the_sides_are_named"]
DECIMALS = ["test_audit_hold_unresolved[A180-02", "test_audit_valid_inputs[centered", "test_audit_two_decimal", "test_decimals_of_a_number", "test_numbers_of_a_csv", "test_text_columns_and_ratios", "test_excel_", "test_stated_decimals", "test_different_decimals", "test_the_record_does_not_survive",
            "test_large_tables_have_no_record"]
MORE = {"MA-002": GROUPS, "MA-004": DECIMALS, "MA-056": GROUPS, "MA-003": ["test_ratio_input_shows"]}
PREVIOUS = OUT.parents[1] / "v1.8.0" / "acceptance_tracker_v1.8.0.csv"          # names the tests of every row; each is looked up again in the results of the candidate
KIT = {"MA-002": ["X181.arms.refused", "X181.arms.allowed"], "MA-004": ["X181.decimals.csv", "X181.decimals.excel"], "MA-056": ["X181.arms.refused"],
       "MA-032": ["X181.save.interrupted", "X180.project.format6"], "MA-033": ["X181.export.private"], "MA-036": ["X181.limits.grid"],
       "MA-031": ["X181.stored.flagged"]}
PERSON = {"MA-028": "a person has not looked at the plots", "MA-039": "attended Windows scaling not done", "MA-040": "attended keyboard and Narrator check not done",
          "MA-041": "clean computer: owner-approved deferral; private installer not run", "MA-042": "private installer not run; portable path covered by script",
          "MA-035": "limits for time and memory are not agreed; no timing authorized", "MA-045": "the owner's decision"}
NEW = ("candidate id", "environment", "test ids", "measured result", "tolerance", "digest", "disposition", "remark")


def nodes(paths: list[str]) -> dict[str, tuple[str, str]]:
    """test id -> (outcome, SHA-256 of its junit file)"""
    out = {}
    for p in paths:
        h = hashlib.sha256(Path(p).read_bytes()).hexdigest()
        for t in ET.parse(p).getroot().iter("testcase"):
            kinds = {c.tag for c in t}
            state = "failed" if kinds & {"failure", "error"} else "skipped" if "skipped" in kinds else "passed"
            out[f"{t.get('classname', '').split('.')[-1]}::{t.get('name')}"] = (state, h)
    return out


def main(argv: list[str]) -> int:
    review, cand = argv[0], json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    got = nodes(argv[2:])
    with open(review, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 69
    with open(PREVIOUS, encoding="utf-8-sig", newline="") as f:
        before = {r["id"]: [t.strip().split("/")[-1].replace(".py::", "::") for t in r["test_ids"].split(";") if t.strip()] for r in csv.DictReader(f)}
    counts: dict[str, int] = {}
    for r in rows:
        rid = r["ID"]
        key = rid.replace("-", "")
        hit = {k: v for k, v in got.items() if re.search(rf"(?<![a-z]){key}(?!\d)", k, re.I) or re.search(rf"ma{rid[3:]}(?!\d)", k) or any(k.split("::")[1].startswith(m) and k.startswith("test_v181_audit::") for m in MORE.get(rid, ()))}
        listed = [t for t in before[rid] if "::" in t]
        hit |= {k: v for k, v in got.items() if any(k == t or k.startswith(t + "[") for t in listed)}
        lost = [t for t in listed if not any(k == t or k.startswith(t + "[") for k in got)]
        kit = {k: cand["kit"].get(k, "NOT RUN") for k in dict.fromkeys([*KIT.get(rid, ()), *(t for t in before[rid] if "::" not in t)])}
        extra = cand.get("extra", {}).get(rid, {})
        bad = [k for k, (s, _h) in hit.items() if s == "failed"] + [k for k, s in kit.items() if s != "PASS"] + [f"{t} not found" for t in lost]
        done = sum(s == "passed" for s, _h in hit.values())
        status = extra.get("status") or ("FAIL" if bad else "NOT RUN" if rid in PERSON or not (done or kit) else "PASS")
        counts[status] = counts.get(status, 0) + 1
        measured = "; ".join(x for x in (f"{done} of {len(hit)} tests passed" + (f", {sum(s == 'skipped' for s, _h in hit.values())} skipped" if done != len(hit) else "") if hit else "",
                                         ", ".join(f"{k} {s}" for k, s in kit.items()), extra.get("measured", "")) if x)
        files = sorted({f"{k.split('::')[0]}::{re.split(chr(92) + '[', k.split('::')[1])[0]}" for k in hit})
        r.update({"candidate id": cand["build"], "environment": extra.get("environment", cand["environment"]), "test ids": "; ".join([*files, *kit]), "measured result": measured,
                  "tolerance": extra.get("tolerance", "as in validation_plan_v1.8.0.csv; no tolerance widened"),
                  "digest": "; ".join(sorted({h for _s, h in hit.values()} | ({cand["kit_sha256"]} if kit else set()) | ({extra["digest"]} if extra.get("digest") else set()))),
                  "disposition": status, "remark": "; ".join(x for x in (PERSON.get(rid, ""), extra.get("remark", ""), ", ".join(bad[:4])) if x)})
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, [*rows[0]], quoting=csv.QUOTE_ALL, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(counts, "->", OUT)
    return 1 if counts.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
