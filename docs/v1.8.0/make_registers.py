"""Builds the v1.8.0 registers from the repository records (never hand-edited), one version further than docs/v1.7.1/make_registers.py.

    python docs/v1.8.0/make_registers.py [--check]

Outcomes are edited in ONE place: docs/v1.8.0/outcomes_v180.json (`frozen` = the build commit; defects; checks; gates). Outputs:
- decision_register_v1.8.0.csv          the rows of DECISIONS_v1.8.0.md + every v1.7.1 row unchanged (v180_note added)
- defect_register_v1.8.0.csv            the v1.8.0 rows + every v1.7.1 row unchanged; an item taken up again is marked
- acceptance_tracker_v1.8.0.csv         the 69 checks of validation_plan_v1.8.0.csv with their outcome (MA-044, row 8)
- requirements_traceability_v1.8.0.csv  every v1.7.1 row unchanged + one row per check
- Gate_Register_v1.8.0.csv              what was run on the frozen build; it never says PASS

Refused: an unknown status; a corrected defect without a fix commit, an existing test, evidence and a reviewer; a PASS or FAIL without
build, test ids, value, evidence with its SHA-256 and reviewer, or from another build than `frozen`; MA-045 (the owner's decision) as
anything but NOT RUN; an attended check as PASS without the date it was attended. `--check` exits 1 when a file is out of date.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
V171 = ROOT / "docs" / "v1.7.1"
VERSION, DATE = "1.8.0", "2026-12-27"
STATUSES = {"OPEN", "CORRECTED", "CORRECTED_PENDING_REVIEW", "PARTLY_CORRECTED", "DISCLOSED", "LIMIT_PROPOSED"}
CLOSED = {"CORRECTED", "CORRECTED_PENDING_REVIEW", "PARTLY_CORRECTED"}
CHECK_STATUS = {"NOT RUN", "PASS", "FAIL"}
ATTENDED = {"MA-039", "MA-040", "MA-041", "MA-042"}          # a person at the display or in a separate Windows account
SCOPE = {"MA-041": "a clean computer is not covered: unresolved scope, never a pass"}
OWNER = "MA-045"


def _v170():
    spec = importlib.util.spec_from_file_location("make_registers_v170_for_v180", ROOT / "docs/v1.7.0/make_registers.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


G = _v170()                                  # q (CSV writer), _raw, node_problem: unchanged helpers
OUT = json.loads((HERE / "outcomes_v180.json").read_text(encoding="utf-8"))


def _need(ok, text: str) -> None:
    if not ok:
        raise SystemExit(text)


def _carried(name: str, note) -> tuple[list[str], list[list[str]]]:
    rows = G._raw(V171 / f"{name}_v1.7.1.csv")
    return rows[0] + ["v180_note"], [r + [note(r)] for r in rows[1:]]


def decisions() -> list[list[str]]:
    notes = {"PERF171-C1": "; answered by OWN-180-01", "PERF171-C2": "; answered by OWN-180-02", "OWN-171-04": "; the hold ended with OWN-180-11"}

    def note(r):
        still = "; still open, not ratified" if "PENDING_OWNER" in r[4] and r[0] not in notes else ""
        return "carried from v1.7.1 unchanged" + notes.get(r[0], "") + still
    head, old = _carried("decision_register", note)
    text, new = (HERE / "DECISIONS_v1.8.0.md").read_text(encoding="utf-8"), []
    for did, body in re.findall(r"^\| (OWN-180-\d{2}) \| (.*) \|$", text, re.M):
        _need(did not in {r[0] for r in old + new}, f"{did}: decision id used twice")
        new.append([did, DATE, "OWNER_DECISION", body.strip(), "DECIDED", "docs/v1.8.0/DECISIONS_v1.8.0.md", VERSION, "PENDING", *["-"] * (len(head) - 9), "NEW_V180"])
    return [head, *new, *old]


def defects(out=None) -> list[list[str]]:
    d = (out or OUT)["defects"]
    head, old = _carried("defect_register", lambda r: "carried from v1.7.1 unchanged" + ("; SUPERSEDED_BY_V180_ROW" if r[0] in d and r[10] == "v1.7.1" else ""))
    new = []
    for did, x in d.items():
        s = x["status"]
        _need(s in STATUSES, f"{did}: status {s!r}")
        _need(s not in CLOSED or (x["tests"] and "-" not in (x["fix_commit"], x["evidence"], x["reviewer"])),
              f"{did}: {s} needs a fix commit, tests, evidence and a reviewer entry")
        bad = [p for p in (G.node_problem(t) for t in x["tests"]) if p]
        _need(not bad, f"{did}: {bad}")
        new.append([did, x["kind"], x["severity"], x["area"], x["summary"], x["source"] + ("" if x["evidence"] == "-" else "; outcome: " + x["evidence"]),
                    x["decisions"], s, x["origin"], "PENDING", "v1.8.0", x["fix_commit"], "; ".join(x["tests"]) or "-", *["-"] * (len(head) - 14),
                    "NEW_V180; reviewer: " + x["reviewer"]])
    return [head, *new, *old]


def plan() -> list[dict]:
    with (HERE / "validation_plan_v1.8.0.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


TRACKER = ["id", "group", "check", "environment", "status", "build", "test_ids", "value", "evidence_sha256", "attended_on", "reviewer", "note"]


def tracker(out=None) -> list[list[str]]:
    o = out or OUT
    rows, done = plan(), o["checks"]
    _need(len(rows) == 69 and set(done) <= {r["id"] for r in rows}, f"unknown check(s) {sorted(set(done) - {r['id'] for r in rows})}")
    res = [TRACKER]
    for r in rows:
        x = {"status": "NOT RUN", **done.get(r["id"], {})}
        s = x["status"]
        _need(s in CHECK_STATUS, f"{r['id']}: status {s!r}")
        _need(r["id"] != OWNER or s == "NOT RUN", f"{OWNER} is the owner's decision; it is not recorded here")
        if s != "NOT RUN":
            _need(o["frozen"] and x.get("build") == o["frozen"], f"{r['id']}: {s} needs a result of the frozen build {o['frozen']}")
            _need(all(x.get(k) for k in ("test_ids", "value", "reviewer")) and re.fullmatch(r"[0-9a-f]{64}", x.get("evidence_sha256", "")),
                  f"{r['id']}: {s} needs test ids, value, evidence SHA-256 and reviewer")
            _need(r["id"] not in ATTENDED or re.fullmatch(r"20\d\d-\d\d-\d\d", x.get("attended_on", "")), f"{r['id']}: attended check without its date")
        note = "; ".join(t for t in (SCOPE.get(r["id"], ""), x.get("note", "")) if t)
        res.append([r["id"], r["group"], r["check"], r["environment"], s, *(x.get(k, "") for k in ("build", "test_ids", "value", "evidence_sha256", "attended_on", "reviewer")), note])
    return res


def traceability() -> list[list[str]]:
    rows = G._raw(V171 / "requirements_traceability_v1.7.1.csv")
    head, state = rows[0], {r[0]: r for r in tracker()[1:]}
    res = [head + ["v180_change"], *(r + ["UNCHANGED (v1.7.1 row)"] for r in rows[1:])]
    _need(not {r["id"] for r in plan()} & {r[0] for r in rows[1:]}, "duplicate route id")
    for r in plan():
        row = dict.fromkeys(head, "-") | {"route_id": r["id"], "family_id": "V180-" + r["group"], "scope": f"{r['check']}: {r['planned_cases']}",
                                         "planned_disposition": "IMPLEMENT", "refusal_or_flag_id": "", "workstream": "v1.8.0 group " + r["group"],
                                         "test_node_ids": state[r["id"]][6] or r["test_ids"], "gate": "G1" if r["group"] in "ABCDFZ" else "G2" if r["group"] == "E" else "G08" if r["group"] == "G" else "G6",
                                         "qualification_pending": "PENDING"}
        res.append([row[c] for c in head] + ["NEW_V180"])
    return res


def gates(out=None) -> list[list[str]]:
    o = out or OUT
    res = [["gate", "scope", "candidate_commit", "artifact_sha256", "evidence", "raw_status", "reviewer_disposition", "qualification_pending"]]
    for g, x in o["gates"].items():
        s = x["raw_status"]
        _need(s in ("EVIDENCE_RECORDED", "PENDING_OWNER", "NOT_RUN") and (s != "EVIDENCE_RECORDED" or (o["frozen"] and "sha256" in x["evidence"])) and
              (g != "G4" or s == "PENDING_OWNER"), f"{g}: {s} needs a frozen build and evidence with its digest; G4 stays PENDING_OWNER")
        res.append([g, x["scope"], o["frozen"] or "PENDING", "-", x["evidence"], s, "PENDING_OWNER: never reported as a pass" if s == "PENDING_OWNER" else "PENDING_REVIEW", f"PENDING:{g}"])
    return res


FILES = {f"decision_register_v{VERSION}.csv": decisions, f"defect_register_v{VERSION}.csv": defects, f"acceptance_tracker_v{VERSION}.csv": tracker,
         f"requirements_traceability_v{VERSION}.csv": traceability, f"Gate_Register_v{VERSION}.csv": gates}


def main(argv: list[str]) -> int:
    built = {}
    for name, fn in FILES.items():
        rows = fn()
        _need(len({len(r) for r in rows}) == 1, f"{name}: rows of different length")
        built[name] = G.q(rows)
    if "--check" in argv:
        bad = [k for k, t in built.items() if not (HERE / k).is_file() or (HERE / k).read_bytes() != t.encode("utf-8")]
        print("registers up to date" if not bad else "differ: " + ", ".join(bad))
        return 1 if bad else 0
    for k, t in built.items():
        (HERE / k).write_bytes(t.encode("utf-8"))
        print(f"wrote {k}: {t.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
